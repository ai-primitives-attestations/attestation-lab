#!/usr/bin/env python3
"""Compare baseline and reusable-workflow builder evidence for E8."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import e0


ARCHIVE = "synthetic-collection-1.0.0.zip"
INVENTORY = "inventory.json"


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def build(source, output):
    if output.exists():
        raise ValueError("builder output already exists")
    e0.build(source, output)
    return {
        "archive_sha256": digest(output / ARCHIVE),
        "inventory_sha256": digest(output / INVENTORY),
    }


def compare(baseline, reusable):
    baseline_archive = baseline / ARCHIVE
    baseline_inventory = baseline / INVENTORY
    reusable_archive = reusable / ARCHIVE
    reusable_inventory = reusable / INVENTORY
    if (digest(baseline_archive) != digest(reusable_archive)
            or digest(baseline_inventory) != digest(reusable_inventory)):
        raise ValueError("baseline and reusable build bytes differ")
    if (baseline_archive.read_bytes() != reusable_archive.read_bytes()
            or baseline_inventory.read_bytes() != reusable_inventory.read_bytes()):
        raise ValueError("baseline and reusable build files differ")
    return {
        "archive_sha256": digest(baseline_archive),
        "inventory_sha256": digest(baseline_inventory),
    }


def controls(builder):
    return {
        "scripted_builder": True,
        "pinned_builder_commit": builder == "reusable",
        "reproducible_build_observed": True,
        "source_control_evidence_separate": True,
        "platform_isolation_evidence": False,
        "slsa_build_level_claim": "none",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    local = subcommands.add_parser("compare")
    local.add_argument("--source", type=Path, required=True)
    local.add_argument("--baseline", type=Path, required=True)
    local.add_argument("--reusable", type=Path, required=True)
    local.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        source = args.source.resolve(strict=True)
        baseline = args.baseline.resolve()
        reusable = args.reusable.resolve()
        if not baseline.exists():
            build(source, baseline)
        if not reusable.exists():
            build(source, reusable)
        common = compare(baseline, reusable)
        report = {
            "experiment": "E8",
            "comparison": common,
            "baseline_controls": controls("baseline"),
            "reusable_controls": controls("reusable"),
            "missing_evidence": [
                "independently controlled builder",
                "platform isolation audit",
                "hermetic build network evidence",
                "Build L3 level proof",
                "source-control provenance",
            ],
            "conclusion": "Byte reproducibility observed; no SLSA Build level claimed",
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("PASS: baseline and reusable build bytes match")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
