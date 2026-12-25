"""The editor reads an id or a declared name between underscores that markdown shows as emphasis as it reads one
between asterisks (ADR-7.2, ADR-23.2.3): each request is sent on two files alike but for that spelling."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.lsp import Session, semantic_tokens
from support.names import names_fixture
from support.underscores import SCORE, SPELLINGS, STAR, everywhere, write_both
from support.world import FORMS_REGISTRIES, local_repo_with, write_lf

SPEC = "# SPEC-1 — Spec\n\n## 1 Scope\n\nWhat it holds.\n"
CITED = "# A\n\n~DEC-1~ and ~~see DEC-1~~.\n\n~DEC-999~\n\nThe ~Ledger~ holds ~~the Engine~~.\n"
LETTERS = "# A\n\nmy_DEC-1_file, _DEC-1_file, \\_DEC-1\\_, my_Ledger_file and `_DEC-1_`\n"


def path(folder: str, name: str) -> str:
    return f"docs/{folder}/{name}.md"


@pytest.fixture
def named(world) -> Path:
    repo = names_fixture(world)
    write_both(repo, {"cited": CITED})
    write_lf(repo / "docs/letters.md", LETTERS)
    world.commit_all(repo, "documents that cite")
    return repo


def test_the_editor_links_ids_and_names_between_underscores(world, named):
    # refs: ADR-7.2, ADR-23.2.3, AC-draft-32c1f8-8, AC-draft-32c1f8-10
    session = Session(world, named)
    for folder in SPELLINGS:
        session.open(path(folder, "cited"))
    session.open("docs/letters.md")
    star, score = (semantic_tokens(session, path(folder, "cited")) for folder in (STAR, SCORE))
    assert [(line, start, length) for line, start, length, _ in star] == [
        (2, 1, 5), (2, 18, 5), (4, 1, 7), (6, 5, 6), (6, 25, 6)]
    assert score == star
    assert semantic_tokens(session, "docs/letters.md") == []
    session.close()


def test_the_editor_opens_what_stands_between_underscores(world, named):
    # refs: ADR-7.2, ADR-23.2.3, AC-draft-32c1f8-8, AC-draft-32c1f8-10
    session = Session(world, named)
    for method in ("definition", "hover"):
        for line, character in ((2, 1), (2, 3), (2, 19), (6, 6), (6, 27)):
            star, score = (session.request(f"textDocument/{method}", session.at(path(folder, "cited"), line, character))
                           for folder in (STAR, SCORE))
            assert star and score == star, (method, line, character)
    found = session.request("textDocument/references", {**session.at(path(STAR, "cited"), 2, 1),
                                                        "context": {"includeDeclaration": False}})
    listed = {folder: [item["range"] for item in found if item["uri"] == (named / path(folder, "cited")).as_uri()]
              for folder in SPELLINGS}
    assert len(listed[STAR]) == 2 and listed[SCORE] == listed[STAR]
    session.close()


COMPLETED = {"prefix": ("~DE~", 3), "number": ("~DEC-~", 5), "section": ("~~SPEC-1.~~", 9)}
"""A line, and the character the cursor stands at, just before the marks that close the emphasis."""


def forms_repo(world) -> Path:
    return local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nText.\n", "docs/spec/SPEC-1.md": SPEC},
                           FORMS_REGISTRIES, adopt=("docs/dec", "docs/spec"))


def completed(session: Session, line: str, character: int) -> dict[str, list[tuple]]:
    """By spelling, what the editor offers in `line`, the last of a file: each label with what it writes and where."""
    out = {}
    for folder, spell in SPELLINGS.items():
        session.open(path(folder, "typed"), f"# A\n\n{spell(line)}\n")
        answer = session.request("textDocument/completion", session.at(path(folder, "typed"), 2, character))
        out[folder] = [(item["label"], item["textEdit"]) for item in answer["items"]]
    return out


@pytest.mark.parametrize("name", COMPLETED)
def test_the_editor_completes_an_id_between_underscores(world, name):
    # refs: ADR-7.2, ADR-25.2, AC-draft-32c1f8-8
    repo = forms_repo(world)
    write_both(repo, {"typed": "# A\n"})
    world.commit_all(repo, "a file to type in")
    session = Session(world, repo)
    offered = completed(session, *COMPLETED[name])
    assert offered[STAR] and offered[SCORE] == offered[STAR]
    session.close()


def test_the_editor_completes_a_name_between_underscores(world, named):
    # refs: ADR-23.2.3, ADR-25.2, AC-draft-32c1f8-10
    write_both(named, {"typed": "# A\n"})
    world.commit_all(named, "a file to type in")
    session = Session(world, named)
    offered = completed(session, "~Led~", 4)
    assert [label for label, _ in offered[STAR]] == ["Ledger"] and offered[SCORE] == offered[STAR]
    session.close()


def test_a_label_renamed_in_the_editor_is_rewritten_between_underscores(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = forms_repo(world)
    write_both(repo, {"everywhere": everywhere("SPEC-1.1")})
    world.commit_all(repo, "documents that cite")
    session = Session(world, repo)
    edit = session.request("textDocument/rename", {**session.at("docs/spec/SPEC-1.md", 2, 3), "newName": "4"})
    star, score = (edit["changes"].get((repo / path(folder, "everywhere")).as_uri(), []) for folder in (STAR, SCORE))
    assert len(star) == everywhere("SPEC-1.1").count("SPEC-1.1") and score == star
    session.close()
