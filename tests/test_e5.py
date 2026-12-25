#!/usr/bin/env python3
"""Exercise the signed in-toto layout and link verification matrix."""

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


def invoke(evidence, role, destination):
    return subprocess.run([
        sys.executable, str(ROOT / "e5.py"), "verify",
        "--evidence", str(evidence),
        "--destination", str(destination),
    ], capture_output=True, text=True, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--role", choices=("server", "client", "both"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    source = args.evidence.resolve(strict=True)
    roles = ("server", "client") if args.role == "both" else (args.role,)
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e5-") as directory:
        temp = Path(directory)

        def exercise(name, mutate=None, expected="reject", reason=None, existing=False):
            evidence = temp / name
            shutil.copytree(source, evidence)
            if mutate:
                mutate(evidence)
            for role in roles:
                destination = temp / f"{name}-{role}"
                if existing:
                    destination.mkdir()
                completed = invoke(evidence, role, destination)
                actual = "accept" if completed.returncode == 0 else "reject"
                passed = actual == expected
                text = completed.stdout + completed.stderr
                if reason:
                    passed = passed and reason in text
                passed = passed and (
                    destination.is_dir() if expected == "accept"
                    else not destination.exists() or (existing and not any(destination.iterdir()))
                )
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

        exercise("valid-chain", expected="accept", reason=None)

        def missing_link(path):
            (path / "package.").unlink(missing_ok=True)
            for link in path.glob("package.*.link"):
                link.unlink()

        exercise("missing-required-link", missing_link, reason="requires '1' link metadata")

        def altered_link(path):
            link = next(path.glob("validate.*.link"))
            data = json.loads(link.read_text(encoding="utf-8"))
            data["signed"]["products"][INVENTORY]["sha256"] = "0" * 64
            link.write_text(json.dumps(data), encoding="utf-8")

        exercise("altered-link-signature", altered_link, reason="validly signed")

        def altered_layout(path):
            layout = json.loads((path / "root.layout").read_text(encoding="utf-8"))
            layout["signed"]["readme"] = "altered"
            (path / "root.layout").write_text(json.dumps(layout), encoding="utf-8")

        exercise("altered-layout-signature", altered_layout, reason="Invalid signature")

        def wrong_layout_owner(path):
            (path / "layout-owner-public.json").write_text(
                json.dumps({("0" * 64): {
                    "keytype": "ed25519",
                    "scheme": "ed25519",
                    "keyid": "0" * 64,
                    "keyval": {"public": "0" * 64},
                }}),
                encoding="utf-8",
            )

        exercise("wrong-layout-owner", wrong_layout_owner, reason="No signature found")

        def altered_final_archive(path):
            with (path / ARCHIVE).open("ab") as stream:
                stream.write(b"altered")

        exercise("altered-final-product", altered_final_archive, reason="archive digest mismatch")

        def missing_inventory(path):
            (path / INVENTORY).unlink()

        exercise("missing-inventory", missing_inventory, reason="No such file")

        exercise(
            "existing-destination",
            expected="reject",
            reason="destination already exists",
            existing=True,
        )

    report = {
        "experiment": "E5",
        "roles": list(roles),
        "results": results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
