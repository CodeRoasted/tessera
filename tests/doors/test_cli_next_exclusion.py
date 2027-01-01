"""Every line that offers to exclude a file, followed by its words alone, ends its question (AC-draft-9b013e-1,
ADR-26.2.24.7): a check that refuses or tells, an adoption that refuses, an adoption that leaves a file aside, a start of a
Ledger that two files of one number stop, and a commit that changes the schema. The words themselves, on every way to write
the table, are `tests/config/test_config_unnumbered.py`'s."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import NamedTuple

import pytest

from support.following import excluded
from support.pull_request import CONFIG, Branch
from support.upgrade import RELEASED, at_schema
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""schema = {SCHEMA_VERSION}

[project]
name = "numbers"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{{n:03}}-{{title}}.md"
"""
LISTING = 'path = "docs/dec"\nexclude = ["old.md"]\n'
NAMED = REGISTRIES.replace("{n:03}-{title}.md", "dec-{n:03}-{title}.md") + 'candidates = "named"\n'
ENTRY, TEXT = "docs/dec/001-one.md", "# A page\n\nIts own.\n"
OFFER = re.compile(r"(?:no record(?: of dec)?|it is not|none is): ((?:add|take) .*? in \.tessera/registries\.toml)"
                   r"(?:, in the same commit)?(?=; |$)")
"""An exclusion where a line offers it, after the condition that says the file is no record."""


class Scene(NamedTuple):
    files: dict[str, str]
    """What the branch adds."""
    asked: Callable[[Branch], str]
    """What the command prints."""
    registries: str = REGISTRIES
    entry: str = ENTRY
    """The one Entry of `main`."""


def printed(*argv: str, code: int) -> Callable[[Branch], str]:
    """What the command `argv` prints, which exits `code`."""
    def run(work: Branch) -> str:
        done = work.world.tessr(work.repo, *argv)
        assert done.code == code, (argv, done.out + done.err)
        return done.out + done.err
    return run


def drafting(work: Branch) -> str:
    """What the adoption of the folder prints on a branch that drafts, where nothing is given."""
    work.run("draft", "start")
    return printed("adopt", "docs/dec", code=0)(work)


CHECK = printed("check", "--tree", "staged", code=1)
LATE, QUEUE, ZERO = "docs/dec/late.md", "docs/dec/DOC-004-queue.md", "docs/dec/000-zero.md"
OFF = "docs/dec/DEC-7-off.md"
SCENES = {
    "refused": Scene({LATE: TEXT}, CHECK),
    "two-refused": Scene({LATE: TEXT, "docs/dec/notes/b.md": TEXT}, CHECK),
    "a-number-not-read": Scene({QUEUE: TEXT}, CHECK),
    "left-aside-by-the-folder": Scene({QUEUE: TEXT}, printed("adopt", "docs/dec", "--plan", code=0)),
    "left-aside-in-a-draft": Scene({QUEUE: TEXT}, drafting),
    "zero": Scene({ZERO: TEXT}, CHECK),
    "zero-adopted": Scene({ZERO: TEXT}, printed("adopt", ZERO, "--plan", code=1)),
    "zero-drafted": Scene({ZERO: TEXT}, printed("adopt", "--provisional", ZERO, code=1)),
    "off-the-template": Scene({OFF: TEXT}, CHECK, registries=NAMED, entry="docs/dec/dec-001-one.md"),
}


def exclusions(said: str) -> list[str]:
    """Each exclusion that `said` offers, in its order."""
    return [offer for line in said.splitlines() if line.lstrip().startswith("next: ") for offer in OFFER.findall(line)]


def followed(work: Branch, said: str) -> None:
    """The one exclusion that `said` offers, done by its words and staged."""
    found = exclusions(said)
    assert len(found) == 1, f"{len(found)} exclusions are offered:\n{said}"
    write_lf(work.repo / CONFIG, excluded(work.config(), found[0]))
    work.git("add", "-A")


def ended(work: Branch) -> None:
    """Nothing is refused or told any more, and the hook takes the commit."""
    done = work.check()
    assert (done.code, done.errors, done.answer.get("unregistered", [])) == (0, [], []), f"{work.config()}\n{done.said}"
    code, said = work.commit()
    assert code == 0, said


@pytest.mark.parametrize("listed", ["no-list", "on-main", "on-the-branch"])
@pytest.mark.parametrize("scene", SCENES.values(), ids=SCENES)
def test_the_exclusion_that_a_line_offers_ends_its_question(world, scene, listed):
    # refs: AC-draft-9b013e-1, AC-672, AC-515, AC-465, ADR-26.2.24.7
    """`listed` is where `exclude` holds another file already: the words say what the configuration to write holds."""
    listing = scene.registries.replace('path = "docs/dec"\n', LISTING)
    work = Branch(world, listing if listed == "on-main" else scene.registries, {scene.entry: TEXT})
    if listed == "on-the-branch":
        work.configure(listing)
        assert work.commit()[0] == 0
    work.put(scene.files)
    followed(work, scene.asked(work))
    ended(work)


def test_the_exclusion_of_a_file_told_ends_the_notice_and_the_start_of_init(world):
    # refs: AC-draft-9b013e-1, AC-672
    """The three commands that tell of a file which `main` holds say the same words."""
    work = Branch(world, REGISTRIES, {ENTRY: TEXT, QUEUE: TEXT})
    said = {exclusions(printed(*argv, code=0)(work))[0]
            for argv in (("check", "--tree", "staged"), ("adopt", "docs/dec", "--plan"), ("init",))}
    assert len(said) == 1, said
    followed(work, f"next: if it is no record: {said.pop()}")
    ended(work)


@pytest.mark.parametrize("at", [0, 1], ids=["the-first", "the-second"])
def test_each_exclusion_of_two_files_of_one_number_lets_the_ledger_start(world, at):
    # refs: AC-draft-9b013e-1, AC-347, AC-134
    """One route for each file, in the check of the commit that declares them, and in the start of the Ledger once that
    commit has landed."""
    text = REGISTRIES.replace("dec", "text").replace("DEC", "TXT")
    twins = {"docs/text/004-a.md": TEXT, "docs/text/004-b.md": TEXT}
    work = Branch(world, REGISTRIES, {ENTRY: TEXT})
    work.configure(REGISTRIES + text[text.index("\n[registries.text]"):]).put(twins)
    offered = exclusions(printed("check", "--tree", "staged", code=2)(work))
    assert len(offered) == 2, offered
    work.past_the_hook()
    work.land()
    assert exclusions(printed("setup", "converge", code=1)(work)) == offered
    work.branch()
    followed(work, f"next: if it is no record: {offered[at]}")
    work.past_the_hook()
    work.land()
    work.run("setup", "converge")
    done = work.check("default")
    assert (done.code, done.errors, done.answer.get("unregistered", [])) == (0, [], []), done.said


def test_the_exclusion_of_a_file_beside_an_unbound_entry_leaves_the_entry_alone_in_question(world):
    # refs: AC-draft-9b013e-1, AC-30
    work = Branch(world, REGISTRIES, {ENTRY: TEXT})
    work.put({ENTRY: None, LATE: "# Another\n\nNothing alike.\n"})
    followed(work, CHECK(work))
    assert [code for code, _ in work.check().errors] == ["E-ENTRY-UNBOUND"]
    work.git("checkout", "-q", "HEAD", "--", ENTRY)
    ended(work)


@pytest.mark.parametrize("beside", [False, True], ids=["the-file-alone", "the-bump-beside-it"])
@pytest.mark.parametrize("name", [LATE, QUEUE], ids=["no-number", "a-number-not-read"])
@pytest.mark.parametrize("schema", RELEASED)
def test_the_exclusion_of_a_file_that_a_schema_bump_brings_ends_its_question(world, schema, name, beside):
    # refs: AC-draft-9b013e-1, AC-614
    """The bump and the file in one commit; or the file on `main` already, told as the bump is made."""
    work = Branch(world, REGISTRIES, {ENTRY: TEXT})
    work.git("checkout", "-q", "main")
    write_lf(work.repo / CONFIG, at_schema(work.config(), schema))
    work.put({} if beside else {name: TEXT}).past_the_hook()
    work.git("push", "-q", "origin", "main")
    work.branch()
    write_lf(work.repo / CONFIG, at_schema(work.config(), SCHEMA_VERSION))
    work.put({name: TEXT})
    followed(work, printed("check", "--tree", "staged", code=1 if beside else 0)(work))
    ended(work)
