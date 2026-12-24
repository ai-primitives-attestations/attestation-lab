#!/usr/bin/env python3
"""Exercise E1 signatures and safe extraction with disposable test keys."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile

from test_e0 import ARCHIVE, FIXTURE, make_archive

ROOT = Path(__file__).resolve().parents[1]
SIGNING_CONFIG = ROOT / "policies" / "e1-signing-config.json"
TRUSTED_ROOT = ROOT / "policies" / "e1-trusted-root.json"


def command(args, env):
    result = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(f"command failed: {args[1]}: {result.stderr.strip()}")


def make_key(cosign, prefix, env):
    command([str(cosign), "generate-key-pair", "--output-key-prefix", str(prefix)], env)
    return prefix.with_suffix(".key"), prefix.with_suffix(".pub")


def sign(cosign, key, file, env):
    command([
        str(cosign), "sign-blob", "--yes", "--key", str(key),
        "--signing-config", str(SIGNING_CONFIG), "--trusted-root", str(TRUSTED_ROOT),
        "--bundle", str(file) + ".sigstore.json", str(file),
    ], env)


def fingerprint(key):
    return hashlib.sha256(key.read_bytes()).hexdigest()


def run_case(root, case, cosign, key, approved, payload, expected, reason, env):
    outcomes = []
    for role in ("server", "client"):
        destination = root / f"{case}-{role}"
        result = subprocess.run([
            sys.executable, str(ROOT / "e1.py"), "--cosign", str(cosign),
            "--key", str(key), "--key-sha256", approved,
            "--archive", str(payload / ARCHIVE),
            "--archive-bundle", str(payload / (ARCHIVE + ".sigstore.json")),
            "--inventory", str(payload / "inventory.json"),
            "--inventory-bundle", str(payload / "inventory.json.sigstore.json"),
            "--destination", str(destination),
        ], env=env, capture_output=True, text=True, check=False)
        actual = "accept" if result.returncode == 0 else "reject"
        passed = actual == expected and (not reason or reason in result.stderr)
        passed = passed and (destination.is_dir() if expected == "accept" else not destination.exists())
        if not passed:
            print(f"{case}/{role}: unexpected outcome: {result.stderr}", file=sys.stderr)
        outcomes.append({
            "case": case, "role": role, "expected": expected,
            "actual": actual, "pass": passed,
            "reason": reason if expected == "reject" else "both signatures and inventory verified",
        })
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    cosign = args.cosign.resolve(strict=True)
    os.umask(0o077)
    env = os.environ.copy()
    env.update({
        "COSIGN_PASSWORD": secrets.token_hex(32),
        "HTTPS_PROXY": "http://127.0.0.1:1",
        "HTTP_PROXY": "http://127.0.0.1:1",
        "ALL_PROXY": "http://127.0.0.1:1",
        "NO_PROXY": "127.0.0.1",
    })
    results = []
    with tempfile.TemporaryDirectory(prefix="attestation-e1-") as directory:
        root = Path(directory)
        private, public = make_key(cosign, root / "trusted", env)
        other_private, other_public = make_key(cosign, root / "other", env)
        payload = root / "payload"
        command([sys.executable, str(ROOT / "e0.py"), "build", "--source",
                 str(FIXTURE), "--output", str(payload)], env)
        sign(cosign, private, payload / ARCHIVE, env)
        sign(cosign, private, payload / "inventory.json", env)

        def case(name, files, key=public, approved=None, expected="reject", reason="signature verification failed"):
            results.extend(run_case(root, name, cosign, key, approved or fingerprint(public),
                                    files, expected, reason, env))

        case("valid", payload, expected="accept", reason=None)
        case("wrong-key", payload, key=other_public, reason="public key fingerprint mismatch")
        case("wrong-fingerprint", payload, approved="0" * 64, reason="public key fingerprint mismatch")
        changed_zip = root / "changed-zip"
        shutil.copytree(payload, changed_zip)
        with (changed_zip / ARCHIVE).open("ab") as stream:
            stream.write(b"changed")
        case("changed-archive", changed_zip)
        changed_inventory = root / "changed-inventory"
        shutil.copytree(payload, changed_inventory)
        with (changed_inventory / "inventory.json").open("ab") as stream:
            stream.write(b" ")
        case("changed-inventory", changed_inventory)
        missing_bundle = root / "missing-bundle"
        shutil.copytree(payload, missing_bundle)
        (missing_bundle / (ARCHIVE + ".sigstore.json")).unlink()
        case("missing-bundle", missing_bundle)
        malformed_bundle = root / "malformed-bundle"
        shutil.copytree(payload, malformed_bundle)
        (malformed_bundle / "inventory.json.sigstore.json").write_text("{}", encoding="utf-8")
        case("malformed-bundle", malformed_bundle)
        truncated_bundle = root / "truncated-bundle"
        shutil.copytree(payload, truncated_bundle)
        bundle = truncated_bundle / (ARCHIVE + ".sigstore.json")
        bundle.write_bytes(bundle.read_bytes()[:20])
        case("truncated-bundle", truncated_bundle)
        swapped = root / "swapped"
        shutil.copytree(payload, swapped)
        shutil.copyfile(swapped / "inventory.json.sigstore.json", swapped / (ARCHIVE + ".sigstore.json"))
        case("swapped-bundle", swapped)

        replacement = root / "replacement"
        make_archive(replacement, [("replacement.txt", b"replacement", stat.S_IFREG | 0o644)])
        shutil.copyfile(payload / (ARCHIVE + ".sigstore.json"), replacement / (ARCHIVE + ".sigstore.json"))
        shutil.copyfile(payload / "inventory.json.sigstore.json", replacement / "inventory.json.sigstore.json")
        case("replaced-archive-and-inventory", replacement)

        unsafe = root / "unsafe"
        make_archive(unsafe, [("../outside.txt", b"bad", stat.S_IFREG | 0o644)])
        sign(cosign, private, unsafe / ARCHIVE, env)
        sign(cosign, private, unsafe / "inventory.json", env)
        case("signed-unsafe-archive", unsafe, reason="unsafe archive path")

        rotated = root / "rotated"
        shutil.copytree(payload, rotated)
        sign(cosign, other_private, rotated / ARCHIVE, env)
        sign(cosign, other_private, rotated / "inventory.json", env)
        case("rotation-unapproved", rotated, key=other_public, reason="public key fingerprint mismatch")
        case("rotation-approved", rotated, key=other_public, approved=fingerprint(other_public),
             expected="accept", reason=None)
        case("rotation-retired", payload, approved=fingerprint(other_public),
             reason="public key fingerprint mismatch")

    report = {
        "experiment": "E1", "transparency": "not used",
        "signatures": "Cosign key-based bundles, ZIP and inventory",
        "results": results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
