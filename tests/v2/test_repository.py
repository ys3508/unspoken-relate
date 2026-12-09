"""V2-04: no store, journal or access log is under version control."""
import subprocess
import unittest

import _support as S


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=S.ROOT, capture_output=True, text=True, check=False).stdout


class NoTrackedStores(unittest.TestCase):
    def test_no_store_files_are_tracked(self):
        tracked = git("ls-files").splitlines()
        bad = [f for f in tracked if f.endswith((".rl", ".db", ".journal", ".sqlite", ".lock", ".jsonl.log"))
               or (f.startswith("var/") and f != "var/.gitignore")]
        self.assertEqual(bad, [])

    def test_the_working_area_is_ignored(self):
        for name in ("var/main.rl", "var/main.journal", "var/access.jsonl", "var/branch/x.rl"):
            self.assertEqual(git("check-ignore", name).strip(), name)

    def test_v2_declares_only_the_pinned_store_dependency(self):
        text = (S.ROOT / "requirements-v2.txt").read_text(encoding="utf-8")
        deps = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
        self.assertEqual(deps, ["relate-db==1.6.0"])


if __name__ == "__main__":
    unittest.main()
