"""AC-495 (ADR-4.2): a file name Tessera renders from a title holds a `{title}` field of at most 60
characters, Unicode code points, cut between words; a heading's slug, a declared name's key, the Entry's title and a
`{title}` text carried over from an existing name stay whole.

The cut itself is proven on its boundaries (`title_field`), then through the CLI in a local-mode repository whose
Registry `adr` names its files `{PREFIX}-{n:03}-{title}.md`: a mint, two mints of one title, a draft given its number,
and a file already longer than the cap, kept through a mint, a check and a move."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.view import ok
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.config.template import TITLE_FIELD_CAP, title_field
from tessr.foundation.slug import slug

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "capped"{policy}

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{{PREFIX}}-{{n:03}}-{{title}}.md"
"""
LEDGER = "refs/tessera/alloc/adr"
CONSISTENCY = "The consistency review: a model reads a knowledge change against a packet the engine computes"
LONG_FIELD = "-".join(["the-registry-form-names-documents"] * 4) + "-x"
"""A title field of 137 characters, the length of ADR-35's in this repository, written before the cap."""


def registries(policy: str = "ascii") -> str:
    return REGISTRIES.format(policy="" if policy == "ascii" else f'\nslugs = "{policy}"')


# -- the cut -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("a" * 60, "a" * 60),
    ("a" * 58 + "-b", "a" * 58 + "-b"),
    ("a" * 60 + "-b", "a" * 60),
    ("a" * 58 + "-bb", "a" * 58),
    ("ab-" * 30, "-".join(["ab"] * 20)),
    ("a" * 70, "a" * 60),
    ("a" * 70 + "-b", "a" * 60),
    ("1" * 70 + "-b", "h" + "1" * 59),
    ("h" + "1" * 70, "h" + "1" * 59),
    ("1" * 60 + "-b", "h" + "1" * 59),
    ("12-" + "3" * 60, "h12"),
    ("12-34-" + "a" * 60, "12-34"),
], ids=["sixty-whole", "sixty-with-a-dash", "dash-at-61", "words-that-fit", "many-short-words",
        "one-long-word", "a-long-first-word", "digits-alone", "an-all-digit-slug", "sixty-digits-then-a-word",
        "a-digit-word-left-alone", "digit-words-joined-by-a-dash"])
def test_ac495_the_cut_keeps_the_leading_words_that_fit(text, expected):
    cut = title_field(text.strip("-"), "ascii")
    assert cut == expected, f"{text!r} ({len(text)}) cut to {cut!r} ({len(cut)}), expected {expected!r}"
    assert len(cut) <= TITLE_FIELD_CAP


def test_ac495_the_cut_counts_code_points_under_the_unicode_policy():
    text = slug("漢" * 70, "unicode")
    assert title_field(text, "unicode") == "漢" * 60
    digits = "٣" * 70
    assert title_field(slug(digits, "unicode"), "unicode") == "h" + "٣" * 59, "an Arabic-Indic digit is a digit"
    assert title_field("é" * 61, "unicode") == "é" * 60


# -- through the CLI ---------------------------------------------------------------------------------------------------

def capped_repo(world, policy: str = "ascii") -> Path:
    return local_repo_with(world, {}, registries(policy))


def minted(world, repo: Path, title: str) -> str:
    """`tessr mint adr "<title>"`: the path it wrote, checked as the criterion states every case."""
    result = ok(world.tessr(repo, "mint", "adr", title), f"mint {title!r}")
    entry, path = result.out.splitlines()[0].split("\t")[:2]
    number = int(entry.removeprefix("ADR-"))
    assert (repo / path).read_text("utf-8").splitlines()[0] == f"# {entry} — {title}", "the heading holds the title"
    rows = world.ledger_file(repo, LEDGER, "entries").splitlines()
    locator = next(row.split("\t")[2] for row in rows if row.split("\t")[0] == str(number))
    assert path == f"docs/adr/{locator}", f"the Ledger row's locator {locator!r} is not the path written {path!r}"
    world.commit_all(repo, f"{entry}")
    ok(world.tessr(repo, "check"), "check")
    ok(world.tessr(repo, "brief", entry), f"brief {entry}")
    return path


@pytest.mark.parametrize("policy, title, name", [
    ("ascii", "Sixty " + "x" * 54, "sixty-" + "x" * 54),
    ("ascii", CONSISTENCY, "the-consistency-review-a-model-reads-a-knowledge-change"),
    ("ascii", "Slug " + "y" * 55 + " and more", "slug-" + "y" * 55),
    ("ascii", "z" * 70 + " tail", "z" * 60),
    ("ascii", "7" * 70 + " tail", "h" + "7" * 59),
    ("unicode", "漢" * 70, "漢" * 60),
], ids=["exactly-sixty", "the-consistency-review", "dash-at-61", "seventy-letters", "seventy-digits", "seventy-cjk"])
def test_ac495_a_mint_writes_a_title_field_of_at_most_60_characters(world, policy, title, name):
    repo = capped_repo(world, policy)
    path = minted(world, repo, title)
    assert path == f"docs/adr/ADR-001-{name}.md", f"{path} ({len(Path(path).stem) - 8} characters of title)"


def test_ac495_two_mints_of_one_long_title_differ_by_their_number_alone(world):
    repo = capped_repo(world)
    first, second = minted(world, repo, CONSISTENCY), minted(world, repo, CONSISTENCY)
    field = "the-consistency-review-a-model-reads-a-knowledge-change.md"
    assert (first, second) == (f"docs/adr/ADR-001-{field}", f"docs/adr/ADR-002-{field}")


def test_ac495_a_draft_takes_the_cut_name_when_it_is_given_its_number(world):
    remote = world.seeded_remote(registries())
    clone = world.clone(remote, "drafting")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    world.git(clone, "checkout", "-q", "-b", "work")
    ok(world.tessr(clone, "draft", "start"), "draft start")
    drafted = ok(world.tessr(clone, "mint", "adr", CONSISTENCY), "mint, drafted").out.split("\t")
    world.commit_all(clone, "a draft")
    ok(world.tessr(clone, "draft", "stop"), "draft stop")
    name = "docs/adr/ADR-001-the-consistency-review-a-model-reads-a-knowledge-change.md"
    assert (clone / name).is_file(), f"the draft {drafted[0]} was not given the cut name {name}: " \
                                     f"{sorted(p.name for p in (clone / 'docs/adr').iterdir())}"
    assert (clone / name).read_text("utf-8").splitlines()[0] == f"# ADR-1 — {CONSISTENCY}"


def test_ac495_a_name_longer_than_the_cap_keeps_its_name_through_a_mint_a_check_and_a_move(world):
    existing = f"docs/adr/ADR-001-{LONG_FIELD}.md"
    assert len(LONG_FIELD) == 137
    # Git for Windows stages a path past 260 characters only with core.longpaths, as this world's repositories write.
    world.git(world.root, "config", "--global", "core.longpaths", "true")
    repo = world.repo("long")
    world.write_config(repo, registries(), remote="")
    (repo / existing).parent.mkdir(parents=True)
    write_lf(repo / existing, "# ADR-1 — The Registry form names documents\n\nBody.\n")
    world.commit_all(repo, "configuration and a name written before the cap")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    ok(world.tessr(repo, "adopt", "docs/adr"), "adopt")
    minted(world, repo, "After")
    assert (repo / existing).is_file(), "a mint renamed a file the cap would cut"
    ok(world.tessr(repo, "registry", "move", "adr", "--path", "docs/decisions", "--template",
                   "{PREFIX}-{n:04}-{title}.md"), "move to a template that keeps {title}")
    moved = f"docs/decisions/ADR-0001-{LONG_FIELD}.md"
    assert (repo / moved).is_file(), f"the move cut a title field it carried over: " \
                                     f"{sorted(p.name for p in (repo / 'docs/decisions').iterdir())}"


def test_ac495_a_headings_slug_longer_than_the_cap_stays_whole(world):
    """The cut is the file name's alone: a section whose heading's slug is longer than 60 keeps its whole Address."""
    heading = "A heading whose slug runs well past the sixty characters a file name's title holds"
    repo = capped_repo(world)
    path = minted(world, repo, "Sections")
    write_lf(repo / path, f"# ADR-1 — Sections\n\n## {heading}\n\nBody.\n")
    world.commit_all(repo, "a long heading")
    address = f"ADR-1.{slug(heading)}"
    assert len(slug(heading)) > TITLE_FIELD_CAP
    ok(world.tessr(repo, "resolve", address), f"resolve {address}")
