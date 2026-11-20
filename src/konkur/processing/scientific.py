"""Structured secondary readings and diagnostics. Source crops remain reference assets."""

import html
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from konkur.review.contract import TEX


class Structured(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Choice(Structured):
    slot: int = Field(ge=1, le=4)
    text: str = Field(max_length=12000)


class Region(Structured):
    kind: Literal["figure", "table", "formula", "unreadable"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    text: str | None
    rows: list[list[str | None]] | None


class Transcription(Structured):
    statement: str | None = Field(max_length=25000)
    options: list[Choice] = Field(max_length=4)
    passage: str | None = Field(max_length=30000)
    regions: list[Region] = Field(max_length=40)
    uncertainty: list[str] = Field(max_length=40)

    def check_geometry(self):
        for item in self.regions:
            x0, y0, x1, y1 = item.bbox
            if not (0 <= x0 < x1 <= 1000 and 0 <= y0 < y1 <= 1000):
                raise ValueError("Invalid model region")
        if len({option.slot for option in self.options}) != len(self.options):
            raise ValueError("Duplicate model option slots")
        return self


def table_markup(rows):
    """Return safe contract HTML only for complete rectangular cells."""
    if not rows or not rows[0] or len(rows) > 50 or len(rows[0]) > 25:
        return None
    if any(len(row) != len(rows[0]) or any(cell is None for cell in row) for row in rows):
        return None
    # Preserve literal comparisons within delimited TeX spans through the existing adapter.
    from konkur.review.candidates import escaped

    return (
        "<table>"
        + "".join(
            "<tr>" + "".join("<td>" + escaped(cell) + "</td>" for cell in row) + "</tr>"
            for row in rows
        )
        + "</table>"
    )


CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)")
TEX_START = re.compile(r"\\(?:frac|sqrt|sum|int|lim|begin|alpha|lambda|rho|pi)\b")
COMMANDS = re.compile(r"\\(?:require|href|url|class|style|cssId|html\w*|input|include)\b")


def quality(candidate):
    source = candidate["source_spans"]
    findings = []

    def warn(rule, field, severity="high", spans=None):
        findings.append(
            {
                "rule": rule,
                "field": field,
                "severity": severity,
                "source_spans": spans if spans else source,
            }
        )

    options = candidate["options"]
    if not candidate["statement"].strip():
        warn("missing_statement", "statement")
    for slot in range(1, 5):
        matches = [o for o in options if o["position"] == slot]
        if not matches or not any(o["text"].strip() for o in matches):
            warn("missing_option", f"option:{slot}")
        if len(matches) > 1:
            warn("duplicate_slot", f"option:{slot}")
    nonempty = [o["text"].strip() for o in options if o["text"].strip()]
    if len(nonempty) != len(set(nonempty)):
        warn("duplicate_option_text", "options")

    def syntax(text, field, spans=None):
        if CONTROL.search(text):
            warn("invalid_control_character", field, spans=spans)
        remainder = TEX.sub("", text)
        if any(mark in remainder for mark in (r"\(", r"\)", r"\[", r"\]")) or COMMANDS.search(text):
            warn("invalid_or_unsafe_math", field, spans=spans)
        elif TEX_START.search(remainder):
            warn("math_delimiters_missing", field, "medium", spans)
        for expr in TEX.findall(text):
            if expr.count("{") != expr.count("}"):
                warn("unbalanced_math_braces", field, spans=spans)
                break

    syntax(candidate["statement"], "statement")
    for option in options:
        syntax(option["text"], f"option:{option['position']}", option.get("source_spans"))
    reading = candidate.get("scientific_reading")
    if reading:
        transcription = reading["transcription"]
        if transcription["statement"] is not None:
            syntax(transcription["statement"], "vision:statement")
        for option in transcription["options"]:
            syntax(option["text"], f"vision:option:{option['slot']}")
        pairs = [(candidate["statement"], transcription["statement"], "statement")]
        by_slot = {o["slot"]: o["text"] for o in transcription["options"]}
        pairs.extend(
            (o["text"], by_slot.get(o["position"]), f"option:{o['position']}") for o in options
        )
        for local, remote, field in pairs:
            if remote and " ".join(local.split()) != " ".join(remote.split()):
                warn("different_readings", field, "medium")
        for region in transcription["regions"]:
            if region["kind"] == "figure":
                warn("verify_required_figure", "vision:figure", spans=[region["source"]])
            if region["kind"] == "table" and table_markup(region["rows"]) is None:
                warn("incomplete_table_cells", "vision:table", spans=[region["source"]])
        if transcription["uncertainty"]:
            warn("provider_uncertainty", "vision", "medium")
    if re.search(
        r"(?:شکل|نمودار|مدار|جدول)\s+(?:زیر|بالا|مقابل|روبرو|روبه)", candidate["statement"]
    ):
        warn("inspect_visual_reference", "statement")
    if any(
        re.search(r"order|boundary|continu|merge|split", w, re.I)
        for w in candidate.get("warnings", [])
    ):
        warn("inspect_order_and_boundaries", "question", "medium")
    return findings


def editor_reading(transcription):
    """Return selectable text, never a verified replacement or fabricated option."""
    from konkur.review.candidates import escaped

    return {
        "statement": escaped(transcription["statement"]) if transcription["statement"] else None,
        "options": [
            {"slot": o["slot"], "text": escaped(o["text"])}
            for o in transcription["options"]
            if o["text"]
        ],
        "passage": escaped(transcription["passage"]) if transcription["passage"] else None,
        "tables": [
            table_markup(r["rows"]) for r in transcription["regions"] if r["kind"] == "table"
        ],
        "warning_notes": [
            html.unescape(" ".join(text.split())) for text in transcription["uncertainty"]
        ],
    }
