"""AC-329: a Citation or a link that leaves a view is blocked or removed as the view declares, and blocked when it
declares nothing (ADR-30.2.5). `allow` and `redact` are refused until ADR-30's amendment of 2026-12-13 restates their
output. On the view fixture's canned graph and `public.toml` (`ADR-2` and
`Vault` withheld), and on the scoped fixture's, whose foreign citations stay open, leave or are kept; as amended on
2026-12-13, `Vault` is a Citation of a withheld Global entry and meets `dangling`, and a tree `check` refuses is refused
`E-KB-CHECK` first.

This repository reads its tests' text whole: a token of the scoped fixture's scope is spelled with `SEP`."""

from __future__ import annotations

import pytest

from support.kb import graph, public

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
    assert adr_3["superseded_by"] == [] and adr_3["resolve"]["superseded_by"] == [], adr_3


@pytest.mark.parametrize("dangling", ["allow", "redact"])
def test_allow_and_redact_are_refused_until_adr_30_s_amendment_restates_their_output(exporter, dangling):
    run = exporter.run(public(dangling), "public")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and f"writes no {dangling} view" in run.err, run.err
    assert not run.file.exists()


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
    held["verdict"] = {"exit": 0, "findings": 0}
    return held


def test_ac329_a_tree_check_refuses_is_refused_before_any_citation_is_judged(exporter):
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


def test_ac329_from_a_clone_that_never_fetched_the_scope_open_is_refused_and_without_it_the_three_leave(exporter):
    run = exporter.run(SCOPED + 'open = ["lib"]\n', "v", answer=checked("scoped-unfetched"))
    assert run.code == 1 and "error[E-KB-SCOPE]" in run.err and 'open "lib"' in run.err, run.err
    assert "next: tessr system fetch\n" in run.err, run.err
    assert not run.file.exists()
    run = exporter.run(SCOPED, "v", answer=checked("scoped-unfetched"))
    assert run.code == 1 and "lib (scope): 3 citations from 2 shown entries" in run.err, run.err
    run = exporter.run(SCOPED + 'dangling = "remove"\n', "v", answer=checked("scoped-unfetched"))
    assert run.code == 0 and not [line for line in run.citations() if line["scope"] == "lib"], run.err
    assert run.manifest()["stamp"]["scopes"] == {}, run.manifest()["stamp"]
