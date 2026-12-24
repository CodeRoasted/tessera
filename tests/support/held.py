"""A Ledger head that git alone brought to clone B, and that the remote then lost or took back (ADR-2.2, *A Ledger head that
git holds is on record too*). Clone A gives a number; `git fetch` in B brings that head, `S`; the remote's Ledger moves
back, and `git fetch` in B brings that. No command of Tessera's reads the view in B between the two fetches."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from support.installed import CONFIGURATION, configured, decision, edit, installed, land, ok
from support.ledgerstates import set_ref
from support.scene import scene
from support.stale import cloned
from support.world import Result, World, write_lf

VIEW = "refs/tessera/fetched/origin/adr"
DIGEST = re.compile(r"^digest:? ([0-9a-f]{16})$", re.M)


NOTES = '''
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
'''


@dataclass
class Held:
    world: World
    remote: Path
    a: Path
    b: Path
    base: str
    """The remote's head before `S`: `DEC-3`, where B's mark stands."""
    s: str = ""
    key: str = "adr"
    """The Registry whose Ledger gave `S`."""

    @property
    def ref(self) -> str:
        return f"refs/tessera/alloc/{self.key}"

    @property
    def view(self) -> str:
        return f"refs/tessera/fetched/origin/{self.key}"

    def head(self) -> str | None:
        return self.world.remote_refs(self.remote).get(self.ref)

    def fetched(self, *options: str, repo: Path | None = None) -> None:
        self.world.git(repo or self.b, "fetch", "-q", *options, "origin")

    def set_to(self, commit: str | None) -> None:
        set_ref(self.world, self.remote, self.ref, commit)

    def brought(self, give: Callable[[Held], object]) -> str:
        """`give` run in A, and its head brought to B by git alone: `S`."""
        give(self)
        self.fetched()
        self.s = self.head()
        assert self.s != self.base and self.world.git(self.b, "rev-parse", self.view) == self.s, "git brought no newer head"
        return self.s

    def lost(self, give: Callable[[Held], object] | None = None) -> str:
        """`S` brought, then the remote's Ledger set back to `DEC-3` and fetched by git alone."""
        self.brought(give or four)
        self.set_to(self.base)
        self.fetched()
        assert self.world.git(self.b, "rev-parse", self.view) == self.base, "the view is where the remote's Ledger is"
        self.holds()
        return self.s

    def holds(self) -> None:
        assert self.world.git(self.b, "cat-file", "-t", self.s, check=False) == "commit", "git threw S away"


def four(held: Held) -> None:
    """`DEC-4`, which never lands."""
    assert decision(held.world, held.a, "Four") == "DEC-4"


def given(*ids: str) -> Callable[[Held], None]:
    def give(held: Held) -> None:
        assert [decision(held.world, held.a, f"Of A, {one}") for one in ids] == list(ids)
    return give


def claimed(number: int) -> Callable[[Held], None]:
    """The adoption, in A, of a file whose name states `number`."""
    def give(held: Held) -> None:
        write_lf(held.a / f"docs/adr/DEC-{number}.md", f"# The one named {number}\n")
        assert f"DEC-{number}" in ok(held.world, held.a, "adopt", f"docs/adr/DEC-{number}.md").out
    return give


def three(world: World, *, granted: bool, notes: bool = False) -> Held:
    """With `notes`, a second Registry, of no number, is declared beside `adr`. The remote at `DEC-3`, landed, A and B; B gave `DEC-3` itself where `granted`, and never gave a number otherwise. B
    holds the lines by which git fetches the ledgers, and its mark is at `DEC-3`."""
    def build(built: World) -> tuple[Path, Path, Path]:
        a, remote = installed(built, "a")
        if notes:
            configured(a, NOTES)
            land(built, a, "Declare the notes")
            ok(built, a, "init")
        for title in ("One", "Two") if granted else ("One", "Two", "Three"):
            decision(built, a, title, f"The text of {title}.")
        land(built, a, "The first decisions")
        b = cloned(built, remote, "b")
        ok(built, b, "setup", "hooks")
        if granted:
            assert decision(built, b, "Three", "The text of Three.") == "DEC-3"
            land(built, b, "The third decision")
            built.git(a, "pull", "-q", "--ff-only", "origin", "main")
        for repo in (a, b):
            ok(built, repo, "system", "fetch")
            built.git(repo, "fetch", "-q", "origin")
        return remote, a, b

    remote, a, b = scene(world, f"three-{granted}-{notes}", build)
    held = Held(world, remote, a, b, "")
    held.base = held.head()
    return held


def number(result: Result) -> str:
    """The id a mint gave, read from its text."""
    assert result.code == 0, result.out + result.err
    return re.search(r"\b(DEC-\d+)\b", result.out)[1]


def mint(held: Held, repo: Path | None = None, title: str = "Of B") -> Result:
    return held.world.tessr(repo or held.b, "mint", "adr", title)


def numbers(held: Held, count: int, repo: Path | None = None) -> list[str]:
    return [number(mint(held, repo, f"Mint {at}")) for at in range(count)]


def said(result: Result) -> list[str]:
    """Each line that says a number is passed over, its label left out."""
    return [line.partition("notice[ledger]: ")[2] for line in result.err.splitlines() if " passed over: " in line]


def notice(head: str, first: str, last: str = "", key: str = "adr", beyond: str = "") -> str:
    """What says that `first`, or `first` to `last`, is passed over, as `head` records it, and `beyond` with it."""
    what, them = (f"{first} to {last} are", "them") if last else (f"{first} is", "it")
    return (f"{key}: {what} passed over: {head[:12]}, a ledger head this clone holds, records {them}"
            f"{f' and {beyond}' if beyond else ''}, and origin's ledger does not")


def joining(head: str, several: bool = False, key: str = "adr") -> str:
    """The `next:` of that notice, for one number or for `several`."""
    them, was = ("them", "they were") if several else ("it", "it was")
    return (f"if the ledger lost {them}, its owner joins {them}: tessr ledger reset {key} --include {head} --plan; if "
            f"{was} taken back on purpose, nothing is left to do")


def joining_some(head: str, key: str = "adr") -> str:
    """The `next:` of that notice where `head` records greater numbers too, which `--include` would join with it."""
    return (f"if the ledger lost them all, its owner joins them: tessr ledger reset {key} --include {head} --plan; if some were "
            "taken back on purpose, its owner joins the last commit before those, which this lists: git log --oneline "
            f"{head}; if all were, nothing is left to do")


def passed(head: str, first: str, last: str = "", key: str = "adr") -> dict[str, str]:
    """The item of `--json`'s `passed_over` that says the same."""
    return {"registry": key, "remote": "origin", "first": first, "last": last or first, "head": head}


def drafting(held: Held, repo: Path, title: str = "Drafted", branch: str = "work") -> None:
    """A branch of `repo` that holds one draft of `adr`, committed."""
    world = held.world
    world.git(repo, "switch", "-qc", branch)
    ok(world, repo, "draft", "start")
    drafted = ok(world, repo, "mint", "adr", title, "--json").json()
    write_lf(repo / drafted["path"], f"# {drafted['id']} — {title}\n\nA text of its own.\n")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "A draft")


def stop_digest(held: Held, repo: Path) -> str:
    """The digest of the validation's plan."""
    return DIGEST.search(ok(held.world, repo, "draft", "stop", "--plan").out)[1]


def validated(held: Held, repo: Path) -> tuple[Result, Result]:
    """The validation's plan, and the validation."""
    plan = ok(held.world, repo, "draft", "stop", "--plan")
    return plan, ok(held.world, repo, "draft", "stop", "--digest", DIGEST.search(plan.out)[1])


def files(repo: Path) -> list[str]:
    """The numbers above three whose files stand in `repo`'s storage, in order."""
    return sorted((path.stem for path in (repo / "docs/adr").glob("DEC-*.md") if int(path.stem.split("-")[1] if
                   path.stem.split("-")[1].isdigit() else 0) > 3), key=lambda stem: int(stem.split("-")[1]))


def withdraw(repo: Path) -> None:
    """The declaration of `adr` taken out of the working tree, `notes` kept."""
    text = (repo / CONFIGURATION).read_text("utf-8")
    edit(repo / CONFIGURATION, text[text.index("\n[registries.adr]"):text.index("\n[registries.notes]")], "")
