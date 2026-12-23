"""What several folders cost, in git processes, and what a configuration without the mark `**/` prints: the bytes and
the processes of the build before the mark, recorded from main at 0e2b4969 into `tests/fixtures/mark_absent/`. The
first test is red until the mark is built (rule T5); the others are guards of what stands, green on main."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from support.folders import HEAD, Project, keps, ok, processes, project, registry, second_clone, shown, started, text
from support.nocaps import canonical
from support.recording_git import recorded, recording
from support.world import FIXTURES

RECORDED = FIXTURES / "mark_absent"
DOCUMENTS, FOLDERS = 200, 40
OF_THE_RUN = re.compile(r"(?<=draft-)[0-9a-f]{6}(?=-)|(?<=digest )[0-9a-f]{16}\b")
"""What a printed text holds of one run and `canonical` leaves: a clone's id in a Provisional id, a plan's digest."""


def spread(folders: list[str]) -> dict[str, str]:
    """`DOCUMENTS` documents dealt over `folders`, each citing the next number."""
    return {f"keps/{folders[(number - 1) % len(folders)]}{number}-note.md":
            text(f"Note {number}", f"After KEP-{number % DOCUMENTS + 1}.") for number in range(1, DOCUMENTS + 1)}


def test_forty_folders_start_as_many_git_processes_as_one(world):
    # refs: AC-draft-7a1c9d-11
    layouts = {"one": ["all/"], "forty": [f"group-{at}/{'part/' if at % 2 else ''}" for at in range(FOLDERS)]}
    counts = {}
    for name, folders in layouts.items():
        made = project(world, keps("**/{n}-{title}.md"), spread(folders), name)
        made.init()
        assert [state for state, _ in made.rows().values()] == ["active"] * DOCUMENTS
        clone = second_clone(made, f"{name}-clone")
        clone.stop()
        env, log = recording(world, f"recording-{name}")
        ok(clone.tessr("check", env=env))
        first = started(log)
        assert recorded(log), "the recording git recorded nothing, so it proves nothing"
        log.unlink()
        edited = next(path for path in spread(folders) if path.endswith("/7-note.md"))
        clone.write({edited: text("Note 7", "After KEP-8, edited.")})
        ok(clone.tessr("check", env=env))
        counts[name] = (first, started(log))
    assert counts["forty"] == counts["one"], counts


def unmarked(world) -> Project:
    """Two registries with one folder each, no mark: files named in place, and files named by their folder."""
    made = project(world, HEAD + registry("keps", "KEP", "keps", "{n}-{title}/README.md")
                   + registry("notes", "NOTE", "docs/notes", "{n:04}-{title}.md"),
                   {"keps/2-two/README.md": text("Two", "After KEP-5."), "keps/5-five/README.md": text("Five"),
                    "keps/5-five/page.md": text("A page"), "docs/notes/0001-first.md": text("First")})
    made.init()
    return made


def moves_one(made: Project) -> None:
    made.git("mv", "keps/2-two", "keps/2-deux")
    made.land()


def edits_and_moves(made: Project) -> None:
    made.git("mv", "keps/5-five/README.md", "keps/5-five/OLD.md")
    made.write({"keps/5-cinq/README.md": text("Five", "Written again."), "docs/notes/7-seven.md": text("Seven"),
                "docs/notes/sub/0008-below.md": text("Below")})
    made.git("add", "-A")


SCRIPT = (
    ("mint-plan", None, ("mint", "keps", "Six", "--plan")),
    ("mint", None, ("mint", "keps", "Six", "--also", "Seven")),
    ("draft", None, ("mint", "notes", "Second", "--provisional")),
    ("sync-plan", None, ("sync", "--plan")),
    ("sync", None, ("sync",)),
    ("check", None, ("check",)),
    ("move", moves_one, ("sync",)),
    ("registry-move", None, ("registry", "move", "keps", "--path", "proposals", "--plan")),
    ("detect", None, ("setup", "detect", "notes", "--plan")),
    ("check-staged", edits_and_moves, ("check", "--tree", "staged")),
    ("adopt", None, ("adopt", "docs/notes/sub/0008-below.md", "--plan")),
    ("status", None, ("status",)),
)
"""Each command with what the test does to the repository just before it."""


def printed(world) -> dict[str, str]:
    """What each command of `SCRIPT` prints, in order, on one fixture; each text canonical."""
    made, out = unmarked(world), {}
    for name, before, argv in SCRIPT:
        if before is not None:
            before(made)
        out[name] = OF_THE_RUN.sub("<run>", canonical(shown(made.tessr(*argv)), world.root))
    return out


def counted(world) -> dict[str, dict[str, int]]:
    """The git processes of a mint, a check, a move's sync and a draft's sync, each on an engine started for it."""
    made = unmarked(world)
    out = {"check": processes(made, "check", "check")[1], "mint": processes(made, "mint", "mint", "keps", "Six")[1]}
    moves_one(made)
    out["move"] = processes(made, "move", "sync")[1]
    ok(made.tessr("mint", "notes", "Second", "--provisional"))
    out["draft"] = processes(made, "draft", "sync")[1]
    return {name: dict(sorted(counter.items())) for name, counter in out.items()}


def recording_of(name: str) -> dict:
    return json.loads((RECORDED / name).read_text("utf-8"))


def test_without_the_mark_every_command_prints_the_bytes_of_the_build_before(world):
    # refs: AC-draft-7a1c9d-11
    answers, before = printed(world), recording_of("printed.json")
    assert list(answers) == list(before)
    differ = {name: (answers[name], before[name]) for name in before if answers[name] != before[name]}
    assert differ == {}, "\n\n".join(f"{name} prints\n{now}\nand the build before printed\n{then}"
                                     for name, (now, then) in differ.items())


@pytest.mark.skipif(os.name == "nt", reason="on Windows the engine runs PATH's git for a remote subcommand alone")
def test_without_the_mark_every_command_starts_the_processes_of_the_build_before(world):
    # refs: AC-draft-7a1c9d-11
    assert counted(world) == recording_of("processes.json")


def test_the_recorded_bytes_are_those_of_a_repository_that_works():
    """The record holds a grant, a refusal and a followed move, never one configuration error printed twelve times."""
    before = recording_of("printed.json")
    assert "KEP-6\tkeps/6-six/README.md" in before["mint"] and "NOTE-2" in before["sync"], before
    assert "recorded move KEP-2" in before["move"] and "E-FORM-NAME" in before["check-staged"], before
    assert Path(RECORDED).is_dir() and "E-CONFIG" not in "".join(before.values())
