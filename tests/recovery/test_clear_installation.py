"""What follows a clear that landed (ADR-13.2): an installation goes on from the last configuration, since the Ledgers go on
from it, and the Horizon's start never goes back."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.clearing import CONFIGURATION, Installed, cleared, installed, land
from support.recovery import diff_state, git_state, shell
from support.view import ok
from support.world import git_shell, run_bounded, write_lf

INIT, DEFAULTS = ("init",), ("init", "--defaults")
DECLARE = ("setup", "declare", "docs/notes", "--key", "notes", "--prefix", "NOTE")


def refused(result, code: str) -> dict:
    error = result.error()
    [error] = error if isinstance(error, list) else [error]
    assert (result.code, error["code"]) == ({"E-RESOLVE-SHALLOW": 2}.get(code, 1), code), result.out + result.err
    return error


def unchanged(world, repo: Path, at: Installed, argv: tuple[str, ...], code: str) -> dict:
    before = {**git_state(world, repo, at.remote), "runtime": None}
    error = refused(world.tessr(repo, *argv, "--json"), code)
    assert not diff_state(before, {**git_state(world, repo, at.remote), "runtime": None}), f"{argv} wrote"
    return error


@pytest.mark.parametrize("where", ["the-clearing-clone", "another", "a-new-one", "local"])
def test_an_installation_after_a_clear_is_refused_and_the_old_files_put_back_go_on_counting(world, where):
    # refs: AC-354
    at = installed(world, where == "local")
    other = world.clone(at.remote, "other") if where == "another" else None
    held = world.git(at.a, "rev-parse", "HEAD")
    text = (at.a / CONFIGURATION).read_text("utf-8")
    cleared(world, at.a)
    repo = world.clone(at.remote, "new") if where == "a-new-one" else other or at.a
    if other:
        world.git(other, "pull", "-q", "--ff-only")
    (repo / "docs/notes").mkdir()
    write_lf(repo / "docs/notes/NOTE-1.md", "# NOTE-1 — A note\n")
    ledgers = {name: oid for name, oid in world.remote_refs(at.store).items() if name.startswith("refs/tessera/alloc/")}
    for argv in (INIT, DEFAULTS, DECLARE):
        error = unchanged(world, repo, at, argv, "E-INIT-EXISTS")
        assert error["message"] == f"main held a configuration until {world.git(repo, 'rev-parse', 'HEAD')[:12]}, and its " \
            "ledgers go on from it", error
        command, rest = error["next"].removeprefix("read it: ").split("; ", 1)
        assert command == f"git show {held}:{CONFIGURATION}", error
        assert rest == "then put the files of .tessera back as that commit held them", error
    for folder in (repo, repo / "docs"):
        shown = run_bounded([git_shell("sh"), "-c", command], cwd=folder, env=world.env, capture_output=True, encoding="utf-8")
        assert (shown.returncode, shown.stdout) == (0, text), shown.stderr

    world.git(repo, "checkout", held, "--", ".tessera")
    (repo / "docs/notes/NOTE-1.md").unlink()
    land(world, Installed(at.remote, repo, at.s0, at.s1), "Tessera again")
    plan = ok(world.tessr(repo, "setup", "converge", "--plan", "--json"), "converge --plan").json()
    assert not [action for action in plan["actions"] if "ledger" in action["action"]], plan
    ok(world.tessr(repo, "setup", "converge"), "converge")
    assert {name: oid for name, oid in world.remote_refs(at.store).items() if name in ledgers} == ledgers
    rows = {row["address"]: row["state"] for row in ok(world.tessr(repo, "status", "adr", "--json"), "status").json()["entries"]}
    assert (rows["ADR-3"], rows["ADR-4"], rows["ADR-5"]) == ("retired", "removed", "bound"), rows
    names = ok(world.tessr(repo, "status", "lexicon", "--json"), "status").json()["entries"]
    assert [(row["address"], row["state"]) for row in names] == [(f"TERM-{1}", "bound")], names
    for key, title, given in (("adr", "Six", "ADR-6"), ("plan", "Four", "PLN-4")):
        assert ok(world.tessr(repo, "mint", key, title, "--json"), "mint").json()["id"] == given


def test_a_configuration_of_an_older_schema_is_refused_by_name_then_upgraded_as_anywhere(world):
    # refs: AC-354
    at = installed(world)
    text = (at.a / CONFIGURATION).read_text("utf-8")
    write_lf(at.a / CONFIGURATION, re.sub(r"(?m)^schema = \d+$", "schema = 14", text))
    held = land(world, at, "an older schema")
    world.git(at.a, "rm", "-q", CONFIGURATION)
    (at.a / "docs/notes").mkdir()
    land(world, at, "Clear Tessera")
    for argv in (INIT, DEFAULTS, DECLARE):
        assert f"git show {held}:{CONFIGURATION}" in unchanged(world, at.a, at, argv, "E-INIT-EXISTS")["next"]
    world.git(at.a, "checkout", held, "--", ".tessera")
    land(world, at, "Tessera again")
    error = refused(world.tessr(at.a, "setup", "converge", "--json"), "E-CONFIG-SCHEMA")
    assert "schema" in error["next"], error
    write_lf(at.a / CONFIGURATION, text)
    land(world, at, "the schema upgraded")
    ok(world.tessr(at.a, "setup", "converge"), "converge")
    assert ok(world.tessr(at.a, "mint", "plan", "Four", "--json"), "mint").json()["id"] == "PLN-4"


def test_a_shallow_clone_is_told_to_read_the_whole_history(world):
    # refs: AC-354
    at = installed(world)
    cleared(world, at.a)
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", at.remote.as_uri(), str(shallow))
    world.clones.append(shallow)
    (shallow / "docs/notes").mkdir()
    for argv in (INIT, DEFAULTS, DECLARE):
        assert unchanged(world, shallow, at, argv, "E-RESOLVE-SHALLOW")["next"] == "git fetch --unshallow"
    shell(world, shallow, "git fetch -q --unshallow")
    unchanged(world, shallow, at, DEFAULTS, "E-INIT-EXISTS")


@pytest.mark.parametrize("argv", [DEFAULTS, DECLARE])
def test_a_repository_that_never_held_a_configuration_installs_as_before(world, argv):
    # refs: AC-354
    remote, repo = world.bare(), world.repo("first")
    for name in ("adr/ADR-1", "notes/NOTE-1"):
        (repo / f"docs/{name}").parent.mkdir(parents=True)
        write_lf(repo / f"docs/{name}.md", f"# {name.split('/')[1]} — One\n")
    world.commit_all(repo, "documents")
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.git(repo, "remote", "set-head", "origin", "main")
    ok(world.tessr(repo, *argv), " ".join(argv))
    assert (repo / CONFIGURATION).is_file()


def judged(world, repo: Path, tree: str) -> list[dict]:
    """What `check` finds, or what stops it."""
    answer = world.tessr(repo, "check", "--tree", tree, "--json").json()
    return answer.get("errors") or [answer["error"]] if "error" in answer else answer["errors"]


@pytest.mark.parametrize("by", ["check", "the-hook"])
@pytest.mark.parametrize("where", ["the-clearing-clone", "a-clone-that-never-fetched", "local"])
def test_a_branch_with_an_older_start_merged_after_the_clear_is_refused(world, where, by):
    # refs: AC-354
    at = installed(world, where == "local")
    world.git(at.a, "switch", "-qc", "side")
    text = (at.a / CONFIGURATION).read_text("utf-8")
    write_lf(at.a / CONFIGURATION, text.replace(at.s1, at.s0))
    world.git(at.a, "commit", "-qam", "an older start", "--no-verify")
    if at.remote:
        world.git(at.a, "push", "-q", "origin", "side")
    world.git(at.a, "switch", "-q", "main")
    cleared(world, at.a)
    repo = world.clone(at.remote, "fresh") if where == "a-clone-that-never-fetched" else at.a
    side = "side" if repo == at.a else "origin/side"
    if by == "the-hook":
        ok(world.tessr(repo, "setup", "hooks"), "the hooks")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", side, check=False)
    world.git(repo, "checkout", side, "--", ".tessera")
    world.git(repo, "add", "-A")
    found = f"{at.s0[:12]}, which does not descend from the horizon {at.s1[:12]}"
    if by == "the-hook":
        tip = world.git(repo, "rev-parse", "HEAD")
        env = {**world.env}
        ran = run_bounded([git_shell("sh"), "-c", "git commit -q --no-edit"], cwd=repo, env=env, capture_output=True,
                          encoding="utf-8")
        said = ran.stdout + ran.stderr
        assert ran.returncode and "error[E-CHECK-START]" in said and found in said and "next: tessr fix" in said, said
        assert world.git(repo, "rev-parse", "HEAD") == tip
        return
    world.git(repo, "commit", "-q", "--no-edit", "--no-verify")
    [start] = [error for error in judged(world, repo, "HEAD") if error["code"] == "E-CHECK-START"]
    assert (start["found"], start["next"]) == (found, "tessr fix"), start
    world.tessr(repo, "fix")
    assert f'start = "{at.s1}"' in (repo / CONFIGURATION).read_text("utf-8")
    after = [error["code"] for error in judged(world, repo, "worktree")]
    assert "E-CHECK-START" not in after, after
