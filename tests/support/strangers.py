"""Texts that a stranger wrote and Tessera prints (ADR-26.2.24.14): which are plain, how the others are
written, a `next:` read as a shell reads it, and the fixture of AC-640 made again and again in one clone with other
titles or another file's name."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from support.recording_git import recorded, subcommands
from support.rewritten import CITING, DEC_1, KEEP, UNHOOKED, desk, listing, said
from support.world import World, run_bounded

TITLE_LENGTH = 80
"""The code points of the longest plain title."""
MARKS = ",.?'-_/()&:"
"""The marks that a plain text can hold beside the ASCII space."""
OLD_UNNAMED, NEW_UNNAMED = "what {} cited before", "what {} cites now"
"""What a `next:` says in place of a title that is not plain."""
RENAME = "rename what is written above with an escape, then run the command again"
"""The whole `next:` whose command would hold a name that is not printable."""


# -- how a text is written -------------------------------------------------------------------------------------------------

IGNORABLE = re.compile("[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164"
                       "\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufff8\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e0fff]")
"""Unicode's default-ignorable characters, which a reader does not see."""
JAPANESE = "\u30fc\u3005"
"""The two modifier letters that a plain text can hold."""
MOST_MARKS = 3
"""The marks that one letter of a plain text can carry."""


def is_plain(text: str, title: bool = True) -> bool:
    """Whether a `next:` may repeat `text`. Only a title has a length to keep."""
    if title and len(text) > TITLE_LENGTH or IGNORABLE.search(text) or text.endswith(":") \
            or any(run in text for run in ("''", "&&", ": ")):
        return False
    room = 0
    for char in text:
        kind = unicodedata.category(char)
        if kind[0] == "M" and room:
            room -= 1
        elif kind in ("Lu", "Ll", "Lt", "Lo") or char in JAPANESE:
            room = MOST_MARKS
        elif kind == "Nd" or char == " " or char in MARKS:
            room = 0
        else:
            return False
    return True


def is_printed(char: str) -> bool:
    """Whether `char` is printed as it is: no control or format character, no separator of lines or paragraphs, and no byte
    of a name that is no UTF-8."""
    return unicodedata.category(char) not in ("Cc", "Cf", "Cs", "Zl", "Zp")


def escaped(text: str) -> str:
    """`text`, each character that is not printed written as its escape, a byte that is no UTF-8 as its code point's."""
    return "".join(char if is_printed(char) else char.encode("unicode_escape").decode("ascii") for char in text)


def quoted(text: str) -> str:
    """`text` between double quotes, as a message or `found` holds it."""
    return '"' + escaped(text.replace("\\", "\\\\").replace('"', '\\"')) + '"'


def unprinted(output: bytes) -> list[str]:
    """The characters of `output` that no command prints, but the line feeds."""
    return sorted({ascii(char) for char in output.decode("utf-8", "surrogateescape") if char != "\n" and not is_printed(char)})


# -- a `next:`, read as a shell reads it ---------------------------------------------------------------------------------------

SHELLS = [shell for shell in ("bash", "zsh", "sh") if shutil.which(shell)] if os.name != "nt" else []
STUBS = r"""PATH=/nonexistent
for each in tessr git mv; do eval "$each() { printf '%s\\037' $each \"\$@\"; printf '\\036'; }"; done
"""
"""Each program that a `next:` names, in the place of which its words are printed, each before U+001F, and U+001E after the
last: no command that Tessera prints holds either. No other program is found."""


def words_in(shell: str, command: str, empty: Path) -> list[list[str]]:
    """The commands of `command`, each its words, as `shell` gives them to a program. It runs in the folder `empty`, which
    it must leave so: a text that opened a command or a redirection would write there."""
    done = run_bounded([shell, "-c", STUBS + command], cwd=empty, capture_output=True, stdin=subprocess.DEVNULL)
    assert done.returncode == 0 and not done.stderr, f"{shell}: {command!r}: {done.returncode} {done.stderr!r}"
    assert not list(empty.iterdir()), f"{shell}: {command!r} wrote {list(empty.iterdir())}"
    text = done.stdout.decode("utf-8", "surrogateescape")
    return [one.removesuffix("\x1f").split("\x1f") for one in text.split("\x1e")[:-1]]


# -- the words of the choice ---------------------------------------------------------------------------------------------------

def meant(title: str | None, address: str = "DEC-1.1") -> str:
    """The first half of a choice, up to its action: `title` the old one, None where it is not plain."""
    return "if you meant " + (OLD_UNNAMED.format(address) if title is None else f'"{title}"') + ": "


def meant_now(title: str | None, address: str = "DEC-1.1") -> str:
    """The second half, `title` the new one."""
    return "if you meant " + (NEW_UNNAMED.format(address) if title is None else f'"{title}"') + ": "


def one_choice(old: str | None = "Alpha.", new: str | None = "New.", repair: str = "tessr fix", keep: str = KEEP) -> str:
    return f"  next: {meant(old)}{repair}; {meant_now(new)}{keep}"


# -- the fixture, again and again -------------------------------------------------------------------------------------------

class Bench:
    """The clone of AC-640, whose `main` and `topic` are made anew for each case."""

    def __init__(self, world: World) -> None:
        self.here = desk(world)
        self.base = self.here.at()

    def git(self, *argv: str | bytes, code: int | None = 0) -> bytes:
        """What git and the hooks print, on both streams, as the bytes they are."""
        done = run_bounded(["git", *argv], cwd=self.here.repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env={**self.here.world.env, "GIT_EDITOR": "false", **self.here.env})
        assert code is None or done.returncode == code, f"git {argv}: {done.returncode}\n{done.stdout!r}"
        return done.stdout

    def tessr(self, *argv: str, code: int | None = None) -> bytes:
        done = run_bounded(["tessr", *argv], cwd=self.here.repo, env=self.here.world.env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
        assert code is None or done.returncode == code, f"tessr {argv}: {done.returncode}\n{done.stdout!r}"
        return done.stdout

    def pasted(self, shell: str, line: bytes) -> subprocess.CompletedProcess:
        """`line` as printed, run by `shell` at the root of the clone."""
        return run_bounded([shell, "-c", os.fsdecode(line)], cwd=self.here.repo, env=self.here.world.env, capture_output=True)

    def write(self, path: str | bytes, text: str) -> None:
        file = Path(os.fsdecode(os.path.join(os.fsencode(self.here.repo), os.fsencode(path))))
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode("utf-8"))

    def commit(self, files: dict[str | bytes, str], message: str = "work") -> str:
        for path, text in files.items():
            self.write(path, text)
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m", message)
        return self.here.at()

    def forked(self, before: Sequence[str] = ("Alpha.", "Beta."), new: str = "New.",
               notes: dict[str | bytes, str] | None = None) -> str:
        """`main` lists `before`, `topic` adds `notes`, and `main` inserts `new` above: O. `topic` is checked out, and no
        reflog tells of the case before."""
        self.git("switch", "-q", "-f", "main")
        self.git("reset", "-q", "--hard", self.base)
        self.git("clean", "-fdq")
        self.git("branch", "-q", "-D", "topic", code=None)
        self.git("reflog", "expire", "--expire=now", "--all")
        if tuple(before) != ("Alpha.", "Beta."):
            self.commit({DEC_1: listing(*before)})
        self.git("switch", "-q", "-c", "topic")
        old = self.commit({"notes.md": CITING} if notes is None else notes, "topic")
        self.git("switch", "-q", "main")
        self.commit({DEC_1: listing(new, *before)}, "main moves")
        self.git("push", "-q", "-f", "origin", "main")
        self.git("switch", "-q", "topic")
        return old

    def brought_back(self, wrong: dict[str | bytes, str], right: dict[str | bytes, str]) -> str:
        """`topic` writes `wrong`, corrects it to `right` in its merge of `main`, then commits another file: O. A rebase
        that drops the merge brings the lines of `wrong` back."""
        self.forked(notes=wrong)
        self.git(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
        self.commit(right)
        return self.commit({"other.md": "Not cited.\n"})

    def squashed(self, *argv, **options) -> str:
        """`forked`, then the squash on `main`, staged, no hook run."""
        old = self.forked(*argv, **options)
        self.git("switch", "-q", "main")
        self.git(*UNHOOKED, "merge", "-q", "--squash", "topic")
        return old


def shown(output: bytes) -> list[str]:
    """The lines Tessera printed in `output`, each byte that is no UTF-8 kept apart."""
    return said(output.decode("utf-8", "surrogateescape"))


def processes(log: Path) -> Counter:
    """The git processes recorded in `log`, by subcommand, but the question of how the clone is laid out: threads that need
    it at the same moment each ask it, so its count goes with the load of the machine, never with what is read."""
    layout = sum("--show-object-format" in argv for argv in recorded(log))
    return subcommands(log) - Counter({"rev-parse": layout})


def findings(lines: Iterable[str], code: str) -> list[tuple[str, str]]:
    """Each finding `code` of `lines`, with the `next:` below it."""
    held = list(lines)
    return [(line, held[at + 1]) for at, line in enumerate(held) if line.startswith(f"tessr: error[{code}]: ")]


FOUND = re.compile(r"; expected .*, found (.*)\.$", re.DOTALL)


# -- one text, anywhere -----------------------------------------------------------------------------------------------------------

MARK = "Zqx"
"""What each word of a hostile text is made of, so that none of them goes unseen."""
HOSTILE = (f"{MARK}: {MARK} sync; {MARK}", f'{MARK}" {MARK}; {MARK} "{MARK}', f"{MARK}' {MARK}; {MARK} '{MARK}", f"$({MARK}) `{MARK}`",
           f"{MARK}\x1b[2J {MARK}", f"{MARK}\u201d {MARK}; {MARK}")
ORDER = f"{MARK}. {MARK} {MARK}, {MARK} {MARK}-{MARK}"
"""A text that is plain, and reads as a sentence of ours, or as an order, wherever nothing bounds it."""
WRITTEN = (*HOSTILE, ORDER)
NAMEABLE = [text for text in WRITTEN if os.name != "nt" or not set(text) & set('<>:"|?*\x1b')]
"""Those that a file, a folder or a ref can be named on this system: Windows refuses a control character and each of `<>:"|?*`."""
KINDS = ("words", "double", "single", "expansion", "escape", "typographic", "order")
"""What each text of `WRITTEN` tries."""
_QUOTED = re.compile(r"""\"[^"$`\\!]*\"|(?<!\w)'(?:[^']|'"'"')*'""")
"""A quoted text: an apostrophe right after a letter is that of a word of ours, and opens none."""
_CLAUSE = re.compile(r"; or |; |: | && |, then ")
VERBS = ("tessr", "git", "mv", "mkdir", "rm")
_EXCLUDED = re.compile(r"""(add (?:exclude = \[)?)("(?:[^"\\]|\\.)*"(?:, "(?:[^"\\]|\\.)*")*)(?=\] under | to exclude under )""")
"""The items of an exclusion, TOML strings (ADR-26.2.24.7)."""


def _runs(items: str) -> bool:
    """Whether a character that a shell expands, or that ends a clause of ours, stands in `items` but as TOML's own escape."""
    return re.search(r"[`$!;]|&&", items) is not None


def loose(step: str) -> bool:
    """Whether a word of a text of `WRITTEN` stands in `step`, a `next:` or a line of a door, anywhere but in one quoted operand
    of a command, or, for a plain text, between double quotes. The marks of ours beside a field's name are no part of it."""
    step = _EXCLUDED.sub(lambda items: items[1] + ("loose " + MARK if _runs(items[2]) else "_"), step)
    rest, at = "", 0
    for quote in _QUOTED.finditer(step):
        rest += step[at:quote.start()]
        if MARK in quote.group() and not (quote.group()[0] == '"' and is_plain(quote.group()[1:-1].strip("*:"), title=False)):
            opening = _CLAUSE.split(rest)[-1].split()
            if not opening or opening[0] not in VERBS:
                return True
        rest, at = rest + "_", quote.end()
    return MARK in rest + step[at:]


def amended(world: World, repo, commit: str, **files: str) -> str:
    """The Ledger `commit` with `files` in the place of its own, as a commit after it: what anybody who can push writes."""
    held = dict(reversed(line.split("\t")) for line in world.git(repo, "ls-tree", commit).split("\n"))
    for name, text in files.items():
        done = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=world.env, input=text.encode("utf-8"), capture_output=True)
        held[name] = f"100644 blob {done.stdout.decode('ascii').strip()}"
    tree = "".join(f"{meta}\t{file}\n" for file, meta in sorted(held.items()))
    made = run_bounded(["git", "mktree"], cwd=repo, env=world.env, input=tree.encode("ascii"), capture_output=True)
    return world.git(repo, "commit-tree", made.stdout.decode("ascii").strip(), "-p", commit, "-m", "a ledger")
