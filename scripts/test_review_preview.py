"""Read-only real-browser preview regression checks and screenshots.

Uses the separate Playwright environment documented in docs/review-studio.md.
Never saves reviews or changes the handoff. Code/content-image cases are synthetic fixtures.
"""

import argparse
import json
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BROWSER = ROOT / (
    ".cache/review-browser-binaries/chromium_headless_shell-1194/chrome-win/headless_shell.exe"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--browser", type=Path, default=DEFAULT_BROWSER)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    checks, errors, mutations, external = [], [], [], []
    success = False
    command = [
        str(ROOT / ".venv/Scripts/python.exe"),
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
                    opener.open(base + "/health", timeout=1).close()
                    break
                except OSError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Isolated preview server failed to start") from None
                    time.sleep(0.1)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=str(args.browser), headless=True
                )
                context = browser.new_context(viewport={"width": 1600, "height": 1050})
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on(
                    "request",
                    lambda request: external.append(request.url)
                    if not request.url.startswith(base) and not request.url.startswith("data:")
                    else None,
                )

                def read_only(route):
                    if route.request.method != "GET":
                        mutations.append(route.request.url)
                        route.abort()
                    else:
                        route.continue_()

                page.route("**/api/studio/**", read_only)
                metrics = []
                for width in (1600, 390):
                    page.set_viewport_size(
                        {"width": width, "height": 1050 if width == 1600 else 844}
                    )
                    for number in (112, 31, 79, 43, 11, 2):
                        page.goto(base + f"/?capture={width}-{number}#ce-msc-1404-{number}")
                        expect(page.locator("#question-title")).to_contain_text("سؤال")
                        expect(page.locator("#question-meta")).to_contain_text(
                            f"ce-msc-1404-{number}"
                        )
                        page.locator('[data-tab="preview"]').click()
                        expect(page.locator("#tab-preview .preview-content").first).to_be_visible()
                        page.wait_for_function("""() => {
                          const nodes = document.querySelectorAll('#tab-preview .preview-math');
                          return [...nodes].every(el => el.querySelector('mjx-container'));
                        }""")
                        page.locator("#source-image").evaluate("img => img.decode()")
                        page.locator("#tab-preview img").evaluate_all(
                            "images => Promise.all(images.map(img => img.decode()))"
                        )
                        assert page.locator('#tab-preview [data-mml-node="merror"]').count() == 0
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        assert page.locator("#source-image").evaluate(
                            "image => image.naturalWidth > 0"
                        )
                        item = page.locator("#tab-preview").evaluate("""pane => ({
                          imageRoles:[...pane.querySelectorAll('img')].map(img=>img.dataset.imageRole),
                          proseDirections:[...pane.querySelectorAll('.preview-content')].map(n=>n.dir),
                          allMathLTR:[...pane.querySelectorAll('.preview-math')].every(n=>getComputedStyle(n).direction==='ltr'),
                          dependencies:[...pane.querySelectorAll('.preview-dependencies')].map(n=>JSON.parse(n.dataset.sourceLines))
                        })""")
                        assert item["allMathLTR"]
                        if number == 112:
                            assert item["proseDirections"] == ["rtl"] * 5
                            assert item["imageRoles"] == []
                            assert item["dependencies"] == [
                                [r"\(A\to BCD\)", r"\(BC\to DE\)", r"\(B\to D\)", r"\(D\to A\)"]
                            ]
                            positions = page.locator(
                                '.preview-dependencies [data-c="2192"]'
                            ).evaluate_all(
                                "nodes=>nodes.map(n=>({x:n.getBoundingClientRect().x,y:n.getBoundingClientRect().y}))"
                            )
                            assert len(positions) == 4
                            assert (
                                max(p["x"] for p in positions) - min(p["x"] for p in positions) < 2
                            )
                            assert all(positions[i]["y"] < positions[i + 1]["y"] for i in range(3))
                            assert page.locator(".preview-source-link").count() == 1
                        if number == 43:
                            assert not item["imageRoles"]
                            assert page.locator(".preview-source-link").count() == 1
                        if number == 11:
                            assert item["imageRoles"] == ["shared_passage", "shared_passage"]
                            assert item["proseDirections"][1] == "ltr"
                        if number == 2:
                            assert item["proseDirections"] == ["ltr"] * 5
                        suffix = "desktop" if width == 1600 else "mobile"
                        page.screenshot(path=output / f"q{number}-{suffix}.png", full_page=True)
                        page.locator("#tab-preview").screenshot(
                            path=output / f"q{number}-{suffix}-preview.png"
                        )
                        item.update(question=number, width=width)
                        metrics.append(item)
                        checks.append(
                            f"Q{number} at {width}px: source retained; "
                            "direction/math/images and no page overflow"
                        )

                fixture_results = page.evaluate(
                    (ROOT / "tests/browser/preview-fixtures.js").read_text(encoding="utf-8")
                )
                checks.extend(fixture_results)
                page.locator("#preview-test-fixtures").screenshot(
                    path=output / "synthetic-code-and-safety-fixtures.png"
                )
                assert not errors, errors
                assert not mutations, mutations
                assert not external, external
                with (output / "page-metrics.json").open("x", encoding="utf-8") as target:
                    json.dump(metrics, target, ensure_ascii=False, indent=2)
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
                "mutation_requests": mutations,
                "external_requests": external,
                "code_fixture_is_synthetic": True,
            }
            with (output / "browser-results.json").open("x", encoding="utf-8") as target:
                json.dump(result, target, ensure_ascii=False, indent=2)
            print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
