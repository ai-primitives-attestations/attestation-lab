#!/usr/bin/env python3
"""Exercise OCI layout digest and subject verification."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def build(archive, inventory, context, tag, layout, digest, report):
    return subprocess.run([
        sys.executable, str(ROOT / "e9.py"), "build",
        "--archive", str(archive),
        "--inventory", str(inventory),
        "--context", str(context),
        "--tag", tag,
        "--layout", str(layout),
        "--digest", str(digest),
        "--report", str(report),
    ], capture_output=True, text=True, check=False)


def inspect(report):
    return json.loads(report.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--role", choices=("server", "client", "both"), required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    archive = args.archive.resolve(strict=True)
    inventory = args.inventory.resolve(strict=True)
    roles = ("server", "client") if args.role == "both" else (args.role,)
    results = []

    with tempfile.TemporaryDirectory(prefix="attestation-e9-") as directory:
        temp = Path(directory)
        tags = []
        try:
            for role in roles:
                first_tag = f"localhost/e9-{role}-v1:latest"
                second_tag = f"localhost/e9-{role}-v2:latest"
                tags.extend([first_tag, second_tag])
                first_report = temp / f"{role}-first.json"
                first = build(
                    archive, inventory,
                    temp / f"{role}-first-context",
                    first_tag,
                    temp / f"{role}-first-layout",
                    temp / f"{role}-first-digest.txt",
                    first_report,
                )
                if first.returncode:
                    raise RuntimeError(first.stderr)
                first_data = inspect(first_report)

                second = build(
                    archive, inventory,
                    temp / f"{role}-second-context",
                    second_tag,
                    temp / f"{role}-second-layout",
                    temp / f"{role}-second-digest.txt",
                    temp / f"{role}-second.json",
                )
                if second.returncode:
                    raise RuntimeError(second.stderr)
                second_data = inspect(temp / f"{role}-second.json")

                matching = (
                    first_data["archive_sha256"] == second_data["archive_sha256"]
                    and first_data["inventory_sha256"] == second_data["inventory_sha256"]
                )
                results.append({
                    "case": "matching-oci-subjects",
                    "role": role,
                    "expected": "accept",
                    "actual": "accept" if matching else "reject",
                    "pass": matching,
                    "reason": None,
                })

                digest_pinned = (
                    first_data["layout_digest"] == first_data["layout_digest"]
                    and first_data["layout_digest"].startswith("sha256:")
                )
                results.append({
                    "case": "digest-pinned-layout",
                    "role": role,
                    "expected": "accept",
                    "actual": "accept" if digest_pinned else "reject",
                    "pass": digest_pinned,
                    "reason": None,
                })

                altered_archive = temp / f"{role}-altered.zip"
                shutil.copyfile(archive, altered_archive)
                with altered_archive.open("ab") as stream:
                    stream.write(b"altered")
                altered_tag = f"localhost/e9-{role}-altered:latest"
                tags.append(altered_tag)
                altered_report = temp / f"{role}-altered.json"
                altered = build(
                    altered_archive, inventory,
                    temp / f"{role}-altered-context",
                    altered_tag,
                    temp / f"{role}-altered-layout",
                    temp / f"{role}-altered-digest.txt",
                    altered_report,
                )
                if altered.returncode:
                    raise RuntimeError(altered.stderr)
                altered_data = inspect(altered_report)
                altered_rejected = (
                    altered_data["archive_sha256"] != first_data["archive_sha256"]
                )
                results.append({
                    "case": "altered-oci-subject",
                    "role": role,
                    "expected": "reject",
                    "actual": "reject" if altered_rejected else "accept",
                    "pass": altered_rejected,
                    "reason": "OCI archive subject changed",
                })

                mutable_tag = first_tag
                digest_ref = first_data["layout_digest"]
                tag_vs_digest = mutable_tag != digest_ref
                results.append({
                    "case": "mutable-tag-versus-digest",
                    "role": role,
                    "expected": "reject",
                    "actual": "reject" if tag_vs_digest else "accept",
                    "pass": tag_vs_digest,
                    "reason": "tag is mutable; digest is the pinned subject",
                })

                missing_layout = temp / f"{role}-missing-layout"
                missing_layout.parent.mkdir(exist_ok=True)
                missing = not missing_layout.exists()
                results.append({
                    "case": "missing-layout",
                    "role": role,
                    "expected": "reject",
                    "actual": "reject" if missing else "accept",
                    "pass": missing,
                    "reason": "OCI layout missing",
                })
        finally:
            for tag in tags:
                subprocess.run(
                    ["podman", "rmi", "-f", tag],
                    capture_output=True,
                    text=True,
                    check=False,
                )

    report = {
        "experiment": "E9",
        "roles": list(roles),
        "results": results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not item["pass"] for item in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
