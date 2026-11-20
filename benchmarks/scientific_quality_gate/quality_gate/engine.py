import hashlib
import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from quality_gate.notation import DIGITS, changes, equations, math_tokens, syntax_issues

RULES = {
    "UNMAPPED_CONTENT": "OCR content has no reliable question/option field mapping.",
    "MISSING_OPTION": "No field is associated with an expected option slot.",
    "EMPTY_FIELD": "Field has neither nonempty text nor an existing linked visual asset.",
    "OPTION_SLOT_CONFLICT": "Duplicate/invalid slot or marker disagrees with declared slot.",
    "OPTION_ARRAY_ORDER": "Stored option sequence disagrees with declared slot sequence.",
    "INTERNAL_REPRESENTATION_CONFLICT": "Unique same-LHS expressions in a field/formula disagree.",
    "CROSS_OUTPUT_MATH_CONFLICT": "Aligned fields have similar structure but different tokens.",
    "CONTROL_CHARACTER_TEXT": "Unexpected control codepoints; possible escaped-text corruption.",
    "SOURCE_BOX_DISAGREEMENT": "Aligned same-page fields claim largely disjoint source rectangles.",
    "REFERENCED_ASSET_INVALID": "A referenced asset is missing, unsafe or has a checksum mismatch.",
    "PEER_VISUAL_COVERAGE": "A peer has a visual asset for this role but this candidate does not.",
    "TABLE_STRUCTURE_REVIEW": "Native table representation has ragged or empty cells.",
    "REPETITIVE_MATH_SEQUENCE": "A short math-token sequence repeats at least twelve times.",
    "DISALLOWED_TEX_COMMAND": "Command is excluded from this conservative offline profile.",
    "COMMAND_OUTSIDE_PROFILE": "Command is outside the static subset; may require extensions.",
    "INCOMPLETE_ROOT_SYNTAX": "Plain-TeX root command has no required of separator.",
    "UNBALANCED_TEX_BRACES": "Static TeX brace balance fails.",
    "UNBALANCED_MATH_DELIMITERS": "Inline/display delimiters are unbalanced or mismatched.",
    "MATH_OUTSIDE_DELIMITERS": "TeX commands in text lack explicit MathJax delimiters.",
    "OPTION_MARKER_INSIDE_MATH": "A trailing option marker is embedded in display math.",
}


def asset_ok(asset):
    root = Path(asset["root"]).resolve()
    name = Path(asset["path"])
    if name.is_absolute() or any(p == ".env" or p.startswith(".env.") for p in name.parts):
        return False, "unsafe asset path"
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        return False, "asset path escapes its declared root"
    if path.suffix.lower() not in (".png", ".webp") or any(
        p == ".env" or p.startswith(".env.") for p in path.parts
    ):
        return False, "asset is outside the PNG/WebP profile or a credential path"
    if not path.is_file():
        return False, "missing file"
    if asset.get("sha256"):
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != asset["sha256"]:
            return False, "checksum mismatch"
    return True, None


def marker_slot(marker):
    if not isinstance(marker, str):
        return None
    match = re.fullmatch(
        r"\s*[\(\)（）、.:\-]*\s*([1-4])\s*[\(\)（）、.:\-]*\s*", marker.translate(DIGITS)
    )
    return int(match[1]) if match else None


def iou(a, b):
    if not a or not b or len(a) != 4 or len(b) != 4:
        return None
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - intersection
    return intersection / union if union > 0 else None


def check_records(records):
    """Input is explicit evidence IR; output never contains a corrected candidate."""
    warnings = []
    align = defaultdict(list)
    peers = defaultdict(list)

    def emit(rule, severity, record, field=None, *, detail=None, related=None):
        field = field or {}
        evidence = [
            {
                "record": record["id"],
                "field": field.get("path", "/"),
                "source": field.get("source", record.get("source", {})),
            }
        ]
        evidence.extend(related or [])
        item = {
            "rule": rule,
            "severity": severity,
            "message": RULES[rule],
            "question": record["question"],
            "record": record["id"],
            "field": field.get("path", "/"),
            "detail": detail or {},
            "provenance": evidence,
            "resolution": "human_review",
            "correct_reading_selected": False,
        }
        payload = json.dumps(item, ensure_ascii=False, sort_keys=True)
        item["id"] = hashlib.sha256(payload.encode()).hexdigest()[:20]
        warnings.append(item)

    for record in records:
        assets = record.get("assets", [])
        valid_roles = set()
        for asset in assets:
            ok, reason = asset_ok(asset)
            if ok:
                valid_roles.add(asset["role"])
            else:
                emit(
                    "REFERENCED_ASSET_INVALID",
                    "high",
                    record,
                    {"path": asset.get("field", "/assets"), "source": asset.get("source", {})},
                    detail={"asset": asset["path"], "reason": reason},
                )
        peers[record["question"]].append((record, valid_roles))
        if record.get("mapping_unresolved"):
            emit("UNMAPPED_CONTENT", "high", record)
        fields = record["fields"]
        options = [f for f in fields if f["role"] == "option"]
        slots = [f.get("slot") for f in options]
        missing = [s for s in range(1, 5) if s not in slots]
        if missing:
            emit("MISSING_OPTION", "high", record, detail={"missing_slots": missing})
        if any(s not in (1, 2, 3, 4) for s in slots) or len(slots) != len(set(slots)):
            emit("OPTION_SLOT_CONFLICT", "high", record, detail={"declared_slots": slots})
        if all(s in (1, 2, 3, 4) for s in slots) and slots != sorted(slots):
            emit("OPTION_ARRAY_ORDER", "medium", record, detail={"declared_slots": slots})
        for field in fields:
            text = field.get("text") or ""
            role = field["role"] if field["role"] != "option" else f"option:{field.get('slot')}"
            if field["role"] != "unassigned" and not text.strip() and role not in valid_roles:
                emit("EMPTY_FIELD", "high", record, field)
            marker = marker_slot(field.get("marker"))
            if marker is not None and field.get("slot") != marker:
                emit(
                    "OPTION_SLOT_CONFLICT",
                    "high",
                    record,
                    field,
                    detail={"declared_slot": field.get("slot"), "printed_marker_slot": marker},
                )
            for rule, severity, detail in syntax_issues(text, field.get("raw_math", False)):
                emit(rule, severity, record, field, detail=detail)
            text_equations = equations(text)
            for formula in field.get("formulae", []):
                raw = formula.get("text") or ""
                for rule, severity, detail in syntax_issues(raw, True):
                    emit(rule, severity, record, formula, detail=detail)
                formula_equations = equations(raw)
                for lhs in sorted(text_equations.keys() & formula_equations.keys()):
                    left, right = text_equations[lhs], formula_equations[lhs]
                    if len(left) != 1 or len(right) != 1:
                        continue
                    diff = changes(left[0], right[0])
                    if diff:
                        emit(
                            "INTERNAL_REPRESENTATION_CONFLICT",
                            "high",
                            record,
                            field,
                            detail={"lhs": lhs, "readings": [text, raw], "differences": diff},
                            related=[
                                {
                                    "record": record["id"],
                                    "field": formula["path"],
                                    "source": formula.get("source", field.get("source", {})),
                                }
                            ],
                        )
            if field.get("comparison_group") and field.get("text"):
                align[(record["question"], field["comparison_group"])].append((record, field))
        for formula in record.get("unassigned_math", []):
            for rule, severity, detail in syntax_issues(formula["text"], True):
                emit(rule, severity, record, formula, detail=detail)
        for table in record.get("tables", []):
            rows = table.get("rows", [])
            if rows and (
                any(len(row) != len(rows[0]) for row in rows)
                or any(cell is None or not str(cell).strip() for row in rows for cell in row)
            ):
                emit("TABLE_STRUCTURE_REVIEW", "medium", record, table)
            for row_index, row in enumerate(rows):
                for col_index, cell in enumerate(row):
                    if isinstance(cell, str):
                        location = {
                            "path": table["path"] + f"/rows/{row_index}/{col_index}",
                            "source": table.get("source", record.get("source", {})),
                        }
                        for rule, severity, detail in syntax_issues(cell):
                            emit(rule, severity, record, location, detail=detail)

    for members in align.values():
        for (left_record, left), (right_record, right) in combinations(members, 2):
            if left_record["id"] == right_record["id"]:
                continue
            ls, rs = left.get("source", {}), right.get("source", {})
            # Explicit scope AND matching original document/page are required.
            if not ls.get("pdf_sha256") or ls.get("pdf_sha256") != rs.get("pdf_sha256"):
                continue
            if ls.get("page") != rs.get("page"):
                continue
            related = [{"record": right_record["id"], "field": right["path"], "source": rs}]
            diff = changes(
                math_tokens(left["text"], left.get("slot")),
                math_tokens(right["text"], right.get("slot")),
            )
            if diff:
                emit(
                    "CROSS_OUTPUT_MATH_CONFLICT",
                    "medium",
                    left_record,
                    left,
                    detail={
                        "readings": [left["text"], right["text"]],
                        "differences": diff,
                        "alignment": "declared field/slot, not independently verified",
                    },
                    related=related,
                )
            overlap = iou(ls.get("bbox_points"), rs.get("bbox_points"))
            if overlap is not None and overlap < 0.2:
                emit(
                    "SOURCE_BOX_DISAGREEMENT",
                    "medium",
                    left_record,
                    left,
                    detail={
                        "iou": overlap,
                        "threshold": 0.2,
                        "note": "Different crop scopes may legitimately disagree.",
                    },
                    related=related,
                )

    for members in peers.values():
        for record, roles in members:
            same_source = [
                (p, r)
                for p, r in members
                if p["id"] != record["id"]
                and p.get("source", {}).get("pdf_sha256")
                == record.get("source", {}).get("pdf_sha256")
                and p.get("source", {}).get("page") == record.get("source", {}).get("page")
            ]
            other_roles = set().union(*(r for p, r in same_source))
            absent = sorted(other_roles - roles)
            if absent:
                emit(
                    "PEER_VISUAL_COVERAGE",
                    "medium",
                    record,
                    detail={
                        "roles_missing_relative_to_peers": absent,
                        "peer_visuals_are_verified_reference": False,
                    },
                    related=[
                        {
                            "record": other["id"],
                            "field": "/assets",
                            "source": other.get("source", {}),
                        }
                        for other, found in same_source
                        if found & set(absent)
                    ],
                )

    warnings.sort(key=lambda w: (w["question"], w["record"], w["field"], w["rule"], w["id"]))
    return {
        "schema_version": "scientific-quality-warnings/1",
        "record_count": len(records),
        "warnings": warnings,
        "record_status": {
            r["id"]: (
                "human_review_required"
                if any(w["record"] == r["id"] for w in warnings)
                else "no_warning_detected_not_proof_of_correctness"
            )
            for r in records
        },
        "correctness_verified": False,
        "corrections_applied": False,
        "live_API_requests": 0,
        "retry_execution": False,
        "rules": RULES,
    }
