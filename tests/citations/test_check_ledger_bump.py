"""A Registry whose Ledger was never created, and a document of it no name numbers, beside a schema bump (ADR-8.2):
the bump cannot be judged, and what would create the Ledger waits for the bump, so the `next:` takes the document out
until the bump has landed. The Registry `note` was declared and landed at the released schema, and never converged."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from support.upgrade import CONFIG, MODES, RELEASED, TOOL, Repository, clean, printed, repository

BOTH = pytest.mark.parametrize("mode", MODES)
NOTE = '\n[registries.note]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.note.storage]\n'
FOLDER = NOTE + 'kind = "directory"\npath = "docs/note"\n'
FILE = NOTE + 'kind = "file"\npath = "docs/notes.md"\n\n[registries.note.rows]\non = "heading"\nlevel = 2\n'
NOTE_1, AUTH, ROWS = "docs/note/NOTE-1.md", "docs/note/auth.md", "docs/notes.md"
FIRST = {NOTE_1: "# NOTE-1 — One\n\nThe first.\n"}
CITING = "docs/cites.md"
NUMBERED = "# Notes\n\n## NOTE-1 — One\n\nThe first.\n"
UNNUMBERED = NUMBERED + "\n## Auth\n\nWho may write.\n"


@dataclass(frozen=True)
class Undecided:
    """What the first Ledger of `note` would not adopt: how `note` is declared, the files it lands with, the `next:`
    while a bump waits, what a tree without the undecided part holds (None: no such file), and the adoption's path."""

    note: str
    files: dict[str, str]
    said: str
    without: dict[str, str | None]
    adopts: str


def adoption(path: str) -> str:
    return f"tessr setup converge && tessr adopt {path} --plan"


CASES = {
    "a-file": Undecided(FOLDER, {**FIRST, AUTH: "# Auth\n\nWho may write.\n"},
                        f"take {AUTH} out of the tree and land the schema bump; then put it back and adopt it: "
                        + adoption(AUTH), {AUTH: None}, AUTH),
    "rows": Undecided(FILE, {ROWS: UNNUMBERED},
                      f"take the unnumbered rows of {ROWS} out of the tree and land the schema bump; then put them back "
                      "and adopt them: " + adoption(ROWS), {ROWS: NUMBERED}, ROWS),
}


def declared(world, mode: str, schema: int, note: str, files: dict[str, str]) -> Repository:
    """The Default branch at `schema`, declaring `note` beside `files`, no Ledger of it created; `bump` checked out."""
    repo = repository(world, mode, schema)
    repo.commit({CONFIG: repo.read(CONFIG) + note, **files}, "note declared")
    repo.git("switch", "-q", "-c", "bump")
    return repo


def nexts(payload: dict) -> list[tuple[str, str]]:
    return [(error["code"], error["next"]) for error in payload["errors"]]


def ran(repo: Repository, *argv: str) -> str:
    done = repo.tessr(*argv)
    assert done.code == 0, f"tessr {' '.join(argv)}: {done.out}{done.err}"
    return done.out


def stopped_everywhere(repo: Repository, said: str) -> None:
    """The staged bump gives the one finding, its `next:` `said`, in every tree and by the hook."""
    route = [("E-CHECK-LEDGER", said)]
    for argv in (("--tree", "staged"), ("--tree", "staged", "--changed"), ()):
        found = repo.check(*argv)
        assert (found["exit"], nexts(found)) == (2, route), (argv, found)
    hooked = repo.hooked()
    assert hooked.returncode != 0 and [(code, line) for code, _, line in printed(hooked)] == route, hooked.stderr


@BOTH
@pytest.mark.parametrize("schema", RELEASED)
@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_what_the_first_ledger_would_not_adopt_leaves_the_tree_then_comes_back_once_the_bump_has_landed(
        world, mode, schema, case):
    # refs: AC-draft-3b2d9d-1
    repo = declared(world, mode, schema, case.note, case.files)
    repo.stage_bump()
    stopped_everywhere(repo, case.said)
    # Followed as printed.
    for path, text in case.without.items():
        repo.write({path: text}) if text is not None else (repo.path / path).unlink()
    repo.git("add", "-A")
    repo.passes_hook()
    clean(repo.check("--tree", "HEAD"), "the bump without it")
    repo.land("bump")
    clean(repo.check("--tree", "default"), "the bump landed")
    repo.write({path: case.files[path] for path in case.without})
    ran(repo, "setup", "converge")
    plan = ran(repo, "adopt", case.adopts, "--plan")
    assert "NOTE-2" in plan and f"next: tessr adopt {case.adopts}" in plan.splitlines(), plan


@BOTH
@pytest.mark.parametrize("schema", RELEASED)
def test_a_citation_the_first_ledger_would_not_decide_is_to_be_corrected_then_the_bump_landed(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = declared(world, mode, schema, FOLDER, {**FIRST, CITING: "As NOTE-9 says.\n"})
    repo.stage_bump()
    stopped_everywhere(repo, "cite a number that the initialisation of note adopts, then land the schema bump")
    repo.stage({CITING: "As NOTE-1 says.\n"})
    repo.passes_hook()
    repo.land("bump")
    clean(repo.check("--tree", "default"), "the bump landed")


@BOTH
@pytest.mark.parametrize("schema", RELEASED)
def test_control_a_registry_whose_every_document_states_its_number_is_judged_by_its_projection(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = declared(world, mode, schema, FOLDER, FIRST)
    repo.stage_bump()
    clean(repo.check("--tree", "staged"), "the bump staged")
    repo.passes_hook()
    repo.land("bump")
    ran(repo, "setup", "converge")
    clean(repo.check("--tree", "default"), "landed and converged")


@BOTH
@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_control_with_no_bump_the_line_converges_and_adopts_at_once(world, mode, case):
    # refs: AC-draft-3b2d9d-1
    repo = declared(world, mode, TOOL, case.note, case.files)
    repo.stage({"src/y.py": "y = 1\n"})
    assert nexts(repo.check("--tree", "staged")) == [("E-CHECK-LEDGER", adoption(case.adopts))]
