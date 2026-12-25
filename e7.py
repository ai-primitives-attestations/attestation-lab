#!/usr/bin/env python3
"""Verify prefetched E3 evidence with network access disabled."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

import e3


ROOT_SHA256 = "b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91"
SOURCE_COMMIT = "3f02a6377a8c011f678c010002f0159cda0ae6d2"
SOURCE_REF = "refs/tags/e3-v1.0.3"


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_network_disabled():
    route_lines = Path("/proc/net/route").read_text(encoding="ascii").splitlines()
    data_routes = [
        line for line in route_lines[1:]
        if line and not line.split()[1] == "00000000"
    ]
    if data_routes:
        raise RuntimeError("network route remained visible")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        sock.connect(("127.0.0.1", 1))
    except OSError:
        return
    finally:
        sock.close()
    raise RuntimeError("loopback connection unexpectedly succeeded")


def offline_child(gh, evidence, root_sha256, source_commit,
                  source_ref, destination):
    assert_network_disabled()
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


def run_offline(gh, evidence, root_sha256, source_commit, source_ref,
                destination, case_state):
    command = [
        "bwrap",
        "--die-with-parent",
        "--unshare-user",
        "--unshare-net",
        "--ro-bind", "/", "/",
        "--bind", str(case_state), str(case_state),
        "--bind", str(destination.parent), str(destination.parent),
        "--proc", "/proc",
        "--dev", "/dev",
        "--chdir", str(Path(__file__).resolve().parent),
        sys.executable,
        str(Path(__file__).resolve()),
        "offline-child",
        "--gh", str(gh),
        "--evidence", str(evidence),
        "--root-sha256", root_sha256,
        "--source-commit", source_commit,
        "--source-ref", source_ref,
        "--destination", str(destination),
    ]
    environment = os.environ.copy()
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "GH_HOST"):
        environment.pop(name, None)
    return subprocess.run(
        command,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    parent = subcommands.add_parser("verify")
    parent.add_argument("--gh", type=Path, required=True)
    parent.add_argument("--evidence", type=Path, required=True)
    parent.add_argument("--root-sha256", required=True)
    parent.add_argument("--source-commit", required=True)
    parent.add_argument("--source-ref", required=True)
    parent.add_argument("--report", type=Path, required=True)

    child = subcommands.add_parser("offline-child")
    child.add_argument("--gh", type=Path, required=True)
    child.add_argument("--evidence", type=Path, required=True)
    child.add_argument("--root-sha256", required=True)
    child.add_argument("--source-commit", required=True)
    child.add_argument("--source-ref", required=True)
    child.add_argument("--destination", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "offline-child":
        try:
            offline_child(
                args.gh.resolve(strict=True),
                args.evidence.resolve(strict=True),
                args.root_sha256,
                args.source_commit,
                args.source_ref,
                args.destination,
            )
            print("PASS: offline network-disabled verification")
            return 0
        except Exception as error:
            print(f"FAIL: {error}", file=sys.stderr)
            return 1

    gh = args.gh.resolve(strict=True)
    evidence = args.evidence.resolve(strict=True)
    root_sha256 = args.root_sha256
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e7-") as directory:
        temp = Path(directory)
        prefetch = temp / "prefetch"
        prefetch.mkdir()
        shutil.copy2(gh, prefetch / "gh")
        for name in (
            "trusted-root.jsonl",
            "provenance.sigstore.jsonl",
            "synthetic-collection-1.0.0.zip",
            "inventory.json",
        ):
            shutil.copyfile(evidence / name, prefetch / name)

        def exercise(name, mutate=None, expected="accept",
                     reason=None, role="server",
                     root_override=None, ref_override=None):
            case_state = temp / f"{name}-{role}"
            case_state.mkdir()
            case_evidence = case_state / "evidence"
            shutil.copytree(prefetch, case_evidence)
            if mutate:
                mutate(case_evidence)
            destination = case_state / "installed"
            completed = run_offline(
                case_evidence / "gh",
                case_evidence,
                root_override or root_sha256,
                args.source_commit,
                ref_override or args.source_ref,
                destination,
                case_state,
            )
            actual = "accept" if completed.returncode == 0 else "reject"
            text = completed.stdout + completed.stderr
            passed = actual == expected
            if reason:
                passed = passed and reason in text
            passed = passed and (
                destination.is_dir() if expected == "accept"
                else not destination.exists()
            )
            results.append({
                "case": name,
                "role": role,
                "expected": expected,
                "actual": actual,
                "pass": passed,
                "reason": reason,
                "network_disabled": True,
            })
            if not passed:
                print(f"{name}/{role}: unexpected outcome: {text}", file=sys.stderr)

        for role in ("server", "client"):
            exercise("valid-prefetched-evidence", expected="accept",
                     reason=None, role=role)
            exercise(
                "altered-archive",
                lambda path: (path / "synthetic-collection-1.0.0.zip").open("ab").write(b"x"),
                expected="reject",
                reason="attestation verification failed",
                role=role,
            )
            exercise(
                "missing-bundle",
                lambda path: (path / "provenance.sigstore.jsonl").unlink(),
                expected="reject",
                reason="no such file or directory",
                role=role,
            )
            exercise(
                "wrong-root-fingerprint",
                expected="reject",
                reason="trust-root fingerprint mismatch",
                role=role,
                root_override="0" * 64,
            )
            exercise(
                "wrong-source-ref",
                expected="reject",
                reason="expected SourceRepositoryRef",
                role=role,
                ref_override="refs/tags/e3-v9.9.9",
            )

    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "experiment": "E7 offline verification",
        "prefetched": {
            "gh_sha256": file_sha256(gh),
            "root_sha256": file_sha256(evidence / "trusted-root.jsonl"),
            "bundle_sha256": file_sha256(evidence / "provenance.sigstore.jsonl"),
            "archive_sha256": file_sha256(evidence / "synthetic-collection-1.0.0.zip"),
            "inventory_sha256": file_sha256(evidence / "inventory.json"),
            "acquisition": "existing evidence prefetched before network-disabled verification",
        },
        "assumptions": [
            "Bubblewrap unshares the network and leaves loopback only.",
            "Bubblewrap host path availability is not a network trust boundary.",
            "Trusted-root acquisition and snapshot date remain external assumptions.",
            "No independent current-ownership check is established.",
        ],
        "results": results,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not item["pass"] for item in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
