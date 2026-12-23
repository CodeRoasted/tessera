"""On an agent's message, the hook door leaves out each pointer a note gave since the session's last compaction, read in
the session's transcript (ADR-22.2.6). Each earlier note is one the hook itself printed, written back as Claude Code
writes it (`support.hint_messages.Transcript`)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from support.hint_messages import (REPORT, SESSION_TAG, Transcript, agent, configuration, declare_scope, entries, fetch_scopes, given,
                                   kept, message_repo,
                                   note_of, printed, recorded, recording, scope_store)
from support.kbrepos import foreign
from support.view import ok
from support.world import index_root, local_repo_with, write_lf

ONE, TWO = '- DEC-1 "Number 1"', '- DEC-2 "Number 2"'


def noted(world, repo: Path, prompt: str) -> str:
    """The note a typed `prompt` gets."""
    note = note_of(printed(world, repo, prompt))
    assert note, prompt
    return note


def session(world, repo: Path, name: str = "session") -> Transcript:
    """A transcript that holds one typed message and its answer."""
    transcript = Transcript(world.root / "transcripts" / f"{name}.jsonl", repo)
    transcript.said("the first message")
    transcript.answered("the first answer")
    return transcript


def noting(world, repo: Path, prompt: str = "read DEC-1") -> Transcript:
    """A session whose second message is `prompt`, typed, with the note it got, and an answer after it."""
    transcript = session(world, repo)
    transcript.said(prompt)
    transcript.note(noted(world, repo, prompt))
    transcript.answered("read")
    transcript.ended()
    return transcript


# -- what an earlier note gave -------------------------------------------------------------------------------------

@pytest.mark.parametrize("form", [agent("{}"), SESSION_TAG + "\n{}\n</cross-session-message>", REPORT],
                         ids=["agent", "session", "report"])
def test_an_agents_message_leaves_out_what_an_earlier_note_gave(world, form):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    earlier = noting(world, repo, "read DEC-1 and the ledger")
    assert "Ledger" in earlier.path.read_text("utf-8"), "the earlier note does not name the name"
    said = [given(world, repo, form.format(text) if "{}" in form else form.format(text=text), earlier.path)
            for text in ("read DEC-1, DEC-2 and the ledger", "read DEC-1")]
    assert said == [[TWO], []], said


@pytest.mark.parametrize("prompt", ["read DEC-1", agent("read DEC-1"), 'see "number 1" there', "read DEC-01"],
                         ids=["typed", "an agent's", "by its title", "a near item"])
def test_a_note_counts_whatever_message_got_it_and_whatever_class_named_the_node(world, prompt):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    earlier = noting(world, repo, prompt)
    assert "DEC-1 " in noted(world, repo, prompt), noted(world, repo, prompt)
    assert given(world, repo, agent("read DEC-1 and DEC-2"), earlier.path) == [TWO]


def test_what_was_given_leaves_before_the_note_is_cut_to_its_bounds(world):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    earlier = noting(world, repo, "read " + ", ".join(f"DEC-{n}" for n in range(1, 6)))
    every = "read " + ", ".join(f"DEC-{n}" for n in range(1, 10))
    assert "not shown" in noted(world, repo, every), "the nine items fit one note: the fixture proves nothing"
    out = printed(world, repo, agent(every), earlier.path)
    assert note_of(out).split("\n")[1:] == [f'- DEC-{n} "Number {n}"' for n in range(6, 10)], out


def test_an_ambiguous_item_is_given_once(world):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    for name in ("alt", "pub"):
        declare_scope(world, repo, name, scope_store(world, name, {("rul", "RUL"): {1: "One", 2: "Two", 3: "Third"}}))
    fetch_scopes(world, repo)
    out = printed(world, repo, agent("read RUL-3"), session(world, repo).path)
    [line] = note_of(out).split("\n")[1:]
    assert line == f"- RUL-3, one of {foreign('alt', 'RUL-3')}, {foreign('pub', 'RUL-3')}", out
    earlier = session(world, repo, "after")
    earlier.said(agent("read RUL-3"))
    earlier.note(note_of(out))
    assert given(world, repo, agent("read RUL-3"), earlier.path) == []


def test_a_typed_message_gets_again_what_an_earlier_note_gave(world):
    # refs: AC-draft-dfc1fc-4
    """Green control: a build that withholds for every source fails here."""
    repo = message_repo(world)
    assert given(world, repo, "read DEC-1", noting(world, repo).path) == [ONE]


# -- which notes count ---------------------------------------------------------------------------------------------

def summarized(transcript: Transcript) -> None:
    transcript.said("This session is being continued.", isCompactSummary=True)


def detached(transcript: Transcript) -> None:
    transcript.row("system", parent=None, subtype="compact_boundary", content="Conversation compacted")


@pytest.mark.parametrize("sign", [summarized, detached], ids=["its summary alone", "a row with no parent alone"])
def test_a_compaction_makes_a_given_pointer_new_again_by_either_sign(world, sign):
    # refs: AC-draft-dfc1fc-4
    """Each run is compared with the same rows without the sign, which withhold `DEC-1`."""
    repo = message_repo(world)
    message = agent("read DEC-1 and DEC-2")
    earlier = noting(world, repo)
    earlier.said("go on")
    earlier.ended()
    assert given(world, repo, message, earlier.path) == [TWO], "without the sign"
    sign(earlier)
    earlier.answered("going on")
    earlier.ended()
    assert given(world, repo, message, earlier.path) == [ONE, TWO], "with the sign"
    earlier.said("read DEC-2")
    earlier.note(noted(world, repo, "read DEC-2"))
    earlier.ended()
    assert given(world, repo, message, earlier.path) == [ONE], "a note after the compaction counts"


def test_a_note_on_a_branch_the_user_rewound_does_not_count(world):
    # refs: AC-draft-dfc1fc-4
    """The kept branch holds a note of `DEC-2`, so an answer that reads no transcript fails too."""
    repo = message_repo(world)
    transcript = session(world, repo)
    transcript.said("read DEC-2")
    transcript.note(noted(world, repo, "read DEC-2"))
    fork = transcript.answered("read")
    transcript.said("read DEC-1")
    transcript.note(noted(world, repo, "read DEC-1"))
    transcript.answered("read too")
    transcript.said("another way", parent=fork)
    transcript.answered("another answer")
    transcript.ended()
    assert given(world, repo, agent("read DEC-1 and DEC-2"), transcript.path) == [ONE]


def test_a_note_counts_for_the_clone_its_row_leads_to(world):
    # refs: AC-draft-dfc1fc-4
    """The row of `DEC-1` leads to another clone that grants it too, the one of `DEC-2` to a folder of the clone asked."""
    repo, other = message_repo(world), message_repo(world, "other")
    transcript = session(world, repo)
    transcript.note(noted(world, other, "read DEC-1"), cwd=other)
    transcript.note(noted(world, repo, "read DEC-2"), cwd=repo / "docs")
    transcript.ended()
    assert given(world, repo, agent("read DEC-1 and DEC-2"), transcript.path) == [ONE]


def test_a_notes_text_quoted_elsewhere_does_not_count(world):
    # refs: AC-draft-dfc1fc-4
    """Beside the quotations, a true note of `DEC-2` counts."""
    repo = message_repo(world)
    note = noted(world, repo, "read DEC-1")
    transcript = session(world, repo)
    transcript.note(noted(world, repo, "read DEC-2"))
    transcript.said(note)
    transcript.said(f"look at this:\n{note}")
    transcript.answered(note)
    transcript.tool_result(note)
    transcript.note(f"Another hook quotes it:\n{note}")
    transcript.row("attachment", attachment={"type": "hook_additional_context", "content": [note], "toolUseID": "toolu_01",
                                             "hookName": "PostToolUse:Bash", "hookEvent": "PostToolUse"})
    transcript.ended()
    assert given(world, repo, agent("read DEC-1 and DEC-2"), transcript.path) == [ONE]


# -- a transcript that cannot be read whole ------------------------------------------------------------------------

@pytest.mark.parametrize("tail", ['{"parentUuid":"', '{"type":"user","message":{"content":"é'.encode()[:-1]],
                         ids=["in a field", "in a character"])
def test_a_transcript_whose_last_row_is_cut_is_read_from_the_rows_before_it(world, tail):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    earlier = noting(world, repo)
    with earlier.path.open("ab") as file:
        file.write(tail if isinstance(tail, bytes) else tail.encode())
    assert given(world, repo, agent("read DEC-1 and DEC-2"), earlier.path) == [TWO]


@pytest.mark.parametrize("state", ["absent", "unreadable", "empty", "unknown rows", "not JSON", "no path"])
def test_a_transcript_that_says_nothing_withholds_no_pointer(world, state):
    # refs: AC-draft-dfc1fc-4
    """`printed` asserts the exit code and the empty standard error. `DEC-90` keeps the unresolved line out, so the answer
    is an agent's one."""
    repo = message_repo(world)
    path = world.root / "transcripts" / "session.jsonl"
    path.parent.mkdir()
    if state == "unreadable":
        path.mkdir()
    elif state == "empty":
        path.write_bytes(b"")
    elif state == "unknown rows":
        write_lf(path, '{"v":2,"node":{"id":7}}\n[1,2]\n"text"\nnull\n{"uuid":7,"parentUuid":[],"attachment":"x"}\n'
                       '{"uuid":"a","parentUuid":"a","type":"attachment","attachment":{"type":'
                       '"hook_additional_context","content":7}}\n')
    elif state == "not JSON":
        path.write_bytes(b"\xff\xfe\x00 not a transcript\n" * 3)
    assert given(world, repo, agent("read DEC-1, DEC-2 and DEC-900"), None if state == "no path" else path) == [ONE, TWO]


# -- what leaves the door ------------------------------------------------------------------------------------------

def test_the_request_holds_the_item_lines_and_no_other_text_of_the_transcript_and_no_file_changes(world):
    # refs: AC-draft-dfc1fc-4
    """The earlier note, which the transcript holds twice, ends with its `not shown` line, which is no item's: each item
    line is sent once, that line is not, and what it leaves out is still new."""
    repo = message_repo(world)
    marker = "PLANTED-c0ffee-MARKER"
    env, log = recording(world, "privacy")
    transcript = session(world, repo)
    transcript.said(f"{marker} typed")
    transcript.tool_result(f"{marker} result")
    transcript.note(f"{marker} another hook's note")
    every = "read " + ", ".join(f"DEC-{n}" for n in range(1, 10))
    transcript.said(every)
    note = noted(world, repo, every)
    assert note.endswith("\n(+4 not shown)"), note
    transcript.note(note)
    transcript.note(note)
    transcript.answered(f"{marker} answered")
    transcript.loose("last-prompt", lastPrompt=f"{marker} last")
    given(world, repo, agent("read DEC-7"), transcript.path)
    before = kept(repo, transcript.path.parent)
    log.write_bytes(b"")
    out = printed(world, repo, agent("read DEC-1 and DEC-6"), transcript.path, env=env)
    sent = [text for said in recorded(log) if said["event"] == "http.client.send" for text in said["args"]]
    assert sent and marker not in "".join(sent), sent
    assert kept(repo, transcript.path.parent) == before
    bodies = [json.loads(text[text.index("{"):]) for text in sent if '"prompt"' in text or '"text"' in text]
    held = [body["given"] for body in bodies if "given" in body]
    assert held, f"no request holds `given`: {bodies}"
    assert isinstance(held[0], list) and sorted(held[0]) == sorted(note.split("\n")[1:6]), held
    assert note_of(out).split("\n")[1:] == ['- DEC-6 "Number 6"'], out


def test_the_request_holds_an_empty_list_when_no_note_gave_an_item_and_a_typed_one_no_list(world):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    env, log = recording(world, "nothing-given")
    transcript = session(world, repo)
    transcript.said("read the ledger")
    given(world, repo, agent("read DEC-7"), transcript.path)

    def sent(prompt: str) -> list[dict]:
        log.write_bytes(b"")
        assert note_of(printed(world, repo, prompt, transcript.path, env=env)).split("\n")[1:] == [ONE]
        texts = [text for said in recorded(log) if said["event"] == "http.client.send" for text in said["args"]]
        return [json.loads(text[text.index("{"):]) for text in texts if "read DEC-1" in text]

    typed, agents = sent("read DEC-1"), sent(agent("read DEC-1"))
    assert typed and not any("given" in body for body in typed), typed
    assert agents and all(body.get("given") == [] for body in agents), agents


# -- the room of a line that is not printed ------------------------------------------------------------------------

def test_the_unresolved_ids_of_an_agents_message_take_no_room_from_its_pointers(world):
    # refs: AC-draft-dfc1fc-4
    repo = message_repo(world)
    text = "read " + ", ".join(f"DEC-{n}" for n in (*range(1, 6), *range(901, 921)))
    transcript = session(world, repo)
    five = [f'- DEC-{n} "Number {n}"' for n in range(1, 6)]
    typed = given(world, repo, text)
    shown = [line for line in typed if line in five]
    assert len(shown) < 5 and f"(+{5 - len(shown)} not shown)" in typed, typed
    assert given(world, repo, agent(text), transcript.path) == five


def test_the_line_of_a_partial_answer_takes_no_room_from_an_agents_pointers(world):
    # refs: AC-draft-dfc1fc-4
    """`reading`: with 300 KiB of documents and no record of them, the engine's first answer is partial."""
    def line(n: int, title: str, successor: str) -> str:
        return f'- DEC-{n} "{title}" (retired; superseded by DEC-{n + 4} "{successor}")'

    room = 200 - len(line(1, "", ""))
    titles = {n: f"Number {n} ".ljust(room // 2 + (room % 2 and n < 5), "x") for n in range(1, 9)}
    lines = [line(n, titles[n], titles[n + 4]) for n in range(1, 5)]
    assert {len(text.encode("utf-8")) for text in lines} == {200}, lines
    files = {**entries("dec", "DEC", titles), "docs/dec/DEC-9.md": "# DEC-9 \u2014 Filler\n\n" + "filler " * 44_000 + "\n"}
    repo = local_repo_with(world, files, registries=configuration("room", ("dec", "DEC")), adopt=("docs/dec",))
    for n in range(1, 5):
        ok(world.tessr(repo, "retire", "--now", f"DEC-{n}", "--by", f"DEC-{n + 4}"), f"retire DEC-{n}")
    text = "read DEC-1, DEC-2, DEC-3 and DEC-4"
    transcript = session(world, repo)

    def first(prompt: str) -> list[str]:
        ok(world.tessr(repo, "system", "engine", "stop"), "stop the engine")
        shutil.rmtree(index_root(repo).parent)
        return given(world, repo, prompt, transcript.path)

    typed = first(text)
    assert typed[:4] == [*lines[:3], "(+1 not shown)"] and typed[4].startswith("- partial: "), typed
    assert first(agent(text)) == lines
