"""Read-only visual-completeness audit of the running local Review Studio."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BROWSER = (
    ROOT
    / ".cache/review-browser-binaries/chromium_headless_shell-1194/chrome-win/headless_shell.exe"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    checks, errors, mutations = [], [], []
    success = False
    audit = json.loads(
        (ROOT / "src/konkur/review/data/1404-visual-audit.json").read_text(encoding="utf-8")
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(BROWSER), headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 1050})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: mutations.append(request.url)
            if request.method not in ("GET", "HEAD", "OPTIONS")
            else None,
        )
        try:
            page.goto(args.url + "/?visual-audit=1#ce-msc-1404-1")
            expect(page.locator(".question-row")).to_have_count(115)
            page.locator('[data-tab="preview"]').click()

            def open_question(number):
                qid = f"ce-msc-1404-{number}"
                page.locator(f'.question-row[data-id="{qid}"]').click()
                expect(page.locator("#question-meta")).to_contain_text(qid)
                page.wait_for_function(
                    "qid => {const p=document.getElementById('tab-preview'); "
                    "return p.dataset.questionId===qid && p.getAttribute('aria-busy')==='false';}",
                    arg=qid,
                )
                expect(page.locator(".preview-option")).to_have_count(4)
                return qid

            screenshot_numbers = {28, 33, 38, 43, 51, 69, 74, 78, 80, 85, 88, 93, 109, 113}
            for number in range(1, 116):
                qid = open_question(number)
                entry = audit["questions"][qid]
                images = page.locator("#tab-preview img[data-placeholder]")
                assert images.count() == len(entry["figures"]), (qid, images.count())
                for image in images.all():
                    image.evaluate("img=>img.decode()")
                    assert 0 < image.evaluate("img=>img.naturalWidth") <= 1200
                assert page.locator("#tab-preview table").count() == len(entry["tables"])
                assert (
                    page.locator('#tab-preview img[data-image-role="source_reference"]').count()
                    == 0
                )
                assert (
                    page.locator("#tab-preview mjx-merror, #tab-preview [data-mjx-error]").count()
                    == 0
                ), qid
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), qid
                if number in (84, 88, 109):
                    expect(page.locator("#tab-preview pre.preview-code")).to_be_visible()
                    assert (
                        page.locator("#tab-preview pre.preview-code").get_attribute("dir") == "ltr"
                    )
                if number == 28:
                    expect(page.locator("#content-completeness")).to_have_attribute(
                        "data-status", "content-incomplete"
                    )
                    expect(page.locator("#review-status")).to_contain_text("تأیید")
                if number == 80:
                    assert (
                        images.first.bounding_box()["y"]
                        < page.locator(".preview-option").first.bounding_box()["y"]
                    )
                if number == 51:
                    assert page.locator(".preview-option img[data-placeholder]").count() == 4
                if number in screenshot_numbers:
                    page.locator("#tab-preview").screenshot(
                        path=args.output / f"q{number}-desktop-preview.png"
                    )
                checks.append(
                    f"Q{number}: four options, expected content figures/tables, image dimensions, "
                    "no MathJax errors or page overflow"
                )

            for number in sorted(screenshot_numbers):
                page.set_viewport_size({"width": 390, "height": 844})
                open_question(number)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), number
                assert (
                    page.locator("#tab-preview mjx-merror, #tab-preview [data-mjx-error]").count()
                    == 0
                )
                for image in page.locator("#tab-preview img[data-placeholder]").all():
                    image.evaluate("img=>img.decode()")
                page.locator("#tab-preview").screenshot(
                    path=args.output / f"q{number}-mobile-preview.png"
                )
                checks.append(f"Q{number}: 390px mobile preview without page overflow")
            page.set_viewport_size({"width": 1600, "height": 1050})
            for value, expected_number in (("visual", 80), ("table", 33)):
                expected_count = page.request.get(
                    args.url + "/api/studio/questions?review_kind=" + value
                ).json()["total"]
                page.locator("#visual-filter").select_option(value)
                expect(page.locator(".question-row")).to_have_count(expected_count)
                expect(
                    page.locator(f'.question-row[data-id="ce-msc-1404-{expected_number}"]')
                ).to_be_visible()
                count = page.locator(".question-row").count()
                assert 0 < count < 115
                checks.append(f"{value} review filter finds expected source requirements")
            page.locator("#visual-filter").select_option("")
            page.locator("#completeness-filter").select_option("content-incomplete")
            expect(page.locator(".question-row")).to_have_count(1)
            expect(page.locator('.question-row[data-id="ce-msc-1404-28"]')).to_be_visible()
            checks.append("Incomplete-content filter identifies preserved approved Q28 discrepancy")
            assert not errors and not mutations, (errors, mutations)
            success = True
        finally:
            browser.close()
            result = {
                "status": "PASS" if success else "FAIL",
                "checks_passed": len(checks),
                "checks": checks,
                "page_errors": errors,
                "mutations": mutations,
                "read_only": True,
            }
            (args.output / "browser-results.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
