"""A mint whose number is granted and whose Entry cannot be written (ADR-2.2, *Mint*): it says which number was granted
and what to write by hand, and the Entry written so is bound with no Ledger commit."""

from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from support.drafts import ADR, DRAFTS_REGISTRIES, FILES
from support.failingwrites import CREATE, FOLDER, WRITE, files, refuse_writes
from support.pairs import pairs
from support.world import write_lf
from tessr.engine.service import MintRequest, Service

LEXICON = "docs/lexicon.md"
REGISTRIES = DRAFTS_REGISTRIES + """
[registries.items]
prefix = "ITEM"
title = "Items"
counter_start = 1

[registries.items.storage]
kind = "file"
path = "rows/items.md"

[registries.items.rows]
on = "heading"
level = 2

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
HEADER = "# Names\n\n| Name | Aliases |\n|---|---|\n"
COLON, QUOTED = "Rotate keys: tessr ledger reset", 'Say "no: tessr ledger reset"'
BY_HAND = "fix the cause, then write {path} by hand with the first line expected above"
ROW_BY_HAND = "fix the cause, then write the row expected above in {path} by hand"
ROWS = {"tasks": ("docs/tasks.md", "CHORE-1"), "notes": ("docs/notes.md", "NOTE-1"), "lexicon": (LEXICON, "LEX-1")}
"""Each registry whose Entries are rows: its file and the first id its Ledger gives."""


def prepare(world, clone: Path) -> None:
    """Three numbers of `adr` granted and landed, every Ledger there."""
    assert world.tessr(clone, "setup", "converge").code == 0
    assert world.tessr(clone, "mint", "adr", "One", "--also", "Two", "--also", "Three").code == 0
    world.commit_all(clone, "three decisions")
    world.git(clone, "push", "-q", "origin", "main")


@pytest.fixture
def copy(world):
    return pairs(world, "unwritten", REGISTRIES, {**FILES, LEXICON: HEADER}, prepare)


def state(pair, registry: str, entry: str) -> str:
    """The state `tessr status` gives `entry` of `registry`: `pending`, `bound`…"""
    answer = pair.run("status", registry, "--json")
    assert answer.code == 0, answer.out
    return next(item["state"] for item in answer.json()["entries"] if item["address"] == entry)


@pytest.mark.parametrize("error,step", [("ENOSPC", WRITE), ("EACCES", WRITE), ("EACCES", CREATE)])
def test_a_mint_whose_file_cannot_be_written_names_the_number_and_the_line_to_write(copy, error, step):
    # refs: AC-631, AC-632
    pair, path = copy(), "docs/adr/DEC-4.md"
    before = files(pair.clone)
    pair.faults.arm(pair.clone, error, step, name="DEC-4.md")
    minted = pair.run("mint", "adr", "Use Postgres", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    pair.faults.disarm()
    assert files(pair.clone) == before
    refused = minted.error()
    assert (minted.code, refused["code"], refused["location"]) == (2, "E-MINT-WRITE", path), minted.out
    assert refused["message"] == f"DEC-4 is granted, and {path} could not be written"
    assert refused["expected"] == f'a file at {path} whose first line is "# DEC-4 — Use Postgres"'
    assert os.strerror(getattr(errno, error)) in refused["found"], refused
    assert refused["next"] == BY_HAND.format(path=path)
    assert "DEC-4 · pending" in pair.run("status", "adr").out.splitlines()
    granted = pair.shared()
    write_lf(pair.clone / path, refused["expected"].split(' whose first line is "', 1)[1][:-1] + "\n")
    assert state(pair, "adr", "DEC-4") == "bound"
    assert pair.shared() == granted, "the Entry written by hand is bound with no Ledger commit"


@pytest.mark.parametrize("registry", ROWS)
def test_a_mint_whose_row_cannot_be_written_keeps_the_file_and_names_the_row_to_write(copy, registry):
    # refs: AC-631, AC-632
    path, entry = ROWS[registry]
    control, pair = copy(), copy()
    before = files(pair.clone)
    assert control.run("mint", registry, "Wombat").code == 0
    whole = files(control.clone)[path]
    row = next(line for line in whole.decode("utf-8").splitlines() if "Wombat" in line)
    control.end()
    pair.faults.arm(pair.clone, "ENOSPC", WRITE, name=path.rsplit("/", 1)[-1])
    minted = pair.run("mint", registry, "Wombat", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    pair.faults.disarm()
    assert files(pair.clone) == before
    refused = minted.error()
    assert (minted.code, refused["code"], refused["location"]) == (2, "E-MINT-WRITE", path), minted.out
    assert entry in refused["message"], refused
    assert refused["expected"] == f'in {path}, the row "{row}"'
    assert os.strerror(errno.ENOSPC) in refused["found"] and refused["next"] == ROW_BY_HAND.format(path=path)
    granted = pair.shared()
    assert state(pair, registry, entry) == "pending"
    with (pair.clone / path).open("a", encoding="utf-8", newline="\n") as file:
        file.write(("\n" if registry == "tasks" else "") + row + "\n")
    assert files(pair.clone)[path] == whole, "the control: the row written by hand is the one a mint writes"
    assert state(pair, registry, entry) == "bound"
    if registry == "lexicon":
        brief = pair.run("brief", "Wombat")
        assert brief.code == 0 and path in brief.out and "· bound" in brief.out, brief.out + brief.err
    assert pair.shared() == granted, "the row written by hand is bound with no Ledger commit"


@pytest.mark.parametrize("title", [COLON, QUOTED], ids=["colon", "quoted"])
def test_a_title_that_holds_a_command_never_reaches_the_next_step(copy, title):
    # refs: AC-631
    """No name holds one: the name grammar refuses `:` and `"` before any grant."""
    pair = copy()
    pair.faults.arm(pair.clone, "ENOSPC", WRITE, name=("DEC-4.md", "tasks.md", "notes.md"))
    for registry, path, next_step in (("adr", "docs/adr/DEC-4.md", BY_HAND), ("tasks", "docs/tasks.md", ROW_BY_HAND),
                                      ("notes", "docs/notes.md", ROW_BY_HAND)):
        minted = pair.run("mint", registry, title, "--json")
        refused = minted.error()
        assert (minted.code, refused["code"]) == (2, "E-MINT-WRITE"), minted.out
        assert refused["next"] == next_step.format(path=path) and title in refused["expected"], refused


def judged(minted, exit_code: int, expected: list[tuple[str, int]], written: list[int]) -> list[dict]:
    """The refusals of a batch, `(code, number)` each, in the order typed; the last alone lists what was written."""
    refused = minted.error()
    refused = refused if isinstance(refused, list) else [refused]
    assert [(error["code"], error["location"]) for error in refused] == [
        (code, f"docs/adr/DEC-{number}.md") for code, number in expected], minted.out
    assert minted.code == exit_code, minted.out
    assert all(f"DEC-{number} " in error["message"] for (_, number), error in zip(expected, refused)), refused
    assert not [error for error in refused[:-1] if "; granted and written: " in error["found"]], refused
    _, told, listed = refused[-1]["found"].partition("; granted and written: ")
    assert bool(told) == bool(written), refused
    assert listed == ", ".join(f"DEC-{number} in docs/adr/DEC-{number}.md" for number in written)
    return refused


@pytest.mark.parametrize("unwritten", [(4,), (5,), (4, 6), (4, 5, 6)], ids=["first", "second", "two", "all"])
def test_a_batch_writes_each_entry_it_can_and_names_each_it_cannot_and_what_it_wrote(copy, unwritten):
    # refs: AC-631
    pair, titles = copy(), {4: "Four", 5: "Five", 6: "Six"}
    before, held = files(pair.clone), pair.shared()[ADR]
    pair.faults.arm(pair.clone, "ENOSPC", WRITE, name=tuple(f"DEC-{number}.md" for number in unwritten))
    minted = pair.run("mint", "adr", "Four", "--also", "Five", "--also", "Six", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    pair.faults.disarm()
    written = [number for number in titles if number not in unwritten]
    entries = {f"docs/adr/DEC-{number}.md": f"# DEC-{number} — {titles[number]}\n".encode() for number in written}
    assert files(pair.clone) == {**before, **entries}
    assert pair.world.git(pair.remote, "rev-list", "--count", f"{held}..{ADR}") == "1"
    for number, error in zip(unwritten, judged(minted, 2, [("E-MINT-WRITE", number) for number in unwritten], written)):
        assert error["expected"].endswith(f'"# DEC-{number} — {titles[number]}"'), error


@pytest.mark.parametrize("at,unwritten", [(3, None), (3, 5), (1, None), (1, 8)],
                         ids=["last", "last-and-first-unwritten", "first", "first-and-second-unwritten"])
def test_a_batch_that_wins_a_number_whose_file_exists_hides_no_other_number(copy, world, at, unwritten):
    # refs: AC-631
    """Another clone takes some numbers between the fetch and the push, so a file at one the batch did not expect is met
    only after the grant: DEC-7 is where the batch's last (`at` 3) or first (`at` 1) Entry goes, and its file comes once the
    batch has read the names, by the clone's pre-push hook."""
    pair, titles = copy(), ["One more", "Two more", "Three more"]
    held, first = pair.shared()[ADR], 8 - at
    other = world.clone(pair.remote, "other")
    for number in range(4, first):
        assert world.tessr(other, "mint", "adr", f"Another clone's {number}").code == 0
    theirs = pair.shared()[ADR]
    world.git(pair.remote, "update-ref", ADR, held)
    taken = pair.clone / "docs/adr/DEC-7.md"
    hook = pair.clone / ".git/hooks/pre-push"
    write_lf(hook, "#!/bin/sh\nprintf 'Another text.\\n' > docs/adr/DEC-7.md\n")
    hook.chmod(0o755)
    pair.faults.arm(pair.clone, "ENOSPC" if unwritten else None, WRITE, name=f"DEC-{unwritten}.md", after_push=True,
                    race=(pair.remote, ADR, theirs))
    minted = pair.run("mint", "adr", titles[0], "--also", titles[1], "--also", titles[2], "--json")
    assert pair.faults.fired() == bool(unwritten)
    pair.faults.disarm()
    assert world.git(pair.remote, "rev-list", "--count", f"{theirs}..{ADR}") == "1"
    assert taken.read_text("utf-8") == "Another text.\n"
    written = [number for number in range(first, first + 3) if number not in (7, unwritten)]
    for number in written:
        text = (pair.clone / f"docs/adr/DEC-{number}.md").read_text("utf-8")
        assert text == f"# DEC-{number} — {titles[number - first]}\n"
    expected = sorted([("E-MINT-EXISTS", 7), *([("E-MINT-WRITE", unwritten)] if unwritten else [])],
                      key=lambda refusal: refusal[1])
    judged(minted, 2 if unwritten else 1, expected, written)


def test_a_row_whose_folder_cannot_be_made_is_told_with_its_number(copy):
    # refs: AC-631
    pair, path = copy(), "rows/items.md"
    pair.faults.arm(pair.clone, "ENOSPC", FOLDER, name="rows")
    minted = pair.run("mint", "items", "Oil the hinges", "--json")
    assert pair.faults.fired(), pair.faults.steps()
    pair.faults.disarm()
    refused = minted.error()
    assert (minted.code, refused["code"], refused["location"]) == (2, "E-MINT-WRITE", path), minted.out
    assert "ITEM-1 is granted" in refused["message"], refused
    assert refused["expected"] == f'in {path}, the row "## ITEM-1 — Oil the hinges"'
    assert refused["next"] == ROW_BY_HAND.format(path=path)
    assert not (pair.clone / "rows").exists() and state(pair, "items", "ITEM-1") == "pending"


def test_of_two_mints_of_one_ledger_commit_the_second_is_answered_as_if_alone(copy, monkeypatch):
    # refs: AC-631
    """The two wait in the engine's queue together, so one operation serves them; it runs in this process."""
    pair = copy()
    held, commits = pair.shared()["refs/tessera/alloc/adr"], "refs/tessera/alloc/adr"
    refuse_writes(monkeypatch, "DEC-4.md")
    first, second = Service(pair.clone).mint([MintRequest("adr", "Unwritable", provisional=False),
                                              MintRequest("adr", "Written", provisional=False)])
    monkeypatch.undo()
    assert pair.world.git(pair.remote, "rev-list", "--count", f"{held}..{commits}") == "1"
    assert (pair.clone / "docs/adr/DEC-5.md").read_text("utf-8") == "# DEC-5 — Written\n"
    assert second == {"id": "DEC-5", "number": 5, "address": "DEC-5", "path": "docs/adr/DEC-5.md", "provisional": False}
    assert not (pair.clone / "docs/adr/DEC-4.md").exists()
    assert [error.code for error in first.diagnostics] == ["E-MINT-WRITE"] and "DEC-4" in first.diagnostics[0].message
