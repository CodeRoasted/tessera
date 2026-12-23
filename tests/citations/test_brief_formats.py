"""The title of a document outside Markdown, as `tessr status` and `tessr brief` print it, and what its own id there
is: a declaration, never a Citation."""

from __future__ import annotations

import pytest

from support.formats import brief, citers, findings, jep, land, landed, peps, registry, titles
from support.view import ok
from support.world import write_lf

RST = {
    "a header's Title, whatever the first section title": ("PEP: 8\nTitle: Style Guide\n\nIntroduction\n============\n",
                                                           "Style Guide"),
    "a header with a folded field": ("PEP: 8\nAuthor: A. Writer,\n  B. Writer\nTitle: Style Guide\n\nText.\n",
                                     "Style Guide"),
    "a header with an empty field": ("PEP: 8\nPost-History:\nTitle: Style Guide\n\nText.\n", "Style Guide"),
    "a header with no Title": ("PEP: 8\nStatus: Active\n\nIntroduction\n============\n", "Introduction"),
    "a title that looks like a field": ("Queues: a plan\n==============\n\nText.\n", "Queues: a plan"),
    "a Title: line after the first blank line is text": ("PEP: 8\n\nTitle: Not this\n\nIntroduction\n============\n",
                                                         "Introduction"),
    "an underline as long as the text": ("Queues\n======\n", "Queues"),
    "a short underline of four": ("Queues\n====\n", "Queues"),
    "an overline and an underline": ("======\nQueues\n======\n", "Queues"),
    "an underline of three under six characters": ("Queues\n===\n\nText.\n", ""),
    "an underline of three under three characters": ("API\n===\n", "API"),
    "another mark": ("Queues\n~~~~~~\n", "Queues"),
    "an indented line is no title": ("  Queued\n  ======\n\nQueues\n======\n", "Queues"),
    "a title as written": ("Use :pep:`8` **now**\n====================\n", "Use :pep:`8` **now**"),
    "a Markdown heading is no title": ("# Queues\n\nText.\n", ""),
    "no title": ("Text alone.\n", ""),
}
ADOC = {
    "the first line": ("= JEP-200: Switch the list\n\nText.\n", "JEP-200: Switch the list"),
    "after an attribute line": (":toc:\n= JEP-200: Switch the list\n\nText.\n", "JEP-200: Switch the list"),
    "markup as written": ("= Switch *the* `list`\n", "Switch *the* `list`"),
    "a section is no title": ("== Context\n\nText.\n", ""),
    "a title after a section is none": ("== Context\n\n= Late\n", ""),
    "a title inside a delimited block is none": ("----\n= Code\n----\n", ""),
    "a Markdown heading is no title": ("# Notes\n\nText.\n", ""),
    "no title": ("Text alone.\n", ""),
}


def shown(world, clone, key: str, address: str) -> str:
    title = titles(world, clone, key)[address]
    assert brief(world, clone, address)["node"]["title"] == title, "brief and status print one title"
    return title


def test_each_rst_document_has_the_title_its_header_or_first_title_line_states(world):
    # refs: AC-draft-198223-3
    cases = list(RST.items())
    _, clone = landed(world, peps(), {f"peps/pep-{n:04}.rst": text for n, (_, (text, _)) in enumerate(cases, 1)})
    found = titles(world, clone, "peps")
    wrong = {name: (found[f"PEP-{n}"], title) for n, (name, (_, title)) in enumerate(cases, 1)
             if found[f"PEP-{n}"] != title}
    assert wrong == {}, f"case: (printed, expected): {wrong}"
    assert shown(world, clone, "peps", "PEP-1") == "Style Guide"


def test_each_adoc_document_has_the_title_its_first_title_line_states(world):
    # refs: AC-draft-198223-3
    cases = list(ADOC.items())
    _, clone = landed(world, jep(), {f"jep/{n}/README.adoc": text for n, (_, (text, _)) in enumerate(cases, 1)})
    found = titles(world, clone, "jep")
    wrong = {name: (found[f"JEP-{n}"], title) for n, (name, (_, title)) in enumerate(cases, 1)
             if found[f"JEP-{n}"] != title}
    assert wrong == {}, f"case: (printed, expected): {wrong}"
    assert shown(world, clone, "jep", "JEP-1") == "JEP-200: Switch the list"


def test_a_title_that_opens_with_its_own_id_reads_as_the_markdown_heading_of_that_text(world):
    # refs: AC-draft-198223-3
    text = "{}-9 — Storage: use `Redis`"
    line = text.format("PEP")
    _, clone = landed(world, peps() + registry("mpeps", "MPEP", "pep-{n:04}.md"),
                      {"peps/pep-0009.rst": f"{line}\n{'=' * len(line)}\n", "mpeps/pep-0009.md": f"# {text.format('MPEP')}\n"})
    assert shown(world, clone, "peps", "PEP-9") == shown(world, clone, "mpeps", "MPEP-9") == "Storage: use `Redis`"


def test_a_document_with_no_title_answers_as_a_markdown_one_does(world):
    # refs: AC-draft-198223-3
    _, clone = landed(world, peps() + registry("mpeps", "MPEP", "pep-{n:04}.md"),
                      {"peps/pep-0009.rst": "Text alone.\n", "mpeps/pep-0009.md": "Text alone.\n"})
    answers = [ok(world.tessr(clone, "brief", address), address).out.split("== text ==")[0].splitlines()[-2]
               for address in ("PEP-9", "MPEP-9")]
    assert answers[0] == answers[1].replace("MPEP", "PEP").replace("mpeps", "peps").replace(".md", ".rst"), answers


@pytest.mark.parametrize("key, own, other, path, title", [
    ("jep", "JEP-200", "JEP-1", "jep/200/README.adoc", "= JEP-200: Replaces JEP-1"),
    ("peps", "PEP-8", "PEP-1", "peps/pep-0008.rst", "PEP-8 — Replaces PEP-1\n======================")])
def test_the_own_id_on_the_title_line_declares_and_any_other_token_cites(world, key, own, other, path, title):
    # refs: AC-draft-198223-3
    base = {"jep/1/README.adoc": "= One\n", "peps/pep-0001.rst": "One\n===\n"}
    _, clone = landed(world, jep() + peps(), {**base, path: f"{title}\n\nText.\n"})
    assert citers(world, clone, own) == []
    assert citers(world, clone, other) == [(path, 1)]
    write_lf(clone / path, f"{title}\n\n{own} says so.\n")
    assert citers(world, clone, own) == [(path, title.count("\n") + 3)]


def test_a_longer_prefix_leaves_a_short_underline_and_the_title_is_still_read(world):
    # refs: AC-draft-198223-3
    """The act that rewrites the ids of a new prefix is `tessr fix` (UG-16.4); `tessr registry migrate` runs first, as
    the criterion names it."""
    title = "PEP-8 — Style"
    _, clone = landed(world, peps(), {"peps/pep-0008.rst": f"{title}\n{'=' * len(title)}\n\nText.\n"})
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace('prefix = "PEP"', 'prefix = "PEPLONG"'))
    ok(world.tessr(clone, "registry", "migrate", "peps"), "migrate")
    ok(world.tessr(clone, "fix"), "fix")
    assert findings(world, clone) == []
    lines = (clone / "peps/pep-0008.rst").read_text("utf-8").splitlines()
    assert lines[0] == "PEPLONG-8 — Style" and len(lines[1]) < len(lines[0]), lines
    land(world, clone)
    assert shown(world, clone, "peps", "PEPLONG-8") == "Style"
