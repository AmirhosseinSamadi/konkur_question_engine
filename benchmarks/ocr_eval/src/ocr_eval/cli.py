import argparse
import json
from pathlib import Path

from ocr_eval.common import read_json, write_json
from ocr_eval.metrics import score
from ocr_eval.prepare import prepare
from ocr_eval.runner import execute


def main():
    parser = argparse.ArgumentParser(prog="konkur-ocr-eval")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("prepare")
    create.add_argument("--pdf", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--pages", default="3,6,15,20,27")
    create.add_argument("--dpis", default="150,300")
    run = commands.add_parser("run")
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--engine", choices=["paddle", "mineru"], required=True)
    run.add_argument("--dpi", type=int, default=300)
    run.add_argument("--threads", type=int, default=4)
    run.add_argument("--timeout", type=int, default=1200)
    run.add_argument("--ground-truth", type=Path)
    run.add_argument("--fail-fast", action="store_true")
    scoring = commands.add_parser("score")
    scoring.add_argument("--summary", type=Path, required=True)
    scoring.add_argument("--ground-truth", type=Path, required=True)
    scoring.add_argument("--output", type=Path, required=True)
    report = commands.add_parser("report")
    report.add_argument("--summaries", type=Path, nargs="+", required=True)
    report.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(
            prepare(
                args.pdf,
                args.output,
                [int(p) for p in args.pages.split(",")],
                [int(d) for d in args.dpis.split(",")],
            )
        )
    elif args.command == "run":
        if args.threads < 1 or args.timeout < 1:
            parser.error("threads and timeout must be positive")
        result = execute(
            args.manifest,
            args.output,
            args.engine,
            args.dpi,
            args.threads,
            args.timeout,
            args.ground_truth,
            args.fail_fast,
        )
        print(
            json.dumps(
                {
                    "completed": result["completed_samples"],
                    "attempted": result["attempted_samples"],
                    "metrics": result["metrics"],
                }
            )
        )
        return 0 if result["completed_samples"] == result["selected_samples"] else 1
    elif args.command == "score":
        summary = read_json(args.summary)
        metrics = score(
            summary["results"],
            read_json(args.ground_truth),
            summary["manifest"]["source"]["sha256"],
        )
        write_json(args.output, metrics)
        print(json.dumps(metrics, ensure_ascii=False))
    else:
        from ocr_eval.report import generate_report

        generate_report(args.summaries, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
