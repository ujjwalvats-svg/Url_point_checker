#!/usr/bin/env python3
"""URL Endpoint Parity Checker.

Reads a list of source URLs, maps each to the target host from
TARGET_BASE_URL, fetches the target, and writes a PASS/FAIL HTML report.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from core import DEFAULT_SOFT_404_KEYWORDS, normalize_base, parse_input, run_checks
from report import render_report


def _load_keywords() -> list[str]:
    raw = os.environ.get("SOFT_404_KEYWORDS")
    if not raw:
        return list(DEFAULT_SOFT_404_KEYWORDS)
    return [kw.strip().lower() for kw in raw.split(",") if kw.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check whether source URLs have parity on a target host."
    )
    parser.add_argument("--input", "-i", required=True, help="Path to .txt or .csv input file")
    parser.add_argument("--output", "-o", default="report.html", help="Path to HTML report (default: report.html)")
    parser.add_argument("--workers", "-w", type=int, default=10, help="Concurrent workers (default: 10)")
    parser.add_argument("--timeout", "-t", type=int, default=15, help="Per-request timeout seconds (default: 15)")
    args = parser.parse_args(argv)

    target_base = os.environ.get("TARGET_BASE_URL", "").strip()
    if not target_base:
        print("ERROR: TARGET_BASE_URL environment variable is required.", file=sys.stderr)
        print("       Example: TARGET_BASE_URL=https://oursite.com", file=sys.stderr)
        return 2
    target_base = normalize_base(target_base)

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"ERROR: Input file not found: {input_path}", file=sys.stderr)
        return 2
    if input_path.suffix.lower() not in {".txt", ".csv"}:
        print(f"ERROR: Unsupported input extension {input_path.suffix!r}. Use .txt or .csv.", file=sys.stderr)
        return 2

    try:
        source_urls = parse_input(input_path)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not source_urls:
        print(f"ERROR: No URLs found in {input_path}", file=sys.stderr)
        return 2

    keywords = _load_keywords()

    print(f"Target base   : {target_base}")
    print(f"Input file    : {input_path}  ({len(source_urls)} URL(s))")
    print(f"Workers       : {args.workers}")
    print(f"Timeout       : {args.timeout}s")
    print(f"Soft-404 kws  : {keywords}")
    print("-" * 60)

    results = run_checks(
        source_urls=source_urls,
        target_base=target_base,
        workers=max(1, args.workers),
        timeout=args.timeout,
        keywords=keywords,
        progress=True,
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_report(results, target_base, output_path, input_path)

    total = len(results)
    passed = sum(1 for r in results if r.result == "PASS")
    failed = total - passed
    print("-" * 60)
    print(f"Total: {total}  Pass: {passed}  Fail: {failed}")
    print(f"Report: {output_path.resolve()}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
