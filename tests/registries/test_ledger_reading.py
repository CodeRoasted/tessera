"""AC-draft-ac9003-2: while this clone's view of a Ledger is neither at nor after the newest head this clone saw, no
answer rests on it, and a fetch that brings one ends the refusal (ADR-2.2, rule 1). Every remote is a local bare
repository.

`Lost`: clone A's mark of `adr` is the head S, where DOC-1 is retired and DOC-2 bound, both landed; then the remote's
ledger of `adr` is deleted, replaced by another history that gives DOC-1 and DOC-2 to other documents, or rewound."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.check import shim
from support.mcp import CLIENT, Mcp
from support.view import ok
from support.world import Result, run_bounded
from support.world import write_lf as _write_lf

ADR, NOTES = "refs/tessera/alloc/adr", "refs/tessera/alloc/notes"
VIEW = "refs/tessera/fetched/origin/adr"
FETCH = "tessr system fetch"
RESET = "tessr ledger reset adr --plan"
STUCK = ("; if you may not push, ask the repository's owner to repair it, and take a fresh clone if they leave it as it is")
ONE = f"""\
schema = 15

[project]
name = "acme"

[mcp]
clients = ["{CLIENT}"]

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
TWO = ONE + """
[registries.notes]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
GATES = [("check",), ("check", "--tree", "default"), ("check", "--tree", "staged"), ("system", "pre-commit"),
         ("resolve", "DOC-1"), ("brief", "DOC-1")]


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def ran(world, repo: Path, *argv: str) -> Result:
    """`world.tessr`, and the commit hook's own command, which prints its refusal on standard output."""
    if argv != ("system", "pre-commit"):
        return world.tessr(repo, *argv)
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, capture_output=True, input=b"")
    return Result(done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8"))


def land(world, repo: Path, message: str) -> None:
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    world.git(repo, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")


@dataclass
class Lost:
    world: object
    remote: Path
    a: Path
    seen: str
    parent: str
    first: str

    def on_remote(self) -> str:
        return self.world.git(self.remote, "for-each-ref", "refs/tessera/")

    def mark(self) -> str:
        return json.loads((self.a / ".git/tessera/high-water.json").read_text("utf-8"))["adr"]["ledger"]

    def lose(self, how: str) -> None:
        if how == "deleted":
            self.world.git(self.remote, "update-ref", "-d", ADR)
        elif how == "rewound":
            self.world.git(self.remote, "update-ref", ADR, self.parent)
        else:
            self.world.git(self.remote, "update-ref", ADR, self.first)
            other = self.world.clone(self.remote, "other")
            for title in ("Other one", "Other two", "Other three"):
                ok(self.world.tessr(other, "mint", "adr", title), title)

    def put_back(self, first: str = "tessr explain E-ALLOC-ABSENT", asks: str = "tessr setup converge") -> str:
        """The `next:` of a remote that holds no Ledger of `adr`: a fork's way out, `first`, before the command whose
        question puts the Ledger back, `asks`."""
        return (f"if origin is a fork or a copy: {first}; if its ledger was deleted, the owner of these numbers puts it "
                f"back at a terminal: {asks}")

    def moved(self, by: str) -> None:
        """The view of A moved by the fetch `by`, which is refused, or by git's own."""
        if by == "tessr":
            refused = self.world.tessr(self.a, "system", "fetch", "--json")
            assert (refused.code, refused.error()["code"]) == (1, "E-ALLOC-REGRESSION"), refused.out
        else:
            self.world.git(self.a, "fetch", "-q", "--prune", "origin")

    def offline(self) -> None:
        self.world.git(self.a, "remote", "set-url", "origin", str(self.world.root / "nowhere.git"))


def lost(world, registries: str = TWO, cites: bool = True) -> Lost:
    remote = world.seeded_remote(registries, {"README.md": "Nothing.\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    first = world.git(remote, "rev-parse", ADR)
    ok(world.tessr(a, "setup", "hooks"), "the values of AC-320")
    for title in ("One", "Two"):
        ok(world.tessr(a, "mint", "adr", title), title)
    if registries == TWO:
        ok(world.tessr(a, "mint", "notes", "Note"), "NOT-1")
    if cites:
        write_lf(a / "NOTES.md", "See DOC-2.\n")
    land(world, a, "two documents")
    ok(world.tessr(a, "retire", "DOC-1", "--by", "DOC-2", "--now"), "retire DOC-1")
    seen = world.git(remote, "rev-parse", ADR)
    found = Lost(world, remote, a, seen, world.git(remote, "rev-parse", f"{seen}^"), first)
    assert found.mark() == seen
    return found


def refusal(result, then: str) -> str | None:
    """What differs from the one refusal whose `next:` ends with `then`, in one line; None when nothing does."""
    said = result.err + result.out
    if result.code != 1 or f"error[E-ALLOC-REGRESSION]: {ADR}" not in said:
        return f"exit {result.code}: {said[:260]}"
    if not re.search(rf"next: (restore it with: )?{re.escape(then)}$", said, re.M):
        return f"another next: {said[-400:]}"
    return "names relink" if "tessr relink" in said else None


def every(world, repo: Path, commands, then: str) -> dict[str, str]:
    found = {" ".join(argv): refusal(ran(world, repo, *argv), then) for argv in commands}
    return {told: why for told, why in found.items() if why}


@pytest.mark.parametrize("by", ["tessr", "git"])
@pytest.mark.parametrize("how", ["deleted", "replaced"])
@pytest.mark.parametrize("shape", ["two-registries", "one-registry", "no-citation"])
def test_a_lost_ledger_refuses_every_read_at_the_first_question_and_at_every_later_one(world, how, by, shape):
    # refs: AC-draft-ac9003-2
    case = lost(world, ONE if shape == "one-registry" else TWO, cites=shape != "no-citation")
    case.lose(how)
    case.moved(by)
    then = case.put_back() if how == "deleted" else RESET
    before = case.on_remote()
    rounds = {"first": every(world, case.a, GATES, then), "second": every(world, case.a, GATES, then)}
    world.tessr(case.a, "system", "engine", "stop")
    rounds["a new engine"] = every(world, case.a, GATES, then)
    assert rounds == {"first": {}, "second": {}, "a new engine": {}}, json.dumps(rounds, indent=1)
    assert (case.mark(), case.on_remote()) == (case.seen, before), "a refused read wrote"


@pytest.mark.parametrize("by", ["tessr", "git"])
def test_in_a_tree_that_drafts_the_question_is_the_validations(world, by):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    world.git(case.a, "switch", "-qc", "work")
    ok(world.tessr(case.a, "draft", "start"), "draft start")
    case.lose("deleted")
    case.moved(by)
    then = case.put_back(asks="tessr draft stop --plan")
    assert every(world, case.a, GATES * 2, then) == {}
    assert (case.mark(), ADR in case.on_remote()) == (case.seen, False), "a refused read wrote"


VIEWS = """\
schema = 1

[views.all]
include = ["*"]
history = true
"""
UNFETCHED = [("check", "--fetched"), ("find", "adr", "two"), ("fix", "--plan"), ("system", "graph"),
             ("kb", "export", "all", "--policy", "views.toml", "--plan")]


@pytest.mark.parametrize("how", ["deleted", "replaced"])
def test_with_no_fetch_there_is_no_answer_through_any_door(world, how):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    case.lose(how)
    case.moved("tessr")
    write_lf(case.a / "views.toml", VIEWS)
    assert every(world, case.a, UNFETCHED, FETCH) == {}, "with the remote reachable"
    door = Mcp(world, case.a)
    try:
        asked = {name: door.tool(name, arguments) for name, arguments in (
            ("brief", {"address": "DOC-2"}), ("resolve", {"address": "DOC-2"}), ("cites", {"address": "DOC-2"}),
            ("citers", {"address": "DOC-2"}), ("list", {"registry": "adr"}), ("find", {"registry": "adr", "list": True}),
            ("check", {}))}
    finally:
        door.close()
    answered = {name: json.dumps(said)[:200] for name, said in asked.items() if "E-ALLOC-REGRESSION" not in json.dumps(said)}
    assert not answered, f"the door answered: {json.dumps(answered, indent=1)}"
    case.offline()
    assert every(world, case.a, [*GATES, *UNFETCHED], FETCH) == {}, "with the remote unreachable"
    hint = world.tessr(case.a, "system", "hint", "--json", "see DOC-2 and DOC-1")
    assert '"address":"DOC-' not in hint.out and "E-ALLOC-REGRESSION" in hint.out + hint.err, hint.out + hint.err
    status = ok(world.tessr(case.a, "status", "--json"), "status").json()
    counters = {item["registry"]: item["counter"] for item in status["registries"]}
    assert counters == {"adr": None, "notes": 1} and status["next"] == FETCH, status
    assert re.search(r"^ +adr +DOC +- ", ok(world.tessr(case.a, "status"), "status").out, re.M)
    assert case.mark() == case.seen


def notice(view: str, mark: str, then: str = FETCH) -> str:
    return (f"tessr: notice[ledger]: adr: this clone's view of the ledger, at {view[:12]}, is behind the newest head this "
            f"clone saw, {mark[:12]}, which this answer reads\n  next: {then}\n")


def test_a_rewound_ledger_is_read_at_the_mark_and_said_once(world):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    write_lf(case.a / "README.md", "Something staged, or the hook has nothing to judge.\n")
    world.git(case.a, "add", "README.md")
    before = {argv: ran(world, case.a, *argv, *(("--verbose",) if argv[0] != "system" else ())) for argv in GATES}
    case.lose("rewound")
    world.git(case.a, "update-ref", "-d", VIEW)  # what a deletion fetched before the rewind leaves
    case.moved("tessr")
    for argv in GATES:
        now = ran(world, case.a, *argv, *(("--verbose",) if argv[0] != "system" else ()))
        said, line = now.out + now.err, notice(case.parent, case.seen)
        gate = argv[0] in ("check", "system")
        assert said.count(line) == gate, (argv, said)
        assert (now.code, said.replace(line, "")) == (before[argv].code, before[argv].out + before[argv].err), argv
    status = ok(world.tessr(case.a, "status"), "status").out
    assert status.count(notice(case.parent, case.seen)) == 1 and re.search(r"^ +adr +DOC +2 ", status, re.M), status
    behind = [{"registry": "adr", "view": case.parent, "mark": case.seen}]
    assert world.tessr(case.a, "check", "--json").json()["behind"] == behind
    assert world.tessr(case.a, "status", "--json").json()["behind"] == behind

    write_lf(case.a / "NOTES.md", "See DOC-9.\n")
    push = f"git push origin {case.seen}:{ADR}"
    assert [refusal(world.tessr(case.a, "check"), push) for _ in range(3)] == [None] * 3
    assert case.mark() == case.seen


def test_a_view_a_mint_overtook_says_so_and_its_next_ends_it(world):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    world.git(case.a, "update-ref", VIEW, case.parent)
    told = ok(world.tessr(case.a, "check"), "check")
    assert (told.out + told.err).count(notice(case.parent, case.seen)) == 1, told.out + told.err
    ok(world.tessr(case.a, *FETCH.split()[1:]), "the next, as printed")
    levelled = ok(world.tessr(case.a, "check"), "check")
    assert "notice[ledger]" not in levelled.out + levelled.err
    assert "behind" not in world.tessr(case.a, "check", "--json").json()


def test_a_mark_git_pruned_refuses_as_a_replaced_ledger(world):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    case.lose("rewound")
    case.moved("tessr")
    world.tessr(case.a, "system", "engine", "stop")
    world.git(case.a, "reflog", "expire", "--expire=now", "--all")
    world.git(case.a, "gc", "-q", "--prune=now")
    assert "missing" in world.git(case.a, "cat-file", "-e", case.seen, check=False) + "missing"
    assert every(world, case.a, GATES, RESET) == {}
    case.offline()
    assert every(world, case.a, GATES, FETCH) == {}


@pytest.mark.parametrize("repair", ["the push that restores", "the reset that joins"])
def test_a_repair_ends_the_refusal_with_nothing_run_first(world, repair):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    holder = world.clone(case.remote, "holder")
    ok(world.tessr(holder, "system", "fetch"), "a clone that saw S")
    case.lose("deleted" if repair == "the push that restores" else "replaced")
    case.moved("tessr")
    assert refusal(world.tessr(case.a, "check"), RESET if "reset" in repair else case.put_back()) is None
    if repair == "the push that restores":
        world.git(holder, "push", "-q", "origin", f"{case.seen}:{ADR}")
    else:
        reset(world, holder)
    after = world.tessr(case.a, "check")
    said = after.out + after.err
    assert "E-ALLOC-REGRESSION" not in said and "notice[ledger]" not in said, said
    assert after.code == 0 or repair == "the reset that joins", said


def reset(world, clone: Path) -> None:
    refused = world.tessr(clone, "mint", "adr", "x", "--json")
    assert refused.error()["code"] == "E-ALLOC-REGRESSION", refused.out
    plan = ok(world.tessr(clone, "ledger", "reset", "adr", "--plan", "--json"), "the plan").json()
    ok(world.tessr(clone, "ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"]), "the reset")


def test_a_clone_that_may_not_push_is_told_its_way_out(world):
    # refs: AC-draft-ac9003-2
    """The owner keeps the replaced ledger: nothing on the remote will ever descend from S again."""
    case = lost(world)
    case.lose("replaced")
    hook = case.remote / "hooks/pre-receive"
    write_lf(hook, "#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    for argv in (("system", "fetch"), ("check",), ("resolve", "DOC-2"), ("mint", "adr", "x"), ("sync",)):
        told = world.tessr(case.a, *argv, "--json").error()
        assert told["code"] == "E-ALLOC-REGRESSION" and STUCK in told["message"], (argv, told)
    planned = ok(world.tessr(case.a, "ledger", "reset", "adr", "--plan"), "the plan needs no right to push").out
    assert "DOC-1" in planned and "DOC-2" in planned, planned
    assert case.seen in json.dumps(world.tessr(case.a, "ledger", "reset", "adr", "--plan", "--json").json())
    fresh = world.clone(case.remote, "fresh")
    said = world.tessr(fresh, "check")
    assert "E-ALLOC-REGRESSION" not in said.out + said.err, said.err


def test_a_repair_that_never_held_the_mark_leaves_the_refusal_until_the_clones_own_reset(world):
    # refs: AC-draft-ac9003-2
    """`other` gave the numbers of the replaced Ledger and never saw S: its reset joins nothing of A's."""
    case = lost(world)
    case.lose("replaced")
    other = world.root / "other"
    argv = ("ledger", "reset", "adr", "--floor", "10")
    plan = ok(world.tessr(other, *argv, "--plan", "--json"), "the plan of other").json()
    ok(world.tessr(other, *argv, "--confirm", "adr", "--digest", plan["digest"]), "the reset of other")
    head = world.git(case.remote, "rev-parse", ADR)
    assert run_bounded(["git", "merge-base", "--is-ancestor", case.seen, head], cwd=case.a, env=world.env,
                       capture_output=True).returncode != 0, "the premise: S is no part of the repaired Ledger"
    refused = world.tessr(case.a, "system", "fetch")
    assert refusal(refused, RESET) is None and f"or a descendant of it{STUCK}" in refused.err, refused.err
    assert every(world, case.a, GATES, RESET) == {}
    planned = ok(world.tessr(case.a, "ledger", "reset", "adr", "--plan"), "the plan of A").out
    assert "DOC-1" in planned and "DOC-2" in planned, planned
    ok(world.tessr(world.clone(case.remote, "fresh"), "check"), "a fresh clone passes")
    reset(world, case.a)
    after = world.tessr(case.a, "check")
    assert "E-ALLOC-REGRESSION" not in after.out + after.err, after.out + after.err
    given = int(ok(world.tessr(case.a, "mint", "adr", "x", "--json"), "mint").json()["id"][4:])
    assert given > 10, given


@pytest.mark.parametrize("how", ["deleted", "replaced", "rewound"])
def test_what_repairs_or_drafts_is_not_refused(world, how):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    case.lose(how)
    case.moved("tessr")
    ok(world.tessr(case.a, "ledger", "reset", "adr", "--plan"), "reset --plan")
    ok(world.tessr(case.a, "setup", "clear", "--plan"), "clear --plan")
    ok(world.tessr(case.a, "mint", "adr", "--provisional", "A draft"), "a draft mint")
    assert case.mark() == case.seen
    rebuilt = world.tessr(case.a, "system", "fetch", "--rebuild-marks", "--json").error()
    assert rebuilt["code"] == "E-CLI-USAGE", "its answer in a clone whose High-water file reads"


def test_a_mark_a_purge_covers_refuses_nothing(world):
    # refs: AC-draft-ac9003-2
    case = lost(world, cites=False)
    other = world.clone(case.remote, "other")
    declared = (case.a / ".tessera/registries.toml").read_bytes()
    (other / ".tessera/registries.toml").write_bytes(declared.replace(
        TWO[TWO.index("[registries.adr]"):TWO.index("[registries.notes]")].encode(), b""))
    for path in (other / "docs/adr").glob("*.md"):
        path.unlink()
    land(world, other, "no adr")
    plan = ok(world.tessr(other, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(other, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    (other / ".tessera/registries.toml").write_bytes(declared)
    land(world, other, "adr declared again, its Ledger not created yet")
    world.git(case.a, "fetch", "-q", "--prune", "origin")
    assert case.mark() == case.seen, "the premise: the mark is still in A's file, and `main` declares adr"
    url = world.git(case.a, "remote", "get-url", "origin")
    for reached in (str(world.root / "gone.git"), url):  # unreachable first: a fetch of Tessera's drops the mark itself
        world.git(case.a, "remote", "set-url", "origin", reached)
        for argv in (("check",), ("check", "--tree", "staged"), ("status",), ("resolve", "DOC-2")):
            said = world.tessr(case.a, *argv)
            assert "E-ALLOC-REGRESSION" not in said.out + said.err and "notice[ledger]" not in said.out + said.err, \
                (reached, argv, said.out + said.err)


def test_a_deletion_that_gits_fetch_does_not_show_is_read_at_the_mark_until_a_fetch_of_tesseras(world):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    write_lf(case.a / "README.md", "Something staged, or the hook has nothing to judge.\n")
    world.git(case.a, "add", "README.md")
    before = {argv: ran(world, case.a, *argv) for argv in GATES}
    case.lose("deleted")
    world.git(case.a, "fetch", "-q", "--no-prune", "origin")
    assert world.git(case.a, "rev-parse", VIEW) == case.seen, "the premise: git left the view"
    for argv in GATES:
        now = ran(world, case.a, *argv)
        assert (now.code, now.out, now.err) == (before[argv].code, before[argv].out, before[argv].err), argv
    push = case.put_back()
    for argv in (("mint", "adr", "x"), ("sync",), ("system", "fetch")):
        assert refusal(world.tessr(case.a, *argv), push) is None, (argv, world.tessr(case.a, *argv).err)
    assert every(world, case.a, GATES, push) == {}, "once a fetch of Tessera's showed it"
    world.git(case.a, "fetch", "-q", "--no-prune", "origin")
    assert every(world, case.a, GATES, push) == {}, "after another git fetch"
    assert case.mark() == case.seen and ADR not in case.on_remote()


PLACEHOLDER = "<the URL of the repository you forked>"
ROUTE = (f"git remote rename origin fork && git remote add origin {PLACEHOLDER} && git fetch origin && git remote "
         "set-head origin --auto && tessr system fetch")
FETCHING = [("system", "fetch"), ("mint", "adr", "x"), ("adopt", "docs/adr/new.md"), ("sync",), ("setup", "converge"),
            ("check",), ("resolve", "DOC-1")]


@pytest.mark.parametrize("way", ["a-remote-renamed-and-one-added", "another-url"])
def test_a_clone_set_to_a_fork_is_led_back_to_its_ledger_and_copies_none_there(world, way):
    # refs: AC-draft-ac9003-2
    case = lost(world)
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(case.remote), str(fork))
    if way == "another-url":
        world.git(case.a, "remote", "set-url", "origin", str(fork))
        first = "tessr explain E-ALLOC-ABSENT"
    else:
        world.git(case.a, "remote", "rename", "origin", "upstream")
        world.git(case.a, "remote", "add", "origin", str(fork))
        world.git(case.a, "fetch", "-q", "origin")
        world.git(case.a, "remote", "set-head", "origin", "--auto")
        first = "git remote rename origin fork && git remote rename upstream origin && tessr system fetch"
    write_lf(case.a / "docs/adr/new.md", "# New\n")
    before = world.git(fork, "for-each-ref")
    assert every(world, case.a, FETCHING, case.put_back(first)) == {}
    if way == "another-url":
        assert ROUTE in " ".join(ok(world.tessr(case.a, *first.split()[1:]), "explain").out.split())
        first = ROUTE.replace(PLACEHOLDER, case.remote.as_posix())
    ran = run_bounded(["sh", "-c", first], cwd=case.a, env={**world.env, **shim(world.root)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{first}: {ran.stdout}{ran.stderr}"
    assert ok(world.tessr(case.a, "mint", "adr", "Three", "--json"), "mint").json()["id"] == "DOC-3"
    assert world.git(fork, "for-each-ref") == before, "a ref of the fork moved"


def test_a_resets_plan_with_only_the_deleted_ledger_to_put_back_names_both_ways_out(world):
    # refs: AC-draft-ac9003-2
    """Where a floor records the Ledger's end, one action (tests/recovery/test_purge_undo.py)."""
    case = lost(world)
    case.lose("deleted")
    planned = ok(world.tessr(case.a, "ledger", "reset", "adr", "--plan", "--json"), "the plan").json()
    assert planned["next"] == [case.put_back()], planned["next"]


def in_local_mode(world, clone: Path) -> None:
    """The configuration of `clone` set to Local mode and committed on its `main`, which no remote sees."""
    config = clone / ".tessera/registries.toml"
    declared = config.read_text("utf-8").replace('[allocator]\nremote = "origin"', '[allocator]\nremote = ""')
    write_lf(config, declared.replace('name = "acme"\n', 'name = "acme"\ndefault_branch = "main"\n', 1))
    world.commit_all(clone, "Local mode")


def test_a_clone_of_a_remote_set_to_local_mode_is_refused_until_the_ledger_is_brought_over(world):
    # refs: AC-draft-ac9003-2
    case = lost(world, ONE)
    before = {argv: ran(world, case.a, *argv).code for argv in GATES}
    other = world.clone(case.remote, "other")
    ok(world.tessr(other, "mint", "adr", "Three"), "DOC-3, given after S")
    remote = case.on_remote()
    in_local_mode(world, case.a)
    assert 'remote = ""' in (case.a / ".tessera/registries.toml").read_text("utf-8"), "the premise"
    then = f"git fetch origin {ADR}:{ADR}"
    assert every(world, case.a, GATES * 2, then) == {}
    said = world.tessr(case.a, "check").err
    assert STUCK not in said, "in Local mode nobody else holds the Ledger"
    world.git(case.a, *then.split()[1:])
    assert {argv: ran(world, case.a, *argv).code for argv in GATES} == before
    answered = ok(world.tessr(case.a, "resolve", "DOC-1"), "resolve").out
    assert "retired" in answered, answered
    assert case.on_remote() == remote
    assert ok(world.tessr(case.a, "mint", "adr", "Four", "--json"), "mint").json()["id"] == "DOC-4", "above DOC-3"


@pytest.mark.parametrize("how", ["deleted", "replaced", "rewound"])
def test_local_mode_reads_by_the_same_rule(world, how):
    # refs: AC-draft-ac9003-2
    repo = world.repo("local")
    world.write_config(repo, TWO.replace(
        'name = "acme"\n', 'name = "acme"\ndefault_branch = "main"\n\n[allocator]\nremote = ""\n'), None)
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    first = world.git(repo, "rev-parse", ADR)
    ok(world.tessr(repo, "mint", "adr", "One"), "DOC-1")
    parent = world.git(repo, "rev-parse", ADR)
    world.commit_all(repo, "one")
    ok(world.tessr(repo, "mint", "adr", "Two"), "DOC-2")
    world.commit_all(repo, "two")
    seen = world.git(repo, "rev-parse", ADR)
    if how == "deleted":
        world.git(repo, "update-ref", "-d", ADR)
    elif how == "rewound":
        world.git(repo, "update-ref", ADR, parent)
    else:
        other = world.git(repo, "commit-tree", f"{parent}^{{tree}}", "-p", first, "-m", "another history")
        world.git(repo, "update-ref", ADR, other)
    if how == "rewound":
        told = ok(world.tessr(repo, "check"), "check")
        assert (told.out + told.err).count(notice(parent, seen, f"git update-ref {ADR} {seen} {parent}")) == 1, told.out
        assert "bound" in ok(world.tessr(repo, "resolve", "DOC-2"), "resolve").out
        return
    then = "the owner of these numbers puts it back at a terminal: tessr setup converge" if how == "deleted" else RESET
    commands = [(*argv[:1], "DOC-2") if argv[0] in ("resolve", "brief") else argv for argv in GATES]
    assert every(world, repo, commands * 2, then) == {}
    said = world.tessr(repo, "mint", "adr", "Three")
    assert refusal(said, then) is None and "git update-ref" not in said.out + said.err, said.out + said.err


def test_a_repository_in_order_answers_the_same_and_fetches_nothing(world):
    # refs: AC-draft-ac9003-2
    """What must not change: no refusal, no notice, no key, no fetch where the view is at the mark."""
    case = lost(world)
    case.offline()  # a fetch would fail here, and pause
    for argv in GATES:
        said = ok(ran(world, case.a, *argv), " ".join(argv))
        assert "notice[ledger]" not in said.out + said.err and "fetched by this run" not in said.out, argv
    assert "behind" not in ok(world.tessr(case.a, "check", "--json"), "check").json()
    assert "behind" not in ok(world.tessr(case.a, "status", "--json"), "status").json()
    write_lf(case.a / "NOTES.md", "See DOC-9.\n")
    assert FETCH in world.tessr(case.a, "check").err, "a number above the view still asks for the fetch, once"
