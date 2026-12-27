"""AC-579, the exporter's side: a file carries its own reading instructions and index, `README.md`, second of five
members, and `text.md` names what it holds, each root's text after one header line, so an agent with no tool but a
file reader finds each Address's text by the index alone (ADR-30.2.3, amended on 2026-12-13)."""

from __future__ import annotations

import re

from support.kb import graph, public

ROW = re.compile(r"^\| (?P<address>[^|]+?) \| (?P<title>(?:[^|\\]|\\.)*?) \| (?P<state>[^|]*?) \| (?P<lines>[0-9-]*) \| "
                 r"(?P<cites>[^|]*?) \|$")
SCOPED = 'schema = 1\n\n[views.v]\ninclude = ["adr", "tasks", "lexicon"]\nopen = ["lib"]\n'


def index(readme: bytes) -> dict[str, dict[str, str]]:
    """The index's rows by Address, read from `README.md` as an agent reads them: the table after `## Index`."""
    text = readme.decode("utf-8")
    table = text[text.index("## Index\n"):].split("\n\n")[1]
    rows = [ROW.match(line) for line in table.splitlines()[2:]]
    assert all(rows), table
    return {row["address"]: row.groupdict() for row in rows}


def lines(text_md: bytes, span: str) -> bytes:
    """The lines `span` (`<first>-<last>` or `<line>`) of `text.md`, their line endings kept."""
    first, _, last = span.partition("-")
    held = text_md.splitlines(keepends=True)
    return b"".join(held[int(first) - 1:int(last or first)])


def test_ac579_the_index_holds_one_row_per_node_and_its_lines_hold_the_node_s_text(exporter):
    run = exporter.run(public("allow"), "public")
    assert run.code == 0, run.err
    members = run.members()
    assert list(members) == ["manifest.json", "README.md", "nodes.jsonl", "citations.jsonl", "text.md"], list(members)
    rows = index(members["README.md"])
    nodes = run.nodes()
    assert list(rows) == [node["address"] for node in nodes], (list(rows), [node["address"] for node in nodes])
    texts = {node["address"]: run.served(node["address"]) for node in nodes
             if node["parent"] is None and node["text_at"] is not None}
    for node in nodes:
        row = rows[node["address"]]
        assert (row["title"], row["state"]) == (node["title"] or "", node["state"]), (row, node)
        if node["parent"] is None and node["text_at"] is None:
            assert row["lines"] == "", f"a card names no lines: {row}"
            continue
        root = node["address"] if node["parent"] is None else node["address"].split(".")[0]
        expected = texts[root] if node["parent"] is None else texts[root][node["within"][0]:node["within"][1]]
        read = lines(members["text.md"], row["lines"])
        assert read.rstrip(b"\n") == expected.rstrip(b"\n"), (node["address"], row["lines"], read, expected)


def test_ac579_a_retired_entry_under_history_unset_is_a_card_row_with_no_lines(exporter):
    run = exporter.run(public("allow"), "public")
    rows = index(run.members()["README.md"])
    assert rows["ADR-3"]["state"] == "retired" and rows["ADR-3"]["lines"] == "", rows["ADR-3"]
    adr_3 = next(node for node in run.nodes() if node["address"] == "ADR-3")
    assert (adr_3["text_at"], adr_3["line_at"], adr_3["text_bytes"]) == (None, None, 0), adr_3


def test_ac579_a_card_allow_keeps_is_a_row_with_its_title_and_state_and_redact_writes_no_row(exporter):
    allowed = index(exporter.run(public("allow"), "public").members()["README.md"])
    assert (allowed["ADR-2"]["title"], allowed["ADR-2"]["state"], allowed["ADR-2"]["lines"]) == (
        "Secret plan", "bound", ""), allowed["ADR-2"]
    redacted = index(exporter.run(public("redact"), "public", out="r.kb.zip").members()["README.md"])
    assert "ADR-2" not in redacted and "WORD-2" not in redacted, sorted(redacted)


def test_ac579_the_cites_cell_names_the_shown_addresses_a_node_cites(exporter):
    run = exporter.run(public("remove"), "public")
    rows = index(run.members()["README.md"])
    cited = {line["node"]: line["to"] for line in run.citations()}
    assert rows["ADR-1.1"]["cites"] == cited["ADR-1.1"] == "WORD-1", (rows["ADR-1.1"], cited)
    assert all(rows[address]["cites"] == "" for address in rows if address not in cited), rows


def test_ac579_the_readme_names_the_project_commit_date_view_and_prefixes_and_the_rules_of_answering(exporter):
    # refs: AC-579
    run = exporter.run(public("allow"), "public")
    readme = run.members()["README.md"].decode("utf-8")
    source = graph("view")
    assert (f"| {source['project']} | {source['scope']} | {source['coordinate']['commit']} | {source['committed']} "
            "| public | yes |") in readme, readme
    titles = {kind["prefix"]: kind["title"] for kind in source["kinds"]}
    assert f"| ADR | {titles['ADR']} |" in readme and f"| WORD | {titles['WORD']} |" in readme, readme
    assert "| JOB |" not in readme, "a prefix the file holds no node of is listed"
    assert ('"not in this knowledge base: its repository never allocated it, or this file\'s view does not show it"'
            in readme.replace("\n", " ")), readme
    assert "never that it does not exist" in readme.replace("\n", " ")
    assert "`[withheld]` stands where the view withheld something" in readme
    [cut] = [line for line in readme.replace("\n", " ").split(". ") if "words alone" in line]
    assert "plain words" in cut and "`[withheld]`" in cut, cut
    assert "This knowledge base is a view: it answers only what its owner chose to show" in readme


def test_ac579_a_file_that_withholds_nothing_carries_no_view_sentence(exporter):
    run = exporter.run('schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n', "all")
    assert run.code == 0 and run.manifest()["stamp"]["view"]["withholds"] is False, run.err
    readme = run.members()["README.md"].decode("utf-8")
    assert "This knowledge base is a view" not in readme and "| all | no |" in readme, readme


def test_ac579_every_foreign_citation_has_one_row_with_its_verdict_and_the_commit_it_was_judged_at(exporter):
    source = graph("scoped-dec1")
    run = exporter.run(SCOPED, "v", answer="scoped-dec1")
    assert run.code == 0, run.err
    readme = run.members()["README.md"].decode("utf-8")
    tip = source["scopes"]["lib"]["tip"]
    foreign = [line for line in run.citations() if line["scope"] != source["scope"]]
    assert foreign, run.citations()
    table = readme[readme.index("## Citations of other repositories\n"):]
    for line in foreign:
        assert f"| {line['root']} | {line['span']} | {line['verdict']} | {tip} |" in table, (line, table)
    assert len(table.strip().splitlines()) == 4 + len(foreign), table
    cells = [row["cites"] for row in index(run.members()["README.md"]).values()]
    assert not any("DEC-1" in cell for cell in cells), f"a foreign Address stands in the index's Cites cells: {cells}"


def test_ac579_a_title_holding_a_bar_is_escaped_in_its_cell(exporter):
    barred = graph("view")
    word = next(node for node in barred["nodes"] if node["address"] == "WORD-1")
    word["title"] = "Ledger | book"
    run = exporter.run(public("remove"), "public", answer=barred)
    assert run.code == 0, run.err
    assert index(run.members()["README.md"])["WORD-1"]["title"] == "Ledger \\| book"
