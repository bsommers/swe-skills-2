#!/usr/bin/env python3
"""Tests for scripts/repo-index.py (stdlib only)."""

from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "capturing-reusable-tooling" / "scripts" / "repo-index.py"
SHIM = ROOT / "scripts" / "repo-index.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("repo_index", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestRepoIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_defaults_file_has_owner_and_src_root(self):
        data = json.loads((ROOT / "docs" / "repo-index.defaults.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("host"), "github.com")
        self.assertTrue(data.get("owner"))
        self.assertEqual(data.get("src_root"), "~/src")

    def test_resolve_config_prefers_env_over_defaults(self):
        env = {
            "SWE_REPO_INDEX_OWNER": "example-org",
            "SWE_SRC_ROOT": "/tmp/example-src",
            "SWE_REPO_INDEX_HOST": "github.com",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch.object(self.mod, "_gh_login", return_value="ignored-user"):
                with mock.patch.object(
                    self.mod, "USER_CONFIG_PATH", Path("/nonexistent/swe-skills/repo-index.json")
                ):
                    cfg = self.mod.resolve_config()
        self.assertEqual(cfg["owner"], "example-org")
        self.assertEqual(cfg["src_root"], "/tmp/example-src")
        self.assertEqual(cfg["sources"]["owner"], "env")
        self.assertEqual(cfg["sources"]["src_root"], "env")

    def test_cli_owner_beats_env(self):
        with mock.patch.dict(os.environ, {"SWE_REPO_INDEX_OWNER": "env-owner"}, clear=False):
            with mock.patch.object(self.mod, "_gh_login", return_value=None):
                cfg = self.mod.resolve_config(owner="cli-owner")
        self.assertEqual(cfg["owner"], "cli-owner")
        self.assertEqual(cfg["sources"]["owner"], "cli")

    def test_match_requires_all_tokens(self):
        self.assertTrue(self.mod._match("sbom cyclonedx", "producing-sboms", "CycloneDX helper"))
        self.assertFalse(self.mod._match("sbom cyclonedx", "producing-sboms", "SPDX only"))

    def test_list_local_checkouts_shallow_and_nested(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "alpha"
            a.mkdir()
            (a / ".git").mkdir()
            nested = root / "tools" / "beta"
            nested.mkdir(parents=True)
            (nested / ".git").mkdir()
            (root / "not-a-repo").mkdir()
            found = self.mod.list_local_checkouts(root)
            names = {c["name"] for c in found}
            self.assertEqual(names, {"alpha", "beta"})

    def test_config_command_json(self):
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"SWE_REPO_INDEX_OWNER": "json-owner"}, clear=False):
            with mock.patch.object(self.mod, "_gh_login", return_value=None):
                with redirect_stdout(buf):
                    rc = self.mod.main(["--json", "config"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["owner"], "json-owner")


if __name__ == "__main__":
    unittest.main()
