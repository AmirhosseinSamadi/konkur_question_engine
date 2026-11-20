"""Optional real-Chrome acceptance checks, isolated from the user's review workspace.

Run with a separate environment containing playwright==1.56.0; see docs/review-studio.md.
No result from this script is a human content approval.
"""

import argparse
import hashlib
import json
import socket
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--python", type=Path, default=ROOT / ".venv/Scripts/python.exe")
    parser.add_argument(
        "--browser",
        type=Path,
        default=Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
    )
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    checks, errors, external_requests = [], [], []
    command = [
        str(args.python),
        "-m",
        "konkur.review",
        "--port",
        str(port),
        "--workspace",
        str(output / "TEST-ONLY-workspace"),
    ]
    with (output / "server.log").open("x", encoding="utf-8") as log:
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            stdout=log,
            stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            deadline = time.monotonic() + 30
            while True:
                try:
                    with opener.open(base + "/health", timeout=2) as response:
                        assert json.load(response)["questions"] == 115
                    break
                except OSError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Review test server did not start") from None
                    time.sleep(0.2)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=str(args.browser),
                    headless=True,
                    downloads_path=str(output / "browser-downloads"),
                )
                context = browser.new_context(viewport={"width": 1600, "height": 1050})
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on(
                    "request",
                    lambda request: external_requests.append(request.url)
                    if not request.url.startswith(base) and not request.url.startswith("data:")
                    else None,
                )
                page.goto(base)
                expect(page.locator("#question-title")).to_have_text("سؤال ۱")
                assert page.locator("html").get_attribute("dir") == "rtl"
                assert page.locator(".question-row").count() == 115
                page.wait_for_function("document.querySelector('#source-image').naturalWidth > 0")
                assert (
                    page.locator(".source-panel").bounding_box()["x"]
                    < page.locator(".editor-panel").bounding_box()["x"]
                )
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=output / "desktop.png", full_page=True)
                checks.append(
                    "115-question browser; Persian RTL; image-left/editor-right; "
                    "source image; no overflow"
                )

                decoded = page.evaluate("""async () => {
                  const {items} = await (await fetch('/api/studio/questions')).json();
                  let count = 0;
                  for (const item of items) {
                    const d = await (await fetch('/api/studio/questions/' + item.id)).json();
                    const response = await fetch('/assets/' + d.source_image);
                    if (!response.ok) throw Error('Missing image: ' + item.id);
                    const bitmap = await createImageBitmap(await response.blob());
                    if (!bitmap.width || !bitmap.height) throw Error('Invalid PNG: ' + item.id);
                    bitmap.close(); count++;
                  }
                  return count;
                }""")
                assert decoded == 115
                checks.append("All 115 source PNGs fetched and decoded by Chrome")

                page.locator("#flag-filter").check()
                expect(page.locator(".question-row")).to_have_count(18)
                page.locator('[data-id="ce-msc-1404-31"]').click()
                expect(page.locator("#question-title")).to_have_text("سؤال ۳۱")
                expect(page.locator("#flags")).to_be_visible()
                expect(page.locator("#answer")).to_have_value("۳")
                assert page.locator("#key_status").is_disabled()
                assert page.locator("#question-list").evaluate("""nav => {
                  const list = nav.getBoundingClientRect();
                  const row = nav.querySelector('.active').getBoundingClientRect();
                  return row.top >= list.top - 1 && row.bottom <= list.bottom + 1;
                }""")
                page.screenshot(path=output / "flagged-q31.png", full_page=True)
                page.locator("#flag-filter").uncheck()
                page.locator("#search").fill("greenhouse")
                expect(page.locator(".question-row")).to_have_count(1)
                page.locator('[data-id="ce-msc-1404-2"]').click()
                expect(page.locator("#question-title")).to_have_text("سؤال ۲")
                page.locator("#search").fill("")
                checks.append(
                    "Flag filtering (18), Q31 official answer/conflict, text search, navigation"
                )

                page.locator("#reviewer").fill("AUTOMATED BROWSER TEST — NOT HUMAN APPROVAL")
                initial = page.locator("#text").input_value()
                edited = initial + "\nBrowser acceptance draft"
                page.locator("#text").fill(edited)
                expect(page.locator("#save-status")).to_contain_text("ذخیره شد", timeout=15000)
                page.reload()
                expect(page.locator("#text")).to_have_value(edited)
                checks.append("Autosave and persistence after reload")

                # A failed network save must retain local edits and recover after a reload.
                page.route(
                    "**/api/studio/questions/ce-msc-1404-2",
                    lambda route: route.abort()
                    if route.request.method == "PUT"
                    else route.continue_(),
                )
                offline = edited + "\nLocal recovery check"
                page.locator("#text").fill(offline)
                expect(page.locator("#save-status")).to_contain_text("ناموفق", timeout=15000)
                page.reload()
                expect(page.locator("#recovery")).to_be_visible()
                expect(page.locator("#text")).to_have_value(edited)
                page.unroute("**/api/studio/questions/ce-msc-1404-2")
                page.locator("#restore").click()
                expect(page.locator("#text")).to_have_value(offline)
                page.locator("#save-draft").click()
                expect(page.locator("#save-status")).to_contain_text("ذخیره شد", timeout=15000)
                checks.append(
                    "Network failure retains local draft; explicit recovery restores and saves"
                )

                # Simulate another tab advancing the revision, then edit this stale view.
                remote = context.request.get(base + "/api/studio/questions/ce-msc-1404-2").json()
                remote_payload = {
                    k: remote[k]
                    for k in ["revision", "record", "reviewer_notes", "acknowledged_flags"]
                }
                remote_payload.update(reviewer="SECOND TEST TAB", status="draft")
                remote_payload["record"]["text"] += "\nSecond tab content"
                assert context.request.put(
                    base + "/api/studio/questions/ce-msc-1404-2",
                    data=remote_payload,
                    headers={"X-Review-Studio": "1"},
                ).ok
                local = offline + "\nStale tab content retained"
                page.locator("#text").fill(local)
                expect(page.locator("#conflict-panel")).to_be_visible(timeout=15000)
                expect(page.locator("#text")).to_have_value(local)
                page.locator("#compare-server").click()
                expect(page.locator("#conflict-server")).to_contain_text("Second tab content")
                page.locator("#rebase-local").click()
                page.locator("#save-draft").click()
                expect(page.locator("#save-status")).to_contain_text("ذخیره شد", timeout=15000)
                checks.append(
                    "Stale-tab conflict prevents overwrite; "
                    "explicit server comparison/rebase saves a new draft"
                )

                page.locator("#text").fill(
                    r"Browser math \(0<x<1,\quad x^2+1\) <script>window.BAD=true</script>"
                )
                page.locator('[data-tab="preview"]').click()
                page.wait_for_selector("#tab-preview mjx-container svg", timeout=20000)
                assert page.evaluate("window.BAD !== true")
                assert page.locator("#tab-preview script").count() == 0
                assert (
                    "0<x<1" in page.locator("#tab-preview").text_content()
                    or page.locator("#tab-preview mjx-container").count() > 0
                )
                page.screenshot(path=output / "math-preview.png", full_page=True)
                page.locator('[data-tab="edit"]').click()
                page.locator("#text").fill(local)
                page.locator("#save-draft").click()
                expect(page.locator("#save-status")).to_contain_text("ذخیره شد", timeout=15000)
                checks.append(
                    "Local MathJax SVG rendering with literal comparisons; script content inert"
                )

                page.locator("#needs-review").click()
                expect(page.locator("#review-status")).to_have_text("نیازمند بازبینی")
                page.locator("#verify").click()
                expect(page.locator("#review-status")).to_have_text("تأییدشده")
                page.locator('[data-tab="history"]').click()
                expect(page.locator(".history-item").first).to_contain_text("تأییدشده")
                checks.append(
                    "Draft/needs-review/verified transitions and persistent audit history "
                    "(TEST workspace only)"
                )

                page.locator("#export-open").click()
                page.locator("#export-run").click()
                expect(page.locator("#export-result a")).to_be_visible(timeout=60000)
                with page.expect_download() as download_event:
                    page.locator("#export-result a").click()
                download_event.value.save_as(output / "TEST-ONLY-reviewed-package.zip")
                downloaded = output / "TEST-ONLY-reviewed-package.zip"
                with zipfile.ZipFile(downloaded) as archive:
                    assert archive.testzip() is None
                    rows = json.loads(archive.read("exchange.import-ready.json"))
                    assert len(rows) == 1 and rows[0]["number"] == 2
                expected_zip = next((output / "TEST-ONLY-workspace/packages").glob("*.zip"))
                assert (
                    hashlib.sha256(downloaded.read_bytes()).hexdigest()
                    == hashlib.sha256(expected_zip.read_bytes()).hexdigest()
                )
                page.locator("#export-dialog .dialog-close").click()
                checks.append(
                    "Reviewed TEST record exported to current content contract; ZIP downloaded"
                )

                page.locator("#status-filter").select_option("verified")
                expect(page.locator(".question-row")).to_have_count(1)
                page.locator("#status-filter").select_option("all")
                page.keyboard.press("Alt+n")
                expect(page.locator("#question-title")).to_have_text("سؤال ۳")
                page.locator('[data-tab="edit"]').click()
                page.locator("#reviewer_notes").fill("Keyboard shortcut TEST draft")
                page.keyboard.press("Control+s")
                expect(page.locator("#save-status")).to_contain_text("ذخیره شد", timeout=15000)
                page.keyboard.press("Alt+ArrowRight")
                expect(page.locator("#question-title")).to_have_text("سؤال ۲")
                checks.append(
                    "Verified status filter, next-unreviewed and save/navigation keyboard shortcuts"
                )

                page.set_viewport_size({"width": 390, "height": 844})
                page.locator('[data-tab="edit"]').click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=output / "mobile.png", full_page=True)
                checks.append("390px mobile layout, RTL and no horizontal page overflow")

                process.terminate()
                process.wait(timeout=10)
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
                        with opener.open(base + "/health", timeout=2) as response:
                            assert json.load(response)["questions"] == 115
                        break
                    except OSError:
                        if process.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError("Restarted Studio did not become healthy") from None
                        time.sleep(0.2)
                page.reload()
                expect(page.locator("#text")).to_have_value(local)
                expect(page.locator("#review-status")).to_have_text("تأییدشده")
                checks.append(
                    "Actual server-process restart preserves saved content and verified status"
                )
                assert not errors, errors
                assert not external_requests, external_requests
                checks.append(
                    "No page JavaScript errors or external page requests "
                    "during offline-local operation"
                )
                browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            payload = {
                "checks_passed": len(checks),
                "checks": checks,
                "page_errors": errors,
                "external_page_requests": external_requests,
                "command": command,
                "test_workspace_only": True,
                "content_accuracy_verified": False,
                "browser_executable": str(args.browser),
            }
            with (output / "browser-results.json").open("x", encoding="utf-8") as target:
                json.dump(payload, target, ensure_ascii=False, indent=2)
            print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
