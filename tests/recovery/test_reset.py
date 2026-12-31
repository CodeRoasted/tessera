"""`tessr ledger reset` and the `released` state (ADR-13.2): AC-103 to AC-111.

The invariant under test first: a reset never hands out a number twice (AC-105, AC-106). Every remote is a
local bare repository; nothing touches a network remote. Every `--plan` of these fixtures runs through
`planned`, which also proves AC-104's first clause: the plan wrote nothing."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable

import pytest

from support.check import shim
from support.lsp import Session as LspSession
from support.mcp import CLIENT, Mcp
from support.names import names_fixture
from support.recovery import VERBS, diff_state, git_state
from support.rows import GLOSSARY, file_repo
from support.stacks import BOUND_SECONDS
from support.superseded import superseding
from support.world import (COMMAND_SECONDS, FIXTURES, OLD_GIT, WAIT_SECONDS, command_shim, joined, path_first,
                           run_bounded, write_lf)
from support.terminal import interrupted_at_prompt, interrupted_at_the_question
from tessr.doors.client import Client
from tessr.engine.service import Service
from tessr.recovery import reset as resetting

REF = "refs/tessera/alloc/dec"
GOLDENS = FIXTURES / "reset"

REGISTRIES = """\
schema = 15

[project]
name = "reset"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{n:04}-{title}.md"
"""

AC103_FILES = {
    **{f"docs/dec/{n:04}-{letter}.md": f"# DEC-{n} — {letter.upper()}\n\nBody {letter}.\n"
       for n, letter in zip(range(1, 6), "abcde")},
    **{f"docs/dec/notes-{name}.md": f"# Notes {name}\n\nUnnumbered {name}.\n" for name in ("x", "y", "z")},
}


# -- helpers ----------------------------------------------------------------------------------------------------

def run(world, repo, *argv):
    result = world.tessr(repo, *argv)
    return result


def payload(result):
    return json.loads(result.out)


def codes(result):
    error = result.error()
    errors = error if isinstance(error, list) else [error]
    return [error["code"] for error in errors]


def ok(result, what):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return payload(result) if result.out.startswith("{") else result


def planned(world, repo: Path, remote: Path | None, *args: str) -> dict:
    """`tessr ledger reset dec --plan … --json`, asserting that it wrote nothing (AC-104)."""
    ok(run(world, repo, "status"), "status before the plan")
    before = git_state(world, repo, remote)
    result = run(world, repo, "ledger", "reset", *(args or ("dec",)), "--plan", "--json")
    after = git_state(world, repo, remote)
    assert not diff_state(before, after), f"reset --plan wrote: {diff_state(before, after)}"
    return ok(result, "reset --plan")


def applied(world, repo: Path, plan: dict, *args: str):
    return run(world, repo, "ledger", "reset", *(args or (plan["registry"],)), "--confirm", plan["registry"],
               "--digest", plan["digest"], "--json")


def remote_fixture(world, files: dict[str, str] | None = None):
    remote = world.seeded_remote(REGISTRIES, files)
    return remote


def converged(world, remote: Path, name: str) -> Path:
    clone = world.clone(remote, name)
    ok(run(world, clone, "setup", "converge", "--json"), f"converge in {name}")
    return clone


def mint(world, repo: Path, title: str):
    return run(world, repo, "mint", "dec", title, "--json")


def ledger_rows(world, repo: Path, ref: str) -> list[str]:
    return (world.ledger_file(repo, ref, "entries") or "").splitlines()


def ac103_remote(world):
    """AC-103's registry on a remote: 0001-a … 0005-e numbered, notes-x/y/z adopted as 6–8, entry 3 retired."""
    remote = remote_fixture(world, AC103_FILES)
    clone = converged(world, remote, "a")
    adopted = ok(run(world, clone, "adopt", "docs/dec", "--json"), "adopt the unnumbered files")
    assert [row["id"] for report in adopted["registries"] for row in report["adopted"]] == ["DEC-6", "DEC-7", "DEC-8"]
    ok(run(world, clone, "retire", "--now", "DEC-3", "--force", "--json"), "retire DEC-3")
    return remote, clone


def ac103_local(world):
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    for rel, text in AC103_FILES.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "configuration and documents")
    ok(run(world, repo, "setup", "converge", "--json"), "converge")
    ok(run(world, repo, "adopt", "docs/dec", "--json"), "adopt")
    ok(run(world, repo, "retire", "--now", "DEC-3", "--force", "--json"), "retire")
    return repo


def mint_many(clone: Path, label: str, count: int, numbers: list[int], errors: list) -> None:
    client = Client(clone)
    for index in range(count):
        status, body = client.request("POST", "/v1/mint", {"registry": "dec", "title": f"{label} {index}",
                                                           "provisional": False, "plan": False})
        if status != 200:
            errors.append((label, body))
            return
        numbers.append(body["number"])


def ops_after(world, repo: Path, base: str, tip: str) -> list[tuple[str, list[str], str]]:
    """(commit, op lines, entries) of every ledger commit after `base` up to `tip`."""
    out = []
    for commit in world.git(repo, "rev-list", f"{base}..{tip}").split():
        out.append((commit, (world.ledger_file(repo, commit, "op") or "").splitlines(),
                    world.ledger_file(repo, commit, "entries") or ""))
    return out


# -- AC-105 — never twice, with a concurrent writer ---------------------------------------------------------------

def test_ac105_a_mint_between_plan_and_apply_moves_the_plan(world):
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    plan = planned(world, a, remote)
    assert plan["released"], plan
    minted = ok(mint(world, b, "between"), "B's mint")
    before = world.remote_refs(remote)
    result = applied(world, a, plan)
    assert (result.code, codes(result)) == (1, ["E-RESET-MOVED"]), result.out
    after = world.remote_refs(remote)
    assert after == before, f"the refused apply moved remote refs: {before} -> {after}"
    assert after[REF] == world.git(b, "rev-parse", "refs/tessera/fetched/origin/dec"), "the ledger is not B's"
    assert not [name for name in after if name.startswith("refs/tessera/reset/")], after
    assert minted["number"] == 9


class BarrierReset(resetting.Reset):
    """A reset whose push waits until the other clone's apply also reaches its push: the race UGD-18 item 5
    states, forced on every round. Records the commit it pushed and the push's own report."""

    def __init__(self, *args, barrier: threading.Barrier, record: dict, **kwargs):
        super().__init__(*args, **kwargs)
        self.barrier = barrier
        self.record = record

    def push(self, commit, old, alloc, created):
        self.record["commit"] = commit
        self.barrier.wait(timeout=60)
        result = super().push(commit, old, alloc, created)
        self.record["report"] = (result.stdout + result.stderr).decode("utf-8", "replace")
        self.record["exit"] = result.returncode
        return result


ROUNDS = int(os.environ.get("TESSR_AC105_ROUNDS", "10"))


def test_ac105_two_concurrent_applies_exactly_one_lands(world):
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    services = {name: Service(clone) for name, clone in (("a", a), ("b", b))}
    for round_number in range(1, ROUNDS + 1):
        barrier = threading.Barrier(2)
        records = {name: {} for name in services}
        outcomes: dict[str, object] = {}

        def apply(name):
            service = services[name]
            service.resetter = lambda state, service=service, name=name: BarrierReset(
                service.git, service.runtime, state, service.index, lambda: service._view(state),
                barrier=barrier, record=records[name])
            body = {"registry": "dec", "floor": 100 * round_number}
            plan = service.reset(body, True)
            try:
                outcomes[name] = service.reset({**body, "confirm": "dec", "digest": plan["digest"]}, False)
            except Exception as exc:
                outcomes[name] = exc

        planned_on = world.remote_refs(remote)[REF]
        threads = [threading.Thread(target=apply, args=(name,)) for name in services]
        for thread in threads:
            thread.start()
        for thread in threads:
            joined(thread, "a concurrent reset apply")
        shown = world.remote_refs(remote)
        created = f"refs/tessera/reset/dec/{round_number}"
        winners = [name for name, outcome in outcomes.items() if isinstance(outcome, dict)]
        losers = [name for name in outcomes if name not in winners]
        detail = f"round {round_number}: outcomes {outcomes}, records {records}, remote {shown}"
        assert len(winners) == 1 and len(losers) == 1, detail
        winner, loser = winners[0], losers[0]
        moved = getattr(outcomes[loser], "diagnostics", [None])[0]
        assert (moved.code, moved.location, moved.expected) == (
            "E-RESET-MOVED", REF, f"{REF} at {planned_on} and no {created}"), detail
        assert outcomes[winner]["ledger"] == records[winner]["commit"] == shown[REF] == shown[created], detail
        assert records[loser]["commit"] not in shown.values(), detail
        assert outcomes[winner]["refs"] == [REF, created], detail
        assert records[loser]["commit"] not in str(outcomes[loser]).split("read back:")[1], detail
        resets = sorted(name for name in shown if name.startswith("refs/tessera/reset/dec/"))
        assert resets == sorted(f"refs/tessera/reset/dec/{k}" for k in range(1, round_number + 1)), detail


def test_ac105_two_cli_applies_planned_on_one_head(world):
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    plans = {name: planned(world, clone, remote) for name, clone in (("a", a), ("b", b))}
    results = {}

    def apply(name, clone):
        results[name] = applied(world, clone, plans[name])

    threads = [threading.Thread(target=apply, args=item) for item in (("a", a), ("b", b))]
    for thread in threads:
        thread.start()
    for thread in threads:
        joined(thread, "a tessr ledger reset apply", COMMAND_SECONDS + WAIT_SECONDS)
    exits = sorted((result.code, codes(result) if result.code else []) for result in results.values())
    assert exits == [(0, []), (1, ["E-RESET-MOVED"])], {name: result.out for name, result in results.items()}
    shown = world.remote_refs(remote)
    winner = next(payload(result) for result in results.values() if result.code == 0)
    assert [name for name in shown if name.startswith("refs/tessera/reset/")] == ["refs/tessera/reset/dec/1"], shown
    assert shown[REF] == shown["refs/tessera/reset/dec/1"] == winner["ledger"], (shown, winner)


def test_ac105_an_apply_planned_on_one_head_after_the_other_clone_s_landed_is_refused_moved(world):
    """The two applies of `test_ac105_two_cli_applies_planned_on_one_head` run one after the other, the order a
    concurrent run reaches when the loser reads the ledger after the winner has landed: the loser exits 1
    `E-RESET-MOVED`, and the remote's refs are the winner's. Its plan read again from the ledger the winner moved
    would change nothing, and a loser refused for that, `E-RESET-CONFIRM`, is told nothing changed when the ledger it
    confirmed did."""
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    plans = {name: planned(world, clone, remote) for name, clone in (("a", a), ("b", b))}
    assert plans["a"]["digest"] == plans["b"]["digest"], plans
    winner = applied(world, a, plans["a"])
    assert winner.code == 0, winner.out
    loser = applied(world, b, plans["b"])
    assert (loser.code, codes(loser)) == (1, ["E-RESET-MOVED"]), loser.out
    shown = world.remote_refs(remote)
    assert [name for name in shown if name.startswith("refs/tessera/reset/")] == ["refs/tessera/reset/dec/1"], shown
    assert shown[REF] == shown["refs/tessera/reset/dec/1"] == payload(winner)["ledger"], (shown, winner.out)


# -- AC-106 — never twice across clones, after a lost history --------------------------------------------------

def test_ac106_never_twice_across_clones_after_a_lost_history(world):
    remote = remote_fixture(world)
    a = converged(world, remote, "a")
    for index in range(20):
        ok(mint(world, a, f"a {index}"), f"A's mint {index}")
    b = converged(world, remote, "b")
    assert json.loads(run(world, b, "status", "--json").out)["registries"][0]["counter"] == 20
    seen = world.git(a, "rev-parse", "refs/tessera/fetched/origin/dec")
    old_rows = {line.split("\t")[0]: line for line in ledger_rows(world, a, seen)}

    world.git(remote, "update-ref", "-d", REF)
    d = world.clone(remote, "d")
    world.first_ledgers(d, "dec")  # a lost Ledger, started again on the word of a person (ADR-2.2)
    for index in range(2):
        ok(mint(world, d, f"d {index}"), f"D's mint {index}")
    third = world.git(d, "rev-parse", "refs/tessera/fetched/origin/dec")
    world.git(remote, "update-ref", "-d", REF)
    c = world.clone(remote, "c")
    world.first_ledgers(c, "dec")
    for index in range(3):
        ok(mint(world, c, f"c {index}"), f"C's mint {index}")
    c_head = world.git(c, "rev-parse", "refs/tessera/fetched/origin/dec")

    refused = mint(world, a, "after the loss")
    assert (refused.code, codes(refused)) == (1, ["E-ALLOC-REGRESSION"]), refused.out
    plan = planned(world, a, remote)
    assert [(item["commit"], item["source"]) for item in plan["parents"]] == [(c_head, "remote head"), (seen, "last seen")]
    assert plan["floor"] == 20, plan["witnesses"]
    assert [(item["id"], item["reason"]) for item in plan["released"]] == [
        (f"DEC-{n}", "granted twice before this reset") for n in (1, 2, 3)], plan["released"]
    assert plan["kept"] == [f"DEC-{n}" for n in range(4, 21)], plan["kept"]
    landed = ok(applied(world, a, plan), "A's reset")
    reset_commit = landed["ledger"]
    assert world.git(a, "rev-parse", f"{reset_commit}^1", f"{reset_commit}^2").split() == [c_head, seen]

    numbers: dict[str, list[int]] = {"a": [], "b": [], "c": []}
    errors: list = []
    threads = [threading.Thread(target=mint_many, args=(clone, name, 50, numbers[name], errors))
               for name, clone in (("a", a), ("b", b), ("c", c))]
    for thread in threads:
        thread.start()
    for thread in threads:
        joined(thread, "a client minting 50 numbers", BOUND_SECONDS)
    assert not errors, errors
    every = [number for name in numbers for number in numbers[name]]
    assert len(every) == 150 and len(set(every)) == 150, sorted(every)
    assert min(every) > 20, sorted(every)
    head = world.git(remote, "rev-parse", REF)
    reset_rows = {line.split("\t")[0]: line for line in ledger_rows(world, a, reset_commit)}
    for commit, ops, entries in ops_after(world, remote, reset_commit, head):
        granted = [int(line.split(" ")[1]) for line in ops if line.startswith("mint ")]
        assert all(number > 20 for number in granted), (commit, ops)
        rows = {line.split("\t")[0]: line for line in entries.splitlines()}
        low = {key: line for key, line in rows.items() if int(key) <= 20}
        assert low == {key: line for key, line in reset_rows.items() if int(key) <= 20}, (commit, low)
    assert {key: line for key, line in reset_rows.items() if int(key) >= 4} == {
        key: line for key, line in old_rows.items() if int(key) >= 4}, "the kept rows are not A's rows"

    refused = mint(world, d, "third history")
    assert (refused.code, codes(refused)) == (1, ["E-ALLOC-REGRESSION"]), refused.out
    plan = planned(world, d, remote, "dec", "--include", third)
    assert plan["floor"] == 170, plan["witnesses"]
    assert [(item["id"], item["reason"]) for item in plan["released"]] == [
        (f"DEC-{n}", "granted twice before this reset") for n in (1, 2)], plan["released"]
    ok(applied(world, d, plan, "dec", "--include", third), "D's reset")
    after = ok(mint(world, d, "above all"), "D's mint after its reset")
    assert after["number"] == 171, after


# -- AC-103 — the rows of a reset -------------------------------------------------------------------------------

def test_ac103_rows_of_a_reset(world):
    remote, a = ac103_remote(world)
    former = world.git(a, "rev-parse", "refs/tessera/fetched/origin/dec")
    plan = planned(world, a, remote)
    assert plan["kept"] == ["DEC-1", "DEC-2", "DEC-4", "DEC-5"], plan
    assert plan["retired"] == ["DEC-3"], plan
    assert [(item["id"], item["path"], item["reason"]) for item in plan["released"]] == [
        ("DEC-6", "docs/dec/notes-x.md", "unnumbered"), ("DEC-7", "docs/dec/notes-y.md", "unnumbered"),
        ("DEC-8", "docs/dec/notes-z.md", "unnumbered")], plan["released"]
    landed = ok(applied(world, a, plan), "apply")
    commit = landed["ledger"]
    rows = [line.split("\t")[:3] for line in ledger_rows(world, a, commit)]
    assert rows == [["1", "active", "0001-a.md"], ["2", "active", "0002-b.md"], ["3", "retired", "0003-c.md"],
                    ["4", "active", "0004-d.md"], ["5", "active", "0005-e.md"], ["6", "released", "notes-x.md"],
                    ["7", "released", "notes-y.md"], ["8", "released", "notes-z.md"]], rows
    assert world.ledger_file(a, commit, "counter") == "8\n"
    assert world.ledger_file(a, commit, "epoch") == "1\n"
    assert world.ledger_file(a, commit, "op") == "reset 1\nrelease 6\nrelease 7\nrelease 8\n"
    assert world.ledger_file(a, former, "acts") == "retire\t3\t\n"
    assert world.ledger_file(a, commit, "acts") == "retire\t3\t\njoin\t6\t\t0\njoin\t7\t\t0\njoin\t8\t\t0\n", \
        "a reset of one history keeps the acts of each Entry whose state it keeps, so a line written against them " \
        "reads as before, and gives each number it releases the join's generation (ADR-34.2.4)"
    assert world.git(a, "rev-parse", f"{commit}^@").split() == [former]
    assert world.remote_refs(remote)["refs/tessera/reset/dec/1"] == commit
    status = ok(run(world, a, "status", "--json"), "status")["registries"][0]
    assert (status["epoch"], status["resets"], status["counter"]) == (1, [1], 8), status
    other = converged(world, remote, "other")
    seen = ok(run(world, other, "status", "--json"), "status in another clone")["registries"][0]
    assert (seen["epoch"], seen["resets"]) == (1, [1]), seen
    assert ok(mint(world, a, "next"), "mint")["number"] == 9
    adopted = ok(run(world, a, "adopt", "docs/dec", "--json"), "adopt the released files")
    assert [(row["id"], row["path"]) for report in adopted["registries"] for row in report["adopted"]] == [
        ("DEC-10", "docs/dec/notes-x.md"), ("DEC-11", "docs/dec/notes-y.md"), ("DEC-12", "docs/dec/notes-z.md")]
    write_lf(a / "docs/dec/0007-x.md", "# DEC-7 — X\n")
    taken = run(world, a, "adopt", "docs/dec/0007-x.md", "--json")
    assert (taken.code, codes(taken)) == (1, ["E-ADOPT-NUMBER-TAKEN"]), taken.out
    (a / "docs/dec/0007-x.md").unlink()
    (a / "docs/dec/0001-a.md").rename(a / "docs/dec/gone.md")
    write_lf(a / "docs/dec/other.md", "# Other\n")
    relinked = run(world, a, "relink", "DEC-6", "docs/dec/other.md", "--json")
    assert (relinked.code, codes(relinked)) == (1, ["E-RELINK-STATE"]), relinked.out
    assert relinked.json()["error"]["next"] == ("adopt the document, which receives a new id: tessr adopt "
                                                "docs/dec/other.md --plan"), relinked.out
    (a / "docs/dec/gone.md").rename(a / "docs/dec/0001-a.md")
    (a / "docs/dec/other.md").unlink()
    write_lf(a / "docs/plan.md", "See DEC-6 and DEC-1.\n")
    world.git(a, "add", "docs/plan.md")
    staged = run(world, a, "check", "--tree", "staged")
    cited = [line for line in staged.err.splitlines() if "E-CITE-RELEASED" in line]
    assert staged.code == 1 and cited == [
        "tessr: error[E-CITE-RELEASED]: docs/plan.md:1:5: DEC-6 was released by reset 1 of registry dec (its document "
        "was docs/dec/notes-x.md); expected an id that resolves, found a released id."], staged.err
    resolved = run(world, a, "resolve", "DEC-6", "--json")
    assert (resolved.code, codes(resolved)) == (1, ["E-RESOLVE-RELEASED"]), resolved.out
    assert "reset 1" in resolved.error()["message"] and "notes-x.md" in resolved.error()["message"]
    briefed = run(world, a, "brief", "DEC-6", "--json")
    assert (briefed.code, codes(briefed)) == (1, ["E-RESOLVE-RELEASED"]), briefed.out
    retired = run(world, a, "retire", "--now", "DEC-6", "--json")
    assert (retired.code, codes(retired)) == (1, ["E-RETIRE-STATE"]), retired.out
    head = world.git(a, "rev-parse", "HEAD")
    included = run(world, a, "ledger", "reset", "dec", "--plan", "--include", head, "--json")
    assert (included.code, codes(included)) == (1, ["E-RESET-INCLUDE"]), included.out
    absent = run(world, a, "ledger", "reset", "dec", "--plan", "--include", "0" * 40, "--json")
    assert (absent.code, codes(absent)) == (1, ["E-RESET-INCLUDE"]), absent.out
    unknown = run(world, a, "ledger", "reset", "nope", "--plan", "--json")
    assert (unknown.code, codes(unknown)) == (1, ["E-MINT-REGISTRY"]), unknown.out


def test_ac103_file_registries(world):
    glossary = (GLOSSARY / "glossary.md").read_text("utf-8")
    roadmap = "| Id | Title |\n|---|---|\n| RM-1 | First |\n| RM-2 | Second |\n"
    repo = file_repo(world, {"docs/lexicon.md": glossary, "docs/roadmap.md": roadmap})
    ok(run(world, repo, "adopt", "docs/lexicon.md", "docs/roadmap.md", "--json"), "adopt the rows")
    lexicon = planned(world, repo, None, "lexicon")
    rows = [line for line in (world.ledger_file(repo, "refs/tessera/alloc/lexicon", "entries") or "").splitlines()]
    assert lexicon["kept"] == [] and len(lexicon["released"]) == len(rows) > 0, lexicon
    assert {item["reason"] for item in lexicon["released"]} == {"unnumbered"}
    road = planned(world, repo, None, "roadmap")
    assert road["kept"] == ["RM-1", "RM-2"] and road["released"] == [] and road["empty"], road


# -- AC-104 — previewed: --plan writes nothing ------------------------------------------------------------------

def normalized(text: str) -> str:
    names: dict[str, str] = {}

    def name(match):
        return names.setdefault(match.group(0), f"<sha-{len(names) + 1}>")

    text = re.sub(r"(default branch at )[0-9a-f]{12}\b", r"\1<commit>", text)
    text = re.sub(r"\b[0-9a-f]{40}\b", name, text)
    return re.sub(r'(digest |"digest": ")[0-9a-f]{16}', lambda match: match.group(1) + "<digest>", text)


@pytest.mark.parametrize("mode", ["remote", "local"])
def test_ac104_plan_text_and_json_equal_their_goldens(world, mode):
    if mode == "remote":
        remote, repo = ac103_remote(world)
    else:
        remote, repo = None, ac103_local(world)
    plan = planned(world, repo, remote)
    text = run(world, repo, "ledger", "reset", "dec", "--plan")
    assert text.code == 0, text.err
    stable = {key: value for key, value in plan.items() if key not in ("coordinate", "engine_version")}
    for kind, produced in (("json", json.dumps(stable, indent=1, sort_keys=True) + "\n"), ("txt", text.out)):
        golden = GOLDENS / f"ac103-{mode}.{kind}"
        if os.environ.get("TESSR_WRITE_GOLDENS"):
            golden.parent.mkdir(parents=True, exist_ok=True)
            write_lf(golden, normalized(produced))
        assert normalized(produced) == golden.read_text("utf-8"), f"{golden.name} differs:\n{normalized(produced)}"
    digested = {key: value for key, value in stable.items() if key != "configuration"}
    assert plan["digest"] == resetting.digest_of(digested), "the digest is not the plan's own"


def test_ac104_two_clones_print_one_plan(world):
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    plans = [planned(world, clone, remote) for clone in (a, b)]
    texts = [run(world, clone, "ledger", "reset", "dec", "--plan").out for clone in (a, b)]
    for plan in plans:
        plan.pop("coordinate")
    assert plans[0] == plans[1], (plans[0], plans[1])
    assert texts[0] == texts[1]


def test_ac104_gc_auto_one_writes_nothing_outside_objects(world):
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    ok(mint(world, b, "moves the remote"), "B's mint")
    world.git(a, "config", "gc.auto", "1")
    git_dir = a / ".git"
    loose = sum(1 for path in (git_dir / "objects").glob("??/*"))
    assert loose > 1, loose
    ok(run(world, a, "status"), "start the engine")

    def outside_objects():
        return {path.relative_to(git_dir).as_posix(): path.read_bytes() for path in sorted(git_dir.rglob("*"))
                if path.is_file() and path.relative_to(git_dir).parts[0] != "objects" and path.name != "engine.log"}

    before = outside_objects()
    ok(run(world, a, "ledger", "reset", "dec", "--plan", "--json"), "plan")
    after = outside_objects()
    changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
    assert changed == [], f"files under $GIT_DIR outside objects/ written by --plan: {changed}"


def test_ac104_a_mapped_tessera_namespace_moves_no_ref(world):
    """UGD-18, item 11: a user mapping `refs/tessera/*` in `remote.origin.fetch` must not have the plan's
    fetch write a remote-tracking ref; the fetch passes `--refmap=`."""
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    ok(mint(world, b, "moves the remote"), "B's mint")
    world.git(a, "config", "--add", "remote.origin.fetch", "+refs/tessera/*:refs/remotes/origin/tessera/*")
    ok(run(world, a, "status"), "start the engine")
    before = world.git(a, "for-each-ref", "--format=%(refname) %(objectname)")
    ok(run(world, a, "ledger", "reset", "dec", "--plan", "--json"), "plan")
    after = world.git(a, "for-each-ref", "--format=%(refname) %(objectname)")
    added = sorted(set(after.splitlines()) - set(before.splitlines()))
    removed = sorted(set(before.splitlines()) - set(after.splitlines()))
    assert (added, removed) == ([], []), f"refs written by --plan: added {added}, removed {removed}"


# -- AC-107 — the witnesses -------------------------------------------------------------------------------------

def test_ac107_witnesses(world):
    remote = remote_fixture(world)
    a = converged(world, remote, "a")
    for index in range(20):
        ok(mint(world, a, f"t{index}"), "mint")
    world.git(a, "checkout", "-q", "-b", "far")
    write_lf(a / "docs/dec/0030-far.md", "# DEC-30 — Far\n")
    world.git(a, "add", "docs/dec/0030-far.md")
    world.git(a, "commit", "-q", "-m", "far")
    world.git(a, "checkout", "-q", "main")
    plan = planned(world, a, remote)
    assert (plan["floor"], plan["floor_set_by"]) == (30, "W4"), plan["witnesses"]
    assert plan["witnesses"][3]["source"] == "refs/heads/far:docs/dec"
    ok(applied(world, a, plan), "apply")
    assert ok(mint(world, a, "next"), "mint")["number"] == 31
    raised = planned(world, a, remote, "dec", "--floor", "40")
    assert (raised["floor"], raised["floor_set_by"]) == (40, "W5")
    lower = planned(world, a, remote, "dec", "--floor", "10")
    assert lower["floor"] == 31, lower["witnesses"]


def test_ac107_missing_history(world):
    remote = remote_fixture(world)
    a = converged(world, remote, "a")
    for index in range(5):
        ok(mint(world, a, f"t{index}"), "mint")
    marks = a / ".git/tessera/high-water.json"
    ok(run(world, a, "system", "engine", "stop"), "stop the engine")
    lost = "1234567890abcdef1234567890abcdef12345678"
    write_lf(marks, json.dumps({"dec": {"counter": 9, "ledger": lost}}))
    refused = run(world, a, "ledger", "reset", "dec", "--plan", "--json")
    assert (refused.code, codes(refused)) == (1, ["E-RESET-HISTORY"]), refused.out
    assert lost in refused.out and f"git fetch origin {lost}" in refused.error()["next"]
    plan = planned(world, a, remote, "dec", "--unknown", "released")
    assert plan["floor"] == 9
    assert [(item["id"], item["path"], item["reason"]) for item in plan["released"]] == [
        (f"DEC-{n}", None, "unknown") for n in (6, 7, 8, 9)], plan["released"]
    landed = ok(applied(world, a, plan, "dec", "--unknown", "released"), "apply")
    assert [line for line in ledger_rows(world, a, landed["ledger"]) if "\treleased\t" in line] == [
        f"{n}\treleased\t\t" for n in (6, 7, 8, 9)]
    write_lf(a / "docs/dec/0007-named.md", "# DEC-7 — Named\n")
    taken = run(world, a, "adopt", "docs/dec/0007-named.md", "--json")
    assert (taken.code, codes(taken)) == (1, ["E-ADOPT-NUMBER-TAKEN"]), taken.out


def test_ac107_a_history_lost_whole_releases_every_number_from_1_to_the_floor(world):
    # refs: AC-107
    remote = remote_fixture(world)
    a = converged(world, remote, "a")
    ok(run(world, a, "system", "engine", "stop"), "stop the engine")
    write_lf(a / ".git/tessera/high-water.json", json.dumps({"dec": {"counter": 3, "ledger": "12345678" * 5}}))
    plan = planned(world, a, remote, "dec", "--unknown", "released")
    landed = ok(applied(world, a, plan, "dec", "--unknown", "released"), "apply")
    assert ledger_rows(world, a, landed["ledger"]) == [f"{n}\treleased\t\t" for n in (1, 2, 3)]


# -- AC-108 — atomic refs ---------------------------------------------------------------------------------------

UPDATE_HOOK = """#!/bin/sh
case "$1" in refs/tessera/reset/*) echo "test: reset ref refused" >&2; exit 1;; esac
exit 0
"""


def test_ac108_update_hook_refusal_moves_neither_ref(world):
    remote, a = ac103_remote(world)
    hook = remote / "hooks/update"
    write_lf(hook, UPDATE_HOOK)
    hook.chmod(0o755)
    before = world.remote_refs(remote)
    plan = planned(world, a, remote)
    result = applied(world, a, plan)
    assert result.code != 0, result.out
    listed = world.git(a, "ls-remote", "origin", "refs/tessera/*")
    assert world.remote_refs(remote) == before, (before, world.remote_refs(remote))
    assert REF in listed and "refs/tessera/reset/" not in listed, listed
    assert "nothing landed" in result.error()["message"], result.out


def test_ac108_local_transaction_failure_moves_neither_ref(world):
    repo = ac103_local(world)
    head = world.git(repo, "rev-parse", REF)
    plan = planned(world, repo, None)
    lock = repo / ".git/refs/tessera/reset/dec/1.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    write_lf(lock, "")
    result = applied(world, repo, plan)
    lock.unlink()
    assert result.code != 0, result.out
    assert world.git(repo, "rev-parse", REF) == head
    assert world.git(repo, "for-each-ref", "refs/tessera/reset/") == ""


class LyingPush(resetting.Reset):
    """GitHub's report of a lost atomic push (measured 2026-10-26): the reset ref listed as created, the ledger
    rejected, exit 1, and nothing moved on the remote."""

    def push(self, commit, old, alloc, created):
        from tessr.foundation.gitio import Completed
        report = (f"To origin\n*\t{commit}:{created}\t[new reference]\n"
                  f"!\t{commit}:{alloc}\t[remote rejected] (failed)\nDone\n").encode()
        return Completed(1, report, b"error: failed to push some refs to 'origin'\n")


class FailingAfterPush(resetting.Reset):
    """A push that lands both refs and exits 1, as a transport that fails after the remote updated them does."""

    def push(self, commit, old, alloc, created):
        from tessr.foundation.gitio import Completed
        pushed = super().push(commit, old, alloc, created)
        assert pushed.returncode == 0, pushed.stderr
        return Completed(1, pushed.stdout, b"fatal: the remote end hung up unexpectedly\n")


def test_ac108_a_push_that_exits_non_zero_is_no_win_though_both_refs_read_back(world):
    remote, a = ac103_remote(world)
    ok(run(world, a, "system", "engine", "stop"), "stop the engine")
    service = Service(a)
    service.resetter = lambda state: FailingAfterPush(service.git, service.runtime, state, service.index,
                                                      lambda: service._view(state))
    plan = service.reset({"registry": "dec"}, True)
    with pytest.raises(Exception) as raised:
        service.reset({"registry": "dec", "confirm": "dec", "digest": plan["digest"]}, False)
    error = raised.value.diagnostics[0]
    assert error.code == "E-ALLOC-REMOTE" and "both refs landed, yet the push exited 1" in error.message, \
        error.render()


def test_ac108_the_apply_judges_by_read_back_not_report(world):
    remote, a = ac103_remote(world)
    ok(run(world, a, "system", "engine", "stop"), "stop the engine")
    before = world.remote_refs(remote)
    service = Service(a)
    service.resetter = lambda state: LyingPush(service.git, service.runtime, state, service.index,
                                               lambda: service._view(state))
    plan = service.reset({"registry": "dec"}, True)
    with pytest.raises(Exception) as raised:
        service.reset({"registry": "dec", "confirm": "dec", "digest": plan["digest"]}, False)
    error = raised.value.diagnostics[0]
    rendered = error.render()
    assert error.code == "E-ALLOC-REMOTE" and "nothing landed" in error.message, rendered
    assert "[new reference]" not in rendered and "refs/tessera/reset/dec/1 at no ref" in rendered, rendered
    assert world.remote_refs(remote) == before


# -- AC-494 — a reset minted on before its read-back --------------------------------------------------------------

Moves = Callable[[Path, str], tuple[tuple[str, ...], ...]]
"""The commands run in `b` before its mint, from the remote and the reset ref."""


def reset_superseded(world, tmp_path: Path, before: Moves = lambda remote, created: (),
                     rival: tuple[str, ...] = ("mint", "dec", "Rival")):
    """`a` applies AC-103's reset while `b`, a clone converged before it, runs `tessr <rival>`, by default a mint of
    "Rival" in `dec`, between `a`'s push and its read-back, after each command `before(remote, reset ref)` names (a
    whole command line run in `b`). Answers `a`, the apply's result, the reset commit its push landed, the remote, and
    the reset ref the plan creates."""
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    plan = planned(world, a, remote)
    created = f"refs/tessera/reset/dec/{plan['epoch']}"
    ok(run(world, a, "system", "engine", "stop"), "stop a's engine, so that it starts with the injection")
    env, landed = superseding(tmp_path / "superseding", a, "dec", b, *rival, before=before(remote, created))
    result = world.tessr(a, "ledger", "reset", "dec", "--confirm", "dec", "--digest", plan["digest"], "--json",
                         env=env)
    commit = landed.read_text("utf-8") if landed.exists() else ""
    assert commit, f"no reset push landed before the injection:\n{result.out}{result.err}"
    return a, result, commit, remote, created


def test_ac494_a_reset_that_landed_and_was_minted_on_before_its_read_back_is_won(world, tmp_path):
    """Measured on 2026-12-08 before the read-back judged by ancestry: the apply exited 1, `E-ALLOC-REMOTE` "only
    refs/tessera/reset/dec/1 landed", though both refs had landed and `b`'s mint stood on the reset commit, and `a`
    recorded nothing of its reset."""
    a, result, commit, remote, created = reset_superseded(world, tmp_path)
    assert result.code == 0, f"the reset landed, then b minted on it, and the apply refused:\n{result.out}{result.err}"
    answered = payload(result)
    assert answered["ledger"] == commit, f"the apply answers the reset commit as its ledger: {answered}"
    refs = world.remote_refs(remote)
    assert refs[created] == commit, f"the reset ref is the reset commit {commit}: {refs}"
    rival = refs[REF]
    assert world.git(remote, "rev-list", "--parents", "-n", "1", rival).split() == [rival, commit], \
        f"the Ledger is b's commit, whose one parent is the reset commit {commit}: {refs}"
    counter = int(world.ledger_file(remote, rival, "counter"))
    assert world.git(remote, "log", "-1", "--format=%s", rival) == f"Mint DEC-{counter}", \
        world.git(remote, "log", "--format=%H %s", REF)
    minted = mint(world, a, "After")
    assert minted.code == 0, f"a's next mint after its reset:\n{minted.out}{minted.err}"
    assert payload(minted)["number"] == counter + 1, (payload(minted), counter)


def on_remote(remote: Path, *args: str) -> tuple[str, ...]:
    return ("git", "--git-dir", str(remote), *args)


NO_WIN = {
    "the reset ref absent": (lambda remote, created: (on_remote(remote, "update-ref", "-d", created),),
                             ("mint", "dec", "Rival"), REF),
    "the reset ref elsewhere": (lambda remote, created: (on_remote(remote, "update-ref", created, f"{created}^1"),),
                                ("mint", "dec", "Rival"), REF),
    "the Ledger absent": (lambda remote, created: (on_remote(remote, "update-ref", "-d", REF),), ("status",), None),
    "the Ledger forced back": (lambda remote, created: (on_remote(remote, "update-ref", REF, f"{REF}^1"),),
                               ("status",), None),
}
"""How the remote's refs move after the reset lands and before its read-back, what `b` runs then, and the one ref that
still holds the reset, None for the reset ref: the reset ref deleted, or forced to the reset commit's first parent,
under `b`'s mint on top of the reset commit; or the Ledger deleted, or forced back to that parent, a commit `a` holds."""


@pytest.mark.parametrize("moved", list(NO_WIN))
def test_ac494_a_read_back_where_either_ref_does_not_hold_the_reset_commit_is_no_win(world, tmp_path, moved):
    """A reset ref absent or at another commit is no win, whatever the Ledger reads, a descendant of the reset commit
    included; a Ledger absent or at a commit that does not descend from the reset commit is none, though the reset ref
    reads it back. The apply refuses, naming the one ref that landed, and records nothing of the reset."""
    before, rival, holding = NO_WIN[moved]
    a, result, commit, remote, created = reset_superseded(world, tmp_path, before, rival)
    assert result.code != 0, f"a read-back with {moved} counted as a win:\n{result.out}"
    error = result.error()
    assert error["code"] == "E-ALLOC-REMOTE" and error["message"].endswith(f"only {holding or created} landed"), error
    recorded = world.git(a, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    assert commit not in recorded, f"a recorded a reset it did not win:\n{recorded}"


# -- AC-109 — local mode ----------------------------------------------------------------------------------------

def test_ac109_local_mode_then_published_unchanged(world):
    repo = ac103_local(world)
    plan = planned(world, repo, None)
    landed = ok(applied(world, repo, plan), "local apply")
    commit = landed["ledger"]
    assert world.git(repo, "rev-parse", REF, "refs/tessera/reset/dec/1").split() == [commit, commit]
    assert ok(mint(world, repo, "next"), "mint")["number"] == 9
    head = world.git(repo, "rev-parse", REF)
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "publish the counters")
    world.git(repo, "push", "-q", "origin", "main")
    world.record_default(repo, remote)
    ok(run(world, repo, "setup", "converge", "--json"), "converge publishes")
    shown = world.remote_refs(remote)
    assert (shown[REF], shown["refs/tessera/reset/dec/1"]) == (head, commit), shown


# -- AC-110 — confirmed -----------------------------------------------------------------------------------------

def test_ac110_confirmation(world):
    remote, a = ac103_remote(world)
    b = converged(world, remote, "b")
    plan = planned(world, a, remote)
    before = world.remote_refs(remote)
    cases = [
        (("ledger", "reset", "dec", "--json"), "E-RESET-CONFIRM"),
        (("ledger", "reset", "dec", "--confirm", "other", "--digest", plan["digest"], "--json"), "E-RESET-CONFIRM"),
        (("ledger", "reset", "dec", "--confirm", "dec", "--json"), "E-RESET-CONFIRM"),
    ]
    for argv, code in cases:
        result = run(world, a, *argv)
        assert (result.code, codes(result)) == (1, [code]), (argv, result.out)
        assert world.remote_refs(remote) == before
    untyped, other = (run(world, a, *argv).error() for argv, _ in cases[:2])
    assert [(error["message"], error["expected"], error["found"]) for error in (untyped, other)] == [
        ("a reset is applied only when the registry's key is typed", 'the registry key "dec"', found)
        for found in ("no key", '"other"')], (untyped, other)
    ok(mint(world, b, "concurrent"), "B's mint")
    moved = applied(world, a, plan)
    assert (moved.code, codes(moved)) == (1, ["E-RESET-MOVED"]), moved.out
    after = world.remote_refs(remote)
    assert [name for name in after if "reset" in name] == []
    client = Client(a)
    for body, code in (({"registry": "dec", "plan": False}, "E-RESET-CONFIRM"),
                       ({"registry": "dec", "plan": False, "confirm": "dec"}, "E-RESET-CONFIRM")):
        status, answer = client.request("POST", "/v1/reset", body)
        assert (status, answer["error"]["code"]) == (422, code), answer


def test_ac110_nothing_to_reset(world):
    remote = remote_fixture(world, {"docs/dec/0001-a.md": "# DEC-1 — A\n"})
    a = converged(world, remote, "a")
    plan = planned(world, a, remote)
    assert plan["empty"], plan
    before = world.remote_refs(remote)
    result = applied(world, a, plan)
    assert (result.code, codes(result)) == (1, ["E-RESET-CONFIRM"]), result.out
    assert result.error()["found"] == "nothing to reset"
    assert world.remote_refs(remote) == before


def test_ac110_interactive_prompt(world):
    pty = pytest.importorskip("pty", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
    remote, a = ac103_remote(world)
    ok(run(world, a, "status"), "start the engine")
    before = world.remote_refs(remote)
    for typed, code in (("DEC\n", 1), ("dec\n", 0)):
        master, slave = pty.openpty()
        proc = subprocess.Popen([sys.executable, "-m", "tessr", "ledger", "reset", "dec"], cwd=a, env=world.env,
                                stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.close(slave)
        os.write(master, typed.encode())
        out, err = proc.communicate(timeout=120)
        os.close(master)
        assert proc.returncode == code, (typed, out, err)
        if code:
            assert b"E-RESET-CONFIRM" in err and world.remote_refs(remote) == before, err
            assert b"type the registry's key (dec)" in out and b"digest " in out, out
        else:
            assert world.remote_refs(remote)["refs/tessera/reset/dec/1"] == world.remote_refs(remote)[REF], out


# -- AC-111 — explicit ------------------------------------------------------------------------------------------

def no_reset_anywhere(world, repo: Path, remote: Path | None) -> None:
    refs = world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/reset/")
    assert refs == "", refs
    if remote is not None:
        assert [name for name in world.remote_refs(remote) if name.startswith("refs/tessera/reset/")] == []
    for ref in world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/").split():
        for commit in world.git(repo, "rev-list", ref).split():
            op = world.ledger_file(repo, commit, "op") or ""
            assert not any(line.startswith("reset") for line in op.splitlines()), (ref, commit, op)


def test_ac111_no_other_verb_resets(world, tmp_path):
    remote, a = ac103_remote(world)
    for argv in VERBS:
        run(world, a, *argv)
        no_reset_anywhere(world, a, remote)
    for policy in ("false", "true"):
        registries = REGISTRIES + f"\n[policy]\nadopt_on_commit = {policy}\n\n[mcp]\nclients = [\"{CLIENT}\"]\n"
        world.write_config(a, registries)
        world.git(a, "add", ".tessera")
        world.git(a, "commit", "-q", "--no-verify", "-m", f"policy {policy}")
        world.git(a, "push", "-q", "origin", "main")
        run(world, a, "setup", "converge")
        write_lf(a / f"docs/dec/hook-{policy}.md", "# Hook\n")
        world.git(a, "add", f"docs/dec/hook-{policy}.md")
        hooked = run_bounded(["git", "commit", "-q", "-m", "hooked"], cwd=a, env={**world.env, **shim(tmp_path)},
                             capture_output=True)
        assert (a / ".git/hooks/pre-commit").exists(), "the commit hook is not installed"
        assert (hooked.returncode == 0) == (policy == "true"), hooked.stderr
        no_reset_anywhere(world, a, remote)
    lsp = LspSession(world, a)
    uri = (a / "docs/dec/0001-a.md").as_uri()
    lsp.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "markdown", "version": 1,
                                                          "text": (a / "docs/dec/0001-a.md").read_text("utf-8")}})
    position = {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 2}}
    for method in ("textDocument/hover", "textDocument/definition", "textDocument/completion"):
        lsp.call(method, position)
    lsp.call("textDocument/references", {**position, "context": {"includeDeclaration": True}})
    lsp.call("shutdown", None)
    lsp.notify("exit", None)
    lsp.proc.wait(timeout=60)
    no_reset_anywhere(world, a, remote)
    mcp = Mcp(world, a)
    assert "result" in mcp.initialized, mcp.initialized
    mcp.call("tools/list", {})
    for name, arguments in (("resolve", {"address": "DEC-1"}), ("brief", {"address": "DEC-1"}),
                            ("cites", {"address": "DEC-1"}), ("citers", {"address": "DEC-1"}), ("check", {}),
                            ("reset", {"registry": "dec"})):
        mcp.call("tools/call", {"name": name, "arguments": arguments})
    mcp.close()
    no_reset_anywhere(world, a, remote)


# -- the git floor (UGD-18) ---------------------------------------------------------------------------------

def test_reset_checks_the_git_floor_before_its_first_git_call(world, tmp_path):
    remote, a = ac103_remote(world)
    ok(run(world, a, "system", "engine", "stop"), "stop the engine")
    real = shutil.which("git", path=world.env["PATH"])
    calls = tmp_path / "calls"
    command_shim(tmp_path / "old-git", "git", OLD_GIT.format(version="2.28.0", real=real, calls=str(calls)))
    env = {"PATH": path_first(tmp_path / "old-git", world.env["PATH"])}
    assert world.tessr(a, "status", env=env).code == 0
    write_lf(calls, "")
    refused = world.tessr(a, "ledger", "reset", "dec", "--plan", "--json", env=env)
    world.tessr(a, "system", "engine", "stop", env=env)
    assert (refused.code, codes(refused)) == (2, ["E-GIT-VERSION"]), refused.out
    engine_calls = [line for line in calls.read_text("utf-8").splitlines() if "rev-parse --show-toplevel" not in line
                    and "--absolute-git-dir" not in line]
    assert engine_calls[0] == f"-C {a} --version", engine_calls
    # the refusal still names the Default branch's commit, whose object is asked of the clone's store (ADR-29.2.5)
    assert not [line for line in engine_calls
                if re.search(r" (fetch|ls-remote|push|update-ref|for-each-ref|show-ref)( |$)|refs/tessera/", line)], \
        engine_calls


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
def test_ac110_an_interrupt_just_before_the_typed_keys_read_exits_130_sending_nothing(world):
    """The typed key is read through `doorlog.Answers` (`support.terminal.LATE_INTERRUPT`)."""
    remote, a = ac103_remote(world)
    ok(run(world, a, "status"), "start the engine")
    before = world.remote_refs(remote)
    done = interrupted_at_prompt(world, a, "ledger", "reset", "dec")
    assert (done.code, done.err) == (130, b""), done.shown()
    assert b"type the registry's key (dec)" in done.out and world.remote_refs(remote) == before, done.shown()


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
@pytest.mark.parametrize("where", ["shown", "waiting"])
def test_ac110_an_interrupt_at_any_moment_after_the_question_exits_130_sending_nothing(world, where):
    """`ledger restore`, `ledger purge` and `setup clear` ask by the same function."""
    remote, a = ac103_remote(world)
    ok(run(world, a, "status"), "start the engine")
    before = world.remote_refs(remote)
    argv = ("ledger", "reset", "dec")
    done = interrupted_at_prompt(world, a, *argv, launcher=interrupted_at_the_question(where, *argv))
    assert (done.code, done.err) == (130, b""), done.shown()
    assert b"type the registry's key (dec)" in done.out and world.remote_refs(remote) == before, done.shown()


# -- ADR-34.2.4: a reset reaches the Global registry, as a join by its names ------------------------------------------

def test_a_reset_of_the_global_registry_with_one_history_is_accepted_and_plans_nothing_to_do(world):
    """`tessr ledger reset <the Global registry's key> --plan` of a Ledger with one history is accepted: it releases no
    Entry for stating no number, keeps every Entry, and plans nothing to do; its apply is refused as any plan with
    nothing to reset, and no ref moves."""
    repo = names_fixture(world)
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    planned = world.tessr(repo, "ledger", "reset", "global", "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    plan = planned.json()
    assert (plan["released"], plan["empty"], plan["next"]) == ([], True, ["nothing to do"]), plan
    assert len(plan["kept"]) == 10, plan["kept"]
    applied = world.tessr(repo, "ledger", "reset", "global", "--confirm", "global", "--digest", plan["digest"],
                          "--json")
    assert (applied.code, applied.error()["code"]) == (1, "E-RESET-CONFIRM"), applied.out + applied.err
    assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/") == refs
