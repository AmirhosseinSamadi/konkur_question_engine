import pytest

from gemini_eval import config


@pytest.fixture(autouse=True)
def isolate_local_credentials(monkeypatch, tmp_path):
    # Unit tests must never open the real repository credential file.
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / ".env")
    # Register an undo even when the original process had no key at all.
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.delenv("GEMINI_API_KEY")
