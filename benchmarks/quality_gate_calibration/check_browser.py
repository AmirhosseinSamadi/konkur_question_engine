"""Local-file UI smoke checks. All entered labels are synthetic and never calibration data."""

import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "data/benchmarks/1405-phase3d2g-20261118/review-workspace"


def loaded_images(page):
    # Avoid Playwright's string-eval polling, which the strict file CSP rejects.
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if page.evaluate("() => [...document.images].every(i=>i.complete && i.naturalWidth>0)"):
            return
        page.wait_for_timeout(50)
    raise AssertionError("An original image did not load")


def main():
    print("Starting local-only browser smoke check", flush=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    checks, errors, external = [], [], []
    with sync_playwright() as p:
        print("Browser driver ready", flush=True)
        browser = p.chromium.launch(
            executable_path=str(
                ROOT
                / ".cache/review-browser-binaries/chromium_headless_shell-1194"
                / "chrome-win/headless_shell.exe"
            ),
            headless=True,
            timeout=15000,
            args=["--disable-background-networking", "--disable-component-update"],
        )
        print("Local browser launched", flush=True)
        context = browser.new_context(viewport={"width": 1500, "height": 1050})

        def route_request(route):
            if route.request.url.startswith(("http:", "https:", "ws:", "wss:")):
                external.append(route.request.url.split(":")[0])
                route.abort()
            else:
                route.continue_()

        context.route("**/*", route_request)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto((WORKSPACE / "index.html").as_uri())
        print("Local review page opened", flush=True)
        expect(page.locator("#case-list button")).to_have_count(28)
        expect(page.locator("#case-title")).to_contain_text("U01")
        loaded_images(page)
        assert page.evaluate("state.labels.every(v=>!v.verified && v.verdict===null)")
        checks.append("Initial labels empty; all 28 cases displayed; images decoded locally")
        page.screenshot(path=str(out / "desktop-unflagged.png"), full_page=True)

        page.locator('[data-case-id="W01"]').click()
        expect(page.locator("#rule")).to_contain_text("INTERNAL_REPRESENTATION_CONFLICT")
        assert page.locator("#fields").text_content().find("\\lambda") >= 0
        loaded_images(page)
        page.screenshot(path=str(out / "desktop-warning.png"), full_page=True)
        checks.append("Original conflicting readings and source images displayed unchanged")

        page.locator("#verdict").select_option("confirmed_error")
        page.locator("#impact").select_option("critical")
        page.locator("#notes").fill("SYNTHETIC UI TEST ONLY — not a human source label")
        page.locator("#error-id").fill("synthetic-test-only")
        page.locator("#verified").check()
        page.locator('#review-form button[type="submit"]').click()
        assert page.evaluate("!label().verified")
        checks.append("Cannot verify without reviewer/source attestations")
        page.locator("#reviewer").fill("SYNTHETIC TEST — NOT GROUND TRUTH")
        page.locator("#source-checked").check()
        page.locator("#independent").check()
        page.locator("#verified").check()
        page.locator('#review-form button[type="submit"]').click()
        assert page.evaluate("label().verified")
        page.reload()
        page.locator('[data-case-id="W01"]').click()
        assert page.evaluate("label().verified && state.history.length>0")
        checks.append("Explicit synthetic verification, local persistence and history work")
        page.locator("#notes").fill("SYNTHETIC edit invalidates earlier verification")
        assert page.evaluate("!label().verified && state.history.some(e=>e.previous?.verified)")
        checks.append("Editing revokes verification and retains previous attestation")

        with page.expect_download() as event:
            page.locator("#export").click()
        download = event.value
        exported = json.loads(Path(download.path()).read_text(encoding="utf-8"))
        assert exported["dataset_id"] == page.evaluate("data.dataset_id")
        assert exported["history"] and not any(v["verified"] for v in exported["labels"])
        assert download.suggested_filename.startswith("quality-gate-labels-")
        # Do not save synthetic labels into the human workspace.
        before = page.evaluate("JSON.stringify(state.labels)")
        bad = dict(exported, dataset_id="another-dataset")
        page.locator("#import").set_input_files(
            {
                "name": "synthetic-wrong-dataset.json",
                "mimeType": "application/json",
                "buffer": json.dumps(bad).encode(),
            }
        )
        expect(page.locator("#message")).to_contain_text("متعلق")
        assert page.evaluate("JSON.stringify(state.labels)") == before
        page.locator("#import").set_input_files(
            {
                "name": "synthetic-test-only.json",
                "mimeType": "application/json",
                "buffer": json.dumps(exported).encode(),
            }
        )
        expect(page.locator("#message")).to_contain_text("بارگذاری")
        assert page.evaluate("state.history.at(-1).action==='import_previous_session'")
        checks.append(
            "Time-stamped export, safe import/resume, mismatch refusal and history retention"
        )

        page.evaluate("state=blank(); localStorage.clear(); active='U01'; render();")
        page.locator("#reviewer").fill("")
        page.set_viewport_size({"width": 390, "height": 844})
        loaded_images(page)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
        page.screenshot(path=str(out / "mobile-unflagged.png"), full_page=True)
        for case in page.evaluate("data.cases.map(c=>c.id)"):
            page.locator(f'[data-case-id="{case}"]').click()
            loaded_images(page)
        checks.append("All case images load; 390px layout has no horizontal page overflow")
        assert not errors, errors
        assert not external, external
        context.close()
        browser.close()
    summary = {
        "checks": checks,
        "page_errors": errors,
        "external_requests": external,
        "live_API_requests": 0,
        "synthetic_labels_only": True,
        "synthetic_labels_saved_in_human_workspace": False,
        "desktop": [1500, 1050],
        "mobile": [390, 844],
    }
    with (out / "results.json").open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, ensure_ascii=False, indent=2)
    print(json.dumps({"browser_checks_passed": len(checks), "API_requests": 0}))


if __name__ == "__main__":
    main()
