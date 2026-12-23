"""What `tessr sync` writes on a branch is what its plan lists, and what the branch's landing needs: the judge's tests of
the repairs beside `test_identity_landing.py`, and of the histories where a green branch still lands red."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal

import pytest

from support.landed import FIRST, MOVES, REGISTRIES, SECOND, directory, document, errors, landed, unhooked, write

TWO = ("Two", "Text two.")


def moves(repo) -> list[str]:
    full = repo / MOVES
    return full.read_text("utf-8").splitlines() if full.exists() else []


def ledgers(world, repo) -> str:
    return world.git(world.root / "remote.git", "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/alloc")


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


@pytest.mark.parametrize("staged", [False, True], ids=["unstaged", "staged"])
def test_an_uncommitted_edit_of_the_cited_section_keeps_its_landing_line(world, staged):
    # refs: ADR-6.2, AC-57
    """The branch renames the cited section in a commit; the edit of its body is not committed when `sync` runs."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    step(world, repo, {FIRST: document(("Uno", "Text one."), TWO)})
    write(repo, {FIRST: document(("Uno", "Edited."), TWO)})
    if staged:
        world.git(repo, "add", "-A")
    plan, done = synced(world, repo)
    assert [item["kind"] for item in plan["landing"]] == ["confirm"]
    assert done["landing"] == plan["landing"] and moves(repo) == [plan["landing"][0]["line"]]
    assert lands(world, repo) == []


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


def test_sync_writes_the_section_line_its_plan_lists(world):
    # refs: ADR-6.2, AC-57
    """A cited section edited, then moved: `main` cites its old Address again before the branch lands, and the line
    leads that Citation to the new one."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    step(world, repo, {FIRST: document(("One", "Edited."), TWO)})
    step(world, repo, {FIRST: document(TWO, ("One", "Edited."))})
    plan, done = synced(world, repo)
    assert [item["kind"] for item in plan["landing"]] == ["section"]
    assert done["landing"] == plan["landing"] and moves(repo) == [plan["landing"][0]["line"]]
    unhooked(world, repo, "What sync wrote")
    world.git(repo, "switch", "-q", "main")
    step(world, repo, {"late.md": "Late, DEC-1.1.\n"})
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "Land", "topic")
    assert errors(world, repo, "--tree", "HEAD") == [("E-CITE-STALE", "late.md:1:7")]


def test_a_refused_landing_grants_no_number(world):
    # refs: ADR-6.2, ADR-2.2, AC-57, AC-275
    """`sync` refuses before the first grant: a line of the moves file sends the section elsewhere."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    step(world, repo, {FIRST: document(("Uno", "Text one."), TWO)})
    step(world, repo, {FIRST: document(("Uno", "Edited."), TWO)})
    line = world.tessr(repo, "sync", "--plan", "--json").json()["landing"][0]["line"].split("\t")
    write(repo, {MOVES: "\t".join(["section", *line[1:3], "DEC-1.2", "Nothing", line[4]]) + "\n"})
    assert world.tessr(repo, "mint", "dec", "New", "--provisional").code == 0
    before, held = ledgers(world, repo), moves(repo)
    for argv in (("sync", "--plan"), ("sync",)):
        done = world.tessr(repo, *argv, "--json")
        assert done.code == 1 and done.json()["error"]["code"] == "E-MOVES-CONFLICT", done.out
    assert (ledgers(world, repo), moves(repo)) == (before, held)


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


def test_a_race_for_the_number_keeps_the_landing_line_true(world):
    # refs: ADR-2.2, ADR-6.2, AC-57, AC-275
    """The renamed title cites a draft, and another clone takes the number the draft would get after `sync` computed the
    line and before it pushes: the line names the title as it was written."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    other = world.root / "other"
    world.git(world.root, "clone", "-q", str(world.root / "remote.git"), str(other))
    assert world.tessr(other, "status").code == 0
    draft = re.search(r"DEC-draft-\w+-\d+", world.tessr(repo, "mint", "dec", "New", "--provisional").out)[0]
    step(world, repo, {FIRST: document((f"Uno of {draft}", "Text one."), TWO)})
    step(world, repo, {FIRST: document((f"Uno of {draft}", "Edited."), TWO)})
    bin_, flag = world.root / "racing", world.root / "race"
    bin_.mkdir()
    write(world.root, {"race": ""})
    write(bin_, {"git": f"""#!/bin/sh
case " $* " in *" push "*) if [ -f '{flag}' ]; then rm '{flag}'
  (cd '{other}' && PATH='{world.env["PATH"]}' python3 -m tessr mint dec Taken) >'{world.root}/race.out' 2>&1; fi;; esac
exec '{shutil.which("git")}' "$@"
"""})
    (bin_ / "git").chmod(0o755)
    world.tessr(repo, "system", "engine", "stop")
    done = world.tessr(repo, "sync", env={"PATH": f"{bin_}:{world.env['PATH']}"})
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


@pytest.mark.parametrize("confirmed", [False, True], ids=["line of sync", "line of fix confirm"])
def test_a_section_renamed_again_after_its_line_still_lands(world, confirmed):
    # refs: ADR-6.2, AC-57
    """The branch holds the line of its section's first new title, by `sync` or by `fix confirm`, and renames it again."""
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n"})
    if not confirmed:
        step(world, repo, {FIRST: document(("Uno", "Text one."), TWO)})
    step(world, repo, {FIRST: document(("Uno", "Edited."), TWO)})
    assert world.tessr(repo, *(("fix", "confirm", "DEC-1.1") if confirmed else ("sync",))).code == 0
    step(world, repo, {FIRST: document(("Ein", "Edited."), TWO)})
    assert errors(world, repo) == []
    done = world.tessr(repo, "sync")
    assert done.code == 0, done.out + done.err
    assert lands(world, repo) == []


def test_a_section_renamed_in_a_file_the_branch_renames_lands(world):
    # refs: ADR-5.2, ADR-6.2, AC-57
    """One commit renames the cited section in place, the next renames its file: the merge breaks the Citation, so `sync`
    writes its line beside the `relink`."""
    second = SECOND, "docs/dec/DEC-002-moved.md"
    repo = topic(world, {"plan.md": "Cites DEC-2.1.\n", second[0]: document(("One", "Text one."), TWO, title="Second")})
    step(world, repo, {second[0]: document(("Uno", "Text one."), TWO, title="Second")})
    world.git(repo, "mv", *second)
    unhooked(world, repo, "Rename the file")
    assert world.tessr(repo, "sync").code == 0
    assert lands(world, repo) == [], moves(repo)


def test_a_section_line_states_the_title_as_sync_leaves_it(world):
    # refs: ADR-6.2, AC-57
    """The title holds a stale Address twice, once in code, which `sync` never rewrites."""
    third = "docs/dec/DEC-003-third.md"
    alpha, beta = ("Alpha", "Text alpha."), ("Beta", "Text beta.")
    repo = topic(world, {"plan.md": "Cites DEC-1.1.\n", third: document(alpha, beta, title="Third")})
    step(world, repo, {FIRST: document(("One", "Edited."), TWO)})
    step(world, repo, {FIRST: document(TWO, ("One", "Edited."))})
    step(world, repo, {FIRST: document(TWO, ("One of DEC-3.1, `DEC-3.1`", "Edited."))})
    step(world, repo, {third: document(beta, alpha, title="Third")})
    _, done = synced(world, repo)
    title = re.search(r"^## 2\. (.*)$", (repo / FIRST).read_text("utf-8"), re.M)[1]
    assert title == "One of DEC-3.2, `DEC-3.1`"
    assert [item["line"].split("\t")[4] for item in done["landing"]] == [title]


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
