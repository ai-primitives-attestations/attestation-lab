#!/usr/bin/env python3
"""Check E3's verifier against a pre-existing public CLI attestation."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import e3

ARTIFACT_SHA256 = "98cb101ad87dbbd3f6b2f2bfcbd43197ccd07643140121d8a9cfaa91eadbc24e"
ARTIFACT = "gh_2.104.0_linux_amd64.tar.gz"
COMMIT = "3d5a9e355a837f2f5ee78d7484c118cc1342ad1a"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--fixture-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gh = args.gh.resolve(strict=True)
    fixture = args.fixture_dir.resolve(strict=True)
    artifact = fixture / ARTIFACT
    if e3.file_sha256(gh) != e3.GH_SHA256 or e3.file_sha256(artifact) != ARTIFACT_SHA256:
        raise ValueError("pinned CLI or public fixture fingerprint mismatch")
    base = {
        "gh": gh, "artifact": artifact,
        "bundle": fixture / f"sha256:{ARTIFACT_SHA256}.jsonl",
        "root": fixture / "trusted-root.jsonl", "repository": "cli/cli",
        "repository_id": "212613049",
        "signer_workflow": "cli/cli/.github/workflows/deployment.yml",
        "source_commit": COMMIT, "source_ref": "refs/heads/trunk",
    }
    results = []
    with tempfile.TemporaryDirectory(prefix="attestation-e3-interop-") as directory:
        temp = Path(directory)
        changed = temp / ARTIFACT
        shutil.copyfile(artifact, changed)
        with changed.open("ab") as stream:
            stream.write(b"altered")
        bad_bundle = temp / "bad-bundle.jsonl"
        bad_bundle.write_text("{}\n", encoding="utf-8")
        bad_root = temp / "bad-root.jsonl"
        bad_root.write_text("{}\n", encoding="utf-8")
        cases = [
            ("valid", {}, None, True),
            ("changed-artifact", {"artifact": changed}, None, False),
            ("wrong-repository", {"repository": "cli/not-cli"}, None, False),
            ("wrong-repository-id", {"repository_id": "0"}, None, False),
            ("wrong-workflow", {"signer_workflow": "cli/cli/.github/workflows/not-approved.yml"}, None, False),
            ("wrong-source-commit", {"source_commit": "0" * 40}, None, False),
            ("wrong-source-ref", {"source_ref": "refs/heads/not-approved"}, None, False),
            ("missing-bundle", {"bundle": temp / "missing.jsonl"}, None, False),
            ("malformed-bundle", {"bundle": bad_bundle}, None, False),
            ("wrong-root", {"root": bad_root}, None, False),
            ("wrong-issuer", {}, ("ISSUER", "https://invalid.example"), False),
            ("wrong-predicate", {}, ("PREDICATE", "https://invalid.example/predicate"), False),
        ]
        for name, changes, override, accepted in cases:
            try:
                if override:
                    with patch.object(e3, *override):
                        e3.verify_attestation(**(base | changes))
                else:
                    e3.verify_attestation(**(base | changes))
                actual = True
            except (ValueError, KeyError, TypeError):
                actual = False
            passed = actual == accepted
            results.append({
                "case": name, "expected": "accept" if accepted else "reject",
                "actual": "accept" if actual else "reject", "pass": passed,
            })
            if not passed:
                print(f"{name}: unexpected outcome", file=sys.stderr)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "experiment": "E3 verifier interoperability", "fixture": "cli/cli v2.104.0",
        "results": results,
    }, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
