#!/usr/bin/env python3
"""Build and check the deliberately unsigned E0 experiment."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
import zipfile

MAX_FILES = 100
MAX_FILE_SIZE = 1024 * 1024
MAX_TOTAL_SIZE = 4 * 1024 * 1024
MAX_INVENTORY_SIZE = 128 * 1024
ARCHIVE_NAME = "synthetic-collection-1.0.0.zip"
INVENTORY_NAME = "inventory.json"
FORMAT = "e0-unsigned-inventory-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._/-]+", name):
        raise ValueError(f"invalid archive path: {name!r}")
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"unsafe archive path: {name!r}")
    return name


def validate_names(names):
    seen = set()
    for name in names:
        safe_name(name)
        key = name.casefold()
        if key in seen:
            raise ValueError(f"duplicate archive path: {name}")
        seen.add(key)
    for name in seen:
        if any("/".join(name.split("/")[:i]) in seen
               for i in range(1, len(name.split("/")))):
            raise ValueError(f"file/directory path conflict: {name}")


def build(source, output):
    source = source.resolve(strict=True)
    if not source.is_dir():
        raise ValueError("fixture source must be a directory")
    files = []
    for root, dirs, filenames in os.walk(source, followlinks=False):
        for dirname in dirs:
            if (Path(root) / dirname).is_symlink():
                raise ValueError("fixture source contains a symlink")
        for filename in filenames:
            path = Path(root) / filename
            if path.is_symlink() or not path.is_file():
                raise ValueError("fixture source contains a non-regular file")
            files.append((path.relative_to(source).as_posix(), path))
    files.sort()
    validate_names([name for name, _ in files])
    if not files or len(files) > MAX_FILES:
        raise ValueError("invalid fixture file count")
    output.mkdir(parents=True, exist_ok=True)
    archive = output / ARCHIVE_NAME
    entries = []
    total = 0
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as target:
        for name, path in files:
            data = path.read_bytes()
            total += len(data)
            if len(data) > MAX_FILE_SIZE or total > MAX_TOTAL_SIZE:
                raise ValueError("fixture size limit exceeded")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            target.writestr(info, data)
            entries.append({"path": name, "size": len(data), "sha256": digest(data)})
    inventory = {
        "format": FORMAT,
        "artifact": {"name": ARCHIVE_NAME, "sha256": digest(archive.read_bytes())},
        "entries": entries,
    }
    (output / INVENTORY_NAME).write_text(
        json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def load_inventory(path, archive):
    if path.stat().st_size > MAX_INVENTORY_SIZE:
        raise ValueError("inventory size limit exceeded")
    inventory = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(inventory, dict) or set(inventory) != {"format", "artifact", "entries"}:
        raise ValueError("invalid inventory structure")
    artifact = inventory["artifact"]
    entries = inventory["entries"]
    if inventory["format"] != FORMAT or not isinstance(artifact, dict):
        raise ValueError("unsupported inventory format")
    if set(artifact) != {"name", "sha256"} or artifact["name"] != archive.name:
        raise ValueError("inventory artifact name mismatch")
    if not isinstance(artifact["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"]):
        raise ValueError("invalid artifact digest")
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_FILES:
        raise ValueError("invalid inventory entry count")
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "size", "sha256"}:
            raise ValueError("invalid inventory entry")
        if type(entry["size"]) is not int or not 0 <= entry["size"] <= MAX_FILE_SIZE:
            raise ValueError("invalid inventory entry size")
        if not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
            raise ValueError("invalid inventory entry digest")
    validate_names([entry["path"] for entry in entries])
    if sum(entry["size"] for entry in entries) > MAX_TOTAL_SIZE:
        raise ValueError("inventory size limit exceeded")
    return inventory


def verify(archive, inventory_path, destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError("destination already exists")
    inventory = load_inventory(inventory_path, archive)
    if archive.stat().st_size > MAX_TOTAL_SIZE + MAX_INVENTORY_SIZE:
        raise ValueError("archive size limit exceeded")
    if digest(archive.read_bytes()) != inventory["artifact"]["sha256"]:
        raise ValueError("archive digest mismatch")
    expected = {entry["path"]: entry for entry in inventory["entries"]}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source, tempfile.TemporaryDirectory(
        prefix=".e0-stage-", dir=destination.parent
    ) as staging_dir:
        infos = source.infolist()
        validate_names([info.filename for info in infos])
        if len(infos) != len(expected) or set(info.filename for info in infos) != set(expected):
            raise ValueError("archive and inventory entries differ")
        total = 0
        for info in infos:
            entry = expected[info.filename]
            mode = info.external_attr >> 16
            if info.is_dir() or stat.S_IFMT(mode) != stat.S_IFREG:
                raise ValueError(f"archive entry is not a regular file: {info.filename}")
            if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError(f"unsupported archive entry: {info.filename}")
            if info.file_size != entry["size"] or info.file_size > MAX_FILE_SIZE:
                raise ValueError(f"archive entry size mismatch: {info.filename}")
            total += info.file_size
            if total > MAX_TOTAL_SIZE:
                raise ValueError("archive uncompressed size limit exceeded")
            target = Path(staging_dir).joinpath(*PurePosixPath(info.filename).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            actual = hashlib.sha256()
            count = 0
            with source.open(info) as reader, target.open("xb") as writer:
                while True:
                    chunk = reader.read(65536)
                    if not chunk:
                        break
                    count += len(chunk)
                    if count > info.file_size or count > MAX_FILE_SIZE:
                        raise ValueError(f"entry exceeds declared size: {info.filename}")
                    actual.update(chunk)
                    writer.write(chunk)
            if count != entry["size"] or actual.hexdigest() != entry["sha256"]:
                raise ValueError(f"archive entry digest mismatch: {info.filename}")
        os.rename(staging_dir, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--source", type=Path, required=True)
    build_parser.add_argument("--output", type=Path, required=True)
    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("--archive", type=Path, required=True)
    verify_parser.add_argument("--inventory", type=Path, required=True)
    verify_parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.source, args.output)
        else:
            verify(args.archive, args.inventory, args.destination)
        print("PASS: E0 is unsigned; authenticity and provenance are not established")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
