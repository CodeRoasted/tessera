"""AC-445 and AC-447: `tessr ledger restore <id>` returns a retired Entry of a Registry of numbered documents to active,
the same number on the same document, by a plan confirmed with its digest (ADR-34.2.3, UG-9.6).

Every clause runs the CLI on AC-445's fixture (`fixture`): a remote whose `main` holds the directory Registry
`decisions`, prefix `DEC`, with DEC-1 to DEC-5, DEC-3 retired with the successor DEC-5 and a reason, and DEC-1 retired
with the successor DEC-3, so a chain runs through the restored Entry; and a clone of it. What a refusal must leave
untouched is read from every ref of the clone and of the remote and from the clone's files, never from the refusal's
own words; what an act records is read from its Ledger commit."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from support.mcp import engine_post
from support.paste import paste_defects
from support.released import released_row_of, released_unheld
from support.view import ok
from support.restore import (DEC3, DECISIONS, DECISIONS_REGISTRIES, REMOTE_DECISIONS, apply_entry, decisions_fixture,
                             plan_entry, refs, refused, row, untouched_clone)
from support.world import run_bounded

def test_ac445_the_plan_prints_the_entry_the_act_it_undoes_the_successor_it_removes_and_writes_nothing(world):
    remote, clone = decisions_fixture(world)
    before = untouched_clone(world, remote, clone)
    retired = world.git(clone, "rev-parse", DECISIONS)
    planned = plan_entry(world, clone, "DEC-3")
    assert (planned["id"], planned["entry"], planned["removes"]["successor"]) == (
        "DEC-3", {"state": "retired", "becomes": "active"}, "DEC-5"), planned
    assert (planned["undoes"]["ledger"], planned["undoes"]["headline"]) == (retired, "Retire DEC-3"), planned
    assert planned["next"] == [f"to draft it: tessr ledger restore DEC-3; to restore it at once: tessr ledger restore "
                               f"DEC-3 --now --confirm decisions --digest {planned['digest']}"]
    assert untouched_clone(world, remote, clone) == before, "the plan wrote"
    text = ok(world.tessr(clone, "ledger", "restore", "DEC-3", "--plan"), "restore --plan text").out.splitlines()
    assert text[:4] == ["restore DEC-3: retired -> active", f"undoes: Retire DEC-3 ({retired[:12]})",
                        "removes the successor of DEC-3: DEC-5", "returns with it: nothing"], text
    assert text[4:] == ["stands: citations rewritten to DEC-5 stay as written", f"digest {planned['digest']}",
                        text[6], f"next: {planned['next'][0]}"] and text[6].startswith("configuration: "), text
    assert paste_defects(planned["next"][0]) == [], planned["next"]


def test_ac445_the_apply_writes_one_ledger_commit_the_row_active_its_successor_removed_and_resolve_binds(world):
    remote, clone = decisions_fixture(world)
    granted_before = world.ledger_file(clone, DECISIONS, "granted")
    counter_before = world.ledger_file(clone, DECISIONS, "counter")
    head = world.git(clone, "rev-parse", DECISIONS)
    number, _, locator, blob = row(world, clone, 3)
    digest = plan_entry(world, clone, "DEC-3")["digest"]
    applied = apply_entry(world, clone, "DEC-3", digest)
    assert applied.code == 0, applied.out + applied.err
    assert world.git(clone, "rev-list", f"{head}..{DECISIONS}").splitlines() == [world.git(clone, "rev-parse", DECISIONS)], \
        "one ledger commit, a child of the head"
    assert world.git(remote, "rev-parse", REMOTE_DECISIONS) == world.git(clone, "rev-parse", DECISIONS), "pushed and read back"
    assert row(world, clone, 3) == [number, "active", locator, blob], "the number, locator and blob it held"
    assert world.ledger_file(clone, DECISIONS, "granted") == granted_before, "the grant day it held"
    assert world.ledger_file(clone, DECISIONS, "counter") == counter_before, "the counter unchanged"
    superseded = world.ledger_file(clone, DECISIONS, "superseded") or ""
    assert "3\t" not in superseded.splitlines()[0:] and all(not line.startswith("3\t") for line in
                                                            superseded.splitlines()), superseded
    assert (world.ledger_file(clone, DECISIONS, "op"), world.git(clone, "log", "-1", "--format=%s", DECISIONS)) == (
        "restore 3\n", "Restore DEC-3"), "the op line and the message"
    resolved = ok(world.tessr(clone, "resolve", "DEC-3", "--json"), "resolve").json()
    assert (resolved["state"], resolved["path"]) == ("bound", DEC3), resolved
    chain = ok(world.tessr(clone, "resolve", "DEC-1", "--json"), "resolve DEC-1").json()
    assert [(hop["address"], hop["state"]) for hop in chain["superseded_by"]] == [("DEC-3", "bound")], \
        f"the chain that ran through DEC-3 ends there, bound: {chain}"


def test_ac445_an_apply_without_the_key_with_another_key_or_with_no_digest_is_refused_and_moves_nothing(world):
    remote, clone = decisions_fixture(world)
    digest = plan_entry(world, clone, "DEC-3")["digest"]
    before = untouched_clone(world, remote, clone)
    for argv in (("--now", "--digest", digest), ("--now", "--confirm", "notes", "--digest", digest),
                 ("--now", "--confirm", "decisions")):
        error = refused(world.tessr(clone, "ledger", "restore", "DEC-3", *argv, "--json"), "E-RESTORE-CONFIRM")
        assert paste_defects(error["next"]) == [], error
        assert untouched_clone(world, remote, clone) == before, f"{argv} wrote"
    status, data = engine_post(world, clone, "POST", "/v1/restore", {"id": "DEC-3", "plan": False,
                                                                      "confirm": "decisions", "digest": digest})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    status, data = engine_post(world, clone, "POST", "/v1/restore", {"id": "DEC-3", "plan": True})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    assert untouched_clone(world, remote, clone) == before, "the MCP door's requests wrote"


def test_ac445_a_plan_computed_before_a_mint_by_another_clone_is_refused_moved_and_moves_no_ref(world):
    remote, clone = decisions_fixture(world)
    digest = plan_entry(world, clone, "DEC-3")["digest"]
    other = world.clone(remote, "other")
    ok(world.tessr(other, "mint", "decisions", "Another decision"), "mint in another clone")
    before = untouched_clone(world, remote, clone)
    refused(apply_entry(world, clone, "DEC-3", digest), "E-RESTORE-MOVED")
    assert untouched_clone(world, remote, clone) == before, "a refused apply moved a ref"
    again = plan_entry(world, clone, "DEC-3")["digest"]
    assert again != digest
    assert apply_entry(world, clone, "DEC-3", again).code == 0, "the plan computed again applies"


def test_ac445_an_active_and_a_never_granted_number_are_refused_state_and_move_nothing(world):
    remote, clone = decisions_fixture(world)
    before = untouched_clone(world, remote, clone)
    for entry, found in (("DEC-2", "DEC-2 active"), ("DEC-9", "the number never granted")):
        for argv in (("--plan",), ("--now", "--confirm", "decisions", "--digest", "0" * 16)):
            error = refused(world.tessr(clone, "ledger", "restore", entry, *argv, "--json"), "E-RESTORE-STATE")
            assert error["found"] == found, error
    assert untouched_clone(world, remote, clone) == before, "a refusal wrote"


def test_ac445_a_retired_entry_whose_file_the_default_branch_lost_is_refused_unbound_then_restored_once_it_lands(world):
    remote, clone = decisions_fixture(world)
    world.git(clone, "rm", "-q", DEC3)
    world.git(clone, "commit", "-q", "-m", "DEC-3's file deleted")
    world.git(clone, "push", "-q", "origin", "main")
    before = untouched_clone(world, remote, clone)
    error = refused(world.tessr(clone, "ledger", "restore", "DEC-3", "--plan", "--json"), "E-RESTORE-UNBOUND")
    assert untouched_clone(world, remote, clone) == before, "the refusal wrote"
    words, _, put = error["next"].partition(": ")
    assert words == "put its file back at its recorded path, land it and restore again" and put.startswith(
        "git checkout ") and f"-- {DEC3} && git commit -m " in put and put.endswith(
        " && git push origin main && tessr ledger restore DEC-3 --plan"), error["next"]
    assert paste_defects(error["next"]) == [], error["next"]
    ran = run_bounded(["sh", "-c", put.replace("tessr ", f"{shlex.quote(Path(sys.executable).as_posix())} -m tessr ")], cwd=clone,
                      env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert (clone / DEC3).is_file() and world.git(remote, "rev-parse", "main") == world.git(clone, "rev-parse", "HEAD")
    digest = plan_entry(world, clone, "DEC-3")["digest"]
    assert apply_entry(world, clone, "DEC-3", digest).code == 0
    assert ok(world.tessr(clone, "resolve", "DEC-3", "--json"), "resolve").json()["state"] == "bound"


def test_ac445_a_restored_entry_is_retired_again_and_restored_again_four_commits_for_four_acts(world):
    remote, clone = decisions_fixture(world)
    head = world.git(clone, "rev-parse", DECISIONS)
    for _ in range(2):
        assert apply_entry(world, clone, "DEC-3", plan_entry(world, clone, "DEC-3")["digest"]).code == 0
        ok(world.tessr(clone, "retire", "--now", "DEC-3", "--force"), "retire again")
    assert apply_entry(world, clone, "DEC-3", plan_entry(world, clone, "DEC-3")["digest"]).code == 0
    ok(world.tessr(clone, "retire", "--now", "DEC-3", "--force"), "retire again")
    ops = [world.git(clone, "show", f"{commit}:op") for commit in
           world.git(clone, "rev-list", "--reverse", f"{head}..{DECISIONS}").splitlines()]
    assert ops == ["restore 3", "retire 3", "restore 3", "retire 3", "restore 3", "retire 3"], ops
    assert ok(world.tessr(clone, "resolve", "DEC-3", "--json"), "resolve").json()["state"] == "retired"


def test_ac445_a_released_number_is_refused_state_since_its_document_may_stand_under_another_number(world):
    remote, b, _ = released_unheld(world)
    assert released_row_of(world, remote, "refs/tessera/alloc/adr", 2)[0] == "released"
    before = refs(world, remote)
    error = refused(world.tessr(b, "ledger", "restore", "DEC-2", "--plan", "--json"), "E-RESTORE-STATE")
    assert error["found"] == "DEC-2 released", error
    assert refs(world, remote) == before


def test_ac445_a_removed_number_is_refused_state(world):
    """A number the folder's history stated and removed before its Ledger existed is recorded removed by the Ledger's
    creation (ADR-5.2)."""
    files = {f"docs/decisions/DEC-{n}.md": f"# DEC-{n} — Decision {n}\\n\\nBody.\\n" for n in (1, 2)}
    remote = world.seeded_remote(DECISIONS_REGISTRIES, {**files, "docs/notes/NOTE-1.md": "# NOTE-1 — Note\\n\\nBody.\\n"})
    clone = world.clone(remote, "clone")
    world.git(clone, "rm", "-q", "docs/decisions/DEC-2.md")
    world.git(clone, "commit", "-q", "-m", "DEC-2 removed")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    assert row(world, clone, 2)[1] == "removed", world.ledger_file(clone, DECISIONS, "entries")
    error = refused(world.tessr(clone, "ledger", "restore", "DEC-2", "--plan", "--json"), "E-RESTORE-STATE")
    assert error["found"] == "DEC-2 removed", error


def test_ac445_in_a_terminal_the_bare_command_prints_the_plan_and_applies_once_the_registrys_key_is_typed(world):
    """With `--now` and without `--confirm`, at a terminal: the plan computed then, the key read at a prompt and
    sent with that plan's digest, as a reset's (UG-18.1). A wrong key applies nothing. Without `--now` the restore is
    drafted (AC-453), and asks nothing."""
    pty = pytest.importorskip("pty", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
    remote, clone = decisions_fixture(world)
    ok(world.tessr(clone, "status"), "start the engine")
    before = untouched_clone(world, remote, clone)
    for typed, code in (("notes\n", 1), ("decisions\n", 0)):
        master, slave = pty.openpty()
        proc = subprocess.Popen([sys.executable, "-m", "tessr", "ledger", "restore", "DEC-3", "--now"], cwd=clone,
                                env=world.env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.close(slave)
        os.write(master, typed.encode())
        out, err = proc.communicate(timeout=120)
        os.close(master)
        assert proc.returncode == code, (typed, out, err)
        assert b"restore DEC-3: retired -> active" in out and b"type the registry's key (decisions)" in out, out
        assert b"next: " not in out, "the prompt replaces the command its plan names"
        if code:
            assert b"E-RESTORE-CONFIRM" in err and untouched_clone(world, remote, clone) == before, err
    assert row(world, clone, 3)[1] == "active"
