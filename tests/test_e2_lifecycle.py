#!/usr/bin/env python3
"""Check bounded cleanup of the isolated E2 test services."""

import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("e2_local_smoke", ROOT / "e2-local-smoke.py")
if spec is None or spec.loader is None:
    raise RuntimeError("could not load E2 service lifecycle")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


class ServiceCleanupTests(unittest.TestCase):
    def test_running_service_stops_and_cleanup_is_idempotent(self):
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(self.cleanup_process, process)
        self.assertEqual(smoke.stop_services([("test", process)], timeout=2), [])
        self.assertIsNotNone(process.poll())
        self.assertEqual(smoke.stop_services([("test", process)], timeout=2), [])

    def test_unresponsive_service_is_forcibly_stopped(self):
        process = subprocess.Popen(
            [sys.executable, "-c",
             "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"],
            stdout=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.cleanup_process, process)
        self.assertIsNotNone(process.stdout)
        self.assertEqual(process.stdout.readline().strip(), "ready")
        process.stdout.close()
        self.assertEqual(smoke.stop_services([("test", process)], timeout=0.1), ["test"])
        self.assertIsNotNone(process.poll())

    @staticmethod
    def cleanup_process(process):
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
