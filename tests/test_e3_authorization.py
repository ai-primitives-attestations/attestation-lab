#!/usr/bin/env python3
"""Check the E3 gate before any OIDC request is made."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "check-e3-authorization.sh"


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="attestation-e3-auth-")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.marker = root / "gh-called"
        gh = root / "gh"
        gh.write_text(
            '#!/bin/sh\n: > "$GH_MARKER"\nprintf "%s\\n" "$TAG_COMMIT"\n',
            encoding="utf-8",
        )
        gh.chmod(0o700)
        self.env = {
            "PATH": f"{root}{os.pathsep}{os.defpath}",
            "GITHUB_REPOSITORY": "ai-primitives-attestations/attestation-lab",
            "APPROVED_ACTOR": "sample-app[bot]",
            "ACTOR": "sample-app[bot]",
            "TRIGGERING_ACTOR": "sample-app[bot]",
            "PUBLIC_LOG_APPROVED": "true",
            "APPROVED_COMMIT": "a" * 40,
            "ROOT_SHA256": "b" * 64,
            "GITHUB_REF": "refs/tags/e3-v1.0.1",
            "GITHUB_REF_NAME": "e3-v1.0.1",
            "GITHUB_SHA": "a" * 40,
            "TAG_COMMIT": "a" * 40,
            "GH_MARKER": str(self.marker),
        }

    def run_guard(self, updates):
        return subprocess.run(
            ["bash", str(GUARD)], env=self.env | updates,
            capture_output=True, text=True, check=False,
        )

    def test_approved_app_and_tag_are_accepted(self):
        result = self.run_guard({})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.marker.exists())

    def test_invalid_inputs_fail_closed(self):
        cases = {
            "missing-actor": {"APPROVED_ACTOR": ""},
            "runner-debug": {"RUNNER_DEBUG": "1"},
            "wrong-actor": {"ACTOR": "other[bot]"},
            "wrong-triggering-actor": {"TRIGGERING_ACTOR": "other[bot]"},
            "no-consent": {"PUBLIC_LOG_APPROVED": "false"},
            "wrong-repository": {"GITHUB_REPOSITORY": "other/repository"},
            "bad-root": {"ROOT_SHA256": "bad"},
            "unapproved-tag": {"GITHUB_REF": "refs/tags/e3-v9.0.0"},
            "mismatched-tag-name": {"GITHUB_REF_NAME": "e3-v1.0.2"},
            "mismatched-workflow-commit": {"GITHUB_SHA": "b" * 40},
        }
        for label, updates in cases.items():
            with self.subTest(case=label):
                result = self.run_guard(updates)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr)
                self.assertFalse(self.marker.exists())

    def test_moved_tag_is_rejected(self):
        result = self.run_guard({"TAG_COMMIT": "b" * 40})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Tag commit differs", result.stderr)
        self.assertTrue(self.marker.exists())


if __name__ == "__main__":
    unittest.main()
