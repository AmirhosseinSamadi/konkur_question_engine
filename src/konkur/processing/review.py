"""Managed exam integration on top of the existing review state and packager."""

import hashlib
import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from konkur.processing.keys import DIGITS
from konkur.processing.scientific import CONTROL
from konkur.review.candidate_content import CandidateContent
from konkur.review.candidates import CandidateSource, draft_id, escaped
from konkur.review.contract import validate_content
from konkur.review.source import digest, load
from konkur.review.store import ReviewError


class KeyConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    question_revision: int = Field(ge=0)
    number: int = Field(ge=1, le=999)
    answer: list[int] = Field(max_length=4)
    reviewer: str = Field(min_length=1, max_length=100, pattern=r"\S")
    notes: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    confirmed: bool
    page: int | None = Field(default=None, ge=1)
    literal: str = Field(default="", max_length=500)
    disposition: Literal["answer", "withdrawn"] = "answer"
    official_source_checked: bool = False

    @model_validator(mode="after")
    def explicit(self):
        if not self.confirmed or not all(1 <= a <= 4 for a in self.answer):
            raise ValueError("Explicit source confirmation and slots 1–4 required")
        if len(self.answer) != len(set(self.answer)):
            raise ValueError("Duplicate answers")
        if bool(self.answer) != (self.disposition == "answer"):
            raise ValueError("An empty official key requires explicit withdrawal")
        return self


class ManualKeyObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    number: int = Field(ge=1, le=999)
    page: int = Field(ge=1)
    literal: str = Field(min_length=1, max_length=500, pattern=r"\S")
    reviewer: str = Field(min_length=1, max_length=100, pattern=r"\S")


class ManagedSource(CandidateSource):
    def flags(self, record):
        candidate = self.entries[draft_id(record["candidate_id"])]["candidate"]
        coverage = candidate.get("coverage")
        flags = super().flags(record)
        if coverage:
            numbers = "، ".join(str(n) for n in coverage["source_numbers"]) or "—"
            labels = {
                "single": "شمارهٔ چاپی در منبع",
                "merged": "برش ادغام‌شده",
                "overlap": "برش هم‌پوشان",
                "unmatched": "بدون شمارهٔ چاپی در برش",
                "intake": "رونویسی لازم از منبع",
            }
            flags.append(
                {"kind": "known_flag", "detail": f"{labels[coverage['role']]} · {numbers}"}
            )
        return flags + [
            {"kind": "scientific_quality", "detail": warn["rule"], **warn}
            for warn in candidate.get("quality_warnings", [])
        ]


class ManagedContent(CandidateContent):
    def __init__(self, store):
        super().__init__(store)
        self.membership = {}
        inventory = self.source.root / "coverage.json"
        self.coverage = load(inventory) if inventory.is_file() else None
        for qid, item in self.source.entries.items():
            candidate = item["candidate"]
            context = candidate.get("context_id")
            if not context:
                continue
            group_id = "context-" + hashlib.sha256(context.encode()).hexdigest()[:20]
            passage = (candidate.get("contract_fragment") or {}).get("passage")
            group = self.groups.setdefault(
                group_id,
                {
                    "members": [],
                    "text": escaped(passage) if passage else None,
                    "source_images": [],
                },
            )
            group["members"].append(qid)
            group["source_images"].extend(
                r["path"] for r in item["references"] if r["kind"] == "source_page"
            )
            self.membership[qid] = group_id

    def group(self, qid):
        group_id = self.membership.get(qid)
        return self.passage(group_id) if group_id else None

    def passage(self, group_id):
        if group_id not in self.groups:
            raise ReviewError("Passage group not found", 404)
        group = self.groups[group_id]
        return self._read(
            "passage",
            group_id,
            {
                "revision": 0,
                "text": group["text"],
                "status": "draft",
                "reviewer": "",
                "notes": "Unverified segmenter context",
                "updated_at": None,
            },
        ) | {
            "id": group_id,
            "members": group["members"],
            "lang": "english",
            "source_images": list(dict.fromkeys(group["source_images"])),
        }

    def save_passage(self, group_id, request):
        group = self.passage(group_id)
        # Validate the passage independently of missing options or a detected question number.
        probe = self.project(group["members"][0])
        probe.update(
            number=1,
            passage=request.text,
            options=["a", "b", "c", "d"],
            text="Passage validation",
            images=[],
            answer=[],
            key_status="unresolved",
        )
        validation = validate_content([probe], self.image_root, source_audit=False)
        if request.status == "verified" and (not request.text or not validation["valid"]):
            raise ReviewError(
                "Passage verification requires valid nonempty text", details=validation
            )
        return self._write(
            "passage",
            group_id,
            request.revision,
            {
                "text": request.text,
                "status": request.status,
                "notes": request.notes,
            },
            request.reviewer,
        )

    def key_observations(self):
        path = self.source.root / "key-observations.json"
        return load(path) if path.is_file() else None

    def key_info(self, qid, record=None):
        record = record or self.store.get(qid)["record"]
        observed = self.key_observations()
        state = self._read("answer-key", qid, {"revision": 0})
        number = record["number"]
        manual = self._read("key-observation", qid, {"revision": 0})
        conflict = bool(
            state["revision"]
            and manual.get("number") == number
            and manual["revision"] > state.get("manual_revision", 0)
            and manual.get("literal") != state.get("literal")
        )
        return {
            "available": bool(observed),
            "pages": observed["pages"] if observed else [],
            "manual": manual,
            "conflicting_observation": conflict,
            "number": number,
            "revision": state["revision"],
            "observations": observed["entries"].get(str(number), []) if observed else [],
            "unreadable": [
                row for row in observed.get("unreadable_rows", []) if row["number"] == number
            ]
            if observed
            else [],
            "confirmation": state
            if state.get("number") == number and state["revision"] and not conflict
            else None,
        }

    def key_evidence(self, qid, number, page):
        record = self.store.get(qid)["record"]
        report = self.key_observations()
        source = self.source.manifest.get("official_key")
        if not report or not source or page not in report["pages"]:
            raise ReviewError("Choose a page from the designated key")
        if record["number"] != number or self.coverage_error(qid, number):
            raise ReviewError("Resolve the printed question identity first", 409)
        if digest(self.source.safe(source["path"])) != report["sha256"]:
            raise ReviewError("Key PDF checksum changed", 409)
        return report["sha256"]

    def observe_manual(self, qid, request):
        sha = self.key_evidence(qid, request.number, request.page)
        return self._write(
            "key-observation",
            qid,
            request.revision,
            {
                "number": request.number,
                "page": request.page,
                "literal": request.literal,
                "verified": False,
                "key_sha256": sha,
            },
            request.reviewer,
        )

    def confirm_key(self, qid, request):
        draft = self.store.get(qid)
        if (
            draft["revision"] != request.question_revision
            or draft["record"]["number"] != request.number
        ):
            raise ReviewError("Reload the current printed number before confirming the key", 409)
        report = self.key_observations()
        source = self.source.manifest.get("official_key")
        if not report or not source or report["sha256"] != source["sha256"]:
            raise ReviewError("No matching key PDF has been provided")
        if digest(self.source.safe(source["path"])) != report["sha256"]:
            raise ReviewError("Key PDF checksum changed", 409)
        observations = report["entries"].get(str(request.number), [])
        page = request.page or (observations[0]["page"] if len(observations) == 1 else None)
        self.key_evidence(qid, request.number, page)
        if re.search(r"مثبت|مشروط|شرط|ابهام|ناخوانا", request.literal):
            raise ReviewError("Retain a conditional or ambiguous key as an unverified observation")
        if (
            not observations
            or len(observations) != 1
            or observations[0]["answer"] != sorted(request.answer)
            or observations[0]["page"] != page
            or (request.literal and request.literal != observations[0]["literal"])
        ):
            if not (request.official_source_checked and request.literal.strip()):
                raise ReviewError(
                    "Scanned or disputed key requires official provenance and the literal row"
                )
            literal = request.literal.strip().translate(DIGITS)
            if request.disposition == "withdrawn":
                if literal not in {"حذف", "حذف شده", "حذف‌شده"}:
                    raise ReviewError("Retain unreadable or ambiguous wording as an observation")
            elif not re.fullmatch(r"[1-4](?:\s*[,،/+و]\s*[1-4])*", literal) or sorted(
                int(n) for n in re.findall("[1-4]", literal)
            ) != sorted(request.answer):
                raise ReviewError("Printed cell and selected slots disagree")
        snapshots = self.store.snapshots()
        if any(
            other != qid
            and self.can_claim_number(other, request.number)
            and snapshots.get(other, {"record": raw})["record"]["number"] == request.number
            for other, raw in self.source.records.items()
        ):
            raise ReviewError("Resolve the duplicate printed number first", 409)
        self._write(
            "answer-key",
            qid,
            request.revision,
            {
                "number": request.number,
                "answer": sorted(request.answer),
                "key_sha256": source["sha256"],
                "page": page,
                "literal": request.literal or observations[0]["literal"],
                "disposition": request.disposition,
                "official_source_checked": request.official_source_checked,
                "manual_revision": self._read("key-observation", qid, {"revision": 0})["revision"],
                "notes": request.notes,
                "question_revision_at_confirmation": draft["revision"],
                "observations": report["entries"].get(str(request.number), []),
            },
            request.reviewer,
        )
        return self.key_info(qid)

    def can_claim_number(self, qid, number):
        return self.coverage_error(qid, number) is None

    def complete_scope(self):
        if (
            not self.coverage
            or self.coverage["expected_in_scope"] != self.coverage["expected_entire_exam"]
        ):
            raise ReviewError("Complete release requires a full source-number inventory")
        return {draft_id(item["review_candidate"]) for item in self.coverage["questions"]}

    def question(self, qid):
        return super().question(qid) | {
            "key_confirmation": self._read("answer-key", qid, {"revision": 0}),
            "key_observation": self._read("key-observation", qid, {"revision": 0}),
        }

    def project(self, qid, record=None):
        row = super().project(qid, record)
        group = self.group(qid)
        if group:
            row.update(passage=group["text"], lang="english")
        key = self.key_info(qid, row)["confirmation"]
        if key:
            row.update(answer=key["answer"], key_status="official")
        return row

    def diagnostics(self, qid, record=None):
        record = record or self.store.get(qid)["record"]
        report = super().diagnostics(qid, record)
        row = self.project(qid, record)
        issue = self.coverage_error(qid, row["number"])
        if issue:
            report["errors"].append({"message": issue})
        if any(CONTROL.search(text) for text in [row["text"], *row["options"]]):
            report["errors"].append({"message": "Stored text contains damaged control characters"})
        options = [re.sub(r"\s+", " ", value).strip() for value in row["options"] if value.strip()]
        if len(options) != len(set(options)):
            report["errors"].append({"message": "Identical nonempty option text needs review"})
        reading = self.source.entries[qid]["candidate"].get("scientific_reading") or {}
        regions = reading.get("transcription", {}).get("regions", [])
        if not row["images"] and (
            re.search(r"(?:شکل|نمودار|مدار)\s+(?:زیر|بالا|مقابل)", row["text"])
            or any(region["kind"] == "figure" for region in regions)
        ):
            report["errors"].append({"message": "Referenced figure has no linked content crop"})
        if re.search(r"جدول\s+(?:زیر|بالا|مقابل)", row["text"]) and "<table" not in row["text"]:
            report["errors"].append({"message": "Referenced table has no structured table"})
        key = self._read("answer-key", qid, {"revision": 0})
        if key["revision"] and key.get("number") != row["number"]:
            report["errors"].append(
                {"message": "Recheck key mapping after changing printed number"}
            )
        report["structurally_valid"] = report["valid"]
        report["valid"] = not report["errors"]
        return report

    def coverage_error(self, qid, number):
        trace = self.source.entries[qid]["candidate"].get("coverage")
        if not trace:
            return None
        if trace["role"] not in ("single", "intake"):
            return "Source boundaries unresolved; use the separate source-linked question draft"
        if trace["source_numbers"] != [number]:
            return "Printed number does not match the source marker"
        return None

    def completeness(self, qid, projection=None):
        result = super().completeness(qid, projection)
        entry = self.source.entries[qid]["candidate"]
        trace = entry.get("coverage")
        if trace and (
            trace["role"] != "single"
            or self.coverage_error(qid, self.store.get(qid)["record"]["number"])
        ):
            result["review_kinds"].append("coverage")
        group = self.group(qid)
        if group and group["status"] != "verified" and result["status"] == "content-complete":
            result["status"] = "human-review-required"
        return result

    def overview(self):
        eligible, excluded = self.eligible()
        entries = self.store.snapshots()
        statuses = Counter(
            entries.get(qid, self.store.initial(qid))["status"] for qid in self.source.records
        )
        report = self.key_observations()
        numbers = {r["number"] for r in self.source.records.values() if r["number"] is not None}
        return {
            "total": len(self.source.records),
            "coverage": None
            if not self.coverage
            else {
                "expected": self.coverage["expected_in_scope"],
                "exam_total": self.coverage["expected_entire_exam"],
                "counts": self.coverage["question_counts"],
            },
            "export_eligible": len(eligible),
            "incomplete": len(excluded),
            "verified": statuses["verified"],
            "high_risk": sum(
                any(x["severity"] == "high" for x in e["candidate"].get("quality_warnings", []))
                for e in self.source.entries.values()
            ),
            "packages": len(list((self.directory / "packages").glob("*.zip"))),
            "key": None
            if report is None
            else {
                "observed_numbers": len(report["entries"]),
                "unparsed_pages": report["unparsed_pages"],
                "unreadable_rows": len(report.get("unreadable_rows", [])),
                "conflicts": report["conflicting_numbers"],
                "unmatched_numbers": sorted(
                    int(n) for n in report["entries"] if int(n) not in numbers
                ),
            },
        }
