"""ADR-21.2 where B's configuration declares the Registry with a defect: an Entry bound in B's tree is old all the same.
P lands the notes with one malformed value, as a commit made past the hook does; B's successor repairs it and declares
the shape under `enforce = "new"`, so B is P for as long as the shape stands. An unedited Entry over the cap passes,
one that grows is refused against its size at the baseline, and no defect of a commit long past fails the read."""

from __future__ import annotations

import pytest

from support.capped import names, said
from support.world import configured, local_repo_with
from test_check_bump_ratchet import CONFIG, commit, errors_of, located
from test_check_shape_ratchet_storage import CAP, HEADER, SHAPE, STORAGES, held

DEFECTS = {
    "exclude": ("directory", 'kind = "directory"', 'kind = "directory"\nexclude = 5'),
    "include": ("directory", 'kind = "directory"', 'kind = "directory"\ninclude = 5'),
    "path": ("directory", 'path = "docs/notes"', 'path = ""'),
    "path-absolute": ("directory", 'path = "docs/notes"', 'path = "/etc"'),
    "path-outside": ("directory", 'path = "docs/notes"', 'path = "../x"'),
    "path-no-markdown": ("headings", 'path = "docs/notes.md"', 'path = "docs/notes.txt"'),
    "prefix-missing": ("directory", 'prefix = "NOTE"\n', ""),
    "storage-missing": ("directory", "[registries.notes.storage]", "[registries.notes.stored]"),
    "level-missing": ("headings", "level = 2\n", ""),
    "on": ("headings", 'on = "heading"', 'on = "zz"'),
    "kind-and-rows": ("headings", 'kind = "file"', 'kind = "directory"'),
    "level": ("headings", "level = 2", "level = 9"),
    "syntax": ("headings", 'syntax = "{id} — {title}"', 'syntax = "{zz}"'),
    "column": ("table", 'column = "ID"', "column = 5"),
}
"""Per case, the storage that declares the key, its valid text and the malformed one P holds."""


@pytest.mark.parametrize("key", DEFECTS)
def test_an_old_entry_stays_old_where_the_baseline_declares_its_registry_with_a_defect(world, key):
    storage, valid, malformed = DEFECTS[key]
    declared = HEADER + STORAGES[storage]
    assert declared.count(valid) == 1
    repo = local_repo_with(world, held(storage), declared, name="malformed")
    p = commit(world, repo, {CONFIG: configured(declared.replace(valid, malformed), "")}, "P")
    commit(world, repo, {CONFIG: configured(declared + SHAPE, "")}, "repaired, and the shape on new")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert landed.code == 0, f"no Entry was edited: {landed.out}"
    assert (landed.json()["errors"], landed.json()["baselines"]) == ([], {"notes": p}), landed.out
    commit(world, repo, held(storage, 50), "NOTE-1 grows by 50 bytes")
    grown = world.tessr(repo, "check", "--tree", "default", "--json")
    assert grown.code == 1, grown.out
    error, = grown.json()["errors"]
    assert error["code"] == "E-SHAPE-BYTES" and names(error, CAP) and "baseline" in said(error), error


RECORDS = STORAGES["directory"].replace("docs/notes", "docs/records")


def moved(extra: int = 0) -> dict[str, str]:
    return {rel.replace("docs/notes", "docs/records"): text for rel, text in held("directory", extra).items()}


def test_a_defect_elsewhere_in_the_baseline_s_file_hides_no_storage_moved_since(world):
    """P's defect is in no key that places the notes, so their storage at P is read and each stays old after it moves."""
    notes = HEADER + STORAGES["directory"]
    repo = local_repo_with(world, held("directory"), notes, name="elsewhere")
    commit(world, repo, {CONFIG: configured(notes, "") + "\n[citations]\nexclude = 5\n"}, "P")
    commit(world, repo, {CONFIG: configured(notes + SHAPE, "")}, "repaired, and the shape on new")
    world.git(repo, "mv", "docs/notes", "docs/records")
    commit(world, repo, {CONFIG: configured(HEADER + RECORDS + SHAPE, "")}, "the notes moved")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, errors_of(landed)) == (0, []), landed.out
    commit(world, repo, moved(50), "NOTE-1 grows by 50 bytes")
    grown = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (grown.code, [code for code, _ in located(grown)]) == (1, ["E-SHAPE-BYTES"]), grown.out
    assert "baseline" in said(errors_of(grown)[0]), grown.out


def test_two_registries_each_read_their_own_baseline_s_configuration(world):
    """The notes' baseline places them in `docs/notes`; the logs, put under `"new"` once the notes had moved, have a
    later one, which places the notes in `docs/records`. One check reads both, and every Entry stays old."""
    logs = HEADER[HEADER.index("[registries.notes]"):].replace("notes", "logs").replace("NOTE", "LOG").replace(
        "Notes", "Logs") + STORAGES["directory"].replace("notes", "logs")
    log = {rel.replace("notes", "logs").replace("NOTE", "LOG"): text.replace("NOTE", "LOG")
           for rel, text in held("directory").items()}
    first, then = HEADER + STORAGES["directory"], HEADER + RECORDS
    repo = local_repo_with(world, {**held("directory"), **log}, first + "\n" + logs, name="two")
    p = world.git(repo, "rev-parse", "HEAD").strip()
    commit(world, repo, {CONFIG: configured(first + SHAPE + "\n" + logs, "")}, "the notes' shape on new")
    world.git(repo, "mv", "docs/notes", "docs/records")
    later = commit(world, repo, {CONFIG: configured(then + SHAPE + "\n" + logs, "")}, "the notes moved")
    commit(world, repo, {CONFIG: configured(then + SHAPE + "\n" + logs + SHAPE.replace("notes", "logs"), "")},
           "the logs' shape on new")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert landed.json()["baselines"] == {"logs": later, "notes": p}, landed.out
    assert (landed.code, errors_of(landed)) == (0, []), landed.out
