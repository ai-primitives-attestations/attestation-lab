#!/usr/bin/env python3
"""Simulate a live signed checkpoint for E3 operator-record recovery."""

import argparse
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from importlib.metadata import version as package_version
import json
import multiprocessing
from pathlib import Path
import secrets
import sys
import tempfile
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from securesystemslib.signer import CryptoSigner
from tuf.api.metadata import Metadata, Root

import test_e3_tuf as lab
from test_e3_tuf_recovery import OperatorRecord, digest, verify_with_operator


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def checkpoint_authority(connection, private_key_bytes, initial_sequence, initial_record):
    private_key = Ed25519PrivateKey.from_private_bytes(private_key_bytes)
    sequence = initial_sequence
    record = initial_record
    while True:
        message = connection.recv()
        if message["action"] == "stop":
            connection.close()
            return
        if message["action"] == "advance":
            candidate = OperatorRecord(**message["record"])
            if message["sequence"] <= sequence:
                connection.send({"error": "checkpoint sequence must increase"})
            elif (candidate.minimum_timestamp_version < record.minimum_timestamp_version
                  or lab.version(candidate.minimum_release) < lab.version(record.minimum_release)):
                connection.send({"error": "checkpoint floor rollback"})
            else:
                sequence = message["sequence"]
                record = candidate
                connection.send({"ok": True})
        elif message["action"] == "read":
            payload = {
                "sequence": sequence,
                "record": asdict(record),
                "challenge": message["challenge"],
            }
            connection.send({"payload": payload, "signature": private_key.sign(canonical(payload))})
        else:
            connection.send({"error": "unknown checkpoint action"})


class FixtureAuthority:
    def __init__(self, private_key_bytes, sequence, record):
        context = multiprocessing.get_context("spawn")
        self.connection, child = context.Pipe()
        self.process = context.Process(
            target=checkpoint_authority, args=(child, private_key_bytes, sequence, record)
        )
        self.process.start()
        child.close()

    def request(self, message):
        if not self.process.is_alive():
            raise ValueError("checkpoint authority unavailable")
        try:
            self.connection.send(message)
            if not self.connection.poll(10):
                raise ValueError("checkpoint authority unavailable")
            return self.connection.recv()
        except (BrokenPipeError, EOFError, OSError) as error:
            raise ValueError("checkpoint authority unavailable") from error

    def close(self):
        if self.process.is_alive():
            self.connection.send({"action": "stop"})
            self.process.join(10)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join()
            raise RuntimeError("checkpoint authority failed to stop")
        self.connection.close()
        if self.process.exitcode != 0:
            raise RuntimeError("checkpoint authority exited unsuccessfully")


def verify_checkpoint(response, challenge, pinned_key, expected_record):
    try:
        pinned_key.verify(response["signature"], canonical(response["payload"]))
    except InvalidSignature as error:
        raise ValueError("untrusted checkpoint signature") from error
    payload = response["payload"]
    if payload["challenge"] != challenge:
        raise ValueError("checkpoint challenge mismatch")
    if type(payload["sequence"]) is not int or payload["sequence"] < 1:
        raise ValueError("invalid checkpoint sequence")
    if payload["record"] != asdict(expected_record):
        raise ValueError("operator record differs from live checkpoint")
    return OperatorRecord(**payload["record"])


def install(response, challenge, pinned_key, record, state, bootstrap, files,
            gh, evidence, release, destination):
    approved_record = verify_checkpoint(response, challenge, pinned_key, record)
    verify_with_operator(
        state, bootstrap, files, approved_record, gh, evidence, release, destination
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
    now = datetime.now(timezone.utc).replace(microsecond=0)
    started = time.monotonic()
    results = []

    def result(role, case, outcome, reason):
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
    current_files = lab.repository_files(
        rotated_signers, 3, "1.0.3", now + timedelta(days=1)
    )
    current_files["metadata/2.root.json"] = current_root
    old_record = OperatorRecord(
        digest(bootstrap), digest(bootstrap), 1, "1.0.1", lab.COMMIT, lab.ROOT_SHA256
    )
    current_record = OperatorRecord(
        digest(bootstrap), digest(current_root), 3, "1.0.3", lab.COMMIT, lab.ROOT_SHA256
    )
    witness_key = Ed25519PrivateKey.generate()
    private_key_bytes = witness_key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
        serialization.NoEncryption(),
    )
    public_key = witness_key.public_key()
    wrong_key = Ed25519PrivateKey.generate().public_key()
    authority = FixtureAuthority(private_key_bytes, 1, old_record)
    try:
        with tempfile.TemporaryDirectory(prefix="attestation-e3-checkpoint-") as directory:
            temp = Path(directory)

            def read():
                challenge = secrets.token_hex(32)
                response = authority.request({"action": "read", "challenge": challenge})
                return challenge, response

            old_challenge, old_response = read()
            for role in ("server", "client"):
                install(
                    old_response, old_challenge, public_key, old_record,
                    temp / f"{role}-initial-state", bootstrap, old_files, gh,
                    old_evidence, "1.0.1", temp / f"{role}-initial-installed",
                )
                result(role, "initial-live-checkpoint", "accept", "record matches live checkpoint")

            advanced = authority.request({
                "action": "advance", "sequence": 2, "record": asdict(current_record)
            })
            if advanced != {"ok": True}:
                raise RuntimeError(f"checkpoint advance failed: {advanced}")
            for case, candidate in (
                ("timestamp-floor-rollback", replace(
                    current_record, minimum_timestamp_version=old_record.minimum_timestamp_version
                )),
                ("release-floor-rollback", replace(
                    current_record, minimum_release=old_record.minimum_release
                )),
            ):
                rollback = authority.request({
                    "action": "advance", "sequence": 3, "record": asdict(candidate)
                })
                if rollback != {"error": "checkpoint floor rollback"}:
                    raise RuntimeError(f"authority failed to reject {case}")
                result("authority", case, "reject", rollback["error"])
            rollback = authority.request({
                "action": "advance", "sequence": 2, "record": asdict(current_record)
            })
            if rollback != {"error": "checkpoint sequence must increase"}:
                raise RuntimeError("authority failed to reject non-increasing sequence")
            result("authority", "non-increasing-sequence", "reject", rollback["error"])

            for role in ("server", "client"):
                challenge, response = read()
                install(
                    response, challenge, public_key, current_record,
                    temp / f"{role}-recovered-state", bootstrap, current_files, gh,
                    new_evidence, "1.0.3", temp / f"{role}-recovered-installed",
                )
                result(role, "fresh-client-current-checkpoint", "accept", "current record matches")

                def reject(case, expected, reply, nonce, key, candidate):
                    state = temp / f"{role}-{case}-state"
                    destination = temp / f"{role}-{case}-installed"
                    try:
                        install(
                            reply, nonce, key, candidate, state, bootstrap, old_files,
                            gh, old_evidence, "1.0.1", destination,
                        )
                    except ValueError as error:
                        if str(error) != expected or state.exists() or destination.exists():
                            raise
                        result(role, case, "reject", expected)
                    else:
                        raise RuntimeError(f"{case} unexpectedly accepted")

                reject(
                    "stale-operator-record", "operator record differs from live checkpoint",
                    response, challenge, public_key, old_record,
                )
                reject(
                    "replayed-response", "checkpoint challenge mismatch",
                    old_response, challenge, public_key, old_record,
                )
                reject(
                    "wrong-authority-key", "untrusted checkpoint signature",
                    response, challenge, wrong_key, current_record,
                )
                altered = {"payload": dict(response["payload"]), "signature": response["signature"]}
                altered["payload"]["sequence"] += 1
                reject(
                    "altered-checkpoint", "untrusted checkpoint signature",
                    altered, challenge, public_key, current_record,
                )
                destination = temp / f"{role}-old-release-installed"
                try:
                    install(
                        response, challenge, public_key, current_record,
                        temp / f"{role}-old-release-state", bootstrap, current_files, gh,
                        old_evidence, "1.0.1", destination,
                    )
                except ValueError as error:
                    if str(error) != "release is below the trusted minimum" or destination.exists():
                        raise
                    result(role, "old-release", "reject", str(error))
                else:
                    raise RuntimeError("old release unexpectedly accepted")

            authority.close()
            for role in ("server", "client"):
                destination = temp / f"{role}-offline-installed"
                state = temp / f"{role}-offline-state"
                try:
                    challenge = secrets.token_hex(32)
                    response = authority.request({"action": "read", "challenge": challenge})
                    install(
                        response, challenge, public_key, current_record,
                        state, bootstrap, current_files, gh,
                        new_evidence, "1.0.3", destination,
                    )
                except ValueError as error:
                    if (str(error) != "checkpoint authority unavailable"
                            or state.exists() or destination.exists()):
                        raise
                    result(role, "authority-unavailable", "reject", str(error))
                else:
                    raise RuntimeError("offline installation unexpectedly accepted")
            authority = FixtureAuthority(private_key_bytes, 2, current_record)
            for role in ("server", "client"):
                challenge, response = read()
                install(
                    response, challenge, public_key, current_record,
                    temp / f"{role}-restart-state", bootstrap, current_files, gh,
                    new_evidence, "1.0.3", temp / f"{role}-restart-installed",
                )
                result(role, "restart-with-current-state", "accept", "current state was reprovisioned")

            authority.close()
            authority = FixtureAuthority(private_key_bytes, 1, old_record)
            for role in ("server", "client"):
                challenge, response = read()
                install(
                    response, challenge, public_key, old_record,
                    temp / f"{role}-rollback-state", bootstrap, old_files, gh,
                    old_evidence, "1.0.1", temp / f"{role}-rollback-installed",
                )
                result(
                    role, "authority-restored-with-stale-state", "accept-gap",
                    "a fresh signed reply cannot detect authority state rollback",
                )
    finally:
        authority.close()

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "experiment": "E3 live checkpoint recovery",
        "started_at": now.isoformat(),
        "duration_seconds": round(time.monotonic() - started, 3),
        "dependencies": {
            name: package_version(name)
            for name in ("tuf", "securesystemslib", "cryptography", "urllib3")
        },
        "results": results,
        "limitations": [
            "The pinned authority key and current authority state are assumed independently provisioned.",
            "The authority is a subprocess on one host with in-memory state and a synthetic key.",
            "The harness controls the key and can restart the authority with older state.",
            "No network transport, persistent monotonic storage, transparency log or production service is tested.",
            "Live access is required and a stale authority state can still permit rollback.",
        ],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} expected outcomes; report: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
