"""What an act tells of the files it wrote, staged, left or would change: each name on the line that tells it, whatever it
holds, since the lines of an answer are Tessera's own (ADR-26.2.24.14)."""

from __future__ import annotations

import sys

import pytest

from support.rewritten import REGISTRIES
from support.strangers import MARK, unprinted
from support.world import World, local_repo_with, run_bounded, write_lf
from tessr.foundation.errors import shown_answer

NAME, SHOWN = f"a\n{MARK} b.md", f"a\\n{MARK} b.md"
LISTED = "# DEC-1 \u2014 First\n\n- Alpha.\n- Beta.\n"


def committed(world: World, repo) -> None:
    world.git(repo, "add", "-A")
    world.git(repo, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "work")


def moved_section(world: World):
    """That file cites a section that another commit moved."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": LISTED, NAME: "# Notes\n\nSee DEC-1.1.\n"}, REGISTRIES, adopt=("docs/dec",))
    write_lf(repo / "docs/dec/DEC-1.md", LISTED.replace("- Alpha.", "- New.\n- Alpha."))
    committed(world, repo)
    return repo


def cited_draft(world: World):
    """That file cites the Provisional id of a document of this branch."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": LISTED}, REGISTRIES, adopt=("docs/dec",))
    minted = world.tessr(repo, "mint", "dec", "New", "--provisional")
    assert minted.code == 0, minted
    write_lf(repo / NAME, f"# Notes\n\nSee {minted.out.split(chr(9))[0]}.\n")
    committed(world, repo)
    return repo


def linked(world: World):
    """That file links into the folder of a Registry, and two of such a name stand there, one that git does not track."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": LISTED, NAME: "# Notes\n\nSee [one](docs/dec/DEC-1.md) and docs/dec/DEC-1.md.\n",
                                   f"docs/dec/img/{NAME}": "An image.\n"}, REGISTRIES, adopt=("docs/dec",))
    write_lf(repo / f"docs/dec/img/c {NAME}", "Another.\n")
    return repo


MOVE = ("registry", "move", "dec", "--path", "docs/new")


@pytest.mark.skipif(sys.platform != "linux", reason="a file of such a name")
@pytest.mark.parametrize("build, argv", [
    (moved_section, ("fix", "--plan")), (moved_section, ("fix",)), (cited_draft, ("sync", "--plan")), (cited_draft, ("sync",)),
    (linked, (*MOVE, "--plan")), (linked, MOVE),
], ids=["fix-plan", "fix", "sync-plan", "sync", "move-plan", "move"])
def test_an_act_tells_each_file_on_one_line_whatever_its_name_holds(world, build, argv):
    # refs: ADR-26.2.24.14, AC-draft-f3c4e1-1
    done = run_bounded(["tessr", *argv], cwd=build(world), env=world.env, capture_output=True)
    lines = (done.stdout + done.stderr).decode("utf-8").split("\n")
    assert any(SHOWN in line for line in lines), lines
    assert not [line for line in lines if line.startswith(MARK)] and not unprinted(done.stdout + done.stderr), lines


def test_a_field_of_an_answer_that_nobody_listed_is_told_on_one_line():
    # refs: ADR-26.2.24.14
    """The default, so that a field that a later answer adds is on the safe side: a text of several lines is what is listed."""
    raw, told = f"a\n{MARK}\tb\x1b", f"a\\n{MARK}\\tb\\x1b"
    answer = {"a field of tomorrow": raw, "several": [raw, (raw,)], "within": {"another": raw, "more": [{"a third": raw}]}, raw: 1}
    assert shown_answer(answer) == {"a field of tomorrow": told, "several": [told, (told,)],
                                    "within": {"another": told, "more": [{"a third": told}]}, told: 1}


def test_the_diff_of_an_answer_keeps_its_lines():
    # refs: ADR-26.2.24.14
    diff = "--- a/x.md\n+++ b/x.md\n@@ -1 +1 @@\n-a\tb\n+a\tc\n"
    assert shown_answer({"diff": diff}) == {"diff": diff}
