"""Exercise actual Q69 crops and canonical Reading drafts in an isolated Studio."""

import argparse
import hashlib
import json
import re
import socket
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BROWSER = (
    ROOT
    / ".cache/review-browser-binaries/chromium_headless_shell-1194/chrome-win/headless_shell.exe"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    command = [
        str(ROOT / ".venv/Scripts/python.exe"),
        "-m",
        "konkur.review",
        "--port",
        str(port),
        "--workspace",
        str(output / "TEST-ONLY-workspace"),
    ]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    checks, errors = [], []
    success = False
    with (output / "server.log").open("x", encoding="utf-8") as log:

        def start():
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                stdout=log,
                stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            deadline = time.monotonic() + 30
            while True:
                try:
                    opener.open(base + "/health", timeout=1).close()
                    return process
                except OSError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Studio did not start") from None
                    time.sleep(0.1)

        process = start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=str(BROWSER), headless=True)
                context = browser.new_context(viewport={"width": 1600, "height": 1050})
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base + "/#ce-msc-1404-69")
                expect(page.locator("#question-meta")).to_contain_text("ce-msc-1404-69")
                expect(page.locator(".question-row")).to_have_count(115)
                page.locator("#reviewer").fill("AUTOMATED BROWSER FIXTURE — NOT APPROVAL")
                page.locator("#crop-open").click()
                expect(page.locator("#crop-dialog")).to_be_visible()
                page.wait_for_function("document.getElementById('crop-canvas').width===1375")
                box = page.locator("#crop-canvas").bounding_box()

                def pixel(x, y):
                    return box["x"] + x / 1375 * box["width"], box["y"] + y / 607 * box["height"]

                page.mouse.move(*pixel(24, 136))
                page.mouse.down()
                page.mouse.move(*pixel(590, 566), steps=10)
                page.mouse.up()
                for key, value in [("x", 24), ("y", 136), ("width", 566), ("height", 430)]:
                    page.locator("#crop-" + key).fill(str(value))
                page.locator("#crop-alt").fill("درخت جستجوی سؤال ۶۹")
                page.locator("#crop-figure-confirm").check()
                page.screenshot(path=output / "q69-crop-editor.png", full_page=True)
                page.locator("#crop-save").click()
                expect(page.locator("#crop-dialog")).not_to_be_visible()
                expect(page.locator("#text")).to_have_value(re.compile(r"\{\{img:0\}\}"))
                with page.expect_response(
                    lambda response: response.request.method == "PUT"
                    and "/questions/ce-msc-1404-69" in response.url
                ):
                    page.locator("#save-draft").click()
                expect(page.locator("#save-status")).to_contain_text("ذخیره شد")
                checks.append(
                    "Visual pointer crop, numeric adjustment, preview, "
                    "Persian alt and draft statement insertion"
                )
                page.locator('[data-tab="preview"]').click()
                image = page.locator('#tab-preview img[data-placeholder="0"]')
                expect(image).to_be_visible()
                image.evaluate("img=>img.decode()")
                assert image.evaluate("img=>img.naturalWidth") == 566
                assert (
                    image.bounding_box()["y"]
                    < page.locator(".preview-option").first.bounding_box()["y"]
                )
                assert page.locator("#tab-preview img").count() == 1
                assert page.locator(".preview-option").count() == 4
                assert (
                    page.locator(".preview-option").last.bounding_box()["y"]
                    < page.locator(".editor-footer").bounding_box()["y"]
                )
                page.screenshot(path=output / "q69-desktop.png", full_page=True)
                page.locator("#tab-preview").screenshot(path=output / "q69-desktop-preview.png")
                asset = context.request.get(base + "/api/studio/content/ce-msc-1404-69").json()[
                    "assets"
                ][0]
                assert asset["source_rect_pixels"] == [24, 136, 566, 430]
                checks.append(
                    "Actual Q69 tree appears once between statement and options; "
                    "source reference retained"
                )
                page.reload()
                expect(page.locator("#text")).to_have_value(re.compile(r"\{\{img:0\}\}"))
                page.locator('[data-tab="preview"]').click()
                expect(page.locator('#tab-preview img[data-placeholder="0"]')).to_be_visible()
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.screenshot(path=output / "q69-mobile.png", full_page=True)
                page.locator("#tab-preview").screenshot(path=output / "q69-mobile-preview.png")
                checks.append(
                    "Crop/placeholder persist across reload; 390px Q69 preview has no page overflow"
                )

                page.set_viewport_size({"width": 1600, "height": 1050})
                page.goto(base + "/?reading=11#ce-msc-1404-11")
                expect(page.locator("#question-meta")).to_contain_text("ce-msc-1404-11")
                page.locator("#content-tools").evaluate("element=>element.open=true")
                expect(page.locator("#passage-heading")).to_contain_text("11، 12، 13، 14، 15")
                text = (ROOT / "examples/review/1404-reading-1.draft.html").read_text(
                    encoding="utf-8"
                )
                page.locator("#passage-text").fill(text)
                page.locator("#passage-notes").fill(
                    "Manual draft from page_03 scan; NOT independently verified"
                )
                page.locator("#next").click()
                expect(page.locator("#question-meta")).to_contain_text("ce-msc-1404-11")
                checks.append("Unsaved canonical passage blocks navigation and retains local input")
                page.locator("#passage-save").click()
                expect(page.locator("#passage-status")).to_contain_text("ذخیره شد")
                group = context.request.get(
                    base + "/api/studio/passages/1404-reading-passage-1"
                ).json()
                assert group["text"] == text and group["status"] == "draft"
                assert group["source_images"] == [
                    "source_images/pages/page_03.png",
                    "source_images/pages/page_04.png",
                ]
                for number in range(11, 16):
                    content = context.request.get(
                        base + f"/api/studio/content/ce-msc-1404-{number}"
                    ).json()
                    assert content["contract_record"]["passage"] == text
                    assert content["contract_record"]["lang"] == "english"
                assert (
                    context.request.get(
                        base + "/api/studio/passages/1404-reading-passage-2"
                    ).json()["text"]
                    is None
                )
                checks.append(
                    "One draft passage save projects byte-identical text to Q11–15 "
                    "and does not touch Q16–20"
                )
                page.locator('[data-tab="preview"]').click()
                expect(page.locator("#tab-preview")).to_contain_text("The emergence of computers")
                assert page.locator("#tab-preview img").count() == 2
                expect(page.locator(".passage-source-fallback summary")).to_be_visible()
                assert page.locator("#tab-preview u").count() >= 3
                assert (
                    page.locator("#tab-preview .preview-content").first.get_attribute("dir")
                    == "ltr"
                )
                page.screenshot(path=output / "reading11-desktop.png", full_page=True)
                page.locator("#tab-preview").screenshot(
                    path=output / "reading11-desktop-preview.png"
                )
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.screenshot(path=output / "reading11-mobile.png", full_page=True)
                page.locator("#tab-preview").screenshot(
                    path=output / "reading11-mobile-preview.png"
                )
                checks.append(
                    "Reading paragraphs/emphasis/underlines render LTR on desktop/mobile "
                    "with unverified source-page fallback available for comparison"
                )

                for passage_number, first_number, excerpt in (
                    (2, 16, "The first “computers”"),
                    (3, 21, "Quantum computation is a field"),
                ):
                    page.set_viewport_size({"width": 1600, "height": 1050})
                    page.goto(base + f"/?reading={first_number}#ce-msc-1404-{first_number}")
                    expect(page.locator("#question-meta")).to_contain_text(
                        f"ce-msc-1404-{first_number}"
                    )
                    page.locator("#content-tools").evaluate("element=>element.open=true")
                    draft = (
                        ROOT / f"examples/review/1404-reading-{passage_number}.draft.html"
                    ).read_text(encoding="utf-8")
                    page.locator("#passage-text").fill(draft)
                    page.locator("#passage-notes").fill(
                        "AUTOMATED TEST SAVE — NOT INDEPENDENT REVIEW"
                    )
                    page.locator("#passage-save").click()
                    expect(page.locator("#passage-status")).to_contain_text("ذخیره شد")
                    page.reload()
                    page.locator("#content-tools").evaluate("element=>element.open=true")
                    expect(page.locator("#passage-text")).to_have_value(draft)
                    page.locator('[data-tab="preview"]').click()
                    expect(page.locator("#tab-preview")).to_contain_text(excerpt)
                    assert (
                        page.locator("#tab-preview .preview-content").first.get_attribute("dir")
                        == "ltr"
                    )
                    expect(page.locator(".passage-source-fallback summary")).to_be_visible()
                    assert page.locator(".passage-source-fallback img").count() == 2
                    if passage_number == 2:
                        expect(
                            page.locator("#tab-preview u").filter(has_text="required")
                        ).to_be_visible()
                    else:
                        for marker in ("[1]", "[2]", "[3]", "[4]"):
                            expect(page.locator("#tab-preview")).to_contain_text(marker)
                    page.locator(".passage-source-fallback summary").click()
                    for image in page.locator(".passage-source-fallback img").all():
                        expect(image).to_be_visible()
                        image.evaluate("img=>img.decode()")
                    page.locator(".passage-source-fallback summary").click()
                    for width, height, name in ((1600, 1050, "desktop"), (390, 844, "mobile")):
                        page.set_viewport_size({"width": width, "height": height})
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                        page.locator("#tab-preview").screenshot(
                            path=output / f"q{first_number}-{name}-preview.png"
                        )
                    for number in range(first_number, first_number + 5):
                        current = context.request.get(
                            base + f"/api/studio/content/ce-msc-1404-{number}"
                        ).json()
                        assert current["contract_record"]["passage"].encode() == draft.encode()
                        assert current["contract_record"]["lang"] == "english"
                        assert current["passage"]["status"] == "draft"
                    checks.append(
                        f"Passage {passage_number}: UI save/reload, five identical English drafts, "
                        "desktop/mobile LTR and expandable immutable page fallback"
                    )

                page.locator("#export-open").click()
                page.locator("#export-mode").select_option("draft")
                page.locator("#export-run").click()
                expect(page.locator("#export-result a")).to_be_visible(timeout=60000)
                with page.expect_download() as downloaded:
                    page.locator("#export-result a").click()
                package = output / "TEST-ONLY-content-package.zip"
                downloaded.value.save_as(package)
                with zipfile.ZipFile(package) as archive:
                    assert archive.testzip() is None
                    rows = json.loads(archive.read("questions.json"))
                    report = json.loads(archive.read("validation.json"))
                    assert (
                        report["valid"]
                        and len(rows) == 115
                        and len(report["d12_requires_draft"]) == 115
                    )
                    assert all(
                        row["authored"] is False and isinstance(row["answer"], list) for row in rows
                    )
                    assert {row["passage"] for row in rows if 11 <= row["number"] <= 15} == {text}
                    for number, first_number in ((2, 16), (3, 21)):
                        draft = (
                            ROOT / f"examples/review/1404-reading-{number}.draft.html"
                        ).read_text(encoding="utf-8")
                        assert {
                            row["passage"].encode()
                            for row in rows
                            if first_number <= row["number"] < first_number + 5
                        } == {draft.encode()}
                    tree = next(row for row in rows if row["number"] == 69)
                    assert tree["answer"] == [1] and tree["text"].count("{{img:0}}") == 1
                    assert archive.read("images/" + tree["images"][0]).startswith(b"\x89PNG")
                    assert next(row for row in rows if row["number"] == 31)["answer"] == [3]
                    assert all(row["explanation"] is None for row in rows)
                    assert (
                        json.loads(archive.read("import-policy.json"))["publication_status"]
                        == "draft"
                    )
                expected = next((output / "TEST-ONLY-workspace/packages").glob("*.zip"))
                assert (
                    hashlib.sha256(package.read_bytes()).digest()
                    == hashlib.sha256(expected.read_bytes()).digest()
                )
                checks.append(
                    "Browser downloads valid 115-question standard package with "
                    "array keys, Q69 PNG and D-12 draft policy"
                )
                page.locator("#export-dialog .dialog-close").click()
                process.terminate()
                process.wait(timeout=10)
                process = start()
                page.reload()
                page.locator("#content-tools").evaluate("element=>element.open=true")
                expect(page.locator("#passage-text")).to_have_value(
                    (ROOT / "examples/review/1404-reading-3.draft.html").read_text(encoding="utf-8")
                )
                current = context.request.get(base + "/api/studio/content/ce-msc-1404-69").json()
                assert (
                    len(current["assets"]) == 1
                    and current["assets"][0]["sha256"] == asset["sha256"]
                )
                assert current["needs_review"] is True
                checks.append(
                    "Actual server restart preserves crop, canonical passage, "
                    "provenance and unapproved status"
                )
                # Explicit approval exists only in this disposable automated workspace.
                group = context.request.get(
                    base + "/api/studio/passages/1404-reading-passage-3"
                ).json()
                response = context.request.put(
                    base + "/api/studio/passages/1404-reading-passage-3",
                    headers={"X-Review-Studio": "1"},
                    data={
                        "revision": group["revision"],
                        "text": group["text"],
                        "reviewer": "AUTOMATED VERIFIED-STATE FIXTURE — NOT REAL APPROVAL",
                        "status": "verified",
                        "notes": "Disposable test only",
                    },
                )
                assert response.status == 200

                def with_figure(route):
                    response = route.fetch()
                    value = response.json()
                    value["record"]["ctx"] += (
                        '<svg viewBox="0 0 100 50"><text x="1" y="20">TEST FIGURE</text>'
                        '<script>throw Error("unsafe")</script></svg>'
                    )
                    route.fulfill(response=response, json=value)

                page.route("**/api/studio/questions/ce-msc-1404-21", with_figure)
                page.reload()
                expect(page.locator("#question-meta")).to_contain_text("ce-msc-1404-21")
                page.locator('[data-tab="preview"]').click()
                expect(page.locator("#tab-preview")).to_contain_text("TEST FIGURE")
                assert page.locator("#tab-preview img").count() == 0
                assert page.locator("#tab-preview svg").count() == 1
                assert page.locator("#tab-preview svg script").count() == 0
                assert page.locator("#contexts img").count() == 2
                assert page.evaluate(
                    r"""() => {
                      const pane = document.createElement('div');
                      const ref = 'books/1404/page_05.png';
                      const image = `<img src="${ref}">`;
                      const context = {record: {images: [ref]}, seenImages: new Set()};
                      KonkurPreview.contextImages(
                        `<object>${image}</object><pre>${image}</pre>\\(${image}\\)` +
                        '<svg><text x="1" y="1">Figure</text></svg>', pane, context, ['content']);
                      return pane.querySelectorAll('img').length === 0 &&
                        pane.querySelectorAll('svg').length === 1;
                    }"""
                )
                checks.append(
                    "Disposable verified-state fixture hides full-page preview fallback, "
                    "retains source-panel pages and genuine sanitized context figure"
                )
                assert not errors, errors
                success = True
                browser.close()
        finally:
            process.terminate()
            process.wait(timeout=10)
            result = {
                "status": "PASS" if success else "FAIL",
                "checks_passed": len(checks),
                "checks": checks,
                "page_errors": errors,
                "test_workspace_only": True,
                "manual_passage_is_unverified_draft": True,
            }
            with (output / "browser-results.json").open("x", encoding="utf-8") as stream:
                json.dump(result, stream, ensure_ascii=False, indent=2)
            print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
