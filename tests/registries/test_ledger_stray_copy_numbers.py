"""No number is given twice where a copy of a Ledger under another name is in view, and no line that `tessr` prints throws
away the last record of one (ADR-1.2, ADR-2.2). `dec` was set back from `DEC-4`, which never landed, to `DEC-3`, and
`dec-bak` holds the head at `DEC-4`, unless a test says otherwise."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.held import notice, passed, said
from support.installed import run_line
from support.question import at_a_console
from support.stale import cloned
from support.restore import hand_commit
from support.straycopy import (ABOVE, ALLOC, BASE, CHECK, CONVERGE, DOCUMENTS, FETCH, HEAD, MINT, NOTES, OTHER, RULINGS, Stray,
                               answer, cleared, local, nexts, past_the_horizon, refused_at, stray, undeclared, withdrawn)
from support.unfetched import LEXICON, NAMES
from support.world import write_lf

BAK = ALLOC + "dec-bak"
PURGE = ("ledger", "purge", "dec-bak", "--plan")
START = (*CONVERGE, "--new-ledger", "dec")


def beyond(world, rootless: bool = False, built_here: bool = False) -> tuple[Stray, str]:
    """The remote as this file says; `rootless`, the copy shares no commit with the Ledger. `built_here`, not copied from a
    template: a copied clone draws an id of its own, so it is not the one that gave the last number, which pushes first."""
    if built_here:
        world.templates = None
    s = stray(world)
    lost = s.set_back()
    return s, s.put("dec-bak", s.rootless(lost) if rootless else lost)


def partial(s: Stray) -> Path:
    s.world.git(s.remote, "config", "uploadpack.allowFilter", "true")
    return cloned(s.world, s.remote, "partial", "--filter=blob:none", fetched=False)


def test_a_copy_that_its_ledger_does_not_contain_is_named_and_stops_nobody(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, UGD-21
    s, lost = beyond(world)
    repo = s.clone("new")
    assert s.answers(repo, FETCH, CHECK, OTHER) == dict.fromkeys((FETCH, CHECK, OTHER), (0, []))
    line, = [line for line in s.ok(repo, "status").out.splitlines() if BAK in line]
    assert line.startswith(f"undeclared ref {BAK}: it holds the ledger of dec"), line
    assert line.endswith(f"at counter 4, which {ALLOC}dec does not contain"), line
    assert s.copies(repo) == [{"registry": "dec-bak", "ref": BAK, "ledger": lost, "counter": 4, "of": "dec",
                               "contained": False}]


@pytest.mark.parametrize("where", ["new", "partial", "the clone that gave the last", "new, no commit shared"])
def test_a_mint_passes_over_the_numbers_of_a_copy(world, where):
    # refs: AC-draft-5339d3-1, AC-636, ADR-2.2
    last = where == "the clone that gave the last"
    s, copy = beyond(world, rootless=where not in ("new", "partial"), built_here=last)
    if last:
        repo = s.author
        s.ok(repo, *FETCH)
    else:
        repo = partial(s) if where == "partial" else s.clone("new")
    minted = s.ok(repo, *MINT)
    assert minted.out.startswith("DEC-5\t"), minted.out
    assert said(minted) == [notice(copy, "DEC-4", key="dec")], minted.err
    assert s.given(repo) == "DEC-6" and s.at("dec-bak") == copy


def test_a_mint_s_answer_gives_the_numbers_it_passes_over(world):
    # refs: AC-draft-5339d3-1, AC-636, ADR-2.2
    s, copy = beyond(world)
    answered = s.ok(s.clone("new"), *MINT, "--json").json()
    assert (answered["id"], answered.get("passed_over")) == ("DEC-5", [passed(copy, "DEC-4", key="dec")]), answered


def test_a_mint_in_local_mode_passes_over_the_numbers_of_a_copy(world):
    # refs: AC-draft-5339d3-1, ADR-2.2
    s = local(world)
    copy = s.put("dec-bak", s.set_back())
    (s.author / ".git/tessera/high-water.json").unlink()
    (s.author / "docs/dec/DEC-4.md").unlink()
    minted = s.ok(s.author, *MINT)
    assert minted.out.startswith("DEC-5\t"), minted.out
    assert said(minted) == [notice(copy, "DEC-4", key="dec").replace("origin's ledger", "this clone's ledger")], minted.err
    s.put("dec-bak", s.rootless(copy))
    s.put("dec", s.head)
    (s.author / ".git/tessera/high-water.json").unlink()
    (s.author / "docs/dec/DEC-5.md").unlink()
    answered = s.ok(s.author, *MINT, "--json").json()
    assert answered["id"] == "DEC-5" and answered["passed_over"][0]["remote"] is None, answered


def test_no_clone_that_has_a_copy_in_view_gives_a_number_twice(world):
    # refs: AC-draft-5339d3-1, ADR-2.2
    s, _ = beyond(world, rootless=True, built_here=True)
    s.ok(s.early, *FETCH)
    s.ok(s.author, *FETCH)
    repos = [s.early, s.author, s.clone("new"), partial(s)]
    given = [s.given(repo) for _ in range(2) for repo in repos]
    assert given == [f"DEC-{number}" for number in range(5, 13)]


@pytest.mark.parametrize("rootless", [False, True], ids=["its history", "no commit shared"])
def test_an_adoption_is_refused_a_number_that_a_copy_records_for_another_document(world, rootless):
    # refs: AC-draft-5339d3-1, ADR-2.2
    """The mint that the copy records wrote `DEC-4.md`; a template landed since numbers the file adopted here."""
    s, _ = beyond(world, rootless)
    s.land(BASE.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n'), {}, "A template")
    repo = s.clone("new")
    write_lf(repo / "docs/dec/DEC-4-harbour.md", "# DEC-4 — Harbour\n\nAnother text.\n")
    result = s.run(repo, "adopt", "docs/dec/DEC-4-harbour.md")
    assert (result.code, [code for code, _ in answer(result)[1]]) == (1, ["E-ADOPT-NUMBER-TAKEN"]), result.out + result.err
    assert s.at("dec") == s.head


def test_a_reset_asks_about_a_copy_that_it_would_leave_out(world):
    # refs: ADR-2.2, ADR-13.2
    s, copy = beyond(world, rootless=True)
    repo = s.clone("new")
    s.ok(repo, *FETCH)
    result = s.run(repo, "ledger", "reset", "dec", "--plan")
    assert result.code == 1 and "error[E-RESET-HISTORY]" in result.err and copy in result.err, result.out + result.err


def test_a_ledger_behind_its_copy_is_not_put_back_as_the_clone_saw_it(world):
    # refs: ADR-1.2, ADR-2.2
    """The clone saw the Ledger at `DEC-3`; put back there, it would give `DEC-4` again."""
    s, copy = beyond(world, rootless=True)
    s.put("dec", None)
    asked = at_a_console(world, s.early, *CONVERGE, typed="y\n")
    assert asked.code == 1 and copy in asked.err and "[y/N]" not in asked.err, asked.out + asked.err
    assert s.at("dec") is None


def test_a_clone_that_pushes_before_it_reads_gives_one_number_of_a_copy_at_most(world):
    # refs: AC-draft-5339d3-1, AC-475, ADR-2.2
    """The limit that the contract states: this clone gave the last number of the Ledger, and has fetched nothing since."""
    s, _ = beyond(world, built_here=True)
    assert [s.given(s.author), s.given(s.author)] == ["DEC-4", "DEC-5"]


# -- the lines printed ------------------------------------------------------------------------------------------------

def test_the_way_out_of_a_copy_beyond_its_ledger_joins_it_then_deletes_it(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-13.2
    s, copy = beyond(world)
    repo = s.clone("new")
    refused_at(s, repo, [PURGE], BAK, s.choice("dec-bak", copy))
    s.printed(repo, f"tessr ledger reset dec --include {copy} --plan")
    s.reset(repo, "--include", copy)
    s.ok(repo, *FETCH)
    assert [one["contained"] for one in s.copies(repo)] == [True]
    refused_at(s, repo, [PURGE], BAK, s.lone("dec-bak", copy))
    s.printed(repo, s.deletion("dec-bak", copy))
    assert s.at("dec-bak") is None
    minted = s.ok(s.world.clone(s.remote, "later"), *MINT)
    assert minted.out.startswith("DEC-5\t") and said(minted) == [], "the reset kept DEC-4 in the Ledger itself"


@pytest.mark.parametrize("state", ["set back since the last fetch", "the ledger is gone", "depth 1"])
def test_a_deletion_never_stands_alone_where_the_copy_alone_may_hold_a_number(world, state):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = stray(world)
    if state == "set back since the last fetch":
        repo = world.clone(s.remote, "witness")
        assert s.given(repo) == "DEC-4"
        copy = s.put("dec-bak", s.at("dec"))
        s.ok(repo, *FETCH)
        s.put("dec", s.head)
    elif state == "depth 1":
        copy = s.put("dec-bak", s.set_back())
        repo = cloned(world, s.remote, "shallow", "--depth=1", fetched=False)
    else:
        copy = s.put("dec-bak", s.head)
        s.put("dec", None)
        repo = s.clone("new")
    result = s.run(repo, *PURGE)
    floor = f" {ABOVE}" if state == "the ledger is gone" else ""
    assert result.code == 1 and nexts(result) == [s.choice("dec-bak", copy, floor=floor)], result.out + result.err


def test_a_plan_reads_the_ledger_on_the_remote_before_it_prints_a_deletion(world):
    # refs: ADR-1.2, ADR-2.2
    """git alone brought the view, which holds the Ledger at `DEC-4` and so contains the copy; the remote's was set back since."""
    s = stray(world)
    s.land(BASE + NOTES, {}, "Declare the notes")
    assert s.given(world.clone(s.remote, "witness")) == "DEC-4"
    copy = s.put("notes", s.at("dec"))
    repo = s.clone("new")
    world.git(repo, "fetch", "-q", "origin", f"+{ALLOC}*:refs/tessera/fetched/origin/*")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/loose.md", "# Loose\n\nA text.\n")
    plan = [("mint", "notes", "x", "--plan"), ("adopt", "docs/notes/loose.md", "--plan")]
    refused_at(s, repo, plan, ALLOC + "notes", s.lone("notes", copy))
    s.put("dec", s.head)
    refused_at(s, repo, plan, ALLOC + "notes", s.choice("notes", copy))


def test_the_printed_reset_joins_a_copy_whose_number_an_earlier_reset_released(world):
    # refs: ADR-1.2, ADR-13.2
    s, copy = beyond(world)
    repo = s.clone("new")
    s.reset(repo, "--floor", "4", "--unknown", "released")
    refused_at(s, repo, [PURGE], BAK, s.choice("dec-bak", copy))
    s.printed(repo, f"tessr ledger reset dec --include {copy} --plan")
    s.reset(repo, "--include", copy)
    refused_at(s, repo, [PURGE], BAK, s.lone("dec-bak", copy))
    assert s.given(repo) == "DEC-5"


@pytest.mark.parametrize("act", ["adopt", "sync"])
def test_no_number_is_given_under_a_prefix_that_only_a_copy_records(world, act):
    # refs: ADR-1.2
    """`rulings` holds its own Ledger, and takes the prefix of `dec`, withdrawn, whose last head a copy keeps."""
    s = stray(world)
    s.ok(s.author, "retire", "--now", "RLG-1", "--force", "--reason", "done")
    withdrawn(s)
    s.land(HEAD + RULINGS.replace('"RLG"', '"DEC"'), {"docs/rulings/RLG-1.md": None}, "Another prefix")
    repo = s.clone("new")
    s.ok(repo, *FETCH)
    if act == "adopt":
        (repo / "docs/rulings").mkdir(parents=True)
        write_lf(repo / "docs/rulings/loose.md", "# Loose\n\nA text.\n")
        command = ("adopt", "docs/rulings/loose.md", "--plan")
    else:
        world.git(repo, "switch", "-qc", "work")
        s.ok(repo, "draft", "start")
        s.ok(repo, "mint", "rulings", "Drafted")
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-qm", "A draft")
        command = ("draft", "stop", "--plan")
    before = s.held()
    result = s.run(repo, *command)
    assert answer(result) == (1, [("E-CONVERGE-PREFIX", "registries.rulings.prefix")]), result.out + result.err
    assert s.held() == before


def test_a_printed_deletion_removes_no_copy_that_moved_since(world):
    # refs: ADR-1.2, UGD-16.2
    s = stray(world)
    s.put("dec-bak", s.head)
    following, = nexts(s.run(s.early, *PURGE))
    assert following == s.lone("dec-bak", s.head)
    moved = s.put("dec-bak", s.set_back())
    ran = run_line(world, s.early, following.partition(": ")[2])
    assert ran.returncode != 0 and s.at("dec-bak") == moved, ran.stdout + ran.stderr


# -- a copy whose end is recorded, and a clear ------------------------------------------------------------------------

def over(world, by: str) -> tuple[Stray, str, str]:
    """The numbers of `dec` ended by a purge or by a clear at `DEC-3`, its files deleted, `dec` declared again and no
    Ledger of it; its last head, and one at `DEC-4`, which no record of that end holds."""
    s = stray(world)
    lost = s.set_back()
    if by == "purge":
        last = withdrawn(s)
        s.put("dec", last)
        s.put("dec-bak", None)
        digest = s.ok(s.author, *PURGE[:2], "dec", "--plan", "--json").json()["digest"]
        s.ok(s.author, *PURGE[:2], "dec", "--confirm", "dec", "--digest", digest)
    else:
        last = s.head
        undeclared(s)
        cleared(s, s.author)
    assert s.at("dec") is None
    s.land(BASE, dict.fromkeys(DOCUMENTS) if by == "clear" else {}, "Declare dec again")
    return s, last, lost


@pytest.mark.parametrize("by", ["purge", "clear"])
def test_a_copy_whose_end_is_recorded_holds_up_no_start(world, by):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-13.2
    s, last, _ = over(world, by)
    s.put("dec-bak", last)
    repo = s.clone("new")
    s.ok(repo, *START, *(("--new-ledger", "rulings") if by == "clear" else ()))
    minted = s.ok(repo, *MINT)
    assert minted.out.startswith("DEC-4\t") and said(minted) == [], minted.out + minted.err
    refused_at(s, repo, [PURGE], BAK, s.lone("dec-bak", last))


@pytest.mark.parametrize("by", ["purge", "clear"])
def test_a_copy_beyond_the_recorded_end_holds_up_the_start(world, by):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-13.2
    s, _, lost = over(world, by)
    s.put("dec-bak", lost)
    repo = s.clone("new")
    if by == "clear":  # its other Registry starts, whatever holds up `dec`
        s.run(repo, *CONVERGE, "--new-ledger", "rulings")
        assert s.at("rulings")
    refused_at(s, repo, [START, MINT], BAK, s.choice("dec-bak", lost, floor=f" {ABOVE}"))


def test_an_end_that_the_horizon_passed_says_nothing_of_a_later_ledger_s_copy(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-6.2, ADR-13.2
    """`dec` ended at `DEC-3`, the horizon was moved past its purge, and a second Ledger gave `DEC-1` and `DEC-2`, whose only
    trace is a copy: a start would give them again."""
    s, _, _ = over(world, "purge")
    past_the_horizon(s)
    second = s.clone("second")
    s.ok(second, *START)
    assert [s.given(second), s.given(second)] == ["DEC-1", "DEC-2"], "the premise: the horizon freed the numbers"
    copy = s.put("dec-bak", s.at("dec"))
    s.put("dec", None)
    refused_at(s, s.clone("new"), [START, MINT], BAK, s.choice("dec-bak", copy, floor=f" {ABOVE}"))


@pytest.mark.parametrize("by", ["purge", "clear"])
def test_an_end_that_the_horizon_passed_holds_for_no_copy(world, by):
    # refs: AC-draft-5339d3-1, ADR-6.2, ADR-13.2
    s, last, _ = over(world, by)
    past_the_horizon(s)
    s.put("dec-bak", last)
    refused_at(s, s.clone("new"), [MINT], BAK, s.choice("dec-bak", last, floor=f" {ABOVE}"))


def test_an_end_recorded_for_one_prefix_of_a_copy_ends_it_for_none(world):
    # refs: ADR-1.2, ADR-13.2
    """The purge recorded `DEC` alone, and the copy records another prefix beside it."""
    s, last, _ = over(world, "purge")
    copy = s.put("dec-bak", hand_commit(world, s.remote, last, {"prefixes": "DEC\nDCN\n"}))
    refused_at(s, s.clone("new"), [START, MINT], BAK, s.choice("dec-bak", copy, floor=f" {ABOVE}"))


def test_a_clear_s_plan_lists_no_row_of_a_copy(world):
    # refs: ADR-1.2, ADR-13.2
    """What a reinstall cannot rebuild is read from the Ledger, and once."""
    s = stray(world)
    s.ok(s.author, "retire", "--now", "DEC-1", "--force", "--reason", "done")
    undeclared(s)
    meant = s.ok(s.author, "setup", "clear", "--plan", "--json").json()["not_rebuilt"]
    assert [row["id"] for row in meant] == ["DEC-1"], meant
    s.put("dec-bak", s.at("dec"))
    assert s.ok(s.author, "setup", "clear", "--plan", "--json").json()["not_rebuilt"] == meant


def test_a_clear_deletes_a_copy_and_records_its_numbers(world):
    # refs: AC-draft-5339d3-1, ADR-13.2
    s, _ = beyond(world)
    undeclared(s)
    printed = cleared(s, s.clone("new"))
    assert set(s.held()) == {"refs/tessera/cleared"}
    counters = world.ledger_file(s.remote, "refs/tessera/cleared", "counters").splitlines()
    assert [line.split("\t")[:2] for line in counters] == [["DEC", "4"], ["RLG", "1"]]
    assert "tessr ledger reset dec-bak" not in printed, printed
    back = "if main declares dec again: git pull origin main && "
    assert printed.count(f"{back}tessr ledger reset dec --plan --include {s.head} --floor 4") == 2, printed


# -- the Global registry ----------------------------------------------------------------------------------------------

def test_a_copy_of_the_global_registry_s_ledger_is_read_as_any_other(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-2.2
    s = stray(world)
    s.land(BASE + NAMES, {"docs/lexicon.md": LEXICON}, "Declare the names")
    s.ok(s.early, *CONVERGE, "--new-ledger", "aaa")

    def bound(repo: Path, name: str) -> str:
        return s.ok(repo, "mint", "aaa", name, "--json").json()["id"]

    assert bound(s.early, "Keel") == "WORD-1"
    kept = s.at("aaa")
    assert bound(s.early, "Quay") == "WORD-2"
    copy = s.put("aaa-bak", s.at("aaa"))
    s.put("aaa", kept)
    repo = s.clone("new")
    assert s.answers(repo, FETCH, CHECK, OTHER) == dict.fromkeys((FETCH, CHECK, OTHER), (0, []))
    assert [(one["of"], one["counter"], one["contained"]) for one in s.copies(repo)] == [("aaa", 2, False)]
    assert bound(repo, "Tide") == "WORD-3"
    s.put("aaa", None)
    following = s.choice("aaa-bak", copy, of="aaa", floor=f" {ABOVE}")
    refused_at(s, s.clone("later"), [("mint", "aaa", "Sail")], ALLOC + "aaa-bak", following)
