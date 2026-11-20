"""Allowlisted provider diagnostics; never serialize exception/request/header objects."""

import json
import re
from urllib.parse import quote

API_BASE = "https://generativelanguage.googleapis.com"


def redact(value, api_key="", protected=(), limit=4096):
    if not isinstance(value, str):
        return None
    if api_key:
        for secret in (api_key, quote(api_key, safe=""), json.dumps(api_key)[1:-1]):
            value = value.replace(secret, "[REDACTED]")
    # Never retain echoed image bytes, prompt text, body fields or auth headers.
    if re.search(
        r'authorization|bearer\s|inline_?data|"contents"|data:image|x-goog-api-key|'
        r"api[_-]?key\s*[:=]|[A-Za-z0-9+/_-]{256,}={0,2}",
        value,
        re.I,
    ) or any(fragment and fragment in value for fragment in protected):
        return "[REDACTED: possible sensitive request contents]"
    value = re.sub(r"AIza[A-Za-z0-9_-]{20,}", "[REDACTED]", value)
    return value[:limit] + (" [TRUNCATED]" if len(value) > limit else "")


def response_headers(response, api_key=""):
    headers = getattr(response, "headers", {}) or {}
    # Read only this list; cookies, auth, server diagnostics, URLs etc. are omitted.
    ids = {
        name: redact(headers.get(name), api_key, limit=512)
        for name in (
            "x-request-id",
            "x-goog-request-id",
            "x-google-request-id",
            "request-id",
            "x-guploader-uploadid",
            "x-cloud-trace-context",
        )
        if headers.get(name)
    }
    return {
        "request_ids": ids,
        "retry_after": redact(headers.get("retry-after"), api_key, limit=128),
        "content_type": redact(headers.get("content-type"), api_key, limit=128),
    }


def error_diagnostics(exc, *, model=None, api_key="", duration_seconds=None, protected=()):
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    if not isinstance(code, int):
        code = getattr(exc, "code", None)
    # Exception strings and arbitrary attributes are unsafe. Only SDK APIError fields.
    from google.genai.errors import APIError

    status = message = None
    if isinstance(exc, APIError):
        status = redact(exc.status, api_key, protected)
        message = redact(exc.message, api_key, protected)
    endpoint = None
    if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9._-]+", model):
        endpoint = f"{API_BASE}/v1/models/{model}:generateContent"
    return {
        "kind": "REQUEST_FAILED",
        "http_status": code if isinstance(code, int) else None,
        "api_status": status,
        "api_message": message,
        **response_headers(response, api_key),
        "model": model,
        "endpoint": endpoint,
        "duration_seconds": duration_seconds,
        "raw_error_body_policy": "API status/message and allowlisted response headers only",
    }
