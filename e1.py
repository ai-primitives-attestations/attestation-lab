#!/usr/bin/env python3
"""Verify an E1 key-based signature and the signed inventory before extraction."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import e0

TRUSTED_ROOT = Path(__file__).resolve().parent / "policies" / "e1-trusted-root.json"


def verify_signature(cosign, key, bundle, artifact):
    command = [
        str(cosign), "verify-blob", "--key", str(key),
        "--bundle", str(bundle), "--trusted-root", str(TRUSTED_ROOT),
        "--insecure-ignore-tlog", str(artifact),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f"signature verification failed for {artifact.name}: {result.stderr.strip()}")


def verify(cosign, key, expected_key_sha256, archive, archive_bundle,
           inventory, inventory_bundle, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", expected_key_sha256):
        raise ValueError("expected key fingerprint must be a lowercase SHA-256 digest")
    if hashlib.sha256(key.read_bytes()).hexdigest() != expected_key_sha256:
        raise ValueError("public key fingerprint mismatch")
    verify_signature(cosign, key, archive_bundle, archive)
    verify_signature(cosign, key, inventory_bundle, inventory)
    e0.verify(archive, inventory, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--key-sha256", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-bundle", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-bundle", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        verify(args.cosign, args.key, args.key_sha256, args.archive,
               args.archive_bundle, args.inventory, args.inventory_bundle,
               args.destination)
        print("PASS: both signatures and the inventory match; provenance and transparency are not established")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
