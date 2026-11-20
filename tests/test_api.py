import json
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from konkur.api import create_app
from konkur.db.models import Subject, Topic
from konkur.ingestion.service import ingest_pdf
from konkur.schemas.api import ExamsResponse, HealthResponse, SubjectsResponse

ROOT = Path(__file__).resolve().parents[1]


def test_health_metadata_and_openapi(db_engine, factory, settings, sample_pdf, metadata):
    ingest_pdf(sample_pdf, metadata, factory, settings)
    with factory() as session:
        subject = Subject(code="algorithms", name_fa="طراحی الگوریتم", name_en="Algorithms")
        session.add(subject)
        session.flush()
        session.add(Topic(subject_id=subject.id, code="sorting", name_fa="مرتب‌سازی"))
        session.commit()
    with TestClient(create_app(settings, db_engine)) as client:
        for path, contract in (
            ("/health", HealthResponse),
            ("/api/v1/exams", ExamsResponse),
            ("/api/v1/subjects", SubjectsResponse),
        ):
            response = client.get(path)
            assert response.status_code == 200
            contract.model_validate(response.json())
            Draft202012Validator(contract.model_json_schema()).validate(response.json())
            name = {
                "/health": "health",
                "/api/v1/exams": "exams-v1",
                "/api/v1/subjects": "subjects-v1",
            }[path]
            committed = json.loads(
                (ROOT / "docs/contracts" / f"{name}.schema.json").read_text(encoding="utf-8")
            )
            Draft202012Validator(committed, format_checker=FormatChecker()).validate(
                response.json()
            )
        exams = client.get("/api/v1/exams").json()
        assert exams["items"][0]["calendar"] == "solar_hijri"
        assert exams["items"][0]["booklets"][0]["code"] == metadata.booklet.code
        subjects = client.get("/api/v1/subjects").json()
        assert subjects["items"][0]["topics"][0]["code"] == "sorting"
        assert client.get("/api/v1/exams?limit=0").status_code == 422
        assert client.get("/api/v1/subjects?offset=-1").status_code == 422
        assert client.get("/api/v1/exams?offset=10").json()["items"] == []
        assert client.get("/api/v1/questions").status_code == 404
        spec = client.get("/openapi.json").json()
        assert spec == json.loads((ROOT / "docs/openapi.json").read_text(encoding="utf-8"))
        assert set(spec["paths"]) == {"/health", "/api/v1/exams", "/api/v1/subjects"}
        assert client.get("/docs").status_code == 200


def test_health_database_failure(settings, monkeypatch):
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    from konkur.db.session import make_engine

    def fail(*_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("synthetic unavailable database"))

    engine = make_engine("sqlite://")
    monkeypatch.setattr(Session, "execute", fail)
    try:
        with TestClient(create_app(settings, engine)) as client:
            response = client.get("/health")
            assert response.status_code == 503
            assert response.json() == {
                "schema_version": "1.0",
                "status": "unavailable",
                "database": "unavailable",
            }
    finally:
        engine.dispose()
