"""The replay of the command manual's examples (ADR-32.2.4, AC-400): an entry of the examples Registry run as a person
typing its page from the top would, its Setup then each example in the order the page shows them, on one state, in a new
empty folder `<root>/acme` (`PROJECT`) under ADR-32.2.4's fixed environment. What each command printed is read with
`<root>`, `<version>` and `<build>` written in place of their values, and `<pid>` and `<started>` in place of a
running engine's pid and start time.

A value a run draws afresh is held to its shape alone (`slots`), here and in the User guide's replay
(tests/support/guide_replay.py), and every other byte exactly. A Ledger commit holds its minter's random nonce and
clone id, so after a mint a Ledger head, the digest of the Ledger heads an answer read, and the digest of a plan that
reads Ledger commits differ from run to run: each is held to the same number of hex digits. So is every commit id a
command prints and the digest of a tree that differs (`N paths differ (<digest>)`), which the bytes of the
configuration decide: a schema bump changes every fixture's configuration, and so every such id (AC-586). A Provisional id's clone
segment is the clone's random id: it is held to 6 hex digits, its prefix and its sequence exactly. A running engine's
pid and start time are the process's: each is read as its marker, `<pid>` and `<started>`. Its pid space and its
uptime are the host's and the clock's: each is held to its form. A page's line is
kept where it matches the shape of the run's, so a write run leaves it unchanged, and a page shows one value for one
value of its run, wherever the run prints it (`Shown`): a Ledger heads digest printed twice is one Ledger state.

A plan's digest typed in a command, `--digest <16 hex>`, is what a person types after reading the plan: it must be a
digest an earlier example's output on the page printed, on a plan's `digest` line or as `"digest"` in a JSON answer, and
the run types the value its own run printed in that place (`Digests`). A typed digest no earlier output printed is a
defect of the page, a stale one first among them: held to its shape alone, it would replay a refusal the page never
meant, and a write run would record it.

`differences` says how the page departs from the run; `written` is the page with every `console` and `stderr` block
rewritten from it, so the run is the one source of every expected output. tests/doors/test_manual_replay.py checks
with it, and tools/manual_replay.py writes with it."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from support.question import TYPED
from support.world import (ANSWERING, ENGINE_STARTS_ENV, SRC, engines_left, knowledge_engines_left, path_first, run_bounded,
                           starts_in_flight, windows_environment, write_lf, write_sitecustomize)
from tessr import product_version
from tessr.doors.client import START_TIMEOUT_SECONDS
from tessr.doors.manual import EXITS, SECTION, SETUP, Entry
from tessr.foundation.wire import build_digest

GIT = shutil.which("git")
GIT_FOR_WINDOWS = (Path(run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8", check=True)
                        .stdout.strip()).parents[2].as_posix() if os.name == "nt" else None)
"""Where Git for Windows is installed, `/` written: a page's absolute POSIX path that names nothing on the host
(`git remote set-url origin /srv/git/acme.git`) reaches git under it (`C:/Program Files/Git/srv/git/acme.git`), as
Git's `sh` hands a native program a path of its own root, so a line naming it reads it back as the page's `/srv/…`."""
PROJECT = "acme"
"""The folder every entry runs in, under `<root>`: a project's name, as a reader's own folder would be, since an
answer that names the project's folder (`tessr init`'s `name`, an engine's working tree) shows it."""
HEX = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,64}(?![0-9A-Za-z])")
LEDGER_DIGEST = re.compile(r"(?:\bledgers:? |\"ledger_digest\\?\": ?\\?\"|^words \S+:[0-9a-f]{40}\S* )"
                           r"([0-9a-f]{12})(?![0-9A-Za-z])")
"""The digest of the Ledger heads an answer read (ADR-26.2.8): in a stamp (`ledgers <digest>`, or `ledgers: <digest>`
on a verbose one's own line), in a JSON answer, in a JSON answer written as a JSON string, as the MCP door's result
carries it in its `text` (`\"ledger_digest\":\"<digest>`), and last on the first line of a completion answer (`words
<coordinate> <ledger digest>`)."""
PLAN_DIGEST = re.compile(r"(?:\bdigest |\bfound |\"digest\": ?\")([0-9a-f]{16})(?![0-9A-Za-z])")
"""The digest of a plan, that of a reset, a purge, a clear, a restore, a sync or a draft stop, which hashes what the
plan reads, drawn afresh on each run: on its `digest` line, in a `next:` line that types it after `--digest`, in a
refusal's `found`, and in a JSON answer (AC-400)."""
TREE_DIGEST = re.compile(r"\b[0-9]+ paths? differs? \((?:digest )?([0-9a-f]{12})\)")
"""The digest of a tree that differs from its commit, in a stamp: `<n> paths differ (<digest>)` or `<n> paths differ
(digest <digest>)`, which the bytes of every differing file decide, the configuration's included (AC-586)."""
PROVISIONAL = re.compile(r"(?<![A-Za-z0-9_-])[A-Z][A-Z0-9]{0,7}-draft-([0-9a-f]{6})-[1-9][0-9]*(?![0-9])")
"""A Provisional id, `<PREFIX>-draft-<clone6>-<k>`: its group, the first 6 hex digits of the clone id."""
STAMP = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z"
"""A time as the engine writes it, UTC to the millisecond (`tessr.foundation.logstamp.stamp`)."""
DURATION = r"[0-9]+ (?:s|min|h|d)(?: [0-9]+ (?:s|min|h))?"
"""A duration as `tessr system engine status` writes it (`tessr.doors.cli.duration`)."""
PID = r"[1-9][0-9]*"
PID_MARK = "<pid>"
STARTED_MARK = "<started>"
MARKED_TEXT = ((re.compile(rf"^(  pid {{7}}){PID}$"), rf"\g<1>{PID_MARK}"),
               (re.compile(rf"^(  started {{3}}){STAMP}(, up {DURATION})$"), rf"\g<1>{STARTED_MARK}\g<2>"))
"""The lines of `tessr system engine status` for a running engine that hold its pid and its start time, each with the
line a block holds for it: the value written as its marker, as `<root>` is, since no reader's engine has that pid or
started then."""
MARKED_JSON = ((re.compile(rf'("pid": ?){PID}([,}}])'), rf"\g<1>{PID_MARK}\g<2>"),
               (re.compile(rf'("started": ?"){STAMP}(")'), rf"\g<1>{STARTED_MARK}\g<2>"))
"""The same values in its `--json` answer, read only on a line holding `"engine":"running"`."""
NATIVE = "(?:none|(?:command|search|hint)(?:, (?:command|search|hint))*)(?:; in Python: .+)?"
"""The native parts as the line `native` lists them, then those that run in Python, each with its reason."""
ENGINE_TEXT = ((re.compile(rf"^  started {{3}}{re.escape(STARTED_MARK)}, up ({DURATION})$"), (DURATION,)),
               (re.compile(rf"^  native {{4}}({NATIVE})$"), (NATIVE,)))
"""The lines of `tessr system engine status` for a running engine that hold its uptime, the clock's, and its native
parts, the machine's: each value a group, with the form a page's value there takes."""
PID_SPACE = r'"pid:\[[0-9]+\]"|null'
"""A pid space as the engine's `--json` answer writes it: the target of `/proc/self/ns/pid` on Linux, `null`
elsewhere, so a page written on one OS replays on the other."""
ENGINE_JSON = ((re.compile(rf'"pid_space": ?({PID_SPACE})'), (PID_SPACE,)),
               (re.compile(r'"up_seconds": ?([0-9]+)[,}]'), ("[0-9]+",)),
               (re.compile(r'"in_python": ?(\{[^{}]*\})'), (r"\{[^{}]*\}",)))
"""Its uptime in its `--json` answer, its pid space and the parts that run in Python, read only on a line holding `"engine":"running"`."""
RUNNING = re.compile(r'"engine": ?"running"')
TYPED_DIGEST = re.compile(r"--digest[ =]([0-9a-f]{16})(?![0-9A-Za-z])")
"""A plan's digest typed in a command: the confirmation of a reset, a purge or a clear."""
PRINTED_DIGEST = re.compile(r'^ *digest ([0-9a-f]{16})$|"digest": ?"([0-9a-f]{16})"')
"""A plan's digest as its plan prints it: on its `digest` line, or as `"digest"` in a JSON answer. A refusal's `found`
and its `expected digest` are not a plan's: the first is read again by a plan, the second echoes what was typed."""
HIGH_WATER = ".git/tessera/high-water.json"
"""A clone's high-water marks: the last Ledger head it saw of each Registry, which a reset or a regression may name
after no ref holds it."""


@dataclass(frozen=True)
class Ran:
    """What one example's command did: its exit and its standard output and error, line by line, placeholders
    written, and the commits it left."""

    exits: int
    stdout: tuple[str, ...]
    stderr: tuple[str, ...]
    commits: frozenset[str] = frozenset()
    """The id of every commit the repositories under `<root>` held once it exited (`drawn_commits`)."""


@dataclass(frozen=True)
class Replayed:
    """An entry run from its Setup: what each example's command did, in order, `failure`, the step that exited
    other than 0 and stopped the run before the next command, or empty, and `unbound`, each command that typed a
    digest no earlier output printed (`Digests`)."""

    entry: Entry
    ran: tuple[Ran, ...]
    failure: str
    unbound: tuple[str, ...] = ()


def printed_digests(printed: tuple[str, ...]) -> list[str]:
    """Every plan digest `printed` holds (`PRINTED_DIGEST`), in line order."""
    return [hit.group(1) or hit.group(2) for line in printed for hit in PRINTED_DIGEST.finditer(line)]


class Digests:
    """The plan digests a page printed so far, each with the value its run printed in the same place: the n-th digest
    an example's page output holds is the n-th its run printed. `bound` writes a command as a person types it: each
    digest it types replaced by the run's value of the page's digest, which is the one the reader read."""

    def __init__(self) -> None:
        self.run_of: dict[str, str] = {}
        self.last: str | None = None

    def saw(self, page: tuple[str, ...], run: tuple[str, ...]) -> None:
        """The digests an example's page output `page` holds, read against those its run printed, `run`."""
        for stated, printed in zip(printed_digests(page), printed_digests(run)):
            self.run_of[stated] = printed
        stated = printed_digests(page)
        if stated:
            self.last = stated[-1]

    def bound(self, command: str, where: str) -> tuple[str, list[str]]:
        """`command` as the run types it, and a defect for each digest it types that no earlier output printed,
        naming `where`, the command and the digest the last plan printed, when one did."""
        defects: list[str] = []

        def typed(hit: re.Match[str]) -> str:
            digest = hit.group(1)
            if digest in self.run_of:
                return hit.group(0).replace(digest, self.run_of[digest])
            before = (f"; the last plan the page printed has digest {self.last}" if self.last
                      else "; no earlier output on the page printed a plan's digest")
            defects.append(f"{where}: `{command}` types the digest {digest}, which no earlier output on the page "
                           f"printed{before}: type the digest the plan before it prints")
            return hit.group(0)

        return TYPED_DIGEST.sub(typed, command), defects


def environment(root: Path) -> dict[str, str]:
    """ADR-32.2.4's fixed environment: a home of its own, no system git configuration, fixed identities and dates,
    UTC, a UTF-8 locale, and a `PATH` naming the build's `tessr`, the suite's interpreter as `python3`, which a page's
    step runs, writing LF on its standard streams as a POSIX `python3` does (`sitecustomize` beside it; on Windows a
    text stream writes CR LF), and the system's `git` alone; on Windows, what a process needs from its parent too
    (`WINDOWS_ENVIRONMENT`): without `SYSTEMROOT` no socket opens, so a `tessr` run directly, not through Git's `sh`,
    which passes it on, could reach no engine. The build's `tessr`, and every engine it starts, which inherits its
    `PYTHONPATH`, load `ENGINE_STARTS_SHIM` (`write_sitecustomize`): each engine process records its start in
    `<root>/engine-starts` (`ENGINE_STARTS`) until it takes its clone's engine lock, so `replay` sees an engine
    still starting. The question a new Ledger asks is answered `y` (`ANSWERING`)."""
    bin_ = root / "bin"
    bin_.mkdir()
    interpreter = shlex.quote(Path(sys.executable).as_posix())  # quoted, and with `/`: the shell reads `\\` as an escape
    site = root / "python3-site"
    write_sitecustomize(site, 'for _stream in (_sys.stdout, _sys.stderr):\n    _stream.reconfigure(newline="\\n")\n')
    shim = root / "engine-starts-shim"
    write_sitecustomize(shim, ANSWERING)
    (root / ENGINE_STARTS).mkdir()
    tessr_path = shlex.quote(path_first(Path(shim.as_posix()), SRC.as_posix()))
    for name, command in (("tessr", f'PYTHONPATH={tessr_path} exec {interpreter} -m tessr "$@"'),
                          ("python3", f'PYTHONPATH={shlex.quote(site.as_posix())} exec {interpreter} "$@"')):
        write_lf(bin_ / name, f"#!/bin/sh\n{command}\n")
        (bin_ / name).chmod(0o755)
    (root / "home").mkdir()
    return {"HOME": str(root / "home"), "GIT_CONFIG_NOSYSTEM": "1", "TZ": "UTC", "LC_ALL": "C.UTF-8",
            "GIT_AUTHOR_NAME": "Ada", "GIT_AUTHOR_EMAIL": "ada@example.com", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
            "GIT_COMMITTER_NAME": "Ada", "GIT_COMMITTER_EMAIL": "ada@example.com",
            "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z", "PATH": os.pathsep.join([str(bin_), str(Path(GIT).parent),
                                                                                    "/usr/bin", "/bin"]),
            ENGINE_STARTS_ENV: str(root / ENGINE_STARTS),
            **windows_environment()}


ENGINE_STARTS = "engine-starts"
"""The folder under a replay's root where each engine process its environment starts records its start."""


def shell(root: Path, script: str, *, strict: bool) -> list[str]:
    """The command that runs `script` under `sh` (`-e` if `strict`), read from a file of its own under `<root>/sh`:
    handed to `sh -c` instead, it would reach Git's `sh` on Windows with each run of backslashes halved, as its
    command-line parser reads them, so a page's `\\\\` would run as `\\`. The file is named by its order among
    the run's scripts."""
    folder = root / "sh"
    folder.mkdir(exist_ok=True)
    path = folder / f"{sum(1 for _ in folder.iterdir()) + 1}.sh"
    write_lf(path, script + "\n")
    return ["sh", "-e", path.as_posix()] if strict else ["sh", path.as_posix()]


def lines(data: bytes, root: Path) -> tuple[str, ...]:
    """`data` as the lines a block holds: `<root>`, `<build>` and `<version>` written in place of their values, `root`
    under the name given and under its resolved one, which the engine prints (a temporary folder has both), the
    build digest whole (a `--json` answer's) as its 12 digits are, and a running engine's pid and start time as
    `<pid>` and `<started>` (`marked`), and the `y` that answered a question after it (`TYPED`)."""
    text = TYPED[0].sub(TYPED[1], data).decode("utf-8")
    names = {name for path in (root, root.resolve()) for name in (str(path), path.as_posix())}  # `/` on Windows too
    for name in sorted(names, key=len, reverse=True):  # the longest first: macOS's `/private/var/…` holds `/var/…`
        text = text.replace(name, "<root>")
    if GIT_FOR_WINDOWS is not None:
        text = text.replace(GIT_FOR_WINDOWS, "")
    text = text.replace(build_digest(), "<build>")
    text = text.replace(build_digest()[:12], "<build>")
    text = text.replace(product_version(), "<version>")
    found = text[:-1].split("\n") if text.endswith("\n") else text.split("\n") if text else []
    return tuple(marked(line) for line in found)


def marked(line: str) -> str:
    """`line` with a running engine's pid and start time written as their markers (`MARKED_TEXT`, and `MARKED_JSON`
    on its `--json` answer)."""
    for pattern, marker in MARKED_TEXT + (MARKED_JSON if RUNNING.search(line) else ()):
        line = pattern.sub(marker, line)
    return line


def repositories(work: Path) -> list[Path]:
    """Every git repository under `work`: a clone's working tree, by its `.git`, and a bare repository, a folder
    holding `HEAD`, `objects` and `refs`."""
    found = {git.parent for git in work.rglob(".git")}
    found |= {head.parent for head in work.rglob("HEAD")
              if head.is_file() and (head.parent / "objects").is_dir() and (head.parent / "refs").is_dir()
              and head.parent.name != ".git"}
    return sorted(found)


def drawn_commits(work: Path, env: dict[str, str]) -> frozenset[str]:
    """The id of every commit a repository under `work` holds, reachable from a ref or its reflog, `refs/tessera/`
    included, of every high-water mark a clone there records (`HIGH_WATER`), and of every Ledger head a floor's
    `purged` lines record (ADR-34.2.6): every Ledger commit, granted, fetched, reset, last seen or purged, and every
    commit of a branch, each of which the run draws afresh or derives from the configuration's bytes."""
    commits: set[str] = set()
    for repository in repositories(work):
        if (repository / HIGH_WATER).is_file():
            commits.update(re.findall(r"[0-9a-f]{40}", (repository / HIGH_WATER).read_text("utf-8")))
        commits.update(run_bounded(["git", "rev-list", "--all", "--reflog"], cwd=repository, env=env,
                                   capture_output=True, encoding="utf-8").stdout.split())
        floors = run_bounded(["git", "for-each-ref", "--format=%(objectname)", "refs/tessera/floor/",
                              "refs/tessera/fetched-floor/"], cwd=repository, env=env, capture_output=True,
                             encoding="utf-8").stdout.split()
        for floor in floors:
            purged = run_bounded(["git", "cat-file", "-p", f"{floor}:purged"], cwd=repository, env=env,
                                 capture_output=True, encoding="utf-8").stdout
            commits.update(line.split("\t")[1] for line in purged.splitlines() if line.count("\t") >= 1)
    return frozenset(commits)


def slots(line: str, commits: frozenset[str]) -> list[tuple[int, int, str]]:
    """Where `line`, as a run printed it, holds a value the run drew afresh, each with the pattern a page's value there
    matches, in line order: a Ledger heads digest, a plan's digest, a differing tree's digest, a hex run that starts
    the id of a commit the run holds (`commits`), or a commit id on a line naming a ref under `refs/tessera/`, such as the commit a plan would write
    there, each any hex of its length; a Provisional id's clone segment, any 6 hex digits; a running engine's pid
    space, uptime and native parts, each any value of its form. A span inside one already found is not read
    twice."""
    found = {(hit.start(1), hit.end(1), f"[0-9a-f]{{{len(hit.group(1))}}}")
             for pattern in (LEDGER_DIGEST, PLAN_DIGEST, TREE_DIGEST, PROVISIONAL) for hit in pattern.finditer(line)}
    hex_runs = list(HEX.finditer(line))
    found |= {(hit.start(), hit.end(), f"[0-9a-f]{{{len(hit.group())}}}") for hit in hex_runs
              if (len(hit.group()) == 40 and "refs/tessera/" in line)
              or any(commit.startswith(hit.group()) for commit in commits)}
    engine = ENGINE_TEXT + (ENGINE_JSON if RUNNING.search(line) else ())
    found |= {(hit.start(group), hit.end(group), form) for pattern, forms in engine for hit in pattern.finditer(line)
              for group, form in enumerate(forms, 1)}
    spans: list[tuple[int, int, str]] = []
    for start, end, form in sorted(found, key=lambda slot: (slot[0], -slot[1])):
        if not spans or start >= spans[-1][1]:
            spans.append((start, end, form))
    return spans


def shape(line: str, commits: frozenset[str]) -> re.Pattern[str]:
    """The lines a page may hold for `line` as a run printed it: `line` itself, each value of a slot (`slots`)
    replaced by its pattern, a group, in line order."""
    parts, at = [], 0
    for start, end, form in slots(line, commits):
        parts += [re.escape(line[at:start]), f"({form})"]
        at = end
    return re.compile("".join(parts) + re.escape(line[at:]))


HEX_FORM = "[0-9a-f]"
"""How the pattern of a slot starts when its value is drawn with a Ledger commit or a clone: a Ledger heads digest, a
plan's digest, a Ledger commit's id, a Provisional id's clone segment. One such value of a run is one state, wherever
the run prints it; an engine's pid space and uptime are the host's and the clock's, and say nothing of it."""


class Shown:
    """What one page shows for the values its run drew, read in page order, one instance per page and run.

    A line of the page stands when it matches the shape of the run's (`shape`), and the page shows one value for one
    value of the run (`HEX_FORM`): a Ledger heads digest the run printed twice is one Ledger state, so the page shows
    it as one value in both places, and two values of the run are two on the page. A page written over several runs
    would otherwise keep, line by line, a value of each run, each of the right shape, and show several digests for
    one Ledger state. The first place a page shows a value of the run decides it: a later place that shows another is
    read as showing the first, and a value the page already shows for another value of the run is read as the run's
    own."""

    def __init__(self) -> None:
        self.page_of: dict[str, str] = {}
        self.run_of: dict[str, str] = {}

    def lines(self, stated: tuple[str, ...], printed: tuple[str, ...],
              commits: frozenset[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The lines a write run leaves for what a run `printed` where the page holds `stated`, and how `stated`
        departs from one value per value of the run, one sentence per place: each line of `stated` that matches its
        line's shape when the page holds as many lines, else the run's line, every drawn value written as the page
        first showed it. `stated` is what the run printed exactly when it is those lines."""
        aligned = stated if len(stated) == len(printed) else (None,) * len(printed)
        out: list[str] = []
        departs: list[str] = []
        for page, line in zip(aligned, printed):
            hit = shape(line, commits).fullmatch(page) if page is not None else None
            parts, at = [], 0
            for group, (start, end, form) in enumerate(slots(line, commits), 1):
                drawn = line[start:end]
                value = hit.group(group) if hit is not None else drawn
                if form.startswith(HEX_FORM):
                    value, why = self._one(drawn, value)
                    if why and hit is not None:
                        departs.append(f"{page!r} shows {why}")
                parts += [line[at:start], value]
                at = end
            out.append("".join(parts) + line[at:])
        return tuple(out), tuple(departs)

    def _one(self, drawn: str, value: str) -> tuple[str, str]:
        """The value the page shows for `drawn`, a value of the run, where a line holds `value` in its place, and how
        `value` departs from it, empty when it is that value."""
        first = self.page_of.get(drawn)
        if first is not None:
            return first, "" if first == value else (f"{value} for a value of its run that the page showed as {first} "
                                                    "before: one Ledger state, two values")
        if self.run_of.get(value, drawn) != drawn:
            self.page_of[drawn] = self.run_of[drawn] = drawn
            return drawn, (f"{value} for a second value of its run: two Ledger states, one value")
        self.page_of[drawn], self.run_of[value] = value, drawn
        return value, ""


def replay(entry: Entry, root: Path) -> Replayed:
    """`entry` run in `root`, an empty folder: its Setup, then each example's steps and command in the page's order,
    each starting from the state every step before it left. Every engine it started is stopped at the end, one still
    starting included, as `World.stop_all` stops a world's: a command that starts an engine without waiting for it (a
    completion's `unanswered`, ADR-31.2.7) leaves a process that takes the engine lock only once its interpreter has
    started, so a stop sent before then finds no engine and returns, and a second engine in flight beside the first
    takes the lock the stop released. So the starts in flight are read, then the stop runs in the project's folder,
    a clone or a knowledge folder, and in every other clone under `root` whose engine serves (EX-47's `source`), until
    the stops follow a reading that found none, within `START_TIMEOUT_SECONDS`; then no engine serves a clone or a
    knowledge folder under `root`, or the replay fails naming each and what its last stop said, rather than leaving one
    to fail a later test of the session, and naming the step that failed before, if one did: neither hides the
    other."""
    env = environment(root)
    work = root / PROJECT
    work.mkdir()
    ran: list[Ran] = []
    digests = Digests()
    unbound: list[str] = []

    def run(script: str, *, strict: bool, cwd: Path = work) -> subprocess.CompletedProcess:
        return run_bounded(shell(root, script, strict=strict), cwd=cwd, env=env, capture_output=True,
                           stdin=subprocess.DEVNULL)

    def played() -> str:
        """The page run from its Setup, each command's outcome in `ran`: the step that exited other than 0, or empty."""
        for example in (None, *entry.examples):
            for step in entry.setup if example is None else example.steps:
                done = run(step, strict=True)
                if done.returncode != 0:
                    where = SETUP if example is None else example.title
                    return (f"{entry.file}: {where}: the step {step!r} exited {done.returncode}: "
                            f"{done.stderr.decode('utf-8', 'replace')}")
            if example is not None:
                command, defects = digests.bound(example.command, f"{entry.file}: {example.title}")
                unbound.extend(defects)
                done = run(command, strict=False)
                ran.append(Ran(done.returncode, lines(done.stdout, root), lines(done.stderr, root),
                               drawn_commits(root, env)))
                digests.saw(example.stdout, ran[-1].stdout)
        return ""

    def stopped() -> str:
        """Every engine the run started stopped: what is still in flight or serving once the stops return, or empty."""
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        last: dict[Path, subprocess.CompletedProcess] = {}
        while True:
            starting = starts_in_flight(root / ENGINE_STARTS)  # read before the stops: one locking during them is next
            for folder in dict.fromkeys([work, *engines_left(root)]):
                last[folder] = run("tessr system engine stop", strict=False, cwd=folder)
            if not starting:
                break
            if time.monotonic() >= deadline:
                return (f"engine starts {starting} still in flight {START_TIMEOUT_SECONDS:g} s after the replay's stop "
                        "began, holding no engine lock")
            time.sleep(0.01)
        left = [*engines_left(root), *knowledge_engines_left(root)]
        return "; ".join(
            f"{folder} still served once the replay's stops returned, its last stop exiting {last[folder].returncode}: "
            f"{last[folder].stderr.decode('utf-8', 'replace')}" if folder in last
            else f"{folder} still served once the replay's stops returned, never stopped" for folder in left)

    try:
        failure = played()
    except BaseException as raised:
        if left := stopped():
            raised.add_note(f"and the replay left engines: {left}")
        raise
    left = stopped()
    assert not left, left + (f"; and the replay had failed before: {failure}" if failure else "")
    return Replayed(entry, tuple(ran), failure, () if failure else tuple(unbound))



def differences(replayed: Replayed) -> list[str]:
    """How `replayed.entry`'s page departs from its run, one finding per example, each naming the entry's file and
    the example and quoting both sides in full; empty when every example replays. A value of a slot (`slots`) is held
    to its shape, every other byte exactly."""
    found = []
    shown = Shown()
    for example, ran in zip(replayed.entry.examples, replayed.ran):
        stdout, first = shown.lines(example.stdout, ran.stdout, ran.commits)
        stderr, second = shown.lines(example.stderr, ran.stderr, ran.commits)
        if ran.exits != example.exits or stdout != example.stdout or stderr != example.stderr:
            found.append(f"{replayed.entry.file}: {example.title}: exit {ran.exits} (stated {example.exits})\n"
                         f"stdout {list(ran.stdout)}\nexpected {list(example.stdout)}\n"
                         f"stderr {list(ran.stderr)}\nexpected {list(example.stderr)}"
                         + "".join(f"\n{why}" for why in (*first, *second)))
    if replayed.failure:
        found.append(replayed.failure)
    return found + list(replayed.unbound)


def written(text: str, replayed: Replayed) -> str:
    """`text`, the page of `replayed.entry`, with each example's `console` block rewritten from its run (the command
    line's `  # exits <n>` included) and its `stderr` block written, rewritten or removed to hold its standard error,
    a page's line kept where it matches the shape of the run's and a drawn value written as the page first showed it
    (`Shown`).
    Refused when the entry departs from its shape, a step of its run failed or a command typed a digest no earlier
    output printed: there is no run to write from."""
    if replayed.entry.defects or replayed.failure or replayed.unbound:
        raise ValueError(f"{replayed.entry.file}: nothing to write from: "
                         f"{'; '.join(replayed.entry.defects) or replayed.failure or '; '.join(replayed.unbound)}")
    source = text.split("\n")
    out: list[str] = []
    runs = iter(zip(replayed.entry.examples, replayed.ran))
    shown = Shown()
    section = 0
    at = 0
    current: Ran | None = None
    while at < len(source):
        line = source[at]
        if SECTION.match(line):
            section += 1
            if section > 1:
                example, ran = next(runs)
                current = Ran(ran.exits, shown.lines(example.stdout, ran.stdout, ran.commits)[0],
                              shown.lines(example.stderr, ran.stderr, ran.commits)[0])
        if current is not None and line == "```console":
            command = source[at + 1][2:]
            stated = EXITS.match(command)
            command = stated.group(1) if stated else command
            out += ["```console", f"$ {command}" + (f"  # exits {current.exits}" if current.exits else ""),
                    *current.stdout, "```"]
            at = source.index("```", at + 2) + 1
            after = at
            while after < len(source) and source[after] == "":
                after += 1
            if after < len(source) and source[after] == "```stderr":
                at = source.index("```", after + 1) + 1
            if current.stderr:
                out += ["", "```stderr", *current.stderr, "```"]
            continue
        out.append(line)
        at += 1
    return "\n".join(out)

