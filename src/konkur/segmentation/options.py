"""Conservative visual-marker option recovery, independent of question segmentation."""

import html
import re
from itertools import combinations
from statistics import median

import pymupdf

from konkur.segmentation.engine import letters, line_order, option_label
from konkur.segmentation.regions import direction


def connected_ink(page, rect, scale=2):
    """Connected source-ink components in unrotated PDF points; not character OCR."""
    rotation = page.rotation
    try:
        if rotation:
            page.set_rotation(0)
        pix = page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale),
            clip=pymupdf.Rect(rect),
            colorspace=pymupdf.csGRAY,
            alpha=False,
        )
    finally:
        if rotation:
            page.set_rotation(rotation)
    width, height, stride = pix.width, pix.height, pix.stride
    mask = bytearray(v < 160 for v in pix.samples)
    components = []
    for start in range(len(mask)):
        if not mask[start] or start % stride >= width:
            continue
        mask[start] = 0
        pending = [start]
        points = []
        while pending:
            i = pending.pop()
            points.append(i)
            x, y = i % stride, i // stride
            for yy in range(max(0, y - 1), min(height, y + 2)):
                for xx in range(max(0, x - 1), min(width, x + 2)):
                    j = yy * stride + xx
                    if mask[j]:
                        mask[j] = 0
                        pending.append(j)
        if len(points) < 3:
            continue
        xs, ys = [i % stride for i in points], [i // stride for i in points]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs) + 1, max(ys) + 1
        bounds = pymupdf.Rect(
            (pix.x + x0) / scale,
            (pix.y + y0) / scale,
            (pix.x + x1) / scale,
            (pix.y + y1) / scale,
        )
        # Curvature distinguishes a parenthesis from a straight numeral stroke.
        centers = []
        for fraction in [(0.05, 0.25), (0.4, 0.6), (0.75, 0.95)]:
            band = [
                x
                for x, y in zip(xs, ys, strict=True)
                if y0 + fraction[0] * (y1 - y0) <= y < y0 + fraction[1] * (y1 - y0)
            ]
            centers.append(sum(band) / len(band) if band else None)
        bend = None
        if all(c is not None for c in centers):
            bend = ((centers[0] + centers[2]) / 2 - centers[1]) / (y1 - y0)
        components.append({"bbox_points": list(bounds), "pixels": len(points), "bend": bend})
    return components


def visual_markers(components):
    """Detect curved punctuation with an adjacent glyph, without recognizing its digit."""
    cues = []
    for component in components:
        a = component["bbox_points"]
        h, w = a[3] - a[1], a[2] - a[0]
        bend = component["bend"]
        if not (5 <= h <= 24 and 0.10 <= w / h <= 0.60 and bend is not None and abs(bend) >= 0.07):
            continue
        side = 1 if bend > 0 else -1
        peers = []
        for peer in components:
            if peer is component:
                continue
            b = peer["bbox_points"]
            gap = b[0] - a[2] if side == 1 else a[0] - b[2]
            bh = b[3] - b[1]
            overlap = max(0, min(a[3], b[3]) - max(a[1], b[1]))
            if (
                0 <= gap < h * 0.65
                and 0.45 * h <= bh <= h * 1.4
                and overlap >= min(h, bh) * 0.6
                and b[2] - b[0] <= h
            ):
                peers.append(b)
        if not peers:
            continue
        b = min(peers, key=lambda b: abs((b[0] + b[2]) / 2 - (a[0] + a[2]) / 2))
        cues.append(
            {
                "bbox_points": [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])],
                "punctuation_bbox_points": a,
                "height": h,
                "digit_recognized": False,
                "evidence": "curved_punctuation_and_adjacent_glyph",
            }
        )
    unique = []
    for cue in sorted(cues, key=lambda c: c["height"], reverse=True):
        a = cue["bbox_points"]
        duplicate = False
        for prior in unique:
            b = prior["bbox_points"]
            intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
                0, min(a[3], b[3]) - max(a[1], b[1])
            )
            smallest = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
            if intersection / smallest >= 0.85:
                duplicate = True
                break
        if not duplicate:
            unique.append(cue)
    return unique


def marker_grids(cues, flow):
    """Four observed marker pairs in a vertical, two-column or four-column layout."""
    grids = []
    # Candidate bands are small. Cap combinations when a dense figure has many glyphs.
    if len(cues) > 24:
        return []
    for group in combinations(cues, 4):
        h = median(c["height"] for c in group)
        if max(c["height"] for c in group) > min(c["height"] for c in group) * 1.5:
            continue
        ordered = sorted(group, key=lambda c: (c["bbox_points"][1] + c["bbox_points"][3]) / 2)
        rows = []
        for cue in ordered:
            box = cue["bbox_points"]
            cy = (box[1] + box[3]) / 2
            if rows and abs(cy - rows[-1][0]) < h * 0.7:
                rows[-1][1].append(cue)
            else:
                rows.append((cy, [cue]))
        counts = [len(r[1]) for r in rows]
        if counts not in ([1, 1, 1, 1], [2, 2], [4]):
            continue
        physical = [sorted(row[1], key=lambda c: c["bbox_points"][0]) for row in rows]
        if counts == [1, 1, 1, 1]:
            xs = [r[0]["bbox_points"][0] for r in physical]
            gaps = [b[0] - a[0] for a, b in zip(rows, rows[1:], strict=False)]
            if max(xs) - min(xs) > h or min(gaps) < h * 1.1 or max(gaps) > min(gaps) * 3.5:
                continue
        elif counts == [2, 2]:
            if any(
                abs(a["bbox_points"][0] - b["bbox_points"][0]) > h
                for a, b in zip(physical[0], physical[1], strict=True)
            ):
                continue
        if any(
            b["bbox_points"][0] - a["bbox_points"][2] < h * 1.5
            for row in physical
            for a, b in zip(row, row[1:], strict=False)
        ):
            continue
        sequence = [c for row in physical for c in (row[::-1] if flow == "rtl" else row)]
        grids.append({"markers": sequence, "row_lengths": counts, "height": h})
    return grids


def _bounds(boxes):
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]


def _spans(regions):
    return [
        {
            "page": page,
            "bbox_points": _bounds([r["bbox_points"] for r in regions if r["page_number"] == page]),
        }
        for page in sorted({r["page_number"] for r in regions})
    ]


def _select_grid(cues, regions, old_options, index, flow):
    hints = []
    for option in old_options:
        first = index[option["region_ids"][0]] if option["region_ids"] else None
        if first:
            box = first["bbox_points"]
            hints.append(
                (option["position"], box[0] if flow == "ltr" else box[2], (box[1] + box[3]) / 2)
            )
    if hints:
        filtered = [
            c
            for c in cues
            if any(
                abs(c["bbox_points"][0 if flow == "ltr" else 2] - x) < c["height"]
                for _, x, _ in hints
            )
        ]
        # A missing column must not be erased by a readable marker in another column.
        if len(filtered) >= 4:
            cues = filtered
    candidates = []
    for grid in marker_grids(cues, flow):
        h = grid["height"]
        markers = grid["markers"]
        first_y = min(c["bbox_points"][1] for c in markers)
        if first_y < min(r["bbox_points"][1] for r in regions) + h:
            continue
        agreement = conflict = 0
        for slot, cue in enumerate(markers, 1):
            b = cue["bbox_points"]
            for old_slot, x, y in hints:
                if (
                    abs((b[1] + b[3]) / 2 - y) < h * 1.4
                    and abs(b[0 if flow == "ltr" else 2] - x) < h
                ):
                    agreement += old_slot == slot
                    conflict += old_slot != slot
        if grid["row_lengths"] == [1, 1, 1, 1]:
            ys = [(m["bbox_points"][1] + m["bbox_points"][3]) / 2 for m in markers]
            gaps = [b - a for a, b in zip(ys, ys[1:], strict=False)]
        else:
            xs = sorted(m["bbox_points"][0] for m in markers[: grid["row_lengths"][0]])
            gaps = [b - a for a, b in zip(xs, xs[1:], strict=False)]
        regularity = max(gaps) / min(gaps) if gaps else 1
        tail = (
            abs(
                max(r["bbox_points"][3] for r in regions)
                - max(m["bbox_points"][3] for m in markers)
            )
            / h
        )
        score = agreement * 6 - conflict * 3 - (regularity - 1) - min(tail, 15) * 0.1
        candidates.append(
            {**grid, "score": score, "ocr_agreements": agreement, "ocr_conflicts": conflict}
        )
    candidates.sort(key=lambda g: g["score"], reverse=True)
    if not candidates:
        return None, "no_four_observed_marker_grid"
    if len(candidates) > 1 and abs(candidates[0]["score"] - candidates[1]["score"]) < 0.25:
        return None, "ambiguous_visual_marker_grid"
    return candidates[0], None


def refine_candidate(candidate, index, page, clip, next_start=None):
    """Recover options only inside an already segmented question. Never edit its boundary."""
    regions = [
        index[rid]
        for rid in candidate["region_ids"]
        if index[rid]["page_number"] == page.number + 1
    ]
    if not regions or len(candidate["source_pages"]) != 1:
        return
    old = candidate["options"]
    # Complete, explicitly marked prose already has reliable grouping; retain its OCR extents.
    if (
        len(old) == 4
        and len({o["position"] for o in old}) == 4
        and all(letters(o["text"]) > 2 for o in old)
    ):
        return
    clip = list(clip)
    if next_start is not None:
        # OCR polygons overlap: retain the existing three-point raster margin, while
        # assigning fragments strictly before the next question's source start.
        clip[3] = min(clip[3], next_start + 3)
    regions = [
        r
        for r in regions
        if (r["bbox_points"][1] + r["bbox_points"][3]) / 2
        < (next_start if next_start is not None else clip[3])
    ]
    if not regions:
        return
    components = connected_ink(page, clip)
    cues = visual_markers(components)
    stem = next(
        (s["text"] for s in candidate["statement_regions"] if letters(s["text"]) >= 5),
        candidate["statement"],
    )
    flow = direction(stem)
    grid, abstention = _select_grid(cues, regions, old, index, flow)
    candidate["option_layout_diagnostics"] = {
        "method": "source_ink_marker_grid",
        "visual_marker_count": len(cues),
        "abstention": abstention,
        "verified": False,
    }
    if not grid:
        return
    h, markers, counts = grid["height"], grid["markers"], grid["row_lengths"]
    cols = counts[0]
    row_centers = [
        sum((m["bbox_points"][1] + m["bbox_points"][3]) / 2 for m in markers[i : i + cols]) / cols
        for i in range(0, 4, cols)
    ]
    columns = sorted(
        {round((m["bbox_points"][0] + m["bbox_points"][2]) / 2, 1) for m in markers[:cols]}
    )
    claimed = [[] for _ in markers]

    def first_limit(region):
        mathematical = letters(region["text"]) <= 2 or bool(re.search(r"[=+−*/√π]", region["text"]))
        return min(m["bbox_points"][1] for m in markers[:cols]) - h * (1 if mathematical else 0.35)

    for r in regions:
        b = r["bbox_points"]
        cy = (b[1] + b[3]) / 2
        if cy < first_limit(r) or cy > row_centers[-1] + h * 2.6:
            continue
        row = min(range(len(row_centers)), key=lambda i: abs(cy - row_centers[i]))
        # Leading edge associates a whole OCR line without cutting its text into guessed pieces.
        edge = b[0] if flow == "ltr" else b[2]
        col = min(range(cols), key=lambda i: abs(columns[i] - edge))
        slot = row * cols + (cols - 1 - col if flow == "rtl" else col)
        marker = markers[slot]["bbox_points"]
        gap = b[0] - marker[2] if flow == "ltr" else marker[0] - b[2]
        if gap > h * 6:
            continue
        if cols > 1:
            # Markers are leading/trailing edges, not cell centers. A long choice may
            # legitimately cross the midpoint between markers, but never another marker.
            barriers = columns[:-1] if flow == "rtl" else columns[1:]
            if any(b[0] + h < cut < b[2] - h for cut in barriers):
                continue
        claimed[slot].append(r)
    # Grow neighboring math pieces from observed payloads. This includes fractions and
    # superscripts without extending an option through an adjacent question or cell.
    for _ in range(3):
        used_ids = {r["id"] for group in claimed for r in group}
        additions = []
        for r in regions:
            if r["id"] in used_ids:
                continue
            b = r["bbox_points"]
            cy = (b[1] + b[3]) / 2
            if cy < first_limit(r) or cy > row_centers[-1] + h * 2.6:
                continue
            rr = min(range(len(row_centers)), key=lambda i: abs(cy - row_centers[i]))
            possible = []
            observed = option_label(r)
            for slot, group in enumerate(claimed):
                if slot // cols != rr:
                    continue
                if (
                    observed
                    and observed["strength"] in {"punctuated", "punctuated_suffix"}
                    and observed["position"] != slot + 1
                ):
                    continue
                for peer in group:
                    a = peer["bbox_points"]
                    dx = max(0, a[0] - b[2], b[0] - a[2])
                    dy = max(0, a[1] - b[3], b[1] - a[3])
                    if dx <= h * 6 and dy <= h and abs((a[1] + a[3]) / 2 - cy) <= h * 2.5:
                        possible.append((dx + dy, slot))
            possible.sort()
            if possible and (
                len({s for _, s in possible}) == 1
                or possible[0][0] + h
                < next((d for d, s in possible if s != possible[0][1]), float("inf"))
            ):
                additions.append((possible[0][1], r))
        if not additions:
            break
        for slot, r in additions:
            claimed[slot].append(r)
    if sum(bool(group) for group in claimed) < 3:
        candidate["option_layout_diagnostics"]["abstention"] = "insufficient_payload_regions"
        return
    recovered = []
    used = set()
    for slot, (marker, group) in enumerate(zip(markers, claimed, strict=True), 1):
        b = marker["bbox_points"]
        boxes = [r["bbox_points"] for r in group] + [b]
        raw_bounds = _bounds(boxes)
        low = raw_bounds[1] - h * 0.3
        high = raw_bounds[3] + h * 0.3
        roi = [
            max(clip[0], raw_bounds[0] - h),
            max(clip[1], low),
            min(clip[2], raw_bounds[2] + h),
            min(clip[3], high),
        ]
        if cols > 1:
            physical_col = cols - 1 - (slot - 1) % cols if flow == "rtl" else (slot - 1) % cols
            if flow == "rtl":
                if physical_col:
                    roi[0] = max(roi[0], columns[physical_col - 1] + h)
                roi[2] = min(roi[2], b[2] + h)
            else:
                roi[0] = max(roi[0], b[0] - h)
                if physical_col + 1 < cols:
                    roi[2] = min(roi[2], columns[physical_col + 1] - h)
                if not group:
                    roi[2] = columns[physical_col + 1] - h if physical_col + 1 < cols else clip[2]
        ink = [
            c["bbox_points"]
            for c in components
            if roi[0] <= (c["bbox_points"][0] + c["bbox_points"][2]) / 2 <= roi[2]
            and roi[1] <= (c["bbox_points"][1] + c["bbox_points"][3]) / 2 <= roi[3]
        ]
        prose_payload = letters(" ".join(r["text"] for r in group)) > 2 and not re.search(
            r"[=^+−*/√π<>]", " ".join(r["text"] for r in group)
        )
        # Whole prose OCR lines already locate their payload. Expanding their ink can
        # capture the preceding stem in tightly spaced rows; math pieces need ink union.
        proposal = _bounds(boxes if prose_payload else boxes + ink)
        proposal = [
            max(clip[0], proposal[0] - 2),
            max(clip[1], proposal[1] - 2),
            min(clip[2], proposal[2] + 2),
            min(clip[3], proposal[3] + 2),
        ]
        texts, evidence, conflicts = [], [], []
        for r in line_order(group, flow):
            label = option_label(r)
            evidence.append({"region_id": r["id"], "observed_label": label})
            rb = r["bbox_points"]
            anchored = (
                abs((rb[1] + rb[3]) / 2 - (b[1] + b[3]) / 2) <= h * 1.5
                and rb[0] - h <= (b[0] + b[2]) / 2 <= rb[2] + h
            )
            texts.append(
                label["text"] if label and label["position"] == slot and anchored else r["text"]
            )
            if anchored and label and label["position"] != slot:
                conflicts.append(label["position"])
            used.add(r["id"])
        recovered.append(
            {
                "position": slot,
                "text": "\n".join(t for t in texts if t.strip()),
                "strength": "visual_marker_grid_inference",
                "label": None,
                "region_ids": [r["id"] for r in line_order(group, flow)],
                "source_fragments": [
                    {
                        "region_id": r["id"],
                        "page": r["page_number"],
                        "bbox_points": r["bbox_points"],
                        "raw_text": r["text"],
                        "ocr_confidence": r["ocr_confidence"],
                        "native_reading_order": r["native_reading_order"],
                    }
                    for r in line_order(group, flow)
                ],
                "ocr_source_spans": _spans(group),
                "source_spans": [
                    {
                        "page": page.number + 1,
                        "bbox_points": proposal,
                        "boundary_method": "visual_marker_cell_unverified",
                        "boundary_verified": False,
                    }
                ],
                "marker_evidence": {
                    **marker,
                    "page": page.number + 1,
                    "slot_inferred": True,
                    "ocr_evidence": evidence,
                    "pixel_scale": 2,
                    "ink_threshold": 160,
                    "probability": None,
                },
                "source_reference": [
                    e for e in candidate["source_evidence"] if e["page"] == page.number + 1
                ],
                "warnings": ["slot_inferred_from_visual_order", "ocr_payload_and_math_unverified"]
                + (["observed_marker_conflicts_with_spatial_slot"] if conflicts else [])
                + (
                    ["source_fragment_crosses_question_partition"]
                    if next_start is not None
                    and any(r["bbox_points"][3] > next_start for r in group)
                    else []
                ),
                "verified": False,
            }
        )
    candidate["options"] = recovered
    candidate["option_layout_diagnostics"].update({"selected_grid": grid, "direction": flow})
    candidate["statement_regions"] = [
        s for s in candidate["statement_regions"] if s["region_id"] not in used
    ]
    candidate["statement"] = "\n".join(
        s["text"] for s in candidate["statement_regions"] if s["text"]
    )
    candidate["unassigned_content_region_ids"] = [
        rid
        for rid in candidate["region_ids"]
        if rid not in used and rid not in {s["region_id"] for s in candidate["statement_regions"]}
    ]
    candidate["missing_option_positions"] = []
    candidate["duplicate_option_positions"] = []
    candidate["option_slots"] = [
        {
            "position": o["position"],
            "status": "inferred" if o["text"].strip() else "image_only",
            "region_ids": o["region_ids"],
            "source_spans": o["source_spans"],
            "verified": False,
        }
        for o in recovered
    ]
    candidate["warnings"] = [
        w
        for w in candidate["warnings"]
        if w
        not in {
            "missing_options",
            "duplicate_option_labels_possible_merged_questions",
            "option_payload_unreadable",
        }
    ]
    candidate["warnings"].append("visual_option_slots_and_payload_require_review")
    payloads = all(o["text"].strip() for o in recovered)
    candidate["confidence_signals"]["segmentation"].update(
        {
            "four_distinct_options": True,
            "all_option_payloads_nonempty": payloads,
            "option_slots_inferred": True,
        }
    )
    candidate["completeness_status"] = (
        "human-review-required"
        if payloads and candidate["statement"].strip()
        else "content-incomplete"
    )
    candidate["contract_fragment"]["text"] = html.escape(candidate["statement"]).replace(
        "\n", "<br>"
    )
    candidate["contract_fragment"]["options"] = (
        [html.escape(o["text"]).replace("\n", "<br>") for o in recovered] if payloads else None
    )
