import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from jsonschema import ValidationError as JsonSchemaError
from pydantic import ValidationError

from konkur.schemas.question import QuestionV1
from konkur.schemas.source import SourceMetadata

ROOT = Path(__file__).resolve().parents[1]


def example():
    return json.loads((ROOT / "examples" / "question-v1.json").read_text(encoding="utf-8"))


def test_question_example_and_generated_json_schema():
    data = example()
    schema = json.loads((ROOT / "docs/contracts/question-v1.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(data)
    question = QuestionV1.model_validate(data)
    assert question.schema_version == "1.0"
    assert "\\" in question.content_markdown
    assert schema == QuestionV1.model_json_schema()
    assert QuestionV1.model_validate_json(question.model_dump_json()) == question


@pytest.mark.parametrize(
    "change", ["three_options", "invalid_position", "unknown_field", "version"]
)
def test_json_schema_rejects_structural_errors(change):
    data = example()
    if change == "three_options":
        data["options"].pop()
    elif change == "invalid_position":
        data["options"][0]["position"] = 5
    elif change == "unknown_field":
        data["unexpected"] = True
    else:
        data["schema_version"] = "2.0"
    with pytest.raises(JsonSchemaError):
        Draft202012Validator(QuestionV1.model_json_schema()).validate(data)


def test_semantic_validation_guards():
    for mutate in (
        lambda d: d["options"][0].update(position=2),
        lambda d: d["review"].update(status="approved"),
        lambda d: d["official_answer"].update(status="official", option_position=1),
        lambda d: d["source_reference"]["pages"][0].update(
            bbox={"x0": 10, "y0": 0, "x1": 0, "y1": 10}
        ),
    ):
        data = copy.deepcopy(example())
        mutate(data)
        with pytest.raises(ValidationError):
            QuestionV1.model_validate(data)


def test_source_schema_is_generated_and_requires_timezone(metadata):
    schema = json.loads((ROOT / "docs/contracts/source-metadata.schema.json").read_text())
    assert schema == SourceMetadata.model_json_schema()
    Draft202012Validator(schema).validate(metadata.model_dump(mode="json"))
    data = metadata.model_dump(mode="json")
    data["acquired_at"] = "2026-11-04T00:00:00"
    with pytest.raises(ValidationError):
        SourceMetadata.model_validate(data)
