"""Read-only runtime acceptance evidence; migrations and pytest are explicit separate steps."""

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy import inspect, text

from konkur.db.models import Base
from konkur.db.session import make_engine
from konkur.schemas.api import ExamsResponse, HealthResponse, SubjectsResponse

ROOT = Path(__file__).resolve().parents[1]


def database_snapshot(engine):
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
        with connection.begin():
            connection.execute(text("SET TRANSACTION READ ONLY"))
            identity = dict(
                connection.execute(
                    text(
                        "SELECT current_database() AS database, current_user AS username, "
                        "current_setting('server_version') AS server_version, "
                        "current_setting('server_encoding') AS encoding"
                    )
                )
                .mappings()
                .one()
            )
            inspector = inspect(connection)
            tables = {}
            for schema in inspector.get_schema_names():
                if schema == "information_schema" or schema.startswith("pg_"):
                    continue
                for table in inspector.get_table_names(schema=schema):
                    quote = connection.dialect.identifier_preparer.quote_identifier
                    name = f"{quote(schema)}.{quote(table)}"
                    digest = hashlib.sha256()
                    count = 0
                    rows = connection.execute(
                        text(
                            f"SELECT to_jsonb(t)::text FROM {name} AS t ORDER BY to_jsonb(t)::text"
                        )
                    )
                    for row in rows:
                        payload = row[0].encode("utf-8")
                        digest.update(len(payload).to_bytes(8, "big"))
                        digest.update(payload)
                        count += 1
                    tables[f"{schema}.{table}"] = {"row_count": count, "sha256": digest.hexdigest()}
            return {"identity": identity, "tables": tables}


def file_snapshot():
    return {
        path.relative_to(ROOT).as_posix(): {
            "size": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted((ROOT / "data").rglob("*"))
        if path.is_file()
    }


def catalog_checks(engine):
    inspector = inspect(engine)
    tables = inspector.get_table_names(schema="public")
    issues = []
    catalog = {}
    for name, table in Base.metadata.tables.items():
        if name not in tables:
            issues.append(f"missing table: {name}")
            continue
        pk = inspector.get_pk_constraint(name)
        uniques = inspector.get_unique_constraints(name)
        fks = inspector.get_foreign_keys(name)
        checks = inspector.get_check_constraints(name)
        indexes = [i for i in inspector.get_indexes(name) if not i.get("duplicates_constraint")]
        columns = inspector.get_columns(name)
        catalog[name] = {
            "primary_key": pk,
            "unique_constraints": uniques,
            "foreign_keys": fks,
            "check_constraints": checks,
            "indexes": indexes,
        }
        actual_columns = {c["name"]: c["nullable"] for c in columns}
        if actual_columns != {c.name: c.nullable for c in table.columns}:
            issues.append(f"column/nullability mismatch: {name}")
        if pk["name"] != table.primary_key.name or pk["constrained_columns"] != [
            c.name for c in table.primary_key.columns
        ]:
            issues.append(f"primary key mismatch: {name}")
        expected_uniques = {
            (str(c.name), tuple(col.name for col in c.columns))
            for c in table.constraints
            if type(c).__name__ == "UniqueConstraint"
        }
        if {(c["name"], tuple(c["column_names"])) for c in uniques} != expected_uniques:
            issues.append(f"unique constraint mismatch: {name}")
        expected_fks = {
            (
                str(c.name),
                tuple(col.name for col in c.columns),
                tuple(e.target_fullname for e in c.elements),
            )
            for c in table.foreign_key_constraints
        }
        actual_fks = {
            (
                c["name"],
                tuple(c["constrained_columns"]),
                tuple(f"{c['referred_table']}.{col}" for col in c["referred_columns"]),
            )
            for c in fks
        }
        if actual_fks != expected_fks or any(
            c["referred_schema"] not in (None, "public") or c["options"] for c in fks
        ):
            issues.append(f"foreign key mismatch: {name}")
        if {c["name"] for c in checks} != {
            str(c.name) for c in table.constraints if type(c).__name__ == "CheckConstraint"
        }:
            issues.append(f"check constraint mismatch: {name}")
        if {(i["name"], tuple(i["column_names"]), i["unique"]) for i in indexes} != {
            (str(i.name), tuple(c.name for c in i.columns), i.unique) for i in table.indexes
        }:
            issues.append(f"index mismatch: {name}")
    return catalog, issues


def api_checks(base_url):
    results = {}
    with httpx.Client(base_url=base_url, timeout=10, trust_env=False) as client:
        for path, name, model in (
            ("/health", "health", HealthResponse),
            ("/api/v1/exams", "exams-v1", ExamsResponse),
            ("/api/v1/subjects", "subjects-v1", SubjectsResponse),
        ):
            response = client.get(path)
            response.raise_for_status()
            payload = response.json()
            model.model_validate(payload)
            schema = json.loads((ROOT / "docs/contracts" / f"{name}.schema.json").read_text())
            Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)
            results[path] = {
                "status_code": response.status_code,
                "schema_valid": True,
                "body": payload,
            }
        response = client.get("/openapi.json")
        response.raise_for_status()
        assert response.json() == json.loads((ROOT / "docs/openapi.json").read_text())
        results["/openapi.json"] = {"status_code": response.status_code, "matches_committed": True}
        for path, expected in (
            ("/docs", 200),
            ("/api/v1/questions", 404),
            ("/api/v1/exams?limit=0", 422),
            ("/api/v1/subjects?offset=-1", 422),
        ):
            response = client.get(path)
            assert response.status_code == expected, path
            results[path] = {"status_code": response.status_code}
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--verify-catalog", action="store_true")
    parser.add_argument("--api-base-url")
    args = parser.parse_args()
    engine = make_engine(os.environ["DATABASE_URL"])
    try:
        evidence = {
            "recorded_at": datetime.now(UTC).isoformat(),
            "database": database_snapshot(engine),
            "files": file_snapshot(),
        }
        issues = []
        if args.baseline:
            before = json.loads(args.baseline.read_text())
            for table, state in before["database"]["tables"].items():
                if evidence["database"]["tables"].get(table) != state:
                    issues.append(f"pre-existing data changed: {table}")
            if evidence["files"] != before["files"]:
                issues.append("development evidence files changed")
            added_tables = set(evidence["database"]["tables"]) - set(before["database"]["tables"])
            allowed_tables = {f"public.{name}" for name in Base.metadata.tables}
            allowed_tables.add("public.alembic_version")
            if added_tables - allowed_tables:
                issues.append(
                    f"unexpected tables/schemas remain: {sorted(added_tables - allowed_tables)}"
                )
            evidence["baseline_preserved"] = not issues
        if args.verify_catalog:
            evidence["catalog"], catalog_issues = catalog_checks(engine)
            issues.extend(catalog_issues)
        if args.api_base_url:
            evidence["api"] = api_checks(args.api_base_url)
        evidence["issues"] = issues
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {"evidence": str(args.output), "database": evidence["database"], "issues": issues},
                ensure_ascii=False,
                indent=2,
            )
        )
        return int(bool(issues))
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
