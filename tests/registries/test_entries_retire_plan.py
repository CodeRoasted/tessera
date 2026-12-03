"""AC-373 (ADR-26.2.24.2, ADR-26.2.24.3, RUL-167.2, RUL-167.4): `retire --plan` previews every form of retirement and
moves no ref, its help says so, and `E-RETIRE-STATE` of an entry the working tree's moves file relinks names both routes
as commands that run, the retirement repeated as typed."""

from __future__ import annotations

from pathlib import Path

from support.paste import paste_defects, printed_nexts
from support.view import ok
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "retire"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
LEXICON = "# Names\n\n| Name | Meaning |\n|---|---|\n"
ROUTES = ("to retire it now, delete that line of .tessera/moves, then run again: tessr retire DEC-3 --reason obsolete "
          "--force; to keep the move, land the line on main, then record it and retire it: tessr sync && tessr retire "
          "DEC-3 --reason obsolete --force")
"""E-RETIRE-STATE's `next:` for `tessr retire DEC-3 --reason obsolete --force` (AC-373): both routes, the command
repeated as typed, the reason written bare as UG-20.1 writes an operand."""


def fixture(world) -> tuple[Path, Path, str]:
    """AC-373's fixture: a remote whose `main` binds DEC-3 and DEC-7 and declares a Global registry binding the name
    `Ledger`; a clone of it. Returns the remote, the clone and the global entry's id."""
    files = {f"docs/adr/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\nBody.\n" for n in (3, 7)}
    remote = world.seeded_remote(REGISTRIES, {**files, "docs/lexicon.md": LEXICON})
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    minted = ok(world.tessr(clone, "mint", "lexicon", "Ledger", "--json"), "mint Ledger").json()
    world.commit_all(clone, "Ledger")
    world.git(clone, "push", "-q", "origin", "main")
    return remote, clone, minted["id"]


def every_ref(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")


def unchanged(world, clone: Path) -> tuple[str, str, bytes]:
    return every_ref(world, clone), world.git(clone, "status", "--porcelain=v1", "--untracked-files=all"), \
        (clone / ".git/index").read_bytes()


def test_ac373_every_form_of_retirement_has_a_plan_that_moves_nothing(world):
    """Another clone moved `main` and the `adr` Ledger since this clone fetched: each plan reads the remote and moves
    no ref of the clone, and writes no FETCH_HEAD (ADR-26.2.24.3)."""
    remote, clone, term = fixture(world)
    other = world.clone(remote, "other")
    ok(world.tessr(other, "mint", "adr", "Other"), "mint in another clone")
    world.commit_all(other, "another decision")
    world.git(other, "push", "-q", "origin", "main")
    (clone / ".git/FETCH_HEAD").unlink(missing_ok=True)
    for argv in (("retire", "DEC-3", "--by", "DEC-7", "--plan"), ("retire", "--name", "Ledger", "--by", "Journal", "--plan"),
                 ("retire", term, "--release", "--force", "--plan")):
        if "--release" in argv:
            write_lf(clone / "docs/lexicon.md", LEXICON)
        before, remote_refs = unchanged(world, clone), every_ref(world, remote)
        planned = world.tessr(clone, *argv)
        assert planned.code == 0 and "would " in planned.out.splitlines()[0], (argv, planned.out, planned.err)
        assert unchanged(world, clone) == before and every_ref(world, remote) == remote_refs, argv
        assert not (clone / ".git/FETCH_HEAD").exists(), f"{argv} wrote FETCH_HEAD"


def test_ac373_the_help_of_plan_names_no_condition(world):
    helped = world.tessr(world.root, "retire", "--now", "-h").out
    plan = next(line for line in helped.splitlines() if line.strip().startswith("--plan"))
    assert plan.split("--plan", 1)[1].strip() == "print what it would record, write nothing", helped
    assert "with --name or --release" not in helped, helped


def relinked(world) -> tuple[Path, Path]:
    """AC-373's fixture with a line of `.tessera/moves` in the working tree relinking DEC-3 to another file."""
    remote, clone, _ = fixture(world)
    world.git(clone, "rm", "-q", "docs/adr/DEC-3.md")
    write_lf(clone / "docs/adr/DEC-3-renamed.md", "# DEC-3 — Decision 3, rewritten\n\nAnother text whole.\n")
    ok(world.tessr(clone, "relink", "DEC-3", "docs/adr/DEC-3-renamed.md"), "relink")
    return remote, clone


def test_ac373_the_relink_line_is_judged_after_every_refusal_that_decides_the_retirement(world):
    _, clone = relinked(world)
    bare = world.tessr(clone, "retire", "DEC-3", "--reason", "obsolete")
    assert bare.code == 1 and bare.err.startswith("tessr: error[E-RETIRE-BOUND]: DEC-3: "), bare.err
    assert "E-RETIRE-STATE" not in bare.err, bare.err
    forced = world.tessr(clone, "retire", "DEC-3", "--reason", "obsolete", "--force")
    assert forced.code == 1 and forced.err.startswith("tessr: error[E-RETIRE-STATE]: DEC-3: "), forced.err
    (printed,) = printed_nexts(forced.err)
    assert printed == ROUTES, printed
    assert paste_defects(printed) == [] and "land it first" not in printed, printed


def test_ac373_the_plan_prints_what_it_would_record_then_the_relink_refusal(world):
    _, clone = relinked(world)
    before = unchanged(world, clone)
    planned = world.tessr(clone, "retire", "DEC-3", "--reason", "obsolete", "--force", "--plan")
    assert planned.code == 1 and planned.out.splitlines()[0].startswith("would retire DEC-3"), planned.out
    assert planned.err.startswith("tessr: error[E-RETIRE-STATE]: DEC-3: "), planned.err
    assert printed_nexts(planned.err) == [ROUTES.replace("--force", "--force --plan")], planned.err
    assert unchanged(world, clone) == before


def test_ac373_the_first_route_runs_as_printed(world):
    _, clone = relinked(world)
    moves = (clone / ".tessera/moves").read_text("utf-8")
    write_lf(clone / ".tessera/moves", "".join(line for line in moves.splitlines(keepends=True)
                                               if not line.startswith("relink\tDEC-3\t")))
    retired = world.tessr(clone, "retire", "--now", "DEC-3", "--reason", "obsolete", "--force")
    assert retired.code == 0, retired.out + retired.err


def test_ac373_the_second_route_runs_as_printed(world):
    _, clone = relinked(world)
    world.commit_all(clone, "move DEC-3")
    world.git(clone, "push", "-q", "origin", "main")
    for argv in (("sync",), ("retire", "--now", "DEC-3", "--reason", "obsolete", "--force")):
        result = world.tessr(clone, *argv)
        assert result.code == 0, (argv, result.out, result.err)


def test_ac373_a_release_plan_with_the_row_declared_prints_the_plan_then_the_release_refusal(world):
    _, clone, term = fixture(world)
    planned = world.tessr(clone, "retire", term, "--release", "--force", "--plan")
    assert planned.code == 1 and "would " in planned.out.splitlines()[0], planned.out + planned.err
    assert planned.err.startswith("tessr: error[E-RETIRE-RELEASE]: lexicon#Ledger: "), planned.err
    write_lf(clone / "docs/lexicon.md", LEXICON)
    cleared = world.tessr(clone, "retire", term, "--release", "--force", "--plan")
    assert cleared.code == 0 and cleared.out == planned.out, (cleared.out, planned.out)
