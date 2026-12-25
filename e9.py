#!/usr/bin/env python3
"""Build and inspect a local OCI artifact containing the synthetic package."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ARCHIVE = "synthetic-collection-1.0.0.zip"
INVENTORY = "inventory.json"


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def run(command, check=True):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or " ".join(command))
    return result


def podman_build(context, tag):
    run([
        "podman", "build", "--pull-never", "--no-cache",
        "--format", "oci", "-t", tag, str(context),
    ])


def podman_inspect(tag):
    result = run([
        "podman", "inspect", "--format",
        "{{.Id}} {{.Digest}}", tag,
    ])
    fields = result.stdout.strip().split()
    if len(fields) != 2:
        raise RuntimeError("unexpected podman inspect output")
    image_id, digest_value = fields
    return image_id, digest_value


def build_e9(source_archive, source_inventory, context, tag):
    if context.exists():
        raise ValueError("OCI build context already exists")
    context.mkdir(parents=True)
    shutil.copyfile(source_archive, context / ARCHIVE)
    shutil.copyfile(source_inventory, context / INVENTORY)
    (context / "Containerfile").write_text(
        "FROM scratch\n"
        f"COPY {ARCHIVE} /{ARCHIVE}\n"
        f"COPY {INVENTORY} /{INVENTORY}\n"
        'LABEL lab.e9.subject="synthetic-archive"\n'
        'CMD ["/bin/true"]\n',
        encoding="utf-8",
    )
    podman_build(context, tag)
    image_id, manifest_digest = podman_inspect(tag)
    export_dir = context.parent / f"export-{context.name}"
    tar_path = context.parent / f"rootfs-{context.name}.tar"
    if export_dir.exists() or tar_path.exists():
        raise ValueError("OCI export path already exists")
    export_dir.mkdir()
    container = run([
        "podman", "create", tag,
    ])
    container_id = container.stdout.strip()
    if not container_id:
        raise RuntimeError("podman create did not return a container ID")
    try:
        run(["podman", "export", "-o", str(tar_path), container_id])
        shutil.unpack_archive(str(tar_path), str(export_dir), "tar")
        archive = export_dir / ARCHIVE
        inventory = export_dir / INVENTORY
        if not archive.is_file() or not inventory.is_file():
            raise ValueError("OCI image is missing package subjects")
        archive_sha256 = digest(archive)
        inventory_sha256 = digest(inventory)
    finally:
        run(["podman", "rm", "-f", container_id], check=False)
    return {
        "image_id": image_id,
        "manifest_digest": manifest_digest,
        "archive_sha256": archive_sha256,
        "inventory_sha256": inventory_sha256,
    }


def export_layout(tag, directory, digest_file):
    if directory.exists():
        raise ValueError("OCI layout already exists")
    result = run([
        "podman", "push", "--digestfile", str(digest_file),
        tag, f"dir:{directory}",
    ])
    if not digest_file.is_file():
        raise RuntimeError("podman push did not write digest file")
    return digest_file.read_text(encoding="ascii").strip()


def verify_match(first, second, destination):
    if destination.exists():
        raise ValueError("destination already exists")
    if first["archive_sha256"] != second["archive_sha256"]:
        raise ValueError("OCI archive subjects differ")
    if first["inventory_sha256"] != second["inventory_sha256"]:
        raise ValueError("OCI inventory subjects differ")
    destination.mkdir()
    for name in (ARCHIVE, INVENTORY):
        source = first["mount"] / name
        shutil.copyfile(source, destination / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    build_parser = subcommands.add_parser("build")
    build_parser.add_argument("--archive", type=Path, required=True)
    build_parser.add_argument("--inventory", type=Path, required=True)
    build_parser.add_argument("--context", type=Path, required=True)
    build_parser.add_argument("--tag", required=True)
    build_parser.add_argument("--layout", type=Path, required=True)
    build_parser.add_argument("--digest", type=Path, required=True)
    build_parser.add_argument("--report", type=Path, required=True)

    args = parser.parse_args()
    try:
        archive = args.archive.resolve(strict=True)
        inventory = args.inventory.resolve(strict=True)
        result = build_e9(
            archive,
            inventory,
            args.context,
            args.tag,
        )
        layout_digest = export_layout(
            args.tag,
            args.layout,
            args.digest,
        )
        if not layout_digest.startswith("sha256:"):
            raise RuntimeError("unexpected OCI layout digest")
        result["layout_digest"] = layout_digest
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print("PASS: OCI image and layout exported")
        print("Manifest digest:", layout_digest)
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
