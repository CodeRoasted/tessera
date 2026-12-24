"""The worlds a reset that releases a number leaves (UGD-18 item 7, AC-273): the reset tests read
the released row and the plan's steps there, the released-documents tests the adoption and renumber that follow.

Every world is two clones of a local bare remote: the remote's Ledger is rewound, so that both clones grant one
number, then put back, and clone B applies the reset that joins both histories. No clock, no network, no randomness:
each world is a function of the commands it runs."""

from __future__ import annotations

import hashlib
from pathlib import Path

from support.world import write_lf

REF = "refs/tessera/alloc/adr"
REGISTRIES = """\
schema = 15

[project]
name = "released"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}-{title}.md"
"""
STATED = "docs/adr/DEC-2-cache.md"
DECISION = "\n## Decision\n\nWe cache.\n"

TASKS_REF = "refs/tessera/alloc/tasks"
TASKS = """\
schema = 15

[project]
name = "released-rows"

[registries.tasks]
prefix = "TSK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"
"""
HEADING_ROWS = '\n[registries.tasks.rows]\non = "heading"\nlevel = 2\n'
TABLE_ROWS = '\n[registries.tasks.rows]\non = "table"\ncolumn = "ID"\nkey = "id"\ntitle_column = "Title"\n'
HEADING_FILE = "# Tasks\n"
TABLE_FILE = "# Tasks\n\n| ID | Title |\n|---|---|\n"


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return result


def errors(result) -> list[dict]:
    error = result.error()
    return error if isinstance(error, list) else [error]


def released_row_of(world, remote: Path, ref: str, number: int) -> list[str]:
    """The fields after the number of row `number` of the remote's Ledger `ref`: state, locator, blob."""
    return next(line.split("\t") for line in world.git(remote, "cat-file", "-p", f"{ref}:entries").splitlines()
                if line.startswith(f"{number}\t"))[1:4]


def blob_id(data: bytes) -> str:
    """The git blob id of `data` (SHA-1 object format, no filter): what `git hash-object` prints."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def released_twice(world, moved: str | None = None) -> tuple[Path, Path, dict, str, str]:
    """The remote, clone B after the reset that released `DEC-2` as granted twice, the plan B applied as JSON and as
    text, and the blob A's Ledger recorded for DEC-2 at its grant.

    Clone A mints `DEC-1` and `DEC-2`, `docs/adr/DEC-2-cache.md`, then fills the minted skeleton with a section
    `## Decision` and commits it, so that the section exists only in the document as the default branch holds it,
    never in the blob the Ledger recorded at the grant; with `moved`, A then renames the file there by `git mv`, in a
    commit of its own. The remote's Ledger is rewound to `DEC-1`, B mints its own `DEC-2` on it, and the Ledger is put
    back on A's history; A's main lands, B pulls it and applies the reset that joins both."""
    remote = world.seeded_remote(REGISTRIES)
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(a, "mint", "adr", "Base"), "mint in A")
    rewound = world.remote_refs(remote)[REF]
    assert ok(world.tessr(a, "mint", "adr", "Cache", "--json"), "mint in A").json()["id"] == "DEC-2"
    ahead = world.remote_refs(remote)[REF]
    recorded = released_row_of(world, remote, REF, 2)[2]
    minted = (a / STATED).read_text("utf-8")
    assert "## Decision" not in minted, minted
    write_lf(a / STATED, minted + DECISION)
    world.commit_all(a, "DEC-1 and DEC-2")
    if moved is not None:
        world.git(a, "mv", STATED, moved)
        world.commit_all(a, "move DEC-2's document")
    world.git(remote, "update-ref", REF, rewound)
    assert ok(world.tessr(b, "mint", "adr", "Other", "--json"), "mint in B").json()["id"] == "DEC-2"
    (b / "docs/adr/DEC-2-other.md").unlink()
    world.git(remote, "update-ref", REF, ahead)
    world.git(a, "push", "-q", "origin", "main")  # landed after B's grant: a landed DEC-2 is given to nobody
    world.git(b, "pull", "-q", "origin", "main")
    plan = ok(world.tessr(b, "ledger", "reset", "adr", "--plan", "--json"), "reset --plan").json()
    assert [(item["id"], item["reason"]) for item in plan["released"]] == [
        ("DEC-2", "granted twice before this reset")], plan["released"]
    text = ok(world.tessr(b, "ledger", "reset", "adr", "--plan"), "reset --plan").out
    ok(world.tessr(b, "ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"]), "reset apply")
    return remote, b, plan, text, recorded


def released_unheld(world) -> tuple[Path, Path, str]:
    """The remote, clone B after the reset that released `DEC-2` as granted twice, and the blob A's Ledger recorded
    for it: A minted DEC-2 and never committed it, so the default branch holds no file of it at the reset and B lacks
    the recorded blob's object."""
    remote = world.seeded_remote(REGISTRIES)
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(a, "mint", "adr", "Base"), "mint in A")
    world.commit_all(a, "DEC-1")
    world.git(a, "push", "-q", "origin", "main")
    rewound = world.remote_refs(remote)[REF]
    ok(world.tessr(a, "mint", "adr", "Cache"), "mint in A")
    ahead = world.remote_refs(remote)[REF]
    recorded = released_row_of(world, remote, REF, 2)[2]
    world.git(remote, "update-ref", REF, rewound)
    world.git(b, "pull", "-q", "origin", "main")
    ok(world.tessr(b, "mint", "adr", "Other"), "mint in B")
    (b / "docs/adr/DEC-2-other.md").unlink()
    world.git(remote, "update-ref", REF, ahead)
    plan = ok(world.tessr(b, "ledger", "reset", "adr", "--plan", "--json"), "reset --plan").json()
    ok(world.tessr(b, "ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"]), "reset apply")
    assert world.git(b, "cat-file", "-t", recorded, check=False) != "blob", "B must lack the released blob's object"
    return remote, b, recorded


def released_row(world, slug: bool, table: bool = False) -> tuple[Path, Path, dict, str]:
    """The remote, clone B after a reset of the File registry `tasks` that released TSK-2 as granted twice, its last
    document A's row, the plan B applied as JSON, and the bytes of A's row as the default branch held it at the reset.

    With `table`, the rows are table rows keyed by id (`| TSK-2 | Ship |`), else level-2 heading rows. With `slug`, A's
    row (`## Ship it`, `| Ship it | |`) is adopted under its key `ship-it` and B mints its TSK-2; else A mints
    `TSK-2 Ship` and B adopts its row `other`. A heading row of A then gains a `### Notes` section; B's main is A's."""
    registries = TASKS + (TABLE_ROWS if table else HEADING_ROWS)
    remote = world.seeded_remote(registries, extra={"docs/tasks.md": TABLE_FILE if table else HEADING_FILE})
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    tasks_a, tasks_b = a / "docs/tasks.md", b / "docs/tasks.md"
    ok(world.tessr(a, "mint", "tasks", "One"), "mint in A")
    world.commit_all(a, "TSK-1")
    world.git(a, "push", "-q", "origin", "main")
    rewound = world.remote_refs(remote)[TASKS_REF]
    if slug:
        write_lf(tasks_a, tasks_a.read_text("utf-8") + ("| Ship it | |\n" if table else "\n## Ship it\n\nShip.\n"))
        ok(world.tessr(a, "adopt", "docs/tasks.md"), "adopt in A")
    else:
        ok(world.tessr(a, "mint", "tasks", "Ship"), "mint in A")
    if not table:
        write_lf(tasks_a, tasks_a.read_text("utf-8") + "\n### Notes\n\nSoon.\n")
    world.commit_all(a, "TSK-2")
    ahead = world.remote_refs(remote)[TASKS_REF]
    text = tasks_a.read_text("utf-8")
    first = "| Ship it |" if slug and table else "| TSK-2 |" if table else "## Ship it" if slug else "## TSK-2 — Ship"
    row = text[text.index(first):]
    if table:
        row = row[:row.index("\n") + 1]
    world.git(remote, "update-ref", TASKS_REF, rewound)
    world.git(b, "pull", "-q", "origin", "main")
    if slug:
        ok(world.tessr(b, "mint", "tasks", "Other"), "mint in B")
    else:
        write_lf(tasks_b, tasks_b.read_text("utf-8") + ("| Other | |\n" if table else "\n## Other\n\nOther.\n"))
        ok(world.tessr(b, "adopt", "docs/tasks.md"), "adopt in B")
    world.git(b, "checkout", "-q", "docs/tasks.md")
    world.git(a, "push", "-q", "origin", "main")  # landed after B's grant: a landed TSK-2 is given to nobody
    world.git(b, "pull", "-q", "origin", "main")
    world.git(remote, "update-ref", TASKS_REF, ahead)
    plan = ok(world.tessr(b, "ledger", "reset", "tasks", "--plan", "--json"), "reset --plan").json()
    assert [(item["id"], item["reason"]) for item in plan["released"]] == [("TSK-2", "granted twice before this reset")]
    ok(world.tessr(b, "ledger", "reset", "tasks", "--confirm", "tasks", "--digest", plan["digest"]), "reset apply")
    return remote, b, plan, row
