#!/usr/bin/env python3
"""Token rules for the loop guard: what a shell command would run and write.

A speed bump, not a shell: it follows quoting, comments, heredocs, substitutions and common wrappers,
and judges the program, its verb and its arguments rather than the command text. Commands inside
commands are found through fixed lists of wrappers and string runners; data values are not read.
Stdlib only.
"""
import fnmatch
import re
import shlex
from collections import namedtuple
from pathlib import PurePosixPath

_OPERATORS = "();<>|&"
_SHELLS = ("sh", "bash", "zsh", "dash")
_SHELL_LINE = re.compile(r"(?:^|[\s/|&(])(?:ba|z|da)?sh\b")
_INTERPRETER_LINE = re.compile(r"(?:^|[\s/|&;(])(?:python[\d.]*|node|perl|ruby|(?:ba|z|da)?sh)(?=$|[\s|&;()<>])")
_ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*\+?=")
_KEYWORDS = ("then", "do", "else", "elif", "if", "while", "until", "!", "{", "}")
# wrapper (runs its trailing arguments) -> its options that take a separate value
_WRAPPERS = {"env": ("-u", "-C", "--unset", "--chdir"), "command": (), "nohup": (), "time": (), "exec": (),
             "sudo": ("-u", "-g", "-h", "-p", "-r", "-t", "-C", "-D", "--user", "--group", "--host",
                      "--prompt", "--chdir"),
             "nice": ("-n", "--adjustment"), "ionice": ("-c", "-n", "-p"), "setsid": (), "stdbuf": (),
             "timeout": ("-s", "-k", "--signal", "--kill-after"), "flock": ("-w", "-E", "--timeout"),
             "xargs": ("-I", "-n", "-P", "-d", "-L", "-s", "-a", "-E"), "parallel": ("-j",),
             "watch": ("-n", "--interval")}
_SSH_VALUES = ("-i", "-p", "-l", "-o", "-F", "-J", "-L", "-R", "-D", "-b", "-c", "-E", "-m", "-S", "-W")
_RUNNERS = ("uv", "uvx", "poetry", "pipx")
_RUNNER_VALUES = ("--with", "--python", "-p", "--directory", "--project", "--env-file")
_GIT_VALUES = ("-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env")
_PUSH_DENIED = ("--force", "--force-with-lease", "--force-if-includes", "--mirror", "--prune", "--delete")
_FORCE_WORDS = re.compile(r"--force|--mirror|--prune|--delete|filter-(?:branch|repo)"
                          r"|(?<![\w-])-[A-Za-z]*[fd][A-Za-z]*(?![\w-])|(?<![^\s'\"])[+:]\w")
_DATA_PROGRAMS = ("echo", "printf", "grep", "rg", "sed", "awk", "jq")
_GH_TEXT = ("--title", "--body", "--notes", "-t", "-b")
_GH_FIELDS = ("-f", "-F", "--field", "--raw-field")  # data for `gh api`
_CODE_FLAGS = ("--command", "--eval", "--print", "--exec")
# interpreter -> flags whose value is inline code
_INLINE = {"python": "c", "perl": "eE", "ruby": "e", "node": "ep"}
# path markers as whole names, and the owner-only verbs, for text that has no structure to read
_MARKER = re.compile(r"(?<![\w.-])grant\.json(?![\w.-])|(?<![\w-])agent-loop(?![\w.-])")
_OWNER_WORDS = re.compile(r"\bloopctl(?:\.py)?\b")
_OWNER_VERBS = re.compile(r"\b(?:grant|resume)\b")
_READERS = ("cat", "head", "tail", "less", "wc", "ls", "stat", "file", "grep", "rg", "jq", "git")
_GIT_READS = ("log", "diff", "show", "grep", "status", "rev-parse", "ls-files")
_WRITING_OPTIONS = {"git": ("-c", "--config-env", "--output", "--ext-diff", "--open-files-in-pager", "-O"),
                    "less": ("-o", "-O", "--log-file", "--LOG-FILE"), "rg": ("--pre",), "file": ("-C",)}
_PATCH_FILE = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)[ \t\r]*$", re.M)
BOTH = ("grant.json", "PAUSE")
# raw: all tokens; argv: without prefixes; text: a script that could not be tokenised
Command = namedtuple("Command", "raw argv redirects wrapped text", defaults=("",))


# ----------------------------------------------------------------- reading

class _Code(str):
    """Text fed to an interpreter on stdin: judged as text, not tokenised."""


_COMPOUND = re.compile(r"[(){}`]|\$SUB|\$\[|(?:^|[\s;&|])(?:do|done|then|fi|esac|function)(?=$|[\s;&|])")
# a heredoc on these lines feeds a reader the line does not show: the end of a group or loop, or `exec`
_HIDDEN_READER = re.compile(r"^\s*(?:[})]|(?:done|fi|esac)\b)|(?:^|[\s;&|(])exec(?=$|\s)")
_SOURCED = re.compile(r"(?:^|[\s;&|(])(?:source|\.)\s+/dev/(?:stdin|fd/0)(?=$|\s)")


def _feeds(before):
    """Where the command a heredoc feeds starts in `before`, the text of its line so far.

    Only a flat list is narrowed (`which node && cat > f <<EOF` feeds `cat`): with a group, a loop,
    a function or a substitution on the line, the whole line counts.
    """
    if _COMPOUND.search(before):
        return 0
    quote, cut, i = "", 0, 0
    while i < len(before):
        c = before[i]
        if quote:
            i += 1 if c == "\\" and quote == '"' else 0
            quote = "" if c == quote else quote
        elif c == "\\":
            i += 1
        elif c in "'\"":
            quote = c
        elif before.startswith(("&&", "||"), i):
            i, cut = i + 1, i + 2
        elif c == ";":
            cut = i + 1
        i += 1
    return cut


def _flatten(text, i, closer, scripts):
    """(end index, one-line form of the script at `i`); inner scripts are appended to `scripts`."""
    out, quote, depth, heredocs, start = [], "", 0, [], 0
    while i < len(text):
        c = text[i]
        if quote == "'":
            quote = "" if c == "'" else quote
        elif c == "\\":
            if text[i + 1:i + 2] != "\n":
                out.append("_SEMI_" if text[i + 1:i + 2] == ";" and not quote else text[i:i + 2])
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
        elif text[i:i + 3] in ("';'", '";"'):
            out.append("_SEMI_")
            i += 3
            continue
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
                heredocs.append((match.group(3), bool(match.group(1)), quoted, _feeds("".join(out[start:]))))
                out.append(" ")
                i = match.end()
                continue
        elif c == "\n":
            line = "".join(out[start:])
            i += 1
            for word, tabs, quoted, cut in heredocs:
                body = []
                while i < len(text):
                    end = text.find("\n", i)
                    end = len(text) if end < 0 else end
                    row, i = text[i:end], end + 1
                    if (row.lstrip("\t") if tabs else row) == word:
                        break
                    body.append(row)
                # the command the heredoc feeds and what follows it; all of a line that ends in a pipe
                piped_on = line.rstrip().endswith(("|", "|&"))  # the reader is on the next line
                fed = line if piped_on else line[cut:]
                if piped_on or _INTERPRETER_LINE.search(fed) or _HIDDEN_READER.search(line):
                    scripts.append(_Code("\n".join(body)))  # also judged as text, like -c code
                if _SHELL_LINE.search(fed) or _SOURCED.search(fed):  # a heredoc fed to a shell is a script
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
    """(the command without its prefixes, whether a wrapper launches it)."""
    wrapped = False
    while argv:
        name = base(argv[0])
        if _ASSIGNMENT.match(argv[0]) or name in _KEYWORDS:
            argv = argv[1:]
        elif name in _WRAPPERS:
            argv, wrapped = _skip_options(argv[1:], _WRAPPERS[name]), True
            argv = argv[1:] if name in ("timeout", "flock") else argv  # duration, lock file
        elif name in _RUNNERS:
            argv = _skip_options(argv[1:], _RUNNER_VALUES)
            argv = _skip_options(argv[1:], _RUNNER_VALUES) if argv[:1] == ["run"] else argv
        elif re.fullmatch(r"python[\d.]*", name):
            rest = _skip_options(argv[1:], ("-X", "-W"))
            if rest[:1] in ([], ["-"]) or any(a in ("-c", "-m") for a in argv[1:len(argv) - len(rest)]):
                return argv, wrapped
            argv = rest
        else:
            break
    return argv, wrapped


def _flag_value(args, letters):
    """The value of a short-flag cluster ending in one of `letters`, or of a long code flag."""
    for i, a in enumerate(args):
        flag, equals, value = a.partition("=")
        if flag in _CODE_FLAGS and equals:
            return value
        if (re.fullmatch(rf"-[A-Za-z]*[{letters}]", a) or a in _CODE_FLAGS) and i + 1 < len(args):
            return args[i + 1]
    return None


def _interpreter(argv):
    name = re.sub(r"[\d.]+$", "", base(argv[0])) if argv else ""
    return name if name in _INLINE else None


def inline_code(argv):
    """The code an interpreter is given on its command line, else None."""
    name = _interpreter(argv)
    return _flag_value(argv[1:], _INLINE[name]) if name else None


def _git_strings(args):
    rest = _skip_options(args, _GIT_VALUES)
    if rest[:1] == ["rebase"]:
        value = _flag_value(rest[1:], "x")
        return [value] if value else []
    if rest[:1] == ["submodule"] and "foreach" in rest:
        return [" ".join(_skip_options(rest[rest.index("foreach") + 1:], ()))]
    return []


def _strings(argv, wrapped, raw=()):
    """The arguments this program runs as a command line."""
    if wrapped:  # env --split-string=..., flock FILE --command=...
        joined = [a.partition("=")[2] for a in raw if a.startswith(("--command=", "--split-string="))]
        if joined:
            return joined
    if not argv:
        return []
    name, args = base(argv[0]), argv[1:]
    if wrapped and re.search(r"\s", argv[0]):  # watch "...", env -S "..."
        return [argv[0]]
    if wrapped and argv[0] == "-c":  # flock FILE -c "..."
        return args[:1]
    if name in _SHELLS or name in ("su", "script"):
        value = _flag_value(args, "c")
        return [value] if value else []
    if name == "git":
        return _git_strings(args)
    if name == "eval":
        return [" ".join(args)]
    if name == "ssh":
        return [" ".join(_skip_options(args, _SSH_VALUES)[1:])]
    return []


def _nested(argv):
    """Argument lists this program runs as they stand: `find -exec` and `loopctl gate`."""
    name = base(argv[0]) if argv else ""
    if name == "find":
        for i, a in enumerate(argv):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                end = next((j for j in range(i + 1, len(argv)) if argv[j] in ("_SEMI_", "+")), len(argv))
                yield argv[i + 1:end]
    elif name in ("loopctl", "loopctl.py") and argv[1:2] == ["gate"]:
        yield _skip_options(argv[2:], ("--name", "--record", "--evidence"))


def _data_free(raw, argv):
    """The tokens that can name a file: data values and strings inspected elsewhere are left out."""
    name, head = base(argv[0]) if argv else "", raw[:len(raw) - len(argv) + 1]
    if name in _DATA_PROGRAMS or name in ("loopctl", "loopctl.py"):
        return head
    kept, skip = [], False
    for token in raw:
        if skip:
            skip = False
        elif name == "git" and (token == "--message" or re.fullmatch(r"-[A-Za-z]*m", token)):
            skip = True
        elif name == "git" and (token.startswith("--message=") or re.match(r"-m.", token)):
            continue
        elif name == "gh" and token.split("=")[0] in _GH_TEXT + (_GH_FIELDS if argv[1:2] == ["api"] else ()):
            skip = "=" not in token
        elif token not in _strings(argv, raw != argv):
            kept.append(token)
    return kept


def _inspect(raw, redirects, wrapped, depth, pipeline=()):
    argv, peeled = _unwrap(raw)
    wrapped = wrapped or peeled
    yield Command(raw, argv, redirects, wrapped)
    if depth >= 4:
        return
    strings = _strings(argv, wrapped, raw)
    if _interpreter(argv) and all(a.startswith("-") for a in argv[1:]):  # it reads its code from stdin
        fed_text = [" ".join(fed) for fed in pipeline] + [t for op, t in redirects if op == "<<<"]
        if fed_text:
            yield Command([], [], [], False, "\n".join(fed_text))
    if argv and base(argv[0]) in _SHELLS:  # what feeds a shell is a script
        for fed in pipeline:
            strings += [a for a in fed if re.search(r"\s", a)] + [" ".join(fed[1:])]
        strings += [t for op, t in redirects if op == "<<<"]
    for nested in _nested(argv):
        yield from _inspect(nested, [], True, depth + 1)
    for inner in strings:
        try:
            yield from commands(flatten(inner), depth + 1)
        except ValueError:
            yield Command([], [], [], False, inner)  # judged as text


def commands(script_list, depth=0):
    """Yield a Command for everything the flattened scripts would run."""
    for script in script_list:
        if isinstance(script, _Code):
            yield Command([], [], [], False, str(script))
            continue
        pipeline = []  # what feeds the current command
        for argv, redirects, piped in _simple_commands(script):
            yield from _inspect(argv, redirects, False, depth, pipeline)
            pipeline = [*pipeline, _unwrap(argv)[0]] if piped else []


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


def runs_arguments(argv):
    """Whether later tokens may be a command: any program may be a launcher, data carriers aside."""
    if not argv or argv[0].startswith(("+", "-", "@@")):  # a patch line, not a program
        return False
    return base(argv[0]) not in _DATA_PROGRAMS + ("loopctl", "loopctl.py")


def destructive(argv, wrapped=False):
    """Whether this command is on the default never list.

    With `wrapped`, `git` may be any later token: launchers cannot all be listed.
    """
    for i, word in enumerate(argv if wrapped else argv[:1]):
        name, args = base(word), argv[i + 1:]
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


def owner_text(text):
    """Text with no structure to read that speaks of granting or resuming."""
    return bool(_OWNER_WORDS.search(text) and _OWNER_VERBS.search(text))


def marked(text):
    """Whether the text names the grant file or the state dir."""
    return bool(_MARKER.search(text))


def names_marker(command):
    return any(marked(t) for t in _data_free(command.raw, command.argv)) \
        or any(marked(t) for _, t in command.redirects)


def plain_read(command):
    """Whether a command that runs beside a path marker only reads."""
    argv = command.argv
    if any(">" in op and t != "/dev/null" and not (op == ">&" and t.isdigit()) for op, t in command.redirects):
        return False
    if argv and base(argv[0]) in ("loopctl", "loopctl.py"):
        return True  # its verbs are judged by self_granting
    return command.raw == argv and bool(argv) and _reads_only(argv)


def _reads_only(argv):
    name, args = argv[0], argv[1:]
    if name == "git" and _skip_options(args, ("-C",))[:1] not in [[v] for v in _GIT_READS]:
        return False
    return name in _READERS and not any(a.startswith(_WRITING_OPTIONS.get(name, ())) for a in args
                                        if a.startswith("-"))


def self_granting(argv, wrapped=False):
    for i in range(len(argv) if wrapped else min(len(argv), 1)):
        if base(argv[i]) in ("loopctl", "loopctl.py"):
            words = _skip_options(argv[i + 1:], ())
            if words[:1] == ["resume"]:
                return True
            if words[:1] == ["grant"] and words[1:] not in (["--show"], ["--template"], ["--revoke"]):
                return True
    return False


def find_removes(argv):
    """A find that deletes or runs something and names one of the owner's files.

    A wildcard counts only when it starts with literal text (`PAU*`); `*` or `*.json` pass.
    """
    if not argv or base(argv[0]) != "find" \
            or not {"-delete", "-exec", "-execdir", "-ok", "-okdir"} & set(argv):
        return False
    for token in argv[1:]:
        word = base(token)
        for name in BOTH:
            if name in token or (word[:1] not in "*?[" and re.search(r"[*?\[]", word)
                                 and fnmatch.fnmatchcase(name.lower(), word.lower())):
                return True
    return False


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
