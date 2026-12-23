"""A tracked file whose name is not UTF-8: a read whose answer would name it is refused `E-FORM-PORTABLE`, located at
the first such name, its byte escaped, and any other read is answered (ADR-8.2)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from support.odd import SHOWN, Watched, odd_repo, odd_repo_of_its_own, one_error, said

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="macOS and Windows create no file so named")


def holding(world, text: str, *names: bytes) -> Path:
    """The fixture, `committed` with a file of each name."""
    return committed(world, odd_repo(world), text, *names)


def committed(world, repo: Path, text: str, *names: bytes) -> Path:
    """`repo` with a file of each name, a path from its root, committed, each holding `text`."""
    for name in names:
        Path(os.fsdecode(os.fsencode(repo) + b"/" + name)).write_bytes(text.encode("utf-8"))
    world.commit_all(repo, "a name that is not UTF-8")
    return repo


def refused_at(watched: Watched, repo: Path, argv: tuple[str, ...], path: str, location: str) -> None:
    """`argv` refused at `location` in both forms, its request to `path` sent once each time."""
    refused = watched.tessr(repo, *argv, "--json")
    assert len(watched.requests(path)) == 1, f"sent {len(watched.requests(path))} times: {refused.out[-400:]}"
    error = one_error(refused)
    assert (refused.code, error["code"], error["location"], error["found"]) == \
        (1, "E-FORM-PORTABLE", location, "a name that is not UTF-8"), error
    assert error["next"].endswith("git mv <file> <portable name>"), error
    told = watched.tessr(repo, *argv)
    assert (told.code, told.out, told.err.strip()) == (1, "", said(error))
    assert len(watched.requests(path)) == 2, "the text form sent its request again"


@pytest.mark.parametrize("text, argv, path", [("See DEC-7.\n", ("check",), "/v1/check"),
                                              ("See DEC-1.\n", ("brief", "DEC-1"), "/v1/brief")],
                         ids=["check, a finding in it", "brief, a Citer"])
def test_an_answer_that_would_name_a_file_whose_name_is_not_utf8_is_refused_at_it(world, text, argv, path):
    # refs: AC-draft-bd6c7f-1
    refused_at(Watched(world), holding(world, text, b"caf\xe9.md"), argv, path, f"{SHOWN}.md")


def test_the_refusal_is_located_at_the_first_such_name_in_path_order(world):
    # refs: ADR-8.2, AC-draft-bd6c7f-1
    repo = holding(world, "See DEC-1.\n", b"caf\xe9.md", b"b\xe9.md", b"a.md")
    refused_at(Watched(world), repo, ("brief", "DEC-1"), "/v1/brief", "b\\udce9.md")


@pytest.mark.parametrize("argv", [("adopt", "docs/dec"), ("adopt", "docs/dec", "--plan")], ids=" ".join)
def test_adopt_over_a_document_whose_name_is_not_utf8_is_refused_at_it_and_grants_nothing(world, argv):
    # refs: AC-draft-bd6c7f-1
    """The document states no number, in its name or its text, so nothing but its name refuses it. The remote is this
    test's own, and every ref of it, the Ledger of `dec` among them, is what it was."""
    repo = odd_repo_of_its_own(world)
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    committed(world, repo, "# A coffee\n\nIt is served hot.\n", b"docs/dec/caf\xe9.md")
    refs = world.git(repo, "ls-remote", "origin")
    assert "refs/tessera/alloc/dec" in refs, refs
    refused_at(Watched(world), repo, argv, "/v1/adopt", f"docs/dec/{SHOWN}.md")
    assert world.git(repo, "ls-remote", "origin") == refs


@pytest.mark.parametrize("argv", [("check",), ("brief", "DEC-2")], ids=" ".join)
def test_green_control_an_answer_that_names_no_such_file_is_given(world, argv):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build: what refusing every file so named would break."""
    done = Watched(world).tessr(holding(world, "See DEC-1.\n", b"caf\xe9.md"), *argv, "--json")
    assert done.code == 0, done.out + done.err
