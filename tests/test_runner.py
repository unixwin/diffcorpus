import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone


ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")


@unittest.skipUnless(BASH, "requires bash")
class RunnerMetadata(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copy(ROOT / "runner.py", self.root)
        (self.root / "cases").mkdir()
        shutil.copy(ROOT / "cases/arith.py", self.root / "cases")
        self.binary = self.root / "release" / "bash"
        self.binary.parent.mkdir()
        shutil.copy(BASH, self.binary)

    def cli(self, *args, status=0):
        env = dict(os.environ, RUBASH=str(self.binary), NIUBASH=str(self.binary))
        result = subprocess.run(
            [sys.executable, "runner.py", "--gnu", BASH, "--only", "ar01", *args],
            cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)

    def test_legacy_default_does_not_infer_from_path(self):
        before = datetime.now(timezone.utc).replace(microsecond=0)
        self.cli()
        data = json.loads((self.root / "results.json").read_text())
        self.assertEqual(data["target"], "rubash")
        self.assertEqual(data["rubash"], str(self.binary))
        self.assertEqual(data["pass"], 1)
        self.assertEqual(data["results"][0]["id"], "ar01")
        for key in ("profile", "profile_source", "commit_sha", "commit_sha_source"):
            self.assertEqual(data[key], "unknown")
        start = datetime.fromisoformat(data["run_date_utc"])
        self.assertEqual(start.utcoffset(), timedelta(0))
        self.assertLessEqual(before, start)
        self.assertLessEqual(start, datetime.now(timezone.utc))

    def test_reported_build_is_unverified(self):
        sha = "ab" * 20
        self.cli("--target", "gnu", "--profile", "debug", "--commit-sha", sha)
        data = json.loads((self.root / "results-gnu.json").read_text())
        self.assertEqual(data["target"], "gnu")
        self.assertEqual(data["profile"], "debug")
        self.assertEqual(data["commit_sha"], sha)
        self.assertEqual(data["profile_source"], "user-provided")
        self.assertEqual(data["commit_sha_source"], "user-provided")

    def test_sha_only(self):
        self.cli("--target", "niubash", "--out", "run.json", "--commit-sha", "c" * 64)
        data = json.loads((self.root / "run.json").read_text())
        self.assertEqual(data["target"], "niubash")
        self.assertEqual(data["profile_source"], "unknown")
        self.assertEqual(data["commit_sha_source"], "user-provided")

    def test_unknown_options_and_legacy_target_fallback(self):
        self.cli("--target", "other", "--target", "gnu", "--future", "value",
                 "--prof", "ignored", "--help", "--profile", "release")
        data = json.loads((self.root / "results-rubash.json").read_text())
        self.assertEqual(data["target"], "rubash")
        self.assertEqual(data["rubash"], str(self.binary))
        self.assertEqual(data["profile"], "release")

    def test_invalid_metadata_preserves_output(self):
        path = self.root / "results.json"
        path.write_text("original")
        for args in (("--profile", "fast"), ("--commit-sha", "123"),
                     ("--commit-sha", "z" * 40), ("--profile",),
                     ("--commit-sha",), ("--profile=bad",), ("--commit-sha=",)):
            with self.subTest(args=args):
                self.cli(*args, status=2)
                self.assertEqual(path.read_text(), "original")
