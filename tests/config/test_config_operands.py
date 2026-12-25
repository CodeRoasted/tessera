"""AC-561 (ADR-29.2.4): a configured remote name reaches git only once checked, and each remote command marks the end of
its options.

The fixture is a bare remote `origin` holding a repository in remote mode with a directory Registry `doc`, prefix `DOC`,
and a clone of it whose Ledgers are fetched, its engine stopped. Every `tessr` run below goes through the recording `git`
(`support.recording_git`), so its engine, which it starts, does too. Each value is committed as `[allocator] remote` on
the clone's branch. Every value is inert: `--tessr-test-option` is no option git has."""

from __future__ import annotations

import json
import re
from pathlib import Path

from support.recording_git import holding, marked, recorded, recording, remote_commands
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "operands"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"
"""
FILES = {"docs/doc/DOC-1.md": "# DOC-1 — Notes\n\nA note.\n"}
AT_KEY = ".tessera/registries.toml#allocator.remote"
REFUSED_MESSAGE = ("the configuration names a remote whose name Tessera does not give git: it begins with - or is no "
                   "valid ref component")
REFUSED_NEXT = 'set allocator.remote to the name of one of this clone\'s remotes, or to "" for Local mode, and land it'
TEST_OPTION = "--tessr-test-option"
THREE = (("check",), ("system", "fetch"), ("system", "pre-commit"))
"""The three runs of each case."""
JSON = {("check",): ("--json",), ("system", "fetch"): ("--json",), ("mint", "doc", "Next step"): ("--json",),
        ("sync", "--plan"): ("--json",)}
"""The runs answered as JSON: the commit hook takes no `--json`, and answers in its own lines."""


def fetched_clone(world) -> tuple[Path, Path]:
    """The fixture: the remote and a clone whose Ledgers are fetched, its engine stopped."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    clone = world.clone(remote, "clone")
    world.clones.append(clone)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert world.git(clone, "for-each-ref", "refs/tessera/fetched/"), "the clone fetched no ledger"
    stop(world, clone)
    return remote, clone


def stop(world, clone: Path) -> None:
    stopped = world.tessr(clone, "system", "engine", "stop")
    assert stopped.code == 0, stopped.out + stopped.err


def committed_remote(world, clone: Path, value: str) -> None:
    """`[allocator] remote` set to `value` in the clone's configuration and committed on its branch, hooks skipped."""
    path = clone / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    assert text.count('remote = "origin"') == 1, text
    write_lf(path, text.replace('remote = "origin"', f"remote = {json.dumps(value)}"))
    world.git(clone, "commit", "-q", "--no-verify", "-am", f"remote {value!r}")


def runs(world, clone: Path, name: str, argvs=THREE) -> tuple[dict, Path]:
    """Each of `argvs` run through a fresh recording `git`, as JSON where it answers so (`JSON`), the engine stopped
    before and after, so that the engine each run uses is one the recording `git` starts: the results by argv, and the
    record."""
    env, log = recording(world, name)
    stop(world, clone)
    results = {argv: world.tessr(clone, *argv, *JSON.get(argv, ()), env=env) for argv in argvs}
    stop(world, clone)
    return results, log


def errors_of(result) -> list[dict]:
    """Every error a refused `--json` run answers: its `error`, one or a list, or `check`'s `errors`."""
    try:
        answer = json.loads(result.out)
    except ValueError:
        answer = None
    assert isinstance(answer, dict) and ("error" in answer or answer.get("errors")), \
        f"expected a refusal as JSON, found exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    found = answer.get("error", answer.get("errors"))
    return found if isinstance(found, list) else [found]


def next_lines(result) -> list[str]:
    """Every `next:` a run answers: each `"next"` of its JSON, at any depth, and each `next:` line it prints."""
    found = [line.strip() for line in (result.out + result.err).splitlines() if line.strip().startswith("next:")]

    def walk(node) -> None:
        if isinstance(node, dict):
            found.extend(str(value) for key, value in node.items() if key == "next")
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for text in (result.out, result.err):
        try:
            walk(json.loads(text))
        except ValueError:
            pass
    return found


CODES = {("check",): "E-CONFIG-SCHEMA", ("system", "fetch"): "E-CONFIG-SOURCE"}
"""The code each reading refuses the name with (ADR-29.2.4, refused at the key, once): `check` judges the tree's
configuration, `system fetch` locates the coordinate without judging one."""


def the_one_error(result, argv: tuple[str, ...]) -> dict:
    """The one error of a refused `--json` run, of the code its reading refuses with."""
    errors = errors_of(result)
    assert [error["code"] for error in errors] == [CODES[argv]], (argv, errors)
    return errors[0]


def refused_at_the_key(case: str, argv: tuple[str, ...], result, written: str) -> None:
    assert result.code == 1, (case, argv, result.out, result.err)
    error = the_one_error(result, argv)
    assert (error["location"], error["message"]) == (AT_KEY, REFUSED_MESSAGE), (case, argv, error)
    assert error["found"] == written, (case, argv, error["found"])
    assert error["next"] == REFUSED_NEXT, (case, argv, error["next"])


def refused_before_git(world, clone: Path, value: str, case: str, written: str | None = None) -> None:
    """`value` is refused, and its `found` is `written`: the value between quotes, by default."""
    committed_remote(world, clone, value)
    results, log = runs(world, clone, case)
    for argv in THREE[:2]:
        refused_at_the_key(case, argv, results[argv], written or f'"{value}"')
    echoed = [line for line in next_lines(results[THREE[2]]) if value in line]
    assert echoed == [], (case, "the commit hook's next: names the value", echoed)
    assert holding(log, value) == [], (case, holding(log, value))
    assert recorded(log), f"{case}: the recording git recorded nothing, so it proves nothing"


def test_ac561_a_name_that_begins_with_a_dash_is_refused_before_git(world):
    """`--tessr-test-option`, and `-x` after `git remote add -- -x` names origin's path in the clone: each refused once
    at `allocator.remote`, `E-CONFIG-SCHEMA` by `check` and `E-CONFIG-SOURCE` by `system fetch`, with one message, its
    `found` the value as a JSON string and its `next:` fixed; no argument list any of the three runs records holds the
    value."""
    remote, clone = fetched_clone(world)
    refused_before_git(world, clone, TEST_OPTION, "leading-option")
    world.git(clone, "checkout", "-q", "HEAD~1", "--", ".tessera/registries.toml")
    world.git(clone, "commit", "-q", "--no-verify", "-am", "back to origin")
    world.git(clone, "remote", "add", "--", "-x", str(remote))
    refused_before_git(world, clone, "-x", "configured-dash")


def test_ac561_a_name_git_cannot_write_as_a_ref_component_is_refused_before_git(world):
    """`or*gin`, `a b` and `a`, U+0007, `b`, each refused as a name that begins with `-` is, the last one's `found`
    written `"a\\x07b"`, as the table of UGD-20.1 writes a control character."""
    _, clone = fetched_clone(world)
    for number, (value, written) in enumerate((("or*gin", '"or*gin"'), ("a b", '"a b"'), ("a\x07b", r'"a\x07b"'))):
        refused_before_git(world, clone, value, f"ref-component-{number}", written)
        world.git(clone, "checkout", "-q", "HEAD~1", "--", ".tessera/registries.toml")
        world.git(clone, "commit", "-q", "--no-verify", "-am", "back to origin")


def test_ac561_the_commit_hook_refuses_the_name_on_a_branch_that_never_held_a_configuration(world):
    """On an orphan branch whose index holds only `notes.txt`, the configuration untracked in the working tree and
    naming `--tessr-test-option`: `system pre-commit` refuses `E-CONFIG-SOURCE` at `allocator.remote` with the one
    message and the fixed `next:`, no line of its answer holding the value, and records no argument holding it."""
    _, clone = fetched_clone(world)
    world.git(clone, "checkout", "-q", "--orphan", "side")
    world.git(clone, "rm", "-q", "-r", "--cached", ".")
    path = clone / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    assert text.count('remote = "origin"') == 1, text
    write_lf(path, text.replace('remote = "origin"', f"remote = {json.dumps(TEST_OPTION)}"))
    write_lf(clone / "notes.txt", "notes\n")
    world.git(clone, "add", "notes.txt")
    results, log = runs(world, clone, "orphan-hook", (("system", "pre-commit"),))
    result = results[("system", "pre-commit")]
    assert result.code == 1, (result.out, result.err)
    assert f"error[E-CONFIG-SOURCE]: {AT_KEY}: {REFUSED_MESSAGE};" in result.err, result.err
    assert f"next: {REFUSED_NEXT}" in result.err, result.err
    assert [line for line in (result.out + result.err).splitlines() if TEST_OPTION in line and
            not line.lstrip().startswith(("found", "tessr: error"))] == [], result.err
    assert holding(log, TEST_OPTION) == [], holding(log, TEST_OPTION)
    assert recorded(log), "the recording git recorded nothing, so it proves nothing"


def test_ac561_a_name_the_clone_does_not_have_is_refused_before_any_network(world):
    """`upstream`, which the clone does not configure: `check` refused `E-CONFIG-SCHEMA` and `system fetch`
    `E-CONFIG-SOURCE`, once each, with the rename as their `next:`, and none of the three runs records an `ls-remote`,
    a `fetch` or a `push`."""
    _, clone = fetched_clone(world)
    committed_remote(world, clone, "upstream")
    results, log = runs(world, clone, "unconfigured")
    for argv in THREE[:2]:
        result = results[argv]
        assert result.code == 1, (argv, result.out, result.err)
        error = the_one_error(result, argv)
        assert error["next"].endswith("git remote rename origin upstream"), (argv, error["next"])
    assert remote_commands(log) == [], remote_commands(log)
    assert recorded(log), "the recording git recorded nothing, so it proves nothing"


def test_ac561_each_remote_command_marks_the_end_of_its_options(world):
    """With `origin`: `system fetch`, `mint doc "Next step"` and `sync --plan` succeed, and every recorded `fetch`,
    `push` and `ls-remote` holds `--end-of-options` immediately before `origin`, no argument after it beginning with
    `-`; no argument of any git begins with `origin` but that operand (ADR-29.2.4: an object id instead)."""
    _, clone = fetched_clone(world)
    results, log = runs(world, clone, "marked", (("system", "fetch"), ("mint", "doc", "Next step"), ("sync", "--plan")))
    for argv, result in results.items():
        assert result.code == 0, (argv, result.out, result.err)
    commands = remote_commands(log)
    assert {command[0] for command in commands} >= {"fetch", "push"}, commands
    faults = [fault for fault in (marked(command, "origin") for command in commands) if fault is not None]
    assert faults == [], "\n".join(faults)
    begun = [argv for argv in recorded(log) if any(arg.startswith("origin") and arg != "origin" for arg in argv)]
    assert begun == [], f"an argument begins with the remote's name, not with an object id: {begun}"


def test_ac561_a_remote_the_clone_lists_and_cannot_name_is_skipped(world):
    """With `origin` committed and a second remote `-y` added by `git remote add -- -y`: `check` and `system
    pre-commit` answer as they do without it; no recorded argument holds `-y` but one that begins with `remote.` or
    `refs/`; the engine's log holds one line that says that a remote was skipped, and not its name, which a caller's
    variable can give (ADR-3.2.2)."""
    remote, clone = fetched_clone(world)
    argvs = (("check",), ("system", "pre-commit"))
    before, without = runs(world, clone, "without", argvs)
    world.git(clone, "remote", "add", "--", "-y", str(remote))
    log_file = clone / ".git/tessera/engine.log"
    said = "skipped a remote"
    lines_before = log_file.read_text("utf-8").count(said) if log_file.exists() else 0
    after, log = runs(world, clone, "with", argvs)
    for argv in argvs:
        assert (after[argv].code, after[argv].out, after[argv].err) == \
            (before[argv].code, before[argv].out, before[argv].err), (argv, before[argv], after[argv])
    incidental = {arg for argv in recorded(without) for arg in argv if "-y" in arg}
    stray = [argv for argv in recorded(log)
             if any("-y" in arg and arg not in incidental and not arg.startswith(("remote.", "refs/")) for arg in argv)]
    assert stray == [], stray
    log_lines = log_file.read_text("utf-8").splitlines()
    skipped = [line for line in log_lines if said in line]
    assert len(skipped) - lines_before == 1, skipped
    assert [line for line in log_lines if re.search(r"(?<![\w-])-y\b", line)] == [], "the log names the remote"
