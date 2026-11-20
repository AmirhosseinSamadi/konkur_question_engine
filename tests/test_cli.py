import json

from konkur.cli import main


def test_cli_success_duplicate_and_failure(
    db_engine, metadata, sample_pdf, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("DATABASE_URL", db_engine.url.render_as_string(hide_password=False))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "cli-storage"))
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(metadata.model_dump_json(), encoding="utf-8")
    arguments = ["ingest", str(sample_pdf), "--metadata", str(metadata_path)]
    assert main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "completed"
    assert main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "skipped"
    assert main(["ingest", str(tmp_path / "missing.pdf"), "--metadata", str(metadata_path)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "failed"
    metadata_path.write_text("{}", encoding="utf-8")
    assert main(arguments) == 1
    rejection = json.loads(capsys.readouterr().out)
    assert rejection["diagnostics"][0]["code"] == "request_rejected"
    assert (tmp_path / "cli-storage" / "rejected").is_dir()


def test_duplicate_failed_extraction_exits_nonzero(
    db_engine, metadata, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("DATABASE_URL", db_engine.url.render_as_string(hide_password=False))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "cli-storage"))
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(metadata.model_dump_json(), encoding="utf-8")
    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"not a PDF")
    arguments = ["ingest", str(corrupt), "--metadata", str(metadata_path)]
    assert main(arguments) == 1
    capsys.readouterr()
    assert main(arguments) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "skipped"
    assert report["previous_extraction"]["status"] == "failed"


def test_invalid_settings_are_journaled(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "invalid-config"))
    monkeypatch.setenv("PREVIEW_DPI", "0")
    assert main(["ingest", "unused.pdf", "--metadata", "unused.json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "failed"
    assert "preview_dpi" in report["diagnostics"][0]["message"]
    assert (tmp_path / "invalid-config" / "rejected").is_dir()
