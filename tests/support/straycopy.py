"""A copy of a Ledger under another name of `refs/tessera/alloc/` (ADR-1.2): a remote at `DEC-3` and `RLG-1`, all landed,
the clone that gave them, a clone that has fetched them, and the few gestures that put a copy there, in Remote mode and
in Local mode. This repository declares no prefix `RLG`. The harness gives no word for a Ledger of these repositories: a
question is answered to the test."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from support.installed import run_line
from support.ledgerstates import set_ref
from support.paste import printed_nexts
from support.scene import scene
from support.unfetched import declared
from support.world import Result, World, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

ALLOC = "refs/tessera/alloc/"
HEAD = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "stray"\n'
DEC, RULINGS, NOTES = declared("dec", "DEC"), declared("rulings", "RLG"), declared("notes", "NOTE")
BASE = HEAD + DEC + RULINGS
CLONES = ("early", "new")
"""A clone that had fetched before the copy was pushed, and one made after."""
REFUSED = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: (\S+?): ", re.M)
FETCH, CHECK, CONVERGE = ("system", "fetch"), ("check",), ("setup", "converge")
MINT, OTHER = ("mint", "dec", "x"), ("mint", "rulings", "x")
SAME = (FETCH, CHECK, MINT, OTHER, CONVERGE)
"""The commands that a copy under a name nobody declares changes nothing for."""
FREE = {argv: (0, []) for argv in SAME}
REGRESSED = "E-ALLOC-REGRESSION"
ABOVE = "--floor <a number above the last one given>"
"""What a printed reset asks for where no Ledger says what the last number was."""


def answer(result: Result) -> tuple[int, list[tuple[str, str]]]:
    """The exit code, then each refusal's code and location."""
    return result.code, REFUSED.findall(result.err + result.out)


@dataclass
class Stray:
    world: World
    remote: Path | None
    """None in Local mode."""
    author: Path
    """The clone that gave `DEC-1` to `DEC-3` and `RLG-1`; in Local mode, the one repository."""
    early: Path | None

    def __post_init__(self) -> None:
        self.world.owned -= {self.remote, self.author}
        self.head = self.at("dec")

    @property
    def store(self) -> Path:
        """The repository whose Ledgers count: the remote, or in Local mode the one repository."""
        return self.remote or self.author

    def at(self, key: str) -> str | None:
        return self.world.remote_refs(self.store).get(ALLOC + key)

    def put(self, key: str, commit: str | None) -> str | None:
        set_ref(self.world, self.store, ALLOC + key, commit)
        return commit

    def behind(self) -> str:
        """The head of `dec` at `DEC-2`."""
        return self.world.git(self.store, "rev-parse", f"{self.head}^")

    def held(self) -> dict[str, str]:
        return self.world.remote_refs(self.store)

    def clone(self, which: str) -> Path:
        return self.early if which == "early" else self.world.clone(self.remote, which)

    def run(self, repo: Path, *argv: str) -> Result:
        return self.world.tessr(repo, *argv)

    def ok(self, repo: Path, *argv: str) -> Result:
        result = self.run(repo, *argv)
        assert result.code == 0, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
        return result

    def answers(self, repo: Path, *commands: tuple[str, ...]) -> dict[tuple[str, ...], tuple]:
        return {argv: answer(self.run(repo, *argv)) for argv in commands}

    def given(self, repo: Path, key: str = "dec") -> str:
        return self.ok(repo, "mint", key, "x", "--json").json()["id"]

    def copies(self, repo: Path) -> list[dict]:
        return self.ok(repo, "status", "--json").json().get("copies", [])

    def land(self, registries: str, files: dict[str, str | None], message: str = "a change") -> None:
        """`registries` declared and `files` written, None for a deletion, landed from the author's clone, pulled in the
        early one."""
        self.world.write_config(self.author, registries, "origin" if self.remote else "")
        for path, text in files.items():
            (self.author / path).parent.mkdir(parents=True, exist_ok=True)
            (self.author / path).unlink() if text is None else write_lf(self.author / path, text)
        self.world.git(self.author, "add", "-A")
        self.world.git(self.author, "commit", "-q", "-m", message)
        if self.remote:
            self.world.git(self.author, "push", "-q", "origin", "main")
            self.world.git(self.early, "pull", "-q", "origin", "main")

    def deletion(self, key: str, value: str) -> str:
        """The command that deletes the ref of `key`, whose value is `value`."""
        ref = ALLOC + key
        return f"git push --force-with-lease={ref}:{value} origin :{ref}" if self.remote else f"git update-ref -d {ref} {value}"

    def lone(self, key: str, value: str) -> str:
        """The `next:` where nothing is lost with the copy."""
        return f"delete that copy: {self.deletion(key, value)}"

    def choice(self, key: str, value: str, of: str = "dec", floor: str = "") -> str:
        """The `next:` where the copy may hold numbers that no Ledger does."""
        return (f"if those numbers are this repository's: tessr ledger reset {of} --include {value}{floor} --plan; "
                f"if they are not: {self.deletion(key, value)}")

    def printed(self, repo: Path, line: str) -> None:
        """A command run as printed."""
        ran = run_line(self.world, repo, line)
        assert ran.returncode == 0, f"{line}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"

    def set_back(self) -> str:
        """`DEC-4` given in a colleague's clone and never landed, `dec` set back to `DEC-3`; the head at `DEC-4`."""
        repo = self.world.clone(self.remote, "colleague") if self.remote else self.author
        assert self.given(repo) == "DEC-4"
        lost = self.at("dec")
        self.put("dec", self.head)
        return lost

    def rootless(self, commit: str) -> str:
        """A commit of the files of `commit` that has no parent, in the store."""
        made = run_bounded(["git", "commit-tree", f"{commit}^{{tree}}", "-m", "Mint DEC-4"], cwd=self.store,
                           env=self.world.env, capture_output=True, encoding="utf-8", check=True)
        return made.stdout.strip()

    def tagged(self, commit: str) -> str:
        """An annotated tag of `commit`, or of any other object, that no ref of `refs/tags/` names."""
        self.world.git(self.store, "tag", "-a", "-m", "kept", "kept", commit)
        tag = self.world.git(self.store, "rev-parse", "refs/tags/kept")
        self.world.git(self.store, "update-ref", "-d", "refs/tags/kept")
        assert tag != commit
        return tag

    def reset(self, repo: Path, *options: str) -> None:
        """A reset of `dec`, planned then applied."""
        digest = self.ok(repo, "ledger", "reset", "dec", *options, "--plan", "--json").json()["digest"]
        self.ok(repo, "ledger", "reset", "dec", *options, "--confirm", "dec", "--digest", digest)


def stray(world: World) -> Stray:
    def build(built: World) -> tuple[Path, ...]:
        remote = built.seeded_remote(BASE)
        author = built.clone(remote, "author")
        granted(built, author)
        built.git(author, "push", "-q", "origin", "main")
        early = built.clone(remote, "early")
        assert built.tessr(early, *FETCH).code == 0
        return remote, author, early

    return Stray(world, *scene(world, "stray-copy", build))


def local(world: World) -> Stray:
    def build(built: World) -> tuple[Path, ...]:
        repo = built.repo("alone")
        built.write_config(repo, BASE, "")
        built.commit_all(repo, "configuration")
        granted(built, repo)
        return (repo,)

    return Stray(world, None, *scene(world, "stray-copy-local", build), None)


def granted(built: World, repo: Path) -> None:
    for key, title, expected in (("dec", "One", "DEC-1"), ("dec", "Two", "DEC-2"), ("dec", "Three", "DEC-3"),
                                 ("rulings", "First", "RLG-1")):
        minted = built.tessr(repo, "mint", key, title, "--json")
        assert minted.code == 0 and minted.json()["id"] == expected, minted.out + minted.err
        write_lf(repo / minted.json()["path"], f"# {expected} — {title}\n\nThe text of {title}.\n")
    built.commit_all(repo, "The first decisions")


def marked(repo: Path, key: str, commit: str, counter: int) -> None:
    """A mark of `key` on `commit` in the High-water file, as a build that marks a copy leaves it."""
    path = repo / ".git/tessera/high-water.json"
    write_lf(path, json.dumps({**json.loads(path.read_text("utf-8")), key: {"counter": counter, "ledger": commit}}))


def nexts(result: Result) -> list[str]:
    return printed_nexts(result.err)


def refused_at(s: Stray, repo: Path, commands, ref: str, following: str) -> None:
    """Each of `commands` refused `E-ALLOC-REGRESSION` at `ref` alone, with that `next:`; no ref of the store, and no
    Ledger of the clone's own, is written."""
    before = s.held(), s.world.remote_refs(repo, ALLOC)
    for argv in commands:
        result = s.run(repo, *argv)
        said = result.out + result.err
        assert answer(result) == (1, [(REGRESSED, ref)]), f"{argv}: {said}"
        assert nexts(result) == [following], f"{argv}: {said}"
        assert "E-CONVERGE-PREFIX" not in said and "E-ALLOC-ABSENT" not in said, f"{argv}: {said}"
        assert (s.held(), s.world.remote_refs(repo, ALLOC)) == before, f"{argv}: a refusal writes no ref"


DOCUMENTS = [f"docs/dec/DEC-{number}.md" for number in (1, 2, 3)]


def withdrawn(s: Stray) -> str:
    """`dec` retired whole, its files deleted, no longer declared, its ref deleted, and `dec-bak` on its last head: that
    head."""
    for number in (1, 2, 3):
        s.ok(s.author, "retire", "--now", f"DEC-{number}", "--force", "--reason", "done")
    s.land(HEAD + RULINGS, dict.fromkeys(DOCUMENTS), "Withdraw dec")
    last = s.put("dec-bak", s.at("dec"))
    s.put("dec", None)
    return last


def cleared(s: Stray, repo: Path) -> str:
    """A clear run in `repo`, planned then applied; what both printed."""
    plan = s.ok(repo, "setup", "clear", "--plan")
    answered = s.ok(repo, "setup", "clear", "--plan", "--json").json()
    done = s.ok(repo, "setup", "clear", "--confirm", answered["project"], "--digest", answered["digest"])
    return plan.out + plan.err + done.out + done.err


def undeclared(s: Stray) -> None:
    """The Default branch declares no Registry."""
    s.world.git(s.author, "rm", "-rq", ".tessera")
    s.world.git(s.author, "commit", "-q", "-m", "Nothing is declared")
    s.world.git(s.author, "push", "-q", "origin", "main")


def past_the_horizon(s: Stray) -> None:
    """The horizon moved to the head of the Default branch, landed from the author's clone."""
    s.ok(s.author, "setup", "horizon", s.world.git(s.author, "rev-parse", "HEAD"))
    s.world.git(s.author, "commit", "-qam", "Move the horizon")
    s.world.git(s.author, "push", "-q", "origin", "main")
