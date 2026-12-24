"""One verdict on a Citation, however git brought the work (ADR-6.2, AC-draft-0b0003-1), over random histories
(support/replayed.py): the rewritten work told its old tip, and git's own merge of it. What the contract states as a
difference has a test of its own in test_check_was.py. A pull request replays a few seeds, the slow part many."""

from __future__ import annotations

import random
from collections import Counter

import pytest

from support.replayed import FILES, ROWS, Cite, held, play, rows
from support.rewritten import Desk, desk

QUICK, MANY = range(0, 6), range(1000, 1150)
SEEDS = [pytest.param(QUICK, id="quick"), pytest.param(MANY, id="many", marks=pytest.mark.slow)]


def assert_judged_as_the_merge(here: Desk, seeds: range, base: str) -> Counter:
    """And what the merge finds is what git's merge did to each item, read from its tree. One case is left out: a branch
    that changed a list, and so repaired its own rows alike, where git's blame can give a repaired row to the commit of
    another with its bytes. The merge can then pass a wrong row, and the told check passes it alike (seed 1014)."""
    seen = Counter()
    for seed in seeds:
        landed = play(here, seed, base)
        if landed is None:
            seen["skipped"] += 1
            continue
        merge = here.verdict("--tree", landed.merge)
        told = here.verdict("--tree", landed.tip, "--was", landed.old)
        assert [found[:3] for found in told] == [found[:3] for found in merge], f"seed {seed}: told {landed.old[:12]}, {told}\nthe merge: {merge}"
        found = {place: (code, expected) for code, place, expected, _ in told}
        for row in rows(here, landed):
            at = found.get(f"{row.path}:{row.line}:{row.column}")
            seen["citations"] += 1
            if row.right is not None and (row.path == FILES["sentence"] or not landed.edited):
                right = None if row.right == row.address else ("E-CITE-STALE", row.right)
                assert at == right, f"seed {seed}: {row}: {at}"
                seen["moved"] += right is not None
    return seen


@pytest.mark.parametrize("seeds", SEEDS)
def test_the_rewritten_work_told_its_old_tip_gets_the_verdict_of_the_merge(world, seeds):
    # refs: AC-draft-0b0003-1, ADR-6.2
    here = desk(world)
    seen = assert_judged_as_the_merge(here, seeds, here.at())
    assert seen["moved"] >= len(seeds) and seen["skipped"] < len(seeds) * 2 / 3, f"the histories prove too little: {seen}"


# -- the repair --------------------------------------------------------------------------------------------------------------

def by_hand(here: Desk, landed, draw: random.Random) -> str:
    """The author changes one row of a list or of the table: he adds one that is right now, drops one, or corrects one."""
    held_now = held(here)
    present = [row for row in rows(here, landed) if row.path != FILES["sentence"]]
    act = draw.choice(["add", "drop", "correct", "nothing"]) if present else "nothing"
    if act == "nothing":
        return act
    row = draw.choice(present)
    lines = here.read(row.path).split("\n")
    kind = next(kind for kind, path in FILES.items() if path == row.path)
    mine = [cite for cite in landed.cites if cite.kind == kind]
    meant = mine[[r.line for r in present if r.path == row.path].index(row.line)]
    if act == "drop":
        lines.pop(row.line - 1)
        landed.cites.remove(meant)
    elif act == "add":
        text = draw.choice(sorted(held_now))
        landed.texts[text] = text
        lines.insert(row.line, ROWS[kind].format(name="", address=held_now[text]))
        landed.cites.insert(landed.cites.index(meant) + 1, Cite(kind, int(held_now[text][4]), text, ""))
    elif row.right is None or row.right == row.address:
        return "nothing"
    else:
        lines[row.line - 1] = ROWS[kind].format(name="", address=row.right)
    here.write({row.path: "\n".join(lines)})
    return act


def repair(here: Desk, old: str) -> dict[str, str]:
    done = here.tessr("fix", "--was", old)
    assert "error[E-CLI" not in done.err and done.code in (0, 1), done.out + done.err
    return {path: here.read(path) for path in FILES.values()}


@pytest.mark.parametrize("seeds", SEEDS)
def test_the_repair_run_again_changes_nothing_and_moves_no_right_row(world, seeds):
    # refs: AC-draft-0b0003-1, ADR-6.2
    """And every wrong row that no finding names stands in a file that the notice of the lines alike names."""
    here, seen = desk(world), Counter()
    base = here.at()
    for seed in seeds:
        landed = play(here, seed, base, mixed=False)
        if landed is None:
            continue
        act = by_hand(here, landed, random.Random(seed))
        before = rows(here, landed)
        said = here.tessr("check", "--was", landed.old)
        named = [line for line in said.out.split("\n") if line.startswith("tessr: notice[rewrite]: ")]
        found = {place for _, place, *_ in here.verdict("--was", landed.old)}
        for row in before:
            if row.right not in (None, row.address) and f"{row.path}:{row.line}:{row.column}" not in found:
                assert any(line.startswith(f"tessr: notice[rewrite]: {row.path}: ") for line in named), \
                    f"seed {seed}, {act}: nothing is said of {row}: {said.out}{said.err}"
                seen["under the notice"] += 1
        once = repair(here, landed.old)
        for was, now in zip(before, rows(here, landed)):
            if was.right is not None and was.right == was.address:
                assert now.address == was.address, f"seed {seed}, {act}: a right row was moved: {was}, now {now}"
            elif was.right is not None and f"{was.path}:{was.line}:{was.column}" in found:
                assert now.address == was.right, f"seed {seed}, {act}: {was} was repaired to {now.address}"
                seen["repaired"] += 1
        assert repair(here, landed.old) == once, f"seed {seed}, {act}: the second repair changes a file"
        if here.must("status", "--porcelain"):
            here.commit({}, "the repair")
        assert repair(here, landed.old) == once, f"seed {seed}, {act}: the repair after the commit changes a file"
        seen[act] += 1
    assert seen["repaired"] >= len(seeds) and all(seen[act] for act in ("add", "drop", "correct")), \
        f"the histories prove too little: {seen}"
    assert seen["under the notice"], f"no wrong row was left to the notice: {seen}"
