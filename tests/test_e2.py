#!/usr/bin/env python3
"""Exercise E2 release evidence against the package verifier."""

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
TRUST_ROOT = "trusted-root.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--trust-root-sha256", required=True)
    parser.add_argument("--role", choices=("server", "client", "both"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    cosign = args.cosign.resolve(strict=True)
    evidence = args.evidence_dir.resolve(strict=True)
    roles = ("server", "client") if args.role == "both" else (args.role,)
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e2-") as directory:
        root = Path(directory)

        def case(name, mutate=None, expected="reject", reason="signature verification failed",
                 fingerprint=args.trust_root_sha256, existing_destination=False):
            payload = root / name
            shutil.copytree(evidence, payload)
            if mutate is not None:
                mutate(payload)
            for role in roles:
                destination = root / f"{name}-{role}"
                if existing_destination:
                    destination.mkdir()
                result = subprocess.run([
                    sys.executable, str(ROOT / "e2.py"), "--cosign", str(cosign),
                    "--trust-root", str(payload / TRUST_ROOT), "--trust-root-sha256", fingerprint,
                    "--archive", str(payload / ARCHIVE),
                    "--archive-bundle", str(payload / (ARCHIVE + ".sigstore.json")),
                    "--inventory", str(payload / INVENTORY),
                    "--inventory-bundle", str(payload / (INVENTORY + ".sigstore.json")),
                    "--destination", str(destination),
                ], capture_output=True, text=True, check=False)
                actual = "accept" if result.returncode == 0 else "reject"
                passed = actual == expected and (not reason or reason in result.stderr)
                if existing_destination:
                    passed = passed and destination.is_dir() and not any(destination.iterdir())
                else:
                    passed = passed and (destination.is_dir() if expected == "accept" else not destination.exists())
                if not passed:
                    print(f"{name}/{role}: unexpected outcome: {result.stderr}", file=sys.stderr)
                results.append({"case": name, "role": role, "expected": expected,
                                "actual": actual, "pass": passed, "reason": reason})

        def append(path, name):
            with (path / name).open("ab") as stream:
                stream.write(b"altered")

        case("valid", expected="accept", reason=None)
        case("untrusted-root", fingerprint="0" * 64, reason="trust-root fingerprint mismatch")
        case("invalid-fingerprint", fingerprint="invalid", reason="expected trust-root fingerprint")
        case("altered-archive", lambda path: append(path, ARCHIVE))
        case("altered-inventory", lambda path: append(path, INVENTORY))
        case("missing-archive-bundle", lambda path: (path / (ARCHIVE + ".sigstore.json")).unlink())
        case("truncated-inventory-bundle", lambda path:
             (path / (INVENTORY + ".sigstore.json")).write_text("{", encoding="utf-8"))
        case("swapped-bundle", lambda path:
             shutil.copyfile(path / (INVENTORY + ".sigstore.json"), path / (ARCHIVE + ".sigstore.json")))

        def missing_timestamp(path):
            bundle_path = path / (ARCHIVE + ".sigstore.json")
            bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            bundle["verificationMaterial"].pop("timestampVerificationData")
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")

        case("missing-timestamp", missing_timestamp)

        def altered_proof(path):
            bundle_path = path / (ARCHIVE + ".sigstore.json")
            bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            bundle["verificationMaterial"]["tlogEntries"][0]["inclusionProof"]["hashes"][0] = "A" * 44
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")

        case("altered-inclusion-proof", altered_proof)
        case("existing-destination", expected="reject", reason="destination already exists",
             existing_destination=True)

    report = {
        "experiment": "E2", "roles": list(roles), "results": results,
        "trust_root_sha256": args.trust_root_sha256,
        "synthetic_identity": True, "github_oidc_verified": False,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
