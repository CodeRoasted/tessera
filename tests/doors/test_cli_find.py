"""`tessr find` at the command line (ADR-36.2.3): its operands are read wherever they are typed, and the Global
registry is searched as a Registry of table rows."""

from __future__ import annotations

from support.finding import ADR, ADR_PATHS, addresses, answer, documents, find, finding_repo, refusal
from support.names import names_fixture
from support.world import write_lf


def test_ac496_the_registry_and_the_words_are_read_wherever_they_are_typed(world):
    repo = finding_repo(world)
    # changed for AC-draft-5a42b7-2: any word keeps a passage, so the third hit is the one that lacks `ledger`, and of
    # the two that hold both the shorter stands first
    first = find(world, repo, "adr", "cache", "ledger", "--section", "2", "--n", "1..3")
    assert first.code == 0 and addresses(first.json()) == [f"{ADR}-1.2.1", f"{ADR}-3.2", f"{ADR}-2.2"], first.out + first.err
    for argv in (("adr", "--section", "2", "cache", "--n", "1..3", "ledger"),
                 ("--section", "2", "--n", "1..3", "adr", "cache", "ledger"),
                 ("--section=2", "adr", "cache", "--n=1..3", "ledger"),
                 ("--n", "1..3", "--section", "2", "--", "adr", "cache", "ledger")):
        typed = find(world, repo, *argv)
        assert (typed.code, typed.out) == (0, first.out), f"tessr find {' '.join(argv)}: {typed.out}{typed.err}"
    text = world.tessr(repo, "find", "adr", "--list", "ledger", "--section", "2", "cache", "--n", "1..3")
    # changed for AC-draft-5a42b7-3: the row counts the passages kept, three, and those that hold every word; the order
    # in which it names the words is not decided, so none is asked
    row, _, words = text.out.splitlines()[4].partition("; ")
    assert text.code == 0 and row == "4     ledger cache        3        3        3  any word 3, every word 2", \
        "the words are read in the order typed: " + text.out
    assert sorted(words.split(", ")) == ["cache 3", "ledger 2"], text.out


def test_ac496_a_word_that_opens_with_a_dash_is_typed_after_two_dashes(world):
    repo = finding_repo(world)
    # changed for AC-draft-5a42b7-1: the dashes at a word's start are punctuation, so the word read is `quill`; one
    # that keeps them is a phrase
    write_lf(repo / ADR_PATHS[4], documents()[ADR_PATHS[4]] + "\nIt is --quill, once.\n")
    found = answer(world, repo, "adr", "--", "--quill")
    assert found["stages"][-1]["filter"] == "quill" and found["stages"][-1]["per_word"] == {"quill": 1}
    phrase = answer(world, repo, "adr", "--", '"--quill"')
    assert phrase["stages"][-1]["per_word"] == {"--quill": 1}, phrase["stages"]
    unknown = world.tessr(repo, "find", "adr", "--nearby", "cache", "--json")
    assert unknown.code == 1 and unknown.json()["error"]["code"] == "E-CLI-USAGE", unknown.out
    assert world.tessr(repo, "find", "adr", "--section", "--json").json()["error"]["code"] == "E-CLI-USAGE"


def test_ac496_the_global_registry_is_searched_as_a_registry_of_table_rows(world):
    repo = names_fixture(world)
    plan = answer(world, repo, "--plan")
    rows = {row["registry"]: row for row in plan["registries"]}
    assert rows["global"]["declared"]["rows"] == {"on": "table", "column": "Name", "aliases": "Aliases"}
    assert rows["global"]["entries"] == 10
    found = answer(world, repo, "GLOBAL", "ledger")
    assert [(hit["address"], hit["kind"], hit["depth"], hit["section"]) for hit in found["hits"]] == \
        [("GLOBAL-2", "entry", 0, ["Ledger"])], found["hits"]
    assert "| Ledger |" in found["hits"][0]["text"] and found["hits"][0]["path"] == "docs/names.md"
    assert addresses(answer(world, repo, "global", "--title", "^knowledge", "--list")) == ["GLOBAL-8", "GLOBAL-9"]
    assert refusal(world, repo, "global", "--depth", "0")["code"] == "E-FIND-SECTION"
    assert refusal(world, repo, "global", "--where", "Status = x")["code"] == "E-FIND-FIELD"
    assert addresses(answer(world, repo, "global", "--where", "state = active", "--n", "2..3", "--list")) == \
        ["GLOBAL-2", "GLOBAL-3"]
