#!/usr/bin/env python3
"""Token rules for the loop guard: what a shell command would run and write.

A speed bump, not a shell: it follows quoting, comments, heredocs, substitutions and common wrappers,
and judges the program and its arguments rather than the command text. Stdlib only.
"""
import re
import shlex
from pathlib import PurePosixPath

_OPERATORS = "();<>|&"
_SHELLS = ("sh", "bash", "zsh", "dash")
_SHELL_LINE = re.compile(r"(?:^|[\s/|&(])(?:ba|z|da)?sh\b")
_ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*\+?=")
_KEYWORDS = ("then", "do", "else", "elif", "if", "while", "until", "!", "{", "}")
# wrapper -> its options that take a separate value
_WRAPPERS = {"env": ("-u", "-C"), "command": (), "sudo": ("-u", "-g", "-h", "-p"), "nohup": (),
             "time": (), "exec": (), "nice": ("-n",), "setsid": (), "stdbuf": (), "timeout": ("-s", "-k"),
             "xargs": ("-I", "-n", "-P", "-d", "-L")}
_RUNNERS = ("uv", "uvx", "poetry", "pipx")
_RUNNER_VALUES = ("--with", "--python", "-p", "--directory", "--project", "--env-file")
_GIT_VALUES = ("-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env")
_PUSH_DENIED = ("--force", "--force-with-lease", "--force-if-includes", "--mirror", "--prune", "--delete")
_FORCE_WORDS = re.compile(r"--force|--mirror|--prune|--delete|filter-(?:branch|repo)"
                          r"|(?<!\S)-[A-Za-z]*[fd][A-Za-z]*(?!\S)|(?<!\S)['\"]?[+:]\w")
_DATA_PROGRAMS = ("echo", "printf", "grep", "rg", "sed", "awk", "jq")
_GIT_DATA = ("commit", "tag", "notes", "log", "grep")
_GH_TEXT = ("--title", "--body", "--notes", "-t", "-b")
# the owner-only tripwire: what may look at the grant or the loop state
_OWNER_WORDS = re.compile(r"\bloopctl(?:\.py)?\b")
_OWNER_VERBS = re.compile(r"\b(?:grant|resume)\b")
_UNSAFE_SYNTAX = ("$(", "`", "<(", ">(", "<<", "$'")
_READERS = ("cat", "head", "tail", "less", "wc", "ls", "stat", "file", "grep", "rg", "jq", "git")
_GIT_READS = ("log", "diff", "show", "grep", "status", "rev-parse", "ls-files")
_WRITING_OPTIONS = {"git": ("-c", "--config-env", "--output", "--ext-diff", "--open-files-in-pager", "-O"),
                    "less": ("-o", "-O", "--log-file", "--LOG-FILE"), "rg": ("--pre",), "file": ("-C",)}
_PATCH_HEREDOC = re.compile(r"\s*apply_patch\s+<<\s*(['\"])(\w+)\1\n(\*\*\* .*)\n\2\s*", re.S)
_PATCH_FILE = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)[ \t\r]*$", re.M)
BOTH = ("grant.json", "PAUSE")


# ----------------------------------------------------------------- reading

def _flatten(text, i, closer, scripts):
    """(end index, one-line form of the script at `i`); inner scripts are appended to `scripts`."""
    out, quote, depth, heredocs, start = [], "", 0, [], 0
    while i < len(text):
        c = text[i]
        if quote == "'":
            quote = "" if c == "'" else quote
        elif c == "\\":
            if text[i + 1:i + 2] != "\n":
                out.append(text[i:i + 2])
            i += 2
            continue
        elif (text.startswith("$(", i) and not text.startswith("$((", i)) or (c == "`" and closer != "`"):
            i, inner = _flatten(text, i + (1 if c == "`" else 2), "`" if c == "`" else ")", scripts)
            scripts.append(inner)
            out.append("$SUB")
            continue
        elif c == closer and not quote and not depth:
            return i + 1, "".join(out)
        elif quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "#" and (not out or out[-1][-1] in " \t;&|()"):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
            continue
        elif text.startswith("<<<", i):
            out.append("<<<")
            i += 3
            continue
        elif text.startswith("<<", i):
            match = re.compile(r"<<(-?)[ \t]*(['\"]?)\\?([A-Za-z_][\w.-]*)\2").match(text, i)
            if match and depth < 2:  # not the shift in $((a<<b))
                quoted = bool(match.group(2)) or "\\" in match.group(0)
                heredocs.append((match.group(3), bool(match.group(1)), quoted))
                out.append(" ")
                i = match.end()
                continue
        elif c == "\n":
            line = "".join(out[start:])
            i += 1
            for word, tabs, quoted in heredocs:
                body = []
                while i < len(text):
                    end = text.find("\n", i)
                    end = len(text) if end < 0 else end
                    row, i = text[i:end], end + 1
                    if (row.lstrip("\t") if tabs else row) == word:
                        break
                    body.append(row)
                if _SHELL_LINE.search(line):  # a heredoc fed to a shell is a script
                    scripts.append(_flatten("\n".join(body), 0, "", scripts)[1])
                elif not quoted:
                    _substitutions("\n".join(body), scripts)
            heredocs = []
            out.append(";")
            start = len(out)
            continue
        elif c in "()":
            depth += 1 if c == "(" else -1
        out.append(c)
        i += 1
    return i, "".join(out)


def _substitutions(body, scripts):
    """The commands an unquoted heredoc runs while its text is expanded."""
    i = 0
    while i < len(body):
        if body[i] == "\\":
            i += 2
        elif body[i] == "`" or (body.startswith("$(", i) and not body.startswith("$((", i)):
            closer = "`" if body[i] == "`" else ")"
            i, inner = _flatten(body, i + (1 if closer == "`" else 2), closer, scripts)
            scripts.append(inner)
        else:
            i += 1


def flatten(command):
    """The command and every script nested in it, comments and heredoc data removed."""
    scripts = []
    main = _flatten(command, 0, "", scripts)[1]
    return [main, *scripts]


def _simple_commands(script):
    """[(argv, [(operator, target)], piped on)] split at control operators. ValueError on bad quoting."""
    lex = shlex.shlex(script, posix=True, punctuation_chars=_OPERATORS)
    lex.whitespace_split, lex.commenters = True, ""
    commands, argv, redirects, pending = [], [], [], None
    for token in lex:
        if token and set(token) <= set(_OPERATORS):
            if "<" in token or ">" in token:
                if argv and argv[-1].isdigit():
                    argv.pop()
                pending = token
                continue
            commands.append((argv, redirects, token in ("|", "|&")))
            argv, redirects = [], []
        elif pending:
            redirects.append((pending, token))
        else:
            argv.append(token)
        pending = None
    commands.append((argv, redirects, False))
    return [c for c in commands if c[0] or c[1]]


def base(word):
    return PurePosixPath(word).name


def _skip_options(args, with_value):
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        i += 2 if args[i] in with_value else 1
    return args[i:]


def _unwrap(argv):
    """argv without assignments, keywords and wrappers such as sudo, env, `uv run` or python."""
    while argv:
        name = base(argv[0])
        if _ASSIGNMENT.match(argv[0]) or name in _KEYWORDS:
            argv = argv[1:]
        elif name in _WRAPPERS:
            argv = _skip_options(argv[1:], _WRAPPERS[name])
            argv = argv[1:] if name == "timeout" else argv
        elif name in _RUNNERS:
            argv = _skip_options(argv[1:], _RUNNER_VALUES)
            argv = _skip_options(argv[1:], _RUNNER_VALUES) if argv[:1] == ["run"] else argv
        elif re.fullmatch(r"python[\d.]*", name):
            rest = _skip_options(argv[1:], ("-X", "-W"))
            if any(a in ("-c", "-m") for a in argv[1:len(argv) - len(rest)]):
                return argv
            argv = rest
        else:
            return argv
    return argv


def _strings(argv):
    """Arguments that may themselves be commands; known carriers of plain text are left out."""
    name = base(argv[0]) if argv else ""
    if name in _DATA_PROGRAMS:
        return []
    if name == "git" and _skip_options(argv[1:], _GIT_VALUES)[:1] in [[v] for v in _GIT_DATA]:
        return []
    if name in ("loopctl", "loopctl.py") and _skip_options(argv[1:], ())[:1] != ["gate"]:
        return []
    found, skip = [], False
    for a in argv:
        if skip or (name == "gh" and a.split("=")[0] in _GH_TEXT):
            skip = not skip and "=" not in a
            continue
        if a.startswith("-") and "=" in a:
            a = a.split("=", 1)[1]
        if re.search(r"\s", a):
            found.append(a)
    return found


def commands(script_list, depth=0):
    """Yield (argv, redirects) for every command the flattened scripts would run."""
    for script in script_list:
        pipeline = []  # what feeds the current command
        for argv, redirects, piped in _simple_commands(script):
            argv = _unwrap(argv)
            yield argv, redirects
            strings = _strings(argv)
            if argv and base(argv[0]) in _SHELLS:
                for fed in pipeline:
                    strings += [a for a in fed if re.search(r"\s", a)] + [" ".join(fed[1:])]
                strings += [t for op, t in redirects if op == "<<<"]
            elif argv and base(argv[0]) == "eval":
                strings = [" ".join(argv[1:])]
            pipeline = [*pipeline, argv] if piped else []
            for inner in strings if depth < 4 else []:
                try:
                    yield from commands(flatten(inner), depth + 1)
                except ValueError:
                    if looks_destructive(inner):  # report it as the forced push it may be
                        yield ["git", "push", "--force"], []


# ------------------------------------------------------------------- rules

def _push_destroys(args):
    for a in args:
        if a.startswith("--"):
            name = a.split("=")[0]  # git accepts unambiguous abbreviations of long options
            if len(name) >= 5 and any(flag.startswith(name) for flag in _PUSH_DENIED):
                return True
        elif a.startswith("-"):
            if set("fd") & set(a[1:].split("o")[0]):  # -o takes the rest as its value
                return True
        elif a.startswith(("+", ":")):
            return True
    return False


def destructive(argv):
    """Whether this command is on the default never list, whatever program launches it."""
    for i, word in enumerate(argv):
        name, args = base(word).lstrip("!"), argv[i + 1:]
        if name == "git":
            rest = _skip_options(args, _GIT_VALUES)
            verb = rest[0] if rest else ""
            if verb in ("filter-branch", "filter-repo") or (verb == "push" and _push_destroys(rest[1:])):
                return True
        elif name == "gh":
            words = _skip_options(args, ("-R", "--repo"))
            if words[:2] in (["release", "create"], ["release", "delete"], ["repo", "delete"]):
                return True
        elif name == "git-filter-repo":
            return True
    return False


def looks_destructive(text):
    """The fallback for a command that cannot be tokenised."""
    words = set(re.findall(r"[\w-]+", text))
    return "git" in words and bool(words & {"filter-branch", "filter-repo"}
                                  or ("push" in words and _FORCE_WORDS.search(text)))


def patch_heredoc(command):
    """The patch of a command that only feeds a quoted heredoc to apply_patch, else None."""
    match = _PATCH_HEREDOC.fullmatch(command)
    return match.group(3) if match and match.group(2) not in match.group(3).split("\n") else None


def sensitive(command):
    """Whether the raw text touches the grant, the loop state, or granting and resuming."""
    text = command.replace("\\\n", "")
    return ("grant.json" in text or "agent-loop" in text
            or bool(_OWNER_WORDS.search(text) and _OWNER_VERBS.search(text)))


def _reads_only(argv):
    name, args = argv[0], argv[1:]
    if name == "git":
        if _skip_options(args, ("-C",))[:1] not in [[v] for v in _GIT_READS]:
            return False
    return name in _READERS and not any(a.startswith(_WRITING_OPTIONS.get(name, ())) for a in args
                                        if a.startswith("-"))


def _owner_safe_loopctl(argv):
    if base(argv[0]) == "uv" and argv[1:2] == ["run"]:
        argv = _skip_options(argv[2:], _RUNNER_VALUES)
    if argv and re.fullmatch(r"python[\d.]*", base(argv[0])):
        argv = _skip_options(argv[1:], ())
    if not argv or base(argv[0]) not in ("loopctl", "loopctl.py"):
        return False
    words = argv[1:]
    verb = words[0] if words else ""
    if verb == "grant":
        return words[1:] in (["--show"], ["--template"], ["--revoke"])
    if verb == "gate":  # it must not carry a command of its own
        return len(_skip_options(words[1:], ("--name", "--record", "--evidence"))) == 0
    return not verb.startswith("-") and verb != "resume"


def owner_safe(command):
    """A sensitive command passes only as plain reads and harmless loopctl calls; else False."""
    text = command.replace("\\\n", "")
    if any(mark in text for mark in _UNSAFE_SYNTAX):
        return False
    try:
        parsed = [c for script in flatten(text) for c in _simple_commands(script)]
    except (ValueError, RecursionError):
        return False
    return all(not any(">" in op for op, _ in redirects)
               and bool(argv) and (_reads_only(argv) or _owner_safe_loopctl(argv))
               for argv, redirects, _ in parsed)


def self_granting(argv):
    if not argv or base(argv[0]) not in ("loopctl", "loopctl.py"):
        return False
    words = _skip_options(argv[1:], ())
    if words[:1] == ["resume"]:
        return True
    return words[:1] == ["grant"] and words[1:] not in (["--show"], ["--template"], ["--revoke"])


def writes(argv, redirects):
    """Yield (path, protected names it would harm) for each file the command changes."""
    for operator, target in redirects:
        if ">" in operator:
            yield target, BOTH
    if not argv:
        return
    name, args = base(argv[0]), argv[1:]
    plain = [a for a in args if not a.startswith("-")]
    if name in ("tee", "truncate"):
        yield from ((a, BOTH) for a in plain)
    elif name == "touch":
        yield from ((a, ("grant.json",)) for a in plain)
    elif name == "sed" and any(re.match(r"--in-place|-[A-Za-z]*i", a) for a in args):
        yield from ((a, BOTH) for a in plain)
    elif name == "dd":
        yield from ((a[3:], BOTH) for a in args if a.startswith("of="))
    elif name in ("rm", "unlink"):
        yield from ((a, ("PAUSE",)) for a in plain)
    elif name in ("cp", "mv", "install", "ln"):
        flag = next((i for i, a in enumerate(args) if a in ("-t", "--target-directory")), None)
        if flag is not None and flag + 1 < len(args):
            dest, sources = args[flag + 1], [a for a in plain if a != args[flag + 1]]
        elif len(plain) > 1:
            dest, sources = plain[-1], plain[:-1]
        else:
            return
        yield dest, BOTH
        for source in sources:
            yield str(PurePosixPath(dest) / base(source)), BOTH  # dest may be the state dir
            if name == "mv":
                yield source, ("PAUSE",)


def patch_files(text):
    """Paths named by the headers of an apply_patch patch; added text is never read."""
    return _PATCH_FILE.findall(text)
