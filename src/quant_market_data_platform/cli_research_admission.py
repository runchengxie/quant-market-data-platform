"""Fixed local-only CLI entry points for scoped admission receipts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _scope_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)
    parser.add_argument("--out")
    parser.add_argument("--max-examples", type=int, default=10)
    parser.add_argument("--max-rows", type=int, default=5_000_000)


def add_universe_admission_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "assess-universe-admission", help="Audit scoped security admission without provider calls."
    )
    parser.set_defaults(handler=handle_universe_admission)
    parser.add_argument("--by-date-file", required=True)
    parser.add_argument("--instruments-file", required=True)
    parser.add_argument("--details-out")
    _scope_arguments(parser)


def add_asset_admission_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "assess-research-admission",
        help="Audit scoped partition-date coverage without publication.",
    )
    parser.set_defaults(handler=handle_asset_admission)
    parser.add_argument("--artifacts-root")
    parser.add_argument("--current-contract", required=True)
    parser.add_argument("--asset", required=True)
    parser.add_argument("--calendar-file", required=True)
    parser.add_argument("--max-files", type=int, default=20_000)
    _scope_arguments(parser)


def handle_universe_admission(args: argparse.Namespace) -> int:
    from .universe_admission import assess_universe_admission

    payload = assess_universe_admission(
        by_date_file=Path(args.by_date_file),
        instruments_file=Path(args.instruments_file),
        start_date=args.start_date,
        end_date=args.end_date,
        out=args.out,
        details_out=args.details_out,
        max_examples=args.max_examples,
        max_rows=args.max_rows,
    )
    print(json.dumps(payload, sort_keys=True))
    return int(not payload["formal_eligible"])


def handle_asset_admission(args: argparse.Namespace) -> int:
    from .asset_research_admission import AssetAdmissionLimits, assess_asset_research_admission

    payload = assess_asset_research_admission(
        current_contract=Path(args.current_contract),
        artifacts_root=args.artifacts_root,
        asset_key=args.asset,
        calendar_file=Path(args.calendar_file),
        start_date=args.start_date,
        end_date=args.end_date,
        out=args.out,
        limits=AssetAdmissionLimits(
            max_examples=args.max_examples, max_files=args.max_files, max_rows=args.max_rows
        ),
    )
    print(json.dumps(payload, sort_keys=True))
    return int(not payload["formal_eligible"])
