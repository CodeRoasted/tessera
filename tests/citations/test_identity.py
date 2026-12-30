"""The identity of cited sections: AC-52 to AC-60 and AC-53.a. Every fixture is a git
repository whose history is part of the fixture, built here from scripted commits."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from support.finals import FinalAnswers
from support.fixing import offered
from support.tense import assert_plan_then_write
from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC, commit, fixture, write
from support.serving import bringing, credential
from support.world import (FORMS_REGISTRIES, OLD_GIT, clone_of, command_shim, index_root, local_repo_with, path_first,
                           run_bounded, write_lf)
from tessr.foundation.gitio import SCRATCH_PREFIX

SHAPE = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: ([^:\n]+:\d+:\d+|[^:\n]+): (.+); expected (.+), found (.+)\.$")


def errors(result) -> list[tuple[str, str]]:
    out = []
    for line in result.err.splitlines():
        match = SHAPE.match(line)
        if match is not None:
            out.append((match.group(1), match.group(2)))
    return out


def validate(world, repo: Path, tree: str = "worktree", env: dict[str, str] | None = None):
    """The tree judgement (Q1: `check --tree`, which calls the identity judge)."""
    return world.tessr(repo, "check", "--tree", tree, env=env)


def rebuild(world, repo: Path) -> None:
    assert world.tessr(repo, "system", "index", "rebuild").code == 0


def records(repo: Path, kind: str) -> list[dict]:
    root = index_root(repo) / kind
    return [json.loads(path.read_bytes()) for path in sorted(root.glob("*.json"))] if root.is_dir() else []


def attribution_at(repo: Path, tip: str) -> dict:
    found = [record["value"] for record in records(repo, "attributions") if record["key"]["tip"] == tip]
    assert len(found) == 1, f"attribution records at {tip}: {len(found)}"
    return found[0]


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def test_ac52_only_cited_nodes_are_judged(world):
    repo = fixture(world)
    uncited = (SPEC_DOC.replace("### 5.1 Another", "### 5.1 Renamed")
               .replace("### 5.2 Spare\n\nSpare body.", "### 5.3 Spare\n\nSpare body.")
               .replace("## 5 Later", "## 5 Rewritten").replace("Intro.", "Intro, rewritten."))
    write(repo, {"docs/spec/SPEC-1.md": uncited})
    world.git(repo, "add", "-A")
    result = validate(world, repo, "staged")
    assert result.code == 0, result.err
    world.git(repo, "commit", "-q", "-m", "uncited edits")
    body = uncited.replace("It has two lines.", "It has two lines, and a third clause.")
    write(repo, {"docs/spec/SPEC-1.md": body})
    world.git(repo, "add", "-A")
    result = validate(world, repo, "staged")
    assert result.code == 0, result.err


def refused_fixture(world, name: str = "repo") -> tuple[Path, str]:
    """The fixture, then a commit changing 4.1's title and body: the citation of SPEC-1.4.1 is refused."""
    repo = fixture(world, name)
    introducing = world.git(repo, "rev-parse", "HEAD")
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 rewritten")
    return repo, introducing


def test_ac53_meaning_by_plain_blame(world):
    repo, _ = refused_fixture(world)
    result = validate(world, repo, "HEAD")
    assert (result.code, errors(result)) == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")]), result.err
    commit(world, repo, {"docs/plan.md": PLAN.replace("for naming.", "for how names are chosen.")}, "rewrite the line")
    assert validate(world, repo, "HEAD").code == 0, "a rewritten citing line means its address's title at that commit"


def test_ac53_a_citation_written_after_the_own_scope_takes_its_meaning_from_its_own_line(world):
    # refs: AC-53, AC-424
    """After the repository's own scope an Address is a local Citation: the line above it, edited after 4.1 was
    rewritten, is not its line."""
    cites = "First words.\nSee own:" + ":SPEC-1.4.1.\n"
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/own.md": cites},
                           FORMS_REGISTRIES.replace('name = "forms"\n', 'name = "forms"\nscope = "own"\n'))
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 rewritten")
    commit(world, repo, {"docs/own.md": cites.replace("First", "Other")}, "the line above, edited")
    result = validate(world, repo, "HEAD")
    assert (result.code, errors(result)) == (1, [("E-CITE-IDENTITY", "docs/own.md:2:10")]), result.err


def test_ac53_pinned_inputs_change_no_verdict(world, tmp_path):
    repo, introducing = refused_fixture(world)
    baseline = validate(world, repo, "HEAD")
    assert baseline.code == 1
    ignore = repo / ".git/ignore-revs"
    write_lf(ignore, introducing + "\n")
    attributes = repo / ".git/info/attributes"
    attributes.parent.mkdir(exist_ok=True)

    def replace_ref() -> None:
        index = tmp_path / "replace.index"
        env = {**world.env, "GIT_INDEX_FILE": str(index)}
        run_bounded(["git", "read-tree", introducing], cwd=repo, env=env, check=True)
        blob = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=env, check=True, capture_output=True,
                           input=PLAN.replace("SPEC-1.4.1", "SPEC-1.5.1").encode()).stdout.decode().strip()
        run_bounded(["git", "update-index", "--cacheinfo", f"100644,{blob},docs/plan.md"], cwd=repo, env=env, check=True)
        tree = run_bounded(["git", "write-tree"], cwd=repo, env=env, check=True, capture_output=True).stdout.decode().strip()
        parent = world.git(repo, "rev-parse", f"{introducing}^")
        replacement = world.git(repo, "commit-tree", tree, "-p", parent, "-m", "replacement")
        world.git(repo, "replace", introducing, replacement)

    variants = [
        ("blame.ignoreRevsFile listing the introducing commit",
         lambda: world.git(repo, "config", "blame.ignoreRevsFile", str(ignore)),
         lambda: world.git(repo, "config", "--unset", "blame.ignoreRevsFile")),
        ("a global blame.ignoreRevsFile naming a missing file",
         lambda: world.git(repo, "config", "--global", "blame.ignoreRevsFile", str(tmp_path / "absent")),
         lambda: world.git(repo, "config", "--global", "--unset", "blame.ignoreRevsFile")),
        ("diff.algorithm=histogram", lambda: world.git(repo, "config", "diff.algorithm", "histogram"),
         lambda: world.git(repo, "config", "--unset", "diff.algorithm")),
        ("diff.indentHeuristic=false", lambda: world.git(repo, "config", "diff.indentHeuristic", "false"),
         lambda: world.git(repo, "config", "--unset", "diff.indentHeuristic")),
        ("blame.showRoot=true", lambda: world.git(repo, "config", "blame.showRoot", "true"),
         lambda: world.git(repo, "config", "--unset", "blame.showRoot")),
        ("a textconv driver on the citing file",
         lambda: (write_lf(attributes, "*.md diff=upper\n"),
                  world.git(repo, "config", "diff.upper.textconv", "tr a-z A-Z")),
         lambda: (write_lf(attributes, ""), world.git(repo, "config", "--unset", "diff.upper.textconv"))),
        ("a replace ref over the introducing commit", replace_ref,
         lambda: world.git(repo, "replace", "-d", introducing)),
    ]
    for label, arm, disarm in variants:
        arm()
        rebuild(world, repo)
        result = validate(world, repo, "HEAD")
        disarm()
        assert (result.code, result.err) == (baseline.code, baseline.err), f"{label}:\n{result.err}\n!=\n{baseline.err}"
    world.git(repo, "mv", "docs/plan.md", "docs/renamed.md")
    world.commit_all(repo, "rename the citing file, contents unchanged")
    renamed = validate(world, repo, "HEAD")
    assert (renamed.code, errors(renamed)) == (1, [("E-CITE-IDENTITY", "docs/renamed.md:3:5")]), renamed.err
    rebuild(world, repo)
    again = validate(world, repo, "HEAD")
    assert (again.code, again.err) == (renamed.code, renamed.err), "deleting the index changed a verdict or a message"


# -- AC-53.a -------------------------------------------------------------------------------------------------

def incremental_equals_full(world, repo: Path, last: str, tip: str, tree: str | None = None) -> tuple:
    rebuild(world, repo)
    assert validate(world, repo, last).code in (0, 1)
    first = validate(world, repo, tree or tip)
    incremental = attribution_at(repo, tip) if tree is None else None
    rebuild(world, repo)
    second = validate(world, repo, tree or tip)
    full = attribution_at(repo, tip) if tree is None else None
    assert (first.code, first.err) == (second.code, second.err), f"incremental:\n{first.err}\nfull:\n{second.err}"
    assert incremental == full, f"incremental attributions {incremental}\nfull {full}"
    return second, full


def test_ac53a_edit_then_revert_inside_the_range(world):
    repo = fixture(world)
    commit(world, repo, {"docs/short.md": "SPEC-1.5.1 is cited by a second, shorter file.\n"}, "a second citing file")
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 rewritten")
    last = world.git(repo, "rev-parse", "HEAD")
    commit(world, repo, {"docs/plan.md": PLAN.replace("for naming.", "for names.")}, "edit the citing line")
    tip = commit(world, repo, {"docs/plan.md": PLAN}, "revert it")
    result, attributions = incremental_equals_full(world, repo, last, tip)
    assert attributions["docs/plan.md"][0] == [3, tip], attributions
    assert [row[0] for row in attributions["docs/short.md"]] == [1], "each file is blamed on its own citation lines"
    assert result.code == 0, "the reverted line was introduced by the revert, which saw 4.1 titled Naming"


def test_ac53a_branch_merged_after_last_seen_takes_the_fallback(world):
    repo = fixture(world)
    fork = world.git(repo, "rev-parse", "HEAD")
    commit(world, repo, {"docs/plan.md": PLAN.replace("for naming.", "for the name.")}, "mainline changes the line")
    last = commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC + "\nMore.\n"}, "mainline moves on")
    world.git(repo, "checkout", "-q", "-b", "side", fork)
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC + "\nTrailer.\n"}, "branch keeps the old line")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-s", "ours", "--no-commit", "side")
    write(repo, {"docs/plan.md": PLAN, "docs/spec/SPEC-1.md": SPEC_DOC + "\nTrailer.\n"})
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "merge with the branch's version of the line")
    tip = world.git(repo, "rev-parse", "HEAD")
    ranged = world.git(repo, "blame", "--porcelain", "-L", "3,3", f"{last}..{tip}", "--", "docs/plan.md")
    boundary = ranged.split()[0]
    assert "boundary" in ranged.splitlines() and boundary not in (last, tip), \
        f"the range call must stop on a commit other than the last-seen tip for the fallback to fire: {ranged}"
    _, attributions = incremental_equals_full(world, repo, last, tip)
    root_plan = world.git(repo, "log", "--format=%H", "--diff-filter=A", "--", "docs/plan.md").split()[-1]
    assert attributions["docs/plan.md"][0] == [3, root_plan], attributions


def test_ac53a_citing_file_renamed_inside_the_range(world):
    repo, introducing = refused_fixture(world)
    last = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "mv", "docs/plan.md", "docs/moved.md")
    tip = world.commit_all(repo, "rename")
    result, attributions = incremental_equals_full(world, repo, last, tip)
    assert attributions["docs/moved.md"][0] == [3, introducing], attributions
    assert errors(result) == [("E-CITE-IDENTITY", "docs/moved.md:3:5")], result.err


def test_ac53a_staged_change_attributes_new_lines_to_the_judged_tree(world):
    repo = fixture(world)
    write(repo, {"docs/spec/SPEC-1.md": RETITLED, "docs/plan.md": PLAN + "Now SPEC-1.4.1 is the naming rule.\n",
                 "docs/new.md": "A new file citing SPEC-1.4.1.\n"})
    world.git(repo, "add", "-A")
    first = validate(world, repo, "staged")
    rebuild(world, repo)
    second = validate(world, repo, "staged")
    assert (first.code, first.err) == (second.code, second.err)
    assert errors(second) == [("E-CITE-IDENTITY", "docs/plan.md:3:5")], \
        "the unchanged line keeps its commit (refused); the added line is the judged tree's (resolves)"
    assert "your change gives SPEC-1.4.1" in second.err, second.err
    worktree = validate(world, repo, "worktree")
    assert (worktree.code, worktree.err) == (second.code, second.err), "the working tree judges as the index here"


def test_ac53a_rebased_tip_is_built_in_full(world):
    repo, _ = refused_fixture(world)
    base = world.git(repo, "rev-parse", "HEAD~1")
    world.git(repo, "checkout", "-q", "-b", "topic")
    last = commit(world, repo, {"docs/plan.md": PLAN + "Extra line.\n"}, "topic work")
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC + "\nMain moves.\n"}, "main moves")
    world.git(repo, "checkout", "-q", "topic")
    world.git(repo, "rebase", "-q", "main")
    tip = world.git(repo, "rev-parse", "HEAD")
    assert base and world.git(repo, "merge-base", "--is-ancestor", last, tip, check=False) == ""
    incremental_equals_full(world, repo, last, tip)


@pytest.mark.parametrize("hook", [(), ("--changed",)], ids=["staged", "staged-changed"])
def test_ac53a_citing_file_renamed_in_the_index_keeps_its_commits(world, hook):
    """Case (f): `docs/plan.md` renamed in the index to `docs/moved.md`, a line added above its citation lines. Its
    citation of SPEC-1.4.1 keeps the commit that introduced it, refused since 4.1 was rewritten, at its new line 4,
    whether `HEAD`'s record holds every line of `HEAD` (rule 2 answers from it) or the index was removed (the line's
    original path is no judged path, so the fallback answers); a line attributed to the judged tree or to `HEAD`'s
    commit would resolve."""
    repo, _ = refused_fixture(world)
    world.git(repo, "mv", "docs/plan.md", "docs/moved.md")
    write(repo, {"docs/moved.md": PLAN.replace("# Plan\n\n", "# Plan\n\nA line added above the citations.\n")})
    world.git(repo, "add", "-A")
    expected = [("E-CITE-IDENTITY", "docs/moved.md:4:5")]

    rebuild(world, repo)
    assert validate(world, repo, "HEAD").code == 1
    full = world.tessr(repo, "check", "--tree", "staged", *hook)
    assert (full.code, errors(full)) == (1, expected), f"after check --tree HEAD:\n{full.err}"

    assert world.tessr(repo, "system", "engine", "stop").code == 0
    shutil.rmtree(repo / ".git/tessera/index")
    removed = world.tessr(repo, "check", "--tree", "staged", *hook)
    assert (removed.code, removed.err) == (full.code, full.err), (
        f"index removed:\n{removed.err}\nafter check --tree HEAD:\n{full.err}")


def test_ac54_renamed_in_place_address_kept(world):
    repo = fixture(world)
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming")}, "retitle")
    result = validate(world, repo, "HEAD")
    assert result.code == 0, result.err
    effective = {record["value"]["title"] for record in records(repo, "lineage")
                 if record["key"]["address"] == "SPEC-1.4.1"}
    assert effective == {"Naming"}, f"effective meanings recorded for SPEC-1.4.1: {effective}"
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming twice")},
           "retitle again")
    assert validate(world, repo, "HEAD").code == 0
    commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC.replace("## Record {#d4}", "## Recorded outcome {#d4}")},
           "retitle an anchored heading")
    result = validate(world, repo, "HEAD")
    assert result.code == 0, result.err


def renumber(world, repo: Path, *argv: str):
    return world.tessr(repo, "fix", "renumber", *argv)


def test_ac54_a_citation_written_before_its_heading_took_an_anchor_survives_the_anchor_and_a_retitle(world):
    """`docs/plan.md` cites DEC-3.decision while the heading reads `## Decision`; one commit adds the anchor, a later one
    retitles the anchored heading, its body unchanged each time."""
    repo = fixture(world)
    for heading, message in (("## Decision {#decision}", "anchor the cited heading"),
                             ("## The decision {#decision}", "retitle the anchored heading")):
        commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC.replace("## Decision", heading)}, message)
        result = validate(world, repo, "HEAD")
        assert (result.code, result.err) == (0, ""), f"{message}: {result.err}"
        answer = world.tessr(repo, "resolve", "DEC-3.decision", "--tree", "HEAD", "--json").json()
        text = (repo / answer["path"]).read_text("utf-8").splitlines()
        assert (answer["state"], text[answer["lines"][0] - 1]) == ("bound", heading), answer


def stale_then_renumber(world, repo: Path, expected: str, location: str) -> None:
    result = validate(world, repo, "worktree")
    assert (result.code, errors(result)) == (1, [("E-CITE-STALE", location)]), result.err
    assert f"expected {expected}," in result.err
    before = snapshot(world, repo)
    plan = world.tessr(repo, "fix", "--plan", "--json")
    assert plan.code == 1, plan.out
    assert snapshot(world, repo) == before, "fix --plan wrote"
    [stale] = [error for error in offered(world, repo) if error["code"] == "E-CITE-STALE"]
    assert [item["new"] for item in stale["rewrites"]] == [expected], stale
    assert plan.json()["fix_plan"]["planned"] == 1, plan.out
    applied = world.tessr(repo, "fix", "--json")
    assert applied.code == 0 and applied.json()["fix_plan"]["diff"] == plan.json()["fix_plan"]["diff"], applied.out
    after = validate(world, repo, "worktree")
    assert after.code == 0, after.err
    assert world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]["diff"] == ""


def test_ac55a_default_form_rename_is_stale(world):
    repo = fixture(world)
    commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC.replace("## Decision", "## Outcome")}, "rename Decision")
    stale_then_renumber(world, repo, "DEC-3.outcome", "docs/plan.md:5:6")


def test_ac55b_renumbered_section_is_stale(world):
    repo = fixture(world)
    moved = SPEC_DOC.replace("### 4.1 Registry form", "### 5.3 Registry form").replace(
        "### 5.2 Spare\n\nSpare body.", "### 4.1 Spare\n\nSpare body.")
    commit(world, repo, {"docs/spec/SPEC-1.md": moved}, "renumber 4.1 to 5.3; another section takes 4.1")
    stale_then_renumber(world, repo, "SPEC-1.5.3", "docs/plan.md:3:5")


def test_ac56_unprovable_change_named_choice_confirm_and_renumber(world):
    repo, _ = refused_fixture(world)
    result = validate(world, repo, "HEAD")
    assert errors(result) == [("E-CITE-IDENTITY", "docs/plan.md:3:5")], result.err
    assert '"Registry form"' in result.err and '"Naming"' in result.err
    assert ("next: if the section moved: tessr fix renumber --plan SPEC-1.4.1=<its new address>; "
            "if it is the same section renamed: tessr fix confirm --plan SPEC-1.4.1; "
            "if it was taken out: take this citation out\n") in result.err
    copy = world.root / "copy"
    shutil.copytree(repo, copy, symlinks=True)
    shutil.rmtree(copy / ".git/tessera")
    before = snapshot(world, repo)
    head = world.git(repo, "rev-parse", "refs/tessera/alloc/spec")
    line = "confirm\tSPEC-1.4.1\tRegistry form\tNaming\t7363469a9bef50f7d414fc3eee3b64adc1393fbb"
    plan = world.tessr(repo, "fix", "confirm", "SPEC-1.4.1", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert plan.json()["lines"] == [line], plan.out
    assert snapshot(world, repo) == before, "confirm --plan wrote"
    confirmed = world.tessr(repo, "fix", "confirm", "SPEC-1.4.1", "--json")
    assert confirmed.code == 0, confirmed.out
    assert world.git(repo, "rev-parse", "refs/tessera/alloc/spec") == head, "confirm moved a Ledger head"
    assert (repo / ".tessera/moves").read_text("utf-8") == line + "\n", "confirm appends its one line to the moves file"
    after = snapshot(world, repo)
    assert after["index"] == before["index"], "confirm touched the git index"
    assert validate(world, repo, "HEAD").code == 1, "the line covers only the trees that hold it"
    assert validate(world, repo, "worktree").code == 0
    renumbered = renumber(world, copy, "SPEC-1.4.1=SPEC-1.5", "--json")
    assert renumbered.code == 0, renumbered.out
    assert "See SPEC-1.5 for naming." in (copy / "docs/plan.md").read_text("utf-8")
    assert validate(world, copy, "worktree").code == 0


def test_ac56_one_line_slot_and_swap_and_same_commit_citation(world):
    repo = fixture(world)
    rewritten = SPEC_DOC.replace("- D4. Ledger is per registry.", "- D4. Ledger is per clone.")
    commit(world, repo, {"docs/spec/SPEC-1.md": rewritten}, "rewrite a one-line slot")
    result = validate(world, repo, "HEAD")
    assert errors(result) == [("E-CITE-IDENTITY", "docs/plan.md:4:10")], result.err
    repo2 = fixture(world, "swap")
    commit(world, repo2, {"docs/plan.md": PLAN + "And SPEC-1.4.2 too.\n"}, "cite 4.2")
    swapped = (SPEC_DOC.replace("### 4.1 Registry form\n\nThe registry form names documents.",
                                "### 4.2 Registry form\n\nThe registry form names files.")
               .replace("### 4.2 Document form\n\nThe document form addresses positions.",
                        "### 4.1 Document form\n\nThe document form addresses places."))
    commit(world, repo2, {"docs/spec/SPEC-1.md": swapped}, "swap and edit both")
    result = validate(world, repo2, "HEAD")
    assert errors(result) == [("E-CITE-IDENTITY", "docs/plan.md:3:5"), ("E-CITE-STALE", "docs/plan.md:4:10"),
                              ("E-CITE-IDENTITY", "docs/plan.md:6:5")], result.err
    assert "moved unchanged to SPEC-1.4.1.D4" in result.err, "the unchanged slot under the swapped parent is followed"
    repo3 = fixture(world, "same")
    commit(world, repo3, {"docs/spec/SPEC-1.md": RETITLED, "docs/plan.md": PLAN + "SPEC-1.4.1 names the new rule.\n"},
           "change and cite in one commit")
    result = validate(world, repo3, "HEAD")
    assert errors(result) == [("E-CITE-IDENTITY", "docs/plan.md:3:5")], result.err


@pytest.mark.parametrize("shape", ["one-step", "edit-then-rename"])
@pytest.mark.parametrize("landing", ["squash", "rebase"])
def test_ac57_confirmation_outlives_history_rewrites(world, landing, shape):
    """A confirmation made once on the branch covers its landing, by a squash or a rebase, whether the branch retitles
    the section in one commit or edits its body first and retitles it in the next (ADR-6.2, a branch writes the lines
    its landing needs)."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "feature")
    if shape == "edit-then-rename":
        commit(world, repo, {"docs/spec/SPEC-1.md": edited(SPEC_DOC, "and a clause")}, "edit 4.1")
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "re-point 4.1")
    assert world.tessr(repo, "fix", "confirm", "SPEC-1.4.1").code == 0
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "confirm 4.1, the line committed with the change")
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC + "\nMain.\n"}, "main moves")
    if landing == "squash":
        world.git(repo, "merge", "-q", "--squash", "feature")
        world.git(repo, "commit", "-q", "-m", "squashed feature")
    else:
        world.git(repo, "checkout", "-q", "feature")
        world.git(repo, "rebase", "-q", "main")
        world.git(repo, "checkout", "-q", "main")
        world.git(repo, "merge", "-q", "--no-ff", "-m", "merge feature", "feature")
    result = validate(world, repo, "default")
    assert result.code == 0, result.err


RENAMED = SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Register form")
"""SPEC-1.4.1 renamed in place, its body unchanged: a step the move rule follows."""
CONFIRMED = re.compile(r"^confirm\tSPEC-1\.4\.1\tRegistry form\tRegister form\t([0-9a-f]+)$", re.MULTILINE)
LANDING_NOTICE = ("tessr: notice[move]: branch rename-then-edit renames SPEC-1.4.1, which docs/plan.md:3 cites: a merge "
                  "or a squash will not follow it until tessr sync writes its confirm line")


def edited(text: str, clause: str) -> str:
    """`text` with the body of SPEC-1.4.1 edited by `clause`."""
    assert "It has two lines." in text
    return text.replace("It has two lines.", f"It has two lines, {clause}.")


def main_body(world) -> str:
    """The `<body>` field of SPEC-1.4.1 as `main` holds it: the body a one-step retitle on `main` confirms."""
    probe = fixture(world, "probe")
    commit(world, probe, {"docs/spec/SPEC-1.md": RETITLED}, "one step")
    planned = world.tessr(probe, "fix", "confirm", "--plan", "SPEC-1.4.1")
    found = re.findall(r"^.*confirm\tSPEC-1\.4\.1\tRegistry form\tNaming\t([0-9a-f]+)$", planned.out, re.MULTILINE)
    assert planned.code == 0 and len(found) == 1, planned.out + planned.err
    return found[0]


def landed(world, repo: Path, branch: str, how: str):
    """`check --tree HEAD` on the commit `git merge --no-ff` (`how` "merge") or `git merge --squash` ("squash") of
    `branch` makes on `main`, made on a branch of its own; `branch` checked out again after it."""
    world.git(repo, "checkout", "-q", "-B", f"landing-{how}", "main")
    if how == "merge":
        world.git(repo, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)
    else:
        world.git(repo, "merge", "-q", "--squash", branch)
        world.git(repo, "commit", "-q", "-m", f"squash {branch}")
    result = validate(world, repo, "HEAD")
    world.git(repo, "checkout", "-q", branch)
    return result


def test_ac57_a_branch_that_edits_then_renames_confirms_its_landing_too(world):
    """`fix confirm` on a branch that edits SPEC-1.4.1's body, then renames it and edits it again, appends two lines,
    its own walk's and the landing step's, whose `<body>` is `main`'s; after a third body edit the branch, its merge
    commit and its squash each pass (ADR-6.2, a branch writes the lines its landing needs)."""
    body = main_body(world)
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "edit-then-rename")
    commit(world, repo, {"docs/spec/SPEC-1.md": edited(SPEC_DOC, "and a clause")}, "edit 4.1")
    renamed = edited(RENAMED, "and a clause, and another")
    commit(world, repo, {"docs/spec/SPEC-1.md": renamed}, "rename 4.1 and edit it")
    confirmed = world.tessr(repo, "fix", "confirm", "SPEC-1.4.1")
    printed = CONFIRMED.findall(confirmed.out.replace("appended to .tessera/moves: ", ""))
    assert confirmed.code == 0 and len(printed) == 2 and printed[1] == body and printed[0] != body, \
        f"two lines printed, the second the landing's, of main's body {body}:\n{confirmed.out}{confirmed.err}"
    assert CONFIRMED.findall((repo / ".tessera/moves").read_text("utf-8")) == printed, "both lines appended, in order"
    commit(world, repo, {"docs/spec/SPEC-1.md": renamed.replace("and another", "and a third")}, "edit 4.1 again")
    branch = validate(world, repo, "staged")
    assert branch.code == 0 and "notice[move]" not in branch.out, branch.out + branch.err
    for how in ("merge", "squash"):
        result = landed(world, repo, "edit-then-rename", how)
        assert result.code == 0, f"the {how} of the branch: {result.err}"


def test_ac57_a_branch_that_renames_then_edits_is_told_to_sync_and_its_line_covers_the_landing(world):
    """A branch that renames SPEC-1.4.1 in place, then edits its body, passes with nothing to confirm, and its merge
    commit is refused `E-CITE-IDENTITY`: `check --tree staged` says so, `next: tessr sync`; `sync --plan` prints the
    line and writes none; `sync` appends the one `confirm` line whose `<body>` is `main`'s, the notice is gone, and the
    merge commit and the squash each pass (ADR-6.2)."""
    body = main_body(world)
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "rename-then-edit")
    commit(world, repo, {"docs/spec/SPEC-1.md": RENAMED}, "rename 4.1 in place")
    commit(world, repo, {"docs/spec/SPEC-1.md": edited(RENAMED, "and a clause")}, "edit 4.1")
    staged = validate(world, repo, "staged")
    lines = staged.out.splitlines()
    assert staged.code == 0 and LANDING_NOTICE in lines and lines[lines.index(LANDING_NOTICE) + 1] == "  next: tessr sync", \
        staged.out + staged.err
    refused = landed(world, repo, "rename-then-edit", "merge")
    assert (refused.code, errors(refused)) == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")]), refused.err
    planned = world.tessr(repo, "sync", "--plan")
    assert planned.code == 0 and CONFIRMED.findall(planned.out.replace(
        "would append to .tessera/moves for the landing of SPEC-1.4.1: ", "")) == [body], planned.out + planned.err
    assert not (repo / ".tessera/moves").exists(), "sync --plan wrote the moves file"
    synced = world.tessr(repo, "sync")
    assert synced.code == 0, synced.err
    assert CONFIRMED.findall((repo / ".tessera/moves").read_text("utf-8")) == [body], \
        (repo / ".tessera/moves").read_text("utf-8")
    world.commit_all(repo, "the landing's line")
    again = validate(world, repo, "staged")
    assert again.code == 0 and "notice[move]" not in again.out, again.out
    for how in ("merge", "squash"):
        result = landed(world, repo, "rename-then-edit", how)
        assert result.code == 0, f"the {how} of the branch after sync: {result.err}"


def test_ac57_a_branch_that_moves_then_edits_writes_a_section_line_to_where_its_walk_followed(world):
    """A branch that moves SPEC-1.4.1 unchanged to 4.3, then edits its body: its own walk follows the Citation to
    SPEC-1.4.3, and the landing step finds no section proven to be it, so `sync --plan` lists the `section` line to
    SPEC-1.4.3 whose `<body>` is `main`'s, beside the stale rewrite (ADR-6.2)."""
    body = main_body(world)
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "move-then-edit")
    moved = SPEC_DOC.replace("### 4.1 Registry form\n\nThe registry form names documents.\nIt has two lines.\n\n", "") \
        .replace("## 5 Later", "### 4.3 Registry form\n\nThe registry form names documents.\nIt has two lines.\n\n"
                               "## 5 Later")
    commit(world, repo, {"docs/spec/SPEC-1.md": moved}, "move 4.1 to 4.3")
    commit(world, repo, {"docs/spec/SPEC-1.md": edited(moved, "and a clause")}, "edit 4.3")
    planned = world.tessr(repo, "sync", "--plan")
    assert planned.code == 0, planned.err
    assert ("would append to .tessera/moves for the landing of SPEC-1.4.1: section\tSPEC-1.4.1\tRegistry form\t"
            f"SPEC-1.4.3\tRegistry form\t{body}") in planned.out.splitlines(), planned.out


@pytest.mark.parametrize("change", ["uncited", "edit"])
def test_ac57_a_branch_that_renames_no_cited_section_gets_no_landing_notice_and_no_line(world, change):
    """A branch that renames no cited section, or edits one without renaming it, gets no notice, and `sync` writes no
    line (ADR-6.2)."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", change)
    spec = SPEC_DOC.replace("### 5.1 Another", "### 5.1 Renamed") if change == "uncited" \
        else edited(SPEC_DOC, "and a clause")
    commit(world, repo, {"docs/spec/SPEC-1.md": spec}, change)
    staged = validate(world, repo, "staged")
    assert staged.code == 0 and "notice[move]" not in staged.out, staged.out
    synced = world.tessr(repo, "sync")
    assert synced.code == 0 and not (repo / ".tessera/moves").exists(), synced.out + synced.err


def test_ac58_refusals_of_the_new_verbs(world):
    """Each refusal leaves the Ledger head, the working tree and the moves file as they were. Pairs whose `<from>` lie
    in two Registries are judged each on its own, a section move being a line of the tree's moves file and no Ledger
    commit: here `E-RENUMBER-SOURCE`, for the pair whose `<from>` no refused Citation names."""
    repo, _ = refused_fixture(world)
    head = world.git(repo, "rev-parse", "refs/tessera/alloc/spec")
    status = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    cases = [
        (("fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.99"), "E-RENUMBER-TARGET"),
        (("fix", "renumber", "--plan", "SPEC-1.4.2=SPEC-1.5"), "E-RENUMBER-SOURCE"),
        (("fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.4.1"), "E-CLI-USAGE"),
        (("fix", "renumber", "--plan", "SPEC-1.4.1"), "E-CLI-USAGE"),
        (("fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.5", "SPEC-1.4.1=SPEC-1.5.1"), "E-CLI-USAGE"),
        (("fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.5", "DEC-3.decision=DEC-3.context"), "E-RENUMBER-SOURCE"),
        (("fix", "confirm", "SPEC-1.9"), "E-CONFIRM-STATE"),
        (("fix", "confirm", "SPEC-1.4.2"), "E-CONFIRM-STATE"),
    ]
    for argv, code in cases:
        result = world.tessr(repo, *argv)
        assert (result.code, [found for found, _ in errors(result)]) == (1, [code]), f"{argv}: {result.err}"
        assert world.git(repo, "rev-parse", "refs/tessera/alloc/spec") == head
        assert world.git(repo, "status", "--porcelain", "--untracked-files=all") == status, f"{argv} wrote"
        assert not (repo / ".tessera/moves").exists(), f"{argv} wrote the moves file"
    same = world.tessr(repo, "fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.4.1")
    assert "tessr fix confirm SPEC-1.4.1" in same.err, same.err
    unstated = world.tessr(repo, "fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-draft-a1b2c3-9.1", "--json")
    assert (unstated.code, unstated.json()["error"]["code"], unstated.json()["error"]["location"]) == (
        1, "E-RENUMBER-TARGET", "SPEC-draft-a1b2c3-9.1"), unstated.out


TARGETS = {
    "SPEC-draft-a1b2c3-9.1": "no draft of this tree states it",
    "SPEC-draft-a1b2c3-9": "no draft of this tree states it",
    "FOO-1.2": "FOO, a prefix no registry declares",
    "FOO-draft-a1b2c3-1.1": "FOO, a prefix no registry declares",
    "not-an-address": '"not-an-address", no address, no Provisional id and not -',
    "SPEC-1..2": '"SPEC-1..2", no address, no Provisional id and not -',
    "": '"", no address, no Provisional id and not -',
    "SPEC-1.99": "E-RESOLVE-SECTION",
}
"""Each `<to>` that does not resolve, and the `found` its refusal gives (AC-58), pinned by the texts test."""


@pytest.mark.parametrize("target", sorted(TARGETS))
def test_ac58_no_target_operand_reaches_the_engine_unparsed(world, target):
    """Each `<to>` that does not resolve is refused `E-RENUMBER-TARGET`, exit 1, before any work, with what it is; no
    operand of `renumber` exits 2 or answers `E-ENGINE-INTERNAL`."""
    repo, _ = refused_fixture(world)
    status = world.git(repo, "status", "--porcelain", "--untracked-files=all")
    for verb in (("--plan",), ()):
        result = world.tessr(repo, "fix", "renumber", *verb, f"SPEC-1.4.1={target}", "--json")
        assert (result.code, result.json()["error"]["code"], result.json()["error"]["location"]) == (
            1, "E-RENUMBER-TARGET", target), f"{verb} SPEC-1.4.1={target}: {result.out}"
        assert world.git(repo, "status", "--porcelain", "--untracked-files=all") == status, f"{verb} {target} wrote"
        assert not (repo / ".tessera/moves").exists(), f"{verb} {target} wrote the moves file"


@pytest.mark.parametrize("flags", [("--plan",), ()], ids=["plan", "apply"])
def test_ac58_confirm_of_a_drafts_address_is_e_confirm_state_and_writes_nothing(world, flags):
    """A draft's Address, written with its Provisional id and resolving in the working tree, is no Entry a
    confirmation can name: `confirm` exits 1 with `E-CONFIRM-STATE`, never `E-ENGINE-INTERNAL`, no Ledger ref moves
    and no moves file is written."""
    repo, _ = refused_fixture(world)
    minted = world.tessr(repo, "mint", "spec", "Forms", "--provisional", "--json")
    assert minted.code == 0, minted.out
    draft, path = minted.json()["id"], minted.json()["path"]
    write_lf(repo / path, (repo / path).read_text("utf-8") + "\n## 1 Registry form\n\nMoved here.\n")
    assert world.tessr(repo, "resolve", f"{draft}.1").code == 0, "the premise: the draft's Address resolves"
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    result = world.tessr(repo, "fix", "confirm", f"{draft}.1", *flags, "--json")
    assert (result.code, result.json()["error"]["code"]) == (1, "E-CONFIRM-STATE"), result.out
    assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/") == refs
    assert not (repo / ".tessera/moves").exists(), "a refused confirm wrote the moves file"


def test_ac58_a_provisional_from_is_judged_as_any_other_from(world):
    """A Provisional `<from>` is held to the one rule of every `<from>`: a Citation of it refused `E-CITE-IDENTITY`;
    a draft's Citation never is, so the pair is `E-RENUMBER-SOURCE`, found none."""
    repo, _ = refused_fixture(world)
    minted = world.tessr(repo, "mint", "spec", "Forms", "--provisional", "--json")
    assert minted.code == 0, minted.out
    result = world.tessr(repo, "fix", "renumber", "--plan", f"{minted.json()['id']}=SPEC-1.4.2", "--json")
    assert (result.code, result.json()["error"]["code"], result.json()["error"]["found"]) == (
        1, "E-RENUMBER-SOURCE", "none"), result.out
    two = world.tessr(repo, "fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.5", "DEC-3.decision=DEC-3.context")
    assert "DEC-3.decision" in two.err, f"the refusal names the pair no refused Citation names: {two.err}"


def remote_fixture(world) -> tuple[Path, Path]:
    """A remote whose documents, numbered by hand, land after its configuration and before its first convergence: the
    first install ADR-2.2 names, whose ledgers `--new-ledger` creates."""
    remote = world.seeded_remote(registries=FORMS_REGISTRIES)
    full = world.clone(remote, "full")
    commit(world, full, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC}, "documents")
    commit(world, full, {"docs/plan.md": PLAN}, "plan")
    world.git(full, "push", "-q", "origin", "main")
    assert world.tessr(full, "setup", "converge", "--new-ledger", "spec", "--new-ledger", "dec").code == 0
    commit(world, full, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 rewritten")
    world.git(full, "push", "-q", "origin", "main")
    world.git(full, "fetch", "-q", "origin")
    return remote, full


def test_ac59_shallow_honesty_for_citations(world):
    remote, full = remote_fixture(world)
    expected = validate(world, full, "default")
    assert (expected.code, errors(expected)) == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")]), expected.err
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    assert world.tessr(shallow, "setup", "converge").code == 0
    for show_root in (None, "true"):
        if show_root:
            world.git(shallow, "config", "blame.showRoot", show_root)
        rebuild(world, shallow)
        refused = validate(world, shallow, "default")
        assert (refused.code, [code for code, _ in errors(refused)]) == (2, ["E-CHECK-SHALLOW"]), refused.err
        planned = world.tessr(shallow, "fix", "--plan")
        assert (planned.code, errors(planned)) == (2, []), planned.err
        assert "not run: C1, C2, C3, C4, C5, C6 (tessr check says why)" in planned.out.splitlines(), planned.out
        result = world.tessr(shallow, "fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-1.5")
        assert result.code == 2, result.err
        assert {code for code, _ in errors(result)} == {"E-RESOLVE-SHALLOW"}, result.err
        assert ("E-RESOLVE-SHALLOW", "docs/plan.md:3:5") in errors(result), result.err
        assert "  next: git fetch --unshallow\n" in result.err
    world.git(shallow, "config", "--unset", "blame.showRoot")
    world.git(shallow, "fetch", "-q", "--unshallow")
    unshallowed = validate(world, shallow, "default")
    assert (unshallowed.code, unshallowed.err) == (expected.code, expected.err)
    graft = full / ".git/info/grafts"
    graft.parent.mkdir(exist_ok=True)
    write_lf(graft, world.git(full, "rev-parse", "HEAD~1") + "\n")
    grafted = validate(world, full, "default")
    assert (grafted.code, [code for code, _ in errors(grafted)]) == (2, ["E-RESOLVE-SHALLOW"]), grafted.err
    assert grafted.err.splitlines()[-1] == "  next: git replace --convert-graft-file"
    graft.unlink()


def test_ac59_a_git_below_the_floor_refuses_the_judge(world, tmp_path):
    _, full = remote_fixture(world)
    real = shutil.which("git", path=world.env["PATH"])
    command_shim(tmp_path / "old-git", "git", OLD_GIT.format(version="2.34.0", real=real, calls=""))
    world.tessr(full, "system", "engine", "stop")
    old = validate(world, full, "default", env={"PATH": path_first(tmp_path / "old-git", world.env["PATH"])})
    world.tessr(full, "system", "engine", "stop")
    assert (old.code, [code for code, _ in errors(old)]) == (2, ["E-GIT-VERSION"]), old.err
    assert "found git version 2.34.0." in old.err


def test_ac59_root_commit_citation_is_judged(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC, "docs/plan.md": PLAN})
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "4.1 rewritten")
    result = validate(world, repo, "HEAD")
    assert (result.code, errors(result)) == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")]), result.err


def test_ac60_messages(world):
    remote, full = remote_fixture(world)
    on_commit = validate(world, full, "default")
    sha = world.git(full, "rev-parse", "HEAD")
    line = on_commit.err.splitlines()[0]
    assert line == (f'tessr: error[E-CITE-IDENTITY]: docs/plan.md:3:5: SPEC-1.4.1 cites "Registry form"; commit '
                    f'{sha[:12]} (Test) gives SPEC-1.4.1 the title "Naming" and a different body, so Tessera cannot '
                    f'prove it is the same section; expected "Registry form", found "Naming".'), line
    other = world.clone(remote, "other")
    assert world.tessr(other, "setup", "converge").code == 0
    assert validate(world, other, "default").err == on_commit.err, "two clones print different messages"
    assert on_commit.err.splitlines()[1] == ("  next: if the section moved: tessr fix renumber --plan SPEC-1.4.1=<its new "
                                             "address>; if it is the same section renamed: tessr fix confirm --plan "
                                             "SPEC-1.4.1; if it was taken out: take this citation out")
    write(full, {"docs/dec/DEC-3.md": DEC_DOC.replace("## Decision", "## Outcome").replace(
        "\n## Record {#d4}\n\nAnchored body.\n", "")})
    world.git(full, "add", "-A")
    staged = validate(world, full, "staged")
    removed = staged.err.splitlines()
    at = next(index for index, line in enumerate(removed) if ": docs/plan.md:5:25: " in line)
    assert removed[at].startswith("tessr: error[E-CITE-IDENTITY]: docs/plan.md:5:25: DEC-3.d4 cites "), staged.err
    assert removed[at + 1] == ("  next: if the section moved: tessr fix renumber --plan DEC-3.d4=<its new address>; "
                               "if it was taken out: take this citation out"), "a removed node cannot be confirmed"
    assert ('docs/plan.md:5:6: DEC-3.decision cites "Decision", which your change renames in place to "Outcome" at '
            'DEC-3.outcome; expected DEC-3.outcome, found DEC-3.decision.') in staged.err, staged.err
    assert "  next: tessr fix\n" in staged.err
    for item in staged.err.splitlines()[::2]:
        assert SHAPE.match(item), item


# -- AC-184 one commit, one verdict: every judgement reads the bytes git would commit (ADR-6.2) -------------

D1_DEC = "# DEC-3\n\n## Context\n\nSome context.\n\n## Decision\n\nWe decide this.\nIt matters.\n"
D1_PLAN = "# Plan\n\nSee DEC-3.decision here.\n"
EOL_CRLF = "*.md text eol=crlf\n"
STRIP = "*.md filter=strip\n"
AUTOCRLF = "core.autocrlf=true"
"""Not an attributes line: the arm whose sandbox gitconfig sets `core.autocrlf=true`, the Git for Windows installer's
default that `GIT_CONFIG_NOSYSTEM` otherwise hides (AC-191)."""
STRIP_CLEAN = "sed -e 's/[[:space:]]*$//'"


def _d1_origin(world) -> Path:
    """DEC-3 adopted, a plan citing DEC-3.decision, then a commit renaming that heading with its body unchanged."""
    origin = local_repo_with(world, {"docs/dec/DEC-3.md": D1_DEC}, name="origin")
    commit(world, origin, {"docs/plan.md": D1_PLAN}, "plan")
    commit(world, origin, {"docs/dec/DEC-3.md": D1_DEC.replace("## Decision", "## Verdict")}, "retitle")
    return origin


def _d1_clone(world, origin: Path, name: str, attributes: str) -> Path:
    """A clone holding the origin's ledgers, under `attributes`, every file checked out again; under the strip filter
    the cited body and the plan's first line carry trailing spaces on the disk."""
    clone = world.clone(origin, name)
    world.git(clone, "fetch", "-q", str(origin), "+refs/tessera/*:refs/tessera/*")
    world.git(clone, "config", "filter.strip.clean", STRIP_CLEAN)
    write_lf(clone / ".git/info/attributes", "" if attributes == AUTOCRLF else attributes)
    for rel in ("docs/dec/DEC-3.md", "docs/plan.md"):
        (clone / rel).unlink()
    world.git(clone, "checkout", "--", ".")
    if attributes in (EOL_CRLF, AUTOCRLF):
        assert b"\r\n" in (clone / "docs/dec/DEC-3.md").read_bytes(), "the checkout holds no CR LF"
    else:
        for rel, line in (("docs/dec/DEC-3.md", b"We decide this.\n"), ("docs/plan.md", b"# Plan\n")):
            data = (clone / rel).read_bytes()
            assert line in data, (rel, data)
            (clone / rel).write_bytes(data.replace(line, line[:-1] + b"   \n"))
    return clone


def _scratch_objects(scratch: Path) -> list[Path]:
    """The scratch object directories git's reads made under `scratch`, the engine's `TMPDIR`
    (`gitio.SCRATCH_PREFIX`); the runtime directory of the engine's scan pool, which lives as long as the engine, is
    none of them."""
    return sorted(path for path in scratch.iterdir() if path.name.startswith(SCRATCH_PREFIX))


def _objects(repo: Path) -> list[str]:
    root = repo / ".git/objects"
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())


def _post(world, repo: Path, path: str, body: dict, env: dict[str, str]) -> dict:
    """One engine request with editor buffers, the engine started by the CLI under the sandbox environment."""
    from tessr import API_VERSION, product_version
    from tessr.foundation.wire import build_digest

    assert world.tessr(repo, "status", env=env).code == 0
    info = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))
    conn = FinalAnswers("127.0.0.1", info["port"], timeout=120)
    conn.request("POST", path, body=json.dumps(bringing(repo, body, world.variables(env))).encode("utf-8"), headers={
        **credential(info["key"], clone_of(repo), "POST", path), "X-Tessera-API": str(API_VERSION),
        "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(), "Content-Type": "application/json"})
    response = conn.getresponse()
    payload = json.loads(response.read())
    conn.close()
    return payload


def _records_honest(repo: Path) -> list[str]:
    """Every `node-facts` and `citations` record whose key holds a git blob id the store holds, recomputed from `git
    cat-file blob`: the keys whose value differs. A working-tree file's `citations` record is keyed by the blob id git
    would give the bytes it would commit, which the store holds only once they are committed or staged."""
    from tessr.citations.check import load_desired
    from tessr.citations.citations import _scan_record, padded_pattern, token_pattern
    from tessr.citations.identity import node_facts
    from tessr.foundation.gitio import Git

    git = Git(repo)
    state = load_desired(git)
    by_prefix = {registry.prefix: registry for registry in state.registries.values()}
    wrong = []
    for record in records(repo, "node-facts"):
        key = record["key"]
        if key["blob"].startswith("row:"):
            continue
        data = run_bounded(["git", "cat-file", "blob", key["blob"]], cwd=repo, capture_output=True,
                           check=True).stdout
        found = node_facts(git, data, key["entry"], by_prefix[key["entry"].split("-")[0]])
        expected = None if found is None else [[fact.address, fact.slot, fact.title, fact.body, fact.empty,
                                                fact.masked, fact.line, fact.unlabelled, fact.rooted_body,
                                                fact.rooted_line, fact.rooted_unlabelled] for fact in found]
        if record["value"]["nodes"] != expected:
            wrong.append(f"node-facts {key['blob']} {key['entry']}: {record['value']['nodes']} != {expected}")
    for record in records(repo, "citations"):
        key = record["key"]
        if run_bounded(["git", "cat-file", "-e", key["object"]], cwd=repo, capture_output=True).returncode != 0:
            continue
        data = run_bounded(["git", "cat-file", "blob", key["object"]], cwd=repo, capture_output=True,
                           check=True).stdout
        expected, _ = _scan_record("x.md" if key["markdown"] else "x.txt", data, token_pattern(key["prefixes"], key["relaxed"]),
                                   padded_pattern([prefix for prefix in key["prefixes"]
                                                   if prefix not in key["relaxed"]]), key["slugs"])
        if record["value"] != expected:
            wrong.append(f"citations {key['object']}: {record['value']} != {expected}")
    return wrong


@pytest.mark.parametrize("attributes", [EOL_CRLF, STRIP, AUTOCRLF], ids=["eol-crlf", "filter-strip", "autocrlf"])
def test_ac184_one_commit_one_verdict(world, tmp_path, attributes):
    origin = _d1_origin(world)
    if attributes == AUTOCRLF:
        world.git(world.root, "config", "--global", "core.autocrlf", "true")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    env = {"TMPDIR": str(scratch)}
    fresh = _d1_clone(world, origin, "fresh", attributes)
    after_worktree = _d1_clone(world, origin, "after-worktree", attributes)
    after_buffer = _d1_clone(world, origin, "after-buffer", attributes)

    baseline = validate(world, fresh, "HEAD", env)
    assert baseline.code == 1 and errors(baseline) == [("E-CITE-STALE", "docs/plan.md:3:5")], baseline.err
    assert "DEC-3.verdict" in baseline.err, baseline.err

    before = _objects(after_worktree)
    worktree = validate(world, after_worktree, "worktree", env)
    assert worktree.err == baseline.err, f"check --tree worktree on a clean checkout:\n{worktree.err}\n!=\n{baseline.err}"
    assert _objects(after_worktree) == before, "the working-tree judgement wrote into the repository's object store"
    assert _scratch_objects(scratch) == [], f"scratch object directories remain: {_scratch_objects(scratch)}"
    assert _records_honest(after_worktree) == []

    plan = (after_buffer / "docs/plan.md").read_bytes().decode("utf-8")
    before = _objects(after_buffer)
    buffered = _post(world, after_buffer, "/v1/check", {"tree": "worktree", "overlay": {"docs/plan.md": plan}}, env)
    assert [error["code"] for error in buffered["errors"]] == ["E-CITE-STALE"], buffered
    assert _objects(after_buffer) == before, "the buffer judgement wrote into the repository's object store"
    assert _scratch_objects(scratch) == [], f"scratch object directories remain: {_scratch_objects(scratch)}"
    assert _records_honest(after_buffer) == []

    for name, clone in (("after check --tree worktree", after_worktree), ("after a buffer", after_buffer)):
        again = validate(world, clone, "HEAD", env)
        assert (again.code, again.err) == (baseline.code, baseline.err), f"{name}:\n{again.err}\n!=\n{baseline.err}"


def test_ac184_an_index_of_another_layout_or_build_is_never_read(world):
    """The build's records poisoned, then moved where an index laid out before AC-295 held them (`index/<kind>/`) or
    under another build's directory: none is read, and the engine's start prunes them."""
    origin = _d1_origin(world)
    for name, place in (("flat", ""), ("another-build", "0" * 64)):
        clone = _d1_clone(world, origin, name, EOL_CRLF)
        baseline = validate(world, clone, "HEAD")
        assert baseline.code == 1, baseline.err
        assert world.tessr(clone, "system", "engine", "stop").code == 0
        root = index_root(clone)
        folder = clone / ".git/tessera/index"
        poisoned = sorted((root / "node-facts").glob("*.json"))
        assert poisoned, "no node-facts record to poison"
        for path in poisoned:
            record = json.loads(path.read_bytes())
            record["value"] = {"nodes": None}
            path.write_bytes(json.dumps(record).encode("utf-8"))
        moved = folder / ".moved"
        root.rename(moved)
        (folder / place).mkdir(parents=True, exist_ok=True)
        for kind in moved.iterdir():
            kind.rename(folder / place / kind.name)
        moved.rmdir()
        result = validate(world, clone, "HEAD")
        assert (result.code, result.err) == (baseline.code, baseline.err), f"{name}: a record of another layout was read"
        survivors = sorted(str(path) for path in folder.rglob("*.json")
                           if json.loads(path.read_bytes())["value"] == {"nodes": None})
        assert survivors == [] or all(".prune-" in path for path in survivors), \
            f"{name}: poisoned records were left in place: {survivors}"
        recomputed = sorted((root / "node-facts").glob("*.json"))
        assert recomputed, f"{name}: the judgement wrote no node-facts record under {root}"


def test_ac184_a_symlink_checked_out_as_a_file_is_no_regular_file(world):
    origin = local_repo_with(world, {"docs/dec/DEC-3.md": D1_DEC}, name="origin")
    commit(world, origin, {"docs/plan.md": D1_PLAN, "docs/real.md": D1_DEC}, "plan")
    (origin / "docs/dec/DEC-3.md").unlink()
    link = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=origin, env=world.env, input=b"../real.md",
                       capture_output=True, check=True).stdout.decode("ascii").strip()
    world.git(origin, "update-index", "--add", "--cacheinfo", f"120000,{link},docs/dec/DEC-3.md")
    world.git(origin, "commit", "-q", "-m", "the entry becomes a link")
    clone = world.clone(origin, "clone")
    world.git(clone, "fetch", "-q", str(origin), "+refs/tessera/*:refs/tessera/*")
    world.git(clone, "config", "core.symlinks", "false")
    (clone / "docs/dec/DEC-3.md").unlink()
    world.git(clone, "checkout", "--", ".")
    assert (clone / "docs/dec/DEC-3.md").is_file() and not (clone / "docs/dec/DEC-3.md").is_symlink()
    head = validate(world, clone, "HEAD")
    worktree = validate(world, clone, "worktree")
    assert head.code == 1 and errors(head), head.err
    assert (worktree.code, errors(worktree)) == (head.code, errors(head)), f"{worktree.err}\n!=\n{head.err}"


@pytest.mark.parametrize("attributes", [EOL_CRLF, STRIP], ids=["eol-crlf", "filter-strip"])
def test_ac184_fix_refuses_a_file_whose_conversion_is_more_than_line_endings(world, attributes):
    clone = _d1_clone(world, _d1_origin(world), "clone", attributes)
    disk = {path: path.read_bytes() for path in sorted((clone / "docs").rglob("*")) if path.is_file()}
    result = world.tessr(clone, "fix")
    after = {path: path.read_bytes() for path in sorted((clone / "docs").rglob("*")) if path.is_file()}
    if attributes == STRIP:
        assert result.code == 1 and errors(result) == [("E-REWRITE-FILTER", "docs/plan.md")], result.err
        assert after == disk, "a refused fix wrote bytes"
        return
    assert result.code == 0, result.err
    plan = after[clone / "docs/plan.md"]
    assert plan == disk[clone / "docs/plan.md"].replace(b"DEC-3.decision", b"DEC-3.verdict"), plan
    assert plan.count(b"\r\n") == plan.count(b"\n") == 3, plan


# -- AC-185 a line-ending flip keeps a proof exact (ADR-6.2, UGD-8.3) -----------------------------------------

def _crlf(text: str) -> str:
    return text.replace("\n", "\r\n")


def _bare_cr(text: str) -> str:
    return text.replace("\n", "\r")


def _commit_bytes(world, repo: Path, files: dict[str, bytes], message: str) -> None:
    for rel, data in files.items():
        (repo / rel).write_bytes(data)
    world.commit_all(repo, message)


def _flipped(world, name: str, flip, edit) -> tuple[int, list[tuple[str, str]], str]:
    """The D1 history, its last commit `edit`ing DEC-3 and writing it through `flip`: check --tree HEAD's exit,
    its (code, location) pairs, and its stderr with every commit abbreviation masked."""
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": D1_DEC}, name=name)
    commit(world, repo, {"docs/plan.md": D1_PLAN}, "plan")
    _commit_bytes(world, repo, {"docs/dec/DEC-3.md": flip(edit(D1_DEC)).encode("utf-8")}, "edit")
    result = validate(world, repo, "HEAD")
    return result.code, errors(result), re.sub(r"commit [0-9a-f]{12}", "commit <sha>", result.err)


@pytest.mark.parametrize("flip", [_crlf, _bare_cr], ids=["crlf", "bare-cr"])
def test_ac185_a_line_ending_flip_keeps_a_proof_exact(world, flip):
    world.git(world.root, "config", "--global", "core.autocrlf", "false")
    tag = flip.__name__.strip("_")
    rename = lambda text: text.replace("## Decision", "## Verdict")
    plain = _flipped(world, f"plain-{tag}", lambda text: text, rename)
    assert plain[:2] == (1, [("E-CITE-STALE", "docs/plan.md:3:5")]) and "DEC-3.verdict" in plain[2], plain
    assert _flipped(world, f"flipped-{tag}", flip, rename) == plain
    assert _flipped(world, f"only-{tag}", flip, lambda text: text)[:2] == (0, [])
    grown = lambda text: rename(text).replace("We decide this.", "We decide this!.")
    assert _flipped(world, f"grown-{tag}", flip, grown)[:2] == (1, [("E-CITE-IDENTITY", "docs/plan.md:3:5")])

    moved = SPEC_DOC.replace("### 4.1 Registry form\n\nThe registry form names documents.\nIt has two lines.\n\n", "")
    moved = moved.replace("### 5.2 Spare\n\nSpare body.\n",
                          "### 5.2 Spare\n\nSpare body.\n\n### 5.3 Registry form\n\nThe registry form names documents.\n"
                          "It has two lines.\n")
    outcomes = []
    for name, convert in ((f"move-{tag}", lambda text: text), (f"move-flipped-{tag}", flip)):
        repo = fixture(world, name)
        _commit_bytes(world, repo, {"docs/spec/SPEC-1.md": convert(moved).encode("utf-8")}, "move 4.1 to 5.3")
        result = validate(world, repo, "HEAD")
        outcomes.append((result.code, errors(result), re.sub(r"commit [0-9a-f]{12}", "commit <sha>", result.err)))
    assert outcomes[0][:2] == (1, [("E-CITE-STALE", "docs/plan.md:3:5")]) and "SPEC-1.5.3" in outcomes[0][2], outcomes
    assert outcomes[1] == outcomes[0], outcomes


def test_ac185_one_body_hash_for_lf_crlf_and_bare_cr(world):
    from tessr.citations.check import load_desired
    from tessr.citations.identity import node_facts
    from tessr.foundation.gitio import Git

    repo = local_repo_with(world, {"docs/dec/DEC-3.md": D1_DEC})
    git = Git(repo)
    registry = load_desired(git).registries["dec"]
    bodies = {name: [(fact.address, fact.body) for fact in node_facts(git, convert(D1_DEC).encode("utf-8"), "DEC-3", registry)]
              for name, convert in (("lf", lambda text: text), ("crlf", _crlf), ("bare-cr", _bare_cr))}
    assert bodies["lf"] and bodies["crlf"] == bodies["lf"] and bodies["bare-cr"] == bodies["lf"], bodies


# -- the attribution engine's slots --------------------------------------------------------------------

def test_attributions_served_from_a_tips_record_move_the_slot(world, tmp_path):
    """The pre-commit check reads `HEAD`'s attributions in the `head` slot; when `check --tree default` already
    recorded them for that commit, they are served from its record, and the slot must still move to it, or the next
    commit's check continues from an older tip and blames every citing file again."""
    repo = fixture(world)
    commit(world, repo, {"docs/other.md": "# Other\n\nIt cites SPEC-1.4.2 and nothing else.\n"}, "a second citer")
    trace = tmp_path / "git-trace"
    traced = {"GIT_TRACE": str(trace)}
    world.tessr(repo, "system", "engine", "stop")
    assert world.tessr(repo, "check", "--tree", "default", env=traced).code == 0
    write(repo, {"docs/plan.md": PLAN + "One more line.\n"})
    world.git(repo, "add", "docs/plan.md")
    assert world.tessr(repo, "check", "--tree", "staged", env=traced).code == 0
    world.git(repo, "commit", "-q", "-m", "edit the plan only")
    write(repo, {"docs/plan.md": PLAN + "One more line.\nAnd another.\n"})
    world.git(repo, "add", "docs/plan.md")
    write_lf(trace, "")
    staged = world.tessr(repo, "check", "--tree", "staged", env=traced)
    assert staged.code == 0, staged.err
    blamed = [line for line in trace.read_text("utf-8").splitlines() if " blame " in line]
    assert blamed and not [line for line in blamed if "docs/other.md" in line], (
        "the commit after a check served from the tip's record blamed an unchanged citing file:\n" + "\n".join(blamed))
    rebuild(world, repo)
    again = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert again.json()["errors"] == world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"] == []


CHORES = '\n[registries.tasks]\nprefix = "CHORE"\ntitle = "Chores"\ncounter_start = 1\n\n[registries.tasks.storage]\n' \
         'kind = "file"\npath = "docs/tasks.md"\n\n[registries.tasks.rows]\non = "heading"\nlevel = 2\n'
"""A third Registry whose key, `tasks`, sorts after `spec` while its prefix, `CHORE`, sorts before `DEC`."""


def test_ac58_renumber_target_refusal_texts_as_the_criterion_writes_them(world):
    """Every text compared, every difference reported at once: each refused `<to>`'s `found`, the one text that tells
    the three refusals apart; the `next` of a Provisional id no draft states."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    repo, _ = refused_fixture(world)
    for target, found in TARGETS.items():
        error = world.tessr(repo, "fix", "renumber", "--plan", f"SPEC-1.4.1={target}", "--json").json()["error"]
        same(f"found of {target!r}", error["found"], found)
    unstated = world.tessr(repo, "fix", "renumber", "--plan", "SPEC-1.4.1=SPEC-draft-a1b2c3-9.1", "--json").json()["error"]
    same("next of an unstated draft", unstated["next"],
         'if it is mistyped: name an address that resolves; if the draft is not written yet: tessr mint spec '
         '--provisional "<title>"')
    assert not differ, "\n".join(differ)


def test_ac58_the_next_of_an_undeclared_prefix_lists_the_declared_prefixes_in_registry_key_order(world):
    """`name an address of a declared prefix (<prefixes>)`, the prefixes in the order of their Registry keys: `tasks`
    sorts after `spec`, its prefix `CHORE` before `DEC`, so an alphabetical list reads otherwise."""
    keyed = local_repo_with(world, {"docs/tasks.md": "# Chores\n"}, FORMS_REGISTRIES + CHORES, name="keyed")
    foreign = world.tessr(keyed, "fix", "renumber", "--plan", "SPEC-1.4.1=FOO-1.2", "--json").json()["error"]
    assert foreign["next"] == "name an address of a declared prefix (DEC, SPEC, CHORE)", foreign


# -- AC-290: a plan says would, a write says what it did ---------------------------------------------------------

def test_ac290_fix_renumber_plans_would_rewrite_and_writes_rewrote(world):
    """ADR-26.2.24.9: `fix renumber --plan` prints `would rewrite <from> -> <to> at <path>:<line>:<column>` and no
    `rewrites ` or `rewrote ` line; the write prints the same lines as `rewrote`, and no `would`."""
    repo, _ = refused_fixture(world)
    plan = renumber(world, repo, "--plan", "SPEC-1.4.1=SPEC-1.5")
    assert plan.code == 0, plan.out + plan.err
    written = renumber(world, repo, "SPEC-1.4.1=SPEC-1.5")
    assert written.code == 0, written.out + written.err
    assert_plan_then_write(plan.out, written.out)
