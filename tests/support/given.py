"""The fixture of a Registry whose numbers come from elsewhere (AC-draft-a47165-2 to AC-draft-a47165-18): a bare remote
whose `main` holds three documents of the Registry `rfcs`, one numbered far above the others as a pull request numbers
it, and its configuration, converged by `tessr init`; and the clones that read it, `A`, `B` and `host`.

`host` has no hook and runs no `tessr`: it writes `main` (`land`, `merge`) as a host's merge button does, or as a
maintainer who skips the check, and pushes the branch of a pull request (`branch`). What a CI job judges is `merge_of`:
a fresh clone whose detached `HEAD` is the merge of that branch into `main`, the ledgers fetched by git alone, so its
check has nothing to fetch. "Recorded" means that `A` ran `tessr sync` (`record`)."""

from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from support.world import FETCH_LEDGERS, Result, World, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

FROM = "the pull request that adds the document"
KEY = f'numbers_from = "{FROM}"'
COUNTS = "counter_start = 1"
PREFIX = "RFC"
"""The fixture's prefix, which this repository does not declare: no line of a test is a Citation of its registries."""
ALLOC = "refs/tessera/alloc/rfcs"
CONFIG = ".tessera/registries.toml"
MOVES = ".tessera/moves"
DOCUMENTS = {"text/0001-one.md": "# One\n\nThe first proposal.\n", "text/0002-two.md": "# Two\n\nAnother text.\n",
             "text/4030-three.md": "# Three\n\nWhat the third one says.\n"}
X = "# X\n\nThis is RFC-4033, after RFC-1.\n"
"""`text/4033-x.md`: it cites its own number and another's on line 3."""
OTHER = "# Other\n\nNothing like it, and RFC-4033 names itself.\n"
"""`text/4033-other.md`, another document: it cites the number for itself on line 3."""
PLAIN = "# Plain\n\nA document that cites nothing at all.\n"
SECOND = """
[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
"""A second Registry, which counts."""
SECOND_DOCUMENT = {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nCounted.\n"}


def config(key: str | None = None, *, path: str = "text", template: str = "{n:04}-{title}.md",
           candidates: str = 'candidates = "named"', storage: str = "", more: str = "") -> str:
    """The fixture's configuration: `key` the line that says where the numbers come from (`KEY` by default, read when
    called), `storage` more lines of the storage table, `more` more tables."""
    return (f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "given"\n\n[registries.rfcs]\nprefix = "{PREFIX}"\n'
            f'title = "Requests for comments"\n{KEY if key is None else key}\n\n[registries.rfcs.storage]\n'
            f'kind = "directory"\npath = "{path}"\nfile_name = "{template}"\n{candidates}\n{storage}{more}\n'
            '[allocator]\nremote = "origin"\n')


EXCLUDING = 'exclude = ["40*.md"]\n'


@dataclass(frozen=True)
class Finding:
    code: str
    path: str
    """The path the finding stands at, without its line."""
    message: str
    next: str


def findings(result: Result) -> list[Finding]:
    """Every error a human-readable answer printed, each with its `next:`: a command's on standard error, the commit
    hook's on standard output."""
    out: list[Finding] = []
    for line in result.out.splitlines() + result.err.splitlines():
        head = re.match(r"tessr: error\[(E-[A-Z-]+)\]: (.*)$", line)
        if head:
            where = re.sub(r"(:\d+)+$", "", head[2].split(": ", 1)[0])
            out.append(Finding(head[1], where, head[2], ""))
        elif line.startswith("  next: ") and out:
            out[-1] = Finding(out[-1].code, out[-1].path, out[-1].message, line.removeprefix("  next: "))
    return out


def told(result: Result) -> str:
    return f"exit {result.code}\n{result.out}{result.err}"


def coded(result: Result) -> list[tuple[str, str]]:
    return [(finding.code, finding.path) for finding in findings(result)]


def given_notices(result: Result) -> list[str]:
    return [line for line in result.out.splitlines() if line.startswith("tessr: notice[given]: ")]


def passes(result: Result, notices: int | None = None) -> list[str]:
    """`result` is a check with no finding, and with `notices` lines of `notice[given]` when a count is given; those."""
    assert result.code == 0 and findings(result) == [], told(result)
    found = given_notices(result)
    assert notices is None or len(found) == notices, f"expected {notices} notice[given], found {found}\n{told(result)}"
    return found


def refused(result: Result, *expected: tuple[str, str]) -> list[Finding]:
    """`result` exits 1 with exactly the findings `expected`, each a code and a path, in any order; those, in the order
    of `expected`."""
    found = findings(result)
    assert result.code == 1 and sorted(coded(result)) == sorted(expected), \
        f"expected {sorted(expected)}, found {sorted(coded(result))}\n{told(result)}"
    return [next(item for item in found if (item.code, item.path) == wanted) for wanted in expected]


def ran(result: Result, what: str) -> Result:
    assert result.code == 0, f"{what}: {told(result)}"
    return result


@dataclass
class Given:
    """The remote, and its three clones; `clones` counts the fresh ones made since."""

    world: World
    remote: Path
    host: Path
    a: Path
    b: Path
    name: str = ""
    made: int = field(default=0)

    # What a host or an author does, with git alone.

    def edit(self, clone: Path, files: dict[str, str | None], moves: tuple[tuple[str, str], ...] = ()) -> None:
        """In `clone`'s working tree and index: each of `moves` renamed, then each of `files` written, or deleted where
        its text is None."""
        for old, new in moves:
            (clone / new).parent.mkdir(parents=True, exist_ok=True)
            self.world.git(clone, "mv", old, new)
        for path, text in files.items():
            if text is None:
                self.world.git(clone, "rm", "-q", path)
            else:
                (clone / path).parent.mkdir(parents=True, exist_ok=True)
                write_lf(clone / path, text)
        self.world.git(clone, "add", "-A")

    def commit(self, clone: Path, files: dict[str, str | None], moves: tuple[tuple[str, str], ...] = (),
               message: str = "change") -> str:
        """One commit past any hook, on the branch `clone` stands on."""
        self.edit(clone, files, moves)
        self.world.git(clone, "commit", "-q", "--no-verify", "-m", message)
        return self.world.git(clone, "rev-parse", "HEAD")

    def on_main(self, clone: Path) -> Path:
        """`clone` refreshed, its `main` checked out at the remote's tip, its working tree clean."""
        self.refresh(clone)
        self.world.git(clone, "checkout", "-q", "-f", "main")
        self.world.git(clone, "reset", "-q", "--hard", "origin/main")
        return clone

    def refresh(self, clone: Path) -> Path:
        """The Default branch and the ledgers fetched by git alone."""
        self.world.git(clone, "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*", *FETCH_LEDGERS)
        return clone

    def land(self, files: dict[str, str | None], moves: tuple[tuple[str, str], ...] = (),
             message: str = "land") -> str:
        """A commit pushed straight to `main`; its id."""
        commit = self.commit(self.on_main(self.host), files, moves, message)
        self.world.git(self.host, "push", "-q", "origin", "main")
        return commit

    def branch(self, name: str, files: dict[str, str | None], moves: tuple[tuple[str, str], ...] = (),
               base: str = "origin/main") -> str:
        """The branch `name`, one commit on `base`, pushed; its name. `main` is left as it was."""
        self.on_main(self.host)
        self.world.git(self.host, "checkout", "-q", "-B", name, base)
        self.commit(self.host, files, moves, name)
        self.world.git(self.host, "push", "-q", "origin", name)
        return name

    def merging(self, clone: Path, name: str) -> str:
        """`origin/<name>` merged into what `clone` stands on, each file where its own side put it; the merge."""
        self.world.git(clone, "-c", "merge.directoryRenames=false", "merge", "-q", "--no-ff", "--no-verify", "-m",
                       f"merge {name}", f"origin/{name}")
        return self.world.git(clone, "rev-parse", "HEAD")

    def merge(self, name: str) -> str:
        """The branch `name` merged into `main` by the host, whatever a check said; the merge's id."""
        commit = self.merging(self.on_main(self.host), name)
        self.world.git(self.host, "push", "-q", "origin", "main")
        return commit

    def tip(self) -> str:
        return self.world.git(self.remote, "rev-parse", "refs/heads/main")

    # The clones that judge.

    def fresh(self, name: str = "fresh") -> Path:
        self.made += 1
        return self.refresh(self.world.clone(self.remote, f"{self.name}{name}-{self.made}"))

    def merge_of(self, *names: str) -> Path:
        """A fresh clone whose detached `HEAD` is the merge of each branch into `main`: what the CI Action judges."""
        clone = self.fresh("merge")
        self.world.git(clone, "checkout", "-q", "--detach", "origin/main")
        for name in names:
            self.merging(clone, name)
        return clone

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

    def hook(self, clone: Path) -> Result:
        """The commit hook's command over what `clone` has staged, which prints its findings on standard output."""
        done = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=clone, env=self.world.env,
                           capture_output=True, encoding="utf-8")
        return Result(done.returncode, done.stdout, done.stderr)

    def check_merge(self, *names: str) -> Result:
        return self.check(self.merge_of(*names))

    def check_main(self, clone: Path | None = None) -> Result:
        """The check of the Default branch's own commit, as the CI job of its push runs it."""
        return self.check(self.on_main(self.b if clone is None else clone), "default")

    def record(self, clone: Path | None = None) -> Result:
        return ran(self.world.tessr(self.a if clone is None else clone, "sync"), "tessr sync")

    def brief_main(self, number: int, clone: Path | None = None) -> Result:
        return self.world.tessr(self.on_main(self.b if clone is None else clone), "brief", f"{PREFIX}-{number}")

    def bound(self, number: int, path: str, clone: Path | None = None) -> None:
        """At `main`, the id names the document at `path`, `bound`."""
        answer = self.brief_main(number, clone)
        node = node_of(answer)
        assert answer.code == 0 and f" {path}:" in node and node.endswith("· bound"), \
            f"expected {PREFIX}-{number} bound at {path}: {told(answer)}"

    # The Ledger, read by git on the remote.

    def rows(self, ref: str = ALLOC) -> dict[int, list[str]]:
        """The remote Ledger's rows by number, each its fields after the number; empty with no Ledger."""
        text = self.world.ledger_file(self.remote, ref, "entries") or ""
        fields = [line.split("\t") for line in text.splitlines()]
        return {int(row[0]): row[1:] for row in fields}

    def head(self) -> str:
        """The remote Ledger's commit, "" with no Ledger."""
        return self.world.remote_refs(self.remote).get(ALLOC, "")

    def shared(self) -> dict[str, str]:
        """Every ref under `refs/tessera/` of the remote."""
        return self.world.remote_refs(self.remote)

    def recorded(self) -> list[int]:
        """The numbers granted beside those the fixture starts with."""
        return sorted(set(self.rows()) - {1, 2, 4030})


def node_of(brief: Result) -> str:
    """`tessr brief`'s one `node:` line."""
    lines = [line for line in brief.out.splitlines() if line.startswith("node: ")]
    assert len(lines) == 1, told(brief)
    return lines[0]


def state(world: World, clone: Path) -> tuple[str, str, str, str]:
    """What a refused command must leave as it was: every ref, the index, the files and what git says of them."""
    files = sorted((path.relative_to(clone).as_posix(), path.read_bytes()) for path in clone.rglob("*")
                   if path.is_file() and ".git" not in path.relative_to(clone).parts)
    return (world.git(clone, "for-each-ref"), world.git(clone, "ls-files", "-s"), repr(files),
            world.git(clone, "status", "--porcelain"))


def given(world: World, *, text: str | None = None, documents: dict[str, str] | None = None,
          converge: bool = True, name: str = "") -> Given:
    """The fixture, its configuration `text` (`config()` by default) and its documents `DOCUMENTS` with `documents`
    beside them; with `converge` false, no Ledger was ever created. Built once for each configuration and copied; `name`
    tells a second copy of one test from the first."""
    text = config() if text is None else text
    files = {**DOCUMENTS, **(documents or {})}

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
        if converge:
            ran(builder.tessr(seed, "init"), "tessr init on the fixture")
        return remote

    digest = hashlib.sha256(repr((text, sorted(files.items()), converge, name)).encode("utf-8")).hexdigest()[:16]
    remote = world.from_template(f"{name}remote.git", f"given-{digest}", build)
    return Given(world, remote, *(world.clone(remote, name + clone) for clone in ("host", "A", "B")), name)
