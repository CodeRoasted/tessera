"""AC-300: on a terminal, `check`'s verdict, the `next:` lines, `status` and the help are coloured, and stripping the
colour gives the plain bytes (ADR-26.2.15, UG-19.4, "Text output and colour"). AC-300 succeeds a retired criterion: the
labels and the typed-key line keep the colours that criterion gave them.

Colour is decided in the CLI process, per stream, from its flags, its environment and whether the stream is a
terminal: the property lives in `cli.py` and its doors, so it is proved here, through real processes whose standard
output and standard error are pseudo-terminals (`Terminals`). A pseudo-terminal is put in raw mode, so the bytes read
from it are the bytes the process wrote: no LF becomes CR LF on the way.

Every coloured expectation is built from the same command's `--color=never` output by the criterion's spans, written
out here line by line (`painted`, `painted_check`, `painted_status`, `painted_help`), never by the code under test: one
equality proves the escape bytes, that no other byte is coloured, that each span opens and closes on its line, that
the columns stay aligned and that stripping gives the plain bytes. Nothing here reads a clock: a wait is bounded by
`WAIT_SECONDS`, a bound on a defect, never a condition of a pass."""

from __future__ import annotations

import itertools
import json
import os
import re
import signal
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.guide_replay import block_after
from support.hint import unhurried_hint
from support.mcp import CLIENT, declare_mcp
from support.status import ok
from support.world import COMMAND_SECONDS, REPO, WAIT_SECONDS, World, local_repo_with, run_bounded, write_lf
from tessr.doors.cli import _parser

YELLOW, RED, GREEN, CYAN, BOLD, RESET = b"\x1b[33m", b"\x1b[31m", b"\x1b[32m", b"\x1b[36m", b"\x1b[1m", b"\x1b[0m"
ESC = b"\x1b"
ESCAPE = re.compile(rb"\x1b\[[0-9;]*m")
"""An SGR escape sequence: what stripping the colour removes."""
TERMINAL = {"TERM": "xterm-256color"}
"""A colour terminal's environment; `NO_COLOR` is never in the world's environment unless a test sets it."""

FILES = itertools.count()
"""Numbers the files a run redirects a stream to, one per stream and run."""

POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal")

REGISTRIES = """\
schema = 14

[project]
name = "colour"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{PREFIX}-{n}-{title}.md"
"""
PLAN = """
[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""
SHAPE = """
[registries.notes.shape]
enforce = "{enforce}"

[[registries.notes.shape.fields]]
name = "Owner"
"""
NOTE_1 = "docs/notes/NOTE-1-one.md"
README = "README.md"
UNKNOWN = "NOTE-9"
"""A number `notes` never granted: `resolve` refuses it `E-RESOLVE-UNKNOWN`, and `README.md` cites it."""
REFUSED = b"error[E-RESOLVE-UNKNOWN]"


def _built(world: World, name: str) -> Path:
    """A Local-mode repository: `notes` holding NOTE-1 without the `Owner` field, then its shape on new entries
    landed (one grandfathered Entry it refuses, so `status` prints one notice), and `plan`, converged at counter 0,
    then withdrawn (`purge plan` has a ledger to plan); `README.md` citing NOTE-9; the `[mcp]` table declared; the
    commit hook installed, so that no run prints AC-303's notice of a clone with none."""
    repo = local_repo_with(world, {NOTE_1: "# NOTE-1 — One\n\nFirst.\n", README: f"# Readme\n\nSee {UNKNOWN}.\n"},
                           registries=REGISTRIES + PLAN, name=name)
    world.write_config(repo, REGISTRIES + SHAPE.format(enforce="new"), remote="")
    world.commit_all(repo, "B: the notes shape on new entries; plan withdrawn")
    ok(world.tessr(repo, "setup", "converge"), "converge after plan's withdrawal")
    declare_mcp(world, repo)
    ok(world.tessr(repo, "setup", "hooks"), "the commit hook")
    return repo


def colour_fixture(world: World) -> Path:
    return world.from_template("colour", "colour-fixture", _built)


@dataclass
class Printed:
    code: int
    out: bytes
    err: bytes


class _Drain:
    """Every byte a pseudo-terminal's master side reads until the slave side is closed by every process, read on a
    thread of its own so that a writer never blocks on a full buffer."""

    def __init__(self, master: int):
        self.master = master
        self.data = b""
        self.changed = threading.Condition()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self) -> None:
        while True:
            try:
                chunk = os.read(self.master, 65536)
            except OSError:
                chunk = b""
            with self.changed:
                if not chunk:
                    self.changed.notify_all()
                    return
                self.data += chunk
                self.changed.notify_all()

    def wait_for(self, holds, awaited: str) -> bytes:
        with self.changed:
            assert self.changed.wait_for(lambda: holds(self.data) or not self.thread.is_alive(), WAIT_SECONDS), \
                f"no {awaited} within {WAIT_SECONDS:g} s; read so far: {self.data!r}"
            assert holds(self.data), f"the stream ended before {awaited}; read: {self.data!r}"
            return self.data

    def ended(self) -> bytes:
        self.thread.join(WAIT_SECONDS)
        assert not self.thread.is_alive(), f"the terminal was still open {WAIT_SECONDS:g} s after its process ended"
        os.close(self.master)
        return self.data


def _terminal() -> tuple[int, int]:
    """A pseudo-terminal (master, slave), the slave in raw mode: what the process writes is what the master reads."""
    import tty
    master, slave = os.openpty()
    tty.setraw(slave)
    return master, slave


class Terminals:
    """`tessr <argv>` in `repo`, each of `stdout` and `stderr` a pseudo-terminal ("tty"), a pipe ("pipe") or a file
    ("file"); `typed` the lines a person types on a terminal standard input, none read otherwise."""

    def __init__(self, world: World, repo: Path, argv: tuple[str, ...], env: dict[str, str] | None = None,
                 stdout: str = "tty", stderr: str = "tty", typed: bytes | None = None, stdin_pipe: bool = False,
                 drop: tuple[str, ...] = ()):
        environment = {**world.env, **TERMINAL, **(env or {})}
        for name in drop:
            environment.pop(name, None)
        if repo not in world.clones:
            world.clones.append(repo)
        self.drains: dict[str, _Drain] = {}
        self.files: dict[str, Path] = {}
        handles, close = {}, []
        for stream, kind in (("stdout", stdout), ("stderr", stderr)):
            if kind == "tty":
                master, slave = _terminal()
                self.drains[stream] = _Drain(master)
                handles[stream] = slave
                close.append(slave)
            elif kind == "file":
                self.files[stream] = world.root / f"{stream}-{next(FILES)}.txt"
                handles[stream] = os.open(self.files[stream], os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
                close.append(handles[stream])
            else:
                handles[stream] = subprocess.PIPE
        if typed is not None:
            typing, keyboard = os.openpty()
            os.write(typing, typed)
            handles["stdin"], close = keyboard, close + [keyboard]
            self.typing: int | None = typing
        else:
            handles["stdin"] = subprocess.PIPE if stdin_pipe else subprocess.DEVNULL
            self.typing = None
        self.proc = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=repo, env=environment, **handles)
        for handle in close:
            os.close(handle)

    def __enter__(self) -> Terminals:
        return self

    def __exit__(self, *raised) -> None:
        """A run a failed assertion left: its process killed, its terminals drained and closed, no thread left."""
        if self.proc.returncode is None:
            self.proc.kill()
            self.finish()

    def finish(self) -> Printed:
        if self.proc.stdin is not None:
            self.proc.stdin.close()
        piped = {"stdout": self.proc.stdout, "stderr": self.proc.stderr}
        reads = {name: b"" for name in piped}
        readers = [threading.Thread(target=lambda name=name, pipe=pipe: reads.__setitem__(name, pipe.read()), daemon=True)
                   for name, pipe in piped.items() if pipe is not None]
        for reader in readers:
            reader.start()
        try:
            code = self.proc.wait(COMMAND_SECONDS)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            raise AssertionError(f"tessr had not exited {COMMAND_SECONDS} s after it started") from None
        for reader in readers:
            reader.join(WAIT_SECONDS)
        if self.typing is not None:
            os.close(self.typing)
        printed = {name: drain.ended() for name, drain in self.drains.items()}
        printed.update({name: path.read_bytes() for name, path in self.files.items()})
        printed.update({name: data for name, data in reads.items() if name not in printed})
        return Printed(code, printed["stdout"], printed["stderr"])


def run(world: World, repo: Path, *argv: str, **options) -> Printed:
    with Terminals(world, repo, argv, **options) as terminals:
        return terminals.finish()


# -- what AC-300 colours, written out from the criterion ---------------------------------------------------------

NEXT_LINE = re.compile(rb"^( *)next: (.+)$")
LABEL = re.compile(rb"^(tessr: )?(notice\[[a-z]+\]|error\[[A-Z0-9-]+\])")
VERDICT_PASSED = "✓ 0 findings".encode("utf-8")
HEADINGS = (b"Start a repository:", b"Every day:", b"Now and then:")
COMMAND_NAMES = (b"init", b"setup", b"status", b"sync", b"mint", b"retire", b"adopt", b"relink", b"check", b"brief",
                 b"resolve", b"explain", b"fix", b"draft", b"registry", b"ledger", b"system")
SUBCOMMAND_NAMES = (b"declare", b"detect", b"validate", b"converge", b"hooks", b"agents", b"horizon", b"clear", b"renumber",
                    b"confirm", b"name", b"start", b"move", b"migrate", b"reset", b"purge", b"restore", b"mcp", b"lsp", b"hint", b"graph", b"engine",
                    b"index", b"fetch", b"pre-commit", b"completion", b"complete")
ACTION_NAMES = (b"close", b"open", b"status", b"stop", b"rebuild")
"""The short help's three headings and the names `tessr help --all` lists at the start of their lines (AC-283), its
subcommands' actions included (ADR-26.2.24.11)."""
COLOR_HELP = "colour the text output: auto (default: on a terminal), always, never"


def stripped(data: bytes) -> bytes:
    return ESCAPE.sub(b"", data)


def painted_line(line: bytes) -> bytes:
    """One plain line as AC-300 colours it: on a `next:` line, the text after `next: ` bold; a notice's label
    yellow and a refusal's red, at the start of the line or after `tessr: `."""
    nexted = NEXT_LINE.match(line)
    if nexted:
        return nexted.group(1) + b"next: " + BOLD + nexted.group(2) + RESET
    labelled = LABEL.match(line)
    if labelled:
        colour = YELLOW if labelled.group(2).startswith(b"notice[") else RED
        return (labelled.group(1) or b"") + colour + labelled.group(2) + RESET + line[labelled.end():]
    return line


def painted(plain: bytes) -> bytes:
    return b"\n".join(painted_line(line) for line in plain.split(b"\n"))


def painted_check(plain: bytes, passed: bool) -> bytes:
    """`check`'s standard output: its first line, the verdict, green on a pass and red otherwise; the rest by line."""
    verdict, rest = plain.split(b"\n", 1)
    return (GREEN if passed else RED) + verdict + RESET + b"\n" + painted(rest)


def painted_status(plain: bytes) -> bytes:
    """`status`'s standard output: its header row bold after its two-space indent, the key that starts each row of
    the table under it cyan, the padding after the key plain; every other line by `painted_line`."""
    lines, table = [], False
    for line in plain.split(b"\n"):
        if table and line.startswith(b"  ") and line[2:3] != b" ":
            key = line[2:].split(b" ", 1)[0]
            lines.append(b"  " + CYAN + key + RESET + line[2 + len(key):])
            continue
        table = line.startswith(b"  KEY ")
        lines.append(b"  " + BOLD + line[2:] + RESET if table else painted_line(line))
    return b"\n".join(lines)


def painted_help(plain: bytes, headings: tuple[bytes, ...], names: tuple[bytes, ...]) -> bytes:
    """A help: each heading line bold, colon included, and a command's `examples:` heading and the `see:` that starts
    its last line (ADR-32.2.2); each listed name cyan where it starts its line, after two, four or six spaces and before the
    spaces that pad it."""
    lines = []
    for line in plain.split(b"\n"):
        indent = line[:len(line) - len(line.lstrip(b" "))]
        name = line[len(indent):].split(b" ", 1)[0]
        if line in (*headings, b"examples:"):
            lines.append(BOLD + line + RESET)
        elif line.startswith(b"see: "):
            lines.append(BOLD + b"see:" + RESET + line[len(b"see:"):])
        elif indent in (b"  ", b"    ", b"      ") and name in names and line[len(indent) + len(name):][:1] == b" ":
            lines.append(indent + CYAN + name + RESET + line[len(indent) + len(name):])
        else:
            lines.append(line)
    return b"\n".join(lines)


def never(world: World, repo: Path, *argv: str, **options) -> Printed:
    """`tessr <argv> --color=never` on the same terminals: the plain bytes, asserted free of any escape byte."""
    printed = run(world, repo, *argv, "--color=never", **options)
    assert ESC not in printed.out + printed.err, printed
    return printed


def never_help(world: World, repo: Path, *words: str) -> bytes:
    """`tessr <words> --color=never -h` on the same terminals, `--color` read before `-h` prints the help."""
    printed = run(world, repo, *words, "--color=never", "-h")
    assert (printed.code, printed.err) == (0, b"") and ESC not in printed.out, printed
    return printed.out


def clean(world: World, repo: Path) -> None:
    """`README.md` citing nothing in the working tree: `check` passes."""
    write_lf(repo / README, "# Readme\n\nNothing cited.\n")


# -- check's verdict --------------------------------------------------------------------------------------------

@POSIX_ONLY
@pytest.mark.parametrize("passed", [pytest.param(True, id="passing"), pytest.param(False, id="failing")])
def test_ac300_a_passing_check_prints_its_verdict_green_and_a_failing_one_red(world, passed):
    repo = colour_fixture(world)
    if passed:
        clean(world, repo)
    plain = never(world, repo, "check")
    printed = run(world, repo, "check")
    assert printed.code == plain.code == (0 if passed else 1), printed
    first = printed.out.split(b"\n", 1)[0]
    assert first == (GREEN + VERDICT_PASSED + RESET if passed else RED + b"1 finding in 1 file" + RESET), printed.out
    assert printed.out == painted_check(plain.out, passed), printed.out
    assert printed.err == painted(plain.err), printed.err


# -- next: lines ------------------------------------------------------------------------------------------------

@POSIX_ONLY
@pytest.mark.parametrize("argv, stream", [
    pytest.param(("status",), "out", id="status-standard-output"),
    pytest.param(("resolve", "NOTE-9"), "err", id="refusal-standard-error"),
    pytest.param(("check",), "err", id="findings-standard-error"),
])
def test_ac300_every_next_line_prints_its_text_bold_after_next(world, argv, stream):
    repo = colour_fixture(world)
    plain = getattr(never(world, repo, *argv), stream).split(b"\n")
    printed = getattr(run(world, repo, *argv), stream).split(b"\n")
    assert len(printed) == len(plain), (printed, plain)
    nexts = [at for at, line in enumerate(plain) if NEXT_LINE.match(line)]
    assert nexts, f"the premise: tessr {' '.join(argv)} prints a next: line: {plain}"
    for at in nexts:
        indent, text = NEXT_LINE.match(plain[at]).groups()
        assert printed[at] == indent + b"next: " + BOLD + text + RESET, printed[at]


# -- status -----------------------------------------------------------------------------------------------------

@POSIX_ONLY
def test_ac300_status_prints_its_header_bold_and_each_registry_key_cyan(world):
    repo = colour_fixture(world)
    plain = never(world, repo, "status")
    printed = run(world, repo, "status")
    assert (printed.code, printed.err) == (0, b""), printed
    lines = printed.out.split(b"\n")
    header = next(line for line in lines if line.startswith(b"  " + BOLD + b"KEY "))
    assert header.endswith(b"TITLE" + RESET), header
    assert any(line.startswith(b"  " + CYAN + b"notes" + RESET + b"  ") for line in lines), printed.out
    assert printed.out == painted_status(plain.out), printed.out
    assert stripped(printed.out) == plain.out


# -- the help ---------------------------------------------------------------------------------------------------

@pytest.mark.reads_repository
@POSIX_ONLY
@pytest.mark.parametrize("argv, names", [
    pytest.param(("help",), COMMAND_NAMES, id="help"),
    pytest.param(("help", "--all"), COMMAND_NAMES + SUBCOMMAND_NAMES + ACTION_NAMES, id="help-all"),
])
def test_ac300_the_help_prints_its_headings_bold_and_each_command_name_cyan(world, argv, names):
    repo = colour_fixture(world)
    piped = run(world, repo, *argv, stdout="pipe", stderr="pipe")
    printed = run(world, repo, *argv)
    assert (printed.code, printed.err, piped.code, piped.err) == (0, b"", 0, b""), (printed, piped)
    assert ESC not in piped.out, piped.out
    if argv == ("help",):
        assert piped.out == block_after(REPO / "docs/user-guide/020-errors.md",
                                         "It is this text, each line ending in LF:"), piped.out
    for heading in HEADINGS:
        assert BOLD + heading + RESET + b"\n" in printed.out, (heading, printed.out)
    assert b"\n  " + CYAN + b"init" + RESET + b"       set up" in printed.out, printed.out
    assert printed.out == painted_help(piped.out, HEADINGS, names), printed.out
    assert stripped(printed.out) == piped.out


@POSIX_ONLY
def test_ac300_fix_h_colours_its_headings_and_its_action_names(world):
    repo = colour_fixture(world)
    plain = never_help(world, repo, "fix")
    printed = run(world, repo, "fix", "-h")
    assert (printed.code, printed.err) == (0, b""), printed
    assert b"\n" + BOLD + b"actions:" + RESET + b"\n" in printed.out and \
        b"\n" + BOLD + b"options:" + RESET + b"\n" in printed.out, printed.out
    for name in (b"renumber", b"confirm", b"name"):
        assert b"\n  " + CYAN + name + RESET + b" " in printed.out, (name, printed.out)
    assert printed.out == painted_help(plain, (b"actions:", b"options:"), (b"renumber", b"confirm", b"name"))
    assert stripped(printed.out) == plain


@POSIX_ONLY
def test_ac300_an_argparse_help_colours_its_headings_alone(world):
    """`tessr check -h` is argparse's help: its group headings bold, nothing else coloured, Python's own colour off."""
    repo = colour_fixture(world)
    plain = never_help(world, repo, "check")
    printed = run(world, repo, "check", "-h")
    assert (printed.code, printed.err) == (0, b""), printed
    assert b"\n" + BOLD + b"options:" + RESET + b"\n" in printed.out, printed.out
    assert printed.out == painted_help(plain, (b"options:", b"positional arguments:"), ()), printed.out


# -- the labels and the typed-key line keep their colours -------------------------------------------------------

@POSIX_ONLY
def test_ac300_a_notice_label_stays_yellow_and_an_error_label_red(world):
    repo = colour_fixture(world)
    status = run(world, repo, "status")
    assert b"\n" + YELLOW + b"notice[shape]" + RESET + b": notes: " in status.out, status.out
    refused = run(world, repo, "resolve", UNKNOWN)
    assert refused.code == 1 and refused.out == b"", refused
    assert refused.err.startswith(b"tessr: " + RED + b"error[E-RESOLVE-UNKNOWN]" + RESET + b": "), refused.err
    assert refused.err == painted(never(world, repo, "resolve", UNKNOWN).err), refused.err


@POSIX_ONLY
@pytest.mark.parametrize("argv, prompt, code", [
    pytest.param(("ledger", "reset", "notes"), b"type the registry's key (notes) to apply this reset: ", b"E-RESET-CONFIRM",
                 id="reset"),
    pytest.param(("ledger", "purge", "plan"), b"type the registry's key (plan) to apply this purge: ", b"E-PURGE-CONFIRM",
                 id="purge"),
])
def test_ac300_the_typed_key_line_stays_red_and_ends_before_the_line(world, argv, prompt, code):
    """The line asking for the key to be typed is red, its reset written before what the person types; the wrong key
    typed, nothing is applied, and the refusal's label is red too."""
    repo = colour_fixture(world)
    plain = never(world, repo, *argv, typed=b"no\n")
    assert plain.code == 1 and plain.out.endswith(prompt), plain
    printed = run(world, repo, *argv, typed=b"no\n")
    assert printed.code == 1, printed
    assert printed.out == painted(plain.out[:-len(prompt)]) + RED + prompt + RESET, printed.out
    assert printed.err.startswith(b"tessr: " + RED + b"error[" + code + b"]" + RESET), printed.err
    assert printed.err == painted(plain.err), printed.err


# -- stripping the colour, and the streams that get none --------------------------------------------------------

STRIPPED = [
    pytest.param(("status",), id="status"),
    pytest.param(("check",), id="check"),
    pytest.param(("resolve", UNKNOWN), id="refusal"),
]


@POSIX_ONLY
@pytest.mark.parametrize("argv", STRIPPED)
def test_ac300_removing_every_escape_sequence_gives_the_never_bytes(world, argv):
    repo = colour_fixture(world)
    plain = never(world, repo, *argv)
    printed = run(world, repo, *argv)
    assert ESC in printed.out + printed.err, f"the premise: tessr {' '.join(argv)} colours on these terminals"
    assert (printed.code, stripped(printed.out), stripped(printed.err)) == (plain.code, plain.out, plain.err), printed


@POSIX_ONLY
@pytest.mark.parametrize("flags, env, streams", [
    pytest.param((), {"NO_COLOR": "1"}, "tty", id="NO_COLOR=1"),
    pytest.param((), {"TERM": "dumb"}, "tty", id="TERM=dumb"),
    pytest.param(("--color=never",), {}, "tty", id="color-never"),
    pytest.param((), {}, "file", id="both-streams-files"),
    pytest.param((), {}, "pipe", id="both-streams-pipes"),
    pytest.param((), {"FORCE_COLOR": "1"}, "pipe", id="FORCE_COLOR-under-a-pipe"),
])
def test_ac300_each_of_these_prints_no_escape_byte_on_either_stream(world, flags, env, streams):
    """Every span AC-300 colours, printed plain: the same bytes as `--color=never`, help included."""
    repo = colour_fixture(world)
    for argv in (("status",), ("check",), ("resolve", UNKNOWN)):
        plain = never(world, repo, *argv)
        printed = run(world, repo, *argv, *flags, env=env, stdout=streams, stderr=streams)
        assert (printed.code, printed.out, printed.err) == (plain.code, plain.out, plain.err), (argv, printed)
    helped = run(world, repo, "fix", *flags, "-h", env=env, stdout=streams, stderr=streams)
    assert (helped.code, helped.out, helped.err) == (0, never_help(world, repo, "fix"), b""), helped


@POSIX_ONLY
def test_ac300_colour_is_decided_per_stream(world):
    """Standard output a pipe, standard error a terminal: `check` prints its verdict and stamp plain, and colours
    its findings' labels and `next:` lines on standard error."""
    repo = colour_fixture(world)
    plain = never(world, repo, "check")
    printed = run(world, repo, "check", stdout="pipe")
    assert (printed.code, printed.out, printed.err) == (1, plain.out, painted(plain.err)), printed
    printed = run(world, repo, "check", stderr="pipe")
    assert (printed.code, printed.out, printed.err) == (1, painted_check(plain.out, False), plain.err), printed


def _no_escape_in_json(data: bytes) -> list:
    """The JSON documents of `data`, one per line, after asserting that neither a raw ESC byte nor an escaped one
    (`\\u001b`, which a JSON encoder writes for ESC) stands in any of their strings."""
    assert ESC not in data, data
    documents = [json.loads(line) for line in data.splitlines() if line.strip()]
    assert not [text for text in _strings(documents) if "\x1b" in text], data
    return documents


def _strings(value) -> list[str]:
    """Every string a decoded JSON value holds, keys included: an ESC inside one is a decoded `\\u001b`, which a
    second encoding would escape again and hide."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for key, item in value.items() for text in [key, *_strings(item)]]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


@POSIX_ONLY
@pytest.mark.parametrize("flags", [pytest.param((), id="json"), pytest.param(("--color=always",), id="json-always")])
def test_ac300_json_is_never_coloured(world, flags):
    repo = colour_fixture(world)
    printed = run(world, repo, "status", "--json", *flags)
    assert printed.code == 0 and printed.err == b"", printed
    notices = _no_escape_in_json(printed.out)[0]["notices"]
    assert [notice["kind"] for notice in notices] == ["shape"], notices
    checked = run(world, repo, "check", "--json", *flags)
    assert checked.code == 1 and checked.err == b"", checked
    assert [error["code"] for error in _no_escape_in_json(checked.out)[0]["errors"]] == ["E-CITE-UNKNOWN"], checked
    refused = run(world, repo, "resolve", UNKNOWN, "--json", *flags)
    assert refused.code == 1 and ESC not in refused.err, refused
    assert _no_escape_in_json(refused.out)[0]["error"]["code"] == "E-RESOLVE-UNKNOWN", refused.out


@POSIX_ONLY
@pytest.mark.parametrize("env", [pytest.param({}, id="files"), pytest.param({"NO_COLOR": "1"}, id="files-NO_COLOR"),
                                 pytest.param({"TERM": "dumb"}, id="files-TERM-dumb")])
def test_ac300_color_always_colours_files_as_a_terminal(world, env):
    """`--color=always` with both streams redirected to files prints the bytes of the pseudo-terminal run, over
    `NO_COLOR` and over `TERM=dumb`, which come after it in UG-19.4's order."""
    repo = colour_fixture(world)
    for argv in (("status",), ("check",), ("resolve", UNKNOWN)):
        on_terminal = run(world, repo, *argv)
        printed = run(world, repo, *argv, "--color=always", env=env, stdout="file", stderr="file")
        assert (printed.code, printed.out, printed.err) == (on_terminal.code, on_terminal.out, on_terminal.err), \
            (argv, printed, on_terminal)
        assert ESC in printed.out + printed.err, (argv, printed)
    helped = run(world, repo, "fix", "--color=always", "-h", env=env, stdout="file", stderr="file")
    assert helped.out == run(world, repo, "fix", "-h").out and ESC in helped.out, helped


# -- --color's help line ----------------------------------------------------------------------------------------

def _printing(parser, words: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    """Every command the parser declares `--color` for, by its words, depth first."""
    found = [words] if words and "--color" in parser._option_string_actions else []
    for name, sub in parser.commands.items():
        found += _printing(sub, (*words, name))
    return found


def color_entry(page: str) -> str:
    """The `--color` option's entry of a command's help, its lines joined by single spaces: from its line to the
    blank line, the next option's line or the next heading that ends it. The page's examples, which the manual's
    pages may word as they need, are no part of it."""
    entry: list[str] = []
    for line in page.splitlines():
        if entry and (not line.strip() or line.lstrip().startswith("-") or not line.startswith(" ")):
            break
        if entry or line.lstrip().startswith("--color <when>"):
            entry.append(line)
    return " ".join(" ".join(entry).split())


def test_ac300_every_commands_help_describes_color_as_colouring_the_text_output(world):
    repo = colour_fixture(world)
    commands = _printing(_parser())
    assert ("check",) in commands and ("system", "mcp") in commands and len(commands) > 20, commands
    wrong = {}
    for words in commands:
        helped = run_bounded([sys.executable, "-m", "tessr", *words, "-h"], cwd=repo, env=world.env,
                             capture_output=True, stdin=subprocess.DEVNULL)
        entry = color_entry(helped.stdout.decode("utf-8"))
        prefix = "with an action: " if words == ("system", "mcp") else ""
        if helped.returncode != 0 or entry != f"--color <when> {prefix}{COLOR_HELP}":
            wrong[words] = entry
    assert wrong == {}, wrong


def test_an_unknown_color_value_is_a_usage_error(world):
    repo = colour_fixture(world)
    refused = world.tessr(repo, "status", "--color=sometimes")
    assert refused.code == 1 and refused.out == "" and "error[E-CLI-USAGE]" in refused.err, refused
    answered = world.tessr(repo, "status", "--color=sometimes", "--json")
    assert answered.code == 1 and answered.error()["code"] == "E-CLI-USAGE", answered


@POSIX_ONLY
def test_an_empty_no_color_colours_as_if_unset(world):
    repo = colour_fixture(world)
    printed = run(world, repo, "status", env={"NO_COLOR": ""})
    assert printed.out == run(world, repo, "status").out and ESC in printed.out, printed.out


# -- the doors that never colour --------------------------------------------------------------------------------

DOOR_SETTINGS = [
    pytest.param({}, id="terminal"),
    pytest.param({"NO_COLOR": "1"}, id="NO_COLOR"),
    pytest.param({"TERM": "dumb"}, id="TERM-dumb"),
]
"""The environments a served door runs in; it takes no `--color`, which the command line refuses (UG-19.4)."""


@POSIX_ONLY
@pytest.mark.parametrize("env", DOOR_SETTINGS)
def test_ac300_the_mcp_door_never_colours(world, env):
    """A refused tool call's text is the one message shape, `error[<CODE>]` label and all (UG-6.4): printed by the door
    to a terminal, it carries no escape, raw or JSON-escaped."""
    repo = colour_fixture(world)
    with Terminals(world, repo, ("system", "mcp", "--client", CLIENT), env=env, stderr="pipe", stdin_pipe=True) as door:
        printed = _mcp_refusal(door)
    replies = {document.get("id"): document for document in _no_escape_in_json(printed.out)}
    text = replies[2]["result"]["content"][0]["text"]
    assert replies[2]["result"]["isError"] and REFUSED.decode() in text, replies[2]
    assert ESC not in printed.err, printed.err


def _mcp_refusal(door: Terminals) -> Printed:
    """The handshake, then a `resolve` of a number never granted, its reply awaited; the door then ended."""
    send = door.proc.stdin
    for message in ({"id": 1, "method": "initialize", "params": {
                        "protocolVersion": "2025-03-26", "capabilities": {},
                        "clientInfo": {"name": CLIENT, "version": "1.0"}}},
                    {"method": "notifications/initialized", "params": {}},
                    {"id": 2, "method": "tools/call", "params": {"name": "resolve", "arguments": {"address": UNKNOWN}}}):
        send.write(json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8") + b"\n")
        send.flush()
    door.drains["stdout"].wait_for(lambda data: b'"id":2' in data.replace(b" ", b""), "the tools/call reply")
    return door.finish()


def _frames(data: bytes) -> list[dict]:
    """The LSP messages framed in `data` (`Content-Length` headers), as far as whole frames go."""
    messages = []
    while b"\r\n\r\n" in data:
        header, rest = data.split(b"\r\n\r\n", 1)
        length = int(header.split(b"Content-Length: ")[1].split(b"\r\n")[0])
        if len(rest) < length:
            break
        messages.append(json.loads(rest[:length]))
        data = rest[length:]
    return messages


@POSIX_ONLY
@pytest.mark.parametrize("env", DOOR_SETTINGS)
def test_ac300_the_lsp_door_never_colours(world, env):
    """A diagnostic's message is the one message shape, `error[<CODE>]` label and all: published to a terminal, it
    carries no escape, raw or JSON-escaped."""
    repo = colour_fixture(world)
    with Terminals(world, repo, ("system", "lsp"), env=env, stderr="pipe", stdin_pipe=True) as door:
        printed = _lsp_diagnostics(door, repo)
    assert printed.code == 0 and ESC not in printed.out + printed.err, printed
    messages = _frames(printed.out)
    assert not [text for text in _strings(messages) if "\x1b" in text], messages
    shown = [item["message"] for message in messages if message.get("method") == "textDocument/publishDiagnostics"
             for item in message["params"]["diagnostics"]]
    assert any("error[" in message for message in shown), shown


def _lsp_diagnostics(door: Terminals, repo: Path) -> Printed:
    """The handshake, then `README.md` opened with a line citing NOTE-9 that the working tree does not hold, so the
    buffer is a change `check --changed` judges; its diagnostics awaited, then the door shut down."""
    uri = (repo / README).as_uri()

    def send(message: dict) -> None:
        body = json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8")
        door.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        door.proc.stdin.flush()

    def published(data: bytes) -> bool:
        return any(message.get("method") == "textDocument/publishDiagnostics" and message["params"]["uri"] == uri
                   and message["params"]["diagnostics"] for message in _frames(data))

    send({"id": 1, "method": "initialize", "params": {
        "processId": None, "rootUri": repo.as_uri(), "capabilities": {},
        "workspaceFolders": [{"uri": repo.as_uri(), "name": repo.name}]}})
    send({"method": "initialized", "params": {}})
    send({"method": "textDocument/didOpen", "params": {"textDocument": {
        "uri": uri, "languageId": "markdown", "version": 1,
        "text": (repo / README).read_text("utf-8") + f"\nAnd {UNKNOWN} again.\n"}}})
    door.drains["stdout"].wait_for(published, f"diagnostics for {README}")
    send({"id": 2, "method": "shutdown", "params": None})
    door.drains["stdout"].wait_for(lambda data: any(message.get("id") == 2 for message in _frames(data)),
                                   "the shutdown reply")
    send({"method": "exit", "params": None})
    return door.finish()


DOOR_LAUNCH = {"lsp": ("system", "lsp"), "mcp": ("system", "mcp", "--client", CLIENT)}


@POSIX_ONLY
@pytest.mark.parametrize("door", sorted(DOOR_LAUNCH))
@pytest.mark.parametrize("env", [pytest.param({}, id="terminal"), pytest.param({"NO_COLOR": "1"}, id="NO_COLOR"),
                                 pytest.param({"TERM": "dumb"}, id="TERM-dumb")])
def test_ac300_a_door_on_a_terminal_writes_its_three_lines_with_no_escape_byte(world, door, env):
    """Its three streams pseudo-terminals: the three lines a door writes when a person starts it (AC-271), awaited,
    then an interrupt; neither stream carries an escape byte, whatever the environment says."""
    repo = colour_fixture(world)
    with Terminals(world, repo, DOOR_LAUNCH[door], env=env, typed=b"") as served:
        said = served.drains["stderr"].wait_for(lambda data: data.count(b"\n") >= 3, "the three lines")
        assert said.startswith(f"tessr system {door}: ".encode()), said
        served.proc.send_signal(signal.SIGINT)
        printed = served.finish()
    assert printed.code == 130, printed
    assert ESC not in printed.out + printed.err, printed


@POSIX_ONLY
@pytest.mark.parametrize("argv", [("system", "lsp", "extra"), ("system", "mcp", "--client", CLIENT, "--color=always")],
                         ids=["tessr system lsp extra", "tessr system mcp --client claude-code --color=always"])
def test_ac300_a_served_doors_usage_refusal_carries_no_escape_byte(world, argv):
    """Refused before it serves, a door's refusal is still the door's: an editor's or an agent's host reads it. Under
    a pseudo-terminal it holds no escape byte, `--color=always` written included."""
    repo = colour_fixture(world)
    printed = run(world, repo, *argv)
    assert (printed.code, printed.out) == (1, b""), printed
    assert b"error[E-CLI-USAGE]" in printed.err and ESC not in printed.err, printed.err


@POSIX_ONLY
def test_ac300_the_commit_hooks_refusal_is_coloured_on_a_terminal_and_plain_in_a_pipe(world):
    """`tessr system pre-commit` refused outside every git working tree: both streams pseudo-terminals, its refusal's
    label red and its `next:` text bold; both pipes, the same refusal plain, the bytes a pipe gets (UG-7.5)."""
    nowhere = world.root / "nowhere"
    nowhere.mkdir()
    plain = run(world, nowhere, "system", "pre-commit", stdout="pipe", stderr="pipe")
    assert plain.code != 0 and plain.out == b"" and ESC not in plain.err, plain
    assert plain.err.startswith(b"tessr: error[E-GIT]"), plain.err
    printed = run(world, nowhere, "system", "pre-commit")
    assert (printed.code, printed.out, printed.err) == (plain.code, b"", painted(plain.err)), printed


@POSIX_ONLY
def test_mcp_status_colours_its_refusal_outside_every_git_working_tree(world):
    """`tessr system mcp status` is a command of the door, not the door: refused `E-GIT` outside every git working
    tree, it colours its refusal under `--color=always` and not under `--color=never` (UG-19.4)."""
    nowhere = world.root / "nowhere"
    nowhere.mkdir()
    plain = run(world, nowhere, "system", "mcp", "status", "--color=never")
    assert plain.code != 0 and plain.out == b"" and ESC not in plain.err, plain
    assert plain.err.startswith(b"tessr: error[E-GIT]"), plain.err
    coloured = run(world, nowhere, "system", "mcp", "status", "--color=always", stdout="pipe", stderr="pipe")
    assert (coloured.code, coloured.out) == (plain.code, b""), coloured
    assert coloured.err.startswith(b"tessr: " + RED + b"error[E-GIT]" + RESET), coloured.err
    assert coloured.err == painted(plain.err), coloured.err


@POSIX_ONLY
@pytest.mark.parametrize("flags, env", [
    pytest.param((), {}, id="terminal"),
    pytest.param((), {"NO_COLOR": "1"}, id="NO_COLOR"),
    pytest.param((), {"TERM": "dumb"}, id="TERM-dumb"),
])
def test_ac300_the_prompt_hint_never_colours(world, flags, env):
    """`tessr system hint --hook` prints one JSON object (UG-6.3): to a terminal, the notice it shows the user and the note
    it gives the model carry no escape, raw or JSON-escaped. The run is one that prints: its deadline lifted
    (`support.hint.unhurried_hint`) and the engine running, a prompt naming NOTE-1 is answered, and the answer is asserted present before it is judged
    plain."""
    repo = colour_fixture(world)
    prompt = json.dumps({"prompt": "what did NOTE-1 decide?"}).encode("utf-8")
    ok(world.tessr(repo, "status"), "status, starting the engine: the door never waits for a start")
    with Terminals(world, repo, ("system", "hint", "--hook", "claude-code", *flags), env={**unhurried_hint(world), **env},
                   stderr="tty", stdin_pipe=True) as door:
        door.proc.stdin.write(prompt)
        printed = door.finish()
    assert printed.code == 0 and printed.err == b"", printed
    answer, = _no_escape_in_json(printed.out)
    assert "NOTE-1" in answer["systemMessage"] and "NOTE-1" in answer["hookSpecificOutput"]["additionalContext"], answer


@POSIX_ONLY
def test_ac300_the_prompt_hint_takes_no_color_option(world):
    """The hook door accepts exactly its own arguments and exits 0 silently on any other (UG-6.3): `--color=always`
    gets no colour because it gets no output at all. Pinned, so a door that starts accepting `--color` meets the
    test above instead."""
    repo = colour_fixture(world)
    with Terminals(world, repo, ("system", "hint", "--hook", "claude-code", "--color=always"), env=unhurried_hint(world),
                   stderr="tty", stdin_pipe=True) as door:
        door.proc.stdin.write(json.dumps({"prompt": "what did NOTE-1 decide?"}).encode("utf-8"))
        printed = door.finish()
    assert (printed.code, printed.out, printed.err) == (0, b"", b""), printed


# -- the engine never colours -----------------------------------------------------------------------------------

@POSIX_ONLY
def test_an_engine_started_without_colour_answers_a_terminal_in_colour(world):
    """The process that prints decides: an engine started by a `status` under `NO_COLOR=1` with no terminal answers a
    later `status` on a terminal, which prints the coloured bytes. The engine is the same one, its `engine.json`
    unchanged across the second run."""
    repo = colour_fixture(world)
    engine = repo / ".git/tessera/engine.json"
    assert not engine.exists(), "the premise: no engine runs before the first status"
    started = run(world, repo, "status", env={"NO_COLOR": "1"}, stdout="pipe", stderr="pipe")
    assert started.code == 0 and ESC not in started.out + started.err, started
    before = engine.read_bytes()
    printed = run(world, repo, "status")
    assert engine.read_bytes() == before, "a second engine answered the terminal run"
    assert printed.out == painted_status(started.out), printed.out


# -- Windows ----------------------------------------------------------------------------------------------------

class _Console:
    """A Windows console as `kernel32` answers for it: its mode, and whether `SetConsoleMode` takes a new one."""

    def __init__(self, mode: int, settable: bool):
        self.mode, self.settable, self.asked = mode, settable, []

    def GetConsoleMode(self, handle, pointer) -> int:
        pointer._obj.value = self.mode
        return 1

    def SetConsoleMode(self, handle, mode: int) -> int:
        self.asked.append(mode)
        return 1 if self.settable else 0


class _ConsoleStream:
    def isatty(self) -> bool:
        return True

    def fileno(self) -> int:
        return 1


@pytest.mark.parametrize("mode, settable, coloured", [
    pytest.param(0, False, False, id="processing-cannot-be-turned-on"),
    pytest.param(0, True, True, id="processing-turned-on"),
    pytest.param(0x0004, False, True, id="processing-already-on"),
])
def test_a_windows_console_without_virtual_terminal_processing_gets_no_colour(monkeypatch, mode, settable,
                                                                                    coloured):
    """No pseudo-terminal can stand for a Windows console, and a Windows runner has no console to refuse the mode:
    the clause is proved at the decision `cli` takes, `kernel32` answering as a console whose virtual terminal
    processing (0x0004) is off and cannot be turned on. The two other rows show the same decision able to say yes,
    so the refusal is the console's answer, not a path that never colours."""
    import ctypes
    import types

    from tessr.doors import cli

    console = _Console(mode, settable)
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, use_last_error=False: console, raising=False)
    monkeypatch.setitem(sys.modules, "msvcrt", types.SimpleNamespace(get_osfhandle=lambda fileno: 7))
    monkeypatch.setattr(sys, "platform", "win32")
    for name in ("NO_COLOR", "TERM"):
        monkeypatch.delenv(name, raising=False)
    assert cli._coloured(_ConsoleStream(), "auto") is coloured
    assert console.asked == ([] if mode & 0x0004 else [mode | 0x0004]), console.asked


@POSIX_ONLY
@pytest.mark.parametrize("staged", ["refusal", "notice"])
def test_ac300_hooks_run_is_coloured_on_a_terminal_and_unchanged_in_a_pipe(world, staged):
    """`tessr system pre-commit`, on a refusal and on a pass holding a draft's notice (UG-7.5, AC-75). Both streams
    pipes, or both files, or one stream a terminal and the other a pipe: no escape byte, and its lines are
    among those `check --tree staged --changed --color=never` prints. Both streams pseudo-terminals: those same bytes
    coloured as `check` colours them, the refusal's verdict red as its first line, each label in its colour and each
    `next:` text bold."""
    repo = local_repo_with(world, {NOTE_1: "# NOTE-1 — One\n\nFirst.\n"}, registries=REGISTRIES, name="hooked")
    world.git(repo, "checkout", "-q", "-b", "drafts")
    if staged == "refusal":
        write_lf(repo / README, f"# Readme\n\nSee {UNKNOWN}.\n")
    else:
        assert world.tessr(repo, "mint", "notes", "Cache", "--provisional").code == 0
    world.git(repo, "add", "-A")
    plain = never(world, repo, "check", "--tree", "staged", "--changed")
    piped = run(world, repo, "system", "pre-commit", stdout="pipe", stderr="pipe")
    assert (piped.code, piped.err, ESC in piped.out) == (plain.code, b"", False), piped
    lines = (plain.out + plain.err).splitlines()
    assert piped.out.splitlines() and set(piped.out.splitlines()) <= set(lines), (piped, lines)
    for streams in ({"stdout": "file", "stderr": "file"}, {"stdout": "tty", "stderr": "pipe"},
                    {"stdout": "pipe", "stderr": "tty"}):
        assert run(world, repo, "system", "pre-commit", **streams) == piped, streams
    hooked = run(world, repo, "system", "pre-commit")
    coloured = painted(piped.out) if staged == "notice" else painted_check(piped.out, False)
    assert (hooked.code, hooked.out, hooked.err) == (piped.code, coloured, b""), hooked
    assert (RED if staged == "refusal" else YELLOW) in hooked.out, hooked.out
