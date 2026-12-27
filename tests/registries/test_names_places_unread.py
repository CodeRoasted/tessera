"""An older version of a document that a reader fails on, met where an Entry's place or a change of names is judged: a
commit of the branch, one of the default branch, a text that the Ledger recorded. No command is refused for it, the findings
are those of the history without it, and nothing that was read in part is believed later."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from support.coins import KINDS, Coins
from support.exchanged import Names, document, new_text
from support.lacking import ended, forgotten
from support.oddfiles import HEADINGS, PARSER, ROWS, UNREADABLE, failing_reader, unchecked
from support.world import Result, World, write_lf

ERROR = "RuntimeError"
READERS = {"table": (ROWS,), "heading": (ROWS, HEADINGS), "file": (PARSER, HEADINGS)}
FAILS = f"\n{UNREADABLE}\n"


def said(result: Result) -> tuple[int, list[tuple[str, str]], list[tuple[str, str]]]:
    """The exit code, each error with its place, and each changed title that a notice tells."""
    answer = result.json()
    errors = answer.get("errors") or ([answer["error"]] if "error" in answer else [])
    return result.code, [(each["code"], each["location"]) for each in errors], \
        [(each["was"], each["title"]) for each in answer.get("retitled", ())]


def with_and_without(world: World, build: Callable[[str], Path], *commands: tuple[str, ...]) -> tuple[Path, list[tuple[Result, Result]]]:
    """What each of `commands`, from an empty index, answers in two histories that `build` makes: one in which the reader
    fails on a version, and the one without that version."""
    fails = failing_reader(world, readers=tuple({reader for each in READERS.values() for reader in each}))
    fails.unlink()
    without, beside = build(""), build(FAILS)
    out = []
    for argv in commands:
        fails.unlink(missing_ok=True)
        forgotten(world, without)
        plain = world.tessr(without, *argv)
        write_lf(fails, ERROR)
        forgotten(world, beside)
        out.append((plain, world.tessr(beside, *argv)))
    return beside, out


def named(world: World, repo: Path, result: Result) -> bool:
    """Whether a notice names a version that fails."""
    held = [(commit, path) for commit in world.git(repo, "rev-list", "--all").split()
            for path in world.git(repo, "ls-tree", "-r", "--name-only", commit).splitlines()
            if UNREADABLE in world.git(repo, "show", f"{commit}:{path}", check=False)]
    lines = result.err.splitlines()
    return any(unchecked(path, commit) in lines for commit, path in held)


# -- a place that says only the number -----------------------------------------------------------------------------------

def typed(coins: Coins, more: str) -> Path:
    """His own COIN-3, which another branch was given: a second document, whose first version fails."""
    coins.a.branch("first")
    coins.a.minted()
    coins.a.push("first")
    coins.b.fetch()
    coins.b.branch("second")
    if more:
        coins.b.did(3, "Delta", f"His. {UNREADABLE}")
    coins.b.did(3, "Delta", "His own text.")
    return coins.b.repo


def given(coins: Coins, more: str) -> Path:
    """Her COIN-3, with a version that fails between the one of its grant and the one of its new title."""
    coins.a.branch("first")
    coins.a.minted()
    if more:
        coins.a.did(3, "Gamma", f"Hers. {UNREADABLE}")
    coins.a.did(3, "Delta", "Another text of hers.")
    return coins.a.repo


def landed(coins: Coins, more: str) -> Path:
    """COIN-2, which the default branch deleted, held there once in a version that fails, and written again by a branch."""
    if more:
        coins.a.branch("work")
        coins.a.on_main(lambda: coins.a.put(2, "Beta", f"b {UNREADABLE}"))
    coins.a.branch("other")
    coins.a.on_main(lambda: coins.a.drop(2))
    coins.a.branch("late")
    coins.a.did(2, "Delta", "A text of its own.")
    return coins.a.repo


@pytest.mark.parametrize("case", [typed, given, landed])
@pytest.mark.parametrize("kind", KINDS)
def test_a_place_has_the_findings_of_the_history_without_a_version_that_fails(world, kind, case):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, AC-648, AC-649, ADR-5.2
    entry = "COIN-2" if case is landed else "COIN-3"
    check = ("check", "--tree", "HEAD")
    repo, answers = with_and_without(
        world, lambda more: case(Coins(world, kind, at_root="with" if more else "without"), more),
        (*check, "--json"), ("brief", entry, "--json"), ("status", "coins", "--json"), ("resolve", entry, "--json"))
    assert [said(beside) for _, beside in answers] == [said(without) for without, _ in answers]
    forgotten(world, repo)
    assert named(world, repo, world.tessr(repo, *check))


# -- names that change hands ---------------------------------------------------------------------------------------------

def recorded(names: Names, more: str) -> None:
    """DEC-7 adopted with a text that fails, which the default branch mended since."""
    names.on_main(lambda: names.write("last", document(7) + "\nMended.\n"))
    names.git("reset", "-q", "--hard", "main")


ACTS: dict[str, Callable[[Names], None]] = {
    "nothing": lambda names: names.write("last", document(7) + "\nMended.\nOne more line.\n"),
    "exchange": lambda names: names.holds({"old": document(6), "other": document(5)}),
    "two-files": lambda names: names.holds({"last": new_text("Arrivals"), "third": document(7) + "\nMended.\nMore of it.\n"}),
}


@pytest.mark.parametrize("act", ACTS.values(), ids=ACTS)
def test_a_text_that_the_ledger_recorded_and_that_fails_stops_no_command(world, act):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    def build(more: str) -> Path:
        names = Names(world, texts={"old": document(5), "other": document(6), "last": document(7) + more},
                      at_root="with" if more else "without")
        recorded(names, more)
        act(names)
        names.git("add", "-A")
        return names.repo

    _, answers = with_and_without(
        world, build, ("check", "--tree", "staged", "--json"), ("brief", "DEC-5", "--json"), ("resolve", "DEC-6", "--json"),
        ("status", "--json"), ("adopt", "docs/adr", "--plan", "--json"), ("sync", "--plan", "--json"))
    assert [said(beside) for _, beside in answers] == [said(without) for without, _ in answers]


@pytest.mark.parametrize("act", ACTS.values(), ids=ACTS)
def test_what_was_not_read_of_a_recorded_text_is_read_once_it_can_be(world, act):
    # refs: AC-draft-32c1f8-5, ADR-29.2.5, ADR-5.2
    fails = failing_reader(world, readers=(PARSER, HEADINGS))
    fails.unlink()
    names = Names(world, texts={"old": document(5), "other": document(6), "last": document(7) + FAILS})
    recorded(names, FAILS)
    act(names)
    names.git("add", "-A")
    check = ("check", "--tree", "staged", "--json")
    healthy = world.tessr(names.repo, *check).json()
    forgotten(world, names.repo)
    write_lf(fails, ERROR)
    world.tessr(names.repo, *check)
    fails.unlink()
    ended(world, names.repo)
    again = world.tessr(names.repo, *check).json()
    assert (again["errors"], again.get("retitled")) == (healthy["errors"], healthy.get("retitled"))


def test_a_document_that_fails_is_said_at_its_file_where_its_folder_is_adopted(world):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world, readers=(PARSER, HEADINGS))
    fails.unlink()
    names = Names(world)
    names.write("bad", f"# Bad\n{FAILS}")
    write_lf(fails, ERROR)
    forgotten(world, names.repo)
    planned = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json")
    code, errors, _ = said(planned)
    assert (code, errors) in ((0, []), (2, [("E-ENGINE-INTERNAL", "docs/adr/bad.md:1:1")])), planned
