"""Offline structural comparison; not a substitute for live PostgreSQL migrations."""

import re

from alembic import op
from alembic.script import ScriptDirectory
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, MetaData, Table
from sqlalchemy.dialects import postgresql

from konkur.db.models import Base
from tests.conftest import migration_config


def normalized_sql(value):
    text = str(value).lower().replace("(current_timestamp)", "current_timestamp")
    return re.sub(r"\s+", " ", text.replace("now()", "current_timestamp")).strip()


def table_signature(table):
    columns = {
        column.name: (
            column.type.compile(dialect=postgresql.dialect()),
            column.nullable,
            normalized_sql(column.server_default.arg) if column.server_default else None,
        )
        for column in table.columns
    }
    constraints = set()
    for constraint in table.constraints:
        if isinstance(constraint, CheckConstraint):
            details = normalized_sql(constraint.sqltext)
        elif isinstance(constraint, ForeignKeyConstraint):
            details = (
                tuple(c.name for c in constraint.columns),
                tuple(element.target_fullname for element in constraint.elements),
                constraint.ondelete,
                constraint.onupdate,
            )
        else:
            details = tuple(column.name for column in constraint.columns)
        constraints.add((type(constraint).__name__, str(constraint.name), details))
    return columns, constraints


def test_initial_migration_matches_models_for_postgresql(monkeypatch):
    frozen = MetaData()
    indexes = set()

    def capture_table(name, *elements, **_kwargs):
        return Table(name, frozen, *elements)

    def capture_index(name, table, columns, unique=False, **_kwargs):
        indexes.add((str(name), table, tuple(columns), unique))

    monkeypatch.setattr(op, "create_table", capture_table)
    monkeypatch.setattr(op, "create_index", capture_index)
    monkeypatch.setattr(op, "f", lambda name: name)
    directory = ScriptDirectory.from_config(migration_config("postgresql+psycopg://"))
    assert directory.get_heads() == ["0001"]
    directory.get_revision("0001").module.upgrade()
    assert set(frozen.tables) == set(Base.metadata.tables)
    for name, table in Base.metadata.tables.items():
        assert table_signature(frozen.tables[name]) == table_signature(table), name
    expected_indexes = {
        (str(index.name), table.name, tuple(column.name for column in index.columns), index.unique)
        for table in Base.metadata.tables.values()
        for index in table.indexes
    }
    assert indexes == expected_indexes
