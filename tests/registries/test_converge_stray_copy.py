"""A copy of a Ledger pushed under another name stops no clone, or the one Registry it concerns (ADR-1.2). Whoever may
push puts the head of `dec`'s Ledger under another name of `refs/tessera/alloc/`; each command is judged in a clone that
had fetched before that push and in one made after. The numbers that such a copy alone holds are judged in
test_ledger_stray_copy_numbers.py."""

from __future__ import annotations

import pytest

from support.question import answered, at_a_console
from support.restore import hand_commit
from support.stale import cloned
from support.straycopy import (ABOVE, ALLOC, BASE, CHECK, CLONES, CONVERGE, FETCH, FREE, HEAD, MINT, NOTES, OTHER, REGRESSED, RULINGS, SAME,
                               Stray, answer, local, marked, nexts, refused_at, stray, undeclared,
                               withdrawn)
from support.unfetched import declared
from support.world import World
from tessr.engine.service import Service
from tessr.foundation.gitio import Git, serve

BAK, NOTED = ALLOC + "dec-bak", ALLOC + "notes"
both = pytest.mark.parametrize("which", CLONES)
STARTS = (("mint", "notes", "x"), CONVERGE, (*CONVERGE, "--new-ledger", "notes"))
LANDED = {"a document landed": {"docs/notes/NOTE-1.md": "# NOTE-1 — Tide\n\nA text.\n"},
          "a number cited": {"README.md": "It follows NOTE-9.\n"}}
READS = (CHECK, ("check", "--tree", "staged"), ("check", "--tree", "default"), ("resolve", "DEC-1"), ("brief", "DEC-1"))


def lines(text: str, *said: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if any(one in line for one in said)]


# -- under a name that nobody declares --------------------------------------------------------------------------------

@both
@pytest.mark.parametrize("what", ["no copy", "the head", "an ancestor", "a tag", "a tag of a tag"])
def test_a_copy_under_a_name_nobody_declares_changes_no_exit_code(world, what, which):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = stray(world)
    commit = {"no copy": None, "an ancestor": s.behind()}.get(what, s.head)
    if commit:
        for _ in range(what.count("tag")):
            commit = s.tagged(commit)
        s.put("dec-bak", commit)
    repo, before = s.clone(which), s.at("dec-bak")
    # The clone that had fetched meets the copy in a command that writes, the new one in a fetch.
    order = SAME if which == "new" else (MINT, OTHER, CONVERGE, FETCH, CHECK)
    assert s.answers(repo, *order) == FREE
    assert [path.stem for path in sorted((repo / "docs").glob("*/*-[24].md"))] == ["DEC-2", "DEC-4", "RLG-2"]
    assert s.at("dec-bak") == before, "a copy is left as it was pushed"
    human, copies = s.ok(repo, "status").out, s.copies(repo)
    if commit is None:
        assert copies == [] and "it holds the ledger of" not in human
        return
    assert lines(human, BAK) == [f"undeclared ref {BAK}: it holds the ledger of dec"]
    counter = 2 if what == "an ancestor" else 3
    assert [{name: one[name] for name in ("registry", "ref", "counter", "of", "contained")} for one in copies] == [
        {"registry": "dec-bak", "ref": BAK, "counter": counter, "of": "dec", "contained": True}], copies
    if "tag" not in what:
        assert copies[0]["ledger"] == commit
    whole = s.ok(repo, "status", "--json").json()
    assert whole["undeclared"] == [] and {one["registry"] for one in whole["registries"]} == {"dec", "rulings"}, whole


@pytest.mark.parametrize("key", ["dec-bak", "notes"])
@pytest.mark.parametrize("what", ["a tree", "a tag of a tree", "a blob", "a tag of a blob"])
def test_a_ref_that_leads_to_no_commit_is_no_ledger(world, what, key):
    # refs: AC-draft-5339d3-1, ADR-1.2
    """`git push origin '<head>^{tree}:<ref>'`: the files are those of `dec`'s Ledger, and no commit holds them. Each command
    answers as over a commit that is no Ledger, in the clone that had fetched before and in a new one."""
    s = with_notes(world)
    commands = (FETCH, *READS, MINT, OTHER, *STARTS[:2])

    def told(repo) -> tuple[dict, list[str]]:
        found = s.answers(repo, *commands)
        return found, lines(s.ok(repo, "status").out, f"undeclared ref {ALLOC}")

    s.put(key, world.git(s.remote, "rev-parse", "main"))
    meant = told(s.clone("meant"))
    assert all(meant[0][argv] == (0, []) for argv in (FETCH, MINT, OTHER)), meant
    held = world.git(s.remote, "rev-parse", f"{s.head}^{{tree}}" if "tree" in what else f"{s.head}:registry")
    value = s.put(key, s.tagged(held) if "tag" in what else held)
    for which in CLONES:
        repo = s.clone(which)
        assert told(repo) == meant, which
        assert s.copies(repo) == [], which
        purged = s.run(repo, "ledger", "purge", key, "--plan")
        assert purged.code == 1 and "E-ENGINE-INTERNAL" not in purged.err, purged.out + purged.err
    assert s.at(key) == value, "it is left untouched"


def test_a_clone_of_depth_1_answers_as_with_no_copy(world):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = stray(world)
    plain = s.answers(cloned(world, s.remote, "plain", "--depth=1", fetched=False), *SAME)
    s.put("dec-bak", s.head)
    shallow = cloned(world, s.remote, "shallow", "--depth=1", fetched=False)
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    assert s.answers(shallow, *SAME) == plain
    assert [(one["ref"], one["of"]) for one in s.copies(shallow)] == [(BAK, "dec")]


def ended(s: Stray, end: str) -> None:
    if end == "declared":
        s.put("dec-bak", None)
        s.land(BASE + declared("dec-bak", "BAK"), {}, "Declare dec-bak")
        return
    s.put("dec-bak", {"deleted": None, "set back": s.behind(), "another ledger": s.at("rulings"),
                      "no ledger": s.world.git(s.remote, "rev-parse", "main")}[end])


@pytest.mark.parametrize("end", ["deleted", "declared", "set back", "another ledger", "no ledger"])
def test_the_end_of_a_copy_stops_no_clone_that_had_fetched_it(world, end):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-2.2
    """`marked` stands for a clone whose fetch a build made that marks a copy."""
    s = stray(world)
    s.put("dec-bak", s.head)
    repos = {"early": s.early, "marked": s.clone("marked")}
    for repo in repos.values():
        s.ok(repo, *FETCH)
        assert s.world.git(repo, "rev-parse", "refs/tessera/fetched/origin/dec-bak") == s.head
    marked(repos["marked"], "dec-bak", s.head, 3)
    ended(s, end)
    if end == "declared":
        world.git(repos["marked"], "pull", "-q", "origin", "main")
    commands = [argv for argv in SAME if (end, argv) != ("declared", CONVERGE)]
    found = {name: s.answers(repo, *commands) for name, repo in repos.items()}
    assert found == {name: {argv: (0, []) for argv in commands} for name in repos}


def test_a_fetch_drops_a_mark_on_a_copy_before_git_can_prune_its_commit(world):
    # refs: ADR-1.2, ADR-2.2
    s = stray(world)
    copy = s.put("dec-bak", s.rootless(s.head))
    s.ok(s.early, *FETCH)
    marked(s.early, "dec-bak", copy, 3)
    s.ok(s.early, *FETCH)
    s.put("dec-bak", None)
    s.ok(s.early, *FETCH)
    world.git(s.early, "reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
    world.git(s.early, "gc", "-q", "--prune=now")
    assert world.git(s.early, "cat-file", "-t", copy, check=False) == "", "the premise: git pruned the copy"
    assert s.answers(s.early, *SAME) == FREE


def test_a_fetch_asks_git_no_more_times_for_more_copies(world, monkeypatch):
    # refs: ADR-1.2
    """The heads of the copies, each of its own commit, are read together: in the fetch that brings them, and in the next."""
    s = stray(world)
    asked = []
    for name in ("objects", "stored", "run"):
        def counted(self, *args, real=getattr(Git, name), **options):
            asked.append(args)
            return real(self, *args, **options)
        monkeypatch.setattr(Git, name, counted)

    def cost(name: str, copies: int) -> list[int]:
        for at in range(copies):
            made = hand_commit(world, s.remote, s.head, {"minter": f"{name}{at} 1\n"})
            world.git(s.remote, "update-ref", f"{ALLOC}{name}-{at}", made)
        repo = s.clone(name)
        service = Service(repo)
        counts = []
        for _ in range(2):
            asked.clear()
            assert serve(lambda: service.fetch(plan_only=False))["mode"] == "remote"
            counts.append(len(asked))
        return counts

    few, many = cost("few", 2), cost("many", 30)
    assert all(more <= less + 2 for less, more in zip(few, many)), (few, many)


def test_a_mark_whose_commit_git_pruned_counts_as_before(world):
    # refs: ADR-1.2, ADR-2.2
    """Nothing in the clone says whose Ledger that commit was."""
    s = stray(world)
    pruned = s.rootless(s.head)
    assert world.git(s.early, "cat-file", "-t", pruned, check=False) == "", "the premise: the clone lacks it"
    marked(s.early, "dec-bak", pruned, 3)
    assert answer(s.run(s.early, *FETCH)) == (1, [(REGRESSED, BAK)])


# -- under a declared key ---------------------------------------------------------------------------------------------

def with_notes(world: World, landed: str = "a document landed", make=stray) -> Stray:
    """`notes` declared and landed, without a Ledger."""
    s = make(world)
    s.land(BASE + NOTES, LANDED[landed], "Declare the notes")
    return s


def read(s: Stray, repo) -> dict:
    """What each command that only reads says: its exit code and its findings, or its whole answer."""
    said = {}
    for argv in READS:
        result = s.run(repo, *argv, *(("--json",) if argv[0] == "check" else ()))
        found = result.json() if argv[0] == "check" else {}
        said[argv] = (result.code, found.get("errors", found.get("error")) if found else result.out + result.err)
    return said


@pytest.mark.parametrize("landed", LANDED)
def test_a_copy_under_a_declared_key_changes_no_read_and_no_other_mint(world, landed):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-8.2
    s = with_notes(world, landed)
    s.ok(s.early, *FETCH)
    meant = read(s, s.early)
    listed = s.ok(s.early, "status", "--json").json()["registries"]
    assert meant["resolve", "DEC-1"][0] == meant["brief", "DEC-1"][0] == 0, meant
    s.put("notes", s.head)
    for which in CLONES:
        repo = s.clone(which)
        s.ok(repo, *FETCH)
        assert read(s, repo) == meant, which
        assert s.ok(repo, "status", "--json").json()["registries"] == listed, f"{which}: a counter of dec's is no counter of notes'"
        assert [(one["registry"], one["of"], one["contained"]) for one in s.copies(repo)] == [("notes", "dec", True)]
        human = s.ok(repo, "status").out
        assert lines(human, NOTED) == [f"ref {NOTED}: it holds the ledger of dec"], human
    for repo in (s.early, s.world.root / "new"):
        assert s.answers(repo, MINT, OTHER) == {MINT: (0, []), OTHER: (0, [])}
    assert s.at("notes") == s.head


@both
def test_a_copy_under_a_declared_key_stops_that_registry_alone_until_its_printed_deletion(world, which):
    # refs: AC-draft-5339d3-1, ADR-1.2, UGD-16.2
    s = with_notes(world)
    meant = s.answers(s.early, *STARTS[:2])
    assert {code for code, _ in meant.values()} == {1}, "the premise: a Ledger nobody gave the word for"
    s.put("notes", s.head)
    repo = s.clone(which)
    refused_at(s, repo, STARTS, NOTED, s.lone("notes", s.head))
    s.ok(repo, *OTHER)
    s.printed(repo, s.deletion("notes", s.head))
    assert s.at("notes") is None
    assert s.answers(repo, *STARTS[:2]) == meant
    s.ok(repo, *STARTS[2])
    assert s.given(repo, "notes") == "NOTE-2"
    assert s.copies(repo) == []


@pytest.mark.parametrize("key", ["dec-bak", "notes"])
def test_a_plan_a_sync_and_a_retirement_answer_beside_a_copy(world, key):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = with_notes(world)
    commands = (("sync",), ("retire", "--now", "DEC-1", "--force", "--reason", "done"), (*MINT, "--plan"), (*OTHER, "--plan"))
    meant = s.answers(s.clone("meant"), *commands)
    s.put("dec", s.head)
    assert meant[commands[1]] == (0, []), meant
    s.put(key, s.head)
    repo = s.clone("new")
    s.ok(repo, *FETCH)
    refused = ("mint", "notes", "x", "--plan")
    if key == "notes":
        refused_at(s, repo, [refused], NOTED, s.lone("notes", s.head))
    else:
        assert answer(s.run(repo, *refused)) == (1, [("E-ALLOC-ABSENT", NOTED)])
    assert s.answers(repo, *commands) == meant
    assert s.at(key) == s.head


@both
def test_the_purge_of_a_copy_prints_its_deletion(world, which):
    # refs: AC-draft-5339d3-1, ADR-13.2, UGD-16.2
    s = stray(world)
    s.put("dec-bak", s.head)
    repo = s.clone(which)
    refused_at(s, repo, [("ledger", "purge", "dec-bak", "--plan")], BAK, s.lone("dec-bak", s.head))
    s.printed(repo, s.deletion("dec-bak", s.head))
    assert s.at("dec-bak") is None and s.at("dec") == s.head


def test_the_purge_of_a_copy_whose_name_is_no_key_prints_its_deletion(world):
    # refs: AC-draft-5339d3-1, ADR-13.2
    s = stray(world)
    names = ("x;y", "dec.bak", "DEC-BAK", "v/dec")
    for name in names:
        s.put(name, s.head)
    s.ok(s.early, *MINT)
    for name in names:
        result = s.run(s.early, "ledger", "purge", name, "--plan")
        assert result.code == 1 and f"error[{REGRESSED}]: {ALLOC}{name}: " in result.err, result.out + result.err
        said, _, line = nexts(result)[0].partition(": ")
        assert said == "delete that copy", result.err
        s.printed(s.early, line)
        assert s.at(name) is None, line
    assert set(s.held()) == {ALLOC + "dec", ALLOC + "rulings"}


@pytest.mark.parametrize("named", ["", "-rf"], ids=["empty", "an option"])
def test_a_copy_whose_head_names_no_possible_key_stops_nothing_and_goes_by_its_deletion(world, named):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = stray(world)
    copy = s.put("dec-bak", hand_commit(world, s.remote, s.head, {"registry": f"{named}\n"}))
    assert s.answers(s.early, *SAME) == FREE
    purge = ("ledger", "purge", "dec-bak", "--plan")
    refused_at(s, s.early, [purge], BAK, s.lone("dec-bak", copy))
    for said in (s.ok(s.early, "status").out, s.run(s.early, *purge).err):
        assert f"the ledger of {named or 'no key'}" in said, said
    s.printed(s.early, s.deletion("dec-bak", copy))
    assert s.at("dec-bak") is None


@pytest.mark.parametrize("held", ["a blob", "a copy"])
def test_a_ref_below_a_key_is_named_as_what_keeps_its_ledger_from_starting(world, held):
    # refs: AC-draft-5339d3-1, ADR-1.2
    """git holds no ref `a` beside a ref `a/b`."""
    s = with_notes(world)
    value = s.put("notes/x", s.head if held == "a copy" else world.git(s.remote, "rev-parse", f"{s.head}:registry"))
    repo = s.clone("new")
    s.ok(repo, *OTHER)
    result = s.run(repo, *STARTS[2])
    assert result.code != 0 and f"{ALLOC}notes/x" in result.err, result.out + result.err
    following, = nexts(result)
    assert s.deletion("notes/x", value) in following, following
    s.ok(repo, *OTHER)
    s.printed(repo, s.deletion("notes/x", value))
    s.ok(repo, *STARTS[2])
    assert s.given(repo, "notes") == "NOTE-2"


def test_the_purge_of_a_declared_registry_whose_ref_holds_a_copy_stays_refused_as_declared(world):
    # refs: ADR-13.2
    s = with_notes(world)
    s.put("notes", s.head)
    assert answer(s.run(s.early, "ledger", "purge", "notes", "--plan")) == (1, [("E-PURGE-DECLARED", "registries.notes")])


def test_a_copy_forced_over_a_ledger_leaves_the_way_back_to_it(world):
    # refs: AC-draft-5339d3-1, AC-627, ADR-1.2
    s = with_notes(world, "a number cited")
    s.ok(s.early, *STARTS[2])
    assert s.given(s.early, "notes") == "NOTE-1"
    lost = s.at("notes")
    s.put("notes", s.head)
    refused_at(s, s.early, [MINT, STARTS[0]], NOTED, s.lone("notes", s.head))
    fresh = s.clone("new")
    refused_at(s, fresh, [STARTS[0]], NOTED, s.lone("notes", s.head))
    s.ok(fresh, *MINT)
    s.printed(s.early, s.deletion("notes", s.head))
    asked = at_a_console(world, s.early, *CONVERGE, typed="y\n")
    assert asked.code == 0 and "[y/N]" in asked.err, asked.out + asked.err
    assert s.at("notes") == lost and s.given(s.early, "notes") == "NOTE-2"


def test_the_printed_deletion_of_a_tag_names_the_tag(world):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = stray(world)
    tag = s.put("dec-bak", s.tagged(s.head))
    refused_at(s, s.early, [("ledger", "purge", "dec-bak", "--plan")], BAK, s.lone("dec-bak", tag))
    s.printed(s.early, s.deletion("dec-bak", tag))
    assert s.at("dec-bak") is None


# -- the Ledger is gone and a copy of it is left ----------------------------------------------------------------------

RESTARTS = (MINT, CONVERGE, (*CONVERGE, "--new-ledger", "dec"))


@pytest.mark.parametrize("where", ["whole", "depth 1", "another prefix"])
def test_a_lost_ledger_is_not_started_over_its_copy(world, where):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-2.2
    s = stray(world)
    s.put("dec-bak", s.head)
    s.put("dec", None)
    if where == "another prefix":
        s.land(HEAD + declared("dec", "DCN") + RULINGS, {}, "Another prefix")
    options = ("--depth=1",) if where == "depth 1" else ()
    repo = cloned(world, s.remote, "new", *options, fetched=False)
    s.ok(repo, *OTHER)
    refused_at(s, repo, RESTARTS, BAK, s.choice("dec-bak", s.head, floor=f" {ABOVE}"))
    before = s.held()
    asked = at_a_console(world, repo, *CONVERGE, typed="y\n")
    assert asked.code == 1 and REGRESSED in asked.err and "[y/N]" not in asked.err, asked.out + asked.err
    assert s.held() == before


def test_the_printed_reset_brings_a_lost_ledger_back_from_its_copy(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-13.2
    s = stray(world)
    s.put("dec-bak", s.head)
    s.put("dec", None)
    repo = s.clone("new")
    following, = nexts(s.run(repo, *MINT))
    line = following.split(": ", 1)[1].split("; if they are not: ")[0].replace(ABOVE, "--floor 5")
    assert line == f"tessr ledger reset dec --include {s.head} --floor 5 --plan"
    s.printed(repo, line)
    s.reset(repo, "--include", s.head, "--floor", "5")
    assert [s.given(repo), s.given(repo)] == ["DEC-6", "DEC-7"]
    assert [one["contained"] for one in s.copies(repo)] == [True]


def test_the_clone_that_saw_the_lost_ledger_puts_it_back_as_with_no_copy(world):
    # refs: AC-draft-5339d3-1, AC-627, ADR-2.2
    s = stray(world)
    s.put("dec", None)
    meant = s.run(s.early, *CONVERGE)
    assert meant.code == 1, meant.out
    s.put("dec-bak", s.head)
    found = s.run(s.early, *CONVERGE)
    assert (found.code, found.out, found.err) == (meant.code, meant.out, meant.err)
    asked = at_a_console(world, s.early, *CONVERGE, typed="y\n")
    assert asked.code == 0 and "[y/N]" in asked.err, asked.out + asked.err
    assert s.at("dec") == s.head and s.given(s.early) == "DEC-4"


def test_of_several_copies_of_a_lost_ledger_the_greatest_is_named(world):
    # refs: ADR-1.2
    """`dec-a` is behind, `dec-b` and `dec-c` stand on the same head."""
    s = stray(world)
    for key, commit in (("dec-a", s.behind()), ("dec-c", s.head), ("dec-b", s.head), ("dec", None)):
        s.put(key, commit)
    refused_at(s, s.clone("new"), [MINT], ALLOC + "dec-b", s.choice("dec-b", s.head, floor=f" {ABOVE}"))


# -- a prefix that only a copy records --------------------------------------------------------------------------------

def test_a_prefix_that_only_a_copy_records_is_not_taken(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, UGD-20
    s = stray(world)
    last = withdrawn(s)
    repo = s.clone("new")
    s.ok(repo, *FETCH)
    world.write_config(repo, HEAD + RULINGS + declared("plans", "DEC"))
    world.git(repo, "add", "-A")
    assert answer(s.run(repo, "check", "--tree", "staged")) == (0, [])
    world.git(repo, "commit", "-q", "-m", "Declare the plans")
    world.git(repo, "push", "-q", "origin", "main")
    before = s.held()
    for argv in (("mint", "plans", "x"), CONVERGE, (*CONVERGE, "--new-ledger", "plans")):
        result = s.run(repo, *argv)
        assert answer(result) == (1, [("E-CONVERGE-PREFIX", "registries.plans.prefix")]), f"{argv}: {result.err}"
        assert nexts(result) == ["choose another prefix"], result.err
    assert s.held() == before
    s.ok(repo, *OTHER)
    purge = s.run(repo, "ledger", "purge", "dec-bak", "--plan")
    assert answer(purge) == (1, [(REGRESSED, BAK)]), purge.out + purge.err
    ours, theirs = nexts(purge)[0].split("; if they are not: ")
    assert ours.startswith("if those numbers are this repository's: declare dec again and land it"), purge.err
    assert theirs == s.deletion("dec-bak", last)


def test_a_copy_at_the_ref_of_a_registry_is_named_before_the_prefix_it_records(world):
    # refs: ADR-1.2
    s = stray(world)
    last = withdrawn(s)
    s.put("dec-bak", None)
    s.put("plans", last)
    s.land(HEAD + RULINGS + declared("plans", "DEC"), {}, "Declare the plans")
    repo = s.clone("new")
    result = s.run(repo, "mint", "plans", "x")
    assert answer(result) == (1, [(REGRESSED, ALLOC + "plans")]), result.out + result.err
    assert nexts(result)[0].endswith(f"; if they are not: {s.deletion('plans', last)}"), result.err
    s.ok(repo, *OTHER)


# -- a clone's own ref, and Local mode --------------------------------------------------------------------------------

def test_a_clone_publishes_no_copy_that_its_own_ref_holds(world):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-2.2
    s = with_notes(world)
    repo = s.early
    world.git(repo, "update-ref", NOTED, s.head)
    before = s.held()
    for argv in STARTS[:2]:
        result = s.run(repo, *argv)
        assert answer(result) == (1, [(REGRESSED, NOTED)]), f"{argv}: {result.out}{result.err}"
        assert nexts(result) == [f"delete that copy: git update-ref -d {NOTED} {s.head}"], result.err
        assert s.held() == before, argv
    s.ok(repo, *OTHER)
    assert s.at("notes") is None
    s.printed(repo, f"git update-ref -d {NOTED} {s.head}")
    s.ok(repo, *STARTS[2])
    assert s.given(repo, "notes") == "NOTE-2"


def test_a_copy_in_local_mode_stops_no_command(world):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = local(world)
    s.put("dec-bak", s.head)
    commands = (CHECK, MINT, OTHER, CONVERGE)
    assert s.answers(s.author, *commands) == {argv: (0, []) for argv in commands}
    assert lines(s.ok(s.author, "status").out, BAK) == [f"undeclared ref {BAK}: it holds the ledger of dec"]
    assert [(one["of"], one["contained"]) for one in s.copies(s.author)] == [("dec", True)]
    refused_at(s, s.author, [("ledger", "purge", "dec-bak", "--plan")], BAK, s.lone("dec-bak", s.head))
    s.printed(s.author, s.deletion("dec-bak", s.head))
    assert s.at("dec-bak") is None


def test_a_copy_in_local_mode_stops_the_registry_whose_key_it_takes(world):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = with_notes(world, make=local)
    s.put("notes", s.head)
    refused_at(s, s.author, STARTS, NOTED, s.lone("notes", s.head))
    assert s.answers(s.author, MINT, OTHER) == {MINT: (0, []), OTHER: (0, [])}
    s.printed(s.author, s.deletion("notes", s.head))
    s.ok(s.author, *STARTS[2])
    assert s.given(s.author, "notes") == "NOTE-2"


def test_a_lost_ledger_in_local_mode_is_not_started_over_its_copy(world):
    # refs: AC-draft-5339d3-1, ADR-1.2
    s = local(world)
    s.put("dec-bak", s.head)
    s.put("dec", None)
    (s.author / ".git/tessera/high-water.json").unlink(missing_ok=True)
    refused_at(s, s.author, RESTARTS, BAK, s.choice("dec-bak", s.head, floor=f" {ABOVE}"))
    s.ok(s.author, *OTHER)


def test_another_remote_s_copy_is_no_ledger_to_fetch_in_local_mode(world):
    # refs: ADR-1.2, ADR-2.2
    s = local(world)
    s.put("dec", None)
    meant = s.run(s.author, *CONVERGE)
    assert meant.code == 1 and "git fetch" not in meant.err, meant.out + meant.err
    world.git(s.author, "update-ref", "refs/tessera/fetched/upstream/dec", s.at("rulings"))
    found = s.run(s.author, *CONVERGE)
    assert (found.code, found.out, found.err) == (meant.code, meant.out, meant.err)


# -- what stays as it was ---------------------------------------------------------------------------------------------

AS_NAMES = """
[global]
key = "notes"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
"""


def test_init_refuses_the_key_and_the_prefix_that_a_copy_takes(world):
    # refs: ADR-1.2
    s = stray(world)
    undeclared(s)
    for key, commit in (("dec-bak", s.head), ("dec", None), ("rulings", None)):
        s.put(key, commit)
    repo = s.clone("new")
    world.git(repo, "fetch", "-q", "origin", f"+{ALLOC}*:refs/tessera/fetched/origin/*")
    result = at_a_console(world, repo, "init", typed="\n\ny\ndec-bak\nplans\nDEC\nPLAN\n\n\n")
    assert result.code == 0, result.out + result.err
    assert (result.out + result.err).count(BAK) == 2, result.out + result.err
    drafted = (repo / ".tessera/registries.toml").read_text("utf-8")
    assert "[registries.plans]" in drafted and 'prefix = "PLAN"' in drafted and "DEC" not in drafted, drafted


@pytest.mark.parametrize("declares", ["nobody declares it", "the other kind of registry"])
def test_another_repository_s_ledger_under_the_key_it_names_is_no_copy(world, declares):
    # refs: AC-draft-5339d3-1, AC-129, AC-623, ADR-1.2
    s = stray(world)
    if declares == "the other kind of registry":
        s.land(BASE + AS_NAMES, {"docs/lexicon.md": "# Names\n\n| Name |\n|---|\n"}, "Declare the names")
    elsewhere = world.repo("elsewhere")
    world.write_config(elsewhere, HEAD + NOTES, "")
    world.commit_all(elsewhere, "configuration")
    assert answered(world, elsewhere, *CONVERGE).code == 0
    assert s.given(elsewhere, "notes") == "NOTE-1"
    world.git(elsewhere, "push", "-q", str(s.remote), f"{NOTED}:{NOTED}")
    for which in CLONES:
        repo = s.clone(which)
        assert s.answers(repo, MINT, OTHER) == dict.fromkeys((MINT, OTHER), (1, [("E-CONVERGE-REMOVED", NOTED)])), which
        s.ok(repo, *FETCH)
        assert s.copies(repo) == [], which
