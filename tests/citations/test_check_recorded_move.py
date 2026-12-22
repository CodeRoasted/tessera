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
ROWS = "docs/notes.md"
KEYED_BY_TEXT = f'kind = "file"\npath = "{ROWS}"\n\n[registries.notes.rows]\non = "table"\ncolumn = "Name"\nkey = "text"\n'
RENAMED = "docs/notes/NOTE-1-renamed.md"
TEMPLATED = "docs/notes/NOTE-001-one.md"


def rows_file(key: str) -> str:
    """A table whose first row, over the cap, is keyed `key`."""
    return f"# Notes\n\n| Name | Body |\n|---|---|\n| {key} | {'o' * 600} |\n| Beta | short |\n"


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
    clean(world, repo, "the first move recorded")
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
    repo = landed(world, registries=HEADER + KEYED_BY_TEXT, files={ROWS: rows_file("Alpha")}, adopt=(ROWS,))
    write_lf(repo / ROWS, rows_file("Omega"))
    ok(world.tessr(repo, "relink", "NOTE-1", f"{ROWS}#omega"), "relink")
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


# -- Places that several entries held ----------------------------------------------------------------------------------

UNNUMBERED = HEADER + 'kind = "directory"\npath = "docs/notes"\n'
"""A Registry whose files are adopted under names that state no number, so another Entry can take a name one leaves."""
BIG = entry("# Big", 600)
SMALL = entry("# Small", 500)


def at_place(name: str) -> str:
    return f"docs/notes/{name}.md"


def unnumbered(world, **files: str) -> Path:
    """P, before its shape: `files` by name, adopted in the order of their names."""
    return local_repo_with(world, {at_place(name): text for name, text in files.items()}, registries=UNNUMBERED,
                           name="places", adopt=("docs/notes",))


def shape_lands(world, repo: Path) -> None:
    world.write_config(repo, UNNUMBERED + MAX_BYTES, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    clean(world, repo, "every Entry is old at B")


def renamed(world, repo: Path, *moves: tuple[str, str]) -> None:
    """Each move landed and recorded before the next."""
    for source, target in moves:
        world.git(repo, "mv", at_place(source), at_place(target))
        world.commit_all(repo, f"{source} renamed {target}")
        assert f"-> {at_place(target)}" in ok(world.tessr(repo, "sync"), "sync").out


def adopted(world, repo: Path, name: str, text: str) -> None:
    write_lf(repo / at_place(name), text)
    world.commit_all(repo, f"a new file at {name}")
    ok(world.tessr(repo, "adopt", at_place(name)), "adopt")
    if world.git(repo, "status", "--porcelain"):
        world.commit_all(repo, "what adopt wrote")
        ok(world.tessr(repo, "sync"), "sync")


def refused_as_new(world, repo: Path, name: str, size: int) -> None:
    """The default branch refuses the Entry at `name` alone, by the plain cap."""
    refused = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (refused.code, located(refused)) == (1, [("E-SHAPE-BYTES", f"{at_place(name)}:1:{TITLE_COLUMN}")]), \
        told(refused)
    assert names(errors_of(refused)[0], 400, size) and names_no_baseline(errors_of(refused)[0]), refused.out


def swapped(world, repo: Path) -> None:
    """`big` and `small`, both over the cap, swap their names through `spare`; each then grows by one byte."""
    renamed(world, repo, ("big", "spare"), ("small", "big"), ("spare", "small"))
    clean(world, repo, "two old entries swapped their names")
    write_lf(repo / at_place("big"), entry("# Small", 501))
    refused = staged(world, repo, at_place("small"), entry("# Big", 601))
    assert {error["location"]: (names(error, 400, 500, 501), names(error, 400, 600, 601))
            for error in errors_of(refused)} == {f"{at_place('big')}:1:{TITLE_COLUMN}": (True, False),
                                                 f"{at_place('small')}:1:{TITLE_COLUMN}": (False, True)}, told(refused)


def test_two_old_entries_that_swap_their_names_each_keep_their_own_size_at_the_baseline(world):
    repo = unnumbered(world, big=BIG, small=SMALL)
    shape_lands(world, repo)
    swapped(world, repo)


def test_two_old_entries_that_swap_names_through_one_used_before_the_baseline_keep_their_sizes(world):
    repo = unnumbered(world, big=BIG, small=SMALL)
    renamed(world, repo, ("big", "spare"), ("spare", "big"))
    shape_lands(world, repo)
    swapped(world, repo)


def test_a_new_entry_at_the_place_an_old_one_left_is_new_and_the_old_one_stays_old(world):
    repo = unnumbered(world, first=BIG)
    shape_lands(world, repo)
    renamed(world, repo, ("first", "second"))
    adopted(world, repo, "first", entry("# Another", 700))
    refused_as_new(world, repo, "first", 700)


def test_a_new_entry_at_the_place_an_old_one_left_for_its_former_name_is_new_and_the_old_one_stays_old(world):
    """The old Entry was renamed before the baseline and takes its former name back after it."""
    repo = unnumbered(world, first=BIG)
    renamed(world, repo, ("first", "second"))
    shape_lands(world, repo)
    renamed(world, repo, ("second", "first"))
    clean(world, repo, "the old Entry back at its former name")
    adopted(world, repo, "second", entry("# Another", 700))
    refused_as_new(world, repo, "second", 700)


def test_an_old_entry_renamed_before_and_after_the_baseline_keeps_its_size_there(world):
    repo = unnumbered(world, first=BIG)
    renamed(world, repo, ("first", "second"), ("second", "third"))
    shape_lands(world, repo)
    renamed(world, repo, ("third", "second"), ("second", "fourth"))
    clean(world, repo, "every rename recorded")
    refused = staged(world, repo, at_place("fourth"), entry("# Big", 601))
    assert [names(error, 400, 600, 601) for error in errors_of(refused)] == [True], refused.out


def test_two_entries_that_held_one_place_before_the_baseline_are_both_old(world):
    repo = unnumbered(world, first=BIG)
    renamed(world, repo, ("first", "second"))
    adopted(world, repo, "first", entry("# Another", 700))
    renamed(world, repo, ("second", "third"))
    shape_lands(world, repo)


def test_an_old_entry_renamed_and_edited_twice_before_the_baseline_is_old(world):
    """Each commit renames and edits, so git proves no move and only the Ledger ties the file to its number."""
    repo = unnumbered(world, first=BIG)
    for source, target, fill in (("first", "second", "q"), ("second", "third", "r")):
        world.git(repo, "mv", at_place(source), at_place(target))
        write_lf(repo / at_place(target), BIG.replace("p", fill))
        ok(world.tessr(repo, "relink", "NOTE-1", at_place(target)), "relink")
        world.commit_all(repo, f"{source} renamed {target} and edited")
        record(world, repo)
    shape_lands(world, repo)


def test_an_old_row_given_two_other_keys_before_the_baseline_is_old(world):
    repo = local_repo_with(world, {ROWS: rows_file("Alpha")}, registries=HEADER + KEYED_BY_TEXT, name="rows",
                           adopt=(ROWS,))
    for key in ("Omega", "Gamma"):
        write_lf(repo / ROWS, rows_file(key))
        ok(world.tessr(repo, "relink", "NOTE-1", f"{ROWS}#{key.lower()}"), "relink")
        world.commit_all(repo, f"the row renamed {key}")
        record(world, repo)
    world.write_config(repo, HEADER + KEYED_BY_TEXT + MAX_BYTES, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    clean(world, repo, "NOTE-1 is old at B")


# -- An old Entry's file deleted, then restored -------------------------------------------------------------------------

def committed(world, repo: Path, message: str, **files: str | None) -> None:
    """One commit that writes `files` by name; None deletes one."""
    for name, text in files.items():
        (repo / at_place(name)).unlink() if text is None else write_lf(repo / at_place(name), text)
    world.commit_all(repo, message)


def test_an_old_entry_restored_keeps_its_size_though_another_file_took_its_former_name(world):
    """`small` held the name `former` before the baseline; `big` takes that name while the file of `small` is gone."""
    repo = unnumbered(world, big=BIG, former=SMALL)
    renamed(world, repo, ("former", "small"))
    shape_lands(world, repo)
    committed(world, repo, "small deleted", small=None)
    world.git(repo, "mv", at_place("big"), at_place("former"))
    world.commit_all(repo, "big renamed former")
    committed(world, repo, "small restored", small=SMALL)
    clean(world, repo, "every Entry is as it was at B")
    refused = staged(world, repo, at_place("small"), entry("# Small", 501))
    assert [(error["location"], names(error, 400, 500, 501)) for error in errors_of(refused)] == [
        (f"{at_place('small')}:1:{TITLE_COLUMN}", True)], told(refused)


def test_an_entry_absent_at_the_baseline_and_restored_after_it_is_new_whatever_holds_its_former_name(world):
    """At the baseline the file of `second` is gone, and a file with no number stands at `first`, its former name."""
    repo = unnumbered(world, first=BIG, other=SMALL)
    renamed(world, repo, ("first", "second"))
    committed(world, repo, "a file with no number at first", first=entry("# Another", 700))
    committed(world, repo, "second deleted", second=None)
    world.write_config(repo, UNNUMBERED + MAX_BYTES, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    committed(world, repo, "second restored", second=BIG)
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    capped = [error for error in errors_of(judged) if error["code"] == "E-SHAPE-BYTES"]
    assert [(error["location"], names(error, 400, 600), names_no_baseline(error)) for error in capped] == [
        (f"{at_place('second')}:1:{TITLE_COLUMN}", True, True)], told(judged)


def test_an_old_entry_at_the_place_of_a_released_number_stays_old_once_deleted_and_restored(world):
    """`tessr ledger reset` releases both numbers, and both files, `first` back after its deletion, are adopted under
    others before the baseline. `other` was renamed, so the Ledger records a move."""
    repo = unnumbered(world, first=BIG, other=SMALL)
    renamed(world, repo, ("other", "another"))
    committed(world, repo, "first deleted", first=None)
    plan = ok(world.tessr(repo, "ledger", "reset", "notes", "--plan", "--json"), "reset --plan").json()
    ok(world.tessr(repo, "ledger", "reset", "notes", "--confirm", "notes", "--digest", plan["digest"]), "reset")
    committed(world, repo, "first restored", first=BIG)
    ok(world.tessr(repo, "adopt", "docs/notes"), "adopt")
    shape_lands(world, repo)
    committed(world, repo, "first deleted again", first=None)
    committed(world, repo, "first restored", first=BIG)
    clean(world, repo, "every Entry is as it was at B")


@pytest.mark.parametrize("deleted", ["before the baseline", "after the baseline"])
def test_an_old_entry_that_took_the_name_of_a_deleted_one_and_gave_it_back_is_old(world, deleted):
    """`gone` came back to its first name, each rename recorded. Once its file is deleted, `kept` takes the name `gone`
    after the baseline, then its own again. `sync` records none of the later moves."""
    repo = unnumbered(world, gone=SMALL, kept=BIG)
    renamed(world, repo, ("gone", "spare"), ("spare", "gone"))
    if deleted == "before the baseline":
        committed(world, repo, "gone deleted", gone=None)
    world.write_config(repo, UNNUMBERED + MAX_BYTES, remote="")
    world.commit_all(repo, "B: the notes shape, on new entries")
    if deleted == "after the baseline":
        committed(world, repo, "gone deleted", gone=None)
    for source, target in (("kept", "gone"), ("gone", "kept")):
        world.git(repo, "mv", at_place(source), at_place(target))
        world.commit_all(repo, f"{source} renamed {target}")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert not [error for error in errors_of(judged) if error["code"] == "E-SHAPE-BYTES"], told(judged)


# -- One verdict in every clone ---------------------------------------------------------------------------------------

def remote_history(world, horizon: bool = False) -> tuple[Path, Path, str]:
    """A remote and its clone `a`: a file of 600 bytes renamed twice, each rename recorded, then B. With `horizon`, the
    configuration sets it at the commit after the second rename. Returns the commit that horizon names too."""
    registries = UNNUMBERED
    remote = world.seeded_remote(registries, {at_place("first"): BIG})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "adopt", "docs/notes"), "adopt")

    def push(message: str) -> None:
        if world.git(a, "status", "--porcelain"):
            world.commit_all(a, message)
        world.git(a, "push", "-q", "origin", "main")

    push("what adopt wrote")
    ok(world.tessr(a, "sync"), "sync")
    push("what sync wrote")
    for source, target in (("first", "second"), ("second", "third")):
        world.git(a, "mv", at_place(source), at_place(target))
        push(f"{source} renamed {target}")
        assert "recorded move NOTE-1 " in ok(world.tessr(a, "sync"), "sync").out
    start = world.git(a, "rev-parse", "HEAD")
    if horizon:
        registries = registries.replace("[registries.notes]\n", f'[horizon]\nstart = "{start}"\n\n[registries.notes]\n', 1)
        world.write_config(a, registries)
        push("the horizon")
        ok(world.tessr(a, "sync"), "sync")
    world.write_config(a, registries + MAX_BYTES)
    push("B: the notes shape, on new entries")
    return remote, a, start


def test_a_clone_fetched_down_to_the_horizon_keeps_old_an_entry_renamed_twice_behind_it(world):
    """UG-18.5: no read looks behind the horizon, so a shallow clone that holds it judges as a full one."""
    remote, a, start = remote_history(world, horizon=True)
    clean(world, a, "the full clone")
    depth = int(world.git(a, "rev-list", "--count", f"{start}..origin/main")) + 1
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", str(depth), remote.as_uri(), str(shallow))
    world.clones.append(shallow)
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    ok(world.tessr(shallow, "setup", "converge"), "converge")
    clean(world, shallow, "the clone fetched down to the horizon")


def test_ac592_a_clone_that_has_not_synced_and_one_that_has_give_one_verdict_of_a_moved_old_entry(world):
    remote, a, _ = remote_history(world)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "setup", "converge"), "converge")
    world.git(a, "mv", at_place("third"), at_place("fourth"))
    world.commit_all(a, "third renamed fourth")
    world.git(a, "push", "-q", "origin", "main")
    world.git(b, "pull", "-q", "origin", "main")
    assert "recorded move NOTE-1 " in ok(world.tessr(a, "sync"), "sync").out
    for clone in (a, b):
        clean(world, clone, f"clone {clone.name}, the move landed")
        refused = staged(world, clone, at_place("fourth"), entry("# Big", 601))
        assert [(error["location"], names(error, 400, 600, 601)) for error in errors_of(refused)] == [
            (f"{at_place('fourth')}:1:{TITLE_COLUMN}", True)], f"clone {clone.name}: {refused.out}"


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
