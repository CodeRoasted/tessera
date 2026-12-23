"""AC-draft-9c0c28-1, what a repair may not carry (ADR-8.2): the identity baseline and the horizon, which nothing
verifies there, land after it; a file it may not adopt nor exclude has a way out; and it ends no Registry in silence.
Each `next:` is walked as printed (`support.splitnext`), its commits through the commit hook."""

from __future__ import annotations

import re

import pytest

from support.keyclasses import (CITES, TITLE, UNREGISTERED, Change, base, changed, directory, findings, held, judged,
                                land, only, repository, stage)
from support.routes import run_route
from support.splitnext import FIX_FIRST, REPAIR, follow, names, split
from support.upgrade import BASELINE_AT, CONFIG, clean
from support.world import run_bounded

START_AT = f"{CONFIG}#horizon.start"
BASELINE, START = "identity.baseline", "horizon.start"


def ordered(line: str) -> list[str]:
    """The parts of a `next:`, each as the key it lands: the repair, the baseline, the start."""
    out = []
    for part in split(line)[1]:
        out.append(REPAIR if part.startswith(REPAIR) else START if part == "the move of the horizon"
                   else ", ".join(names(part)))
    return out


def refused(world, *valid: Change):
    """The fixture whose last valid configuration makes the changes `valid`, HEAD~1, its tip's title refused; and that
    configuration."""
    repo = repository(world)
    first = repo.git("rev-parse", "HEAD")
    for change in valid:
        land(repo, changed(held(repo), Change(change.key, first)), f"{change.key} declared")
    good = held(repo)
    land(repo, changed(good, TITLE), "a title that is no string")
    return repo, good


# -- The baseline and the start land after the repair -----------------------------------------------------------------

@pytest.mark.parametrize("key, code, where", [(BASELINE, "E-CHECK-BASELINE", BASELINE_AT),
                                              (START, "E-CHECK-START", START_AT)])
@pytest.mark.parametrize("declared", [False, True], ids=["set", "moved forward"])
def test_a_repair_that_moves_the_baseline_or_the_start_lands_first_then_the_move(world, key, code, where, declared):
    # refs: AC-draft-9c0c28-1, ADR-6.2, AC-343
    repo, good = refused(world, *([Change(key)] if declared else []))
    stage(repo, changed(good, Change(key, repo.git("rev-parse", "HEAD~1"))))
    error = only(repo, code, where)
    assert ordered(error["next"]) == [REPAIR, key], error
    if declared is (key == START):
        follow(repo, error["next"], valid=good)


def test_a_repair_that_removes_the_baseline_is_refused_as_one_that_sets_it(world):
    # refs: AC-draft-9c0c28-1
    repo, good = refused(world, Change(BASELINE))
    stage(repo, changed(good, Change(BASELINE)))
    error = only(repo, "E-CHECK-BASELINE", BASELINE_AT)
    assert ordered(error["next"]) == [REPAIR, BASELINE], error
    follow(repo, error["next"], valid=good)


def test_on_another_branch_the_repair_lands_by_its_merge(world):
    # refs: AC-draft-9c0c28-1, AC-343
    repo, good = refused(world)
    repo.git("switch", "-q", "-c", "mending")
    stage(repo, changed(good, Change(BASELINE, repo.git("rev-parse", "HEAD~1"))))
    line = only(repo, "E-CHECK-BASELINE", BASELINE_AT)["next"]
    assert re.fullmatch(rf"land {REPAIR}\b[^,;]* alone on main \(merge or pull request\), then the change to "
                        rf"{re.escape(BASELINE)}", line), line


def test_a_repair_that_vouches_for_a_baseline_is_refused_at_its_key(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """Every key of `[identity]` is verified by itself, `vouched` as `baseline` is."""
    repo, good = refused(world)
    stage(repo, changed(good, Change("identity.vouched", "DEC-1")))
    only(repo, "E-CHECK-BASELINE", BASELINE_AT)


def test_a_repair_that_moves_both_gives_the_baseline_and_names_the_start_last(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo, good = refused(world)
    tip = repo.git("rev-parse", "HEAD~1")
    stage(repo, changed(good, Change(BASELINE, tip), Change(START, tip)))
    error = only(repo, "E-CHECK-BASELINE", BASELINE_AT)
    assert ordered(error["next"]) == [REPAIR, BASELINE, START], error
    follow(repo, error["next"], valid=good)


@pytest.mark.parametrize("back", ["removed", "moved back"])
def test_a_repair_that_takes_the_start_back_is_given_tessr_fix_which_leaves_the_repair(world, back):
    # refs: AC-draft-9c0c28-1, AC-352
    repo = repository(world)
    older, start = repo.git("rev-parse", "HEAD"), land(repo, base(), "a later commit", {"later.txt": "later\n"})
    good = changed(base(), Change(START, start))
    land(repo, good, "the start declared")
    land(repo, changed(good, TITLE), "a title that is no string")
    stage(repo, base() if back == "removed" else changed(base(), Change(START, older)))
    assert only(repo, "E-CHECK-START", START_AT)["next"] == "tessr fix"
    fixed = repo.tessr("fix")
    assert fixed.code == 0 and held(repo) == good, fixed.out + fixed.err + repo.read(CONFIG)
    repo.git("add", "-A")
    repo.passes_hook("the repair, the start written back")


def test_a_repair_that_moves_the_baseline_and_removes_the_start_writes_the_start_back_first(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo, good = refused(world, Change(START))
    stage(repo, changed(good, Change(BASELINE, repo.git("rev-parse", "HEAD~1")), Change(START)))
    error = only(repo, "E-CHECK-BASELINE", BASELINE_AT)
    assert (split(error["next"])[0], ordered(error["next"])) == ([FIX_FIRST], [REPAIR, BASELINE]), error
    follow(repo, error["next"], valid=good)


@pytest.mark.parametrize("key, code, where", [(BASELINE, "E-CHECK-BASELINE", BASELINE_AT),
                                              (START, "E-CHECK-START", START_AT)])
def test_neither_key_silences_a_section_whose_identity_changed(world, key, code, where):
    # refs: AC-draft-9c0c28-1
    repo = repository(world)
    land(repo, base(), "a citation", {CITES: "# Cites\n\nSee DEC-1.1.\n"})
    rewritten = "# One\n\n## 1. Else\n\nAnother text.\n\n## 2. Second\n\nText two.\n"
    land(repo, base(), "the section rewritten", {"docs/dec/DEC-001-one.md": rewritten})
    land(repo, changed(base(), TITLE), "a title that is no string")
    stage(repo, base())
    assert judged(repo) == [("E-CITE-IDENTITY", f"{CITES}:3:5")]
    stage(repo, changed(base(), Change(key, repo.git("rev-parse", "HEAD"))))
    assert judged(repo) == [(code, where)]


# -- A file a repair may not adopt ------------------------------------------------------------------------------------

def test_an_unregistered_file_leaves_the_repair_and_comes_back_excluded_or_adopted(world):
    # refs: AC-draft-9c0c28-1
    repo, good = refused(world)
    text = "# Notes\n\nNo number.\n"
    excluded = changed(good, Change("registries.dec.storage.exclude", ["notes.md"]))
    stage(repo, excluded, {UNREGISTERED: text})
    error = only(repo, "E-ENTRY-UNREGISTERED", UNREGISTERED)
    assert error["next"] == (
        f"take {UNREGISTERED} out of the tree and land the repair; then put it back, and exclude it "
        f"(registries.dec.storage.exclude) or adopt it: tessr adopt {UNREGISTERED} --plan"), error

    stage(repo, good, {UNREGISTERED: None})
    repo.passes_hook("the repair, the file taken out")
    repo.push()
    repaired = repo.git("rev-parse", "HEAD")

    stage(repo, excluded)
    repo.passes_hook("the pattern")
    repo.push()
    stage(repo, excluded, {UNREGISTERED: text})
    repo.passes_hook("the file, excluded")

    repo.git("reset", "-q", "--hard", repaired)
    repo.git("push", "-q", "--force", "origin", "main")
    repo.write({UNREGISTERED: text})
    adopts(repo, error["next"])


def test_an_unnumbered_row_leaves_the_repair_and_comes_back_adopted(world):
    # refs: AC-draft-9c0c28-1
    repo, good = refused(world)
    chores = repo.read("docs/chores.md")
    stage(repo, good, {"docs/chores.md": chores + "\n## Feed the cat\n\nTwice.\n"})
    error = only(repo, "E-ENTRY-UNREGISTERED", "docs/chores.md:7:4")
    assert error["next"] == (
        "take the row feed-the-cat out of docs/chores.md and land the repair; then write it back and adopt it: "
        "tessr adopt docs/chores.md#feed-the-cat --plan"), error

    stage(repo, good, {"docs/chores.md": chores})
    repo.passes_hook("the repair, the row taken out")
    repo.push()
    repo.write({"docs/chores.md": chores + "\n## Feed the cat\n\nTwice.\n"})
    adopts(repo, error["next"])


def adopts(repo, line: str) -> None:
    """The adoption `line` ends on, its plan then the apply the plan prints, and the commit of what it wrote."""
    def run(command: str):
        assert command.startswith("tessr "), command
        return run_bounded(["sh", "-c", re.sub(r"\btessr\b", "python3 -m tessr", command)], cwd=repo.path,
                           env=repo.world.env, capture_output=True, encoding="utf-8")

    done = run_route(line, run)
    assert done.returncode == 0, done.stdout + done.stderr
    repo.git("add", "-A")
    repo.passes_hook("what the repair left out, adopted")
    repo.push()
    clean(repo.check("--tree", "default"), "adopted")


# -- A repair ends no Registry in silence -----------------------------------------------------------------------------

def test_a_repair_that_ends_or_renames_a_registry_is_refused_as_a_declaration_is(world):
    # refs: AC-draft-9c0c28-1, ADR-23.2.6, ADR-1.2
    ordinary = repository(world, name="ordinary")
    repo, good = refused(world)
    ended = Change("registries.brief")
    renamed = Change("registries.short", directory("BRF", "brief", lifetime="temporary"))
    for changes, code, location in (((ended,), "E-CONVERGE-REMOVED", CONFIG),
                                    ((ended, renamed), "E-CONVERGE-PREFIX", None)):
        found = []
        for tree in (ordinary, repo):
            stage(tree, changed(good, *changes))
            found.append([(error["location"], error["next"]) for error in findings(tree) if error["code"] == code])
        assert found[0] and found[1] == found[0], "a repair's refusal is the one a declaration's commit gives"
        assert location in (None, found[1][0][0])
