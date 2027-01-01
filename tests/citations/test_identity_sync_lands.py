"""What `tessr sync` writes on a branch is what its plan lists, and what the branch's landing needs: the judge's tests of
the repairs, and of the histories where a green branch still lands red."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal

import pytest

from support.landedrepo import FIRST, MOVES, REGISTRIES, SECOND, directory, document, errors, landed, unhooked, write
from support.world import command_shim, path_first

TWO = ("Two", "Text two.")


def moves(repo) -> list[str]:
    full = repo / MOVES
    return full.read_text("utf-8").splitlines() if full.exists() else []


def topic(world, files: dict[str, str]):
    repo = landed(world, files)
    world.git(repo, "switch", "-q", "-c", "topic")
    return repo


def step(world, repo, files: dict[str, str]) -> None:
    write(repo, files)
    unhooked(world, repo, "A step of the branch")


def lands(world, repo) -> list[tuple[str, str]]:
    """The findings of the merge commit that lands `topic` as it stands, everything committed."""
    unhooked(world, repo, "What sync wrote") if world.git(repo, "status", "--porcelain") else None
    assert errors(world, repo, "--tree", "HEAD") == []
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "Land", "topic")
    return errors(world, repo, "--tree", "HEAD")


def synced(world, repo) -> tuple[dict, dict]:
    """The plan, then the apply of its digest."""
    plan = world.tessr(repo, "sync", "--plan", "--json").json()
    done = world.tessr(repo, "sync", "--digest", plan["digest"], "--json")
    assert done.code == 0, done.out
    return plan, done.json()


def test_the_plan_lists_the_relink_that_a_rewrite_makes_due(world):
    # refs: ADR-5.2, ADR-6.2, AC-57
    """The branch moves a file exactly, which needs no line; `sync` then rewrites a stale Citation in it, so the landing
    no longer sees an exact move."""
    repo = topic(world, {SECOND: "# Second\n\nCites DEC-1.1.\n"})
    step(world, repo, {FIRST: document(TWO, ("One", "Text one."))})
    world.git(repo, "mv", SECOND, "docs/dec/DEC-002-moved.md")
    unhooked(world, repo, "Move the file")
    plan, done = synced(world, repo)
    assert [item["to"] for item in plan["stale"]] == ["DEC-1.2"]
    assert plan["relinks"] == done["relinks"] == [{"id": "DEC-2", "path": "docs/dec/DEC-002-moved.md"}]
    assert "relink\tDEC-2\tdocs/dec/DEC-002-moved.md" in moves(repo)
    assert lands(world, repo) == []


@pytest.mark.parametrize("validated", [False, True], ids=["sync", "draft stop"])
def test_a_confirmed_title_that_cites_a_draft_is_no_conflict_at_the_grant(world, validated):
    # refs: ADR-2.2, ADR-6.2, AC-57, AC-275
    """The branch renames and edits the cited section in one commit, its new title citing a draft, and confirms it: the
    line names the draft, which every reader reads through the Ledger's map once it is granted."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    if validated:
        assert world.tessr(repo, "draft", "start").code == 0
    draft = re.search(r"DEC-draft-\w+-\d+", world.tessr(repo, "mint", "dec", "New", "--provisional").out)[0]
    step(world, repo, {FIRST: document((f"Uno of {draft}", "Edited."), TWO)})
    assert world.tessr(repo, "fix", "confirm", "DEC-1.1").code == 0
    unhooked(world, repo, "Confirm it")
    if validated:
        done = world.tessr(repo, "draft", "stop", "--plan")
        assert done.code == 0, done.out + done.err
    done = world.tessr(repo, *(("draft", "stop") if validated else ("sync",)))
    assert done.code == 0, done.out + done.err
    assert lands(world, repo) == [], moves(repo)


def test_a_race_for_the_number_keeps_the_answer_true(world):
    # refs: ADR-2.2, ADR-6.2, AC-57, AC-275
    """The new title cites a draft, and another clone takes the number that the draft would get while `sync` pushes: the line
    of `fix confirm` names the title as it was written, and is read through the Ledger's map."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    other = world.root / "other"
    world.git(world.root, "clone", "-q", str(world.root / "remote.git"), str(other))
    assert world.tessr(other, "status").code == 0
    draft = re.search(r"DEC-draft-\w+-\d+", world.tessr(repo, "mint", "dec", "New", "--provisional").out)[0]
    step(world, repo, {FIRST: document((f"Uno of {draft}", "Edited."), TWO)})
    assert world.tessr(repo, "fix", "confirm", "DEC-1.1").code == 0
    unhooked(world, repo, "Confirm it")
    bin_, flag = world.root / "racing", world.root / "race"
    write(world.root, {"race": ""})
    command_shim(bin_, "git", f"""import os, subprocess, sys
if "push" in sys.argv[1:] and os.path.exists({str(flag)!r}):
    os.remove({str(flag)!r})
    with open({str(world.root / "race.out")!r}, "wb") as out:
        subprocess.run([sys.executable, "-m", "tessr", "mint", "dec", "Taken"], cwd={str(other)!r}, stdin=subprocess.DEVNULL,
                       env={{**os.environ, "PATH": {world.env["PATH"]!r}}}, stdout=out, stderr=out)
sys.exit(subprocess.run([{shutil.which("git")!r}, *sys.argv[1:]]).returncode)
""")
    world.tessr(repo, "system", "engine", "stop")
    done = world.tessr(repo, "sync", env={"PATH": path_first(bin_, world.env["PATH"])})
    world.tessr(repo, "system", "engine", "stop")
    assert not flag.exists() and "DEC-3" in (world.root / "race.out").read_text("utf-8")
    assert done.code == 0 and "## 1. Uno of DEC-4\n" in (repo / FIRST).read_text("utf-8"), done.out + done.err
    assert lands(world, repo) == [], moves(repo)


def test_fix_confirm_writes_no_two_lines_that_conflict(world):
    # refs: ADR-6.2, AC-57
    """The branch renames and edits the cited section in one commit, then renames it again: the branch's walk needs the
    first title, its landing the second. The two lines `fix confirm` writes are read, or it refuses before any write."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    step(world, repo, {FIRST: document(("Uno", "Edited."), TWO)})
    step(world, repo, {FIRST: document(("Ein", "Edited."), TWO)})
    done = world.tessr(repo, "fix", "confirm", "DEC-1.1")
    assert done.code != 0 and moves(repo) == [] or errors(world, repo) == [], moves(repo)


def test_a_sync_of_a_far_adopt_line_tells_its_gap(world):
    # refs: ADR-5.2, AC-23
    """`adopt --provisional` of a file numbered by a time, then the sync that grants it, its plan first."""
    far = "docs/log/LOG-202612231507.md"
    repo = landed(world, {"docs/log/LOG-1.md": "# One\n"}, REGISTRIES + directory("log", "LOG", "docs/log"))
    world.git(repo, "switch", "-q", "-c", "topic")
    step(world, repo, {far: "# Far\n"})
    assert world.tessr(repo, "adopt", far, "--provisional").code == 0
    engine = repo / ".git/tessera/engine.json"
    try:
        plan, done = synced(world, repo)
    except BaseException:  # an engine still counting answers no stop: the test ends it itself
        if engine.exists():
            os.kill(json.loads(engine.read_text("utf-8"))["pid"], getattr(signal, "SIGKILL", signal.SIGTERM))
            engine.unlink()
        raise
    assert plan["gaps"] == [{"registry": "log", "prefix": "LOG", "from": 2, "to": 202612231506}]
    assert [item["id"] for item in done["mappings"]] == ["LOG-202612231507"]
