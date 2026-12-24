#!/usr/bin/env python3
"""Exercise E0 in separate server and consumer processes."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "e0.py"
FIXTURE = ROOT / "fixtures" / "collection"
ARCHIVE = "synthetic-collection-1.0.0.zip"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run(*args):
    return subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        capture_output=True, text=True, check=False,
    )


def make_archive(directory, files, inventory_files=None):
    directory.mkdir()
    archive = directory / ARCHIVE
    with zipfile.ZipFile(archive, "w") as target:
        for name, data, mode in files:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = mode << 16
            target.writestr(info, data)
    if inventory_files is None:
        inventory_files = files
    inventory = {
        "format": "e0-unsigned-inventory-v1",
        "artifact": {"name": ARCHIVE, "sha256": sha256(archive.read_bytes())},
        "entries": [
            {"path": name, "size": len(data), "sha256": sha256(data)}
            for name, data, _ in inventory_files
        ],
    }
    (directory / "inventory.json").write_text(json.dumps(inventory), encoding="utf-8")


def verify_case(root, name, files, inventory_files, expected, reason=None):
    case = root / name
    make_archive(case, files, inventory_files)
    outcomes = []
    for role in ("server", "client"):
        destination = case / role
        before = time.monotonic()
        result = run("verify", "--archive", case / ARCHIVE,
                     "--inventory", case / "inventory.json",
                     "--destination", destination)
        actual = "accept" if result.returncode == 0 else "reject"
        passed = actual == expected and (not reason or reason in result.stderr)
        if expected == "reject":
            passed = passed and not destination.exists()
        else:
            passed = passed and destination.is_dir()
        outcomes.append({
            "case": name, "role": role, "expected": expected,
            "actual": actual, "pass": passed,
            "reason": result.stderr.strip() if actual == "reject" else "unsigned inventory matched",
            "duration_ms": round((time.monotonic() - before) * 1000, 2),
        })
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    results = []
    with tempfile.TemporaryDirectory(prefix="attestation-e0-") as temp:
        root = Path(temp)
        source_a, source_b = root / "source-a", root / "source-b"
        shutil.copytree(FIXTURE, source_a)
        shutil.copytree(FIXTURE, source_b)
        a, b = root / "build-a", root / "build-b"
        build_a = run("build", "--source", source_a, "--output", a)
        build_b = run("build", "--source", source_b, "--output", b)
        reproducible = (
            build_a.returncode == 0 and build_b.returncode == 0
            and (a / ARCHIVE).read_bytes() == (b / ARCHIVE).read_bytes()
            and (a / "inventory.json").read_bytes() == (b / "inventory.json").read_bytes()
        )
        results.append({
            "case": "clean-build-reproducibility", "role": "build",
            "expected": "identical", "actual": "identical" if reproducible else "different",
            "pass": reproducible, "reason": "two independent fixture copies",
        })
        if not reproducible:
            raise RuntimeError(f"build reproducibility failed: {build_a.stderr} {build_b.stderr}")
        regular = stat.S_IFREG | 0o644
        with zipfile.ZipFile(a / ARCHIVE) as built:
            original = [(info.filename, built.read(info), regular) for info in built.infolist()]

        cases = [
            ("valid", original, None, "accept", None),
            ("missing-entry", original[:-1], original, "reject", "entries differ"),
            ("extra-entry", original + [("extra.txt", b"extra", regular)], original,
             "reject", "entries differ"),
            ("traversal", [("../outside.txt", b"x", regular)], None, "reject", "unsafe archive path"),
            ("absolute-path", [("/outside.txt", b"x", regular)], None, "reject", "unsafe archive path"),
            ("duplicate-path", [("same.txt", b"x", regular), ("same.txt", b"x", regular)],
             None, "reject", "duplicate archive path"),
            ("symlink", [("link", b"target", stat.S_IFLNK | 0o777)], None,
             "reject", "not a regular file"),
            ("oversized", [("large.txt", b"x" * (1024 * 1024 + 1), regular)], None,
             "reject", "invalid inventory entry size"),
            ("wrong-entry-hash", [("data.txt", b"new", regular)],
             [("data.txt", b"old", regular)], "reject", "entry digest mismatch"),
            ("file-directory-conflict", [("a", b"x", regular), ("a/b", b"y", regular)],
             None, "reject", "file/directory path conflict"),
            ("unsigned-replacement", [("replacement.txt", b"substituted", regular)], None,
             "accept", None),
        ]
        for name, files, inventory_files, expected, reason in cases:
            results.extend(verify_case(root, name, files, inventory_files, expected, reason))

        altered = root / "altered"
        shutil.copytree(a, altered)
        archive = altered / ARCHIVE
        archive.write_bytes(archive.read_bytes() + b"changed")
        for role in ("server", "client"):
            destination = altered / role
            result = run("verify", "--archive", archive, "--inventory", altered / "inventory.json",
                         "--destination", destination)
            results.append({
                "case": "changed-archive", "role": role, "expected": "reject",
                "actual": "accept" if result.returncode == 0 else "reject",
                "pass": result.returncode != 0 and "archive digest mismatch" in result.stderr
                        and not destination.exists(),
                "reason": result.stderr.strip(),
            })

        missing = root / "missing-inventory"
        shutil.copytree(a, missing)
        (missing / "inventory.json").unlink()
        for role in ("server", "client"):
            destination = missing / role
            result = run("verify", "--archive", missing / ARCHIVE,
                         "--inventory", missing / "inventory.json", "--destination", destination)
            results.append({
                "case": "missing-inventory", "role": role, "expected": "reject",
                "actual": "accept" if result.returncode == 0 else "reject",
                "pass": result.returncode != 0 and not destination.exists(),
                "reason": "inventory missing",
            })

        report = {
            "experiment": "E0",
            "authentication": "none",
            "warning": "Matching an unsigned inventory does not establish authenticity or provenance.",
            "python": sys.version.split()[0],
            "archive_sha256": sha256((a / ARCHIVE).read_bytes()),
            "results": results,
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failures = sum(not result["pass"] for result in results)
    print(f"{len(results) - failures}/{len(results)} checks passed; report: {args.report}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
