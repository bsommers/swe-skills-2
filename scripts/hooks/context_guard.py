#!/usr/bin/env python3
"""Fire the `compacting-context-safely` skill at the right moments.

Three hook handlers, one script, stdlib only. Each reads a hook JSON payload on
stdin and writes the hook's JSON output on stdout:

  nudge         UserPromptSubmit — when context passes a threshold, tell the
                agent to load the skill and checkpoint while it still has room.
  preinvocation PreInvocation (agy) — when session steps or transcript size
                pass a threshold, nudge the agent to checkpoint and advise a fresh session.
  precompact    PreCompact — block a *manual* /compact when no fresh checkpoint
                exists (exit 2); never blocks auto-compaction.
  sessionstart  SessionStart — after /compact, /clear, or session reset, inject the
                newest checkpoint so continuity is verified, not guessed.
  report        Not a hook: print context use as text (status lines, debugging).

Configuration (all optional, env vars):
  SWE_SKILLS_CONTEXT_LIMIT            context window in tokens, or `auto` (default auto). Auto detects:
                                      payload window size > model_params (dict or Cursor [{id,value}]) >
                                      model-id defaults (Composer/Grok/GPT/Claude Opus) > [1m] markers >
                                      200000. Cursor context_usage_percent is preferred for % when present.
                                      A numeric env always wins, but is still bumped to the next tier if
                                      observed use exceeds it, so the percentage never passes 100 because
                                      the limit was underestimated.
  SWE_SKILLS_CONTEXT_PCT              first nudge at this %% used (default 70)
  SWE_SKILLS_CONTEXT_PCT_STEP         re-nudge every N more %% (default 10)
  SWE_SKILLS_IDLE_MINUTES             idle gap before cold-cache resume nudge (default 30)
  SWE_SKILLS_IDLE_MIN_TOKENS          min context tokens for idle resume nudge (default 30000)
  SWE_SKILLS_CHECKPOINT_CADENCE_TURNS periodic checkpoint reminder every N assistant turns (default 12)
  SWE_SKILLS_CHECKPOINT_CADENCE_STEPS periodic checkpoint reminder every N agy steps (default 25)
  SWE_SKILLS_AGY_STEP_LIMIT           step count before agy reset nudge (default 50)
  SWE_SKILLS_AGY_STEP_STEP            re-nudge agy every N more steps (default 15)
  SWE_SKILLS_AGY_BYTES_LIMIT          transcript bytes before agy nudge (default 500000)
  SWE_SKILLS_CONTEXT_GUARD_BLOCK      1 = block stale manual /compact (default 1)
  SWE_SKILLS_CHECKPOINT_GLOBS         os.pathsep-separated globs, relative to cwd
  SWE_SKILLS_CHECKPOINT_FRESH_MINUTES checkpoint age allowed by precompact (default 20)
  SWE_SKILLS_CHECKPOINT_FRESH_HOURS   checkpoint age injected at session start (default 12)
  SWE_SKILLS_CONTEXT_GUARD_STATE_DIR  where per-session nudge state is kept
  SWE_SKILLS_CONTEXT_GUARD_DEBUG      1 = report internal errors on stderr

A hook that fails must never break the session: unexpected errors exit 0 silently.
"""
import datetime
import glob
import json
import os
import sys
import time
import traceback
from pathlib import Path

SKILL = "compacting-context-safely"
DEFAULT_GLOBS = [
    "docs/plans/*checkpoint*.md",
    "docs/plans/*handoff*.md",
    "docs/checkpoints/*.md",
    "docs/CHECKPOINT.md",
    "docs/HANDOFF.md",
    "CHECKPOINT.md",
    "HANDOFF.md",
    ".claude/checkpoints/*.md",
]
MAX_INJECT_CHARS = 4000


def env_int(name, default):
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


def env_flag(name, default=True):
    return os.environ.get(name, "1" if default else "0").strip().lower() not in ("0", "false", "no", "")


# ---------------------------------------------------------------- transcript

def parse_iso_timestamp(ts):
    """Parse ISO-8601 timestamp string to epoch seconds, or None."""
    if not ts or not isinstance(ts, str):
        return None
    try:
        s = ts.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def last_turn_stats(transcript_path):
    """Return (used_tokens, epoch_timestamp) from the last main-thread assistant turn."""
    if not transcript_path:
        return None, None
    p = Path(transcript_path)
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None, None
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue  # a partially written line: keep looking backwards
        if rec.get("type") != "assistant" or rec.get("isSidechain"):
            continue
        usage = (rec.get("message") or {}).get("usage") or {}
        total = sum(
            usage.get(k) or 0
            for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
        )
        if total > 0:
            ts = parse_iso_timestamp(rec.get("timestamp"))
            if ts is None:
                try:
                    ts = p.stat().st_mtime
                except OSError:
                    ts = None
            return total, ts
    return None, None


def assistant_turns(transcript_path):
    """Count main-thread assistant turns in transcript_path."""
    if not transcript_path:
        return 0
    p = Path(transcript_path)
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 0
    count = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("type") == "assistant" and not rec.get("isSidechain"):
            count += 1
    return count


def context_used(transcript_path):
    """Tokens held by the last main-thread assistant turn, or None if unknown."""
    used, _ = last_turn_stats(transcript_path)
    return used


# ------------------------------------------------------------ context limit

DEFAULT_LIMIT = 200000
LIMIT_TIERS = (200000, 256000, 272000, 300000, 500000, 1000000)
_ONE_M_MARKERS = ("[1m]", "-1m", "_1m", "1m-context", "1m context")
_GROK_PREFIXES = ("grok-4.7", "grok-4.6", "grok-4.5")
_LONG_CONTEXT_HINTS = (
    "max", "max-mode", "max_mode", "long-context", "long_context", "long context",
    "1m", "1000k", "500k", "512k",
)
_CONTEXT_PARAM_KEYS = (
    "max_context_tokens", "context_window_size", "context_window", "context_window_tokens",
    "max_tokens_context", "context", "context_length", "max_context",
)
_CURSOR_HOOK_EVENTS = frozenset({
    "sessionstart", "beforesubmitprompt", "precompact",
    "sessionStart", "beforeSubmitPrompt", "preCompact",
})


def _num(v):
    try:
        n = int(float(v)) if not isinstance(v, bool) else None
    except (TypeError, ValueError):
        return None
    return n if n is not None and n > 0 else None


def payload_window(payload):
    """Window size (tokens) stated explicitly in the hook payload, or None."""
    if not isinstance(payload, dict):
        return None
    for key in ("context_window_size", "context_window_tokens", "max_context_tokens"):
        n = _num(payload.get(key))
        if n:
            return n
    cw = payload.get("context_window")
    if isinstance(cw, dict):
        return _num(cw.get("context_window_size") or cw.get("size") or cw.get("limit"))
    return _num(cw)


def iter_model_params(payload):
    """Yield (key, value) from model_params as a dict or Cursor-style [{id,value}] list."""
    if not isinstance(payload, dict):
        return
    mp = payload.get("model_params")
    if isinstance(mp, dict):
        for k, v in mp.items():
            yield str(k).lower(), v
        return
    if isinstance(mp, list):
        for item in mp:
            if not isinstance(item, dict):
                continue
            key = item.get("id")
            if key is None:
                key = item.get("name") or item.get("key")
            if key is None:
                continue
            yield str(key).lower(), item.get("value")


def model_params_window(payload):
    """Context limit hints from payload.model_params when present."""
    for key, val in iter_model_params(payload):
        if key in _CONTEXT_PARAM_KEYS or "context" in key and "window" in key:
            n = _num(val)
            if n and n >= 1000:  # ignore tiny "context" knobs that are not windows
                return n
        if key in ("max_mode", "max-mode", "long_context", "long-context") and _truthy(val):
            # Max/long enabled but no explicit size: signal via None and let id map + long hint.
            continue
    return None


def _truthy(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on", "max", "enabled")
    return False


def long_context_requested(ids, payload):
    """True when model id or params indicate Max / long-context / 500k–1M mode."""
    combined = " ".join(ids)
    if any(h in combined for h in _LONG_CONTEXT_HINTS):
        return True
    for key, val in iter_model_params(payload if isinstance(payload, dict) else {}):
        blob = f"{key} {val}".lower()
        if any(h in blob for h in _LONG_CONTEXT_HINTS) or (
            key in ("max_mode", "max-mode", "mode") and _truthy(val)
        ):
            return True
        if key in ("max_mode", "max-mode") and str(val).strip().lower() in ("max", "1m", "true", "on"):
            return True
    return False


def limit_from_model_ids(ids, payload=None):
    """Known default window sizes from model id strings (data-driven map)."""
    payload = payload or {}
    long = long_context_requested(ids, payload)
    for i in ids:
        if any(p in i for p in _GROK_PREFIXES):
            return (500000 if long or "500k" in i else 256000), "model-grok"
        if "composer-2.5" in i or i.startswith("composer-2") or "composer-2" in i:
            return 200000, "model-composer"
        if "gpt-5" in i:
            return (1000000 if long else 272000), "model-gpt5"
        # Claude Opus 4.7+ / Opus 5.x / Fable default working windows are 300k (1M with Max).
        if any(tok in i for tok in (
            "claude-opus-5", "claude-opus-4-8", "claude-opus-4.8", "claude-opus-4-7",
            "claude-opus-4.7", "opus-5", "opus-4.7", "opus-4-7", "claude-fable", "fable-5",
        )):
            return (1000000 if long else 300000), "model-claude-opus"
        if "claude" in i and long:
            return 1000000, "model-claude-max"
        if "gemini" in i and long:
            return 1000000, "model-gemini-max"
    return None, None


def model_ids(payload, transcript_path):
    """Candidate model id strings: payload, last transcript assistant turn, env."""
    ids = []
    if isinstance(payload, dict):
        m = payload.get("model")
        if isinstance(m, dict):
            ids += [m.get("id"), m.get("name"), m.get("display_name")]
        else:
            ids.append(m)
        ids.append(payload.get("model_id"))
    if transcript_path:
        try:
            lines = Path(transcript_path).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            lines = []
        for line in reversed(lines):
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict) or rec.get("type") != "assistant" or rec.get("isSidechain"):
                continue
            mid = (rec.get("message") or {}).get("model")
            if mid and mid != "<synthetic>":
                ids.append(mid)
                break
    ids.append(os.environ.get("ANTHROPIC_MODEL"))
    return [i.lower() for i in ids if isinstance(i, str) and i]


def next_tier(used):
    for t in LIMIT_TIERS:
        if used <= t:
            return t
    return max(LIMIT_TIERS[-1], used)


def resolve_limit(payload, used, transcript_path=None):
    """Return (limit, how). Never returns a limit below `used`."""
    how = None
    limit = None
    raw = os.environ.get("SWE_SKILLS_CONTEXT_LIMIT", "").strip().lower()
    if raw and raw != "auto":
        limit = _num(raw)
        how = "env" if limit else None
    if limit is None:
        limit = payload_window(payload)
        how = "payload" if limit else None
    if limit is None:
        limit = model_params_window(payload)
        how = "model-params" if limit else None
    if limit is None:
        ids = model_ids(payload, transcript_path)
        mapped, mhow = limit_from_model_ids(ids, payload)
        if mapped is not None:
            limit, how = mapped, mhow
    if limit is None:
        ids = model_ids(payload, transcript_path)
        if any(mk in i for i in ids for mk in _ONE_M_MARKERS):
            limit, how = 1000000, "model-1m-marker"
    if limit is None:
        limit, how = DEFAULT_LIMIT, "default"
    if used is not None and used > limit:
        new = next_tier(used)
        if new <= limit:  # past every tier: grow to used so pct stays <= 100
            new = used
        if env_flag("SWE_SKILLS_CONTEXT_GUARD_DEBUG", False):
            sys.stderr.write(
                f"[context guard] used {used} > limit {limit} ({how}); bumping limit to {new}\n")
        limit, how = new, how + "+bumped"
    return max(limit, 1), how


def safe_limit(payload, used, transcript_path=None):
    try:
        return resolve_limit(payload, used, transcript_path)
    except Exception:  # fail open: fall back to the classic default
        return max(DEFAULT_LIMIT, used or 0, 1), "fallback"


def resolve_used(payload, transcript_path=None):
    """Tokens in use: payload context_tokens first, else last transcript turn."""
    if isinstance(payload, dict):
        u = _num(payload.get("context_tokens"))
        if u is not None:
            return u
    tpath = transcript_path if transcript_path is not None else (
        payload.get("transcript_path") if isinstance(payload, dict) else None)
    return context_used(tpath)


_GROK_NATIVE_EVENTS = frozenset({
    "session_start", "user_prompt_submit", "pre_compact", "post_compact",
})


def is_grok_native(payload=None):
    """True when invoked by Grok Build 2.0+ TUI native hooks (.grok/hooks/*.json)."""
    if os.environ.get("GROK_HOOK_EVENT"):
        return True
    if isinstance(payload, dict):
        ev = payload.get("hookEventName")
        if isinstance(ev, str) and ev in _GROK_NATIVE_EVENTS:
            return True
    return False


def is_cursor(payload=None):
    """True for Cursor Agents Window and Grok Build (same hook/skill surface family)."""
    if is_grok_native(payload):
        return True
    harness = os.environ.get("SWE_HARNESS", "").strip().lower()
    if harness in ("cursor", "grok", "build", "grok-build"):
        return True
    if os.environ.get("CURSOR_AGENT") or os.environ.get("CURSOR_TRACE_ID"):
        return True
    if os.environ.get("GROK_BUILD") or os.environ.get("GROK_AGENT") or os.environ.get("GROK_SESSION_ID") or os.environ.get("GROK_WORKSPACE_ROOT"):
        return True
    if isinstance(payload, dict):
        ev = payload.get("hook_event_name") or payload.get("hookEventName")
        if ev is not None and str(ev) in _CURSOR_HOOK_EVENTS:
            return True
    return False


def payload_usage_percent(payload):
    """Harness-reported usage percent (e.g. Cursor preCompact), or None."""
    if not isinstance(payload, dict):
        return None
    raw = payload.get("context_usage_percent")
    if raw is None:
        raw = payload.get("context_usage_pct")
    try:
        pct = float(raw)
    except (TypeError, ValueError):
        return None
    if 0.0 <= pct <= 100.0:
        return pct
    return None


def pct_used(payload):
    """Return (used_tokens_or_None, percent). Prefer harness-reported percent when valid."""
    tpath = payload.get("transcript_path") if isinstance(payload, dict) else None
    used = resolve_used(payload, tpath)
    reported = payload_usage_percent(payload)
    if reported is not None:
        return used, reported
    if used is None:
        return None, None
    limit, _ = safe_limit(payload, used, tpath)
    return used, min(used * 100.0 / max(limit, 1), 100.0)


def idle_minutes(transcript_path):
    """Minutes since the last main-thread assistant turn, or None if unknown."""
    _, ts = last_turn_stats(transcript_path)
    if ts is None:
        return None
    return max(0.0, (time.time() - ts) / 60.0)


# --------------------------------------------------------------- checkpoints

def checkpoints(cwd):
    pats = os.environ.get("SWE_SKILLS_CHECKPOINT_GLOBS")
    pats = pats.split(os.pathsep) if pats else DEFAULT_GLOBS
    base = Path(cwd or ".")
    found = []
    for pat in pats:
        pat = pat.strip()
        if not pat:
            continue
        root = Path(pat) if os.path.isabs(pat) else base / pat
        for hit in glob.glob(str(root)):
            p = Path(hit)
            try:
                if p.is_file():
                    found.append((p.stat().st_mtime, p))
            except OSError:
                continue
    found.sort(reverse=True)
    return [p for _, p in found]


def newest_checkpoint(cwd, max_age_seconds=None):
    for p in checkpoints(cwd):
        try:
            age = time.time() - p.stat().st_mtime
        except OSError:
            continue
        if max_age_seconds is None or age <= max_age_seconds:
            return p
    return None


# -------------------------------------------------------------------- state

def state_file(session_id):
    base = os.environ.get("SWE_SKILLS_CONTEXT_GUARD_STATE_DIR")
    if not base:
        if sys.platform == "win32":
            root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
        elif sys.platform == "darwin":
            root = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/Library/Caches")
        else:
            root = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
        base = os.path.join(root, "swe-skills", "context-guard")
    return Path(base) / f"{session_id or 'unknown'}.json"


def read_state(session_id):
    try:
        return json.loads(state_file(session_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_state(session_id, data):
    f = state_file(session_id)
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # state is an optimization; losing it only means an extra nudge


# ------------------------------------------------------------------ output

def _cursor_emit_kind(event, payload, cmd):
    ev = None
    if isinstance(payload, dict):
        ev = payload.get("hook_event_name") or payload.get("hookEventName")
    if not ev and cmd:
        ev = {"sessionstart": "sessionStart", "nudge": "beforeSubmitPrompt",
              "precompact": "preCompact"}.get(cmd, event)
    key = str(ev or event).lower().replace("-", "").replace("_", "")
    if "sessionstart" in key:
        return "session"
    if "precompact" in key:
        return "precompact"
    return "nudge"


def emit(event, context, payload=None, cmd=None):
    if is_grok_native(payload):
        json.dump({"systemMessage": context}, sys.stdout)
    elif is_cursor(payload):
        kind = _cursor_emit_kind(event, payload, cmd)
        if kind == "session":
            out = {"additional_context": context}
        elif kind == "precompact":
            out = {"user_message": context}
        else:
            out = {"continue": True, "user_message": context}
        json.dump(out, sys.stdout)
    else:
        json.dump({
            "hookSpecificOutput": {"hookEventName": event, "additionalContext": context},
            "injectSteps": [{"ephemeralMessage": context}],
        }, sys.stdout)
    sys.stdout.write("\n")


# ---------------------------------------------------------------- handlers

def cmd_nudge(payload):
    tpath = payload.get("transcript_path")
    used, pct = pct_used(payload)
    if used is None and pct is None:
        return 0
    if used is None:
        # Harness reported percent only (rare); derive a synthetic used for idle gates.
        used = 0
    _, ts = last_turn_stats(tpath) if tpath else (None, None)
    limit, how = safe_limit(payload, used or None, tpath)
    if pct is None:
        pct = min(used * 100.0 / max(limit, 1), 100.0)
    if env_flag("SWE_SKILLS_CONTEXT_GUARD_DEBUG", False):
        sys.stderr.write(f"[context guard] used={used} limit={limit} ({how}) pct={pct:.1f}\n")
    turns = assistant_turns(tpath)

    first = env_int("SWE_SKILLS_CONTEXT_PCT", 70)
    step = max(env_int("SWE_SKILLS_CONTEXT_PCT_STEP", 10), 1)
    idle_thresh = env_int("SWE_SKILLS_IDLE_MINUTES", 30)
    idle_min_tok = env_int("SWE_SKILLS_IDLE_MIN_TOKENS", 30000)
    cadence_turns = env_int("SWE_SKILLS_CHECKPOINT_CADENCE_TURNS", 12)
    fresh_min = env_int("SWE_SKILLS_CHECKPOINT_FRESH_MINUTES", 20)
    cp = newest_checkpoint(payload.get("cwd"), fresh_min * 60)

    idle_min = max(0.0, (time.time() - ts) / 60.0) if ts is not None else 0.0
    pct_triggered = pct >= first
    idle_triggered = (idle_thresh > 0) and (idle_min >= idle_thresh) and (used >= idle_min_tok)
    cadence_triggered = (cadence_turns > 0) and (turns >= cadence_turns) and (cp is None)

    if not (pct_triggered or idle_triggered or cadence_triggered):
        return 0

    session = payload.get("session_id")
    state = read_state(session)

    if pct_triggered:
        last = state.get("last_nudge_pct")
        if last is not None and pct < last + step and not idle_triggered:
            return 0
        state["last_nudge_pct"] = int(pct // step * step)

    if idle_triggered:
        last_idle_ts = state.get("last_idle_turn_ts")
        if last_idle_ts is not None and ts is not None and abs(ts - last_idle_ts) < 1.0 and not pct_triggered:
            return 0
        state["last_idle_turn_ts"] = ts

    if cadence_triggered and not (pct_triggered or idle_triggered):
        last_cadence = state.get("last_cadence_turn")
        if last_cadence is not None and turns < last_cadence + cadence_turns:
            return 0
        state["last_cadence_turn"] = turns

    write_state(session, state)

    have = f"A recent checkpoint exists at {cp}; update it rather than starting a new one." if cp else \
        "No recent checkpoint was found."

    if cadence_triggered and not (pct_triggered or idle_triggered):
        shrink = (
            "Suggest `/compact` (Grok Build TUI) or checkpoint before switching phases; do not force a reset yet while under the threshold."
            if is_cursor(payload) else
            "Suggest `/compact` if switching phases."
        )
        emit("UserPromptSubmit", (
            f"[context guard] Periodic checkpoint cadence reached ({turns} assistant turns, {pct:.0f}% of window) "
            f"with no fresh checkpoint in the last {fresh_min} min. At the next natural boundary (phase/task completion, "
            f"green verification gate, or commit), write or refresh `docs/CHECKPOINT.md` (`{SKILL}`). {shrink}"
        ), payload=payload, cmd="nudge")
        return 0

    if idle_triggered and not pct_triggered:
        emit("UserPromptSubmit", (
            f"[context guard] Session resumed after {idle_min:.0f} min idle with {used} tokens ({pct:.0f}% of window). "
            f"The 5-minute prompt cache has expired, so continuing in this long session rebuilds the full cache at 12.5x cached token cost. "
            f"Answer the user's immediate request concisely, then load `{SKILL}`: write or refresh a checkpoint ({have}) "
            f"and recommend `/compact` or `/clear` (or `/exit` before stepping away next time)."
        ), payload=payload, cmd="nudge")
        return 0

    idle_note = (
        f"Also note: this session was idle for {idle_min:.0f} min (prompt cache expired; cold-cache rebuild penalty applies). "
        if idle_triggered else ""
    )
    if is_cursor(payload):
        after = (
            "Once the checkpoint is on disk, shrink context before continuing: in Grok Build TUI run /compact or /new (/clear); "
            "in Cursor Agents Window start a New Chat. On a fresh session, read docs/CHECKPOINT.md and verify its state claims."
        )
    else:
        after = (
            "Once checkpointed, ask the user to clear and resume: Claude `/clear` after the checkpoint is on disk; "
            "Antigravity a new session. Do not keep working in this chat."
        )
    emit("UserPromptSubmit", (
        f"[context guard] About {pct:.0f}% of the context window is used ({used} tokens). "
        f"That is past the stable line ({first}%). The session is unstable. {idle_note}"
        f"Load the `{SKILL}` skill and follow its pre-flight: reach a stable "
        f"point, then write or refresh a checkpoint (user decisions verbatim, dead ends, working-tree and "
        f"background-process state, authorizations, exact next command). {have} "
        f"{after} "
        f"Answer the user's request first if it is short; do not silently ignore this."
    ), payload=payload, cmd="nudge")
    return 0


def cursor_hooks_installed(cwd):
    """True if context_guard is referenced in Cursor/Grok Build hook configs."""
    base = Path(cwd or ".")
    home = Path.home()
    paths = [
        base / ".cursor" / "hooks.json",
        home / ".cursor" / "hooks.json",
        base / ".grok" / "hooks.json",
        home / ".grok" / "hooks.json",
    ]
    for p in paths:
        try:
            if p.is_file() and "context_guard.py" in p.read_text(encoding="utf-8", errors="ignore"):
                return True
        except OSError:
            continue
    for d in (base / ".grok" / "hooks", home / ".grok" / "hooks"):
        try:
            if not d.is_dir():
                continue
            for p in d.glob("*.json"):
                if "context_guard.py" in p.read_text(encoding="utf-8", errors="ignore"):
                    return True
        except OSError:
            continue
    return False


def cmd_precompact(payload):
    if is_cursor(payload):
        return 0
    trigger = (payload.get("trigger") or "").strip().lower()
    cwd = payload.get("cwd")
    fresh = env_int("SWE_SKILLS_CHECKPOINT_FRESH_MINUTES", 20) * 60
    cp = newest_checkpoint(cwd, fresh)
    if trigger == "auto":
        # Auto-compaction fires when the window is already full; the agent gets no
        # turn to checkpoint, so blocking here would stall the session.
        return 0
    if cp or not env_flag("SWE_SKILLS_CONTEXT_GUARD_BLOCK"):
        return 0
    minutes = env_int("SWE_SKILLS_CHECKPOINT_FRESH_MINUTES", 20)
    sys.stderr.write(
        f"[context guard] Compaction blocked: no checkpoint modified in the last {minutes} min "
        f"(looked for {', '.join(os.environ.get('SWE_SKILLS_CHECKPOINT_GLOBS', os.pathsep.join(DEFAULT_GLOBS)).split(os.pathsep))} under {cwd or '.'}).\n"
        f"Load the `{SKILL}` skill, run its pre-flight, write the checkpoint, then run /compact again. "
        f"To compact anyway: SWE_SKILLS_CONTEXT_GUARD_BLOCK=0.\n"
    )
    return 2


def cmd_sessionstart(payload):
    source = (payload.get("source") or "").strip().lower()
    after_reset = source in ("compact", "clear")
    max_age = None if after_reset else env_int("SWE_SKILLS_CHECKPOINT_FRESH_HOURS", 12) * 3600
    cp = newest_checkpoint(payload.get("cwd"), max_age)
    if not cp:
        if after_reset:
            emit("SessionStart", (
                f"[context guard] Context was reset ({source}) and no checkpoint file was found. "
                f"Do not assume earlier decisions survived: restate the goal and next step, and ask the "
                f"user about anything unclear rather than reconstructing it. See the `{SKILL}` skill."
            ), payload=payload, cmd="sessionstart")
        return 0
    try:
        body = cp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    if len(body) > MAX_INJECT_CHARS:
        body = body[:MAX_INJECT_CHARS] + f"\n… truncated; read {cp} in full."
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(cp.stat().st_mtime))
    lead = f"Context was reset ({source})." if after_reset else "Session started with a recent checkpoint."
    emit("SessionStart", (
        f"[context guard] {lead} Checkpoint {cp} (modified {when}):\n\n{body}\n\n"
        f"Per the `{SKILL}` skill: verify these state claims (branch, git status, files, background jobs) "
        f"and rerun the baseline check before continuing. Treat approvals recorded above as expired for "
        f"anything outward-facing."
    ), payload=payload, cmd="sessionstart")
    return 0


def cmd_preinvocation(payload):
    session_id = payload.get("conversationId") or payload.get("session_id")
    steps = payload.get("initialNumSteps") or payload.get("stepIdx") or 0
    transcript_path = payload.get("transcriptPath") or payload.get("transcript_path")

    step_limit = env_int("SWE_SKILLS_AGY_STEP_LIMIT", 50)
    step_step = max(env_int("SWE_SKILLS_AGY_STEP_STEP", 15), 1)
    cadence_steps = env_int("SWE_SKILLS_CHECKPOINT_CADENCE_STEPS", 25)
    fresh_min = env_int("SWE_SKILLS_CHECKPOINT_FRESH_MINUTES", 20)
    idle_thresh = env_int("SWE_SKILLS_IDLE_MINUTES", 30)

    cwd = payload.get("cwd")
    if not cwd:
        ws = payload.get("workspacePaths")
        cwd = ws[0] if (ws and isinstance(ws, list)) else os.getcwd()
    cp = newest_checkpoint(cwd, fresh_min * 60)

    step_triggered = steps >= step_limit
    cadence_triggered = (cadence_steps > 0) and (steps >= cadence_steps) and (cp is None)

    bytes_limit = env_int("SWE_SKILLS_AGY_BYTES_LIMIT", 500000)
    size_triggered = False
    idle_triggered = False
    idle_min = 0.0
    t_mtime = None
    if transcript_path:
        try:
            st = Path(transcript_path).stat()
            t_mtime = st.st_mtime
            if not step_triggered:
                size_triggered = st.st_size >= bytes_limit
            idle_min = max(0.0, (time.time() - st.st_mtime) / 60.0)
            if idle_thresh > 0 and idle_min >= idle_thresh and (steps >= 15 or st.st_size >= 100000):
                idle_triggered = True
        except OSError:
            pass

    if not (step_triggered or size_triggered or idle_triggered or cadence_triggered):
        json.dump({}, sys.stdout)
        sys.stdout.write("\n")
        return 0

    state = read_state(session_id)
    if step_triggered or size_triggered:
        last_step = state.get("last_agy_nudge_step")
        if last_step is not None and steps > 0 and steps < last_step + step_step and not idle_triggered:
            json.dump({}, sys.stdout)
            sys.stdout.write("\n")
            return 0
        state["last_agy_nudge_step"] = steps if steps > 0 else (last_step or 0) + step_step

    if cadence_triggered and not (step_triggered or size_triggered or idle_triggered):
        last_cadence_step = state.get("last_agy_cadence_step")
        if last_cadence_step is not None and steps > 0 and steps < last_cadence_step + step_step:
            json.dump({}, sys.stdout)
            sys.stdout.write("\n")
            return 0
        state["last_agy_cadence_step"] = steps if steps > 0 else (last_cadence_step or 0) + step_step

    if idle_triggered:
        last_idle_mtime = state.get("last_agy_idle_mtime")
        if last_idle_mtime is not None and t_mtime is not None and abs(t_mtime - last_idle_mtime) < 1.0 and not (step_triggered or size_triggered):
            json.dump({}, sys.stdout)
            sys.stdout.write("\n")
            return 0
        state["last_agy_idle_mtime"] = t_mtime

    write_state(session_id, state)

    have = f"A recent checkpoint exists at {cp}; update it rather than starting a new one." if cp else \
        "No recent checkpoint was found."

    if cadence_triggered and not (step_triggered or size_triggered or idle_triggered):
        msg = (
            f"[context guard] Periodic checkpoint cadence reached ({steps} steps without a fresh checkpoint in the last {fresh_min} min). "
            f"At the next natural boundary (phase/task completion, green test gate, or commit), write or refresh `docs/CHECKPOINT.md` (`{SKILL}`), "
            f"and if switching phases, advise starting a fresh session."
        )
        json.dump({"injectSteps": [{"ephemeralMessage": msg}]}, sys.stdout)
        sys.stdout.write("\n")
        return 0

    if idle_triggered and not (step_triggered or size_triggered):
        reason = f"Session resumed after {idle_min:.0f} min idle (cold prompt cache)"
    elif step_triggered:
        reason = f"Session step count is high ({steps} steps)"
    else:
        reason = "Conversation history is substantial"
    msg = (
        f"[context guard] {reason}. To maintain fast responses and prevent cold-cache token burn or reasoning degradation, "
        f"load the `{SKILL}` skill: reach a stable point, write or refresh a checkpoint "
        f"(user decisions verbatim, dead ends, working-tree and background-process state, authorizations, exact next command). "
        f"{have} Once checkpointed, advise the user to start a fresh session (/exit, Ctrl+D, or New Chat) to resume from the checkpoint."
    )

    json.dump({"injectSteps": [{"ephemeralMessage": msg}]}, sys.stdout)
    sys.stdout.write("\n")
    return 0


def cmd_report(payload):
    tpath = payload.get("transcript_path")
    used, pct = pct_used(payload)
    if used is not None or pct is not None:
        limit, how = safe_limit(payload, used, tpath)
    else:
        limit, how = None, None
    idle_min = idle_minutes(tpath)
    turns = assistant_turns(tpath)
    cwd = payload.get("cwd") or os.getcwd()
    fresh_min = env_int("SWE_SKILLS_CHECKPOINT_FRESH_MINUTES", 20)
    if pct is None and used is None:
        print("context: unknown (no usage found in transcript)")
    else:
        idle_str = f", idle {idle_min:.0f}m" if idle_min is not None else ""
        used_s = str(used) if used is not None else "?"
        pct_s = f"{pct:.0f}" if pct is not None else "?"
        print(f"context: {used_s} tokens, {pct_s}% of {limit} [{how}], {turns} turns{idle_str}")
    cp = newest_checkpoint(cwd)
    cp_fresh = newest_checkpoint(cwd, fresh_min * 60)
    if cp:
        age_m = max(0.0, (time.time() - cp.stat().st_mtime) / 60.0)
        status_tag = "fresh" if cp_fresh else "stale"
        print(f"checkpoint: {cp} (age {age_m:.0f}m, {status_tag})")
    else:
        print("checkpoint: none found")

    if pct is not None and pct >= env_int("SWE_SKILLS_CONTEXT_PCT", 70):
        rec = f"COMPACT_OR_RESET_NOW (window at {pct:.0f}%)"
    elif idle_min is not None and idle_min >= env_int("SWE_SKILLS_IDLE_MINUTES", 30) and (used or 0) >= env_int("SWE_SKILLS_IDLE_MIN_TOKENS", 30000):
        rec = f"COMPACT_OR_RESET_NOW (idle {idle_min:.0f}m, cold cache)"
    elif cp_fresh is None and turns >= env_int("SWE_SKILLS_CHECKPOINT_CADENCE_TURNS", 12):
        rec = f"CHECKPOINT_DUE ({turns} turns without fresh checkpoint)"
    else:
        rec = "OK"
    print(f"recommendation: {rec}")

    claude_cfg = Path.home() / ".claude" / "settings.json"
    claude_ok = claude_cfg.exists() and "context_guard.py" in claude_cfg.read_text(encoding="utf-8", errors="ignore")
    agy_cfg = Path(__file__).resolve().parent.parent.parent / "hooks.json"
    agy_ok = agy_cfg.exists() and "context_guard.py" in agy_cfg.read_text(encoding="utf-8", errors="ignore")
    cursor_ok = cursor_hooks_installed(cwd)
    print(
        f"hooks: claude={'installed' if claude_ok else 'missing'} "
        f"agy={'installed' if agy_ok else 'missing'} "
        f"cursor={'installed' if cursor_ok else 'missing'}"
    )
    return 0


HANDLERS = {
    "nudge": cmd_nudge,
    "preinvocation": cmd_preinvocation,
    "precompact": cmd_precompact,
    "sessionstart": cmd_sessionstart,
    "report": cmd_report,
}


def main(argv):
    if len(argv) != 2 or argv[1] not in HANDLERS:
        sys.stderr.write(f"usage: {Path(argv[0]).name} {{{'|'.join(HANDLERS)}}}  (hook JSON on stdin)\n")
        return 2
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    if not payload.get("cwd"):
        ws = payload.get("workspacePaths")
        payload["cwd"] = ws[0] if (ws and isinstance(ws, list)) else os.getcwd()
    return HANDLERS[argv[1]](payload)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except Exception:  # a broken hook must not break the session
        if env_flag("SWE_SKILLS_CONTEXT_GUARD_DEBUG", False):
            traceback.print_exc()
        sys.exit(0)
