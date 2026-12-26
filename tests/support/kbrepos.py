"""The second floor's shared fixtures (AC-323), built with the `tessr` this interpreter installs, and the canned graphs
the exporter's unit tests read (`tests/fixtures/kb/*.graph.json`) taken from them.

A sandbox pins git's identity and configuration, the author and committer dates of every commit, each clone's id and
each repository's fingerprint, and names a scope's remote by a URL that does not hold the sandbox's directory, so that
two builds of one fixture differ only in their Ledger heads: a Ledger commit records a nonce drawn for its push and the
day its rows were granted (ADR-2, UGD-17), and with the heads differ their digest and a scope's `ledgers`
(`COORDINATES`). A canned graph holds no head (`stored`). `python3 tests/support/kbrepos.py`, run by the interpreter
whose `tessr` answers, writes the canned graphs; test_export_canned_graphs.py builds the same repositories and proves
every canned graph is the bytes that build writes.

This repository reads its tests' text whole: a token of a scope it does not declare is spelled with `SEP`
(`foreign`)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    # Run as `python3 tests/support/kbrepos.py`, this file's folder leads sys.path in place of tests/, which holds the
    # package `support` the imports below name; and src/ leads it, so that `tessr` is this tree's, as the suite's is.
    sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "src"), str(Path(__file__).resolve().parents[1])]

from support.world import (CACHE_ENV, ENGINE_STARTS_ENV, TESSR_SHIM, UNWORDED, UPKEEP_ENDS, WAIT_SECONDS, command_shim, path_first,
                           starts_in_flight, worded, write_sitecustomize)
from tessr.foundation.wire import ledger_digest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/kb"
SRC = Path(__file__).resolve().parents[2] / "src"
"""The tree under test: the `src` of the checkout this file stands in."""
TESSR = [sys.executable, "-m", "tessr"]
"""`tessr` as the suite runs it: this interpreter, the package found on the sandbox's `PYTHONPATH` (`SRC`)."""
DATE = "2026-12-01T12:00:00+00:00"
"""Every commit's author and committer date: a commit's id is a function of it, and a Ledger row's grant day too."""
SECONDS = 600
"""The most any one git or tessr process may take before the build fails, naming it."""
URL_BASE = "https://kb-fixture.invalid/"
"""The base of the URL a committed configuration names a sandbox's remote by: the sandbox's git configuration reads it
as the sandbox's directory (`url.<base>.insteadOf`), so the committed bytes, and every commit id after them, hold no
temporary path."""

CONFIG = ".tessera/registries.toml"
DECLARED = """
[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[mcp]
clients = ["claude-code"]
"""
"""What the view fixture declares beside `init`'s draft of the decisions preset (AC-323)."""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
"""The fourth Registry AC-328's `"*"` meets, declared after the view's policy was written."""
ADR_1 = "docs/adr/ADR-001-public-decision.md"
ADR_1_MOVED = "docs/adr/ADR-001-the-public-decision.md"
ADR_2 = "docs/adr/ADR-002-secret-plan.md"
ADR_3 = "docs/adr/ADR-003-old-decision.md"
ADR_1_TEXT = """\
# ADR-1 — Public decision

## 1. Context

This decision answers ADR-2 in a sentence, and the Ledger keeps the Vault.
Read [the plan](ADR-002-secret-plan.md), then [plan][plan]; JOB-2 carries it.

[plan]: ADR-002-secret-plan.md

## 2. Inner

The inner part cites ADR-2 again.
"""
ADR_2_TEXT = "# ADR-2 — Secret plan\n\nIt builds on ADR-1.\n"
LEXICON = "# Names\n\n| Name | Aliases |\n|---|---|\n"

SEP = "::"
"""A foreign token's `::`, written apart (`foreign`)."""
LIB = "lib"
LIB_DECLARED = """
[registries.dec]
prefix = "DEC"
title = "Shared decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
"""The scoped fixture's second repository's Registry beside `init`'s (AC-323)."""


def foreign(scope: str, cited: str) -> str:
    return f"{scope}{SEP}{cited}"


def settled(root: Path) -> None:
    """Returns once no engine start of the commands of the sandbox at `root`, a `Sandbox` or a `World`, is in flight
    (`starts_in_flight`). A client whose engine does not answer within 2 s, as on a loaded machine, starts another, which
    ends where it finds the lock held: one still on its way when the first is stopped finds the lock free, and serves in
    its place."""
    until = time.monotonic() + WAIT_SECONDS
    while starting := starts_in_flight(root / "engine-starts"):
        assert time.monotonic() < until, f"engine starts {starting} still in flight"
        time.sleep(0.01)


@dataclass
class Sandbox:
    """A directory of bare remotes and clones, every process run with the same pinned environment; `clones` the
    working trees whose engine `stop` ends."""

    root: Path
    clones: list[Path] = field(default_factory=list)

    def __post_init__(self) -> None:
        home = self.root / "home"
        home.mkdir(parents=True)
        config = home / ".gitconfig"
        config.write_bytes(b"[user]\n\tname = Test\n\temail = test@example.invalid\n[init]\n\tdefaultBranch = main\n"
                           b"[protocol \"file\"]\n\tallow = always\n[advice]\n\tdetachedHead = false\n"
                           + UPKEEP_ENDS.encode("utf-8") + f'[url "{self.root.resolve().as_posix()}/"]\n\tinsteadOf = {URL_BASE}\n'.encode("utf-8"))
        kept = {name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATHEXT", "COMSPEC")
                if name in os.environ}
        # PYTHONPATH names this tree's src: without it a `python -m tessr` the sandbox starts imports whichever tessr
        # the interpreter's site directories hold, on a desk the editable install of another worktree, and a run from
        # a second worktree judges the first one's code (support.world states the same for the processes it starts).
        # PATH leads with a `tessr` shim of this tree: the hooks `tessr init` installs run `tessr`, and an interpreter
        # with no console script, as CI's runs the suite from `src`, would leave a commit no `tessr` to run.
        shim = command_shim(self.root / "build-under-test", "tessr", TESSR_SHIM).parent
        self.env = {**kept, "PATH": os.pathsep.join([str(shim), os.environ["PATH"]]), "HOME": str(home),
                    "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8",
                    "PYTHONUTF8": "1", "GIT_AUTHOR_DATE": DATE, "GIT_COMMITTER_DATE": DATE,
                    "TESSR_ENGINE_IDLE_SECONDS": "60", CACHE_ENV: str(home / ".cache"),
                    "PYTHONPATH": path_first(self.root / "engine-starts-shim", str(SRC)),
                    ENGINE_STARTS_ENV: str(self.root / "engine-starts")}
        (self.root / "engine-starts").mkdir(exist_ok=True)
        write_sitecustomize(self.root / "engine-starts-shim")

    def run(self, cwd: Path, argv: list[str], check: bool = True) -> subprocess.CompletedProcess:
        done = subprocess.run(argv, cwd=cwd, env=self.env, capture_output=True, encoding="utf-8", timeout=SECONDS)
        if check and done.returncode != 0:
            raise AssertionError(f"{' '.join(argv)} in {cwd}: exit {done.returncode}\nstdout:\n{done.stdout}\n"
                                 f"stderr:\n{done.stderr}")
        return done

    def git(self, cwd: Path, *args: str) -> str:
        return self.run(cwd, ["git", *args]).stdout.strip()

    def tessr(self, cwd: Path, *argv: str, check: bool = True) -> subprocess.CompletedProcess:
        if cwd not in self.clones:
            self.clones.append(cwd)
        done = self.run(cwd, [*TESSR, *argv], False)
        if UNWORDED.search(done.stdout + done.stderr):  # the word of whoever owns the numbers (ADR-2.2): this sandbox
            waiting = UNWORDED.search(self.run(cwd, [*TESSR, "setup", "converge"], False).stderr)[2].split(", ")
            self.run(cwd, [*TESSR, "setup", "converge", *worded(waiting)])
            return self.run(cwd, [*TESSR, *argv], check)
        return self.run(cwd, [*TESSR, *argv], check) if check and done.returncode != 0 else done

    def graph(self, clone: Path, commit: str) -> str:
        """`tessr system graph --tree <commit> --json`'s answer, canonical."""
        answer = json.loads(self.tessr(clone, "system", "graph", "--tree", commit, "--json").stdout)
        return json.dumps(answer, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"

    def stop(self) -> None:
        """Every engine this sandbox's commands started, stopped as `tessr system engine stop` stops it."""
        settled(self.root)
        for clone in self.clones:
            if (clone / ".git").exists():
                self.run(clone, [*TESSR, "system", "engine", "stop"], check=False)

    def write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def commit_all(self, clone: Path, message: str, *options: str) -> str:
        self.git(clone, "add", "-A")
        self.git(clone, "commit", "-q", *options, "-m", message)
        return self.git(clone, "rev-parse", "HEAD")

    def push(self, clone: Path) -> None:
        self.git(clone, "push", "-q", "origin", "main")

    def bare(self, name: str) -> Path:
        path = self.root / name
        self.git(self.root, "init", "--bare", "-q", str(path))
        return path

    def clone(self, remote: Path, name: str) -> Path:
        self.git(self.root, "clone", "-q", str(remote), str(self.root / name))
        self.pin_clone_id(self.root / name)
        return self.root / name

    def pin_clone_id(self, clone: Path) -> None:
        """The clone's id, a function of its directory's name: `clone-id` written as the clone's first command would
        draw it (UGD-15), recording the device and inode of `$GIT_DIR`, so that none is drawn. A copied clone's records
        another inode, so `copied` pins its copy's again."""
        git_dir = clone / ".git"
        place = os.stat(git_dir)
        drawn = hashlib.sha256(f"clone {clone.name}".encode("utf-8")).hexdigest()[:32]
        (git_dir / "tessera").mkdir(exist_ok=True)
        (git_dir / "tessera" / "clone-id").write_bytes(f"{drawn}\n{place.st_dev} {place.st_ino}\n".encode("ascii"))

    def identity(self, clone: Path) -> None:
        """The repository's fingerprint, a function of the clone's name: the commit `tessr system identity` builds
        (`ledger.build_identity`), from 32 bytes hashed from that name in place of the system's randomness, pushed to
        the remote's `refs/tessera/identity`; then `tessr system identity`, which fetches it and creates none."""
        seed = hashlib.sha256(f"fingerprint {clone.name}".encode("utf-8")).hexdigest()
        built = self.run(clone, [sys.executable, "-c", IDENTITY_PROGRAM, seed]).stdout.strip()
        self.git(clone, "push", "-q", "origin", f"{built}:refs/tessera/identity")
        answer = json.loads(self.tessr(clone, "system", "identity", "--json").stdout)
        assert (answer["identity"], answer["created"]) == (built, False), (answer, built)

    def initialised(self, remote: Path, name: str) -> Path:
        """A clone of `remote` set up by `tessr init --defaults --preset decisions`, its draft committed and pushed,
        then `tessr init` run again, as the first run's `next:` says."""
        clone = self.clone(remote, name)
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "root")
        self.push(clone)
        self.git(clone, "remote", "set-head", "origin", "--auto")
        self.tessr(clone, "init", "--defaults", "--preset", "decisions")
        self.commit_all(clone, "Declare Tessera registries")
        self.push(clone)
        self.tessr(clone, "init")
        return clone


IDENTITY_PROGRAM = """\
import sys
from pathlib import Path
from tessr.foundation.gitio import Git
from tessr.registries import ledger
git = Git(Path("."))
built = ledger.build_identity(git, bytes.fromhex(sys.argv[1]))
built.write(git)
print(built.commit)
"""
"""Run in a clone with the sandbox's environment, this tree's `tessr` on its path: the fingerprint commit of the bytes
its argument holds in hexadecimal, written to the clone's objects; prints its id."""


def view_fixture(box: Sandbox, name: str = "view") -> Path:
    """AC-323's view fixture: a clone whose working tree is clean at the default branch's commit, its ledgers fetched."""
    clone = view_entries(box, name)
    view_history(box, clone)
    return clone


REASON = "superseded by the plan"
"""`ADR-3`'s retirement reason in the view fixture."""


def view_entries(box: Sandbox, name: str) -> Path:
    """The view fixture up to its entries, written and pushed, its fingerprint drawn: what every tree of AC-569's pairs
    shares, before `view_history` writes what each may change."""
    remote = box.bare(f"{name}.git")
    clone = box.clone(remote, name)
    box.write(clone / "README.md", "# Project\n")
    box.commit_all(clone, "start")
    box.push(clone)
    box.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    box.git(clone, "remote", "set-head", "origin", "--auto")
    box.tessr(clone, "init", "--defaults", "--preset", "decisions")
    config = clone / CONFIG
    drafted = config.read_text("utf-8").replace('[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n', "")
    box.write(config, drafted.rstrip("\n") + "\n" + DECLARED)
    box.write(clone / "docs/lexicon.md", LEXICON)
    box.write(clone / "docs/tasks.md", "# Tasks\n")
    box.commit_all(clone, "Declare Tessera registries")
    box.push(clone)
    box.tessr(clone, "init")
    box.identity(clone)
    for registry, title in (("adr", "Public decision"), ("adr", "Secret plan"), ("adr", "Old decision"),
                            ("tasks", "First task"), ("tasks", "Second task")):
        box.tessr(clone, "mint", registry, title)
    box.tessr(clone, "mint", "lexicon", "Ledger", "--alias", "Ledgers book")
    box.tessr(clone, "mint", "lexicon", "Vault")
    box.write(clone / ADR_1, ADR_1_TEXT)
    box.write(clone / ADR_2, ADR_2_TEXT)
    tasks = (clone / "docs/tasks.md").read_text("utf-8")
    box.write(clone / "docs/tasks.md", tasks.replace("## JOB-1 — First task\n", "## JOB-1 — First task\n\nIt carries "
                                                                               "out ADR-1.\n"))
    box.commit_all(clone, "entries")
    box.push(clone)
    return clone


def view_history(box: Sandbox, clone: Path, reason: str = REASON) -> None:
    """The view fixture's history over its entries: `ADR-3` retired with `reason` and its file removed, `ADR-1`
    renamed, `JOB-3` minted on a branch never merged, and the ledgers fetched."""
    box.tessr(clone, "retire", "--now", "ADR-3", "--by", "ADR-2", "--reason", reason)
    box.git(clone, "rm", "-q", ADR_3)
    box.git(clone, "commit", "-q", "-m", "ADR-3 retired")
    box.git(clone, "mv", ADR_1, ADR_1_MOVED)
    box.git(clone, "commit", "-q", "-m", "ADR-1 renamed")
    box.push(clone)
    box.git(clone, "checkout", "-q", "-b", "side")
    box.tessr(clone, "mint", "tasks", "Third task")
    box.commit_all(clone, "JOB-3")
    box.git(clone, "checkout", "-q", "main")
    box.tessr(clone, "system", "fetch")
    assert box.git(clone, "status", "--porcelain") == "", "the view fixture's working tree is not clean"


WITHHELD_CHANGES = ("adr-2 title", "adr-2 text", "adr-2 successor", "vault row and alias", "adr-3 reason",
                    "notes citers", "adr-2 cites adr-1")
"""AC-569's changes to what `public.toml` withholds, each made in a committed tree."""
OUTSIDE = "NOTES.md"
"""AC-569's committed file that the Citation scope holds and no Registry does."""


def withheld_base(box: Sandbox) -> Path:
    """AC-569's first tree up to its history: the view fixture's entries, `ADR-1` writing the word `vault` in a
    sentence, and `NOTES.md` citing `ADR-1` on two lines; every tree of a pair is a copy of it (`withheld_tree`)."""
    clone = view_entries(box, "view")
    adr_1 = (clone / ADR_1).read_text("utf-8")
    box.write(clone / ADR_1, adr_1.replace("The inner part cites ADR-2 again.\n",
                                           "The inner part cites ADR-2 again.\nIts vault is a word.\n"))
    box.write(clone / OUTSIDE, "# Notes\n\nADR-1 says it.\nADR-1 says it twice.\n")
    box.commit_all(clone, "AC-569's first tree")
    box.push(clone)
    return clone


def copied(base: Sandbox, root: Path) -> tuple[Sandbox, Path]:
    """A sandbox at `root` holding a copy of `base`'s fixture (`withheld_base`), its clone's remote the copy's."""
    box = Sandbox(root)
    for name in ("view.git", "view"):
        shutil.copytree(base.root / name, root / name, symlinks=True)
    clone = root / "view"
    box.pin_clone_id(clone)
    box.git(clone, "remote", "set-url", "origin", str(root / "view.git"))
    return box, clone


def minted_graphs(base: Sandbox, root: Path) -> tuple[str, str]:
    """AC-569's first tree's graph at its commit, then at the same commit after a mint in `tasks`, which writes the
    Ledger and no committed byte."""
    box, clone = copied(base, root)
    try:
        view_history(box, clone)
        commit = box.git(clone, "rev-parse", "HEAD")
        before = box.graph(clone, commit)
        box.tessr(clone, "mint", "tasks", "Fourth task")
        return before, box.graph(clone, commit)
    finally:
        box.stop()


def withheld_tree(base: Sandbox, root: Path, changes: tuple[str, ...]) -> str:
    """The graph of a tree committed in a copy of `base`'s fixture (`withheld_base`) with `changes`, each one of
    `WITHHELD_CHANGES`, made before the fixture's history (`view_history`) is written over it."""
    box, clone = copied(base, root)
    try:
        edited = {path: (clone / path).read_text("utf-8") for path in (ADR_2, OUTSIDE, "docs/lexicon.md")}
        for change in changes:
            if change == "adr-2 title":
                edited[ADR_2] = edited[ADR_2].replace("# ADR-2 — Secret plan", "# ADR-2 — Hidden scheme of another length")
            elif change == "adr-2 text":
                edited[ADR_2] += "\nOne more secret line, of some length.\n"
            elif change == "adr-2 cites adr-1":
                edited[ADR_2] += "\nIt answers ADR-1 once more.\n"
            elif change == "notes citers":
                edited[OUTSIDE] += "ADR-1 says it a third time.\n"
            elif change == "vault row and alias":
                edited["docs/lexicon.md"] = edited["docs/lexicon.md"].replace("| Vault |  |", "| Vault | Strongroom |")
            elif change not in ("adr-2 successor", "adr-3 reason"):
                raise AssertionError(f"no such withheld change: {change}")
        for path, text in edited.items():
            box.write(clone / path, text)
        if "vault row and alias" in changes:
            box.tessr(clone, "adopt", "docs/lexicon.md#Strongroom")
        if box.git(clone, "status", "--porcelain"):
            box.commit_all(clone, "withheld changes")
            box.push(clone)
        view_history(box, clone, "a reason that names the plan" if "adr-3 reason" in changes else REASON)
        if "adr-2 successor" in changes:
            box.tessr(clone, "retire", "--now", "ADR-2", "--by", "JOB-2", "--reason", "carried by a task")
        return box.graph(clone, box.git(clone, "rev-parse", "HEAD"))
    finally:
        box.stop()


def variant(box: Sandbox, clone: Path, branch: str, edits: dict[str, tuple[str, str]], message: str,
            added: dict[str, str] | None = None) -> str:
    """A commit on `branch`, made from the default branch's commit, replacing in each file its old text by its new
    one and writing each `added` file, past the commit hook; the clone back on the default branch. The commit."""
    box.git(clone, "checkout", "-q", "-b", branch, "main")
    for path, (old, new) in edits.items():
        text = (clone / path).read_text("utf-8")
        assert old in text, f"{path} holds no {old!r}"
        box.write(clone / path, text.replace(old, new, 1))
    for path, text in (added or {}).items():
        (clone / path).parent.mkdir(parents=True, exist_ok=True)
        box.write(clone / path, text)
    commit = box.commit_all(clone, message, "--no-verify")
    box.git(clone, "checkout", "-q", "main")
    return commit


def lib_repository(box: Sandbox) -> Path:
    """The scoped fixture's second repository, of scope `lib`, holding `DEC-1` "Shared rule". Its bare remote."""
    remote = box.bare(f"{LIB}.git")
    lib = box.initialised(remote, "lib-clone")
    box.identity(lib)
    config = lib / CONFIG
    box.write(config, config.read_text("utf-8") + LIB_DECLARED)
    box.commit_all(lib, "lib declares dec")
    box.push(lib)
    box.tessr(lib, "setup", "converge")
    box.tessr(lib, "mint", "dec", "Shared rule")
    box.commit_all(lib, "lib: a shared rule")
    box.push(lib)
    return remote


def view_graphs(box: Sandbox) -> dict[str, str]:
    """The view fixture's graphs, by canned name: the default branch's commit, then each variant the criteria read."""
    clone = view_fixture(box)
    main = box.git(clone, "rev-parse", "HEAD")
    graphs = {"view": box.graph(clone, main)}
    line = "This decision answers ADR-2 in a sentence, and the Ledger keeps the Vault.\n"
    graphs["view-adr-line"] = box.graph(clone, variant(
        box, clone, "adr-line", {ADR_1_MOVED: (line, line + "One more line.\n")}, "a line in ADR-1"))
    graphs["view-job-line"] = box.graph(clone, variant(
        box, clone, "job-line", {"docs/tasks.md": ("out ADR-1.\n", "out ADR-1.\nOne more line.\n")}, "a line in JOB-1"))
    graphs["view-hidden"] = box.graph(clone, variant(box, clone, "hidden", {
        ADR_2: (ADR_2_TEXT, ADR_2_TEXT + "\n## 1. Hidden detail\n\nNot for the public.\n"),
        ADR_1_MOVED: ("The inner part cites ADR-2 again.\n",
                      "The inner part cites ADR-2 again, and ADR-2.1.\nIt is no Secret plan.\n"),
        "docs/tasks.md": ("## JOB-2 — Second task\n", "## JOB-2 — Public decision\n")}, "a hidden detail"))
    config = clone / CONFIG
    box.write(config, config.read_text("utf-8") + NOTES)
    box.commit_all(clone, "Declare notes")
    box.push(clone)
    box.tessr(clone, "setup", "converge")
    box.tessr(clone, "mint", "notes", "First note")
    graphs["view-notes"] = box.graph(clone, box.commit_all(clone, "NOTE-1"))
    return graphs


LINE = "the Ledger keeps the Vault.\n"
"""The line of `ADR-1` the scoped fixture's variants extend with their foreign Citations."""
KEPT = (ADR_2_TEXT, ADR_2_TEXT + f"\n## 2. Public decision\n\nIt keeps {foreign(LIB, 'DEC-1')}.\n")
"""`ADR-2`'s edit in each variant of the scoped fixture: a second section citing `DEC-1` of the scope `lib`."""


def scoped_fixture(box: Sandbox) -> Path:
    """AC-323's scoped fixture: the view fixture declaring the scope `lib` of `lib_repository`, committed and pushed,
    `lib` not yet fetched. The clone."""
    clone = view_fixture(box, "scoped")
    lib = lib_repository(box)
    config = clone / CONFIG
    box.write(config, config.read_text("utf-8") + f'\n[scopes.{LIB}]\nurl = "{URL_BASE}{lib.name}"\n')
    box.commit_all(clone, "the view cites lib")
    box.push(clone)
    return clone


def cites_dec1(box: Sandbox, clone: Path) -> str:
    """The scoped fixture's variant whose `ADR-1` and `ADR-2` cite `lib`'s `DEC-1` alone, which `check` admits once `lib`
    is fetched (AC-326). Its commit."""
    return variant(box, clone, "dec-1", {
        ADR_1_MOVED: (LINE, f"the Ledger keeps the Vault.\nIt follows {foreign(LIB, 'DEC-1')}.\n"), ADR_2: KEPT},
        "the view cites lib's DEC-1 alone")


def scoped_graphs(box: Sandbox) -> dict[str, str]:
    """AC-323's scoped fixture's graphs: before `lib` is fetched, after, and after with `lib`'s `DEC-9` taken out of
    `ADR-1` (AC-326)."""
    clone = scoped_fixture(box)
    cites = f"the Ledger keeps the Vault.\nIt follows {foreign(LIB, 'DEC-1')}, not {foreign(LIB, 'DEC-9')}.\n"
    commit = variant(box, clone, "cites-lib", {ADR_1_MOVED: (LINE, cites), ADR_2: KEPT},
                     "the view cites lib's decisions")
    graphs = {"scoped-unfetched": box.graph(clone, commit)}
    box.tessr(clone, "system", "fetch")
    graphs["scoped"] = box.graph(clone, commit)
    graphs["scoped-dec1"] = box.graph(clone, cites_dec1(box, clone))
    return graphs


def built(root: Path) -> dict[str, str]:
    """Every canned graph's live answer, by canned name, from repositories built under `root`."""
    graphs: dict[str, str] = {}
    for build, name in ((view_graphs, "view"), (scoped_graphs, "scoped")):
        box = Sandbox(root / name)
        try:
            graphs.update(build(box))
        finally:
            box.stop()
    return graphs


COORDINATES = ("ledger_digest", "engine_version")
CANNED_VERSION = "canned"
"""The `engine_version` every canned graph states, whatever build wrote it: a release moves the version the tree states,
and the release commit's child may change `pyproject.toml` alone (ADR-32.2.6), so a canned graph that held the build's
version would differ from a build's bytes at every release, with no commit allowed to write it again."""
"""The graph's fields that a build of the same fixture does not repeat: the digest of the Ledger heads, and the build
that answered. A Ledger commit records a nonce drawn for its push and the day its rows were granted (ADR-2, UGD-17), so
each head, `kinds[].ledger`, and each scope's `ledgers`, differ in every build; everything else the sandbox pins."""


def content(answer: str) -> dict[str, Any]:
    """A graph answer less what a build of the same fixture does not repeat (`COORDINATES`, each Registry's Ledger head
    and each scope's `ledgers`): what a canned graph and the live answer of the repository it was made from must hold
    alike, the commits and the fingerprints included."""
    graph = {key: value for key, value in json.loads(answer).items() if key not in COORDINATES}
    graph["kinds"] = [{key: value for key, value in kind.items() if key != "ledger"} for kind in graph["kinds"]]
    graph["scopes"] = {scope: {key: value for key, value in held.items() if key != "ledgers"}
                       for scope, held in graph["scopes"].items()}
    return graph


def stored(answer: str) -> str:
    """A graph answer as a canned graph holds it: no Ledger head, each `kinds[].ledger` and each scope's `ledgers`
    null, `ledger_digest` the engine's digest of those null heads, and `engine_version` `CANNED_VERSION`, so that the
    canned graph is one the engine could answer and two builds of it, at any version, are the same bytes
    (`COORDINATES`). The exporter's reading of real heads is proved on
    live answers (test_export_ledger_heads.py)."""
    graph = json.loads(answer)
    graph["kinds"] = [{**kind, "ledger": None} for kind in graph["kinds"]]
    graph["ledger_digest"] = ledger_digest({kind["registry"]: None for kind in graph["kinds"]})
    graph["scopes"] = {scope: {**held, "ledgers": None} for scope, held in graph["scopes"].items()}
    graph["engine_version"] = CANNED_VERSION
    return json.dumps(graph, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="tessr-kb-canned-"))
    try:
        for name, answer in built(root).items():
            (FIXTURES / f"{name}.graph.json").write_bytes(stored(answer).encode("utf-8"))
            print(f"wrote {FIXTURES / f'{name}.graph.json'}")
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
