"""Generic draft adapter reusing the Studio's audited crops, history and packager."""

import copy
from collections import Counter
from pathlib import Path

from konkur.review.candidates import project_draft
from konkur.review.content import ContentWorkspace, content_metadata


class CandidateContent(ContentWorkspace):
    def __init__(self, store):
        self.store, self.source = store, store.source
        self.directory = store.directory
        self.image_root = self.directory / "content-images"
        self.image_root.mkdir(exist_ok=True)
        content_metadata.create_all(store.engine)
        self.booklet_type = self.source.exam["booklet_type"]
        self.groups, self.group_for, self.official = {}, {}, {}
        self.standard = Path(__file__).resolve().parents[3] / "docs/CONTENT_STANDARD.md"
        self.source.content = self

    def question(self, qid):
        self.store.get(qid)
        candidate = self.source.entries[qid]["candidate"]
        return self._read(
            "question",
            qid,
            {
                "revision": 0,
                "course": None,
                "lang": (candidate.get("contract_fragment") or {}).get("lang"),
                "assets": [],
                "reviewer": "",
                "updated_at": None,
            },
        )

    def group(self, qid):
        return None

    def crop_sources(self, qid):
        self.store.get(qid)
        return [
            {key: ref[key] for key in ("path", "width", "height")}
            for ref in self.source.entries[qid]["references"]
        ]

    def save_metadata(self, qid, request):
        value = self.question(qid)
        value.update(course=request.course, lang=request.lang)
        return self._write("question", qid, request.revision, value, request.reviewer)

    def project(self, qid, record=None):
        raw = copy.deepcopy(record if record is not None else self.store.get(qid)["record"])
        content = self.question(qid)
        # Keep asset indices stable. Unreferenced/missing assets are validator errors,
        # rather than silently renumbering placeholders or inventing visual content.
        return project_draft(
            raw,
            self.source.exam,
            content["course"],
            content["lang"],
            [asset["path"] for asset in content["assets"]],
        )

    def diagnostics(self, qid, record=None):
        record = record if record is not None else self.store.get(qid)["record"]
        report = self.source.validate([record])
        others = self.store.snapshots()
        number = record["number"]
        duplicates = [
            other
            for other, raw in self.source.records.items()
            if other != qid
            and number is not None
            and others.get(other, {"record": raw})["record"]["number"] == number
            and self.can_claim_number(other, number)
        ]
        if duplicates:
            report["errors"].append(
                {
                    "message": "Duplicate printed question number",
                    "number": number,
                    "other_candidate_ids": duplicates,
                }
            )
        report["valid"] = not report["errors"]
        report["structurally_valid"] = report["valid"]
        return report

    def can_claim_number(self, qid, number):
        return True

    def completeness(self, qid, projection=None):
        report = self.diagnostics(qid)
        pending = self.needs_review(qid)
        return {
            "id": qid,
            "status": "content-incomplete"
            if not report["valid"]
            else ("human-review-required" if pending else "content-complete"),
            "coverage_complete": None,
            "audit_covered": False,
            "missing": [error["message"] for error in report["errors"]],
            "human_review": [flag["detail"] for flag in self.source.flags(self.source.records[qid])]
            if pending
            else [],
            "review_kinds": ["visual", "formula", "structured"],
            "content_accuracy_verified": False,
        }

    def detail(self, qid):
        result = super().detail(qid)
        result["validation"] = self.diagnostics(qid)
        result["import_draft"] = True
        result["candidate_id"] = self.source.records[qid]["candidate_id"]
        result["detected_number"] = self.source.records[qid]["number"]
        return result

    def eligible(self):
        eligible, excluded = [], {}
        for qid in self.source.records:
            report = self.diagnostics(qid)
            if report["valid"]:
                eligible.append(qid)
            else:
                excluded[qid] = report["errors"]
        return eligible, excluded

    def import_summary(self):
        eligible, excluded = self.eligible()
        return {
            "exam": self.source.exam,
            "candidate_count": len(self.source.records),
            "draft_export_eligible": len(eligible),
            "excluded_count": len(excluded),
            "excluded": excluded,
            "auto_approved": 0,
            "review_statuses": dict(
                Counter(self.store.get(qid)["status"] for qid in self.source.records)
            ),
            "official_key": self.source.manifest.get("official_key"),
        }
