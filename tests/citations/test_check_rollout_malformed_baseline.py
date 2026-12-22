"""ADR-21.2 where B's configuration declares the Registry with a defect: an Entry bound in B's tree is old all the same.
P lands the notes with one malformed value, as a commit made past the hook does; B's successor repairs it and declares
the shape under `enforce = "new"`, so B is P for as long as the shape stands. An unedited Entry over the cap passes,
one that grows is refused against its size at the baseline, and no defect of a commit long past fails the read."""

from __future__ import annotations

import pytest

from support.capped import names, said
from support.world import configured, local_repo_with
from test_check_bump_ratchet import CONFIG, commit
from test_check_shape_ratchet_storage import CAP, HEADER, SHAPE, STORAGES, held

DEFECTS = {
    "exclude": ("directory", 'kind = "directory"', 'kind = "directory"\nexclude = 5'),
    "include": ("directory", 'kind = "directory"', 'kind = "directory"\ninclude = 5'),
    "path": ("directory", 'path = "docs/notes"', 'path = ""'),
    "level": ("headings", "level = 2", "level = 9"),
    "syntax": ("headings", 'syntax = "{id} — {title}"', 'syntax = "{zz}"'),
    "column": ("table", 'column = "ID"', "column = 5"),
}
"""Per key, the storage that declares it, its valid line and the malformed one P holds."""


@pytest.mark.parametrize("key", DEFECTS)
def test_an_old_entry_stays_old_where_the_baseline_declares_its_registry_with_a_defect(world, key):
    storage, valid, malformed = DEFECTS[key]
    assert STORAGES[storage].count(valid) == 1
    repo = local_repo_with(world, held(storage), HEADER + STORAGES[storage], name="malformed")
    p = commit(world, repo, {CONFIG: configured(HEADER + STORAGES[storage].replace(valid, malformed), "")}, "P")
    commit(world, repo, {CONFIG: configured(HEADER + STORAGES[storage] + SHAPE, "")}, "repaired, and the shape on new")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert landed.code == 0, f"no Entry was edited: {landed.out}"
    assert (landed.json()["errors"], landed.json()["baselines"]) == ([], {"notes": p}), landed.out
    commit(world, repo, held(storage, 50), "NOTE-1 grows by 50 bytes")
    grown = world.tessr(repo, "check", "--tree", "default", "--json")
    assert grown.code == 1, grown.out
    error, = grown.json()["errors"]
    assert error["code"] == "E-SHAPE-BYTES" and names(error, CAP) and "baseline" in said(error), error
