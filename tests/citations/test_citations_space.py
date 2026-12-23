"""AC-544 (ADR-4.2, ADR-7.2, ADR-8.2; RUL-210): a Registry that declares `cite_separator = "space"` reads its ids cited with
one space, under its cite policy, and Tessera never writes one.

Placement: the commands, both doors and the Knowledge base file on one local fixture, the criterion's; then the ids of
other bodies that the trials of slips, rust-rfcs, jenkins-jep and cosmos-sdk found, each cut to its line
(studies/adoption/designs/spelling.md, section 2). The fixture's prefix is spelled from `P` (`support.ids`), and `@`
stands for it in a text (`spelled`). Determinism: every file and number is fixed."""

from __future__ import annotations

import pytest

from support.fixing import offered
from support.ids import (NAMES, NAMES_FILE, NAMING, NOTES, P, answers, citers, config, declared, findings, ledger_tree,
                         off_form, prefix_changed, reconfigured, registry, silent_on, suggested, tokens_in,
                         unchanged_by_fix, written)
from support.lsp import Session, semantic_tokens
from support.mcp import Mcp, declare_mcp
from support.view import ok
from support.world import write_lf
from tessr.citations.directives import IGNORE

SPACE = 'cite_separator = "space"'
WIDTH = "id_width = 4"
CODE = "src/queue.py"
"""The criterion's `queue.py`, in a folder: at the root of the clone, where the suite runs `python -m tessr`, it would shadow
the standard module of that name."""


def spelled(text: str) -> str:
    return text.replace("@", P)


def records(*keys: str, prefix: str = P) -> str:
    return registry("adr", prefix, "{n:04}-{title}.md", *keys, path="docs/adr", label=("number", "{label}. "))


LINES = {
    "@ 7": "@ 7", "@ 29": "@ 29", "@ 0029": "@ 0029", "@ 29.2": "@ 29.2", "See @ 29.": "@ 29",
    "[@ 29](adr/0029-use-queues.md)": "@ 29", "@ 99": "@ 99", "@ 29 §2": "@ 29", "@-29": "@-29",
    "@29": None, "@  29": None, "@\u00a029": None, "@\n29": None, "M@ 29": None, "@ 29x": None, "a::@ 29": None,
    "0029-use-queues.md §2": None, "roadmap §14": None, "adr §2": None, "`@ 7`": None,
    f"@ 98 {IGNORE} not an id": None,
}
"""Each paragraph of the criterion's document, and the token it cites, None for none."""
TEXT = spelled("# Notes\n\n" + "\n\n".join(LINES) + "\n")
CITED = [spelled(token) for token in LINES.values() if token]
CLEAN = TEXT.replace(f"{P} 99\n\n", "")
FILES = {"docs/adr/0007-seven.md": "# Seven\n\nSome text.\n",
         "docs/adr/0029-use-queues.md": spelled("# @ 29: Use queues\n\nIt follows @ 7.\n\n## 2. Details\n\nMore text.\n"),
         CODE: spelled("# see @ 7\n")}
TITLE = f"{P} 29: Use queues"


def fixture(world, *keys: str, text: str = TEXT, name: str = "repo", more: dict[str, str] | None = None):
    return declared(world, {**FILES, NOTES: text, **(more or {})}, config(records(*keys)), ("docs/adr",), name)


def line_of(paragraph: str, text: str = TEXT) -> int:
    return text.split("\n").index(spelled(paragraph).split("\n")[0]) + 1


def test_ac544_the_citations_are_the_tokens_with_one_space_and_the_dashed_ones(world):
    repo = fixture(world, SPACE, WIDTH)
    assert tokens_in(world, repo, NOTES, CODE, "docs/adr/0029-use-queues.md") == [CITED, [f"{P} 7"], [f"{P} 7"]], \
        "the title of an Entry declares its own id, and cites nothing"


def test_ac544_the_one_finding_quotes_the_token_and_names_the_entry_as_tessera_writes_it(world):
    repo = fixture(world, SPACE, WIDTH)
    checked = world.tessr(repo, "check", "--json").json()
    error, = checked["errors"]
    assert (checked["exit"], error["code"], error["location"]) == (1, "E-CITE-UNKNOWN", f"{NOTES}:{line_of('@ 99')}:1")
    assert f'"{P} 99"' in error["message"] and f"{P}-0099" in error["message"], error
    write_lf(repo / NOTES, TEXT.replace(f"{P} 99", f"{P}-99"))
    dashed, = world.tessr(repo, "check", "--json").json()["errors"]
    assert (error["next"], error["expected"], error["found"]) == (dashed["next"], dashed["expected"], dashed["found"])


def test_ac544_the_three_spellings_brief_the_same_bytes_and_list_each_citer(world):
    repo = fixture(world, SPACE, WIDTH)
    said = [ok(world.tessr(repo, "brief", typed), typed).out for typed in (f"{P} 29", f"{P}-29", f"{P}-0029")]
    assert said[0] == said[1] == said[2] and f'node: {P}-0029 "{TITLE}"' in said[0], said[0]
    cited = ("@ 29", "@ 0029", "See @ 29.", "[@ 29](adr/0029-use-queues.md)", "@ 29 §2", "@-29")
    assert citers(world, repo, f"{P} 29") == {f"{P}-0029": [(NOTES, line_of(paragraph)) for paragraph in cited],
                                              f"{P}-0029.2": [(NOTES, line_of("@ 29.2"))]}
    resolved = ok(world.tessr(repo, "resolve", f"{P} 29.2", "--json"), "resolve").json()
    assert (resolved["address"], resolved["lines"]) == (f"{P}-0029.2", [5, 7])


def test_ac544_every_answer_and_a_mint_write_the_dash(world):
    repo = fixture(world, SPACE, WIDTH, text=CLEAN)
    held = answers(world, repo, "adr", f"{P} 29", f"{P} 29.2", f"{P} 29", typed=f"{P}-29")
    assert off_form(held, rf"{P}(?: \d+|-\d{{1,3}}(?!\d))", TITLE, f"It follows {P} 7.",
                    f'"span": "{P} 29"', f'"span":"{P} 7"') == {}
    assert silent_on(held, f"{P}-0029", *NAMING, f"tessr brief {P} 29", "tessr status adr") == []
    assert ok(world.tessr(repo, "mint", "adr", "Next"), "mint").out == f"{P}-0030\tdocs/adr/0030-next.md\n"


def test_ac544_the_language_server_gives_the_token_one_range_its_space_included(world):
    repo = fixture(world, SPACE, WIDTH)
    session = Session(world, repo)
    try:
        uri = session.open(NOTES)
        ranges = [(line, start, length) for line, start, length, _ in semantic_tokens(session, NOTES)]
        assert (line_of("@ 29.2") - 1, 0, len(f"{P} 29.2")) in ranges, ranges
        hover = session.request("textDocument/hover", session.at(NOTES, line_of("@ 29.2") - 1, len(P)))
        assert hover is not None and f"**{P}-0029.2**" in hover["contents"]["value"], hover
        assert session.capabilities["completionProvider"]["triggerCharacters"] == ["-", "."]
        published, = session.diagnostics(uri)
        assert published["code"] == "E-CITE-UNKNOWN" and published["range"] == {
            "start": {"line": line_of("@ 99") - 1, "character": 0},
            "end": {"line": line_of("@ 99") - 1, "character": len(f"{P} 99")}}, published
    finally:
        session.close()


def test_ac544_fix_plans_no_rewrite_and_changes_no_byte(world):
    unchanged_by_fix(world, fixture(world, SPACE, WIDTH))


def test_ac544_a_token_of_a_former_prefix_is_rewritten_with_its_space(world):
    old = {rel: text.replace(P, "DEC") for rel, text in FILES.items()}
    repo = declared(world, old, config(records(SPACE, WIDTH, prefix="DEC")), ("docs/adr",))
    prefix_changed(world, repo, config(records(SPACE, WIDTH)))
    write_lf(repo / NOTES, "DEC 29\n")
    world.commit_all(repo, "a token of the former prefix")
    error, = offered(world, repo)
    assert (error["code"], [rewrite["new"] for rewrite in error["rewrites"]], error["next"]) == (
        "E-CITE-STALE", [f"{P} 29"], "tessr fix"), error
    ok(world.tessr(repo, "fix"), "the next: of the finding")
    assert (repo / NOTES).read_text("utf-8") == f"{P} 29\n"


def test_ac544_a_change_of_the_prefix_and_a_renumbered_section_keep_each_token_s_separator_and_digits(world):
    text = spelled("@ 7\n\n@ 29\n\n@ 0029\n\n@ 29.2\n\n@-29\n")
    repo = fixture(world, SPACE, WIDTH, text=text)
    prefix_changed(world, repo, config(records(SPACE, WIDTH, prefix="REC")))
    assert (repo / NOTES).read_text("utf-8") == text.replace(P, "REC")
    entry = repo / "docs/adr/0029-use-queues.md"
    write_lf(entry, entry.read_text("utf-8").replace("## 2. Details\n\nMore text.\n", "## 3. Other\n\nWords changed.\n"))
    world.commit_all(repo, "section 2 becomes 3")
    ok(world.tessr(repo, "fix", "renumber", "REC-29.2=REC-29.3"), "renumber")
    assert (repo / NOTES).read_text("utf-8") == text.replace(P, "REC").replace("REC 29.2", "REC 29.3")


def test_ac544_without_the_key_a_space_makes_no_token_and_the_argument_is_refused_with_the_written_id(world):
    text = CLEAN.replace(f"{P} 98 {IGNORE} not an id", f"{P} 98")
    repo = declared(world, {**FILES, NOTES: text, **NAMES_FILE}, config(records(WIDTH), NAMES), ("docs/adr",))
    assert findings(world, repo) == [] and tokens_in(world, repo, NOTES, CODE) == [[f"{P}-29"], []]
    assert suggested(world, repo, "brief", f"{P} 29") == f"{P}-0029"


@pytest.mark.parametrize("landed, found", [((), True), (('cite_separator = "either"',), False)], ids=["written", "either"])
def test_ac544_the_key_is_read_from_the_branch_where_it_reads_more_and_else_from_the_default_branch(world, landed, found):
    repo = fixture(world, *landed, text="# Notes\n")
    world.git(repo, "checkout", "-q", "-b", "topic")
    reconfigured(world, repo, config(records(SPACE)))
    write_lf(repo / NOTES, f"{P} 99\n")
    world.commit_all(repo, "read the space")
    assert findings(world, repo) == ([("E-CITE-UNKNOWN", f"{NOTES}:1:1")] if found else [])


def test_ac544_the_ledger_is_that_of_the_registry_without_the_key(world):
    repo, plain = fixture(world, SPACE, WIDTH), fixture(world, name="plain")
    assert ledger_tree(world, repo, "adr") == ledger_tree(world, plain, "adr")


def test_ac544_a_prefix_that_ends_in_a_digit_is_read_with_a_space(world):
    repo = declared(world, {"heads/H2-12.md": "# Twelve\n", NOTES: "H2 12\n\nH212\n"},
                    config(registry("heads", "H2", "{PREFIX}-{n}.md", SPACE)), ("heads",))
    assert citers(world, repo, "H2-12") == {"H2-12": [(NOTES, 1)]}


def test_ac544_beside_an_empty_id_separator_the_written_form_and_the_space_are_read(world):
    repo = declared(world, {"errors/E0277.md": "# Trait\n", NOTES: "E0277\n\nE 277\n\nE 0277\n\nE277\n\nE-277\n"},
                    config(registry("errors", "E", "{PREFIX}{n:04}.md", SPACE, WIDTH, 'id_separator = ""')), ("errors",))
    assert tokens_in(world, repo, NOTES) == [["E0277", "E 277", "E 0277"]]
    assert citers(world, repo, "E 277") == {"E0277": [(NOTES, 1), (NOTES, 3), (NOTES, 5)]}


def test_adr7_a_tab_and_a_number_of_zeros_make_no_token_and_a_word_or_a_line_end_after_one_ends_it(world):
    text = spelled("@\t29\n\n@ 0\n\n@ 000\n\n@ 29 options, @ 7, 29\r\n\r\n@ 7\r\n\n| @ 29 | @ 7 |\n|---|---|\n")
    repo = fixture(world, SPACE, text=text)
    assert tokens_in(world, repo, NOTES) == [[f"{P} 29", f"{P} 7", f"{P} 7", f"{P} 29", f"{P} 7"]]
    assert findings(world, repo) == []


def test_adr7_the_prompt_hint_reads_a_token_with_a_space(world):
    repo = fixture(world, SPACE, WIDTH, text="# Notes\n")
    declare_mcp(world, repo)
    door = Mcp(world, repo)
    try:
        said = door.data("hint", {"text": f"what did {P} 29 decide"})
    finally:
        assert door.close() == 0
    assert [item["address"] for item in said["items"]] == [f"{P}-0029"], said


# -- the ids of other bodies that the trials read falsely ---------------------------------------------------------

BODIES = {"slips": ("SLIP", "docs/template.md", "SLIP 9999", "Name it SLIP 9999. <!-- {} a placeholder -->\n"),
          "rfcs": ("RFC", "docs/allocators.md", "RFC 2119",
                   "In the style of [IETF RFC 2119](https://www.ietf.org/rfc/rfc2119.txt). <!-- {} the IETF's -->\n"),
          "jep": ("JEP", "docs/filters.md", "JEP 290", "There are two kinds of filters in JEP 290. <!-- {} Java's -->\n"),
          "records": (P, "types/coin_test.go", f"{P} 001", f'"IBC denominations ({P} 001)", // {{}} IBC\'s own record\n')}
"""The Registry of each trial, its prefix, the file of one false reading, its token and its line, whose directive's word
is left open."""


def test_ac544_an_id_of_another_body_is_refused_aloud_and_a_directive_takes_it_out(world):
    tables = [registry(key, prefix, "{n:04}-{title}.md", SPACE) for key, (prefix, *_) in BODIES.items()]
    entries = {f"{key}/0044-one.md": "# One\n" for key in BODIES}
    lines = {path: line.format("not a directive:") for _, path, _, line in BODIES.values()}
    repo = declared(world, {**entries, **lines}, config(*tables), tuple(BODIES))
    assert sorted(findings(world, repo)) == sorted(
        ("E-CITE-UNKNOWN", f"{path}:1:{lines[path].index(token) + 1}") for _, path, token, _ in BODIES.values())
    written(world, repo, {path: line.format(IGNORE) for _, path, _, line in BODIES.values()})
    assert findings(world, repo) == []
