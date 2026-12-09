"""RUL-204.5 (ADR-4.2): `tessr setup detect` never proposes a Document form the configuration read refuses,
a heading rule not marked `required` beside one that is, and never a set of two required heading rules.

Placement: the form proposal read directly, every proposal written into a configuration as `setup detect` writes it
and validated as `setup validate` validates it, beside the other detect tests. Exhaustive over a small grammar: two
documents, each of one or two headings drawn from the conventions the candidates read (a number and a dot, a number
and a space, an anchor, the Entry's own id, plain text), with or without a labelled list item. Determinism: the
grammar is enumerated in a fixed order."""

from __future__ import annotations

import itertools

from tessr.config.config import REGISTRIES_FILE, SCHEMA_VERSION, format_context, make_registry, validate_documents
from tessr.config.detect import propose_form, set_document_form
from tessr.foundation.gitio import Git

CONFIG = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "detected"
default_branch = "main"

[allocator]
remote = ""

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/spec"
file_name = "{PREFIX}-{n}.md"
"""
STYLES = ("number-dot", "number-space", "anchor", "identity", "plain")


def heading(style: str, number: int, index: int) -> str:
    """The `index`-th heading of `SPEC-<number>` in `style`, its label unique in the document."""
    return {"number-dot": f"## {index}. Terms", "number-space": f"## {index} Terms", "anchor": f"## Terms {{#t{index}}}",
            "identity": f"## SPEC-{number}.D{index} — Terms", "plain": f"## Terms {index}"}[style]


def document(number: int, styles: tuple[str, ...], item: bool) -> tuple[str, bytes]:
    lines = [f"# SPEC-{number} — Title", ""]
    for index, style in enumerate(styles, 1):
        lines += [heading(style, number, index), ""]
        if item:
            lines += [f"- D{index}. A point.", ""]
    return f"docs/spec/SPEC-{number}.md", "\n".join(lines).encode("utf-8")


def corpora():
    shapes = [styles for length in (1, 2) for styles in itertools.product(STYLES, repeat=length)]
    for first, second, item in itertools.product(shapes, shapes, (False, True)):
        yield [document(1, first, item), document(2, second, item)]


def test_rul204_5_detect_never_proposes_a_form_the_configuration_read_refuses(world):
    context = format_context(Git(world.repo("detected")))
    registry = make_registry("specs", "SPEC", "Specifications", 1, "docs/spec", "{PREFIX}-{n}.md")
    refused, required, beside, two = [], 0, 0, 0
    for documents in corpora():
        form = propose_form(registry, documents).form
        if form is None:
            continue
        headings = [rule for rule in form.labels if rule.on == "heading"]
        required += any(rule.required for rule in headings)
        beside += any(rule.required for rule in headings) and len(form.labels) > 1
        two += len(headings) > 1
        text = set_document_form(CONFIG, "specs", form)
        _, diagnostics = validate_documents({REGISTRIES_FILE: text.encode("utf-8")}, context)
        if diagnostics or sum(rule.required for rule in headings) > 1:
            refused.append((documents, form, [(diag.code, diag.location, diag.message) for diag in diagnostics]))
    assert refused == [], f"{len(refused)} proposals the read refuses or that mark two heading rules; first: " \
                          f"{refused[0]}"
    assert required and beside and two, \
        f"the grammar proposes {required} forms with a required heading rule, {beside} of them with another rule, and " \
        f"{two} with two heading rules: the property would hold vacuously"
