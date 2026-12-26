"""A title that a stranger wrote stands in a `next:` only where it is plain (ADR-draft-32c1f8-13.2.10): the words that name it
otherwise, where it then stands, and that no title changes a command that Tessera prints."""

from __future__ import annotations

import random

import pytest

from support.rewritten import CITING, DEC_1, KEEP, NOTES, SOME_STAGED, choice, either, every, left, listing, moved
from support.strangers import (FOUND, Bench, findings, is_plain, meant, meant_now, one_choice, quoted, shown,
                               unprinted)

PLAIN = ["A" * 80, "It's A & B (C/D), E:F - G_h?", "Été 2026, l'œuvre", "عنوان ٣", "ที่นี่มีน้ำ", "हिन्दी में खोज", "שָׁלוֹם עוֹלָם", "サーバーの人々",
         "e\u0301\u0302\u0323 with three marks"]
"""Honest titles, those of other scripts among them, which stay in their `next:`."""
NOT_PLAIN = {
    "81-code-points": "A" * 81, **{f"ascii-{ord(mark):02x}": f"One{mark}two" for mark in '!"#$%*+;<=>@[\\]^`{|}~'},
    "two-single-quotes": "One'' two", "and": "One && two", "colon-space": "One: two", "colon-last": "One two:",
    "typographic-quote": "One\u201d two", "modifier-quote": "One\u02ba two", "modifier-colon": "One\u02d0 two", "mark-alone": "One \u0301two",
    "mark-after-a-digit": "One 1\u0301", "four-marks": "e\u0301\u0302\u0323\u0304 two", "blank-letter": "One\u3164two",
    "blank-jamo": "One \u115f\u1160", "selector": "One\ufe0f two", "joining-mark": "One:\u034f two",
    "modifier-letter": "One\u10fc two",
    "full-width-semicolon": "One\uff1b two", "full-width-dollar": "One\uff04two", "full-width-quote": "One\uff02 two",
    "no-break-space": "One\u00a0two", "wide-space": "One\u3000two", "emoji": "One \U0001f600", "escape": "A\x1b[1mb",
    "bell": "A\x07b", "c1-control": "A\u009bb", "line-separator": "A\u2028b",
    "paragraph-separator": "A\u2029b", "joiner": "A\u200db", "direction": "A\u202eb"}
PRINTED_AS_IT_IS = ("no-break-space", "emoji")


def citing(count: int) -> dict[str, str]:
    """`notes.md`, whose line k cites item k."""
    return {NOTES: "".join(f"Line {number} is DEC-1.{number}.\n" for number in range(1, count + 1))}


def beside(finding: str) -> str:
    """What `found` holds after the Address."""
    return FOUND.search(finding).group(1).partition("; ")[2]


# -- each title, in the two places ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("titles", [PLAIN, list(NOT_PLAIN.values())], ids=["plain", "not-plain"])
def test_each_of_many_titles_stands_in_its_next_only_where_it_is_plain(world, titles):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    bench = Bench(world)
    old = bench.squashed([*titles, "Last."], notes=citing(len(titles) + 1))
    told = findings(shown(bench.tessr("check", "--tree", "staged", code=1)), "E-CITE-STALE")
    assert len(told) == len(titles) + 1
    for name in PRINTED_AS_IT_IS if titles != PLAIN else ():
        assert any(f'cites "{NOT_PLAIN[name]}"' in finding for finding, _ in told), name
    wrong = []
    for number, ((finding, step), new, was) in enumerate(zip(told, ["New.", *titles], [*titles, "Last."]), start=1):
        plain = new in (*PLAIN, "New.")
        now = f'"{new}" now' if plain else "what it cites now"
        wanted = (f"  next: to repair all {len(told)} lines: tessr fix; to keep all {len(told)} as written, DEC-1.{number} "
                  f"being {now}: {KEEP}")
        ending = "" if plain else f"DEC-1.{number} cites {quoted(new)} now"
        opened = f"DEC-1.{number} cites {quoted(was)}, which your squash of {old[:12]} moves "
        wrong += [(step, wanted)] * (step != wanted) + [(finding, ending)] * (beside(finding) != ending)
        wrong += [(finding, opened)] * (opened not in finding)
    assert not wrong, f"{len(wrong)}: {wrong[:4]!r}"


@pytest.mark.parametrize("which", ["old", "new"])
def test_in_the_choice_of_one_line_each_half_names_its_title_or_what_the_address_cites(world, which):
    # refs: AC-draft-b5b3dd-1, AC-642, ADR-draft-32c1f8-13.2.10
    bench, wrong = Bench(world), {}
    for name, title in {"plain": PLAIN[1], **{name: NOT_PLAIN[name] for name in ("ascii-22", "ascii-3b", "escape")}}.items():
        old = bench.squashed(*((title, "Beta."),) if which == "old" else (), **{"new": title} if which == "new" else {})
        said = shown(bench.tessr("check", "--tree", "staged", code=1))
        word = title if name == "plain" else None
        steps = one_choice(word) if which == "old" else one_choice(new=word)
        ending = "" if which == "old" or word else f"; DEC-1.1 cites {quoted(title)} now"
        first = moved("squash", old, title="Alpha." if which == "new" else quoted(title)[1:-1]).removesuffix(".") + ending + "."
        if said[:2] != [first, steps]:
            wrong[name] = (said[:2], [first, steps])
    assert not wrong, wrong


def test_the_title_of_the_criterion_is_written_with_its_marks_escaped(world):
    # refs: AC-draft-b5b3dd-1
    bench = Bench(world)
    bench.squashed(new='Say "go" \\ now')
    finding, _ = shown(bench.tessr("check", "--tree", "staged", code=1))[:2]
    assert finding.endswith('; DEC-1.1 cites "Say \\"go\\" \\\\ now" now.'), finding


# -- by each hook ------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["ascii-3b", "escape", None])
def test_the_hooks_of_a_squash_and_of_its_commit_say_the_same(world, name):
    # refs: AC-draft-b5b3dd-1, AC-642, ADR-draft-32c1f8-13.2.10
    bench, title = Bench(world), NOT_PLAIN.get(name, "New.")
    bench.forked(new=title)
    bench.git("switch", "-q", "main")
    wanted = one_choice(new=title if name is None else None)
    for output in (bench.git("merge", "-q", "--squash", "topic"), bench.git("commit", "--no-edit", code=1)):
        assert shown(output)[1] == wanted, output
        assert not unprinted(output), output


@pytest.mark.parametrize("name", ["ascii-22", "direction", None])
def test_after_a_rebase_each_half_reads_so(world, name):
    # refs: AC-draft-b5b3dd-1, AC-641, ADR-draft-32c1f8-13.2.10
    bench, title = Bench(world), NOT_PLAIN.get(name, "New.")
    old = bench.forked(new=title)
    output = bench.git("rebase", "-q", "main")
    lines = shown(output)
    word = title if name is None else None
    assert lines[1] == one_choice(new=word, repair=f"tessr fix --was {old[:12]}", keep="nothing to do"), lines
    assert beside(lines[0]) == ("" if word else f"DEC-1.1 cites {quoted(title)} now"), lines
    assert not unprinted(output) and quoted(title)[1:-1] in output.decode("utf-8"), output


@pytest.mark.parametrize("name", ["ascii-60", "c1-control", None])
@pytest.mark.parametrize("which", ["old", "new"])
def test_after_a_reset_the_notice_holds_both_titles_and_its_next_the_plain_one(world, which, name):
    # refs: AC-draft-b5b3dd-1, AC-642, ADR-draft-32c1f8-13.2.10
    bench, title = Bench(world), NOT_PLAIN.get(name, "Other.")
    old_title, new_title = (title, "New.") if which == "old" else ("Alpha.", title)
    bench.git("switch", "-q", "-c", "topic")
    bench.commit({DEC_1: listing(old_title, "Beta.")})
    old = bench.commit({NOTES: CITING})
    bench.git("reset", "-q", "--soft", "HEAD~")
    bench.write(DEC_1, listing(new_title, old_title, "Beta."))
    bench.git("add", "-A")
    output = bench.git("commit", "-m", "again")
    notice, step = shown(output)[:2]
    assert notice == left(old, meaning=quoted(old_title)[1:-1], now=quoted(new_title)[1:-1])
    halves = [None if name and which == "old" else old_title, None if name and which == "new" else new_title]
    assert step == f"  next: {meant(halves[0])}write DEC-1.2; {meant_now(halves[1])}nothing to do"
    assert not unprinted(output), output


# -- today's words, kept ---------------------------------------------------------------------------------------------------------------

def test_the_words_for_plain_titles_are_those_of_the_criteria_before(world):
    # refs: AC-draft-b5b3dd-1, AC-640, AC-641, AC-642
    """The writers of this module's words and those of the older criteria agree."""
    assert one_choice() == either(None) and choice() == f'  next: {meant("Alpha.")}write DEC-1.2; {meant_now("New.")}nothing to do'
    bench = Bench(world)
    old = bench.squashed(notes={NOTES: "- DEC-1.1\n- DEC-1.2\n"})
    lines = shown(bench.tessr("check", "--tree", "staged", code=1))
    assert lines[:4] == [moved("squash", old, "notes.md:1:3"), every(None, "DEC-1.1", "New."),
                         moved("squash", old, "notes.md:2:3", "DEC-1.2", "Beta.", "DEC-1.3"), every(None, "DEC-1.2", "Alpha.")]
    assert lines[4:5] == [SOME_STAGED]


# -- any title ---------------------------------------------------------------------------------------------------------------------------

PIECES = ['"', "\\", "`", "$(", ")", "$HOME", ";", "; ", "&&", " && ", "||", " | ", ": ", '": ', "' ", "'", "#", " # ", ">owned", "<",
          "tessr fix", "mv a b", 'if you meant "', "\x1b[2J", "\x07", "\u009b", "\u2028", "\u202e", "\u200b", "\u00a0", "\u201c", "\uff1b", "\u3164", "\ufe0f", "\u0301" * 4,
          "é", "日", "!", "!!", "%s", "~", "*", "?", "=", "\\n", "\\\""]
MARK = "Zqx"
"""What every random title holds, so that no word of it goes unseen."""


def test_no_word_of_a_random_title_stands_outside_a_quoted_title_or_changes_a_command(world):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    draw = random.Random("titles of a stranger")
    titles = [f"{MARK}{number}{''.join(draw.choices(PIECES, k=draw.randint(1, 5)))}{MARK}" for number in range(120)]
    bench = Bench(world)
    bench.squashed([*titles, "Last."], notes=citing(len(titles) + 1))
    output = bench.tessr("check", "--tree", "staged", code=1)
    told = findings(shown(output), "E-CITE-STALE")
    assert len(told) == len(titles) + 1 and not unprinted(output), unprinted(output)
    wrong = []
    for number, ((finding, step), new) in enumerate(zip(told, ["New.", *titles]), start=1):
        opening, _, rest = step.partition(f"DEC-1.{number} being ")
        named = MARK in rest
        if (new != "New." and (named is not is_plain(new)
                               or not named and f"DEC-1.{number} cites {quoted(new)} now" != beside(finding))
                or MARK in opening or rest != (f'"{new}" now: {KEEP}' if named or new == "New." else f"what it cites now: {KEEP}")):
            wrong.append((new, step))
    assert not wrong, f"{len(wrong)} of {len(titles)}: {wrong[:3]!r}"
    commands = {step.partition(": tessr fix; ")[2].rpartition(" now: ")[2] for _, step in told}
    assert commands == {KEEP}
