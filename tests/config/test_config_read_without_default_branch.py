"""AC-590: a read in a clone that holds no ref of the default branch is served from the checked-out tree (ADR-1.2, as
amended on 2026-12-17). A single-branch clone of a branch `feat`, as a hosted agent session checks out, holds
`origin/feat` alone, no `origin/main` and no record of `origin`'s HEAD: the MCP door, the command line's reads, the
hint's door and the language server answer, judged by the tree's own configuration and stamped so, while `check`, the
commit hook and `mint` refuse `E-CONFIG-SOURCE` at `refs/remotes/origin/HEAD` as before."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from support.hint import unhurried_hint
from support.lsp import Session
from support.mcp import Mcp
from support.world import WAIT_SECONDS, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "fixture"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[mcp]
clients = ["claude-code"]
"""

FIRST = "ADR-1"
"""The fixture's first entry, the one the reads ask for."""
ADR_1 = f"docs/adr/{FIRST}.md"
NOTES = "docs/notes.md"
AT_RECORD = "refs/remotes/origin/HEAD"
FETCH_AND_RECORD = "git remote set-branches --add origin '*' && git fetch origin && git remote set-head origin --auto"
UNLOCATED = {"source": "tree", "tree": "worktree", "default_branch": None, "next": FETCH_AND_RECORD}
"""The stamp's configuration of a read with no default branch held: the working tree's own, no default branch
named, and the fetch and record of `origin`'s HEAD."""
STAMP_FIELDS = ("configuration",)
"""The fields of a brief's answer that state its stamp's configuration, which alone differ from a full clone's."""


@dataclass(frozen=True)
class Fixture:
    bare: Path
    full: Path
    """A full clone, `feat` checked out at the commit the single-branch clone holds."""
    single: Path
    """`git clone --depth 50 --single-branch --branch feat` of `bare`."""
    main: str
    """`main`'s commit on `bare`."""


def fixture(world) -> Fixture:
    """AC-590's fixture: a bare `origin` whose HEAD names `main`, `main` declaring `adr` and `[mcp]`, `ADR-1` minted
    and pushed; `feat` from `main`'s tip adding a line to `ADR-1` and a note citing it, pushed; then the single-branch
    clone of `feat`, which holds no ref under `refs/remotes/origin/` but `origin/feat`."""
    bare = world.seeded_remote(REGISTRIES, {"docs/adr/.keep": ""})
    world.git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
    full = world.clone(bare, "full")
    minted = world.tessr(full, "mint", "adr", "First")
    assert minted.code == 0 and minted.out.startswith("ADR-1\t"), minted
    world.commit_all(full, "ADR-1")
    world.git(full, "push", "-q", "origin", "main")
    main = world.git(full, "rev-parse", "HEAD")
    world.git(full, "checkout", "-q", "-b", "feat")
    write_lf(full / ADR_1, (full / ADR_1).read_text("utf-8") + "\nA line of feat.\n")
    write_lf(full / NOTES, "# Notes\n\nSee ADR-1.\n")
    world.commit_all(full, "feat")
    world.git(full, "push", "-q", "origin", "feat")
    assert world.tessr(full, "system", "engine", "stop").code == 0
    single = world.root / "single"
    world.git(world.root, "clone", "-q", "--depth", "50", "--single-branch", "--branch", "feat", bare.as_uri(),
              str(single))
    world.clones.append(single)
    held = world.git(single, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/")
    assert held == "refs/remotes/origin/feat", f"the single-branch clone holds {held!r}"
    assert world.git(single, "rev-parse", "HEAD") == world.git(full, "rev-parse", "HEAD")
    return Fixture(bare, full, single, main)


def remote_refs(world, clone: Path) -> str:
    """Every ref the clone holds under `refs/remotes/origin/`, with its object."""
    return world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)", "refs/remotes/origin/")


def ledgers(world, clone: Path) -> dict[str, str]:
    """The clone's fetched ledgers of `origin`, by ref."""
    return world.remote_refs(clone, "refs/tessera/fetched/origin/")


def fetched_as_remote(world, fx: Fixture) -> dict[str, str]:
    """The ledgers `origin` holds, by the ref a fetch writes them under in a clone."""
    return {ref.replace("refs/tessera/alloc/", "refs/tessera/fetched/origin/"): oid
            for ref, oid in world.remote_refs(fx.bare, "refs/tessera/alloc/").items()}


def stamped(answer: dict) -> tuple[dict, dict]:
    """A brief's answer split into its stamp's configuration and the rest."""
    return ({key: answer[key] for key in STAMP_FIELDS},
            {key: value for key, value in answer.items() if key not in STAMP_FIELDS})


def door_brief(world, clone: Path) -> dict:
    """The MCP door's brief of `ADR-1` in `clone`, the door started for it and closed after."""
    door = Mcp(world, clone)
    assert "result" in door.initialized, f"initialize: {door.initialized}"
    try:
        return door.data("brief", {"address": "ADR-1"})
    finally:
        door.close()


def at_record(errors: object) -> list[tuple[str, str, str]]:
    """Each refusal's code, location and `next:`."""
    listed = errors if isinstance(errors, list) else [errors]
    return [(item["code"], item["location"], item["next"]) for item in listed]


REFUSED = [("E-CONFIG-SOURCE", AT_RECORD, FETCH_AND_RECORD)]
"""What `check`, the hook and every side effect refuse with in the fixture's single-branch clone."""


def test_ac590_the_door_starts_answers_every_tool_and_a_brief_byte_identical_to_a_full_clones_but_its_stamp(world):
    fx = fixture(world)
    before = remote_refs(world, fx.single)
    door = Mcp(world, fx.single)
    assert "result" in door.initialized, f"initialize refused: {door.initialized}"
    tools = door.call("tools/list", {})
    assert "result" in tools, tools
    names = sorted(tool["name"] for tool in tools["result"]["tools"])
    assert names == ["brief", "check", "citers", "cites", "find", "hint", "kinds", "list", "resolve"], \
        f"a clone lists the nine tools it serves, import left out (AC-337): {names}"

    # The door's first admission fetched the ledgers, and no branch.
    deadline = time.monotonic() + WAIT_SECONDS
    while ledgers(world, fx.single) != fetched_as_remote(world, fx):
        assert time.monotonic() < deadline, (f"{WAIT_SECONDS:.0f} s after the admission the clone holds the ledgers "
                                             f"{ledgers(world, fx.single)}, origin {fetched_as_remote(world, fx)}")
        time.sleep(0.05)
    assert remote_refs(world, fx.single) == before, "the session's fetch added or moved a ref under refs/remotes/origin/"
    assert world.git(fx.single, "for-each-ref", AT_RECORD) == "", "origin/HEAD was recorded"

    briefed = door.data("brief", {"address": "ADR-1"})
    for name, arguments in (("resolve", {"address": "ADR-1"}), ("cites", {"address": "ADR-1"}),
                            ("citers", {"address": "ADR-1"}), ("list", {"registry": "adr"}), ("kinds", {}),
                            ("find", {"registry": "adr", "words": "First"}), ("hint", {"text": "What is ADR-1?"})):
        answer = door.data(name, arguments)
        assert answer.get("configuration", UNLOCATED) == UNLOCATED, f"{name}: {answer}"
    door.close()

    configuration, rest = stamped(briefed)
    assert configuration == {"configuration": UNLOCATED}, configuration
    full_configuration, full_rest = stamped(door_brief(world, fx.full))
    assert full_configuration["configuration"]["commit"] == fx.main, full_configuration
    assert json.dumps(rest, sort_keys=True) == json.dumps(full_rest, sort_keys=True), (
        f"apart from its stamp, the brief differs from a full clone's at the same commit:\n{rest}\n{full_rest}")


def test_ac590_the_command_line_reads_exit_0_with_the_same_stamp_and_name_no_default_branch(world):
    fx = fixture(world)
    briefed = world.tessr(fx.single, "brief", "ADR-1", "--json")
    assert briefed.code == 0, briefed
    assert briefed.json()["configuration"] == UNLOCATED, briefed.out
    resolved = world.tessr(fx.single, "resolve", "ADR-1", "--json")
    assert resolved.code == 0, resolved
    answer = resolved.json()
    assert (answer["configuration"], answer["coordinate"], answer["path"]) == (UNLOCATED, None, ADR_1), resolved.out
    text = world.tessr(fx.single, "brief", "ADR-1")
    assert text.code == 0, text
    stamp = text.out.splitlines()[0]
    assert stamp.startswith("stamp: worktree ") and FETCH_AND_RECORD in stamp, stamp
    assert "default branch " not in stamp.replace("holds no default branch", ""), stamp
    for argv in (("status", "adr"), ("find", "adr", "First")):
        result = world.tessr(fx.single, *argv, "--json")
        assert result.code == 0, (argv, result)
        assert result.json()["configuration"] == UNLOCATED, (argv, result.out)
    assert world.git(fx.single, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/") == \
        "refs/remotes/origin/feat"


def test_ac590_the_hint_door_and_the_language_server_answer_from_the_checked_out_tree(world):
    fx = fixture(world)
    started = world.tessr(fx.single, "brief", "ADR-1")
    assert started.code == 0, started
    hook = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "What does ADR-1 decide?"}).encode("utf-8")
    hinted = world.tessr(fx.single, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world), stdin=hook)
    assert hinted.code == 0 and hinted.err == "", hinted
    assert "ADR-1" in json.loads(hinted.out)["hookSpecificOutput"]["additionalContext"], hinted.out

    session = Session(world, fx.single)
    session.open(NOTES)
    hover = session.request("textDocument/hover", session.at(NOTES, 2, 5))
    assert hover is not None and "First" in json.dumps(hover), hover
    definition = session.request("textDocument/definition", session.at(NOTES, 2, 5))
    assert f"{FIRST}.md" in json.dumps(definition), definition
    session.close()


def test_ac590_check_the_commit_hook_and_mint_still_refuse_at_the_record_and_write_no_ledger(world):
    fx = fixture(world)
    remote_before = world.remote_refs(fx.bare)
    door = Mcp(world, fx.single)
    verdict = door.data("check", {})
    door.close()
    assert (verdict["exit"], verdict["arms_run"], at_record(verdict["errors"])) == (1, ["C1"], REFUSED), verdict

    checked = world.tessr(fx.single, "check", "--json")
    assert checked.code == 1, checked
    assert at_record(checked.json()["errors"]) == REFUSED, checked.out

    write_lf(fx.single / NOTES, "# Notes\n\nSee ADR-1, and nothing else.\n")
    world.git(fx.single, "add", NOTES)
    hooked = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=fx.single, env=world.env,
                         capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8")
    assert hooked.returncode == 1, hooked
    assert f"error[E-CONFIG-SOURCE]: {AT_RECORD}: " in hooked.stdout + hooked.stderr, hooked

    local_before = world.remote_refs(fx.single)
    minted = world.tessr(fx.single, "mint", "adr", "x", "--json")
    assert minted.code == 1, minted
    assert at_record(minted.error()) == REFUSED, minted.out
    assert world.remote_refs(fx.bare) == remote_before, "a refused command wrote a Ledger on origin"
    assert world.remote_refs(fx.single) == local_before, "the refused mint wrote a Ledger ref in the clone"
    assert sorted(path.name for path in (fx.single / "docs/adr").iterdir()) == [".keep", f"{FIRST}.md"]


def test_ac590_offline_with_the_ledgers_fetched_the_brief_answers_with_the_same_stamp(world):
    fx = fixture(world)
    fetched = world.tessr(fx.single, "system", "fetch")
    assert fetched.code == 0, fetched
    assert ledgers(world, fx.single) == fetched_as_remote(world, fx)
    online = world.tessr(fx.single, "brief", "ADR-1", "--json")
    assert online.code == 0, online
    assert world.tessr(fx.single, "system", "engine", "stop").code == 0
    world.git(fx.single, "remote", "set-url", "origin", str(world.root / "no-such-remote"))
    offline = world.tessr(fx.single, "brief", "ADR-1", "--json")
    assert offline.code == 0, offline
    assert offline.json()["configuration"] == UNLOCATED, offline.out
    assert {**offline.json(), "fetched": None} == {**online.json(), "fetched": None}, (online.out, offline.out)
    assert door_brief(world, fx.single)["configuration"] == UNLOCATED


def test_ac590_tessr_system_fetch_fetches_the_ledgers_and_no_branch(world):
    fx = fixture(world)
    before = remote_refs(world, fx.single)
    fetched = world.tessr(fx.single, "system", "fetch", "--json")
    assert fetched.code == 0, fetched
    answer = fetched.json()
    assert (answer["default_branch"], answer["configuration"]) == (None, UNLOCATED), fetched.out
    assert ledgers(world, fx.single) == fetched_as_remote(world, fx)
    assert remote_refs(world, fx.single) == before, "tessr system fetch fetched a branch"
    planned = world.tessr(fx.single, "system", "fetch", "--plan", "--json")
    assert planned.code == 0, planned
    assert "refs/heads/" not in planned.json()["command"], planned.out


def test_ac590_once_the_default_branch_is_held_the_brief_reads_main_and_check_judges(world):
    fx = fixture(world)
    assert world.tessr(fx.single, "brief", "ADR-1").code == 0
    world.git(fx.single, "remote", "set-branches", "--add", "origin", "*")
    world.git(fx.single, "fetch", "-q", "origin")
    world.git(fx.single, "remote", "set-head", "origin", "--auto")
    briefed = world.tessr(fx.single, "brief", "ADR-1", "--json")
    assert briefed.code == 0, briefed
    configuration = briefed.json()["configuration"]
    assert (configuration["source"], configuration["commit"], configuration["branch"]) == (
        "default", fx.main, "origin/main"), briefed.out
    checked = world.tessr(fx.single, "check", "--json")
    assert checked.code == 0, checked
    assert checked.json()["configuration"]["commit"] == fx.main, checked.out


def test_ac590_a_clone_that_holds_no_ref_of_the_remote_reads_the_same_way(world):
    """The case of ADR-1.2's amendment where the clone holds no ref of `origin` at all, as a checkout fetched into no
    remote-tracking ref leaves it: the read is served from the tree with the same stamp, and `check` still refuses."""
    fx = fixture(world)
    world.git(fx.single, "update-ref", "-d", "refs/remotes/origin/feat")
    assert remote_refs(world, fx.single) == ""
    briefed = world.tessr(fx.single, "brief", "ADR-1", "--json")
    assert briefed.code == 0, briefed
    assert briefed.json()["configuration"] == UNLOCATED, briefed.out
    assert remote_refs(world, fx.single) == "", "the read fetched a branch"
    checked = world.tessr(fx.single, "check", "--json")
    assert checked.code == 1, checked
    assert [(item["code"], item["location"]) for item in checked.json()["errors"]] == [
        ("E-CONFIG-SOURCE", AT_RECORD)], checked.out
