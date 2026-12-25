#!/usr/bin/env python3
"""Exercise combined E2/E3 evidence against matching package subjects."""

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
E2_ROOT = "41f4839e019451b45e90574f5f76b348d93ecdef2ba0373f5e5ae3299fd13d24"
E3_ROOT = "b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91"
E3_COMMIT = "3f02a6377a8c011f678c010002f0159cda0ae6d2"
E3_REF = "refs/tags/e3-v1.0.3"


def invoke(cosign, gh, e2_evidence, e3_evidence, role, destination):
    return subprocess.run([
        sys.executable, str(ROOT / "e4.py"),
        "--cosign", str(cosign), "--gh", str(gh),
        "--e2-evidence", str(e2_evidence), "--e2-root-sha256", E2_ROOT,
        "--e3-evidence", str(e3_evidence), "--e3-root-sha256", E3_ROOT,
        "--e3-source-commit", E3_COMMIT, "--e3-source-ref", E3_REF,
        "--destination", str(destination),
    ], capture_output=True, text=True, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--e2-evidence", type=Path, required=True)
    parser.add_argument("--e3-evidence", type=Path, required=True)
    parser.add_argument("--role", choices=("server", "client", "both"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    cosign = args.cosign.resolve(strict=True)
    gh = args.gh.resolve(strict=True)
    e2_source = args.e2_evidence.resolve(strict=True)
    e3_source = args.e3_evidence.resolve(strict=True)
    roles = ("server", "client") if args.role == "both" else (args.role,)
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e4-") as directory:
        temp = Path(directory)

        def exercise(name, mutate_e2=None, mutate_e3=None,
                     expected="accept", reason=None, existing=False):
            e2_evidence = temp / f"{name}-e2"
            e3_evidence = temp / f"{name}-e3"
            shutil.copytree(e2_source, e2_evidence)
            shutil.copytree(e3_source, e3_evidence)
            if mutate_e2:
                mutate_e2(e2_evidence)
            if mutate_e3:
                mutate_e3(e3_evidence)
            for role in roles:
                destination = temp / f"{name}-{role}"
                if existing:
                    destination.mkdir()
                completed = invoke(
                    cosign, gh, e2_evidence, e3_evidence, role, destination
                )
                actual = "accept" if completed.returncode == 0 else "reject"
                passed = actual == expected
                if reason:
                    text = completed.stdout + completed.stderr
                    passed = passed and reason in text
                passed = passed and (
                    destination.is_dir() if expected == "accept"
                    else not destination.exists() or (existing and not any(destination.iterdir()))
                )
                results.append({
                    "case": name, "role": role, "expected": expected,
                    "actual": actual, "pass": passed, "reason": reason,
                })
                if not passed:
                    print(
                        f"{name}/{role}: unexpected outcome: {completed.stderr}",
                        file=sys.stderr,
                    )

        exercise("matching-evidence", reason=None)

        def altered_e2(path):
            with (path / ARCHIVE).open("ab") as stream:
                stream.write(b"altered")

        exercise(
            "altered-e2-subject", mutate_e2=altered_e2, expected="reject",
            reason="E2 and E3 package subjects differ",
        )
        exercise(
            "missing-e2-evidence", mutate_e2=lambda path:
            (path / (ARCHIVE + ".sigstore.json")).unlink(),
            expected="reject", reason="signature verification failed",
        )
        exercise(
            "missing-e3-evidence", mutate_e3=lambda path:
            (path / "provenance.sigstore.jsonl").unlink(),
            expected="reject", reason="attestation verification failed",
        )

        def mismatched_subject(path):
            with (path / ARCHIVE).open("ab") as stream:
                stream.write(b"e4-mismatch")

        exercise(
            "mismatched-package-subject", mutate_e3=mismatched_subject,
            expected="reject", reason="E2 and E3 package subjects differ",
        )

        exercise(
            "existing-destination", expected="reject",
            reason="destination already exists", existing=True,
        )

    report = {
        "experiment": "E4",
        "roles": list(roles),
        "e2_root_sha256": E2_ROOT,
        "e3_root_sha256": E3_ROOT,
        "e3_source_commit": E3_COMMIT,
        "e3_source_ref": E3_REF,
        "results": results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
