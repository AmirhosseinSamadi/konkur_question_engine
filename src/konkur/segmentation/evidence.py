"""Reference crops preserve pixels that OCR cannot recognize, including unlabeled diagrams."""

import re
from collections import defaultdict
from statistics import median

import pymupdf

from konkur.segmentation.engine import letters
from konkur.segmentation.options import refine_candidate
from konkur.segmentation.regions import digest


def spans_for_ids(ids, index):
    groups = defaultdict(list)
    for rid in ids:
        groups[index[rid]["page_number"]].append(index[rid]["bbox_points"])
    return [
        {
            "page": p,
            "bbox_points": [
                min(b[0] for b in boxes),
                min(b[1] for b in boxes),
                max(b[2] for b in boxes),
                max(b[3] for b in boxes),
            ],
        }
        for p, boxes in sorted(groups.items())
    ]


def ink_extent(page, band, required_boxes):
    """Tight source-ink proposal inside a retained reference band; no OCR text is created."""
    rect = pymupdf.Rect(band) * page.rotation_matrix
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), clip=rect, colorspace=pymupdf.csGRAY)
    ink = [i for i, value in enumerate(pix.samples) if value < 160 and i % pix.stride < pix.width]
    if not ink:
        return band, "no_source_ink_fallback"
    bounds = (
        pymupdf.Rect(
            pix.x + min(i % pix.stride for i in ink),
            pix.y + min(i // pix.stride for i in ink),
            pix.x + max(i % pix.stride for i in ink) + 1,
            pix.y + max(i // pix.stride for i in ink) + 1,
        )
        * page.derotation_matrix
    )
    # Approximate OCR boxes and raster rounding must not discard any assigned region.
    for box in required_boxes:
        bounds |= pymupdf.Rect(box)
    return [
        max(band[0], bounds.x0 - 2),
        max(band[1], bounds.y0 - 2),
        min(band[2], bounds.x1 + 2),
        min(band[3], bounds.y1 + 2),
    ], "source_ink_extent_unverified"


def retain_evidence(result, ir, output, render=True):
    index = {r["id"]: r for r in ir["regions"]}
    pages = {p["number"]: p for p in ir["pages"]}
    layouts = {p["page"]: p for p in result["page_layouts"]}
    page_bands = defaultdict(list)
    for c in result["candidates"]:
        c["source_spans"] = []
        c["source_evidence"] = []
        groups = defaultdict(list)
        for rid in c["region_ids"]:
            groups[index[rid]["page_number"], result["region_lanes"][rid]].append(rid)
        for (page, lane), ids in groups.items():
            page_bands[page, lane].append((c, ids))
        for option in c["options"]:
            option["source_spans"] = spans_for_ids(option["region_ids"], index)
        for slot in c.get("option_slots", []):
            slot["source_spans"] = spans_for_ids(slot["region_ids"], index)
    with pymupdf.open(ir["source"]["pdf"]) as doc:
        for (page, lane), groups in page_bands.items():
            groups.sort(key=lambda item: min(index[rid]["bbox_points"][1] for rid in item[1]))
            bounds = pages[page]["rect_points"]
            for i, (c, ids) in enumerate(groups):
                boxes = [index[rid]["bbox_points"] for rid in ids]
                start = min(b[1] for b in boxes)
                # Continuations retain the top of the page as reference evidence.
                if page != c["source_pages"][0]:
                    start = layouts[page].get("lane_y_bounds", [[bounds[1], bounds[3]]])[lane][0]
                end = layouts[page].get("lane_y_bounds", [[bounds[1], bounds[3]]])[lane][1]
                if i + 1 < len(groups):
                    end = min(index[rid]["bbox_points"][1] for rid in groups[i + 1][1])
                # Do not clip overlapping recognized text to enforce an assumed boundary.
                end = max(end, max(b[3] for b in boxes))
                left, right = layouts[page]["lane_bounds"][lane]
                box = [left, start, right, end]
                span = {"page": page, "bbox_points": box, "lane": lane, "boundary_verified": False}
                evidence = {
                    **span,
                    "role": "source_reference_only",
                    "possible_content": ["equation", "table", "circuit", "graph", "diagram"],
                    "classification_verified": False,
                    "pdf_sha256": ir["source"]["sha256"],
                }
                # OCR polygons are approximate; reference crops need a small safety margin.
                padded = [
                    max(bounds[0], box[0] - 3),
                    max(bounds[1], box[1] - 3),
                    min(bounds[2], box[2] + 3),
                    min(bounds[3], box[3] + 3),
                ]
                evidence["boundary_proposal_bbox_points"] = box
                evidence["bbox_points"] = padded
                # Reference bands deliberately include unrecognized figures. The proposed
                # boundary excludes blank margins/footer ink, never the immutable reference.
                body_end = end
                margins = [
                    r["bbox_points"][1]
                    for r in ir["regions"]
                    if r["page_number"] == page
                    and result["region_assignments"][r["id"]]["role"] == "repeated_margin"
                    and r["bbox_points"][1] > max(b[3] for b in boxes)
                ]
                if margins:
                    body_end = min(body_end, min(margins) - 2)
                body = [left, max(bounds[1], start - 4), right, body_end]
                proposal, method = ink_extent(doc[page - 1], body, boxes)
                c["source_spans"].append(
                    {**span, "bbox_points": proposal, "boundary_method": method}
                )
                evidence["boundary_proposal_bbox_points"] = proposal
                if render:
                    path = output / "source-crops" / f"{c['id']}-p{page:04d}-lane{lane}.png"
                    path.parent.mkdir(exist_ok=True)
                    rect = pymupdf.Rect(padded)
                    rect = rect * doc[page - 1].rotation_matrix
                    pix = doc[page - 1].get_pixmap(
                        matrix=pymupdf.Matrix(min(2, 1199 / rect.width), min(2, 1199 / rect.width)),
                        clip=rect,
                        alpha=False,
                    )
                    with path.open("xb") as stream:
                        stream.write(pix.tobytes("png"))
                    evidence.update(
                        path=str(path.relative_to(output)).replace("\\", "/"),
                        sha256=digest(path),
                        width=pix.width,
                        height=pix.height,
                    )
                c["source_evidence"].append(evidence)
        for c in result["candidates"]:
            for option in c["options"]:
                # Keep OCR geometry separately. Pixel proposals add no recognized characters.
                option["ocr_source_spans"] = option["source_spans"]
                if letters(option["text"]) > 2 and not re.search(r"[=^+−*/√π]", option["text"]):
                    # Prose boxes are already whole lines. Expanding them can capture ink
                    # from the adjacent question/choice; use pixels only for math fragments.
                    option["source_spans"] = [
                        {
                            **s,
                            "boundary_method": "ocr_text_extent_unverified",
                            "boundary_verified": False,
                        }
                        for s in option["ocr_source_spans"]
                    ]
                    continue
                proposals = []
                for span in option["ocr_source_spans"]:
                    page = span["page"]
                    box = span["bbox_points"]
                    heights = [
                        index[rid]["bbox_points"][3] - index[rid]["bbox_points"][1]
                        for rid in option["region_ids"]
                        if index[rid]["page_number"] == page
                    ]
                    h = median(heights)
                    limits = pages[page]["rect_points"]
                    window = [
                        max(limits[0], box[0] - h),
                        max(limits[1], box[1] - h * 0.35),
                        min(limits[2], box[2] + h),
                        min(limits[3], box[3] + h * 0.35),
                    ]
                    for peer in c["options"]:
                        if peer is option:
                            continue
                        for other in (
                            peer["ocr_source_spans"]
                            if "ocr_source_spans" in peer
                            else peer["source_spans"]
                        ):
                            if other["page"] != page:
                                continue
                            b = other["bbox_points"]
                            if min(box[2], b[2]) > max(box[0], b[0]):
                                if b[3] <= box[1]:
                                    window[1] = max(window[1], (b[3] + box[1]) / 2)
                                if b[1] >= box[3]:
                                    window[3] = min(window[3], (b[1] + box[3]) / 2)
                            if min(box[3], b[3]) > max(box[1], b[1]):
                                if b[2] <= box[0]:
                                    window[0] = max(window[0], (b[2] + box[0]) / 2)
                                if b[0] >= box[2]:
                                    window[2] = min(window[2], (b[0] + box[2]) / 2)
                    proposal, method = ink_extent(doc[page - 1], window, [box])
                    proposals.append(
                        {
                            **span,
                            "bbox_points": box if method == "no_source_ink_fallback" else proposal,
                            "boundary_method": method,
                            "boundary_verified": False,
                        }
                    )
                option["source_spans"] = proposals
            for slot in c.get("option_slots", []):
                slot["source_spans"] = [
                    s
                    for option in c["options"]
                    if option["position"] == slot["position"]
                    for s in option["source_spans"]
                ]
        for (page, lane), groups in page_bands.items():
            groups.sort(key=lambda item: min(index[rid]["bbox_points"][1] for rid in item[1]))
            for i, (c, _ids) in enumerate(groups):
                evidence = next(
                    e for e in c["source_evidence"] if e["page"] == page and e["lane"] == lane
                )
                next_start = (
                    min(index[rid]["bbox_points"][1] for rid in groups[i + 1][1])
                    if i + 1 < len(groups)
                    else None
                )
                refine_candidate(c, index, doc[page - 1], evidence["bbox_points"], next_start)
    result["page_evidence"] = [
        {
            "page": p["number"],
            "image": p["sample_image"],
            "sha256": p["sample_sha256"],
            "role": "immutable_page_reference",
            "within_segmentation_scope": p["number"] in result["selected_pages"],
        }
        for p in ir["pages"]
    ]
    for context in result["shared_contexts"]:
        context["source_spans"] = spans_for_ids(context["region_ids"], index)
