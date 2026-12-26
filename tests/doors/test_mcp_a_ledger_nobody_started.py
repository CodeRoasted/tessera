"""The reads of a Registry whose Ledger the remote does not hold: declared, landed, never converged, in a team and in a
fork whose remote holds the Ledger of `doc` alone; and the two reads of a project that never converged, where the fetch fails. A fetch
that brings no Ledger answers for the engine that made it, a new engine asks again once, and offline that one Registry
alone is refused."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from support.mcp import Mcp
from support.unfetched import (CONFIG, cut_off, declared, land, never_fetched, ok, published, refusals, then_brief,
                               then_status)
from support.world import write_lf

OF_SPECS = [("brief", {"address": "SPEC-1"}, "specs", then_brief("SPEC-1")),
            ("list", {"registry": "specs"}, "specs", then_status("specs")),
            ("find", {"registry": "specs"}, "specs", then_status("specs"))]


def counted(world, clone: Path) -> Path:
    """The file to which each fetch of `clone` adds one line, written by the remote's side of it."""
    log, serve = world.root / "served", world.root / "serve.sh"
    write_lf(serve, f'#!/bin/sh\necho served >> "{log}"\nexec git-upload-pack "$@"\n')
    serve.chmod(0o755)
    write_lf(log, "")
    world.git(clone, "config", "remote.origin.uploadpack", str(serve))
    return log


def served(log: Path) -> int:
    return len(log.read_text("utf-8").split())


def nobody_converged(world, fork: bool) -> Path:
    remote = published(world)
    colleague = world.root / "first"
    write_lf(colleague / CONFIG, (colleague / CONFIG).read_text("utf-8") + declared("specs", "SPEC"))
    land(world, colleague, "a registry more")
    (colleague / "docs/specs").mkdir(parents=True, exist_ok=True)
    write_lf(colleague / "docs/specs" / f"SPEC-{1}.md", f"# SPEC-{1} — Berth\n\nA text.\n")
    land(world, colleague, "its first document")
    if fork:
        world.git(remote, "update-ref", "-d", "refs/tessera/alloc/notes")
    clone = never_fetched(world, remote)
    ok(world.tessr(clone, "system", "fetch"))
    return clone


def answers(door: Mcp) -> None:
    assert door.data("brief", {"address": "SPEC-1"})["node"]["address"] == "SPEC-1"
    assert [entry["address"] for entry in door.data("list", {"registry": "specs"})["entries"]] == ["SPEC-1"]
    assert "DOC-2" in {hit["address"] for hit in door.data("find", {"words": "Quay"})["hits"]}
    assert [item["address"] for item in door.data("hint", {"text": "see DOC-1 and SPEC-1"})["items"]] == ["DOC-1", "SPEC-1"]


@pytest.mark.skipif(sys.platform == "win32", reason="the counting script is a shell's")
@pytest.mark.parametrize("fork", [False, True], ids=["team", "fork"])
def test_the_fetch_that_brought_none_answers_and_a_new_engine_makes_one_more(world, fork):
    # refs: AC-560, ADR-22.2.5
    clone = nobody_converged(world, fork)
    log = counted(world, clone)
    door = Mcp(world, clone)
    answers(door)
    assert (door.close(), served(log)) == (0, 0), "the fetch by hand answered for this engine"
    ok(world.tessr(clone, "system", "engine", "stop"))
    door = Mcp(world, clone)
    answers(door)
    answers(door)
    assert (door.close(), served(log)) == (0, 1), "a new engine asks once"


@pytest.mark.parametrize("fork", [False, True], ids=["team", "fork"])
def test_offline_a_new_engine_refuses_that_registry_alone(world, fork):
    # refs: AC-560, ADR-22.2.5
    clone = nobody_converged(world, fork)
    ok(world.tessr(clone, "system", "engine", "stop"))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, OF_SPECS) == {}
    assert door.data("brief", {"address": "DOC-1"})["node"]["address"] == "DOC-1"
    assert "DOC-1" in {hit["address"] for hit in door.data("find", {"registry": "doc"})["hits"]}
    hinted = door.data("hint", {"text": "see DOC-1 and SPEC-1"})
    assert ([item["address"] for item in hinted["items"]], hinted["partial_reason"]) == (["DOC-1"], "unfetched")
    assert door.close() == 0


def test_where_the_remote_holds_no_ledger_and_the_fetch_fails_both_reads_are_refused(world):
    # refs: AC-134, ADR-22.2.5
    clone = never_fetched(world, published(world, ledgers=False))
    url = cut_off(world, clone)
    door = Mcp(world, clone)
    asked = [(verb, {"address": "DOC-1"}, "doc", f"tessr system fetch && tessr {verb} DOC-1") for verb in ("resolve", "brief")]
    assert refusals(door, asked) == {}
    world.git(clone, "remote", "set-url", "origin", url)
    ok(world.tessr(clone, "system", "fetch"))
    for verb in ("resolve", "brief"):
        ok(world.tessr(clone, verb, "DOC-1"))
        assert door.tool(verb, {"address": "DOC-1"}).get("isError") is not True
    assert door.close() == 0
