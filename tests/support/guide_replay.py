"""The replay of the User guide's examples (RUL-176, as tests/support/replay.py replays the manual's): each chapter of
`docs/user-guide/` run as a person typing it from the top would, on one state, in a new empty folder
`<root>/work` under the manual replay's fixed environment (ADR-32.2.4).

A chapter marks nothing a reader sees. Its examples are its fenced blocks that start with `$ `: each line starting
with `$ ` is a command, the lines after it, up to the next command or the fence, what it printed, standard output and
standard error as one terminal shows them, and a command that exits other than 0 says so after two spaces,
`  # exits <n>`, as the manual's do. What the replay needs beyond the page is in HTML comments, which a rendered page
does not show, each starting `<!-- replay`:

  * `<!-- replay` alone on its line, then shell lines, then `-->` alone on its line: steps run, `sh -e`, from the
    current folder before the next example, building the state the prose describes. `sh -e` stops at a failing
    command, but not at one that fails before the last command of an `&&` list: write such steps one per line;
  * `<!-- replay: in <folder> -->`: every later step and example runs in `<root>/work/<folder>` (`.` for
    `<root>/work`), the folder a second clone or a bare remote lives in;
  * `<!-- replay: at a terminal -->`: the next example's commands run on a pseudo-terminal, as a person at one types
    them, colour off (`NO_COLOR`). Each question a command asks is answered as the page shows it typed, the rest of
    the line the page holds after the question, and with Enter when the page holds the question alone; a terminal
    shows no space at a line's end, so none is written;
  * `<!-- replay: not run: <reason> -->`: the next example is not run, for the reason given (engine timing, a remote
    failure), and its block is left as written; a chapter counts it. Before a block holding no command, it says why
    the replay ties that block to no run (a synopsis, a file the reader writes that no step writes, an editor's log);
  * `<!-- replay: shows <command> -->`, `  # exits <n>` after the command when it exits other than 0: the next block
    opens on its one command line, `$ <command>` as the marker states it, its exit included, and the rest is what
    `<command>` printed, run there as an example's command is, so the page shows Tessera's output under the command
    a reader types for it, the filter that elides part of it included: an answer in `--json`, a refusal or a notice
    quoted alone, or a file Tessera writes (`cat .tessera/moves`). `<command>` may filter what it printed
    (`| sed -n 1p`), so a block quotes one line of a longer output. Its block is held to what it printed whoever's
    it is, as a command of Tessera's is, and `--write` rewrites the block, its command line and the exit its marker
    states. A `shows` block that does not open on its one command line is a defect of the chapter.

A block that holds no command and neither marker quotes nothing the replay knows of: `unmarked` lists each, so no
block showing what Tessera printed or wrote drifts from it silently.

Every other example runs, in page order. The guide shows Tessera's output and no other tool's, whose wording is that
tool's own and changes with its version (`tessera`): under a command of Tessera's, each of its pipelines running
`tessr`, the page shows what it printed; any other command, `git` or `cat`, runs and exits as the page states, and
the page shows nothing under it, run or not. What a command of Tessera's printed is read with `<root>`, `<version>`
and `<build>` written in place of their values, `<pid>` and `<started>` in place of a running engine's pid and
start time, and `<schema>` in place of the build's schema number where it states it in `schema = <n>` or `schema
<n>`; a step or a command reads `<schema>` as that number (AC-586), so a chapter states no schema number of its own. A value a run draws afresh, a Ledger head after a mint and every value
derived from it, a Provisional id's clone segment, a running engine's uptime, is held to its shape alone, as
the manual's replay holds it (tests/support/replay.py's `slots`), and a page's line is kept when it matches; a chapter
shows one value for one such value of its run, wherever the run prints it (tests/support/replay.py's `Shown`). A plan's
digest a command types is bound as the manual's replay binds it (tests/support/replay.py's `Digests`): it must be one
an earlier command's output in the chapter printed, and the run types its own run's value there; one no earlier output
printed is a defect, in an example not run too.
`differences` says how a chapter departs from its run; `written` is the chapter with every example run rewritten from
it. tests/system/test_guide_replay.py checks with it, and tools/guide_replay.py writes with it."""

from __future__ import annotations

import os
import re
import select
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from support.replay import Digests, Shown, drawn_commits, environment, lines, shell
from support.world import COMMAND_SECONDS, REPO, SRC, run_bounded
from tessr.config.config import SCHEMA_VERSION

GUIDE = REPO / "docs/user-guide"
OPEN = "<!-- replay"
CLOSE = "-->"
NOT_RUN = re.compile(r"^<!-- replay: not run: (\S.*?) -->$")
IN = re.compile(r"^<!-- replay: in (\S+) -->$")
TERMINAL = "<!-- replay: at a terminal -->"
SHOWS = re.compile(r"^<!-- replay: shows (\S.*?) -->$")
FENCE = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
EXITS = re.compile(r"^(.*?) {2}# exits ([0-9]+)$")
SCHEMA = "<schema>"
"""The configuration's schema the build reads, as a chapter writes it (AC-586): the replay reads it as the build's
number before it runs a step or a command, and writes it back where a run printed that number in `schema = <n>` or
`schema <n>`, so a bump of the build changes no chapter."""
PRINTED_SCHEMA = re.compile(rf"\bschema( =)? {SCHEMA_VERSION}\b")
QUIET_SECONDS = 0.3
"""How long a command on a terminal prints nothing after a line it left open, ending in a space, before the replay
takes that line for a question waiting for its answer."""


CONTROL = frozenset({"&&", "||", ";", "&", ";;", "|&"})
"""The operators that end a pipeline of a shell command line."""
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def tessera(text: str) -> bool:
    """Whether `text`, a command line, prints Tessera's output alone: each of its pipelines, between `&&`, `||` and
    `;`, runs `tessr` in one of its stages, the program a stage names after its `NAME=value` assignments. A stage
    before `tessr` feeds it; a stage after it, such as `head`, filters what it printed. `mkdir -p docs && tessr ...`
    is not: `mkdir` prints to the terminal as itself, so the page writes it on a line of its own."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    pipelines: list[list[list[str]]] = [[[]]]
    for token in lexer:
        if token in CONTROL:
            pipelines.append([[]])
        elif token == "|":
            pipelines[-1].append([])
        else:
            pipelines[-1][-1].append(token)
    return all(any(next((word for word in stage if not ASSIGNMENT.match(word)), None) == "tessr" for stage in pipeline)
               for pipeline in pipelines)


@dataclass(frozen=True)
class Command:
    """One command of an example: as typed, the exit it states (0 when it states none), and what it printed, line by
    line."""

    text: str
    exits: int
    output: tuple[str, ...]
    quoted: bool = False
    """Whether a `shows` marker names the command, its block quoting what it printed under its `$ ` line, whoever's
    it is."""

    @property
    def shown(self) -> bool:
        """Whether the page shows what it printed: a command of Tessera's (`tessera`), or one a `shows` marker
        names."""
        return self.quoted or tessera(self.text)


@dataclass(frozen=True)
class Example:
    """One example of a chapter: the line its block opens on (0-based) and the line after its closing fence, its
    indent, its commands in order, whether they run at a terminal, `not_run`, the reason it is not run, or empty, and
    `marker`, the line (0-based) of the `shows` marker that names its one command when its block quotes what that
    printed, else -1."""

    start: int
    end: int
    indent: str
    commands: tuple[Command, ...]
    terminal: bool
    not_run: str
    marker: int = -1


@dataclass(frozen=True)
class Quote:
    """A block of a chapter holding no command that no `shows` marker ties to a run: the line it opens on (0-based),
    its first line, and `not_run`, the reason its marker gives, empty when it has no marker."""

    start: int
    first: str
    not_run: str


@dataclass(frozen=True)
class Steps:
    """Hidden steps of a chapter: a shell script, and the line it starts on (1-based) for a message."""

    line: int
    script: str


@dataclass(frozen=True)
class Into:
    """`<!-- replay: in <folder> -->`: the folder, relative to `<root>/work`, every later step and example runs in."""

    folder: str


@dataclass(frozen=True)
class Chapter:
    """One chapter of the guide: its file name, what the replay does in order (steps, folder changes, examples), and
    `defects`, every way it departs from the shape the replay reads, each naming the file and line, empty when it has
    none."""

    file: str
    items: tuple[Steps | Into | Example, ...]
    defects: tuple[str, ...]
    quotes: tuple[Quote, ...] = ()

    @property
    def examples(self) -> tuple[Example, ...]:
        return tuple(item for item in self.items if isinstance(item, Example))

    @property
    def unmarked(self) -> tuple[Quote, ...]:
        """Every block holding no command that neither a `shows` nor a `not run` marker accounts for."""
        return tuple(quote for quote in self.quotes if not quote.not_run)


def typed_schema(text: str) -> str:
    """`text`, a step or a command as a chapter writes it, with `<schema>` read as the build's schema number."""
    return text.replace(SCHEMA, str(SCHEMA_VERSION))


def printed_schema(printed: tuple[str, ...]) -> tuple[str, ...]:
    """The lines a run printed, the build's schema number written `<schema>` where they state it in `schema = <n>` or
    `schema <n>`."""
    return tuple(PRINTED_SCHEMA.sub(rf"schema\1 {SCHEMA}", line) for line in printed)


STATED_SCHEMA = re.compile(r"\bschema(?: =)? [0-9]+\b")
"""`schema = <n>` or `schema <n>`, `<n>` a number: what no chapter says of the configuration (AC-586)."""
OTHER_FORMAT = re.compile(r"\bschema = 1\b")
OTHER_FILE = re.compile(r"\bignore\.toml\b|\btrust file\b")
"""The files of the guide that carry a format number of their own, `schema = 1`, which is not the configuration's and
stays (AC-586): the ignore list and a knowledge folder's trust file."""


def stated_schemas(text: str) -> list[int]:
    """The numbers of the lines of `text` that state the configuration's schema as a number: every `schema = <n>` and
    `schema <n>`, but a `schema = 1` whose own line, or a line above it with no blank line between, names a file of
    `OTHER_FILE`."""
    out, run = [], []
    for number, line in enumerate(text.split("\n"), 1):
        run = [*run, line] if line.strip() else []
        own = any(OTHER_FILE.search(above) for above in run)
        if STATED_SCHEMA.search(OTHER_FORMAT.sub("", line) if own else line):
            out.append(number)
    return out


def _commands(body: list[str], where: str) -> tuple[tuple[Command, ...], list[str]]:
    commands: list[Command] = []
    defects: list[str] = []
    for line in body:
        if line.startswith("$ "):
            typed = line[2:]
            stated = EXITS.match(typed)
            typed, exits = (stated.group(1), int(stated.group(2))) if stated else (typed, 0)
            if typed.endswith("\\"):
                defects.append(f"{where}: the command {typed!r} continues on the next line; write it on one")
            commands.append(Command(typed, exits, ()))
        else:
            last = commands[-1]
            commands[-1] = Command(last.text, last.exits, (*last.output, line))
    return tuple(commands), defects


def read_chapter(file: str, text: str) -> Chapter:
    """The chapter `file` of the guide, from its text: its hidden steps, folder changes and examples, in page
    order."""
    source = text.split("\n")
    items: list[Steps | Into | Example] = []
    quotes: list[Quote] = []
    defects: list[str] = []
    pending: dict[str, int] = {}  # the markers met that apply to the next example, each with its line
    at = 0
    while at < len(source):
        line = source[at]
        bare = line.strip()
        fence = FENCE.match(line)
        if fence:
            indent, marker = fence.group(1), fence.group(2)
            end = next((index for index in range(at + 1, len(source))
                        if source[index].startswith(indent) and source[index][len(indent):].rstrip() != ""
                        and set(source[index][len(indent):].rstrip()) == {marker[0]}
                        and len(source[index][len(indent):].rstrip()) >= len(marker)), None)
            if end is None:
                defects.append(f"{file}:{at + 1}: the fence opened as {line!r} is never closed")
                break
            body = [content[len(indent):] if content.startswith(indent) else content.lstrip(" ")
                    for content in source[at + 1:end]]
            where = f"{file}:{at + 1}"
            reason = next((key[len("not run: "):] for key in pending if key.startswith("not run: ")), "")
            shows = next((key[len("shows "):] for key in pending if key.startswith("shows ")), "")
            if shows and reason:
                defects.append(f"{where}: the block is both shown by `{shows}` and not run; keep one marker")
                pending = {}
            elif shows:
                stated = EXITS.match(shows)
                text_, exits = (stated.group(1), int(stated.group(2))) if stated else (shows, 0)
                typed = [content for content in body if content.startswith("$ ")]
                if body[:1] != [f"$ {shows}"] or len(typed) != 1:
                    defects.append(f"{file}:{pending[f'shows {shows}']}: `shows {shows}` is followed by a block "
                                   f"that does not open on its one command line, `$ {shows}`; found "
                                   f"{body[0] if body else 'an empty block'!r}")
                else:
                    items.append(Example(at, end + 1, indent, (Command(text_, exits, tuple(body[1:]), quoted=True),),
                                         "terminal" in pending, "", pending[f"shows {shows}"] - 1))
                pending = {}
            elif any(content.startswith("$ ") for content in body):
                if not body[0].startswith("$ "):
                    defects.append(f"{where}: a block holding a command starts with {body[0]!r}, not `$ `")
                else:
                    commands, broken = _commands(body, where)
                    defects += broken
                    if reason:
                        defects += [f"{where}: $ {command.text}: not run, and not Tessera's, so its page shows "
                                    f"nothing under it; found {list(command.output)}"
                                    for command in commands if command.output and not command.shown]
                    items.append(Example(at, end + 1, indent, commands, "terminal" in pending, reason))
                pending = {}
            else:
                defects += [f"{file}:{line_}: `{key}` is followed by a block holding no command"
                            for key, line_ in pending.items() if key == "terminal"]
                quotes.append(Quote(at, body[0] if body else "", reason))
                pending = {}
            at = end + 1
            continue
        if bare.startswith(OPEN):
            if bare == OPEN:
                end = next((index for index in range(at + 1, len(source)) if source[index].strip() == CLOSE), None)
                if end is None:
                    defects.append(f"{file}:{at + 1}: the replay steps opened here are never closed by `-->`")
                    break
                width = len(line) - len(line.lstrip(" "))
                items.append(Steps(at + 2, "\n".join(step[width:] if step[:width].strip() == "" else step
                                                      for step in source[at + 1:end])))
                at = end + 1
                continue
            skipped = NOT_RUN.match(bare)
            into = IN.match(bare)
            shown = SHOWS.match(bare)
            key = (f"not run: {skipped.group(1)}" if skipped else f"shows {shown.group(1)}" if shown
                   else "terminal" if bare == TERMINAL else None)
            if key is not None:
                if any(held.split(" ")[0] == key.split(" ")[0] for held in pending):
                    defects.append(f"{file}:{at + 1}: {bare!r} repeats a marker of the same example")
                pending[key] = at + 1
            elif into:
                items.append(Into(into.group(1)))
            else:
                defects.append(f"{file}:{at + 1}: {bare!r} is no replay marker: `<!-- replay`, "
                               f"`<!-- replay: in <folder> -->`, `{TERMINAL}`, `<!-- replay: not run: <reason> -->` "
                               f"or `<!-- replay: shows <command> -->`")
        at += 1
    defects += [f"{file}:{line_}: `{key}` is followed by no example" for key, line_ in pending.items()]
    return Chapter(file, tuple(items), tuple(defects), tuple(quotes))


def chapters(directory: Path = GUIDE) -> list[Chapter]:
    """Every chapter of the guide in `directory`, in file-name order, which is the guide's order."""
    return [read_chapter(path.name, path.read_text("utf-8")) for path in sorted(directory.glob("*.md"))]


@dataclass(frozen=True)
class Ran:
    """What one command did: its exit, what it printed line by line, and `commits`, the id of every commit the
    repositories of the run held once it exited."""

    text: str
    exits: int
    output: tuple[str, ...]
    commits: frozenset[str]


@dataclass(frozen=True)
class Replayed:
    """A chapter run from the top: what each example run did, by its block's first line (examples not run are
    absent), `failure`, the step that exited other than 0 and stopped the run, or empty, and `unbound`, each command
    that typed a digest no earlier output printed (`Digests`)."""

    chapter: Chapter
    ran: dict[int, tuple[Ran, ...]]
    failure: str
    unbound: tuple[str, ...] = ()


def departures(stated: Command, ran: Ran, shown: Shown) -> tuple[bool, tuple[str, ...]]:
    """Whether `stated`, a command as a page shows it, is what `ran` did: its text and exit, and, for a command of
    Tessera's, each line of its output, a drawn value held to its shape and to the one value the page shows for it
    (`shown`, the chapter's); then how its output departs from that one value, a sentence per place. Under any other
    command the page shows nothing, whatever it printed."""
    if not stated.shown:
        return (stated.text, stated.exits, stated.output) == (ran.text, ran.exits, ()), ()
    left, why = shown.lines(stated.output, ran.output, ran.commits)
    return (stated.text, stated.exits, stated.output) == (ran.text, ran.exits, left), why


def at_terminal(command: Command, cwd: Path, env: dict[str, str]) -> tuple[int, bytes]:
    """`command` run with its standard streams on a pseudo-terminal, colour off: each question it asks, a line it
    leaves open ending in a space and then prints nothing for `QUIET_SECONDS`, answered as `command`'s output shows it
    typed after that question, else with Enter. Its exit and what the terminal showed, each line's end LF and no space
    before it."""
    import pty  # here: Windows has no pseudo-terminal, and only a terminal example needs one

    typed = list(command.output)
    main, side = pty.openpty()
    started = time.monotonic()
    process = subprocess.Popen(["sh", "-c", command.text], cwd=cwd, env={**env, "NO_COLOR": "1"}, stdin=side,
                               stdout=side, stderr=side, start_new_session=True)
    os.close(side)
    shown = b""
    try:
        while True:
            if time.monotonic() - started > COMMAND_SECONDS:
                process.kill()
                raise AssertionError(f"{command.text} in {cwd} had not exited {COMMAND_SECONDS} s after it started; "
                                     f"the terminal showed {shown.decode('utf-8', 'replace')!r}")
            ready, _, _ = select.select([main], [], [], QUIET_SECONDS)
            if ready:
                try:
                    data = os.read(main, 65536)
                except OSError:
                    break
                if not data:
                    break
                shown += data
                continue
            question = shown.rsplit(b"\n", 1)[-1].decode("utf-8", "replace").replace("\r", "")
            if process.poll() is None and question.endswith(" "):
                answer = next((line for line in typed if line.startswith(question)), None)
                if answer is not None:
                    typed.remove(answer)
                os.write(main, (answer[len(question):] if answer is not None else "").encode("utf-8") + b"\n")
    finally:
        os.close(main)
    exits = process.wait(timeout=COMMAND_SECONDS)
    text = shown.replace(b"\r\n", b"\n")
    return exits, b"\n".join(line.rstrip(b" ") for line in text.split(b"\n"))


def _engines_stopped(work: Path, env: dict[str, str]) -> None:
    """Every engine a chapter started stopped: one per clone, so the stop runs in every clone under `work`, by this
    build's own interpreter (a `tessr` looked up on Windows is found on this process's `PATH`, not the chapter's), and
    every stop is run, and then a stop that failed fails the replay, naming each such clone."""
    failed = []
    for git in sorted(work.rglob(".git")):
        stopped = run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=git.parent,
                              env={**env, "PYTHONPATH": str(SRC)}, capture_output=True, stdin=subprocess.DEVNULL)
        if stopped.returncode != 0:
            failed.append(f"{git.parent}: exit {stopped.returncode}: {stopped.stdout!r} {stopped.stderr!r}")
    assert not failed, "tessr system engine stop failed in " + "; ".join(failed)


def replay(chapter: Chapter, root: Path) -> Replayed:
    """`chapter` run in `root`, an empty folder: its steps and examples in page order, each starting from the state
    every one before it left. Every engine it started is stopped at the end."""
    env = {**environment(root), "PYTHONUNBUFFERED": "1"}
    work = root / "work"
    work.mkdir()
    here = work
    ran: dict[int, tuple[Ran, ...]] = {}
    digests = Digests()
    unbound: list[str] = []
    try:
        for item in chapter.items:
            if isinstance(item, Into):
                here = (work / item.folder).resolve()
                here.mkdir(parents=True, exist_ok=True)
            elif isinstance(item, Steps):
                done = run_bounded(shell(root, typed_schema(item.script), strict=True), cwd=here, env=env, capture_output=True,
                                   stdin=subprocess.DEVNULL)
                if done.returncode != 0:
                    return Replayed(chapter, ran, f"{chapter.file}:{item.line}: the steps exited {done.returncode}: "
                                                  f"{(done.stdout + done.stderr).decode('utf-8', 'replace')}",
                                    tuple(unbound))
            elif item.not_run:
                for command in item.commands:
                    unbound += digests.bound(command.text, f"{chapter.file}:{item.start + 1}")[1]
            else:
                printed = []
                for command in item.commands:
                    typed, defects = digests.bound(typed_schema(command.text), f"{chapter.file}:{item.start + 1}")
                    unbound += defects
                    if item.terminal:
                        exits, shown = at_terminal(Command(typed, command.exits, command.output, command.quoted),
                                                   here, env)
                    else:
                        done = run_bounded(shell(root, typed, strict=False), cwd=here, env=env, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
                        exits, shown = done.returncode, done.stdout
                    printed.append(Ran(command.text, exits, printed_schema(lines(shown, root)),
                                       drawn_commits(work, env)))
                    if command.shown:
                        digests.saw(command.output, printed[-1].output)
                ran[item.start] = tuple(printed)
    finally:
        _engines_stopped(work, env)
    return Replayed(chapter, ran, "", tuple(unbound))


def differences(replayed: Replayed) -> list[str]:
    """How `replayed.chapter` departs from its run, one finding per command, each naming the chapter's file and the
    example's line and quoting both sides in full; empty when every example run replays."""
    found = list(replayed.chapter.defects)
    shown = Shown()
    for example in replayed.chapter.examples:
        for stated, printed in zip(example.commands, replayed.ran.get(example.start, ())):
            agreed, why = departures(stated, printed, shown)
            if agreed:
                continue
            where = f"{replayed.chapter.file}:{example.start + 1}: {'shows' if stated.quoted else '$'} {stated.text}"
            if stated.shown:
                found.append(f"{where}: exit {printed.exits} (stated {stated.exits})\nprinted  {list(printed.output)}"
                             f"\nexpected {list(stated.output)}" + "".join(f"\n{one}" for one in why))
            else:
                found.append(f"{where}: exit {printed.exits} (stated {stated.exits}); the page shows nothing under "
                             f"a command that is not Tessera's\nshown    {list(stated.output)}")
    if replayed.failure:
        found.append(replayed.failure)
    return found + list(replayed.unbound)


def block(stated: tuple[Command, ...], ran: tuple[Ran, ...], shown: Shown) -> list[str]:
    """The lines inside an example's fences once `ran` is written over `stated`: each `$ ` line, its exit stated when
    not 0, then, under a command of Tessera's, what it printed, a line the page holds kept where it agrees with the
    run's but for a drawn value, each written as the chapter first showed it (`shown`)."""
    out = []
    for command, printed in zip(stated, ran):
        out.append(f"$ {printed.text}" + (f"  # exits {printed.exits}" if printed.exits else ""))
        if not command.shown:
            continue
        out += shown.lines(command.output, printed.output, printed.commits)[0]
    return out


def written(text: str, replayed: Replayed) -> tuple[str, int]:
    """`text`, the chapter of `replayed`, with every example run rewritten from its run, and how many blocks that
    changed. Refused when the chapter departs from its shape, a step of its run failed or a command typed a digest no
    earlier output printed: there is no run to write from."""
    if replayed.chapter.defects or replayed.failure or replayed.unbound:
        raise ValueError(f"{replayed.chapter.file}: nothing to write from: "
                         f"{'; '.join(replayed.chapter.defects) or replayed.failure or '; '.join(replayed.unbound)}")
    source = text.split("\n")
    changed = 0
    shown = Shown()
    blocks = {example.start: block(example.commands, replayed.ran[example.start], shown)
              for example in replayed.chapter.examples if example.start in replayed.ran}
    for example in reversed(replayed.chapter.examples):
        ran = replayed.ran.get(example.start)
        if ran is None:
            continue
        inside = [f"{example.indent}{line}" if line else "" for line in blocks[example.start]]
        marker = source[example.marker] if example.marker >= 0 else ""
        if marker:
            exits = f"  # exits {ran[0].exits}" if ran[0].exits else ""
            marker = f"{marker[:len(marker) - len(marker.lstrip(' '))]}<!-- replay: shows {ran[0].text}{exits} -->"
        if source[example.start + 1:example.end - 1] != inside or marker != (source[example.marker] if marker else ""):
            changed += 1
            source[example.start + 1:example.end - 1] = inside
            if marker:
                source[example.marker] = marker
    return "\n".join(source), changed


def block_after(chapter: Path, lead: str) -> bytes:
    """What the command of the fenced block of `chapter` that follows its one line `lead` printed, each of its lines
    ending in LF: the block less the `$ ` line it opens on, as a `shows` block does; blank lines and one-line replay
    markers (`<!-- replay: ... -->`) between them skipped, since a rendered page shows neither and a marker says how
    the block is replayed, never what it holds."""
    found = chapter.read_text("utf-8").split("\n")
    assert found.count(lead) == 1, f"{chapter} holds the line {lead!r} {found.count(lead)} times"
    at = found.index(lead) + 1
    while found[at] == "" or (found[at].startswith(OPEN + ": ") and found[at].endswith(" -->")):
        at += 1
    assert found[at] == "```", f"no code block after {lead!r} in {chapter}: {found[at]!r}"
    end = found.index("```", at + 1)
    first = at + 2 if found[at + 1].startswith("$ ") else at + 1
    return "".join(line + "\n" for line in found[first:end]).encode("utf-8")
