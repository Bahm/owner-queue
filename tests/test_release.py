import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import version_bump  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull}


class VersionBump(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, self.old)
        self.git("init", "-q", "-b", "main")
        self.git("config", "commit.gpgsign", "false")
        self.write("README.md", "hi")
        self.write("skills/owner-queue/SKILL.md", "one")
        self.manifest("2.30.1")
        self.base = self.commit("first")

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True, env=ENV).stdout.strip()

    def write(self, path, text):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text)

    def manifest(self, v):
        self.write(".claude-plugin/plugin.json", json.dumps({"name": "owner-queue", "version": v}))

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def test_a_shipped_change_without_a_new_version_fails(self):
        self.write("skills/owner-queue/SKILL.md", "two")
        self.commit("change")
        ok, msg = version_bump.check(self.base)
        self.assertFalse(ok)
        self.assertIn("still 2.30.1", msg)
        self.assertIn("skills/owner-queue/SKILL.md", msg)

    def test_a_shipped_change_with_a_new_version_passes(self):
        self.write("skills/owner-queue/SKILL.md", "two")
        self.manifest("2.31.0")
        self.commit("2.31.0")
        self.assertEqual(version_bump.check(self.base), (True, "Shipped files changed and the version went from 2.30.1 to 2.31.0."))

    def test_a_lower_version_fails(self):
        self.write("hooks/hooks.json", "{}")
        self.manifest("2.9.0")
        self.commit("down")
        ok, msg = version_bump.check(self.base)
        self.assertFalse(ok)
        self.assertIn("not above 2.30.1", msg)

    def test_tests_and_readme_need_no_new_version(self):
        self.write("README.md", "changed")
        self.write("tests/test_x.py", "pass")
        self.write(".github/workflows/tests.yml", "on: push")
        self.commit("docs")
        self.assertTrue(version_bump.check(self.base)[0])

    def test_a_new_branch_or_force_push_compares_with_the_parent(self):
        self.write("skills/owner-queue/SKILL.md", "two")
        self.commit("change")
        for base in ("", "0" * 40, "1234567" * 5 + "12345"):
            ok, msg = version_bump.check(base)
            self.assertFalse(ok, base)

    def test_the_first_commit_has_nothing_to_compare(self):
        self.assertEqual(version_bump.check("0" * 40, self.base)[0], True)


class Workflow(unittest.TestCase):
    def test_every_push_runs_the_version_check_and_the_tests(self):
        wf = (HERE.parent / ".github/workflows/tests.yml").read_text()
        self.assertIn("push:", wf)
        self.assertIn("pull_request:", wf)
        self.assertIn("tests/version_bump.py", wf)
        self.assertIn("unittest discover -s tests", wf)
        # Third-party actions are pinned to a commit, so a moved tag can't change what runs.
        for line in wf.splitlines():
            if "uses:" in line:
                self.assertRegex(line, r"uses: [\w.-]+/[\w.-]+@[0-9a-f]{40}\b", line)


if __name__ == "__main__":
    unittest.main()
