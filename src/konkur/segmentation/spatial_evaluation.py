"""Evaluation only: annotation IDs are opaque; no printed-number matching or extraction."""

from collections import Counter
from datetime import datetime
from math import isfinite


def area(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def geometry(actual, reference):
    """Rectangle-union overlap in source PDF points, including all extra candidate pages."""
    total_a = total_b = intersection = 0.0
    per_page = {}
    for page in {s["page"] for s in actual + reference}:
        aa = [s["bbox_points"] for s in actual if s["page"] == page]
        bb = [s["bbox_points"] for s in reference if s["page"] == page]
        xs = sorted({b[i] for b in aa + bb for i in (0, 2)})
        ys = sorted({b[i] for b in aa + bb for i in (1, 3)})
        a = b = inter = 0.0
        for x0, x1 in zip(xs, xs[1:], strict=False):
            for y0, y1 in zip(ys, ys[1:], strict=False):
                x, y = (x0 + x1) / 2, (y0 + y1) / 2
                ina = any(r[0] <= x < r[2] and r[1] <= y < r[3] for r in aa)
                inb = any(r[0] <= x < r[2] and r[1] <= y < r[3] for r in bb)
                cell = (x1 - x0) * (y1 - y0)
                a += cell * ina
                b += cell * inb
                inter += cell * (ina and inb)
        total_a += a
        total_b += b
        intersection += inter
        per_page[str(page)] = inter / (a + b - inter) if a + b - inter else 0
    union = total_a + total_b - intersection
    return {
        "iou": intersection / union if union else 0,
        "reference_coverage": intersection / total_b if total_b else 0,
        "prediction_coverage": intersection / total_a if total_a else 0,
        "intersection_area": intersection,
        "per_page_iou": per_page,
        "strict_boundary_iou": min(per_page.values(), default=0),
    }


def maximum_assignment(scores, threshold=0.5):
    """Maximum-cardinality, then maximum-IoU bipartite matching; no ID/label costs."""
    n = len(scores)
    if not n:
        return []
    real_columns = len(scores[0])
    columns = real_columns + n  # Each reference may independently remain unmatched.
    cost = [[-(n + 1 + s) if s >= threshold else 0 for s in row] + [0] * n for row in scores]
    u, v, p, way = [0.0] * (n + 1), [0.0] * (columns + 1), [0] * (columns + 1), [0] * (columns + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minimum, used = [float("inf")] * (columns + 1), [False] * (columns + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], float("inf"), 0
            for j in range(1, columns + 1):
                if used[j]:
                    continue
                cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < minimum[j]:
                    minimum[j], way[j] = cur, j0
                if minimum[j] < delta:
                    delta, j1 = minimum[j], j
            for j in range(columns + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minimum[j] -= delta
            j0 = j1
            if not p[j0]:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    return [
        (p[j] - 1, j - 1)
        for j in range(1, real_columns + 1)
        if p[j] and scores[p[j] - 1][j - 1] >= threshold
    ]


def valid_span(span, bounds):
    box = span.get("bbox_points")
    page = span.get("page")
    return (
        page in bounds
        and isinstance(box, list)
        and len(box) == 4
        and all(type(v) in (float, int) and isfinite(v) for v in box)
        and box[0] < box[2]
        and box[1] < box[3]
        and box[0] >= bounds[page][0]
        and box[1] >= bounds[page][1]
        and box[2] <= bounds[page][2]
        and box[3] <= bounds[page][3]
    )


def audit_annotations(reference, bounds, source_sha256, annotation_sha256, attestation=None):
    if reference.get("source_sha256") != source_sha256:
        raise ValueError("Annotation/PDF checksum mismatch")
    native_verified = False
    if (
        reference.get("verified") is True
        and reference.get("independent_of_ocr") is True
        and isinstance(reference.get("reviewer"), str)
        and reference["reviewer"].strip()
    ):
        try:
            native_verified = datetime.fromisoformat(reference["verified_at"]).tzinfo is not None
        except (ValueError, TypeError, KeyError):
            pass
    attested = bool(
        attestation
        and attestation.get("reviewed") is True
        and attestation.get("independent_of_ocr") is True
        and attestation.get("annotation_sha256") == annotation_sha256
    )
    verified = native_verified or attested
    ids = [q.get("number") for q in reference["questions"]]
    if any(type(x) not in (int, str) for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("Annotation IDs must be unique scalar identifiers")
    rows, eligible = [], []
    for q in reference["questions"]:
        errors, warnings = [], []
        spans = q.get("spans", [])
        if not spans or not all(valid_span(s, bounds) for s in spans):
            errors.append("missing_or_invalid_question_boundary")
        positions = [o.get("position") for o in q.get("options", [])]
        if len(set(positions)) != len(positions):
            errors.append("duplicate_option_positions")
        if sorted(n for n in positions if type(n) is int) != [1, 2, 3, 4]:
            warnings.append({"code": "four_option_annotations_incomplete", "positions": positions})
        options = []
        for o in q.get("options", []):
            valid = (
                type(o.get("position")) is int
                and o["position"] in range(1, 5)
                and bool(o.get("spans"))
                and all(valid_span(s, bounds) for s in o["spans"])
            )
            if not valid:
                warnings.append(
                    {"code": "missing_or_invalid_option_boundary", "position": o.get("position")}
                )
            elif not errors:
                overlap = geometry(o["spans"], spans)
                if overlap["prediction_coverage"] < 0.999999:
                    overflow = []
                    for s in o["spans"]:
                        box = s["bbox_points"]
                        parents = [p["bbox_points"] for p in spans if p["page"] == s["page"]]
                        overflow.append(
                            min(
                                (
                                    max(
                                        0,
                                        p[0] - box[0],
                                        p[1] - box[1],
                                        box[2] - p[2],
                                        box[3] - p[3],
                                    )
                                    for p in parents
                                ),
                                default=None,
                            )
                        )
                    maximum = max(overflow) if all(v is not None for v in overflow) else None
                    warnings.append(
                        {
                            "code": "option_extends_outside_question",
                            "position": o["position"],
                            "option_fraction_inside": overlap["prediction_coverage"],
                            "maximum_extension_points": maximum,
                            "severity": "minor_border"
                            if maximum is not None and maximum <= 3
                            else "needs_review",
                        }
                    )
                    if maximum is None or maximum > 3:
                        errors.append("question_boundary_materially_excludes_option")
            if valid:
                options.append({"position": o["position"], "spans": o["spans"]})
        row = {
            "annotation_id": q["number"],
            "structurally_valid": not errors,
            "review_confirmed": verified,
            "errors": errors,
            "warnings": warnings,
            "valid_option_count": len(options),
            "source_spans": spans,
        }
        rows.append(row)
        if not errors:
            eligible.append({"id": q["number"], "spans": spans, "options": options})
    # Material overlaps may indicate duplicate annotations; do not silently certify them.
    ambiguous_ids = set()
    for i, a in enumerate(eligible):
        for b in eligible[i + 1 :]:
            overlap = geometry(a["spans"], b["spans"])
            if min(overlap["reference_coverage"], overlap["prediction_coverage"]) >= 0.5:
                ambiguous_ids.update([a["id"], b["id"]])
    if ambiguous_ids:
        for r in rows:
            if r["annotation_id"] in ambiguous_ids:
                r["errors"].append("materially_overlapping_annotations_need_review")
                r["structurally_valid"] = False
        eligible = [q for q in eligible if q["id"] not in ambiguous_ids]
    return {
        "annotation_id_semantics": "opaque sequential IDs; no printed exam numbers used",
        "verification_basis": "separate explicit user attestation"
        if attested
        else "original metadata"
        if native_verified
        else "unverified",
        "review_confirmed": verified,
        "original_verified_flag": reference.get("verified"),
        "original_verified_at": reference.get("verified_at"),
        "reviewer": reference.get("reviewer"),
        "declared_pages": reference.get("pages"),
        "actual_annotated_pages": sorted({s["page"] for q in eligible for s in q["spans"]}),
        "evaluation_scope": "individually annotated question interiors only; "
        "no exhaustive-page assumption",
        "rows": rows,
        "valid_questions": eligible,
        "eligible_for_accuracy": verified,
    }


def contains_point(spans, page, x, y):
    return any(
        s["page"] == page
        and s["bbox_points"][0] <= x <= s["bbox_points"][2]
        and s["bbox_points"][1] <= y <= s["bbox_points"][3]
        for s in spans
    )


def in_scope(spans, rois, anchor=None):
    if anchor:
        box = anchor["bbox_points"]
        if contains_point(rois, anchor["page"], (box[0] + box[2]) / 2, (box[1] + box[3]) / 2):
            return True
    for span in spans:
        box = span["bbox_points"]
        if contains_point(rois, span["page"], (box[0] + box[2]) / 2, (box[1] + box[3]) / 2):
            return True
    return any(geometry(spans, [r])["reference_coverage"] >= 0.5 for r in rois)


def match_regions(references, predictions, threshold=0.5, ambiguity_margin=0.05):
    grid = [[geometry(p["spans"], r["spans"]) for p in predictions] for r in references]
    scores = [[g["iou"] for g in row] for row in grid]
    assigned = maximum_assignment(scores, threshold)
    pairs = []
    for i, j in assigned:
        score = scores[i][j]
        alternatives = [
            (i, k)
            for k in range(len(predictions))
            if k != j
            and scores[i][k] >= threshold
            and abs(scores[i][k] - score) <= ambiguity_margin
        ]
        alternatives += [
            (k, j)
            for k in range(len(references))
            if k != i
            and scores[k][j] >= threshold
            and abs(scores[k][j] - score) <= ambiguity_margin
        ]
        pairs.append(
            {
                "reference_index": i,
                "prediction_index": j,
                **grid[i][j],
                "ambiguous": bool(alternatives),
                "alternative_indices": alternatives,
            }
        )
    return pairs, grid


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def evaluate_spatial(result, audit, detection_iou=0.5, boundary_iou=0.8):
    refs = audit["valid_questions"]
    rois = [s for q in refs for s in q["spans"]]
    candidates = result["candidates"]
    selected = [
        c
        for c in candidates
        if in_scope(c["source_spans"], rois, next(iter(c.get("source_regions", [])), None))
    ]
    preds = [{"id": c["id"], "spans": c["source_spans"]} for c in selected]
    pairs, grid = match_regions(refs, preds, detection_iou)
    certain = [p for p in pairs if not p["ambiguous"]]
    q_map = {p["reference_index"]: selected[p["prediction_index"]]["id"] for p in certain}
    diagnostics = []
    for i, ref in enumerate(refs):
        pair = next((p for p in pairs if p["reference_index"] == i), None)
        contacts = []
        for j, pred in enumerate(selected):
            g = grid[i][j]
            if g["intersection_area"] > 0:
                contacts.append({"candidate_id": pred["id"], **g})
        contacts.sort(key=lambda p: p["iou"], reverse=True)
        split_ids = [
            p["candidate_id"]
            for p in contacts
            if p["prediction_coverage"] >= 0.5 and p["reference_coverage"] >= 0.1
        ]
        diagnostics.append(
            {
                "annotation_id": ref["id"],
                "source_spans": ref["spans"],
                "matched_candidate_id": selected[pair["prediction_index"]]["id"] if pair else None,
                "match": pair,
                "overlapping_candidates": contacts,
                "potential_split_candidate_ids": split_ids if len(split_ids) > 1 else [],
                "status": "ambiguous"
                if pair and pair["ambiguous"]
                else "matched"
                if pair
                else "missing_at_detection_threshold",
            }
        )
    merges = []
    for j, c in enumerate(selected):
        ids = [refs[i]["id"] for i in range(len(refs)) if grid[i][j]["reference_coverage"] >= 0.5]
        if len(ids) > 1:
            merges.append(
                {
                    "candidate_id": c["id"],
                    "annotation_ids": ids,
                    "criterion": "covers at least half of each of two or more annotated questions",
                }
            )
    option_refs = [
        {"id": f"option-{i}-{o['position']}", "question_index": i, "annotation_id": q["id"], **o}
        for i, q in enumerate(refs)
        for o in q["options"]
    ]
    option_preds = []
    outside_options = 0
    for c in candidates:
        for n, o in enumerate(c["options"]):
            spans = o.get("source_spans", [])
            anchor = (
                {"page": spans[0]["page"], "bbox_points": spans[0]["bbox_points"]}
                if spans
                else None
            )
            if spans and in_scope(spans, rois, anchor):
                option_preds.append(
                    {
                        "id": f"{c['id']}/option-{n}",
                        "candidate_id": c["id"],
                        "position": o["position"],
                        "spans": spans,
                        "text_present": bool(o["text"].strip()),
                    }
                )
            else:
                outside_options += 1
    option_pairs, _ = match_regions(option_refs, option_preds, detection_iou)
    option_certain = [p for p in option_pairs if not p["ambiguous"]]
    option_details = []
    for i, ref in enumerate(option_refs):
        pair = next((p for p in option_pairs if p["reference_index"] == i), None)
        pred = option_preds[pair["prediction_index"]] if pair else None
        known_parent = q_map.get(ref["question_index"])
        option_details.append(
            {
                "annotation_id": ref["annotation_id"],
                "position": ref["position"],
                "source_spans": ref["spans"],
                "match": pair,
                "prediction": pred,
                "parent_comparison_available": known_parent is not None,
                "correct_parent": bool(pred and known_parent == pred["candidate_id"]),
                "correct_position": bool(pred and ref["position"] == pred["position"]),
            }
        )
    unambiguous_opts = [o for o in option_details if o["match"] and not o["match"]["ambiguous"]]
    parent_conditional = [o for o in unambiguous_opts if o["parent_comparison_available"]]
    correct_joint = sum(o["correct_parent"] and o["correct_position"] for o in unambiguous_opts)
    verified = audit["eligible_for_accuracy"]
    metrics = {
        "question_detection_precision_scoped": ratio(len(certain), len(selected)),
        "question_detection_recall_annotated": ratio(len(certain), len(refs)),
        "strict_question_boundary_accuracy": ratio(
            sum(p["strict_boundary_iou"] >= boundary_iou for p in certain), len(refs)
        ),
        "option_detection_precision_scoped": ratio(len(option_certain), len(option_preds)),
        "option_detection_recall_annotated": ratio(len(option_certain), len(option_refs)),
        "strict_option_boundary_accuracy": ratio(
            sum(p["strict_boundary_iou"] >= boundary_iou for p in option_certain), len(option_refs)
        ),
        "option_parent_association_given_question_and_option_detected": ratio(
            sum(o["correct_parent"] for o in parent_conditional), len(parent_conditional)
        ),
        "option_label_accuracy_given_detected": ratio(
            sum(o["correct_position"] for o in unambiguous_opts), len(unambiguous_opts)
        ),
        "end_to_end_correct_parent_and_position": ratio(correct_joint, len(option_refs)),
        "whole_exam_precision": None,
        "whole_exam_recall": None,
    }
    if not verified:
        metrics = dict.fromkeys(metrics)
    return {
        "status": "scored_user_attested_scope" if verified else "diagnostic_only_unverified",
        "id_matching": "spatial_only; annotation number fields are opaque IDs; "
        "candidate numbers are never read",
        "scope": audit["evaluation_scope"],
        "thresholds": {
            "detection_iou": detection_iou,
            "strict_boundary_iou": boundary_iou,
            "ambiguity_margin": 0.05,
        },
        "metric_policy": "One-to-one maximum-cardinality then maximum-IoU matching. "
        "Ambiguous pairs do not count as confirmed true positives; denominators retain them "
        "(conservative lower bounds).",
        "counts": {
            "annotated_questions": len(refs),
            "annotated_options": len(option_refs),
            "predictions_in_scope": len(selected),
            "predictions_outside_scope_not_errors": len(candidates) - len(selected),
            "confirmed_question_matches": len(certain),
            "ambiguous_question_pairs": len(pairs) - len(certain),
            "unmatched_annotations_at_threshold": len(refs) - len(pairs),
            "unmatched_candidates_in_scope": len(selected) - len(pairs),
            "option_predictions_in_scope": len(option_preds),
            "option_predictions_outside_scope": outside_options,
            "confirmed_option_matches": len(option_certain),
            "ambiguous_option_pairs": len(option_pairs) - len(option_certain),
            "unmatched_annotated_options": len(option_refs) - len(option_pairs),
            "extra_option_predictions_in_scope": len(option_preds) - len(option_pairs),
            "conditional_parent_denominator": len(parent_conditional),
            "correct_parent_and_position": correct_joint,
            "potential_merge_candidates": len(merges),
            "potential_split_annotations": sum(
                bool(d["potential_split_candidate_ids"]) for d in diagnostics
            ),
        },
        "metrics": metrics,
        "question_diagnostics": diagnostics,
        "option_diagnostics": option_details,
        "potential_merges": merges,
        "extra_candidate_ids_in_scope": [
            c["id"]
            for j, c in enumerate(selected)
            if j not in {p["prediction_index"] for p in pairs}
        ],
        "out_of_scope_candidate_ids": [c["id"] for c in candidates if c not in selected],
        "reference_validation_warning_counts": dict(
            Counter(w["code"] for r in audit["rows"] for w in r["warnings"])
        ),
        "academic_text_accuracy": None,
    }
