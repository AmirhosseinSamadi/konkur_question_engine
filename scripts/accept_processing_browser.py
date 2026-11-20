"""Run real 1405 PDF acceptance against a fresh isolated loopback server."""

import argparse
import json
import math
import os
import re
import threading
import time
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "data/raw/1405/exam.pdf"
OLD_READING = ROOT / "data/benchmarks/1405-phase3d2b-q37-retry-20261118/structured-extraction.json"
MUTATE = {"X-Review-Studio": "1"}


def ready(page, path, preview=True):
    same_document = page.url.split("#")[0] == path.split("#")[0]
    page.goto(path)
    if same_document:
        page.reload()
    expect(page.locator("#question-title")).not_to_contain_text("در حال بارگذاری", timeout=25000)
    image_loaded(page, "#source-image")
    if preview:
        page.locator('[data-tab="preview"]').click()
        expect(page.locator("#tab-preview")).to_be_visible()
        expect(page.locator("#tab-preview")).to_have_attribute("aria-busy", "false")


def image_loaded(page, selector):
    image = page.locator(selector).first
    expect(image).to_have_js_property("complete", True, timeout=15000)
    assert image.evaluate("node => node.naturalWidth") > 0


def memory_sample(pid, stop, samples):
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD),
            ("page_faults", wintypes.DWORD),
            *[
                (name, ctypes.c_size_t)
                for name in (
                    "peak_working_set",
                    "working_set",
                    "peak_paged",
                    "paged",
                    "peak_non_paged",
                    "non_paged",
                    "pagefile",
                    "peak_pagefile",
                )
            ],
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    read = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    handle = kernel.OpenProcess(0x0410, False, pid)
    if not handle:
        return
    try:
        while not stop.is_set():
            values = Counters(size=ctypes.sizeof(Counters))
            if read(handle, ctypes.byref(values), values.size):
                samples.append(values.peak_working_set)
            stop.wait(0.2)
    finally:
        kernel.CloseHandle(handle)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8877)
    p.add_argument("--server-pid", type=int, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    base = f"http://127.0.0.1:{args.port}"
    stop = threading.Event()
    rss = []
    prof = threading.Thread(target=memory_sample, args=(args.server_pid, stop, rss), daemon=True)
    prof.start()
    checks, page_errors, external = [], [], []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            executable_path=str(
                ROOT
                / ".cache/review-browser-binaries/chromium_headless_shell-1194"
                / "chrome-win/headless_shell.exe"
            ),
            args=["--disable-background-networking", "--disable-component-update"],
        )
        desktop = browser.new_context(viewport={"width": 1536, "height": 1050})

        def guard(route):
            if not route.request.url.startswith(base + "/"):
                external.append(route.request.url.split(":")[0])
                route.abort()
            else:
                route.continue_()

        desktop.route("**/*", guard)
        page = desktop.new_page()
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.goto(base)
        assert desktop.request.get(base + "/api/processing/exams").json()["items"] == []
        started = time.perf_counter()
        page.locator("#pdf").set_input_files(str(PDF))
        page.locator("#year").fill("1405")
        page.locator("#booklet").fill("A")
        page.locator("#pages").fill("2-26")
        page.locator("summary").filter(has_text="پاسخنامهٔ رسمی").click()
        page.locator("#key-pages").fill("27")
        page.locator("#submit-exam").click()
        expect(page.locator("#form-status")).to_contain_text("دفترچه ثبت شد", timeout=25000)
        expect(page.locator(".job.ready")).to_be_visible(timeout=150000)
        elapsed = round(time.perf_counter() - started, 3)
        (job,) = desktop.request.get(base + "/api/processing/exams").json()["items"]
        assert job["metrics"]["ocr_reused"] is True and job["metrics"]["candidates"] > 0
        assert job["pages"] == list(range(2, 27)) and job["key_pages"] == [27]
        mounted = f"{base}/exams/{job['id']}"
        overview = desktop.request.get(mounted + "/api/studio/overview").json()
        assert overview["verified"] == 0
        assert (
            overview["key"]["unparsed_pages"] == [27] and overview["key"]["observed_numbers"] == 0
        )
        page.screenshot(path=str(output / "dashboard-desktop.png"), full_page=True)
        checks.append(
            "Real PDF uploaded through the dashboard and processed with cached OCR evidence"
        )
        checks.append("Embedded scan key isolated; no parsed row and no human confirmation")

        listing = desktop.request.get(mounted + "/api/studio/questions").json()["items"]
        if overview.get("coverage"):
            (question,) = [i for i in listing if i["candidate_id"] == "source-intake-p0008-n0037"]
            coverage = desktop.request.get(mounted + "/api/studio/coverage").json()["assessment"]
            assert len(coverage["questions"]) == 115
            (output / "source-coverage.json").write_text(json.dumps(coverage, indent=2), "utf-8")
            page.goto(mounted + "/?coverage")
            expect(page.locator("#visual-filter")).to_have_value("coverage", timeout=15000)
            page.screenshot(path=str(output / "coverage-queue.png"), full_page=True)
            checks.append(
                "115 printed source anchors reconciled; missing/merged items in editable queue"
            )
        else:
            (question,) = [i for i in listing if "چگالي احتمال توأم" in i["text"]]
        qid = question["id"]
        initial = desktop.request.get(mounted + "/api/studio/questions/" + qid).json()
        assert initial["provenance"]["source_record"]["page"] == 8
        assert initial["record"]["answer"] == []
        ready(page, mounted + "/#" + qid, preview=False)
        assert page.locator("#text").input_value() == initial["record"]["text"]
        recorded = json.loads(OLD_READING.read_text(encoding="utf-8"))
        reading = recorded["transcription"]
        assert recorded["status"] == "SUCCESS_UNVERIFIED"
        # Manually selected source-linked prior reading exercises draft edits and rendering.
        # The model's observed circle tokens are retained. No verified label is added.
        page.locator("#candidate-number").fill("37")
        page.locator("#text").fill(reading["statement"]["text"].replace("\n", "<br>"))
        for i, option in enumerate(reading["options"]):
            if page.locator("#candidate-option-rows textarea").count() <= i:
                page.locator("#candidate-option-add").click()
                page.locator("#candidate-option-rows select").nth(i).select_option(str(i + 1))
            page.locator("#candidate-option-rows textarea").nth(i).fill(
                r"\(" + option["text"] + r"\)"
            )
        page.locator("#reviewer_notes").fill(
            "Acceptance-only draft using the archived unverified Q37 reading. No key mapping."
        )
        page.locator("#reviewer").fill("Acceptance QA")
        page.locator("#save-draft").click()
        expect(page.locator("#save-status")).to_contain_text("ذخیره شد", timeout=20000)
        page.reload()
        expect(page.locator("#candidate-number")).to_have_value("37", timeout=15000)
        assert r"\circ" in page.locator("#text").input_value()
        page.locator('[data-tab="preview"]').click()
        expect(page.locator("#tab-preview .preview-option")).to_have_count(4)
        assert page.locator("#tab-preview mjx-container svg").count() >= 5
        assert page.locator("#tab-preview .preview-math").first.get_attribute("dir") == "ltr"
        page.screenshot(path=str(output / "review-q37-desktop.png"), full_page=True)
        detail = desktop.request.get(mounted + "/api/studio/questions/" + qid).json()
        assert (
            detail["status"] == "draft"
            and detail["original"]["number"] == initial["record"]["number"]
        )
        events = desktop.request.get(mounted + "/api/studio/questions/" + qid + "/history").json()
        assert events["items"] and events["items"][0]["status"] == "draft"
        checks.append(
            "Real Persian Q37 mathematical draft saved, rendered and reloaded with history"
        )

        if overview.get("coverage"):
            page.locator('[data-tab="edit"]').click()
            page.locator("#managed-key summary").click()
            # Observe only the literal visible at 37 on the supplied scan. This is
            # a QA reading, never confirmation of the distributor copy's authority.
            page.locator("#key-literal").fill("۴")
            page.locator("#key-observe").click()
            expect(page.locator("#key-state")).to_contain_text("خوانش تأییدنشده ذخیره شده")
            result = desktop.request.get(mounted + "/api/studio/questions/" + qid + "/key").json()
            assert result["manual"]["page"] == 27 and result["manual"]["literal"] == "۴"
            assert result["confirmation"] is None
            key_image = desktop.new_page()
            key_image.goto(mounted + "/api/studio/key-page/27")
            image_loaded(key_image, "img")
            key_image.screenshot(path=str(output / "key-source-page.png"))
            key_image.close()
            checks.append(
                "Scanned key page viewed; literal Q37 observation saved without an official answer"
            )

        mobile = browser.new_context(viewport={"width": 390, "height": 844})
        mobile.route("**/*", guard)
        small = mobile.new_page()
        small.on("pageerror", lambda e: page_errors.append(str(e)))
        ready(small, mounted + "/#" + qid)
        assert small.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        small.screenshot(path=str(output / "review-q37-mobile.png"), full_page=True)
        checks.append("Real 1405 preview and MathJax at 390px mobile")

        figure = next(item for item in listing if "فوريه سگنال" in item["text"])
        figure_id = figure["id"]
        figure_url = mounted + "/api/studio/questions/" + figure_id
        figure_detail = desktop.request.get(figure_url).json()
        ref = figure_detail["provenance"]["references"][0]
        assert ref["page"] == 12 and ref["kind"] == "candidate_crop"
        # Observed graph extent from the real Phase 3D.1 source asset. QA selection only.
        bounds = json.loads(
            (
                ROOT / "data/benchmarks/1405-phase3d1-20261118/structured-v2/"
                "B_MinerU_Basic_scientific_OCR/q055.json"
            ).read_text("utf-8")
        )
        x0, y0, x1, y1 = bounds["figures"][0]["source_bbox_points"]
        left, top, right, bottom = ref["bbox_points"]
        sx, sy = ref["width"] / (right - left), ref["height"] / (bottom - top)
        x, y = math.floor((x0 - left) * sx), math.floor((y0 - top) * sy)
        width, height = math.ceil((x1 - left) * sx) - x, math.ceil((y1 - top) * sy) - y
        crop_data = {
            "revision": figure_detail["content"]["revision"],
            "reviewer": "Acceptance QA",
            "source": ref["path"],
            "x": x,
            "y": y,
            "width": width,
            "height": height,
            "alt": "شکل سیگنال در تصویر سؤال ۵۵",
            "purpose": "figure",
        }
        crop = desktop.request.post(
            mounted + "/api/studio/content/" + figure_id + "/crops",
            data=crop_data,
            headers=MUTATE,
        )
        assert crop.ok, crop.text()
        assert crop.json()["asset"]["width"] <= 1200
        figure_detail["record"]["text"] += "<br>{{img:0}}"
        save = desktop.request.put(
            figure_url,
            headers=MUTATE,
            data={
                "record": figure_detail["record"],
                "revision": figure_detail["revision"],
                "status": "draft",
                "reviewer": "Acceptance QA",
                "reviewer_notes": "Acceptance-only figure crop. Question remains incomplete.",
            },
        )
        assert save.ok, save.text()
        ready(page, mounted + "/#" + figure_id)
        image_loaded(page, "#tab-preview img[data-placeholder='0']")
        assert page.locator("#tab-preview img").count() == 1
        page.screenshot(path=str(output / "review-q55-figure.png"), full_page=True)
        checks.append("Real 1405 Q55 graph cropped from source, saved, and displayed once in draft")

        group = None
        for item in listing[:30]:
            current = desktop.request.get(mounted + "/api/studio/questions/" + item["id"]).json()
            passage = current["content"]["passage"]
            if passage and len(passage["members"]) > 1:
                group = passage
                break
        assert group is not None
        past = desktop.request.get(mounted + "/api/studio/passages/" + group["id"]).json()
        shared = desktop.request.put(
            mounted + "/api/studio/passages/" + group["id"],
            headers=MUTATE,
            data={
                "revision": past["revision"],
                "text": past["text"],
                "status": "draft",
                "reviewer": "Acceptance QA",
                "notes": "Canonical text persistence check.",
            },
        )
        assert shared.ok, shared.text()
        assert shared.json()["revision"] == past["revision"] + 1
        for member in group["members"]:
            detail = desktop.request.get(mounted + "/api/studio/questions/" + member).json()
            assert detail["content"]["contract_record"]["passage"] == past["text"]
            assert detail["content"]["contract_record"]["lang"] == "english"
        checks.append("Real detected Reading group shares identical stored/export passage text")

        for number, selector, screenshot in (
            (11, '#tab-preview .preview-content[dir="ltr"]', "review-english-q11.png"),
            (33, "#tab-preview table", "review-table-q33.png"),
            (80, "#tab-preview img[data-placeholder='0']", "review-circuit-q80.png"),
        ):
            ready(page, base + f"/exams/1404/#ce-msc-1404-{number}")
            expect(page.locator(selector).first).to_be_visible()
            if number == 80:
                image_loaded(page, "#tab-preview img")
            page.screenshot(path=str(output / screenshot), full_page=True)
        checks.append("Preserved 1404 English passage, structured table and actual circuit render")
        assert (
            desktop.request.post(
                base + "/exams/1404/api/studio/packages", data={"mode": "draft"}, headers=MUTATE
            ).status
            == 403
        )
        checks.append("Legacy viewer blocks mutations against its snapshot")

        ready(page, mounted + "/#" + qid)
        page.locator("#export-open").click()
        page.locator("#export-mode").select_option("draft")
        export_started = time.perf_counter()
        page.locator("#export-run").click()
        link = page.locator("#export-result a")
        expect(link).to_be_visible(timeout=45000)
        export_wall = round(time.perf_counter() - export_started, 3)
        page.screenshot(path=str(output / "draft-export.png"), full_page=True)
        with page.expect_download() as event:
            link.click()
        result = event.value
        archive = output / "1405-acceptance-draft.zip"
        result.save_as(str(archive))
        with ZipFile(archive) as package:
            assert package.testzip() is None
            assert all(
                re.fullmatch(r"[\w./-]+", x) and not x.startswith("/") and ".." not in x.split("/")
                for x in package.namelist()
            )
            rows = json.loads(package.read("questions.json"))
            validation = json.loads(package.read("validation.json"))
            policy = json.loads(package.read("import-policy.json"))
            exclusions = json.loads(package.read("provenance.json"))[
                "excluded_incomplete_candidates"
            ]
            assert validation["valid"] and policy["publication_status"] == "draft"
            assert len(rows) + len(exclusions) == overview["total"]
            assert all(len(r["options"]) == 4 and r["answer"] == [] for r in rows)
            (exported,) = [r for r in rows if r["number"] == 37]
            assert r"\circ" in exported["text"] and exported["explanation"] is None
        checks.append(
            "Draft ZIP downloaded from Studio; valid contract, exclusion and source reports"
        )
        assert not external and not page_errors, (external, page_errors)
        mobile.close()
        desktop.close()
        browser.close()
    stop.set()
    prof.join(2)
    output_data = {
        "status": "PASS_SOFTWARE_ACCEPTANCE_IN_ISOLATION",
        "checks": checks,
        "job": job,
        "before_review_overview": overview,
        "upload_through_ready_wall_seconds": elapsed,
        "draft_export_wall_seconds": export_wall,
        "peak_server_rss_bytes": max(rss) if rss else None,
        "draft_rows": len(rows),
        "excluded_rows": len(exclusions),
        "verified_questions": 0,
        "official_answers_applied": 0,
        "live_api_calls": 0,
        "new_ocr_calls": 0,
        "page_errors": page_errors,
        "external_requests": external,
        "draft_only": True,
        "scientific_accuracy_verified": False,
    }
    (output / "results.json").write_text(json.dumps(output_data, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "checks": len(checks),
                "candidates": overview["total"],
                "rows": len(rows),
                "excluded": len(exclusions),
                "peak_rss_bytes": output_data["peak_server_rss_bytes"],
            }
        )
    )


if __name__ == "__main__":
    main()
