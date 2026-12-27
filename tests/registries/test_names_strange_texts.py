"""The name of a file and a title, in what a change of names prints (ADR-5.2, ADR-26.2.24.14): the words of a `next:`
repeat one only where it is plain, and else say which is meant. The finding itself then names it, so that a person who
reads that finding alone knows it. The commands hold each name as one word of a shell."""

from __future__ import annotations

import shlex
from pathlib import Path

import pytest

from support import exchanged
from support.exchanged import Names, at, document, new_text, plan, relink
from support.rewritten import REGISTRIES
from support.strangers import quoted
from support.world import local_repo_with, write_lf

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"
PLAIN = {"docs/adr/old.md": "docs/adr/old.md", "docs/adr/two words.md": '"docs/adr/two words.md"',
         "docs/adr/замок.md": "docs/adr/замок.md"}
STRANGE = ["docs/adr/a; b.md", "docs/adr/a `b` c.md", "docs/adr/a\u00a0b.md"]
HOMES = [*PLAIN, *STRANGE]
IDS = ["word", "space", "script", "semicolon", "backtick", "no-break-space"]


def held_at(world, home: str) -> Names:
    """DEC-5 bound at `home`, DEC-6 at `other.md`."""
    return Names(world, texts={home: document(5), "other": document(6)})


def commands(line: str) -> list[list[str]]:
    """The words of each `git mv` and `tessr relink` of a choice, as a shell reads them."""
    return [shlex.split(part) for action in line.split("; if ") for part in action.split(": ", 1)[1].split(", then: ")
            if part.startswith(("git mv ", "tessr relink "))]


@pytest.mark.parametrize("home", HOMES, ids=IDS)
def test_the_file_an_entry_is_bound_to_is_named_in_the_choice_or_in_what_was_found(world, home):
    # refs: AC-28, AC-647, ADR-5.2, ADR-26.2.24.14
    names = held_at(world, home)
    names.holds({"third": names.text(home), home: new_text("Arrivals")})
    [error] = names.errors()
    shown = PLAIN.get(home, "the file that DEC-5 is bound to")
    assert error["next"] == (f"if it is DEC-5, moved: rename or delete {shown}, then: {relink(5, 'third')}; "
                             f"if it is a new document: {plan('third')}")
    assert error["found"].endswith(f"; DEC-5 is bound to {quoted(home)}") is (home in STRANGE), error


@pytest.mark.parametrize("home", HOMES, ids=IDS)
def test_the_files_that_exchanged_names_are_each_named_in_every_finding(world, home):
    # refs: AC-28, AC-647, ADR-5.2, ADR-26.2.24.14
    names = held_at(world, home)
    names.holds({home: document(6), "other": document(5)})
    found = {error["location"]: error for error in names.errors()}
    assert set(found) == {home, at("other")}
    for place, entry, to in ((home, "DEC-5", at("other")), (at("other"), "DEC-6", home)):
        error = found[place]
        files = " and ".join(PLAIN.get(path, path) for path in sorted((home, at("other")))) if home in PLAIN \
            else "the files that changed names"
        assert error["next"].endswith(f"; if each number is right where it stands: give {files} each a new title")
        assert commands(error["next"]) == [["tessr", "relink", entry, to]]
        assert f"stands at {to}" in error["message"], "with its place, both files are named"


@pytest.mark.parametrize("home", HOMES, ids=IDS)
def test_the_file_that_holds_another_text_is_the_one_every_finding_says_so_of(world, home):
    # refs: AC-28, AC-647, ADR-5.2, ADR-26.2.24.14
    """Beside `other.md`, where the finding of DEC-6 is: another document stands there too."""
    names = held_at(world, home)
    names.holds({"third": document(6), "other": document(5), home: new_text("Arrivals")})
    errors = names.errors()
    assert sorted(error["code"] for error in errors) == [UNBOUND, UNBOUND, UNREGISTERED]
    shown = PLAIN.get(home, "the file that holds another text")
    for error in errors:
        assert error["next"].startswith(f"if {shown} is a new document: ")
        assert commands(error["next"]) == [["git", "mv", home, "<a", "new", "name>"],
                                           ["git", "mv", at("other"), "<a", "new", "name>"]]
        if error["code"] == UNBOUND:
            assert f"({home} holds another text)" in error["message"], error
        assert error["found"].endswith(f"; {quoted(home)} holds another text") \
            is (error["code"] == UNREGISTERED and home in STRANGE), error


TITLED = REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')


@pytest.mark.parametrize("title", ["Cold store", "R&D (new)", 'Say "go" now', "One; two", "a\u202eb"],
                         ids=["words", "marks", "quotes", "semicolon", "right-to-left"])
def test_the_title_that_a_landed_entry_had_is_named_in_the_choice_or_in_what_was_found(world, title):
    # refs: AC-647, ADR-26.2.24.7, ADR-26.2.24.14
    """Another document states the number of an Entry whose file is gone."""
    repo = local_repo_with(world, {"docs/dec/DEC-1-first.md": f"# DEC-1 — {title}\n\nBody.\n"}, TITLED, adopt=("docs/dec",))
    (repo / "docs/dec/DEC-1-first.md").unlink()
    write_lf(repo / "docs/dec/DEC-1-other.md", "# DEC-1 — Quite new\n\nNo line of the other one is here.\n")
    world.git(repo, "add", "-A")
    answer = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    [error] = [error for error in answer["errors"] if error["code"] == UNREGISTERED]
    plain = title in ("Cold store", "R&D (new)")
    condition = f'if it is DEC-1, "{title}": ' if plain else "if it is DEC-1: "
    assert error["next"].startswith(f"{condition}tessr relink DEC-1 docs/dec/DEC-1-other.md; if it is a new document: ")
    assert error["found"].endswith(f"; DEC-1 was titled {quoted(title)}") is not plain, error


# -- how many files changed names --------------------------------------------------------------------------------------------

MOST_FILES = 20
"""The files of one round that a line names; past it, each finding names its own alone."""


def one_round(world, count: int) -> tuple[Path, list[str]]:
    """The staged repository of `count` documents, each at the name of the one before it; and their paths."""
    paths = [at(f"page{chr(97 + number // 26)}{chr(97 + number % 26)}") for number in range(count)]
    texts = [f"# Page {number}\n\nOnly {number} says this.\n" for number in range(count)]
    repo = local_repo_with(world, dict(zip(paths, texts)), exchanged.REGISTRIES, f"round-{count}", adopt=("docs/adr",))
    for path, text in zip(paths, [texts[-1], *texts[:-1]]):
        write_lf(repo / path, text)
    world.git(repo, "add", "-A")
    return repo, paths


@pytest.mark.parametrize("count", [MOST_FILES, MOST_FILES + 1])
def test_the_files_of_one_round_are_named_in_the_line_up_to_twenty(world, count):
    # refs: AC-647, ADR-5.2, ADR-26.2.24.14
    repo, paths = one_round(world, count)
    files = f"{', '.join(paths[:-1])} and {paths[-1]}" if count <= MOST_FILES else "the files that changed names"
    result = world.tessr(repo, "check", "--tree", "staged", "--json")
    errors = {error["location"]: error for error in result.json()["errors"]}
    assert (result.code, sorted(errors)) == (1, paths)
    for path, moved_to in zip(paths, [*paths[1:], paths[0]]):
        error = errors[path]
        entry = error["message"].split()[0]
        assert error["next"] == (f"if the files changed names: tessr relink {entry} {moved_to}; if each number is right where it "
                                 f"stands: give {files} each a new title")
        assert f"stands at {moved_to}" in error["message"], error
    assert len({error["message"].split()[0] for error in errors.values()}) == count
    shown = world.tessr(repo, "check", "--tree", "staged").err.splitlines()
    assert sorted(line.removeprefix("  next: ") for line in shown if line.startswith("  next: ")) == \
        sorted(error["next"] for error in errors.values())


def test_the_answer_of_a_round_grows_with_its_files_and_not_with_their_square(world):
    # refs: AC-647, ADR-draft-32c1f8-13.2.2
    sizes = [len(world.tessr(one_round(world, count)[0], "check", "--tree", "staged", "--json").out)
             for count in (MOST_FILES + 5, 4 * (MOST_FILES + 5))]
    assert sizes[1] < 5 * sizes[0], sizes
