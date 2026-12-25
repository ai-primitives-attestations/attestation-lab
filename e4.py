#!/usr/bin/env python3
"""Require matching E2 Cosign and E3 GitHub provenance evidence."""

import argparse
import hashlib
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import e2
import e3


ARCHIVE = "synthetic-collection-1.0.0.zip"
INVENTORY = "inventory.json"


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(cosign, gh, e2_evidence, e2_root_sha256,
           e3_evidence, e3_root_sha256, e3_source_commit,
           e3_source_ref, destination):
    e2_evidence = e2_evidence.resolve(strict=True)
    e3_evidence = e3_evidence.resolve(strict=True)
    cosign = cosign.resolve(strict=True)
    gh = gh.resolve(strict=True)
    archive_e2 = e2_evidence / ARCHIVE
    inventory_e2 = e2_evidence / INVENTORY
    archive_e3 = e3_evidence / ARCHIVE
    inventory_e3 = e3_evidence / INVENTORY
    if (file_sha256(archive_e2) != file_sha256(archive_e3)
            or file_sha256(inventory_e2) != file_sha256(inventory_e3)):
        raise ValueError("E2 and E3 package subjects differ")
    if destination.exists():
        raise ValueError("destination already exists")

    with tempfile.TemporaryDirectory(prefix="attestation-e4-e2-") as first_root:
        first = Path(first_root) / "e2-staged"
        e2.verify(
            cosign,
            e2_evidence / "trusted-root.json",
            e2_root_sha256,
            archive_e2,
            e2_evidence / (ARCHIVE + ".sigstore.json"),
            inventory_e2,
            e2_evidence / (INVENTORY + ".sigstore.json"),
            Path(first),
        )
    with tempfile.TemporaryDirectory(prefix="attestation-e4-e3-") as second_root:
        second = Path(second_root) / "e3-staged"
        e3.verify(
            gh,
            e3_evidence / "trusted-root.jsonl",
            e3_root_sha256,
            e3_evidence / "provenance.sigstore.jsonl",
            archive_e3,
            inventory_e3,
            e3_source_commit,
            e3_source_ref,
            Path(second),
        )
    import e0
    e0.verify(archive_e3, inventory_e3, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--e2-evidence", type=Path, required=True)
    parser.add_argument("--e2-root-sha256", required=True)
    parser.add_argument("--e3-evidence", type=Path, required=True)
    parser.add_argument("--e3-root-sha256", required=True)
    parser.add_argument("--e3-source-commit", required=True)
    parser.add_argument("--e3-source-ref", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        verify(
            args.cosign, args.gh,
            args.e2_evidence, args.e2_root_sha256,
            args.e3_evidence, args.e3_root_sha256,
            args.e3_source_commit, args.e3_source_ref,
            args.destination,
        )
        print("PASS: matching E2 Cosign and E3 GitHub evidence verified")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
