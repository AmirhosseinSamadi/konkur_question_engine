"""Compare source-printed number anchors with candidate bands; retain every uncertainty."""

from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

from konkur.review.source import digest, load

INVENTORIES = Path(__file__).with_name("inventories")


def source_inventory(checksum):
    path = INVENTORIES / (checksum + ".json")
    if not path.is_file():
        return None
    data = load(path)
    markers = data["markers"]
    numbers = [m["number"] for m in markers]
    if data["pdf_sha256"] != checksum or sorted(numbers) != list(
        range(1, data["expected_count"] + 1)
    ):
        raise ValueError("Invalid source coverage inventory")
    return data


def add_coverage(document, pdf, folder, inventory):
    """Match only geometry. IDs and OCR-reported numbers never drive membership."""
    candidates = document["candidates"]
    markers = [m for m in inventory["markers"] if m["page"] in document["selected_pages"]]
    hits = defaultdict(list)
    by_question = defaultdict(list)
    shared_edges = {}
    for marker in markers:
        x, y = marker["point"]
        matches = []
        for c in candidates:
            for ref in c["source_evidence"]:
                left, top, right, bottom = ref["bbox_points"]
                if ref["page"] == marker["page"] and left <= x <= right and top <= y <= bottom:
                    matches.append((c["id"], top, bottom, ref.get("lane")))
                    break
        # Neighboring reference crops intentionally overlap. A printed marker at the
        # bottom edge of the preceding crop belongs to the new band in the same lane.
        # Retain the overlap as evidence. Ambiguous intersections remain review tasks.
        if len(matches) == 2:
            prev, new = sorted(matches, key=lambda hit: hit[1])
            if (
                prev[3] == new[3]
                and new[1] - prev[1] > 35
                and prev[2] - y <= 8
                and y - new[1] <= 25
            ):
                shared_edges[marker["number"]] = [prev[0], new[0]]
                matches = [new]
        for label, *_ in matches:
            hits[label].append(marker["number"])
            by_question[marker["number"]].append(label)

    observations = Counter(c["number"] for c in candidates if c["number"] is not None)
    machine = []
    for c in candidates:
        numbers = hits[c["id"]]
        role = (
            "unmatched"
            if not numbers
            else "merged"
            if len(numbers) > 1
            else "overlap"
            if len(by_question[numbers[0]]) > 1
            else "single"
        )
        c["coverage"] = {"role": role, "source_numbers": numbers}
        machine.append(
            {
                "candidate_id": c["id"],
                "ocr_number": c["number"],
                **c["coverage"],
                "source": [
                    {"page": r["page"], "bbox_points": r["bbox_points"], "crop_sha256": r["sha256"]}
                    for r in c["source_evidence"]
                ],
            }
        )

    questions = []
    singles = {row["source_numbers"][0]: row for row in machine if row["role"] == "single"}
    with pymupdf.open(pdf) as doc:
        for index, m in enumerate(markers):
            n, pg = m["number"], m["page"]
            row = singles.get(n)
            entry = {**m, "machine_candidates": by_question[n]}
            if n in shared_edges:
                entry["overlapping_reference_edges"] = shared_edges[n]
            if row:
                status = (
                    "number_unreadable"
                    if row["ocr_number"] is None
                    else "wrong_number"
                    if row["ocr_number"] != n
                    else "number_agrees"
                )
                entry.update(status=status, review_candidate=row["candidate_id"])
            else:
                status = (
                    "missing"
                    if not by_question[n]
                    else "overlap"
                    if len(by_question[n]) > 1
                    else "merged"
                )
                page = doc[pg - 1]
                bounds = page.rect * page.derotation_matrix
                y = m["point"][1]
                top = max(bounds.y0, y - 24)
                following = markers[index + 1] if index + 1 < len(markers) else None
                end = (
                    following["point"][1] + 2
                    if following and following["page"] == pg
                    else bounds.y1
                )
                rect = pymupdf.Rect(bounds.x0, top, bounds.x1, min(end, bounds.y1))
                label = f"source-intake-p{pg:04d}-n{n:04d}"
                image = folder / "source-crops" / (label + ".png")
                image.parent.mkdir(exist_ok=True)
                pix = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2), clip=rect * page.rotation_matrix, alpha=False
                )
                pixels = pix.tobytes("png")
                if not image.exists():
                    with image.open("xb") as out:
                        out.write(pixels)
                elif image.read_bytes() != pixels:
                    raise ValueError("Source intake crop changed")
                span = {"page": pg, "bbox_points": list(rect), "boundary_verified": False}
                candidates.append(
                    {
                        "id": label,
                        "number": n,
                        "statement": "",
                        "options": [],
                        "source_pages": [pg],
                        "source_spans": [span],
                        "source_evidence": [
                            {
                                **span,
                                "path": image.relative_to(folder).as_posix(),
                                "sha256": digest(image),
                                "pdf_sha256": inventory["pdf_sha256"],
                                "role": "source_reference_only",
                            }
                        ],
                        "coverage": {"role": "intake", "source_numbers": [n], "reason": status},
                        "warnings": [
                            "Source intake: transcribe the printed question and choices. "
                            "Reference band is approximate; consult the full page."
                        ],
                    }
                )
                entry.update(status=status, review_candidate=label)
            questions.append(entry)
    report = {
        "source_pdf_sha256": inventory["pdf_sha256"],
        "basis": inventory["basis"],
        "expected_entire_exam": inventory["expected_count"],
        "expected_in_scope": len(markers),
        "selected_pages": document["selected_pages"],
        "machine_candidates": machine,
        "duplicate_ocr_labels": {str(n): count for n, count in observations.items() if count > 1},
        "questions": questions,
        "question_counts": dict(Counter(q["status"] for q in questions)),
        "candidate_counts": dict(Counter(c["role"] for c in machine)),
        "scientific_content_verified": False,
    }
    document["coverage_report"] = report
    return report
