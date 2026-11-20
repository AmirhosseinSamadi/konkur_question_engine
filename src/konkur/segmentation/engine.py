"""Geometry/label heuristics with abstention; all assignments retain source evidence."""

import html
import re
from collections import Counter, defaultdict
from statistics import mean, median

from konkur.segmentation.regions import DIGITS, direction

QUESTION = re.compile(r"^\s*(\d{1,4})\s*([-–—ـ]|\.(?!\d))\s*(.*)$", re.S)
OPTION = re.compile(r"^\s*([1-4])\s*[)）(:：]\s*(.*)$", re.S)
RTL_OPTION = re.compile(r"^(.*?)\s*[（(]\s*([1-4])\s*\)?\s*$", re.S)
BARE_OPTION = re.compile(r"^\s*([1-4])\s+([^\d].*)$", re.S)
COMPACT_OPTION = re.compile(r"^\s*([1-4])(?=[\u0620-\u06d3])(.+)$", re.S)
BARE_SUFFIX = re.compile(r"^(.*?)\s+([1-4])\s*$", re.S)
BARE_QUESTION = re.compile(r"^\s*(\d{1,4})\s*([^\d].*)$", re.S)
REVERSED_QUESTION = re.compile(r"^\s*[-–—ـ]\s*\d{1,4}\s*$")
NUMERIC_SUFFIX = re.compile(r"^\s*([-−]?\d{1,8})\s*([1-4])\s*$")
CONTEXT = re.compile(r"^\s*(?:PASSAGE\s+\d+\s*:?\s*$|(?:PART\s+[A-Z]:\s*)?CLOZE\s+TEST\b)", re.I)
SECTION = re.compile(r"^(?:PART\s+[A-Z]:|Directions:|مجموعه\s+دروس)", re.I)


def letters(text):
    return len(re.findall(r"[A-Za-z\u0620-\u06d3]", text.translate(DIGITS)))


def label_text(text):
    # Mask bidi controls, preserving offsets into the original unmodified OCR string.
    controls = "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
    return text.translate(DIGITS).translate(dict.fromkeys(map(ord, controls), " "))


def rows(regions):
    """Group by baseline overlap without reversing characters inside OCR strings."""
    result = []
    for region in sorted(regions, key=lambda r: (r["page_number"], r["bbox_points"][1], r["id"])):
        y0, y1 = region["bbox_points"][1::2]
        cy = (y0 + y1) / 2
        hit = next(
            (
                row
                for row in reversed(result[-6:])
                if row["page"] == region["page_number"]
                and abs(row["cy"] - cy) < min(row["height"], y1 - y0) * 0.55
            ),
            None,
        )
        if hit is None:
            result.append(
                {"page": region["page_number"], "cy": cy, "height": y1 - y0, "regions": [region]}
            )
        else:
            hit["regions"].append(region)
    return sorted(result, key=lambda row: (row["page"], row["cy"]))


def line_order(regions, preferred=None):
    ordered = []
    for row in rows(regions):
        flow = preferred or direction(" ".join(r["text"] for r in row["regions"]))
        # Explicit option labels can establish direction even for a math-only row.
        anchors = [
            (option_label(r)["position"], r["bbox_points"][0])
            for r in row["regions"]
            if option_label(r)
        ]
        if len({p for p, _x in anchors}) >= 2 and len(anchors) == len({p for p, _x in anchors}):
            ordered_anchors = sorted(anchors)
            xs = [x for _p, x in ordered_anchors]
            if xs == sorted(xs):
                flow = "ltr"
            elif xs == sorted(xs, reverse=True):
                flow = "rtl"
        ordered.extend(
            sorted(row["regions"], key=lambda r: r["bbox_points"][0], reverse=flow == "rtl")
        )
    return ordered


def columns(regions, bounds, flow):
    """Split genuine gutters between prose columns, not between option labels/figure cells."""
    prose = [r for r in regions if letters(r["text"]) >= 8 and not SECTION.search(r["text"])]
    intervals = sorted((r["bbox_points"][0], r["bbox_points"][2]) for r in prose)
    merged = []
    for left, right in intervals:
        if merged and left <= merged[-1][1]:
            merged[-1][1] = max(right, merged[-1][1])
        else:
            merged.append([left, right])
    gaps = [(b[0] - a[1], (a[1] + b[0]) / 2) for a, b in zip(merged, merged[1:], strict=False)]
    for gap, cut in sorted(gaps, reverse=True):
        if gap < (bounds[2] - bounds[0]) * 0.035:
            continue
        left = [r for r in regions if r["bbox_points"][2] <= cut]
        right = [r for r in regions if r["bbox_points"][0] >= cut]
        if len(left) + len(right) != len(regions):
            continue
        if min(sum(r in prose for r in lane) for lane in (left, right)) < 3:
            continue
        lanes = [left, right] if flow == "ltr" else [right, left]
        return [part for lane in lanes for part in columns(lane, bounds, flow)]
    return [regions]


def layout_units(regions, bounds, flow):
    """Keep section-heading rows outside prose gutters, without dropping their evidence."""
    bands, pending = [], []
    for row in rows(regions):
        if any(SECTION.search(r["text"]) or CONTEXT.search(r["text"]) for r in row["regions"]):
            if pending:
                bands.append((pending, False))
                pending = []
            bands.append((row["regions"], True))
        else:
            pending.extend(row["regions"])
    if pending:
        bands.append((pending, False))
    lanes, lane_bounds, lane_y_bounds, max_columns = [], [], [], 1
    for band_index, (band, heading) in enumerate(bands):
        y0 = bounds[1] if band_index == 0 else min(r["bbox_points"][1] for r in band)
        y1 = (
            min(r["bbox_points"][1] for r in bands[band_index + 1][0])
            if band_index + 1 < len(bands)
            else bounds[3]
        )
        y1 = max(y1, max(r["bbox_points"][3] for r in band))
        parts = [band] if heading else columns(band, bounds, flow)
        max_columns = max(max_columns, len(parts))
        physical = sorted(parts, key=lambda lane: min(r["bbox_points"][0] for r in lane))
        for lane in parts:
            i = physical.index(lane)
            left = (
                bounds[0]
                if i == 0
                else (
                    max(r["bbox_points"][2] for r in physical[i - 1])
                    + min(r["bbox_points"][0] for r in lane)
                )
                / 2
            )
            right = (
                bounds[2]
                if i == len(physical) - 1
                else (
                    max(r["bbox_points"][2] for r in lane)
                    + min(r["bbox_points"][0] for r in physical[i + 1])
                )
                / 2
            )
            lanes.append(lane)
            lane_bounds.append([left, right])
            lane_y_bounds.append([y0, y1])
    return lanes, lane_bounds, lane_y_bounds, max_columns


def option_label(region):
    text = label_text(region["text"])
    match = OPTION.match(text)
    if match:
        return {
            "position": int(match[1]),
            "text": region["text"][match.start(2) :],
            "strength": "punctuated",
            "label": region["text"][: match.start(2)],
        }
    match = RTL_OPTION.match(text)
    if match:
        return {
            "position": int(match[2]),
            "text": region["text"][: match.end(1)],
            "strength": "punctuated_suffix",
            "label": region["text"][match.end(1) :],
        }
    match = BARE_SUFFIX.match(text)
    if match and letters(match[1]) >= 2 and re.search(r"[()=^+−*/]", match[1]):
        return {
            "position": int(match[2]),
            "text": region["text"][: match.end(1)],
            "strength": "missing_punctuation_suffix",
            "label": region["text"][match.end(1) :],
        }
    match = BARE_OPTION.match(text)
    strength = "missing_punctuation"
    if not match:
        match = COMPACT_OPTION.match(text)
        strength = "compact_arabic_prefix"
    if match and letters(match[2]) >= 2:
        return {
            "position": int(match[1]),
            "text": region["text"][match.start(2) :],
            "strength": strength,
            "label": region["text"][: match.start(2)],
        }
    match = NUMERIC_SUFFIX.match(text)
    if match:
        return {
            "position": int(match[2]),
            "text": region["text"][: match.end(1)],
            "strength": "conjoined_numeric_suffix",
            "label": region["text"][match.end(1) :],
        }
    return None


def question_label(region, row, edge, height):
    text = label_text(region["text"])
    if REVERSED_QUESTION.match(text):
        peers = [r for r in row if r["id"] != region["id"] and letters(r["text"]) >= 5]
        leading = max((r["bbox_points"][2] for r in peers), default=edge)
        if peers and (
            abs(region["bbox_points"][2] - edge) < height
            or 0 <= region["bbox_points"][0] - leading < height * 3
        ):
            # OCR reordered/truncated the label. It supports a boundary, not a number.
            return {
                "number": None,
                "strength": "reversed_label_boundary_only",
                "text": "",
                "raw_label": region["text"],
            }
    match = QUESTION.match(text)
    if match and int(match[1]) > 0:
        # Standalone numbers need a prose peer, at the leading side of the text line.
        peers = [r for r in row if r["id"] != region["id"] and letters(r["text"]) >= 5]
        explicit_choices = [
            r
            for r in row
            if option_label(r)
            and option_label(r)["strength"] in {"punctuated", "punctuated_suffix"}
        ]
        if not peers and len({option_label(r)["position"] for r in explicit_choices}) >= 2:
            peers = [r for r in explicit_choices if letters(r["text"]) >= 1]
        body = match[3]
        if letters(body) < 5 and not peers:
            return None
        if not body.strip():
            flow = direction(" ".join(r["text"] for r in peers))
            lead = region["bbox_points"][0 if flow == "ltr" else 2]
            if any(
                (r["bbox_points"][0] < lead if flow == "ltr" else r["bbox_points"][2] > lead)
                for r in peers
            ):
                return None
        return {
            "number": int(match[1]),
            "strength": "punctuated",
            "text": region["text"][match.start(3) :],
            "raw_label": region["text"][: match.start(3)],
        }
    match = BARE_QUESTION.match(text)
    if (
        match
        and int(match[1]) > 0
        and letters(match[2]) >= 12
        and direction(region["text"]) == "rtl"
        and abs(region["bbox_points"][2] - edge) < height * 0.6
    ):
        return {
            "number": int(match[1]),
            "strength": "unpunctuated_outer_prose",
            "text": region["text"][match.start(2) :],
            "raw_label": region["text"][: match.start(2)],
        }
    return None


def choice_block_closed(regions, terminal=False):
    """Evidence of a preceding choice block, without inventing unreadable slot numbers."""
    if not regions:
        return False
    last_page = regions[-1]["page_number"]
    regions = [r for r in regions if r["page_number"] == last_page]
    labels = [(r, option_label(r)) for r in regions if option_label(r)]
    if terminal and not any(label["position"] == 4 for _, label in labels):
        return False
    if (
        len(
            {
                label["position"]
                for _, label in labels
                if label["strength"] != "conjoined_numeric_suffix"
            }
        )
        >= 2
    ):
        return True
    # An observed label plus several aligned, short text rows can end a choice block.
    for anchor, label in labels:
        box = anchor["bbox_points"]
        height = box[3] - box[1]
        if label["position"] == 4 and label["strength"] in {"punctuated", "punctuated_suffix"}:
            if regions[-1]["bbox_points"][1] - box[1] < height * 3:
                return True
        if label["strength"] == "conjoined_numeric_suffix":
            if any(
                peer["strength"] in {"punctuated", "punctuated_suffix"}
                and peer["position"] < label["position"]
                and abs(r["bbox_points"][2] - box[2]) < height
                and 0 < box[1] - r["bbox_points"][1] < height * 3
                for r, peer in labels
            ):
                return True
        aligned = [
            r
            for r in regions
            if abs(r["bbox_points"][2] - box[2]) <= height
            and abs(r["bbox_points"][1] - box[1]) <= height * 5
            and (letters(r["text"]) >= 5 or option_label(r))
        ]
        if len(rows(aligned)) >= 3 and label["position"] in {3, 4}:
            return True
        # Two horizontal rows of choices may have only the last marker readable.
        if label["position"] == 4 and letters(anchor["text"]) >= 2:
            recent = rows([r for r in regions if r["bbox_points"][1] >= box[1] - height * 1.5])[-2:]
            if len(recent) == 2 and all(len(row["regions"]) == 2 for row in recent):
                if all(letters(r["text"]) >= 2 for row in recent for r in row["regions"]):
                    return True
    if not terminal:
        # Four aligned compact rows are boundary evidence only. No slot text/number is inferred.
        tail = rows(regions)[-4:]
        if len(tail) == 4 and all(len(row["regions"]) == 1 for row in tail):
            boxes = [row["regions"][0]["bbox_points"] for row in tail]
            h = median(b[3] - b[1] for b in boxes)
            gaps = [b[1] - a[1] for a, b in zip(boxes, boxes[1:], strict=False)]
            if (
                max(b[2] for b in boxes) - min(b[2] for b in boxes) < h
                and all(b[2] - b[0] < h * 5 for b in boxes)
                and min(gaps) > h * 0.5
                and max(gaps) < min(gaps) * 1.6
            ):
                return True
    return False


def formula_restart(row, following, prior, height):
    """After terminal choices, a detached formula plus fresh prose can start a question."""
    labels = [r for r in prior if (o := option_label(r)) and o["position"] == 4]
    if not labels:
        return None
    last = labels[-1]
    if last["page_number"] != row["page"]:
        return None
    nearby = [r for rr in following if rr["cy"] - row["cy"] < height * 4 for r in rr["regions"]]
    if not any("=" in r["text"] for r in row["regions"] + nearby):
        return None
    if not any(letters(r["text"]) >= 8 for r in nearby):
        return None
    return next(
        (r for r in row["regions"] if r["bbox_points"][2] < last["bbox_points"][0] - height * 3),
        None,
    )


def repeated_marginals(ir):
    by_text = defaultdict(set)
    for r in ir["regions"]:
        key = re.sub(r"[\d\s]", "", r["text"].translate(DIGITS)).casefold()
        if key:
            by_text[key].add(r["page_number"])
    repeated = {k for k, v in by_text.items() if len(v) >= max(3, len(ir["pages"]) * 0.35)}
    pages = {p["number"]: p for p in ir["pages"]}
    found = set()
    for r in ir["regions"]:
        bounds = pages[r["page_number"]]["rect_points"]
        key = re.sub(r"[\d\s]", "", r["text"].translate(DIGITS)).casefold()
        height = bounds[3] - bounds[1]
        if key in repeated and (
            r["bbox_points"][3] < bounds[1] + height * 0.09
            or r["bbox_points"][1] > bounds[3] - height * 0.09
        ):
            found.add(r["id"])
    # A logo/footer fragment can vary in OCR while sharing a baseline with a repeated margin.
    seeds = [r for r in ir["regions"] if r["id"] in found]
    for r in ir["regions"]:
        a = r["bbox_points"]
        for peer in seeds:
            if peer["page_number"] != r["page_number"]:
                continue
            b = peer["bbox_points"]
            overlap = max(0, min(a[3], b[3]) - max(a[1], b[1]))
            if overlap > min(a[3] - a[1], b[3] - b[1]) * 0.5:
                found.add(r["id"])
                break
    return found


def segment(ir, selected_pages=None):
    selected = set(selected_pages or [p["number"] for p in ir["pages"]])
    marginals = repeated_marginals(ir)
    assignments = {r["id"]: {"role": "unassigned"} for r in ir["regions"]}
    index = {r["id"]: r for r in ir["regions"]}
    candidates, contexts, decisions, layouts, region_lanes = [], [], [], [], {}
    current, context = None, None
    previous_page = None
    for page in sorted(ir["pages"], key=lambda p: p["number"]):
        page_regions = [r for r in ir["regions"] if r["page_number"] == page["number"]]
        for r in page_regions:
            if page["number"] not in selected:
                assignments[r["id"]] = {"role": "outside_selected_scope"}
            elif r["id"] in marginals:
                assignments[r["id"]] = {"role": "repeated_margin", "uncertain": True}
        if page["number"] not in selected:
            current = None
            context = None
            continue
        if previous_page is not None and previous_page + 1 != page["number"]:
            current, context = None, None
        previous_page = page["number"]
        usable = [r for r in page_regions if r["id"] not in marginals]
        if not usable:
            current, context = None, None
            layouts.append(
                {"page": page["number"], "columns": 0, "direction": None, "lane_bounds": []}
            )
            continue
        page_flow = direction(" ".join(r["text"] for r in usable))
        if context and page_flow != direction(context.get("heading", "")):
            # A new language section cannot silently inherit a previous Reading passage.
            context["warnings"] = ["context_ended_at_page_language_change"]
            context, current = None, None
        lanes, lane_bounds, lane_y_bounds, max_columns = layout_units(
            usable, page["rect_points"], page_flow
        )
        layouts.append(
            {
                "page": page["number"],
                "columns": max_columns,
                "direction": page_flow,
                "lane_bounds": lane_bounds,
                "lane_y_bounds": lane_y_bounds,
            }
        )
        for lane_index, lane in enumerate(lanes):
            if not lane:
                continue
            for r in lane:
                region_lanes[r["id"]] = lane_index
            h = median(r["bbox_points"][3] - r["bbox_points"][1] for r in lane)
            prose = [r for r in lane if letters(r["text"]) >= 12 and direction(r["text"]) == "rtl"]
            edge = max((r["bbox_points"][2] for r in prose), default=page["rect_points"][2])
            if current and current["region_ids"]:
                prior = [index[rid] for rid in current["region_ids"]]
                prior_key = (prior[-1]["page_number"], region_lanes[prior[-1]["id"]])
                if prior_key != (page["number"], lane_index) and choice_block_closed(
                    prior, terminal=True
                ):
                    current["warnings"].append("continuation_stopped_after_choice_block")
                    decisions.append(
                        {"region_id": lane[0]["id"], "decision": "closed_choices_stop_continuation"}
                    )
                    current = None
            lane_rows = rows(lane)
            for row_index, row in enumerate(lane_rows):
                row_regions = row["regions"]
                marker = next(
                    (
                        (r, label)
                        for r in row_regions
                        if (label := question_label(r, row_regions, edge, h))
                    ),
                    None,
                )
                # Explicit headings become retained shared context, never question prose.
                heading = next((r for r in row_regions if CONTEXT.search(r["text"])), None)
                if not heading and any(SECTION.search(r["text"]) for r in row_regions):
                    current = None
                    if page_flow == "rtl":
                        context = None
                    for r in row_regions:
                        if context:
                            context["region_ids"].append(r["id"])
                            assignments[r["id"]] = {
                                "role": "shared_context",
                                "context_id": context["id"],
                            }
                        else:
                            assignments[r["id"]] = {"role": "section_heading"}
                    continue
                if heading:
                    context = {
                        "id": f"context-{heading['id']}",
                        "region_ids": [],
                        "heading": heading["text"],
                        "status": "unreviewed",
                    }
                    contexts.append(context)
                    current = None
                if marker and not heading:
                    r, label = marker
                    current = {
                        "id": "candidate-" + r["id"],
                        "number": label["number"],
                        "number_evidence": {"region_id": r["id"], **label},
                        "boundary_method": label["strength"],
                        "region_ids": [],
                        "context_id": context["id"] if context else None,
                        "lane": lane_index,
                        "warnings": ["question_number_unreadable"]
                        if label["number"] is None
                        else [],
                    }
                    candidates.append(current)
                    decisions.append({"region_id": r["id"], "decision": "question_start", **label})
                # A new outer-indented prose line after explicit options is a boundary proposal.
                elif not context and not heading:
                    closed = current and choice_block_closed(
                        [index[rid] for rid in current["region_ids"]]
                    )
                    start = next(
                        (
                            r
                            for r in row_regions
                            if (
                                letters(r["text"]) >= 12
                                or closed
                                and letters(r["text"]) >= 3
                                and (
                                    re.search(r"[?؟]", r["text"])
                                    or r["bbox_points"][2] - r["bbox_points"][0]
                                    > (page["rect_points"][2] - page["rect_points"][0]) * 0.5
                                )
                            )
                            and direction(r["text"]) == "rtl"
                            and abs(r["bbox_points"][2] - edge) < h * 0.6
                            and not SECTION.search(r["text"])
                        ),
                        None,
                    )
                    if not start and closed:
                        start = formula_restart(
                            row,
                            lane_rows[row_index + 1 : row_index + 5],
                            [index[rid] for rid in current["region_ids"]],
                            h,
                        )
                    if start and (closed or current is None and page_flow == "rtl"):
                        current = {
                            "id": "candidate-" + start["id"],
                            "number": None,
                            "number_evidence": None,
                            "boundary_method": "outer_indent_after_options",
                            "region_ids": [],
                            "context_id": None,
                            "lane": lane_index,
                            "warnings": [
                                "question_number_unreadable",
                                "heuristic_boundary_requires_review",
                            ],
                        }
                        candidates.append(current)
                        decisions.append(
                            {"region_id": start["id"], "decision": "unnumbered_boundary_proposal"}
                        )
                for r in line_order(row_regions):
                    if current:
                        current["region_ids"].append(r["id"])
                        assignments[r["id"]] = {"role": "question", "candidate_id": current["id"]}
                    elif context:
                        context["region_ids"].append(r["id"])
                        assignments[r["id"]] = {
                            "role": "shared_context",
                            "context_id": context["id"],
                        }
    for context in contexts:
        context["text"] = "\n".join(index[rid]["text"] for rid in context["region_ids"])
        context.setdefault("warnings", []).append(
            "shared_context_boundaries_and_reading_order_unverified"
        )
    for c in candidates:
        finish_candidate(c, index, region_lanes)
        if c["context_id"]:
            c["contract_fragment"]["passage"] = next(
                item["text"] for item in contexts if item["id"] == c["context_id"]
            )
    numbers = Counter(c["number"] for c in candidates if c["number"] is not None)
    previous = None
    for c in candidates:
        if c["number"] is not None:
            if numbers[c["number"]] > 1:
                c["warnings"].append("duplicate_observed_number")
            if previous is not None and c["number"] != previous + 1:
                c["warnings"].append("number_sequence_discontinuity")
            previous = c["number"]
        if len(c["source_pages"]) > 1 and c["duplicate_option_positions"]:
            c["warnings"].append("possible_merged_questions_across_pages")
        if (
            c["number"] is None
            and len(c["options"]) < 2
            and c["boundary_method"] == "outer_indent_after_options"
        ):
            c["warnings"].append("possible_split_or_section_heading")
    return {
        "schema_version": "question-candidates/1",
        "source": ir["source"],
        "candidates": candidates,
        "shared_contexts": contexts,
        "region_assignments": assignments,
        "boundary_decisions": decisions,
        "page_layouts": layouts,
        "selected_pages": sorted(selected),
        "region_lanes": region_lanes,
        "review_status": "unreviewed",
        "accuracy_verified": False,
    }


def finish_candidate(c, index, region_lanes):
    regions = [index[rid] for rid in c["region_ids"]]
    stmt, options, unassigned = [], [], []
    active = []
    chunks = []
    for r in regions:
        key = (r["page_number"], region_lanes[r["id"]])
        if not chunks or chunks[-1][0] != key:
            chunks.append((key, []))
        chunks[-1][1].append(r)
    for row in [row for _key, group in chunks for row in rows(group)]:
        rr = line_order(row["regions"])
        labels = [
            (r, label)
            for r in rr
            if (label := option_label(r))
            and not (c["number_evidence"] and r["id"] == c["number_evidence"]["region_id"])
        ]
        # Bare labels need corroboration in the same candidate, not numeric expressions.
        labels = [
            (r, label)
            for r, label in labels
            if label["strength"]
            not in {
                "missing_punctuation",
                "compact_arabic_prefix",
                "missing_punctuation_suffix",
                "conjoined_numeric_suffix",
            }
            or weak_option_supported(r, label, regions)
        ]
        if labels:
            active = []
            for r, label in labels:
                option = {**label, "region_ids": [r["id"]]}
                options.append(option)
                active.append(option)
                if label["strength"] in {
                    "missing_punctuation",
                    "compact_arabic_prefix",
                    "missing_punctuation_suffix",
                    "conjoined_numeric_suffix",
                }:
                    c["warnings"].append("option_label_missing_punctuation")
            used = {r["id"] for r, _label in labels}
            remainder = [r for r in rr if r["id"] not in used]
        else:
            remainder = rr
        for r in remainder:
            if c["number_evidence"] and r["id"] == c["number_evidence"]["region_id"]:
                # Standalone question labels must not become option text or unresolved content.
                stmt.append({"region_id": r["id"], "text": c["number_evidence"]["text"]})
                continue
            if not options:
                text = r["text"]
                if c["number_evidence"] and r["id"] == c["number_evidence"]["region_id"]:
                    text = c["number_evidence"]["text"]
                stmt.append({"region_id": r["id"], "text": text})
            else:
                # Assign continuations by the preceding option's horizontal lane, not native order.
                matches = [o for o in active if option_continuation(r, o, index)]
                if len(matches) == 1:
                    matches[0]["region_ids"].append(r["id"])
                    matches[0]["text"] += "\n" + r["text"]
                else:
                    unassigned.append(r["id"])
    c["statement"] = "\n".join(s["text"] for s in stmt if s["text"])
    c["statement_regions"] = stmt
    c["options"] = sorted(options, key=lambda o: o["position"])
    c["option_slots"] = [
        {
            "position": n,
            "status": (
                "observed"
                if len(found) == 1 and found[0]["text"].strip()
                else "marker_only"
                if len(found) == 1
                else "ambiguous"
                if found
                else "missing"
            ),
            "region_ids": [rid for o in found for rid in o["region_ids"]],
            "verified": False,
        }
        for n in range(1, 5)
        for found in [[o for o in options if o["position"] == n]]
    ]
    c["unassigned_content_region_ids"] = unassigned
    labels = Counter(o["position"] for o in options)
    missing = [n for n in range(1, 5) if n not in labels]
    duplicate = [n for n, count in labels.items() if count > 1]
    empty_payload = any(not o["text"].strip() for o in options)
    c["missing_option_positions"] = missing
    c["duplicate_option_positions"] = duplicate
    if missing:
        c["warnings"].append("missing_options")
    if duplicate:
        c["warnings"].append("duplicate_option_labels_possible_merged_questions")
    if empty_payload:
        c["warnings"].append("option_payload_unreadable")
    if not c["statement"].strip():
        c["warnings"].append("statement_missing_or_shared_context_required")
    if unassigned:
        c["warnings"].append("unassigned_text_or_visual_labels")
    if c["boundary_method"] != "punctuated":
        c["warnings"].append("weak_question_boundary")
    pages = sorted({r["page_number"] for r in regions})
    c["source_pages"] = pages
    if len(pages) > 1:
        c["warnings"].append("cross_page_continuation_or_missing_boundary")
    c["source_regions"] = [
        {"id": r["id"], "page": r["page_number"], "bbox_points": r["bbox_points"]} for r in regions
    ]
    confidence = [r["ocr_confidence"] for r in regions if r["ocr_confidence"] is not None]
    c["confidence_signals"] = {
        "segmentation": {
            "boundary_method": c["boundary_method"],
            "number_label_strength": (c["number_evidence"] or {}).get("strength"),
            "four_distinct_options": not missing and not duplicate,
            "all_option_payloads_nonempty": bool(options) and not empty_payload,
            "probability": None,
            "calibrated": False,
        },
        "ocr": {
            "mean_native_confidence": mean(confidence) if confidence else None,
            "minimum_native_confidence": min(confidence) if confidence else None,
            "text_accuracy": None,
            "confidence_is_not_accuracy": True,
        },
    }
    if any(r["uncertainty"] for r in regions):
        c["warnings"].append("uncertain_ocr_or_possible_math_visual_content")
    c["warnings"] += ["source_visuals_and_reading_order_require_review", "answer_key_not_processed"]
    c["completeness_status"] = (
        "content-incomplete"
        if missing or duplicate or empty_payload or not c["statement"].strip()
        else "human-review-required"
    )
    c["review_status"] = "unreviewed"
    c["ready_for_import"] = False
    c["contract_fragment"] = {
        "number": c["number"],
        "text": html.escape(c["statement"]).replace("\n", "<br>"),
        "options": [html.escape(o["text"]).replace("\n", "<br>") for o in c["options"]]
        if not missing and not duplicate and all(o["text"].strip() for o in c["options"])
        else None,
        "answer": [],
        "key_status": "unresolved",
        "explanation": None,
        "lang": "english" if direction(c["statement"]) == "ltr" else None,
        "passage": None,
        "images": [],
        "authored": False,
    }


def horizontal_match(region, anchor):
    a, b = region["bbox_points"], anchor["bbox_points"]
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    return overlap / min(a[2] - a[0], b[2] - b[0]) >= 0.5


def weak_option_supported(region, label, regions):
    strong = {"punctuated", "punctuated_suffix"}
    if label["strength"] in {"missing_punctuation", "compact_arabic_prefix"}:
        box = region["bbox_points"]
        h = box[3] - box[1]
        aligned = [
            r
            for r in regions
            if r["page_number"] == region["page_number"]
            and letters(r["text"]) >= 5
            and abs(r["bbox_points"][2] - box[2]) < h
            and abs(r["bbox_points"][1] - box[1]) < h * 5
        ]
        if label["position"] in {3, 4} and len(rows(aligned)) >= 3:
            return True
    if label["strength"] == "conjoined_numeric_suffix":
        box = region["bbox_points"]
        height = box[3] - box[1]
        peers = [
            (r, o)
            for r in regions
            if r["page_number"] == region["page_number"]
            and (o := option_label(r))
            and abs(r["bbox_points"][2] - box[2]) < height
            and abs(r["bbox_points"][1] - box[1]) < height * 6
        ]
        ordered = sorted(peers, key=lambda pair: pair[0]["bbox_points"][1])
        positions = [o["position"] for _, o in ordered]
        return (
            len(positions) >= 3
            and len(set(positions)) == len(positions)
            and positions == sorted(positions)
            and any(o["position"] == 4 and o["strength"] in strong for _, o in ordered)
        )
    for other in regions:
        peer = option_label(other)
        if not peer or peer["position"] == label["position"]:
            continue
        if label["strength"] == "missing_punctuation_suffix":
            a, b = region["bbox_points"], other["bbox_points"]
            same_row = (
                region["page_number"] == other["page_number"]
                and abs((a[1] + a[3] - b[1] - b[3]) / 2) < min(a[3] - a[1], b[3] - b[1]) * 0.6
            )
            aligned = (
                region["page_number"] == other["page_number"]
                and abs(a[2] - b[2]) < max(a[3] - a[1], b[3] - b[1])
                and abs(a[1] - b[1]) < max(a[3] - a[1], b[3] - b[1]) * 3
            )
            if (same_row or aligned) and peer["strength"] in strong:
                return True
            continue
        if peer["strength"] in strong:
            return True
        if other["page_number"] != region["page_number"]:
            continue
        a, b = region["bbox_points"], other["bbox_points"]
        height = max(a[3] - a[1], b[3] - b[1])
        edge = 2 if direction(region["text"]) == "rtl" else 0
        if abs(a[edge] - b[edge]) < height and abs(a[1] - b[1]) < height * 5:
            return True
    return False


def option_continuation(region, option, index):
    peers = [
        index[rid]
        for rid in option["region_ids"]
        if index[rid]["page_number"] == region["page_number"]
    ]
    if not peers:
        return False
    boxes = [p["bbox_points"] for p in peers]
    bounds = [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]
    a = region["bbox_points"]
    if horizontal_match(region, {"bbox_points": bounds}):
        return True
    anchor = peers[0]["bbox_points"]
    height = min(a[3] - a[1], anchor[3] - anchor[1])
    same_line = abs((a[1] + a[3] - anchor[1] - anchor[3]) / 2) < height * 0.55
    # A separate label and its text can have no x-overlap but a small same-line gap.
    gap = a[0] - anchor[2] if a[0] >= anchor[2] else anchor[0] - a[2]
    return same_line and 0 <= gap <= height * (6 if letters(region["text"]) <= 2 else 2)
