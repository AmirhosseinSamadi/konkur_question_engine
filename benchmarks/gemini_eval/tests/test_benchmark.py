import base64
import copy
import json
from argparse import Namespace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from google.genai import types
from PIL import Image

from gemini_eval import cli
from gemini_eval.adapter import (
    CONFIG,
    discover,
    generate_once,
    identity,
    materialize,
    sdk_client,
)
from gemini_eval.core import Blocked, digest, read, save
from gemini_eval.safety import free_tier_gate
from gemini_eval.schema import Transcription

MODEL = "gemini-3.8-flash"
AT = datetime(2026, 11, 18, 12, tzinfo=UTC)
KEY = "synthetic-test-credential-never-a-real-key"


@pytest.fixture
def inputs(tmp_path):
    prior = tmp_path / "prior"
    prior.mkdir()
    pdf = prior / "source.pdf"
    pdf.write_bytes(b"immutable fixture PDF reference")
    manifest = {"source": {"path": str(pdf), "sha256": digest(pdf)}, "samples": []}
    for n in (28, 37, 55, 76):
        image = prior / f"q{n}.png"
        Image.new("RGB", (1600, 800), (n, 0, 0)).save(image)
        s = {
            "id": f"q{n:03d}_300dpi",
            "requested_printed_number": n,
            "image_path": str(image),
            "image_sha256": digest(image),
            "width_pixels": 1600,
            "height_pixels": 800,
            "page_number": n // 5,
            "dpi": 300,
            "source_bbox_points": [10, 20, 394, 212],
            "pixel_to_unrotated_points": [0.24, 0, 0, 0.24, 10, 20],
        }
        manifest["samples"].append(s)
        for folder, structured in (
            ("paddle-crop-control", "A_crop_control"),
            ("mineru-basic", "B_MinerU_Basic_scientific_OCR"),
        ):
            directory = prior / folder / s["id"]
            directory.mkdir(parents=True)
            save(
                directory / "result.json",
                {"sample": s, "text": "متن \\(x^2\\)", "status": "completed"},
            )
            directory = prior / "structured-v2" / structured
            directory.mkdir(parents=True, exist_ok=True)
            save(directory / f"q{n:03d}.json", {"math": [], "tables": [], "figures": []})
    path = prior / "manifest.json"
    save(path, manifest)
    args = Namespace(
        manifest=path,
        output=tmp_path / "out",
        questions=[28, 37, 55, 76],
        live=False,
        model=None,
        free_tier_evidence=None,
        cache=tmp_path / "cache",
    )
    return args, manifest


def evidence(tmp_path, **changes):
    artifact = tmp_path / "account-evidence.txt"
    if not artifact.exists():
        artifact.write_text("TEST FIXTURE, not real account evidence", encoding="utf-8")
    value = {
        "checked_at": AT.isoformat(),
        "tier": "free",
        "billing_enabled": False,
        "api_key_project_confirmed": True,
        "model": MODEL,
        "project_id": "test-project",
        "reviewer": "Test fixture",
        "remaining_free_requests": 4,
        "free_requests_per_minute": 4,
        "source_url": "https://aistudio.google.com/usage?tab=rate-limit",
        "evidence_file": artifact.name,
        "evidence_sha256": digest(artifact),
    }
    value.update(changes)
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def transcription():
    return {
        "visible_question_number": None,
        "statement": {
            "text": "متن \\(x_1^2\\)\nSecond paragraph <script>alert(1)</script>",
            "bbox": [0, 0, 1000, 400],
            "uncertainty": [],
        },
        "options": [
            {
                "slot": 2,
                "printed_marker": "۲)",
                "text": "[UNREADABLE]",
                "bbox": [500, 500, 1000, 600],
                "uncertainty": ["unclear symbol"],
            }
        ],
        "regions": [
            {
                "kind": "figure",
                "text": None,
                "latex": None,
                "rows": None,
                "associated_option": None,
                "bbox": [0, 600, 1000, 1000],
                "uncertainty": ["unverified localization"],
            }
        ],
        "adjacent_question_regions": [],
        "warnings": ["Incomplete source"],
    }


def response(data=None, finish="STOP"):
    return types.GenerateContentResponse.model_validate(
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": json.dumps(
                                    data or transcription(),
                                    ensure_ascii=False,
                                )
                            }
                        ]
                    },
                    "finish_reason": finish,
                }
            ],
            "usage_metadata": {
                "prompt_token_count": 100,
                "candidates_token_count": 50,
                "thoughts_token_count": 10,
                "total_token_count": 160,
            },
            "model_version": MODEL,
        }
    )


class FakeClient:
    def __init__(self, value=None, failure=None):
        self.models = self
        self.value = value or response()
        self.failure = failure
        self.calls = []
        self.closed = False

    def list(self, **kwargs):
        return SimpleNamespace(
            page=[SimpleNamespace(name="models/" + MODEL, supported_actions=["generateContent"])],
            config={},
        )

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if self.failure:
            raise self.failure
        return self.value

    def close(self):
        self.closed = True


def forbidden_client(*args, **kwargs):
    pytest.fail("Dry-run / failed gate constructed an API client")


@pytest.mark.parametrize("key_present", [True, False])
def test_dry_run_never_creates_client_or_attempt(inputs, monkeypatch, key_present):
    args, manifest = inputs
    monkeypatch.setenv("GEMINI_API_KEY", KEY if key_present else "")
    before = {s["image_path"]: digest(s["image_path"]) for s in manifest["samples"]}
    result = cli.execute(args, forbidden_client)
    assert result["generation_requests"] == result["model_list_requests"] == 0
    assert result["project_free_tier"] == "NOT_VERIFIED"
    assert result["selected_model"] is None
    assert all(v is None for v in result["metrics"].values())
    assert not args.cache.exists()
    usage = read(args.output / "token-usage.json")
    assert usage["actual_run_token_totals"] is None
    assert len(usage["token_usage_returned"]) == 4
    assert KEY not in (args.output / "comparison.html").read_text(encoding="utf-8")
    assert before == {s["image_path"]: digest(s["image_path"]) for s in manifest["samples"]}


def test_live_missing_key_does_not_fallback_to_google_key(inputs, monkeypatch):
    args, _ = inputs
    args.live = True
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", KEY)
    assert cli.execute(args, forbidden_client)["status"] == "BLOCKED_CREDENTIALS_UNAVAILABLE"


@pytest.mark.parametrize("numbers", [[], [28, 28], [28, 37, 55, 76, 99]])
def test_first_run_cap_and_duplicates(inputs, numbers):
    args, manifest = inputs
    with pytest.raises(Blocked):
        cli.select(manifest, numbers)


@pytest.mark.parametrize(
    "change",
    [
        {"billing_enabled": True},
        {"tier": "paid"},
        {"api_key_project_confirmed": False},
        {"remaining_free_requests": 3},
        {"model": "gemini-4-carbon"},
        {"checked_at": (AT - timedelta(days=2)).isoformat()},
        {"checked_at": (AT + timedelta(minutes=1)).isoformat()},
        {"evidence_sha256": "wrong"},
        {"source_url": "https://example.com"},
        {"reviewer": ""},
    ],
)
def test_account_evidence_fail_closed(tmp_path, change):
    with pytest.raises(Blocked):
        free_tier_gate(MODEL, evidence(tmp_path, **change), 4, at=AT)


def test_public_policy_and_model_list_are_not_account_evidence(tmp_path):
    assert discover(FakeClient(), MODEL)["establishes_free_tier"] is False
    with pytest.raises(Blocked):
        free_tier_gate(MODEL, None, 4, at=AT)
    with pytest.raises(Blocked):
        free_tier_gate("arbitrary-flash", evidence(tmp_path), 4, at=AT)
    with pytest.raises(Blocked):
        free_tier_gate(MODEL, evidence(tmp_path), 4, at=AT + timedelta(days=8))


def test_evidence_is_attestation_not_programmatic_billing_check(tmp_path):
    result = free_tier_gate(MODEL, evidence(tmp_path), 4, at=AT)
    assert result["status"] == "HUMAN_CONFIRMED_ACCOUNT_EVIDENCE"
    assert result["programmatic_billing_verification"] is False


def test_live_unconfirmed_project_zero_network(inputs, monkeypatch):
    args, _ = inputs
    args.live, args.model = True, MODEL
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    assert cli.execute(args, forbidden_client)["status"] == "BLOCKED_PROJECT_FREE_TIER_UNCONFIRMED"


def test_success_cache_and_prompt_identity(inputs):
    args, manifest = inputs
    client = FakeClient()
    sample = manifest["samples"][0]
    first = generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    second = generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    assert first["status"] == second["status"] == "SUCCESS_UNVERIFIED"
    assert len(client.calls) == 1 and second["cached"]
    assert second["generation_requests"] == 0
    assert first["transcription"]["options"] == transcription()["options"]
    assert first["transcription"]["statement"]["text"] == transcription()["statement"]["text"]
    assert first["usage"]["thoughts_token_count"] == 10
    assert identity(MODEL, sample)[0] != identity("different-model", sample)[0]
    assert first["export_eligible"] is False and first["accuracy_verified"] is False
    call = client.calls[0]
    assert call["contents"][1].inline_data.data == Path(sample["image_path"]).read_bytes()
    assert call["config"].max_output_tokens == CONFIG["max_output_tokens"]
    assert not call["config"].tools


@pytest.mark.parametrize("failure", [TimeoutError(KEY), RuntimeError(KEY)])
def test_failed_request_never_resends_or_logs_key(inputs, failure):
    args, manifest = inputs
    client = FakeClient(failure=failure)
    sample = manifest["samples"][0]
    result = generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    assert result["status"] == "REQUEST_FAILED" and result["usage"] is None
    assert KEY not in json.dumps(result)
    with pytest.raises(Blocked, match="PREVIOUS_ATTEMPT"):
        generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    assert len(client.calls) == 1
    assert not list(args.cache.glob("*.success.json"))


@pytest.mark.parametrize("status", [429, 500, 503])
def test_real_sdk_transport_has_one_attempt_and_redacts_errors(inputs, status, caplog):
    args, manifest = inputs
    attempts = []

    def handler(request):
        attempts.append(request)
        return httpx.Response(
            status, json={"error": {"code": status, "message": KEY, "status": "RESOURCE_EXHAUSTED"}}
        )

    with sdk_client(KEY, httpx.MockTransport(handler)) as client:
        record = generate_once(
            client, MODEL, manifest["samples"][0], manifest["source"], args.cache, KEY
        )
    assert len(attempts) == 1
    assert record["error"]["http_status"] == status
    assert record["error"]["api_status"] == "RESOURCE_EXHAUSTED"
    assert "[REDACTED]" in record["error"]["api_message"]
    assert record["error"]["duration_seconds"] >= 0
    assert KEY not in json.dumps(record) and KEY not in caplog.text
    assert record["usage"] is None


def test_real_sdk_payload_json_inline_source_and_fixed_endpoint(inputs):
    args, manifest = inputs
    requests = []

    def handler(request):
        requests.append(request)
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "models/" + MODEL,
                            "supportedGenerationMethods": ["generateContent"],
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {"parts": [{"text": json.dumps(transcription())}]},
                        "finishReason": "STOP",
                    }
                ],
                "modelVersion": MODEL,
                "usageMetadata": {
                    "promptTokenCount": 10,
                    "candidatesTokenCount": 20,
                    "totalTokenCount": 30,
                },
            },
        )

    with sdk_client(KEY, httpx.MockTransport(handler)) as client:
        assert discover(client, MODEL)["status"] == "AVAILABLE"
        record = generate_once(
            client, MODEL, manifest["samples"][0], manifest["source"], args.cache, KEY
        )
    assert record["status"] == "SUCCESS_UNVERIFIED"
    assert len(requests) == 2
    assert all(r.url.host == "generativelanguage.googleapis.com" for r in requests)
    body = json.loads(requests[1].content)
    parts = body["contents"][0]["parts"]
    assert (
        base64.urlsafe_b64decode(parts[1]["inlineData"]["data"])
        == Path(manifest["samples"][0]["image_path"]).read_bytes()
    )
    assert body["generationConfig"]["responseJsonSchema"]["type"] == "object"
    assert "q028" not in parts[0]["text"]


@pytest.mark.parametrize("finish", ["MAX_TOKENS", "SAFETY"])
def test_truncation_or_safety_never_repairs_or_caches(inputs, finish):
    args, manifest = inputs
    client = FakeClient(value=response(finish=finish))
    record = generate_once(
        client, MODEL, manifest["samples"][0], manifest["source"], args.cache, KEY
    )
    assert record["status"] == "INCOMPLETE_OR_SAFETY_BLOCKED_RESPONSE"
    assert record["transcription"] is None and record["usage"] is not None
    assert len(client.calls) == 1 and not list(args.cache.glob("*.success.json"))


def test_invalid_json_no_repair(inputs):
    args, manifest = inputs
    client = FakeClient(value=response(data={"answer": 3}))
    result = generate_once(
        client, MODEL, manifest["samples"][0], manifest["source"], args.cache, KEY
    )
    assert result["status"] == "INVALID_STRUCTURED_RESPONSE"
    assert len(client.calls) == 1


def test_visual_trace_crop_and_overlay_preserve_original(inputs):
    args, manifest = inputs
    args.output.mkdir()
    sample = manifest["samples"][0]
    before = digest(sample["image_path"])
    record = generate_once(FakeClient(), MODEL, sample, manifest["source"], args.cache, KEY)
    materialize(record, args.output)
    region = record["transcription"]["regions"][0]
    assert region["source_trace"]["page"] == sample["page_number"]
    assert region["source_trace"]["image_rect_pixels"] == [0, 480, 1600, 800]
    assert region["source_trace"]["bbox_points"] == [10, 135.2, 394, 212]
    assert region["asset"]["width"] == 1200
    assert digest(args.output / region["asset"]["path"]) == region["asset"]["sha256"]
    assert (args.output / record["overlay"]).exists()
    assert digest(sample["image_path"]) == before


def test_duplicate_slots_or_invalid_bbox_rejected():
    data = transcription()
    data["options"].append(copy.deepcopy(data["options"][0]))
    with pytest.raises(ValueError):
        Transcription.model_validate(data)
    data = transcription()
    data["regions"][0]["bbox"] = [800, 0, 500, 1000]
    with pytest.raises(ValueError):
        Transcription.model_validate(data)


def test_live_batch_stops_first_failure_and_escapes_html(inputs, tmp_path, monkeypatch):
    args, _ = inputs
    args.live, args.model = True, MODEL
    args.free_tier_evidence = evidence(tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setattr(cli, "free_tier_gate", lambda m, p, c: free_tier_gate(m, p, c, at=AT))
    client = FakeClient(failure=RuntimeError(KEY))
    summary = cli.execute(args, lambda _: client)
    assert summary["generation_requests"] == 1 and len(client.calls) == 1 and client.closed
    assert summary["status"] == "REQUEST_FAILED"
    assert read(args.output / "q037_300dpi.json")["status"] == "NOT_RUN_BATCH_STOPPED"
    assert read(args.output / "token-usage.json")["actual_run_token_totals"] is None
    report = (args.output / "comparison.html").read_text(encoding="utf-8")
    assert KEY not in report


def test_successful_live_mock_has_four_calls_xss_safe_report(inputs, tmp_path, monkeypatch):
    args, _ = inputs
    args.live, args.model = True, MODEL
    args.free_tier_evidence = evidence(tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setattr(cli, "free_tier_gate", lambda m, p, c: free_tier_gate(m, p, c, at=AT))
    client = FakeClient()
    summary = cli.execute(args, lambda _: client)
    assert summary["status"] == "COMPLETED_UNVERIFIED" and len(client.calls) == 4
    report = (args.output / "comparison.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in report
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in report
    assert (
        read(args.output / "token-usage.json")["actual_run_token_totals"]["total_token_count"]
        == 640
    )


def test_previous_output_and_modified_inputs_are_not_overwritten(inputs):
    args, manifest = inputs
    args.output.mkdir()
    (args.output / "keep.txt").write_text("keep")
    with pytest.raises(FileExistsError):
        cli.execute(args, forbidden_client)
    assert (args.output / "keep.txt").read_text() == "keep"
    Path(manifest["samples"][0]["image_path"]).write_bytes(b"changed")
    with pytest.raises(Blocked, match="CHECKSUM"):
        cli.select(manifest, args.questions)


def test_crash_reservation_prevents_unobserved_second_request(inputs):
    args, manifest = inputs
    sample = manifest["samples"][0]
    key, parameters = identity(MODEL, sample)
    args.cache.mkdir()
    save(args.cache / (key + ".attempt.json"), {"identity": parameters})
    client = FakeClient()
    with pytest.raises(Blocked, match="PREVIOUS_ATTEMPT"):
        generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    assert client.calls == []


def test_dotenv_never_enters_benchmark_artifacts(inputs, monkeypatch):
    from gemini_eval import config

    args, _ = inputs
    secret = b"synthetic-artifact-exclusion-fixture"
    path = args.manifest.parent / ".env"
    path.write_bytes(b"GEMINI_API_KEY=" + secret + b"\n")
    monkeypatch.setattr(config, "ENV_FILE", path)
    summary = cli.execute(args, forbidden_client)
    assert summary["generation_requests"] == summary["model_list_requests"] == 0
    assert summary["GEMINI_API_KEY_present"] is True
    for artifact in args.output.rglob("*"):
        if artifact.is_file():
            assert not any(part == ".env" or part.startswith(".env.") for part in artifact.parts)
            assert secret not in artifact.read_bytes()
    assert path.read_bytes() == b"GEMINI_API_KEY=" + secret + b"\n"


def test_corrupt_cache_never_regenerates(inputs):
    args, manifest = inputs
    sample = manifest["samples"][0]
    client = FakeClient()
    generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    path = next(args.cache.glob("*.success.json"))
    stored = read(path)
    stored["transcription"]["statement"]["text"] = "tampered"
    path.write_text(json.dumps(stored), encoding="utf-8")
    with pytest.raises(Blocked, match="CACHE_INVALID"):
        generate_once(client, MODEL, sample, manifest["source"], args.cache, KEY)
    assert len(client.calls) == 1
