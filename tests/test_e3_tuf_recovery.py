#!/usr/bin/env python3
"""Simulate operator-provisioned TUF bootstrap and freshness recovery."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
from importlib.metadata import version as package_version
import json
from pathlib import Path
import sys
import tempfile
import time

from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, Root, Timestamp

import test_e3_tuf as lab


@dataclass(frozen=True)
class OperatorRecord:
    bootstrap_root_sha256: str
    current_root_sha256: str
    minimum_timestamp_version: int
    minimum_release: str
    source_commit: str
    e3_root_sha256: str


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_with_operator(state, bootstrap, files, record, gh, evidence, release, destination):
    if record is None:
        raise ValueError("operator record unavailable")
    if type(record.minimum_timestamp_version) is not int or record.minimum_timestamp_version < 1:
        raise ValueError("invalid operator timestamp floor")
    lab.version(record.minimum_release)
    if digest(bootstrap) != record.bootstrap_root_sha256:
        raise ValueError("bootstrap root differs from operator record")

    policy = lab.fetch_policy(state, bootstrap, files)
    metadata_dir = state / "metadata"
    root_path = metadata_dir / "root.json"
    root = Metadata.from_file(str(root_path))
    timestamp = Metadata.from_file(str(metadata_dir / "timestamp.json"))
    if not isinstance(root.signed, Root) or not isinstance(timestamp.signed, Timestamp):
        raise ValueError("unexpected cached TUF metadata types")
    if digest(root_path.read_bytes()) != record.current_root_sha256:
        raise ValueError("current TUF root differs from operator record")
    if timestamp.signed.version < record.minimum_timestamp_version:
        raise ValueError("timestamp is below the operator floor")
    if lab.version(policy["minimum_version"]) < lab.version(record.minimum_release):
        raise ValueError("policy release floor is below the operator floor")
    if policy["source_commit"] != record.source_commit:
        raise ValueError("E3 source commit differs from operator record")
    if policy["trust_root_sha256"] != record.e3_root_sha256:
        raise ValueError("E3 trust root differs from operator record")
    lab.verify_release(gh, evidence, policy, release, destination)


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
    started = time.monotonic()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    results = []

    def record(role, case, outcome, reason):
        results.append({"role": role, "case": case, "outcome": outcome, "reason": reason})
        print(f"{role}: {case}: {outcome}")

    signers = {
        role: CryptoSigner.generate_ed25519()
        for role in ("root", "targets", "snapshot", "timestamp")
    }
    initial_root = Root(expires=now + timedelta(days=30), consistent_snapshot=False)
    for role, signer in signers.items():
        initial_root.add_key(signer.public_key, role)
    bootstrap = lab.sign(initial_root, signers["root"])
    old_files = lab.repository_files(signers, 1, "1.0.1", now + timedelta(days=1))

    rotated_signers = dict(signers)
    rotated_signers["targets"] = CryptoSigner.generate_ed25519()
    rotated_root = Metadata.from_bytes(bootstrap)
    if not isinstance(rotated_root.signed, Root):
        raise ValueError("initial metadata is not a TUF root")
    rotated_root.signed.version = 2
    rotated_root.signed.revoke_key(signers["targets"].public_key.keyid, "targets")
    rotated_root.signed.add_key(rotated_signers["targets"].public_key, "targets")
    rotated_root.sign(signers["root"])
    current_root = rotated_root.to_bytes()

    def rotated_repository(revision, minimum, **overrides):
        files = lab.repository_files(
            rotated_signers, revision, minimum, now + timedelta(days=1), **overrides
        )
        files["metadata/2.root.json"] = current_root
        return files

    current_files = rotated_repository(3, "1.0.3")
    stale_files = rotated_repository(2, "1.0.3")
    low_floor_files = rotated_repository(3, "1.0.1")
    wrong_commit_files = rotated_repository(3, "1.0.3", source_commit="0" * 40)
    wrong_e3_root_files = rotated_repository(3, "1.0.3", trust_root_sha256="0" * 64)
    old_root_files = lab.repository_files(signers, 3, "1.0.3", now + timedelta(days=1))
    initial_record = OperatorRecord(
        digest(bootstrap), digest(bootstrap), 1, "1.0.1", lab.COMMIT, lab.ROOT_SHA256
    )
    recovery_record = OperatorRecord(
        digest(bootstrap), digest(current_root), 3, "1.0.3", lab.COMMIT, lab.ROOT_SHA256
    )
    other_signers = {
        role: CryptoSigner.generate_ed25519()
        for role in ("root", "targets", "snapshot", "timestamp")
    }
    other_root = Root(expires=now + timedelta(days=30), consistent_snapshot=False)
    for role, signer in other_signers.items():
        other_root.add_key(signer.public_key, role)
    substituted_bootstrap = lab.sign(other_root, other_signers["root"])

    with tempfile.TemporaryDirectory(prefix="attestation-e3-tuf-recovery-") as directory:
        temp = Path(directory)
        for role in ("server", "client"):
            state = temp / f"{role}-normal"
            verify_with_operator(
                state, bootstrap, old_files, initial_record, gh, old_evidence,
                "1.0.1", temp / f"{role}-initial",
            )
            record(role, "authenticated-bootstrap-simulation", "accept", "initial record matches")
            verify_with_operator(
                state, bootstrap, current_files, recovery_record, gh, new_evidence,
                "1.0.3", temp / f"{role}-updated",
            )
            record(role, "updated-operator-record", "accept", "updated record matches")

            def reject(case, expected, candidate_root, files, operator, evidence, release, case_state=None):
                if case_state is None:
                    case_state = temp / f"{role}-{case}-state"
                destination = temp / f"{role}-{case}-installed"
                try:
                    verify_with_operator(
                        case_state, candidate_root, files, operator, gh,
                        evidence, release, destination,
                    )
                except ValueError as error:
                    if str(error) != expected or destination.exists():
                        raise
                    if case in ("missing-operator-record", "substituted-bootstrap") and case_state.exists():
                        raise RuntimeError("untrusted data was accessed before bootstrap approval")
                    record(role, case, "reject", expected)
                else:
                    raise RuntimeError(f"{case} unexpectedly accepted")

            reject(
                "missing-operator-record", "operator record unavailable",
                bootstrap, current_files, None, new_evidence, "1.0.3",
            )
            reject(
                "substituted-bootstrap", "bootstrap root differs from operator record",
                substituted_bootstrap, current_files, recovery_record, new_evidence, "1.0.3",
            )
            reject(
                "old-current-root", "current TUF root differs from operator record",
                bootstrap, old_root_files, recovery_record, new_evidence, "1.0.3",
            )
            recovery_state = temp / f"{role}-recovered"
            reject(
                "stale-timestamp", "timestamp is below the operator floor",
                bootstrap, stale_files, recovery_record, new_evidence, "1.0.3", recovery_state,
            )
            reject(
                "lower-policy-floor", "policy release floor is below the operator floor",
                bootstrap, low_floor_files, recovery_record, new_evidence, "1.0.3",
            )
            reject(
                "unapproved-source-commit", "E3 source commit differs from operator record",
                bootstrap, wrong_commit_files, recovery_record, new_evidence, "1.0.3",
            )
            reject(
                "unapproved-e3-root", "E3 trust root differs from operator record",
                bootstrap, wrong_e3_root_files, recovery_record, new_evidence, "1.0.3",
            )
            reject(
                "old-release-after-recovery", "release is below the trusted minimum",
                bootstrap, current_files, recovery_record, old_evidence, "1.0.1",
            )

            verify_with_operator(
                recovery_state, bootstrap, current_files, recovery_record,
                gh, new_evidence, "1.0.3", temp / f"{role}-recovered-installed",
            )
            record(role, "recovery-with-current-operator-record", "accept", "current metadata meets record")

            verify_with_operator(
                temp / f"{role}-stale-record", bootstrap, old_files, initial_record,
                gh, old_evidence, "1.0.1", temp / f"{role}-stale-record-installed",
            )
            record(
                role, "stale-operator-record-after-state-loss", "accept-gap",
                "a stale record accepted as authoritative permits old metadata and release",
            )

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "experiment": "E3 operator-provisioned TUF recovery",
        "started_at": now.isoformat(),
        "duration_seconds": round(time.monotonic() - started, 3),
        "dependencies": {
            name: package_version(name)
            for name in ("tuf", "securesystemslib", "cryptography", "urllib3")
        },
        "synthetic_bootstrap_root_sha256": digest(bootstrap),
        "results": results,
        "limitations": [
            "Operator record authenticity, freshness and protection are simulated assumptions.",
            "All synthetic roles and verifier caches share one process and host.",
            "A stale record accepted as authoritative permits rollback after state loss.",
            "No real independent administration, secure storage or deployment is demonstrated.",
        ],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} expected outcomes; report: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
