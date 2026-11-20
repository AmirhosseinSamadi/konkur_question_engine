"""Exercise the normal upload, queue, review, key, and package boundaries."""

import io
import json
import time
from zipfile import ZipFile

import pymupdf
import pytest
from fastapi.testclient import TestClient

from konkur.processing.app import create_app
from konkur.processing.jobs import JobError, Jobs, Registration, parse_pages
from konkur.processing.keys import observe_key
from konkur.processing.pipeline import ProcessingConfig
from konkur.processing.providers import Limits, ProviderPause, Vision
from konkur.processing.scientific import Transcription, table_markup
from konkur.review.source import digest

WRITE = {"X-Review-Studio": "1"}


def sample_pdf(key_lines=()):
    with pymupdf.open() as doc:
        page = doc.new_page(width=600, height=800)
        for y, text in enumerate(
            key_lines
            or (
                "17- Which of the following is a synthetic question?",
                "1) A distinct first option",
                "2) A distinct second option",
                "3) A distinct third option",
                "4) A distinct fourth option",
            )
        ):
            page.insert_text((50, 100 + 26 * y), text, fontsize=12)
        return doc.tobytes()


def upload(client, data):
    response = client.put(
        "/api/processing/uploads",
        content=data,
        headers={**WRITE, "Content-Type": "application/pdf"},
    )
    assert response.status_code == 200, response.text
    return response.json()["sha256"]


def registration(exam, key=None, **fields):
    return {
        "field": "cs",
        "level": "phd",
        "year": 1408,
        "booklet_type": "B",
        "exam_pdf": exam,
        "key_pdf": key,
        **fields,
    }


def wait_state(client, job_id, desired, timeout=15):
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        current = client.get("/api/processing/exams/" + job_id).json()
        if current["state"] in desired:
            return current
        time.sleep(0.08)
    pytest.fail(f"Job did not reach {desired}: {current['state']} / {current['stage']}")


def test_pdf_upload_processing_key_audit_and_zip(tmp_path):
    app = create_app(tmp_path / "studio")
    with TestClient(app, base_url="http://127.0.0.1") as client:
        exam = upload(client, sample_pdf())
        key = upload(client, sample_pdf(("17: 2", "999: 4")))
        body = registration(exam, key)
        first = client.post("/api/processing/exams", json=body, headers=WRITE)
        assert first.status_code == 202
        job_id = first.json()["id"]
        assert client.post("/api/processing/exams", json=body, headers=WRITE).json()["id"] == job_id
        job = wait_state(client, job_id, {"ready", "failed"})
        assert job["state"] == "ready", job
        assert job["metrics"]["ocr_reused"] is False
        path = f"/exams/{job_id}/api/studio"
        summary = client.get(path + "/overview").json()
        assert summary["total"] == 1 and summary["verified"] == 0
        assert summary["key"]["unmatched_numbers"] == [999]
        (question,) = client.get(path + "/questions").json()["items"]
        qpath = path + "/questions/" + question["id"]
        detail = client.get(qpath).json()
        assert detail["record"]["number"] == 17
        assert detail["record"]["answer"] == []
        assert detail["content"]["contract_record"]["key_status"] == "unresolved"
        assert client.get(f"/exams/{job_id}/assets/" + detail["source_image"]).status_code == 200
        params = {
            "revision": 0,
            "question_revision": 0,
            "number": 17,
            "answer": [2],
            "reviewer": "Synthetic QA",
            "notes": "Compared the explicit row in the fixture",
            "confirmed": False,
        }
        assert client.put(qpath + "/key", json=params, headers=WRITE).status_code == 422
        params["confirmed"] = True
        confirmed = client.put(qpath + "/key", json=params, headers=WRITE)
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["confirmation"]["answer"] == [2]
        assert len(client.get(qpath + "/key").json()["history"]) == 1
        assert client.put(qpath + "/key", json=params, headers=WRITE).status_code == 409
        # Explicit source-key status and draft publication policy travel independently.
        result = client.post(path + "/packages", json={"mode": "draft"}, headers=WRITE)
        assert result.status_code == 200, result.text
        download = client.get(f"/exams/{job_id}" + result.json()["download_url"])
        with ZipFile(io.BytesIO(download.content)) as package:
            assert package.testzip() is None
            (row,) = json.loads(package.read("questions.json"))
            assert row["answer"] == [2] and row["key_status"] == "official"
            assert row["explanation"] is None and len(row["options"]) == 4
            assert json.loads(package.read("validation.json"))["valid"]
        assert client.get(qpath).json()["status"] == "unreviewed"
        assert digest(app.state.jobs.upload_path(exam)) == exam


def test_upload_rejects_unsafe_file_inputs(tmp_path):
    app = create_app(tmp_path, start_worker=False)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        url = "/api/processing/uploads"
        assert client.put(url, content=b"broken", headers=WRITE).status_code == 415
        assert (
            client.put(
                url,
                content=b"broken",
                headers={
                    **WRITE,
                    "Content-Type": "application/pdf",
                },
            ).status_code
            == 422
        )
        assert client.put(url, content=b"broken").status_code == 403
        assert (
            client.put(
                url,
                content=sample_pdf(),
                headers={
                    **WRITE,
                    "Content-Type": "application/pdf",
                    "Origin": "http://foreign.invalid",
                },
            ).status_code
            == 403
        )
        assert list((tmp_path / "uploads").iterdir()) == []


def test_interruption_cancellation_and_retry_after_persist(tmp_path):
    jobs = Jobs(tmp_path)
    tmp = jobs.upload_temporary()
    tmp.write_bytes(sample_pdf())
    checksum = digest(tmp)
    jobs.put_pdf(tmp, checksum)
    job = jobs.register(Registration(**registration(checksum)), "test")
    job_id = job["id"]
    assert jobs.claim()["state"] == "running"
    jobs.update(job_id, stage="quality", checkpoints={"test": {"sha256": "frozen"}})
    jobs = Jobs(tmp_path)
    jobs.recover_interrupted()
    assert jobs.get(job_id)["state"] == "interrupted"
    assert jobs.action(job_id, "resume")["checkpoints"] == {"test": {"sha256": "frozen"}}
    assert jobs.action(job_id, "cancel")["state"] == "cancelled"
    jobs.update(job_id, state="provider_paused", retry_at=time.time() + 999)
    with pytest.raises(JobError, match="retry_after"):
        jobs.action(job_id, "resume")
    assert jobs.action(job_id, "continue_local")["local_only"]


def test_key_parser_abstains_with_duplicates_conflicts_and_unreadable(tmp_path):
    source = tmp_path / "key.pdf"
    source.write_bytes(sample_pdf(("17: 2", "17: 4", "19: 3, 1", "20: unclear", "21: 4, 4")))
    out = observe_key(source, [1])
    assert out["duplicate_numbers"] == out["conflicting_numbers"] == [17]
    assert out["entries"]["19"][0]["answer"] == [1, 3]
    assert "20" not in out["entries"] and "21" not in out["entries"]
    assert {row["number"] for row in out["unreadable_rows"]} == {20, 21}
    assert not any(x["verified"] for rows in out["entries"].values() for x in rows)
    with pytest.raises(JobError, match="page_selection"):
        parse_pages("1-2,2", 10)


class FakeVision:
    model = "mock-image-model"

    def __init__(self, failure=None):
        self.failure, self.calls, self.counted, self.discovered = failure, 0, 0, 0

    def validate_model(self):
        self.discovered += 1

    def count_tokens(self, _image):
        self.counted += 1
        return 25

    def transcribe(self, _image, _maximum):
        self.calls += 1
        if self.failure:
            raise ProviderPause(self.failure, 45)
        return Transcription(
            statement=r"همان خوانش \(\frac{\rho}{8}\)",
            passage=None,
            options=[],
            regions=[],
            uncertainty=["source review"],
        ), {"totalTokenCount": 34}


def test_provider_pause_preserves_local_checkpoints_and_resumes(tmp_path):
    fake = FakeVision("vision_http_503")
    cfg = ProcessingConfig(provider=lambda: fake, vision_model=fake.model)
    app = create_app(tmp_path / "studio", cfg)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        exam = upload(client, sample_pdf())
        new = client.post(
            "/api/processing/exams", json=registration(exam, vision=True), headers=WRITE
        ).json()
        job_id = new["id"]
        job = wait_state(client, job_id, {"provider_paused", "failed"})
        assert job["state"] == "provider_paused"
        assert job["retry_after_seconds"] == 45 and fake.calls == 1
        before = app.state.jobs.get(job_id)["checkpoints"]["segmentation"]
        assert (
            client.post(
                f"/api/processing/exams/{job_id}/actions",
                json={"action": "continue_local"},
                headers=WRITE,
            ).status_code
            == 200
        )
        assert wait_state(client, job_id, {"ready", "failed"})["state"] == "ready"
        assert app.state.jobs.get(job_id)["checkpoints"]["segmentation"] == before
        assert fake.calls == 1


@pytest.mark.parametrize(
    "failure", ["vision_http_429", "vision_http_500", "vision_transport_or_timeout"]
)
def test_provider_no_implicit_retries_and_budget(tmp_path, failure):
    image = tmp_path / "image.png"
    image.write_bytes(b"synthetic image payload")
    fake = FakeVision(failure)
    vision = Vision(fake, Limits(2, 2, 200, 50, 50), tmp_path / "ledger", tmp_path / "cache")
    with pytest.raises(ProviderPause, match=failure):
        vision.read("candidate-1", image, digest(image))
    with pytest.raises(ProviderPause, match="retry_after"):
        vision.read("candidate-1", image, digest(image))
    assert fake.calls == 1 and fake.counted == 1


def test_provider_success_cache_and_token_limit(tmp_path):
    image = tmp_path / "image.png"
    image.write_bytes(b"synthetic image payload")
    fake = FakeVision()
    vision = Vision(fake, Limits(1, 1, 100, 50, 50), tmp_path / "ledger", tmp_path / "cache")
    reading = vision.read("candidate-1", image, digest(image))
    assert r"\rho" in reading["transcription"]["statement"] and not reading["verified"]
    assert vision.read("candidate-2", image, digest(image))["cached"]
    assert fake.calls == 1 and vision.summary()["reported_tokens"] == 34
    assert (
        Vision(fake, Limits(1, 1, 100, 10, 50), tmp_path / "other", tmp_path / "other-cache").read(
            "a", image, digest(image)
        )
        is None
    )
    assert fake.calls == 1


def test_table_generation_is_safe_and_does_not_fill_missing_cells():
    assert table_markup([[None, "2"]]) is None
    assert table_markup([["a"], ["b", "c"]]) is None
    assert table_markup([["x < y", r"\(a < b\)"]]) == (
        r"<table><tr><td>x &lt; y</td><td>\(a < b\)</td></tr></table>"
    )


def test_scanned_key_observations_and_confirmations_stay_separate(tmp_path):
    with pymupdf.open(stream=sample_pdf(("17: 2",)), filetype="pdf") as key_text:
        with pymupdf.open() as raster:
            pg = raster.new_page(width=600, height=800)
            pg.insert_image(pg.rect, pixmap=key_text[0].get_pixmap())
            scan = raster.tobytes()
    app = create_app(tmp_path / "studio")
    with TestClient(app, base_url="http://localhost") as client:
        body = registration(upload(client, sample_pdf()), upload(client, scan))
        jid = client.post("/api/processing/exams", json=body, headers=WRITE).json()["id"]
        assert wait_state(client, jid, {"ready", "failed"})["state"] == "ready"
        base = f"/exams/{jid}/api/studio"
        assert client.get(base + "/overview").json()["key"]["unparsed_pages"] == [1]
        qid = client.get(base + "/questions").json()["items"][0]["id"]
        qpath = base + "/questions/" + qid
        obs = dict(number=17, page=1, literal="۲", revision=0, reviewer="Synthetic QA")
        assert (
            client.put(
                qpath + "/key-observation", json={**obs, "page": 2}, headers=WRITE
            ).status_code
            == 422
        )
        assert client.put(qpath + "/key-observation", json=obs, headers=WRITE).is_success
        assert client.get(qpath).json()["content"]["contract_record"]["key_status"] == "unresolved"
        params = dict(
            revision=0,
            question_revision=0,
            number=17,
            answer=[2],
            reviewer="Synthetic QA",
            notes="Checked synthetic image",
            confirmed=True,
            page=1,
            literal="۲",
        )
        assert client.put(qpath + "/key", json=params, headers=WRITE).status_code == 422
        params["official_source_checked"] = True
        for val in ["گزینه با تأثیر مثبت", "ناخوانا", "۳", "حذف"]:
            assert (
                client.put(
                    qpath + "/key", json={**params, "literal": val}, headers=WRITE
                ).status_code
                == 422
            )
        res = client.put(qpath + "/key", json=params, headers=WRITE)
        assert res.is_success and res.json()["confirmation"]["key_sha256"] == body["key_pdf"]
        assert client.get(qpath).json()["content"]["contract_record"]["answer"] == [2]
        assert client.put(
            qpath + "/key-observation",
            json={**obs, "literal": "مبهم", "revision": 1},
            headers=WRITE,
        ).is_success
        assert client.get(qpath + "/key").json()["conflicting_observation"]
        row = client.get(qpath).json()["content"]["contract_record"]
        assert row["answer"] == [] and row["key_status"] == "unresolved"
        assert len(client.get(qpath + "/key").json()["history"]) == 1
