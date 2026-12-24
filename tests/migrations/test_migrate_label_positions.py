"""A migration of the Document form writes each label where the new rule puts it, whatever the shape of the node that
holds it, and leaves every other byte of the document."""

from __future__ import annotations

from support.world import local_repo_with

STORAGE = """\
schema = 15

[project]
name = "migrate"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
FORM = '\n[registries.dec.document]\nkind = "markdown"\n'


def rule(on: str, shape: str, syntax: str, at: str, required: bool = False) -> str:
    return (f'\n[[registries.dec.document.labels]]\non = "{on}"\nshape = "{shape}"\nsyntax = "{syntax}"\nat = "{at}"\n'
            + ("required = true\n" if required else ""))


# The item rule stands first: the heading that opens with `D1. ` is still a heading, and keeps its words.
BEFORE = STORAGE + FORM + (rule("item", "token", "{label}. ", "start") + rule("item", "number", "({label})", "end")
                           + rule("heading", "token", " {{#{label}}}", "end", required=True))
AFTER = STORAGE + FORM + (rule("item", "token", " [{label}]", "end") + rule("item", "number", "#{label} ", "start")
                          + rule("heading", "token", "{label}: ", "start", required=True))
LABELLED = """# DEC-1

## Context {#context}\x20\x20

## D1. is a version {#versions}

- D1. one line
- D2. a first line,
  and a second one that is longer
- D3. a long first line, then a short one:
  b
- a number at the end(4)
- a number on a line of its own
  (5)
- no label
"""
MOVED = """# DEC-1

## context: Context\x20\x20

## versions: D1. is a version

- one line [D1]
- a first line,
  and a second one that is longer [D2]
- a long first line, then a short one:
  b [D3]
- #4 a number at the end
- #5 a number on a line of its own
\x20\x20
- no label
"""


def migrated(world, repo) -> str:
    result = world.tessr(repo, "registry", "migrate", "dec", "--json")
    assert result.code == 0, result.out + result.err
    assert result.json()["rewrites"] == [], "a change of label syntax moves no address"
    return (repo / "docs/dec/DEC-1.md").read_text("utf-8")


def test_a_label_whose_rule_changes_end_moves_there_and_back_on_nodes_of_one_line_and_of_several(world):
    # refs: AC-36
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": LABELLED}, registries=BEFORE, adopt=("docs/dec",))
    world.write_config(repo, AFTER, remote="")
    assert migrated(world, repo) == MOVED
    world.commit_all(repo, "the labels at their other end")
    world.write_config(repo, BEFORE, remote="")
    assert migrated(world, repo) == LABELLED.replace("of its own\n  (5)", "of its own(5)\n  ")


UNFORMED = """# DEC-1

## Budget total {#sum}

## Budget

### Total

## intro: Options

### Total

-
- {#D1} an item
"""
FORMED = """# DEC-1

## sum: Budget total

## budget: Budget

### budget-total: Total

## intro: Options

### intro-options-total: Total

-
- D1) an item
"""


def test_a_first_label_form_keeps_the_labels_already_written_and_takes_no_name_for_them(world):
    # refs: AC-36
    """`Budget total` has a label, so the label `budget-total` stays free for the section its slug path names; the
    heading that already reads as the new form is left as it is, and so is an empty item."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": UNFORMED}, registries=STORAGE, adopt=("docs/dec",))
    world.write_config(repo, STORAGE + FORM + rule("heading", "token", "{label}: ", "start", required=True)
                       + rule("item", "token", "{label}) ", "start"), remote="")
    result = world.tessr(repo, "registry", "migrate", "dec", "--json")
    assert result.code == 0, result.out + result.err
    assert (repo / "docs/dec/DEC-1.md").read_text("utf-8") == FORMED


def test_a_form_that_labels_paragraphs_migrates_its_headings(world):
    para = rule("paragraph", "code", "{label}. ", "start")
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1\n\n## Context {#context}\n\nP1. A paragraph.\n"},
                           registries=STORAGE + FORM + rule("heading", "token", " {{#{label}}}", "end") + para,
                           adopt=("docs/dec",))
    world.write_config(repo, STORAGE + FORM + rule("heading", "token", "{label}: ", "start") + para, remote="")
    result = world.tessr(repo, "registry", "migrate", "dec")
    assert result.code == 0, result.out + result.err
    text = (repo / "docs/dec/DEC-1.md").read_text("utf-8")
    assert text == "# DEC-1\n\n## context: Context\n\nP1. A paragraph.\n"


def test_a_labelled_paragraph_of_several_lines_keeps_every_byte_when_the_headings_migrate(world):
    # refs: AC-36
    """Its label is on its first line; no later line is read for one, whether it looks like a label or like none."""
    para = rule("paragraph", "code", "{label}. ", "start")
    body = "P1. A first line {#context}\nP2. a second line, no label\nand a last one.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1\n\n## Context {#context}\n\n" + body},
                           registries=STORAGE + FORM + rule("heading", "token", " {{#{label}}}", "end") + para,
                           adopt=("docs/dec",))
    world.write_config(repo, STORAGE + FORM + rule("heading", "token", "{label}: ", "start") + para, remote="")
    assert migrated(world, repo) == "# DEC-1\n\n## context: Context\n\n" + body
