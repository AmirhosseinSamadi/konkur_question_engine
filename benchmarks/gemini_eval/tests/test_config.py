import os

import pytest

from gemini_eval import config


@pytest.mark.parametrize("existing", ["already-set-fixture", "", "   "])
def test_process_entry_is_preserved_without_reading_file(monkeypatch, existing):
    monkeypatch.setenv("GEMINI_API_KEY", existing)

    def forbidden(*args, **kwargs):
        pytest.fail("Existing process entry must prevent dotenv reads")

    monkeypatch.setattr(config, "dotenv_values", forbidden)
    assert config.configure_api_key() == bool(existing.strip())
    assert os.environ["GEMINI_API_KEY"] == existing


@pytest.mark.parametrize("bom", ["", "\ufeff"])
def test_dotenv_fallback_loads_only_key_without_interpolation(monkeypatch, tmp_path, bom):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("UNRELATED_DOTENV_FIXTURE", raising=False)
    monkeypatch.setenv("EXPANSION_FIXTURE", "must-not-expand")
    path = tmp_path / ".env"
    text = bom + (
        'GEMINI_API_KEY="literal-${EXPANSION_FIXTURE}-fixture"\n'
        "UNRELATED_DOTENV_FIXTURE=do-not-load\n"
    )
    path.write_text(text, encoding="utf-8")
    assert config.configure_api_key()
    assert os.environ["GEMINI_API_KEY"] == "literal-${EXPANSION_FIXTURE}-fixture"
    assert "UNRELATED_DOTENV_FIXTURE" not in os.environ
    assert path.read_text(encoding="utf-8") == text


@pytest.mark.parametrize("text", [None, "OTHER_FIXTURE=value\n", "GEMINI_API_KEY=\n"])
def test_missing_or_empty_key_reports_only_missing(monkeypatch, tmp_path, capsys, text):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    if text is not None:
        (tmp_path / ".env").write_text(text, encoding="utf-8")
    assert config.main() == 0
    assert capsys.readouterr() == ("missing\n", "")


def test_verification_only_reports_status_without_sdk_or_artifacts(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / ".env").write_text("GEMINI_API_KEY=synthetic-config-fixture\n", encoding="utf-8")
    before = set(tmp_path.iterdir())
    assert config.main() == 0
    assert capsys.readouterr() == ("configured\n", "")
    assert set(tmp_path.iterdir()) == before


def test_parse_error_does_not_emit_file_content(monkeypatch, tmp_path, caplog, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / ".env").write_text('broken "synthetic-fixture\n', encoding="utf-8")
    config.main()
    assert capsys.readouterr() == ("missing\n", "")
    assert not caplog.text


def test_no_upward_search_or_current_directory_loading(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    (unrelated / ".env").write_text("GEMINI_API_KEY=wrong-location-fixture\n", encoding="utf-8")
    monkeypatch.chdir(unrelated)
    assert not config.configure_api_key()


def test_invalid_encoding_is_silent_missing(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / ".env").write_bytes(b"GEMINI_API_KEY=\xff")
    config.main()
    assert capsys.readouterr() == ("missing\n", "")
