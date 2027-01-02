#!/usr/bin/env python3
"""Live and post-hoc multi-harness agent session watcher and skill-signal extractor.

Watches active or completed JSONL session logs (Antigravity, Claude Code, Codex),
detects mid-flight stalls, non-zero exits, and retry loops, extracts reusable
tooling and candidate skill signals, and redacts sensitive data before writing
reports or candidate SKILL.md drafts.

Pure Python 3 stdlib, zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "swe-skills.live-introspection/1"

# Sanitization patterns (constructed cleanly without literal user paths or tokens).
PEM_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    re.S,
)
URL_CRED_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9+.-]*://)([^/\s:@]+:[^/\s@]+)@")
TOKEN_RE = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9_]{8,}|github_pat_[A-Za-z0-9_]{10,}|glpat-[A-Za-z0-9_-]{10,}"
    r"|AIza[A-Za-z0-9_-]{16,}|ya29\.[A-Za-z0-9_.-]{16,}"
    r"|(?:sk|pk|rk)[-_][A-Za-z0-9_-]{12,}"
    r"|xox[a-z]-[A-Za-z0-9-]{10,}|(?:AKIA|ASIA)[A-Z0-9]{16}\b|hf_[A-Za-z0-9]{16,}"
    r"|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*)"
)
NAMED_SECRET_RE = re.compile(
    r"""((?:api[_-]?key|secret|token|password|passwd|authorization)["']?\s*[:=]\s*)"""
    r"""("[^"]*"|'[^']*'|(?:bearer\s+|basic\s+)?[^\s"',;}{]+)""",
    re.I,
)
UNIX_HOME_RE = re.compile(r"/(?:home|Users)/[A-Za-z0-9_.-]+")
WIN_HOME_RE = re.compile(r"[A-Za-z]:[\\/]+[Uu]sers[\\/]+[A-Za-z0-9_.-]+")
UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"
)
EXIT_CODE_TEXT_RE = re.compile(r"Command exited with code (\d+)\b")

SCRIPT_FILE_RE = re.compile(r"(?:scripts/|tools/|[A-Za-z0-9_.-]+\.(?:py|sh|mjs|ts|js))\b")
SCRIPT_TOOL_NAMES = {
    "write",
    "edit",
    "write_file",
    "edit_file",
    "create_file",
    "replace_file_content",
    "apply_patch",
}
ANTIGRAVITY_TOOL_OUTPUT_TYPES = {
    "GENERIC",
    "TOOL_RESULT",
    "TOOL_OUTPUT",
    "COMMAND_RESULT",
    "COMMAND_OUTPUT",
}
TIMEOUT_SIGNAL_RE = re.compile(
    r"\b(?:timeout|timed out|SIGTERM|SIGKILL|exit(?:ed)? with code 124|hung|deadlock)\b",
    re.I,
)
HYGIENE_SIGNAL_RE = re.compile(
    r"(?:/tmp\b|\bTMPDIR\b|hardcoded\s+path|\bredact\w*|\bsanitiz\w*|secret\s+leak|\bportability\b)",
    re.I,
)
MULTIFORMAT_SIGNAL_RE = re.compile(
    r"\b(?:jsonl|transcript_full|transcript\.jsonl|multi-format|schema|normaliz\w+|adapter)\b",
    re.I,
)
DOMAIN_ENGINE_RE = re.compile(
    r"\b(?:godot|\.tscn|\.tres|\.gd\b|sprite.?slic|canvas2d|webgl|parallax|tileset|shader|unity|unreal)\b",
    re.I,
)


def sanitize_text(text: str) -> str:
    """Redact secrets, URL credentials, home directories, UUIDs, and IPv4 addresses."""
    if not text:
        return ""
    out = PEM_KEY_RE.sub("[REDACTED_KEY]", text)
    out = URL_CRED_RE.sub(r"\1[REDACTED_CREDENTIALS]@", out)
    out = TOKEN_RE.sub("[REDACTED_TOKEN]", out)
    out = NAMED_SECRET_RE.sub(r"\1[REDACTED_SECRET]", out)
    out = WIN_HOME_RE.sub("<HOME>", out)
    out = UNIX_HOME_RE.sub("<HOME>", out)
    out = UUID_RE.sub("<UUID>", out)
    out = IPV4_RE.sub("<IP>", out)
    return out


def _is_int(value: Any) -> bool:
    """True for int values while rejecting bool (which subclasses int in Python)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _session_identity(path: Path) -> tuple[str, str]:
    """Return (short_hash, session_label) keeping UUID-redacted paths distinguishable."""
    raw = str(path)
    short_hash = hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()[:8]
    sanitized = sanitize_text(raw)
    label = f"[{short_hash}] {sanitized}" if UUID_RE.search(raw) else sanitized
    return short_hash, label


def sanitize_obj(value: Any) -> Any:
    """Recursively sanitize every string in a JSON-serializable structure."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_obj(v) for v in value]
    if isinstance(value, dict):
        return {sanitize_text(str(k)): sanitize_obj(v) for k, v in value.items()}
    return value


def parse_iso(ts: Any) -> datetime | None:
    """Parse ISO-8601 / RFC-3339 timestamps into timezone-aware UTC datetimes."""
    if not isinstance(ts, str) or not ts.strip():
        return None
    raw = ts.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def discover_logs(inputs: list[str]) -> tuple[list[Path], list[str]]:
    """Expand file and directory arguments into sorted unique JSONL file paths."""
    found: list[Path] = []
    missing: list[str] = []
    seen: set[Path] = set()
    for raw in inputs:
        p = Path(raw)
        try:
            exists = p.exists()
        except OSError:
            missing.append(raw)
            continue
        if not exists:
            missing.append(raw)
            continue
        try:
            is_file = p.is_file()
            is_dir = p.is_dir()
        except OSError:
            missing.append(raw)
            continue
        if is_file:
            try:
                resolved = p.resolve()
            except OSError:
                missing.append(raw)
                continue
            if resolved not in seen:
                seen.add(resolved)
                found.append(resolved)
        elif is_dir:
            walk_errors: list[OSError] = []
            dir_found = 0
            for dirpath, dirnames, filenames in os.walk(p, onerror=walk_errors.append):
                dirnames.sort()
                for fname in sorted(filenames):
                    if not fname.endswith(".jsonl"):
                        continue
                    child = Path(dirpath) / fname
                    try:
                        if child.is_file():
                            resolved = child.resolve()
                            if resolved not in seen:
                                seen.add(resolved)
                                found.append(resolved)
                            dir_found += 1
                    except OSError:
                        continue
            if walk_errors and dir_found == 0:
                missing.append(raw)
    found.sort(key=lambda item: (_session_identity(item)[1], _session_identity(item)[0]))
    return found, missing


def _clip(text: str, limit: int = 200) -> str:
    clean = " ".join(sanitize_text(text).split())
    if len(clean) > limit:
        return clean[:limit] + "..."
    return clean


def _extract_claude_blocks(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if isinstance(content, list):
        return [b for b in content if isinstance(b, dict)]
    return []


def _plain_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("text"):
                parts.append(str(item["text"]))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    if isinstance(content, dict) and content.get("text"):
        return str(content["text"])
    return ""


def _tool_target(args: Any) -> str:
    if not isinstance(args, dict):
        return ""
    for key in (
        "CommandLine",
        "command",
        "Path",
        "file_path",
        "path",
        "query",
        "description",
        "ToolName",
        "skill",
        "url",
    ):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _normalize_signature(tool_name: str, target: str) -> str:
    clean = sanitize_text(target)
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) > 80:
        clean = clean[:80]
    return f"{tool_name}:{clean}" if clean else tool_name


def parse_session(path: Path, *, now: datetime, stall_seconds: float) -> dict[str, Any]:
    """Parse one JSONL transcript (Antigravity, Claude Code, or Codex) into sanitized metrics."""
    format_votes: Counter[str] = Counter()
    step_count = 0
    malformed_lines = 0
    timestamps: list[datetime] = []
    tool_hist: Counter[str] = Counter()
    failures: list[dict[str, Any]] = []
    call_occurrences: dict[str, list[int]] = {}
    fail_occurrences: dict[str, list[int]] = {}
    signal_hits: dict[str, list[str]] = {
        "recurring-script-creation": [],
        "test-hang-or-timeout": [],
        "path-or-secret-leak-hygiene": [],
        "multi-format-adapter-matching": [],
        "domain-engine-pipeline": [],
    }

    session_id, session_label = _session_identity(path)
    running_steps: set[int] = set()
    unindexed_running = False
    last_event_kind: str = "unknown"
    pending_tool_call = False
    last_tool_name = "unknown"
    tool_id_map: dict[str, str] = {}

    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for line_idx, raw_line in enumerate(fh):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    rec = json.loads(stripped)
                except ValueError:
                    malformed_lines += 1
                    continue
                if not isinstance(rec, dict):
                    malformed_lines += 1
                    continue

                step_count += 1
                raw_step_index = rec.get("step_index")
                explicit_step_index = raw_step_index if _is_int(raw_step_index) else None
                step_id = explicit_step_index if explicit_step_index is not None else line_idx

                ts = parse_iso(rec.get("created_at") or rec.get("timestamp") or rec.get("time"))
                if ts is not None:
                    timestamps.append(ts)

                rec_type = str(rec.get("type") or "")
                rec_status: str | None = None
                status = rec.get("status")
                if isinstance(status, str) and status.strip():
                    rec_status = status.strip().upper()
                    if rec_status == "RUNNING":
                        if explicit_step_index is not None:
                            running_steps.add(explicit_step_index)
                        else:
                            unindexed_running = True
                    elif rec_status in ("DONE", "COMPLETED", "ERROR", "FAILED", "CANCELLED"):
                        if explicit_step_index is not None:
                            running_steps.discard(explicit_step_index)
                        else:
                            unindexed_running = False

                corpus_chunks: list[str] = []

                # --- Antigravity shape ---
                if (
                    "step_index" in rec
                    or rec_type in ("PLANNER_RESPONSE", "USER_INPUT", "SYSTEM_MESSAGE", "GENERIC")
                ):
                    format_votes["antigravity"] += 1
                    content_str = rec.get("content") if isinstance(rec.get("content"), str) else ""
                    if content_str:
                        corpus_chunks.append(content_str)

                    tool_calls = rec.get("tool_calls")
                    if isinstance(tool_calls, list) and tool_calls:
                        pending_tool_call = True
                        last_event_kind = "tool_call"
                        for tc in tool_calls:
                            if not isinstance(tc, dict):
                                continue
                            tname = str(tc.get("name") or "unknown")
                            tc_id = tc.get("id") or tc.get("call_id")
                            if isinstance(tc_id, str) and tc_id:
                                tool_id_map[tc_id] = tname
                            targs = tc.get("args")
                            target = _tool_target(targs)
                            last_tool_name = tname
                            tool_hist[tname] += 1
                            sig = _normalize_signature(tname, target)
                            call_occurrences.setdefault(sig, []).append(step_id)
                            if target:
                                corpus_chunks.append(target)
                            if tname.lower() in SCRIPT_TOOL_NAMES and SCRIPT_FILE_RE.search(target):
                                signal_hits["recurring-script-creation"].append(_clip(f"{tname} {target}", 120))
                    elif rec_type == "PLANNER_RESPONSE":
                        pending_tool_call = False
                        last_event_kind = "assistant_done"
                        if rec_status != "RUNNING":
                            unindexed_running = False
                    elif rec_type == "USER_INPUT":
                        pending_tool_call = True
                        last_event_kind = "user_input"
                    elif rec_type in ANTIGRAVITY_TOOL_OUTPUT_TYPES:
                        pending_tool_call = False
                        last_event_kind = "tool_result"

                    ref_id = rec.get("tool_call_id") or rec.get("tool_use_id") or rec.get("call_id")
                    if isinstance(ref_id, str) and ref_id in tool_id_map:
                        resolved_tool = tool_id_map[ref_id]
                    elif isinstance(rec.get("tool_name"), str) and rec.get("tool_name"):
                        resolved_tool = str(rec["tool_name"])
                    else:
                        resolved_tool = last_tool_name

                    raw_exit = rec.get("exit_code")
                    exit_code = raw_exit if _is_int(raw_exit) else None
                    if exit_code is None and content_str and rec_type in ANTIGRAVITY_TOOL_OUTPUT_TYPES:
                        m_exit = EXIT_CODE_TEXT_RE.search(content_str)
                        if m_exit:
                            exit_code = int(m_exit.group(1))
                    if _is_int(exit_code) and exit_code != 0:
                        failures.append(
                            {
                                "step": step_id,
                                "kind": "non_zero_exit",
                                "exit_code": exit_code,
                                "tool": resolved_tool,
                                "excerpt": _clip(content_str or f"exit_code={exit_code}"),
                            }
                        )
                        fsig = f"exit:{resolved_tool}:{exit_code}"
                        fail_occurrences.setdefault(fsig, []).append(step_id)
                        if exit_code == 124:
                            signal_hits["test-hang-or-timeout"].append(f"step {step_id}: exit_code 124")
                    elif rec_status in ("ERROR", "FAILED"):
                        failures.append(
                            {
                                "step": step_id,
                                "kind": "step_error",
                                "exit_code": exit_code if _is_int(exit_code) else None,
                                "tool": resolved_tool,
                                "excerpt": _clip(content_str or rec_status),
                            }
                        )
                        fsig = f"status:{resolved_tool}:{rec_status}"
                        fail_occurrences.setdefault(fsig, []).append(step_id)

                # --- Claude Code shape ---
                elif rec_type in ("user", "assistant", "attachment") or isinstance(rec.get("message"), dict):
                    format_votes["claude"] += 1
                    att = rec.get("attachment")
                    if isinstance(att, dict) and att.get("type") == "queued_command":
                        prompt = str(att.get("prompt") or "")
                        if prompt:
                            corpus_chunks.append(prompt)
                        pending_tool_call = True
                        last_event_kind = "user_input"
                    else:
                        msg = rec.get("message") if isinstance(rec.get("message"), dict) else {}
                        blocks = _extract_claude_blocks(msg.get("content"))
                        has_tool_use = False
                        has_tool_result = False
                        has_text = False
                        for blk in blocks:
                            btype = blk.get("type")
                            if btype == "tool_use":
                                has_tool_use = True
                                tname = str(blk.get("name") or "unknown")
                                tid = blk.get("id")
                                if isinstance(tid, str) and tid:
                                    tool_id_map[tid] = tname
                                tinp = blk.get("input")
                                target = _tool_target(tinp)
                                last_tool_name = tname
                                tool_hist[tname] += 1
                                sig = _normalize_signature(tname, target)
                                call_occurrences.setdefault(sig, []).append(step_id)
                                if target:
                                    corpus_chunks.append(target)
                                if tname.lower() in SCRIPT_TOOL_NAMES and SCRIPT_FILE_RE.search(target):
                                    signal_hits["recurring-script-creation"].append(_clip(f"{tname} {target}", 120))
                            elif btype == "tool_result":
                                has_tool_result = True
                                tuse_id = blk.get("tool_use_id")
                                res_tool = (
                                    tool_id_map.get(tuse_id, last_tool_name)
                                    if isinstance(tuse_id, str) and tuse_id
                                    else last_tool_name
                                )
                                text = _plain_content(blk.get("content"))
                                if text:
                                    corpus_chunks.append(text)
                                is_err = bool(blk.get("is_error"))
                                raw_code = blk.get("exit_code")
                                code = raw_code if _is_int(raw_code) else None
                                if code is None and text:
                                    m_exit = EXIT_CODE_TEXT_RE.search(text)
                                    if m_exit:
                                        code = int(m_exit.group(1))
                                if is_err or (_is_int(code) and code != 0):
                                    failures.append(
                                        {
                                            "step": step_id,
                                            "kind": "tool_error" if is_err else "non_zero_exit",
                                            "exit_code": code,
                                            "tool": res_tool,
                                            "excerpt": _clip(text or "tool error"),
                                        }
                                    )
                                    fsig = f"claude_err:{res_tool}:{code if code is not None else 'err'}"
                                    fail_occurrences.setdefault(fsig, []).append(step_id)
                                    if code == 124:
                                        signal_hits["test-hang-or-timeout"].append(f"step {step_id}: exit_code 124")
                                pending_tool_call = False
                                last_event_kind = "tool_result"
                            elif btype == "text":
                                txt = str(blk.get("text") or "")
                                if txt.strip():
                                    has_text = True
                                    corpus_chunks.append(txt)
                        if rec_type == "assistant":
                            if has_tool_use:
                                pending_tool_call = True
                                last_event_kind = "tool_call"
                            elif has_text:
                                pending_tool_call = False
                                last_event_kind = "assistant_done"
                                unindexed_running = False
                        elif rec_type == "user" and not has_tool_result:
                            pending_tool_call = True
                            last_event_kind = "user_input"

                # --- Codex / OpenAI Responses JSONL shape ---
                elif rec_type in (
                    "event_msg",
                    "response_item",
                    "item.completed",
                    "turn.completed",
                    "turn.failed",
                    "function_call",
                    "function_call_output",
                ) or rec.get("role") in ("user", "assistant", "tool"):
                    format_votes["codex"] += 1
                    payload = rec.get("payload") if isinstance(rec.get("payload"), dict) else rec
                    ptype = str(payload.get("type") or rec_type)
                    if ptype == "function_call":
                        tname = str(payload.get("name") or "unknown")
                        cid = payload.get("call_id") or payload.get("id") or rec.get("call_id")
                        if isinstance(cid, str) and cid:
                            tool_id_map[cid] = tname
                        args_raw = payload.get("arguments")
                        if isinstance(args_raw, str):
                            try:
                                args_obj = json.loads(args_raw)
                            except ValueError:
                                args_obj = {"command": args_raw}
                        else:
                            args_obj = args_raw
                        target = _tool_target(args_obj)
                        last_tool_name = tname
                        tool_hist[tname] += 1
                        sig = _normalize_signature(tname, target)
                        call_occurrences.setdefault(sig, []).append(step_id)
                        if target:
                            corpus_chunks.append(target)
                        if tname.lower() in SCRIPT_TOOL_NAMES:
                            script_target = target
                            if not script_target and isinstance(args_obj, dict):
                                for pk in ("patch", "input", "content"):
                                    pv = args_obj.get(pk)
                                    if isinstance(pv, str) and pv.strip():
                                        script_target = pv.strip()
                                        break
                            if script_target and SCRIPT_FILE_RE.search(script_target):
                                signal_hits["recurring-script-creation"].append(
                                    _clip(f"{tname} {script_target}", 120)
                                )
                        pending_tool_call = True
                        last_event_kind = "tool_call"
                    elif ptype == "function_call_output":
                        cid = payload.get("call_id") or rec.get("call_id")
                        res_tool = (
                            tool_id_map.get(cid, last_tool_name)
                            if isinstance(cid, str) and cid
                            else last_tool_name
                        )
                        out_str = str(payload.get("output") or "")
                        corpus_chunks.append(out_str)
                        raw_code = payload.get("exit_code")
                        code = raw_code if _is_int(raw_code) else None
                        if code is None and out_str:
                            m_exit = EXIT_CODE_TEXT_RE.search(out_str)
                            if m_exit:
                                code = int(m_exit.group(1))
                        if _is_int(code) and code != 0:
                            failures.append(
                                {
                                    "step": step_id,
                                    "kind": "non_zero_exit",
                                    "exit_code": code,
                                    "tool": res_tool,
                                    "excerpt": _clip(out_str),
                                }
                            )
                            fsig = f"codex_exit:{res_tool}:{code}"
                            fail_occurrences.setdefault(fsig, []).append(step_id)
                            if code == 124:
                                signal_hits["test-hang-or-timeout"].append(f"step {step_id}: exit_code 124")
                        pending_tool_call = False
                        last_event_kind = "tool_result"
                    elif ptype == "turn.failed" or payload.get("error"):
                        err_text = str(payload.get("error") or payload.get("message") or ptype)
                        corpus_chunks.append(err_text)
                        failures.append(
                            {
                                "step": step_id,
                                "kind": "turn_failed",
                                "exit_code": None,
                                "tool": last_tool_name,
                                "excerpt": _clip(err_text),
                            }
                        )
                        fsig = f"codex_fail:{last_tool_name}"
                        fail_occurrences.setdefault(fsig, []).append(step_id)
                        pending_tool_call = False
                        last_event_kind = "tool_result"
                        unindexed_running = False
                    elif ptype == "turn.completed" or payload.get("role") == "assistant":
                        txt = _plain_content(payload.get("content"))
                        if txt:
                            corpus_chunks.append(txt)
                        pending_tool_call = False
                        last_event_kind = "assistant_done"
                        unindexed_running = False
                    else:
                        txt = _plain_content(payload.get("content") or payload.get("text"))
                        if txt:
                            corpus_chunks.append(txt)

                else:
                    format_votes["generic"] += 1
                    for k in ("content", "text", "message", "error"):
                        val = rec.get(k)
                        if isinstance(val, str) and val:
                            corpus_chunks.append(val)

                # Extract pattern signals from sanitized corpus chunks.
                joined = sanitize_text("\n".join(corpus_chunks))
                if joined:
                    if TIMEOUT_SIGNAL_RE.search(joined):
                        signal_hits["test-hang-or-timeout"].append(f"step {step_id}: {_clip(joined, 90)}")
                    if HYGIENE_SIGNAL_RE.search(joined):
                        signal_hits["path-or-secret-leak-hygiene"].append(f"step {step_id}: {_clip(joined, 90)}")
                    if MULTIFORMAT_SIGNAL_RE.search(joined):
                        signal_hits["multi-format-adapter-matching"].append(f"step {step_id}: {_clip(joined, 90)}")
                    if DOMAIN_ENGINE_RE.search(joined):
                        signal_hits["domain-engine-pipeline"].append(f"step {step_id}: {_clip(joined, 90)}")
    except OSError as exc:
        return {
            "session_id": session_id,
            "session_label": session_label,
            "format": "unreadable",
            "error": sanitize_text(str(exc)),
            "step_count": 0,
            "malformed_lines": 0,
            "first_timestamp": None,
            "last_timestamp": None,
            "duration_seconds": None,
            "idle_seconds": None,
            "state": "error",
            "stalled": False,
            "stall_reason": None,
            "tool_calls_total": 0,
            "tool_histogram": {},
            "failure_count": 0,
            "failures": [],
            "retry_patterns": [],
            "signals": [],
        }

    # Compute timing & stall status.
    first_ts = min(timestamps) if timestamps else None
    last_ts = max(timestamps) if timestamps else None
    duration_seconds = (
        round((last_ts - first_ts).total_seconds(), 2)
        if first_ts is not None and last_ts is not None
        else None
    )
    idle_seconds = (
        round(max(0.0, (now - last_ts).total_seconds()), 2)
        if last_ts is not None
        else None
    )

    has_running = bool(running_steps) or unindexed_running
    stalled = False
    stall_reason: str | None = None
    if has_running:
        if idle_seconds is None:
            stalled = True
            stall_reason = "running_step_no_timestamp"
        elif idle_seconds > stall_seconds:
            stalled = True
            stall_reason = "running_step_idle_exceeded"
    elif (
        idle_seconds is not None
        and idle_seconds > stall_seconds
        and (pending_tool_call or last_event_kind in ("tool_call", "user_input"))
    ):
        stalled = True
        stall_reason = "idle_exceeded"

    if stalled:
        state = "stalled"
    elif has_running:
        state = "running"
    elif step_count > 0 and not pending_tool_call and last_event_kind == "assistant_done":
        state = "completed"
    else:
        state = "active"

    # Retry patterns: repeated identical tool calls or repeated failure signatures.
    retry_patterns: list[dict[str, Any]] = []
    for sig, steps in sorted(call_occurrences.items()):
        if len(steps) >= 2:
            tool = sig.split(":", 1)[0]
            retry_patterns.append(
                {
                    "kind": "repeated_tool_call",
                    "signature": sanitize_text(sig),
                    "tool": sanitize_text(tool),
                    "count": len(steps),
                    "first_step": steps[0],
                    "last_step": steps[-1],
                }
            )
    for sig, steps in sorted(fail_occurrences.items()):
        if len(steps) >= 2:
            parts = sig.split(":")
            tool = parts[1] if len(parts) > 1 else "unknown"
            retry_patterns.append(
                {
                    "kind": "repeated_failure",
                    "signature": sanitize_text(sig),
                    "tool": sanitize_text(tool),
                    "count": len(steps),
                    "first_step": steps[0],
                    "last_step": steps[-1],
                }
            )

    # Assemble candidate signals for this session.
    signal_catalog = {
        "recurring-script-creation": (
            "swe-skills-2",
            "Capturing Reusable Helper Scripts",
            "Multiple helper scripts were created or edited; promote reusable utilities out of ad-hoc runs.",
        ),
        "test-hang-or-timeout": (
            "swe-skills-2",
            "Guarding Against Test Hangs and Timeouts",
            "Timeout or hung-process signals appeared; enforce per-suite timeouts and non-blocking waits.",
        ),
        "path-or-secret-leak-hygiene": (
            "swe-skills-2",
            "Enforcing Path Portability and Secret Hygiene",
            "Host-path, temporary-directory, or redaction hygiene checks recurred across steps.",
        ),
        "multi-format-adapter-matching": (
            "swe-skills-2",
            "Normalizing Multi-Harness Log Formats",
            "Multiple log or schema formats were parsed; keep adapters decoupled behind a shared event model.",
        ),
        "domain-engine-pipeline": (
            "domain-skills",
            "Automating Domain Engine Asset Workflows",
            "Engine- or asset-specific pipeline steps recurred; route to the domain skill repository.",
        ),
    }

    session_signals: list[dict[str, Any]] = []
    for sig_id, hits in sorted(signal_hits.items()):
        if not hits:
            continue
        route, title, summary = signal_catalog[sig_id]
        session_signals.append(
            {
                "signal_id": sig_id,
                "route": route,
                "title": title,
                "summary": summary,
                "count": len(hits),
                "sample_evidence": hits[:3],
            }
        )
    if retry_patterns:
        total_retries = sum(r["count"] for r in retry_patterns)
        session_signals.append(
            {
                "signal_id": "breaking-tool-retry-loops",
                "route": "swe-skills-2",
                "title": "Breaking Repeated Tool Retry Loops",
                "summary": "Identical tool calls or failures repeated without converging; cap retries and diagnose root cause.",
                "count": total_retries,
                "sample_evidence": [f"{r['signature']} (x{r['count']})" for r in retry_patterns[:3]],
            }
        )
    session_signals.sort(key=lambda item: (-item["count"], item["signal_id"]))

    detected_format = format_votes.most_common(1)[0][0] if format_votes else "empty"

    return sanitize_obj(
        {
            "session_id": session_id,
            "session_label": session_label,
            "format": detected_format,
            "step_count": step_count,
            "malformed_lines": malformed_lines,
            "first_timestamp": format_iso(first_ts),
            "last_timestamp": format_iso(last_ts),
            "duration_seconds": duration_seconds,
            "idle_seconds": idle_seconds,
            "state": state,
            "stalled": stalled,
            "stall_reason": stall_reason,
            "tool_calls_total": sum(tool_hist.values()),
            "tool_histogram": dict(sorted(tool_hist.items())),
            "failure_count": len(failures),
            "failures": failures,
            "retry_patterns": retry_patterns,
            "signals": session_signals,
        }
    )


def render_candidate_skill_md(candidate: dict[str, Any]) -> str:
    """Render a strictly sanitized candidate SKILL.md skeleton."""
    slug = candidate["slug"]
    title = candidate["title"]
    route = candidate["route"]
    rationale = candidate["rationale"]
    occurrences = candidate["occurrences"]
    sessions_seen = candidate["sessions_seen"]
    evidence_lines = "\n".join(
        f"- {sanitize_text(item)}" for item in candidate.get("sample_evidence", [])[:5]
    ) or "- Observed recurring workflow evidence across sanitized logs."

    target_repo = (
        "general engineering skills repo (e.g., `swe-skills-2`)"
        if route == "swe-skills-2"
        else "domain-specific skills repository"
    )

    content = f"""---
name: {slug}
description: Use when encountering {title.lower()} across automated coding sessions, repeated tool failures, or multi-agent workflows.
---

# {title}

## Overview

{rationale}

**Recommended destination:** Route to the {target_repo}.

## Observed Evidence (Sanitized)

- **Occurrences:** {occurrences}
- **Sessions observed:** {sessions_seen}
{evidence_lines}

## Candidate Rules

1. Measure and verify the triggering failure mode before applying a workaround.
2. Cap retries and isolate side effects in deterministic, testable helper scripts.
3. Keep paths portable and redact machine-local identifiers before persisting outputs.

## Verification Checklist

- Confirm at least two independent cases before promoting this draft into a permanent skill.
- Replace draft rules with concrete commands, failure modes, and a pressure-test scenario.
- Run skill lint and unit tests before opening a pull request.
"""
    return sanitize_text(content)


def write_atomic(dest: Path, content: str) -> None:
    """Write file atomically using a unique 0600 sibling temp file (never /tmp)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            fh.write(content)
            fh.flush()
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, dest)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def build_report(
    log_files: list[Path],
    *,
    cycle: int,
    stall_seconds: float,
    now: datetime,
    draft_dir: Path | None = None,
    min_signal_count: int = 2,
) -> dict[str, Any]:
    """Scan all log files, aggregate sanitized telemetry, and optionally emit skill drafts."""
    sessions = [parse_session(p, now=now, stall_seconds=stall_seconds) for p in log_files]
    sessions.sort(key=lambda s: (s["session_label"], s["session_id"]))

    agg_tools: Counter[str] = Counter()
    agg_signals: dict[str, dict[str, Any]] = {}
    for sess in sessions:
        for tname, count in sess["tool_histogram"].items():
            agg_tools[tname] += count
        for sig in sess["signals"]:
            sid = sig["signal_id"]
            entry = agg_signals.setdefault(
                sid,
                {
                    "slug": sid,
                    "title": sig["title"],
                    "route": sig["route"],
                    "rationale": sig["summary"],
                    "occurrences": 0,
                    "sessions_seen": 0,
                    "sample_evidence": [],
                },
            )
            entry["occurrences"] += sig["count"]
            entry["sessions_seen"] += 1
            for ev in sig.get("sample_evidence", []):
                if len(entry["sample_evidence"]) < 5 and ev not in entry["sample_evidence"]:
                    entry["sample_evidence"].append(ev)

    candidates = sorted(
        agg_signals.values(),
        key=lambda item: (-item["occurrences"], item["slug"]),
    )

    drafts_written: list[str] = []
    if draft_dir is not None:
        for cand in candidates:
            if cand["occurrences"] >= min_signal_count:
                rel_name = f"{cand['slug']}/SKILL.md"
                out_file = draft_dir / rel_name
                write_atomic(out_file, render_candidate_skill_md(cand))
                cand["draft_file"] = rel_name
                drafts_written.append(rel_name)

    report = {
        "schema": SCHEMA_VERSION,
        "cycle": cycle,
        "stall_seconds": stall_seconds,
        "session_count": len(sessions),
        "stalled_count": sum(1 for s in sessions if s["stalled"]),
        "total_steps": sum(s["step_count"] for s in sessions),
        "total_failures": sum(s["failure_count"] for s in sessions),
        "aggregate_tool_histogram": dict(sorted(agg_tools.items())),
        "sessions": sessions,
        "candidate_skills": candidates,
        "drafts_written": sorted(drafts_written),
    }
    return sanitize_obj(report)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Watch live or completed agent session JSONL logs and extract sanitized telemetry and candidate skills."
    )
    parser.add_argument(
        "--logs",
        nargs="+",
        required=True,
        help="One or more JSONL transcript files or directories containing *.jsonl logs.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Run a single inspection pass (default).")
    mode.add_argument("--watch", action="store_true", help="Poll logs in a bounded watch loop.")
    parser.add_argument(
        "--interval",
        type=float,
        default=30.0,
        help="Seconds between watch cycles (default: 30).",
    )
    parser.add_argument(
        "--max-cycles",
        type=int,
        default=20,
        help="Maximum number of watch cycles before exiting cleanly (default: 20).",
    )
    parser.add_argument(
        "--stall-seconds",
        type=float,
        default=180.0,
        help="Idle threshold in seconds to flag an unfinished session as stalled (default: 180).",
    )
    parser.add_argument("--out", type=Path, help="Write deterministic sanitized JSON report to this path.")
    parser.add_argument(
        "--draft-dir",
        type=Path,
        help="Directory where sanitized candidate SKILL.md skeletons will be generated.",
    )
    parser.add_argument(
        "--min-signal-count",
        type=int,
        default=2,
        help="Minimum signal occurrences required to emit a candidate skill draft (default: 2).",
    )
    parser.add_argument(
        "--now",
        type=str,
        default=None,
        help="Optional ISO-8601 UTC timestamp override for deterministic stall evaluation.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_cycles < 1:
        print("--max-cycles must be >= 1", file=sys.stderr)
        return 2
    if args.interval < 0:
        print("--interval must be >= 0", file=sys.stderr)
        return 2
    if args.stall_seconds < 0:
        print("--stall-seconds must be >= 0", file=sys.stderr)
        return 2
    if args.min_signal_count < 1:
        print("--min-signal-count must be >= 1", file=sys.stderr)
        return 2

    fixed_now: datetime | None = None
    if args.now is not None:
        fixed_now = parse_iso(args.now)
        if fixed_now is None:
            print(f"invalid --now timestamp: {args.now}", file=sys.stderr)
            return 2

    cycles = args.max_cycles if args.watch else 1
    last_report: dict[str, Any] | None = None

    try:
        for cycle in range(1, cycles + 1):
            log_files, missing = discover_logs(args.logs)
            if missing and not log_files:
                print(
                    f"no readable log inputs found (missing: {', '.join(sanitize_text(m) for m in missing)})",
                    file=sys.stderr,
                )
                return 2

            now = fixed_now if fixed_now is not None else datetime.now(timezone.utc)
            report = build_report(
                log_files,
                cycle=cycle,
                stall_seconds=args.stall_seconds,
                now=now,
                draft_dir=args.draft_dir,
                min_signal_count=args.min_signal_count,
            )
            last_report = report
            rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"

            if args.out is not None:
                write_atomic(args.out, rendered)
            if args.watch:
                print(
                    f"cycle={cycle}/{cycles} sessions={report['session_count']} "
                    f"stalled={report['stalled_count']} failures={report['total_failures']} "
                    f"candidates={len(report['candidate_skills'])}"
                )
            elif args.out is None:
                sys.stdout.write(rendered)

            if args.watch and cycle < cycles and args.interval > 0:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        if args.watch:
            print("watch interrupted", file=sys.stderr)
        return 130

    return 0 if last_report is not None else 1


if __name__ == "__main__":
    sys.exit(main())
