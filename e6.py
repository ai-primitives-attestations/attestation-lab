#!/usr/bin/env python3
"""Serve existing E3 evidence through a small synthetic release mirror."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
from urllib.request import urlopen

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives import serialization

import e3


ALLOWLIST = (
    "e3-build-results.json",
    "e3-client-instructions.md",
    "inventory.json",
    "provenance.sigstore.jsonl",
    "synthetic-collection-1.0.0.zip",
    "trusted-root.jsonl",
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


@dataclass(frozen=True)
class MirrorStore:
    root: Path

    def ingest(self, source):
        source = source.resolve(strict=True)
        if self.root.exists():
            raise ValueError("mirror store already exists")
        self.root.mkdir(parents=True)
        expected = set(ALLOWLIST)
        actual = {path.name for path in source.iterdir() if path.is_file()}
        if actual != expected:
            raise ValueError("mirror evidence asset set mismatch")
        for name in ALLOWLIST:
            shutil.copyfile(source / name, self.root / name)
        return {
            name: sha256(self.root / name)
            for name in ALLOWLIST
        }


class MirrorHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return


def serve(store):
    handler = lambda *args, **kwargs: MirrorHandler(
        *args, directory=str(store.root), **kwargs
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def download(base_url, destination):
    destination.mkdir()
    for name in ALLOWLIST:
        with urlopen(f"{base_url}/{name}", timeout=10) as response:
            (destination / name).write_bytes(response.read())


def promotion_statement(private_key, inventory):
    statement = {
        "subject": "E6 mirror promotion",
        "producer_evidence_sha256": inventory,
        "promotion": "exact-byte mirror",
        "public": True,
    }
    return {
        "statement": statement,
        "signature": private_key.sign(canonical(statement)).hex(),
        "public_key": private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        ).hex(),
    }


def verify_promotion(promotion, inventory, public_key):
    from cryptography.exceptions import InvalidSignature

    try:
        public_key.verify(
            bytes.fromhex(promotion["signature"]),
            canonical(promotion["statement"]),
        )
    except InvalidSignature as error:
        raise ValueError("mirror promotion signature invalid") from error
    statement = promotion["statement"]
    if statement["producer_evidence_sha256"] != inventory:
        raise ValueError("mirror promotion does not bind producer evidence")
    if statement["promotion"] != "exact-byte mirror":
        raise ValueError("mirror promotion type mismatch")
    return True


def verify_client(gh, evidence, root_sha256, source_commit, source_ref, destination):
    e3.verify(
        gh,
        evidence / "trusted-root.jsonl",
        root_sha256,
        evidence / "provenance.sigstore.jsonl",
        evidence / "synthetic-collection-1.0.0.zip",
        evidence / "inventory.json",
        source_commit,
        source_ref,
        destination,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--root-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-ref", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    gh = args.gh.resolve(strict=True)
    evidence = args.evidence.resolve(strict=True)
    started = datetime.now(timezone.utc).replace(microsecond=0)
    results = []

    def record(role, case, outcome, reason):
        results.append({
            "role": role, "case": case, "outcome": outcome, "reason": reason,
        })
        print(f"{role}: {case}: {outcome}")

    with tempfile.TemporaryDirectory(prefix="attestation-e6-") as directory:
        temp = Path(directory)
        mirror_root = temp / "mirror"
        store = MirrorStore(mirror_root)
        try:
            digests = store.ingest(evidence)
        except ValueError as error:
            record("server", "invalid-ingest", "reject", str(error))
            digests = None
        else:
            record("server", "valid-ingest", "accept", "exact allowlisted assets stored")

        mirror_key = Ed25519PrivateKey.generate()
        promotion = promotion_statement(
            mirror_key,
            canonical(digests).hex() if digests else "",
        )
        public_key = Ed25519PublicKey.from_public_bytes(
            bytes.fromhex(promotion["public_key"])
        )

        if digests:
            server, thread = serve(store)
            base_url = f"http://127.0.0.1:{server.server_port}"
            for role in ("server", "client"):
                downloaded = temp / f"{role}-download"
                download(base_url, downloaded)
                if all(
                    sha256(downloaded / name) == digests[name]
                    for name in ALLOWLIST
                ):
                    record(role, "fresh-exact-download", "accept", "download bytes match store")
                else:
                    raise RuntimeError("mirror download differs from store")
                try:
                    verify_client(
                        gh, downloaded, args.root_sha256,
                        args.source_commit, args.source_ref,
                        temp / f"{role}-installed",
                    )
                except Exception as error:
                    record(
                        role, "original-producer-verification", "reject",
                        str(error).strip().splitlines()[0][:200],
                    )
                else:
                    record(role, "original-producer-verification", "accept", "E3 evidence verified")

                try:
                    verify_promotion(
                        promotion,
                        canonical(digests).hex(),
                        public_key,
                    )
                except ValueError as error:
                    raise RuntimeError("valid mirror promotion unexpectedly failed") from error
                record(role, "mirror-promotion", "accept", "promotion binds exact mirror digests")

                destination = temp / f"{role}-promotion-only"
                try:
                    verify_promotion(
                        {"statement": {"subject": "E6 mirror promotion",
                                        "producer_evidence_sha256": "",
                                        "promotion": "exact-byte mirror",
                                        "public": True},
                         "signature": promotion["signature"],
                         "public_key": promotion["public_key"]},
                        canonical(digests).hex(),
                        public_key,
                    )
                except ValueError as error:
                    record(role, "promotion-alone", "reject", str(error))
                else:
                    if destination.exists():
                        raise RuntimeError("promotion-only installation unexpectedly exists")

            server.shutdown()
            server.server_close()
            thread.join()

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "experiment": "E6 isolated mirror ingest",
        "started_at": started.isoformat(),
        "results": results,
        "limitations": [
            "The mirror is a local HTTP server, not an independently administered service.",
            "The promotion key is synthetic and co-generated with the harness.",
            "Original producer identity relies on the existing E3 evidence and lab trust assumptions.",
            "No Rekor consistency monitor or offline mirror policy is tested.",
        ],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results)} expected outcomes; report: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
