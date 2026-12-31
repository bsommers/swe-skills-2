"""Tests for skills/preparing-repos-for-agents/scripts/repo_starter.py."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills/preparing-repos-for-agents/scripts/repo_starter.py"
VERIFY = ".claude/skills/verify/SKILL.md"
DOCS = ["docs/PRODUCT.md", "docs/DESIGN.md", "docs/SECURITY.md"]


class RepoStarterTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "demo"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())
        return p

    def text(self, rel):
        return (self.root / rel).read_bytes().decode()

    def run_it(self, *args, code=0):
        r = subprocess.run([sys.executable, str(SCRIPT), args[0], str(self.root), *args[1:]], capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def files(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(self.root).parts}

    def fill(self):
        for rel in [VERIFY, *DOCS]:
            p = self.root / rel
            if p.exists():
                p.write_text(p.read_text().replace("FILL-IN", "Done"))

    def test_empty_repo_gets_docs_now_and_verify_once_there_is_code(self):
        self.assertIn(f"skip: {VERIFY}", self.run_it("init"))
        self.assertFalse((self.root / VERIFY).exists())
        self.assertNotIn("verify", self.text("CLAUDE.md"))
        self.fill()
        self.assertIn("note: " + VERIFY, self.run_it("check"))
        self.put("Cargo.toml", "[package]\n")
        self.run_it("init")
        self.assertIn("cargo test", self.text(VERIFY))
        self.assertIn("`verify` skill", self.text("CLAUDE.md"))
        self.assertEqual(1, self.text("CLAUDE.md").count("## Checking and deciding"))
        self.assertEqual(1, self.text("CLAUDE.md").count("(docs/PRODUCT.md)"))
        self.fill()
        self.assertIn("PASS", self.run_it("check"))

    def test_second_run_changes_nothing(self):
        self.put("go.mod", "module x\n")
        self.put(".gitignore", ".claude/\n")
        self.run_it("init")
        before = self.files()
        self.run_it("init")
        self.assertEqual(before, self.files())

    def test_dry_run_writes_nothing(self):
        self.put("go.mod", "module x\n")
        before = self.files()
        self.assertIn("would create", self.run_it("init", "--dry-run"))
        self.assertEqual(before, self.files())

    def test_existing_files_are_kept_whatever_their_case(self):
        self.put("docs/design.md", "mine\n")
        self.run_it("init")
        self.assertEqual("mine\n", self.text("docs/design.md"))
        self.assertNotIn("DESIGN.md", [p.name for p in (self.root / "docs").iterdir()])
        self.assertIn("(docs/design.md)", self.text("CLAUDE.md"))

    def test_links_go_to_agents_md_when_it_is_the_real_file(self):
        self.put("AGENTS.md", "# Rules\n\nKeep me.\n")
        self.run_it("init")
        self.assertTrue(self.text("AGENTS.md").startswith("# Rules\n\nKeep me.\n"))
        self.assertIn("docs/PRODUCT.md", self.text("AGENTS.md"))
        self.assertEqual("@AGENTS.md\n", self.text("CLAUDE.md"))

    def test_links_go_to_claude_md_when_it_stands_alone(self):
        self.put("AGENTS.md", "other tools\n")
        self.put("CLAUDE.md", "# Mine\n")
        self.run_it("init")
        self.assertIn("docs/PRODUCT.md", self.text("CLAUDE.md"))
        self.assertEqual("other tools\n", self.text("AGENTS.md"))

    def test_ignored_claude_directory_is_narrowed(self):
        self.put("go.mod", "module x\n")
        for rule in (".claude/", ".claude", "/.claude/", ".claude/*"):
            with self.subTest(rule=rule):
                self.put(".gitignore", f"a\n{rule}\nb\n")
                self.run_it("init", "--only", "verify")
                git = ["git", "-C", str(self.root), "check-ignore", "-q", "--no-index"]
                self.assertEqual(1, subprocess.run([*git, VERIFY]).returncode)
                self.assertEqual(0, subprocess.run([*git, ".claude/settings.local.json"]).returncode)

    def test_other_ignore_rules_are_reported_not_edited(self):
        self.put("go.mod", "module x\n")
        self.put(".gitignore", "**/skills/\n")
        self.assertIn("warning: git ignores", self.run_it("init"))
        self.assertEqual("**/skills/\n", self.text(".gitignore"))
        self.fill()
        self.assertIn("ignored by git", self.run_it("check", code=1))

    def test_own_gate_wins_over_toolchain_defaults(self):
        self.put("package.json", '{"scripts": {"test": "x"}}')
        self.put("Makefile", "test := no\nverify: a\n\tx\nlint:\n\tx\n")
        self.run_it("init")
        gate = re.search(r"```bash\n(.*?)```", self.text(VERIFY), re.S).group(1)
        self.assertEqual("make verify\nmake lint\n", gate)

    def test_points_at_ci_workflows(self):
        self.put("go.mod", "module x\n")
        self.put(".github/workflows/ci.yml", "on: push\n")
        self.assertIn("read for more checks: .github/workflows/ci.yml", self.run_it("init"))

    def test_suggested_unittest_command_finds_the_tests(self):
        self.put("pyproject.toml", "[project]\n")
        self.put("tests/test_a.py", "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n")
        self.run_it("init")
        cmd = re.search(r"python3 (-m unittest.*)", self.text(VERIFY)).group(1).split()
        r = subprocess.run([sys.executable, *cmd], cwd=self.root, capture_output=True, text=True)
        self.assertIn("Ran 1 test", r.stderr)

    def test_broken_package_json_does_not_stop_it(self):
        self.put("package.json", "{")
        self.assertIn("skip:", self.run_it("init"))

    def test_crlf_agent_file_stays_crlf(self):
        self.put("CLAUDE.md", "# A\r\n\r\nB\r\n")
        self.run_it("init")
        self.assertNotRegex(self.text("CLAUDE.md"), r"(?<!\r)\n")

    def test_never_writes_through_a_link_that_leaves_the_repo(self):
        outside = self.root.parent / "outside.md"
        outside.write_text("safe\n")
        (self.root / "CLAUDE.md").symlink_to(outside)
        self.assertIn("outside the repository", self.run_it("init", code=2))
        self.assertEqual("safe\n", outside.read_text())

    def test_check_reports_each_kind_of_gap(self):
        self.put("go.mod", "module x\n")
        self.assertIn("missing", self.run_it("check", code=1))
        self.run_it("init")
        self.assertIn("unfinished", self.run_it("check", code=1))
        self.fill()
        out = self.run_it("check")
        self.assertIn("note: docs/PRODUCT.md: owner review pending", out)
        page = self.put("docs/PRODUCT.md", "[gone](nope.md) [ok](DESIGN.md#x) [web](https://example.com)\n")
        out = self.run_it("check", code=1)
        self.assertIn("broken link: nope.md", out)
        self.assertEqual(1, out.count("broken link"))
        page.write_text("fine\n")
        self.put("CLAUDE.md", "# nothing linked\n")
        out = self.run_it("check", code=1)
        self.assertIn("does not link docs/PRODUCT.md", out)
        self.assertIn("does not mention the verify skill", out)

    def test_only_verify_leaves_docs_alone(self):
        self.put("go.mod", "module x\n")
        self.run_it("init", "--only", "verify")
        self.assertFalse((self.root / "docs").exists())
        self.fill()
        self.run_it("check", "--only", "verify")

    def test_missing_repo_is_an_error(self):
        self.root = self.root / "nope"
        self.assertIn("not a directory", self.run_it("init", code=2))


if __name__ == "__main__":
    unittest.main()
