"""`tessr fix [--plan]` (ADR-26.2.5, ADR-8.2): AC-177 and AC-289. The working tree is judged, and
every finding whose `next:` names exactly one rewrite of its text is planned as a unified diff, which `--plan` prints
and writes nothing, and which `tessr fix` writes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC, commit, dec_path, fixture
from support.paste import paste_defects
from support.world import FORMS_REGISTRIES, run_bounded, unhooked, write_lf

PLAN_LINE = "fix: {planned} planned, {unplanned} not planned"
WHY = " (each offers a choice or no rewrite: tessr check lists them)"
"""The parenthesis `fix --plan` and `fix` print after their counts, only while a finding is left (ADR-26.2.5)."""
DRAFTED = "See DEC-003 here.\nAnd DEC-003.2 there.\nA [link](missing.md).\n"


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def planned_repo(world, name: str = "repo") -> Path:
    """A stale citation (DEC-3.decision, put under a new section), an unprovable one (SPEC-1.4.1, retitled and rewritten),
    a padded lookalike with no segment, one with a segment, and a link to no file, the last three uncommitted. `dec`
    names its files `{PREFIX}-{n:03}.md`, so `DEC-003` is padded to its own width (ADR-7.2)."""
    repo = fixture(world, name, width=3)
    commit(world, repo, {dec_path(3): DEC_DOC.replace("## Decision", "## Outcome\n\n### Decision"),
                         "docs/spec/SPEC-1.md": RETITLED}, "Decision under a new section; rewrite 4.1")
    write_lf(repo / "docs/plan.md", PLAN + DRAFTED)
    return repo


def findings(world, repo: Path, *tree: str) -> list[tuple[str, str]]:
    """Each finding `tessr check` gives the tree, `--tree worktree` by default, as its code and location."""
    return [(error["code"], error["location"]) for error in world.tessr(repo, "check", *tree, "--json").json()["errors"]]


def fix_plan(world, repo: Path, *flags: str):
    before = snapshot(world, repo)
    result = world.tessr(repo, "fix", "--plan", *flags)
    assert snapshot(world, repo) == before, "fix --plan changed the working tree, the index or a ref"
    return result


def located(payload: dict) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in payload["errors"]]


def test_ac177_each_single_rewrite_is_planned_and_each_choice_is_listed(world):
    repo = planned_repo(world)
    judged = world.tessr(repo, "check", "--json").json()
    link = next(error["location"] for error in judged["errors"] if error["code"] == "E-LINK-TARGET")
    assert located(judged) == [
        ("E-CITE-IDENTITY", "docs/plan.md:3:5"), ("E-CITE-STALE", "docs/plan.md:5:6"),
        ("E-CITE-PADDED", "docs/plan.md:6:5"), ("E-CITE-PADDED", "docs/plan.md:7:5"), ("E-LINK-TARGET", link)], \
        json.dumps(judged["errors"], indent=1)
    padded = next(error for error in judged["errors"] if error["location"] == "docs/plan.md:6:5")
    assert padded["next"] == "tessr fix", padded
    payload = fix_plan(world, repo, "--json").json()
    assert payload["exit"] == 1 and not {"errors", "ignored", "unfinished"} & set(payload), sorted(payload)

    def rewrite(line: int, column: int, old: str, new: str) -> dict:
        return {"path": "docs/plan.md", "line": line, "column": column, "old": old, "new": new}

    assert payload["fix_plan"]["rewrites"] == [
        {"location": "docs/plan.md:5:6", "code": "E-CITE-STALE",
         "rewrites": [rewrite(5, 6, "DEC-3.decision", "DEC-3.outcome.decision")], "planned": True, "outside": False},
        {"location": "docs/plan.md:6:5", "code": "E-CITE-PADDED", "rewrites": [rewrite(6, 5, "DEC-003", "DEC-3")],
         "planned": True, "outside": False},
        {"location": "docs/plan.md:7:5", "code": "E-CITE-PADDED",
         "rewrites": [rewrite(7, 5, "DEC-003.2", "DEC-3.2"), rewrite(7, 5, "DEC-003.2", "DEC-3"),
                      rewrite(7, 5, "DEC-003.2", "`DEC-003.2`")], "planned": False, "outside": False}], \
        "one item per finding holding a rewrite, planned or a choice, none for the identity finding or the link:\n" \
        + json.dumps(payload["fix_plan"]["rewrites"], indent=1)
    plan = payload["fix_plan"]
    assert (plan["planned"], plan["not_planned"]) == (2, 3), plan
    assert plan["diff"] == (
        "--- a/docs/plan.md\n+++ b/docs/plan.md\n@@ -2,7 +2,7 @@\n \n See SPEC-1.4.1 for naming.\n"
        " The slot SPEC-1.4.2.D4 holds.\n-Also DEC-3.decision and DEC-3.d4.\n-See DEC-003 here.\n"
        "+Also DEC-3.outcome.decision and DEC-3.d4.\n+See DEC-3 here.\n And DEC-003.2 there.\n A [link](missing.md).\n"), \
        plan["diff"]

    human = fix_plan(world, repo)
    lines = human.out.splitlines()
    summary = PLAN_LINE.format(planned=2, unplanned=3) + WHY
    assert human.code == 1 and summary in lines, human.out
    assert "\n".join(lines[:lines.index(summary)]) + "\n" == plan["diff"], f"the diff, then its count:\n{human.out}"
    applied = run_bounded(["git", "apply"], cwd=repo, env=world.env, input=human.out.encode("utf-8"),
                          capture_output=True)
    assert applied.returncode == 0, applied.stderr.decode("utf-8")
    after = world.tessr(repo, "check", "--json")
    assert (after.code, located(after.json())) == (1, [
        ("E-CITE-IDENTITY", "docs/plan.md:3:5"), ("E-CITE-PADDED", "docs/plan.md:7:5"), ("E-LINK-TARGET", link)]), \
        after.out


def test_ac177_no_finding_plans_an_empty_diff(world):
    repo = fixture(world, "clean")
    payload = fix_plan(world, repo, "--json").json()
    assert (payload["exit"], "errors" in payload, payload["fix_plan"]) == (
        0, False, {"diff": "", "planned": 0, "not_planned": 0, "shapes": [], "rewrites": [], "paths": [],
                         "outside_left": 0, "debt_left": 0}), payload
    human = fix_plan(world, repo)
    assert human.code == 0 and human.out.splitlines()[0] == PLAN_LINE.format(planned=0, unplanned=0), human.out


FIXED = "fixed: {rewritten} rewritten, {left} left"
STAGE = "next: git add docs/plan.md"
"""The line `tessr fix` ends with once it wrote `docs/plan.md`."""


def test_ac289_fix_writes_exactly_what_git_apply_of_the_plan_writes_and_names_each_file(world):
    """`tessr fix` leaves the working tree as `git apply` of `tessr fix --plan`'s diff leaves it, prints each file it
    wrote and its counts, and exits 1 while a finding is left; the index and every ref unchanged."""
    planned = planned_repo(world)
    applied_to = planned_repo(world, "applied")
    plan = fix_plan(world, planned, "--json").json()["fix_plan"]
    applied = run_bounded(["git", "apply"], cwd=applied_to, env=world.env, input=plan["diff"].encode("utf-8"),
                          capture_output=True)
    assert applied.returncode == 0, applied.stderr.decode("utf-8")
    before = snapshot(world, planned)
    fixed = world.tessr(planned, "fix")
    assert (fixed.code, unhooked(fixed.err), fixed.out) == (
        1, "", "wrote docs/plan.md (not committed)\n" + FIXED.format(rewritten=2, left=3) + WHY + "\n"
        + STAGE + "\n"), fixed
    after = snapshot(world, planned)
    assert (after["index"], after["refs"]) == (before["index"], before["refs"]), "fix staged or moved a ref"
    assert after["files"] == snapshot(world, applied_to)["files"], "fix wrote other bytes than git apply of its plan"
    worktree = findings(world, planned)
    assert findings(world, planned, "--tree", "staged") != worktree, \
        "before its next runs, the staged tree still holds what fix rewrote"
    ran = run_bounded(["sh", "-c", STAGE.removeprefix("next: ")], cwd=planned, env=world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    assert findings(world, planned, "--tree", "staged") == worktree, \
        "its next stages each file it wrote, so the staged check judges what fix wrote"


def test_ac289_fix_ends_with_the_line_that_stages_each_file_it_wrote_each_path_a_shell_word(world):
    """Two files written, one of them named with a space and a quote: `tessr fix`'s `next:` stages both, each path one
    shell word, and once it runs the staged tree is judged as the working tree is."""
    repo = planned_repo(world)
    odd = "docs/it's a plan.md"
    commit(world, repo, {odd: "Notes.\n"}, "a file named with a space and a quote")
    write_lf(repo / odd, "See DEC-003.\n")
    fixed = world.tessr(repo, "fix", "--json").json()
    assert sorted(fixed["written"]) == [odd, "docs/plan.md"], fixed["written"]
    line = fixed["next"]
    assert line.startswith("git add ") and paste_defects(line) == [], line
    ran = run_bounded(["sh", "-c", line], cwd=repo, env=world.env, capture_output=True)
    assert ran.returncode == 0, f"{line}: {ran.stderr.decode('utf-8')}"
    staged = world.git(repo, "diff", "--cached", "--name-only", "-z").split("\0")
    assert sorted(path for path in staged if path) == sorted(fixed["written"]), staged
    assert findings(world, repo, "--tree", "staged") == findings(world, repo), \
        "the staged tree is judged as the working tree once it ran"


def test_ac289_fix_with_nothing_left_prints_no_parenthesis_and_exits_0(world):
    repo = fixture(world, "clean")
    fixed = world.tessr(repo, "fix")
    assert (fixed.code, unhooked(fixed.err), fixed.out) == (0, "", FIXED.format(rewritten=0, left=0) + "\n"), fixed
    as_json = world.tessr(repo, "fix", "--json")
    payload = as_json.json()
    assert (as_json.code, payload["plan"], payload["written"], payload["fix_plan"]["planned"], payload["next"]) == (
        0, False, [], 0, None), "a fix that wrote no file names nothing to stage: " + json.dumps(payload)


@pytest.mark.parametrize("argv", [("check", "--fix-plan"), ("check", "--changed", "--fix-plan"),
                                  ("fix", "--tree", "worktree"), ("fix", "--changed")],
                         ids=["check --fix-plan", "check --changed --fix-plan", "fix --tree", "fix --changed"])
def test_ac284_fix_judges_the_working_tree_alone_and_check_plans_no_fix(world, argv):
    """`check --fix-plan` leaves (ADR-26.2.11): it is refused as any unknown option is, and `tessr fix` takes no tree
    and no `--changed`, writing nothing."""
    repo = planned_repo(world)
    before = snapshot(world, repo)
    result = world.tessr(repo, *argv, "--json")
    error = result.error()
    assert (result.code, error["code"], error["message"]) == (
        1, "E-CLI-USAGE", f"{argv[-1] if argv[0] == 'check' else argv[1]} is no option of tessr {argv[0]}"), result.out
    assert snapshot(world, repo) == before, "a refused command line wrote"


def test_ac368_fix_prints_its_plan_and_a_count_never_the_findings(world):
    """AC-368: on a working tree holding 3 findings with one rewrite each and 1 000 with none, `tessr fix --plan`
    prints the diff of the 3 rewrites, then its count line, and no finding, under 10 KB, its `--json` holding
    `fix_plan` and no list of findings; `tessr fix` prints the file it wrote, then its count line, and no finding;
    both exit as before, with the judgement's code."""
    repo = fixture(world, "many", width=3)
    written = "".join(f"See DEC-003 on line {n}.\n" for n in (1, 2, 3)) + "".join(
        f"A [link](missing-{k}.md).\n" for k in range(1000))
    write_lf(repo / "docs/plan.md", PLAN + written)
    judged = world.tessr(repo, "check", "--json")
    codes = [error["code"] for error in judged.json()["errors"]]
    assert (judged.code, codes.count("E-CITE-PADDED"), codes.count("E-LINK-TARGET"), len(codes)) == (1, 3, 1000, 1003), \
        f"the fixture holds 3 padded lookalikes and 1 000 links to no file: {sorted(set(codes))}"
    planned = fix_plan(world, repo)
    size = len(planned.out.encode("utf-8")) + len(planned.err.encode("utf-8"))
    summary = PLAN_LINE.format(planned=3, unplanned=1000) + WHY
    lines = planned.out.splitlines()
    assert (planned.code, planned.err) == (1, ""), f"fix --plan exits 1 and prints no finding:\n{planned.err[:2000]}"
    assert size < 10_000, f"fix --plan prints {size} bytes, not under 10 KB:\n{planned.out[:3000]}"
    assert summary in lines and "error[" not in planned.out, planned.out
    diff = "\n".join(lines[:lines.index(summary)]) + "\n"
    assert diff.count("\n-See DEC-003 on line ") == 3 and diff.count("\n+See DEC-3 on line ") == 3, diff
    payload = fix_plan(world, repo, "--json").json()
    assert not {"errors", "ignored", "unfinished"} & set(payload), f"fix --plan --json lists findings: {sorted(payload)}"
    assert payload["fix_plan"]["diff"] == diff and len(payload["fix_plan"]["rewrites"]) == 3, payload["fix_plan"]
    assert [sorted(item) for item in payload["fix_plan"]["rewrites"]] == [["code", "location", "outside", "planned", "rewrites"]] * 3 \
        and all(item["planned"] is True for item in payload["fix_plan"]["rewrites"]), payload["fix_plan"]["rewrites"]
    fixed = world.tessr(repo, "fix")
    assert (fixed.code, unhooked(fixed.err), fixed.out) == (
        1, "", "wrote docs/plan.md (not committed)\n" + FIXED.format(rewritten=3, left=1000) + WHY + "\n"
        + STAGE + "\n"), \
        f"fix prints the file it wrote and its counts, no finding:\n{fixed.out[:2000]}\n{fixed.err[:2000]}"
    fixed_json = world.tessr(repo, "fix", "--json").json()
    assert not {"errors", "ignored", "unfinished"} & set(fixed_json), sorted(fixed_json)


def test_ac368_fix_defers_to_check_for_why_an_arm_did_not_run(world):
    """ADR-26.2.5: with its findings dropped, `fix --plan`'s `not run:` line defers to `tessr check` for why, where
    `check` names the reason from its findings; here a configuration syntax error in the working tree stops both after
    C1."""
    repo = fixture(world, "broken")
    write_lf(repo / ".tessera/registries.toml", "schema = 15\n[project\n")
    checked = world.tessr(repo, "check")
    planned = world.tessr(repo, "fix", "--plan")
    assert "not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (the configuration cannot be read, or a ledger is absent)" in \
        checked.out.splitlines(), f"check:\n{checked.out}\n{checked.err}"
    assert (planned.code, planned.err) == (checked.code, "") and \
        "not run: C2, C3, C4, C5, C6 (tessr check says why)" in planned.out.splitlines(), \
        f"fix --plan:\n{planned.out}\n{planned.err}"


def test_ac368_on_a_shallow_clone_fix_names_the_arms_and_defers_to_check(world):
    """AC-368: on a shallow clone, `tessr fix --plan` prints `not run: C1, C2, C3, C4, C5, C6 (tessr check says why)`
    and no finding, where `tessr check` names the shallow clone, and exits as `check` does."""
    remote = world.seeded_remote(FORMS_REGISTRIES,
                                 {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC, "docs/plan.md": PLAN})
    full = world.clone(remote, "full")
    assert world.tessr(full, "adopt", "docs/dec", "docs/spec").code == 0
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    world.git(shallow, "fetch", "-q", "--no-tags", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    checked = world.tessr(shallow, "check")
    assert "not run: C1 configuration, C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (this clone is shallow)" in checked.out.splitlines(), checked.out
    planned = world.tessr(shallow, "fix", "--plan")
    assert (planned.code, planned.err) == (checked.code, ""), f"fix --plan prints no finding:\n{planned.err}"
    assert "not run: C1, C2, C3, C4, C5, C6 (tessr check says why)" in planned.out.splitlines(), planned.out
    assert "E-CHECK-SHALLOW" not in planned.out, planned.out
