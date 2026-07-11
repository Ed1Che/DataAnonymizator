"""Command-line interface.

    dataanonymizator seed      # generate the synthetic raw database
    dataanonymizator run       # run the anonymization pipeline
    dataanonymizator examples  # write before/after comparison samples
    dataanonymizator report    # print the latest risk report

`run --k N` overrides the k in config/anonymization_rules.yaml for one run
(useful for comparing k=3 / k=5 / k=10 risk reports).
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

from dataanonymizator.config import AnonymizationRules, Settings
from dataanonymizator.pipeline import AnonymizationPipeline
from dataanonymizator.utils.logging_utils import get_logger
from dataanonymizator.utils.paths import EXAMPLES_DIR, OUTPUT_DIR, PROJECT_ROOT

logger = get_logger(__name__)


def _cmd_seed(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(PROJECT_ROOT / "database"))
    from seed import seed_database  # local script, not part of the package

    count = seed_database(count=args.count, rng_seed=args.seed)
    print(f"Seeded {count} synthetic participants (fictional data).")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    rules = AnonymizationRules.load(Path(args.rules) if args.rules else None)
    if args.k is not None:
        k_section = dict(rules.k_anonymity, k=args.k)
        rules = dataclasses.replace(rules, k_anonymity=k_section)
    pipeline = AnonymizationPipeline(
        rules=rules,
        output_dir=Path(args.output) if args.output else None,
    )
    result = pipeline.run()
    ka = result.stats["k_anonymity"]
    print(
        f"Run {result.run_id}: {ka['records_before']} records in, "
        f"{ka['records_after']} out (k={ka['k']}, "
        f"{ka['suppressed_records']} suppressed). "
        f"Outputs + risk report in {args.output or OUTPUT_DIR}"
    )
    return 0


def _cmd_examples(args: argparse.Namespace) -> int:
    settings = Settings.from_env(allow_insecure_salt=True)
    engine = create_engine(settings.database_url)
    try:
        raw = pd.read_sql_table("participants_raw", engine).head(args.rows)
    finally:
        engine.dispose()
    anonymized_path = OUTPUT_DIR / "research_dataset.csv"
    if not anonymized_path.exists():
        print("Run `dataanonymizator run` first: no anonymized dataset found.", file=sys.stderr)
        return 1
    anonymized = pd.read_csv(anonymized_path).head(args.rows)

    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    before = EXAMPLES_DIR / "before.csv"
    after = EXAMPLES_DIR / "after.csv"
    raw.to_csv(before, index=False)
    anonymized.to_csv(after, index=False)
    print(f"Wrote {before} and {after} ({args.rows} rows each; all data synthetic).")
    return 0


def _cmd_report(_: argparse.Namespace) -> int:
    report_path = OUTPUT_DIR / "risk_report.md"
    if not report_path.exists():
        print("No risk report yet — run `dataanonymizator run` first.", file=sys.stderr)
        return 1
    print(report_path.read_text(encoding="utf-8"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dataanonymizator",
        description="Anonymize sensitive survey data into a research-ready dataset.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="generate the synthetic raw database")
    seed.add_argument("--count", type=int, default=1500)
    seed.add_argument("--seed", type=int, default=42)
    seed.set_defaults(func=_cmd_seed)

    run = sub.add_parser("run", help="run the anonymization pipeline")
    run.add_argument("--k", type=int, default=None, help="override k (e.g. 3, 5, 10)")
    run.add_argument("--rules", default=None, help="alternative rules YAML")
    run.add_argument("--output", default=None, help="alternative output directory")
    run.set_defaults(func=_cmd_run)

    examples = sub.add_parser("examples", help="write before/after sample CSVs")
    examples.add_argument("--rows", type=int, default=15)
    examples.set_defaults(func=_cmd_examples)

    report = sub.add_parser("report", help="print the latest risk report")
    report.set_defaults(func=_cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
