"""AC-261: brief, the language server, the MCP door and the prompt hint serve name citations (ADR-23.2.1), on the names
fixture of AC-252 (`support.names`: "Ledger" is `GLOBAL-2`,
"Acceptance criteria" `GLOBAL-3`).

The matcher itself, which line cites which entry, is AC-252's (`test_naming_prose.py`, beside it); this file holds
what every reader of the one citation table does with a name row once it is there. Each door is driven as a client
drives it: `tessr brief` and `tessr system hint` on the command line, `tessr system lsp` over framed JSON-RPC, `tessr system mcp` over its
tools. The token of a retired name is read on AC-256's branch `rename`, its row edited to declare
"Allocation ledger" in the working tree, where the name resolves while it is drafted (ADR-23.2.4).

`docs/a.md` (`WRITTEN`) holds one citation per line, so a citer listed twice cannot hide behind a second citation of
its line: the name `Ledger` on line 3, the name "Acceptance criteria" split across lines 5 and 6 with spaces on both
sides of the line ending (N6), and the address `GLOBAL-2` on line 8."""

from __future__ import annotations

from pathlib import Path

from support.hint import hook_answer
from support.lsp import Session, uri_path
from support.mcp import Mcp, declare_mcp
from support.names import NUMBER, names_fixture, refusal
from support.world import write_lf
from tessr.doors import hint

A = "docs/a.md"
NAMES = "docs/names.md"
LEDGER = f"GLOBAL-{NUMBER['Ledger']}"
CRITERIA = f"GLOBAL-{NUMBER['Acceptance criteria']}"
SPLIT = "Acceptance  \n  criteria"
"""The split name's span exactly as written: two spaces before the line ending, two after it."""
WRITTEN = f"# A\n\nThe Ledger records it.\n\n{SPLIT.split(chr(10))[0]}\n{SPLIT.split(chr(10))[1]} are listed\n\n" \
          f"`{LEDGER}` too.\n"
NAME_LINE, SPLIT_LINE, ADDRESS_LINE = 3, 5, 8
"""1-based lines of `WRITTEN`: the name `Ledger`, the split name's first line, and the number `GLOBAL-2` quoted in a
code span, which cites nothing: a name is cited by its name, never its number (ADR-23.2.10)."""
UNBOUND = "Knowledge base index"
"""A name a row declares in the working tree and no ledger row binds: it cites nothing."""


def written(world, name: str = "repo") -> Path:
    repo = names_fixture(world, name)
    write_lf(repo / A, WRITTEN)
    world.commit_all(repo, "the Ledger by name and by address, and Acceptance criteria split across a line ending")
    return repo


def row_line(repo: Path, name: str) -> int:
    """The 1-based line of the declaring row whose first cell is `name`, read from the file itself."""
    lines = (repo / NAMES).read_text("utf-8").split("\n")
    return next(number for number, line in enumerate(lines, start=1) if line.startswith(f"| {name} |"))


def declare_unbound(repo: Path) -> None:
    """`UNBOUND` declared by a row appended to the working tree's declaring file, never minted, and written in prose on
    `docs/a.md`'s line 10: the longer name holds its span from "Knowledge base" (N7), and binds nothing."""
    with open(repo / NAMES, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(f"| {UNBOUND} |  |  |\n")
    write_lf(repo / A, WRITTEN + f"\nthe {UNBOUND}\n")


def brief_json(world, repo: Path, argument: str) -> dict:
    answer = world.tessr(repo, "brief", argument, "--json")
    assert answer.code == 0, f"brief {argument!r}: {answer.out}{answer.err}"
    return answer.json()


def citers_of(answer: dict) -> list[tuple[str, int, str, str | None]]:
    """Every citer `brief --json` lists, in its order: (path, line, kind, span)."""
    return [(citer["path"], citer["line"], citer["kind"], citer.get("span")) for group in answer["cited_by"]
            for citer in group["citers"]]


def body(output: str) -> list[str]:
    """A text brief without its stamp, one line (AC-319), and its resolution line."""
    lines = output.split("\n")
    assert [line.split(": ", 1)[0] for line in lines[:2]] == ["stamp", "resolved"], output
    return lines[2:]


# -- brief ----------------------------------------------------------------------------------------------------------

def test_ac261_brief_of_a_name_its_lowercase_form_and_its_address_print_one_body(world):
    repo = written(world)
    answers = {argument: world.tessr(repo, "brief", argument) for argument in ("Ledger", "ledger", LEDGER)}
    for argument, answer in answers.items():
        assert answer.code == 0 and answer.err == "", f"brief {argument}: {answer.out}{answer.err}"
    assert body(answers["ledger"].out) == body(answers["Ledger"].out), answers["ledger"].out
    assert body(answers[LEDGER].out) == body(answers["Ledger"].out), answers[LEDGER].out
    shown = body(answers["Ledger"].out)
    assert f'  {A}:{NAME_LINE} · not in a numbered document · by name "Ledger"' in shown, answers["Ledger"].out
    assert not any(line.startswith(f"  {A}:{ADDRESS_LINE}") for line in shown), answers["Ledger"].out


def test_brief_lists_each_name_citer_once_by_its_one_path(world):
    """`brief` reads every citer, by address and by name, from the one map (`Graph.citers`); a second path for name
    citers lists one twice, and a path that drops them lists none."""
    repo = written(world)
    for argument in ("Ledger", LEDGER):
        assert citers_of(brief_json(world, repo, argument)) == [(A, NAME_LINE, "name", "Ledger")], argument
    assert citers_of(brief_json(world, repo, "Acceptance criteria")) == [(A, SPLIT_LINE, "name", SPLIT)]


def test_a_split_name_is_shown_as_one_line_in_text_and_as_written_in_json(world):
    repo = written(world)
    shown = world.tessr(repo, "brief", "Acceptance criteria")
    assert shown.code == 0, shown.out + shown.err
    assert f'  {A}:{SPLIT_LINE} · not in a numbered document · by name "Acceptance criteria"' in body(shown.out), shown.out
    assert citers_of(brief_json(world, repo, CRITERIA))[0][3] == SPLIT, "JSON carries the span exactly as written"


def test_brief_term_names_the_global_registry_it_compared_and_the_near_name(world):
    repo = written(world)
    refused = world.tessr(repo, "brief", "Ledgerz", "--json")
    assert refusal(refused) == (
        1, "E-BRIEF-TERM", "no name of the global registry global (docs/names.md, 11 names bound) is the argument or "
                           'has its slug "ledgerz", and the argument is not an address of a declared prefix'), \
        refused.out
    error = refused.error()
    assert [item["address"] for item in error["suggestions"]] == ["GLOBAL-2"], error
    assert error["next"] == "tessr brief Ledger", error


# -- the language server --------------------------------------------------------------------------------------------

LEGEND_TYPE, OPENS = 0, 0
DANGLING = 9
"""The 0-based line of an address the ledger never granted, appended below `WRITTEN`'s last line and a blank one."""


def tokens(session: Session, path: str) -> list[tuple[int, int, int, int, int]]:
    """`textDocument/semanticTokens/full` decoded: (0-based line, column, length, type, modifiers), in order."""
    data = session.request("textDocument/semanticTokens/full",
                           {"textDocument": {"uri": (session.repo / path).as_uri()}})["data"]
    assert len(data) % 5 == 0, data
    decoded, line, column = [], 0, 0
    for index in range(0, len(data), 5):
        line_delta, start_delta, length, kind, modifiers = data[index:index + 5]
        line += line_delta
        column = column + start_delta if line_delta == 0 else start_delta
        decoded.append((line, column, length, kind, modifiers))
    return decoded


def span(start: tuple[int, int], end: tuple[int, int]) -> dict:
    return {"start": {"line": start[0], "character": start[1]}, "end": {"line": end[0], "character": end[1]}}


def located(found: list[dict] | None) -> list[tuple[str, dict]]:
    return [(uri_path(item["uri"]).name, item["range"]) for item in found or []]


def references(session: Session, line: int, character: int) -> list[tuple[str, dict]]:
    return located(session.request("textDocument/references",
                                   {**session.at(A, line, character), "context": {"includeDeclaration": True}}))


def test_ac261_hover_definition_and_references_on_a_name(world):
    """Hover on `Ledger`, its card headed `Ledger`, definition at the declaring row's line, and references
    listing the declaration and every name Citation of its Entry; the number in a code span cites nothing."""
    repo = written(world)
    declaring = row_line(repo, "Ledger") - 1
    session = Session(world, repo)
    try:
        session.open(A)
        by_name = (NAME_LINE - 1, 5)
        hovered = session.request("textDocument/hover", session.at(A, *by_name))
        assert hovered is not None and hovered["contents"]["value"].splitlines()[0] == "**Ledger**", hovered
        assert hovered["range"] == span((NAME_LINE - 1, 4), (NAME_LINE - 1, 10)), hovered
        defined = session.request("textDocument/definition", session.at(A, *by_name))
        assert (uri_path(defined["uri"]).name, defined["range"]) == (
            "names.md", span((declaring, 0), (declaring, 0))), f"the declaring row's line: {defined}"
        assert references(session, *by_name) == [("names.md", span((declaring, 0), (declaring, 0))),
                                                  ("a.md", span((NAME_LINE - 1, 4), (NAME_LINE - 1, 10)))]
    finally:
        session.close()


MORE_CITERS = {"README.md": "# Readme\n\nThe Ledger and the Ledger again.\n",
               "docs/b.md": "# B\n\nOn the Ledger, then the Ledger.\n\nOnly the Ledger.\n"}
"""Two more files citing the Ledger by its name, committed beside `docs/a.md`: `README.md`, which sorts before `docs/`
by UTF-8 bytes, and `docs/b.md`, each holding two Citations on one line, so the column breaks each tie."""


def test_ac261_references_on_a_name_list_every_citation_by_path_line_and_column_at_its_token_s_range(world):
    """References on `Ledger` in `docs/a.md`, without the declaration: every name Citation of its Entry, in
    the order (path as UTF-8 bytes, line, column) the test writes out, each range equal to the semantic token the
    file's own `semanticTokens/full` gives at its start."""
    repo = written(world)
    for rel, content in MORE_CITERS.items():
        write_lf(repo / rel, content)
    world.commit_all(repo, "more citations of the Ledger")
    expected = [("README.md", 2, 4, 6), ("README.md", 2, 19, 6), (A, NAME_LINE - 1, 4, 6),
                ("docs/b.md", 2, 7, 6), ("docs/b.md", 2, 24, 6), ("docs/b.md", 4, 9, 6)]
    session = Session(world, repo)
    try:
        found = session.request("textDocument/references", {**session.at(A, NAME_LINE - 1, 5),
                                                             "context": {"includeDeclaration": False}})
        listed = [(uri_path(item["uri"]).relative_to(repo).as_posix(), item["range"]) for item in found]
        assert [(path, where["start"]["line"], where["start"]["character"]) for path, where in listed] == [
            (path, line, column) for path, line, column, _ in expected], listed
        token_of = {path: {(line, column): length for line, column, length, _, _ in tokens(session, path)}
                    for path in {path for path, _, _, _ in expected}}
        for (path, where), (_, line, column, length) in zip(listed, expected):
            assert token_of[path].get((line, column)) == length, (path, line, column, token_of[path])
            assert where == span((line, column), (line, column + length)), (path, where)
    finally:
        session.close()


def test_ac261_references_on_a_split_name_range_from_its_first_code_point_to_its_last(world):
    """The Citation of "Acceptance criteria" split across `docs/a.md`'s lines 5 and 6: its reference starts at the
    first token's start, on "A", and ends at the second token's end, after the last "a", the spaces on both sides of
    the line ending inside."""
    repo = written(world)
    first, second = SPLIT_LINE - 1, SPLIT_LINE
    lines = WRITTEN.split("\n")
    session = Session(world, repo)
    try:
        split = [token[:3] for token in tokens(session, A) if token[0] in (first, second)]
        assert [token[0] for token in split] == [first, second], split
        (_, start, _), (_, column, length) = split
        assert lines[first][start] == "A" and lines[second][column + length - 1] == "a", split
        found = session.request("textDocument/references", {**session.at(A, second, column + 1),
                                                             "context": {"includeDeclaration": False}})
        assert [(uri_path(item["uri"]).relative_to(repo).as_posix(), item["range"]) for item in found] == [
            (A, span((first, start), (second, column + length)))], found
    finally:
        session.close()


def test_a_split_name_has_one_range_and_one_token_per_line(world):
    repo = written(world)
    declaring = row_line(repo, "Acceptance criteria") - 1
    first, second = SPLIT_LINE - 1, SPLIT_LINE
    whole = span((first, 0), (second, 10))
    session = Session(world, repo)
    try:
        session.open(A)
        for at in ((first, 3), (second, 4)):
            hovered = session.request("textDocument/hover", session.at(A, *at))
            assert hovered is not None and hovered["range"] == whole, (at, hovered)
            assert references(session, *at) == [("names.md", span((declaring, 0), (declaring, 0))), ("a.md", whole)], \
                at
        found = tokens(session, A)
        assert [token[:3] for token in found] == [(NAME_LINE - 1, 4, 6), (first, 0, 10), (second, 2, 8)], found
        assert {token[3:] for token in found} == {(LEGEND_TYPE, OPENS)}, \
            f"every line of a name carries the token its entry gets: {found}"
    finally:
        session.close()


def test_a_declared_name_no_ledger_row_binds_has_no_token_and_no_reference(world):
    repo = written(world)
    declare_unbound(repo)
    line = 9
    session = Session(world, repo)
    try:
        session.open(A)
        found = [token[:3] for token in tokens(session, A)]
        assert found == [(NAME_LINE - 1, 4, 6), (SPLIT_LINE - 1, 0, 10), (SPLIT_LINE, 2, 8)], \
            f"an unbound name cites nothing, the bound ones still do: {found}"
        assert session.request("textDocument/hover", session.at(A, line, 8)) is None
        assert references(session, line, 8) == []
    finally:
        session.close()


def test_ac261_a_rename_on_a_name_is_refused_with_the_span_on_one_line(world):
    repo = written(world)
    session = Session(world, repo)
    try:
        session.open(A)
        for method, params, at, shown, address in (
                ("textDocument/prepareRename", {}, (NAME_LINE - 1, 5), "Ledger", LEDGER),
                ("textDocument/rename", {"newName": "Journal"}, (SPLIT_LINE, 4), "Acceptance criteria", CRITERIA)):
            answer = session.call(method, {**session.at(A, *at), **params})
            assert "error" in answer, (method, answer)
            data = answer["error"]["data"]
            assert (data["code"], data["location"], data["message"], data["next"]) == (
                "E-LSP-RENAME", f"{A}:{at[0] + 1}:{at[1] + 1}",
                f'"{shown}" is a declared name of {address}: a name is never renamed by an edit',
                "a name changes only by a ledger act, and the language server writes no ledger: "
                f'tessr retire --name "{shown}" --by "<new name>"; then write "<new name>" in the name\'s row, and '
                "rewrite its citations: tessr fix name --plan"), (method, data)
            assert "\n" not in data["message"], data
        assert (repo / A).read_text("utf-8") == WRITTEN, "the language server writes nothing"
    finally:
        session.close()


def test_ac261_a_retired_name_the_working_tree_stops_declaring_is_deprecated_never_refused_and_no_diagnostic(world):
    """A dangling address on line 10 makes the file's diagnostics published, so their absence at the name is read from
    a publish that happened, never from a silence."""
    repo = written(world)
    world.git(repo, "checkout", "-q", "-b", "rename")
    act = world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Allocation ledger", "--json")
    assert act.code == 0, act.out + act.err
    write_lf(repo / NAMES, (repo / NAMES).read_text("utf-8").replace("| Ledger |", "| Allocation ledger |"))
    write_lf(repo / A, WRITTEN + "\nNever granted: DEC-99.\n")
    session = Session(world, repo)
    try:
        uri = session.open(A)
        published = session.diagnostics(uri)
        modifiers = session.capabilities["semanticTokensProvider"]["legend"]["tokenModifiers"]
        deprecated, refused = 1 << modifiers.index("deprecated"), 1 << modifiers.index("refused")
        found = tokens(session, A)
    finally:
        session.close()
    names = found[:3]
    assert [token[:3] for token in found] == [(NAME_LINE - 1, 4, 6), (SPLIT_LINE - 1, 0, 10), (SPLIT_LINE, 2, 8),
                                              (DANGLING, 15, 6)], found
    assert names[0][4] & deprecated and not any(token[4] & refused for token in names), \
        f"the retired name's token is deprecated, and no name token is refused: {found}"
    assert not any(token[4] & deprecated for token in found[1:]), f"only the retired name is deprecated: {found}"
    assert [(item["code"], item["range"]["start"]["line"]) for item in published] == [("E-CITE-UNKNOWN", DANGLING)], \
        f"the file's one diagnostic is the dangling address's, none stands at the retired name: {published}"


# -- the MCP door ---------------------------------------------------------------------------------------------------

def test_ac261_mcp_citers_lists_the_name_citers_brief_lists_with_kind_and_span(world):
    repo = written(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    try:
        ledger = session.data("citers", {"address": LEDGER})["citers"]
        assert ledger == [
            {"path": A, "address": LEDGER, "entry": LEDGER, "kind": "name", "span": "Ledger",
             "range": {"line": NAME_LINE, "start": 4, "end": 10}}], ledger
        named = {(item["path"], item["range"]["line"], item["span"]) for item in ledger if item["kind"] == "name"}
        briefed = {(path, line, written_span) for path, line, kind, written_span
                   in citers_of(brief_json(world, repo, LEDGER)) if kind == "name"}
        assert named == briefed, (named, briefed)
        criteria = session.data("citers", {"address": CRITERIA})["citers"]
        assert criteria == [{"path": A, "address": CRITERIA, "entry": CRITERIA, "kind": "name", "span": SPLIT,
                             "range": {"line": SPLIT_LINE, "start": 0, "end_line": SPLIT_LINE + 1, "end": 10}}], \
            criteria
    finally:
        assert session.close() == 0


def test_mcp_cites_items_are_one_per_entry_with_no_kind(world):
    repo = written(world)
    [decision] = (repo / "docs/dec").glob("*.md")
    write_lf(decision, decision.read_text("utf-8") + f"\nThe Ledger, {LEDGER} and the Ledger again.\n")
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    try:
        cited = session.data("cites", {"address": "DEC-1"})["cites"]
        assert [item["address"] for item in cited] == [LEDGER], cited
        assert "kind" not in cited[0] and "span" not in cited[0], cited
    finally:
        assert session.close() == 0


# -- the prompt hint ------------------------------------------------------------------------------------------------

def hinted(world, repo: Path, prompt: str) -> list[tuple[str, str | None, str, str | None]]:
    answer = world.tessr(repo, "system", "hint", prompt, "--json")
    assert answer.code == 0 and answer.err == "", f"hint {prompt!r}: {answer.out}{answer.err}"
    return [(item["address"], item["title"], item["class"], item["why"]) for item in answer.json()["items"]]


def test_ac261_the_hint_names_a_global_entry_in_the_name_class(world):
    repo = written(world)
    assert hinted(world, repo, "what is the allocation record, the ledger?") == [
        (LEDGER, "Ledger", "name", 'name "ledger"')]
    assert hinted(world, repo, "the acceptance criteria, also called ac") == [
        (CRITERIA, "Acceptance criteria", "name", 'name "acceptance criteria"')], \
        "an entry is one item, the longer of its names first"
    assert hinted(world, repo, "acceptance criteria and AC") == [
        (CRITERIA, "Acceptance criteria", "name", 'name "acceptance criteria"')], \
        "the entry of \"Acceptance criteria\" is named once, by its primary name and its alias alike"


def test_a_global_address_in_a_prompt_is_in_the_address_class(world):
    repo = written(world)
    assert hinted(world, repo, f"is {LEDGER} the ledger?") == [(LEDGER, "Ledger", "address", None)]


def test_ac261_the_hints_notice_names_the_ledger_by_its_name(world):
    """The hook's notice, its `systemMessage`, holds `"ledger"`, the name as the prompt wrote it, and no number. The door
    is run as every test of what it prints runs it (`support.hint`), its deadline lifted, and made to lose its whole
    second before it asks, as a loaded runner made it lose it (public run 48621082828, Windows, 8 workers): what it
    prints never reads the machine's load."""
    repo = written(world)
    prompt = "what is the allocation record, the ledger?"
    assert hinted(world, repo, prompt) == [(LEDGER, "Ledger", "name", 'name "ledger"')]
    answer = hook_answer(world, repo, prompt, lost=hint.DEADLINE_SECONDS)
    assert answer["systemMessage"] == 'tessr: 1 relevant: "ledger"', answer


# -- a row of a text-keyed file registry ----------------------------------------------------------------------------

GLOSSARY = """
[registries.glo]
prefix = "GLO"
title = "Glossary"
counter_start = 1

[registries.glo.storage]
kind = "file"
path = "docs/glossary.md"

[registries.glo.rows]
on = "table"
column = "Term"
key = "text"
"""


def test_ac261_a_row_keyed_ledger_collides_with_no_name_and_brief_ledger_answers_the_names_entry(world):
    """A File registry keyed by text holds a row keyed `ledger`, adopted as `GLO-1`: `check` finds nothing, and
    `tessr brief ledger` answers the Entry of "Ledger", its one name citer `docs/a.md`'s."""
    from support.names import GLOBAL_REGISTRIES, NAMES_REGISTRIES

    repo = written(world)
    world.write_config(repo, NAMES_REGISTRIES + GLOSSARY + GLOBAL_REGISTRIES, remote="")
    write_lf(repo / "docs/glossary.md", "# Glossary\n\n| Term | Meaning |\n|---|---|\n| ledger | the record |\n")
    world.commit_all(repo, "a glossary whose row is keyed ledger")
    world.first_ledgers(repo, "glo")
    adopted = world.tessr(repo, "adopt", "docs/glossary.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    assert [(row["id"], row["path"]) for registry in adopted.json()["registries"] for row in registry["adopted"]] == [
        ("GLO-1", "docs/glossary.md#ledger")], adopted.out
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, checked.json()["errors"]) == (0, []), checked.out
    answer = brief_json(world, repo, "ledger")
    assert answer["node"]["address"] == LEDGER, answer["node"]
    assert citers_of(answer) == [(A, NAME_LINE, "name", "Ledger")], answer["cited_by"]
