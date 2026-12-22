"""AC-549: the Prompt hint never names the project's own Global entry unless the prompt writes its Address
(ADR-22.2, ADR-23.2.1). The fixture is a repository in local mode whose `project.name` is `widget`, with the directory
Registry `doc` (`DOC`) and a Global registry over `docs/lexicon.md` (`LEX`) declaring `Widget` (`LEX-1`), `Widget
engine` (`LEX-2`) and `Ledger` (`LEX-3`), each bound in file order by the Global ledger's creation; a variant declares
`Gizmo`, with the alias `Widget`, as `LEX-1`; another names its project `other`. Each prompt is sent to `tessr system
hint - --json` and to the hook door (`support.hint`). Neither prefix is one this repository declares, so this file,
which its citation scope reads, cites nothing by them."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.hint import hook_printed
from support.world import World, local_repo_with

REGISTRIES = """\
schema = 15

[project]
name = "{project}"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
aliases = "Aliases"
"""
ROWS = {"widget": ("| Widget |  | The product. |", "| Widget engine |  | The one process per clone. |",
                   "| Ledger |  | The allocation history. |"),
        "alias": ("| Gizmo | Widget | The product, by another name. |", "| Widget engine |  | The one process per clone. |",
                  "| Ledger |  | The allocation history. |")}
CROWD = tuple(f"Widgte{suffix}" for suffix in "abcdef")
"""Six names, `LEX-4` to `LEX-9`, each one edit from `widgte` with its first code point and of 7 code points: each a
name `"Widgte"` misspells (ADR-22.2.3), as `Widget` is, one more than the note shows."""
ROWS["plain"] = ("| Gizmo |  | The product, by another name. |", *ROWS["widget"][1:])
ROWS["crowd"] = ROWS["widget"] + tuple(f"| {name} |  | A near name. |" for name in CROWD)
"""The declaring rows of each fixture, in file order: the first is `LEX-1`."""
PROMPTS = ("How do I install Widget?", "how do I install WIDGET", "What is the ledger of widget?",
           "Restart the Widget engine", "What does LEX-1 say?", 'What is "widget"?', 'What is "Widgte"?')
"""The criterion's prompts."""


def project_repo(world: World, project: str = "widget", rows: str = "widget") -> Path:
    """The fixture, `project` its `project.name` and `ROWS[rows]` its declaring rows, every name bound in file order."""
    lexicon = "# Lexicon\n\n| Term | Aliases | Meaning |\n|---|---|---|\n" + "".join(row + "\n" for row in ROWS[rows])
    repo = local_repo_with(world, {"docs/doc/DOC-1.md": "# DOC-1 — Install\n\nRun the installer.\n",
                                   "docs/lexicon.md": lexicon},
                           registries=REGISTRIES.format(project=project), name=f"project-{project}-{rows}",
                           adopt=("docs/doc",))
    first = ROWS[rows][0].split("|")[1].strip()
    for name, address in ((first, "LEX-1"), ("Widget engine", "LEX-2"), ("Ledger", "LEX-3")):
        bound = world.tessr(repo, "brief", name, "--json")
        assert bound.code == 0 and bound.json()["resolved"]["address"] == address, (name, bound.out, bound.err)
    return repo


def items(world: World, repo: Path, prompt: str) -> list[tuple[str, str, str]]:
    """Each item of `tessr system hint - --json` for `prompt`, a complete answer: its Address, class and span."""
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8"))
    assert result.code == 0 and result.err == "", f"tessr system hint {prompt!r}: exit {result.code}\n{result}"
    answer = result.json()
    assert answer["partial"] is False, f"{prompt!r}: the title table is not complete: {answer}"
    return [(item["address"], item["class"], item["span"]) for item in answer["items"]]


def test_ac549_the_project_name_names_nothing(world):
    """AC-549: "How do I install Widget?" and "how do I install WIDGET" print nothing, through the JSON
    answer and through the hook door, as a prompt that names nothing does."""
    repo = project_repo(world)
    for prompt in ("How do I install Widget?", "how do I install WIDGET"):
        assert items(world, repo, prompt) == [], prompt
        assert hook_printed(world, repo, prompt) == "", f"{prompt!r}: the hook printed something"


def test_ac549_the_other_items_stay(world):
    """AC-549: "What is the ledger of widget?" answers `LEX-3` alone, its span `ledger`, and the note and
    the notice name the Ledger and not the product; "Restart the Widget engine" answers `LEX-2`, a longer name holding
    the project's, its span `Widget engine`; "What does LEX-1 say?" answers `LEX-1` of class `address`."""
    repo = project_repo(world)
    assert items(world, repo, "What is the ledger of widget?") == [("LEX-3", "name", "ledger")]
    printed = json.loads(hook_printed(world, repo, "What is the ledger of widget?"))
    note, notice = printed["hookSpecificOutput"]["additionalContext"], printed["systemMessage"]
    assert note.split("\n")[1:] == ['- "Ledger" (name "ledger")'] and notice == 'tessr: 1 relevant: "ledger"', \
        f"the note and the notice do not hold the Ledger alone:\n{note}\n{notice}"
    assert items(world, repo, "Restart the Widget engine") == [("LEX-2", "name", "Widget engine")]
    assert items(world, repo, "What does LEX-1 say?") == [("LEX-1", "address", "LEX-1")]


def test_ac549_quoted_the_project_name_is_no_near_item(world):
    """AC-549: `What is "widget"?` and `What is "Widgte"?` print nothing: the project's own Entry is no
    near item, nor a near candidate."""
    repo = project_repo(world)
    for prompt in ('What is "widget"?', 'What is "Widgte"?'):
        assert items(world, repo, prompt) == [], prompt
        assert hook_printed(world, repo, prompt) == "", f"{prompt!r}: the hook printed something"
    suggested = world.tessr(repo, "brief", "Widgte", "--json")
    assert suggested.code == 1 and [item["address"] for item in suggested.error()["suggestions"]] == ["LEX-1"], \
        f"brief, a refusal, still suggests the project's own Entry: {suggested.out}"


def test_ac549_an_alias_naming_the_project_leaves_out_its_entry_by_every_name(world):
    """AC-549, by an alias: `Gizmo`, with the alias `Widget`, as `LEX-1`: "what is widget" and "what is a
    gizmo" print nothing, and "What does LEX-1 say?" answers `LEX-1`."""
    repo = project_repo(world, rows="alias")
    assert items(world, repo, "what is widget") == [] and items(world, repo, "what is a gizmo") == []
    assert items(world, repo, "What does LEX-1 say?") == [("LEX-1", "address", "LEX-1")]


@pytest.mark.parametrize("rows", ["widget", "alias"])
def test_ac549_no_project_name_in_the_lexicon_nothing_changes(world, rows):
    """AC-549: named `other`, the project has no own Entry, and each prompt answers what the build before
    this criterion answers: the name `Widget` (or `Gizmo`'s alias) is `LEX-1`'s item, a quoted misspelling its near
    item."""
    repo = project_repo(world, project="other", rows=rows)
    answers = {prompt: items(world, repo, prompt) for prompt in PROMPTS}
    assert answers == {
        "How do I install Widget?": [("LEX-1", "name", "Widget")],
        "how do I install WIDGET": [("LEX-1", "name", "WIDGET")],
        "What is the ledger of widget?": [("LEX-3", "name", "ledger"), ("LEX-1", "name", "widget")],
        "Restart the Widget engine": [("LEX-2", "name", "Widget engine")],
        "What does LEX-1 say?": [("LEX-1", "address", "LEX-1")],
        'What is "widget"?': [("LEX-1", "name", "widget")],
        'What is "Widgte"?': [("LEX-1", "near", "Widgte")],
    }, json.dumps(answers, indent=1)


def test_ac549_the_project_s_own_entry_takes_no_place_among_the_near_candidates(world):
    """AC-549, no near candidate: `What is "Widgte"?` on a variant declaring six more names `widgte` misspells, as
    it misspells `Widget`, offers those six, the note showing five and counting the sixth: the project's own Entry is
    left out before the note's bound, never after."""
    repo = project_repo(world, rows="crowd")
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin='What is "Widgte"?'.encode("utf-8"))
    assert result.code == 0, result
    answer = result.json()
    near = [item["title"] for item in answer["items"] if item["class"] == "near"]
    assert near == list(CROWD)[:len(near)] and len(near) + answer["not_shown"] == len(CROWD) and answer["not_shown"], \
        f"the near candidates, those the note shows and the count it leaves out: {answer}"


def test_ac549_a_declared_name_no_ledger_binds_leaves_the_hint_answering(world):
    """AC-549's reading of the project's name, beside a name the tree declares and no Ledger binds: with the
    alias `Widget` written in `Gizmo`'s row and never bound (`E-ENTRY-UNREGISTERED`), the hint still answers, "Restart the Widget engine" its
    `LEX-2` alone."""
    repo = project_repo(world, project="widget", rows="plain")
    lexicon = repo / "docs/lexicon.md"
    lexicon.write_bytes(lexicon.read_bytes().replace(b"| Gizmo |  |", b"| Gizmo | Widget |"))
    world.commit_all(repo, "an alias no Ledger binds")
    declared = world.tessr(repo, "brief", "Widget", "--json")
    assert declared.code == 1 and declared.error()["code"] == "E-ENTRY-UNREGISTERED", declared.out
    assert items(world, repo, "Restart the Widget engine") == [("LEX-2", "name", "Widget engine")]
