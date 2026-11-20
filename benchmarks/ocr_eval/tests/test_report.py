from ocr_eval.common import write_json
from ocr_eval.report import generate_report
from PIL import Image


def test_report_groups_same_page_and_escapes_untrusted_ocr_text(tmp_path):
    image = tmp_path / "synthetic.png"
    Image.new("RGB", (30, 40), "white").save(image)
    paths = []
    for engine in ("synthetic_a", "synthetic_b"):
        directory = tmp_path / engine
        directory.mkdir()
        result = {
            "sample": {"page_number": 3, "dpi": 300, "image_path": str(image)},
            "status": "completed",
            "text": "<script>untrusted</script>",
            "regions": [
                {"reading_order": 0, "confidence": None, "text": "<script>untrusted</script>"}
            ],
            "resources": {"process_wall_seconds": 1, "peak_process_tree_rss_bytes": 1024},
            "output_directory": str(directory),
        }
        path = directory / "summary.json"
        write_json(
            path,
            {
                "engine": engine,
                "results": [result],
                "manifest": {"source": {"sha256": "synthetic_fixture"}},
            },
        )
        paths.append(path)
    generate_report(paths, tmp_path / "comparison")
    content = (tmp_path / "comparison/comparison.html").read_text(encoding="utf-8")
    assert content.count("<h2>PDF page 3</h2>") == 1
    assert "<script>" not in content
    assert "&lt;script&gt;" in content
    assert "synthetic_a" in content and "synthetic_b" in content
