"""`tessr ledger purge` and the floor it leaves (ADR-13.2; RUL-103, RUL-158): AC-130.

The invariant under test first: a purge never re-opens a number; only a move of the horizon past it does (ADR-6.2,
RUL-158), and the landed purge names that route. Every remote is a local bare repository; nothing touches a network
remote. Every `--plan` runs through `planned`,
which also proves that the plan wrote nothing."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.mcp import engine_post
from support.names import GLOBAL_REGISTRIES, names_fixture
from support.recovery import VERBS, diff_state, git_state, raw_commit
from support.world import run_bounded, write_lf
from support.terminal import interrupted_at_prompt
from tessr.engine.service import Service
from tessr.foundation.gitio import Completed

STUCK = ("; if you may not push, ask the repository's owner to repair it, and take a fresh clone if they leave it as it "
         "is")
"""What each refusal of a mark that a fetch gives says after `or a descendant of it` (AC-628)."""
ALLOC = "refs/tessera/alloc/plan"
RESET = "refs/tessera/reset/plan/1"
FLOOR = "refs/tessera/floor/PLN"

HEAD = """\
schema = 15

[project]
name = "purge"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
PLAN = """
[registries.{key}]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
"""


# -- helpers ----------------------------------------------------------------------------------------------------

def payload(result):
    return json.loads(result.out)


def codes(result):
    error = result.error()
    errors = error if isinstance(error, list) else [error]
    return [error["code"] for error in errors]


def ok(result, what):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return payload(result) if result.out.startswith("{") else result


def refused(result, code, what):
    assert result.code == 1 and codes(result) == [code], \
        f"{what}: expected exit 1 and [{code}], found exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return result.error()


def declare(world, repo: Path, keys: tuple[str, ...], remote: str, message: str) -> None:
    """Commit a configuration declaring `adr` and a PLN registry under each key of `keys`, and push it when the
    repository has a remote."""
    world.write_config(repo, HEAD + "".join(PLAN.format(key=key) for key in keys), remote)
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    if remote:
        world.git(repo, "push", "-q", "origin", "main")


def mint(world, repo: Path, key: str, count: int) -> list[str]:
    ids = []
    for index in range(count):
        ids.append(ok(world.tessr(repo, "mint", key, f"Item {index}", "--json"), f"mint into {key}")["id"])
    return ids


def retire_all(world, repo: Path, ids: list[str]) -> None:
    for entry in ids:
        ok(world.tessr(repo, "retire", "--now", entry, "--force", "--reason", "done", "--json"), f"retire {entry}")


def withdraw(world, repo: Path, key: str, remote: str, keep: tuple[str, ...] = ()) -> None:
    """Withdraw `key`: its files removed in the commit that drops its declaration, convergence accepting it."""
    shutil.rmtree(repo / "docs" / key, ignore_errors=True)
    world.git(repo, "rm", "-rq", "--cached", "--ignore-unmatch", f"docs/{key}")
    declare(world, repo, keep, remote, f"withdraw {key}")
    ok(world.tessr(repo, "setup", "converge", "--json"), f"converge after withdrawing {key}")


def plan_text(world, repo: Path, *argv: str) -> str:
    return ok(world.tessr(repo, "ledger", "purge", *argv, "--plan"), f"purge {' '.join(argv)} --plan (text)").out


def planned(world, repo: Path, remote: Path | None, *argv: str) -> dict:
    ok(world.tessr(repo, "status"), "status before the plan")
    before = git_state(world, repo, remote)
    result = world.tessr(repo, "ledger", "purge", *argv, "--plan", "--json")
    after = git_state(world, repo, remote)
    assert not diff_state(before, after), f"purge --plan wrote: {diff_state(before, after)}"
    return ok(result, f"purge {' '.join(argv)} --plan")


def applied(world, repo: Path, plan: dict, as_json: bool = True):
    return world.tessr(repo, "ledger", "purge", plan["registry"], "--confirm", plan["registry"], "--digest",
                       plan["digest"], *(("--json",) if as_json else ()))


def tree_file(world, repo: Path, commit: str, name: str) -> str | None:
    return world.ledger_file(repo, commit, name)


def marks(repo: Path) -> dict:
    path = repo / ".git/tessera/high-water.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def withdrawn_remote(world):
    """AC-130's fixture: a remote whose `plan` (PLN) is withdrawn at counter 7 with one reset ref, clone `a`
    that did the work and clone `b` that fetched `plan`'s last head."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + PLAN.format(key="plan"))
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge in a")
    ids = mint(world, a, "plan", 5)
    reset_plan = ok(world.tessr(a, "ledger", "reset", "plan", "--floor", "7", "--plan", "--json"), "reset plan --plan")
    ok(world.tessr(a, "ledger", "reset", "plan", "--floor", "7", "--confirm", "plan", "--digest", reset_plan["digest"],
                   "--json"), "reset plan to counter 7")
    retire_all(world, a, ids)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "setup", "converge", "--json"), "converge in b")
    withdraw(world, a, "plan", "origin")
    head = world.git(a, "ls-remote", "origin", ALLOC).split()[0]
    assert marks(b)["plan"]["ledger"] == head, ("b's mark names plan's last head", marks(b), head)
    assert tree_file(world, a, head, "counter") == "7\n", tree_file(world, a, head, "counter")
    return remote, a, b, head


# -- AC-130: the plan -------------------------------------------------------------------------------------------

def test_ac130_purge_keeps_a_floor_and_the_floor_binds_the_prefix(world):
    remote, a, b, head = withdrawn_remote(world)
    reset_commit = world.remote_refs(remote)[RESET]

    plan = planned(world, a, remote, "plan")
    read = world.git(a, "rev-parse", "origin/main")
    assert plan["read"] == read, (plan["read"], read)
    assert plan["ledger"] == {"ref": ALLOC, "head": head, "counter": 7}, plan["ledger"]
    assert plan["resets"] == [{"ref": RESET, "commit": reset_commit, "counter": 7}], plan["resets"]
    assert plan["floors"] == [{"prefix": "PLN", "ref": FLOOR, "counter": 7, "parent": None, "was": None}], plan["floors"]
    assert [(row["id"], row["state"]) for row in plan["forgotten"]] == [
        (f"PLN-{number}", "retired") for number in range(1, 6)], plan["forgotten"]
    from tessr.recovery import purge as purging
    unstamped = {key: value for key, value in plan.items() if key not in ("coordinate", "engine_version", "configuration")}
    assert plan["digest"] == purging.digest_of(unstamped), plan
    text = plan_text(world, a, "plan")
    for line in (f"reads {read} on the default branch", f"delete {ALLOC} at {head} (counter 7)", f"delete {RESET} at {reset_commit} (counter 7)",
                 f"floor PLN at 7: {FLOOR}, created", "forgets 5 rows:", f"digest {plan['digest']}"):
        assert line in text.splitlines(), f"the plan text lacks {line!r}:\n{text}"
    assert all(f"  PLN-{number}\tretired\t" in text for number in range(1, 6)), text

    declared = world.tessr(a, "ledger", "purge", "adr", "--plan", "--json")
    before = world.remote_refs(remote)
    assert refused(declared, "E-PURGE-DECLARED", "purge of a declared registry")["next"] == (
        "remove [registries.adr] from the configuration on the default branch first, or reset it and keep it "
        "declared")
    refused(world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"], "--json"),
            "E-PURGE-DECLARED", "apply of a declared registry")
    assert world.remote_refs(remote) == before

    for argv in (("plan", "--json"), ("plan", "--confirm", "other", "--digest", plan["digest"], "--json"),
                 ("plan", "--confirm", "plan", "--json")):
        error = refused(world.tessr(a, "ledger", "purge", *argv), "E-PURGE-CONFIRM", f"purge {argv}")
        if "--digest" in argv or "--confirm" not in argv:
            assert (error["message"], error["expected"], error["found"]) == (
                "a purge is applied only when the registry's key is typed", '"plan"',
                '"other"' if "--confirm" in argv else "no key"), error
        assert world.remote_refs(remote) == before
    refused(world.tessr(a, "ledger", "purge", "plan", "--confirm", "plan", "--digest", "0" * 16, "--json"), "E-PURGE-MOVED",
            "a digest other than the plan's")
    status, data = engine_post(world, a, "POST", "/v1/purge", {"registry": "plan", "plan": False, "confirm": "plan",
                                                                "digest": plan["digest"]})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    status, data = engine_post(world, a, "POST", "/v1/purge", {"registry": "plan", "plan": True})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    assert world.remote_refs(remote) == before

    landed = ok(applied(world, a, plan), "the confirmed purge")
    after = world.remote_refs(remote)
    assert ALLOC not in after and RESET not in after, after
    floor = after[FLOOR]
    assert landed["floors"] == [{"prefix": "PLN", "ref": FLOOR, "commit": floor, "counter": 7}], landed
    assert landed["deleted"] == [ALLOC, RESET], landed
    assert landed["next"] == (
        "to number PLN from 1 again, move the horizon and land that move before you declare it again: tessr setup "
        f"horizon {read}; to keep its numbers taken, declare it again: mkdir -p docs/plan && tessr setup "
        "declare docs/plan --key plan --prefix PLN"), landed["next"]
    assert {name: oid for name, oid in after.items() if name != FLOOR} == {
        name: oid for name, oid in before.items() if name not in (ALLOC, RESET)}, (before, after)
    assert (tree_file(world, a, floor, "prefix"), tree_file(world, a, floor, "counter")) == ("PLN\n", "7\n")
    assert tree_file(world, a, floor, "purged") == f"plan\t{head}\t7\t{read}\n", tree_file(world, a, floor, "purged")
    assert world.git(a, "rev-list", "--parents", "-n", "1", floor) == floor, "the first floor commit has no parent"
    assert "plan" not in marks(a), marks(a)
    assert world.git(a, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/origin/plan",
                     "refs/tessera/fetched-reset/origin/plan/") == ""

    declare(world, a, ("roadmap",), "origin", "PLN under another key")
    converged = ok(world.tessr(a, "setup", "converge", "--json"), "converge the re-declared prefix")
    assert [action["counter"] for action in converged["actions"] if action["action"] == "init-ledger"] == [7], converged
    assert mint(world, a, "roadmap", 1) == ["PLN-8"]
    write_lf(a / "docs/roadmap/PLN-3.md", "# PLN-3 — Old\n\nBody.\n")
    error = refused(world.tessr(a, "adopt", "docs/roadmap/PLN-3.md", "--json"), "E-ADOPT-FLOOR",
                    "adopting a number at or below the floor")
    assert (error["location"], error["found"]) == ("docs/roadmap/PLN-3.md", "PLN-3") and "PLN-7" in error["expected"], error
    refused(world.tessr(a, "adopt", "docs/roadmap/PLN-3.md", "--plan", "--json"), "E-ADOPT-FLOOR",
            "the adoption plan of a number at or below the floor")
    (a / "docs/roadmap/PLN-3.md").unlink()

    world.git(b, "pull", "-q", "--ff-only")
    minted = world.tessr(b, "mint", "roadmap", "From b", "--json")
    assert (minted.code, payload(minted).get("id")) == (0, "PLN-9"), minted.out + minted.err
    assert "plan" not in marks(b), marks(b)

    ids = ["PLN-8", "PLN-9", *mint(world, a, "roadmap", 3)]
    assert ids[-1] == "PLN-12", ids
    retire_all(world, a, ids)
    withdraw(world, a, "roadmap", "origin")
    world.git(remote, "config", "receive.denyNonFastForwards", "true")
    second_head = world.remote_refs(remote)["refs/tessera/alloc/roadmap"]
    again = planned(world, a, remote, "roadmap")
    second_read = world.git(a, "rev-parse", "origin/main")
    assert again["floors"] == [{"prefix": "PLN", "ref": FLOOR, "counter": 12, "parent": floor, "was": 7}], again
    text = plan_text(world, a, "roadmap")
    assert f"floor PLN at 12: {FLOOR}, child of {floor} (at 7)" in text.splitlines(), text
    ok(applied(world, a, again), "the second purge")
    advanced = world.remote_refs(remote)[FLOOR]
    assert world.git(a, "rev-parse", f"{advanced}^") == floor, "the second floor commit is a child of the first"
    assert tree_file(world, a, advanced, "counter") == "12\n"
    assert tree_file(world, a, advanced, "purged") == (f"plan\t{head}\t7\t{read}\n"
                                                       f"roadmap\t{second_head}\t12\t{second_read}\n")
    assert "refs/tessera/alloc/roadmap" not in world.remote_refs(remote)


def stale_mark_after_purge(world) -> tuple[Path, Path, dict]:
    """A remote whose `plan` (PLN) Ledger clone `b` last saw at counter 5, then moved on in clone `a` to counter 7 and
    was purged there, so `b` never fetched the head the floor records as deleted; `b` pulled the withdrawal. Returns
    `a`, `b` and `b`'s mark before its first fetch since the purge."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + PLAN.format(key="plan"))
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge in a")
    ids = mint(world, a, "plan", 5)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "setup", "converge", "--json"), "converge in b")
    seen = marks(b)["plan"]
    assert seen["counter"] == 5, ("b's mark is at the fifth mint", seen)
    ids += mint(world, a, "plan", 2)
    retire_all(world, a, ids)
    withdraw(world, a, "plan", "origin")
    ok(applied(world, a, planned(world, a, remote, "plan")), "purge")
    deleted = tree_file(world, a, world.remote_refs(remote)[FLOOR], "purged").split("\t")[1]
    assert world.git(b, "cat-file", "-t", deleted, check=False) != "commit", "b never fetched the purged head"
    assert marks(b)["plan"] == seen, ("the purge left b's mark as it was", marks(b))
    world.git(b, "pull", "-q", "--ff-only")
    return a, b, seen


def test_ac130_a_mark_older_than_the_purged_head_this_clone_never_fetched_is_dropped(world):
    """The floor's purged line records the head the purge deleted, which `b` never fetched, so ancestry cannot place
    `b`'s mark; its counter, at or below the line's, does: the floor holds every number the mark's head granted. `b`'s
    fetch drops the mark and answers, and no command offers the push that would recreate the purged Ledger."""
    _, b, _ = stale_mark_after_purge(world)
    fetched = world.tessr(b, "system", "fetch", "--json")
    assert ALLOC not in fetched.out, f"the fetch names the purged Ledger's ref: {fetched.out}{fetched.err}"
    ok(fetched, "b's fetch after the purge")
    assert "plan" not in marks(b), ("the fetch drops the mark the floor covers", marks(b))
    status = world.tessr(b, "status")
    ok(status, "b's status after the fetch")
    assert ALLOC not in status.out + status.err, status.out + status.err


def recreating(text: str, ref: str = ALLOC) -> list[str]:
    """The lines of `text` that write `ref` by a push or an update-ref: none may, once a floor records it deleted."""
    return [line for line in text.splitlines() if ref in line and ("git push" in line or "update-ref" in line)]


@pytest.mark.parametrize("key, counter, dropped", [("plan", 7, True), ("plan", 9, False), ("other", 2, False)])
def test_ac130_a_mark_this_clone_cannot_place_is_dropped_up_to_its_purged_counter_and_refused_otherwise(
        world, key, counter, dropped):
    """The purged line records `plan` at counter 7. A mark of `plan` at 7 is covered, as at 5, and dropped (AC-130,
    ADR-13.2, *A stale mark is judged by its counter*, rule 1). A mark above it names numbers the floor does not hold (rule 3):
    refused `E-ALLOC-REGRESSION` on every fetch, the mark kept, its message naming the floor and both counters, its
    `next:` the purge that raises the floor, and no line pushing the purged Ledger back. A mark of another Registry
    is no purge the floor records (rule 5): refused, its `next:` the one of a deleted Ledger. The refused fetch moves no
    mark to a head it brought, and writes one alone: `plan`'s, which has none there, at the head the view held. The mark
    is written by hand, as a clone that saw a head the remote was rewound from would hold it."""
    _, b, seen = stale_mark_after_purge(world)
    held = {name: mark for name, mark in marks(b).items() if name != "plan"}
    of_other = {"counter": f"{counter}\n", "registry": "other\n", "prefixes": "OTH\n"}
    head = seen["ledger"] if key == "plan" else raw_commit(world, b, of_other, f"Ledger other at {counter}")
    written = {**held, key: {"ledger": head, "counter": counter}}
    write_lf(b / ".git/tessera/high-water.json", json.dumps(written))
    assert world.git(b, "rev-parse", "refs/tessera/fetched/origin/plan") == seen["ledger"], "the premise: the view's head"
    fetched = world.tessr(b, "system", "fetch", "--json")
    if dropped:
        ok(fetched, f"b's fetch, its mark of {key} at {counter}")
        assert key not in marks(b), ("the fetch drops the mark the floor covers", marks(b))
        return
    error = refused(fetched, "E-ALLOC-REGRESSION", f"a mark of {key} at {counter}")
    assert error["location"] == f"refs/tessera/alloc/{key}", error
    assert marks(b) == (written if key == "plan" else {**written, "plan": seen}), \
        ("the refused fetch keeps the mark", marks(b))
    again = world.tessr(b, "system", "fetch")
    assert again.code == 1 and recreating(again.out + again.err) == [], again.out + again.err
    if key != "plan":
        assert error["next"] == ("if origin is a fork or a copy: tessr explain E-ALLOC-ABSENT; if its ledger was deleted, "
                                 "the owner of these numbers puts it back at a terminal: tessr setup converge"), error
        assert recreating(again.out + again.err, "refs/tessera/alloc/other") == [], again.out + again.err
        return
    assert error["message"] == ("the ledger regressed: it is not the last-seen head or a descendant of it"
                                f"{STUCK}; the floor {FLOOR} records its purge at counter 7, below this clone's mark at 9"), error
    assert error["next"] == "raise the floor to this clone's mark: tessr ledger purge plan --plan", error
    assert again.err.splitlines()[-2:] == [
        f"tessr: error[E-ALLOC-REGRESSION]: {ALLOC}: the ledger regressed: it is not the last-seen head or a descendant "
        f"of it{STUCK}; the floor {FLOOR} records its purge at counter 7, below this clone's mark at 9; expected "
        f"{seen['ledger']} or a descendant, found no ref.",
        "  next: raise the floor to this clone's mark: tessr ledger purge plan --plan"], again.err


def test_ac130_a_mark_on_another_history_held_at_or_below_the_line_is_dropped(world):
    """With both heads in the clone's objects, a mark on another history of `plan` at counter 6, below the purged
    line's, is dropped too: the counter decides, never ancestry, so the verdict does not depend on the objects a clone
    holds (ADR-13.2)."""
    a, b, seen = stale_mark_after_purge(world)
    remote = Path(world.git(b, "remote", "get-url", "origin"))
    deleted = tree_file(world, a, world.remote_refs(remote)[FLOOR], "purged").split("\t")[1]
    world.git(b, "fetch", "-q", str(a), deleted)
    forked = raw_commit(world, b, {"counter": "6\n", "registry": "plan\n", "prefixes": "PLN\n"}, "another history")
    assert world.git(b, "cat-file", "-t", deleted) == "commit" == world.git(b, "cat-file", "-t", forked), \
        "both heads are held"
    write_lf(b / ".git/tessera/high-water.json", json.dumps({**marks(b), "plan": {"ledger": forked, "counter": 6}}))
    fetched = world.tessr(b, "system", "fetch", "--json")
    assert recreating(fetched.out + fetched.err) == [], fetched.out + fetched.err
    ok(fetched, "b's fetch, its mark on another history at 6")
    assert "plan" not in marks(b), marks(b)


def test_ac130_a_purge_raises_the_floor_a_mark_outruns_and_the_next_fetch_drops_it(world):
    """ADR-13.2, *A purge raises a floor its Registry's mark outruns*: from the clone whose mark of `plan` is at 9,
    above the line's 7, `tessr ledger purge plan --plan` prints the floor's rise and a digest and writes nothing;
    confirmed, one push writes a child of the floor commit at 9, its lines the first and `plan\t<the mark's head>\t9
    \t<P>`; the next fetch drops the mark; a Registry of prefix PLN declared after it converges at 9 and mints PLN-10.
    With no mark above the line the purge is refused `E-MINT-REGISTRY`, and on a declared `plan` `E-PURGE-DECLARED`."""
    a, b, seen = stale_mark_after_purge(world)
    remote = Path(world.git(b, "remote", "get-url", "origin"))
    floor = world.remote_refs(remote)[FLOOR]
    first = tree_file(world, a, floor, "purged")
    refused(world.tessr(b, "ledger", "purge", "plan", "--plan", "--json"), "E-MINT-REGISTRY", "a mark below the line")
    write_lf(b / ".git/tessera/high-water.json", json.dumps({**marks(b), "plan": {**seen, "counter": 9}}))
    plan = planned(world, b, remote, "plan")
    assert plan["floors"] == [{"prefix": "PLN", "ref": FLOOR, "counter": 9, "parent": floor, "was": 7}], plan
    assert plan["raises"] == {"head": seen["ledger"], "counter": 9} and plan["ledger"] is None, plan
    text = plan_text(world, b, "plan")
    assert f"floor PLN at 9: {FLOOR}, child of {floor} (at 7)" in text.splitlines(), text
    assert f"no ledger held: raise the floor to this clone's mark, {seen['ledger']} at counter 9" in text.splitlines()
    assert "no number granted" not in text and plan["granted"] is True, "a floor is raised for the numbers it granted"
    read = world.git(b, "rev-parse", "origin/main")
    ok(applied(world, b, plan), "the raise")
    raised = world.remote_refs(remote)[FLOOR]
    assert world.git(b, "rev-parse", f"{raised}^") == floor, "the raised floor is a child of the first"
    assert tree_file(world, b, raised, "counter") == "9\n"
    assert tree_file(world, b, raised, "purged") == first + f"plan\t{seen['ledger']}\t9\t{read}\n"
    ok(world.tessr(b, "system", "fetch", "--json"), "the fetch after the raise")
    assert "plan" not in marks(b), marks(b)
    write_lf(b / ".git/tessera/high-water.json", json.dumps({**marks(b), "plan": {**seen, "counter": 12}}))
    above = refused(world.tessr(b, "system", "fetch", "--json"), "E-ALLOC-REGRESSION", "a mark above both lines")
    assert above["message"].endswith(f"the floor {FLOOR} records its purge at counter 9, below this clone's mark at 12"), \
        above
    write_lf(b / ".git/tessera/high-water.json", json.dumps({k: v for k, v in marks(b).items() if k != "plan"}))
    declare(world, a, ("roadmap",), "origin", "PLN declared again")
    ok(world.tessr(a, "system", "fetch", "--json"), "a reads the raised floor")
    assert mint(world, a, "roadmap", 1) == ["PLN-10"]
    world.git(b, "pull", "-q", "--ff-only")
    declare(world, b, ("plan",), "origin", "plan declared again")
    refused(world.tessr(b, "ledger", "purge", "plan", "--plan", "--json"), "E-PURGE-DECLARED", "a declared plan")


@pytest.mark.parametrize("mark, floors, expected", [
    (9, {"PLN": 4}, {"PLN": 9}),
    (9, {"PLN": 20}, {"PLN": 20}),
    (9, {"PLN": 4, "OLD": 6}, {"PLN": 9, "OLD": 9}),
    (4, {"PLN": 4}, None),
    (9, {}, None),
    (None, {"PLN": 4}, None),
], ids=["above the line", "a floor above the mark keeps its counter", "each floor carrying a line rises",
        "a mark at the line", "no line", "no mark"])
def test_ac130_the_raise_plans_each_floor_carrying_a_line_to_the_greater_counter(world, mark, floors, expected):
    """ADR-13.2, *A purge raises a floor its Registry's mark outruns*, on `Purge._raise` alone: each floor carrying a
    `purged` line of `plan` rises to the greater of its counter and the mark's, a line of the mark added; a floor that
    carries none is not written. With no mark above every line of `plan`, or no such line, refused
    `E-MINT-REGISTRY`. A floor's counter is set apart from its line's, as another Registry's purge can raise it."""
    from tessr.foundation.errors import TesseraError
    from tessr.foundation.gitio import Git
    from tessr.recovery import purge as purging
    from tessr.registries.ledger import Floor
    repo = world.repo("raise")
    head = "a" * 40
    held = {prefix: Floor("b" * 40, prefix, counter, (("plan", "c" * 40, 4, "d" * 40),))
            for prefix, counter in floors.items()}
    held["XYZ"] = Floor("e" * 40, "XYZ", 30, (("other", "f" * 40, 30, "d" * 40),))
    raiser = purging.Purge.__new__(purging.Purge)
    raiser.git = Git(repo)
    body = {"floors": [], "raises": None, "granted": None, "resets": [], "ledger": None}
    found = {"ledger": head, "counter": mark} if mark is not None else None
    if expected is None:
        with pytest.raises(TesseraError) as stopped:
            raiser._raise("plan", ALLOC, body, held, [], found, "d" * 40)
        assert stopped.value.diagnostics[0].code == "E-MINT-REGISTRY", stopped.value
        return
    plan = raiser._raise("plan", ALLOC, body, held, [], found, "d" * 40)
    assert {item["prefix"]: item["counter"] for item in plan.json["floors"]} == expected, plan.json["floors"]
    for ref, parent, built in plan.floors:
        prefix = ref[len("refs/tessera/floor/"):]
        assert parent == held[prefix].commit
        built.write(raiser.git)
        lines = world.git(repo, "cat-file", "-p", f"{built.commit}:purged").splitlines()
        assert lines == ["plan\t" + "c" * 40 + "\t4\t" + "d" * 40, f"plan\t{head}\t{mark}\t{'d' * 40}"], lines


def test_ac130_the_apply_judges_by_read_back_not_report(world):
    from tessr.recovery import purge as purging
    remote, a, _, _ = withdrawn_remote(world)
    ok(world.tessr(a, "system", "engine", "stop"), "stop the engine")
    before = world.remote_refs(remote)

    class LyingPush(purging.Purge):
        def push(self, plan, floors):
            report = f"To origin\n*\t:{ALLOC}\t[deleted]\n!\t:{RESET}\t[remote rejected] (failed)\nDone\n".encode()
            return Completed(1, report, b"error: failed to push some refs to 'origin'\n")

    service = Service(a)
    service.purger = lambda state: LyingPush(service.git, service.runtime, state)
    plan = service.purge({"registry": "plan"}, True)
    with pytest.raises(Exception) as raised:
        service.purge({"registry": "plan", "confirm": "plan", "digest": plan["digest"]}, False)
    error = raised.value.diagnostics[0]
    rendered = error.render()
    assert error.code == "E-ALLOC-REMOTE" and "nothing landed" in error.message, rendered
    assert "[deleted]" not in rendered and f"{FLOOR} at no ref" in rendered, rendered
    assert world.remote_refs(remote) == before


def test_ac130_explicit_no_other_verb_purges(world):
    remote, a, _, head = withdrawn_remote(world)
    for argv in VERBS:
        world.tessr(a, *argv)
        shown = world.remote_refs(remote)
        assert (shown.get(ALLOC), FLOOR in shown) == (head, False), (argv, shown)
        assert world.git(a, "for-each-ref", "--format=%(refname)", "refs/tessera/floor/",
                         "refs/tessera/fetched-floor/") == "", argv


def test_ac130_interactive_prompt(world):
    pty = pytest.importorskip("pty", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
    remote, a, _, _ = withdrawn_remote(world)
    ok(world.tessr(a, "status"), "start the engine")
    before = world.remote_refs(remote)
    for argv, typed, code, message in (
            (("plan",), "PLAN\n", 1, b"E-PURGE-CONFIRM"),
            (("plan",), "plan\n", 0, None)):
        master, slave = pty.openpty()
        proc = subprocess.Popen([sys.executable, "-m", "tessr", "ledger", "purge", *argv], cwd=a, env=world.env,
                                stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.close(slave)
        os.write(master, typed.encode())
        out, err = proc.communicate(timeout=120)
        os.close(master)
        assert proc.returncode == code, (argv, typed, out, err)
        if code:
            assert message in err and world.remote_refs(remote) == before, err
            assert b"type the registry's key (plan)" in out and b"digest " in out, out
        else:
            assert FLOOR in world.remote_refs(remote) and ALLOC not in world.remote_refs(remote), out
            assert b"next: to number PLN from 1 again, move the horizon and land that move before you declare it " \
                b"again: tessr setup horizon " in out, out


# -- AC-130: an undeclared ledger that still holds active rows, and local mode ---------------------------------

def local_plan(world, name: str, files: dict[str, str]) -> Path:
    """A Local-mode repository declaring `plan`, then a commit of `files`, numbered by hand, before its first
    convergence: the first install ADR-2.2 names, whose Ledger `--new-ledger` creates."""
    repo = world.repo(name)
    declare(world, repo, ("plan",), "", "configuration")
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "documents")
    ok(world.tessr(repo, "setup", "converge", "--new-ledger", "plan", "--json"), "converge")
    return repo


def test_ac130_active_rows_are_forgotten_only_when_confirmed(world):
    files = {f"docs/plan/PLN-{number}.md": f"# PLN-{number} — Plan {number}\n\nBody.\n" for number in (1, 2, 3)}
    repo = local_plan(world, "active", files)
    retire_all(world, repo, ["PLN-1"])
    shutil.rmtree(repo / "docs/plan")
    world.git(repo, "rm", "-rq", "--cached", "docs/plan")
    declare(world, repo, (), "", "withdraw plan, two rows still active")
    refused(world.tessr(repo, "setup", "converge", "--json"), "E-CONVERGE-REMOVED", "the withdrawal of active rows")
    head = world.git(repo, "rev-parse", ALLOC)
    plan = planned(world, repo, None, "plan")
    assert [(row["id"], row["state"]) for row in plan["forgotten"]] == [
        ("PLN-1", "retired"), ("PLN-2", "active"), ("PLN-3", "active")], plan["forgotten"]
    assert plan["mode"] == "local" and plan["floors"][0]["counter"] == 3, plan
    text = plan_text(world, repo, "plan")
    assert "  PLN-2\tactive\tPLN-2.md" in text.splitlines(), text
    refused(world.tessr(repo, "ledger", "purge", "plan", "--json"), "E-PURGE-CONFIRM", "unconfirmed")
    assert world.git(repo, "rev-parse", ALLOC) == head

    lock = repo / ".git/refs/tessera/floor/PLN.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    write_lf(lock, "")
    failed = applied(world, repo, plan)
    lock.unlink()
    assert failed.code != 0, failed.out
    assert world.git(repo, "rev-parse", ALLOC) == head, "one transaction: the ledger ref did not move either"
    assert world.git(repo, "for-each-ref", "refs/tessera/floor/") == ""

    ok(applied(world, repo, plan), "the confirmed purge in local mode")
    assert world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/alloc/plan") == ""
    floor = world.git(repo, "rev-parse", FLOOR)
    read = world.git(repo, "rev-parse", "main")
    assert tree_file(world, repo, floor, "purged") == f"plan\t{head}\t3\t{read}\n"
    declare(world, repo, ("plan",), "", "the same key again")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge the same key")
    assert mint(world, repo, "plan", 1) == ["PLN-4"]
    write_lf(repo / "docs/plan/PLN-2.md", "# PLN-2 — Old\n\nBody.\n")
    refused(world.tessr(repo, "adopt", "docs/plan/PLN-2.md", "--json"), "E-ADOPT-FLOOR", "a number below the floor")


def purged(world, name: str, between=None) -> Path:
    """A local repository whose Registry `plan` held PLN-1 to PLN-3, deleted from the tree, then purged with its floor
    at 3; `between`, called once the purge is done, may commit more history before `plan` is declared again."""
    files = {f"docs/plan/PLN-{number}.md": f"# PLN-{number} — Plan {number}\n\nBody.\n" for number in (1, 2, 3)}
    repo = local_plan(world, name, files)
    shutil.rmtree(repo / "docs/plan")
    world.git(repo, "rm", "-rq", "--cached", "docs/plan")
    declare(world, repo, (), "", "withdraw plan")
    ok(applied(world, repo, planned(world, repo, None, "plan")), "the confirmed purge")
    assert world.git(repo, "show", f"{FLOOR}:counter") == "3"
    if between is not None:
        between(repo)
    declare(world, repo, ("plan",), "", "plan again")
    return repo


def projected_line(world, repo: Path) -> str:
    """The Ledger line `check --verbose` prints for the absent ledger of `plan`."""
    judged = world.tessr(repo, "check", "--verbose")
    return next(line.strip() for line in judged.out.splitlines() if line.strip().startswith("plan "))


def test_ac338_a_number_at_or_below_the_floor_is_never_recorded_removed(world):
    """ADR-5.2, read after the floor (ADR-13): the purged numbers stay refused by the floor, never as removed rows."""
    repo = purged(world, "floored")
    assert projected_line(world, repo) == "plan absent, judged as its initialisation: counter 3, adopted none"
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge plan again")
    assert world.ledger_file(repo, ALLOC, "entries") is None
    assert mint(world, repo, "plan", 1) == ["PLN-4"]
    write_lf(repo / "docs/plan/PLN-2.md", "# PLN-2 — Old\n\nBody.\n")
    refused(world.tessr(repo, "adopt", "docs/plan/PLN-2.md", "--json"), "E-ADOPT-FLOOR", "a number below the floor")


def test_ac338_a_number_above_the_floor_its_history_removed_is_recorded_removed(world):
    def five(repo: Path) -> None:
        (repo / "docs/plan").mkdir(parents=True)
        write_lf(repo / "docs/plan/PLN-5.md", "# PLN-5 — Plan 5\n\nBody.\n")
        world.commit_all(repo, "PLN-5 after the purge")
        world.git(repo, "rm", "-q", "docs/plan/PLN-5.md")
        world.commit_all(repo, "PLN-5 deleted")

    repo = purged(world, "above", five)
    assert projected_line(world, repo) == (
        "plan absent, judged as its initialisation: counter 5, adopted none, removed PLN-5")
    converged = ok(world.tessr(repo, "setup", "converge", "--json"), "converge plan again")
    assert [action["skipped"] for action in converged["actions"] if action.get("skipped")] == [
        [{"from": "PLN-4", "to": "PLN-4"}]], f"the creation skips the numbers above the floor alone (ADR-5.2): {converged}"
    assert [line.split("\t")[:3] for line in world.ledger_file(repo, ALLOC, "entries").splitlines()] == [
        ["5", "removed", "PLN-5.md"]]
    assert mint(world, repo, "plan", 1) == ["PLN-6"]


def test_ac130_convergence_adopts_no_number_at_or_below_the_floor(world):
    repo = local_plan(world, "converging", {"docs/plan/PLN-1.md": "# PLN-1 — Plan 1\n\nBody.\n"})
    retire_all(world, repo, ["PLN-1"])
    declare(world, repo, (), "", "withdraw plan")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge the withdrawal")
    plan = planned(world, repo, None, "plan")
    ok(applied(world, repo, plan), "purge plan")
    declare(world, repo, ("plan",), "", "the same key, its old files still in the tree")
    error = refused(world.tessr(repo, "setup", "converge", "--json"), "E-ADOPT-FLOOR", "convergence adopting PLN-1")
    assert error["location"] == "docs/plan/PLN-1.md", error
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc/plan") == ""


# -- AC-130: the purge frees no number, and names the route that does ---------------------------------------------

@pytest.mark.parametrize("argv", [("plan", "--forget-numbers"), ("plan", "--forget", "PLN-7"), ("--floor", "PLN"),
                                  ("--floor", "PLN", "--forget-numbers")])
def test_ac130_the_forgetting_options_are_unknown(world, argv):
    remote, a, _, _ = withdrawn_remote(world)
    before = world.remote_refs(remote)
    result = world.tessr(a, "ledger", "purge", *argv, "--plan", "--json")
    unknown = next(arg for arg in argv if arg.startswith("--"))
    assert (result.code, codes(result)) == (1, ["E-CLI-USAGE"]), (argv, result.code, result.out, result.err)
    assert f"{unknown} is no option of tessr ledger purge" in result.error()["message"], (argv, result.err)
    assert world.remote_refs(remote) == before


def test_ac130_the_route_that_keeps_the_numbers_runs_as_printed(world):
    """The landed purge's `next:` printed as text; its last command, the declaration that keeps the numbers taken, run
    by a shell as printed, then landed: the new Ledger starts at the floor."""
    remote, a, _, _ = withdrawn_remote(world)
    plan = planned(world, a, remote, "plan")
    landed = applied(world, a, plan, as_json=False)
    assert landed.code == 0, landed.out + landed.err
    route = next(line[len("next: "):] for line in landed.out.splitlines() if line.startswith("next: "))
    keep = route.split("; to keep its numbers taken, declare it again: ", 1)[1]
    assert keep == "mkdir -p docs/plan && tessr setup declare docs/plan --key plan --prefix PLN", route
    ran = run_bounded(["sh", "-c", keep.replace("tessr ", f"{shlex.quote(Path(sys.executable).as_posix())} -m tessr ")], cwd=a, env=world.env,
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    world.git(a, "add", ".tessera")
    world.git(a, "commit", "-q", "--no-verify", "-m", "plan declared again")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge plan again")
    assert mint(world, a, "plan", 1) == ["PLN-8"]


# -- AC-132: a prefix switch never reaches a granted number -----------------------------------------------------

def switch_config(world, repo: Path, prefixes: dict[str, str], message: str) -> None:
    registries = "".join(PLAN.format(key=key).replace('"PLN"', f'"{prefix}"') for key, prefix in prefixes.items())
    world.write_config(repo, HEAD.split("[registries.adr]")[0] + registries)
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    world.git(repo, "push", "-q", "origin", "main")


def prefix_refusal(world, repo: Path, remote: Path, argv: tuple[str, ...], *named: str) -> None:
    before = world.remote_refs(remote)
    error = refused(world.tessr(repo, *argv, "--json"), "E-CONVERGE-PREFIX", f"{argv}")
    text = json.dumps(error)
    assert all(name in text for name in named), f"{argv}: the refusal names {named}: {text}"
    assert world.remote_refs(remote) == before, f"{argv} wrote a ledger commit"


def test_ac132_a_prefix_switch_never_reaches_a_granted_number(world):
    remote, a, _, _ = withdrawn_remote(world)
    ok(applied(world, a, planned(world, a, remote, "plan")), "the purge leaving the floor PLN at 7")
    switch_config(world, a, {"adr": "DEC", "old": "OLD", "empty": "EMP"}, "adr, old and empty")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge adr, old and empty")
    mint(world, a, "adr", 2)
    retire_all(world, a, mint(world, a, "old", 1))
    shutil.rmtree(a / "docs/old")
    switch_config(world, a, {"adr": "ADR", "empty": "EMP"}, "old withdrawn, adr switched to ADR")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge the withdrawal and the switch to ADR")
    adr_ref = "refs/tessera/alloc/adr"
    recorded = (world.ledger_file(remote, adr_ref, "prefixes"), world.ledger_file(remote, adr_ref, "counter"))
    assert recorded == ("DEC\nADR\n", "2\n"), recorded

    switch_config(world, a, {"adr": "PLN", "empty": "EMP"}, "adr onto the floored PLN")
    for argv in (("setup", "converge",), ("mint", "adr", "Third")):
        prefix_refusal(world, a, remote, argv, FLOOR, "7")
    switch_config(world, a, {"adr": "OLD", "empty": "EMP"}, "adr onto the withdrawn OLD")
    for argv in (("setup", "converge",), ("mint", "adr", "Third")):
        prefix_refusal(world, a, remote, argv, "refs/tessera/alloc/old")
    switch_config(world, a, {"adr": "ADR", "empty": "EMP", "notes": "DEC"}, "notes onto adr's former DEC")
    for argv in (("setup", "converge",), ("mint", "notes", "First")):
        prefix_refusal(world, a, remote, argv, adr_ref)

    switch_config(world, a, {"adr": "DEC", "empty": "EMP"}, "adr back to its own DEC")
    ok(world.tessr(a, "setup", "converge", "--json"), "adr switching back to its former prefix")
    assert mint(world, a, "adr", 1) == ["DEC-3"]

    empty_ref = "refs/tessera/alloc/empty"
    old_head = world.remote_refs(remote)[empty_ref]
    switch_config(world, a, {"adr": "DEC", "empty": "PLN"}, "empty onto the floored PLN")
    converged = ok(world.tessr(a, "setup", "converge", "--json"), "an ungranted ledger switching onto the floor")
    assert [action["action"] for action in converged["actions"]] == ["record-prefix"], converged
    new_head = world.remote_refs(remote)[empty_ref]
    assert world.git(remote, "rev-parse", f"{new_head}^") == old_head, "exactly one ledger commit"
    recorded = (world.ledger_file(remote, new_head, "prefixes"), world.ledger_file(remote, new_head, "counter"))
    assert recorded == ("EMP\nPLN\n", "7\n"), recorded
    assert mint(world, a, "empty", 1) == ["PLN-8"]


# -- AC-133: a ledger that granted no number purges with nothing to keep ----------------------------------------

def ungranted_remote(world):
    """AC-133's fixture: a remote declaring `adr` only, whose four undeclared ledgers are `roadmap` (counter 0, no
    row, no `prefixes`), `idle` (IDL, no row, initialised at the floor IDL at 5), `seen` (SEN, counter 0, no row,
    while this clone's mark names another commit at counter 4) and `old` (counter 2, two retired rows, no
    `prefixes`); and the clone `a`."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge in a")
    blob = world.git(a, "hash-object", "-w", ".tessera/registries.toml")
    commits = {
        "refs/tessera/alloc/roadmap": raw_commit(world, a, {"counter": "0\n", "registry": "roadmap\n"},
                                                 "Initialise ledger roadmap\n"),
        "refs/tessera/alloc/idle": raw_commit(world, a, {"counter": "5\n", "registry": "idle\n", "prefixes": "IDL\n"},
                                              "Initialise ledger idle\n"),
        "refs/tessera/floor/IDL": raw_commit(world, a, {"prefix": "IDL\n", "counter": "5\n",
                                                        "purged": "former\t" + "1" * 40 + "\t5\t" + "2" * 40 + "\n"}, "Floor IDL at 5\n"),
        "refs/tessera/alloc/seen": raw_commit(world, a, {"counter": "0\n", "registry": "seen\n", "prefixes": "SEN\n"},
                                              "Initialise ledger seen\n"),
        "refs/tessera/alloc/old": raw_commit(world, a, {
            "counter": "2\n", "registry": "old\n",
            "entries": f"1\tretired\tOLD-1.md\t{blob}\n2\tretired\tOLD-2.md\t{blob}\n",
            "granted": "1\t2026-01-01\n2\t2026-01-01\n"}, "Initialise ledger old\n"),
    }
    world.git(a, "push", "-q", "origin", *(f"{commit}:{ref}" for ref, commit in commits.items()))
    ok(world.tessr(a, "status"), "status after the four ledgers landed")
    seen_before = raw_commit(world, a, {"counter": "4\n", "registry": "seen\n", "prefixes": "SEN\n", "op": "mint 4\n"},
                             "A history of seen this remote lost\n")
    path = a / ".git/tessera/high-water.json"
    recorded = json.loads(path.read_text("utf-8"))
    recorded["seen"] = {"ledger": seen_before, "counter": 4}
    write_lf(path, json.dumps(recorded))
    return remote, a, commits


def quiet_plan(world, repo: Path, remote: Path, *argv: str) -> dict:
    """`tessr ledger purge <argv> --plan --json` with no status before it (a status would judge the `seen` mark a
    regression), asserting that it wrote nothing."""
    before = git_state(world, repo, remote)
    result = world.tessr(repo, "ledger", "purge", *argv, "--plan", "--json")
    after = git_state(world, repo, remote)
    assert not diff_state(before, after), f"purge {argv} --plan wrote: {diff_state(before, after)}"
    return ok(result, f"purge {' '.join(argv)} --plan")


def test_ac133_a_ledger_that_granted_no_number_purges_with_nothing_to_keep(world):
    remote, a, commits = ungranted_remote(world)
    roadmap, idle_floor = commits["refs/tessera/alloc/roadmap"], commits["refs/tessera/floor/IDL"]

    plan = quiet_plan(world, a, remote, "roadmap")
    assert plan["ledger"] == {"ref": "refs/tessera/alloc/roadmap", "head": roadmap, "counter": 0}, plan["ledger"]
    assert (plan["granted"], plan["floors"], plan["forgotten"]) == (False, [], []), plan
    text = ok(world.tessr(a, "ledger", "purge", "roadmap", "--plan"), "purge roadmap --plan (text)").out
    lines = text.splitlines()
    for line in (f"delete refs/tessera/alloc/roadmap at {roadmap} (counter 0)", "no number granted: no floor written",
                 f"digest {plan['digest']}"):
        assert line in lines, f"the plan text lacks {line!r}:\n{text}"
    assert not any(line.startswith(("floor ", "  ")) for line in lines), text

    before = world.remote_refs(remote)
    landed = ok(applied(world, a, plan), "purge roadmap, no --forget")
    after = world.remote_refs(remote)
    assert after == {name: oid for name, oid in before.items() if name != "refs/tessera/alloc/roadmap"}, (before, after)
    assert (landed["deleted"], landed["floors"], landed["next"]) == (["refs/tessera/alloc/roadmap"], [], None), landed

    idle = quiet_plan(world, a, remote, "idle")
    assert (idle["granted"], idle["floors"]) == (False, []), idle
    ok(applied(world, a, idle), "purge idle")
    shown = world.remote_refs(remote)
    assert "refs/tessera/alloc/idle" not in shown and shown["refs/tessera/floor/IDL"] == idle_floor, shown

    seen = quiet_plan(world, a, remote, "seen")
    assert seen["granted"] is True, seen
    assert seen["floors"] == [{"prefix": "SEN", "ref": "refs/tessera/floor/SEN", "counter": 4, "parent": None,
                               "was": None}], seen["floors"]

    held = world.remote_refs(remote)
    for mode in (("--plan",), ("--confirm", "old", "--digest", "0" * 16)):
        error = refused(world.tessr(a, "ledger", "purge", "old", *mode, "--json"), "E-PURGE-PREFIX", f"purge old {mode}")
        assert error["location"] == "refs/tessera/alloc/old" and "[registries.old]" in error["next"], error
    assert world.remote_refs(remote) == held


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
def test_ac130_an_interrupt_just_before_the_typed_keys_read_exits_130_sending_nothing(world):
    """The typed key is read through `doorlog.Answers` (`support.terminal.LATE_INTERRUPT`)."""
    remote, a, _, _ = withdrawn_remote(world)
    ok(world.tessr(a, "status"), "start the engine")
    before = world.remote_refs(remote)
    done = interrupted_at_prompt(world, a, "ledger", "purge", "plan")
    assert (done.code, done.err) == (130, b""), done.shown()
    assert b"type the registry's key (plan)" in done.out and world.remote_refs(remote) == before, done.shown()


# -- AC-130: a ref under refs/tessera/floor/ whose name is no prefix is no floor -----------------------------------

def stray_commit(world, repo: Path, kind: str, name: str) -> str:
    """What a stray floor ref holds: a commit that is no floor commit; a floor commit naming its own suffix as its
    prefix at counter 99; or one whose `purged` line names no commit, which a floor of a prefix is refused
    `E-ALLOC-REGRESSION` for."""
    if kind == "no-floor":
        return raw_commit(world, repo, {"README": "not a floor\n"}, "no floor commit")
    if kind == "malformed":
        return raw_commit(world, repo, {"prefix": f"{name}\n", "counter": "99\n", "purged": "plan\t" + "1" * 40 + "\t99\n"},
                          f"Floor {name} at 99, its purged line naming no commit")
    return raw_commit(world, repo, {"prefix": f"{name}\n", "counter": "99\n",
                                    "purged": "plan\t" + "1" * 40 + "\t99\t" + "2" * 40 + "\n"}, f"Floor {name} at 99")


STRAYS = [pytest.param("plan", "no-floor", id="plan-no-floor"), pytest.param("plan", "floor", id="plan-floor-99"),
          pytest.param("ABCDEFGHI", "floor", id="nine-characters-floor-99"),
          pytest.param("plan", "malformed", id="plan-malformed-floor")]


def answers(world, repo: Path, argvs: list[tuple[str, ...]]) -> list[tuple[int, str, str]]:
    return [(result.code, result.out, result.err) for result in (world.tessr(repo, *argv) for argv in argvs)]


@pytest.mark.parametrize("name, kind", STRAYS)
def test_ac130_a_floor_ref_whose_name_is_no_prefix_changes_no_purge(world, name, kind):
    """ADR-13.2: with `refs/tessera/floor/<name>` added on the remote, `ledger purge plan --plan` prints the bytes it
    prints without it, digest included, exit 0, never `E-ALLOC-REGRESSION`; the confirmed purge writes the floor of
    PLN at 7 and leaves the stray ref as it was; `setup clear --plan` lists it with the floors, since it deletes every
    ref under that name."""
    remote, a, _, _ = withdrawn_remote(world)
    stray = f"refs/tessera/floor/{name}"
    without = (plan_text(world, a, "plan"), planned(world, a, remote, "plan")["digest"])
    world.git(a, "push", "-q", "origin", f"{stray_commit(world, a, kind, name)}:{stray}")
    held = world.remote_refs(remote)[stray]
    assert (plan_text(world, a, "plan"), planned(world, a, remote, "plan")["digest"]) == without, \
        f"the plan read {stray}"
    plan = planned(world, a, remote, "plan")
    ok(applied(world, a, plan), "the confirmed purge beside the stray ref")
    refs = world.remote_refs(remote)
    assert world.git(a, "show", f"{refs[FLOOR]}:counter") == "7" and refs[stray] == held, refs
    cleared = world.tessr(a, "setup", "clear", "--plan")
    assert cleared.code == 0 and stray in cleared.out, f"setup clear's plan does not list {stray}:\n{cleared.out}"


@pytest.mark.parametrize("name, kind", STRAYS)
def test_ac130_every_reader_ignores_a_floor_ref_whose_name_is_no_prefix(world, name, kind):
    """ADR-13.2: in a local repository whose `plan` was purged at 3 and declared again, a stray
    `refs/tessera/floor/<name>` changes no byte and no exit of convergence's plan, check, status, a mint's plan, an
    adoption's plan, sync's plan and a horizon's plan; the convergence then creates plan's Ledger at counter 3, never 99, and the first mint is
    PLN-4."""
    repo = purged(world, f"readers-{name}-{kind}")
    (repo / "docs/plan").mkdir(exist_ok=True)
    write_lf(repo / "docs/plan/PLN-5.md", "# PLN-5 — Plan 5\n\nBody.\n")
    argvs = [("setup", "converge", "--plan"), ("check", "--verbose"), ("status",), ("mint", "plan", "Next", "--plan"),
             ("adopt", "docs/plan/PLN-5.md", "--plan"), ("sync", "--plan"), ("setup", "horizon", "HEAD", "--plan")]
    world.owned.discard(repo)  # no word is given while the answers of a Registry with no Ledger are compared
    without = answers(world, repo, argvs)
    world.git(repo, "update-ref", f"refs/tessera/floor/{name}", stray_commit(world, repo, kind, name))
    assert answers(world, repo, argvs) == without, f"a reader read refs/tessera/floor/{name}"
    world.first_ledgers(repo, "plan")
    assert world.ledger_file(repo, "refs/tessera/alloc/plan", "counter") == "3\n"
    assert ok(world.tessr(repo, "mint", "plan", "Next", "--json"), "mint")["id"] == "PLN-4"


# -- ADR-13.2: a purge refuses a declared Global registry --------------------------------------------------------------

def test_a_purge_of_a_declared_global_registry_is_refused_and_of_one_no_longer_declared_is_planned(world):
    """With the Global registry declared on the Default branch, `tessr ledger purge <its key> --plan` and the purge
    confirmed print `E-PURGE-DECLARED`'s two lines byte for byte, exit 1, as for any declared Registry (a purge with
    no confirmation is told to read the plan, which refuses), and no ref moves: applied, the purge would delete the
    record of every name the Ledger retired or released while their rows still stand. With its table removed and
    landed, the plan is printed as for any Registry no longer declared."""
    repo = names_fixture(world)
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    for argv in (("--plan",), ("--confirm", "global", "--digest", "0" * 16)):
        refused_text = world.tessr(repo, "ledger", "purge", "global", *argv)
        assert (refused_text.code, refused_text.out, refused_text.err) == (1, "", (
            "tessr: error[E-PURGE-DECLARED]: global: a purge deletes only an undeclared registry's history; expected "
            "the global registry global no longer declared on the default branch, found the global registry global "
            "declared.\n  next: remove [global] from the configuration on the default branch first\n")), \
            (argv, refused_text.err)
        assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/") == refs, argv
    config = repo / ".tessera/registries.toml"
    text = config.read_text("utf-8")
    assert GLOBAL_REGISTRIES in text, "the premise: the fixture's configuration ends with its [global] tables"
    write_lf(config, text.replace(GLOBAL_REGISTRIES, "").replace('names = ["Decisions"]\n', ""))
    world.commit_all(repo, "the Global registry is no longer declared")
    plan = world.tessr(repo, "ledger", "purge", "global", "--plan", "--json")
    assert plan.code == 0 and plan.json()["registry"] == "global" and plan.json()["forgotten"], plan.out + plan.err
    assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/") == refs


# -- AC-130: a floor ref holding no floor commit of its prefix refuses the writers of that prefix alone ------------

ADR_HEAD = HEAD.replace('prefix = "DEC"', 'prefix = "ADR"')
OLD = PLAN.format(key="old").replace('"PLN"', '"OLD"').replace('"Plans"', '"Old"')
JUNK_NEXT = f"restore {FLOOR} to the last floor commit of its prefix, by a push"
JUNK_KINDS = [pytest.param("no-floor", id="no-floor-commit"), pytest.param("adr-floor", id="floor-commit-of-ADR")]


def junk_commit(world, repo: Path, kind: str) -> str:
    """What `refs/tessera/floor/PLN` is pushed to: a commit that is no floor commit, or a well-formed floor commit
    whose `prefix` file reads ADR, the prefix of the declared Registry `adr`."""
    if kind == "no-floor":
        return raw_commit(world, repo, {"README": "not a floor\n"}, "no floor commit")
    return raw_commit(world, repo, {"prefix": "ADR\n", "counter": "99\n",
                                    "purged": "adr\t" + "1" * 40 + "\t99\t" + "2" * 40 + "\n"}, "Floor ADR at 99")


def configure(world, repo: Path, body: str, message: str) -> None:
    """Commit `body` as the configuration and push it."""
    world.write_config(repo, body, "origin")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    world.git(repo, "push", "-q", "origin", "main")


def junk_floor_remote(world) -> tuple[Path, Path]:
    """AC-130's fixture for a floor ref holding no floor commit: a remote whose `plan` (PLN) granted PLN-1 and PLN-2
    and was purged by clone `a`, its floor at 2, beside a declared Registry `adr` of prefix ADR and an undeclared Ledger
    `old` of prefix OLD that granted OLD-1 and is not purged."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, ADR_HEAD + PLAN.format(key="plan") + OLD)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge in a")
    retire_all(world, a, mint(world, a, "plan", 2) + mint(world, a, "old", 1))
    for key in ("plan", "old"):
        shutil.rmtree(a / "docs" / key)
    configure(world, a, ADR_HEAD, "withdraw plan and old")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge after the withdrawal")
    ok(applied(world, a, planned(world, a, remote, "plan")), "the purge of plan")
    assert world.git(a, "show", f"{world.remote_refs(remote)[FLOOR]}:counter") == "2", "the premise: PLN's floor is at 2"
    return remote, a


def push_floor(world, repo: Path, commit: str | None) -> None:
    """`refs/tessera/floor/PLN` pushed to `commit` on the remote, or deleted there when None, then fetched."""
    world.git(repo, "push", "-q", "-f", "origin", f"{commit}:{FLOOR}" if commit else f":{FLOOR}")
    ok(world.tessr(repo, "system", "fetch"), "the fetch after the floor ref moved")


def notice_of(commit: str, prefix: str = "PLN") -> str:
    return (f"tessr: notice[floor]: refs/tessera/floor/{prefix} holds {commit}, which is no floor commit of {prefix}: "
            f"every write under {prefix} is refused until it is restored")


def shown(what: str, result) -> str:
    return f"{what}: exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def written_state(world, repo: Path, remote: Path) -> dict:
    """What a refused writer leaves byte-unchanged (`git_state`): the engine's derived index aside, a cache any read
    may fill, never a ref, a file of the tree or a Ledger commit."""
    state = git_state(world, repo, remote)
    return {**state, "runtime": {name: data for name, data in state["runtime"].items()
                                 if not name.startswith("tessera/index/")}}


def refused_at_junk(world, repo: Path, remote: Path | None, junk: str, argv: tuple[str, ...], prefix: str = "PLN"
                    ) -> None:
    """`tessr <argv>` refused `E-ALLOC-REGRESSION` at the floor ref, its two lines as ADR-13.2 states them, writing
    nothing: every ref of the clone and of the remote, the working tree, the index, the high-water marks and the rest
    of the runtime state (`written_state`)."""
    before = written_state(world, repo, remote)
    result = world.tessr(repo, *argv)
    after = written_state(world, repo, remote)
    ref = f"refs/tessera/floor/{prefix}"
    expected = (f"tessr: error[E-ALLOC-REGRESSION]: {ref}: the floor ref does not hold a floor commit; expected a "
                f"floor commit whose `prefix` file names {prefix}, found {junk}.\n"
                f"  next: restore {ref} to the last floor commit of its prefix, by a push\n")
    assert (result.code, result.err) == (1, expected), shown(f"tessr {' '.join(argv)}", result)
    assert NOTICE_HEAD not in result.out, shown(f"tessr {' '.join(argv)} prints the notice beside its refusal", result)
    assert not diff_state(before, after), f"tessr {' '.join(argv)} wrote: {diff_state(before, after)}"


NOTICE_HEAD = "tessr: notice[floor]:"
KEPT = "docs/adr/ADR-7" + ".md"
"""A file of `adr` that no Ledger row binds, which `tessr adopt --plan` plans."""


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_changes_no_reader_and_no_writer_under_another_prefix(world, kind):
    """ADR-13.2: `tessr mint adr`, `check`, `status`, `setup horizon` and the purge of `old` (prefix OLD) answer with
    `refs/tessera/floor/PLN` holding no floor commit of PLN as with no such ref, byte for byte and exit for exit, plus
    one notice line on standard output after the answer; the purge's digest is the same, and it applies; the fetch,
    with no mark it refuses, exits 0."""
    remote, a = junk_floor_remote(world)
    read = world.git(a, "rev-parse", "origin/main")
    argvs = [("check", "--verbose"), ("status",), ("setup", "horizon", read, "--plan"), ("mint", "adr", "Item", "--plan"),
             ("ledger", "purge", "old", "--plan"), ("setup", "converge", "--plan"), ("sync", "--plan"),
             ("adopt", KEPT, "--plan")]
    write_lf(a / KEPT, "# ADR-7 — Kept\n\nBody.\n")
    push_floor(world, a, None)
    first = world.tessr(a, "mint", "adr", "Item")
    assert first.code == 0 and "ADR-1" in first.out, shown("mint adr with no floor ref", first)
    without = answers(world, a, argvs)
    digest = planned(world, a, remote, "old")["digest"]

    junk = junk_commit(world, a, kind)
    world.git(a, "push", "-q", "origin", f"{junk}:{FLOOR}")
    fetched = world.tessr(a, "system", "fetch")
    assert (fetched.code, fetched.err) == (0, ""), shown("the fetch with no mark it refuses", fetched)
    with_junk = answers(world, a, argvs)
    for argv, (code, out, err), (junk_code, junk_out, junk_err) in zip(argvs, without, with_junk):
        assert (junk_code, junk_err, junk_out) == (code, err, out + notice_of(junk) + "\n"), (
            f"tessr {' '.join(argv)}\nwithout the ref: exit {code}\nstdout:\n{out}\nstderr:\n{err}\n"
            f"with the ref: exit {junk_code}\nstdout:\n{junk_out}\nstderr:\n{junk_err}")
    second = world.tessr(a, "mint", "adr", "Item")
    assert (second.code, second.err, second.out) == (
        0, first.err, first.out.replace("ADR-1", "ADR-2") + notice_of(junk) + "\n"), (
        f"mint adr with no floor ref:\n{shown('first', first)}\nwith the ref:\n{shown('second', second)}")
    old = planned(world, a, remote, "old")
    assert old["digest"] == digest, ("the floor ref is an input of the purge's digest", digest, old)
    assert old["floor_notices"] == [{"ref": FLOOR, "prefix": "PLN", "commit": junk}], old
    landed = world.tessr(a, "ledger", "purge", "old", "--confirm", "old", "--digest", digest)
    assert landed.code == 0 and landed.out.endswith(notice_of(junk) + "\n"), shown("the purge of old", landed)
    refs = world.remote_refs(remote)
    assert (refs[FLOOR], world.git(a, "show", f"{refs['refs/tessera/floor/OLD']}:counter")) == (junk, "1"), refs


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_refuses_every_writer_of_its_prefix(world, kind):
    """ADR-13.2: with `plan` (PLN) declared again after the purge and `refs/tessera/floor/PLN` holding no floor commit
    of PLN, the convergence, a mint and an adoption into it, and the sync that grants its drafted id, each with and
    without `--plan`, are refused `E-ALLOC-REGRESSION` at that ref, naming its commit, and write nothing."""
    remote, a = junk_floor_remote(world)
    configure(world, a, ADR_HEAD + PLAN.format(key="plan"), "plan again")
    junk = junk_commit(world, a, kind)
    push_floor(world, a, junk)
    (a / "docs/plan").mkdir()
    write_lf(a / "docs/plan/PLN-9.md", "# PLN-9 — Kept\n\nBody.\n")
    for argv in (("setup", "converge"), ("mint", "plan", "Next"), ("adopt", "docs/plan/PLN-9.md")):
        for plan in ((), ("--plan",)):
            refused_at_junk(world, a, remote, junk, (*argv, *plan))
    (a / "docs/plan/PLN-9.md").unlink()
    drafted = world.tessr(a, "mint", "plan", "Drafted", "--provisional", "--json")
    assert drafted.code == 0 and "-draft-" in payload(drafted)["id"], shown("the provisional mint", drafted)
    for plan in ((), ("--plan",)):
        refused_at_junk(world, a, remote, junk, ("sync", *plan))
    assert "refs/tessera/alloc/plan" not in world.remote_refs(remote), world.remote_refs(remote)


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_refuses_the_purge_that_writes_its_prefix(world, kind):
    """ADR-13.2: the purge of `roadmap`, an undeclared Ledger of prefix PLN that granted PLN-3, would write the floor
    of PLN: its plan and its apply are refused `E-ALLOC-REGRESSION` at that ref and write nothing."""
    remote, a = junk_floor_remote(world)
    configure(world, a, ADR_HEAD + PLAN.format(key="roadmap"), "PLN under roadmap")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge roadmap")
    retire_all(world, a, mint(world, a, "roadmap", 1))
    shutil.rmtree(a / "docs/roadmap")
    configure(world, a, ADR_HEAD, "withdraw roadmap")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge after withdrawing roadmap")
    digest = planned(world, a, remote, "roadmap")["digest"]
    junk = junk_commit(world, a, kind)
    push_floor(world, a, junk)
    refused_at_junk(world, a, remote, junk, ("ledger", "purge", "roadmap", "--plan"))
    refused_at_junk(world, a, remote, junk, ("ledger", "purge", "roadmap", "--confirm", "roadmap", "--digest", digest))
    configure(world, a, ADR_HEAD + PLAN.format(key="roadmap").replace('"PLN"', '"RDM"'), "roadmap under RDM")
    for plan in ((), ("--plan",)):
        refused_at_junk(world, a, remote, junk, ("setup", "converge", *plan))


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_of_the_global_prefix_refuses_its_writers_in_local_mode(world, kind):
    """ADR-13.2, the Global registry's prefix in Local mode: with `refs/tessera/floor/GLOBAL` holding no floor commit
    of GLOBAL, a name's mint and its plan and the convergence and its plan are refused `E-ALLOC-REGRESSION` at that
    ref and write nothing; a mint into `dec` (prefix DEC) answers, the notice printed after it."""
    repo = names_fixture(world)
    junk = junk_commit(world, repo, kind)
    world.git(repo, "update-ref", "refs/tessera/floor/GLOBAL", junk)
    status = world.tessr(repo, "status")
    assert status.code == 0 and status.out.endswith(notice_of(junk, "GLOBAL") + "\n"), shown("status", status)
    for argv in (("mint", "global", "Fresh"), ("setup", "converge")):
        for plan in ((), ("--plan",)):
            refused_at_junk(world, repo, None, junk, (*argv, *plan), "GLOBAL")
    minted = world.tessr(repo, "mint", "dec", "Other")
    assert minted.code == 0 and minted.out.endswith(notice_of(junk, "GLOBAL") + "\n"), shown("mint dec", minted)


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_the_fetch_refuses_at_a_junk_floor_in_place_of_a_mark(world, kind):
    """ADR-13.2: in a clone whose mark of `plan` at 9 the fetch refuses (the purged line records 7), with
    `refs/tessera/floor/PLN` holding no floor commit of PLN, the fetch is refused at that ref in place of the mark's
    refusal, the mark kept; with no such mark, the fetch exits 0 and prints nothing on standard error."""
    a, b, seen = stale_mark_after_purge(world)
    held = {name: mark for name, mark in marks(b).items() if name != "plan"}
    written = {**held, "plan": {**seen, "counter": 9}}
    write_lf(b / ".git/tessera/high-water.json", json.dumps(written))
    junk = junk_commit(world, a, kind)
    world.git(a, "push", "-q", "-f", "origin", f"{junk}:{FLOOR}")
    fetched = world.tessr(b, "system", "fetch")
    expected = (f"tessr: error[E-ALLOC-REGRESSION]: {FLOOR}: the floor ref does not hold a floor commit; expected a "
                f"floor commit whose `prefix` file names PLN, found {junk}.\n  next: {JUNK_NEXT}\n")
    assert (fetched.code, fetched.err) == (1, expected), shown("the fetch of a clone whose mark it refuses", fetched)
    assert marks(b) == written, ("the refused fetch keeps the mark", marks(b))
    other = "refs/tessera/floor/ABC"
    world.git(a, "push", "-q", "origin", f"{junk}:{other}")
    fetched = world.tessr(b, "system", "fetch")
    assert fetched.code == 1 and fetched.err.startswith(f"tessr: error[E-ALLOC-REGRESSION]: {other}: "), \
        shown(f"the fetch refuses at the first such ref in ref order, {other}", fetched)
    write_lf(b / ".git/tessera/high-water.json", json.dumps(held))
    fetched = world.tessr(b, "system", "fetch")
    assert (fetched.code, fetched.err) == (0, ""), shown("the fetch with no mark it refuses", fetched)


def junk_names_fixture(world, kind: str, prefix: str) -> tuple[Path, str]:
    """The names fixture in Local mode, its `refs/tessera/floor/<prefix>` holding a junk commit (`junk_commit`), the
    engine started by a status that prints its notice."""
    repo = names_fixture(world)
    junk = junk_commit(world, repo, kind)
    world.git(repo, "update-ref", f"refs/tessera/floor/{prefix}", junk)
    status = world.tessr(repo, "status")
    assert status.code == 0 and status.out.endswith(notice_of(junk, prefix) + "\n"), shown("status", status)
    return repo, junk


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_refuses_the_commit_hooks_adoption_into_its_prefix(world, kind):
    """ADR-13.2: under `policy.adopt_on_commit = true`, the commit hook's adoption of a staged file of `dec` (prefix
    DEC), with `refs/tessera/floor/DEC` holding no floor commit of DEC, is refused `E-ALLOC-REGRESSION` at that ref:
    `tessr system pre-commit` exits 1, so git makes no commit, and nothing is written."""
    repo = names_fixture(world)
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + "\n[policy]\nadopt_on_commit = true\n")
    world.commit_all(repo, "adopt on commit")
    junk = junk_commit(world, repo, kind)
    world.git(repo, "update-ref", "refs/tessera/floor/DEC", junk)
    ok(world.tessr(repo, "status"), "the engine started")
    write_lf(repo / "docs/dec/new.md", "# New\n\nBody.\n")
    world.git(repo, "add", "docs/dec/new.md")
    refused_at_junk(world, repo, None, junk, ("system", "pre-commit"), "DEC")


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_refuses_the_adoption_of_a_name_under_its_prefix(world, kind):
    """ADR-13.2: with `refs/tessera/floor/GLOBAL` holding no floor commit of GLOBAL, `tessr adopt docs/names.md#Fresh`,
    a declaring row no Ledger binds, is refused `E-ALLOC-REGRESSION` at that ref with and without `--plan`, and writes
    nothing."""
    repo, junk = junk_names_fixture(world, kind, "GLOBAL")
    names = repo / "docs/names.md"
    write_lf(names, names.read_text("utf-8") + "| Fresh | | A name no Ledger binds |\n")
    for plan in ((), ("--plan",)):
        refused_at_junk(world, repo, None, junk, ("adopt", "docs/names.md#Fresh", *plan), "GLOBAL")


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_a_junk_floor_refuses_the_sync_of_a_drafted_name_under_its_prefix(world, kind):
    """ADR-13.2: with a name drafted by `tessr mint global "Fresh" --provisional` and `refs/tessera/floor/GLOBAL`
    holding no floor commit of GLOBAL, `tessr sync`, which would grant it, is refused `E-ALLOC-REGRESSION` at that ref
    with and without `--plan`, and writes nothing."""
    repo, junk = junk_names_fixture(world, kind, "GLOBAL")
    drafted = world.tessr(repo, "mint", "global", "Fresh", "--provisional", "--json")
    assert drafted.code == 0 and "-draft-" in payload(drafted)["id"], shown("the drafted name", drafted)
    for plan in ((), ("--plan",)):
        refused_at_junk(world, repo, None, junk, ("sync", *plan), "GLOBAL")


@pytest.mark.parametrize("kind", JUNK_KINDS)
def test_ac130_draft_stop_plan_prints_the_notice_of_a_junk_floor_it_grants_nothing_under(world, kind):
    """ADR-13.2: on a branch that drafts, with `refs/tessera/floor/GLOBAL` holding no floor commit of GLOBAL and nothing
    drafted under it, `tessr draft stop --plan` answers its plan, `floor_notices` at the top of its JSON answer and the
    notice as the last line of its text."""
    repo, junk = junk_names_fixture(world, kind, "GLOBAL")
    world.git(repo, "switch", "-q", "-c", "drafting")
    ok(world.tessr(repo, "draft", "start"), "draft start")
    planned_json = ok(world.tessr(repo, "draft", "stop", "--plan", "--json"), "draft stop --plan --json")
    assert planned_json.get("floor_notices") == [{"ref": "refs/tessera/floor/GLOBAL", "prefix": "GLOBAL",
                                                  "commit": junk}], planned_json
    text = world.tessr(repo, "draft", "stop", "--plan")
    assert text.code == 0 and text.out.endswith(notice_of(junk, "GLOBAL") + "\n"), shown("draft stop --plan", text)
