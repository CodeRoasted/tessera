"""Rows of a file registry whose keys changed: each entry keeps its own row, by the number its row states or by a
`relink` line, and one row is never two entries."""

from __future__ import annotations

from support.restore import hand_commit
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.registries.entries import first_line_number

HEAD = """\
schema = 15

[project]
name = "rows"

[registries.rul]
prefix = "LAW"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rul.md"
"""
ROWS = HEAD + '\n[registries.rul.rows]\non = "heading"\nlevel = 2\n'
RUL = "docs/rul.md"


def rows(*titles: str) -> str:
    return "# Rulings\n" + "".join(f"\n## {title}\n\nThe text of {title}.\n" for title in titles)


def state(world, repo, address: str) -> tuple[str, int | None]:
    """The entry's state and the first line of its row, or its refusal's code."""
    result = world.tessr(repo, "resolve", address, "--json")
    return (result.json()["state"], result.json()["lines"][0]) if result.code == 0 else (result.error()["code"], None)


def test_ac30_two_rows_rewritten_with_their_ids_are_each_relinked_as_the_refusal_says(world):
    # refs: AC-30
    repo = local_repo_with(world, {RUL: rows("One", "Two")}, ROWS, adopt=(RUL,))
    write_lf(repo / RUL, rows("LAW-1 — The first", "LAW-2 — The second"))
    world.commit_all(repo, "both headings rewritten, each with its id")
    unbound = {error["location"]: error["next"] for error in world.tessr(repo, "check", "--json").json()["errors"]
               if error["code"] == "E-ENTRY-UNBOUND"}
    assert [unbound[f"{RUL}#{key}"].split("; ")[1] for key in ("one", "two")] == [
        f"to bind it to its new key: tessr relink LAW-{number} {RUL}#LAW-{number}" for number in (1, 2)], unbound
    for number in (1, 2):
        relinked = world.tessr(repo, "relink", f"LAW-{number}", f"{RUL}#LAW-{number}", "--json")
        assert relinked.code == 0, relinked.out
    assert [state(world, repo, f"LAW-{number}") for number in (1, 2)] == [("relinked", 3), ("relinked", 7)]


def test_ac28_a_relink_line_never_gives_a_row_that_is_an_entry_to_a_second_one(world):
    # refs: AC-28
    repo = local_repo_with(world, {RUL: rows("One", "Two", "Three")}, ROWS, adopt=(RUL,))
    write_lf(repo / RUL, rows("One", "New"))
    write_lf(repo / ".tessera/moves", f"relink\tLAW-2\t{RUL}#one\nrelink\tLAW-3\t{RUL}#one\n")
    assert [state(world, repo, f"LAW-{number}") for number in (1, 2, 3)] == [
        ("bound", 3), ("E-ENTRY-UNBOUND", None), ("E-ENTRY-UNBOUND", None)], "a row that is LAW-1 stays LAW-1 alone"
    write_lf(repo / ".tessera/moves", f"relink\tLAW-2\t{RUL}#new\nrelink\tLAW-3\t{RUL}#new\n")
    assert [state(world, repo, f"LAW-{number}") for number in (1, 2, 3)] == [
        ("bound", 3), ("relinked", 7), ("E-ENTRY-UNBOUND", None)], "the second line finds the row taken"


def test_a_row_dropped_in_the_commit_that_moves_its_file_is_gone_never_pending(world):
    """The row stood only in the file's former place: it is unbound there, and no merge will bring it."""
    repo = local_repo_with(world, {RUL: rows("One", "Two", "Three")}, ROWS, adopt=(RUL,))
    world.write_config(repo, ROWS.replace(RUL, "docs/rulings.md"), remote="")
    world.git(repo, "mv", RUL, "docs/rulings.md")
    write_lf(repo / "docs/rulings.md", rows("One", "Two"))
    world.commit_all(repo, "the file moves and loses a row")
    assert [state(world, repo, f"LAW-{number}") for number in (1, 2, 3)] == [
        ("bound", 3), ("bound", 7), ("E-ENTRY-UNBOUND", None)]


def test_a_row_whose_id_the_new_row_syntax_no_longer_reads_is_unbound_until_relinked(world):
    colon = HEAD + '\n[registries.rul.rows]\non = "heading"\nlevel = 2\nsyntax = "{id}: {title}"\n'
    repo = local_repo_with(world, {RUL: rows("LAW-1: One", "Two")}, colon, adopt=(RUL,))
    world.write_config(repo, ROWS, remote="")
    assert [state(world, repo, f"LAW-{number}") for number in (1, 2)] == [("E-ENTRY-UNBOUND", None), ("bound", 7)]
    world.commit_all(repo, "the new row syntax")
    relinked = world.tessr(repo, "relink", "LAW-1", f"{RUL}#law-1-one", "--json")
    assert relinked.code == 0, relinked.out
    assert state(world, repo, "LAW-1") == ("relinked", 3)


FOLDER = HEAD.replace('kind = "file"\npath = "docs/rul.md"', 'kind = "directory"\npath = "docs/rul"')


def test_a_clone_without_the_history_of_a_former_folder_refuses_to_move_the_file_that_replaced_it(world):
    """The entries' numbers are read through a declaration that a depth-1 clone does not hold: it cannot say which row
    is which entry, so it moves none of them."""
    remote = world.seeded_remote(FOLDER, {"docs/rul/LAW-1.md": "# One\n"})
    full = world.clone(remote, "full")
    assert world.tessr(full, "setup", "converge").code == 0
    world.write_config(full, ROWS)
    world.git(full, "rm", "-q", "docs/rul/LAW-1.md")
    (full / "docs").mkdir(exist_ok=True)
    write_lf(full / RUL, rows("LAW-1 — One"))
    world.commit_all(full, "the folder becomes one file")
    world.git(full, "push", "-q", "origin", "main")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    assert world.tessr(shallow, "setup", "converge").code == 0
    moved = world.tessr(shallow, "registry", "move", "rul", "--path", "docs/rulings.md", "--plan", "--json")
    assert (moved.code, moved.error()["code"], moved.error()["next"]) == (
        2, "E-RESOLVE-SHALLOW", "git fetch --unshallow"), moved.out


def test_ac30_the_hook_names_the_earlier_file_of_a_pending_entry_that_it_does_not_adopt(world):
    # refs: AC-30
    """The ledger records `LAW-1` at a file that `main` never held; its earlier file, staged, is that entry's document:
    adopted, it would have two numbers."""
    repo = local_repo_with(world, {"docs/rul/old.md": "# Old\n"}, FOLDER + "\n[policy]\nadopt_on_commit = true\n",
                           adopt=("docs/rul",))
    ref = "refs/tessera/alloc/rul"
    entries = world.ledger_file(repo, ref, "entries")
    assert "\told.md\t" in entries, entries
    head = world.git(repo, "rev-parse", ref)
    world.git(repo, "update-ref", ref, hand_commit(world, repo, head, {
        "entries": entries.replace("\told.md\t", "\tnew.md\t"), "op": "relink 1\n"}, "Relink LAW-1"))
    before = world.git(repo, "rev-parse", ref)
    write_lf(repo / "docs/rul/old.md", "# Old\n\nEdited.\n")
    world.git(repo, "add", "docs/rul/old.md")
    answer = Service(repo).adopt_staged(None)
    assert answer["registries"] == [] and world.git(repo, "rev-parse", ref) == before, answer
    assert answer["withheld"] == [
        {"registry": "rul", "path": "docs/rul/old.md", "pending": "LAW-1"}], answer


def test_only_a_heading_that_opens_a_candidate_states_its_number(world):
    """A list item that opens with an id cites it; a file held in conflict has no bytes to read."""
    repo = local_repo_with(world, {}, FOLDER)
    registry = Service(repo).desired().registries["rul"]
    assert [first_line_number(registry, data) for data in (None, b"", b"- LAW-7\n", b"# LAW-7\n")] == [
        None, None, None, 7]
