import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReviewInstall(unittest.TestCase):
    def test_install_repeat_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)

            def install(*args):
                return subprocess.run(
                    [sys.executable, "scripts/install-skill-review.py", *args],
                    capture_output=True,
                    check=False,
                    env=dict(os.environ, HOME=tmp),
                )

            custom = home / ".config/opencode/AGENTS.md"
            custom.parent.mkdir(parents=True)
            custom.write_bytes(b"preserve me")
            binary = home / ".local/bin/skill-review"
            self.assertEqual(install().returncode, 0)
            self.assertFalse(binary.exists())
            self.assertEqual(install("--apply").returncode, 0)
            self.assertIn(b"0 planned", install().stdout)
            self.assertIn(b"Session review", custom.read_bytes())
            self.assertEqual(binary.stat().st_mode & 0o777, 0o700)
            subprocess.run([binary, "--help"], check=True, capture_output=True)
            self.assertEqual(install("--uninstall", "--apply").returncode, 0)
            self.assertFalse(binary.exists())
            self.assertEqual(custom.read_bytes(), b"preserve me")
            custom.unlink()
            custom.symlink_to(home / "elsewhere")
            self.assertNotEqual(install("--apply").returncode, 0)
            self.assertFalse(binary.exists())
