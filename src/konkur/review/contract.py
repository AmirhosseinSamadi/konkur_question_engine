"""Historical-question subset of the supplied CONTENT_STANDARD.md (§1 / D-12)."""

import re
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Literal

import pymupdf
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from konkur.review.quality import Tables, assess_content, summarize_quality

PLACEHOLDER = re.compile(r"\{\{img:(\d+)\}\}")
TEX = re.compile(r"\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]")
TAGS = {
    "b",
    "i",
    "u",
    "sub",
    "sup",
    "br",
    "span",
    "table",
    "tr",
    "td",
    "pre",
    "code",
    "img",
    "svg",
    "rect",
    "line",
    "text",
}
SVG_ATTRS = {
    "svg": {"width", "height", "viewbox", "xmlns"},
    "rect": {"x", "y", "width", "height", "rx", "ry", "fill", "stroke", "stroke-width"},
    "line": {"x1", "y1", "x2", "y2", "stroke", "stroke-width"},
    "text": {"x", "y", "fill", "font-size", "text-anchor"},
}
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
COLOR = re.compile(r"(?:#[0-9a-fA-F]{3,8}|black|white|red|green|blue|gray|grey|none)")


def image_path(root, name):
    path = PurePosixPath(name)
    if (
        path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or ":" in name
        or not re.fullmatch(r"[A-Za-z0-9_/-]+\.(?:png|webp)", name)
    ):
        raise ValueError("Unsafe PNG/WebP relative image path")
    target = (Path(root) / name).resolve()
    target.relative_to(Path(root).resolve())
    return target


def safe_attribute(tag, name, value):
    if tag == "img":
        return name in {"src", "alt"}
    if tag not in SVG_ATTRS or name not in SVG_ATTRS[tag] or value is None:
        return False
    if name == "xmlns":
        return value == "http://www.w3.org/2000/svg"
    if name in {"fill", "stroke"}:
        return bool(COLOR.fullmatch(value))
    if name == "text-anchor":
        return value in {"start", "middle", "end"}
    if name == "viewbox":
        parts = re.split(r"[ ,]+", value.strip())
        return len(parts) == 4 and all(NUMBER.fullmatch(part) for part in parts)
    return bool(NUMBER.fullmatch(value))


class ContentMarkup(HTMLParser):
    def __init__(self, images):
        super().__init__(convert_charrefs=True)
        self.images = images
        self.errors = []
        self.svg_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag == "svg":
            self.svg_depth += 1
        elif tag in {"rect", "line", "text"} and not self.svg_depth:
            self.errors.append("SVG geometry is only valid within svg")
        if self.svg_depth and tag not in SVG_ATTRS:
            self.errors.append("Only svg/rect/line/text allowed inside SVG")
        if tag not in TAGS:
            self.errors.append(f"HTML/SVG tag is outside CONTENT_STANDARD: {tag}")
        for name, value in attrs:
            if not safe_attribute(tag, name, value):
                self.errors.append(f"Unsafe/unsupported attribute: {tag}.{name}")
            if tag == "img" and name == "src" and value not in self.images:
                self.errors.append("Embedded image must be a listed relative content asset")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag not in TAGS:
            self.errors.append(f"Unsupported closing tag: {tag}")
        if tag == "svg":
            self.svg_depth = max(0, self.svg_depth - 1)


class ContentQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: Literal["cs", "ce", "it"]
    level: Literal["msc", "phd"]
    year: int = Field(ge=1000, le=9999)
    booklet_type: str = Field(pattern=r"^[A-Z]$")
    number: int = Field(ge=1)
    course: str | None = Field(pattern=r"^[a-z0-9_-]+$")
    chapter: str | None = Field(pattern=r"^[a-z0-9_-]+/c\d+$")
    text: str = Field(min_length=1)
    code: str | None
    options: list[str] = Field(min_length=4, max_length=4)
    answer: list[int]
    key_status: Literal["official", "independent", "conflict", "unresolved"]
    explanation: str | None
    note: str | None
    passage: str | None
    lang: Literal["english"] | None
    images: list[str]
    authored: Literal[False]

    @field_validator("authored", mode="before")
    @classmethod
    def historical_only(cls, value):
        if type(value) is not bool or value:
            raise ValueError("Phase 2B supports historical authored:false only")
        return value

    @field_validator("text", "explanation")
    @classmethod
    def no_empty_text(cls, value):
        if value is not None and not value.strip():
            raise ValueError("Use nonempty text or null; empty explanation violates D-12")
        return value

    @field_validator("options")
    @classmethod
    def four_nonempty(cls, value):
        if any(not option.strip() for option in value):
            raise ValueError("Four nonempty options required")
        return value

    @field_validator("answer")
    @classmethod
    def valid_answers(cls, value):
        if any(option not in range(1, 5) for option in value) or len(set(value)) != len(value):
            raise ValueError("Answer must contain unique 1–4 values, or []")
        return value

    @model_validator(mode="after")
    def chapter_course(self):
        if self.chapter and (not self.course or not self.chapter.startswith(self.course + "/")):
            raise ValueError("Chapter must belong to the explicitly assigned course")
        return self

    @property
    def stable_id(self):
        return f"{self.field}-{self.level}-{self.year}-{self.number}"


def validate_content(
    records, images_root, *, expected=None, official=None, reviewed_ids=(), source_audit=True
):
    errors, warnings, draft_ids, seen = [], [], [], set()
    quality = {}
    if not isinstance(records, list):
        return {"valid": False, "count": 0, "errors": [{"message": "Expected JSON array"}]}
    if expected is not None and len(records) != expected:
        errors.append({"message": f"Expected {expected} questions, got {len(records)}"})
    for index, raw in enumerate(records):

        def error(message, index=index):
            errors.append({"record": index, "message": message})

        try:
            question = ContentQuestion.model_validate(raw)
        except ValidationError as exc:
            error(str(exc))
            continue
        identity = question.stable_id
        if identity in seen:
            error("Duplicate stable question ID: " + identity)
        seen.add(identity)
        if official and identity in official:
            reference = official[identity]
            if (
                question.answer != reference["answer"]
                or question.booklet_type != reference["booklet_type"]
            ):
                error("Supplied official answer/booklet type must be preserved")
        if question.explanation is None:
            draft_ids.append(identity)
        strings = [
            question.text,
            *question.options,
            question.explanation or "",
            question.note or "",
            question.passage or "",
        ]
        refs = []
        for value in strings:
            refs.extend(int(match) for match in PLACEHOLDER.findall(value))
            if "{{img:" in PLACEHOLDER.sub("", value):
                error("Malformed image placeholder")
            parser = ContentMarkup(question.images)
            parser.feed(TEX.sub("", value))
            parser.close()
            for message in parser.errors:
                error(message)
            if re.search(r"</?(?:table|tr|td)\b", value, re.I):
                for message in Tables().finish(value).errors:
                    error(message)
            stack = []
            for token in re.findall(r"\\[()\[\]]", value):
                if token in (r"\(", r"\["):
                    stack.append(token)
                elif not stack or stack.pop() != {r"\)": r"\(", r"\]": r"\["}[token]:
                    error("Unbalanced MathJax delimiters")
            if stack:
                error("Unclosed MathJax delimiter")
            if re.search(r"\\(?:href|url|html\w*|require|includegraphics)\b", value):
                error("Active TeX extension is not allowed")
        if len(refs) != len(set(refs)):
            error("Duplicate image placeholder reference")
        if sorted(set(refs)) != list(range(len(question.images))):
            error("Missing/out-of-range image placeholder or unused image asset")
        if len(set(question.images)) != len(question.images):
            error("Duplicate image paths")
        for name in question.images:
            try:
                path = image_path(images_root, name)
                header = path.read_bytes()[:12]
                if not (
                    header.startswith(b"\x89PNG\r\n\x1a\n")
                    or (header.startswith(b"RIFF") and header[8:12] == b"WEBP")
                ):
                    raise ValueError("Image bytes must be PNG or WebP")
                pixmap = pymupdf.Pixmap(path)
                if pixmap.width > 1200:
                    error("Content image width exceeds 1200px: " + name)
            except (ValueError, OSError, RuntimeError) as exc:
                error("Missing/invalid content image: " + name + ": " + str(exc))
        if question.key_status == "conflict" and not question.note:
            error("Conflict must retain a note")
        assessment = (
            assess_content(raw, images_root, reviewed=identity in reviewed_ids)
            if source_audit
            else {
                "id": identity,
                "status": "human-review-required",
                "missing": [],
                "human_review": [
                    "Imported source content has no independently verified visual audit"
                ],
                "content_accuracy_verified": False,
            }
        )
        quality[identity] = assessment
        if assessment["status"] != "content-complete":
            warnings.append(
                {
                    "id": identity,
                    "status": assessment["status"],
                    "message": "; ".join(assessment["missing"] + assessment["human_review"]),
                }
            )
    return {
        "valid": not errors,
        "structurally_valid": not errors,
        "count": len(records),
        "errors": errors,
        "warnings": warnings,
        "d12_requires_draft": draft_ids,
        "publication_status": "draft",
        "content_accuracy_verified": False,
        "official_key_checked": bool(official),
        "content_completeness": quality,
        "content_summary": summarize_quality(quality.values()),
    }
