"""AC-draft-fab8ce-1 and -2: a merge in progress is finished by the answer given in it, and its check reads no more history than its
commit's; one answer serves one question. Which answers count, and which questions are one, is enumerated in
`test_identity_title_model_steps.py` and `test_identity_title_every_case.py`; here are git, the hook, the commands and the price, a
count of calls of the product's functions, the same on every machine and under every load."""

from __future__ import annotations

import subprocess
import sys
import threading

import pytest

from support.check import shim
from support.pending import ALPHA, BETA, GAMMA, NEW, RED, RULES, Scene, at, built, rules, unindexed
from support.world import SRC, run_bounded
from tessr.engine.service import Service

FEW, MANY = 10, 40
"""How many lines cite a section, no two alike."""
SHORT, LONG = 5, 20
"""How many commits each of the two branches makes to the file that holds them, none of which touches a citing line."""
TENTH = 10
"""What the lines and the commits may add together, beyond what each adds alone: a tenth of the smallest check, which is ten
times what the threads of one run add by chance."""


def notes(lines: int, top: object, bottom: object) -> str:
    return (f"Top {top}.\n\n# Notes\n" + "".join(f"\nRule number {line} is {at(1 + line % 3)}.\n" for line in range(lines))
            + f"\n## End\n\nBottom {bottom}.\n")


def calls(scene: Scene) -> int:
    """The calls of the product's functions that a first `check --tree staged` makes, in this process; it finds nothing."""
    unindexed(scene)
    made = [0]

    def seen(frame, event, _):
        made[0] += event == "call" and frame.f_code.co_filename.startswith(str(SRC))

    service = Service(scene.repo)
    threading.setprofile(seen)
    sys.setprofile(seen)
    try:
        service.begin_operation()
        errors = service.check("staged", False, None)["errors"]
    finally:
        sys.setprofile(None)
        threading.setprofile(None)
    assert errors == [], errors
    return made[0]


def merging(world, lines: int, commits: int) -> Scene:
    """Two branches that each changed the file `commits` times, and their merge in progress, with no conflict left."""
    scene = Scene(world, {"notes.md": notes(lines, "", "")}, repo=built(world, f"repo-{lines}-{commits}"))
    scene.git("switch", "-q", "-c", "work")
    for turn in range(commits):
        scene.write("notes.md", notes(lines, "", turn))
        scene.commit(f"work {turn}")
    scene.git("switch", "-q", "main")
    for turn in range(commits):
        scene.write("notes.md", notes(lines, turn, ""))
        scene.commit(f"main {turn}")
    scene.git("switch", "-q", "work")
    scene.git("merge", "-q", "--no-ff", "--no-commit", "main")
    if not (scene.repo / ".git" / "MERGE_HEAD").exists():
        raise RuntimeError("no merge is in progress: the scene proves nothing")
    return scene


def test_a_longer_history_costs_the_check_of_a_merge_no_more_for_many_citing_lines_than_for_few(world):
    # refs: AC-draft-fab8ce-1, ADR-6.2
    counts = {(lines, commits): calls(merging(world, lines, commits)) for lines in (FEW, MANY) for commits in (SHORT, LONG)}
    few, many = (counts[lines, LONG] - counts[lines, SHORT] for lines in (FEW, MANY))
    assert many - few <= counts[FEW, SHORT] // TENTH, (
        f"{LONG - SHORT} commits more on each side add {few} calls for {FEW} lines and {many} for {MANY}: {counts}")


ASKED = "E-CITE-IDENTITY"
BEFORE = {"notes.md": f"See {at(1)} for the cache.\n", "same.md": "Before.\n"}


def solved(scene: Scene) -> None:
    """The one conflict of the merge in progress solved, and all staged."""
    scene.write("same.md", "Both.\n")
    scene.add()


def committed(scene: Scene, env: dict[str, str]) -> subprocess.CompletedProcess:
    solved(scene)
    return run_bounded(["git", "commit", "-q", "-m", "the merge"], cwd=scene.repo, env=env, capture_output=True, encoding="utf-8")


def merge(scene: Scene, onto: str, other: str) -> None:
    scene.git("switch", "-q", onto)
    scene.world.git(scene.repo, "merge", other, check=False)
    if not (scene.repo / ".git" / "MERGE_HEAD").exists():
        raise RuntimeError("no merge is in progress: the scene proves nothing")


def verdict(scene: Scene) -> list[str]:
    return [one.code for one in scene.found("HEAD")]


@pytest.mark.parametrize(("onto", "other", "items", "told", "answer"), [
    ("work", "main", (RED, BETA, GAMMA), "tessr fix confirm --plan DEC-1.1", "fix confirm DEC-1.1"),
    ("work", "main", (NEW, RED, BETA, GAMMA), "tessr fix renumber --plan DEC-1.1=", "fix renumber DEC-1.1=DEC-1.2"),
    ("main", "work", (RED, BETA, GAMMA), "tessr fix confirm --plan DEC-1.1", "fix confirm DEC-1.1")],
    ids=["confirmed on work", "renumbered on work", "confirmed on main"])
def test_the_answer_that_a_merge_in_progress_asks_for_ends_it_and_outlives_its_landing(world, tmp_path, onto, other, items, told,
                                                                                       answer):
    # refs: AC-draft-fab8ce-1, ADR-6.2, RUL-167.2
    """`main` was landed with the question, past the hook."""
    scene, env = Scene(world, BEFORE), {**world.env, **shim(tmp_path)}
    scene.git("branch", "work")
    for branch in ("work", "main"):
        scene.git("switch", "-q", branch)
        scene.write("same.md", f"{branch}.\n")
        if branch == "main":
            scene.items(*items)
        scene.commit(branch)
    assert verdict(scene) == [ASKED]
    assert scene.tessr("setup", "hooks").code == 0
    merge(scene, onto, other)
    unanswered = committed(scene, env)
    if onto == "work":
        assert unanswered.returncode == 1 and ASKED in unanswered.stderr, unanswered.stderr
    else:
        assert unanswered.returncode == 0, "`HEAD` holds the question, and the merge adds none"
        scene.git("reset", "-q", "--hard", "HEAD~1")
        merge(scene, onto, other)
        solved(scene)
    (asked,) = scene.found("staged")
    assert asked.code == ASKED and told in asked.next, asked
    assert scene.tessr(*answer.split()).code == 0
    done = committed(scene, env)
    assert done.returncode == 0, done.stderr
    assert verdict(scene) == []
    if onto == "main":
        return
    for landing, owed in {("merge", "-q", "--no-ff", "--no-edit", "work"): [], ("merge", "-q", "--squash", "work"): [],
                          ("rebase", "-q", "-X", "theirs", "main", "work"): [ASKED]}.items():
        scene.git("switch", "-q", "-C", "landed", "main")
        scene.world.git(scene.repo, *landing)
        if "--squash" in landing:
            scene.commit("squashed")
        assert verdict(scene) == owed, landing


def test_a_merge_s_own_answer_is_written_once_more_than_its_two_sides_hold_it_together(world, tmp_path):
    # refs: AC-draft-fab8ce-1, ADR-6.2
    scene, env = Scene(world, BEFORE), {**world.env, **shim(tmp_path)}

    def retitled(*items: str, answered: bool = True) -> None:
        scene.items(*items)
        assert not answered or scene.tessr("fix", "confirm", at(1)).code == 0
        scene.commit(f"{items[0]} {len(items)}")
    scene.git("branch", "work")
    for branch in ("work", "main"):
        scene.git("switch", "-q", branch)
        scene.write("same.md", f"{branch}.\n")
        retitled(RED, BETA, GAMMA)
    retitled(ALPHA, BETA, GAMMA)
    retitled(RED, BETA, GAMMA, NEW, answered=False)
    assert verdict(scene) == [ASKED]
    assert scene.tessr("setup", "hooks").code == 0
    merge(scene, "main", "work")
    solved(scene)
    assert [one.code for one in scene.found("staged")] == [ASKED]
    assert scene.tessr("fix", "confirm", at(1)).code == 0
    lines = scene.text(".tessera/moves").splitlines()
    assert sum(f"\t{ALPHA}\t{RED}\t" in line for line in lines) == 3, lines
    done = committed(scene, env)
    assert done.returncode == 0, done.stderr
    assert verdict(scene) == []


ONE, OTHER = "fix confirm DEC-1.1", "fix renumber DEC-1.1=DEC-1.2"
EACH_LINE = ("on each line that means what DEC-1.1 holds now: add a word that no such line holds; on each other line: cite the section "
             "it meant, or take the citation out; where the file takes no word: commit without the line, then write it again")


def refused(scene: Scene, *questions: tuple[str, ...]) -> None:
    """Both commands refuse, each naming one line of each of `questions`, the files that it asks about, and write nothing."""
    before = scene.contents()
    for command, code in ((ONE, "E-CONFIRM-STATE"), (OTHER, "E-RENUMBER-SOURCE")):
        for plan in ((), ("--plan",)):
            done = scene.tessr(*command.split(), *plan)
            assert done.code == 1 and code in done.err and EACH_LINE in done.err, done.err
            assert [sum(f"{name}.md:1:" in done.err for name in files) for files in questions] == [1] * len(questions), done.err
    assert scene.contents() == before


def asked_twice(world, second: str = ALPHA) -> tuple[Scene, str, str]:
    """`main` with two questions, and the commits that ask them; `work` parted before."""
    scene = Scene(world, {"old.md": f"Old {at(1)}.\n", "same.md": "Before.\n"})
    scene.git("branch", "work")
    scene.items(NEW, BETA, GAMMA)
    first = scene.commit("the first change")
    scene.items(second, BETA, GAMMA)
    scene.write("new.md", f"Now {at(1)}.\n")
    scene.commit("another section, cited")
    scene.items(RED, BETA, GAMMA)
    scene.write("same.md", "main.\n")
    return scene, first, scene.commit("the second change")


@pytest.mark.parametrize("second", [ALPHA, NEW], ids=["a title that came back", "the title that the first change gave"])
def test_two_questions_of_one_address_are_answered_on_each_line(world, second):
    # refs: AC-draft-fab8ce-2, ADR-6.2
    scene, first, last = asked_twice(world, second)
    found = {one.file: one for one in scene.found("HEAD")}
    assert {name: one.code for name, one in found.items()} == {"old.md": ASKED, "new.md": ASKED}
    assert first[:12] in found["old.md"].message and last[:12] in found["new.md"].message, found
    refused(scene, ("new",), ("old",))
    scene.write("new.md", f"Now {at(1)} surely.\n")
    assert [(one.file, one.code) for one in scene.found()] == [("old.md", ASKED)]
    scene.write("old.md", "Old.\n")
    assert scene.found() == []


@pytest.mark.parametrize("answer", ["on the line", "by the command"])
def test_two_questions_that_a_merge_in_progress_brings_end_in_its_commit(world, tmp_path, answer):
    # refs: AC-draft-fab8ce-2, ADR-6.2
    scene, _, _ = asked_twice(world)
    scene.git("switch", "-q", "work")
    scene.write("same.md", "work.\n")
    scene.commit("work")
    assert scene.tessr("setup", "hooks").code == 0
    merge(scene, "work", "main")
    solved(scene)
    refused(scene, ("new",), ("old",))
    scene.write("old.md", "Old.\n")
    if answer == "on the line":
        scene.write("new.md", f"Now {at(1)} surely.\n")
    else:
        assert scene.tessr(*ONE.split()).code == 0
    done = committed(scene, {**world.env, **shim(tmp_path)})
    assert done.returncode == 0, done.stderr
    assert verdict(scene) == []


@pytest.mark.parametrize("onto", ["main alone", "main that merged it before", "work", "main"])
def test_one_section_cited_many_times_is_one_question_unless_a_line_enters_by_a_merge(world, onto):
    # refs: AC-draft-fab8ce-2, ADR-6.2
    scene = Scene(world, {"old.md": f"Old {at(1)}.\n", "same.md": "Before.\n"})
    for name in ("new", "third"):
        scene.write(f"{name}.md", f"The {name} {at(1)}.\n")
        scene.commit(name)
    scene.git("switch", "-q", "-c", "work")
    scene.write("fourth.md", f"The fourth {at(1)}.\n")
    scene.write("same.md", "work.\n")
    scene.commit("work")
    scene.git("switch", "-q", "main")
    if onto == "main that merged it before":
        scene.git("merge", "-q", "--no-ff", "--no-edit", "work")
    scene.items(RED, BETA, GAMMA)
    scene.write("same.md", "main.\n")
    scene.commit("main")
    if onto in ("work", "main"):
        merge(scene, onto, "main" if onto == "work" else "work")
        solved(scene)
    assert len(scene.found("staged")) == (3 if onto == "main alone" else 4)
    if onto == "main":
        refused(scene, ("fourth",), ("new", "old", "third"))
        return
    assert scene.tessr(*ONE.split()).code == 0
    scene.add()
    assert scene.found("staged") == []


def test_the_index_and_the_working_tree_ask_two_questions(world):
    # refs: AC-draft-fab8ce-2, ADR-6.2
    """Both are "your change". The index leaves the first section no title it had; the working tree, the second, moved there."""
    scene = Scene(world, {"new.md": f"The second {at(2)}.\n", "old.md": f"The first {at(1)}.\n"})
    scene.items(BETA, GAMMA)
    scene.add()
    scene.items(RED, GAMMA)
    refused(scene, ("new",), ("old",))


def test_lines_older_than_the_page_s_own_history_are_asked_from_the_version_of_each(world):
    # refs: AC-draft-fab8ce-2, ADR-6.2
    """The document is moved and rewritten in one commit, and relinked: both lines are asked about from before its first version."""
    scene = Scene(world, {"old.md": f"Old {at(1)}.\n"})
    scene.items(NEW, BETA, GAMMA)
    scene.commit("another section")
    scene.write("new.md", f"Now {at(1)}.\n")
    scene.commit("cited")
    moved = "docs/dec/v2/DEC-1.md"
    (scene.repo / moved).parent.mkdir()
    scene.git("mv", RULES, moved)
    scene.write(moved, rules(RED, "Other.", "Else.", "More.", "Much."))
    scene.commit("moved and rewritten")
    assert scene.tessr("relink", "DEC-1", moved).code == 0
    scene.commit("relinked")
    refused(scene, ("new",), ("old",))
