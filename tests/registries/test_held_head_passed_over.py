"""A number that a Ledger head records, and that the remote's Ledger no longer does, is given to nobody else by a clone
whose git still holds that head, though no command of Tessera's read it; nobody is refused, and a wrong number taken
back costs itself alone (ADR-2.2, *A Ledger head that git holds is on record too*)."""

from __future__ import annotations

import re
import shutil

import pytest

from support.held import (VIEW, Held, claimed, drafting, files, four, given, joining, mint, notice, number, numbers, passed,
                          said, stop_digest, three, validated)
from support.installed import CONFIGURATION, decision, edit, installed, land, ok
from support.paste import grammar_defects, paste_defects, printed_nexts
from support.recovery import shell
from support.stale import cloned, keeps
from support.world import TEMPLATE_LEFT_BEHIND, write_lf

logs = pytest.mark.parametrize("granted", [True, False], ids=["B gave a number", "B never gave one"])
FOUR_LINES = ("+refs/tessera/alloc/*:refs/tessera/fetched/origin/*", "+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*",
              "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*",
              "+refs/tessera/cleared*:refs/tessera/fetched-cleared/origin*")


# -- set back ---------------------------------------------------------------------------------------------------------

@logs
def test_a_mint_passes_over_the_number_says_so_once_and_names_the_reset_that_joins_it(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2, AC-11
    held = three(world, granted=granted)
    s = held.lost()
    first = mint(held)
    assert number(first) == "DEC-5", "DEC-4 was given in A, and git brought that head here"
    assert said(first) == [notice(s, "DEC-4")], first.err
    [line] = [one for one in printed_nexts(first.err) if "ledger reset" in one]
    assert line == joining(s), line
    assert paste_defects(line) == [] and grammar_defects(line, None) == [], line
    printed = shell(world, held.b, f"tessr ledger reset adr --include {s} --plan").stdout
    keeps([one.strip() for one in printed.splitlines()], "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5")
    second = mint(held)
    assert (number(second), said(second)) == ("DEC-6", [])


@logs
def test_the_json_of_a_mint_holds_what_it_passed_over(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    s = held.lost(given("DEC-4", "DEC-5", "DEC-6"))
    answer = ok(world, held.b, "mint", "adr", "Of B", "--json").json()
    assert answer["id"] == "DEC-7", answer
    assert answer["passed_over"] == [passed(s, "DEC-4", "DEC-6")], answer
    assert "passed_over" not in ok(world, held.b, "mint", "adr", "Next", "--json").json(), "nothing more to step over"


@logs
def test_an_adoption_of_a_file_that_states_no_number_passes_over_it_and_so_says_its_plan(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    s = held.lost()
    write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
    plan = ok(world, held.b, "adopt", "docs/adr/loose.md", "--plan")
    done = ok(world, held.b, "adopt", "docs/adr/loose.md")
    for result, words in ((plan, "would adopt"), (done, "adopted")):
        assert re.findall(rf"^{words} (DEC-\d+)\t", result.out, re.M) == ["DEC-5"], result.out
        assert said(result) == [notice(s, "DEC-4")], result.err


@logs
def test_a_validation_passes_over_it_and_so_says_its_plan(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    drafting(held, held.b)
    s = held.lost()
    for result in validated(held, held.b):
        assert "DEC-5" in result.out, result.out
        assert said(result) == [notice(s, "DEC-4")], result.err
    assert files(held.b) == ["DEC-5"]


def test_several_numbers_of_one_head_are_one_run(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    s = held.lost(given("DEC-4", "DEC-5", "DEC-6"))
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-7", [notice(s, "DEC-4", "DEC-6")])
    [line] = [one for one in printed_nexts(done.err) if "ledger reset" in one]
    assert line == joining(s, several=True), line
    assert paste_defects(line) == [] and grammar_defects(line, None) == [], line


@pytest.mark.parametrize("door", ["sync", "draft stop"])
def test_the_json_of_a_validation_and_of_its_plan_hold_what_they_pass_over(world, door):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    if door == "sync":
        ok(world, held.b, "mint", "adr", "Drafted", "--provisional")
    else:
        drafting(held, held.b)
    s = held.lost()
    plan = ok(world, held.b, *door.split(), "--plan", "--json").json()
    options = ("--digest", stop_digest(held, held.b)) if door == "draft stop" else ()
    for answer in (plan, ok(world, held.b, *door.split(), *options, "--json").json()):
        assert answer.get("sync", answer)["passed_over"] == [passed(s, "DEC-4")], answer
    assert files(held.b) == ["DEC-5"]


def test_the_json_of_an_adoption_and_of_its_plan_hold_what_they_pass_over(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    s = held.lost()
    write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
    for options in (("--plan",), ()):
        answer = ok(world, held.b, "adopt", "docs/adr/loose.md", *options, "--json").json()
        assert answer["passed_over"] == [passed(s, "DEC-4")], (options, answer)


# -- a wrong number taken back costs itself alone ---------------------------------------------------------------------

@logs
def test_nine_thousand_taken_back_costs_nobody_a_number_below_it(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    held.lost(claimed(9000))
    mints = [mint(held, title=f"Mint {at}") for at in range(3)]
    assert [number(one) for one in mints] == ["DEC-4", "DEC-5", "DEC-6"]
    assert [said(one) for one in mints] == [[], [], []], "nothing was passed over yet"
    assert numbers(held, 1, cloned(world, held.remote, "fresh")) == ["DEC-7"], "the Ledger's own counter goes on"


@logs
def test_a_number_ahead_of_the_counter_is_passed_over_by_the_mint_that_reaches_it(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    s = held.lost(claimed(5))
    mints = [mint(held, title=f"Mint {at}") for at in range(3)]
    assert [number(one) for one in mints] == ["DEC-4", "DEC-6", "DEC-7"]
    assert [said(one) for one in mints] == [[], [notice(s, "DEC-5")], []]


# -- a draft keeps its number -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("meanwhile, kept", [("nothing", "DEC-4"), ("a mint in B", "DEC-4"), ("DEC-4 given again", "DEC-5")])
def test_a_draft_that_the_lost_head_granted_keeps_its_number_unless_another_document_has_it(world, meanwhile, kept):
    # refs: AC-draft-592518-1, ADR-2.2, AC-625
    held = three(world, granted=True)
    drafting(held, held.a)
    world.git(held.a, "push", "-q", "origin", "work")
    held.fetched()
    held.lost(lambda at: validated(at, at.a))
    if meanwhile == "a mint in B":
        assert numbers(held, 1) == ["DEC-5"], "the premise: the mint passes DEC-4 over"
        land(world, held.b, "The mint of B")
    elif meanwhile == "DEC-4 given again":
        assert numbers(held, 1, cloned(world, held.remote, "c")) == ["DEC-4"], "C does not hold S"
    world.git(held.b, "switch", "-q", "work")
    validated(held, held.b)
    assert files(held.b) == [kept]


# -- nobody is stopped ------------------------------------------------------------------------------------------------

@logs
def test_no_command_of_b_is_refused_and_a_whose_mark_is_the_head_is_refused_as_before(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2, AC-11
    held = three(world, granted=granted)
    s = held.lost()
    for argv in (("check",), ("status",), ("system", "fetch"), ("sync", "--plan"), ("setup", "converge")):
        ok(world, held.b, *argv)
    assert numbers(held, 1) == ["DEC-5"]
    refused = mint(held, held.a, "Again in A")
    assert refused.code == 1 and "error[E-ALLOC-REGRESSION]" in refused.err and s in refused.err, refused.err
    assert "tessr ledger reset adr --plan" in refused.err, refused.err
    lines = [one.strip() for one in shell(world, held.a, "tessr ledger reset adr --plan").stdout.splitlines()]
    assert len([one for one in lines if one.startswith("parent ")]) == 2, lines
    keeps(lines, "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5")


@logs
def test_a_command_that_read_the_head_before_git_fetched_again_has_b_refused_with_the_push(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2, AC-11
    held = three(world, granted=granted)
    s = held.brought(four)
    ok(world, held.b, "status")
    held.set_to(held.base)
    held.fetched()
    refused = mint(held)
    assert refused.code == 1 and "error[E-ALLOC-REGRESSION]" in refused.err, refused.out + refused.err
    assert f"git push origin {s}:{held.ref}" in refused.err and held.head() == held.base, refused.err


# -- where the head is found ------------------------------------------------------------------------------------------

def retired_in_b(held: Held) -> None:
    ok(held.world, held.b, "retire", "DEC-1", "--now", "--force")


def retired_elsewhere(held: Held) -> None:
    ok(held.world, cloned(held.world, held.remote, "c"), "retire", "DEC-1", "--now", "--force")
    ok(held.world, held.b, "system", "fetch")


def retired_and_back(held: Held) -> None:
    from support.stale import and_back

    and_back(held.world, held.b, "DEC-1")


@pytest.mark.parametrize("act", [retired_in_b, retired_elsewhere, retired_and_back], ids=lambda act: act.__name__)
@logs
def test_a_mark_that_went_past_the_head_hides_nothing(world, granted, act):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    held.lost()
    act(held)
    assert numbers(held, 1) == ["DEC-5"]


@pytest.mark.parametrize("first", [("system", "fetch"), ("sync",), ("status",), ("check",)], ids=" ".join)
def test_a_ledger_put_back_by_a_clone_that_is_behind_gives_nothing_twice(world, first):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    held.brought(four)
    held.set_to(None)
    held.fetched("--prune")
    held.set_to(held.base)
    ok(world, held.b, *first)
    assert numbers(held, 1) == ["DEC-5"]


def test_a_log_that_git_started_once_the_head_had_gone_proves_nothing(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    held.lost()
    world.git(held.b, "config", "core.logAllRefUpdates", "always")
    ok(world, cloned(world, held.remote, "c"), "retire", "DEC-1", "--now", "--force")
    held.fetched()
    log = world.git(held.b, "log", "-g", "--format=%H", VIEW)
    assert log and held.s not in log, "the premise: git's log of the view exists and never saw S"
    assert numbers(held, 1) == ["DEC-5"]


@pytest.mark.parametrize("name", ["held.json", "high-water.json"])
@logs
def test_a_file_of_tesseras_lost_hides_nothing(world, granted, name):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    held.lost()
    ok(world, held.b, "system", "engine", "stop")
    (held.b / ".git/tessera" / name).unlink(missing_ok=True)
    assert numbers(held, 1) == ["DEC-5"]


def test_a_view_that_git_alone_ever_wrote_hides_nothing(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    held.b = cloned(world, held.remote, "never", fetched=False)
    for line in FOUR_LINES:
        world.git(held.b, "config", "--add", "remote.origin.fetch", line)
    held.fetched()
    held.lost()
    assert not (held.b / ".git/tessera/high-water.json").exists(), "the premise: no command of Tessera's ran here"
    assert numbers(held, 1) == ["DEC-5"]


def one_commit_deep(held: Held) -> None:
    """B, a clone whose git fetches each Ledger head alone, without the commits before it."""
    held.b = cloned(held.world, held.remote, "shallow", fetched=False)
    for line in FOUR_LINES:
        held.world.git(held.b, "config", "--add", "remote.origin.fetch", line)
    held.fetched = lambda *options, repo=None: held.world.git(
        repo or held.b, "fetch", "-q", "--depth", "1", *options, "origin", FOUR_LINES[0])


def test_a_ledger_fetched_one_commit_deep_hides_nothing(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    one_commit_deep(held)
    held.fetched()
    s = held.lost()
    assert all(world.git(held.b, "rev-list", "--count", head) == "1" for head in (s, held.base)), "the premise: both are cut"
    assert numbers(held, 1) == ["DEC-5"]


def test_the_ledger_of_another_project_fetched_one_commit_deep_counts_for_nothing(world):
    # refs: AC-draft-592518-1, ADR-2.2
    """Its rows have the numbers and the places of ours, and other files."""
    held = three(world, granted=False)
    one_commit_deep(held)
    held.fetched()
    other, other_remote = installed(world, "other")
    for title in ("One there", "Two there", "Three there", "Four there"):
        decision(world, other, title)
    world.git(held.b, "fetch", "-q", "--depth", "1", other_remote.as_uri(), "refs/tessera/alloc/adr")
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-4", [])


def thrown_away(held: Held) -> None:
    held.world.git(held.b, "reflog", "expire", "--expire=all", "--expire-unreachable=all", "--all")
    held.world.git(held.b, "gc", "-q", "--prune=now")
    assert held.world.git(held.b, "cat-file", "-t", held.s, check=False) == "", "the premise: git threw S away"


def test_a_number_found_by_a_mint_the_remote_refused_stays_on_record_once_git_threw_the_head_away(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    held.lost()
    with refusing(held):
        refused = mint(held)
        assert refused.code != 0, refused.out
    thrown_away(held)
    assert numbers(held, 1) == ["DEC-5"]


@logs
def test_a_head_thrown_away_before_any_grant_is_the_stated_limit(world, granted):
    # refs: AC-draft-592518-1, ADR-2.4
    held = three(world, granted=granted)
    held.lost()
    thrown_away(held)
    assert numbers(held, 1) == ["DEC-4"]


# -- what does not count ----------------------------------------------------------------------------------------------

class refusing:
    """The remote refuses every push while the block runs."""

    def __init__(self, held: Held):
        self.hook = held.remote / "hooks/pre-receive"

    def __enter__(self) -> None:
        self.hook.parent.mkdir(exist_ok=True)
        write_lf(self.hook, "#!/bin/sh\necho refused for a while >&2\nexit 1\n")
        self.hook.chmod(0o755)

    def __exit__(self, *_: object) -> None:
        self.hook.unlink()


@logs
def test_a_grant_of_this_clone_that_the_remote_refused_counts_for_nothing(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    with refusing(held):
        refused = mint(held)
        assert refused.code != 0 and held.head() == held.base, refused.out + refused.err
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-4", [])


def test_a_ledger_of_another_project_among_the_objects_counts_for_nothing(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    other, other_remote = installed(world, "other")
    for title in ("One there", "Two there", "Three there", "Four there"):
        decision(world, other, title)
    world.git(held.b, "fetch", "-q", other_remote.as_uri(), "refs/tessera/alloc/adr")
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-4", [])


# -- a number that a document states ----------------------------------------------------------------------------------

@logs
def test_a_document_that_states_the_number_of_another_is_refused_and_the_one_that_had_it_is_adopted(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)
    edit(held.a / CONFIGURATION, 'path = "docs/adr"\n', 'path = "docs/adr"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')
    land(world, held.a, "Titles in the names")
    world.git(held.b, "pull", "-q", "--ff-only", "origin", "main")
    ok(world, held.b, "system", "fetch")
    held.lost()
    [path] = [one.name for one in (held.a / "docs/adr").glob("DEC-4-*.md")]
    write_lf(held.b / "docs/adr/DEC-4-another.md", "# Another document\n")
    for options in (("--plan",), ()):
        refused = world.tessr(held.b, "adopt", "docs/adr/DEC-4-another.md", *options)
        assert refused.code == 1 and "error[E-ADOPT-NUMBER-TAKEN]" in refused.err and path in refused.err, \
            (options, refused.out, refused.err)
    assert held.head() == held.base
    (held.b / "docs/adr/DEC-4-another.md").unlink()
    shutil.copy(held.a / "docs/adr" / path, held.b / "docs/adr" / path)
    assert "DEC-4" in ok(world, held.b, "adopt", f"docs/adr/{path}").out


# -- the edges --------------------------------------------------------------------------------------------------------

def test_a_ledger_set_back_to_its_start_passes_over_its_first_grant(world):
    # refs: AC-draft-592518-1, ADR-2.2
    a, remote = installed(world, "a")
    b = cloned(world, remote, "b")
    ok(world, b, "setup", "hooks")
    held = Held(world, remote, a, b, "")
    held.base = held.head()
    assert world.git(remote, "rev-list", "--count", held.base) == "1", "the premise: the commit that started the Ledger"
    held.lost(given("DEC-1"))
    assert numbers(held, 1) == ["DEC-2"]


@logs
def test_a_number_that_landed_is_refused_and_never_passed_over_in_silence(world, granted):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=granted)

    def landed(at: Held) -> None:
        four(at)
        land(world, at.a, "The fourth decision")

    held.lost(landed)
    here, fresh = (world.tessr(repo, "mint", "adr", "After", "--json")
                   for repo in (held.b, cloned(world, held.remote, "fresh")))
    assert (here.code, here.error()["code"]) == (fresh.code, fresh.error()["code"]) == (1, "E-ALLOC-LANDED"), here.out
    assert held.head() == held.base


def test_while_a_line_of_tesseras_stands_under_another_remote_no_head_counts(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=False)
    held.lost()
    world.git(held.b, "config", "--add", "remote.fork.fetch", FOUR_LINES[0])
    done = mint(held)
    assert (number(done), said(done)) == ("DEC-4", [])


def test_a_plan_leaves_the_log_and_every_file_of_tesseras_as_they_were(world):
    # refs: AC-draft-592518-1, ADR-2.2
    held = three(world, granted=True)
    held.lost()
    write_lf(held.b / "docs/adr/loose.md", "# Loose\n")
    ok(world, held.b, "status")
    ok(world, held.b, "system", "engine", "stop")
    before = state(held)
    plan = ok(world, held.b, "adopt", "docs/adr/loose.md", "--plan")
    ok(world, held.b, "system", "engine", "stop")
    assert "DEC-5" in plan.out, plan.out
    assert state(held) == before


def state(held: Held) -> dict:
    """What a plan leaves as it was: every file of Tessera's but an engine's own (`TEMPLATE_LEFT_BEHIND`), the log of the
    view, git's configuration, each ref."""
    git, own = held.b / ".git", held.b / ".git/tessera"
    kept = {str(path.relative_to(own)): path.read_bytes() for path in sorted(own.rglob("*"))
            if path.is_file() and path.relative_to(own).parts[0] not in TEMPLATE_LEFT_BEHIND}
    assert "high-water.json" in kept, kept.keys()
    return {**kept, "log": held.world.git(held.b, "log", "-g", "--format=%H %gs", VIEW, check=False),
            "config": (git / "config").read_bytes(), "refs": held.world.git(held.b, "for-each-ref")}
