import os
from pathlib import Path
from uuid import uuid4

import pymupdf
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from konkur.core.config import Settings
from konkur.db.session import make_engine, session_factory
from konkur.schemas.source import SourceMetadata

ROOT = Path(__file__).resolve().parents[1]


def migration_config(url):
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["database_url"] = url
    return config


@pytest.fixture
def db_engine(tmp_path):
    postgres_url = os.environ.get("TEST_DATABASE_URL")
    admin = None
    engine = None
    schema = None
    schema_created = False
    try:
        if postgres_url:
            if make_url(postgres_url).get_backend_name() != "postgresql":
                raise ValueError("TEST_DATABASE_URL must be a PostgreSQL URL")
            # All test objects live in an isolated schema, never in the user's public schema.
            schema = f"test_{uuid4().hex}"
            admin = make_engine(postgres_url)
            with admin.begin() as connection:
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            schema_created = True
            url = make_url(postgres_url).update_query_dict({"options": f"-csearch_path={schema}"})
        else:
            url = f"sqlite:///{tmp_path / 'test.db'}"
        config = migration_config(url)
        command.upgrade(config, "head")
        engine = make_engine(url)
        yield engine
    finally:
        if engine is not None:
            engine.dispose()
        if admin is not None:
            try:
                if schema_created:
                    with admin.begin() as connection:
                        connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            finally:
                admin.dispose()


@pytest.fixture
def factory(db_engine):
    return session_factory(db_engine)


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, storage_dir=tmp_path / "storage", preview_dpi=72)


@pytest.fixture
def metadata():
    return SourceMetadata.model_validate_json(
        (ROOT / "examples" / "source-metadata.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def sample_pdf(tmp_path):
    path = tmp_path / "synthetic.pdf"
    with pymupdf.open() as pdf:
        pdf.set_metadata({"title": "Synthetic fixture", "author": "Konkur tests"})
        page = pdf.new_page(width=300, height=400)
        page.insert_text((30, 60), "Page one: synthetic question text with enough characters.")
        page = pdf.new_page(width=300, height=400)
        page.insert_text((30, 60), "Page two: independent text and original document order.")
        page.set_rotation(90)
        page = pdf.new_page(width=300, height=400)
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 16, 16), False)
        pixmap.clear_with(200)
        page.insert_image(pymupdf.Rect(20, 20, 280, 380), stream=pixmap.tobytes("png"))
        pdf.save(path)
    return path
