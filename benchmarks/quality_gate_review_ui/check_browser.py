"""Offline UI/rendering and legacy annotation compatibility checks, synthetic labels only."""

import argparse
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "benchmarks/quality_gate_calibration"))
from prepare import validate_labels  # noqa: E402


def ready(page):
    page.evaluate("async () => {await ScientificPreview.ready();}")
    end = time.monotonic() + 8
    while time.monotonic() < end:
        if page.evaluate("() => [...document.images].every(i=>i.complete && i.naturalWidth>0)"):
            return
        page.wait_for_timeout(30)
    raise AssertionError("Source/content image failed to load")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    workspace, out = args.workspace.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    checks, errors, external = [], [], []
    dataset = json.loads((workspace / "review-dataset.json").read_text("utf8"))
    template = json.loads((workspace / "labels.template.json").read_text("utf8"))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=str(
                ROOT
                / ".cache/review-browser-binaries/chromium_headless_shell-1194"
                / "chrome-win/headless_shell.exe"
            ),
            headless=True,
            timeout=15000,
            args=["--disable-background-networking", "--disable-component-update"],
        )
        ctx = browser.new_context(viewport={"width": 1600, "height": 1050})

        def route(r):
            if r.request.url.startswith(("http:", "https:", "ws:", "wss:")):
                external.append(r.request.url.split(":")[0])
                r.abort()
            else:
                r.continue_()

        ctx.route("**/*", route)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())  # deliberate reload of autosaved synthetic drafts
        page.goto((workspace / "index.html").as_uri())
        ready(page)
        expect(page.locator("#case-list button")).to_have_count(28)
        assert page.evaluate("data.dataset_id") == dataset["dataset_id"]
        assert page.locator(".math-expression mjx-container svg").count() >= 5
        assert page.locator("#question-preview .alternative").count() == 0
        assert page.locator(".math-expression mjx-assistive-mml").evaluate_all(
            "xs=>xs.every(x=>getComputedStyle(x).clip==='rect(1px, 1px, 1px, 1px)')"
        )
        assert page.locator(".option-slot").evaluate_all(
            "xs=>xs.map(x=>Number(x.dataset.slot))"
        ) == [1, 2, 3, 4]
        assert page.evaluate("state.labels.every(v=>!v.verified && v.verdict===null)")
        page.screenshot(path=str(out / "desktop-q37.png"), full_page=True)
        checks.append(
            "Q37 readable piecewise function/four ordered options; duplicate formula not repeated"
        )

        page.locator('[data-case-id="W01"]').click()
        ready(page)
        expect(page.locator("#warning-title")).to_contain_text("ناسازگار")
        assert page.locator(".alternative[open] .math-expression svg").count() >= 1
        assert page.locator(".options-list .alternative[open]").count() == 0
        assert page.locator(".is-target").count() >= 2
        latex = page.locator(".math-expression").evaluate_all(
            "xs=>xs.map(x=>x.dataset.originalLatex)"
        )
        assert any("\\lambda" in x for x in latex) and any("\\frac{8}" in x for x in latex)
        page.screenshot(path=str(out / "desktop-q28-conflict.png"), full_page=True)
        checks.append(
            "Conflicting primary/secondary expressions rendered/highlighted; no substitution"
        )
        page.locator("#zoom-in").click()
        assert page.locator("#zoom").input_value() == "120"
        assert page.locator("#source-image").evaluate("x=>x.style.width") == "120%"
        page.locator("#zoom-reset").click()
        checks.append("Source-image inline zoom and reset, original asset links retained")
        page.locator('[data-case-id="W02"]').click()
        ready(page)
        assert page.locator(".render-fallback").count() >= 1
        assert "\\f" in page.locator(".raw-expression").first.text_content()
        expect(page.locator("#technical")).not_to_have_attribute("open", "")
        page.locator("#technical summary").click()
        assert "/transcription/statement/text" in page.locator("#raw-details").text_content()
        checks.append(
            "Corrupt stored controls remain raw fallback; full technical evidence available"
        )

        fixture = r"متن فارسی X و English \(\frac{1}{2}+\sqrt[3]{x^2}+\sqrt{y}+a_1\)."
        page.evaluate(
            "text=>{const n=document.createElement('section');n.id='synthetic-only';"
            "n.append(ScientificPreview.render(text));document.body.append(n);}",
            fixture,
        )
        ready(page)
        assert page.locator("#synthetic-only .readable-text").get_attribute("dir") == "rtl"
        assert page.locator("#synthetic-only .math-expression").get_attribute("dir") == "ltr"
        for name in ("mfrac", "mroot", "msqrt", "msup", "msub"):
            assert page.locator(f'#synthetic-only [data-mml-node="{name}"]').count() > 0
        page.evaluate("() => document.querySelector('#synthetic-only').remove()")
        checks.append(
            "Synthetic mixed RTL/LTR fractions, roots, superscripts and subscripts render"
        )
        english = r"English reading \(x_1+\sqrt{y}\) continues."
        page.evaluate(
            "text=>{const n=document.createElement('section');n.id='synthetic-only';"
            "n.append(ScientificPreview.render(text));document.body.append(n);}",
            english,
        )
        ready(page)
        assert page.locator("#synthetic-only .readable-text").get_attribute("dir") == "ltr"
        for original in (english, r"Literal C:\notes\x and \\ remain", "bad\x0crac"):
            assert (
                page.evaluate(
                    "text=>ScientificPreview.parts(text).map(p=>p.raw||p.text).join('')", original
                )
                == original
            )
        page.evaluate("() => document.querySelector('#synthetic-only').remove()")
        checks.append("English LTR; parsing preserves literal backslashes and control bytes")
        rows = r"\begin{cases}x^2 & x>0 \\ 0 & x\le0\end{cases}"
        page.evaluate(
            "text=>{const n=document.createElement('section');n.id='synthetic-only';"
            "n.append(ScientificPreview.render(text,{mathOnly:true}));document.body.append(n);}",
            rows,
        )
        ready(page)
        assert (
            page.locator("#synthetic-only .math-expression").get_attribute("data-original-latex")
            == rows
        )
        assert page.locator('#synthetic-only [data-mml-node="mtr"]').count() == 2
        page.evaluate("() => document.querySelector('#synthetic-only').remove()")
        checks.append(
            "JSON backslashes decoded once; two-backslash cases row break preserved exactly"
        )
        for text in (r"\frac{1}{", r"\notARealMathCommand{x}", r"\href{javascript:alert(1)}{x}"):
            page.evaluate(
                "text=>{const n=document.createElement('section');n.id='synthetic-only';"
                "n.append(ScientificPreview.render(text,{mathOnly:true}));document.body.append(n);}",
                text,
            )
            ready(page)
            assert page.locator("#synthetic-only .render-warning").count() == 1
            assert page.locator("#synthetic-only pre").text_content() == json.dumps(
                text, ensure_ascii=False
            )
            page.evaluate("() => document.querySelector('#synthetic-only').remove()")
        page.evaluate(
            "() => {const n=document.createElement('div');n.id='synthetic-only';"
            "n.append(ScientificPreview.render('<img src=https://invalid.example/x "
            "onerror=alert(1)>'));document.body.append(n);}"
        )
        ready(page)
        assert (
            page.locator("#synthetic-only img, #synthetic-only script, #synthetic-only a").count()
            == 0
        )
        page.evaluate("() => document.querySelector('#synthetic-only').remove()")
        checks.append(
            "Invalid/unknown/unsafe TeX falls back raw; source HTML cannot inject markup/network"
        )

        legacy = json.loads(json.dumps(template))
        legacy["reviewer"] = "SYNTHETIC LEGACY REVIEWER — NOT GROUND TRUTH"
        legacy["labels"][0].update(
            verdict="no_error_found",
            impact="none",
            reviewer=legacy["reviewer"],
            notes="Synthetic compatibility test فقط تست",
            source_checked=True,
            independent_source_judgment=True,
            verified=True,
            reviewed_at="2026-11-18T00:00:00Z",
        )
        validate_labels(dataset, legacy)
        page.locator("#import").set_input_files(
            {
                "name": "synthetic-legacy.json",
                "mimeType": "application/json",
                "buffer": json.dumps(legacy).encode(),
            }
        )
        expect(page.locator("#message")).to_contain_text("بارگذاری")
        page.locator('[data-case-id="U01"]').click()
        ready(page)
        assert page.evaluate("label().verified")
        assert page.evaluate("state.labels") == legacy["labels"]
        page.locator('[data-case-id="U02"]').click()
        page.locator('[data-case-id="U01"]').click()
        assert page.evaluate("label().verified")
        checks.append(
            "Legacy reviewed labels/name/notes/confirmation/timestamp retained across navigation"
        )
        page.locator("#notes").fill("Synthetic edit — original verification retained in history")
        assert page.evaluate("!label().verified && state.history.some(x=>x.previous?.verified)")
        expect(page.locator("#save-status")).to_contain_text("هنوز")
        page.reload()
        ready(page)
        assert page.locator("#notes").input_value().startswith("Synthetic edit")
        assert page.locator("#reviewer").input_value() == legacy["reviewer"]
        assert page.evaluate("!label().verified")
        checks.append(
            "Autosaved drafts/name/position reload; edits revoke verification with history"
        )
        page.locator("#notes").focus()
        before = page.locator("#verdict").input_value()
        page.keyboard.type("1")
        assert page.locator("#verdict").input_value() == before
        page.locator("#case-title").click()
        page.keyboard.press("3")
        assert page.locator("#verdict").input_value() == "uncertain"
        assert not page.evaluate("label().verified")
        page.keyboard.press("Alt+ArrowLeft")
        assert page.evaluate("active") == "U02"
        checks.append(
            "Keyboard next and verdict selection work; typing numbers never changes a verdict"
        )
        page.locator('[data-case-id="U01"]').click()
        page.locator("#filter").select_option("pending")
        page.locator("#verified").check()
        expect(page.locator("#save-status")).to_contain_text("کنترل تأیید")
        assert not page.evaluate("label().verified")
        page.locator("#save-next").click()
        assert page.evaluate("active") == "U02"
        assert page.evaluate("state.labels.find(x=>x.case_id==='U01').verified")
        page.locator("#filter").select_option("all")
        checks.append("Explicit save-next in pending filter preserves approval and next position")
        with page.expect_download() as event:
            page.keyboard.press("Control+s")
        exported = json.loads(Path(event.value.path()).read_text("utf8"))
        validate_labels(dataset, exported)
        assert exported["schema_version"] == "quality-gate-labels/1"
        assert exported["labels"] == page.evaluate("state.labels")
        expect(page.locator("#save-status")).to_contain_text("هماهنگ")
        page.locator("#import").set_input_files(
            {
                "name": "synthetic-roundtrip.json",
                "mimeType": "application/json",
                "buffer": json.dumps(exported).encode(),
            }
        )
        expect(page.locator("#message")).to_contain_text("بارگذاری")
        assert page.evaluate("state.labels") == exported["labels"]
        previous = page.evaluate("JSON.stringify(state.labels)")
        bad = dict(exported, dataset_id="mismatched-dataset")
        page.locator("#import").set_input_files(
            {
                "name": "synthetic-invalid.json",
                "mimeType": "application/json",
                "buffer": json.dumps(bad).encode(),
            }
        )
        expect(page.locator("#message")).to_contain_text("متعلق")
        assert page.evaluate("JSON.stringify(state.labels)") == previous
        checks.append(
            "Export/import roundtrip passes original Python validator; mismatch preserves work"
        )

        page.evaluate(
            "() => {state=blank();revision=0;exportedRevision=0;active='W01';localStorage.clear();"
            "document.getElementById('reviewer').value='';"
            "document.getElementById('message').textContent='';render();}"
        )
        page.set_viewport_size({"width": 390, "height": 844})
        ready(page)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        page.screenshot(path=str(out / "mobile-q28-conflict.png"), full_page=True)
        for case_id in (c["id"] for c in dataset["cases"]):
            page.locator(f'[data-case-id="{case_id}"]').click()
            ready(page)
            assert page.locator(".option-slot").count() == 4
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), case_id
        assert page.evaluate("data") == dataset
        assert not errors, errors
        assert not external, external
        checks.append(
            "All 28 mobile cases/four slots load; dataset unchanged; no page/network errors"
        )
        ctx.close()
        browser.close()
    with (out / "results.json").open("x", encoding="utf8") as f:
        json.dump(
            {
                "checks": checks,
                "page_errors": errors,
                "external_requests": external,
                "API_requests": 0,
                "synthetic_labels_only": True,
                "annotation_format": "quality-gate-labels/1",
                "synthetic_labels_saved_as_calibration_data": False,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(json.dumps({"browser_checks_passed": len(checks), "API_requests": 0}))


if __name__ == "__main__":
    main()
