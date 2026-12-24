#!/usr/bin/env python3
"""Verify GitHub provenance for the synthetic package and safely extract it."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import e0

GH_SHA256 = "fca7ac8a8386e3ad65c9a96a96cbf272d1dcc4f76de174dae91d54e50729e240"
REPOSITORY = "ai-primitives-attestations/attestation-lab"
REPOSITORY_ID = "1510223538"
SIGNER_WORKFLOW = f"{REPOSITORY}/.github/workflows/e3.yml"
ISSUER = "https://token.actions.githubusercontent.com"
PREDICATE = "https://slsa.dev/provenance/v1"
STATEMENT = "https://in-toto.io/Statement/v1"


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_attestation(gh, artifact, bundle, root, repository, repository_id,
                       signer_workflow, source_commit, source_ref):
    result = subprocess.run([
        str(gh), "attestation", "verify", str(artifact),
        "--repo", repository,
        "--signer-workflow", signer_workflow,
        "--signer-digest", source_commit,
        "--source-digest", source_commit,
        "--source-ref", source_ref,
        "--cert-oidc-issuer", ISSUER,
        "--predicate-type", PREDICATE,
        "--deny-self-hosted-runners",
        "--bundle", str(bundle),
        "--custom-trusted-root", str(root),
        "--format", "json",
    ], env={
        "PATH": os.defpath, "HOME": "/nonexistent", "LANG": "C",
        "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1",
    }, capture_output=True, text=True, timeout=120, check=False)
    if result.returncode:
        raise ValueError(f"attestation verification failed for {artifact.name}: {result.stderr.strip()}")
    verified = json.loads(result.stdout)
    if not isinstance(verified, list) or not verified:
        raise ValueError(f"no verified attestations for {artifact.name}")
    for entry in verified:
        verification = entry["verificationResult"]
        certificate = verification["signature"]["certificate"]
        statement = verification["statement"]
        if (str(certificate["sourceRepositoryIdentifier"]) == repository_id
                and statement["_type"] == STATEMENT
                and statement["predicateType"] == PREDICATE):
            return
    raise ValueError(f"verified attestation has an unexpected repository ID or statement type for {artifact.name}")


def verify(gh, root, root_sha256, bundle, archive, inventory, source_commit,
           source_ref, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", root_sha256):
        raise ValueError("expected trust-root fingerprint must be a lowercase SHA-256 digest")
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("expected source commit must be a lowercase Git SHA-1")
    if not re.fullmatch(r"refs/tags/e3-v[0-9]+\.[0-9]+\.[0-9]+(?:-negative)?", source_ref):
        raise ValueError("expected source ref must be an E3 release tag")
    gh = gh.resolve(strict=True)
    if file_sha256(gh) != GH_SHA256:
        raise ValueError("GitHub CLI binary fingerprint mismatch")
    if root.stat().st_size > 1024 * 1024:
        raise ValueError("trust-root size limit exceeded")
    if file_sha256(root) != root_sha256:
        raise ValueError("trust-root fingerprint mismatch")
    for artifact in (archive, inventory):
        verify_attestation(gh, artifact, bundle, root, REPOSITORY, REPOSITORY_ID,
                           SIGNER_WORKFLOW, source_commit, source_ref)
    e0.verify(archive, inventory, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--trust-root", type=Path, required=True)
    parser.add_argument("--trust-root-sha256", required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-ref", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        verify(args.gh, args.trust_root, args.trust_root_sha256, args.bundle,
               args.archive, args.inventory, args.source_commit, args.source_ref,
               args.destination)
        print("PASS: GitHub provenance and inventory verified")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile,
            subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
