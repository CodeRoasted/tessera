"""The rule of `section_max_bytes` over drawn entries (AC-597, AC-598, ADR-21.2): what the build refuses is what
`support.owntext.refused`, the contract's judge, refuses, at each cap, for new entries and for old ones edited; and the
three laws the rule keeps: an old Entry nobody edited passes at any cap, a larger cap refuses nothing more, and a text
divided within the cap passes this cap. Every draw is seeded, and one check judges every note of a tree."""

from __future__ import annotations

import random

import pytest

from support.capped import count
from support.owntext import (declare, default, grandfathering, note, own_texts, read, refused, words, write_notes)

NOTES = 40
CAPS = (100, 130, 170, 230, 330)
STEMS = ("ash", "bay", "elm", "fir", "oak", "yew")
NAMES = ("Aim", "Bound", "Cost", "Why")
Part = tuple[str, list[str]]
"""A heading's line, empty for an opening text, and the lines under it."""


def drawn_lines(draw: random.Random) -> list[str]:
    return [words(draw.choice(STEMS), draw.randint(12, 40)) for _ in range(draw.randint(1, 6))]


def heading(draw: random.Random) -> str:
    return f"{'#' * draw.choice((2, 2, 3, 4))} {draw.choice(NAMES)}"


def sized(part: Part, size: int) -> Part:
    """`part` brought to `size` bytes by lines added under it, when it is shorter."""
    head, lines = part[0], list(part[1])
    while (short := size - count("\n".join([head, *lines]))) > 41:
        lines.append(words("sum", 30))
    if short > 1:
        lines.append("s" * (short - 1))
    return head, lines


def drawn_note(draw: random.Random, number: int) -> list[Part]:
    """A title, or no title one time in five, then three to six headings; one text in three brought to a cap or one byte
    past it, and one in four a copy of an earlier one."""
    title = f"# NOTE-{number} — Drawn" if draw.random() < 0.8 else ""
    parts: list[Part] = [(title, drawn_lines(draw))]
    for _ in range(draw.randint(3, 6)):
        if len(parts) > 1 and draw.random() < 0.25:
            parts.append((heading(draw), list(draw.choice(parts[1:])[1])))
        else:
            parts.append((heading(draw), drawn_lines(draw)))
        if draw.random() < 0.33:
            parts[-1] = sized(parts[-1], draw.choice(CAPS) + draw.randint(0, 1))
    return parts


def written(parts: list[Part], gap: str = "") -> str:
    """The note's text, `gap` between two parts."""
    return f"\n{gap}".join("\n".join([*([head] if head else []), *lines]) for head, lines in parts) + "\n"


def edit(draw: random.Random, parts: list[Part]) -> tuple[str, list[Part]]:
    """One edit of a part below the first, by name."""
    out = [(head, list(lines)) for head, lines in parts]
    at = draw.randrange(1, len(out))
    head, lines = out[at]
    line = draw.randrange(len(lines))
    act = draw.choice(("letter", "line-out", "lines-swapped", "blank-line", "retitled", "level", "heading-300",
                       "heading-301", "heading-out", "copy", "moved", "divided", "heading-under", "none"))
    if act == "letter":
        lines[line] = "q" + lines[line]
    elif act == "line-out" and len(lines) > 1:
        del lines[line]
    elif act == "lines-swapped":
        lines.reverse()
    elif act == "blank-line" and len(lines) > 1:
        lines.insert(max(line, 1), "")
    elif act == "retitled":
        out[at] = (head + " again", lines)
    elif act == "level":
        out[at] = ("#" + head, lines)
    elif act in ("heading-300", "heading-301"):
        out[at] = (head + "h" * (int(act[-3:]) - len(head)), lines)
    elif act == "heading-out":
        out[at - 1][1].extend(lines)
        del out[at]
    elif act == "copy":
        out.insert(draw.randint(1, len(out)), (heading(draw), list(lines)))
    elif act == "moved":
        out.insert(draw.randint(1, len(out) - 1), out.pop(at))
    elif act == "divided" and len(lines) > 1:
        cut = max(line, 1)
        out[at:at + 1] = [(head, lines[:cut]), ("### More", lines[cut:])]
    elif act == "heading-under":
        out[at:at + 1] = [(head, []), ("### New", lines)]
    return act, out


def divided(text: str, cap: int, old: str) -> str:
    """`text`, each own text the contract refuses divided under headings into parts within `cap`."""
    lines = text.split("\n")
    texts = own_texts(text)
    for line, _, _ in sorted(refused(text, cap, old), reverse=True):
        own = next(own for own in texts if own.line == line)
        parts: list[list[str]] = [["### Part"] if own.heading else []]
        for piece in own.under:
            if len(parts[-1]) and count("\n".join([*parts[-1], piece])) > cap:
                parts.append(["### Part"])
            parts[-1].append(piece)
        kept = [own.heading if count(own.heading) <= cap else "## Cut"] if own.heading else []
        lines[line - 1:line - 1 + bool(own.heading) + len(own.under)] = [*kept, *(piece for part in parts for piece in part)]
    return "\n".join(lines)


def drawn(seed: int) -> tuple[dict[int, str], dict[int, str], set[str]]:
    """The notes at P, the notes edited, one or two edits each, and the names of the edits made."""
    draw = random.Random(seed)
    old, new, acts = {}, {}, set()
    for number in range(1, NOTES + 1):
        parts = drawn_note(draw, number)
        gap = draw.choice(("", "\n"))
        old[number] = written(parts, gap)
        for _ in range(draw.randint(1, 2)):
            act, parts = edit(draw, parts) if all(lines for _, lines in parts) else ("none", parts)
            acts.add(act)
        new[number] = written(parts, gap)
    return old, new, acts


def expected(notes: dict[int, str], cap: int, old: dict[int, str] | None = None) -> dict[int, list[tuple[int, int, int]]]:
    found = {n: refused(text, cap, old[n] if old is not None else None) for n, text in notes.items()}
    return {n: places for n, places in found.items() if places}


@pytest.mark.parametrize("seed", [1, 2])
def test_ac598_an_old_entry_nobody_edited_passes_at_any_cap(world, seed):
    old, _, _ = drawn(seed)
    repo = grandfathering(world, old, 1)
    for cap in (1, 20, *CAPS):
        declare(world, repo, cap)
        assert read(default(world, repo), cap) == {}, f"section_max_bytes = {cap}"


@pytest.mark.parametrize("seed", [1, 2])
def test_ac597_new_entries_are_refused_at_each_own_text_over_the_cap(world, seed):
    _, new, _ = drawn(seed)
    repo = grandfathering(world, new, CAPS[0])
    for cap in CAPS:
        declare(world, repo, cap, enforce="all")
        want = expected(new, cap)
        assert read(default(world, repo), cap) == want, f"section_max_bytes = {cap}"
        assert 0 < len(want) < NOTES or cap in (CAPS[0], CAPS[-1]), "the draws hold refused and passing notes both"


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_ac598_edited_old_entries_are_refused_as_the_rule_says_and_a_larger_cap_refuses_nothing_more(world, seed):
    old, new, acts = drawn(seed)
    assert len(acts) >= 11, f"the draws make nearly every edit: {sorted(acts)}"
    repo = grandfathering(world, old, CAPS[0])
    write_notes(repo, new)
    before: set[int] | None = None
    for cap in CAPS:
        declare(world, repo, cap)
        found, want = read(default(world, repo), cap), expected(new, cap, old)
        assert found == want, f"section_max_bytes = {cap}: " + "\n".join(
            f"NOTE-{n}: {found.get(n)}, the rule {want.get(n)}\n--- at P\n{old[n]}--- now\n{new[n]}"
            for n in sorted({*found, *want}) if found.get(n) != want.get(n))
        excused = {n for n in new if expected({n: new[n]}, cap)} - set(want)
        assert want and excused or cap == CAPS[-1], "at each cap, some old texts are refused and some excused"
        assert before is None or set(found) <= before, f"{cap} refuses a note a smaller cap passed"
        before = set(found)


@pytest.mark.parametrize("cap", [100, 170])
def test_ac597_ac598_each_refused_text_divided_within_the_cap_passes_this_cap(world, cap):
    old, new, _ = drawn(4)
    repo = grandfathering(world, old, cap)
    write_notes(repo, new)
    world.commit_all(repo, "each note edited")
    was = read(default(world, repo), cap)
    assert was == expected(new, cap, old) and len(was) >= 5, was
    cut = {n: divided(new[n], cap, old[n]) for n in new}
    assert expected(cut, cap, old) == {} and all(cut[n] != new[n] for n in was)
    write_notes(repo, cut)
    world.commit_all(repo, "each refused text divided")
    assert read(default(world, repo), cap) == {}, note(1)
