"""Scoped reference evaluation; coverage is always kept separate from accuracy."""

from collections import Counter
from datetime import datetime
from math import isfinite


def coverage(result, expected_numbers=None):
    candidates = result["candidates"]
    numbers = Counter(c["number"] for c in candidates if c["number"] is not None)
    four = sum(
        not c["missing_option_positions"]
        and not c["duplicate_option_positions"]
        and all(o["text"].strip() for o in c["options"])
        for c in candidates
    )
    return {
        "candidate_count": len(candidates),
        "numbered_candidates": sum(numbers.values()),
        "unique_observed_numbers": sorted(numbers),
        "unnumbered_candidates": sum(c["number"] is None for c in candidates),
        "missing_expected_numbers": sorted(set(expected_numbers or []) - set(numbers)),
        "out_of_expected_range": sorted(set(numbers) - set(expected_numbers))
        if expected_numbers is not None
        else None,
        "duplicate_observed_numbers": {str(n): count for n, count in numbers.items() if count > 1},
        "four_option_candidates": four,
        "four_option_coverage": four / len(candidates) if candidates else 0,
        "content_status_counts": dict(Counter(c["completeness_status"] for c in candidates)),
        "human_review_required": len(candidates),
        "autoapproved_count": 0,
        "region_assignment_counts": dict(
            Counter(r["role"] for r in result["region_assignments"].values())
        ),
        "source_traceability_coverage": sum(bool(c["source_regions"]) for c in candidates)
        / len(candidates)
        if candidates
        else 0,
        "meaning": "Machine coverage only; OCR numbers can be truncated/wrong. No accuracy claim.",
    }


def iou(a, b):
    def area(r):
        return max(0, r[2] - r[0]) * max(0, r[3] - r[1])

    intersection = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    union = area(a) + area(b) - intersection
    return intersection / union if union else 0


def span_iou(actual, reference):
    if {s["page"] for s in actual} != {s["page"] for s in reference}:
        return 0
    scores = []
    for page in {s["page"] for s in reference}:
        aa = [s["bbox_points"] for s in actual if s["page"] == page]
        bb = [s["bbox_points"] for s in reference if s["page"] == page]
        xs = sorted({b[x] for b in aa + bb for x in [0, 2]})
        ys = sorted({b[y] for b in aa + bb for y in [1, 3]})
        intersection, union = 0, 0
        for x0, x1 in zip(xs, xs[1:], strict=False):
            for y0, y1 in zip(ys, ys[1:], strict=False):
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                in_a = any(b[0] <= cx < b[2] and b[1] <= cy < b[3] for b in aa)
                in_b = any(b[0] <= cx < b[2] and b[1] <= cy < b[3] for b in bb)
                area = (x1 - x0) * (y1 - y0)
                union += area * (in_a or in_b)
                intersection += area * (in_a and in_b)
        scores.append(intersection / union if union else 0)
    return min(scores, default=0)


def evaluate(result, reference=None):
    empty = {
        "status": "not_scored",
        "question_number_precision": None,
        "question_number_recall": None,
        "boundary_accuracy": None,
        "option_boundary_accuracy": None,
        "option_association_accuracy": None,
        "reading_order_errors": None,
        "independently_verified_matches": [],
        "scope": None,
    }
    if reference is None or reference.get("verified") is not True:
        return empty | {"reason": "No independently verified reference supplied"}
    if reference["source_sha256"] != result["source"]["sha256"]:
        raise ValueError("Reference source checksum mismatch")
    reviewer = reference.get("reviewer")
    if (
        not isinstance(reviewer, str)
        or not reviewer.strip()
        or reference.get("independent_of_ocr") is not True
    ):
        raise ValueError("Independent reference reviewer/provenance required")
    timestamp = datetime.fromisoformat(reference.get("verified_at") or "")
    if timestamp.tzinfo is None:
        raise ValueError("Reference verification timestamp needs timezone")
    if reference.get("scope") != "complete_selected_pages":
        raise ValueError("Precision requires exhaustive annotations on declared pages")
    pages = set(reference["pages"])
    if not pages or not pages <= set(result["selected_pages"]):
        raise ValueError("Reference pages outside segmentation scope")
    truth = reference["questions"]
    if not truth or len({q["number"] for q in truth}) != len(truth):
        raise ValueError("Reference requires unique independently annotated questions")
    for q in truth:
        spans = q["spans"] + [s for o in q.get("options", []) for s in o["spans"]]
        if not q["spans"] or type(q["number"]) is not int or q["number"] < 1:
            raise ValueError("Invalid reference question number/spans")
        positions = [o["position"] for o in q.get("options", [])]
        if len(set(positions)) != len(positions) or any(n not in range(1, 5) for n in positions):
            raise ValueError("Invalid reference option positions")
        for span in spans:
            box = span["bbox_points"]
            if (
                span["page"] not in pages
                or len(box) != 4
                or not all(isinstance(v, (int, float)) and isfinite(v) for v in box)
                or box[0] >= box[2]
                or box[1] >= box[3]
            ):
                raise ValueError("Invalid reference question span")
    actual = [c for c in result["candidates"] if set(c["source_pages"]) & pages]
    unmatched = list(actual)
    matches, boundaries, options, order_errors = [], [], [], []
    for q in truth:
        same = [
            c
            for c in unmatched
            if c["number"] == q["number"] and number_anchor_inside(c, q["spans"])
        ]
        if not same:
            options.extend(False for _ in q.get("options", []))
            if q.get("reading_order_region_ids") is not None:
                order_errors.append(True)
            continue
        best = max(same, key=lambda c: span_iou(c["source_spans"], q["spans"]))
        unmatched.remove(best)
        score = span_iou(best["source_spans"], q["spans"])
        matches.append(
            {
                "candidate_id": best["id"],
                "reference_number": q["number"],
                "boundary_iou": score,
                "boundary_match": score >= 0.8,
            }
        )
        boundaries.append(score >= 0.8)
        for option in q.get("options", []):
            detected = [o for o in best["options"] if o["position"] == option["position"]]
            options.append(
                len(detected) == 1 and span_iou(detected[0]["source_spans"], option["spans"]) >= 0.8
            )
        if q.get("reading_order_region_ids") is not None:
            approved = q["reading_order_region_ids"]
            order_errors.append([rid for rid in best["region_ids"] if rid in approved] != approved)
    return {
        **empty,
        "status": "scored",
        "scope": sorted(pages),
        "question_number_precision": len(matches) / sum(c["number"] is not None for c in actual)
        if any(c["number"] is not None for c in actual)
        else 0,
        "question_number_recall": len(matches) / len(truth),
        "boundary_accuracy": sum(boundaries) / len(truth),
        "option_boundary_accuracy": sum(options) / len(options) if options else None,
        "option_association_accuracy": sum(options) / len(options) if options else None,
        "reading_order_errors": sum(order_errors) if order_errors else None,
        "independently_verified_matches": matches,
        "definition": "One-to-one numbered detections whose anchor lies in the reference question; "
        "unnumbered proposals are excluded from number precision. Boundary pass requires "
        "minimum per-page IoU>=0.8. Option association uses the same spatial gate, "
        "correct question and position. Missing questions fail boundary accuracy.",
        "ocr_text_accuracy": None,
    }


def number_anchor_inside(candidate, spans):
    anchor = (candidate.get("number_evidence") or {}).get("region_id")
    for region in candidate["source_regions"]:
        if region["id"] != anchor:
            continue
        box = region["bbox_points"]
        x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        return any(
            s["page"] == region["page"]
            and s["bbox_points"][0] <= x <= s["bbox_points"][2]
            and s["bbox_points"][1] <= y <= s["bbox_points"][3]
            for s in spans
        )
    return False
