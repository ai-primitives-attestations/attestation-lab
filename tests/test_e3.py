#!/usr/bin/env python3
"""Check E3's fail-closed provenance and extraction orchestration."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import e0
import e3


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="attestation-e3-")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.gh = root / "gh"
        self.gh.write_bytes(b"test executable")
        self.trust = root / "trusted-root.jsonl"
        self.trust.write_text("test root", encoding="utf-8")
        self.bundle = root / "bundle.jsonl"
        self.bundle.write_text("{}\n", encoding="utf-8")
        self.package = root / "package"
        e0.build(ROOT / "fixtures" / "collection", self.package)
        self.destination = root / "installed"
        self.commit = "a" * 40
        self.ref = "refs/tags/e3-v1.0.1"
        self.verified = {
            "verificationResult": {
                "signature": {"certificate": {"sourceRepositoryIdentifier": e3.REPOSITORY_ID}},
                "statement": {"_type": e3.STATEMENT, "predicateType": e3.PREDICATE},
            }
        }
        self.pin = patch.object(e3, "GH_SHA256", e3.file_sha256(self.gh))
        self.pin.start()
        self.addCleanup(self.pin.stop)

    def invoke(self, root_sha256=None):
        e3.verify(
            self.gh, self.trust, root_sha256 or e3.file_sha256(self.trust),
            self.bundle, self.package / e0.ARCHIVE_NAME,
            self.package / e0.INVENTORY_NAME, self.commit, self.ref, self.destination,
        )

    def success(self):
        return subprocess.CompletedProcess([], 0, json.dumps([self.verified]), "")

    @patch("e3.subprocess.run")
    def test_both_subjects_are_verified_before_extraction(self, run):
        run.return_value = self.success()
        self.invoke()
        self.assertTrue(self.destination.is_dir())
        self.assertEqual(run.call_count, 2)
        for index, artifact in enumerate((e0.ARCHIVE_NAME, e0.INVENTORY_NAME)):
            args = run.call_args_list[index].args[0]
            self.assertEqual(Path(args[3]).name, artifact)
            for flag, value in (
                ("--repo", e3.REPOSITORY),
                ("--signer-workflow", e3.SIGNER_WORKFLOW),
                ("--signer-digest", self.commit),
                ("--source-digest", self.commit),
                ("--source-ref", self.ref),
                ("--predicate-type", e3.PREDICATE),
                ("--cert-oidc-issuer", e3.ISSUER),
            ):
                self.assertEqual(args[args.index(flag) + 1], value)
            self.assertIn("--deny-self-hosted-runners", args)
            self.assertNotIn("GH_TOKEN", run.call_args_list[index].kwargs["env"])

    @patch("e3.subprocess.run")
    def test_rejects_inventory_attestation_before_install(self, run):
        run.side_effect = [
            self.success(),
            subprocess.CompletedProcess([], 1, "", "invalid evidence"),
        ]
        with self.assertRaisesRegex(ValueError, "attestation verification failed"):
            self.invoke()
        self.assertFalse(self.destination.exists())

    @patch("e3.subprocess.run")
    def test_rejects_verified_wrong_repository_id(self, run):
        self.verified["verificationResult"]["signature"]["certificate"]["sourceRepositoryIdentifier"] = "0"
        run.return_value = self.success()
        with self.assertRaisesRegex(ValueError, "unexpected repository ID"):
            self.invoke()
        self.assertFalse(self.destination.exists())

    @patch("e3.subprocess.run")
    def test_rejects_untrusted_root_before_verification(self, run):
        with self.assertRaisesRegex(ValueError, "trust-root fingerprint mismatch"):
            self.invoke(root_sha256="0" * 64)
        run.assert_not_called()
        self.assertFalse(self.destination.exists())

    @patch("e3.subprocess.run")
    def test_relative_cli_path_executes_the_pinned_file(self, run):
        run.return_value = self.success()
        original = Path.cwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.gh.parent)
        self.gh = Path(self.gh.name)
        self.invoke()
        self.assertTrue(Path(run.call_args_list[0].args[0][0]).is_absolute())


if __name__ == "__main__":
    unittest.main()
