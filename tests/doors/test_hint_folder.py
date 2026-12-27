"""The Prompt hint and the MCP door started in a folder above their clone (ADR-37.2.3, ADR-37.2.5): the hint's note
and the door's instructions name the clone they read, the clone's own policy admits the door (AC-554), and the
session's start says once what the folder holds (AC-554, AC-555)."""

from __future__ import annotations

import json
import os
import shlex
import time
from pathlib import Path

import pytest

from support.above import REGISTRIES, bare_clone, unread, widget
from support.doorengine import engine_running
from support.hint import hook_printed, unhurried_hint
from support.mcp import Mcp, declare_mcp
from support.strangers import KINDS, MARK, NAMEABLE, ORDER, WRITTEN, loose, unprinted
from support.world import local_repo_with, run_bounded
from tessr.doors import hint
from tessr.doors.client import Located
from tessr.doors.mcp import INSTRUCTIONS, instructions
from tessr.foundation import errors, notes
from tessr.foundation.notes import HEADER

PROMPT = "how does the Ledger work"
CLONE_HEADER = ("tessr system hint: declared addresses this prompt names, in the Tessera clone widget below this "
                "folder.")
ONE_CONTEXT = ("tessr: this folder is no Tessera clone; tessr and its MCP door read the one below it, widget, and every "
               "path they print is relative to this folder.")
ABOVE = ("This session's folder is no Tessera clone: this door reads the one below it, widget, and every path in its "
         "answers is relative to this folder.")
ENGINE_SECONDS = 10
FOLDERS = [pytest.param(text, id=kind, marks=pytest.mark.skipif(
    text not in NAMEABLE, reason="Windows refuses a character of this folder's name")) for kind, text in zip(KINDS, WRITTEN)]


def session(world, folder: Path) -> tuple[int, str, str]:
    """The session's start at `folder`, its deadline lifted (`unhurried_hint`): what it says, never whether a loaded
    machine started it within its 1 s, which prints nothing (a Windows runner, run 50260521840, 2026-12-18); that
    deadline is `test_the_sessions_note_is_dropped_past_the_deadline`'s."""
    result = world.tessr(folder, "system", "hint", "--hook", "claude-code", "--session", env=unhurried_hint(world))
    return result.code, result.out, result.err


def session_answer(world, folder: Path) -> dict:
    code, out, err = session(world, folder)
    assert (code, err) == (0, "") and out.endswith("\n") and out.count("\n") == 1, (code, out, err)
    return json.loads(out)


def stopped(world, repo: Path) -> None:
    result = world.tessr(repo, "system", "engine", "stop")
    assert result.code == 0 and not engine_running(repo), result


# -- AC-554 ---------------------------------------------------------------------------------------------------------

def test_ac554_the_hints_note_names_the_clone(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    above, inside = (json.loads(hook_printed(world, folder, PROMPT)) for folder in (ws, repo))
    note, there = (answer["hookSpecificOutput"]["additionalContext"].split("\n") for answer in (above, inside))
    assert note[0].startswith(CLONE_HEADER) and note[0] == there[0].replace(
        "declared addresses this prompt names.", CLONE_HEADER.split(": ", 1)[1]), (note[0], there[0])
    assert there[0] == HEADER and note[1:] == there[1:], (note, there)
    assert above["systemMessage"] == inside["systemMessage"], (above, inside)
    hinted = world.tessr(ws, "system", "hint", PROMPT, "--json")
    assert hinted.code == 0 and hinted.json()["clone"] == "widget", hinted
    text = world.tessr(ws, "system", "hint", PROMPT)
    assert text.out.split("\n")[1].startswith(CLONE_HEADER), text.out


def test_ac554_the_sessions_start_warms_the_clone_and_says_so_once(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    stopped(world, repo)
    answer = session_answer(world, ws)
    assert answer == {"systemMessage": "tessr: reading the Tessera clone widget, below this folder",
                      "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ONE_CONTEXT}}, answer
    deadline = time.monotonic() + ENGINE_SECONDS
    while not engine_running(repo):
        assert time.monotonic() < deadline, f"widget's engine was not running {ENGINE_SECONDS} s after the start"
        time.sleep(0.05)
    assert session(world, repo) == (0, "", ""), "inside the clone the start says nothing"
    assert hint._session(repo, time.monotonic()) == b"", "inside the clone the start says nothing, and raises nothing"
    plain = world.root / "plain"
    plain.mkdir()
    assert session(world, plain) == (0, "", ""), "with no clone here or below the start says nothing"
    thanks = world.tessr(ws, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world),
                         stdin=json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "thanks"}).encode())
    assert (thanks.code, thanks.out, thanks.err) == (0, "", ""), thanks


def test_ac554_the_mcp_door_reads_the_clone_and_names_it(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    above, inside = Mcp(world, ws), Mcp(world, repo)
    try:
        said, there = (door.initialized["result"]["instructions"] for door in (above, inside))
        assert there == INSTRUCTIONS and said == (
            f"{INSTRUCTIONS}\n\n{ABOVE}\n\nRun every command its answers name from {errors.in_next(repo.as_posix(), '')}."), said
        resolved = above.data("resolve", {"address": "DOC-1"})
        assert resolved["clone"] == "widget" and resolved["path"] == "widget/docs/doc/DOC-1.md", resolved
    finally:
        above.close()
        inside.close()


@pytest.mark.parametrize("text", FOLDERS)
def test_no_word_of_the_folder_of_a_clone_is_a_word_of_the_doors_instructions(world, text):
    # refs: AC-554, ADR-26.2.24.14
    """The folder of a submodule is named by the repository around it."""
    ws = world.root / "ws"
    repo = widget(world, f"ws/{text}")
    for folder in (ws, repo / "docs"):
        door = Mcp(world, folder)
        try:
            said = door.initialized["result"]["instructions"]
            assert said.startswith(INSTRUCTIONS) and said != INSTRUCTIONS, "the premise: a paragraph on the folder"
            assert not loose(said.removeprefix(INSTRUCTIONS)) and not unprinted(said.replace("\n", "").encode("utf-8")), said
            if text != ORDER:
                assert "git rev-parse --show-toplevel" in said and ("name as clone" in said) is (folder == ws), said
            if folder == ws:
                assert door.data("resolve", {"address": "DOC-1"})["clone"] == text
        finally:
            door.close()


@pytest.mark.parametrize("text", FOLDERS)
def test_no_word_of_the_folder_of_a_clone_is_a_word_of_the_sessions_start_or_of_the_hints_note(world, text):
    # refs: AC-554, ADR-26.2.24.14, ADR-22.2
    ws = world.root / "ws"
    widget(world, f"ws/{text}")
    start, hinted = session_answer(world, ws), json.loads(hook_printed(world, ws, PROMPT))
    said = [answer["hookSpecificOutput"]["additionalContext"].split("\n")[0] for answer in (start, hinted)]
    assert all("Tessera clone" in line for line in said), said
    for line in (*said, start["systemMessage"], hinted["systemMessage"]):
        assert not loose(line) and not unprinted(line.encode("utf-8")), line


@pytest.mark.parametrize("text", FOLDERS)
def test_no_word_of_the_folders_of_two_clones_is_a_word_of_the_refusal_that_asks_for_one(world, text):
    # refs: ADR-37.2.3, ADR-26.2.24.14
    ws = world.root / "ws"
    widget(world, f"ws/{text}")
    bare_clone(world, ws / "other", "other")
    refused = world.tessr(ws, "status", "--json").json()["error"]
    assert refused["code"] == "E-ROOT-CLONES" and "other" in refused["next"] and not loose(refused["next"]), refused


@pytest.mark.parametrize("name", ["-", "-e", "-b c"], ids=["dash", "option", "space"])
def test_the_folder_of_a_clone_that_begins_with_a_dash_is_the_one_its_line_goes_to(world, name):
    # refs: ADR-26.2.24.14, ADR-37.2.3
    ws = world.root / "ws"
    repo = widget(world, f"ws/{name}")
    refused = world.tessr(ws, "sync", "--json")
    step = refused.json()["error"]["next"]
    going, _, command = step.partition(" && ")
    assert going.startswith("cd ") and command.startswith("tessr sync"), step
    assert shlex.split(going) == ["cd", f"./{name}"], step
    if os.name == "nt":
        return  # `pwd` of Git's shell writes a path of its own kind
    done = run_bounded(["sh", "-c", f"{going} && pwd"], cwd=ws, env={**world.env, "OLDPWD": str(world.root)}, capture_output=True,
                       encoding="utf-8")
    assert (done.returncode, done.stdout) == (0, f"{repo}\n"), (step, done)


def test_a_title_in_the_hints_note_stands_between_two_quotes_and_holds_none():
    # refs: ADR-22.2, ADR-26.2.24.14
    title = f'{MARK}". {MARK} {MARK}; "{MARK}\u202e'
    said = notes.note([{"class": "address", "address": "DOC-1", "title": title, "why": "address"},
                       {"class": "name", "global": True, "title": title, "why": "name"}], 0).split("\n")[1:]
    assert len(said) == 2 and all(line.count('"') == 2 and not unprinted(line.encode("utf-8")) for line in said), said


def test_a_line_feed_in_the_folder_of_a_clone_begins_no_paragraph_of_the_doors_instructions(tmp_path):
    # refs: ADR-26.2.24.14
    """Asked in this process: git gives no clone at such a folder today."""
    named = f"{MARK}\n\n{MARK}"
    said = instructions(Located(tmp_path / named, named), tmp_path)
    assert MARK not in said and said.count("\n\n") == INSTRUCTIONS.count("\n\n") + 2, said


def test_ac554_the_clones_own_policy(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    declare_mcp(world, repo, clients=())
    refused = Mcp(world, ws)
    errors = refused.initialized["error"]["data"]["error"]
    assert [error["code"] for error in (errors if isinstance(errors, list) else [errors])] == ["E-MCP-CLIENT"], errors
    refused.close()
    declare_mcp(world, repo)
    door = Mcp(world, ws)
    try:
        closed = world.tessr(repo, "system", "mcp", "close")
        assert closed.code == 0, closed
        result = door.tool("resolve", {"address": "DOC-1"})
        assert result.get("isError") and "E-MCP-CLOSED" in result["content"][0]["text"], result
    finally:
        door.close()


# -- AC-555 ---------------------------------------------------------------------------------------------------------

def test_ac555_the_sessions_start_names_the_clones_it_does_not_choose_between(world):
    ws3 = world.root / "ws3"
    clones = [bare_clone(world, ws3 / rel, rel.rsplit("/", 1)[-1]) for rel in ("widget", "gadget", "group/gizmo")]
    assert session_answer(world, ws3) == {
        "systemMessage": "tessr: 3 Tessera clones below this folder, none read here",
        "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": (
            "tessr: this folder is no Tessera clone, and 3 lie below it: gadget, group/gizmo, widget. tessr and its "
            "MCP door read none of them here: run tessr inside the one the task is about.")}}
    assert unread(*clones) == []
    dozen = world.root / "dozen"
    for number in range(1, 13):
        bare_clone(world, dozen / f"c{number:02}", f"c{number:02}")
    answer = session_answer(world, dozen)
    names = ", ".join(f"c{number:02}" for number in range(1, 11))
    assert f": {names} (+2 more). tessr" in answer["hookSpecificOutput"]["additionalContext"], answer
    assert len(answer["systemMessage"].encode("utf-8")) <= 96, answer


def test_ac555_the_sessions_start_at_a_folder_too_wide(world):
    big = world.root / "big"
    bare_clone(world, big / "widget", "widget")
    many = big / "many"
    many.mkdir()
    for number in range(9_999):
        (many / f"f{number:04}").write_bytes(b"")
    assert session_answer(world, big) == {
        "systemMessage": "tessr: no Tessera clone read here, the folder is too wide",
        "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": (
            "tessr: this folder is no Tessera clone, and the search for one below it stopped at 10 000 entries. tessr "
            "and its MCP door read none here: run tessr inside the project's clone.")}}
    assert unread(big / "widget") == []


def test_the_sessions_note_is_dropped_past_the_deadline(tmp_path):
    """ADR-22.2: the hook prints nothing past `DEADLINE_SECONDS` counted from its start, the search below included."""
    for name in ("widget", "gadget"):
        (tmp_path / name / ".git").mkdir(parents=True)
        (tmp_path / name / ".tessera").mkdir()
        (tmp_path / name / ".tessera/registries.toml").write_bytes(b"")
    assert json.loads(hint._session(tmp_path, time.monotonic()))["systemMessage"] == \
        "tessr: 2 Tessera clones below this folder, none read here"
    assert hint._session(tmp_path, time.monotonic() - hint.DEADLINE_SECONDS) == b""


def test_the_note_read_from_the_folder_keeps_its_bound_with_the_longer_header(world):
    """ADR-22.2, ADR-37.2.3: the note holds at most 1 024 bytes with the header that names the clone; two title items
    that fit under the clone's own header leave one out under the folder's, 47 bytes longer."""
    titles = [" ".join(f"{letter}{number:02}word" for number in range(36)) for letter in "ab"]
    repo = local_repo_with(world, {"docs/doc/DOC-1.md": f"# DOC-1 — {titles[0]}\n\nOne.\n",
                                   "docs/doc/DOC-2.md": f"# DOC-2 — {titles[1]}\n\nTwo.\n"},
                           registries=REGISTRIES.format(name="widget"), name="ws/widget", adopt=("docs/doc",))
    world.clones.append(repo)
    prompt = f"{titles[0]}, then {titles[1]}"
    above, inside = (world.tessr(folder, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8")).json()
                     for folder in (world.root / "ws", repo))
    assert [(len(answer["items"]), answer["not_shown"]) for answer in (inside, above)] == [(2, 0), (1, 1)], (inside, above)
    note = world.tessr(world.root / "ws", "system", "hint", "-", stdin=prompt.encode("utf-8")).out
    assert len(note.split("\n", 1)[1].rstrip("\n").encode("utf-8")) <= 1024, note


def test_the_mcp_door_searches_once_at_its_start(world):
    """ADR-37.2.2: each start of the MCP door searches again, and only its start: a clone added below its folder
    while it serves is found at its next start."""
    ws = world.root / "ws"
    widget(world, "ws/widget")
    door = Mcp(world, ws)
    try:
        bare_clone(world, ws / "gadget", "gadget")
        resolved = door.data("resolve", {"address": "DOC-1"})
        assert resolved["clone"] == "widget", resolved
    finally:
        door.close()
    again = Mcp(world, ws)
    try:
        refused = again.initialized["error"]["data"]["error"]
        codes = [error["code"] for error in (refused if isinstance(refused, list) else [refused])]
        assert codes == ["E-ROOT-CLONES"], again.initialized
    finally:
        again.close()
