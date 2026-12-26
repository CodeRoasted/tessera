"""A number of more than 4,300 digits, its leading zeros aside: it is the number of no Entry wherever it stands, a
Citation, an argument, a heading, a file name, a line of the Moves file, a file of a Ledger or an option, and no command
fails on it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.oddfiles import FILES, LONG, MOVES, NOTES, citers, held, in_each_tree, judged, listed, odd_repo, put
from support.restore import hand_commit
from support.view import ok
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

UNKNOWN = "E-CITE-UNKNOWN"
LONG_NUMBERS = {"5,000 digits": LONG, "4,300 digits": "9" * 4_300, "4,301 digits": "9" * 4_301}


def answers(world, repo: Path) -> None:
    """The brief of DEC-1 is answered: what an engine that failed on a file, or on its last question, does not do."""
    result = world.tessr(repo, "brief", "DEC-1")
    assert result.code == 0, result.err[-400:]


@pytest.mark.parametrize("number", LONG_NUMBERS.values(), ids=LONG_NUMBERS)
def test_a_citation_of_a_long_number_is_unknown_in_every_file_and_tree(world, number):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    put(world, repo, {NOTES: f"See DEC-{number}.\nSee DEC-{number}.2 too.\n",
                      "tool.py": f"# DEC-{number}\n# DEC-{number}.2\n"})
    expected = (1, [(UNKNOWN, place) for place in (f"{NOTES}:1:5", f"{NOTES}:2:5", "tool.py:1:3", "tool.py:2:3")])
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"), expected)
    answers(world, repo)


def test_a_long_number_of_the_global_registry_is_refused_at_each_place(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3, AC-432
    """As any number of that Registry is: its names are cited, never its numbers."""
    repo = odd_repo(world)
    put(world, repo, {NOTES: f"See WORD-{LONG}.\n", "tool.py": f"# WORD-{LONG}\n"})
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"), (
        1, [("E-CITE-NAME-NUMBER", f"{NOTES}:1:5"), ("E-CITE-NAME-NUMBER", "tool.py:1:3")]))
    answers(world, repo)


def test_the_zeros_before_a_number_are_not_of_its_length(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    zeros = "0" * 5_000
    put(world, repo, {NOTES: f"See DEC-{zeros}1.\n"})
    assert judged(world, repo) == (0, [])
    assert citers(world, repo, "DEC-1") == [f"{NOTES}:1"]
    put(world, repo, {NOTES: f"See DEC-{zeros}{LONG}.\n"})
    assert judged(world, repo) == (1, [(UNKNOWN, f"{NOTES}:1:5")])


def test_a_section_with_a_long_number_is_no_section(world):
    # refs: ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    put(world, repo, {NOTES: f"See DEC-1.{LONG}.\n"})
    assert judged(world, repo) == (1, [("E-CITE-SECTION", f"{NOTES}:1:5")])
    answers(world, repo)


def of_a_candidate(world, repo: Path, name: str, heading: str) -> list:
    """What `check` says of the staged tree and of a commit that hold a document of that name and heading, less the
    Citation that the heading writes. Git's index takes a name longer than a file system does."""
    write_lf(repo / "text", f"{heading}\n\nA text.\n")
    blob = world.git(repo, "hash-object", "-w", "text")
    (repo / "text").unlink()
    path = f"docs/adr/{name}.md"
    world.git(repo, "read-tree", "HEAD")
    world.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    commit = world.git(repo, "commit-tree", world.git(repo, "write-tree"), "-p", "HEAD", "-m", "a candidate")
    said = []
    for tree in ("staged", commit):
        code, findings = judged(world, repo, "--tree", tree)
        said.append((code, [(found, place.replace(path, "<path>")) for found, place in findings if found != UNKNOWN]))
    return said


@pytest.mark.parametrize(("name", "heading"), [
    ("free", f"# DEC-{LONG} — Title"), (f"DEC-{LONG}", "# Title"), (f"DEC-{LONG}-title", "# Title"),
    (f"DEC-{LONG}", f"# DEC-{LONG} — Title")], ids=["heading", "name", "name-and-title", "both"])
def test_a_candidate_that_states_a_long_number_states_none(world, name, heading):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    stated = of_a_candidate(world, repo, name, heading)
    assert stated == of_a_candidate(world, repo, "free", "# Title"), str(stated)[-600:]
    world.git(repo, "read-tree", "HEAD")
    answers(world, repo)


def test_an_untracked_candidate_whose_heading_states_a_long_number_states_none(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo, said = odd_repo(world), []
    for heading in ("# Title", f"# DEC-{LONG} — Title"):
        write_lf(repo / "docs/adr/free.md", f"{heading}\n\nA text.\n")
        answer = world.tessr(repo, "check", "--json").json()
        said.append(listed(answer.get("unfinished", [answer.get("error")])))
    assert said[0] == said[1] and said[0], str(said)[-600:]
    answers(world, repo)


def test_a_row_that_states_a_long_number_fails_no_command(world):
    # refs: ADR-draft-32c1f8-13.2.3, ADR-draft-32c1f8-13.4
    repo = odd_repo(world)
    put(world, repo, {"docs/jobs.md": FILES["docs/jobs.md"] + f"\n## JOB-{LONG} — Long\n\nOpen.\n"})
    code, findings = judged(world, repo)
    assert code == 1 and "E-ENGINE-INTERNAL" not in dict(findings), str(findings)[-600:]
    assert world.tessr(repo, "brief", "JOB-1").code == 0
    answers(world, repo)


LINES = {
    "relink": f"relink\tDEC-{LONG}\tdocs/adr/DEC-1.md",
    "retire": f"retire\tDEC-{LONG}\t0",
    "retire, its successor": f"retire\tDEC-2\t0\tDEC-{LONG}",
    "retire, its generation": f"retire\tDEC-2\t{LONG}",
    "restore": f"restore\tDEC-{LONG}\t1",
    "restore, its generation": f"restore\tDEC-2\t{LONG}",
    "section, from": f"section\tDEC-{LONG}.1\tOne\tDEC-1.scope\tScope\t{'0' * 64}",
    "section, to": f"section\tDEC-1.old\tOld\tDEC-{LONG}.scope\tScope\t{'0' * 64}",
    "confirm": f"confirm\tDEC-{LONG}.1\tOne\tTwo\t{'0' * 64}",
    "released": f"released\tDEC-{LONG}\tDEC-1",
}


@pytest.mark.parametrize("line", LINES.values(), ids=LINES)
def test_a_line_of_the_moves_file_that_holds_a_long_number_is_refused_at_it(world, line):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    put(world, repo, {MOVES: f"# A comment.\n{line}\n"})
    assert judged(world, repo) == (1, [("E-MOVES-LINE", f"{MOVES}:2:1")])
    answers(world, repo)


@pytest.mark.parametrize("numbers", [LONG, f"{LONG}..", f"..{LONG}", f"1..{LONG}", f"2,{LONG}"],
                         ids=["alone", "from", "to", "range", "listed"])
def test_find_refuses_a_long_number_as_no_range(world, numbers):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    refused = world.tessr(repo, "find", "adr", "--n", numbers)
    assert refused.code == 1 and refused.err.startswith("tessr: error[E-FIND-RANGE]: "), refused.err[:200]
    answers(world, repo)


@pytest.mark.parametrize("argument", [f"DEC-{LONG}", f"DEC-{LONG}.2", f"DEC-0{LONG}", f"WORD-{LONG}", f"JOB-{LONG}"],
                         ids=["an-id", "a-section", "padded", "global", "a-row"])
@pytest.mark.parametrize("command", ["resolve", "brief"])
def test_an_argument_with_a_long_number_is_unknown_and_suggests_nothing(world, command, argument):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    repo = odd_repo(world)
    for form in ((), ("--json",)):
        refused = world.tessr(repo, command, argument, *form)
        assert refused.code == 1, (refused.out + refused.err)[-400:]
        assert (refused.json()["error"]["code"] if form else refused.err.split("[")[1].split("]")[0]) == \
            "E-RESOLVE-UNKNOWN", (refused.out + refused.err)[:200]
        assert "did you mean" not in refused.err, refused.err[-400:]
    answers(world, repo)


@pytest.mark.parametrize("argv", [
    ("retire", "{id}", "--force"), ("retire", "{id}", "--reason", "obsolete"),
    ("retire", "DEC-2", "--by", "{id}"), ("relink", "{id}", "docs/adr/DEC-1.md"),
    ("ledger", "restore", "{id}"), ("fix", "confirm", "{id}"), ("fix", "renumber", "{id}=DEC-1"),
    ("fix", "renumber", "DEC-1={id}")], ids=" ".join)
def test_a_command_given_a_long_number_refuses_it_as_an_unknown_one(world, argv):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    """Its refusal is that of an id never granted, and it writes nothing."""
    repo = odd_repo(world)
    before = held(world, repo)
    said = []
    for entry in ("DEC-999", f"DEC-{LONG}"):
        refused = world.tessr(repo, *(word.format(id=entry) for word in argv), "--json")
        assert refused.code == 1, (refused.out + refused.err)[-400:]
        said.append(refused.json()["error"]["code"])
    assert said[0] == said[1], said
    assert "--reason" not in argv or said[1] == "E-RETIRE-STATE", said
    assert held(world, repo) == before


REMOTE_REF = "refs/tessera/alloc/decisions"
LEDGER_REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "long-ledger"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
"""
LEDGER_FILES = {
    "counter": lambda rows: f"{LONG}\n",
    "entries": lambda rows: rows + f"{LONG}\tactive\tdocs/decisions/DEC-9.md\t{'0' * 40}\n",
    "granted": lambda rows: rows + f"{LONG}\t2026-01-02\n",
    "superseded": lambda rows: f"{LONG}\tDEC-1\n",
    "epoch": lambda rows: f"{LONG}\n",
}
"""Each file of a Ledger commit, and what it holds once a number of it is too long."""


def marked(clone: Path) -> object:
    """What the High-water file of `clone` holds of the Registry, None for nothing."""
    marks = clone / ".git/tessera/high-water.json"
    return json.loads(marks.read_text("utf-8")).get("decisions") if marks.is_file() else None


@pytest.mark.parametrize("name", LEDGER_FILES)
def test_a_ledger_commit_that_holds_a_long_number_is_no_ledger_commit(world, name):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3
    remote = world.seeded_remote(LEDGER_REGISTRIES, {"docs/decisions/.keep": ""})
    saw = world.clone(remote, "saw")
    ok(world.tessr(saw, "mint", "decisions", "One"), "mint")
    world.commit_all(saw, "one document")
    world.git(saw, "push", "-q", "origin", "main")
    head = world.git(saw, "rev-parse", "refs/tessera/fetched/origin/decisions")
    longer = LEDGER_FILES[name](world.ledger_file(saw, head, name) or "")
    world.git(saw, "push", "-q", "origin", f"{hand_commit(world, saw, head, {name: longer}, 'by hand')}:{REMOTE_REF}")
    fresh = world.clone(remote, "fresh")
    said, mark = {}, marked(saw)
    assert mark is not None, "the clone that minted holds no mark"
    for clone in (saw, fresh):
        ok(world.tessr(clone, "system", "fetch"), f"fetch in {clone.name}, as of any commit that is no Ledger commit")
        assert marked(clone) == (mark if clone == saw else None)
        for argv in (("check",), ("brief", "DEC-1"), ("mint", "decisions", "Two")):
            refused = world.tessr(clone, *argv, "--json")
            error = refused.error()
            error = error[0] if isinstance(error, list) else error
            said[(clone.name, *argv)] = (refused.code, error["code"], error["location"])
    assert said == dict.fromkeys(said, (1, "E-ALLOC-REGRESSION", REMOTE_REF)), str(said)[-900:]
    assert marked(saw) == mark
