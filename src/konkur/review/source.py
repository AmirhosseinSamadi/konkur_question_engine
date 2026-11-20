import hashlib
import importlib.util
import json
import re
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

from konkur.review.contract import TAGS, safe_attribute


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(record):
    return "-".join(str(record[k]) for k in ("field", "level", "year", "number"))


class MarkupCheck(HTMLParser):
    """A release gate, not a rewriting sanitizer. Drafts retain original input."""

    allowed = {"p", "br", "b", "strong", "i", "em", "sub", "sup", "pre", "code", "img"} | TAGS

    def __init__(self, images):
        super().__init__(convert_charrefs=True)
        self.images = images
        self.errors = []

    def handle_starttag(self, tag, attrs):
        # Literal < comparisons in math are not HTML tags according to HTMLParser.
        if tag not in self.allowed:
            self.errors.append(f"Unsupported HTML tag: {tag}")
        for name, value in attrs:
            if not safe_attribute(tag, name, value):
                self.errors.append(f"Unsafe HTML attribute: {tag}.{name}")
            if name == "src" and value not in self.images:
                self.errors.append("Image must reference an existing record asset")

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if tag not in self.allowed:
            self.errors.append(f"Unsupported HTML end tag: {tag}")


class Handoff:
    def provenance_for(self, record):
        return self.provenance[record["number"]]

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.checksums = load(self.root / "SHA256SUMS.json")
        self.verify()
        spec = importlib.util.spec_from_file_location(
            "konkur_phase1_exchange", self.root / "tools/engine.py"
        )
        self.exporter = importlib.util.module_from_spec(spec)
        # Compile the verified original without creating __pycache__ in the handoff.
        engine_path = self.root / "tools/engine.py"
        exec(compile(engine_path.read_bytes(), str(engine_path), "exec"), self.exporter.__dict__)
        rows = load(self.root / "export/exchange.all.json")
        self.records = {identity(q): q for q in rows}
        if len(rows) != 115 or len(self.records) != 115:
            raise ValueError("Handoff must contain 115 unique exchange records")
        self.provenance = {q["number"]: q for q in load(self.root / "export/provenance.json")}
        self.asset_origins = {
            asset["destination"]: asset["source"]
            for asset in load(self.root / "export/asset_manifest.json")
        }
        self.issues = defaultdict(list)
        for issue in load(self.root / "export/quality.json")["issues"]:
            self.issues[issue["number"]].append(issue)
        for number, text in {
            31: "تعارض احتمالی کلید رسمی؛ پاسخ رسمی ۳ حفظ شود.",
            79: "نمادگذاری ریاضی نیاز به بازبینی دارد.",
            112: "ابهام گزینه‌ها نیاز به بازبینی دارد.",
        }.items():
            self.issues[number].append({"number": number, "kind": "known_flag", "detail": text})
        self.assets = {}
        for name in self.checksums:
            if name.startswith("export/") and name.endswith(".png"):
                self.assets[name.removeprefix("export/")] = self.safe(name)
        self.fingerprint = hashlib.sha256(
            json.dumps(self.checksums, sort_keys=True).encode()
        ).hexdigest()
        report = self.exporter.validate(rows, self.root / "export", 115)
        if not report["valid"]:
            raise ValueError("Handoff exchange validation failed")
        for q in rows:
            self.source_image(q)

    def safe(self, name):
        target = (self.root / name).resolve()
        target.relative_to(self.root)
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe handoff path")
        return target

    def verify(self):
        for name, expected in self.checksums.items():
            if digest(self.safe(name)) != expected:
                raise ValueError(f"Handoff checksum mismatch: {name}")

    def source_image(self, record):
        ref = "source_images/" + self.provenance[record["number"]]["source_image"]
        if ref not in self.assets:
            raise ValueError(f"Missing source crop: {ref}")
        return ref

    def flags(self, record):
        return [
            q
            for q in self.issues[record["number"]]
            if q["kind"] in ("known_flag", "content_review", "passage_scan_fallback")
        ]

    def presentation(self, record):
        """Derived UI metadata only; never change the exchange image manifest/content."""
        images = {}
        for ref in record["images"]:
            origin = self.asset_origins.get(ref, "")
            if origin.startswith("questions/"):
                role = "source_reference"
            elif origin.startswith("pages/"):
                role = "shared_passage" if ref in (record.get("ctx") or "") else "source_reference"
            else:
                # Do not hide unclassified/isolated figures based on filenames or alt text.
                role = "content"
            images[ref] = {"role": role, "source": origin or None}
        return {"images": images}

    def immutable_errors(self, original, record):
        errors = []
        for key in ("field", "level", "year", "number", "images"):
            if original[key] != record.get(key):
                errors.append(f"Source identity/assets cannot change: {key}")
        # Supplied official values are evidence, not an editable independent solution.
        if record.get("answer") != original["answer"]:
            errors.append("Supplied official answer must be preserved; put disagreements in notes")
        allowed_status = {original["key_status"], "conflict"}
        if record.get("key_status") not in allowed_status:
            errors.append("Supplied official/conflict key provenance cannot be downgraded")
        for ref in original["images"]:
            # Keep essential figure/passage context, even when surrounding prose is edited.
            if any(ref in (original.get(k) or "") for k in ("text", "ctx")):
                if not any(ref in (record.get(k) or "") for k in ("text", "ctx")):
                    errors.append(f"Required source/passage image reference removed: {ref}")
        return errors

    def validate(self, records, assets=None):
        report = self.exporter.validate(records, assets or self.root / "export", len(records))
        for index, record in enumerate(records):
            original = self.records.get(identity(record))
            errors = self.immutable_errors(original, record) if original else ["Unknown identity"]
            parser = MarkupCheck(record.get("images", []))
            strings = [record.get(k) or "" for k in ("text", "ctx", "note", "explanation")]
            strings.extend(record.get("options", []))
            for value in strings:
                # Literal comparisons inside TeX are text, not HTML tag syntax.
                markup = re.sub(r"\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]", "", value)
                parser.feed(markup)
                parser.close()
            errors.extend(parser.errors)
            # Block executable TeX extensions; preview only enables a restricted package list.
            if any(
                re.search(r"\\(?:href|html\w*|require|includegraphics)\b", value)
                for value in strings
            ):
                errors.append("Unsupported active TeX command")
            for message in errors:
                report["errors"].append({"record": index, "message": message})
        report["valid"] = not report["errors"]
        return report
