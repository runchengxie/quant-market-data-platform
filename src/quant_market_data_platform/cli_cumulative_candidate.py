"""Explicit bounded cumulative candidate command; no publication side effects."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def add_candidate_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "materialize-trade-date-candidate",
        help="Build a pinned isolated cumulative candidate without publication.",
    )
    parser.set_defaults(handler=handle_candidate)
    parser.add_argument("--dataset", required=True, choices=("limit_step", "limit_cpt_list"))
    for name in (
        "base-dir",
        "stage-dir",
        "candidate-dir",
        "expected-dates",
        "base-manifest-sha256",
        "base-content-sha256",
        "stage-manifest-sha256",
        "stage-content-sha256",
    ):
        parser.add_argument(f"--{name}", required=True)
    for name in ("max-files", "max-content-bytes", "max-rows"):
        parser.add_argument(f"--{name}", type=int, required=True)


def handle_candidate(args: argparse.Namespace) -> int:
    from .cumulative_candidate import (
        CandidateLimits,
        CandidateRequest,
        SourceIdentity,
        materialize_trade_date_candidate,
    )

    result = materialize_trade_date_candidate(
        CandidateRequest(
            args.dataset,
            Path(args.base_dir),
            Path(args.stage_dir),
            Path(args.candidate_dir),
            tuple(args.expected_dates.split(",")),
            SourceIdentity(args.base_manifest_sha256, args.base_content_sha256),
            SourceIdentity(args.stage_manifest_sha256, args.stage_content_sha256),
            CandidateLimits(args.max_files, args.max_content_bytes, args.max_rows),
        )
    )
    print(json.dumps(result, sort_keys=True))
    return 0
