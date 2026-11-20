from collections import Counter


def diagnostic(code: str, stage: str, message: str, severity: str = "review") -> dict:
    return {"code": code, "stage": stage, "severity": severity, "message": message}


def page_counts(pages: list[dict]) -> dict:
    counts = Counter(page["status"] for page in pages)
    return {key: counts[key] for key in ("successful", "review_required", "failed", "pending")}
