"""AC-352 (ADR-6.2, ADR-26.2.22; RUL-158, RUL-169.2): the horizon bounds every read of Tessera, is moved by `tessr setup
horizon`, verified by the gate and landed alone, never moves back, and names every number it frees."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded, write_lf

from tessr.foundation.gitio import Git
from tessr.registries import ledger

REGISTRIES = """\
schema = 15

[project]
name = "horizon"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
FETCH = ("+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",
         "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")
NOTE = "# NOTE-{n} — Note {n}\n\nBody {n}.\n"
SPEC = "# SPEC-{n} — Spec {n}\n\nBody {n}.\n"


class Fixture:
    def __init__(self, remote: Path, seeded: Path, commits: dict[int, str]):
        self.remote, self.seeded, self.commits = remote, seeded, commits

    def clone(self, world, name: str) -> Path:
        clone = world.clone(self.remote, name)
        world.git(clone, "fetch", "-q", "origin", *FETCH)
        return clone


def config(start: str | None = None, extra: str = "") -> str:
    return REGISTRIES + NOTES + extra + (f'\n[horizon]\nstart = "{start}"\n' if start is not None else "")


def fixture(world) -> Fixture:
    """AC-352's remote: commits 1 to 5 as the criterion numbers them, `notes` converged with NOTE-13 removed, and the
    floor `refs/tessera/floor/OLD` at 4 whose purge read commit 1."""
    remote = world.seeded_remote(REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    commits: dict[int, str] = {}

    def commit(number: int, write: dict[str, str], delete: tuple[str, ...] = ()) -> None:
        for rel, text in write.items():
            (seeded / rel).parent.mkdir(parents=True, exist_ok=True)
            (seeded / rel).write_bytes(text.encode("utf-8"))
        for rel in delete:
            world.git(seeded, "rm", "-q", rel)
        commits[number] = world.commit_all(seeded, f"commit {number}")

    commit(1, {"docs/notes/NOTE-1.md": NOTE.format(n=1), "docs/notes/NOTE-13.md": NOTE.format(n=13)})
    commit(2, {}, ("docs/notes/NOTE-13.md",))
    commit(3, {"docs/specs/SPEC-1.md": SPEC.format(n=1), "docs/specs/SPEC-2.md": SPEC.format(n=2)})
    commit(4, {}, ("docs/specs/SPEC-2.md",))
    world.write_config(seeded, config())
    commits[5] = world.commit_all(seeded, "commit 5: declare notes")
    world.git(seeded, "push", "-q", "origin", "main")
    world.git(seeded, "fetch", "-q", "origin", *FETCH)
    converged = world.tessr(seeded, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    git = Git(seeded)
    floor = ledger.build_floor(git, "OLD", 4, (("old", commits[1], 4, commits[1]),), None)
    floor.write(git)
    world.git(seeded, "push", "-q", "origin", f"{floor.commit}:refs/tessera/floor/OLD")
    world.tessr(seeded, "system", "engine", "stop")
    return Fixture(remote, seeded, commits)


def notices(commits: dict[int, str], at: int = 5) -> list[str]:
    short = commits[at][:12]
    return [f"tessr: notice[horizon]: docs/specs: the horizon {short} frees the numbers 1 deleted files stated (2 to 2), "
            "for a registry declared there from now on",
            f"tessr: notice[horizon]: old: the horizon {short} frees OLD-1 to OLD-4 (the floor ref of OLD at 4, and 0 "
            "deleted files, lie behind it); an old id outside the repository now points at a different document"]


def printed(world, clone: Path, line: str) -> subprocess.CompletedProcess:
    """A printed command run as a reader pastes it, through a POSIX shell, `tessr` on its PATH as this build."""
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    return run_bounded([git_shell("sh"), "-c", line], cwd=clone, env=env, capture_output=True, encoding="utf-8")


def hooked(world, clone: Path) -> None:
    done = world.tessr(clone, "setup", "hooks")
    assert done.code == 0, done.out + done.err


def landed_move(world, fx: Fixture, name: str = "mover") -> Path:
    """A clone that moved the horizon to commit 5 as printed, through the commit hook, and converged after it."""
    clone = fx.clone(world, name)
    hooked(world, clone)
    moved = world.tessr(clone, "setup", "horizon", fx.commits[5])
    assert moved.code == 0, moved.out + moved.err
    line = moved.out.splitlines()[-1]
    ran = printed(world, clone, line[len("next: "):])
    assert ran.returncode == 0, ran.stdout + ran.stderr
    fx.commits[6] = world.git(clone, "rev-parse", "HEAD")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    return clone


def test_ac352_the_plan_names_what_the_move_frees_and_writes_nothing(world):
    fx = fixture(world)
    clone = fx.clone(world, "planner")
    before = (clone / ".tessera/registries.toml").read_bytes()
    planned = world.tessr(clone, "setup", "horizon", fx.commits[5], "--plan")
    assert planned.code == 0, planned.out + planned.err
    assert planned.out.splitlines() == [*notices(fx.commits), "would write the working-tree configuration"], planned.out
    assert (clone / ".tessera/registries.toml").read_bytes() == before
    assert world.git(clone, "status", "--porcelain") == ""


def test_ac352_the_move_writes_the_key_and_its_next_lands_it_through_the_hook(world):
    fx = fixture(world)
    clone = fx.clone(world, "mover")
    hooked(world, clone)
    moved = world.tessr(clone, "setup", "horizon", fx.commits[5])
    assert moved.code == 0, moved.out + moved.err
    short = fx.commits[5][:12]
    assert moved.out.splitlines() == [
        *notices(fx.commits), "wrote the working-tree configuration (not committed)",
        f'next: git add .tessera/registries.toml && git commit -m "Move the horizon to {short}" -- .tessera/registries.toml && '
        "git push origin main"], moved.out
    text = (clone / ".tessera/registries.toml").read_text("utf-8")
    assert text.endswith(f'\n[horizon]\nstart = "{fx.commits[5]}"\n'), text
    ran = printed(world, clone, moved.out.splitlines()[-1][len("next: "):])
    assert ran.returncode == 0, ran.stdout + ran.stderr
    hook_lines = [line for line in (ran.stdout + ran.stderr).splitlines() if line.startswith("tessr: notice[horizon]")]
    assert hook_lines == notices(fx.commits), ran.stdout + ran.stderr
    assert world.git(fx.remote, "rev-parse", "main") == world.git(clone, "rev-parse", "HEAD")


def test_ac352_convergence_stamps_each_ledger_once(world):
    fx = fixture(world)
    clone = landed_move(world, fx)
    for key in ("dec", "notes"):
        ref = f"refs/tessera/alloc/{key}"
        assert world.git(fx.remote, "cat-file", "-p", f"{ref}:op") == f"start {fx.commits[5]}"
        assert world.git(fx.remote, "cat-file", "-p", f"{ref}:start") == fx.commits[5]
    heads = world.remote_refs(fx.remote, "refs/tessera/alloc/")
    again = world.tessr(clone, "setup", "converge")
    assert again.code == 0 and again.out.strip() == "converged: no action", again.out + again.err
    assert world.remote_refs(fx.remote, "refs/tessera/alloc/") == heads


def refused(result, start_found: str | None = None) -> dict:
    payload = json.loads(result.out) if result.out.startswith("{") else None
    errors = payload["errors"] if payload and "errors" in payload else [payload["error"]]
    assert [error["code"] for error in errors] == ["E-CHECK-START"], result.out + result.err
    assert errors[0]["location"] == ".tessera/registries.toml#horizon.start", errors
    if start_found is not None:
        assert errors[0]["found"] == start_found, errors
    return errors[0]


def test_ac352_a_commit_of_a_merged_branch_is_no_first_parent_commit(world):
    fx = fixture(world)
    clone = fx.clone(world, "brancher")
    world.git(clone, "checkout", "-q", "-b", "side", fx.commits[4])
    write_lf(clone / "side.md", "side\n")
    side = world.commit_all(clone, "side")
    world.git(clone, "checkout", "-q", "main")
    world.git(clone, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin")
    moved = world.tessr(clone, "setup", "horizon", side, "--json")
    assert moved.code == 1
    refused(moved)
    world.write_config(clone, config(side))
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1
    assert judged.json()["arms_run"] == ["C1"], judged.out
    refused(judged)


def test_ac352_a_move_back_is_refused_and_fix_writes_the_current_start_back(world):
    fx = fixture(world)
    clone = landed_move(world, fx)
    moved = world.tessr(clone, "setup", "horizon", fx.commits[4], "--json")
    assert moved.code == 1
    refused(moved, f"{fx.commits[4][:12]}, which does not descend from the horizon {fx.commits[5][:12]}")
    world.write_config(clone, config(fx.commits[4]))
    judged = world.tessr(clone, "check", "--tree", "worktree", "--json")
    assert judged.code == 1
    error = refused(judged, f"{fx.commits[4][:12]}, which does not descend from the horizon {fx.commits[5][:12]}")
    assert error["next"] == "tessr fix", error
    fixed = world.tessr(clone, "fix")
    assert f'start = "{fx.commits[5]}"' in (clone / ".tessera/registries.toml").read_text("utf-8"), fixed.out
    assert world.tessr(clone, "check").code == 0
    world.write_config(clone, config())
    judged = world.tessr(clone, "check", "--tree", "worktree", "--json")
    assert judged.code == 1
    refused(judged, f"the root, which does not descend from the horizon {fx.commits[5][:12]}")
    world.tessr(clone, "fix")
    assert f'start = "{fx.commits[5]}"' in (clone / ".tessera/registries.toml").read_text("utf-8")
    assert world.tessr(clone, "check").code == 0


def test_ac352_a_start_beyond_the_identity_baseline_names_its_move_first(world):
    fx = fixture(world)
    clone = fx.clone(world, "baseline")
    identity = f'\n[identity]\nbaseline = "{fx.commits[4]}"\n'
    world.write_config(clone, config(extra=identity))
    world.commit_all(clone, "baseline at 4")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin")
    world.write_config(clone, config(fx.commits[5], identity))
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1
    error = refused(judged)
    assert error["next"].startswith(f"move the identity baseline first, declare [identity] baseline = {fx.commits[5]}"), \
        error


def test_ac352_a_move_with_a_title_edit_names_the_title_first(world):
    fx = fixture(world)
    clone = fx.clone(world, "mixed")
    world.write_config(clone, config(fx.commits[5]).replace('title = "Notes"', 'title = "Field notes"'))
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1
    error = refused(judged)
    assert error["next"] == ("commit the change to registries.notes.title alone and push it to origin main, then "
                             "commit the move of the horizon and push it"), error


def test_ac352_a_start_beyond_a_move_sync_has_not_recorded_names_sync(world):
    fx = fixture(world)
    clone = fx.clone(world, "moved")
    world.git(clone, "mv", "docs/notes/NOTE-1.md", "docs/notes/NOTE-1-first.md")
    moving = world.commit_all(clone, "move NOTE-1")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin")
    world.write_config(clone, config(moving))
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1
    assert refused(judged)["next"] == "tessr sync"


def test_ac352_the_mixed_working_tree_refuses_the_move_and_writes_nothing(world):
    fx = fixture(world)
    clone = landed_move(world, fx)
    edited = (clone / ".tessera/registries.toml").read_text("utf-8").replace('title = "Notes"', 'title = "Field"')
    write_lf(clone / ".tessera/registries.toml", edited)
    moved = world.tessr(clone, "setup", "horizon", fx.commits[6], "--json")
    assert moved.code == 1
    error = moved.json()["error"]
    assert error["code"] == "E-HORIZON-MIXED", error
    assert error["next"].startswith("see the configuration change in flight: git diff -- "), error
    assert (clone / ".tessera/registries.toml").read_text("utf-8") == edited


def test_ac352_a_branch_forked_before_the_move_is_not_refused_for_the_start_it_inherited(world):
    fx = fixture(world)
    forked = fx.clone(world, "forked")
    world.git(forked, "checkout", "-q", "-b", "side", fx.commits[4])
    landed_move(world, fx)
    world.git(forked, "checkout", "-q", "main")
    world.git(forked, "pull", "-q", "--no-rebase", "origin", "main")
    world.git(forked, "fetch", "-q", "origin", *FETCH)
    world.git(forked, "checkout", "-q", "side")
    write_lf(forked / "side.md", "side\n")
    world.commit_all(forked, "side")
    world.git(forked, "checkout", "-q", "main")
    world.git(forked, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    judged = world.tessr(forked, "check", "--tree", "HEAD", "--json")
    assert judged.code == 0, judged.out


def test_ac352_a_default_branch_rewritten_to_an_older_start_is_refused(world):
    fx = fixture(world)
    clone = landed_move(world, fx)
    rewriter = fx.clone(world, "rewriter")
    world.write_config(rewriter, config(fx.commits[4]))
    world.commit_all(rewriter, "rewrite the start")
    world.git(rewriter, "push", "-q", "--force", "origin", "HEAD:main")
    world.git(clone, "fetch", "-q", "origin")
    heads = world.remote_refs(fx.remote, "refs/tessera/alloc/")
    judged = world.tessr(clone, "check", "--tree", "default", "--json")
    assert judged.code == 1
    assert refused(judged)["next"] == "tessr fix"
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 1
    assert converged.json()["error"]["code"] == "E-CONVERGE-START", converged.out
    assert world.remote_refs(fx.remote, "refs/tessera/alloc/") == heads
    assert converged.json()["error"]["next"] == "tessr fix", converged.out
    world.git(clone, "merge", "-q", "--ff-only", "origin/main")
    world.tessr(clone, "fix")
    assert f'start = "{fx.commits[5]}"' in (clone / ".tessera/registries.toml").read_text("utf-8")


def test_ac352_a_clone_fetched_to_the_horizon_judges_as_a_full_one(world):
    fx = fixture(world)
    landed_move(world, fx)
    full = fx.clone(world, "full")
    expected = world.tessr(full, "check", "--tree", "default", "--json")
    stamp = world.git(fx.remote, "show", "-s", "--format=%ct", fx.commits[5])
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", f"--shallow-since={stamp}", f"file://{fx.remote}", str(shallow))
    world.git(shallow, "fetch", "-q", "origin", *FETCH)
    judged = world.tessr(shallow, "check", "--tree", "default", "--json")
    assert judged.code == expected.code == 0, judged.out + judged.err
    tip = world.root / "tip"
    world.git(world.root, "clone", "-q", "--depth", "1", f"file://{fx.remote}", str(tip))
    world.git(tip, "fetch", "-q", "origin", *FETCH)
    cut = world.tessr(tip, "check", "--tree", "default", "--json")
    assert cut.code == 2, cut.out
    assert [error["code"] for error in cut.json()["errors"]] == ["E-CHECK-SHALLOW"], cut.out


def test_ac352_a_replace_ref_cuts_nothing_in_a_clone_fetched_to_the_horizon(world):
    """NOTE-1 is moved after the horizon, so `check` and `resolve` read the history between the two: with a replace ref
    over commit 6, which hides its parents from a plain `git log`, they answer as without it."""
    fx = fixture(world)
    mover = landed_move(world, fx)
    (mover / "docs/notes/kept").mkdir()
    world.git(mover, "mv", "docs/notes/NOTE-1.md", "docs/notes/kept/NOTE-1.md")
    world.commit_all(mover, "commit 7: a note moved")
    world.git(mover, "push", "-q", "origin", "main")
    stamp = world.git(fx.remote, "show", "-s", "--format=%ct", fx.commits[5])
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", f"--shallow-since={stamp}", f"file://{fx.remote}", str(shallow))
    world.git(shallow, "fetch", "-q", "origin", *FETCH)
    reads = (("resolve", "NOTE-1", "--tree", "default", "--json"), ("check", "--tree", "default", "--json"))
    without = [world.tessr(shallow, *argv) for argv in reads]
    assert [answer.code for answer in without] == [0, 0], [answer.out for answer in without]
    assert without[0].json()["path"] == "docs/notes/kept/NOTE-1.md", without[0].out
    world.git(shallow, "replace", "--graft", fx.commits[6])
    assert world.git(shallow, "rev-list", "--count", "origin/main") == "2", "the replace ref hides commit 5"
    for argv, before in zip(reads, without):
        after = world.tessr(shallow, *argv)
        assert (after.code, after.out) == (before.code, before.out), f"tessr {' '.join(argv)}: {after.out}{after.err}"


def test_ac352_two_clones_at_one_stamp_print_the_same_bytes(world):
    fx = fixture(world)
    one, two = fx.clone(world, "one"), fx.clone(world, "two")
    for argv in (("setup", "horizon", fx.commits[5], "--plan"), ("setup", "horizon", fx.commits[5], "--plan", "--json")):
        assert world.tessr(one, *argv).out == world.tessr(two, *argv).out


SPECS = """\
schema = 15

[project]
name = "unread"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/specs"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""


def test_ac352_a_citation_line_older_than_the_horizon_is_introduced_at_it(world):
    """A Citation written under a configuration this build does not read (schema 8) is `E-CITE-HISTORY` while the
    horizon is the root; with the horizon past that commit, its line is introduced at the horizon and resolves."""
    repo = world.repo("unread")
    (repo / ".tessera").mkdir()
    write_lf(repo / ".tessera/registries.toml", SPECS.replace("schema = 15\n", "schema = 8\n", 1)
                                                   + '\n[allocator]\nremote = ""\n')
    (repo / "docs/specs").mkdir(parents=True)
    write_lf(repo / "docs/specs/SPEC-1.md", "# SPEC-1 — Spec\n\n## 1. Intro\n\nThe intro.\n\n## 2. Errors\n\n"
                                                "The errors.\n")
    write_lf(repo / "NOTES.md", "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P: schema 8")
    world.write_config(repo, SPECS, remote="")
    bump = world.commit_all(repo, "B: the bump")
    for argv in (("setup", "converge"), ("adopt", "docs/specs")):
        assert world.tessr(repo, *argv).code == 0
    before = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [error["code"] for error in before] == ["E-CITE-HISTORY"], before
    world.write_config(repo, SPECS + f'\n[horizon]\nstart = "{bump}"\n', remote="")
    world.commit_all(repo, "Move the horizon")
    after = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert after.code == 0 and after.json()["errors"] == [], after.out


def test_ac352_a_start_whose_check_gives_a_stale_citation_is_refused(world):
    repo = world.repo("stale")
    world.write_config(repo, SPECS, remote="")
    (repo / "docs/specs").mkdir(parents=True)
    write_lf(repo / "docs/specs/SPEC-1.md", "# SPEC-1 — Spec\n\n## 1. Intro\n\nThe intro.\n\n## 2. Errors\n\n"
                                                "The errors.\n")
    world.commit_all(repo, "spec")
    for argv in (("setup", "converge"), ("adopt", "docs/specs")):
        assert world.tessr(repo, *argv).code == 0
    write_lf(repo / "NOTES.md", "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "notes cite SPEC-1.2")
    write_lf(repo / "docs/specs/SPEC-1.md", "# SPEC-1 — Spec\n\n## 1. Intro\n\nThe intro.\n\n## 2. Scope\n\n"
                                                "The scope.\n\n## 3. Errors\n\nThe errors.\n")
    stale = world.commit_all(repo, "a section inserted before Errors")
    judged = world.tessr(repo, "check", "--tree", stale, "--json").json()["errors"]
    assert [error["code"] for error in judged] == ["E-CITE-STALE"], judged
    world.write_config(repo, SPECS + f'\n[horizon]\nstart = "{stale}"\n', remote="")
    world.git(repo, "add", "-A")
    refusal = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert refusal.code == 1
    error = refused(refusal)
    assert error["found"] == "E-CITE-STALE at NOTES.md:3:5", error


def test_ac352_records_of_the_horizon_that_are_not_one_chain_exit_2(world):
    fx = fixture(world)
    clone = landed_move(world, fx)
    world.git(fx.seeded, "checkout", "-q", "-b", "other", fx.commits[4])
    write_lf(fx.seeded / "other.md", "other\n")
    other = world.commit_all(fx.seeded, "off the chain")
    world.git(clone, "fetch", "-q", str(fx.seeded), "other")
    git = Git(clone)
    head = ledger.read_head(git, world.git(clone, "rev-parse", "refs/tessera/fetched/origin/dec"))
    built = ledger.build_child(git, head, head.counter, list(head.rows), f"start {other}\n", "x", "y",
                               "Record horizon\n", start=other)
    built.write(git)
    world.git(clone, "update-ref", "refs/tessera/fetched/origin/dec", built.commit)
    judged = world.tessr(clone, "check", "--tree", "default", "--fetched", "--json")
    assert judged.code == 2, judged.out
    assert refused(judged)["next"] == "tessr ledger reset dec --plan"


def test_ac352_a_branch_forked_before_the_move_is_judged_with_the_current_start_before_its_merge(world):
    """Staged on the branch, before any merge: its tree keeps the start of its merge base, so neither a commit of a
    document nor the declaration of a Registry is refused for the start, nor names it as a change."""
    fx = fixture(world)
    forked = fx.clone(world, "forked")
    landed_move(world, fx)
    world.git(forked, "fetch", "-q", "origin", *FETCH)
    world.git(forked, "fetch", "-q", "origin")
    world.git(forked, "checkout", "-q", "-b", "side", fx.commits[5])
    write_lf(forked / "side.md", "A side note.\n")
    world.git(forked, "add", "-A")
    judged = world.tessr(forked, "check", "--tree", "staged", "--json")
    assert judged.code == 0, judged.out
    world.write_config(forked, config() + """
[registries.specs]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
""")
    world.git(forked, "add", "-A")
    declaring = world.tessr(forked, "check", "--tree", "staged", "--json")
    errors = declaring.json()["errors"]
    assert not [error for error in errors if error["code"] == "E-CHECK-START" or "horizon" in error["message"]], \
        errors


def test_ac352_the_plans_refusal_of_a_move_back_lists_the_commits_a_move_may_name(world):
    fx = fixture(world)
    clone = landed_move(world, fx)
    moved = world.tessr(clone, "setup", "horizon", fx.commits[4])
    assert moved.code == 1
    line = [text for text in moved.err.splitlines() if text.startswith("  next: ")][0]
    assert line == ("  next: name a first-parent commit after the horizon: git log --first-parent --format=%H "
                    f"{fx.commits[5]}..origin/main"), moved.err
    listed = printed(world, clone, line.split(": ", 2)[2])
    assert fx.commits[6] in listed.stdout.split(), listed.stdout


def test_ac352_a_floor_under_a_declared_registrys_key_is_named_beside_it(world):
    """`old` is declared under the prefix ARC, its Ledger absent, ARC-1 added and deleted before the declaration;
    the floor OLD's purge removed a Registry `old` too: two notices labelled `old:`, ARC's first, neither dropped."""
    fx = fixture(world)
    arc = """
[registries.old]
prefix = "ARC"
title = "Archive"
counter_start = 1

[registries.old.storage]
kind = "directory"
path = "docs/arc"
"""
    clone = fx.clone(world, "arc")
    (clone / "docs/arc").mkdir(parents=True)
    write_lf(clone / "docs/arc/ARC-1.md", "# ARC-1 — Archived\n\nBody.\n")
    world.commit_all(clone, "ARC-1")
    world.git(clone, "rm", "-q", "docs/arc/ARC-1.md")
    world.commit_all(clone, "drop ARC-1")
    world.write_config(clone, config(extra=arc))
    moved = world.commit_all(clone, "declare old")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    planned = world.tessr(clone, "setup", "horizon", moved, "--plan")
    assert planned.code == 0, planned.out + planned.err
    olds = [line for line in planned.out.splitlines() if line.startswith("tessr: notice[horizon]: old: ")]
    assert len(olds) == 2 and "ARC-1 to ARC-1" in olds[0] and "OLD-1 to OLD-4" in olds[1], planned.out


def test_ac352_a_prefix_declared_again_before_its_ledger_names_every_number_its_floor_frees(world):
    # refs: AC-352
    """The prefix OLD is declared again, its Ledger absent and no file of it ever committed: the notice names the
    numbers from OLD-1 up to the floor, each of which the move frees."""
    fx = fixture(world)
    again = """
[registries.old]
prefix = "OLD"
title = "Old"
counter_start = 1

[registries.old.storage]
kind = "directory"
path = "docs/old"
"""
    clone = fx.clone(world, "again")
    world.write_config(clone, config(extra=again))
    moved = world.commit_all(clone, "declare old again")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    planned = world.tessr(clone, "setup", "horizon", moved, "--plan")
    assert planned.code == 0, planned.out + planned.err
    olds = [line for line in planned.out.splitlines() if line.startswith("tessr: notice[horizon]: old: ")]
    assert len(olds) == 1 and "frees OLD-1 to OLD-4 (the floor ref of OLD at 4" in olds[0], planned.out
