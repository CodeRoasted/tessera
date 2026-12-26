"""One verdict on a Citation, however git brought the work (ADR-6.2, AC-640), over random histories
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
REPAIRED = (1014, 1130, 3033, 3042)
"""Histories whose branch repaired its own rows alike: git's blame gives a repaired row the commit of its neighbour, and in
the first two that commit alone made the told check pass a wrong row, or `tessr fix --was` move a right one."""


REWORDED = 'is kept by all."'
"""How the title of an item ends once its text was changed (`support.replayed`)."""


def read(here: Desk, *argv: str) -> tuple[dict[str, dict], set[tuple[str, int]]]:
    """The findings of `check <argv>` by their place, and the lines that a notice says are not judged."""
    answer = here.tessr("check", *argv, "--json").json()
    assert "errors" in answer, f"check {argv} judged nothing: {answer}"
    return ({error["location"]: error for error in answer["errors"]},
            {(item["path"], line) for item in answer.get("rewritten", {}).get("alike", ()) for line in item["lines"]})


def asks(finding: dict | None) -> bool:
    """Whether it is a question of the rule of a pending change (AC-draft-e3d8c0-1)."""
    return finding is not None and "where the file takes no word:" in finding["next"]


def assert_judged_as_the_merge(here: Desk, seeds, base: str) -> Counter:
    """Place by place, the told check and the merge give one code and one expected value, but where one of the two asks
    about the row, or a notice says that the told check does not judge it. Each of the branch's rows is read against
    what its author meant, whether or not he repaired it: neither check refuses one that is right, but with a question, or where its item was
    reworded since; a wrong one it repairs to its own item, refuses with no address, asks about, or names in that notice,
    which the merge has not."""
    seen, wrong = Counter(), []
    for seed in seeds:
        landed = play(here, seed, base)
        if landed is None:
            seen["skipped"] += 1
            continue
        merge, _ = read(here, "--tree", landed.merge)
        told, unjudged = read(here, "--tree", landed.tip, "--was", landed.old)
        for place in sorted({*told, *merge}):
            both = [found and (found["code"], found["expected"]) for found in (told.get(place), merge.get(place))]
            if both[0] == both[1]:
                continue
            path, line, _ = place.split(":")
            if asks(told.get(place)) or asks(merge.get(place)):
                seen["asked about by one of the two"] += 1
            elif place not in told and (path, int(line)) in unjudged:
                seen["not judged"] += 1
            else:
                wrong.append(f"seed {seed}: {place}: told {landed.old[:12]}, {both[0]}; the merge, {both[1]}")
        for row in rows(here, landed):
            place = f"{row.path}:{row.line}:{row.column}"
            seen["citations"] += 1
            if row.right is None:
                continue
            for name, found in (("told", told.get(place)), ("the merge", merge.get(place))):
                if row.right == row.address:
                    if asks(found):
                        seen[f"right, and asked about by {name}"] += 1
                    elif found is not None and not (
                            found["code"] == "E-CITE-IDENTITY" and REWORDED in found["message"]):
                        wrong.append(f"seed {seed}: {name}: {row} is right, and refused: {found['message']}")
                elif found is None:
                    if name == "the merge" or (row.path, row.line) not in unjudged:
                        wrong.append(f"seed {seed}: {name}: {row} is wrong, and nothing is said")
                elif found["code"] == "E-CITE-STALE" and not asks(found) and found["expected"] != row.right:
                    wrong.append(f"seed {seed}: {name}: {row} is sent to {found['expected']}")
            seen["moved"] += row.right != row.address
            seen["of a branch that repaired its own"] += landed.edited
    assert not wrong, f"{len(wrong)} rows, {dict(seen)}:\n" + "\n".join(wrong)
    return seen


@pytest.mark.parametrize("seeds", SEEDS)
def test_the_rewritten_work_told_its_old_tip_gets_the_verdict_of_the_merge(world, seeds):
    # refs: AC-640, ADR-6.2
    here = desk(world)
    seen = assert_judged_as_the_merge(here, seeds, here.at())
    assert seen["moved"] >= len(seeds) and seen["skipped"] < len(seeds) * 2 / 3, f"the histories prove too little: {seen}"


def test_a_row_that_the_branch_repaired_before_the_rebase_keeps_its_own_commit(world):
    # refs: AC-640, ADR-6.2
    here = desk(world)
    seen = assert_judged_as_the_merge(here, REPAIRED, here.at())
    assert seen["of a branch that repaired its own"] == seen["citations"] > 0 and not seen["skipped"], seen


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
    # refs: AC-640, ADR-6.2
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
