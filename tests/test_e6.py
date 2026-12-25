#!/usr/bin/env python3
"""Exercise isolated mirror ingest and client verification."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
GH = None
ROOT_SHA256 = "b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91"
SOURCE_COMMIT = "3f02a6377a8c011f678c010002f0159cda0ae6d2"
SOURCE_REF = "refs/tags/e3-v1.0.3"


def invoke(gh, evidence, role, report):
    return subprocess.run([
        sys.executable, str(ROOT / "e6.py"),
        "--gh", str(gh),
        "--evidence", str(evidence),
        "--root-sha256", ROOT_SHA256,
        "--source-commit", SOURCE_COMMIT,
        "--source-ref", SOURCE_REF,
        "--report", str(report),
    ], capture_output=True, text=True, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--role", choices=("server", "client", "both"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gh = args.gh.resolve(strict=True)
    source = args.evidence.resolve(strict=True)
    roles = ("server", "client") if args.role == "both" else (args.role,)
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e6-") as directory:
        temp = Path(directory)

        valid_report = temp / "valid.json"
        completed = invoke(gh, source, "both", valid_report)
        if completed.returncode:
            raise RuntimeError(completed.stderr)
        valid = json.loads(valid_report.read_text())
        for item in valid["results"]:
            if item["role"] in roles:
                item = dict(item)
                item["pass"] = (
                    item["outcome"] == "reject"
                    if item["case"] == "promotion-alone"
                    else item["outcome"] == "accept"
                )
                results.append(item)

        missing = temp / "missing-assets"
        shutil.copytree(source, missing)
        (missing / "provenance.sigstore.jsonl").unlink()
        missing_report = temp / "missing.json"
        completed = invoke(gh, missing, "server", missing_report)
        if completed.returncode:
            raise RuntimeError(completed.stderr)
        missing_result = json.loads(missing_report.read_text())["results"][0]
        passed = (
            missing_result["role"] == "server"
            and missing_result["outcome"] == "reject"
            and "asset set mismatch" in missing_result["reason"]
        )
        results.append({
            "role": "server", "case": "missing-evidence-asset",
            "expected": "reject", "actual": missing_result["outcome"],
            "pass": passed, "reason": missing_result["reason"],
        })

        altered = temp / "altered"
        shutil.copytree(source, altered)
        with (altered / "synthetic-collection-1.0.0.zip").open("ab") as stream:
            stream.write(b"altered")
        altered_report = temp / "altered.json"
        completed = invoke(gh, altered, "both", altered_report)
        if completed.returncode:
            raise RuntimeError(completed.stderr)
        altered_results = json.loads(altered_report.read_text())["results"]
        for item in altered_results:
            if item["role"] in roles and item["case"] == "original-producer-verification":
                passed = item["outcome"] == "reject"
                results.append({
                    "role": item["role"], "case": "altered-mirror-asset",
                    "expected": "reject", "actual": item["outcome"],
                    "pass": passed, "reason": item["reason"],
                })

    report = {
        "experiment": "E6",
        "roles": list(roles),
        "results": results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not item.get("pass", False) for item in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
