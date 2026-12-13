"""ADR-22.2.4: a partial answer's line and part take their room within the note's and the notice's bounds, as the line
naming the unresolved spans does: the items and the labels give way to them (`notes.fitted`, `notes.notice`)."""

from __future__ import annotations

from tessr.foundation import notes


def item(number: int, title: str) -> dict:
    return {"address": f"DEC-{number}", "title": title, "class": "address", "span": f"DEC-{number}", "why": None}


def test_the_partial_line_takes_its_room_in_the_note_first():
    """Five items whose note holds just under 1 024 bytes are all shown in a whole answer; with the `reading` line
    beside them the note would pass the bound, so the last item gives way and is counted as not shown."""
    title = "t" * 150
    items = [item(number, title) for number in range(1, 6)]
    whole = notes.note(items, 0)
    assert len(whole.encode("utf-8")) <= notes.MAX_BYTES < len(notes.note(items, 0, None, notes.READING).encode("utf-8"))
    assert notes.fitted(items) == (items, 0)
    shown, not_shown = notes.fitted(items, partial=notes.READING)
    assert (shown, not_shown) == (items[:4], 1), (len(shown), not_shown)
    assert len(notes.note(shown, not_shown, None, notes.READING).encode("utf-8")) <= notes.MAX_BYTES


def test_the_partial_part_takes_its_room_in_the_notice_first():
    """Two matches whose labels fit the notice's 96 bytes together are both shown in a whole answer; with the
    `reading` part beside them the line would pass the bound, so the second label gives way and its match is counted
    only."""
    label = "x" * 20
    items = [item(1, label), item(2, label)]
    whole = notes.notice(items)
    assert whole == f'tessr: 2 relevant: DEC-1 "{label}"; DEC-2 "{label}"', whole
    partial = notes.notice(items, notes.READING)
    assert len(partial.encode("utf-8")) <= notes.NOTICE_BYTES, partial
    assert partial == f'tessr: 2 relevant: DEC-1 "{label}" (+1 more); partial, still reading', partial
