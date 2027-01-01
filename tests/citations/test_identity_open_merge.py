"""A merge in progress (UGD-8.3): what its check costs, and whether the `next:` of its finding ends the question.

The cost is a count of calls of the product's functions, the same on every machine and under every load, never a time."""

from __future__ import annotations

import subprocess
import sys
import threading

import pytest

from support.arranging import arranging
from support.check import shim
from support.pending import ALPHA, BETA, GAMMA, Scene, at, built, unindexed
from support.printed import commands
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


def calls(scene: Scene, tree: str) -> int:
    """The calls of the product's functions that a first `check` of `tree` makes, in this process; it finds nothing."""
    unindexed(scene)
    made = [0]

    def seen(frame, event, _):
        made[0] += event == "call" and frame.f_code.co_filename.startswith(str(SRC))

    service = Service(scene.repo)
    threading.setprofile(seen)
    sys.setprofile(seen)
    try:
        service.begin_operation()
        errors = service.check(tree, False, None)["errors"]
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


@pytest.mark.parametrize("committed", [
    pytest.param(False, id="in progress", marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
        "while a merge is in progress, check reads the whole history of a file that both sides changed once for each "
        "citing line of it, so its work is lines times versions"))),
    pytest.param(True, id="committed")])
def test_a_longer_history_costs_the_check_of_a_merge_no_more_for_many_citing_lines_than_for_few(world, committed):
    # refs: ADR-6.2, AC-243
    counts = {}
    with arranging("the merges and their checks"):
        for lines in (FEW, MANY):
            for commits in (SHORT, LONG):
                scene = merging(world, lines, commits)
                if committed:
                    scene.commit("the merge")
                counts[lines, commits] = calls(scene, "HEAD" if committed else "staged")
    few, many = (counts[lines, LONG] - counts[lines, SHORT] for lines in (FEW, MANY))
    assert many - few <= counts[FEW, SHORT] // TENTH, (
        f"{LONG - SHORT} commits more on each side add {few} calls for {FEW} lines and {many} for {MANY}: {counts}")


RETITLED = "Alpha, said otherwise."
SAID = "if it is the same section renamed: "
TRIES = 3
"""How often the author does what the refusal says, before the scene says that it never ends."""


def asking(world, main_asks: bool) -> Scene:
    """A merge of `main` into `work` in progress, its one conflict resolved and staged. `main` gave a section another title. Where
    `main_asks`, the line that cites the section is older than both branches, so `main` was landed with the question; else
    `work` alone holds the line, and the merge alone asks."""
    cites = f"See {at(1)} for the cache.\n"
    scene = Scene(world, {"notes.md": cites if main_asks else "Nothing yet.\n"})
    scene.git("switch", "-q", "-c", "work")
    scene.write("notes.md", cites)
    scene.write("same.md", "Work.\n")
    scene.commit("work")
    scene.git("switch", "-q", "main")
    scene.items(RETITLED, BETA, GAMMA)
    scene.write("same.md", "Main.\n")
    scene.commit("main")
    asked = scene.tessr("check", "--tree", "HEAD").code
    scene.git("switch", "-q", "work")
    if asked != int(main_asks) or scene.tessr("check", "--tree", "HEAD").code != 0:
        raise RuntimeError("the two branches are not as the scene says")
    hooks = scene.tessr("setup", "hooks")
    if hooks.code != 0:
        raise RuntimeError(hooks.err)
    world.git(scene.repo, "merge", "main", check=False)
    scene.write("same.md", "Work and main.\n")
    return scene


@pytest.mark.parametrize("main_asks", [
    pytest.param(True, id="main was landed with the question", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason=(
            "an answer given in a merge in progress does not count where a parent asks the same question, and the next: "
            "line gives that answer all the same: the hook refuses the merge however often it is followed"))),
    pytest.param(False, id="the merge alone asks")])
def test_the_next_line_of_a_question_in_a_merge_in_progress_leads_to_a_commit(world, tmp_path, main_asks):
    # refs: ADR-6.2, RUL-167.2
    """The author knows that the section was renamed, and does what the refusal says for that, each command as printed, then
    without its `--plan`."""
    with arranging("the merge in progress"):
        scene = asking(world, main_asks)
    env = {**world.env, **shim(tmp_path)}

    def committed() -> subprocess.CompletedProcess:
        scene.add()
        return run_bounded(["git", "commit", "-q", "-m", "the merge"], cwd=scene.repo, env=env, capture_output=True,
                           encoding="utf-8")

    done, ran = committed(), []
    with arranging("the first refusal"):
        assert done.returncode == 1 and f'"{ALPHA}"' in done.stderr and SAID in done.stderr, done.stderr
    for _ in range(TRIES):
        if done.returncode == 0:
            break
        said = [line.partition("next: ")[2] for line in done.stderr.splitlines() if "next: " in line]
        for command in [command for line in said for command in commands(line) if SAID not in line or " renumber " not in command]:
            for words in dict.fromkeys((command, command.replace(" --plan", ""))):
                one = run_bounded(words.split(), cwd=scene.repo, env=env, capture_output=True, encoding="utf-8")
                ran.append((words, one.returncode))
        done = committed()
    assert done.returncode == 0, f"still refused once {ran} ran: {done.stderr}"
    checked = scene.tessr("check", "--tree", "HEAD")
    assert checked.code == 0, checked.err
