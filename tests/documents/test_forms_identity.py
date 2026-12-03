"""AC-339 (ADR-4.2): a label syntax may hold the Entry's own id, prefix and padded number; unlabelled nodes may keep
their default Address; a label never contradicts its Entry.

Placement: `setup validate`, `resolve` and `check` verdicts on a local-mode repository, beside the other Document form
tests, and the label grammar read directly. The fixture's prefix is spelled apart from the contract's, since this file
is in this repository's citation scope, which declares the contract's own `ADR`: `PROP` stands for `ADR`, and `DEC`
is the new prefix, as written. Determinism: every file and every number is fixed."""

from __future__ import annotations

import pytest

from support.world import local_repo_with, write_lf
from tessr.documents.forms import (DocumentForm, LabelRule, SyntaxField, claimed_entry, compile_rule, declared_table,
                                   match_rule, parse_syntax, render_label)
from tessr.foundation.slug import DEFAULT_POLICY

REGISTRIES = """\
schema = 14

[project]
name = "labels"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:03}-{title}.md"
"""
SIX = "docs/adr/006-a.md"
SEVEN = "docs/adr/007-b.md"
SIX_TEXT = ("# PROP-6 — A\n\n## Context\n\nWhy.\n\n## PROP-6.D1 — Keep the index\n\nKept.\n\n"
            "## PROP-6.D2 — Keep the order\n\nKept.\n\n## PROP-6.O1 — Open\n\nOpen.\n")
SEVEN_TEXT = "# PROP-7 — B\n\n## PROP-7.D1 — Only\n\nOnly.\n"
FILES = {SIX: SIX_TEXT, SEVEN: SEVEN_TEXT}
LINES = {"PROP-6.context": 3, "PROP-6.D1": 7, "PROP-6.D2": 11, "PROP-6.O1": 15, "PROP-7.D1": 3}


def form(syntax: str, unlabelled: str = "") -> str:
    """The `adr` Document form: one heading rule of shape `code` under `syntax`, and `unlabelled` when given."""
    table = f'\n[registries.adr.document]\nkind = "markdown"\n{unlabelled}'
    return table + f'\n[[registries.adr.document.labels]]\non = "heading"\nshape = "code"\nsyntax = "{syntax}"\n'


ID_FORM = form("{id}.{label} — ")
DEFAULT_KEPT = form("{id}.{label} — ", 'unlabelled = "default"\n')


def repo_with(world, declared: str, files: dict[str, str] = FILES, name: str = "repo"):
    return local_repo_with(world, files, registries=REGISTRIES + declared, name=name, adopt=("docs/adr",))


def resolve(world, repo, address: str, tree: str = "worktree") -> tuple[int, dict]:
    result = world.tessr(repo, "resolve", address, "--tree", tree, "--json")
    return result.code, result.json()


def resolves_to(world, repo, address: str, line: int, tree: str = "worktree") -> None:
    code, payload = resolve(world, repo, address, tree)
    assert code == 0 and payload["lines"][0] == line, \
        f"{address} resolves to line {line} at {tree}; found exit {code}, {payload}"


def resolves_nowhere(world, repo, address: str) -> None:
    code, payload = resolve(world, repo, address)
    assert (code, payload.get("error", {}).get("code")) == (1, "E-RESOLVE-SECTION"), \
        f"{address} resolves to nothing; found exit {code}, {payload}"


def errors(world, repo, tree: str = "worktree") -> list[dict]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return result.json().get("errors", [])


# -- bullet 1: {id} declared, every label resolves ------------------------------------------------------------

def test_ac339_an_id_qualified_label_syntax_validates_and_every_label_resolves(world):
    repo = repo_with(world, "")
    world.write_config(repo, REGISTRIES + ID_FORM, remote="")
    validated = world.tessr(repo, "setup", "validate", "--worktree")
    assert (validated.code, validated.out.strip()) == (0, "valid (worktree)"), validated.out + validated.err
    world.commit_all(repo, "adr's labels hold the entry's own id")
    for address in ("PROP-6.D1", "PROP-6.D2", "PROP-6.O1", "PROP-7.D1"):
        resolves_to(world, repo, address, LINES[address])
    resolves_nowhere(world, repo, "PROP-6.context")
    write_lf(repo / "NOTES.md", "Read PROP-6.D1 first.\n")
    world.commit_all(repo, "a note cites PROP-6.D1")
    checked = world.tessr(repo, "check", "--tree", "HEAD")
    assert (checked.code, checked.err) == (0, ""), checked.out + checked.err


# -- bullet 2: unlabelled = "default" --------------------------------------------------------------------------

def test_ac339_unlabelled_default_keeps_the_default_address_of_every_unlabelled_node(world):
    repo = repo_with(world, DEFAULT_KEPT)
    resolves_to(world, repo, "PROP-6.context", LINES["PROP-6.context"])
    resolves_to(world, repo, "PROP-6.D1", LINES["PROP-6.D1"])
    resolves_nowhere(world, repo, "PROP-6.prop-6-d1-keep-the-index")
    assert errors(world, repo) == [], "the fixture is clean before the colliding heading is added"
    write_lf(repo / SIX, SIX_TEXT + "\n## d1\n\nA plain heading.\n")
    found = [(error["code"], error["location"], error["found"]) for error in errors(world, repo)]
    assert found == [("E-FORM-LABEL", f"{SIX}:19:4", "PROP-6.d1, also the label PROP-6.D1 at line 7")], \
        f"the unlabelled heading's default Address equals PROP-6.D1 under case folding: {found}"


# -- bullet 3: {PREFIX}-{n:03} ---------------------------------------------------------------------------------

def test_ac339_a_padded_number_field_reads_the_number_as_the_file_name_template_renders_it(world):
    text = "# PROP-6 — A\n\n## PROP-006.D1 — Keep\n\nKept.\n\n## PROP-0006.D1 — Keep\n\nNot a label.\n"
    repo = repo_with(world, form("{PREFIX}-{n:03}.{label} — "), {SIX: text})
    resolves_to(world, repo, "PROP-6.D1", 3)
    assert [error for error in errors(world, repo) if error["code"].startswith("E-FORM")] == [], \
        "PROP-0006.D1 is no label, so no second node reaches PROP-6.D1"


# -- bullet 4: a label naming another entry --------------------------------------------------------------------

def test_ac339_a_label_naming_another_entry_is_refused_at_its_line(world):
    repo = repo_with(world, ID_FORM)
    write_lf(repo / SIX, SIX_TEXT + "\n## PROP-7.D1 — Copied\n\nCopied.\n")
    refused = [error for error in errors(world, repo) if error["code"] == "E-FORM-LABEL"]
    assert [(error["location"], error["found"], error["next"]) for error in refused] == [
        (f"{SIX}:19:4", "PROP-7.D1 in PROP-6", "write PROP-6 in this heading's label, or move the section to PROP-7")], \
        refused


# -- bullet 5: the label grammar -------------------------------------------------------------------------------

@pytest.mark.parametrize("syntax", ["{id}{label}", "{id}.{n}.{label}", "{PREFIX}-{id}.{label}", "{id}.{title}",
                                    "{id}. "])
def test_ac339_a_syntax_breaking_the_label_grammar_is_refused(world, syntax):
    repo = world.repo("refused")
    world.write_config(repo, REGISTRIES + form(syntax), remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    refused = result.json()["error"]
    found = [(error["code"], error["location"], error["message"])
             for error in (refused if isinstance(refused, list) else [refused])]
    assert (result.code, found) == (1, [("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.adr.document"
                                         ".labels[0].syntax", "not an acceptable label syntax")]), \
        f"{syntax!r} is refused at its key, format tessera-label-syntax: exit {result.code}, {found}"


# -- bullet 6: a former prefix ---------------------------------------------------------------------------------

def test_ac339_after_a_prefix_change_a_label_in_the_former_prefix_reads_as_the_declared_one(world):
    repo = repo_with(world, ID_FORM)
    world.write_config(repo, (REGISTRIES + ID_FORM).replace('prefix = "PROP"', 'prefix = "DEC"'), remote="")
    world.git(repo, "add", ".tessera/registries.toml")
    resolves_to(world, repo, "DEC-6.D1", LINES["PROP-6.D1"], tree="staged")
    assert (repo / SIX).read_text("utf-8") == SIX_TEXT, "the heading still reads PROP-6.D1"


# -- the grammar and the reading, unit by unit ---------------------------------------------------------------

@pytest.mark.parametrize("syntax,parts", [
    ("{label}. ", (SyntaxField("label"), ". ")),
    (" {{#{label}}}", (" {#", SyntaxField("label"), "}")),
    ("{id}.{label} — ", (SyntaxField("id"), ".", SyntaxField("label"), " — ")),
    ("{PREFIX}-{n:03}.{label}", (SyntaxField("PREFIX"), "-", SyntaxField("n", 3), ".", SyntaxField("label"))),
    ("D{n}/{label}", ("D", SyntaxField("n"), "/", SyntaxField("label"))),
    ("{label} ({PREFIX})", (SyntaxField("label"), " (", SyntaxField("PREFIX"), ")")),
])
def test_ac339_an_acceptable_syntax_reads_as_its_literals_and_fields(syntax, parts):
    assert parse_syntax(syntax) == parts


@pytest.mark.parametrize("syntax", [
    "{id}{label}", "{label}{n}", "{id}.{n}.{label}", "{PREFIX}-{id}.{label}", "{n}.{n:02}.{label}",
    "{PREFIX}.{PREFIX}.{label}", "{id}.{title}", "{id}. ", "{label}.{label}", "{n:00}.{label}", "{n:10}.{label}",
    "{n:3}.{label}", "{label} }", "{ {label}", "{Id}.{label}", "{prefix}-{label}", "",
])
def test_ac339_a_syntax_breaking_the_grammar_reads_as_none(syntax):
    assert parse_syntax(syntax) is None


RULE = LabelRule("heading", "code", "{id}.{label} — ")
PADDED = LabelRule("heading", "code", "{PREFIX}-{n:03}.{label} — ")


@pytest.mark.parametrize("rule,text,expected", [
    (RULE, "PROP-6.D1 — Keep", ("D1", "PROP", 6)),
    (RULE, "PROP-61.D1 — Keep", ("D1", "PROP", 61)),
    (RULE, "PROP-06.D1 — Keep", None),
    (RULE, "prop-6.D1 — Keep", None),
    (PADDED, "PROP-006.D1 — Keep", ("D1", "PROP", 6)),
    (PADDED, "PROP-119.D1 — Keep", ("D1", "PROP", 119)),
    (PADDED, "PROP-1234.D1 — Keep", ("D1", "PROP", 1234)),
    (PADDED, "PROP-0006.D1 — Keep", None),
    (PADDED, "PROP-06.D1 — Keep", None),
    (PADDED, "PROP-000.D1 — Keep", None),
    (PADDED, "PROP-6.D1 — Keep", None),
])
def test_ac339_an_identity_field_reads_any_entry_and_a_padded_one_only_a_rendering(rule, text, expected):
    found = match_rule(compile_rule(rule), text)
    read = None if found is None else (found.label, found.prefix, found.number)
    assert read == expected, f"{rule.syntax!r} reads {text!r} as {read}, expected {expected}"


@pytest.mark.parametrize("prefix,number,formers,expected", [
    ("PROP", 6, (), None), ("PROP", 7, (), "PROP-7"), ("RULE", 6, (), "RULE-6"), ("OLD", 6, ("OLD",), None),
    ("OLD", 7, ("OLD",), "OLD-7"), (None, 6, (), None), (None, 7, (), "PROP-7"), ("RULE", None, (), "RULE-6"),
    (None, None, (), None),
])
def test_ac339_a_label_contradicts_its_entry_by_its_prefix_or_its_number(prefix, number, formers, expected):
    from tessr.documents.forms import LabelMatch
    assert claimed_entry(LabelMatch("D1", 0, 9, 7, prefix, number), "PROP-6", formers) == expected


@pytest.mark.parametrize("syntax,rendered", [
    ("{id}.{label} — ", "PROP-6.D1 — "), ("{PREFIX}-{n:03}.{label} — ", "PROP-006.D1 — "),
    ("D{n}.{label}", "D6.D1"), (" {{#{label}}}", " {#D1}"), ("{PREFIX}-{n:01}.{label}", "PROP-6.D1"),
    ("{PREFIX}-{n:02}.{label}", "PROP-06.D1"),
])
def test_ac339_a_label_renders_its_identity_fields_from_its_entry(syntax, rendered):
    assert render_label(LabelRule("heading", "code", syntax), "D1", "PROP-6") == rendered


def table(text: str, rule: LabelRule = RULE, unlabelled: str = "none", entry_id: str = "PROP-6",
          formers: tuple[str, ...] = ()):
    return declared_table(text.encode("utf-8"), entry_id, DocumentForm((rule,), unlabelled, formers), DEFAULT_POLICY)


def test_ac339_the_node_table_reads_labels_spans_and_contradictions():
    found = table(SIX_TEXT)
    assert [(node.address, node.line, node.title) for node in found.nodes] == [
        ("PROP-6.D1", 7, "Keep the index"), ("PROP-6.D2", 11, "Keep the order"), ("PROP-6.O1", 15, "Open")]
    assert found.nodes[0].declared == ((7, 3, 15),), "the span the rule reads, from the id to the separator"
    assert found.errors == []
    former = table(SIX_TEXT.replace("PROP-", "OLD-"), entry_id="PROP-6", formers=("OLD",))
    assert [node.address for node in former.nodes] == ["PROP-6.D1", "PROP-6.D2", "PROP-6.O1"], former.errors
    refused = table(SIX_TEXT.replace("PROP-6.D2", "PROP-7.D2"))
    assert [node.address for node in refused.nodes] == ["PROP-6.D1", "PROP-6.O1"]
    assert [(error.code, error.line, error.column, error.found) for error in refused.errors] == [
        ("E-FORM-LABEL", 11, 4, "PROP-7.D2 in PROP-6")]


def test_ac339_unlabelled_default_merges_the_default_form_and_refuses_a_collision():
    kept = table(SIX_TEXT, unlabelled="default")
    assert [node.address for node in kept.nodes] == ["PROP-6.context", "PROP-6.D1", "PROP-6.D2", "PROP-6.O1"]
    assert kept.errors == []
    items = table("# PROP-6 — A\n\n## PROP-6.D1 — Keep\n\n- one\n- two\n", unlabelled="default")
    assert [node.address for node in items.nodes] == ["PROP-6.D1", "PROP-6.prop-6-d1-keep.1",
                                                      "PROP-6.prop-6-d1-keep.2"], \
        "an unlabelled item keeps its default Address, computed as with no declared form"
    collided = table(SIX_TEXT + "\n## d1 {#x}\n", unlabelled="default")
    assert [(error.line, error.message) for error in collided.errors] == [], collided.errors
    clash = table("# PROP-6 — A\n\n## D1\n\n## PROP-6.D1 — Keep\n", unlabelled="default")
    assert [(error.code, error.line, error.found) for error in clash.errors] == [
        ("E-FORM-LABEL", 3, "PROP-6.d1, also the label PROP-6.D1 at line 5")], clash.errors
    anchored = table("# PROP-6 — A {#t}\n\n## PROP-6.D1 — Keep {#9x}\n\n## Plain {#8y}\n", unlabelled="default")
    assert [(error.code, error.line) for error in anchored.errors] == [("E-FORM-ANCHOR", 1), ("E-FORM-ANCHOR", 5)], \
        "the default form's errors stand on the root title and the unlabelled nodes, never on a labelled one"
    none = table(SIX_TEXT + "\n## d1\n")
    assert [node.address for node in none.nodes] == ["PROP-6.D1", "PROP-6.D2", "PROP-6.O1"] and none.errors == []
