"""AC-529 to AC-531 (ADR-4.2, RUL-204): the heading rules a Document form marks `required` are one set. Every
heading below the title carries the label of one of them; a heading carrying none gets one `E-FORM-LABEL` whose `next:`
names every syntax of the set in declared order; and a heading rule not marked `required` beside a marked one is
refused `E-CONFIG-SEMANTIC`, rule S22, at that rule when the configuration is read, as an item rule marked `required`
is; a commit holding such a rule stays readable, so a Citation written under it gets no `E-CITE-HISTORY`.

Placement: the command line on a local-mode repository, `check`, `resolve` and `setup validate` as a team runs them,
beside the Document form's own tests. Determinism: every file, rule and expected byte is fixed."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

CONFIG = ".tessera/registries.toml"
SPEC = "docs/spec/SPEC-1.md"
HEAD = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "required-set"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/spec"
file_name = "{PREFIX}-{n}.md"

[registries.specs.document]
kind = "markdown"
"""
DOT = ("section", '"{label}. "')
SPACE = ("section", '"{label} "')
COLON = ("code", '"{label}: "')


def rule(shape: str, syntax: str, required: str | None = "true", on: str = "heading", extra: str = "") -> str:
    """One `[[registries.specs.document.labels]]` table; `required` written as given, or left out when None."""
    marked = "" if required is None else f"required = {required}\n"
    return (f'\n[[registries.specs.document.labels]]\non = "{on}"\nshape = "{shape}"\nsyntax = {syntax}\n{extra}'
            f"{marked}")


def registries(*rules: str) -> str:
    return HEAD + "".join(rules)


TITLE = "# SPEC-1 — Wire format\n"
NUMBERED = TITLE + "\n## 1. Terms\n\n### 1.1 Scope\n\n### 1.2. Units\n"
NOTES = "\n## Notes\n"


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def adopted(world, config: str, text: str, name: str = "repo") -> Path:
    """`SPEC-1` adopted under `config` with `text` committed, the ledgers converged."""
    return local_repo_with(world, {SPEC: text}, config, name=name, adopt=("docs/spec",))


def check(world, repo: Path) -> tuple[int, list[dict], object]:
    result = world.tessr(repo, "check", "--json")
    return result.code, result.json()["errors"], result


def label_findings(errors: list[dict]) -> list[tuple[str, str, str, str]]:
    return [(error["code"], error["location"], error["message"], error["next"]) for error in errors]


def resolved_line(world, repo: Path, address: str) -> int:
    result = world.tessr(repo, "resolve", address, "--json")
    assert result.code == 0, f"{address}: {shown(result)}"
    return result.json()["lines"][0]


SET_NEXT = 'write the label as "<label>. " (section) or "<label> " (section) in this heading'
SET_NEXT_SWAPPED = 'write the label as "<label> " (section) or "<label>. " (section) in this heading'
SET_NEXT_THREE = ('write the label as "<label>. " (section), "<label> " (section) or the syntax named above (code) in this '
                  "heading")


@pytest.mark.parametrize("rules, text, expected", [
    ((DOT, SPACE), NUMBERED, SET_NEXT),
    ((SPACE, DOT), NUMBERED, SET_NEXT_SWAPPED),
    ((DOT, SPACE, COLON), NUMBERED + "\n## Q1: Open\n", SET_NEXT_THREE),
], ids=["two-rules", "declared-the-other-order", "three-rules"])
def test_ac529_a_heading_none_of_the_set_reads_is_refused_once_naming_every_syntax(world, rules, text, expected):
    repo = adopted(world, registries(*(rule(*pair) for pair in rules)), text)
    write_lf(repo / SPEC, text + NOTES)
    line = text.count("\n") + 2
    code, errors, result = check(world, repo)
    assert code == 1 and label_findings(errors) == [
        ("E-FORM-LABEL", f"{SPEC}:{line}:4", "a heading lacks a required label", expected)], shown(result)
    plain = world.tessr(repo, "check")
    assert plain.code == 1 and plain.out.splitlines()[0] == "1 finding in 1 file", shown(plain)
    assert ('"{label}: "' in plain.out + plain.err) == ("named above" in expected), "a syntax not repeated is named above"
    assert f"  next: {expected}" in plain.out.splitlines() + plain.err.splitlines(), shown(plain)


def test_ac529_every_heading_reads_under_one_rule_of_the_set_and_resolves(world):
    repo = adopted(world, registries(rule(*DOT), rule(*SPACE)), NUMBERED)
    code, errors, result = check(world, repo)
    assert (code, errors) == (0, []), shown(result)
    assert [resolved_line(world, repo, address) for address in ("SPEC-1.1", "SPEC-1.1.1", "SPEC-1.1.2")] == [3, 5, 7]


def test_ac529_a_third_required_rule_labels_its_own_headings(world):
    text = NUMBERED + "\n## Q1: Open\n"
    repo = adopted(world, registries(rule(*DOT), rule(*SPACE), rule(*COLON)), text)
    code, errors, result = check(world, repo)
    assert (code, errors) == (0, []), shown(result)
    assert resolved_line(world, repo, "SPEC-1.Q1") == 9


ITEMS = TITLE + "\n## 1. Terms\n\n- D1. Frames are length-prefixed.\n"


def test_ac530_one_required_rule_beside_an_item_rule_reads_and_refuses_as_before(world):
    config = registries(rule("number", '"{label}. "'), rule("code", '"{label}. "', None, "item", 'scope = "parent"\n'))
    repo = adopted(world, config, ITEMS)
    code, errors, result = check(world, repo)
    assert (code, errors) == (0, []), shown(result)
    assert [resolved_line(world, repo, address) for address in ("SPEC-1.1", "SPEC-1.1.D1")] == [3, 5]
    write_lf(repo / SPEC, ITEMS + NOTES)
    code, errors, result = check(world, repo)
    assert code == 1 and label_findings(errors) == [
        ("E-FORM-LABEL", f"{SPEC}:7:4", "a heading lacks a required label",
         'write the label as "<label>. " (number) in this heading')], shown(result)


def test_ac530_one_required_token_rule_names_its_syntax_above(world):
    repo = adopted(world, registries(rule("token", '" {{#{label}}}"', extra='at = "end"\n')),
                   TITLE + "\n## Terms {#terms}\n")
    write_lf(repo / SPEC, TITLE + "\n## Terms {#terms}\n" + NOTES)
    code, errors, result = check(world, repo)
    assert code == 1 and label_findings(errors) == [
        ("E-FORM-LABEL", f"{SPEC}:5:4", "a heading lacks a required label",
         'write the label as the syntax named above (token) in this heading')], shown(result)
    assert '" {{#{label}}}"' in errors[0]["found"], shown(result)


TWO = TITLE + "\n## 1. Terms\n\n### 1.1 Scope\n"
LABELS = f"{CONFIG}#registries.specs.document.labels"
REPAIR_NEXT = "repair .tessera/registries.toml and land it: the commit hook judges a repair by its own configuration"
"""The `next:` of a rule broken on the default branch and held right, or broken otherwise, in the working tree
(ADR-8.2, AC-381): that refusal is located at the default branch's ref."""
OUTSIDE_NEXT = ("add required = true to this rule, or remove required from every heading rule of "
                "registries.specs.document")


def unconverged(world, config: str, name: str = "repo") -> Path:
    """`config` and `TWO` committed on main and nothing else: a configuration refused is never converged."""
    repo = world.repo(name)
    world.write_config(repo, config, remote="")
    (repo / SPEC).parent.mkdir(parents=True)
    write_lf(repo / SPEC, TWO)
    world.commit_all(repo, "configuration and documents")
    return repo


def refusals(result, argv: tuple[str, ...]) -> list[dict]:
    """The findings of a `--json` answer: `check`'s `errors`, or the `error` list `setup validate` refuses with."""
    return result.json()["errors"] if argv[0] == "check" else result.error()


def config_findings(world, repo: Path, *argv: str) -> tuple[int, list[tuple[str, str, str]], object]:
    result = world.tessr(repo, *argv, "--json")
    errors = refusals(result, argv)
    return result.code, [(error["code"], error["location"], error["next"]) for error in errors], result


@pytest.mark.parametrize("second", [None, "false"], ids=["not-written", "written-false"])
def test_ac531_a_heading_rule_outside_the_required_set_is_refused_at_that_rule(world, second):
    """The working tree holds the default branch's file: the one defect is stated once, at the tree (ADR-8.2)."""
    repo = unconverged(world, registries(rule(*DOT), rule(*SPACE, required=second)))
    expected = [("E-CONFIG-SEMANTIC", f"{LABELS}[1]", OUTSIDE_NEXT)]
    for argv in (("setup", "validate"), ("check",)):
        code, found, result = config_findings(world, repo, *argv)
        assert (code, found) == (1, expected), f"{argv}: {shown(result)}"
        assert "E-FORM-LABEL" not in result.out + result.err, f"{argv}: {shown(result)}"
    plain = world.tessr(repo, "check")
    assert plain.code == 1 and plain.err.count("error[E-CONFIG-SEMANTIC]") == 1, shown(plain)


def test_ac531_a_rule_the_default_branch_breaks_otherwise_is_its_own_finding_at_its_ref(world):
    """A working tree that breaks another rule than the default branch: each defect stated, the tree's at its own key,
    the default branch's at its ref (ADR-8.2, AC-381): only a defect both hold is stated once."""
    repo = unconverged(world, registries(rule(*DOT), rule(*SPACE, required=None), rule(*COLON)))
    world.write_config(repo, registries(rule(*DOT), rule(*SPACE), rule(*COLON, required=None)), remote="")
    code, found, result = config_findings(world, repo, "check")
    assert (code, found) == (1, [("E-CONFIG-SEMANTIC", f"{LABELS}[2]", OUTSIDE_NEXT),
                                 ("E-CONFIG-SEMANTIC", f"main:{LABELS}[1]", REPAIR_NEXT)]), shown(result)


def test_ac531_each_rule_outside_the_set_is_its_own_finding_in_index_order(world):
    repo = unconverged(world, registries(rule(*DOT), rule(*SPACE, required=None), rule(*COLON, required=None)))
    code, found, result = config_findings(world, repo, "setup", "validate")
    assert (code, found) == (1, [("E-CONFIG-SEMANTIC", f"{LABELS}[1]", OUTSIDE_NEXT),
                                 ("E-CONFIG-SEMANTIC", f"{LABELS}[2]", OUTSIDE_NEXT)]), shown(result)


def test_ac531_an_item_rule_marked_required_is_refused_at_its_key(world):
    repo = unconverged(world, registries(rule(*DOT), rule("code", '"{label}. "', "true", "item")))
    code, found, result = config_findings(world, repo, "setup", "validate")
    assert (code, found) == (1, [("E-CONFIG-SEMANTIC", f"{LABELS}[1].required", "remove required from this item rule")]), \
        shown(result)


def test_ac531_a_citation_written_under_a_rule_outside_the_set_gets_no_history_finding_once_repaired(world):
    marked = registries(rule(*DOT), rule(*SPACE))
    repo = adopted(world, marked, NUMBERED)
    world.write_config(repo, registries(rule(*DOT), rule(*SPACE, required=None)), remote="")
    write_lf(repo / "docs/notes.md", "# Notes\n\nSee SPEC-1.1 for the terms.\n")
    world.commit_all(repo, "a citation, under a rule outside the set")
    world.write_config(repo, marked, remote="")
    world.commit_all(repo, "the rule marked")
    code, errors, result = check(world, repo)
    assert "E-CITE-HISTORY" not in [error["code"] for error in errors], shown(result)
    assert (code, errors) == (0, []), shown(result)


@pytest.mark.parametrize("rules", [
    (rule(*DOT), rule("code", '"{label}. "', None, "item")),
    (rule(*DOT, required=None), rule(*SPACE, required=None)),
    (rule(*DOT, required="false"), rule(*SPACE, required="false")),
], ids=["item-rule-beside-a-required-heading-rule", "no-heading-rule-marked", "every-heading-rule-written-false"])
def test_ac531_an_item_rule_or_a_form_with_no_required_heading_rule_is_accepted(world, rules):
    repo = unconverged(world, registries(*rules))
    result = world.tessr(repo, "setup", "validate")
    assert result.code == 0, shown(result)
