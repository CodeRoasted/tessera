"""AC-273, what a reset that releases a number granted twice records and plans for that number's documents (UG-18.2,
UGD-18 item 7): the released row's blob is the document as the default branch held it at the reset, at the row's last
locator, at the path git proves the document moved to, else the blob the row recorded last; a File registry's is its
row's bytes there. Item 7 lists, for every released row's document of every history, a file whose name states the
released number, a row whose key states it, and each line citing it. The worlds are tests/support/released.py's."""

from __future__ import annotations

from support.released import (REF, STATED, TASKS, TASKS_REF, blob_id, ok, released_row, released_row_of,
                              released_twice, released_unheld)
from support.world import write_lf

MOVED = "docs/adr/cache.md"


def test_the_released_blob_is_the_document_at_its_last_locator_as_the_default_branch_held_it(world):
    remote, b, _, _, recorded = released_twice(world)
    assert released_row_of(world, remote, REF, 2) == [
        "released", "DEC-2-cache.md", world.git(b, "rev-parse", f"HEAD:{STATED}")], "never the minted skeleton"
    assert world.git(b, "rev-parse", f"HEAD:{STATED}") != recorded, "the fixture must tell the two blobs apart"


def test_the_released_blob_is_the_document_at_the_path_git_proves_it_moved_to(world):
    remote, b, _, _, recorded = released_twice(world, moved=MOVED)
    assert not (b / STATED).exists()
    assert released_row_of(world, remote, REF, 2) == [
        "released", "DEC-2-cache.md", world.git(b, "rev-parse", f"HEAD:{MOVED}")], "the moved file's blob"
    assert world.git(b, "rev-parse", f"HEAD:{MOVED}") != recorded, "the fixture must tell the two blobs apart"


def test_the_released_blob_falls_back_to_the_blob_recorded_last_when_the_default_branch_holds_no_document(world):
    remote, _, recorded = released_unheld(world)
    assert released_row_of(world, remote, REF, 2) == ["released", "DEC-2-cache.md", recorded]


def test_a_file_registrys_released_blob_is_its_rows_bytes_as_the_default_branch_held_them(world):
    """The heading row runs from `## TSK-2 — Ship` through its `### Notes` section: the blob is that range's id,
    neither the minted heading alone the Ledger recorded at the grant nor the whole file."""
    remote, b, _, row = released_row(world, slug=False)
    assert row.startswith("## TSK-2 — Ship\n") and row.endswith("### Notes\n\nSoon.\n"), row
    assert released_row_of(world, remote, TASKS_REF, 2) == ["released", "#TSK-2", blob_id(row.encode("utf-8"))]
    assert blob_id((b / "docs/tasks.md").read_bytes()) != blob_id(row.encode("utf-8"))


def test_the_reset_plan_names_the_step_of_each_document_of_a_released_number(world):
    """Both histories' documents of DEC-2 state it in their names, and A's, on the default branch, cites it in its
    title heading."""
    _, _, plan, text, _ = released_twice(world)
    assert plan["steps"] == [
        {"path": STATED, "rename": f"git mv {STATED} <a name stating no number>"},
        {"path": STATED, "line": 1, "cites": "DEC-2"},
        {"path": "docs/adr/DEC-2-other.md", "rename": "git mv docs/adr/DEC-2-other.md <a name stating no number>"},
    ], plan["steps"]
    assert f"\nstep: git mv {STATED} <a name stating no number>\nstep: {STATED}:1: rewrite DEC-2 or remove it\n" in text, \
        text


def test_the_reset_plan_reads_a_moved_documents_lines_at_the_path_git_proves(world):
    """A's document, renamed `docs/adr/cache.md` on the default branch, states no number in its name: no rename step,
    and its title heading's citation is read at the path it moved to."""
    _, _, plan, _, _ = released_twice(world, moved=MOVED)
    assert plan["steps"] == [
        {"path": "docs/adr/DEC-2-other.md", "rename": "git mv docs/adr/DEC-2-other.md <a name stating no number>"},
        {"path": MOVED, "line": 1, "cites": "DEC-2"},
    ], plan["steps"]


def test_the_reset_plan_names_a_new_key_for_a_released_row_of_a_file_registry(world):
    """A File registry's rows are not skipped: A adopts a row keyed `ship`, granted TSK-2; B mints `## TSK-2 — Other`
    on the rewound Ledger and lands it on main; the row whose key states TSK-2 is told to change its key, its heading
    line citing TSK-2."""
    remote = world.seeded_remote(TASKS + '\n[registries.tasks.rows]\non = "heading"\nlevel = 2\n',
                                 extra={"docs/tasks.md": "# Tasks\n"})
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(a, "mint", "tasks", "One"), "mint in A")
    world.commit_all(a, "TSK-1")
    world.git(a, "push", "-q", "origin", "main")
    rewound = world.remote_refs(remote)[TASKS_REF]
    write_lf(a / "docs/tasks.md", (a / "docs/tasks.md").read_text("utf-8") + "\n## Ship\n\nShip it.\n")
    ok(world.tessr(a, "adopt", "docs/tasks.md"), "adopt in A")
    ahead = world.remote_refs(remote)[TASKS_REF]
    world.git(remote, "update-ref", TASKS_REF, rewound)
    world.git(b, "pull", "-q", "origin", "main")
    assert ok(world.tessr(b, "mint", "tasks", "Other", "--json"), "mint in B").json()["id"] == "TSK-2"
    world.commit_all(b, "TSK-2")
    world.git(b, "push", "-q", "origin", "main")
    world.git(remote, "update-ref", TASKS_REF, ahead)
    line = (b / "docs/tasks.md").read_text("utf-8").splitlines().index("## TSK-2 — Other") + 1
    plan = ok(world.tessr(b, "ledger", "reset", "tasks", "--plan", "--json"), "reset --plan").json()
    assert [(item["id"], item["reason"]) for item in plan["released"]] == [("TSK-2", "granted twice before this reset")]
    assert plan["steps"] == [{"path": "docs/tasks.md", "line": line, "rekey": "TSK-2"},
                             {"path": "docs/tasks.md", "line": line, "cites": "TSK-2"}], plan["steps"]
    text = ok(world.tessr(b, "ledger", "reset", "tasks", "--plan"), "reset --plan").out
    assert (f"\nstep: docs/tasks.md:{line}: change the row's key so it states no released number, then adopt the row "
            f"under its new key\nstep: docs/tasks.md:{line}: rewrite TSK-2 or remove it\n") in text, text


def test_a_released_heading_row_slug_keyed_needs_no_step(world):
    """`## Ship it`, keyed `ship-it`, states no number in its key and cites none: item 7 lists nothing for it."""
    _, _, plan, _ = released_row(world, slug=True)
    assert plan["steps"] == [], plan["steps"]


def test_a_released_table_row_keyed_by_its_id_is_told_to_change_its_key_and_its_blob_is_its_line(world):
    """UG-12.1 table rows keyed by id: A's `| TSK-2 | Ship |`, on the default branch, is released; its key cell states
    TSK-2 and cites it on the row's one line, and the released blob is that line's id."""
    remote, b, plan, row = released_row(world, slug=False, table=True)
    assert row == "| TSK-2 | Ship |\n", row
    line = (b / "docs/tasks.md").read_text("utf-8").splitlines().index(row.rstrip("\n")) + 1
    assert plan["steps"] == [{"path": "docs/tasks.md", "line": line, "rekey": "TSK-2"},
                             {"path": "docs/tasks.md", "line": line, "cites": "TSK-2"}], plan["steps"]
    assert released_row_of(world, remote, TASKS_REF, 2) == ["released", "#TSK-2", blob_id(row.encode("utf-8"))]


def test_a_released_table_row_keyed_by_slug_needs_no_step_and_its_blob_is_its_line(world):
    remote, _, plan, row = released_row(world, slug=True, table=True)
    assert (row, plan["steps"]) == ("| Ship it | |\n", []), (row, plan["steps"])
    assert released_row_of(world, remote, TASKS_REF, 2) == ["released", "#ship-it", blob_id(row.encode("utf-8"))]
