"""Generic evidence-IR CLI. No dotenv, production imports, clients or retry executor."""

import argparse
import json
from pathlib import Path

from quality_gate.engine import check_records
from quality_gate.offline import forbid_network


def main():
    forbid_network()
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True, help="Evidence IR JSON")
    parser.add_argument("--output", type=Path, required=True, help="New JSON file")
    args = parser.parse_args()
    records = json.loads(args.input.read_text(encoding="utf-8"))
    result = check_records(records)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
