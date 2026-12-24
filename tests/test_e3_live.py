#!/usr/bin/env python3
"""Exercise E3 against an actual GitHub provenance bundle."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "synthetic-collection-1.0.0.zip"
INVENTORY = "inventory.json"
BUNDLE = "provenance.sigstore.jsonl"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--trust-root-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-ref", required=True)
    parser.add_argument("--role", choices=("server", "client"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gh = args.gh.resolve(strict=True)
    evidence = args.evidence_dir.resolve(strict=True)
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e3-live-") as directory:
        root = Path(directory)
        for case in ("valid", "changed-archive", "changed-inventory", "missing-bundle",
                     "malformed-bundle", "wrong-root", "wrong-commit", "wrong-ref"):
            payload = root / case
            payload.mkdir()
            for name in (ARCHIVE, INVENTORY, BUNDLE):
                shutil.copyfile(evidence / name, payload / name)
            root_sha = args.trust_root_sha256
            commit = args.source_commit
            ref = args.source_ref
            expected = "accept" if case == "valid" else "reject"
            reason = None
            if case in ("changed-archive", "changed-inventory"):
                name = ARCHIVE if case == "changed-archive" else INVENTORY
                with (payload / name).open("ab") as stream:
                    stream.write(b"altered")
                reason = "attestation verification failed"
            elif case == "missing-bundle":
                (payload / BUNDLE).unlink()
                reason = "attestation verification failed"
            elif case == "malformed-bundle":
                (payload / BUNDLE).write_text("{}\n", encoding="utf-8")
                reason = "attestation verification failed"
            elif case == "wrong-root":
                root_sha = "0" * 64
                reason = "trust-root fingerprint mismatch"
            elif case == "wrong-commit":
                commit = "0" * 40
                reason = "attestation verification failed"
            elif case == "wrong-ref":
                ref = "refs/tags/e3-v0.0.0"
                reason = "attestation verification failed"
            destination = root / f"{case}-installed"
            process = subprocess.run([
                sys.executable, str(ROOT / "e3.py"), "--gh", str(gh),
                "--trust-root", str(evidence / "trusted-root.jsonl"),
                "--trust-root-sha256", root_sha, "--bundle", str(payload / BUNDLE),
                "--archive", str(payload / ARCHIVE), "--inventory", str(payload / INVENTORY),
                "--source-commit", commit, "--source-ref", ref,
                "--destination", str(destination),
            ], capture_output=True, text=True, check=False)
            actual = "accept" if process.returncode == 0 else "reject"
            passed = (actual == expected and (not reason or reason in process.stderr)
                      and (destination.is_dir() if expected == "accept" else not destination.exists()))
            if not passed:
                print(f"{case}: unexpected outcome: {process.stderr}", file=sys.stderr)
            results.append({
                "case": case, "role": args.role, "expected": expected,
                "actual": actual, "pass": passed, "reason": reason,
            })

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "experiment": "E3", "role": args.role, "results": results,
    }, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
