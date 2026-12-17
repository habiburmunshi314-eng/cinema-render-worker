import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("baseline", Path(__file__).resolve().parents[1] / "tools/v13_baseline.py")
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.repo / "engine.py").write_text("original\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD").strip()
        (self.repo / "test.txt").write_text("test\n")
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True, stderr=subprocess.DEVNULL)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")

    def report(self, allowed=("test.txt",)):
        return baseline.inspect(self.repo, self.base, allowed)

    def test_additive_pass(self):
        self.assertTrue(self.report()["pass"])

    def test_existing_change(self):
        (self.repo / "engine.py").write_text("changed\n")
        self.commit()
        self.assertEqual(self.report()["changed_existing"], 1)
        self.assertFalse(self.report()["pass"])

    def test_deleted_file(self):
        (self.repo / "engine.py").unlink()
        self.commit()
        self.assertFalse(self.report()["pass"])

    def test_unexpected_addition(self):
        (self.repo / "extra.txt").write_text("extra\n")
        self.commit()
        self.assertEqual(self.report()["unexpected_added"], 1)

    def test_missing_expected_file(self):
        self.assertEqual(self.report(("test.txt", "missing.txt"))["missing_expected"], 1)

    def test_dirty_tracked_file(self):
        (self.repo / "engine.py").write_text("uncommitted\n")
        self.assertTrue(self.report()["tracked_worktree_dirty"])
        self.assertFalse(self.report()["pass"])

    def test_invalid_sha(self):
        with self.assertRaises(ValueError):
            baseline.inspect(self.repo, "--help", [])


if __name__ == "__main__":
    unittest.main()
