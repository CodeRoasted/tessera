"""Where root's `tessr` goes and what it leaves alone (ADR-3.2.2, "Another account"): a clone whose path holds a `:` is
refused it, a hook outside the clone is somebody else's, and a folder of views that root left stops no user."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.accounts import PYTHON, ROOT, Accounts, lines, refused

HOOKS = ("pre-commit", "pre-merge-commit", "post-merge", "post-rewrite")

ANSWERED = """
import runpy, sys
import tessr.foundation.runtime as runtime
runtime.is_terminal = lambda stream: True
sys.argv[0] = "tessr"
runpy.run_module("tessr", run_name="__main__", alter_sys=True)
"""
"""`tessr <argv>` that believes its streams are a terminal, so that a question is asked and its input answers it."""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


# -- a `:` in the path -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("where", ["root's clone", "the user's clone", "a linked worktree of the user's"])
def test_root_is_refused_a_clone_whose_path_holds_a_colon(two, where):
    # refs: AC-663
    """Root's `safe.directory` names every folder of the user's, so nothing but the `:` is in the way."""
    uid = ROOT if where == "root's clone" else two.user
    made = two.clone(uid)
    clone = made.with_name("held: here") / "clone"
    two.ok(uid, "mkdir", str(clone.parent))
    two.ok(uid, "mv", str(made), str(clone))
    tree, folders = clone, [clone]
    if where == "a linked worktree of the user's":
        tree = made.with_name("linked")
        two.ok(uid, two.git_program, "worktree", "add", "-q", str(tree), "HEAD", "--detach", cwd=clone)
        folders += [tree]
    if uid != ROOT:
        two.trusts(*folders)
    before = [two.tree(folder) for folder in folders]
    said = two.tessr(ROOT, tree, "check")
    following = 'move the clone to a path that holds no ":", then run the command again' if uid == ROOT else f"run it as {uid}"
    refused(said, found=str(clone), following=following)
    assert two.engines() == [], "root's command started an engine"
    assert [two.tree(folder) for folder in folders] == before, "root's command made or changed a file"
    if uid != ROOT:
        own = two.tessr(uid, tree, "check")
        assert "E-ENGINE" not in own.err.decode() and own.code == (1 if tree == clone else 0), f"the user is answered there: {own}"


# -- hooks ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("holds", ["no hook", "a link in the place of each"])
def test_root_makes_reads_and_changes_no_hook_outside_the_clone(two, holds):
    # refs: AC-663
    """Each link leads to a named pipe: a command that read it would never end."""
    clone, outside, beyond = two.clone(ROOT), two.root / "hooks", two.root / "beyond"
    two.as_root("mkdir", str(outside), str(beyond))
    if holds != "no hook":
        for hook in HOOKS:
            two.as_root("sh", "-c", 'mkfifo "$1" && ln -s "$1" "$2"', "sh", str(beyond / hook), str(outside / hook))
    two.ok(ROOT, two.git_program, "config", "core.hooksPath", str(outside), cwd=clone)
    before = two.tree(outside), two.tree(beyond)
    said = two.tessr(ROOT, clone, "setup", "hooks", "--json", seconds=60)
    assert said.code == 0, said
    found = json.loads(said.out)
    assert sorted(found["foreign"]) == sorted(str(outside / hook) for hook in HOOKS) and found["hooks"] == [], found
    assert (two.tree(outside), two.tree(beyond)) == before, "root's tessr setup hooks changed the folder outside"
    plan = two.tessr(ROOT, clone, "setup", "clear", "--plan", seconds=60)
    assert plan.code == 0 and str(outside) not in plan.out.decode(), plan
    cleared = two.run(ROOT, PYTHON, "-X", f"accounts={two.root}", "-c", ANSWERED, "setup", "clear", cwd=clone, stdin=b"y\n", seconds=60)
    assert cleared.code == 0 and not (clone / ".tessera").exists(), cleared
    assert (two.tree(outside), two.tree(beyond)) == before, "root's tessr setup clear changed the folder outside"


def test_root_writes_the_hooks_of_a_folder_of_the_clone(two):
    # refs: AC-663
    clone = two.clone(ROOT)
    two.ok(ROOT, two.git_program, "config", "core.hooksPath", ".husky", cwd=clone)
    said = two.tessr(ROOT, clone, "setup", "hooks", "--json")
    assert said.code == 0 and "foreign" not in json.loads(said.out), said
    assert sorted(two.tree(clone / ".husky")) == sorted(HOOKS), said


# -- the views that root's engine left -----------------------------------------------------------------------------------

def views_left(two) -> tuple[Path, Path]:
    """A clone of the user's, in which root's engine left a folder of views, and nothing else that the user may not write;
    and the user's `git` that writes where it starts, and with what, in `gits`."""
    clone = two.clone(two.user)
    runtime, views = clone / ".git/tessera", clone / ".git/tessera/view"
    two.trusts_with_remote(clone)
    said = two.tessr(ROOT, clone, "check")
    assert said.code == 1 and b"DEC-999" in said.err, f"the premise: root is served: {said}"
    two.serving(clone)
    two.kill_engines()
    two.as_root("sh", "-c", 'chown -R "$1" "$2" && chown -R 0:0 "$3"', "sh", f"{two.user}:{two.user}", str(runtime), str(views))
    assert [entry for entry, (_, owner, *_) in two.tree(views).items() if owner == ROOT], "the premise: root's engine left a view"
    return clone, runtime


@pytest.mark.parametrize("name", [".view.1", ".view.2"])
def test_a_folder_of_views_that_root_left_stops_no_user(two, name):
    # refs: AC-663
    """The user cannot delete the folder, so their engine puts it aside, under the first number that no file has."""
    clone, runtime = views_left(two)
    if name == ".view.2":
        two.write(two.user, runtime / ".view.1", "The user's own.\n")
    log = two.open_log("gits")
    path = two.program("told/git", f'echo "$PWD ${{GIT_DIR:-}} $*" | tr "\\n" " " >> "{log}"; echo >> "{log}"\n'
                                   f'exec "{two.git_program}" "$@"\n').parent
    said = two.tessr(two.user, clone, "check", env=two.environment(two.user, PATH=f"{path}:{two.path}"))
    assert said.code == 1 and b"DEC-999" in said.err, f"the user's own answer: {said}"
    two.serving(clone)
    two.kill_engines()
    found = two.tree(runtime)
    assert found[name][1] == ROOT and any(entry.startswith(f"{name}/") for entry in found), f"{name} holds root's: {sorted(found)}"
    assert found["view"][1] == two.user, "the user's own views"
    calls = lines(log)
    assert calls and not [call for call in calls if "/.view." in call], f"a git runs in it: {calls}"


def test_the_next_engine_of_root_s_deletes_the_views_put_aside(two):
    # refs: AC-663
    clone, runtime = views_left(two)
    assert two.tessr(two.user, clone, "check").code == 1
    two.serving(clone)
    two.kill_engines()
    assert ".view.1" in two.tree(runtime), "the premise: the user's engine put root's views aside"
    assert two.tessr(ROOT, clone, "check").code == 1
    two.serving(clone)
    two.kill_engines()
    left = sorted(entry for entry in two.tree(runtime) if entry.startswith(".view.") and "/" not in entry)
    assert not left, f"the views put aside are still there: {left}"


def test_no_line_gives_root_the_setting_that_trusts_a_clone():
    # refs: AC-663
    """Where a clone was put in the place of root's, such a line would have root trust it. The account tests hold each
    refusal of root to it (`told_the_owner`); this one reads every text of the code that a message can be made of."""
    import ast

    from support.world import SRC

    found = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and "safe.directory" in node.value:
                if "git config" in node.value or "--add" in node.value:
                    found.append(f"{path.name}:{node.lineno}: {node.value}")
    assert not found, "\n".join(found)
