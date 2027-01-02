#!/usr/bin/env python3
"""Incremental, privacy-bounded watcher for live coding-agent session logs.

Implements the deterministic 5-stage loop:
    build_index -> save_cursor -> extract_events -> infer_candidates -> persist_candidates

Pure Python standard library only. Never follows symlinks and redacts secrets,
tokens, PEM blocks, and personal home paths before persisting candidate skills.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

DEFAULT_STATE_PATH = Path("~/.local/state/session-introspector/state.json")
DEFAULT_OUT_DIR = Path("~/.local/state/session-introspector/candidates")
DEFAULT_ROOT_CANDIDATES = (
    "~/.codex/sessions",
    "~/.claude/projects",
    "~/.gemini/antigravity/brain",
)

ELIGIBLE_EXTENSIONS = {".jsonl", ".json"}
FAILURE_TEXT_RE = re.compile(
    r"(?:\btraceback\b|\bfailed\b|\berror\s*:|\bexception\b|\bpermission denied\b"
    r"|\bcommand not found\b|\bnon-zero exit\b|\bexit code\s+[1-9]\d*)",
    re.IGNORECASE,
)

# Secret redaction patterns (order matters: PEM and named assignments first).
PEM_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    re.DOTALL,
)
AUTH_HEADER_RE = re.compile(
    r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}",
    re.IGNORECASE,
)
NAMED_SECRET_RE = re.compile(
    r"""((?:api[_-]?key|access[_-]?token|refresh[_-]?token|secret|token|password|passwd|auth(?:orization)?|credential)s?["']?\s*[:=]\s*)"""
    r"""("[^"]*"|'[^']*'|(?:bearer\s+|basic\s+)?[^\s"',;}{]+)""",
    re.IGNORECASE,
)
KNOWN_KEY_RE = re.compile(
    r"\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{12,}"
    r"|\bgh[pousr]_[A-Za-z0-9_]{16,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{16,}"
    r"|\bglpat-[A-Za-z0-9_-]{12,}"
    r"|\bAIza[A-Za-z0-9_-]{20,}"
    r"|\bya29\.[A-Za-z0-9_-]{16,}"
    r"|\bxox[a-z]-[A-Za-z0-9-]{10,}"
    r"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    r"|\bhf_[A-Za-z0-9]{16,}"
    r"|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*",
)
HEX_SECRET_RE = re.compile(r"\b[0-9a-fA-F]{32,}\b")
BASE64_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/=_-]{36,}(?![A-Za-z0-9+/=_-])")
HOME_PATH_RE = re.compile(r"(?:/home/[A-Za-z0-9_.-]+|/Users/[A-Za-z0-9_.-]+|[A-Za-z]:\\Users\\[A-Za-z0-9_.-]+)")

RETRY_WORDS = ("retry", "re-run", "rerun", "again")
COMMAND_FIELD_KEYS = ("command", "cmd", "CommandLine", "shell_command")
WRITE_LIKE_TOOLS = {
    "edit",
    "edit_file",
    "write",
    "write_file",
    "replace_file_content",
    "multi_replace_file_content",
    "apply_patch",
    "patch",
}


def _looks_like_secret_token(token: str) -> bool:
    """Return True if a long alphanumeric/base64 token looks like a secret rather than a path/slug."""
    if token.startswith(("/", "~/", "http://", "https://")) or "://" in token:
        return False
    # Kebab-case skill slugs or identifier chains without digits/mixed case are usually safe words.
    if "/" not in token and "+" not in token and "=" not in token:
        has_upper = any(c.isupper() for c in token)
        has_lower = any(c.islower() for c in token)
        has_digit = any(c.isdigit() for c in token)
        if not (has_digit and (has_upper or has_lower)):
            return False
    # Standard base64 with padding or '+' or high length without multiple short path segments.
    if "/" in token and not ("+" in token or token.endswith("=")):
        parts = [p for p in token.split("/") if p]
        if len(parts) >= 3 and all(len(p) < 20 for p in parts):
            return False
    return True


def redact_text(text: str) -> str:
    """Redact PEM keys, Bearer/API tokens, long hex/base64 secrets, and personal home paths."""
    if not text:
        return ""
    cleaned = PEM_RE.sub("[REDACTED_PEM]", text)
    cleaned = AUTH_HEADER_RE.sub(r"\1 [REDACTED]", cleaned)
    cleaned = NAMED_SECRET_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = KNOWN_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = HEX_SECRET_RE.sub("[REDACTED_HEX]", cleaned)
    cleaned = BASE64_TOKEN_RE.sub(
        lambda m: "[REDACTED_TOKEN]" if _looks_like_secret_token(m.group(0)) else m.group(0),
        cleaned,
    )
    cleaned = HOME_PATH_RE.sub("~", cleaned)
    return cleaned


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "unnamed-pattern"


def _anonymize_session_id(path_str: str) -> str:
    stem = _slugify(Path(path_str).stem)[:24]
    digest = hashlib.sha256(path_str.encode("utf-8", errors="replace")).hexdigest()[:8]
    return f"{stem}-{digest}" if stem else digest


def load_state(state_path: Path) -> dict[str, Any]:
    """Load persisted cursor state or return an empty initial state."""
    if not state_path.exists():
        return {"version": 1, "files": {}, "patterns": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "files": {}, "patterns": {}}
    if not isinstance(data, dict):
        return {"version": 1, "files": {}, "patterns": {}}
    files = data.get("files") if isinstance(data.get("files"), dict) else {}
    patterns = data.get("patterns") if isinstance(data.get("patterns"), dict) else {}
    return {"version": 1, "files": files, "patterns": patterns}


def save_cursor(state_path: Path, state: dict[str, Any]) -> None:
    """Atomically write cursor state using a sibling temporary file and os.replace."""
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".state.", suffix=".tmp", dir=str(state_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, state_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def build_index(roots: list[Path], state: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Stage 1: Walk roots safely without following symlinks and collect changed/new log files."""
    known_files = (state or {}).get("files", {})
    entries: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    for raw_root in roots:
        root = Path(os.path.expanduser(str(raw_root)))
        if not root.exists() or root.is_symlink() or not root.is_dir():
            continue

        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            current_dir = Path(dirpath)
            # Prune symlinked or hidden state directories in-place.
            dirnames[:] = sorted(
                d for d in dirnames
                if not (current_dir / d).is_symlink() and not d.startswith(".")
            )
            for fname in sorted(filenames):
                if fname.startswith(".") or fname in ("state.json", "candidates.jsonl"):
                    continue
                fpath = current_dir / fname
                if fpath.is_symlink():
                    continue
                if fpath.suffix.lower() not in ELIGIBLE_EXTENSIONS:
                    continue
                try:
                    st = fpath.lstat()
                except OSError:
                    continue
                if not os.path.isfile(fpath):
                    continue

                abs_path = os.path.abspath(str(fpath))
                if abs_path in seen_paths:
                    continue
                seen_paths.add(abs_path)

                prev = known_files.get(abs_path, {})
                prev_offset = int(prev.get("offset", 0))
                prev_size = int(prev.get("size", -1))
                prev_mtime = int(prev.get("mtime_ns", -1))

                if st.st_size < prev_offset:
                    prev_offset = 0

                fmt = "jsonl" if fpath.suffix.lower() == ".jsonl" else "json"
                changed = (
                    abs_path not in known_files
                    or st.st_size != prev_size
                    or st.st_mtime_ns != prev_mtime
                    or prev_offset < st.st_size
                )
                if changed:
                    entries.append(
                        {
                            "path": abs_path,
                            "format": fmt,
                            "size": st.st_size,
                            "mtime_ns": st.st_mtime_ns,
                            "offset": prev_offset,
                            "seen_count": int(prev.get("seen_count", 0)) if st.st_size >= prev_size else 0,
                        }
                    )

    entries.sort(key=lambda item: item["path"])
    return entries


def _extract_command_verb(raw_cmd: str) -> str:
    """Extract normalized primary command verb (e.g. 'pytest', 'git-status') without args/secrets."""
    cleaned = redact_text(raw_cmd).strip()
    if not cleaned:
        return ""
    try:
        tokens = shlex.split(cleaned)
    except ValueError:
        tokens = cleaned.split()
    if not tokens:
        return ""
    idx = 0
    while idx < len(tokens) and "=" in tokens[idx] and not tokens[idx].startswith("-"):
        idx += 1
    if idx >= len(tokens):
        return ""
    cmd = Path(tokens[idx]).name.lower()
    if cmd in ("python", "python3") and idx + 2 < len(tokens) and tokens[idx + 1] == "-m":
        return _slugify(tokens[idx + 2])
    if cmd in ("git", "npm", "cargo", "pytest", "docker", "make") and idx + 1 < len(tokens):
        nxt = tokens[idx + 1]
        if not nxt.startswith("-") and "/" not in nxt:
            return _slugify(f"{cmd}-{nxt}")
    return _slugify(cmd)


def _find_command_in_obj(obj: Any) -> str:
    if isinstance(obj, str):
        stripped = obj.strip()
        if stripped.startswith("{"):
            try:
                obj = json.loads(stripped)
            except ValueError:
                return ""
        else:
            return ""
    if isinstance(obj, dict):
        for key in COMMAND_FIELD_KEYS:
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return ""


def _parse_record_events(record: Any, session_id: str) -> list[dict[str, Any]]:
    """Normalize a single JSON object from Codex, Claude, AGY, Grok, or generic logs into events."""
    if not isinstance(record, dict):
        return []

    parsed: list[dict[str, Any]] = []
    tools: list[tuple[str, str]] = []
    output_texts: list[str] = []
    is_failure = False

    # Check explicit failure flags on top-level record.
    status_val = str(record.get("status") or "").strip().lower()
    if record.get("is_error") is True or record.get("error"):
        is_failure = True
        if record.get("error"):
            output_texts.append(str(record.get("error")))
    if status_val in ("error", "failed", "failure"):
        is_failure = True
    exit_code = record.get("exit_code")
    if isinstance(exit_code, int) and exit_code != 0:
        is_failure = True

    # 1. Claude Code message.content blocks
    message = record.get("message")
    if isinstance(message, dict) and isinstance(message.get("content"), list):
        for block in message["content"]:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "tool_use":
                tname = str(block.get("name") or "tool")
                cmd = _find_command_in_obj(block.get("input"))
                tools.append((tname, _extract_command_verb(cmd) if cmd else ""))
            elif btype == "tool_result":
                if block.get("is_error") is True:
                    is_failure = True
                content = block.get("content")
                if isinstance(content, str):
                    output_texts.append(content)
                elif isinstance(content, list):
                    for part in content:
                        if isinstance(part, dict) and part.get("type") == "text":
                            output_texts.append(str(part.get("text") or ""))

    # 2. AGY transcript_full.jsonl tool_calls
    if isinstance(record.get("tool_calls"), list):
        for tc in record["tool_calls"]:
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
            tname = str(tc.get("name") or fn.get("name") or "tool")
            raw_args = tc.get("args") or tc.get("arguments") or fn.get("arguments")
            cmd = _find_command_in_obj(raw_args)
            tools.append((tname, _extract_command_verb(cmd) if cmd else ""))

    # 3. Codex CLI response_item / event_msg
    payload = record.get("payload")
    if isinstance(payload, dict):
        ptype = payload.get("type")
        if ptype in ("function_call", "custom_tool_call"):
            tname = str(payload.get("name") or "tool")
            cmd = _find_command_in_obj(payload.get("arguments") or payload.get("input"))
            tools.append((tname, _extract_command_verb(cmd) if cmd else ""))
        elif ptype in ("function_call_output", "custom_tool_call_output", "exec_command_end"):
            out = str(payload.get("output") or payload.get("formatted_output") or "")
            if out:
                output_texts.append(out)
            p_exit = payload.get("exit_code")
            if isinstance(p_exit, int) and p_exit != 0:
                is_failure = True

    # 4. Generic / Grok flat record
    flat_tool = record.get("tool_name") or record.get("tool") or (record.get("name") if record.get("role") == "tool" else None)
    if flat_tool and not tools:
        cmd = _find_command_in_obj(record) or _find_command_in_obj(record.get("args") or record.get("input"))
        tools.append((str(flat_tool), _extract_command_verb(cmd) if cmd else ""))

    if not tools and _find_command_in_obj(record):
        cmd = _find_command_in_obj(record)
        tools.append(("command", _extract_command_verb(cmd)))

    for field in ("output", "result", "stderr", "error_message"):
        val = record.get(field)
        if isinstance(val, str) and val:
            output_texts.append(val)

    # Note: Do NOT store raw user prompts; inspect tool outputs only for failure markers.
    joined_output = redact_text(" ".join(output_texts))
    if joined_output and FAILURE_TEXT_RE.search(joined_output):
        is_failure = True
    is_retry = bool(record.get("retry")) or any(w in joined_output.lower() for w in RETRY_WORDS)

    if tools:
        for tname, verb in tools:
            norm_tool = _slugify(tname)
            action = f"{norm_tool}:{verb}" if verb else norm_tool
            summary_bits = [f"tool={norm_tool}"]
            if verb:
                summary_bits.append(f"verb={verb}")
            summary_bits.append("status=fail" if is_failure else "status=ok")
            if is_retry:
                summary_bits.append("retry=true")
            if is_failure and joined_output:
                snippet = re.sub(r"\s+", " ", joined_output).strip()[:80]
                summary_bits.append(f"msg={snippet}")
            parsed.append(
                {
                    "session_id": session_id,
                    "tool": norm_tool,
                    "verb": verb,
                    "action": action,
                    "is_failure": is_failure,
                    "is_retry": is_retry,
                    "summary": redact_text(" ".join(summary_bits))[:160],
                }
            )
    elif is_failure:
        snippet = re.sub(r"\s+", " ", joined_output).strip()[:80]
        parsed.append(
            {
                "session_id": session_id,
                "tool": "tool-result",
                "verb": "",
                "action": "tool-result",
                "is_failure": True,
                "is_retry": is_retry,
                "summary": redact_text(f"tool=tool-result status=fail msg={snippet}")[:160],
            }
        )
    elif joined_output and record.get("role") == "tool":
        parsed.append(
            {
                "session_id": session_id,
                "tool": "tool-result",
                "verb": "",
                "action": "tool-result",
                "is_failure": False,
                "is_retry": is_retry,
                "summary": redact_text("tool=tool-result status=ok")[:160],
            }
        )

    return parsed


def _iter_json_records(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ("events", "messages", "turns", "conversation", "items", "steps"):
            seq = data.get(key)
            if isinstance(seq, list):
                return [item for item in seq if isinstance(item, dict)]
        return [data]
    return []


def extract_events(
    index_entries: list[dict[str, Any]],
    state: dict[str, Any],
    max_lines: int = 500,
) -> list[dict[str, Any]]:
    """Stage 3: Incrementally parse bounded new lines/items from indexed files."""
    all_events: list[dict[str, Any]] = []
    files_state = state.setdefault("files", {})

    for entry in index_entries:
        fpath = entry["path"]
        fmt = entry["format"]
        offset = int(entry.get("offset", 0))
        session_id = _anonymize_session_id(fpath)

        if fmt == "jsonl":
            new_offset = offset
            lines_read = 0
            try:
                with open(fpath, "rb") as handle:
                    handle.seek(offset)
                    while lines_read < max_lines:
                        raw_line = handle.readline()
                        if not raw_line:
                            break
                        text_line = raw_line.decode("utf-8", errors="replace").strip()
                        if not text_line:
                            new_offset = handle.tell()
                            continue
                        try:
                            record = json.loads(text_line)
                        except ValueError:
                            # Stop before incomplete trailing line without newline so next cycle retries it.
                            if not raw_line.endswith(b"\n"):
                                break
                            new_offset = handle.tell()
                            lines_read += 1
                            continue
                        new_offset = handle.tell()
                        lines_read += 1
                        all_events.extend(_parse_record_events(record, session_id))
            except OSError:
                continue

            files_state[fpath] = {
                "offset": new_offset,
                "size": entry["size"],
                "mtime_ns": entry["mtime_ns"],
                "seen_count": int(entry.get("seen_count", 0)) + lines_read,
            }

        else:  # json (e.g. Grok export)
            try:
                raw_text = Path(fpath).read_text(encoding="utf-8", errors="replace")
                data = json.loads(raw_text)
            except (OSError, ValueError):
                continue

            records = _iter_json_records(data)
            seen = int(entry.get("seen_count", 0))
            if len(records) < seen:
                seen = 0
            slice_end = min(len(records), seen + max_lines)
            for record in records[seen:slice_end]:
                all_events.extend(_parse_record_events(record, session_id))

            files_state[fpath] = {
                "offset": entry["size"],
                "size": entry["size"],
                "mtime_ns": entry["mtime_ns"],
                "seen_count": slice_end,
            }

    return all_events


def infer_candidates(
    events: list[dict[str, Any]],
    min_count: int = 2,
    state: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Stage 4: Detect recurring tool sequences and failure->fix pairs above min_count."""
    by_session: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in events:
        by_session[ev["session_id"]].append(ev)

    workflow_counts: Counter[tuple[str, ...]] = Counter()
    workflow_sessions: dict[tuple[str, ...], set[str]] = defaultdict(set)
    workflow_examples: dict[tuple[str, ...], list[str]] = defaultdict(list)

    fix_counts: Counter[tuple[str, str]] = Counter()
    fix_sessions: dict[tuple[str, str], set[str]] = defaultdict(set)
    fix_examples: dict[tuple[str, str], list[str]] = defaultdict(list)

    for sid, sevents in by_session.items():
        actions = [e["action"] for e in sevents if e["action"] != "tool-result"]
        # Track recurring 2-step and 3-step tool/action sequences (non-trivial).
        for width in (3, 2):
            for idx in range(len(actions) - width + 1):
                seq = tuple(actions[idx: idx + width])
                if len(set(seq)) < 2:
                    continue
                workflow_counts[seq] += 1
                workflow_sessions[seq].add(sid)
                if len(workflow_examples[seq]) < 3:
                    workflow_examples[seq].append(" -> ".join(seq))

        # Track failure -> fix -> recovery patterns.
        for idx, ev in enumerate(sevents):
            if not ev["is_failure"]:
                continue
            fail_key = ev["action"]
            for follow_idx in range(idx + 1, min(idx + 5, len(sevents))):
                nxt = sevents[follow_idx]
                if nxt["is_failure"]:
                    continue
                if nxt["tool"] in WRITE_LIKE_TOOLS or nxt["action"] != fail_key:
                    pair = (fail_key, nxt["action"])
                    fix_counts[pair] += 1
                    fix_sessions[pair].add(sid)
                    if len(fix_examples[pair]) < 3:
                        fix_examples[pair].append(redact_text(f"{ev['summary']} => {nxt['summary']}"))
                    break

    observed: dict[str, dict[str, Any]] = {}

    for seq, count in workflow_counts.items():
        slug = _slugify("workflow-" + "-".join(seq))
        pattern_str = " -> ".join(seq)
        observed[slug] = {
            "slug": slug,
            "kind": "workflow",
            "title": f"Recurring workflow: {pattern_str}",
            "count": count,
            "sessions": sorted(workflow_sessions[seq]),
            "pattern": pattern_str,
            "examples": workflow_examples[seq],
            "suggested_rule": f"Standardize the repeated {pattern_str} sequence into a verified checklist or helper.",
        }

    for (fail_key, fix_key), count in fix_counts.items():
        slug = _slugify(f"fix-{fail_key}-with-{fix_key}")
        pattern_str = f"{fail_key} (fail) -> {fix_key} (recover)"
        observed[slug] = {
            "slug": slug,
            "kind": "failure_fix",
            "title": f"Failure recovery: {fail_key} via {fix_key}",
            "count": count,
            "sessions": sorted(fix_sessions[(fail_key, fix_key)]),
            "pattern": pattern_str,
            "examples": fix_examples[(fail_key, fix_key)],
            "suggested_rule": f"When {fail_key} fails, apply {fix_key} before retrying verification.",
        }

    if state is not None:
        patterns_state = state.setdefault("patterns", {})
        for slug, cand in observed.items():
            prev = patterns_state.get(slug)
            if isinstance(prev, dict):
                merged_sessions = sorted(set(prev.get("sessions", [])) | set(cand["sessions"]))
                merged_examples = list(dict.fromkeys(prev.get("examples", []) + cand["examples"]))[:3]
                patterns_state[slug] = {
                    **cand,
                    "count": int(prev.get("count", 0)) + cand["count"],
                    "sessions": merged_sessions,
                    "examples": merged_examples,
                    "cumulative": True,
                }
            else:
                patterns_state[slug] = {**cand, "cumulative": True}
        pool = patterns_state
    else:
        pool = observed

    candidates = [dict(c) for c in pool.values() if int(c.get("count", 0)) >= min_count]
    candidates.sort(key=lambda c: (-int(c["count"]), c["slug"]))
    return candidates


def _render_skill_stub(candidate: dict[str, Any]) -> str:
    slug = candidate["slug"]
    pattern = redact_text(candidate["pattern"])
    rule = redact_text(candidate["suggested_rule"])
    examples = "\n".join(f"- `{redact_text(ex)}`" for ex in candidate.get("examples", [])[:3])
    return (
        f"---\n"
        f"name: {slug}\n"
        f"description: Use when encountering {pattern} in agent sessions.\n"
        f"---\n\n"
        f"# {candidate['title']}\n\n"
        f"## Observed Pattern\n\n"
        f"- **Kind**: `{candidate['kind']}`\n"
        f"- **Occurrences**: {candidate['count']} across {len(candidate['sessions'])} session(s)\n"
        f"- **Sequence**: `{pattern}`\n\n"
        f"## Suggested Guidance\n\n"
        f"{rule}\n\n"
        f"## Sanitized Evidence\n\n"
        f"{examples}\n"
    )


def persist_candidates(candidates: list[dict[str, Any]], out_dir: Path) -> dict[str, Any]:
    """Stage 5: Merge sanitized candidates into candidates.jsonl and write draft .md skill stubs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    queue_path = out_dir / "candidates.jsonl"

    existing: dict[str, dict[str, Any]] = {}
    if queue_path.exists():
        for line in queue_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and isinstance(rec.get("slug"), str):
                existing[rec["slug"]] = rec

    written_stubs: list[str] = []
    for cand in candidates:
        slug = cand["slug"]
        is_cumulative = bool(cand.pop("cumulative", False))
        if slug in existing:
            prev = existing[slug]
            merged_sessions = sorted(set(prev.get("sessions", [])) | set(cand.get("sessions", [])))
            merged_examples = list(dict.fromkeys((prev.get("examples", []) + cand.get("examples", []))))[:3]
            new_count = (
                max(int(prev.get("count", 0)), int(cand.get("count", 0)))
                if is_cumulative
                else int(prev.get("count", 0)) + int(cand.get("count", 0))
            )
            cand = {
                **cand,
                "count": new_count,
                "sessions": merged_sessions,
                "examples": merged_examples,
            }
        existing[slug] = cand
        stub_path = out_dir / f"{slug}.md"
        stub_path.write_text(_render_skill_stub(cand), encoding="utf-8")
        written_stubs.append(str(stub_path))

    ordered = sorted(existing.values(), key=lambda c: (-int(c.get("count", 0)), c["slug"]))
    fd, tmp_name = tempfile.mkstemp(prefix=".candidates.", suffix=".tmp", dir=str(out_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            for rec in ordered:
                handle.write(json.dumps(rec, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, queue_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

    return {
        "queue_path": str(queue_path),
        "stubs_written": written_stubs,
        "total_candidates": len(ordered),
    }


def run_cycle(
    roots: list[Path],
    state_path: Path,
    out_dir: Path,
    min_count: int = 2,
    max_lines: int = 500,
) -> dict[str, Any]:
    """Execute one complete build -> save -> extract -> infer -> persist cycle."""
    state = load_state(state_path)
    index_entries = build_index(roots, state=state)
    events = extract_events(index_entries, state=state, max_lines=max_lines)
    candidates = infer_candidates(events, min_count=min_count, state=state)
    save_cursor(state_path, state)
    persisted = persist_candidates(candidates, out_dir=out_dir)
    return {
        "indexed_files": len(index_entries),
        "events_extracted": len(events),
        "candidates_inferred": len(candidates),
        "state_path": str(state_path),
        **persisted,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Incrementally introspect live agent session logs into sanitized candidate skill stubs."
    )
    parser.add_argument(
        "--root",
        action="append",
        dest="roots",
        help="Session log root directory to watch (repeatable).",
    )
    parser.add_argument(
        "--state",
        default=str(DEFAULT_STATE_PATH),
        help="Path to cursor state.json (default: ~/.local/state/session-introspector/state.json).",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT_DIR),
        help="Output directory for candidates.jsonl and draft skill stubs.",
    )
    parser.add_argument("--once", action="store_true", help="Run a single cycle and exit.")
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds between polling cycles.")
    parser.add_argument("--max-cycles", type=int, default=1, help="Maximum polling cycles when not --once.")
    parser.add_argument("--min-count", type=int, default=2, help="Minimum frequency threshold for candidates.")
    parser.add_argument("--max-lines", type=int, default=500, help="Max new lines/records per file per cycle.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output to stdout.")

    args = parser.parse_args(argv)
    roots = [Path(r) for r in (args.roots or DEFAULT_ROOT_CANDIDATES)]
    state_path = Path(os.path.expanduser(args.state))
    out_dir = Path(os.path.expanduser(args.out))

    cycles = 1 if args.once else max(1, args.max_cycles)
    results: list[dict[str, Any]] = []
    for cycle_idx in range(cycles):
        summary = run_cycle(
            roots=roots,
            state_path=state_path,
            out_dir=out_dir,
            min_count=max(1, args.min_count),
            max_lines=max(1, args.max_lines),
        )
        summary["cycle"] = cycle_idx + 1
        results.append(summary)
        if cycle_idx + 1 < cycles and args.interval > 0:
            time.sleep(args.interval)

    payload: Any = results[0] if args.once or len(results) == 1 else {"cycles": results}
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        last = results[-1]
        print(
            f"cycles={len(results)} indexed={last['indexed_files']} "
            f"events={last['events_extracted']} candidates={last['candidates_inferred']} "
            f"queue={last['queue_path']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
