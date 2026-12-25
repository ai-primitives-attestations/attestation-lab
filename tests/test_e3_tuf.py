#!/usr/bin/env python3
"""Simulate TUF policy updates against existing E3 release evidence."""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
from importlib.metadata import version as package_version
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.parse import unquote, urlparse

from securesystemslib.signer import CryptoSigner
from tuf.api.exceptions import (
    BadVersionNumberError,
    DownloadHTTPError,
    ExpiredMetadataError,
    LengthOrHashMismatchError,
    UnsignedMetadataError,
)
from tuf.api.metadata import MetaFile, Metadata, Root, Snapshot, TargetFile, Targets, Timestamp
from tuf.ngclient import Updater
from tuf.ngclient.fetcher import FetcherInterface

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import e3

COMMIT = "3f02a6377a8c011f678c010002f0159cda0ae6d2"
ROOT_SHA256 = "b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91"
POLICY_TARGET = "e3-policy.json"
BASE_URL = "https://tuf-lab.invalid/"


class FixtureFetcher(FetcherInterface):
    def __init__(self, files):
        self.files = files

    def _fetch(self, url):
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc != "tuf-lab.invalid":
            raise ValueError("unexpected fixture URL")
        name = unquote(parsed.path.lstrip("/"))
        if name not in self.files:
            raise DownloadHTTPError("fixture not found", 404)
        yield self.files[name]


def version(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", value
    ):
        raise ValueError("invalid release version")
    return tuple(int(part) for part in value.split("."))


def sign(value, signer):
    metadata = Metadata(value)
    metadata.sign(signer)
    return metadata.to_bytes()


def repository_files(
    signers, revision, minimum, expires, *,
    source_commit=COMMIT, trust_root_sha256=ROOT_SHA256,
):
    policy = json.dumps({
        "minimum_version": minimum,
        "source_commit": source_commit,
        "trust_root_sha256": trust_root_sha256,
    }, sort_keys=True).encode()
    targets = Targets(version=revision, expires=expires)
    targets.targets[POLICY_TARGET] = TargetFile.from_data(
        POLICY_TARGET, policy, ["sha256"]
    )
    targets_bytes = sign(targets, signers["targets"])
    snapshot = Snapshot(
        version=revision, expires=expires,
        meta={"targets.json": MetaFile.from_data(revision, targets_bytes, ["sha256"])},
    )
    snapshot_bytes = sign(snapshot, signers["snapshot"])
    timestamp = Timestamp(
        version=revision, expires=expires,
        snapshot_meta=MetaFile.from_data(revision, snapshot_bytes, ["sha256"]),
    )
    return {
        "metadata/targets.json": targets_bytes,
        "metadata/snapshot.json": snapshot_bytes,
        "metadata/timestamp.json": sign(timestamp, signers["timestamp"]),
        f"targets/{POLICY_TARGET}": policy,
    }


def fetch_policy(state, root, files):
    state.mkdir(parents=True, exist_ok=True)
    metadata_dir = state / "metadata"
    target_dir = state / "targets"
    metadata_dir.mkdir(exist_ok=True)
    target_dir.mkdir(exist_ok=True)
    bootstrap = None if (metadata_dir / "root.json").exists() else root
    updater = Updater(
        str(metadata_dir), BASE_URL + "metadata/", str(target_dir),
        BASE_URL + "targets/", fetcher=FixtureFetcher(files), bootstrap=bootstrap,
    )
    updater.refresh()
    info = updater.get_targetinfo(POLICY_TARGET)
    if info is None:
        raise ValueError("required policy target is missing")
    policy_path = Path(updater.download_target(info))
    policy = json.loads(policy_path.read_bytes())
    if not isinstance(policy, dict) or set(policy) != {
        "minimum_version", "source_commit", "trust_root_sha256"
    }:
        raise ValueError("invalid policy fields")
    version(policy["minimum_version"])
    if not isinstance(policy["source_commit"], str) or not re.fullmatch(
        r"[0-9a-f]{40}", policy["source_commit"]
    ):
        raise ValueError("invalid policy source commit")
    if not isinstance(policy["trust_root_sha256"], str) or not re.fullmatch(
        r"[0-9a-f]{64}", policy["trust_root_sha256"]
    ):
        raise ValueError("invalid policy trust-root fingerprint")
    return policy


def verify_release(gh, evidence, policy, release_version, destination):
    if version(release_version) < version(policy["minimum_version"]):
        raise ValueError("release is below the trusted minimum")
    e3.verify(
        gh, evidence / "trusted-root.jsonl", policy["trust_root_sha256"],
        evidence / "provenance.sigstore.jsonl",
        evidence / "synthetic-collection-1.0.0.zip", evidence / "inventory.json",
        policy["source_commit"], f"refs/tags/e3-v{release_version}", destination,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--old-evidence-dir", type=Path, required=True)
    parser.add_argument("--new-evidence-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gh = args.gh.resolve(strict=True)
    old_evidence = args.old_evidence_dir.resolve(strict=True)
    new_evidence = args.new_evidence_dir.resolve(strict=True)
    results = []
    started = time.monotonic()

    def record(role, case, outcome):
        results.append({"role": role, "case": case, "outcome": outcome})
        print(f"{role}: {case}: {outcome}")

    signers = {
        name: CryptoSigner.generate_ed25519()
        for name in ("root", "targets", "snapshot", "timestamp")
    }
    now = datetime.now(timezone.utc).replace(microsecond=0)
    trusted_root = Root(expires=now + timedelta(days=30), consistent_snapshot=False)
    for role, signer in signers.items():
        trusted_root.add_key(signer.public_key, role)
    root = sign(trusted_root, signers["root"])
    old_files = repository_files(signers, 1, "1.0.1", now + timedelta(days=1))
    new_files = repository_files(signers, 2, "1.0.3", now + timedelta(days=1))
    rotated_signers = dict(signers)
    rotated_signers["targets"] = CryptoSigner.generate_ed25519()
    rotated_root = Metadata.from_bytes(root)
    if not isinstance(rotated_root.signed, Root):
        raise ValueError("initial metadata is not a TUF root")
    rotated_root.signed.version = 2
    rotated_root.signed.revoke_key(signers["targets"].public_key.keyid, "targets")
    rotated_root.signed.add_key(rotated_signers["targets"].public_key, "targets")
    rotated_root.sign(signers["root"])
    rotated_files = repository_files(rotated_signers, 3, "1.0.3", now + timedelta(days=1))
    rotated_files["metadata/2.root.json"] = rotated_root.to_bytes()
    retired_files = repository_files(signers, 4, "1.0.3", now + timedelta(days=1))
    retired_files["metadata/2.root.json"] = rotated_root.to_bytes()

    with tempfile.TemporaryDirectory(prefix="attestation-e3-tuf-") as directory:
        temp = Path(directory)
        for role in ("server", "client"):
            state = temp / role
            old_policy = fetch_policy(state, root, old_files)
            verify_release(gh, old_evidence, old_policy, "1.0.1", temp / f"{role}-old")
            record(role, "initial-policy-old-release", "accept")

            new_policy = fetch_policy(state, root, new_files)
            verify_release(gh, new_evidence, new_policy, "1.0.3", temp / f"{role}-new")
            record(role, "updated-policy-new-release", "accept")

            rejected = temp / f"{role}-below-minimum"
            try:
                verify_release(gh, old_evidence, new_policy, "1.0.1", rejected)
            except ValueError as error:
                if str(error) != "release is below the trusted minimum" or rejected.exists():
                    raise
                record(role, "old-release-after-policy-update", "reject")
            else:
                raise RuntimeError("old release unexpectedly accepted")

            try:
                fetch_policy(state, root, old_files)
            except BadVersionNumberError:
                record(role, "metadata-rollback-with-state", "reject")
            else:
                raise RuntimeError("old metadata unexpectedly accepted")

            altered = dict(new_files)
            target = altered[f"targets/{POLICY_TARGET}"]
            altered[f"targets/{POLICY_TARGET}"] = bytes([target[0] ^ 1]) + target[1:]
            try:
                fetch_policy(state, root, altered)
            except LengthOrHashMismatchError:
                record(role, "altered-policy-target", "reject")
            else:
                raise RuntimeError("altered policy unexpectedly accepted")

            expired = dict(new_files)
            expired_timestamp = Timestamp(
                version=3, expires=now - timedelta(seconds=1),
                snapshot_meta=MetaFile.from_data(2, new_files["metadata/snapshot.json"], ["sha256"]),
            )
            expired["metadata/timestamp.json"] = sign(expired_timestamp, signers["timestamp"])
            try:
                fetch_policy(state, root, expired)
            except ExpiredMetadataError:
                record(role, "expired-timestamp", "reject")
            else:
                raise RuntimeError("expired timestamp unexpectedly accepted")

            rotated_policy = fetch_policy(state, root, rotated_files)
            current_root = Metadata.from_file(str(state / "metadata" / "root.json"))
            if not isinstance(current_root.signed, Root):
                raise ValueError("cached metadata is not a TUF root")
            target_keys = current_root.signed.roles["targets"].keyids
            if (current_root.signed.version != 2
                    or rotated_signers["targets"].public_key.keyid not in target_keys
                    or signers["targets"].public_key.keyid in target_keys):
                raise RuntimeError("target-key rotation was not persisted")
            verify_release(gh, new_evidence, rotated_policy, "1.0.3", temp / f"{role}-rotated")
            record(role, "rotated-target-key", "accept")

            try:
                fetch_policy(state, root, retired_files)
            except UnsignedMetadataError:
                record(role, "retired-target-key", "reject")
            else:
                raise RuntimeError("metadata signed by retired key unexpectedly accepted")

            fresh_state = temp / f"{role}-lost-state"
            stale_policy = fetch_policy(fresh_state, root, old_files)
            verify_release(gh, old_evidence, stale_policy, "1.0.1", temp / f"{role}-stale")
            record(role, "lost-state-unexpired-old-policy", "accept-gap")

        other_signers = {
            name: CryptoSigner.generate_ed25519()
            for name in ("root", "targets", "snapshot", "timestamp")
        }
        other_root = Root(expires=now + timedelta(days=30), consistent_snapshot=False)
        for role, signer in other_signers.items():
            other_root.add_key(signer.public_key, role)
        try:
            fetch_policy(temp / "wrong-root", sign(other_root, other_signers["root"]), new_files)
        except UnsignedMetadataError:
            record("client", "wrong-tuf-root", "reject")
        else:
            raise RuntimeError("metadata under an untrusted root unexpectedly accepted")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "experiment": "E3 TUF local feasibility",
        "started_at": now.isoformat(),
        "duration_seconds": round(time.monotonic() - started, 3),
        "tuf_version": package_version("tuf"),
        "synthetic_tuf_root_sha256": hashlib.sha256(root).hexdigest(),
        "results": results,
        "limitations": [
            "Synthetic publisher and client share a process and host.",
            "The TUF root and E3 trust root are lab assumptions, not independently authenticated.",
            "Lost state permits acceptance of still-unexpired old metadata.",
            "Root-key rotation, online outage, CI publication and independent administration are untested.",
        ],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} expected outcomes; report: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
