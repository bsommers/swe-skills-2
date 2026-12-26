#!/usr/bin/env python3
"""Tests for the /eng shortcut table checked by scripts/lint-skills.py. Stdlib only: python3 -m unittest discover tests"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def lint_with_eng_edit(edit):
    """Copy skills/ and the linter to a temp tree, apply edit(text) to the eng skill, and lint that tree."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(ROOT / "skills", tmp / "skills")
        (tmp / "scripts").mkdir()
        shutil.copy(ROOT / "scripts" / "lint-skills.py", tmp / "scripts" / "lint-skills.py")
        eng = tmp / "skills" / "eng" / "SKILL.md"
        eng.write_text(edit(eng.read_text(encoding="utf-8")), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(tmp / "scripts" / "lint-skills.py")], capture_output=True, text=True
        )


class TestSweShortcuts(unittest.TestCase):
    def test_repo_shortcuts_are_clean(self):
        proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "lint-skills.py")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_unknown_target_is_an_error(self):
        proc = lint_with_eng_edit(lambda t: t.replace("| `pr` | `writing-pull-requests` |", "| `pr` | `writing-pull-request` |"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("targets unknown skill `writing-pull-request`", proc.stdout)

    def test_shortcut_shadowing_a_skill_name_is_an_error(self):
        proc = lint_with_eng_edit(lambda t: t.replace("| `pr` |", "| `pr`, `right-sizing-process` |"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("shortcut `right-sizing-process` shadows a skill name", proc.stdout)

    def test_duplicate_shortcut_is_an_error(self):
        proc = lint_with_eng_edit(lambda t: t.replace("| `pr` |", "| `pr`, `review` |"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("shortcut `review` is defined twice", proc.stdout)

    def test_getting_started_skill_command_and_core_profile(self):
        for rel in (
            "skills/getting-started/SKILL.md",
            "skills/getting-started/references/getting-started-doc-contract.md",
            "skills/getting-started/references/prompt.md",
            "templates/commands/getting-started.md",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing {rel}")
        eng_text = (ROOT / "skills/eng/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("| `start`, `quickstart`, `setup` | `getting-started` |", eng_text)
        with tempfile.TemporaryDirectory() as home:
            proc = subprocess.run(
                ["bash", str(ROOT / "scripts/install.sh"), "--profile", "core", "--dry-run", "--agents"],
                capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("getting-started", proc.stdout)

    def test_curating_github_repos_skill_shortcuts_and_build_profile(self):
        for rel in (
            "skills/curating-github-repos/SKILL.md",
            "skills/curating-github-repos/references/topology-and-curation-guide.md",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing {rel}")
        eng_text = (ROOT / "skills/eng/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("| `curate`, `repo-split`, `monorepo` | `curating-github-repos` |", eng_text)
        with tempfile.TemporaryDirectory() as home:
            proc = subprocess.run(
                ["bash", str(ROOT / "scripts/install.sh"), "--profile", "build", "--dry-run", "--agents"],
                capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("curating-github-repos", proc.stdout)

    def test_preparing_full_releases_skill_shortcuts_and_ship_profile(self):
        for rel in (
            "skills/preparing-full-releases/SKILL.md",
            "skills/preparing-full-releases/references/workstream-prompts.md",
            "skills/preparing-full-releases/references/sensitivity-audit-checklist.md",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing {rel}")
        eng_text = (ROOT / "skills/eng/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("| `prep-release`, `full-release` | `preparing-full-releases` |", eng_text)
        with tempfile.TemporaryDirectory() as home:
            proc = subprocess.run(
                ["bash", str(ROOT / "scripts/install.sh"), "--profile", "ship", "--dry-run", "--agents"],
                capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("preparing-full-releases", proc.stdout)

    def test_review_and_qa_swarm_skills_shortcuts_and_review_profile(self):
        skills = {
            "running-review-and-qa-swarms": "| `swarm` | `running-review-and-qa-swarms` |",
            "coordinating-agent-swarms": "| `coordinate` | `coordinating-agent-swarms` |",
            "writing-adversarial-qa-tests": "| `breakit`, `qa` | `writing-adversarial-qa-tests` |",
            "gating-performance-regressions": "| `perf` | `gating-performance-regressions` |",
        }
        for rel in (
            "skills/running-review-and-qa-swarms/references/shared-brief.md",
            "skills/running-review-and-qa-swarms/references/role-prompts.md",
            "skills/running-multi-lens-audits/references/adversarial-lenses.md",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing {rel}")
        eng_text = (ROOT / "skills/eng/SKILL.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as home:
            proc = subprocess.run(
                ["bash", str(ROOT / "scripts/install.sh"), "--profile", "review", "--dry-run", "--agents"],
                capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name, shortcut_row in skills.items():
            self.assertTrue((ROOT / "skills" / name / "SKILL.md").is_file(), f"Missing skill {name}")
            self.assertIn(shortcut_row, eng_text)
            self.assertIn(name, proc.stdout)


if __name__ == "__main__":
    unittest.main()
