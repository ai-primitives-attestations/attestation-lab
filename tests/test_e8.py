#!/usr/bin/env python3
"""Exercise baseline and reusable-workflow build comparison."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import e0



def invoke(role, source, baseline, reusable, report):
    return subprocess.run([
        sys.executable, str(ROOT / "e8.py"), "compare",
        "--source", str(source),
        "--baseline", str(baseline),
        "--reusable", str(reusable),
        "--report", str(report),
    ], capture_output=True, text=True, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--role", choices=("server", "client", "both"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    roles = ("server", "client") if args.role == "both" else (args.role,)
    results = []
    with tempfile.TemporaryDirectory(prefix="attestation-e8-") as directory:
        temp = Path(directory)

        def exercise(name, mutate=None, expected="accept", reason=None):
            baseline = temp / f"{name}-baseline"
            reusable = temp / f"{name}-reusable"
            for role in roles:
                baseline_role = temp / f"{name}-{role}-baseline"
                reusable_role = temp / f"{name}-{role}-reusable"
                if mutate == "baseline":
                    e0.build(source, baseline_role)
                    e0.build(source, reusable_role)
                    with (baseline_role / "synthetic-collection-1.0.0.zip").open("ab") as stream:
                        stream.write(b"altered")
                report = temp / f"{name}-{role}.json"
                completed = invoke(role, source, baseline_role, reusable_role, report)
                actual = "accept" if completed.returncode == 0 else "reject"
                passed = actual == expected
                text = completed.stdout + completed.stderr
                if reason:
                    passed = passed and reason in text
                results.append({
                    "case": name,
                    "role": role,
                    "expected": expected,
                    "actual": actual,
                    "pass": passed,
                    "reason": reason,
                })
                if not passed:
                    print(f"{name}/{role}: unexpected outcome: {text}", file=sys.stderr)

        exercise("matching-builds")
        exercise("altered-baseline", mutate="baseline", expected="reject",
                 reason="baseline and reusable build bytes differ")

    report = {
        "experiment": "E8",
        "roles": list(roles),
        "results": results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not item["pass"] for item in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
