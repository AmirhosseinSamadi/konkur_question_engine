from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from gemini_eval.core import Blocked, digest, read

POLICY = {
    "checked_at": "2026-11-18T00:00:00+00:00",
    "expires_at": "2026-11-25T00:00:00+00:00",
    "models": {
        "gemini-3.8-flash": {
            "image_input": True,
            "structured_output": True,
            "standard_input_free": True,
            "standard_output_free": True,
            "pricing": "https://aistudio.google.com/docs/pricing#gemini-3.8-flash",
            "capabilities": "https://aistudio.google.com/docs/models/gemini-3.8-flash",
        }
    },
}


def free_tier_gate(model, evidence_path, count, at=None):
    """AI Studio account evidence is a human attestation, NOT an SDK billing lookup.

    Both current public pricing and project-specific evidence are required. Listing a
    model or a name containing 'Flash' can never satisfy this gate. No billing mutation.
    """
    at = at or datetime.now(UTC)
    if model not in POLICY["models"]:
        raise Blocked("MODEL_NOT_IN_REVIEWED_FREE_VISION_POLICY")
    if not (
        datetime.fromisoformat(POLICY["checked_at"])
        <= at
        < datetime.fromisoformat(POLICY["expires_at"])
    ):
        raise Blocked("PUBLIC_FREE_TIER_POLICY_NEEDS_REFRESH")
    if not evidence_path:
        raise Blocked("PROJECT_FREE_TIER_UNCONFIRMED")
    try:
        path = Path(evidence_path).resolve()
        evidence = read(path)
        checked = datetime.fromisoformat(evidence["checked_at"])
        valid = (
            checked.tzinfo is not None
            and timedelta(0) <= at - checked <= timedelta(hours=24)
            and evidence["tier"] == "free"
            and evidence["billing_enabled"] is False
            and evidence["api_key_project_confirmed"] is True
            and evidence["model"] == model
            and isinstance(evidence["project_id"], str)
            and bool(evidence["project_id"].strip())
            and isinstance(evidence["reviewer"], str)
            and bool(evidence["reviewer"].strip())
            and type(evidence["remaining_free_requests"]) is int
            and evidence["remaining_free_requests"] >= count
            and evidence["free_requests_per_minute"] >= 1
            and urlparse(evidence["source_url"]).hostname == "aistudio.google.com"
        )
        artifact = (path.parent / evidence["evidence_file"]).resolve()
        valid = valid and artifact.is_file() and digest(artifact) == evidence["evidence_sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Blocked("PROJECT_FREE_TIER_EVIDENCE_INVALID") from None
    if not valid:
        raise Blocked("PROJECT_FREE_TIER_EVIDENCE_INVALID")
    # Do not copy arbitrary evidence fields (could accidentally contain secrets).
    return {
        "status": "HUMAN_CONFIRMED_ACCOUNT_EVIDENCE",
        "programmatic_billing_verification": False,
        "evidence_sha256": digest(path),
        "artifact_sha256": digest(artifact),
        "checked_at": evidence["checked_at"],
        "policy": POLICY,
    }
