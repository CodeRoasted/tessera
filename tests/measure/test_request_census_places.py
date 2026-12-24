"""What the rule on a number and its document costs in git processes (ADR-5.2): none where no title is suspect, three at
most on a branch behind a `main` that changed titles, six at most anywhere."""

from __future__ import annotations

import json
import sys

import pytest

from support.coins import KINDS, Clone, Coins
from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "request_census.py"
TWENTY = [(number, f"Title {number}", f"The text of {number}.") for number in range(1, 21)]
CHECKS = ("check-staged-warm", "check-worktree-warm")
BEFORE = {"table": (21, 17), "heading": (21, 17), "file": (22, 17)}
"""The git processes of a warm `check` of the staged tree and of the working tree, in the build before the rule, `main` at
ebadb1df, on each tree below that holds no title of the branch's own; one that the branch committed costs the staged
tree one more (`OWN_TITLE`)."""
OWN_TITLE = (1, 0)


def counted(clone: Clone) -> tuple[int, ...]:
    """The git processes of each of `CHECKS` on the clone as it stands, served the third time by one `Service`."""
    out = clone.world.root / f"census-{len(list(clone.world.root.glob('census-*.answers.json')))}"
    ran = run_bounded([sys.executable, str(SCRIPT), str(clone.repo), "--src", str(SRC), "--out", str(out),
                       "--address", "COIN-5"], cwd=clone.world.root, env=clone.world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    found = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    return tuple(sum(found[key]["by_subcommand"].values()) for key in CHECKS)


def over(counts: dict[str, tuple[int, ...]], kind: str, more: int, beside: tuple[int, ...] = (0, 0)) -> dict[str, tuple]:
    """Each tree that costs over `more` processes above the build before."""
    bound = tuple(before + own + more for before, own in zip(BEFORE[kind], beside, strict=True))
    return {name: (found, bound) for name, found in counts.items()
            if any(now > most for now, most in zip(found, bound, strict=True))}


@pytest.mark.reads_repository
@pytest.mark.parametrize("kind", KINDS)
def test_a_check_starts_no_git_process_more_where_no_title_changed(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind, rows=TWENTY).b
    b.branch("work")
    counts = {"nothing": counted(b)}
    b.write("beside.md", "# Beside\n")
    b.stage()
    counts["a file beside"] = counted(b)
    b.put(5, "Title 5", "Its text, edited.")
    b.stage()
    counts["a body"] = counted(b)
    assert over(counts, kind, 0) == {}, counts


@pytest.mark.reads_repository
@pytest.mark.parametrize("kind", KINDS)
def test_a_branch_behind_a_main_that_changed_titles_starts_three_more_at_most(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind, rows=TWENTY).b
    b.branch("work")
    for number in range(13):
        b.write("beside.md", f"# Beside, {number}\n")
        b.save()
    counts = {}
    for name, numbers in (("one behind", [5]), ("ten behind", range(6, 16))):
        b.on_main(lambda numbers=numbers: b.holds([(number, "New " + title if number in numbers else title, body)
                                                   for number, title, body in b.rows()]))
        assert b.verdict() == ([], []), "the premise: the branch passes, and nothing is told"
        counts[name] = counted(b)
    assert over(counts, kind, 3) == {}, counts


@pytest.mark.reads_repository
@pytest.mark.parametrize("kind", KINDS)
def test_a_check_that_names_or_tells_a_document_starts_six_more_at_most(world, kind):
    # refs: ADR-5.2
    b = Coins(world, kind, rows=TWENTY).b
    b.branch("work")
    b.did(5, "Another title", "The text of 5.")
    counts = {"one landed, retitled": counted(b)}
    b.on_main(lambda: b.drop(7))
    b.merge("origin/main", [row for row in b.rows() if row[0] != 7])
    b.did(7, "A second document", "Not the text of 7.")
    counts["one written where main deleted"] = counted(b)
    assert over(counts, kind, 6, OWN_TITLE) == {}, counts
