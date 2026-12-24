"""A lost Ledger is put back at the newest head that git holds in the clone, never below one that records a number it does
not; and a reset asks which of the heads left out was lost and which was taken back (ADR-2.2, *A Ledger head that git
holds is on record too*)."""

from __future__ import annotations

import json
import re

import pytest

from support.held import Held, claimed, four, numbers, three, withdraw
from support.installed import land, ok, run_line
from support.paste import grammar_defects, paste_defects, printed_nexts
from support.question import at_a_console
from support.stale import RESET, applied, cloned, plan
from support.world import Result, write_lf

logs = pytest.mark.parametrize("granted", [True, False], ids=["B gave a number", "B never gave one"])
ABOVE = "--floor <a number above the last one given>"


def told(result: Result) -> str:
    return result.out + result.err


def marks(held: Held) -> dict:
    """B's marks once its engine has written them."""
    ok(held.world, held.b, "system", "engine", "stop")
    return json.loads((held.b / ".git/tessera/high-water.json").read_text("utf-8"))


def deleted(held: Held) -> None:
    held.set_to(None)
    held.fetched("--prune")


def asked(result: Result) -> str:
    """The number the question says this clone saw last."""
    found = re.search(r"ledger of adr, which this clone saw up to (DEC-\d+)", told(result))
    assert found, told(result)
    return found[1]


def question_of(includes: list[str], floor: str = "") -> str:
    """The `next:` of a refusal that asks about the heads left out."""
    joined = " ".join(f"--include {head}" for head in includes)
    return (f"if the ledger lost them: tessr ledger reset adr {joined}{floor} --plan; if they were taken back on purpose: "
            f"tessr ledger reset adr --unknown released{floor} --plan")


def floor_of(world, held: Held, *options: str) -> int:
    lines = ok(world, held.b, *RESET, *options, "--plan").out.splitlines()
    [found] = [re.match(r"floor (\d+)\b", line) for line in lines if line.startswith("floor ")]
    return int(found[1])


def parents(answer: dict) -> list[str]:
    return [parent["commit"] for parent in answer["parents"]]


# -- a deleted Ledger -------------------------------------------------------------------------------------------------

@logs
def test_the_question_names_the_number_of_the_head_git_holds_and_a_y_puts_that_head_back(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2, AC-627
    held = three(world, granted=granted)
    s = held.brought(four)
    deleted(held)
    before = marks(held)
    planned = ok(world, held.b, "setup", "converge", "--plan")
    assert asked(planned) == "DEC-4", told(planned)
    assert f"would put back ledger adr at {s[:12]}" in told(planned), told(planned)
    assert marks(held) == before and held.head() is None
    said = at_a_console(world, held.b, "setup", "converge", typed="y\n")
    assert said.code == 0 and f"put back ledger adr at {s[:12]}" in told(said), told(said)
    assert held.head() == s
    assert numbers(held, 1) == ["DEC-5"]


def test_a_clone_with_neither_mark_nor_view_starts_no_ledger(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    held.brought(four)
    deleted(held)
    ok(world, held.b, "system", "engine", "stop")
    path = held.b / ".git/tessera/high-water.json"
    left = json.loads(path.read_text("utf-8"))
    assert left.pop("adr")["ledger"] == held.base
    write_lf(path, json.dumps(left))
    for said in (world.tessr(held.b, "setup", "converge", "--plan"), at_a_console(world, held.b, "setup", "converge", typed="y\n")):
        assert said.code == 1 and "error[E-ALLOC-ABSENT]" in said.err and "[y/N]" not in told(said), told(said)
    assert held.head() is None


def elsewhere(held: Held, *ids: str) -> str:
    """`ids` given by a clone that holds no `S`, on the Ledger as it was set back, and fetched in B by git alone; the head."""
    other = cloned(held.world, held.remote, "c")
    assert numbers(held, len(ids), other) == list(ids)
    held.fetched()
    return held.head()


@logs
def test_of_two_newer_heads_the_one_that_gave_the_greatest_number_is_put_back(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    held.lost()
    newest = elsewhere(held, "DEC-4", "DEC-5")
    deleted(held)
    assert asked(ok(world, held.b, "setup", "converge", "--plan")) == "DEC-5"
    said = at_a_console(world, held.b, "setup", "converge", typed="y\n")
    assert said.code == 0 and held.head() == newest, told(said)


def test_of_two_heads_that_gave_the_same_number_the_first_by_its_commit_id_is_put_back(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    s = held.lost()
    other = elsewhere(held, "DEC-4")
    assert other != s, "the premise: two heads"
    deleted(held)
    said = at_a_console(world, held.b, "setup", "converge", typed="y\n")
    assert said.code == 0 and held.head() == min(s, other), told(said)


@logs
def test_where_no_head_records_every_number_nothing_is_asked_and_nothing_is_put_back(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    s = held.lost(claimed(7))
    other = elsewhere(held, "DEC-4", "DEC-5")
    deleted(held)
    refused_everywhere(world, held, {"DEC-7": s, "DEC-4, DEC-5": other})


def refused_everywhere(world, held: Held, heads: dict[str, str]) -> str:
    """The convergence and its plan refused, each head named with its numbers, nothing asked, no Ledger written; the
    `next:`, the same for both."""
    nexts = set()
    for said in (world.tessr(held.b, "setup", "converge", "--plan"),
                 at_a_console(world, held.b, "setup", "converge", typed="y\n")):
        assert said.code == 1 and "error[E-ALLOC-REGRESSION]" in said.err and "[y/N]" not in told(said), told(said)
        assert "no one head of it that this clone holds records every number given" in said.err, said.err
        for ids, head in heads.items():
            assert f"{ids} in {head[:12]}" in said.err, (ids, said.err)
        nexts |= set(printed_nexts(said.err))
    assert held.head() is None
    [line] = nexts
    assert line.startswith("if the ledger lost them: ") and all(f"--include {head}" in line for head in heads.values()), line
    assert line.count("--include") == len(heads) and paste_defects(line) == [] == grammar_defects(line, None), line
    return line


def retired_in_b(held: Held) -> None:
    ok(held.world, held.b, "retire", "DEC-1", "--now", "--force")


def retired_elsewhere(held: Held) -> None:
    ok(held.world, cloned(held.world, held.remote, "c"), "retire", "DEC-1", "--now", "--force")
    ok(held.world, held.b, "system", "fetch")


@pytest.mark.parametrize("act", [retired_in_b, retired_elsewhere], ids=lambda act: act.__name__)
@logs
def test_a_mark_past_the_head_is_not_put_back_and_the_reset_named_keeps_the_number(world, granted, act):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    s = held.lost()
    act(held)
    deleted(held)
    assert refused_everywhere(world, held, {"DEC-4": s}) == question_of([s], f" {ABOVE}")
    options = ("--include", s, "--floor", "5")
    answer = plan(world, held.b, *options)
    assert "DEC-4" in answer["kept"] and answer["released"] == [], answer
    applied(world, held.b, *options)
    assert numbers(held, 1, cloned(world, held.remote, "fresh")) == ["DEC-6"]


# -- a reset asks which -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("give, name, floor", [(four, "DEC-4", 4), (claimed(9000), "DEC-9000", 9000)], ids=["lost", "9000"])
@logs
def test_a_reset_joins_a_head_by_its_include_alone_and_leaves_it_out_on_a_word(world, granted, give, name, floor):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=granted)
    s = held.lost(give)
    before = marks(held)
    refused = world.tessr(held.b, *RESET, "--plan")
    assert refused.code == 1 and "error[E-RESET-HISTORY]" in refused.err, told(refused)
    assert name in refused.err and s[:12] in refused.err, refused.err
    [line] = printed_nexts(refused.err)
    assert line == question_of([s]) and paste_defects(line) == [] == grammar_defects(line, None), line
    joined, left_out = (plan(world, held.b, *options) for options in (("--include", s), ("--unknown", "released")))
    assert parents(joined) == [held.base, s] and name in joined["kept"], joined
    assert parents(left_out) == [held.base] and name not in left_out["kept"], left_out
    assert floor_of(world, held, "--include", s) == floor
    assert floor_of(world, held, "--unknown", "released") == 3
    assert marks(held) == before


@logs
def test_with_the_ledger_gone_two_heads_left_out_are_both_named_and_each_joined_by_its_own_include(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=granted)
    s = held.lost(claimed(9000))
    good = elsewhere(held, "DEC-4", "DEC-5")
    deleted(held)
    refused_everywhere(world, held, {"DEC-9000": s, "DEC-4, DEC-5": good})
    refused = world.tessr(held.b, *RESET, "--floor", "6", "--plan")
    assert refused.code == 1 and "error[E-RESET-HISTORY]" in refused.err, told(refused)
    assert f"DEC-9000 in {s[:12]}" in refused.err and f"DEC-4, DEC-5 in {good[:12]}" in refused.err, refused.err
    [line] = printed_nexts(refused.err)
    assert line in (question_of([s, good], " --floor 6"), question_of([good, s], " --floor 6")), line
    out = ("--unknown", "released", "--floor", "6")
    left_out = plan(world, held.b, *out)
    assert parents(left_out) == [held.base] and floor_of(world, held, *out) == 6, left_out
    one = plan(world, held.b, "--include", good, *out)
    assert parents(one) == [held.base, good] and floor_of(world, held, "--include", good, *out) == 6, one
    assert one["kept"] == ["DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5"] and "DEC-9000" not in str(one["released"]), one


def test_the_question_about_one_head_keeps_the_include_already_typed(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True)
    s = held.lost(claimed(9000))
    good = elsewhere(held, "DEC-4", "DEC-5")
    deleted(held)
    refused = world.tessr(held.b, *RESET, "--include", good, "--floor", "6", "--plan")
    assert refused.code == 1 and "error[E-RESET-HISTORY]" in refused.err, told(refused)
    [line] = printed_nexts(refused.err)
    assert line == (f"if the ledger lost them: tessr ledger reset adr --include {good} --include {s} --floor 6 --plan; if they "
                    f"were taken back on purpose: tessr ledger reset adr --include {good} --unknown released --floor 6 --plan")
    done = run_line(world, held.b, line.split("on purpose: ")[1])
    assert done.returncode == 0 and "DEC-5" in done.stdout and "DEC-9000" not in done.stdout, done.stdout + done.stderr


def test_with_a_ledger_on_the_remote_too_a_head_left_out_is_joined_by_no_other_way(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True)
    s = held.lost(claimed(9000))
    good = elsewhere(held, "DEC-4", "DEC-5")
    refused = world.tessr(held.b, *RESET, "--plan")
    assert refused.code == 1 and "error[E-RESET-HISTORY]" in refused.err, told(refused)
    [line] = printed_nexts(refused.err)
    assert line == question_of([s]), "the head that the remote holds is joined, and only the other is asked about"
    left_out = plan(world, held.b, "--unknown", "released")
    assert parents(left_out)[0] == good and s not in parents(left_out), left_out
    assert {"DEC-4", "DEC-5"} <= set(left_out["kept"]) and floor_of(world, held, "--unknown", "released") == 5, left_out


# -- a head whose end is recorded -------------------------------------------------------------------------------------

def test_after_a_purge_and_a_new_declaration_nothing_is_refused_and_a_reset_sees_no_mark(world):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2
    held = three(world, granted=True, notes=True)
    held.lost()
    owner = cloned(world, held.remote, "owner")
    withdraw(owner)
    land(world, owner, "adr is withdrawn")
    purge = ok(world, owner, "ledger", "purge", "adr", "--plan", "--json").json()
    ok(world, owner, "ledger", "purge", "adr", "--confirm", "adr", "--digest", purge["digest"])
    world.git(owner, "revert", "--no-edit", "HEAD")
    world.git(owner, "push", "-q", "origin", "main")
    world.git(held.b, "pull", "-q", "--ff-only", "origin", "main")
    for argv in (("system", "fetch"), ("check",), ("status",), ("setup", "converge"), ("mint", "adr", "Again")):
        said = world.tessr(held.b, *argv)
        assert "E-ALLOC-REGRESSION" not in told(said), (argv, told(said))
    lines = [line.strip() for line in ok(world, held.b, *RESET, "--plan").out.splitlines()]
    assert "W2 high-water mark: none" in lines, "\n".join(lines)


def test_after_a_clear_of_a_ledger_set_back_the_reset_its_line_names_still_applies(world):
    # refs: AC-draft-592518-1, ADR-13.2, AC-620
    # B read S, which A gave; the clear records S's counter, and deletes a Ledger that no longer holds S.
    held = three(world, granted=True)
    s = held.brought(four)
    ok(world, held.b, "system", "fetch")
    held.set_to(held.base)
    held.fetched()

    def cleared() -> str:
        answer = ok(world, held.b, "setup", "clear", "--plan", "--json").json()
        return ok(world, held.b, "setup", "clear", "--confirm", answer["project"], "--digest", answer["digest"]).out

    cleared()
    land(world, held.b, "Tessera is withdrawn")
    printed = cleared()
    assert held.head() is None, printed
    [line] = [one for one in printed.splitlines() if one.startswith("if main declares adr again: ")]
    assert f"--include {held.base} --floor 4" in line, line
    world.git(held.b, "revert", "--no-edit", "HEAD")
    world.git(held.b, "push", "-q", "origin", "main")
    held.holds()
    done = run_line(world, held.b, line.partition(": ")[2])
    assert done.returncode == 0, done.stdout + done.stderr
    [found] = re.findall(r"^digest:? ([0-9a-f]{16})$", done.stdout, re.M)
    ok(world, held.b, *RESET, "--include", held.base, "--floor", "4", "--confirm", "adr", "--digest", found)
    head = held.head()
    assert world.git(held.remote, "merge-base", "--is-ancestor", held.base, head) == "" and s != head
    assert numbers(held, 1, cloned(world, held.remote, "fresh")) == ["DEC-5"]
