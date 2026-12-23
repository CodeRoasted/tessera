"""What the Derived index keeps of a history that is cut (ADR-29.2.5): a record is read under a cut and without it only
when it was made from texts alone, and then it is the same bytes; every other is made again."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from support.hiding import BAD, UNKNOWN, NO_SECTION, hiding_fixture
from support.identity import PLAN, RETITLED, SPEC_DOC, write
from support.names import GLOBAL_REGISTRIES, NAMES_HEADER
from support.scopes import CITING, landed, scopes_fixture, spelled
from support.view import ok
from support.world import FORMS_REGISTRIES, WAIT_SECONDS, World, index_root, local_repo_with, removed

from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries import index as derived
from tessr.registries.index import DerivedIndex

FROM_TEXTS = frozenset({"nodes", "rows", "declarations", "evidence", "sizes", "citations", "anchors", "heading-anchors",
                        "prose", "words", "row-facts", "node-facts", "scope", "lineage", "names"})
"""The kinds a text gives alone, whatever its history: the ones the index lists as such, and no other. A kind that is
not here and is read under two histories fails the test: is it made from texts alone, its digest or id in its key?"""
REGISTRIES = FORMS_REGISTRIES + GLOBAL_REGISTRIES + """
[registries.note]
prefix = "NOTE"
title = "Notes"
names = ["Notes"]
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "docs/note"

[registries.item]
prefix = "ITEM"
title = "Items"
counter_start = 1

[registries.item.storage]
kind = "file"
path = "docs/items.md"

[registries.item.rows]
on = "heading"
level = 2
"""
CAP = '\n[registries.note.shape]\nenforce = "new"\nmax_bytes = 40\n'
ITEMS = "# Items\n\n## ITEM-1 — One\n\nBody.\n\n### 1. First\n\nText.\n\n## ITEM-2 — Two\n\nBody.\n"
LINKS = "# Links\n\nSee [one](spec/SPEC-1.md#4-decision), [two](items.md#1-first), SPEC-1.4.1 and ITEM-1.1-first.\n"
LONG = "# NOTE-2\n\n" + "".join(f"w{number} said\n" for number in range(40000))
"""An Entry longer than the hint tokenises on a prompt's path, so its background build records every document's words."""
ENTRIES = 5
CONFIGURATION = ".tessera/registries.toml"
CUTS = ("shallow", "info/grafts")


def varied(world: World) -> tuple[Path, str]:
    """A repository whose reading fills every kind made from texts, its Horizon declared; and the Horizon's commit, whose
    parents a cut can take away with every read of Tessera still whole. A name was declared behind it and its row
    deleted."""
    repo = local_repo_with(world, {
        "docs/spec/SPEC-1.md": SPEC_DOC, "docs/names.md": NAMES_HEADER, "docs/items.md": ITEMS, "docs/links.md": LINKS,
        "docs/note/NOTE-1.md": "# NOTE-1\n\n" + "word " * 30 + "\n", "docs/note/NOTE-2.md": LONG,
        "docs/loose/RFC-1-one.md": "# RFC-1 One\n\nBody.\n", "docs/loose/RFC-2-two.md": "# RFC-2 Two\n\nSee RFC-1.\n"},
        REGISTRIES, name="varied")
    ok(world.tessr(repo, "mint", "global", "Ledger"), "mint")
    world.commit_all(repo, "a name")
    write(repo, {"docs/names.md": NAMES_HEADER, "docs/plan.md": PLAN,
                 CONFIGURATION: (repo / CONFIGURATION).read_text("utf-8") + CAP})
    start = world.commit_all(repo, "the name gone, a cap")
    write(repo, {"docs/items.md": ITEMS + "\nMore, by SPEC-1.4.2.\n", "docs/bad.md": BAD, "docs/spec/SPEC-1.md": RETITLED,
                 CONFIGURATION: (repo / CONFIGURATION).read_text("utf-8") + f'\n[horizon]\nstart = "{start}"\n'})
    world.commit_all(repo, "the horizon")
    return repo, start


def records(repo: Path) -> dict[str, bytes]:
    root = index_root(repo)
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.glob("*/*.json")}


def kinds(names) -> set[str]:
    return {name.split("/")[0] for name in names}


def filled(world: World, repo: Path) -> dict[str, bytes]:
    """The records an empty index holds once every kind of read was asked, its engine ended."""
    removed(repo / ".git/tessera/index")
    for command in (("check", "--tree", "default"), ("check", "--tree", "worktree"), ("brief", "SPEC-1"),
                    ("find", "spec", "body"), ("status", "global"), ("system", "graph")):
        result = world.tessr(repo, *command)
        assert "E-ENGINE" not in result.out + result.err, result
    until = time.monotonic() + WAIT_SECONDS
    while len(list((index_root(repo) / "prose").glob("*.json"))) < ENTRIES:
        assert time.monotonic() < until, "the hint's background build recorded no words"
        ok(world.tessr(repo, "system", "hint", "how is a decision about the storage of numbers taken here"), "hint")
        time.sleep(0.05)
    declared = (repo / CONFIGURATION).read_bytes()
    (repo / CONFIGURATION).unlink()
    ok(world.tessr(repo, "init", "--plan"), "init --plan")
    (repo / CONFIGURATION).write_bytes(declared)
    world.tessr(repo, "system", "engine", "stop")
    return records(repo)


@pytest.mark.parametrize("cut", CUTS)
def test_a_record_is_read_under_a_cut_and_without_it_only_when_texts_alone_made_it(world, cut):
    # refs: AC-draft-81b0f7-1
    repo, start = varied(world)
    whole = filled(world, repo)
    (repo / ".git" / cut).write_text(f"{start}\n", "utf-8")
    short = filled(world, repo)
    assert not FROM_TEXTS - kinds(whole), f"the fixture fills no record of {sorted(FROM_TEXTS - kinds(whole))}"
    if cut == "shallow":  # with info/grafts the meaning of a cited section is refused before it is read
        assert not FROM_TEXTS - kinds(short), f"cut, the fixture fills no {sorted(FROM_TEXTS - kinds(short))}"
    both = set(whole) & set(short)
    assert not kinds(both) - FROM_TEXTS, f"read under two histories: {sorted(kinds(both) - FROM_TEXTS)}"
    assert [name for name in sorted(both) if whole[name] != short[name]] == []


@pytest.mark.parametrize("cut", CUTS)
@pytest.mark.parametrize("opened, moved", [("clone", "clone"), ("scope", "scope"), ("both", "clone"), ("both", "scope")])
def test_a_kind_nobody_listed_is_not_read_again_once_a_history_changed(world, monkeypatch, opened, moved, cut):
    # refs: AC-draft-81b0f7-1
    """A kind of record that this test alone knows, in an index opened for the clone, for a Scope's store or for both:
    it is found again with their histories as they were, and not once one of them is cut elsewhere, nor the other way
    round. A cut of the store the index is not opened for takes nothing from it."""
    repo = scopes_fixture(world).priv
    landed(world, repo, {CITING: spelled("# Notes\n\nSee pub::@-1.\n")}, "notes")
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    world.tessr(repo, "system", "engine", "stop")
    store = repo / ".git/tessera/scopes/pub.git"
    held = {"clone": repo / ".git", "scope": store}
    tips = {"clone": world.git(repo, "rev-parse", "HEAD"), "scope": world.git(store, "rev-parse", "refs/tessera/tip")}
    world.sandbox_this_process(monkeypatch)

    def seen(value: str | None = None) -> object:
        """What an engine that starts now finds of the record; with `value`, it is written after a read of git."""
        def ask() -> object:
            stores = {"clone": Git(repo), "scope": Git.bare(store)}
            read = tuple(stores.values()) if opened == "both" else (stores[opened],)
            index = DerivedIndex(repo / ".git/tessera", through=read)
            if value is not None:
                index.put("kleio-unlisted", {"tip": tips[moved]}, value)
            return index.get("kleio-unlisted", {"tip": tips[moved]})
        return gitio.serve(ask)

    def cut_at(where: str) -> bytes | None:
        path = held[where] / cut
        before = path.read_bytes() if path.exists() else None
        path.parent.mkdir(exist_ok=True)
        others = [commit for commit in world.git(held[where], "rev-list", "--all").split() if commit != tips[where]]
        path.write_text(f"{tips[where]}\n" if before is None else before.decode() + f"{others[0]}\n", "utf-8")
        return before

    def put_back(where: str, before: bytes | None) -> None:
        path = held[where] / cut
        path.unlink() if before is None else path.write_bytes(before)

    assert (seen("as it was"), seen()) == ("as it was", "as it was")
    before = cut_at(moved)
    assert seen() is None, f"a record of the history as it was is read with another {cut}"
    assert (seen("changed"), seen()) == ("changed", "changed")
    put_back(moved, before)
    assert seen() in ("as it was", None), f"a record made with another {cut} is read without it"
    if opened != "both":
        assert seen("again") == "again"
        other = {"clone": "scope", "scope": "clone"}[opened]
        before = cut_at(other)
        assert seen() == "again", f"an index opened for the {opened} alone lost a record to a cut of the {other}"
        put_back(other, before)


def test_the_index_lists_the_kinds_made_from_texts_alone_and_no_other():
    # refs: AC-draft-81b0f7-1
    assert set(derived.FROM_TEXTS) == set(FROM_TEXTS)


def test_an_index_opened_for_no_store_keeps_the_listed_kinds_alone(tmp_path):
    # refs: AC-draft-81b0f7-1
    """What it was given of a kind that nobody listed is neither found by it nor written for another."""
    index = DerivedIndex(tmp_path)
    index.put("kleio-unlisted", {"tip": "a" * 40}, "a value")
    index.put("nodes", {"bytes": "ab" * 32}, "a value")
    assert index.get("kleio-unlisted", {"tip": "a" * 40}) is None
    assert index.get("nodes", {"bytes": "ab" * 32}) == "a value"
    assert kinds(path.relative_to(index.root).as_posix() for path in index.root.glob("*/*.json")) == {"nodes"}


def judged(world: World, repo: Path) -> dict[tuple[str, ...], tuple[int, str]]:
    found = {}
    for command in (("check", "--tree", "default", "--json"), ("check", "--tree", "worktree", "--json"),
                    ("find", "spec", "body", "--json"), ("brief", "SPEC-1", "--json"), ("status", "global", "--json")):
        result = world.tessr(repo, *command)
        found[command] = (result.code, result.out)
    return found


def cold(world: World, repo: Path) -> dict[tuple[str, ...], tuple[int, str]]:
    """What an engine with an empty index answers, the index that was there put back."""
    world.tessr(repo, "system", "engine", "stop")
    index, aside = repo / ".git/tessera/index", world.root / "index-aside"
    if index.exists():
        index.rename(aside)
    found = judged(world, repo)
    world.tessr(repo, "system", "engine", "stop")
    removed(index)
    if aside.exists():
        aside.rename(index)
    return found


@pytest.mark.parametrize("cut", CUTS)
@pytest.mark.parametrize("first", ["the line", "the horizon"])
def test_a_history_cut_behind_the_horizon_and_made_whole_answers_as_an_empty_index(world, cut, first):
    # refs: AC-draft-81b0f7-1
    """The Horizon and the cut are there, then one is taken away, then the other: at each step one index answers as an
    empty one."""
    repo, start = varied(world)
    line = repo / ".git" / cut
    line.write_text(f"{start}\n", "utf-8")
    assert judged(world, repo) == cold(world, repo), "with the horizon and the cut"

    def no_line() -> None:
        line.unlink()

    def no_horizon() -> None:
        world.git(repo, "reset", "-q", "--hard", start)

    for step in (no_line, no_horizon) if first == "the line" else (no_horizon, no_line):
        step()
        answers, wanted = judged(world, repo), cold(world, repo)
        differ = [" ".join(command) for command in wanted if answers[command] != wanted[command]]
        assert differ == [], f"after {step.__name__}"
    assert "E-NAME-UNBOUND" in wanted[("check", "--tree", "default", "--json")][1], "the deleted name is not refused"


@pytest.mark.parametrize("cut", [None, *CUTS])
def test_a_tip_that_advances_from_an_older_index_answers_as_an_empty_one(world, cut):
    # refs: AC-draft-81b0f7-1
    """The index is filled two commits before the tip, with the history whole or cut there; made whole, the clone then
    advances."""
    repo = hiding_fixture(world)
    tip, older = world.git(repo, "rev-parse", "HEAD"), world.git(repo, "rev-parse", "HEAD~2")
    world.git(repo, "reset", "-q", "--hard", older)
    if cut is not None:
        (repo / ".git" / cut).write_text(f"{older}\n", "utf-8")
    judged(world, repo)
    world.tessr(repo, "system", "engine", "stop")
    if cut is not None:
        (repo / ".git" / cut).unlink()
    world.git(repo, "merge", "-q", "--ff-only", tip)
    answers, wanted = judged(world, repo), cold(world, repo)
    assert "E-CITE-IDENTITY" in wanted[("check", "--tree", "default", "--json")][1]
    assert [" ".join(command) for command in wanted if answers[command] != wanted[command]] == []


def test_the_same_bytes_at_two_paths_are_refused_at_each(world):
    # refs: AC-draft-81b0f7-1
    """One record serves a text wherever it lies, and names no path: a copy committed later is refused where it is, and
    a text that moved only where it went."""
    repo = hiding_fixture(world)

    def refused() -> set[tuple[str, str]]:
        found = world.tessr(repo, "check", "--tree", "default", "--json").json()["errors"]
        return {(error["code"], error["location"]) for error in found if error["code"] in (UNKNOWN[0], NO_SECTION[0])}

    def at(path: str) -> set[tuple[str, str]]:
        return {(code, location.replace("docs/bad.md", path)) for code, location in (UNKNOWN, NO_SECTION)}

    assert refused() == at("docs/bad.md")
    write(repo, {"docs/copy.md": BAD})
    world.commit_all(repo, "a copy")
    assert refused() == at("docs/bad.md") | at("docs/copy.md")
    world.git(repo, "mv", "docs/bad.md", "docs/moved.md")
    world.commit_all(repo, "a move")
    world.tessr(repo, "system", "engine", "stop")
    assert refused() == at("docs/moved.md") | at("docs/copy.md")


@pytest.mark.parametrize("engine", ["left running", "ended"])
@pytest.mark.parametrize("cut, command", [("shallow", ("status",)), ("info/grafts", ("status",)),
                                          ("info/grafts", ("check", "--tree", "default"))],
                         ids=["shallow-status", "grafts-status", "grafts-check"])
def test_an_entry_is_not_excused_because_the_history_was_once_cut(world, cut, command, engine):
    # refs: AC-draft-81b0f7-1
    """Under `enforce = "new"`, the Entries older than the commit that declared the cap are excused. NOTE-2 came after
    it. A cut at the tip makes the cap look declared there: once the clone is whole again, NOTE-2 is refused, by the
    engine that read the cut history as by a new one."""
    repo = local_repo_with(world, {"docs/note/NOTE-1.md": "# NOTE-1\n\n" + "word " * 30 + "\n"},
                           REGISTRIES.replace(GLOBAL_REGISTRIES, "").replace('names = ["Notes"]\n', ""), name="capped")
    write(repo, {CONFIGURATION: (repo / CONFIGURATION).read_text("utf-8") + CAP})
    world.commit_all(repo, "a cap")
    ok(world.tessr(repo, "mint", "note", "Later"), "mint")
    write(repo, {"docs/note/NOTE-2.md": (repo / "docs/note/NOTE-2.md").read_text("utf-8") + "word " * 60 + "\n"})
    tip = world.commit_all(repo, "a long note")

    def refused() -> tuple[int, list[tuple[str, str]]]:
        found = world.tessr(repo, "check", "--tree", "default", "--json")
        return found.code, [(error["code"], error["location"].split(":")[0]) for error in found.json()["errors"]]

    wanted = (1, [("E-SHAPE-BYTES", "docs/note/NOTE-2.md")])
    assert refused() == wanted
    world.tessr(repo, "system", "engine", "stop")
    removed(repo / ".git/tessera/index")
    line = repo / ".git" / cut
    line.write_text(f"{tip}\n", "utf-8")
    world.tessr(repo, *command)
    line.unlink()
    if engine == "ended":
        world.tessr(repo, "system", "engine", "stop")
    assert refused() == wanted
