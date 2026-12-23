"""AC-380 (ADR-22.2, RUL-167.3, RUL-167.9): the Prompt hint names each address-shaped span it cannot resolve, with what it
is, and never drops one.

An address-shaped span the four classes leave with no item is named on one line of the note, after the items, in
prompt order: `- not resolved here: <span> (<what it is>), …`. The notice adds `; not resolved: <span>, …` for the
spans of a declared prefix; a span of a prefix no Registry declares is named in the note alone, and when such spans are
all the hint has, the door prints the note with no `systemMessage`."""

from __future__ import annotations

import random
import re
from pathlib import Path

from support.hint import hook_answer, hook_printed
from support.released import released_twice
from support.world import write_lf
from tessr.foundation import notes
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "unresolved"

[registries.dn]
prefix = "DN"
title = "Design notes"
counter_start = 1
cite_policy = "strict"

[registries.dn.storage]
kind = "directory"
path = "docs/dn"
file_name = "{PREFIX}-{n:03}.md"
"""
PROMPT = "read DN-2, DN-1, DN-50, DN-003 and CR-5"
"""AC-380's prompt less `DN-5`: a released number is the reset's, which a Local mode fixture cannot make, so it is
judged on the reset's own world (`test_ac380_a_released_number_is_named_released`)."""
LINE = ("- not resolved here: DN-1 (removed by {c12}), DN-50 (never granted in dn, counter 41), CR-5 (no registry here "
        "has the prefix CR)")


def fixture(world) -> tuple[Path, str]:
    """AC-380's fixture in Local mode: `dn` grants DN-2 `Second`, DN-3 `Third` and DN-41, so its counter stands at 41,
    and its Ledger's creation records DN-1 removed by a commit `<c>`; no Registry has the prefix CR. Returns the
    repository and `<c>`."""
    repo = world.repo("unresolved")
    (repo / "docs/dn").mkdir(parents=True)
    for n, title in ((1, "First"), (2, "Second"), (3, "Third"), (41, "Forty-first")):
        write_lf(repo / f"docs/dn/DN-{n:03d}.md", f"# DN-{n} — {title}\n\nBody.\n")
    world.commit_all(repo, "notes")
    world.git(repo, "rm", "-q", "docs/dn/DN-001.md")
    removing = world.commit_all(repo, "remove DN-1")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "declare dn")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    return repo, removing


def hinted(world, repo: Path, text: str) -> dict:
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=text.encode("utf-8"))
    assert result.code == 0 and result.err == "", result.out + result.err
    return result.json()


def note(world, repo: Path, text: str) -> list[str]:
    result = world.tessr(repo, "system", "hint", "-", stdin=text.encode("utf-8"))
    assert result.code == 0 and result.err == "", result.out + result.err
    return result.out.splitlines()


def test_ac380_the_note_names_each_unresolved_span_with_what_it_is(world):
    repo, removing = fixture(world)
    lines = note(world, repo, PROMPT)
    assert lines[1:] == ['- DN-2 "Second"', '- DN-3 "Third" (did you mean, for "DN-003")',
                         LINE.format(c12=removing[:12])], lines
    items = hinted(world, repo, PROMPT)["items"]
    assert [(item["address"], item["class"]) for item in items] == [
        ("DN-2", "address"), ("DN-3", "near"), ("DN-1", "unresolved"), ("DN-50", "unresolved"),
        ("CR-5", "unresolved")], items
    assert [item["why"] for item in items if item["class"] == "unresolved"] == [
        f"removed by {removing[:12]}", "never granted in dn, counter 41", "no registry here has the prefix CR"], items


def test_adr30_2_6_every_unresolved_item_of_a_clone_carries_highest_and_every_item_its_entry(world):
    """ADR-30.2.6 and ADR-12.2, in a clone as over an import: each `unresolved` item names no Entry and carries
    `highest`, the last Address `list` gives of the Registry of its prefix, `null` for a prefix no Registry has; any
    other item names the Entry of its node."""
    repo, _ = fixture(world)
    items = hinted(world, repo, PROMPT)["items"]
    assert [(item["address"], item["class"], item["entry"], item.get("highest", "absent")) for item in items] == [
        ("DN-2", "address", "DN-2", "absent"), ("DN-3", "near", "DN-3", "absent"),
        ("DN-1", "unresolved", None, "DN-41"), ("DN-50", "unresolved", None, "DN-41"),
        ("CR-5", "unresolved", None, None)], items


def test_ac380_the_hook_holds_the_line_and_the_notice_names_the_declared_spans(world):
    repo, removing = fixture(world)
    answer = hook_answer(world, repo, PROMPT)
    assert LINE.format(c12=removing[:12]) in answer["hookSpecificOutput"]["additionalContext"].splitlines(), answer
    assert answer["systemMessage"].endswith("; not resolved: DN-1, DN-50"), answer


def test_ac380_undeclared_spans_alone_print_the_note_and_no_system_message(world):
    repo, _ = fixture(world)
    answer = hook_answer(world, repo, "use CR-5 and UTF-8")
    assert "- not resolved here: CR-5 (no registry here has the prefix CR), UTF-8 (no registry here has the prefix " \
           "UTF)" in answer["hookSpecificOutput"]["additionalContext"].splitlines(), answer
    assert "systemMessage" not in answer, answer


def test_ac380_a_prompt_with_no_address_shaped_span_prints_nothing(world):
    repo, _ = fixture(world)
    assert hook_printed(world, repo, "nothing to see here") == ""
    assert note(world, repo, "nothing to see here") == []


def test_ac380_sixty_unresolved_spans_are_cut_within_the_bound(world):
    repo, _ = fixture(world)
    prompt = " ".join(f"DN-{n}" for n in range(100, 160))
    lines = note(world, repo, prompt)
    text = "\n".join(lines)
    assert len(text.encode("utf-8")) <= 1024, len(text.encode("utf-8"))
    assert re.search(r" \(\+\d+ more\)$", lines[-1]), lines[-1]
    assert lines[-1].startswith("- not resolved here: DN-100 (never granted in dn, counter 41), "), lines[-1]


def test_ac380_the_unresolved_line_leaves_room_for_the_items_it_crowds_out():
    """Sixty unresolved spans beside one item: the item gives way, and the note, its `(+1 not shown)` line included,
    holds within `MAX_BYTES`, the unresolved line cut to fit beside the header and that line."""
    item = {"address": "DN-41", "title": "Forty-first", "class": notes.NEAR, "span": "DN-141",
            "why": 'did you mean, for "DN-141"'}
    unresolved = [{"address": f"DN-{n}", "title": None, "class": notes.UNRESOLVED, "span": f"DN-{n}",
                   "why": "never granted in dn, counter 41"} for n in range(100, 160)]
    shown, not_shown = notes.fitted([item], unresolved)
    text = notes.note([*shown, *unresolved], not_shown)
    lines = text.split("\n")
    assert (shown, not_shown) == ([], 1), (shown, not_shown)
    assert lines[1] == "(+1 not shown)", lines
    assert len(text.encode("utf-8")) <= notes.MAX_BYTES, len(text.encode("utf-8"))
    assert re.search(r" \(\+\d+ more\)$", lines[-1]), lines[-1]


def test_ac380_a_released_number_is_named_released(world):
    """A released number on the reset's own world (`support.released`): `released`."""
    _, clone, _, _, _ = released_twice(world)
    lines = note(world, clone, "is DEC-2 still ours?")
    assert lines[-1] == "- not resolved here: DEC-2 (released)", lines


def test_ac380_a_span_in_a_former_prefix_is_read_through_its_rewrite(world):
    """With `dn`'s prefix changed to NOTE in a commit of its own, landed and converged: `DN-2` reads as its near item
    `NOTE-2`, and `DN-1` is named with what its rewrite is; a former prefix counts as declared for the notice."""
    repo, removing = fixture(world)
    world.write_config(repo, REGISTRIES.replace('prefix = "DN"', 'prefix = "NOTE"'), remote="")
    world.commit_all(repo, "rename the prefix")
    assert world.tessr(repo, "setup", "converge").code == 0
    lines = note(world, repo, "read DN-2 and DN-1")
    assert lines[1:] == ['- NOTE-2 "Second" (did you mean, for "DN-2")',
                         f"- not resolved here: DN-1 (reads as NOTE-1, removed by {removing[:12]})"], lines
    answer = hook_answer(world, repo, "read DN-2 and DN-1")
    assert answer["systemMessage"].endswith("; not resolved: DN-1"), answer


def test_ac380_the_unresolved_line_names_every_span_that_fits_and_counts_the_rest():
    """For 1 to 30 spans of 1 to 300 characters, ASCII or not, then for one span of each length around the room, the
    line is the longest that keeps the note within `MAX_BYTES` among those that name the first 0, 1, 2… of them."""
    rng, cut = random.Random(380), 0
    drawn = [[(rng.choice("Dé") * rng.choice([1, 8, 40, 300]), rng.choice(["released", "é" * rng.randint(1, 60)]))
              for _ in range(rng.randint(1, 30))] for _ in range(300)]
    for named in [*drawn, *([("D" * length, "released")] for length in range(700, notes.MAX_BYTES))]:
        printed = notes.note([{"address": span, "title": None, "class": notes.UNRESOLVED, "span": span, "why": why}
                              for span, why in named], 0).split("\n")
        room = notes.MAX_BYTES - len(printed[0].encode("utf-8")) - 1
        fitting = []
        for kept in range(len(named) + 1):
            line = " ".join(["- not resolved here:", *([", ".join(f"{span} ({why})" for span, why in named[:kept])]
                                                       if kept else []),
                             *([f"(+{len(named) - kept} more)"] if kept < len(named) else [])])
            if len(line.encode("utf-8")) <= room:
                fitting.append(line)
        assert printed[1:] == [fitting[-1]], named
        cut += printed[1].endswith(" more)")
    assert 0 < cut < 300 + notes.MAX_BYTES - 700, cut
