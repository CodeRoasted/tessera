"""A number that only a held Ledger head records, met by the acts that `test_held_head_passed_over` leaves out: the commit
hook's adoption, a draft's number that a floor covers, a name of the Global registry (ADR-2.2, *A Ledger head that git
holds is on record too*)."""

from __future__ import annotations

import re

import pytest

from support.held import (Held, drafting, files, given, joining, notice, numbers, passed, said, three, validated,
                          withdraw)
from support.installed import LEXICON, configured, installed, land, ok, with_names
from support.paste import printed_nexts
from support.stale import applied, cloned, recorded
from support.world import Result, run_bounded, write_lf

logs = pytest.mark.parametrize("granted", [True, False], ids=["B gave a number", "B never gave one"])


# -- the commit hook ----------------------------------------------------------------------------------------------------

def committed(held: Held, name: str) -> Result:
    """A new file of `adr` that states no number, committed in B through the hook; all that the commit printed."""
    write_lf(held.b / f"docs/adr/{name}.md", f"# The document {name}\n")
    held.world.git(held.b, "add", "-A")
    done = run_bounded(["git", "commit", "-q", "-m", name], cwd=held.b, env=held.world.env, capture_output=True,
                       encoding="utf-8")
    return Result(done.returncode, done.stdout, done.stderr)


@logs
def test_the_hook_that_adopts_passes_over_the_number_and_says_so_once(world, granted):
    # refs: AC-draft-592518-1, AC-2, ADR-2.2
    held = three(world, granted=granted)
    configured(held.a, "\n[policy]\nadopt_on_commit = true\n")
    land(world, held.a, "The hook adopts")
    world.git(held.b, "pull", "-q", "--ff-only", "origin", "main")
    ok(world, held.b, "system", "fetch")
    s = held.lost()
    first, second = committed(held, "loose"), committed(held, "other")
    for done, gave, told in ((first, 5, [notice(s, "DEC-4")]), (second, 6, [])):
        assert done.code == 0, done.out + done.err
        both = Result(done.code, "", done.out + done.err)
        assert said(both) == told, both.err
        assert re.findall(r"\badopted (DEC-\d+)\b", both.err) == [f"DEC-{gave}"], both.err
    assert joining(s) in printed_nexts(first.out + first.err), first.out + first.err
    assert held.world.ledger_file(held.remote, held.ref, "counter").strip() == "6"


def test_a_commit_that_adopts_nothing_says_nothing(world):
    # refs: AC-draft-592518-1, AC-2, ADR-2.2
    held = three(world, granted=True)
    held.lost()
    write_lf(held.b / "notes.txt", "A line.\n")
    world.git(held.b, "add", "-A")
    done = run_bounded(["git", "commit", "-q", "-m", "a line"], cwd=held.b, env=world.env, capture_output=True,
                       encoding="utf-8")
    assert done.returncode == 0 and " passed over: " not in done.stdout + done.stderr, done
    assert held.head() == held.base


# -- a floor that covers the number of a draft --------------------------------------------------------------------------

def purged_and_declared_again(held: Held) -> None:
    """The documents of `adr` deleted, `adr` withdrawn, purged and declared again on the default branch, by a clone that holds
    no `S`."""
    owner = cloned(held.world, held.remote, "owner")
    held.world.git(owner, "rm", "-q", "docs/adr/DEC-*.md")
    land(held.world, owner, "No decision is left")
    withdraw(owner)
    land(held.world, owner, "adr is withdrawn")
    plan = ok(held.world, owner, "ledger", "purge", "adr", "--plan", "--json").json()
    ok(held.world, owner, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"])
    held.world.git(owner, "revert", "--no-edit", "HEAD")
    held.world.git(owner, "push", "-q", "origin", "main")
    ok(held.world, owner, "setup", "converge")


@pytest.mark.parametrize("joined", [False, True], ids=["started again", "joined to what it was"])
@pytest.mark.parametrize("later", [(), ("DEC-5", "DEC-6", "DEC-7")], ids=["below the floor", "past the floor"])
def test_a_draft_takes_a_new_number_where_a_floor_covers_the_one_the_head_gave_it(world, later, joined):
    # refs: AC-draft-592518-1, ADR-2.2, ADR-13.2, AC-625
    """The floor stands at 5, and so covers DEC-4, whether the head that gave it to the draft ends below the floor or past
    it, and whether the new Ledger stands alone or a reset joined to it the head before `S`, whose grants `S` shares."""
    held = three(world, granted=True, notes=True)
    drafting(held, held.a)
    world.git(held.a, "push", "-q", "origin", "work")
    held.fetched()

    def granting(at: Held) -> None:
        validated(at, at.a)
        assert files(at.a) == ["DEC-4"], "the premise: S gave the draft DEC-4"
        world.git(at.a, "add", "-A")
        world.git(at.a, "commit", "-q", "--no-verify", "-m", "Validated")
        world.git(at.a, "switch", "-q", "main")
        given(*later)(at)

    held.lost(granting)
    keeper = cloned(world, held.remote, "keeper")
    assert numbers(held, 2, cloned(world, held.remote, "c")) == ["DEC-4", "DEC-5"]
    purged_and_declared_again(held)
    floor = world.ledger_file(held.remote, "refs/tessera/floor/DEC", "counter")
    assert floor.strip() == "5", "the premise"
    if joined:
        world.git(keeper, "pull", "-q", "--ff-only", "origin", "main")
        ok(world, keeper, "system", "fetch")
        applied(world, keeper, "--include", held.base, "--floor", "5")
        world.git(keeper, "checkout", "-q", "HEAD~3", "--", "docs/adr")
        land(world, keeper, "The three decisions are back")
        assert "DEC-4" not in str(recorded(world, held.remote)), "the premise: only the floor covers DEC-4"
    world.git(held.b, "switch", "-q", "work")
    world.git(held.b, "fetch", "-q", "origin")
    world.git(held.b, "merge", "-q", "--no-edit", "--no-verify", "origin/main")
    validated(held, held.b)
    [drafted] = [path.stem for path in (held.b / "docs/adr").glob("*.md") if "A text of its own." in path.read_text("utf-8")]
    assert int(drafted.removeprefix("DEC-")) > 5, f"{drafted}, at or below the floor, was another document's"


def test_a_draft_takes_a_new_number_where_the_same_validation_adopts_a_file_that_states_its_own(world):
    # refs: AC-draft-592518-1, ADR-2.2, AC-625
    held = three(world, granted=True)
    drafting(held, held.a)
    world.git(held.a, "push", "-q", "origin", "work")
    held.fetched()
    held.lost(lambda at: validated(at, at.a))
    assert files(held.a) == ["DEC-4"], "the premise: S gave the draft DEC-4"
    world.git(held.b, "switch", "-q", "work")
    ok(world, held.b, "draft", "start")
    write_lf(held.b / "docs/adr/DEC-4.md", "# The one that states four\n\nWritten by hand.\n")
    ok(world, held.b, "adopt", "docs/adr/DEC-4.md")
    world.git(held.b, "add", "-A")
    world.git(held.b, "commit", "-q", "--no-verify", "-m", "A file that states its number")
    validated(held, held.b)
    assert files(held.b) == ["DEC-4", "DEC-5"]
    texts = [(held.b / f"docs/adr/DEC-{number}.md").read_text("utf-8") for number in (4, 5)]
    assert "Written by hand." in texts[0] and "A text of its own." in texts[1], texts


# -- a name of the Global registry --------------------------------------------------------------------------------------

def test_a_number_of_the_names_is_passed_over_and_the_name_it_bound_can_be_bound_again(world):
    # refs: AC-draft-592518-1, ADR-2.2
    a, remote = installed(world, "a")
    with_names(world, a, "Anchor")
    b = cloned(world, remote, "b")
    ok(world, b, "setup", "hooks")
    held = Held(world, remote, a, b, "", key="lexicon")
    held.base = held.head()

    def barrier(at: Held) -> None:
        assert "WORD-2" in ok(world, at.a, "mint", "lexicon", "Barrier", "--alias", "Fence").out

    s = held.lost(barrier)
    for argv in (("Barrier",), ("Mole", "--alias", "Fence")):
        done = ok(world, b, "mint", "lexicon", *argv, "--json").json()
        first = argv == ("Barrier",)
        assert done["id"] == ("WORD-3" if first else "WORD-4"), done
        assert done.get("passed_over", []) == ([passed(s, "WORD-2", key="lexicon")] if first else []), done
    rows = (b / LEXICON).read_text("utf-8")
    assert "| Barrier |" in rows and "Fence" in rows, rows
    ok(world, b, "check")


def test_the_notice_and_the_reset_it_names_say_the_global_registry(world):
    # refs: AC-draft-592518-1, ADR-2.2
    a, remote = installed(world, "a")
    with_names(world, a, "Anchor")
    b = cloned(world, remote, "b")
    ok(world, b, "setup", "hooks")
    held = Held(world, remote, a, b, "", key="lexicon")
    held.base = held.head()
    s = held.lost(lambda at: ok(world, at.a, "mint", "lexicon", "Barrier"))
    done = ok(world, b, "mint", "lexicon", "Mole")
    assert said(done) == [notice(s, "WORD-2", key="lexicon")], done.err
    assert joining(s, key="lexicon") in printed_nexts(done.err), done.err
