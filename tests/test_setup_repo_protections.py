"""Offline unit tests for scripts/setup_repo_protections.sh using a stubbed gh CLI."""

import json
import os
import pathlib
import stat
import subprocess
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "skills" / "establishing-github-hygiene" / "scripts" / "setup_repo_protections.sh"
SHIM = REPO_ROOT / "scripts" / "setup_repo_protections.sh"

FAKE_GH = r"""#!/usr/bin/env bash
set -euo pipefail
LOG="${FAKE_GH_LOG:?}"
USER_FILE="${FAKE_GH_USER_FILE:?}"
RULESET_OUT="${FAKE_GH_RULESET_FILE:?}"
MODE="${FAKE_GH_RULESET_MODE:-ok}"

printf '%s\n' "$*" >> "$LOG"

case "${1:-}" in
  auth)
    case "${2:-}" in
      status) exit 0 ;;
      switch)
        shift 2
        [[ "${1:-}" == "--user" ]] && shift
        printf '%s' "${1:?}" > "$USER_FILE"
        exit 0
        ;;
    esac
    ;;
  repo)
    if [[ "${2:-}" == "edit" ]]; then
      exit 0
    fi
    ;;
  api)
    shift
    method="GET"
    endpoint=""
    read_stdin=0
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --method|-X) method="$2"; shift 2 ;;
        --jq|-H|-f|-F) shift 2 ;;
        --input) [[ "$2" == "-" ]] && read_stdin=1; shift 2 ;;
        *) [[ -z "$endpoint" ]] && endpoint="$1"; shift ;;
      esac
    done
    if [[ "$read_stdin" -eq 1 ]]; then
      cat > "$RULESET_OUT"
    fi
    case "$endpoint" in
      user)
        cat "$USER_FILE"
        exit 0
        ;;
      repos/*/*/rulesets)
        if [[ "$method" == "GET" ]]; then
          echo "[]"
          exit 0
        fi
        case "$MODE" in
          ok)
            echo '{"id": 42}'
            exit 0
            ;;
          403)
            echo '{"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.","status":"403"}' >&2
            exit 1
            ;;
          500)
            echo '{"message":"Internal Server Error","status":"500"}' >&2
            exit 1
            ;;
        esac
        ;;
      repos/*/vulnerability-alerts)
        exit 0
        ;;
      repos/*/*)
        if [[ "$method" == "GET" ]]; then
          echo '{"name":"demo","default_branch":"main","private":true,"visibility":"private"}'
          exit 0
        fi
        exit 0
        ;;
    esac
    ;;
esac
exit 0
"""


class SetupRepoProtectionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.t = pathlib.Path(self.tmp.name)
        self.bin_dir = self.t / "bin"
        self.bin_dir.mkdir()
        self.gh_path = self.bin_dir / "gh"
        self.gh_path.write_text(FAKE_GH, encoding="utf-8")
        self.gh_path.chmod(self.gh_path.stat().st_mode | stat.S_IEXEC)
        self.log_file = self.t / "gh.log"
        self.user_file = self.t / "user.txt"
        self.ruleset_file = self.t / "ruleset.json"
        self.log_file.write_text("", encoding="utf-8")
        self.user_file.write_text("origacct", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, args: list[str], mode: str = "ok") -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PATH"] = f"{self.bin_dir}:{env['PATH']}"
        env["FAKE_GH_LOG"] = str(self.log_file)
        env["FAKE_GH_USER_FILE"] = str(self.user_file)
        env["FAKE_GH_RULESET_FILE"] = str(self.ruleset_file)
        env["FAKE_GH_RULESET_MODE"] = mode
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_help_documents_new_flags(self) -> None:
        res = self.run_script(["--help"])
        self.assertEqual(res.returncode, 0, res.stderr)
        for flag in ("--gh-user", "--check", "--squash-only", "--vulnerability-alerts"):
            self.assertIn(flag, res.stdout)

    def test_dry_run_renders_status_checks_without_mutating_calls(self) -> None:
        res = self.run_script(
            [
                "--repo",
                "owner/demo",
                "--approvals",
                "0",
                "--signed-commits",
                "false",
                "--check",
                "lint-and-test",
                "--squash-only",
                "--dry-run",
            ]
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        start = res.stdout.find("{\n")
        end = res.stdout.rfind("\n}")
        self.assertNotEqual(start, -1, res.stdout)
        self.assertNotEqual(end, -1, res.stdout)
        payload = json.loads(res.stdout[start : end + 2])
        rules = {r["type"]: r for r in payload["rules"]}
        self.assertEqual(rules["pull_request"]["parameters"]["required_approving_review_count"], 0)
        self.assertEqual(
            rules["required_status_checks"]["parameters"]["required_status_checks"],
            [{"context": "lint-and-test"}],
        )
        self.assertNotIn("required_signatures", rules)
        log = self.log_file.read_text(encoding="utf-8")
        self.assertNotIn("repo edit", log)
        self.assertNotIn("POST", log)
        self.assertNotIn("PUT", log)

    def test_apply_runs_repo_edit_alerts_and_ruleset(self) -> None:
        res = self.run_script(
            [
                "--repo",
                "owner/demo",
                "--approvals",
                "0",
                "--signed-commits",
                "false",
                "--check",
                "lint-and-test",
                "--squash-only",
            ]
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        log = self.log_file.read_text(encoding="utf-8")
        self.assertIn(
            "repo edit owner/demo --delete-branch-on-merge --enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false",
            log,
        )
        self.assertIn("api --method PUT repos/owner/demo/vulnerability-alerts", log)
        self.assertIn("api --method POST repos/owner/demo/rulesets", log)
        payload = json.loads(self.ruleset_file.read_text(encoding="utf-8"))
        self.assertIn("required_status_checks", [r["type"] for r in payload["rules"]])

    def test_gh_user_switches_and_restores_on_success_and_failure(self) -> None:
        res_ok = self.run_script(["--gh-user", "targetacct", "--repo", "owner/demo"], mode="ok")
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
        self.assertEqual(self.user_file.read_text(encoding="utf-8"), "origacct")
        log_ok = self.log_file.read_text(encoding="utf-8")
        self.assertIn("auth switch --user targetacct", log_ok)
        self.assertIn("auth switch --user origacct", log_ok)

        self.log_file.write_text("", encoding="utf-8")
        res_err = self.run_script(["--gh-user", "targetacct", "--repo", "owner/demo"], mode="500")
        self.assertNotEqual(res_err.returncode, 0)
        self.assertEqual(self.user_file.read_text(encoding="utf-8"), "origacct")
        log_err = self.log_file.read_text(encoding="utf-8")
        self.assertIn("auth switch --user origacct", log_err)

    def test_private_free_tier_403_exits_cleanly_after_repo_settings(self) -> None:
        res = self.run_script(
            ["--repo", "owner/demo", "--approvals", "0", "--check", "lint-and-test", "--squash-only"],
            mode="403",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("GitHub Pro", res.stdout)
        self.assertIn("--repo owner/demo", res.stdout)
        log = self.log_file.read_text(encoding="utf-8")
        self.assertIn("repo edit owner/demo", log)
        self.assertIn("vulnerability-alerts", log)


if __name__ == "__main__":
    unittest.main()
