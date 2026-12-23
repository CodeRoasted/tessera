"""AC-526 (ADR-4.2, ADR-7.2; RUL-203): a Registry that declares `id_separator = ""` has every id written without the dash, and
a token is read at exactly the digits Tessera writes, no others.

Placement: the commands, both doors and the Knowledge base file on one local fixture, the criterion's: `errors`, prefix
`E`, as rust-lang/rust writes its error codes; then StyleCopAnalyzers' `SA1000`, cut to the lines its trial read falsely
(studies/adoption/designs/spelling.md, section 2). Determinism: every file and number is fixed."""

from __future__ import annotations

import pytest

from support.fixing import offered
from support.ids import (NAMES, NAMES_FILE, NAMING, NOTES, answers, citers, config, declared, findings, ledger_tree,
                         lines_of, off_form, prefix_changed, registry, silent_on, suggested, tokens_in,
                         unchanged_by_fix, written)
from support.mcp import Mcp, declare_mcp
from support.view import ok
from support.world import write_lf
from tessr.citations.directives import IGNORE

BARE = 'id_separator = ""'
WIDTH = "id_width = 4"
LABEL = ("token", "[{label}] ")


def errors(*keys: str, prefix: str = "E", start: int = 1) -> str:
    return registry("errors", prefix, "{PREFIX}{n:04}.md", *keys, label=LABEL, start=start)


READ = ("E0277", "E0277.examples", "E0999")
UNREAD = ("E277", "E00277", "E1", "E0000", "E-277", "xE0277", "E0277x", "E0277_", "a::E0277")
TEXT = "# Notes\n\n" + "\n\n".join((*READ, *UNREAD)) + "\n\n`E0001`\n"
CLEAN = TEXT.replace("E0999\n\n", "")
"""The criterion's document without its one token of no Entry, for the answers that need a tree `check` passes."""
FILES = {"errors/E0001.md": "# First\n\nSome text.\n",
         "errors/E0277.md": "# Trait bound\n\nIt extends E0001.\n\n## [examples] Examples\n\nMore text.\n"}
OFF = r"(?<![A-Za-z0-9_:])E(?:-\d+|\d{1,3}(?!\d)|\d{5,})"
"""An id of the Registry with a dash, or off its declared width."""


def fixture(world, *keys: str, text: str = TEXT, name: str = "repo", more: dict[str, str] | None = None):
    return declared(world, {**FILES, NOTES: text, **(more or {})}, config(errors(*keys)), ("errors",), name)


def test_ac526_a_token_is_read_at_exactly_the_digits_written_and_no_other(world):
    repo = fixture(world, BARE, WIDTH)
    assert tokens_in(world, repo, NOTES, "errors/E0277.md") == [list(READ), ["E0001"]]
    checked = world.tessr(repo, "check", "--json").json()
    line, = lines_of(TEXT, "E0999")
    assert [(error["code"], error["location"], error["found"]) for error in checked["errors"]] == [
        ("E-CITE-UNKNOWN", f"{NOTES}:{line}:1", "E0999")], checked["errors"]
    assert checked["exit"] == 1 and checked["errors"][0]["expected"] == "an id up to E0277", checked["errors"]


def test_ac526_an_argument_is_read_whatever_its_padding_and_the_dashed_one_refused_with_the_written_id(world):
    repo = declared(world, {**FILES, NOTES: TEXT, **NAMES_FILE}, config(errors(BARE, WIDTH), NAMES), ("errors",))
    padded, short = (ok(world.tessr(repo, "brief", typed), typed).out for typed in ("E0277", "E277"))
    assert padded == short and 'node: E0277 "Trait bound"' in padded, padded
    entry, section = lines_of(TEXT, "E0277", "E0277.examples")
    assert citers(world, repo, "E0277") == {"E0277": [(NOTES, entry)], "E0277.examples": [(NOTES, section)]}
    for verb in ("brief", "resolve"):
        assert suggested(world, repo, verb, "E-277") == "E0277"


def test_ac526_every_answer_writes_the_id_without_a_dash_at_its_width(world):
    repo = fixture(world, BARE, WIDTH, text=CLEAN)
    held = answers(world, repo, "errors", "E0277", "E0277.examples", "E0277")
    ok(world.tessr(repo, "setup", "agents"), "agents")
    held["agents"] = (repo / "AGENTS.md").read_text("utf-8")
    assert off_form(held, OFF) == {}
    assert silent_on(held, "E0277", *NAMING, "tessr brief E0277", "tessr resolve E0277 --json",
                     "tessr status errors") == []


def test_ac526_a_mint_prints_and_writes_the_form_and_a_draft_keeps_its_dashes_until_validated(world):
    repo = fixture(world, BARE, WIDTH)
    assert ok(world.tessr(repo, "mint", "errors", "Next"), "mint").out == "E0278\terrors/E0278.md\n"
    assert (repo / "errors/E0278.md").read_text("utf-8").splitlines()[0] == "# E0278 — Next"
    draft = ok(world.tessr(repo, "mint", "errors", "--provisional", "Later", "--json"), "draft").json()["id"]
    assert draft.startswith("E-draft-") and draft.endswith("-1"), draft
    written(world, repo, {NOTES: f"{draft}\n", "docs/other.md": f"See {draft}.\n"})
    world.git(repo, "add", "-A")
    assert tokens_in(world, repo, NOTES) == [[draft]]
    ok(world.tessr(repo, "sync"), "sync")
    assert ((repo / NOTES).read_text("utf-8"), (repo / "docs/other.md").read_text("utf-8")) == ("E0279\n", "See E0279.\n")
    assert (repo / "errors/E0279.md").is_file()


def test_ac526_a_number_longer_than_the_width_is_written_and_read_whole(world):
    repo = declared(world, {**FILES, NOTES: "E12345\n"}, config(errors(BARE, WIDTH, start=12345)), ("errors",))
    assert ok(world.tessr(repo, "mint", "errors", "Long"), "mint").out == "E12345\terrors/E12345.md\n"
    world.commit_all(repo, "a number of five digits")
    assert citers(world, repo, "E12345") == {"E12345": [(NOTES, 1)]}


def test_ac526_without_a_width_a_token_has_no_leading_zero(world):
    repo = fixture(world, BARE)
    assert tokens_in(world, repo, NOTES) == [["E277", "E1"]]
    entry, = lines_of(TEXT, "E277")
    assert citers(world, repo, "E0277") == {"E277": [(NOTES, entry)]}
    assert ok(world.tessr(repo, "mint", "errors", "Next"), "mint").out == "E278\terrors/E0278.md\n"


def test_ac526_a_file_name_in_a_text_read_whole_is_a_section_no_entry_has(world):
    repo = fixture(world, BARE, WIDTH, text="E0277\n", more={"src/list.txt": "tests/E0277.rs\nE0277.rs\n"})
    assert findings(world, repo) == [("E-CITE-SECTION", "src/list.txt:1:7"), ("E-CITE-SECTION", "src/list.txt:2:1")]


def test_ac526_a_former_prefix_is_stale_at_the_written_digits_alone(world):
    old = {rel.replace("/E", "/ERR"): text.replace("E0001", "ERR0001") for rel, text in FILES.items()}
    repo = declared(world, {**old, NOTES: "Nothing yet.\n"}, config(errors(BARE, WIDTH, prefix="ERR")), ("errors",))
    prefix_changed(world, repo, config(errors(BARE, WIDTH)))
    write_lf(repo / NOTES, "ERR0277\n\nERR277\n")
    world.git(repo, "add", "-A")
    found = [error for error in offered(world, repo) if error["location"].startswith(NOTES)]
    assert [(error["code"], error["location"], error["next"]) for error in found] == [
        ("E-CITE-STALE", f"{NOTES}:1:1", "tessr fix")], found
    assert [rewrite["new"] for rewrite in found[0]["rewrites"]] == ["E0277"], found
    world.tessr(repo, "fix")
    assert (repo / NOTES).read_text("utf-8") == "E0277\n\nERR277\n"


def test_ac526_the_ledger_is_that_of_the_registry_without_the_key(world):
    repo, dashed = fixture(world, BARE, WIDTH), fixture(world, name="dashed")
    assert ledger_tree(world, repo, "errors") == ledger_tree(world, dashed, "errors")


def test_ac526_an_entry_s_own_id_in_its_title_declares_and_cites_nothing(world):
    files = {"errors/E0001.md": "# E0001: First\n", "errors/E0277.md": "# E0277: Trait bound\n\nText.\n"}
    repo = declared(world, files, config(errors(BARE, WIDTH)), ("errors",))
    assert tokens_in(world, repo, "errors/E0277.md") == [[]] and citers(world, repo, "E0277") == {}
    assert findings(world, repo) == []


def test_ac526_fix_leaves_every_spelling_as_written(world):
    unchanged_by_fix(world, fixture(world, BARE, WIDTH))


def test_adr7_the_prompt_hint_reads_the_written_form_alone(world):
    repo = fixture(world, BARE, WIDTH)
    declare_mcp(world, repo)
    door = Mcp(world, repo)
    try:
        said = door.data("hint", {"text": "why does E0277 differ from E277 and E-0001"})
    finally:
        assert door.close() == 0
    assert [item["address"] for item in said["items"]] == ["E0277"], said


# -- StyleCopAnalyzers, one page per rule, `documentation/SA1000.md` --------------------------------------------


def rules(*keys: str) -> str:
    return registry("rules", "SA", "{PREFIX}{n:04}.md", *keys, path="documentation")


STYLECOP = {
    "documentation/SA0001.md": "# SA0001: XML comment analysis disabled\n",
    "documentation/SA1000.md": "# SA1000: Keywords should be spaced correctly\n\n"
                               "```csharp\n#pragma warning disable SA1000 // KeywordsMustBeSpacedCorrectly\n```\n",
    "docs/SpacingRules.md": "### Spacing Rules (SA1000-)\n\n"
                            "[SA1000](../documentation/SA1000.md) | KeywordsMustBeSpacedCorrectly\n",
    "docs/toc.yml": "- name: Spacing Rules\n  items:\n    - href: SA0001.md\n    - href: SA1000.md\n",
    "src/Provider.cs": "SA1000KeywordsMustBeSpacedCorrectly.DiagnosticId, nameof(SA1000Title), SA1000CodeFix\n"
                       '[SuppressMessage("Rules", "SA1000:KeywordsMustBeSpacedCorrectly")]\n'
                       "#pragma warning disable SA1000, SA0001\n",
}


def test_ac526_stylecop_s_codes_are_read_and_its_class_names_and_resource_keys_are_not(world):
    repo = declared(world, STYLECOP, config(rules(BARE, WIDTH)), ("documentation",))
    assert tokens_in(world, repo, "docs/SpacingRules.md", "src/Provider.cs", "documentation/SA1000.md") == [
        ["SA1000"], ["SA1000", "SA1000", "SA0001"], []]


def test_ac526_stylecop_s_table_of_contents_is_refused_and_its_exclusion_loses_no_citation(world):
    repo = declared(world, STYLECOP, config(rules(BARE, WIDTH)), ("documentation",))
    assert findings(world, repo) == [("E-CITE-SECTION", "docs/toc.yml:3:13"), ("E-CITE-SECTION", "docs/toc.yml:4:13")]
    before = citers(world, repo, "SA1000")["SA1000"]
    world.write_config(repo, config('[citations]\nexclude = ["docs/toc.yml"]\n\n', rules(BARE, WIDTH)), remote="")
    world.commit_all(repo, "the table of contents leaves the scope")
    assert findings(world, repo) == [] and citers(world, repo, "SA1000")["SA1000"] == before != []


def test_ac526_a_directive_takes_out_the_one_file_name_of_a_source_file(world):
    source = {"src/Tests.cs": f"var page = \"SA1000.md\"; // {IGNORE} a file name\nCheck(SA1000);\n"}
    repo = declared(world, {**STYLECOP, "docs/toc.yml": "items: []\n", **source}, config(rules(BARE, WIDTH)),
                    ("documentation",))
    assert findings(world, repo) == [] and tokens_in(world, repo, "src/Tests.cs") == [["SA1000"]]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_ac526_a_token_ends_at_punctuation_and_at_either_line_end(world, newline):
    text = newline.join(("See E0277.", "(E0277), E0277; E0277/E0001", "E0277"))
    repo = declared(world, {**FILES, "src/a.txt": text}, config(errors(BARE, WIDTH)), ("errors",))
    assert [line for _, line in citers(world, repo, "E0277")["E0277"]].count(1) == 1
    assert findings(world, repo) == []
