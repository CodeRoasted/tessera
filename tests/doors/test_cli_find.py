"""`tessr find` at the command line (ADR-36.2.3): its operands are read wherever they are typed, and the Global
registry is searched as a Registry of table rows."""

from __future__ import annotations

from support.finding import ADR, addresses, answer, find, finding_repo, refusal
from support.names import names_fixture


def test_ac496_the_registry_and_the_words_are_read_wherever_they_are_typed(world):
    repo = finding_repo(world)
    first = find(world, repo, "adr", "cache", "ledger", "--section", "2", "--n", "1..3")
    assert first.code == 0 and addresses(first.json()) == [f"{ADR}-3.2", f"{ADR}-1.2.1"], first.out + first.err
    for argv in (("adr", "--section", "2", "cache", "--n", "1..3", "ledger"),
                 ("--section", "2", "--n", "1..3", "adr", "cache", "ledger"),
                 ("--section=2", "adr", "cache", "--n=1..3", "ledger"),
                 ("--n", "1..3", "--section", "2", "--", "adr", "cache", "ledger")):
        typed = find(world, repo, *argv)
        assert (typed.code, typed.out) == (0, first.out), f"tessr find {' '.join(argv)}: {typed.out}{typed.err}"
    text = world.tessr(repo, "find", "adr", "--list", "ledger", "--section", "2", "cache", "--n", "1..3")
    assert text.code == 0 and text.out.splitlines()[4] == "4     ledger cache        2        2        2  any word 3; " \
        "cache 3, ledger 2", "the words are read in the order typed: " + text.out


def test_ac496_a_word_that_opens_with_a_dash_is_typed_after_two_dashes(world):
    repo = finding_repo(world)
    found = answer(world, repo, "adr", "--", "--any")
    assert found["stages"][-1]["filter"] == "--any" and found["stages"][-1]["per_word"] == {"--any": 0}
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
