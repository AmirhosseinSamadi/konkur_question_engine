"""Source-audited content coverage, separate from import structure and approval."""

import hashlib
import json
from collections import Counter
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path


@lru_cache(maxsize=1)
def visual_audit():
    path = Path(__file__).with_name("data") / "1404-visual-audit.json"
    return json.loads(path.read_text(encoding="utf-8"))


def field_value(record, field):
    if field.startswith("options."):
        return record["options"][int(field.split(".")[1])]
    return record.get(field) or ""


class Tables(HTMLParser):
    """Capture strict, rectangular tables without changing source cell order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.errors, self.stack = [], [], []
        self.table = self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag not in {"table", "tr", "td"}:
            return
        parent = self.stack[-1] if self.stack else None
        if (tag, parent) not in {("table", None), ("tr", "table"), ("td", "tr")}:
            self.errors.append("Invalid or nested table structure")
        self.stack.append(tag)
        if tag == "table":
            self.table = []
        elif tag == "tr":
            self.row = []
        else:
            self.cell = []

    def handle_endtag(self, tag):
        if tag not in {"table", "tr", "td"}:
            return
        if not self.stack or self.stack.pop() != tag:
            self.errors.append("Unbalanced table tags")
        if tag == "td" and self.row is not None and self.cell is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        elif tag == "tr" and self.table is not None and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            if (
                not self.table
                or not self.table[0]
                or any(len(row) != len(self.table[0]) for row in self.table)
                or any(not cell for row in self.table for cell in row)
            ):
                self.errors.append("Table rows must have equal nonempty cell counts")
            self.tables.append(self.table)
            self.table = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def finish(self, value):
        self.feed(value)
        self.close()
        if self.stack:
            self.errors.append("Unclosed table tags")
        return self


def assess_content(record, images_root, *, reviewed=False):
    """Completeness is coverage of known source requirements, never a truth score."""
    qid = f"{record['field']}-{record['level']}-{record['year']}-{record['number']}"
    entry = visual_audit()["questions"].get(qid)
    missing, review = [], []
    if not entry:
        return {
            "id": qid,
            "status": "human-review-required",
            "coverage_complete": None,
            "audit_covered": False,
            "missing": [],
            "human_review": ["No source visual audit for this question"],
            "human_review_required": True,
            "content_accuracy_verified": False,
        }
    for figure in entry["figures"]:
        path = figure["path"]
        if path not in record["images"]:
            missing.append(f"Required figure missing: {figure['field']} / {path}")
            continue
        index = record["images"].index(path)
        if "{{img:" + str(index) + "}}" not in field_value(record, figure["field"]):
            missing.append("Required figure is referenced in the wrong question/option field")
        try:
            if (
                hashlib.sha256((Path(images_root) / path).read_bytes()).hexdigest()
                != figure["asset_sha256"]
            ):
                missing.append("Source-traced figure bytes changed: " + path)
        except OSError:
            missing.append("Source-traced figure file missing: " + path)
    for table in entry["tables"]:
        parsed = Tables().finish(field_value(record, table["field"]))
        if parsed.errors or table["rows"] not in parsed.tables:
            missing.append("Required source table missing/changed: " + table["field"])
    for code in entry.get("code", []):
        if field_value(record, "code") != code["text"]:
            missing.append("Required source code/sequence missing or changed")
    for finding in entry["findings"]:
        if finding.get("bad_fragment"):
            if finding["bad_fragment"] in field_value(record, finding["field"]):
                missing.append(finding["message"])
            elif not reviewed:
                review.append("Source discrepancy changed; independent review pending")
        elif finding.get("requires_review") and not reviewed:
            review.append(finding["message"])
    if (entry["figures"] or entry["tables"] or entry.get("code")) and not reviewed:
        review.append("Source-derived visual/structured content awaits independent review")
    status = (
        "content-incomplete"
        if missing
        else ("human-review-required" if review else "content-complete")
    )
    return {
        "id": qid,
        "status": status,
        "coverage_complete": not missing,
        "audit_covered": True,
        "classification": entry["classification"],
        "severity": "high" if missing else ("medium" if review else "info"),
        "review_kinds": entry["review_kinds"],
        "missing": missing,
        "human_review": review,
        "human_review_required": bool(missing or review),
        "source": entry["source"],
        "recommended_fixes": entry["recommended_fixes"],
        "content_accuracy_verified": False,
    }


def summarize_quality(values):
    return dict(Counter(value["status"] for value in values))
