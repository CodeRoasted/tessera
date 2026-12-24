"""The way out `E-ALLOC-LANDED` prints to a validation, followed as printed (ADR-2.2, ADR-26.2.24.7). Every remote is a
local bare repository.

NOTE-5 landed by hand on `main`, in `NOTE-5-x.md`, above the Ledger's counter. On a branch that drafts, the file is renamed
`NOTE-5-y.md` and edited, and its adoption is drafted: the number is claimed for the file that landed, under its first
name, and the branch's file is then that Entry's.

Red until the refusal is repaired: what it prints is a circle. The claim is `tessr adopt docs/notes --plan`, whose own
`next:` is `tessr adopt docs/notes`. On a branch that drafts, that one drafts the adoption again, which changes nothing,
and `tessr draft stop` prints the same refusal with the same claim.

This line leads out, run whole by one shell:

    git switch main && tessr adopt docs/notes/NOTE-5-x.md && git switch work && tessr relink NOTE-5 docs/notes/NOTE-5-y.md && tessr draft stop --plan

Its three conditions: `main` stands at `origin/main`; the working tree holds no change; the clone has no commit hook, the
one case it was run in. The `draft` line of the first adoption stays in `.tessera/moves` after the validation."""

from __future__ import annotations

from pathlib import Path

from support.ledgerlanded import land, write_lf
from support.view import ok
from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{PREFIX}-{n}-{title}.md"
"""
LANDED, RENAMED = "docs/notes/NOTE-5-x.md", "docs/notes/NOTE-5-y.md"
CLAIM = "; if it is a record written by hand, claim it: "


def pasted(world, repo: Path, line: str):
    """`line` run whole by one POSIX shell, `tessr` on its PATH as this build."""
    shim = world.root / "printed-bin"
    command_shim(shim, "tessr", TESSR_SHIM)
    return run_bounded([git_shell("sh"), "-c", line], cwd=repo, env={**world.env, "PATH": path_first(shim, world.env["PATH"])},
                       capture_output=True, encoding="utf-8")


def test_the_claim_a_refused_validation_prints_binds_the_number_to_the_branch_s_document(world):
    # refs: ADR-2.2, ADR-26.2.24
    remote = world.seeded_remote(REGISTRIES, {"docs/notes/NOTE-1-first.md": "# NOTE-1 — First\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    land(world, a, "NOTE-5 by hand", {LANDED: "# NOTE-5 — X\n\nThe body.\n"})
    world.git(a, "switch", "-qc", "work")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "draft every act")
    world.git(a, "mv", LANDED, RENAMED)
    write_lf(a / RENAMED, "# NOTE-5 — X\n\nThe body, edited.\n")
    ok(world.tessr(a, "adopt", RENAMED), "the drafted adoption")
    world.commit_all(a, "NOTE-5 renamed, edited and its adoption drafted")
    refused = world.tessr(a, "draft", "stop")
    assert refused.code == 1 and "error[E-ALLOC-LANDED]" in refused.err and CLAIM in refused.err, refused.out + refused.err
    line = refused.err.rstrip("\n").split(CLAIM, 1)[1]
    ran = pasted(world, a, line)
    said = f"$ {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}"
    assert ran.returncode == 0, said
    assert world.git(a, "branch", "--show-current") == "work", f"it ends on another branch: {said}"
    assert "\n5\tactive\t" in f"\n{world.ledger_file(remote, 'refs/tessera/alloc/notes', 'entries')}", \
        f"NOTE-5 is not claimed: {said}"
    bound = world.tessr(a, "resolve", "NOTE-5", "--json")
    assert bound.code == 0 and bound.json()["path"] == RENAMED, f"NOTE-5 is not the branch's document: {said}{bound.out}"
    assert (a / RENAMED).read_text("utf-8") == "# NOTE-5 — X\n\nThe body, edited.\n"
    ok(world.tessr(a, "draft", "stop"), "the validation run again")
    ok(world.tessr(a, "check"), "check")
