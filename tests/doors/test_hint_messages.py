"""Who wrote the message decides what the hook door prints (ADR-22.2.6): nothing on a task's change of state, new pointers
alone on an agent's message, the whole answer on any other. The other doors know no source, and answer every text
alike.

The fixture grants `DEC-1` and `DEC-2`, so `DEC-90` has no near item and a typed message names it unresolved."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from support.doorengine import FakeEngine, engine_running, held_engine
from support.hint_messages import (AGENT_TAG, NOTICE_TAG, REPORT, SESSION_TAG, configuration, entries, given, lines_of, printed)
from support.mcp import Mcp, declare_mcp
from support.world import SRC, index_root, local_repo_with, path_first, write_sitecustomize

UNRESOLVED_90 = "- not resolved here: DEC-90 (never granted in dec, counter 2)"
BOTH = "read DEC-1 and DEC-90"
CHANGED = (f"{NOTICE_TAG}\n<task-id>b0b1c2d3e</task-id>\n<status>completed</status>\n"
           "<summary>Background command \"{text}\" completed (exit code 0)</summary>\n</task-notification>")
"""A notice of a background command's end."""
AGENTS = {"an agent's message": AGENT_TAG + "\n{text}\n</agent-message>",
          "another session's message": SESSION_TAG + "\n{text}\n</cross-session-message>",
          "a report": REPORT}
"""Each message an agent wrote, by its first tag."""
NOTICES = {"a command's end": CHANGED.format(text="read DEC-1"),
           "a tag inside a line": CHANGED.format(text="grep '<result>' DEC-1"),
           "a tag after spaces": CHANGED.format(text="read DEC-1").replace("<status>", "  <result>DEC-1</result>\n<status>")}
"""Notices that hold no line that begins with `<result>`, each naming `DEC-1`."""
every_agent = pytest.mark.parametrize("form", AGENTS.values(), ids=AGENTS.keys())
every_notice = pytest.mark.parametrize("message", NOTICES.values(), ids=NOTICES.keys())


def two_repo(world, name: str = "repo", extra: dict[str, str] | None = None) -> Path:
    return local_repo_with(world, {**entries("dec", "DEC", {1: "One", 2: "Two"}), **(extra or {})},
                           registries=configuration("messages", ("dec", "DEC")), adopt=("docs/dec",), name=name)


def stopped(world, repo: Path) -> None:
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    assert not engine_running(repo)


# -- a task's change of state --------------------------------------------------------------------------------------

@every_notice
def test_a_tasks_change_of_state_prints_nothing_and_asks_the_engine_nothing(world, message):
    # refs: AC-draft-dfc1fc-3
    """The engine here answers anything with `DEC-1`, and holds every request it read."""
    repo = two_repo(world)
    stopped(world, repo)
    answer = {"coordinate": None, "engine_version": "test", "not_shown": 0, "partial": False, "partial_reason": None,
              "missing": [], "items": [{"address": "DEC-1", "entry": "DEC-1", "title": "One", "class": "address",
                                        "span": "DEC-1", "why": None, "superseded_by": [], "cut": False, "anchor": []}]}
    with FakeEngine(repo, 200, answer) as engine:
        out = printed(world, repo, message)
    assert (out, engine.asked) == ("", []), f"printed {out!r}, the engine read {engine.asked}"


@every_notice
def test_a_tasks_change_of_state_starts_no_engine(world, message):
    # refs: AC-draft-dfc1fc-3
    repo = two_repo(world)
    stopped(world, repo)
    before = world.engine_starts()
    out = printed(world, repo, message)
    assert (out, world.engine_starts(), engine_running(repo)) == ("", before, False)


# -- an agent's message -------------------------------------------------------------------------------------------

@every_agent
def test_an_agents_message_prints_its_new_pointer_alone_with_its_notice(world, form):
    # refs: AC-draft-dfc1fc-3
    out = printed(world, two_repo(world), form.format(text=BOTH))
    assert lines_of(out) == ['- DEC-1 "One"'], out
    assert json.loads(out)["systemMessage"] == 'tessr: 1 relevant: DEC-1 "One"', out


@every_agent
def test_an_agents_message_that_names_an_unresolved_id_alone_prints_nothing(world, form):
    # refs: AC-draft-dfc1fc-3
    assert printed(world, two_repo(world), form.format(text="read DEC-90")) == ""


def test_a_notice_that_carries_a_report_gives_its_new_pointer(world):
    # refs: AC-draft-dfc1fc-3
    """Green control: a build that silences every notice, a report's included, fails here."""
    assert given(world, two_repo(world), REPORT.format(text="read DEC-1")) == ['- DEC-1 "One"']


@every_agent
def test_unresolved_ids_take_no_room_from_the_pointers_of_an_agents_message(world, form):
    # refs: AC-draft-dfc1fc-3, AC-draft-dfc1fc-4
    """They leave before the note is fitted (ADR-22.2.6): five long titles stand whole beside twenty ids no Registry
    granted, whose line, on a typed message, takes the room of some."""
    repo = local_repo_with(world, entries("dec", "DEC", {n: f"Number {n} " + "long " * 16 + "title" for n in range(1, 6)}),
                           registries=configuration("messages", ("dec", "DEC")), adopt=("docs/dec",))
    pointers = "read " + ", ".join(f"DEC-{n}" for n in range(1, 6))
    crowded = pointers + ", then " + ", ".join(f"DEC-{90_000 + n}" for n in range(20))
    alone = printed(world, repo, form.format(text=pointers))
    assert len(lines_of(alone)) == 5, alone
    assert sum(line.startswith("- DEC-") for line in given(world, repo, crowded)) < 5, "the ids take no room at all"
    assert printed(world, repo, form.format(text=crowded)) == alone


# -- an answer that is missing or partial --------------------------------------------------------------------------

SLOW_DOOR = """import sys, time
if "hint" in sys.orig_argv and "tessr.engine.engine" not in sys.orig_argv:
    time.sleep(1.1)
"""
"""A `sitecustomize` that holds the hook door past its deadline before its first line."""


def no_answer(world, repo: Path, folder: Path, case: str, message: str) -> str:
    """What the hook prints for `message` in the state `case`, in which no answer reaches it."""
    stopped(world, repo)
    folder.mkdir()
    if case == "starting":
        released = folder / "released"
        try:
            return printed(world, repo, message, env=held_engine(folder / "held", released))
        finally:
            released.touch()
    if case == "late":
        with FakeEngine(repo, 200, {"items": []}, held=True, hangup=True) as engine:
            try:
                return printed(world, repo, message, env={"PYTHONPATH": world.env["PYTHONPATH"]})
            finally:
                engine.release.set()
    if case == "refused":
        error = {"error": {"code": "E-CONFIG-SCHEMA", "location": "x", "message": "m", "expected": "e", "found": "f",
                           "next": "n"}, "exit": 1, "coordinate": None, "engine_version": "test"}
        with FakeEngine(repo, 422, error):
            return printed(world, repo, message)
    if case == "unreachable":
        log = repo / ".git/tessera/engine.log"
        log.unlink(missing_ok=True)
        log.mkdir()
        try:
            return printed(world, repo, message)
        finally:
            log.rmdir()
    write_sitecustomize(folder / "slow", SLOW_DOOR)
    return printed(world, repo, message, env={"PYTHONPATH": path_first(folder / "slow", str(SRC))})


@pytest.mark.parametrize("case", ["starting", "late", "refused", "unreachable", "slow"])
def test_an_agents_message_no_answer_reached_prints_nothing_where_a_typed_one_says_why(world, tmp_path, case):
    # refs: AC-draft-dfc1fc-3
    repo = two_repo(world)
    typed = no_answer(world, repo, tmp_path / "typed", case, "read DEC-1")
    assert "no hint for this prompt" in typed, f"the state {case!r} is not made: a typed message printed {typed!r}"
    said = {name: no_answer(world, repo, tmp_path / f"agent-{at}", case, form.format(text="read DEC-1"))
            for at, (name, form) in enumerate(AGENTS.items())}
    assert said == dict.fromkeys(AGENTS, ""), said


@pytest.mark.parametrize("text, items", [("read DEC-1", ['- DEC-1 "One"']), ("no pointer here", [])],
                         ids=["one item", "no item"])
def test_an_agents_message_prints_no_partial_line_while_the_engine_reads_the_tree(world, text, items):
    # refs: AC-draft-dfc1fc-3
    """`reading`: with 300 KiB of documents and no record of them, the engine's first answer is partial."""
    repo = two_repo(world, extra={"docs/dec/DEC-3.md": "# DEC-3 — Filler\n\n" + "filler " * 44_000 + "\n"})

    def first(message: str) -> list[str]:
        stopped(world, repo)
        shutil.rmtree(index_root(repo).parent)
        return given(world, repo, message)

    typed = first(text)
    assert typed[:-1] == items and typed[-1].startswith("- partial: tessr is still reading"), typed
    assert {name: first(form.format(text=text)) for name, form in AGENTS.items()} == dict.fromkeys(AGENTS, items)


def test_an_agents_message_prints_nothing_in_a_clone_that_never_fetched_its_ledgers(world):
    # refs: AC-draft-dfc1fc-3
    """`unfetched`: a typed message gets the partial line alone, so an agent's gets nothing."""
    remote = world.seeded_remote(configuration("unfetched", ("dec", "DEC")), entries("dec", "DEC", {1: "One"}))
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    first = world.clone(remote, "first")
    assert world.tessr(first, "setup", "converge").code == 0
    clone = world.clone(remote, "never-fetched")
    [line] = given(world, clone, "read DEC-1")
    assert line.startswith("- partial: this clone has never fetched its ledgers"), line
    assert {name: printed(world, clone, form.format(text="read DEC-1")) for name, form in AGENTS.items()} == \
        dict.fromkeys(AGENTS, "")


# -- any other message, and the other doors ------------------------------------------------------------------------

TYPED = {"no tag": BOTH, "a tag on the second line": f"{BOTH}\n{SESSION_TAG.replace('cross-session', 'agent')}",
         "a notice's tag on the second line": f"{BOTH}\n{NOTICE_TAG}", "an unknown tag": f"<other-tag>{BOTH}</other-tag>",
         "a longer tag": f"<agent-messages>{BOTH}</agent-messages>"}


@pytest.mark.parametrize("message", TYPED.values(), ids=TYPED.keys())
def test_a_typed_message_keeps_the_whole_answer(world, message):
    # refs: AC-draft-dfc1fc-3
    """Green control: a build that reads a tag anywhere, or any tag, as an agent's fails here."""
    out = printed(world, two_repo(world), message)
    assert lines_of(out) == ['- DEC-1 "One"', UNRESOLVED_90], out
    assert json.loads(out)["systemMessage"] == 'tessr: 1 relevant: DEC-1 "One"; not resolved: DEC-90', out


def test_the_other_doors_answer_a_text_that_begins_with_a_tag_as_the_text_without_it(world):
    # refs: AC-draft-dfc1fc-3
    """Green control: the command line's `--json` and the MCP door's `hint` read no source in a tag."""
    repo = two_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)

    def asked(text: str) -> tuple[dict, dict]:
        out = world.tessr(repo, "system", "hint", "--json", "-", stdin=text.encode("utf-8"))
        assert out.code == 0, out
        return out.json(), session.data("hint", {"text": text})

    try:
        plain = asked(BOTH)
        assert [(item["address"], item["class"]) for item in plain[0]["items"]] == [
            ("DEC-1", "address"), ("DEC-90", "unresolved")], plain
        for tag in (NOTICE_TAG, AGENT_TAG, SESSION_TAG):
            assert asked(f"{tag}{BOTH}") == plain, tag
    finally:
        assert session.close() == 0
