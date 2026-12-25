"""The source of the package and its table of git commands (ADR-29.2.5, "The source"): one function starts git, the eight
object commands run in the object view and every other in the clone, and few callers ask whether a store holds an id."""

from __future__ import annotations

import ast
import contextlib
import os
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from support.catfile import commit_of, git_dir_of, log_this_process
from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.lacking import loose
from support.objectview import unguarded
from support.world import SRC, write_lf, deletable

from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git

PACKAGE = SRC / "tessr"
OBJECT_COMMANDS = {"blame", "cat-file", "diff-tree", "log", "ls-tree", "merge-base", "rev-list", "show"}
"""Held here, not read from the package: a command that leaves its table's list is found."""
STARTERS = {"Popen", "run", "call", "check_call", "check_output", "getoutput", "getstatusoutput", "create_subprocess_exec",
            "create_subprocess_shell", "system", "popen", "posix_spawn", "posix_spawnp", "startfile"}
"""The functions of `subprocess`, `asyncio` and `os` that start a process; so do those of `os` named `exec*` and
`spawn*`."""
STARTS = {("foundation/gitio.py", "popen"): "the one function that starts git",
          ("foundation/gitio.py", "asked"): "`git --exec-path`, which finds git's own program",
          ("foundation/ownercheck.py", "_ended"): "root's git asked whether it checks who owns a clone",
          ("doors/client.py", "_start"): "the engine, a Python process",
          ("foundation/environment.py", "in_utf8"): "this command again, a Python process"}
HOLDS = {"citations/uncommitted.py": "the commit of uncommitted text: the trees that it need not write",
         "foundation/gitio.py": "the converted blobs, an id that the user gave, and each id that git names in a failure",
         "recovery/clear.py": "a plan, after its fetch, for each commit that the remote listed",
         "recovery/purge.py": "a plan, after its fetch, for each commit that the remote listed",
         "recovery/reset.py": "a plan and its mark, for a head that the clone may have pruned",
         "engine/service.py": "a sync, after its fetch, for each commit that the remote listed",
         "registries/held_head.py": "the Ledger heads that git may have thrown away since a run found them",
         "registries/allocator.py": "the reads of the High-water mark and of a floor",
         "registries/ledger.py": "the reads of the clear's witness",
         "citations/horizon.py": "the read of a Horizon, for a commit that a shallow clone may not have",
         "registries/trees.py": "the read of a Horizon, for a commit that a shallow clone may not have",
         "registries/converge.py": "the read of a Horizon, for a commit that a shallow clone may not have",
         "registries/mapped.py": "the reads of a floor and of the clear's witness, for a Ledger that was deleted",
         "registries/history.py": "the Derived index, for the tip of an earlier record",
         "citations/released.py": "a released Entry's last text, which may never have been committed"}
"""Each module that may ask whether a store holds an id, and what for: the seven kinds of caller of ADR-29.2.5."""


def functions() -> Iterator[tuple[str, str, ast.Call]]:
    """Every call in the package: the file it is in, the innermost function that holds it, and the call."""
    def walked(node: ast.AST, file: str, inside: str) -> Iterator[tuple[str, str, ast.Call]]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Call):
                yield file, inside, child
            named = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            yield from walked(child, file, child.name if named else inside)

    for path in sorted(PACKAGE.rglob("*.py")):
        yield from walked(ast.parse(path.read_text("utf-8")), path.relative_to(PACKAGE).as_posix(), "")


def imported(path: Path) -> set[str]:
    """What the file imports by name from `subprocess`, `os` or `asyncio`."""
    return {alias.asname or alias.name for node in ast.walk(ast.parse(path.read_text("utf-8")))
            if isinstance(node, ast.ImportFrom) and node.module in ("subprocess", "os", "asyncio") for alias in node.names}


def starts(call: ast.Call, names: set[str]) -> bool:
    """Whether `call` starts a process: `subprocess.run`, `os.execv`, or such a function imported by its name."""
    called = call.func
    if isinstance(called, ast.Attribute) and isinstance(called.value, ast.Name):
        if called.value.id not in ("subprocess", "os", "asyncio", "_subprocess"):
            return False
        return called.attr in STARTERS or called.value.id == "os" and called.attr.startswith(("exec", "spawn"))
    return isinstance(called, ast.Name) and called.id in names & STARTERS


def test_one_function_starts_git():
    # refs: AC-639
    names = {path.relative_to(PACKAGE).as_posix(): imported(path) for path in PACKAGE.rglob("*.py")}
    found = {(file, inside) for file, inside, call in functions() if starts(call, names[file])}
    assert ("foundation/gitio.py", "popen") in found, found
    assert found - set(STARTS) == set(), "a process started elsewhere: through `Git.popen` if it is git's"


def test_the_callers_that_ask_whether_a_store_holds_an_id_are_the_listed_ones():
    # refs: AC-638
    found: dict[str, set[str]] = {}
    for file, inside, call in functions():
        if isinstance(call.func, ast.Attribute) and call.func.attr in ("has_commit", "stored"):
            found.setdefault(file, set()).add(inside)
    assert found, "no function of the git door asks it any more: this test names them"
    assert {file: inside for file, inside in found.items() if file not in HOLDS} == {}


def test_each_command_of_the_table_runs_where_it_must(world, monkeypatch):
    # refs: AC-639
    """Each command that the table names is asked of the git door with `-h`: one of the eight starts in the object view,
    any other in the clone, whose environment hides the replace refs and leaves the commit-graph unread."""
    repo, _ = commit_of(world, {b"a": b"one\n"})
    log = log_this_process(world, monkeypatch, world.root / "log")
    git = Git(repo)
    names = set(gitio.SUBCOMMANDS) - {"--version"}
    assert OBJECT_COMMANDS <= names, sorted(OBJECT_COMMANDS - names)
    bad = []
    for name in sorted(names):
        git.run("rev-parse", "HEAD")
        log.clear()
        with contextlib.suppress(TesseraError):  # `-h` exits 129 with an older git, a failure in the view
            git.run(name, "-h", *((gitio.Repository("origin"),) if name in gitio.REPOSITORY_SUBCOMMANDS else ()))
        calls = [call for call in log.calls(os.getpid()) if name in call["argv"]]
        assert calls, f"git {name} was not started"
        for call in calls:  # one that fails is never asked again elsewhere
            viewed = "/tessera/view/" in git_dir_of(call).as_posix()
            if viewed is not (name in OBJECT_COMMANDS):
                bad.append(f"git {name} runs in {'the view' if viewed else 'the clone'}")
            if not viewed and (lacks := unguarded(call["env"])):
                bad.append(f"git {name} runs in the clone without {lacks}")
    assert bad == []


def test_no_object_command_ran_in_a_clone_that_holds_every_object(world, monkeypatch):
    # refs: AC-639 AC-638
    """Asked of a blob, of a path that no tree holds, of the parent of the first commit: nothing is fetched."""
    repo = world.repo("held")
    (repo / "d").mkdir()
    write_lf(repo / "a", "one\n")
    write_lf(repo / "d/e", "two\n")
    commit = world.commit_all(repo, "one")
    log = log_this_process(world, monkeypatch, world.root / "log")
    git = Git(repo)
    asked = [f"{commit}:a", f"{commit}:b", f"{commit}:a/b", f"{commit}:d/x/y", f"{commit}^", f"{commit}~1", f"{commit}:d/x\ny"]
    found = gitio.serve(lambda: git.objects(asked))
    assert [item is None for item in found] == [False, True, True, True, True, True, True]
    commands = [call for call in log.calls(os.getpid()) if OBJECT_COMMANDS & set(call["argv"])]
    assert commands, "no object command was started"
    assert [call["argv"] for call in commands if "/tessera/view/" not in git_dir_of(call).as_posix()] == []


@pytest.mark.parametrize("name", ["shortlog", "archive", "rev-list-x"])
def test_a_command_that_the_table_does_not_name_is_refused(world, name):
    # refs: AC-639
    repo, commit = commit_of(world, {b"a": b"one\n"})
    with pytest.raises(TesseraError) as refused:
        Git(repo).run(name, commit)
    assert refused.value.diagnostics[0].code == "E-ENGINE-INTERNAL"


@pytest.mark.parametrize("command", [("ls-tree", "-r", "{commit}"), ("diff-tree", "-r", "{parent}", "{commit}"),
                                     ("blame", "-p", "{commit}", "--", "docs/plan.md")], ids=lambda command: command[0])
@pytest.mark.parametrize("clone", ["partial", "whole"])
def test_a_commit_whose_tree_is_lacking_answers_once_it_is_fetched_or_is_refused_by_the_tree_s_id(
        world, monkeypatch, clone, command):
    # refs: AC-638
    """Git says only `not a tree object`, or names the commit, which is there."""
    source = hiding_fixture(world)
    commit, tree, parent = (world.git(source, "rev-parse", name) for name in ("HEAD~3", "HEAD~3^{tree}", "HEAD~4"))
    argv = [word.format(commit=commit, parent=parent) for word in command]
    wanted = world.git(source, *argv)
    if clone == "partial":
        repo = partial_clone(world, source, "lossy", "tree:0")
    else:
        repo = whole_clone(world, source, "lossy")
        deletable(loose(world, repo / ".git")[tree]).unlink()
    world.sandbox_this_process(monkeypatch)
    git = Git(repo)
    if clone == "partial":
        assert wanted and gitio.serve(lambda: git.check(*argv).text.strip()) == wanted
    else:
        with pytest.raises(TesseraError) as refused:
            gitio.serve(lambda: git.check(*argv))
        said = refused.value.diagnostics[0]
        assert said.code == "E-GIT" and re.findall("[0-9a-f]{40}", said.found)[:1] == [tree], said
