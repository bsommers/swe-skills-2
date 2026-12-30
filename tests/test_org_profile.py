"""Run the organization profile checker as documented, with simulated gh metadata."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/making-github-organization-pages"


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "profile/assets").mkdir(parents=True)
        self.banner = self.root / "profile/assets/banner.png"
        self.banner.write_bytes(b"fixture")
        self.template = (SKILL / "assets/profile.md").read_text()
        self.page = re.sub(r"{{\w+_URL}}", "https://example.org", self.template)
        self.page = re.sub(r"{{\w+}}", "Example", self.page)

    def run_check(
        self, page, audience="public", repo="Example/.github", visibility="PUBLIC"
    ):
        (self.root / "profile/README.md").write_text(page)
        return subprocess.run(
            [sys.executable, SKILL / "scripts/check_profile.py", "example", audience],
            input=json.dumps({"nameWithOwner": repo, "visibility": visibility}),
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    def test_audiences(self):
        self.assertEqual(self.run_check(self.page).returncode, 0)
        args = ("members", "Example/.github-private")
        self.assertEqual(self.run_check(self.page, *args, "PRIVATE").returncode, 0)
        self.assertNotEqual(self.run_check(self.page, *args, "INTERNAL").returncode, 0)
        self.assertNotEqual(self.run_check(self.page, "members").returncode, 0)
        self.assertNotEqual(
            self.run_check(self.page, repo="Other/.github").returncode, 0
        )

    def test_incomplete_or_unsafe_template(self):
        for extra in (
            "![](assets/banner.png)",
            "![logo](../logo.png)",
            "[go](http://example.org)",
            "[go](https://github.com/org/.github-private)",
            "<img src='bad'>",
            "[go](https://user:pass@example.org)",
            self.template,
        ):
            with self.subTest(extra=extra):
                self.assertNotEqual(self.run_check(self.page + extra).returncode, 0)
        self.banner.unlink()
        self.assertNotEqual(self.run_check(self.page).returncode, 0)
        self.banner.symlink_to(self.root / "profile/README.md")
        self.assertNotEqual(self.run_check(self.page).returncode, 0)
