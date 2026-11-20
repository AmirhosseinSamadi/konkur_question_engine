import math
import unicodedata
from datetime import datetime

from rapidfuzz.distance import Levenshtein


def normalized(value):
    # No Arabic/Persian-letter, numeral, punctuation, bidi or ZWNJ folding.
    return unicodedata.normalize("NFC", value.replace("\r\n", "\n"))


def text_errors(reference, hypothesis):
    reference, hypothesis = normalized(reference), normalized(hypothesis)
    words = reference.split()
    return {
        "character_errors": Levenshtein.distance(reference, hypothesis),
        "reference_characters": len(reference),
        "cer": Levenshtein.distance(reference, hypothesis) / len(reference) if reference else None,
        "word_errors": Levenshtein.distance(words, hypothesis.split()),
        "reference_words": len(words),
        "wer": Levenshtein.distance(words, hypothesis.split()) / len(words) if words else None,
    }


def valid_reference(region):
    if region.get("verified") is not True:
        return False
    if not (region.get("reviewer") or "").strip() or not isinstance(
        region.get("reference_text"), str
    ):
        raise ValueError("verified references need a nonempty reviewer and reference text")
    timestamp = datetime.fromisoformat(region.get("verified_at") or "")
    if timestamp.tzinfo is None:
        raise ValueError("reference verification time must have a timezone")
    bbox = region.get("bbox_points")
    if (
        not isinstance(bbox, list)
        or len(bbox) != 4
        or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in bbox)
        or bbox[0] >= bbox[2]
        or bbox[1] >= bbox[3]
    ):
        raise ValueError("verified reference needs an ordered finite bbox")
    if region["kind"] not in ("text", "math", "answer_cell"):
        raise ValueError("unsupported reference kind")
    return True


def hypothesis_in_region(regions, bbox, joiner):
    selected = []
    for region in sorted(regions, key=lambda r: r["reading_order"]):
        x0, y0, x1, y1 = region["bbox_points"]
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if bbox[0] <= x < bbox[2] and bbox[1] <= y < bbox[3]:
            selected.append(region["text"])
    return joiner.join(selected)


def score(results, ground_truth, source_sha256):
    empty = {
        "cer": None,
        "wer": None,
        "math_exact_match": None,
        "answer_cell_exact_match": None,
        "scored_regions": 0,
        "regions": [],
        "normalization": "NFC and CRLF->LF only; WER uses whitespace tokenization",
        "matching": "OCR region center inside reference bbox; original engine reading order",
        "scope": "verified annotated regions only; no whole-exam inference",
    }
    if ground_truth is None:
        return empty | {"status": "not_scored", "reason": "no verified ground truth supplied"}
    if ground_truth["source_sha256"] != source_sha256:
        raise ValueError("ground truth source checksum does not match benchmark")
    references = [
        (p["page_number"], r)
        for p in ground_truth["pages"]
        for r in p["regions"]
        if valid_reference(r)
    ]
    if not references:
        return empty | {"status": "not_scored", "reason": "no independently verified regions"}
    completed = [r for r in results if r["status"] == "completed"]
    outputs = {r["sample"]["page_number"]: r for r in completed}
    if len(outputs) != len(completed):
        raise ValueError("score one engine/resolution per page; duplicate pages are ambiguous")
    scores = []
    for page, ref in references:
        if page not in outputs:
            continue
        hypothesis = hypothesis_in_region(
            outputs[page]["regions"], ref["bbox_points"], ref.get("hypothesis_joiner", "\n")
        )
        alternatives = [ref["reference_text"], *ref.get("accepted_alternatives", [])]
        result = {
            "page_number": page,
            "reference_id": ref["id"],
            "kind": ref["kind"],
            "hypothesis": hypothesis,
            "reference": ref["reference_text"],
        }
        if ref["kind"] == "text":
            result.update(text_errors(ref["reference_text"], hypothesis))
        else:
            result["exact_match"] = normalized(hypothesis) in [normalized(a) for a in alternatives]
        scores.append(result)
    prose = [r for r in scores if r["kind"] == "text"]

    def rate(kind):
        subset = [r for r in scores if r["kind"] == kind]
        return sum(r["exact_match"] for r in subset) / len(subset) if subset else None

    chars = sum(r["reference_characters"] for r in prose)
    words = sum(r["reference_words"] for r in prose)
    return empty | {
        "status": "scored" if scores else "not_scored",
        "regions": scores,
        "scored_regions": len(scores),
        "verified_reference_regions": len(references),
        "unscored_reference_regions": len(references) - len(scores),
        "cer": sum(r["character_errors"] for r in prose) / chars if chars else None,
        "wer": sum(r["word_errors"] for r in prose) / words if words else None,
        "math_exact_match": rate("math"),
        "answer_cell_exact_match": rate("answer_cell"),
        "math_metric_note": "exact transcription match, not mathematical equivalence",
    }
