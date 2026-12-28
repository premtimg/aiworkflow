"""Reads a shell command the way a shell would: which programs run, with which words, in which folder.

Text that is only stored (a commit message, a file written with a heredoc) is not a command.
shortcut: this is no full shell. It does not see variables filled by another program, or what a script file does.
"""
from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass, field

SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "powershell", "pwsh"}
WRAPPERS = {"sudo", "doas", "env", "nohup", "time", "timeout", "gtimeout", "nice", "ionice", "command", "exec", "builtin", "xargs", "stdbuf",
            "caffeinate", "npx", "bunx", "pnpx", "uvx"}
WITH_VALUE = {"-u", "-g", "-n", "-I", "-P", "-L", "-s", "-k", "-c", "-p", "--package", "--signal", "--user"}
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "}", "&"}
HEREDOC = re.compile(r"^(?P<line>[^\n]*?)<<-?[ \t]*(?P<q>['\"]?)(?P<tag>\w+)(?P=q)(?P<rest>[^\n]*)\n(?P<body>.*?)(?:\n[ \t]*(?P=tag)[ \t]*(?=\n|\)|$)|\Z)", re.S | re.M)


@dataclass
class Command:
    words: list[str]
    folder: str
    branch: str | None = None  # the branch an earlier `git switch` in the same line moved to
    stdin: str = ""  # text piped in with a heredoc, for shells, database clients and ssh
    program: str = field(init=False)

    def __post_init__(self) -> None:
        self.program = program(self.words[0])

    @property
    def args(self) -> list[str]:
        return self.words[1:]

    @property
    def text(self) -> str:
        return " ".join([self.program, *self.args])


def program(word: str) -> str:
    return re.sub(r"\.(exe|cmd|bat)$", "", word.replace("\\", "/").rsplit("/", 1)[-1].lower())


def local(path: str) -> str:
    """Git Bash writes C:/x as /c/x."""
    path = re.sub(r"^\$(HOME\b|\{HOME\})", "~", path)
    if os.name == "nt":
        path = re.sub(r"^/([a-zA-Z])(?=/|$)", r"\1:/", path)
    return os.path.expanduser(path)


def split(text: str, powershell: bool = False) -> list[list[str]]:
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()\n")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    if powershell:
        lex.escape = ""
    out: list[list[str]] = [[]]
    try:
        for word in lex:
            if word and set(word) <= set(";&|()\n"):
                out.append([])
            else:
                out[-1].append(word)
    except ValueError:  # quotes that do not close: read it without quotes, which is stricter
        out = [part.split() for part in re.split(r"[;&|()\n]+", re.sub(r"[\"']", "", text))]
    for words in out:  # the rest of a line after # is a comment
        del words[next((i for i, w in enumerate(words) if w.startswith("#")), len(words)):]
    return [words for words in out if words]


def unwrap(words: list[str]) -> list[str]:
    """`sudo -u root env A=1 timeout 5 git push` -> `git push`."""
    while words:
        if words[0] in KEYWORDS or re.match(r"[A-Za-z_]\w*\+?=", words[0]):
            words = words[1:]
        elif program(words[0]) in WRAPPERS:
            words = words[1:]
            while words and (words[0].startswith("-") or re.fullmatch(r"[\d.]+[smhd]?", words[0])):
                words = words[2:] if words[0] in WITH_VALUE else words[1:]
        else:
            break
    return words


def commands(text: str, folder: str = ".", powershell: bool = False, depth: int = 0, known: dict[str, str] | None = None) -> list[Command]:
    """Every simple command in `text`, also those inside `bash -c`, `$(...)` and `find -exec`."""
    if depth > 4:
        return []
    bodies: list[str] = []

    def keep(match: re.Match[str]) -> str:
        bodies.append(match["body"])
        return f"{match['line']} __heredoc_{len(bodies) - 1}__ {match['rest']}"

    text = re.sub(r"\\\r?\n", " ", text)
    for _ in range(20):
        text, found = HEREDOC.subn(keep, text, count=1)
        if not found:
            break
    out: list[Command] = []
    branch = None
    known = dict(known or {})  # `D=build; rm -rf $D` is read as `rm -rf build`
    for raw in split(text, powershell):
        stdin = "\n".join(bodies[int(m[1])] for w in raw if (m := re.fullmatch(r"__heredoc_(\d+)__", w)) and int(m[1]) < len(bodies))
        raw = [w for w in raw if not re.fullmatch(r"__heredoc_\d+__", w)]
        for word in raw:
            for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", word):
                out += commands(inner[0] or inner[1], folder, powershell, depth + 1, known)
        raw = [re.sub(r"\$(\w+)|\$\{(\w+)\}", lambda m: known.get(m[1] or m[2], m[0]), w) for w in raw]
        words = unwrap(raw)
        if not words:
            known.update(w.split("=", 1) for w in raw if re.match(r"[A-Za-z_]\w*=[^$`]", w))
            continue
        cmd = Command(words, folder, branch, stdin)
        if cmd.program in {"cd", "pushd", "set-location"}:
            target = next((w for w in cmd.args if not w.startswith("-")), "~")
            folder = os.path.normpath(os.path.join(folder, local(target)))
            continue
        inner_text = None
        if cmd.program in SHELLS:
            flag = next((i for i, w in enumerate(cmd.args) if re.fullmatch(r"-[a-z]*c|-command", w, re.I)), None)
            if flag is not None:
                inner_text = " ".join(cmd.args[flag + 1:]) if cmd.program in {"powershell", "pwsh"} else "".join(cmd.args[flag + 1:flag + 2])
            elif stdin:
                inner_text = stdin
        elif cmd.program == "cmd" and (at := next((i for i, w in enumerate(cmd.args) if w.lower() == "/c"), None)) is not None:
            inner_text = " ".join(cmd.args[at + 1:])
        elif cmd.program in {"eval", "iex", "invoke-expression"}:
            inner_text = " ".join(cmd.args)
        elif cmd.program == "find" and (run := next((i for i, w in enumerate(cmd.args) if w in {"-exec", "-execdir", "-ok"}), None)) is not None:
            inner_text = " ".join(shlex.quote(w) for w in cmd.args[run + 1:])
        if inner_text:
            out += commands(inner_text, folder, powershell or cmd.program in {"powershell", "pwsh"}, depth + 1, known)
        if cmd.program == "git" and len(words) > 2 and words[1] in {"checkout", "switch"} and "--" not in words:
            branch = next((w for w in words[2:] if not w.startswith("-")), branch)
        out.append(cmd)
    return out
