"""The trial's hook, `tessr system hint --hook claude-code --subagent`: a subagent whose id draws it gets the hint of its
own brief, read in its parent's transcript (ADR-22.2.8).

The 64 ids have the form of Claude Code's, `a` and 16 hexadecimal digits, and were not recorded: they are cut from the
SHA-256 of 1 to 64. Each brief names `DEC-<k>` and `DEC-900`, which no Registry grants and which has no near item."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pytest

from support.hint import unhurried_hint
from support.hint_messages import (Transcript, configuration, ended_door, entries, kept, lines_of, started_subagent)
from support.view import ok
from support.world import SRC, local_repo_with, path_first, write_sitecustomize

IDS = {k: "a" + hashlib.sha256(str(k).encode("ascii")).hexdigest()[:16] for k in range(1, 65)}
AT_ONCE = 8
"""How many hooks one test runs together, so that 64 of them do not load the machine."""


def drawn(k: int) -> bool:
    return hashlib.sha256(IDS[k].encode("utf-8")).digest()[0] % 2 == 0


DRAWN = [k for k in IDS if drawn(k)]
NOT_DRAWN = [k for k in IDS if not drawn(k)]


def brief(k: int) -> str:
    return f"Read DEC-{k} and DEC-900, then report."


def expected(k: int) -> list[str]:
    return [f'- DEC-{k} "Number {k}"'] if drawn(k) else []


def trial(world) -> tuple[Path, Transcript]:
    """`DEC-1` to `DEC-64`, and the parent's transcript, which holds no launch yet."""
    repo = local_repo_with(world, entries("dec", "DEC", {k: f"Number {k}" for k in IDS}),
                           registries=configuration("trial", ("dec", "DEC")), adopt=("docs/dec",))
    transcript = Transcript(world.root / "transcripts" / "parent.jsonl", repo)
    transcript.said("start them")
    return repo, transcript


def outputs(world, repo: Path, transcript: Transcript, numbers: list[int]) -> dict[int, bytes]:
    """What the hook prints for each subagent, `AT_ONCE` hooks at a time, their deadline lifted."""
    out: dict[int, bytes] = {}
    for at in range(0, len(numbers), AT_ONCE):
        doors = {k: started_subagent(world, repo, transcript.path, IDS[k], unhurried_hint(world))
                 for k in numbers[at:at + AT_ONCE]}
        out |= {k: ended_door(door) for k, door in doors.items()}
    return out


def notes(out: dict[int, bytes]) -> dict[int, list[str]]:
    return {k: lines_of(text.decode("utf-8")) for k, text in out.items()}


def test_the_ids_cover_both_halves_of_the_draw():
    # refs: AC-draft-dfc1fc-6
    """Green control: the fixture holds ids of each half, or the tests below would prove one alone."""
    assert len(set(IDS.values())) == 64 and min(len(DRAWN), len(NOT_DRAWN)) >= 16, (DRAWN, NOT_DRAWN)


def test_the_hash_of_its_id_draws_the_hint_of_its_own_brief_at_every_run(world):
    # refs: AC-draft-dfc1fc-6
    repo, transcript = trial(world)
    for k in IDS:
        transcript.launched(IDS[k], brief(k))
    first = outputs(world, repo, transcript, list(IDS))
    assert notes(first) == {k: expected(k) for k in IDS}
    assert {k: text for k, text in first.items() if not drawn(k)} == dict.fromkeys(NOT_DRAWN, b"")
    assert {json.loads(first[k])["hookSpecificOutput"]["hookEventName"] for k in DRAWN} == {"SubagentStart"}
    again = DRAWN[:4] + NOT_DRAWN[:4]
    assert outputs(world, repo, transcript, again) == {k: first[k] for k in again}


def test_five_subagents_started_at_once_each_get_their_own_brief(world):
    # refs: AC-draft-dfc1fc-6
    """The rows are written after the five starts, in another order. The fourth subagent does not draw the hint."""
    repo, transcript = trial(world)
    numbers = [*DRAWN[:3], NOT_DRAWN[0], DRAWN[3]]
    doors = {k: started_subagent(world, repo, transcript.path, IDS[k], unhurried_hint(world)) for k in numbers}
    for at in (2, 4, 0, 3, 1):
        transcript.launched(IDS[numbers[at]], brief(numbers[at]))
    assert notes({k: ended_door(door) for k, door in doors.items()}) == {k: expected(k) for k in numbers}


WATCHED = """import os, sys
def _opened(event, args):
    if event == "open" and str(args[0]).endswith("parent.jsonl"):
        os.close(os.open({mark!r}, os.O_CREAT | os.O_WRONLY))
sys.addaudithook(_opened)
import tessr.doors.hint
tessr.doors.hint.DEADLINE_SECONDS = 60.0
"""
"""A `sitecustomize` that creates the file `mark` once the hook opens the parent's transcript, and lifts its deadline."""


def test_a_brief_written_after_the_hook_started_is_read(world):
    # refs: AC-draft-dfc1fc-6
    """The row comes 300 ms after the hook first opened the transcript, so that a hook that reads it once and gives up
    fails here however slowly it started."""
    repo, transcript = trial(world)
    k = DRAWN[0]
    mark = world.root / "opened"
    write_sitecustomize(world.root / "watched", WATCHED.format(mark=str(mark)))
    door = started_subagent(world, repo, transcript.path, IDS[k],
                            {"PYTHONPATH": path_first(world.root / "watched", str(SRC))})
    limit = time.monotonic() + 20
    while not mark.exists() and door.poll() is None and time.monotonic() < limit:
        time.sleep(0.01)
    time.sleep(0.3)
    transcript.launched(IDS[k], brief(k))
    assert notes({k: ended_door(door)}) == {k: expected(k)}


def test_a_subagent_whose_brief_never_comes_gets_nothing(world):
    # refs: AC-draft-dfc1fc-6
    """The hook keeps its own deadline here. The transcript holds the brief of another subagent; once it holds this one's,
    the same subagent gets its note."""
    repo, transcript = trial(world)
    transcript.launched(IDS[DRAWN[1]], brief(DRAWN[1]))
    assert ended_door(started_subagent(world, repo, transcript.path, IDS[DRAWN[0]], {})) == b""
    transcript.launched(IDS[DRAWN[0]], brief(DRAWN[0]))
    assert notes(outputs(world, repo, transcript, [DRAWN[0]])) == {DRAWN[0]: expected(DRAWN[0])}


@pytest.mark.slow
def test_a_hook_whose_brief_never_comes_ends_by_its_deadline(world):
    # refs: AC-draft-dfc1fc-6
    """Its time is compared with the one of a hook that has nothing to wait for, a subagent that does not draw the hint,
    since a process's start is no part of what the hook waits. The best of three runs of each."""
    repo, transcript = trial(world)
    transcript.launched(IDS[NOT_DRAWN[0]], brief(NOT_DRAWN[0]))

    def best(k: int) -> float:
        took = []
        for _ in range(3):
            start = time.monotonic()
            assert ended_door(started_subagent(world, repo, transcript.path, IDS[k], {})) == b""
            took.append(time.monotonic() - start)
        return min(took)

    assert best(DRAWN[0]) <= 1.0 + best(NOT_DRAWN[0])


@pytest.mark.parametrize("form", ["a launch's row", "a message's row"])
def test_a_message_sent_to_a_subagent_later_is_not_its_brief(world, form):
    # refs: AC-draft-dfc1fc-6
    repo, transcript = trial(world)
    k, other = DRAWN[0], DRAWN[1]
    transcript.launched(IDS[k], brief(k))
    transcript.answered("started")
    if form == "a launch's row":
        transcript.launched(IDS[k], brief(other))
    else:
        transcript.row("assistant", message={"role": "assistant", "type": "message", "content": [
            {"type": "tool_use", "id": "toolu_03", "name": "SendMessage",
             "input": {"to": IDS[k], "message": brief(other)}}]})
        transcript.row("user", message={"role": "user", "content": [
            {"tool_use_id": "toolu_03", "type": "tool_result", "content": "sent"}]},
            toolUseResult={"success": True, "agentId": IDS[k], "message": brief(other)})
    assert notes(outputs(world, repo, transcript, [k])) == {k: expected(k)}


def test_the_hook_changes_no_file(world):
    # refs: AC-draft-dfc1fc-6
    repo, transcript = trial(world)
    transcript.launched(IDS[DRAWN[0]], brief(DRAWN[0]))
    ok(world.tessr(repo, "system", "hint", "warm the DEC-1 tables"), "warm the index")
    before = kept(repo, transcript.path.parent)
    assert notes(outputs(world, repo, transcript, [DRAWN[0]])) == {DRAWN[0]: expected(DRAWN[0])}
    assert kept(repo, transcript.path.parent) == before


def test_no_installed_file_declares_the_trials_hook(world):
    # refs: AC-draft-dfc1fc-6
    """Green control: a build that ships the trial's hook with the plugin fails here."""
    repo, _ = trial(world)
    ok(world.tessr(repo, "setup", "agents"), "setup agents")
    texts = {path.relative_to(repo).as_posix(): path.read_text("utf-8", "replace") for path in repo.rglob("*")
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    assert any("UserPromptSubmit" in text for text in texts.values()), sorted(texts)
    assert [name for name, text in texts.items() if "SubagentStart" in text or "--subagent" in text] == []
