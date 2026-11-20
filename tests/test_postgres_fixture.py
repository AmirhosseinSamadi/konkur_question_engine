"""Offline checks of test-resource cleanup; no PostgreSQL server is contacted."""

from contextlib import contextmanager

import pytest

from tests import conftest


def test_postgres_fixture_cleans_its_schema_when_migration_fails(tmp_path, monkeypatch):
    statements = []
    disposed = []

    class FakeConnection:
        def execute(self, statement):
            statements.append(str(statement))

    class FakeEngine:
        @contextmanager
        def begin(self):
            yield FakeConnection()

        def dispose(self):
            disposed.append(True)

    def broken_upgrade(*_args):
        raise RuntimeError("synthetic migration setup failure")

    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg://unused/unused")
    monkeypatch.setattr(conftest, "make_engine", lambda _url: FakeEngine())
    monkeypatch.setattr(conftest.command, "upgrade", broken_upgrade)
    with pytest.raises(RuntimeError, match="synthetic migration setup failure"):
        next(conftest.db_engine.__wrapped__(tmp_path))
    assert len(statements) == 2
    schema = statements[0].split('"')[1]
    assert statements == [f'CREATE SCHEMA "{schema}"', f'DROP SCHEMA "{schema}" CASCADE']
    assert disposed == [True]
