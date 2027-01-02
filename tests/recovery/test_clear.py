"""`tessr setup clear` (ADR-13.2): one run that a person answers, which removes what Tessera installed, in the tree and in the
clone, and keeps every Ledger. Every remote is a local bare repository."""

from __future__ import annotations

import json
import os
import re
import shlex
from pathlib import Path

import pytest

from support import oldrecords
from support.clearing import CONFIGURATION, HOOKS, QUESTION, USER_LINE, clear, cleared, installed
from support.mcp import engine_post
from support.printed import MISTAKE, clear_undo
from support.recovery import diff_state, git_state, next_line, shell
from support.view import ok
from support.world import write_lf

EVERY = pytest.mark.parametrize("local", [False, True], ids=["remote", "local"])
WHOLE = ["llms.txt", ".claude/plugins/.claude-plugin/marketplace.json", ".claude/plugins/tessera/.claude-plugin/plugin.json",
         ".claude/plugins/tessera/hooks/hooks.json", ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md",
         ".claude/skills/tessera-map/SKILL.md", ".claude/skills/tessera/SKILL.md"]


def refused(result, code: str) -> dict:
    error = result.error()
    [error] = error if isinstance(error, list) else [error]
    assert (result.code, error["code"]) == (1, code), result.out + result.err
    return error


def shared(world, at) -> dict[str, str]:
    """The Ledgers and every record beside them, where they are kept: no view of a clone."""
    return {name: oid for name, oid in world.remote_refs(at.store).items() if "/fetched" not in name}


@EVERY
def test_the_plan_names_all_that_goes_and_the_ledgers_that_stay_and_writes_nothing(world, local):
    # refs: AC-354
    at = installed(world, local)
    ok(world.tessr(at.a, "status"), "the engine started")
    before = git_state(world, at.a, at.remote)
    told = ok(world.tessr(at.a, "setup", "clear", "--plan"), "the plan")
    assert not diff_state(before, git_state(world, at.a, at.remote)), "a plan wrote"
    lines = told.out.splitlines()
    gone = [*world.git(at.a, "ls-files", ".tessera").splitlines(), *WHOLE, *(f".git/hooks/{hook}" for hook in HOOKS),
            ".git/tessera/"]
    assert not [name for name in gone if not any(line.startswith("delete ") and name in line for line in lines)], told.out
    for name in (".gitattributes", "CLAUDE.md"):
        assert any(line.startswith(("remove ", "delete ")) and name in line for line in lines), (name, told.out)
    if not local:
        values = [value for value in world.git(at.a, "config", "--get-all", "remote.origin.fetch").splitlines()
                  if "refs/tessera/" in value]
        assert values, "the premise: setup hooks wrote a fetch line"
        for value in values:
            assert f"remove remote.origin.fetch {value}, which tessr setup hooks wrote" in lines, told.out
        for name in world.remote_refs(at.a):
            assert any(line.startswith("delete ") and name in line for line in lines), (name, told.out)
    [kept] = [line for line in lines if line.startswith("kept: the ledgers of ")]
    assert kept.startswith("kept: the ledgers of adr, lexicon, plan") and kept.endswith(
        ", so an installation later goes on counting") and (local or " on origin," in kept), kept
    told_of = "\n".join(line for line in (told.out + told.err).splitlines() if not line.startswith("remove remote."))
    assert not re.search(r"digest|refs/tessera/alloc|\[y/N\]", told_of), told_of


@EVERY
def test_a_clear_answered_yes_removes_what_tessera_installed_and_keeps_the_rest(world, local):
    # refs: AC-354
    at = installed(world, local)
    a = at.a
    world.git(a, "config", "--add", *((f"remote.{'origin' if not local else 'other'}.fetch"), "+refs/notes/*:refs/notes/*"))
    held, marks = shared(world, at), oldrecords.marks(a)
    documents = {path: (a / path).read_bytes() for path in world.git(a, "ls-files", "docs").splitlines()}
    told = ok(clear(world, a), "the clear")
    assert QUESTION in told.out + told.err and (told.out + told.err).count("[y/N]") == 1, told.out + told.err
    assert shared(world, at) == held, "a Ledger moved, or went"
    assert marks and oldrecords.marks(a) == marks, "the clone forgot what it had seen"
    left = {path.relative_to(a / ".git/tessera").as_posix() for path in (a / ".git/tessera").rglob("*") if path.is_file()}
    assert left <= {"high-water.json"}, left
    assert not [hook for hook in HOOKS if (a / ".git/hooks" / hook).exists()]
    assert not [name for name in world.remote_refs(a) if "/fetched" in name]
    assert {path: (a / path).read_bytes() for path in documents} == documents
    assert (a / "CLAUDE.md").read_text("utf-8") == f"# Acme\n\n{USER_LINE}\n"
    staged = world.git(a, "diff", "--cached", "--name-only").splitlines()
    assert {*WHOLE, CONFIGURATION, "CLAUDE.md", ".gitattributes"} <= set(staged), staged
    assert not world.git(a, "diff", "--name-only") and not world.git(a, "ls-files", "-o", "--exclude-standard")
    assert not re.search(r"ledger purge|push \S+ (:|-d|--delete)|update-ref", told.out + told.err), told.out

    *_, undo, following = told.out.splitlines()
    assert undo.startswith(MISTAKE), told.out
    assert clear_undo(world, a, undo.removeprefix(MISTAKE), hooks=True) == staged
    named = re.fullmatch(r'next: git commit -m "Clear Tessera" -- (.+?)' + ("" if local else " && git push origin main"),
                         following)
    assert named and sorted(shlex.split(named[1])) == staged, following
    shell(world, a, following.removeprefix("next: "))
    assert not world.git(a, "status", "--porcelain")
    if not local:
        assert world.git(a, "rev-parse", "HEAD") == world.git(at.remote, "rev-parse", "main")
        world.git(a, "fetch", "-q", "origin")
        assert not [name for name in world.remote_refs(a) if "/fetched" in name], "a fetch brings Tessera's refs back"
    values = world.git(a, "config", "--get-regexp", r"remote\..*\.fetch").splitlines()
    assert [value.split(" ", 1)[1] for value in values] == [
        *([] if local else ["+refs/heads/*:refs/remotes/origin/*"]), "+refs/notes/*:refs/notes/*"], values

    before = git_state(world, a, at.remote)
    for argv in (("setup", "clear"), ("setup", "clear", "--plan")):
        again = world.tessr(a, *argv)
        assert (again.code, again.out.strip()) == (0, "nothing to clear"), again.out + again.err
    assert not diff_state({**before, "runtime": None}, {**git_state(world, a, at.remote), "runtime": None})
    assert shared(world, at) == held and oldrecords.marks(a) == marks


@pytest.mark.parametrize("line", ["undo", "next"])
def test_each_last_line_of_a_clear_run_in_a_subfolder_runs_there_as_printed(world, line):
    # refs: AC-354
    at = installed(world)
    *_, undo, following = ok(clear(world, at.a / "docs"), "the clear").out.splitlines()
    shell(world, at.a / "docs", undo.removeprefix(MISTAKE) if line == "undo" else following.removeprefix("next: "))
    assert not world.git(at.a, "status", "--porcelain")
    assert (at.a / CONFIGURATION).is_file() == (line == "undo")


def test_a_clear_is_refused_without_a_yes_and_writes_nothing(world):
    # refs: AC-354
    at = installed(world)
    ok(world.tessr(at.a, "status"), "the engine started")
    before = git_state(world, at.a, at.remote)
    for told in (*(clear(world, at.a, typed) for typed in ("n\n", "\n", "acme\n", "")), world.tessr(at.a, "setup", "clear")):
        assert told.code == 1 and "error[E-CLEAR-CONFIRM]" in told.err, told.out + told.err
        assert next_line(re.sub(r"(?m)^ +", "", told.err)) == "tessr setup clear --plan", told.err
    for argv in (("--confirm", "acme"), ("--digest", "0" * 16)):
        refused(world.tessr(at.a, "setup", "clear", *argv, "--json"), "E-CLI-USAGE")
    status, data = engine_post(world, at.a, "POST", "/v1/clear", {"plan": False})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    assert not diff_state(before, git_state(world, at.a, at.remote)), "a refusal wrote"


def test_the_second_clone_is_cleared_by_the_same_command_once_it_pulled(world):
    # refs: AC-354
    at = installed(world)
    other = world.clone(at.remote, "other")
    for argv in (("setup", "converge"), ("setup", "hooks")):
        ok(world.tessr(other, *argv), " ".join(argv))
    cleared(world, at.a)
    held, marks = shared(world, at), oldrecords.marks(other)
    world.git(other, "pull", "-q", "--ff-only")
    told = ok(clear(world, other), "the clear of the other clone")
    assert "git commit" not in told.out, told.out
    assert not [hook for hook in HOOKS if (other / ".git/hooks" / hook).exists()]
    assert not world.remote_refs(other) and "refs/tessera/" not in world.git(other, "config", "--get-all", "remote.origin.fetch")
    assert shared(world, at) == held and oldrecords.marks(other) == marks


def test_what_a_person_changed_is_named_and_kept_byte_for_byte(world):
    # refs: AC-354
    at = installed(world)
    for name, mark in (("CLAUDE.md", "<!-- tessera:end"), (".gitattributes", "# tessera:end")):
        text = (at.a / name).read_text("utf-8")
        write_lf(at.a / name, text.replace(mark, f"*.png binary\n{mark}"))
    skill = at.a / ".claude/skills/tessera/SKILL.md"
    skill.write_bytes(skill.read_bytes()[:-1] + b"!")
    edited = {path: (at.a / path).read_bytes() for path in ("CLAUDE.md", ".gitattributes", ".claude/skills/tessera/SKILL.md")}
    world.git(at.a, "add", "-A")
    world.git(at.a, "commit", "-q", "--no-verify", "-m", "a person's edits")
    lines = ok(world.tessr(at.a, "setup", "clear", "--plan"), "the plan").out.splitlines()
    assert not [path for path in edited if not any(line.startswith("keep ") and path in line for line in lines)], lines
    ok(clear(world, at.a), "the clear")
    assert {path: (at.a / path).read_bytes() for path in edited} == edited


def test_an_uncommitted_edit_of_a_file_that_it_would_write_refuses_the_clear(world):
    # refs: AC-354
    at = installed(world)
    with open(at.a / "CLAUDE.md", "a", encoding="utf-8", newline="\n") as handle:
        handle.write("Not committed.\n")
    before = git_state(world, at.a, at.remote)
    told = clear(world, at.a)
    assert told.code == 1 and "error[E-REWRITE-DIRTY]" in told.err and "CLAUDE.md" in told.err, told.out + told.err
    after = git_state(world, at.a, at.remote)
    assert not [line for line in diff_state(before, after) if not line.startswith("runtime")]


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account enters and deletes from every folder")
@pytest.mark.parametrize("mode", [0o000, 0o500], ids=["closed", "read-only"])
def test_a_hooks_folder_that_refuses_stops_the_plan_and_the_run(world, mode):
    # refs: AC-354
    at = installed(world)
    folder = at.a / ".git/hooks"
    held = shared(world, at), world.git(at.a, "status", "--porcelain"), world.git(at.a, "config", "--list", "--local")
    folder.chmod(mode)
    try:
        for told in (world.tessr(at.a, "setup", "clear", "--plan"), clear(world, at.a)):
            assert told.code == 1 and "error[E-CONVERGE-PATH]" in told.err and ".git/hooks" in told.err, told.out + told.err
    finally:
        folder.chmod(0o755)
    assert held == (shared(world, at), world.git(at.a, "status", "--porcelain"), world.git(at.a, "config", "--list", "--local"))
    assert all((folder / hook).is_file() for hook in HOOKS)


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account deletes from every folder")
def test_a_runtime_folder_that_cannot_be_deleted_is_named_and_the_clear_stands(world):
    # refs: AC-354
    at = installed(world)
    kept = at.a / ".git/tessera/kept"
    kept.mkdir()
    write_lf(kept / "note", "Of the account.\n")
    kept.chmod(0o500)
    try:
        told = ok(clear(world, at.a), "the clear")
    finally:
        kept.chmod(0o755)
    lines = told.err.splitlines()
    [at_line] = [n for n, line in enumerate(lines) if line.startswith("tessr: notice[clear]: ")]
    assert ".git/tessera" in lines[at_line] and " could not be deleted: " in lines[at_line], told.err
    assert lines[at_line + 1] == "  next: once this account can delete it, delete what is left: tessr setup clear --plan"
    assert told.out.splitlines()[-1].startswith('next: git commit -m "Clear Tessera" -- '), told.out


def answers(world, repo: Path) -> dict:
    """What each command that reads says, the commits it read aside."""
    return {argv: [line for line in world.tessr(repo, *argv).out.splitlines()
                   if not line.startswith(("stamp: ", "configuration: "))]
            for argv in (("status",), ("status", "adr"), ("status", "lexicon"), ("check", "--tree", "default"))}


@EVERY
@pytest.mark.parametrize("landed", [False, True], ids=["before-its-commit", "after-its-commit"])
def test_a_clear_is_undone_by_the_line_it_prints_and_by_a_revert(world, local, landed):
    # refs: AC-450, AC-354
    at = installed(world, local)
    before = answers(world, at.a)
    told = ok(clear(world, at.a), "the clear")
    if landed:
        shell(world, at.a, next_line(told.out))
        world.git(at.a, "revert", "--no-edit", "HEAD")
        if not local:
            world.git(at.a, "push", "-q", "origin", "main")
        ok(world.tessr(at.a, "setup", "hooks"), "the hooks")
    else:
        [undo] = [line for line in told.out.splitlines() if line.startswith(MISTAKE)]
        shell(world, at.a, undo.removeprefix(MISTAKE))
    assert not world.git(at.a, "status", "--porcelain")
    assert answers(world, at.a) == before
    assert ok(world.tessr(at.a, "mint", "plan", "Four", "--json"), "mint").json()["id"] == "PLN-4"


def test_a_clone_that_saw_a_lost_number_still_refuses_to_give_it_after_a_clear(world):
    # refs: AC-354, AC-130
    """The remote went back to PLN-2; `a` alone saw PLN-3. The clear keeps that mark, and the same key declared again stops."""
    at = installed(world)
    plan = oldrecords.ALLOC + "plan"
    world.git(at.remote, "update-ref", plan, world.git(at.remote, "rev-parse", f"{plan}^"))
    if int(world.ledger_file(at.remote, plan, "counter")) >= 3:
        world.git(at.remote, "update-ref", plan, world.git(at.remote, "rev-list", "--max-parents=0", plan))
    cleared(world, at.a)
    world.git(at.a, "revert", "--no-edit", "HEAD")
    world.git(at.a, "push", "-q", "origin", "main")
    assert refused(world.tessr(at.a, "mint", "plan", "Four", "--json"), "E-ALLOC-REGRESSION")["location"] == plan
