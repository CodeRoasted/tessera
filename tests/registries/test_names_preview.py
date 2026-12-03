"""AC-255: a declaration shows every citation it would make before it binds, and its ledger commit records the count
(UG-12.1, *The preview*; UGD-17).

On the names fixture of AC-252 (`support.names`), `docs/a.md` is staged, so it is tracked and the working tree differs
from `HEAD` by one path: the coordinate stamp a binding records then carries a digest, and is read from a second
producer, `tessr check --tree worktree`, never from the binding's own output. Its mid-sentence `Gate` stands first in
the file, so the preview's order (hyphen compounds and sentence starts first) is not the file's."""

from __future__ import annotations

import json

from support.names import LEDGER_REF, counter, ledger_head, names_fixture
from support.world import write_lf

A = "docs/a.md"
GATE = ("# A\n\n"
        "It passes the Gate here.\n\n"
        "Gate opens the flow.\n\n"
        "The Gate-based design holds.\n\n"
        "Write `Gate` in code.\n")
"""Three citations of "Gate" in prose (lines 3, 5 and 7) and one in a code span (line 9), which is none."""
PREVIEWED = [f"{A}:5:1: Gate opens the flow.", f"{A}:7:5: The Gate-based design holds.",
             f"{A}:3:15: It passes the Gate here."]
"""The sentence start and the hyphen compound, in line order, before the mid-sentence line."""


def staged_prose(world, repo, text: str, path: str = A) -> None:
    write_lf(repo / path, text)
    world.git(repo, "add", path)


def snapshot(world, repo) -> tuple[str, str, str]:
    """What a plan must leave as it is: the ledger head, the index and working tree's status, and the declaring file."""
    return (ledger_head(world, repo), world.git(repo, "status", "--porcelain"),
            (repo / "docs/names.md").read_text(encoding="utf-8"))


def worktree_stamp(world, repo) -> str:
    """The working tree's coordinate stamp (UG-4.3), as `check` prints it, before the ledger heads and the
    configuration its line goes on to name."""
    checked = world.tessr(repo, "check", "--tree", "worktree", "--verbose")
    stamp = next(line for line in checked.out.splitlines() if line.startswith("coordinate: "))
    return stamp.removeprefix("coordinate: ").split("; ")[0]


def listed(out: str) -> list[str]:
    """The citation lines of a preview's text, `<path>:<line>:<column>: <the line>`, in their order."""
    return [line.strip() for line in out.splitlines() if line.strip().startswith("docs/")]


def bind_lines(world, repo) -> list[str]:
    message = world.git(repo, "log", "-1", "--format=%B", LEDGER_REF)
    return [line for line in message.splitlines() if line.startswith("bind ")]


def test_ac255_a_plan_prints_every_citation_compounds_and_sentence_starts_first_and_writes_nothing(world):
    repo = names_fixture(world)
    staged_prose(world, repo, GATE)
    before = snapshot(world, repo)
    plan = world.tessr(repo, "mint", "global", "Gate", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert '"Gate" would make 3 citations in 1 file' in plan.out.splitlines(), plan.out
    assert listed(plan.out) == PREVIEWED, plan.out
    as_json = world.tessr(repo, "mint", "global", "Gate", "--plan", "--json")
    assert as_json.code == 0, as_json.out + as_json.err
    [gate] = as_json.json()["names"]
    assert (gate["name"], gate["citations"], gate["files"], len(gate["lines"])) == ("Gate", 3, 1, 3), as_json.out
    assert snapshot(world, repo) == before, "a plan writes nothing: no ledger commit, no file"
    assert counter(world, repo) == 10


def test_ac255_a_plan_lists_fifty_lines_and_counts_the_rest(world):
    repo = names_fixture(world)
    staged_prose(world, repo, "# A\n\n" + "".join(f"Line {k} passes the Gate here.\n" for k in range(1, 61)))
    plan = world.tessr(repo, "mint", "global", "Gate", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert '"Gate" would make 60 citations in 1 file' in plan.out.splitlines(), plan.out
    assert listed(plan.out) == [f"{A}:{k + 2}:{len(f'Line {k} passes the ') + 1}: Line {k} passes the Gate here."
                                for k in range(1, 51)], plan.out
    assert "and 10 more (--json lists every one)" in [line.strip() for line in plan.out.splitlines()], plan.out
    [gate] = world.tessr(repo, "mint", "global", "Gate", "--plan", "--json").json()["names"]
    assert (gate["citations"], len(gate["lines"])) == (60, 60), json.dumps(gate)


def test_ac255_a_mint_prints_the_counts_and_its_ledger_commit_records_them_at_the_working_trees_stamp(world):
    repo = names_fixture(world)
    staged_prose(world, repo, GATE)
    stamp = worktree_stamp(world, repo)
    assert ", 1 path differs (digest " in stamp, stamp
    minted = world.tessr(repo, "mint", "global", "Gate")
    assert minted.code == 0, minted.out + minted.err
    assert '"Gate" makes 3 citations in 1 file' in minted.out.splitlines(), minted.out
    assert counter(world, repo) == 11
    assert bind_lines(world, repo) == [f'bind "Gate" to GLOBAL-11: 3 citations in 1 file at {stamp}']


def test_ac255_adopting_an_alias_previews_its_citations_and_records_them(world):
    """"Gate" minted and its row committed; then the row gains the alias "Gates", which `docs/c.md` writes twice."""
    repo = names_fixture(world)
    staged_prose(world, repo, GATE)
    minted = world.tessr(repo, "mint", "global", "Gate", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "Gate")
    names = repo / "docs/names.md"
    write_lf(names, names.read_text(encoding="utf-8").replace("| Gate |  |  |\n", "| Gate | Gates |  |\n"))
    staged_prose(world, repo, "# C\n\nThe Gates open.\n\nAll Gates close.\n", "docs/c.md")
    before = snapshot(world, repo)
    plan = world.tessr(repo, "adopt", "docs/names.md#Gate", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert '"Gates" would make 2 citations in 1 file' in plan.out.splitlines() and '"Gate" ' not in plan.out, plan.out
    assert listed(plan.out) == ["docs/c.md:3:5: The Gates open.", "docs/c.md:5:5: All Gates close."], plan.out
    assert snapshot(world, repo) == before, "a plan writes nothing: no ledger commit, no file"
    stamp = worktree_stamp(world, repo)
    adopted = world.tessr(repo, "adopt", "docs/names.md#Gate")
    assert adopted.code == 0, adopted.out + adopted.err
    assert counter(world, repo) == 11, "the alias binds to the entry of Gate, no new number"
    assert bind_lines(world, repo) == [f'bind "Gates" to GLOBAL-11: 2 citations in 1 file at {stamp}']
