"""Regenerate committed frontend contracts. Run from the repository root."""

import argparse
import json
from pathlib import Path

from konkur.api import create_app
from konkur.core.config import Settings
from konkur.schemas.api import ExamsResponse, HealthResponse, SubjectsResponse
from konkur.schemas.question import QuestionV1
from konkur.schemas.source import SourceMetadata

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    models = {
        "question-v1": QuestionV1,
        "source-metadata": SourceMetadata,
        "exams-v1": ExamsResponse,
        "subjects-v1": SubjectsResponse,
        "health": HealthResponse,
    }
    artifacts = {
        f"contracts/{key}.schema.json": model.model_json_schema() for key, model in models.items()
    }
    artifacts["openapi.json"] = create_app(Settings(_env_file=None)).openapi()
    stale = []
    for name, payload in artifacts.items():
        path = ROOT / "docs" / name
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if stale:
        raise SystemExit(f"Stale contracts: {', '.join(stale)}")
    print("Contracts are current." if args.check else "Contracts exported.")


if __name__ == "__main__":
    main()
