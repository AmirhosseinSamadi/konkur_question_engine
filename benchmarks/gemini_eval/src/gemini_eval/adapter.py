"""One inline-image request per case. No tools, uploads, retries or production writes."""

import hashlib
import logging
import math
import time
from pathlib import Path

from PIL import Image, ImageDraw
from pydantic import ValidationError

from gemini_eval.core import Blocked, canonical, digest, now, read, save
from gemini_eval.diagnostics import API_BASE, error_diagnostics
from gemini_eval.schema import Transcription

PROMPT_VERSION = "scientific-transcription/1"
PROMPT = Path(__file__).with_name("prompt.txt").read_text(encoding="utf-8")
CONFIG = {
    "temperature": 0,
    "candidate_count": 1,
    "max_output_tokens": 8192,
    "response_mime_type": "application/json",
    "thinking_config": {"thinking_level": "LOW"},
}


def identity(model, sample):
    value = {
        "model": model,
        "image_sha256": sample["image_sha256"],
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(),
        "schema_sha256": hashlib.sha256(
            canonical(Transcription.model_json_schema()).encode()
        ).hexdigest(),
        "config": CONFIG,
    }
    return hashlib.sha256(canonical(value).encode()).hexdigest(), value


def sdk_client(api_key, transport=None):
    import httpx
    from google import genai
    from google.genai import types

    for name in ("google", "google_genai", "httpx", "httpcore", "httpx2", "httpcore2"):
        logging.getLogger(name).setLevel(logging.CRITICAL)
    # Fixed HTTPS endpoint, no environment proxy/auth/base-url or SDK automatic retries.
    http = httpx.Client(
        transport=transport
        if transport is not None
        else httpx.HTTPTransport(
            retries=0,
            trust_env=False,
        ),
        trust_env=False,
        follow_redirects=False,
        timeout=90,
    )
    try:
        return genai.Client(
            api_key=api_key,
            enterprise=False,
            http_options=types.HttpOptions(
                api_version="v1",
                base_url=API_BASE,
                timeout=90000,
                retry_options=types.HttpRetryOptions(attempts=1),
                httpx_client=http,
            ),
        )
    except Exception:
        http.close()
        raise


def discover(client, model):
    # Accessing .page deliberately avoids the SDK pager's automatic next-page requests.
    page = client.models.list(config={"page_size": 1000})
    rows = [{"name": m.name, "supported_actions": m.supported_actions or []} for m in page.page]
    matches = [r for r in rows if r["name"] == "models/" + model]
    valid = len(matches) == 1 and "generateContent" in matches[0]["supported_actions"]
    return {
        "status": "AVAILABLE" if valid else "MODEL_UNAVAILABLE_OR_DISCOVERY_INCOMPLETE",
        "first_page_only": True,
        "has_more_pages": bool(page.config.get("page_token")),
        "models": rows,
        "establishes_free_tier": False,
    }


def empty_record(sample, source, model, status):
    return {
        "schema_version": "gemini-scientific-benchmark/1",
        "sample_id": sample["id"],
        "requested_printed_number": sample["requested_printed_number"],
        "model": model,
        "status": status,
        "source": {"pdf": source, "sample": sample},
        "generation_requests": 0,
        "cached": False,
        "usage": None,
        "transcription": None,
        "wall_seconds": None,
        "review_status": "unreviewed",
        "accuracy_verified": False,
        "export_eligible": False,
        "warnings": ["No independently verified text reference; accuracy metrics unavailable."],
    }


def generate_once(client, model, sample, source, cache, api_key):
    from google.genai import types

    key, parameters = identity(model, sample)
    cache.mkdir(parents=True, exist_ok=True)
    result = empty_record(sample, source, model, "NOT_RUN")
    cached = cache / (key + ".success.json")
    if cached.exists():
        try:
            stored = read(cached)
            if stored["identity"] != parameters or stored["status"] != "SUCCESS_UNVERIFIED":
                raise ValueError("cache identity mismatch")
            Transcription.model_validate(stored["transcription"])
            if (
                stored["payload_sha256"]
                != hashlib.sha256(canonical(stored["transcription"]).encode()).hexdigest()
            ):
                raise ValueError("cache payload mismatch")
        except (KeyError, ValueError, OSError, TypeError):
            raise Blocked("CACHE_INVALID_NO_AUTOMATIC_REGENERATION") from None
        # Source references belong to this run, not an old identical-image manifest.
        result.update(
            {k: stored[k] for k in ("transcription", "usage", "raw_text", "model_version")}
        )
        result.update(status="SUCCESS_UNVERIFIED", cached=True, cache_key=key)
        return result
    # Durable reservation BEFORE sending. Ambiguous timeout/crash cannot trigger a resend.
    try:
        save(cache / (key + ".attempt.json"), {"identity": parameters, "reserved_at": now()})
    except FileExistsError:
        raise Blocked("PREVIOUS_ATTEMPT_EXISTS_NO_AUTOMATIC_RESEND") from None
    result.update(generation_requests=1, cache_key=key)
    started = time.perf_counter()
    try:
        # Inline original bytes, not a derivative or file upload; one API request total.
        response = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_text(text=PROMPT),
                types.Part.from_bytes(
                    data=Path(sample["image_path"]).read_bytes(),
                    mime_type="image/png",
                ),
            ],
            config=types.GenerateContentConfig(
                **CONFIG,
                response_json_schema=Transcription.model_json_schema(),
            ),
        )
        usage = response.usage_metadata
        result["usage"] = usage.model_dump(mode="json", exclude_none=True) if usage else None
        # Do not persist SDK HTTP headers, requests, signed URLs or exception messages.
        text = response.text or ""
        result["raw_text"] = text.replace(api_key, "[REDACTED]") if api_key else text
        result["model_version"] = response.model_version
        result["finish_reasons"] = [str(c.finish_reason) for c in (response.candidates or [])]
        complete = (
            len(response.candidates or []) == 1
            and str(response.candidates[0].finish_reason).split(".")[-1] == "STOP"
        )
        if not complete:
            result["status"] = "INCOMPLETE_OR_SAFETY_BLOCKED_RESPONSE"
        else:
            try:
                parsed = Transcription.model_validate_json(result["raw_text"])
                result.update(status="SUCCESS_UNVERIFIED", transcription=parsed.model_dump())
            except (ValidationError, ValueError):
                result["status"] = "INVALID_STRUCTURED_RESPONSE"
        if result["status"] == "SUCCESS_UNVERIFIED":
            save(
                cached,
                {
                    **result,
                    "identity": parameters,
                    "payload_sha256": hashlib.sha256(
                        canonical(result["transcription"]).encode()
                    ).hexdigest(),
                },
            )
    except Exception as exc:
        # Known prompt fragments let us reject an error that echoes request content.
        result.update(
            status="REQUEST_FAILED",
            error=error_diagnostics(
                exc,
                model=model,
                api_key=api_key,
                duration_seconds=time.perf_counter() - started,
                protected=tuple(line for line in PROMPT.splitlines() if line),
            ),
        )
    result["wall_seconds"] = time.perf_counter() - started
    return result


def localize(sample, bbox):
    width, height = sample["width_pixels"], sample["height_pixels"]
    x0, y0, x1, y1 = bbox
    rect = [
        math.floor(x0 * width / 1000),
        math.floor(y0 * height / 1000),
        math.ceil(x1 * width / 1000),
        math.ceil(y1 * height / 1000),
    ]
    a, b, c, d, e, f = sample["pixel_to_unrotated_points"]
    corners = [
        (a * x + c * y + e, b * x + d * y + f)
        for x in (rect[0], rect[2])
        for y in (rect[1], rect[3])
    ]
    points = [
        min(p[0] for p in corners),
        min(p[1] for p in corners),
        max(p[0] for p in corners),
        max(p[1] for p in corners),
    ]
    return rect, points


def materialize(result, output):
    """Source-coordinate overlays and actual figure crops, never generated illustrations."""
    data = result["transcription"]
    if data is None:
        return
    sample = result["source"]["sample"]
    assets = output / "assets"
    assets.mkdir(exist_ok=True)
    with Image.open(sample["image_path"]) as original:
        overlay = original.convert("RGB")
        draw = ImageDraw.Draw(overlay)
        regions = [("statement", data["statement"])] if data["statement"] else []
        regions += [("option-" + str(o["slot"]), o) for o in data["options"]]
        regions += [(r["kind"] + "-" + str(i), r) for i, r in enumerate(data["regions"])]
        regions += [
            ("adjacent-" + str(i), r) for i, r in enumerate(data["adjacent_question_regions"])
        ]
        for label, region in regions:
            pixels, points = localize(sample, region["bbox"])
            region["source_trace"] = {
                "page": sample["page_number"],
                "bbox_points": points,
                "image_rect_pixels": pixels,
                "image_sha256": sample["image_sha256"],
                "localization": "model_reported_unverified",
            }
            draw.rectangle(pixels, outline="#d82222", width=3)
            draw.text(
                (pixels[0], pixels[1]), label, fill="#0033aa", stroke_width=1, stroke_fill="white"
            )
            if region.get("kind") == "figure":
                path = assets / (sample["id"] + "-" + label + ".png")
                crop = original.crop(pixels)
                if crop.width > 1200:
                    crop = crop.resize((1200, max(1, round(crop.height * 1200 / crop.width))))
                crop.save(path, format="PNG")
                region["asset"] = {
                    "path": path.relative_to(output).as_posix(),
                    "sha256": digest(path),
                    "width": crop.width,
                    "height": crop.height,
                    "verified": False,
                }
        path = assets / (sample["id"] + "-overlay.png")
        overlay.save(path)
        result["overlay"] = path.relative_to(output).as_posix()
