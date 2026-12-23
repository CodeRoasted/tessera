"""A word more than half of the documents hold names no title by itself (ADR-22.2.1, AC-201's common words): a run that
leaves a word of an Entry's title out, and a section's title whose words stand apart, need two words that are not
common; an Entry's title held whole needs none, a section's held in sequence one. A section's title of n words is held
within 2n consecutive words.

In the fixture every document holds `a`, `the`, `what`, `it`, `is` and `not`, and no other word of a title is in more
than 4 of its 11 documents. `check` is in 5 documents, so `gate` alone is the anchor of `Check is the gate`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.hint_messages import configuration
from support.hint_source import Entry, answered, source
from support.view import ok
from support.world import local_repo_with

BODY = "What it says is the text of a note, and it is not long."
EXPORT = "Can the team export a bundle without a key?"
STRETCH = "export a bundle without a key"
DOCUMENTS = {
    1: ("Check is the gate", ("What it is not",), ""),
    2: ("The gate", ("Is the gate the gate",), ""),
    3: ("Run the brief measurement twice", (), ""),
    4: ("Publish", ("Export without a key",), ""),
    5: ("Export a view", (), ""),
    6: ("Stamps", ("What the stamp is",), ""),
    7: ("Assorted", (), "They check a view twice."),
    8: ("Remarks", (), "They check a view twice."),
    9: ("Leftovers", (), "They check a view twice."),
    10: ("Margins", (), "They check a door."),
    11: ("Corners", (), "Nobody opens a door."),
}


def common_repo(world) -> Path:
    files = {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — {title}\n\n{BODY} {extra}\n\n"
             + "".join(f"## {section}\n\n{BODY}\n\n" for section in sections)
             for number, (title, sections, extra) in DOCUMENTS.items()}
    return local_repo_with(world, files, registries=configuration("common", ("dec", "DEC")), adopt=("docs/dec",))


def items(world, repo: Path, text: str) -> list[dict]:
    return ok(world.tessr(repo, "system", "hint", "-", "--json", stdin=text.encode("utf-8")), text).json()["items"]


def named(world, repo: Path, text: str) -> list[tuple[str, str]]:
    return [(item["title"], item["span"]) for item in items(world, repo, text)]


# -- an entry's title ----------------------------------------------------------------------------------------------

def test_a_run_of_one_word_that_is_not_common_names_no_entry_and_the_whole_title_does(world):
    # refs: AC-201
    assert named(world, common_repo(world), "the gate is open") == [("The gate", "the gate")]


def test_a_run_of_two_words_that_are_not_common_names_the_entry_it_leaves_a_word_of_out(world):
    # refs: AC-201
    """Green control: a build that asks for the whole title fails here."""
    [item] = items(world, common_repo(world), "run the brief measurement")
    assert (item["title"], item["span"]) == ("Run the brief measurement twice", "run the brief measurement"), item


def half(count: int) -> list[Entry]:
    """Eight entries, `copper` in one document and `lantern` in `count`: `copper` is the anchor of the first title."""
    return [Entry("Copper lantern walks home"),
            *(Entry(f"Number {at}", (), f"walks home {'lantern' if at < count else ''}") for at in range(1, 8))]


def test_a_word_is_common_in_more_than_half_of_the_documents_and_not_in_half_of_them():
    # refs: AC-201
    """The run `copper lantern` holds the anchor. Its second word is in 4 documents of 8, then in 5, and it alone
    changes the answer."""
    found = {count: [item["address"] for item in answered(source(half(count)), "the copper lantern")["items"]]
             for count in (4, 5)}
    assert found == {4: ["DEC-1"], 5: []}
    assert [item["address"] for item in answered(source(half(5)), "copper lantern walks home")["items"]] == ["DEC-1"]


def test_a_word_an_entrys_title_repeats_counts_once():
    # refs: AC-201
    """`of` and `the` are common. The run `copper of the copper` holds 4 of 5 words and the anchor, `copper`, twice: one
    word that is not common. `mine`, in 2 documents, is the second."""
    graph = source([Entry("Copper of the copper mine"),
                    *(Entry(f"Number {at}", (), f"of the {'mine' if at == 1 else ''}") for at in range(1, 8))])
    prompts = ["see copper of the copper", "of the copper mine", "copper of the copper mine"]
    assert [[item["address"] for item in answered(graph, prompt)["items"]] for prompt in prompts] == [
        [], ["DEC-1"], ["DEC-1"]]


def test_a_name_is_no_document_of_the_count():
    # refs: AC-201
    """3 names beside the 8 entries would make 11 documents, of which 5 are not more than half."""
    graph = source(half(5), [("Quartz",), ("Basalt",), ("Gneiss",)])
    assert answered(graph, "the copper lantern")["items"] == []


def test_in_a_repository_of_one_document_a_title_names_its_entry_whole_and_a_sections_never():
    # refs: AC-201
    graph = source([Entry("Copper lantern walks home", ("Silver kettle sings",), "Silver kettle sings.")])
    prompts = ["the copper lantern walks", "copper lantern walks home", "a silver kettle sings"]
    assert [[item["address"] for item in answered(graph, prompt)["items"]] for prompt in prompts] == [[], ["DEC-1"], []]


# -- a section's title ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["say what it is not", "what is it, and why not?"], ids=["whole", "out of order"])
def test_a_section_title_of_common_words_names_nothing(world, text):
    # refs: AC-201
    assert named(world, common_repo(world), text) == []


def test_a_section_title_with_one_word_that_is_not_common_is_named_in_sequence_alone(world):
    # refs: AC-201
    repo = common_repo(world)
    assert [named(world, repo, text) for text in ("say what the stamp is here", "what is the stamp")] == [
        [("What the stamp is", "what the stamp is")], []]


def test_a_word_a_sections_title_repeats_counts_once(world):
    # refs: AC-201
    """`gate`, written twice, is the one word of `Is the gate the gate` that is not common: the title is held in sequence
    alone."""
    repo = common_repo(world)
    section = "Is the gate the gate"
    assert [section in [title for title, _ in named(world, repo, text)] for text in (
        "the gate is open", "is the gate the gate?")] == [False, True]


def test_a_section_title_is_named_within_twice_its_words_and_no_farther(world):
    # refs: AC-201
    """`export … key` is 6 words long in the first prompt; with 2 more it stands within the 8 that 4 words allow, with 3
    more within 9."""
    repo = common_repo(world)
    [item] = items(world, repo, EXPORT)
    assert (item["address"], item["entry"], item["title"], item["span"]) == (
        "DEC-4.export-without-a-key", "DEC-4", "Export without a key", STRETCH), item
    farther = {more: named(world, repo, EXPORT.replace("bundle", f"bundle {more}")) for more in (
        "or two", "or two more")}
    assert farther == {"or two": [("Export without a key", STRETCH.replace("bundle", "bundle or two"))],
                       "or two more": []}


def test_a_long_message_that_holds_a_section_titles_words_far_apart_names_it_once_they_stand_close(world):
    # refs: AC-201
    """2 000 words, `export` in the first line, `without` in the middle and `key` in the last, `a` everywhere."""
    repo = common_repo(world)
    filler = "\n".join(["a word or"] * 333)
    apart = f"export\n{filler}\nwithout\n{filler}\nkey"
    assert len(apart.split()) == 2_001
    assert named(world, repo, apart) == []
    close = "\nplease export soon without a key\n"
    assert named(world, repo, apart.replace("\nwithout\n", f"\nwithout\n{filler}{close}{filler}\n")) == [
        ("Export without a key", "export soon without a key")]


def test_the_shortest_stretch_is_the_one_the_item_spans_then_the_earliest(world):
    # refs: AC-201
    repo = common_repo(world)
    between = "said one of them at the end of the day;"
    prompt = f"export it now without a key, {between} export soon without a key, {between} export then without a key"
    assert named(world, repo, prompt) == [("Export without a key", "export soon without a key")]
