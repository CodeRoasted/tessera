"""A repository whose one File registry `coins` holds table rows, with its bare remote and its clones: what the tests of
stated numbers (`support.stated`) and of the repairs of every row share.

`host` has no hook and runs no `tessr`: it writes `main` (`land`, `merge`) as a host's merge button does, or as a
maintainer who skips the check, and pushes the branch of a pull request (`branch`). `a` and `b` are two clones that run
it. A file is written from its rows (`coins`), each a tuple of cells, so a test says what a branch did to a row and
never which line it stands on (`at`)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from support.world import FETCH_LEDGERS, Result, World, configured, run_bounded, write_lf

ALLOC = "refs/tessera/alloc/coins"
CONFIG = ".tessera/registries.toml"
FILE = "docs/coins.md"
MOVES = ".tessera/moves"
Row = tuple[str, ...]


def coins(rows: Sequence[Row], header: Row) -> str:
    """The file: its title, then one table under `header` that holds `rows`."""
    lines = [header, ("---",) * len(header), *rows]
    return "# Coins\n\n" + "".join("| " + " | ".join(cells) + " |\n" for cells in lines)


def at(rows: Sequence[Row], row: Row, nth: int = 0) -> int:
    """The line of the file `coins` writes for `rows` that holds `row`, the `nth` of its equals."""
    return 5 + [index for index, held in enumerate(rows) if held == row][nth]


def key_cell(rows: Sequence[Row], row: Row, nth: int = 0) -> str:
    """Where a finding at the key cell of `row` stands, the key column being the first."""
    return f"{FILE}:{at(rows, row, nth)}:3"


def registry(rows: str, more: str = "counter_start = 1", path: str = FILE) -> str:
    """The configuration of the File registry `coins`, its row form the lines `rows` and its number source `more`."""
    return (f'schema = 15\n\n[project]\nname = "coins"\n\n[registries.coins]\nprefix = "COIN"\ntitle = "Coin types"\n{more}\n\n'
            f'[registries.coins.storage]\nkind = "file"\npath = "{path}"\n\n[registries.coins.rows]\n{rows}\n')


@dataclass(frozen=True)
class Finding:
    code: str
    at: str
    """Where it stands, its line and column with it."""
    message: str
    next: str


def findings(text: str) -> list[Finding]:
    """Every error the lines of `text` hold, each with its own `next:`, never that of a notice printed after it."""
    out: list[Finding] = []
    last = False
    for line in text.splitlines():
        head = re.match(r"tessr: error\[(E-[A-Z-]+)\]: ((\S+): .*|.*)$", line)
        if head:
            out.append(Finding(head[1], head[3] or "", head[2], ""))
            last = True
        elif line.startswith("tessr: "):
            last = False
        elif line.startswith("  next: ") and last:
            out[-1] = Finding(out[-1].code, out[-1].at, out[-1].message, line.removeprefix("  next: "))
    return out


def told(result: Result) -> str:
    return f"exit {result.code}\n{result.out}{result.err}"


def ran(result: Result, what: str) -> Result:
    assert result.code == 0, f"{what}: {told(result)}"
    return result


def within(world: World, clone: Path, seconds: float, *argv: str) -> Result:
    """`tessr <argv>` in `clone`, which answers within `seconds`: its engine is started by another command first, so the
    figure is the command's own. One that does not answer in time fails the test, and its engine is killed, since an
    engine at work reads no request to stop."""
    ran(world.tessr(clone, "setup", "validate"), "setup validate, which starts the engine")
    began = time.monotonic()
    try:
        done = subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=clone, env=world.env, capture_output=True,
                              encoding="utf-8", timeout=seconds)
    except subprocess.TimeoutExpired:
        os.kill(json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"], signal.SIGKILL)
        raise AssertionError(f"tessr {' '.join(argv)} had not answered {seconds:g} s after it started") from None
    result = Result(done.returncode, done.stdout, done.stderr)
    assert time.monotonic() - began <= seconds, f"tessr {' '.join(argv)} answered after {seconds:g} s: {told(result)}"
    return result


def refused(result: Result, *expected: tuple[str, str]) -> list[Finding]:
    """`result` exits 1 with exactly the findings `expected`, each a code and where it stands, in any order; those, in
    the order of `expected`."""
    found = findings(result.err)
    assert result.code == 1 and sorted((item.code, item.at) for item in found) == sorted(expected), \
        f"expected {sorted(expected)}, found {sorted((item.code, item.at) for item in found)}\n{told(result)}"
    return [next(item for item in found if (item.code, item.at) == wanted) for wanted in expected]


def has(result: Result, code: str, where: str) -> Finding:
    """`result` exits 1 and holds one finding `code`, at `where`; others may stand beside it."""
    found = [item for item in findings(result.err) if item.code == code]
    assert result.code == 1 and [item.at for item in found] == [where], \
        f"expected one {code} at {where}, found {[item.at for item in found]}\n{told(result)}"
    return found[0]


@dataclass
class Repo:
    """The remote and its three clones; `made` counts the fresh ones made since."""

    world: World
    remote: Path
    host: Path
    a: Path
    b: Path
    made: int = field(default=0)

    # What a host or an author does, with git alone.

    def commit(self, clone: Path, files: dict[str, str | None], message: str = "change") -> str:
        """One commit past any hook, on the branch `clone` stands on: each of `files` written, or deleted where its text
        is None, with whatever else its working tree holds."""
        for path, text in files.items():
            if text is None:
                (clone / path).unlink()
            else:
                (clone / path).parent.mkdir(parents=True, exist_ok=True)
                write_lf(clone / path, text)
        self.world.git(clone, "add", "-A")
        self.world.git(clone, "commit", "-q", "--no-verify", "-m", message)
        return self.world.git(clone, "rev-parse", "HEAD")

    def refresh(self, clone: Path) -> Path:
        """The Default branch and the ledgers fetched by git alone."""
        self.world.git(clone, "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*", *FETCH_LEDGERS)
        return clone

    def on_main(self, clone: Path) -> Path:
        """`clone` refreshed, its `main` checked out at the remote's tip, its working tree clean."""
        self.refresh(clone)
        self.world.git(clone, "checkout", "-q", "-f", "main")
        self.world.git(clone, "reset", "-q", "--hard", "origin/main")
        return clone

    def land(self, files: dict[str, str | None], message: str = "land") -> str:
        """A commit pushed straight to `main`, whatever a check would say; its id."""
        commit = self.commit(self.on_main(self.host), files, message)
        self.world.git(self.host, "push", "-q", "origin", "main")
        return commit

    def branch(self, name: str, files: dict[str, str | None], base: str = "origin/main") -> str:
        """The branch `name`, one commit on `base`, pushed; its name. `main` is left as it was."""
        self.on_main(self.host)
        self.world.git(self.host, "checkout", "-q", "-B", name, base)
        self.commit(self.host, files, name)
        self.world.git(self.host, "push", "-q", "origin", name)
        return name

    def merge(self, name: str, squash: bool = False) -> str:
        """The branch `name` merged into `main` by the host, whatever a check said, as one commit of its own when
        `squash`; the commit `main` then stands at."""
        clone = self.on_main(self.host)
        if squash:
            self.world.git(clone, "merge", "-q", "--squash", f"origin/{name}")
            self.world.git(clone, "commit", "-q", "--no-verify", "-m", f"{name}, squashed")
        else:
            self.world.git(clone, "merge", "-q", "--no-ff", "--no-verify", "-m", f"merge {name}", f"origin/{name}")
        self.world.git(clone, "push", "-q", "origin", "main")
        return self.world.git(clone, "rev-parse", "HEAD")

    # The clones that judge.

    def fresh(self, name: str = "fresh") -> Path:
        self.made += 1
        return self.refresh(self.world.clone(self.remote, f"{name}-{self.made}"))

    def of_branch(self, name: str) -> Path:
        """A fresh clone that stands on the branch `name`."""
        clone = self.fresh("author")
        self.world.git(clone, "checkout", "-q", name)
        return clone

    # What tessr answers.

    def tessr(self, clone: Path, *argv: str) -> Result:
        return self.world.tessr(clone, *argv)

    def check(self, clone: Path, tree: str = "HEAD") -> Result:
        return self.world.tessr(clone, "check", "--tree", tree)

    def check_branch(self, name: str) -> Result:
        """The check of the branch `name`, in a fresh clone that holds all the remote does."""
        return self.check(self.of_branch(name))

    def check_main(self) -> Result:
        """The check of the Default branch's own commit, as a job on its push runs it."""
        return self.check(self.on_main(self.b), "default")

    def record(self) -> Result:
        """`tessr sync` in `a`, on `main`."""
        return ran(self.world.tessr(self.on_main(self.a), "sync"), "tessr sync")

    def through_the_hook(self, clone: Path, message: str = "through the hook") -> Result:
        """`git commit -a` in `clone`, its hooks those `tessr setup hooks` wrote there."""
        ran(self.world.tessr(clone, "setup", "hooks"), "tessr setup hooks")
        self.world.git(clone, "add", "-A")
        done = run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env=self.world.env, capture_output=True,
                           encoding="utf-8")
        return Result(done.returncode, done.stdout, done.stderr)

    # The Ledger, read by git on the remote.

    def rows(self) -> dict[int, tuple[str, str]]:
        """The remote Ledger's rows by number, each its state and locator; empty with no Ledger."""
        text = self.world.ledger_file(self.remote, ALLOC, "entries") or ""
        fields = [line.split("\t") for line in text.splitlines()]
        return {int(row[0]): (row[1], row[2]) for row in fields}

    def head(self) -> str:
        """The remote Ledger's commit, "" with no Ledger."""
        return self.world.remote_refs(self.remote).get(ALLOC, "")


def rowrepo(world: World, config: str, files: dict[str, str], *acts: tuple[str, ...], converge: bool = True) -> Repo:
    """The remote whose `main` holds `config`, completed for `origin`, and `files`; `tessr init` creates its Ledger
    unless `converge` is false, then each of `acts` runs. Built once for each content and copied."""
    text = configured(config, "origin")

    def build(builder: World, name: str) -> Path:
        remote = builder.bare(name)
        seed = builder.repo("seed")
        for path, body in {CONFIG: text, **files}.items():
            (seed / path).parent.mkdir(parents=True, exist_ok=True)
            write_lf(seed / path, body)
        builder.commit_all(seed, "configuration")
        builder.git(seed, "remote", "add", "origin", str(remote))
        builder.git(seed, "push", "-q", "-u", "origin", "main")
        builder.record_default(seed, remote)
        for argv in ([("init",)] if converge else []) + list(acts):
            ran(builder.tessr(seed, *argv), f"tessr {' '.join(argv)} on the fixture")
        return remote

    digest = hashlib.sha256(repr((text, sorted(files.items()), acts, converge)).encode("utf-8")).hexdigest()[:16]
    remote = world.from_template("remote.git", f"rows-{digest}", build)
    return Repo(world, remote, *(world.clone(remote, name) for name in ("host", "A", "B")))
