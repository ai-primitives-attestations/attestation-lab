#!/usr/bin/env python3
"""Verify synthetic E2 keyless bundles and safely extract their package."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import e0
from e2_policy import COSIGN_SHA256, IDENTITY, ISSUER


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_signature(cosign, trust_root, artifact, bundle):
    result = subprocess.run([
        str(cosign), "verify-blob", "--use-signed-timestamps",
        "--trusted-root", str(trust_root), "--bundle", str(bundle),
        "--certificate-identity", IDENTITY, "--certificate-oidc-issuer", ISSUER,
        str(artifact),
    ], env={"PATH": os.defpath, "HOME": os.environ.get("HOME", "/"), "LANG": "C"},
        capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f"signature verification failed for {artifact.name}: {result.stderr.strip()}")


def verify(cosign, trust_root, expected_root_sha256, archive, archive_bundle,
           inventory, inventory_bundle, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", expected_root_sha256):
        raise ValueError("expected trust-root fingerprint must be a lowercase SHA-256 digest")
    if file_sha256(cosign) != COSIGN_SHA256:
        raise ValueError("Cosign binary fingerprint mismatch")
    if trust_root.stat().st_size > 256 * 1024:
        raise ValueError("trust-root size limit exceeded")
    if file_sha256(trust_root) != expected_root_sha256:
        raise ValueError("trust-root fingerprint mismatch")
    verify_signature(cosign, trust_root, archive, archive_bundle)
    verify_signature(cosign, trust_root, inventory, inventory_bundle)
    e0.verify(archive, inventory, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--trust-root", type=Path, required=True)
    parser.add_argument("--trust-root-sha256", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-bundle", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-bundle", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        verify(args.cosign, args.trust_root, args.trust_root_sha256, args.archive,
               args.archive_bundle, args.inventory, args.inventory_bundle, args.destination)
        print("PASS: synthetic keyless signatures, transparency, timestamps and inventory verified")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
