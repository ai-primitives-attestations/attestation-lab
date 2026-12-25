#!/usr/bin/env python3
"""Generate and verify a signed in-toto layout for an E5 synthetic package."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

from securesystemslib.signer import CryptoSigner
from in_toto.exceptions import (
    LinkNotFoundError,
    RuleVerificationError,
    SignatureVerificationError,
    ThresholdVerificationError,
)
from in_toto.models.layout import Layout, Step
from in_toto.models.link import Link
from in_toto.models.metadata import Metablock
from in_toto.verifylib import in_toto_verify

import e0


ARCHIVE = "synthetic-collection-1.0.0.zip"
INVENTORY = "inventory.json"
SOURCE = "validated-source.txt"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def public_key(signer):
    key = signer.public_key.to_dict()
    key["keyid"] = signer.public_key.keyid
    return key


def hash_dict(path):
    return {"sha256": sha256(path)}


def generate(source, output):
    output.mkdir(parents=True)
    source_file = output / SOURCE
    shutil.copyfile(source, source_file)

    layout_signer = CryptoSigner.generate_ed25519()
    validate_signer = CryptoSigner.generate_ed25519()
    package_signer = CryptoSigner.generate_ed25519()
    keys = {
        layout_signer.public_key.keyid: public_key(layout_signer),
        validate_signer.public_key.keyid: public_key(validate_signer),
        package_signer.public_key.keyid: public_key(package_signer),
    }

    layout = Layout(keys=keys, readme="E5 synthetic validate/package chain")
    validate = Step(
        name="validate",
        pubkeys=[validate_signer.public_key.keyid],
        threshold=1,
        expected_command=["python", "validate"],
    )
    validate.add_material_rule_from_string(f"allow {SOURCE}")
    validate.add_product_rule_from_string(f"allow {INVENTORY}")
    validate.add_product_rule_from_string("disallow *")
    package = Step(
        name="package",
        pubkeys=[package_signer.public_key.keyid],
        threshold=1,
        expected_command=["python", "package"],
    )
    package.add_material_rule_from_string(
        f"match {INVENTORY} with products from validate"
    )
    package.add_product_rule_from_string(f"allow {ARCHIVE}")
    package.add_product_rule_from_string("disallow *")
    layout.steps = [validate, package]

    layout_metadata = Metablock(signed=layout)
    layout_metadata.create_signature(layout_signer)
    layout_metadata.dump(output / "root.layout")

    first = output / "first"
    e0.build(output, first)
    inventory = first / INVENTORY
    archive = first / ARCHIVE
    shutil.copyfile(inventory, output / INVENTORY)
    shutil.copyfile(archive, output / ARCHIVE)

    validate_link = Metablock(signed=Link(
        name="validate",
        command=["python", "validate"],
        materials={SOURCE: hash_dict(source_file)},
        products={INVENTORY: hash_dict(output / INVENTORY)},
        byproducts={"stdout": "", "stderr": "", "return-value": 0},
        environment={"synthetic": True},
    ))
    validate_link.create_signature(validate_signer)
    validate_link.dump(output / f"validate.{validate_signer.public_key.keyid[:8]}.link")

    package_link = Metablock(signed=Link(
        name="package",
        command=["python", "package"],
        materials={INVENTORY: hash_dict(output / INVENTORY)},
        products={ARCHIVE: hash_dict(output / ARCHIVE)},
        byproducts={"stdout": "", "stderr": "", "return-value": 0},
        environment={"synthetic": True},
    ))
    package_link.create_signature(package_signer)
    package_link.dump(output / f"package.{package_signer.public_key.keyid[:8]}.link")

    public_layout_keys = {
        layout_signer.public_key.keyid: public_key(layout_signer)
    }
    (output / "layout-owner-public.json").write_text(
        json.dumps(public_layout_keys, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    (output / "layout-keyid.txt").write_text(
        layout_signer.public_key.keyid + "\n", encoding="utf-8"
    )


def load_layout_owner_key(output):
    keys = json.loads((output / "layout-owner-public.json").read_text(encoding="utf-8"))
    if not isinstance(keys, dict) or len(keys) != 1:
        raise ValueError("invalid layout owner public keys")
    for keyid, key in keys.items():
        if not isinstance(keyid, str) or not isinstance(key, dict):
            raise ValueError("invalid layout owner public key")
    return keys


def verify(output, destination):
    output = output.resolve(strict=True)
    if destination.exists() or destination.is_symlink():
        raise ValueError("destination already exists")
    layout_owner_keys = load_layout_owner_key(output)
    layout_metadata = Metablock.load(str(output / "root.layout"))
    in_toto_verify(
        layout_metadata,
        layout_owner_keys,
        str(output),
        persist_inspection_links=False,
    )

    archive = output / ARCHIVE
    inventory = output / INVENTORY
    e0.verify(archive, inventory, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    generate_parser = subcommands.add_parser("generate")
    generate_parser.add_argument("--source", type=Path, required=True)
    generate_parser.add_argument("--output", type=Path, required=True)
    verify_parser = subcommands.add_parser("verify")
    verify_parser.add_argument("--evidence", type=Path, required=True)
    verify_parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            if args.output.exists():
                raise ValueError("output already exists")
            generate(args.source.resolve(strict=True), args.output)
            print("PASS: signed in-toto layout and links generated")
        else:
            verify(args.evidence, args.destination)
            print("PASS: signed in-toto layout, links and final archive verified")
        return 0
    except (
        OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile,
        LinkNotFoundError, RuleVerificationError, ThresholdVerificationError,
        SignatureVerificationError,
    ) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
