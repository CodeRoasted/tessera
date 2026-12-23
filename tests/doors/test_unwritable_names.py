"""ADR-26.2.24.14 over a file's name that no line can carry: a line feed, an escape character, a mark that reorders the
text, a line separator, a byte that is no UTF-8. It stands in no `next:`, and in `found` with that character as its
escape.

What the message and the place of a refusal do with such a name is decided nowhere, so no test here judges them."""

from __future__ import annotations

import os
import sys
from urllib.parse import quote

import pytest

import support.world
from support.unwritable import CHARACTERS, found_defects, named, next_defects
from support.view import ok
from support.world import write_lf

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="names that only Linux file systems hold")

CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""


@pytest.fixture
def printed_as_it_is(monkeypatch):
    """The harness's own judgement of standard error cuts lines at the characters judged here: set aside, so that each
    failure says what is wrong with the name."""
    monkeypatch.setattr(support.world, "check_only_errors", lambda result, argv: None)


def linked(world, char: str) -> str:
    """A document links to a file the repository ignores."""
    repo = world.repo("repo")
    world.write_config(repo, CONFIG, "")
    (repo / "docs/doc").mkdir(parents=True)
    name = named(char, ".txt")
    (repo / name).write_text("text\n", "utf-8")
    write_lf(repo / ".gitignore", "*.txt\n")
    write_lf(repo / "docs/doc/DOC-1.md", f"# DOC-1 — One\n\nSee [it](../../{quote(os.fsencode(name))}).\n")
    world.commit_all(repo, "one")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    refused = world.tessr(repo, "check")
    assert refused.code == 1 and "error[E-LINK-TARGET]" in refused.err, refused.err
    return refused.err


def merged(world, char: str) -> str:
    """A merge would write its file inside the folder it reads."""
    folder = world.root / named(char)
    folder.mkdir()
    write_lf(folder / "trust.toml", "schema = 1\n")
    refused = world.tessr(world.root, "kb", "merge", str(folder), "--out", str(folder / "out.kb.zip"))
    assert refused.code == 1 and "error[E-CLI-USAGE]" in refused.err, refused.err
    return refused.err


def adopted(world, char: str) -> str:
    """A file of no Registry is adopted."""
    repo = world.repo("repo")
    world.write_config(repo, CONFIG, "")
    (repo / "docs/doc").mkdir(parents=True)
    write_lf(repo / named(char, ".md"), "# Text\n")
    world.commit_all(repo, "one")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    refused = world.tessr(repo, "adopt", named(char, ".md"), "--plan")
    assert refused.code == 1 and "error[E-ADOPT-OUTSIDE]" in refused.err, refused.err
    return refused.err


@pytest.mark.parametrize("char", CHARACTERS)
@pytest.mark.parametrize("refusal", [linked, merged], ids=["a link to it", "a merge of the folder"])
def test_a_file_s_name_no_line_can_carry_is_escaped_in_found_and_stands_in_no_next(world, printed_as_it_is, refusal, char):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14
    err = refusal(world, CHARACTERS[char])
    wrong = [*next_defects(err), *found_defects(err, CHARACTERS[char])]
    assert not wrong, "\n  ".join([*wrong, repr(err)])


@pytest.mark.parametrize("char", CHARACTERS)
def test_an_operand_no_line_can_carry_is_refused_as_any_other_and_escaped_in_found(world, printed_as_it_is, char):
    # refs: ADR-26.2.24.14
    err = adopted(world, CHARACTERS[char])
    wrong = found_defects(err, CHARACTERS[char])
    assert not wrong, "\n  ".join([*wrong, repr(err)])
