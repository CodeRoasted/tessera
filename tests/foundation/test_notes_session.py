"""The session's start at a folder above its clones (ADR-37.2.5, AC-554, AC-555): a clone's name cut at 64 bytes in
the note, at most 10 named, and the notice held to 96 bytes by cutting the one clone's name further."""

from __future__ import annotations

from tessr.foundation.notes import MAX_BYTES, NOTICE_BYTES, session_output

LONG = "w" * 200


def context(output: dict) -> str:
    return output["hookSpecificOutput"]["additionalContext"]


def test_one_clones_long_name_is_cut_in_the_note_at_64_bytes():
    note = context(session_output([LONG]))
    assert f" read the one below it, {'w' * 64}…, and every path" in note, note


def test_the_notice_is_cut_to_96_bytes_and_no_shorter():
    fits = session_output(["w" * 44])["systemMessage"]
    assert fits == f"tessr: reading the Tessera clone {'w' * 44}, below this folder" and \
        len(fits.encode("utf-8")) == NOTICE_BYTES, fits
    for name in ("w" * 45, LONG):
        cut = session_output([name])["systemMessage"]
        assert cut == f"tessr: reading the Tessera clone {'w' * 41}…, below this folder" and \
            len(cut.encode("utf-8")) == NOTICE_BYTES, cut


def test_several_long_names_each_cut_and_ten_named():
    names = [f"{number:02}{LONG}" for number in range(12)]
    note = context(session_output(names))
    shown = note.split(" lie below it: ", 1)[1].split(" (+", 1)[0].split(", ")
    assert shown == [f"{number:02}{'w' * 62}…" for number in range(10)] and "(+2 more)." in note, note
    assert len(note.encode("utf-8")) <= MAX_BYTES, len(note.encode("utf-8"))
    assert session_output(names[:10])["systemMessage"] == "tessr: 10 Tessera clones below this folder, none read here"
    assert " (+" not in context(session_output(names[:10]))
