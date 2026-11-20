"""Apply source-audited draft assets/tables through the existing review store."""

import argparse
import copy
import json
from pathlib import Path

from konkur.review.content import ContentWorkspace
from konkur.review.content_schemas import CropRequest
from konkur.review.quality import field_value, visual_audit
from konkur.review.schemas import SaveReview
from konkur.review.source import Handoff, digest
from konkur.review.store import ReviewError, ReviewStore


def put_field(record, field, value):
    if field.startswith("options."):
        record["options"][int(field.split(".")[1])] = value
    else:
        record[field] = value


def complete_visuals(content, reviewer):
    """Idempotent additions; conflicting manual edits or approvals are never overwritten."""
    result = []
    for qid, entry in visual_audit()["questions"].items():
        figures = [figure for figure in entry["figures"] if not figure.get("existing")]
        if not figures and not entry["edits"]:
            continue
        snapshot = content.store.get(qid)
        record = copy.deepcopy(snapshot["record"])
        expected = copy.deepcopy(content.source.records[qid])
        for field, text in entry["edits"].items():
            put_field(expected, field, text)
        # Before any mutation, calculate desired field content and guard manual edits.
        value = content.question(qid)
        planned = {asset["path"]: index for index, asset in enumerate(value["assets"])}
        for figure in figures:
            if figure["path"] not in planned:
                planned[figure["path"]] = len(planned)
            token = "{{img:" + str(planned[figure["path"]]) + "}}"
            field = figure["field"]
            text = field_value(expected, field)
            if token not in text:
                position = text.find("<img")
                position = position if position >= 0 else len(text)
                put_field(expected, field, text[:position] + "\n" + token + "\n" + text[position:])
        fields = set(entry["edits"]) | {figure["field"] for figure in figures}
        if all(
            field_value(record, field) == field_value(expected, field) for field in fields
        ) and all(
            figure["path"] in {asset["path"] for asset in value["assets"]}
            and (content.image_root / figure["path"]).is_file()
            for figure in figures
        ):
            result.append({"id": qid, "action": "already-applied"})
            continue
        if snapshot["status"] == "verified":
            result.append(
                {
                    "id": qid,
                    "action": "preserved-approved-review",
                    "reason": "Source correction requires explicit reviewer handling; "
                    "no record/history overwritten",
                }
            )
            continue
        for field in fields:
            if field_value(record, field) not in (
                field_value(content.source.records[qid], field),
                field_value(expected, field),
            ):
                raise ReviewError(
                    "Existing manual field edit requires comparison: " + qid + "/" + field
                )
        for figure in figures:
            source = content.source.assets[figure["source"]]
            if digest(source) != figure["source_sha256"]:
                raise ReviewError("Audited source changed: " + figure["source"])
            x, y, width, height = figure["rect"]
            saved = content.crop(
                qid,
                CropRequest(
                    revision=content.question(qid)["revision"],
                    reviewer=reviewer,
                    source=figure["source"],
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    alt=figure["alt"],
                ),
            )
            if saved["asset"]["sha256"] != figure["asset_sha256"]:
                raise ReviewError("Crop differs from visually audited source region: " + qid)
        for field in fields:
            put_field(record, field, field_value(expected, field))
        notes = snapshot["reviewer_notes"]
        notes += (
            "\nPhase 2D: exact source figure crops / source-compared HTML tables or literal code. "
            "Source correction, where present: "
            + json.dumps(entry.get("source_correction"), ensure_ascii=False)
            + ". See frozen visual-audit.json and source coordinates. UNVERIFIED DRAFT; "
            "not independent approval. All source findings remain explicitly recorded."
        )
        content.store.save(
            qid,
            SaveReview(
                revision=snapshot["revision"],
                record=record,
                status="draft",
                reviewer=reviewer,
                reviewer_notes=notes.strip(),
                acknowledged_flags=snapshot["acknowledged_flags"],
            ),
        )
        result.append({"id": qid, "action": "draft-saved", "fields": sorted(fields)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--handoff", type=Path, default="data/handoff/1404/Konkur1404_Phase1")
    parser.add_argument("--reviewer", required=True)
    parser.add_argument(
        "--apply", action="store_true", help="Save new drafts; default is read-only"
    )
    args = parser.parse_args()
    store = ReviewStore(Handoff(args.handoff), args.workspace)
    try:
        content = ContentWorkspace(store)
        if args.apply:
            result = complete_visuals(content, args.reviewer)
        else:
            result = [content.completeness(qid) for qid in content.source.records]
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    finally:
        store.engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
