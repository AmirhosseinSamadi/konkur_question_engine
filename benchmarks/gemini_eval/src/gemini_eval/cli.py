import argparse
import importlib.metadata
import os
import re
import sys
from pathlib import Path

from PIL import Image

from gemini_eval.adapter import discover, empty_record, generate_once, materialize, sdk_client
from gemini_eval.config import configure_api_key
from gemini_eval.core import Blocked, digest, now, read, safe_error, save
from gemini_eval.report import compare
from gemini_eval.safety import POLICY, free_tier_gate

DEFAULT_NUMBERS = [28, 37, 55, 76]


def select(manifest, numbers):
    if not (1 <= len(numbers) <= 4) or len(numbers) != len(set(numbers)):
        raise Blocked("FIRST_RUN_REQUIRES_ONE_TO_FOUR_UNIQUE_QUESTIONS")
    if digest(manifest["source"]["path"]) != manifest["source"]["sha256"]:
        raise Blocked("SOURCE_PDF_CHECKSUM_MISMATCH")
    samples = []
    for number in numbers:
        matches = [s for s in manifest["samples"] if s["requested_printed_number"] == number]
        if len(matches) != 1:
            raise Blocked("SAMPLE_MISSING_OR_AMBIGUOUS")
        s = matches[0]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", s["id"]):
            raise Blocked("INVALID_SAMPLE_IDENTIFIER")
        if digest(s["image_path"]) != s["image_sha256"]:
            raise Blocked("IMAGE_CHECKSUM_MISMATCH")
        with Image.open(s["image_path"]) as image:
            image.verify()
        with Image.open(s["image_path"]) as image:
            if image.format != "PNG" or image.size != (s["width_pixels"], s["height_pixels"]):
                raise Blocked("IMAGE_FORMAT_OR_DIMENSIONS_MISMATCH")
        if len(s["pixel_to_unrotated_points"]) != 6:
            raise Blocked("SOURCE_COORDINATE_TRANSFORM_MISSING")
        samples.append(s)
    return samples


def execute(args, client_factory=sdk_client):
    manifest = read(args.manifest)
    samples = select(manifest, args.questions)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    credential_present = configure_api_key()
    status = "DRY_RUN" if credential_present else "BLOCKED_CREDENTIALS_UNAVAILABLE"
    records = [empty_record(s, manifest["source"], args.model, status) for s in samples]
    summary = {
        "created_at": now(),
        "mode": "live" if args.live else "dry-run",
        "status": status,
        "GEMINI_API_KEY_present": credential_present,
        "project_free_tier": "NOT_VERIFIED",
        "selected_model": None,
        "model_discovery": "NOT_EXECUTED",
        "model_list_requests": 0,
        "generation_requests": 0,
        "sdk": importlib.metadata.version("google-genai"),
        "public_policy": POLICY,
        "source_manifest_sha256": digest(args.manifest),
        "independently_verified_transcriptions": 0,
        "metrics": {
            k: None
            for k in (
                "cer",
                "wer",
                "math_fidelity",
                "table_accuracy",
                "figure_completeness",
                "invented_content",
            )
        },
    }
    client = None
    try:
        if args.live:
            if not credential_present:
                raise Blocked("CREDENTIALS_UNAVAILABLE")
            evidence = free_tier_gate(args.model, args.free_tier_evidence, len(samples))
            summary["project_free_tier"] = evidence
            client = client_factory(os.environ["GEMINI_API_KEY"])
            summary["model_list_requests"] = 1
            discovery = discover(client, args.model)
            save(output / "model-discovery.json", discovery)
            summary["model_discovery"] = discovery["status"]
            if discovery["status"] != "AVAILABLE":
                raise Blocked("MODEL_UNAVAILABLE_OR_DISCOVERY_INCOMPLETE")
            summary["selected_model"] = args.model
            cache = Path(args.cache).resolve()
            for i, sample in enumerate(samples):
                record = generate_once(
                    client,
                    args.model,
                    sample,
                    manifest["source"],
                    cache,
                    os.environ["GEMINI_API_KEY"],
                )
                records[i] = record
                # Stop the batch on any error; never repair JSON, switch models or retry.
                if record["status"] != "SUCCESS_UNVERIFIED":
                    summary["status"] = record["status"]
                    for pending in records[i + 1 :]:
                        pending["status"] = "NOT_RUN_BATCH_STOPPED"
                    break
            else:
                summary["status"] = "COMPLETED_UNVERIFIED"
    except Blocked as exc:
        summary["status"] = "BLOCKED_" + str(exc)
        for record in records:
            if record["status"] in (status, "NOT_RUN"):
                record["status"] = summary["status"]
    except Exception as exc:
        summary.update(status="REQUEST_FAILED", error=safe_error(exc))
        for record in records:
            if record["status"] in (status, "NOT_RUN"):
                record["status"] = "NOT_RUN_BATCH_STOPPED"
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
    summary["generation_requests"] = sum(r["generation_requests"] for r in records)
    summary["cache_hits"] = sum(r["cached"] for r in records)
    for record in records:
        materialize(record, output)
        save(output / (record["sample_id"] + ".json"), record)
    usage = {
        "generation_requests": summary["generation_requests"],
        "model_list_requests": summary["model_list_requests"],
        "token_usage_returned": [
            {"sample_id": r["sample_id"], "cached": r["cached"], "usage": r["usage"]}
            for r in records
        ],
        "actual_run_token_totals": None
        if not summary["generation_requests"]
        or any(r["generation_requests"] and r["usage"] is None for r in records)
        else {
            k: sum(r["usage"].get(k, 0) or 0 for r in records if r["usage"] and not r["cached"])
            for k in (
                "prompt_token_count",
                "candidates_token_count",
                "thoughts_token_count",
                "total_token_count",
            )
        },
        "cost": "NO_API_CALLS"
        if not (summary["generation_requests"] or summary["model_list_requests"])
        else "NOT_ESTIMATED",
        "note": "Null usage means not returned/not run; never an invented zero-token response.",
    }
    save(output / "summary.json", summary)
    save(output / "token-usage.json", usage)
    compare(output, args.manifest, records, summary)
    return summary


def parser():
    p = argparse.ArgumentParser(description="Fail-closed, four-case Gemini vision benchmark")
    p.add_argument("--manifest", type=Path, required=True, help="Existing Phase 3D.1 manifest")
    p.add_argument("--output", type=Path, required=True, help="New directory; never overwritten")
    p.add_argument("--questions", nargs="+", type=int, default=DEFAULT_NUMBERS)
    p.add_argument(
        "--live", action="store_true", help="Opt in; requires key AND Free Tier evidence"
    )
    p.add_argument("--model", help="Exact model name; no automatic selection or fallback")
    p.add_argument("--free-tier-evidence", type=Path)
    p.add_argument("--cache", type=Path, default=Path(__file__).resolve().parents[2] / ".cache")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = execute(args)
        print(
            f"{result['status']}; generation_requests={result['generation_requests']}; "
            f"model_list_requests={result['model_list_requests']}"
        )
        return 2 if args.live and result["status"] != "COMPLETED_UNVERIFIED" else 0
    except Exception:
        # No tracebacks or arbitrary exception strings: API keys never reach stderr.
        print(
            "Benchmark stopped: invalid input, existing output, or local I/O failure.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
