#!/usr/bin/env python3
"""Tests for scripts/hooks/context_guard.py. Stdlib only: python3 -m unittest discover tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUARD = ROOT / "scripts" / "hooks" / "context_guard.py"


def transcript(path, used_tokens, sidechain_after=0):
    """A transcript whose last main-thread assistant turn holds `used_tokens`."""
    recs = [
        {"type": "user", "message": {"role": "user", "content": "hi"}},
        {"type": "assistant", "message": {"usage": {
            "input_tokens": 2,
            "cache_creation_input_tokens": 100,
            "cache_read_input_tokens": used_tokens - 102 - 50,
            "output_tokens": 50,
        }}},
    ]
    for _ in range(sidechain_after):
        recs.append({"type": "assistant", "isSidechain": True, "message": {"usage": {"input_tokens": 999999}}})
    path.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    return path


class GuardCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state = self.dir / "state"
        self.addCleanup(self.tmp.cleanup)

    def run_guard(self, cmd, payload, **env):
        e = dict(os.environ)
        e.pop("SWE_SKILLS_CHECKPOINT_GLOBS", None)
        for k in ("CURSOR_AGENT", "CURSOR_TRACE_ID", "SWE_HARNESS",
                  "GROK_BUILD", "GROK_AGENT", "GROK_SESSION_ID", "GROK_WORKSPACE_ROOT", "GROK_HOOK_EVENT"):
            e.pop(k, None)
        e["SWE_SKILLS_CONTEXT_GUARD_STATE_DIR"] = str(self.state)
        e["SWE_SKILLS_CONTEXT_LIMIT"] = "200000"
        e.update({k: str(v) for k, v in env.items()})
        return subprocess.run(
            [sys.executable, str(GUARD), cmd], input=json.dumps(payload),
            capture_output=True, text=True, env=e,
        )

    def context(self, used_tokens):
        return transcript(self.dir / "t.jsonl", used_tokens)

    def checkpoint(self, age_seconds=0, body="# Checkpoint\nnext: pytest -q\n"):
        d = self.dir / "docs" / "plans"
        d.mkdir(parents=True, exist_ok=True)
        f = d / "checkpoint.md"
        f.write_text(body, encoding="utf-8")
        if age_seconds:
            old = time.time() - age_seconds
            os.utime(f, (old, old))
        return f

    # ---------------------------------------------------------------- nudge

    def test_nudge_silent_below_threshold(self):
        r = self.run_guard("nudge", {"session_id": "s", "transcript_path": str(self.context(60000)),
                                     "cwd": str(self.dir)})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "")

    def test_nudge_fires_above_threshold(self):
        r = self.run_guard("nudge", {"session_id": "s", "transcript_path": str(self.context(150000)),
                                     "cwd": str(self.dir)})
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "UserPromptSubmit")
        self.assertIn("compacting-context-safely", out["additionalContext"])
        self.assertIn("75%", out["additionalContext"])
        self.assertIn("No recent checkpoint", out["additionalContext"])

    def test_nudge_mentions_existing_checkpoint(self):
        self.checkpoint()
        r = self.run_guard("nudge", {"session_id": "s", "transcript_path": str(self.context(150000)),
                                     "cwd": str(self.dir)})
        self.assertIn("update it rather than starting a new one", json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_nudge_throttled_until_next_step(self):
        payload = {"session_id": "s", "transcript_path": str(self.context(150000)), "cwd": str(self.dir)}
        self.assertTrue(self.run_guard("nudge", payload).stdout.strip())
        self.assertEqual(self.run_guard("nudge", payload).stdout.strip(), "", "second nudge at same level")
        payload["transcript_path"] = str(transcript(self.dir / "t2.jsonl", 172000))
        self.assertTrue(self.run_guard("nudge", payload).stdout.strip(), "re-nudges after +10%")

    def test_nudge_ignores_subagent_usage(self):
        t = transcript(self.dir / "t3.jsonl", 60000, sidechain_after=2)
        r = self.run_guard("nudge", {"session_id": "s", "transcript_path": str(t), "cwd": str(self.dir)})
        self.assertEqual(r.stdout.strip(), "")

    def test_nudge_fires_on_idle_cold_cache_resume(self):
        t = self.context(50000)  # 25% of 200k (below 70% pct threshold, above 30k token threshold)
        old = time.time() - 45 * 60  # 45 minutes ago
        os.utime(t, (old, old))
        payload = {"session_id": "s_idle", "transcript_path": str(t), "cwd": str(self.dir)}
        r1 = self.run_guard("nudge", payload)
        self.assertEqual(r1.returncode, 0)
        ctx = json.loads(r1.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Session resumed after 45 min idle", ctx)
        self.assertIn("12.5x", ctx)
        # Throttled on same turn timestamp
        r2 = self.run_guard("nudge", payload)
        self.assertEqual(r2.stdout.strip(), "")

    def test_preinvocation_fires_on_idle_resume(self):
        t = self.dir / "agy_idle.jsonl"
        t.write_text("x" * 120000, encoding="utf-8")
        old = time.time() - 45 * 60
        os.utime(t, (old, old))
        payload = {"conversationId": "c_idle", "initialNumSteps": 20, "transcriptPath": str(t), "cwd": str(self.dir)}
        r1 = self.run_guard("preinvocation", payload)
        self.assertEqual(r1.returncode, 0)
        msg = json.loads(r1.stdout)["injectSteps"][0]["ephemeralMessage"]
        self.assertIn("45 min idle", msg)
        # Throttled on same mtime
        r2 = self.run_guard("preinvocation", payload)
        self.assertEqual(json.loads(r2.stdout), {})

    # -------------------------------------------------------- preinvocation

    def test_preinvocation_silent_below_threshold(self):
        payload = {"conversationId": "c1", "initialNumSteps": 10, "cwd": str(self.dir)}
        r = self.run_guard("preinvocation", payload)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout), {})

    def test_preinvocation_fires_above_step_threshold(self):
        payload = {"conversationId": "c1", "initialNumSteps": 55, "cwd": str(self.dir)}
        r = self.run_guard("preinvocation", payload)
        self.assertEqual(r.returncode, 0)
        data = json.loads(r.stdout)
        self.assertIn("injectSteps", data)
        msg = data["injectSteps"][0]["ephemeralMessage"]
        self.assertIn("compacting-context-safely", msg)
        self.assertIn("55 steps", msg)
        self.assertIn("No recent checkpoint", msg)

    def test_preinvocation_mentions_existing_checkpoint(self):
        self.checkpoint()
        payload = {"conversationId": "c1", "initialNumSteps": 55, "cwd": str(self.dir)}
        r = self.run_guard("preinvocation", payload)
        msg = json.loads(r.stdout)["injectSteps"][0]["ephemeralMessage"]
        self.assertIn("update it rather than starting a new one", msg)

    def test_preinvocation_fires_on_transcript_size(self):
        t = self.dir / "large.jsonl"
        t.write_text("x" * 600000, encoding="utf-8")
        payload = {"conversationId": "c1", "initialNumSteps": 10, "transcriptPath": str(t), "cwd": str(self.dir)}
        r = self.run_guard("preinvocation", payload)
        self.assertEqual(r.returncode, 0)
        data = json.loads(r.stdout)
        self.assertIn("injectSteps", data)
        msg = data["injectSteps"][0]["ephemeralMessage"]
        self.assertIn("Conversation history is substantial", msg)

    def test_preinvocation_throttles_nudges(self):
        payload = {"conversationId": "c1", "initialNumSteps": 55, "cwd": str(self.dir)}
        r1 = self.run_guard("preinvocation", payload)
        self.assertIn("injectSteps", json.loads(r1.stdout))

        payload["initialNumSteps"] = 60
        r2 = self.run_guard("preinvocation", payload)
        self.assertEqual(json.loads(r2.stdout), {}, "throttled within step_step")

        payload["initialNumSteps"] = 70
        r3 = self.run_guard("preinvocation", payload)
        self.assertIn("injectSteps", json.loads(r3.stdout), "re-fires after +15 steps")

    # ----------------------------------------------------------- precompact

    def test_precompact_blocks_manual_without_checkpoint(self):
        r = self.run_guard("precompact", {"trigger": "manual", "cwd": str(self.dir)})
        self.assertEqual(r.returncode, 2)
        self.assertIn("Compaction blocked", r.stderr)
        self.assertIn("compacting-context-safely", r.stderr)

    def test_precompact_allows_manual_with_fresh_checkpoint(self):
        self.checkpoint()
        r = self.run_guard("precompact", {"trigger": "manual", "cwd": str(self.dir)})
        self.assertEqual(r.returncode, 0)

    def test_precompact_blocks_on_stale_checkpoint(self):
        self.checkpoint(age_seconds=3600)
        r = self.run_guard("precompact", {"trigger": "manual", "cwd": str(self.dir)})
        self.assertEqual(r.returncode, 2)

    def test_precompact_never_blocks_auto(self):
        r = self.run_guard("precompact", {"trigger": "auto", "cwd": str(self.dir)})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr.strip(), "")

    def test_precompact_block_can_be_disabled(self):
        r = self.run_guard("precompact", {"trigger": "manual", "cwd": str(self.dir)},
                           SWE_SKILLS_CONTEXT_GUARD_BLOCK=0)
        self.assertEqual(r.returncode, 0)

    # --------------------------------------------------------- sessionstart

    def test_sessionstart_injects_checkpoint_after_compact(self):
        self.checkpoint(body="# Checkpoint\n**Status:** IN PROGRESS\nnext: pytest -q\n")
        r = self.run_guard("sessionstart", {"source": "compact", "cwd": str(self.dir)})
        ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("next: pytest -q", ctx)
        self.assertIn("verify these state claims", ctx)
        self.assertIn("expired", ctx)

    def test_sessionstart_warns_when_no_checkpoint_after_clear(self):
        r = self.run_guard("sessionstart", {"source": "clear", "cwd": str(self.dir)})
        ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("no checkpoint file was found", ctx)

    def test_sessionstart_ignores_stale_checkpoint_on_normal_startup(self):
        self.checkpoint(age_seconds=48 * 3600)
        r = self.run_guard("sessionstart", {"source": "startup", "cwd": str(self.dir)})
        self.assertEqual(r.stdout.strip(), "")

    def test_sessionstart_injects_recent_checkpoint_on_startup(self):
        self.checkpoint()
        r = self.run_guard("sessionstart", {"source": "startup", "cwd": str(self.dir)})
        self.assertIn("recent checkpoint", json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_sessionstart_truncates_long_checkpoint(self):
        self.checkpoint(body="x" * 20000)
        ctx = json.loads(self.run_guard("sessionstart", {"source": "compact", "cwd": str(self.dir)}).stdout)
        self.assertIn("truncated", ctx["hookSpecificOutput"]["additionalContext"])
        self.assertLess(len(ctx["hookSpecificOutput"]["additionalContext"]), 6000)

    # ------------------------------------------------------------ robustness

    def test_missing_transcript_is_silent(self):
        for cmd in ("nudge", "sessionstart"):
            r = self.run_guard(cmd, {"session_id": "s", "transcript_path": str(self.dir / "nope.jsonl"),
                                     "cwd": str(self.dir)})
            self.assertEqual((r.returncode, r.stdout.strip()), (0, ""), cmd)

    def test_truncated_transcript_line_is_tolerated(self):
        t = self.dir / "partial.jsonl"
        t.write_text(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 150000}}}) +
                     "\n{\"type\": \"assist", encoding="utf-8")
        r = self.run_guard("nudge", {"session_id": "s", "transcript_path": str(t), "cwd": str(self.dir)})
        self.assertIn("compacting-context-safely", r.stdout)

    def test_garbage_stdin_is_silent(self):
        r = subprocess.run([sys.executable, str(GUARD), "nudge"], input="not json",
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))

    def test_unknown_subcommand_usage(self):
        r = subprocess.run([sys.executable, str(GUARD), "bogus"], input="{}", capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage:", r.stderr)

    def test_report_prints_usage_and_checkpoint(self):
        self.checkpoint()
        r = self.run_guard("report", {"transcript_path": str(self.context(100000)), "cwd": str(self.dir)})
        self.assertIn("50% of 200000", r.stdout)
        self.assertIn("checkpoint.md", r.stdout)
        self.assertIn("recommendation:", r.stdout)
        self.assertIn("hooks:", r.stdout)

    def test_nudge_fires_on_periodic_turn_cadence_without_fresh_checkpoint(self):
        t = self.dir / "cadence.jsonl"
        recs = []
        for i in range(12):
            recs.append({"type": "user", "message": {"role": "user", "content": f"turn {i}"}})
            recs.append({"type": "assistant", "message": {"usage": {
                "input_tokens": 100,
                "cache_creation_input_tokens": 100,
                "cache_read_input_tokens": 30000,
                "output_tokens": 50,
            }}})
        t.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
        payload = {"session_id": "s_cadence", "transcript_path": str(t), "cwd": str(self.dir)}
        # No checkpoint -> periodic cadence fires even though 30k is only 15% of 200k window
        r1 = self.run_guard("nudge", payload)
        self.assertEqual(r1.returncode, 0)
        ctx = json.loads(r1.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Periodic checkpoint cadence", ctx)
        self.assertIn("12 assistant turns", ctx)
        # Throttled on immediate next check at same turn count
        r2 = self.run_guard("nudge", payload)
        self.assertEqual(r2.stdout.strip(), "")
        # With a fresh checkpoint, a new session at 12 turns stays silent below 70%
        self.checkpoint()
        r3 = self.run_guard("nudge", {"session_id": "s_cadence_fresh", "transcript_path": str(t), "cwd": str(self.dir)})
        self.assertEqual(r3.stdout.strip(), "")

    def test_preinvocation_fires_on_periodic_step_cadence_without_fresh_checkpoint(self):
        # 30 steps is below the 50-step reset threshold, but >= 25-step checkpoint cadence
        payload = {"conversationId": "c_cadence", "initialNumSteps": 30, "cwd": str(self.dir)}
        r1 = self.run_guard("preinvocation", payload)
        self.assertEqual(r1.returncode, 0)
        msg = json.loads(r1.stdout)["injectSteps"][0]["ephemeralMessage"]
        self.assertIn("Periodic checkpoint cadence", msg)
        self.assertIn("30 steps", msg)
        # With a fresh checkpoint, 30 steps is silent (since < 50 steps)
        self.checkpoint()
        r2 = self.run_guard("preinvocation", {"conversationId": "c_cadence_fresh", "initialNumSteps": 30, "cwd": str(self.dir)})
        self.assertEqual(json.loads(r2.stdout), {})

    def test_handoff_md_injected_on_clear_and_workspace_paths_resolved(self):
        handoff = self.dir / "docs" / "HANDOFF.md"
        handoff.parent.mkdir(parents=True, exist_ok=True)
        handoff.write_text("# Handoff\n**Status:** IN PROGRESS — needs resume\nNext: pytest -q\n", encoding="utf-8")
        r = self.run_guard("sessionstart", {"source": "clear", "workspacePaths": [str(self.dir)]})
        self.assertEqual(r.returncode, 0)
        self.assertIn("HANDOFF.md", r.stdout)
        self.assertIn("Next: pytest -q", r.stdout)

    def test_chain_session_script_dry_run(self):
        cp = self.checkpoint(body="# Checkpoint\n**Status:** IN PROGRESS — needs resume\n")
        canonical = ROOT / "skills" / "compacting-context-safely" / "scripts" / "chain-session.sh"
        for target in (canonical, ROOT / "scripts" / "chain-session.sh"):
            r = subprocess.run(
                ["bash", str(target), "--agy", "--file", str(cp), "--dry-run"],
                capture_output=True, text=True,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("DRY: agy", r.stdout)
            self.assertIn(str(cp), r.stdout)


class LimitDetectionCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        sys.path.insert(0, str(GUARD.parent))
        import context_guard
        self.g = context_guard
        self._env = dict(os.environ)
        os.environ.pop("SWE_SKILLS_CONTEXT_LIMIT", None)
        os.environ.pop("ANTHROPIC_MODEL", None)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self._env)))

    def test_explicit_env_wins(self):
        os.environ["SWE_SKILLS_CONTEXT_LIMIT"] = "500000"
        self.assertEqual(self.g.resolve_limit({"model": "claude-x[1m]"}, 100000), (500000, "env"))

    def test_auto_value_is_detection(self):
        os.environ["SWE_SKILLS_CONTEXT_LIMIT"] = "auto"
        self.assertEqual(self.g.resolve_limit({}, 1000)[0], 200000)

    def test_one_m_model_marker(self):
        self.assertEqual(self.g.resolve_limit({"model": {"id": "claude-opus-4-7[1m]"}}, 160000)[0], 1000000)

    def test_one_m_marker_from_transcript(self):
        t = self.dir / "t.jsonl"
        t.write_text(json.dumps({"type": "assistant", "message": {"model": "claude-x[1m]"}}) + "\n")
        self.assertEqual(self.g.resolve_limit({}, 1000, str(t))[0], 1000000)

    def test_payload_window_field(self):
        self.assertEqual(self.g.resolve_limit({"context_window": {"context_window_size": 1000000}}, 5)[0], 1000000)

    def test_over_limit_bumps_to_next_tier(self):
        limit, how = self.g.resolve_limit({}, 320000)
        self.assertEqual(limit, 500000)
        self.assertIn("bumped", how)
        limit, _ = self.g.resolve_limit({}, 1500000)
        self.assertGreaterEqual(limit, 1500000)

    def test_over_limit_bump_applies_to_env_too(self):
        os.environ["SWE_SKILLS_CONTEXT_LIMIT"] = "200000"
        self.assertEqual(self.g.resolve_limit({}, 300000)[0], 300000)

    def test_composer_model_default_200k(self):
        self.assertEqual(self.g.resolve_limit({"model": "composer-2.5"}, 1000)[0], 200000)
        self.assertEqual(self.g.resolve_limit({"model": {"id": "composer-2"}}, 1000)[0], 200000)

    def test_grok_model_default_256k(self):
        for mid in ("grok-4.7", "grok-4.6", "grok-4.5-fast"):
            with self.subTest(mid=mid):
                self.assertEqual(self.g.resolve_limit({"model": mid}, 1000)[0], 256000)

    def test_grok_long_context_500k(self):
        self.assertEqual(
            self.g.resolve_limit({"model": "grok-4.7-max"}, 1000)[0], 500000)
        self.assertEqual(
            self.g.resolve_limit({"model": "grok-4.6", "model_params": {"mode": "long-context"}}, 1000)[0],
            500000,
        )
        self.assertEqual(
            self.g.resolve_limit({
                "model": "grok-4.7",
                "model_params": [{"id": "max_mode", "value": "true"}],
            }, 1000)[0],
            500000,
        )

    def test_gpt5_family_272k(self):
        self.assertEqual(self.g.resolve_limit({"model": "gpt-5.2"}, 1000)[0], 272000)
        self.assertEqual(self.g.resolve_limit({"model": {"id": "gpt-5-codex"}}, 1000)[0], 272000)

    def test_gpt5_max_mode_1m(self):
        self.assertEqual(
            self.g.resolve_limit({
                "model_id": "gpt-5.4",
                "model_params": [{"id": "max_mode", "value": "true"}],
            }, 1000)[0],
            1000000,
        )

    def test_claude_opus_default_300k(self):
        self.assertEqual(self.g.resolve_limit({"model": "claude-opus-5-5"}, 1000)[0], 300000)
        self.assertEqual(self.g.resolve_limit({"model_id": "claude-opus-4-7"}, 1000)[0], 300000)
        # 150k / 300k = 50%, not 75% of a mistaken 200k default
        used, pct = self.g.pct_used({"model": "claude-opus-5-5", "context_tokens": 150000})
        self.assertEqual(used, 150000)
        self.assertAlmostEqual(pct, 50.0)

    def test_cursor_model_params_list_window(self):
        limit, how = self.g.resolve_limit({
            "model": "claude-sonnet-5-5",
            "model_params": [{"id": "context_window_size", "value": "1000000"}],
        }, 1000)
        self.assertEqual(limit, 1000000)
        self.assertEqual(how, "model-params")

    def test_model_id_field_used(self):
        self.assertEqual(self.g.resolve_limit({"model_id": "grok-4.7"}, 1000)[0], 256000)

    def test_context_tokens_used_without_transcript(self):
        _, pct = self.g.pct_used({"context_tokens": 160000, "context_window_size": 256000})
        self.assertAlmostEqual(pct, 160000 * 100.0 / 256000)
        self.assertLessEqual(pct, 100.0)

    def test_harness_reported_percent_preferred(self):
        used, pct = self.g.pct_used({
            "context_tokens": 100000,
            "context_window_size": 200000,  # would be 50% if computed
            "context_usage_percent": 85.5,
        })
        self.assertEqual(used, 100000)
        self.assertAlmostEqual(pct, 85.5)

    def test_payload_window_overrides_transcript_model(self):
        t = self.dir / "t.jsonl"
        t.write_text(json.dumps({"type": "assistant", "message": {"model": "grok-4.7"}}) + "\n")
        limit, how = self.g.resolve_limit(
            {"context_window_size": 400000, "transcript_path": str(t)}, 1000, str(t))
        self.assertEqual(limit, 400000)
        self.assertEqual(how, "payload")

    def test_default_fallback(self):
        self.assertEqual(self.g.resolve_limit({}, 1000), (200000, "default"))

    def test_garbage_payload_fails_open(self):
        for bad in ({"model": 5, "context_window": "x"}, {"model": [1], "context_window_size": -3}, {}):
            limit, _ = self.g.safe_limit(bad, 10, "/nonexistent")
            self.assertEqual(limit, 200000)
        os.environ["SWE_SKILLS_CONTEXT_LIMIT"] = "garbage"
        self.assertEqual(self.g.safe_limit({}, 10)[0], 200000)

    def test_report_pct_never_over_100(self):
        t = transcript(self.dir / "t.jsonl", 320000)
        _, pct = self.g.pct_used({"transcript_path": str(t)})
        self.assertLess(pct, 100.0)


class CursorHarnessCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state = self.dir / "state"
        self.addCleanup(self.tmp.cleanup)

    def run_guard(self, cmd, payload, **env):
        e = dict(os.environ)
        e.pop("SWE_SKILLS_CHECKPOINT_GLOBS", None)
        for k in ("CURSOR_AGENT", "CURSOR_TRACE_ID", "SWE_HARNESS",
                  "GROK_BUILD", "GROK_AGENT", "GROK_SESSION_ID", "GROK_WORKSPACE_ROOT", "GROK_HOOK_EVENT"):
            e.pop(k, None)
        e["SWE_SKILLS_CONTEXT_GUARD_STATE_DIR"] = str(self.state)
        e["SWE_SKILLS_CONTEXT_LIMIT"] = "auto"
        e.update({k: str(v) for k, v in env.items()})
        return subprocess.run(
            [sys.executable, str(GUARD), cmd], input=json.dumps(payload),
            capture_output=True, text=True, env=e,
        )

    def test_cursor_sessionstart_emit_shape(self):
        r = self.run_guard(
            "sessionstart",
            {"source": "clear", "cwd": str(self.dir), "hook_event_name": "sessionStart"},
            SWE_HARNESS="cursor",
        )
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertIn("additional_context", out)
        self.assertNotIn("hookSpecificOutput", out)

    def test_cursor_nudge_emit_shape(self):
        payload = {
            "session_id": "s",
            "cwd": str(self.dir),
            "hook_event_name": "beforeSubmitPrompt",
            "context_tokens": 180000,
            "context_window_size": 200000,
        }
        r = self.run_guard("nudge", payload, SWE_HARNESS="cursor")
        self.assertEqual(r.returncode, 0)
        if r.stdout.strip():
            out = json.loads(r.stdout)
            self.assertEqual(out.get("continue"), True)
            self.assertIn("user_message", out)
            self.assertNotIn("hookSpecificOutput", out)

    def test_cursor_precompact_never_blocks(self):
        r = self.run_guard(
            "precompact",
            {"trigger": "manual", "cwd": str(self.dir), "hook_event_name": "preCompact"},
            CURSOR_AGENT="1",
        )
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("Compaction blocked", r.stderr)

    def test_report_includes_cursor_hooks_status(self):
        r = self.run_guard("report", {"cwd": str(self.dir)}, SWE_HARNESS="cursor")
        self.assertIn("cursor=", r.stdout)

    def test_grok_native_sessionstart_emits_system_message(self):
        cp = self.dir / "docs" / "CHECKPOINT.md"
        cp.parent.mkdir(parents=True)
        cp.write_text("# Checkpoint\nnext: pytest -q\n", encoding="utf-8")
        r = self.run_guard(
            "sessionstart",
            {"source": "new", "cwd": str(self.dir), "hookEventName": "session_start"},
            GROK_HOOK_EVENT="session_start",
        )
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertIn("systemMessage", out)
        self.assertNotIn("additional_context", out)
        self.assertNotIn("hookSpecificOutput", out)

    def test_grok_native_sessionstart_payload_only(self):
        cp = self.dir / "docs" / "CHECKPOINT.md"
        cp.parent.mkdir(parents=True)
        cp.write_text("# Checkpoint\nnext: pytest -q\n", encoding="utf-8")
        r = self.run_guard(
            "sessionstart",
            {"source": "new", "cwd": str(self.dir), "hookEventName": "session_start"},
        )
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertIn("systemMessage", out)

    def test_cursor_nudge_acknowledges_grok_tui_compact(self):
        payload = {
            "session_id": "s-grok",
            "cwd": str(self.dir),
            "hook_event_name": "beforeSubmitPrompt",
            "context_tokens": 180000,
            "context_window_size": 200000,
        }
        r = self.run_guard("nudge", payload, SWE_HARNESS="grok")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        msg = out["user_message"]
        self.assertIn("/compact", msg)
        self.assertIn("/new", msg)
        self.assertNotIn("has no /compact", msg)


class InstallerCase(unittest.TestCase):
    """The opt-in installer must be idempotent and must not disturb other settings."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name)
        self.settings = self.proj / ".claude" / "settings.json"
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text(json.dumps({
            "env": {"KEEP": "me"},
            "hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo mine"}]}]},
        }), encoding="utf-8")
        self.addCleanup(self.tmp.cleanup)

    def install(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "hooks" / "install-hooks.py"),
             "--claude", "--project", str(self.proj), *args],
            capture_output=True, text=True)

    def load(self):
        return json.loads(self.settings.read_text(encoding="utf-8"))

    def test_install_is_idempotent_and_reversible(self):
        before = self.load()
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(self.install().returncode, 0)
        hooks = self.load()["hooks"]
        for event, count in (("UserPromptSubmit", 2), ("PreCompact", 2), ("SessionStart", 4)):
            self.assertEqual(len(hooks[event]), count, event)
        self.install("--uninstall")
        self.assertEqual(self.load(), before, "uninstall restores the original settings")

    def test_session_start_matchers_cover_startup(self):
        """A fresh session must match too, or a checkpoint only resurfaces after a reset."""
        self.install()
        matchers = [g.get("matcher") for g in self.load()["hooks"]["SessionStart"]]
        for m in ("startup", "compact", "clear", "resume"):
            self.assertIn(m, matchers)

    def test_dry_run_changes_nothing(self):
        before = self.settings.read_text(encoding="utf-8")
        r = self.install("--dry-run")
        self.assertIn("DRY:", r.stdout)
        self.assertEqual(self.settings.read_text(encoding="utf-8"), before)

    def test_invalid_settings_json_is_refused(self):
        self.settings.write_text("{not json", encoding="utf-8")
        r = self.install()
        self.assertEqual(r.returncode, 1)
        self.assertIn("not valid JSON", r.stderr)

    def test_install_agy_dry_run(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "hooks" / "install-hooks.py"), "--agy", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0)
        self.assertIn("PreInvocation", r.stdout)
        self.assertIn("SessionStart", r.stdout)
        self.assertIn("PreToolUse", r.stdout)
        # The default runner is `uv run` when uv is on PATH, else plain python (e.g. stock CI runners).
        if shutil.which("uv"):
            self.assertIn("uv run", r.stdout)
        else:
            self.assertNotIn("uv run", r.stdout)
            self.assertIn("context_guard.py sessionstart", r.stdout)

    def test_install_runner_flags(self):
        r_uv = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "hooks" / "install-hooks.py"), "--agy", "--dry-run", "--uv"],
            capture_output=True, text=True,
        )
        self.assertEqual(r_uv.returncode, 0)
        self.assertIn("uv run", r_uv.stdout)

        r_no_uv = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "hooks" / "install-hooks.py"), "--agy", "--dry-run", "--no-uv"],
            capture_output=True, text=True,
        )
        self.assertEqual(r_no_uv.returncode, 0)
        self.assertNotIn("uv run", r_no_uv.stdout)
        self.assertIn(sys.executable, r_no_uv.stdout)


if __name__ == "__main__":
    unittest.main()
