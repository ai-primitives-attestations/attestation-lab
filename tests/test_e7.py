#!/usr/bin/env python3
"""Exercise the E7 network-disabled verification matrix."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
ROOT_SHA256 = "b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91"
SOURCE_COMMIT = "3f02a6377a8c011f678c010002f0159cda0ae6d2"
SOURCE_REF = "refs/tags/e3-v1.0.3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    completed = subprocess.run([
        sys.executable, str(ROOT / "e7.py"), "verify",
        "--gh", str(args.gh.resolve(strict=True)),
        "--evidence", str(args.evidence.resolve(strict=True)),
        "--root-sha256", ROOT_SHA256,
        "--source-commit", SOURCE_COMMIT,
        "--source-ref", SOURCE_REF,
        "--report", str(args.report),
    ], capture_output=True, text=True, check=False)
    print(completed.stdout, end="")
    print(completed.stderr, end="", file=sys.stderr)
    if completed.returncode:
        return completed.returncode
    report = json.loads(args.report.read_text(encoding="utf-8"))
    results = report["results"]
    failures = sum(not item["pass"] for item in results)
    if len(results) != 10 or failures:
        return 1
    if not all(item["network_disabled"] for item in results):
        return 1
    print(f"{len(results) - failures}/{len(results)} network-disabled checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
