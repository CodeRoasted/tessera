"""A cited document renamed on `main` with its `relink` line, then its sections changed there, for a Citation that is older than both
(ADR-6.2, AC-679): no file name states a number, and the Citation is followed or asked about as if the document had kept its name."""

from __future__ import annotations

import pytest

from support.exchanged import REGISTRIES, SECTIONED, Names, document, own, relink, sectioned

PLAN = "docs/plan.md"
ITEMS = {5: ["Shut the doors.", "Hand over the key.", "Call the porter."], 6: ["Work in pairs.", "Rest a day.", "Sign the book."]}
HOMES, SHAPES = {"old": 5, "other": 6}, {"headings": SECTIONED, "items": REGISTRIES}


def numbered(number: int, items: list[str], shape: str) -> str:
    """DEC-`number`'s document, whose sections are `items`: numbered headings, or the items of one list."""
    parts = [f"## {place}. {item}\n\nSo it is done: {item.lower()}\n" for place, item in enumerate(items, 1)] \
        if shape == "headings" else ["".join(f"- {item}\n" for item in items)]
    return f"{document(number)}\n" + "\n".join(parts)


def renamed(names: Names) -> None:
    """Both documents renamed to free names, each with its line."""
    names.renamed([("old", "fresh"), ("other", "third")])
    names.run(relink(5, "fresh"))
    names.run(relink(6, "third"))
    names.commit("renamed, with their lines")


def shifted_on_main(names: Names, shape: str) -> None:
    names.git("checkout", "-q", "main")
    renamed(names)
    names.write("fresh", numbered(5, ["Knock first.", *ITEMS[5]], shape))
    names.commit("a new first section")


def brought(names: Names, how: str) -> list[tuple[str, str, str]]:
    """`citing` brought to where `main` is, and what `check` finds, told of the tip that a rebase or a squash rewrote, as the hooks do."""
    old = names.git("rev-parse", "citing")
    names.git("checkout", "-q", "main" if how == "squash" else "citing")
    names.git(*{"merge": ("merge", "-q", "--no-edit"), "rebase": ("rebase", "-q"), "squash": ("merge", "-q", "--squash")}[how],
              "citing" if how == "squash" else "main")
    if how == "squash":
        names.commit("the squash")
    told = [] if how == "merge" else ["--was", old]
    answer = names.world.tessr(names.repo, "check", "--tree", "HEAD", *told, "--json").json()
    return sorted((error["code"], error["expected"], error["found"]) for error in answer["errors"])


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("where", ["branch", "main"])
@pytest.mark.parametrize("how", ["merge", "rebase", "squash"])
def test_a_citation_older_than_a_rename_and_a_new_first_section_follows_its_own(world, where, shape, how):
    # refs: AC-679, ADR-6.2
    """DEC-5.2 and DEC-6.1 are cited on a branch that forked before both, or on `main` before the branch."""
    names = Names(world, texts={name: numbered(number, ITEMS[number], shape) for name, number in HOMES.items()}, registries=SHAPES[shape])

    def cites() -> None:
        names.write(PLAN, "See DEC-5.2 and DEC-6.1.\n")

    if where == "main":
        names.on_main(cites)
    names.git("checkout", "-q", "-b", "citing")
    names.write("docs/apart.md", "Apart.\n") if where == "main" else cites()
    names.commit("work beside main")
    shifted_on_main(names, shape)
    assert brought(names, how) == [("E-CITE-STALE", "DEC-5.3", "DEC-5.2")]


@pytest.mark.parametrize("shape", SHAPES)
def test_of_two_citations_older_than_the_rename_the_one_written_again_is_the_author_s_and_the_other_follows(world, shape):
    # refs: AC-679, ADR-6.2
    names = Names(world, texts={name: numbered(number, ITEMS[number], shape) for name, number in HOMES.items()}, registries=SHAPES[shape])
    names.git("checkout", "-q", "-b", "citing")
    names.write(PLAN, "First, see DEC-5.2.\n\nThen, see DEC-5.2 again.\n")
    names.commit("two lines that cite one section")
    shifted_on_main(names, shape)
    names.git("checkout", "-q", "citing")
    names.git("merge", "-q", "--no-edit", "main")
    names.write(PLAN, "First, see DEC-5.3.\n\nThen, see DEC-5.2 again.\n")
    names.commit("one of the two written again")
    [error] = names.errors("HEAD")
    assert (error["code"], error["expected"], error["found"], error["location"].split(":")[:2]) == (
        "E-CITE-STALE", "DEC-5.3", "DEC-5.2", [PLAN, "3"]), error


def test_a_section_retitled_in_the_squash_that_renames_its_document_is_asked_about_until_it_is_confirmed(world):
    # refs: AC-679, ADR-6.2
    names = Names(world, texts={name: sectioned(number) for name, number in HOMES.items()}, registries=SECTIONED,
                  extra={PLAN: "See DEC-5.1 and DEC-6.1.\n"})
    renamed(names)
    for name in ("fresh", "third"):
        names.append(name)
    names.write("fresh", names.text("fresh").replace("## 1. Rules of", "## 1. Customs of"))
    names.commit("edited")
    names.land("squash")
    [error] = names.errors("default")
    assert error["code"] == "E-CITE-IDENTITY" and "DEC-5.1" in error["message"], error
    names.git("checkout", "-q", "-B", "work")
    confirmed = world.tessr(names.repo, "fix", "confirm", "DEC-5.1")
    assert confirmed.code == 0, confirmed.err
    names.commit("confirmed")
    names.lands("squash", own(_5="fresh", _6="third"))
