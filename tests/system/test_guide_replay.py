"""RUL-176 applied to the User guide: every chapter of `docs/user-guide/`, and of the User guide in depth,
`docs/user-guide-depth/`, replays against the build under test, as a person typing it from the top would: from an empty
folder, its hidden steps and its examples in page order, on one state, each example's commands exiting as stated, and
each command of Tessera's printing what its block shows, byte for byte once `<root>`, `<version>` and `<build>` are
written in place of their values and a Ledger value is held to its shape (tests/support/guide_replay.py). Under a
command of another tool, git or cat, the block shows nothing: that tool's wording is its own and changes with its
version, so the guide never holds it. An example the replay cannot run is marked so with its reason, never left out
silently. tests/system/test_guide_replay_tool.py proves the replay itself, on planted chapters."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.guide_replay import chapters, differences, replay, stated_schemas
from support.world import REPO

pytestmark = pytest.mark.reads_repository

CHAPTERS = chapters()
"""Every chapter of the guide."""
DEPTH = chapters(REPO / "docs/user-guide-depth")
"""Every chapter of the User guide in depth."""
EXAMPLES_IN_DEPTH = 100
"""Fewer examples than the guide in depth holds (111): a reading that finds fewer read the folder wrong."""
NO_TERMINAL = pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which a terminal example needs")


def marks(chapter) -> list:
    return [NO_TERMINAL] if any(example.terminal and not example.not_run for example in chapter.examples) else []


@pytest.mark.parametrize("chapter", [pytest.param(chapter, id=chapter.file, marks=marks(chapter))
                                     for chapter in CHAPTERS])
def test_ac440_each_chapter_replays_in_order(tmp_path: Path, chapter) -> None:
    found = differences(replay(chapter, tmp_path))
    assert found == [], "\n\n".join(found)


def test_every_command_block_of_the_guide_is_an_example_and_every_one_not_run_says_why() -> None:
    examples = [example for chapter in CHAPTERS for example in chapter.examples]
    assert len(examples) >= 60, len(examples)
    assert all(example.not_run.strip() for example in examples if example.not_run)
    assert [defect for chapter in CHAPTERS for defect in chapter.defects] == []


def test_ac440_every_block_holding_no_command_is_shown_by_a_command_or_says_why_it_is_not_run() -> None:
    """No chapter holds a block that quotes what Tessera printed or wrote with nothing holding it to a run: each
    takes a `shows` marker, replayed as an example is, or a `not run` marker and its reason, as
    `tools/guide_replay.py --unmarked` lists. The guide holds both kinds, so the reading that finds none unmarked
    does read them."""
    shown = [example for chapter in CHAPTERS for example in chapter.examples if example.marker >= 0]
    quotes = [quote for chapter in CHAPTERS for quote in chapter.quotes]
    assert shown and any(quote.not_run for quote in quotes), (len(shown), len(quotes))
    assert [f"{chapter.file}:{quote.start + 1}: {quote.first}" for chapter in CHAPTERS
            for quote in chapter.unmarked] == []


@pytest.mark.parametrize("chapter", [pytest.param(chapter, id=f"depth/{chapter.file}", marks=marks(chapter))
                                     for chapter in DEPTH])
def test_each_chapter_of_the_guide_in_depth_replays_in_order(tmp_path: Path, chapter) -> None:
    """The guide in depth is held as the guide is (AC-440's replay, its other folder): each chapter replays from an
    empty folder with no difference."""
    found = differences(replay(chapter, tmp_path))
    assert found == [], "\n\n".join(found)


def test_every_block_of_the_guide_in_depth_is_an_example_a_shown_block_or_says_why_it_is_not_run() -> None:
    """The guide in depth reads with no defect, every example not run says why, and no block holding no command is
    left unmarked, as `tools/guide_replay.py --directory docs/user-guide-depth --unmarked` lists. It holds examples,
    shown blocks and blocks not run, so the reading that finds none unmarked does read them."""
    examples = [example for chapter in DEPTH for example in chapter.examples]
    quotes = [quote for chapter in DEPTH for quote in chapter.quotes]
    assert len(DEPTH) >= 19 and len(examples) >= EXAMPLES_IN_DEPTH, (len(DEPTH), len(examples))
    assert any(example.marker >= 0 for example in examples) and any(quote.not_run for quote in quotes)
    assert all(example.not_run.strip() for example in examples if example.not_run)
    assert [defect for chapter in DEPTH for defect in chapter.defects] == []
    assert [f"{chapter.file}:{quote.start + 1}: {quote.first}" for chapter in DEPTH
            for quote in chapter.unmarked] == []


# -- AC-586: the guide names the schema this build reads by a placeholder ---------------------------------------------

PLACEHOLDER = "schema = <schema>"


def test_ac586_no_chapter_states_a_schema_number_of_its_own() -> None:
    """No chapter of either folder states the configuration's schema as a number, in any block or line, shown or hidden
    (`stated_schemas`); the guide writes it as `<schema>`, so the reading that finds none does read the lines a number
    would stand in."""
    stated = []
    for folder in (REPO / "docs/user-guide", REPO / "docs/user-guide-depth"):
        for path in sorted(folder.glob("[0-9][0-9][0-9]-*.md")):
            text = path.read_text("utf-8")
            held = text.split("\n")
            stated += [f"{folder.name}/{path.name}:{number}: {held[number - 1]}" for number in stated_schemas(text)]
    assert stated == [], f"{len(stated)} lines of the guide state a schema number:\n" + "\n".join(stated)
    assert any(PLACEHOLDER in path.read_text("utf-8") for path in (REPO / "docs/user-guide").glob("*.md")), \
        "no chapter writes the configuration's schema as <schema>"
