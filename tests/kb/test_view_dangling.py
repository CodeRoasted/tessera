"""AC-329: a Citation or a link that leaves a view is blocked, removed, allowed or redacted as the view declares, and
blocked when it declares nothing (ADR-30.2.5). On the view fixture's canned graph and `public.toml` (`ADR-2` and
`Vault` withheld), and on the scoped fixture's, whose foreign citations stay open, leave or are kept; as amended on
2026-12-13, `Vault` is a Citation of a withheld Global entry and meets `dangling`, and a tree `check` refuses is refused
`E-KB-CHECK` first.

This repository reads its tests' text whole: a token of the scoped fixture's scope is spelled with `SEP`."""

from __future__ import annotations

import pytest

from support.kb import graph, public, rewritten

SEP = "::"
DEC_1, DEC_9 = f"lib{SEP}DEC-1", f"lib{SEP}DEC-9"


def source(address: str, name: str = "view") -> bytes:
    return next(node for node in graph(name)["nodes"] if node["address"] == address)["text"].encode("utf-8")


@pytest.mark.parametrize("dangling", [None, "block"])
def test_ac329_with_no_policy_or_block_the_export_fails_and_lists_seven_citations_vault_among_them(exporter, dangling):
    run = exporter.run(public(dangling), "public")
    assert run.code == 1 and "error[E-KB-DANGLING]" in run.err, run.err
    assert not run.file.exists(), "a blocked export wrote a file"
    listed = [line.strip().split("  ") for line in run.err.splitlines() if line.startswith("    ")]
    assert [tuple(words) for words in listed] == [
        ("ADR-1.1", "docs/adr/ADR-001-the-public-decision.md:5", "address ADR-2"),
        ("ADR-1.1", "docs/adr/ADR-001-the-public-decision.md:6", "link [the plan](ADR-002-secret-plan.md)"),
        ("ADR-1.1", "docs/adr/ADR-001-the-public-decision.md:8", "link [plan]: ADR-002-secret-plan.md"),
        ("ADR-1.2", "docs/adr/ADR-001-the-public-decision.md:12", "address ADR-2"),
        ("ADR-3", "(no file)", "successor ADR-2"),
        ("ADR-1.1", "docs/adr/ADR-001-the-public-decision.md:5", "name Vault"),
        ("ADR-1.1", "docs/adr/ADR-001-the-public-decision.md:6", "address JOB-2"),
    ], run.err
    assert "lexicon (registry): 1 citation from 1 shown entry\n  WORD-2  1\n" in run.err, run.err


def test_ac329_remove_keeps_address_bytes_drops_links_and_every_edge(exporter):
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    assert served.count(b"ADR-2") == 2 and b"JOB-2 carries it" in served, served
    assert b"Read the plan, then [plan][plan];" in served, served
    assert b"[plan]: " not in served and b"carries it.\n\n\n## 2. Inner" in served, served
    assert b"the Ledger keeps the Vault." in served, served
    citations = run.citations()
    assert not [line for line in citations if line["to"] in ("ADR-2", "WORD-2", "JOB-2")], citations
    adr_3 = next(node for node in run.nodes() if node["address"] == "ADR-3")
    assert "superseded_by" not in adr_3 and "superseded_by" not in adr_3["resolve"], adr_3


CARD = {"path": None, "line": None, "resolve": None, "text_bytes": 0, "text_at": None, "line_at": None,
        "whole": False}
"""What a card `allow` keeps holds of a withheld Entry beside its Address, title, Registry, kind and state: no path, line,
`resolve`, text or place in `text.md` (ADR-30.2.5)."""


def test_ac329_allow_keeps_addresses_and_names_with_a_card_each_and_a_link_as_its_words(exporter):
    # refs: AC-329, ADR-30.2.5
    run = exporter.run(public("allow"), "public")
    assert run.code == 0, run.err
    removed = exporter.run(public("remove"), "public", out="removed.kb.zip")
    assert run.served("ADR-1") == removed.served("ADR-1") != source("ADR-1"), run.served("ADR-1")
    kept = {(line["node"], line["kind"], line["to"]) for line in run.citations()}
    assert {("ADR-1.1", "address", "ADR-2"), ("ADR-1.1", "name", "WORD-2"),
            ("ADR-1.1", "address", "JOB-2"), ("ADR-1.2", "address", "ADR-2")} <= kept, kept
    assert not [line for line in kept if line[1:] == ("link", "ADR-2")], kept
    cards = {node["address"]: node for node in run.nodes() if node["address"] in ("ADR-2", "WORD-2", "JOB-2")}
    assert sorted(cards) == ["ADR-2", "JOB-2", "WORD-2"], run.nodes()
    by_address = {node["address"]: node for node in graph("view")["nodes"]}
    for address, card in cards.items():
        node = by_address[address]
        assert card == {**{key: node[key] for key in ("address", "title", "registry", "kind", "parent", "state")},
                        **CARD}, card
    assert not [node for node in run.nodes() if (node["parent"] or "").startswith(("ADR-2", "WORD-2", "JOB-2"))]
    adr_3 = next(node for node in run.nodes() if node["address"] == "ADR-3")
    assert [hop["address"] for hop in adr_3["superseded_by"]] == ["ADR-2"], adr_3
    text = run.members()["text.md"]
    assert source("ADR-2") not in text and b"ADR-2 \xc2\xb7" not in text, text
    assert run.manifest()["stamp"]["view"]["withholds"] is True, run.manifest()["stamp"]
    assert "lexicon" in {kind["registry"] for kind in run.manifest()["registries"]}
    assert "tasks" not in {kind["registry"] for kind in run.manifest()["registries"]}, \
        "a card's Registry is listed only when the view shows a node of it (ADR-30.2.6)"
    assert "| ADR-2 | Secret plan | bound |  |  |" in run.members()["README.md"].decode("utf-8")


def test_adr30_2_5_allow_cards_a_successor_no_citation_names_and_no_section_of_a_shown_entry(exporter):
    """A withheld successor is a card under `allow` though no Citation names it; a kept Citation of a withheld
    section of a shown Entry keeps its edge, and the Entry keeps its own line, never a card's."""
    hop = exporter.run('schema = 1\n\n[views.v]\ninclude = ["ADR-3"]\ndangling = "allow"\n', "v")
    assert hop.code == 0, hop.err
    assert [node["address"] for node in hop.nodes()] == ["ADR-2", "ADR-3"], hop.nodes()
    assert {key: next(node for node in hop.nodes() if node["address"] == "ADR-2")[key] for key in CARD} == CARD
    answer = rewritten(graph("view"), {}, {"ADR-1": "\nIts inner part, ADR-1.2, says it.\n"})
    written = next(line for line in answer["citations"] if line["span"] == "JOB-2")
    text = next(node for node in answer["nodes"] if node["address"] == "ADR-1")["text"].encode("utf-8")
    at = text.rindex(b"ADR-1.2")
    answer["citations"].append({**written, "node": "ADR-1", "span": "ADR-1.2", "to": "ADR-1.2", "within": [at, at + 7],
                                "range": {**written["range"], "line": 15}})
    section = exporter.run(public("allow", exclude='["ADR-2", "Vault", "ADR-1.2"]').replace(
        'exclude = ["ADR-2", "Vault"]\n', ""), "public", answer=answer, out="s.kb.zip")
    assert section.code == 0, section.err
    adr_1 = next(node for node in section.nodes() if node["address"] == "ADR-1")
    assert adr_1["text_bytes"] > 0 and adr_1["path"] is not None, adr_1
    assert ("ADR-1", "ADR-1.2") in {(line["node"], line["to"]) for line in section.citations()}
    assert "ADR-1.2" not in {node["address"] for node in section.nodes()}


REDACTED = (b"This decision answers [withheld] in a sentence, and the Ledger keeps the [withheld].\n"
            b"Read [withheld], then [plan][plan]; [withheld] carries it.\n\n\n## 2. Inner\n\n"
            b"The inner part cites [withheld] again.\n")
"""`ADR-1`'s served text under `redact`, from its first section's sentence on: every Address and name Citation of a
withheld target one marker, the whole inline link one too, the reference definition cut with its line ending."""


def test_the_file_an_import_serves_under_redact_is_written_and_names_no_withheld_entry(exporter):
    """AC-332's file, the exporter's half: `public.toml` with `dangling = "redact"` exports from the view fixture, its
    `adr` entries `ADR-1` and `ADR-3`, no line naming `ADR-2`, and no counter that would tell how many numbers exist."""
    run = exporter.run(public("redact"), "public")
    assert run.code == 0, run.err
    assert [node["address"] for node in run.nodes() if node["registry"] == "adr" and node["parent"] is None] == [
        "ADR-1", "ADR-3"], run.nodes()
    assert {kind["registry"]: kind["counter"] for kind in run.manifest()["registries"]} == {"adr": None,
                                                                                        "lexicon": None}
    assert b"ADR-2" not in run.members()["nodes.jsonl"] and b"ADR-2" not in run.members()["citations.jsonl"]


def test_ac329_redact_marks_each_token_and_each_whole_link_cuts_the_definition_and_drops_every_edge(exporter):
    run = exporter.run(public("redact"), "public")
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    assert served.endswith(REDACTED), served
    assert served[:-len(REDACTED)] == source("ADR-1")[:source("ADR-1").index(b"This decision")], served
    citations = run.citations()
    assert not [line for line in citations if line["to"] in ("ADR-2", "WORD-2", "JOB-2")], citations
    assert [line["span"] for line in citations if line["root"] == "ADR-1"] == ["Ledger"], citations
    for line in citations:
        text = run.served(line["root"])
        assert text[line["within"][0]:line["within"][1]].decode("utf-8") == line["span"], line
    assert not [node for node in run.nodes() if node["address"] in ("ADR-2", "WORD-2", "JOB-2")], run.nodes()
    adr_1 = next(node for node in run.nodes() if node["address"] == "ADR-1")
    assert adr_1["whole"] is False and adr_1["resolve"]["lines"] is None and adr_1["resolve"]["bytes"] is None, adr_1
    assert {line["range"] for line in citations if line["root"] == "ADR-1"} == {None}, citations


def test_ac329_remove_cuts_lines_alone_and_every_within_slices_what_it_names(exporter):
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    served, original = run.served("ADR-1"), source("ADR-1")
    assert original.count(b"\n") - served.count(b"\n") == 1, served
    for line in run.citations():
        text = run.served(line["root"])
        assert text[line["within"][0]:line["within"][1]].decode("utf-8") == line["span"], line
    for node in run.nodes():
        if node["kind"] == "section":
            text = run.served(node["parent"])
            heading = text[node["within"][0]:node["within"][1]].split(b"\n")[0]
            assert heading.endswith(node["title"].encode("utf-8")), (node, heading)
    assert not [line for line in run.citations() if line["root"] == "ADR-2"], run.citations()


SCOPED = 'schema = 1\n\n[views.v]\ninclude = ["adr", "tasks", "lexicon"]\n'


def checked(name: str) -> dict:
    """The scoped fixture's canned graph as AC-329's amendment of 2026-12-13 reads it: its refused `DEC-9` named in the
    ignore list, so that `check` passes the tree (`verdict` exit 0) and the graph still lists the Citation as refused.
    The canned graph holds the verdict today's engine gives, which cannot ignore a foreign finding: its ignore list
    keys an addressed finding by the local citations' tokens alone."""
    held = graph(name)
    held["verdict"] = {"exit": 0, "findings": 0, "foreign": 0}
    return held


def test_ac329_ac567_a_tree_check_refuses_is_refused_before_any_citation_is_judged(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\n', "v", answer="scoped")
    commit = graph("scoped")["coordinate"]["commit"]
    findings = graph("scoped")["verdict"]["findings"]
    assert run.code == 1 and "error[E-KB-CHECK]" in run.err and f"{findings} finding" in run.err, run.err
    assert f"next: tessr check --tree {commit}\n" in run.err, run.err
    assert not run.file.exists()
    plan = exporter.run(SCOPED + 'open = ["lib"]\n', "v", "--plan", answer="scoped")
    assert plan.code == 0 and plan.out == exporter.run(SCOPED + 'open = ["lib"]\n', "v", "--plan",
                                                       answer=checked("scoped")).out, plan.out


def test_ac329_a_foreign_citation_no_open_names_leaves_the_view_in_its_scope_s_group(exporter):
    run = exporter.run(SCOPED, "v", answer=checked("scoped"))
    assert run.code == 1 and "error[E-KB-DANGLING]" in run.err, run.err
    assert "lib (scope): 3 citations from 2 shown entries" in run.err, run.err
    assert not run.file.exists()


def test_ac329_open_keeps_a_verified_citation_and_blocks_the_refused_one(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\n', "v", answer=checked("scoped"))
    assert run.code == 1 and f"address {DEC_9}" in run.err and f"address {DEC_1}" not in run.err, run.err
    plan = exporter.run(SCOPED + 'open = ["lib"]\n', "v", "--plan", answer=checked("scoped"))
    assert plan.code == 0 and "lib (scope): 1 citation from 1 shown entry" in plan.out, plan.out
    assert "open: lib 2\n" in plan.out, plan.out


def test_ac329_open_under_remove_keeps_the_open_ones_and_drops_the_refused_one_s_edge(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\ndangling = "remove"\n', "v", answer=checked("scoped"))
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    assert DEC_1.encode() in served and DEC_9.encode() in served, served
    foreign = [line for line in run.citations() if line["scope"] == "lib"]
    assert [(line["span"], line["to"], line["verdict"]) for line in foreign] == [
        (DEC_1, "DEC-1", "verified"), (DEC_1, "DEC-1", "verified")], foreign
    manifest = run.manifest()
    assert manifest["stamp"]["scopes"] == graph("scoped")["scopes"], manifest["stamp"]
    held = {line["cited"] for line in foreign}
    assert len(held) == 1 and None not in held and {"cited", "withholds"} <= set(manifest["requires"]), (foreign, manifest)
    assert manifest["stamp"]["view"]["open"] == ["lib"], manifest["stamp"]
    assert not [node for node in run.nodes() if node["address"] == "DEC-1"]


def test_ac329_open_under_redact_keeps_the_open_ones_and_marks_the_refused_one(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\ndangling = "redact"\n', "v", answer=checked("scoped"))
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    assert served.count(DEC_1.encode()) == 1 and DEC_9.encode() not in served, served
    assert f"It follows {DEC_1}, not [withheld].".encode() in served, served
    foreign = [line for line in run.citations() if line["scope"] == "lib"]
    assert [(line["span"], line["to"], line["verdict"]) for line in foreign] == [
        (DEC_1, "DEC-1", "verified"), (DEC_1, "DEC-1", "verified")], foreign
    assert run.manifest()["stamp"]["scopes"] == graph("scoped")["scopes"], run.manifest()["stamp"]
    assert run.manifest()["stamp"]["view"]["open"] == ["lib"]
    assert not [node for node in run.nodes() if node["address"] == "DEC-1"]


MARK = 'foreign_broken = "mark"\n'


@pytest.mark.parametrize("dangling", ["block", "remove", "allow", "redact"])
def test_ac329_under_mark_the_refused_foreign_citation_stays_as_written_and_readme_lists_it_broken(exporter, dangling):
    assert graph("scoped")["verdict"] == {"exit": 1, "findings": 1, "foreign": 1}, graph("scoped")["verdict"]
    run = exporter.run(SCOPED + f'open = ["lib"]\ndangling = "{dangling}"\n' + MARK, "v", answer="scoped")
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    assert f"It follows {DEC_1}, not {DEC_9}.".encode() in served, served
    foreign = [line for line in run.citations() if line["scope"] == "lib"]
    assert [(line["span"], line["to"], line["verdict"], line["code"]) for line in foreign] == [
        (DEC_1, "DEC-1", "verified", None), (DEC_9, None, "refused", "E-CITE-UNKNOWN"),
        (DEC_1, "DEC-1", "verified", None)], foreign
    readme = run.members()["README.md"].decode("utf-8")
    broken = readme[readme.index("\n## Broken at export\n"):]
    assert f"| ADR-1 | {DEC_9} | E-CITE-UNKNOWN |" in broken and DEC_1 not in broken, readme
    assert not [node for node in run.nodes() if node["address"] in ("DEC-1", "DEC-9")]


@pytest.mark.parametrize("dangling", ["block", "remove", "allow", "redact"])
def test_ac329_under_mark_without_open_the_refused_foreign_citation_meets_dangling_as_a_verified_one(exporter, dangling):
    run = exporter.run(SCOPED + f'dangling = "{dangling}"\n' + MARK, "v", answer="scoped")
    if dangling == "block":
        assert run.code == 1 and "lib (scope): 3 citations from 2 shown entries" in run.err, run.err
        assert f"address {DEC_9}" in run.err and f"address {DEC_1}" in run.err, run.err
        return
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    written = {"remove": f"It follows {DEC_1}, not {DEC_9}.", "allow": f"It follows {DEC_1}, not {DEC_9}.",
               "redact": "It follows [withheld], not [withheld]."}[dangling]
    assert written.encode() in served, served
    foreign = [(line["span"], line["verdict"]) for line in run.citations() if line["scope"] == "lib"]
    assert foreign == ([(DEC_1, "verified"), (DEC_9, "refused"), (DEC_1, "verified")] if dangling == "allow" else []), \
        foreign
    readme = run.members()["README.md"].decode("utf-8")
    assert "## Broken at export" not in readme, readme
    assert not [node for node in run.nodes() if node["address"] in ("DEC-1", "DEC-9")]


def test_ac329_under_mark_an_unverified_foreign_citation_no_open_names_still_leaves_the_view(exporter):
    run = exporter.run(SCOPED + MARK, "v", answer="scoped-unfetched")
    assert run.code == 1 and "lib (scope): 3 citations from 2 shown entries" in run.err, run.err


@pytest.mark.parametrize(("verdict", "said"), [
    ({"exit": 1, "findings": 2, "foreign": 1}, "2 findings"),
    ({"exit": 1, "findings": 1, "foreign": 0}, "1 finding"),
    ({"exit": 2, "findings": 0, "foreign": 0}, "0 findings"),
])
def test_ac329_under_mark_a_finding_of_another_kind_beside_the_foreign_one_refuses_the_export(exporter, verdict, said):
    answer = graph("scoped")
    answer["verdict"] = verdict
    run = exporter.run(SCOPED + 'open = ["lib"]\n' + MARK, "v", answer=answer)
    assert run.code == 1 and "error[E-KB-CHECK]" in run.err and said in run.err, run.err
    assert not run.file.exists()


def test_ac329_under_block_the_foreign_finding_alone_refuses_the_export(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\nforeign_broken = "block"\n', "v", answer="scoped")
    assert run.code == 1 and "error[E-KB-CHECK]" in run.err and "1 finding" in run.err, run.err


def test_ac329_allow_keeps_every_foreign_citation_as_written_with_no_card(exporter):
    run = exporter.run(SCOPED + 'dangling = "allow"\n', "v", answer=checked("scoped"))
    assert run.code == 0, run.err
    assert run.served("ADR-1") == source("ADR-1", "scoped"), run.served("ADR-1")
    foreign = [line for line in run.citations() if line["scope"] == "lib"]
    assert sorted((line["span"], line["verdict"]) for line in foreign) == sorted(
        [(DEC_1, "verified"), (DEC_1, "verified"), (DEC_9, "refused")]), foreign
    assert not [node for node in run.nodes() if node["address"] in ("DEC-1", "DEC-9")], run.nodes()


def test_allow_cards_no_local_node_for_a_foreign_citation_that_writes_its_address(exporter):
    """A foreign Citation's `to` is an Address of the other repository: under `allow`, one that reads as a local
    Address (`JOB-1` here) shows no card of the local node of that number."""
    answer = checked("scoped")
    next(line for line in answer["citations"] if line["span"] == DEC_9)["to"] = "JOB-1"
    run = exporter.run('schema = 1\n\n[views.v]\ninclude = ["adr", "lexicon"]\ndangling = "allow"\n', "v",
                       answer=answer)
    assert run.code == 0, run.err
    assert "JOB-1" not in {node["address"] for node in run.nodes()}, run.nodes()


def test_ac329_ac567_from_a_clone_that_never_fetched_the_scope_open_is_refused_and_without_it_the_three_leave(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\n', "v", answer=checked("scoped-unfetched"))
    assert run.code == 1 and "error[E-KB-SCOPE]" in run.err and 'open "lib"' in run.err, run.err
    assert "next: tessr system fetch\n" in run.err, run.err
    assert not run.file.exists()
    run = exporter.run(SCOPED, "v", answer=checked("scoped-unfetched"))
    assert run.code == 1 and "lib (scope): 3 citations from 2 shown entries" in run.err, run.err
    run = exporter.run(SCOPED + 'dangling = "remove"\n', "v", answer=checked("scoped-unfetched"))
    assert run.code == 0 and not [line for line in run.citations() if line["scope"] == "lib"], run.err
    assert run.manifest()["stamp"]["scopes"] == {}, run.manifest()["stamp"]
