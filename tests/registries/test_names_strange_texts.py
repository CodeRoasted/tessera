"""The name of a file and a title, in what the rule on file names prints (ADR-5.2, ADR-26.2.24.14): the words of a `next:`
repeat one only where it is plain, and else say which is meant. The finding itself then names it, so that a person who
reads that finding alone knows it. The commands hold each name as one word of a shell."""

from __future__ import annotations

from pathlib import Path

import pytest

from support import exchanged
from support.exchanged import Names, at, document, new_text
from support.filenames import NAME, UNREGISTERED, question, title
from support.rewritten import REGISTRIES
from support.strangers import quoted
from support.world import local_repo_with, write_lf

PLAIN = {"docs/adr/old.md": "docs/adr/old.md", "docs/adr/two words.md": '"docs/adr/two words.md"',
         "docs/adr/замок.md": "docs/adr/замок.md"}
STRANGE = ["docs/adr/a; b.md", "docs/adr/a `b` c.md", "docs/adr/a\u00a0b.md"]
HOMES = [*PLAIN, *STRANGE]
IDS = ["word", "space", "script", "semicolon", "backtick", "no-break-space"]


def held_at(world, home: str) -> Names:
    """DEC-5 bound at `home`, DEC-6 at `other.md`."""
    return Names(world, texts={home: document(5), "other": document(6)})


def names_it(path: str, error: dict) -> bool:
    return any(shown in error["message"] + error["found"] for shown in (path, quoted(path)))


@pytest.mark.parametrize("home", HOMES, ids=IDS)
def test_the_name_of_an_entry_that_another_document_took_is_named_by_the_finding(world, home):
    # refs: AC-draft-90a03e-1, AC-647, ADR-5.2, ADR-26.2.24.14
    """A name that is not plain is no word of a `next:`; the finding itself says it."""
    names = held_at(world, home)
    names.holds({home: document(6), "other": None})
    [error] = [error for error in names.errors() if error["code"] == NAME]
    assert error["location"] == home
    if home in PLAIN:
        assert error["next"].startswith(f"if {PLAIN[home]} was renamed: rename it to <a new name>; if its text was written there")
    else:
        assert home not in error["next"] and names_it(home, error), error


@pytest.mark.parametrize("home", HOMES, ids=IDS)
def test_the_file_at_an_entrys_place_is_named_by_the_question(world, home):
    # refs: AC-draft-90a03e-2, AC-647, ADR-5.2, ADR-26.2.24.14
    names = held_at(world, home)
    names.holds({"third": names.text(home), home: new_text("Arrivals")})
    [error] = names.errors()
    assert (error["code"], error["location"]) == (UNREGISTERED, at("third"))
    assert error["next"] == question(5, "third", title("third"))
    assert names_it(home, error), error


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

def one_round(world, count: int) -> tuple[Path, list[str]]:
    """The staged repository of `count` documents, each at the name of the one before it; and their paths."""
    paths = [at(f"page{chr(97 + number // 26)}{chr(97 + number % 26)}") for number in range(count)]
    texts = [f"# Page {number}\n\nOnly {number} says this.\n" for number in range(count)]
    repo = local_repo_with(world, dict(zip(paths, texts)), exchanged.REGISTRIES, f"round-{count}", adopt=("docs/adr",))
    for path, text in zip(paths, [texts[-1], *texts[:-1]]):
        write_lf(repo / path, text)
    world.git(repo, "add", "-A")
    return repo, paths


def test_the_answer_of_a_round_grows_with_its_files_and_not_with_their_square(world):
    # refs: AC-647, ADR-40.2.2
    sizes = [len(world.tessr(one_round(world, count)[0], "check", "--tree", "staged", "--json").out)
             for count in (25, 100)]
    assert sizes[1] < 5 * sizes[0], sizes
