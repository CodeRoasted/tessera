"""An old Entry stays old once `tessr sync` has recorded a new place for it in the Ledger: AC-592, *A move keeps the
size*, and UGD-14.5, which grandfathers an Entry "by its number, so an edit, a move or a relocation keeps it so".

Each history is P, where NOTE-1 breaks a shape, then B, which declares that shape under `enforce = "new"`, then a commit
that moves NOTE-1, then the `sync` that records the move. Every test reads the default branch clean between the move and
the `sync`, and the `sync` naming the move, so that a refusal after it comes from the record alone."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.capped import TITLE_COLUMN, count, entry, names, names_no_baseline
from support.ratchet import NOTE_1, NOTE_2, ONE, REGISTRIES, TWO, errors_of, grown, located, staged
from support.storagekinds import HEADER, STORAGES, held
from support.storagekinds import SHAPE as STORAGE_SHAPE
from support.view import ok
from support.world import local_repo_with, write_lf

NEW = '\n[registries.notes.shape]\nenforce = "new"\n'
MAX_BYTES = NEW + "max_bytes = 400\n"
RULES = {
    "max_bytes": MAX_BYTES,
    "section_max_bytes": NEW + "section_max_bytes = 200\n",
    "max_lines": NEW + "max_lines = 20\n",
    "max_sections": NEW + "max_sections = 1\n",
    "a required field": NEW + '\n[[registries.notes.shape.fields]]\nname = "Owner"\n',
    "a required section": NEW + '\n[[registries.notes.shape.sections]]\ntitle = "Decision"\nrequired = true\n',
}
"""Shapes of one rule each, all broken by NOTE-1 at P: 600 bytes, 30 lines, two direct child sections of 300 and 250
bytes, no `Owner` and no `Decision`."""
RENAMED = "docs/notes/NOTE-1-renamed.md"
TEMPLATED = "docs/notes/NOTE-001-one.md"


def landed(world, shape: str = MAX_BYTES, registries: str = REGISTRIES, files: dict[str, str] | None = None,
           adopt: tuple[str, ...] = ()) -> Path:
    """P, then B on it, which the default branch passes."""
    repo = local_repo_with(world, files or {NOTE_1: ONE, NOTE_2: TWO}, registries=registries, name="recorded",
                           adopt=adopt)
    world.write_config(repo, registries + shape, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    clean(world, repo, "NOTE-1 is old at B")
    return repo


def told(result) -> str:
    """The findings of a verdict, each as its code, location and message."""
    return "; ".join(f"{error['code']} {error['location']}: {error['message']}" for error in errors_of(result))


def clean(world, repo: Path, when: str, tree: str = "default") -> None:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    assert (result.code, errors_of(result)) == (0, []), f"{when}: {told(result)}"


def record(world, repo: Path) -> None:
    """The `sync` that records NOTE-1's new place, its working tree then committed where it wrote to it."""
    synced = ok(world.tessr(repo, "sync"), "sync")
    assert "recorded move NOTE-1 " in synced.out, f"the sync recorded no move of NOTE-1: {synced.out}"
    if world.git(repo, "status", "--porcelain"):
        world.commit_all(repo, "what sync wrote")


def moved_and_recorded(world, repo: Path, path: str = RENAMED, source: str = NOTE_1) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    world.git(repo, "mv", source, path)
    world.commit_all(repo, f"NOTE-1 moved to {path}")
    clean(world, repo, "the move landed, not yet recorded")
    record(world, repo)


def by_git_mv(world, repo: Path) -> str:
    moved_and_recorded(world, repo)
    return RENAMED


def by_template(world, repo: Path) -> str:
    ok(world.tessr(repo, "registry", "move", "notes", "--template", "{PREFIX}-{n:03}-{title}.md"), "registry move")
    world.commit_all(repo, "the file names padded")
    clean(world, repo, "the move landed, not yet recorded")
    record(world, repo)
    assert (repo / TEMPLATED).is_file()
    return TEMPLATED


RENAMES = pytest.mark.parametrize("rename", [by_git_mv, by_template])


# -- The two ways to rename -------------------------------------------------------------------------------------------

@RENAMES
def test_ac592_an_old_entry_renamed_and_recorded_by_sync_stays_old_on_the_default_branch(world, rename):
    repo = landed(world)
    rename(world, repo)
    clean(world, repo, "the move recorded")


@RENAMES
def test_ac592_a_commit_beside_an_old_entry_whose_rename_is_recorded_passes(world, rename):
    repo = landed(world)
    rename(world, repo)
    passed = staged(world, repo, "README.md", "# A commit that leaves NOTE-1 as it is\n")
    assert (passed.code, errors_of(passed)) == (0, []), told(passed)


@RENAMES
def test_ac592_one_byte_more_in_an_old_entry_whose_rename_is_recorded_names_its_size_at_the_baseline(world, rename):
    repo = landed(world)
    path = rename(world, repo)
    refused = staged(world, repo, path, grown(ONE, None))
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{path}:1:{TITLE_COLUMN}")]), refused.out
    assert names(errors_of(refused)[0], "max_bytes", 400, 600, 601), \
        f"not named: 400, the 600 bytes at the baseline, or 601: {told(refused)}"


# -- Every rule of a shape --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rule", [rule for rule in RULES if rule != "max_bytes"])
def test_ac592_a_recorded_rename_brings_no_other_rule_of_the_shape_onto_an_old_entry(world, rule):
    repo = landed(world, RULES[rule])
    moved_and_recorded(world, repo)
    clean(world, repo, f"{rule}, the move recorded")


def test_ac592_status_still_counts_an_old_entry_whose_rename_is_recorded(world):
    """`tessr status` counts NOTE-1 among the entries `enforce = "all"` would refuse; at 0 it advises that key."""
    def refused() -> list[int]:
        notices = ok(world.tessr(repo, "status", "--json"), "status").json()["notices"]
        return [notice["refused"]["entries"] for notice in notices if notice["kind"] == "shape"]

    repo = landed(world)
    assert refused() == [1]
    moved_and_recorded(world, repo)
    assert refused() == [1], "NOTE-1, 600 bytes over a cap of 400, is no longer counted"


# -- The other ways the Ledger records a new place --------------------------------------------------------------------

def test_ac592_an_old_entry_moved_into_a_folder_of_its_registry_and_recorded_stays_old(world):
    repo = landed(world)
    moved_and_recorded(world, repo, "docs/notes/old/NOTE-1-one.md")
    clean(world, repo, "the move recorded")


def test_ac592_an_old_entry_renamed_twice_each_rename_recorded_stays_old(world):
    """The place NOTE-1 had in the baseline's tree is then two records back in the Ledger."""
    repo = landed(world)
    moved_and_recorded(world, repo)
    last = "docs/notes/NOTE-1-again.md"
    world.git(repo, "mv", RENAMED, last)
    world.commit_all(repo, "NOTE-1 renamed again")
    record(world, repo)
    clean(world, repo, "both moves recorded")


def test_ac592_an_old_entry_retired_moved_restored_and_recorded_stays_old(world):
    repo = landed(world)
    ok(world.tessr(repo, "retire", "NOTE-1", "--force", "--now"), "retire")
    world.git(repo, "mv", NOTE_1, RENAMED)
    world.commit_all(repo, "NOTE-1 moved while retired")
    plan = ok(world.tessr(repo, "ledger", "restore", "NOTE-1", "--plan", "--json"), "restore --plan").json()
    ok(world.tessr(repo, "ledger", "restore", "NOTE-1", "--now", "--confirm", "notes", "--digest", plan["digest"]),
       "restore")
    clean(world, repo, "restored, the move not yet recorded")
    record(world, repo)
    clean(world, repo, "the move recorded")


def test_an_old_entry_moved_and_edited_in_one_commit_then_relinked_and_recorded_stays_old(world):
    repo = landed(world)
    world.git(repo, "mv", NOTE_1, RENAMED)
    edited = ONE.replace("p p", "q p", 1)
    assert edited != ONE and count(edited) == 600
    write_lf(repo / RENAMED, edited)
    ok(world.tessr(repo, "relink", "NOTE-1", RENAMED), "relink")
    world.commit_all(repo, "NOTE-1 moved, edited and relinked")
    clean(world, repo, "the relink line landed, not yet recorded")
    record(world, repo)
    clean(world, repo, "the relink recorded")


def test_an_old_row_given_another_key_then_relinked_and_recorded_stays_old(world):
    """A Registry kept in one file, its rows keyed by their text: the Ledger records a row's key as it does a path."""
    file = "docs/notes.md"
    storage = 'kind = "file"\npath = "docs/notes.md"\n\n[registries.notes.rows]\non = "table"\ncolumn = "Name"\n' \
              'key = "text"\n'
    table = f"# Notes\n\n| Name | Body |\n|---|---|\n| Alpha | {'o' * 600} |\n| Beta | short |\n"
    repo = landed(world, registries=HEADER + storage, files={file: table}, adopt=(file,))
    write_lf(repo / file, table.replace("Alpha", "Omega"))
    ok(world.tessr(repo, "relink", "NOTE-1", f"{file}#omega"), "relink")
    world.commit_all(repo, "Alpha renamed Omega")
    clean(world, repo, "the relink line landed, not yet recorded")
    record(world, repo)
    clean(world, repo, "the new key recorded")


def test_an_old_entry_moved_from_one_file_to_a_directory_and_recorded_stays_old(world):
    repo = landed(world, STORAGE_SHAPE, HEADER + STORAGES["headings"], held("headings"))
    for rel in held("headings"):
        (repo / rel).unlink()
    (repo / "docs/notes").mkdir()
    for rel, text in held("directory").items():
        write_lf(repo / rel, text)
    world.write_config(repo, HEADER + STORAGES["directory"] + STORAGE_SHAPE, remote="")
    world.commit_all(repo, "each Entry in a file of its own")
    clean(world, repo, "the new storage landed, not yet recorded")
    record(world, repo)
    clean(world, repo, "the new storage recorded")


# -- The control ------------------------------------------------------------------------------------------------------

def test_ac592_a_new_entry_whose_rename_is_recorded_still_takes_the_plain_cap(world):
    """NOTE-3, added after B with 401 bytes: a recorded move makes no Entry old."""
    repo = landed(world)
    path = ok(world.tessr(repo, "mint", "notes", "Three", "--json"), "mint").json()["path"]
    write_lf(repo / path, entry("# NOTE-3 — Three", 401))
    world.commit_all(repo, "NOTE-3")
    renamed = "docs/notes/NOTE-3-renamed.md"
    world.git(repo, "mv", path, renamed)
    world.commit_all(repo, "NOTE-3 renamed")
    assert "recorded move NOTE-3 " in ok(world.tessr(repo, "sync"), "sync").out
    refused = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{renamed}:1:{TITLE_COLUMN}")]), refused.out
    assert names(errors_of(refused)[0], 400, 401) and names_no_baseline(errors_of(refused)[0]), refused.out
