import json
from unittest.mock import Mock

import httpx
import pytest
from google.genai.errors import APIError

from gemini_eval.adapter import sdk_client
from gemini_eval.diagnostics import error_diagnostics

KEY = "synthetic-diagnostics-credential"
MODEL = "gemini-3.8-flash"


def api_error(message="The service is unavailable."):
    response = httpx.Response(
        503,
        headers={
            "x-request-id": "req-123",
            "Retry-After": "30",
            "content-type": "application/json",
            "authorization": "Bearer " + KEY,
            "set-cookie": "secret-cookie",
        },
    )
    return APIError(503, {"error": {"status": "UNAVAILABLE", "message": message}}, response)


def test_allowlisted_diagnostics_preserve_provider_evidence():
    value = error_diagnostics(api_error(), model=MODEL, api_key=KEY, duration_seconds=3.5)
    assert value["http_status"] == 503 and value["api_status"] == "UNAVAILABLE"
    assert value["api_message"] == "The service is unavailable."
    assert value["request_ids"] == {"x-request-id": "req-123"}
    assert value["retry_after"] == "30" and value["duration_seconds"] == 3.5
    assert (
        value["endpoint"]
        == "https://generativelanguage.googleapis.com/v1/models/" + MODEL + ":generateContent"
    )
    assert KEY not in json.dumps(value) and "secret-cookie" not in json.dumps(value)


@pytest.mark.parametrize(
    "message",
    [
        "Echo " + KEY,
        "Authorization: Bearer " + KEY,
        '{"contents":[{"inlineData":{"data":"sensitive-image"}}]}',
        "raw-prompt-fixture",
        "a" * 300,
    ],
)
def test_credential_and_payload_redaction(message):
    value = error_diagnostics(
        api_error(message), model=MODEL, api_key=KEY, protected=("raw-prompt-fixture",)
    )
    assert KEY not in json.dumps(value)
    assert "sensitive-image" not in json.dumps(value)
    assert "raw-prompt-fixture" not in json.dumps(value)
    assert "[REDACTED" in value["api_message"]


def test_non_api_exception_never_serializes_its_message():
    value = error_diagnostics(RuntimeError(KEY), model=MODEL, api_key=KEY)
    assert value["api_message"] is None and value["http_status"] is None
    assert value["retry_after"] is None and value["request_ids"] == {}


def test_transport_retries_explicitly_zero(monkeypatch):
    transport = httpx.MockTransport(lambda r: httpx.Response(503))
    factory = Mock(return_value=transport)
    monkeypatch.setattr(httpx, "HTTPTransport", factory)
    with sdk_client(KEY):
        pass
    factory.assert_called_once_with(retries=0, trust_env=False)
