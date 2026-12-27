#!/usr/bin/env python3
"""Lint every skills/*/SKILL.md: frontmatter, naming, discovery, cross-references, portability.

Supporting files (e.g. references/) are checked for portability and TODO/TBD too.

Also checks that manifest versions match and that every skill is listed in the README table, docs/EVIDENCE.md and docs/TESTING.md.

Body length: WARN_WORDS is a soft limit (guidance); going over is allowed up to
MAX_WORDS (15% over), beyond which it is an error.

Exit 0 when clean, 1 when any error is found. Stdlib only.
Usage: python3 scripts/lint-skills.py [--words] [--root DIR]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ABS_PATH_RE = re.compile(r"(/home/[A-Za-z0-9_-]+|/Users/[A-Za-z0-9_-]+|[A-Za-z]:\\Users\\[A-Za-z0-9_-]+)")
TILDE_SRC_SUBDIR_RE = re.compile(r"~/src/[A-Za-z0-9_.-]+")
GIT_SSH_REMOTE_RE = re.compile(r"\bgit@[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
OPT_HOMEBREW_RE = re.compile(r"/opt/homebrew\b")
MODEL_ID_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])("
    r"claude-(?:opus|sonnet|haiku)(?:-[0-9][0-9a-z.-]*)?"
    r"|gemini-[0-9][0-9.]*-(?:flash|pro|ultra|nano)(?:-[0-9a-z.-]*)?"
    r"|gpt-[0-9][0-9a-z.-]*"
    r"|o[134]-(?:mini|pro|preview)"
    r"|grok-[0-9][0-9a-z.-]*"
    r"|deepseek-(?:r[0-9]|v[0-9]|coder|chat)[0-9a-z.-]*"
    r"|llama-[0-9][0-9a-z.-]*"
    r"|qwen-?[0-9][0-9a-z.-]*"
    r"|mistral-(?:large|medium|small|nemo|[0-9])[0-9a-z.-]*"
    r")(?![A-Za-z0-9_.-])",
    re.IGNORECASE,
)
MODEL_ID_ALLOWLIST = {"routing-work-across-harnesses/references/harness-matrix.md"}
BARE_REPO_SCRIPT_RE = re.compile(
    r"(?<![A-Za-z0-9_${}/.-])(?:\./)?scripts/("
    r"doc-claims\.py|detect-harness\.py|review-kickoff\.py|"
    r"setup_repo_protections\.sh|tool-registry\.py|repo-index\.py|"
    r"chain-session\.sh|lint-skills\.py|eval-router\.py|run-scenarios\.py|"
    r"build-pages\.py|check_graphify\.sh|check_code_graph\.sh|"
    r"shell_function_reachability\.sh|build-binaries\.sh|"
    r"validate_pr_review\.py|release\.sh|"
    r"hooks/(?:context_guard|install-hooks|model_router|git_pre_commit)\.py"
    r")\b"
)
BARE_SKILL_SCRIPT_RE = re.compile(
    r"(?<![A-Za-z0-9_${}/.-])(?:\./)?skills/[a-z0-9-]+/scripts/[A-Za-z0-9_.-]+"
)
MAX_DESC = 1024
WARN_DESC = 500
WARN_WORDS = 900                      # soft limit: guidance, warn only
MAX_WORDS = int(WARN_WORDS * 1.15)    # hard limit: 15% over the soft limit is an error
# Files that must mention every skill as `skill-name` (AGENTS.md rule 6).
COVERAGE_DOCS = ("README.md", "docs/EVIDENCE.md", "docs/TESTING.md")
# Per-tool manifests whose versions must match (AGENTS.md "Keep versions equal").
MANIFESTS = ("plugin.json", ".claude-plugin/plugin.json", ".cursor-plugin/plugin.json")
MARKETPLACE = ".claude-plugin/marketplace.json"


def manifest_versions(root):
    """Return {label: version} for every manifest present under root."""
    found = {}
    for rel in MANIFESTS:
        path = root / rel
        if path.exists():
            found[rel] = json.loads(path.read_text(encoding="utf-8")).get("version")
    path = root / MARKETPLACE
    if path.exists():
        for plugin in json.loads(path.read_text(encoding="utf-8")).get("plugins", []):
            found[f"{MARKETPLACE} ({plugin.get('name')})"] = plugin.get("version")
    return found


COMPANION_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
COMPANION_REPO_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
COMPANION_REF_RE = re.compile(r"^v\d+\.\d+\.\d+$")
COMPANION_KEYS = {"id", "repo", "ref", "install", "detect", "skills", "triggers", "summary"}
LOCAL_COMPANION_KEYS = {"id", "path", "install", "detect", "skills", "triggers", "summary"}


def check_companions(root):
    """Validate companions.json (optional file). Returns a list of error strings."""
    path = root / "companions.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"companions: invalid JSON ({exc})"]
    errs = []
    if data.get("schema") != "swe-skills.companions/1":
        errs.append("companions: schema must be 'swe-skills.companions/1'")
    items = data.get("companions")
    if not isinstance(items, list) or not items:
        return errs + ["companions: 'companions' must be a non-empty list"]
    seen = set()
    for i, c in enumerate(items):
        cid = c.get("id") if isinstance(c, dict) else None
        tag = f"companions[{cid or i}]"
        if not isinstance(c, dict):
            errs.append(f"{tag}: must be an object")
            continue
        is_local = "path" in c
        expected_keys = LOCAL_COMPANION_KEYS if is_local else COMPANION_KEYS
        if set(c) != expected_keys:
            errs.append(f"{tag}: keys must be exactly {sorted(expected_keys)}")
            continue
        if not isinstance(cid, str) or not COMPANION_ID_RE.match(cid):
            errs.append(f"{tag}: bad id")
        elif cid in seen:
            errs.append(f"{tag}: duplicate id")
        seen.add(cid)
        if is_local:
            p = c["path"]
            if not isinstance(p, str) or not p.startswith("companions/") or ".." in Path(p).parts:
                errs.append(f"{tag}: path must be a relative path under companions/")
            elif not (root / p / "SKILL.md").is_file():
                errs.append(f"{tag}: missing SKILL.md under {p}")
            if c["install"] != f"scripts/install.sh --companion {cid}":
                errs.append(f"{tag}: local install must be 'scripts/install.sh --companion {cid}'")
        else:
            if not isinstance(c["repo"], str) or not COMPANION_REPO_RE.match(c["repo"]):
                errs.append(f"{tag}: repo must be a public https://github.com/<owner>/<name> URL")
            if not isinstance(c["ref"], str) or not COMPANION_REF_RE.match(c["ref"]):
                errs.append(f"{tag}: ref must be a pinned vX.Y.Z tag, not a branch")
            inst = c["install"]
            if not isinstance(inst, str) or c["repo"] not in inst or f"--branch {c['ref']}" not in inst:
                errs.append(f"{tag}: install must clone repo at --branch <ref>")
            elif re.search(r"\bgit@|\|\s*(ba)?sh\b|\bsudo\b|\bcurl\b|\bwget\b", inst):
                errs.append(f"{tag}: install must not use ssh, sudo, or piped downloads")
        for key in ("detect", "skills", "triggers"):
            v = c[key]
            if not isinstance(v, list) or not v or not all(isinstance(x, str) and x for x in v):
                errs.append(f"{tag}: {key} must be a non-empty list of strings")
        if isinstance(c["detect"], list) and not all(str(x).startswith("~/") for x in c["detect"]):
            errs.append(f"{tag}: detect paths must start with ~/")
        if not isinstance(c["summary"], str) or not c["summary"]:
            errs.append(f"{tag}: summary required")
    return errs


def check_portability(rel_posix, text, is_script=False):
    """Return portability and generalization lint errors for one skill file."""
    errs = []
    if ABS_PATH_RE.search(text):
        errs.append(f"{rel_posix}: contains an absolute home path")
    if "TODO" in text or "TBD" in text:
        errs.append(f"{rel_posix}: contains TODO/TBD")
    if GIT_SSH_REMOTE_RE.search(text):
        errs.append(f"{rel_posix}: contains private SSH git remote (use HTTPS or placeholder)")
    if OPT_HOMEBREW_RE.search(text):
        errs.append(f"{rel_posix}: contains hardcoded /opt/homebrew (use $(brew --prefix))")
    if rel_posix not in MODEL_ID_ALLOWLIST:
        m = MODEL_ID_RE.search(text)
        if m:
            errs.append(f"{rel_posix}: contains hardcoded model ID {m.group(0)!r} (use tiers)")
    if not is_script:
        if TILDE_SRC_SUBDIR_RE.search(text):
            errs.append(f"{rel_posix}: contains hardcoded ~/src/<subdir> (use $SWE_SRC_ROOT)")
        m = BARE_REPO_SCRIPT_RE.search(text) or BARE_SKILL_SCRIPT_RE.search(text)
        if m:
            errs.append(f"{rel_posix}: contains unportable script path {m.group(0)!r} (use ${{SKILL_DIR}} or ${{SWE_SKILLS_ROOT}})")
    return errs


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm, text[m.end():]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    show_words = "--words" in argv
    root = ROOT
    if "--root" in argv:
        i = argv.index("--root")
        if i + 1 >= len(argv):
            print("--root needs DIR", file=sys.stderr)
            return 2
        root = Path(argv[i + 1]).resolve()
    SKILLS = root / "skills"
    names = sorted(p.name for p in SKILLS.iterdir() if p.is_dir())
    errors, warnings = [], []
    total_words = 0
    prefixes = {n.split("-", 1)[0] for n in names}

    for name in names:
        f = SKILLS / name / "SKILL.md"
        if not f.exists():
            errors.append(f"{name}: missing SKILL.md")
            continue
        text = f.read_text(encoding="utf-8")
        fm, body = parse_frontmatter(text)
        if fm is None:
            errors.append(f"{name}: no YAML frontmatter")
            continue
        if fm.get("name") != name:
            errors.append(f"{name}: frontmatter name {fm.get('name')!r} != directory")
        if not NAME_RE.match(name):
            errors.append(f"{name}: name must be lowercase letters, digits, hyphens")
        desc = fm.get("description", "")
        if not desc:
            errors.append(f"{name}: missing description")
        else:
            if len(desc) > MAX_DESC:
                errors.append(f"{name}: description {len(desc)} chars > {MAX_DESC}")
            elif len(desc) > WARN_DESC:
                warnings.append(f"{name}: description {len(desc)} chars (> {WARN_DESC} preferred)")
            if not desc.startswith("Use when"):
                errors.append(f"{name}: description must start with 'Use when'")
            if re.search(r"\b(I|my|we|our)\b", desc):
                errors.append(f"{name}: description must be third person")
        extra = set(fm) - {"name", "description"}
        if extra:
            warnings.append(f"{name}: extra frontmatter keys {sorted(extra)}")
        errors.extend(check_portability(f"{name}/SKILL.md", text))
        # cross-references: `some-skill-name` in backticks must exist when it looks like a skill id
        for ref in set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`", body)):
            if ref in names:
                continue
            # only flag hyphenated tokens whose leading word matches an existing skill's
            if ref.split("-", 1)[0] in prefixes:
                errors.append(f"{name}: references unknown skill `{ref}`")
        for extra_file in sorted(p for p in (SKILLS / name).rglob("*") if p.is_file() and p != f and "node_modules" not in p.parts):
            rel = extra_file.relative_to(SKILLS)
            try:
                extra_text = extra_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            is_script = len(rel.parts) >= 2 and rel.parts[1] == "scripts"
            errors.extend(check_portability(rel.as_posix(), extra_text, is_script=is_script))
        words = len(body.split())
        total_words += words
        if words > MAX_WORDS:
            errors.append(f"{name}: {words} words (> {MAX_WORDS} hard limit); move content to references/")
        elif words > WARN_WORDS:
            warnings.append(f"{name}: {words} words (> {WARN_WORDS} soft limit); consider a references/ file")
        if show_words:
            print(f"{words:5d}  {name}")

    # router must list every other skill
    router = (SKILLS / "using-swe-skills" / "SKILL.md").read_text(encoding="utf-8")
    for name in names:
        if name != "using-swe-skills" and f"`{name}`" not in router:
            errors.append(f"router: using-swe-skills does not mention `{name}`")

    # every skill must be listed in the README table, EVIDENCE and TESTING
    for doc in COVERAGE_DOCS:
        path = root / doc
        if not path.exists():
            errors.append(f"coverage: {doc} is missing")
            continue
        doc_text = path.read_text(encoding="utf-8")
        for name in names:
            if f"`{name}`" not in doc_text:
                errors.append(f"coverage: {doc} does not mention `{name}`")

    # manifest versions must all be equal
    try:
        versions = manifest_versions(root)
    except json.JSONDecodeError as exc:
        errors.append(f"manifests: invalid JSON ({exc})")
        versions = {}
    if len(set(versions.values())) > 1:
        detail = ", ".join(f"{k}={v}" for k, v in versions.items())
        errors.append(f"manifests: versions differ: {detail}")

    errors.extend(check_companions(root))

    # /eng shortcuts: each targets an existing skill; words are unique and never shadow a skill name
    eng_file = SKILLS / "eng" / "SKILL.md"
    if eng_file.exists():
        row_re = re.compile(r"^\|\s*((?:`[a-z0-9-]+`(?:,\s*)?)+)\s*\|\s*`([a-z0-9-]+)`\s*\|\s*$")
        seen = set()
        for line in eng_file.read_text(encoding="utf-8").splitlines():
            m = row_re.match(line)
            if not m:
                continue
            if m.group(2) not in names:
                errors.append(f"eng: shortcut targets unknown skill `{m.group(2)}`")
            for word in re.findall(r"`([a-z0-9-]+)`", m.group(1)):
                if word in names:
                    errors.append(f"eng: shortcut `{word}` shadows a skill name")
                if word in seen:
                    errors.append(f"eng: shortcut `{word}` is defined twice")
                seen.add(word)

    print(f"{len(names)} skills, {total_words} words total")
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    if errors:
        print(f"FAILED: {len(errors)} error(s)")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
