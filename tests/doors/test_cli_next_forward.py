"""A line a command prints for its reader to run moves that reader forward (AC-39, ADR-26.2.24.2, RUL-167.2): pasted in
a shell it runs, and the lines followed one after the other reach what was asked, never a line already run.

Each case types a command in a clone of a remote of its own (`project`), whose `main` declares one Registry, `decisions`
(DEC-1, bound), and no Global registry unless the case adds one. A test holds the property its record decides, never a
wording: where a record gives the words, the test says which."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from support.paste import grammar_defects, printed_nexts
from support.routes import command_lines, run_route
from support.view import ok
from support.world import Result, World, run_bounded, write_lf

DECISIONS = """\
schema = 15

[project]
name = "forward"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/dec"
"""
LEXICON = """
[global]
key = "lexicon"
prefix = "TERM"
title = "Lexicon"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
DOCS = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nThe cache is written first.\n"}
TASKS = """
[registries.tasks]
prefix = "TSK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""
REACHED_DOCS = {
    "docs/dec/DEC-1.md": "# DEC-1 — One\n\n## 1. First\n\nThe Ledger body.\n\n## 2. Second\n\nMore.\n",
    "docs/dec/DEC-2.md": "# DEC-2 — Two\n\nIt follows DEC-1.\n",
    "docs/dec/DEC-3.md": "# DEC-3 — Three\n\nOld.\n",
    "docs/tasks.md": "# Tasks\n\n## TSK-1 — Do it\n\nSee DEC-1.\n",
    "docs/lexicon.md": "| Name | Aliases | Meaning |\n|---|---|---|\n| Ledger | | The list. |\n"
                       "| Read Model | RM | A view. |\n"}
"""The project the reachable lines are run in: DEC-3 is retired, and every other row and document bound."""
STEPS = 6
"""The most `next:` lines a route may take: twice the longest a record writes (declare, land, run again)."""


def project(world: World, registries: str = DECISIONS, docs: dict[str, str] = DOCS, name: str = "a") -> Path:
    clone = world.clone(world.seeded_remote(registries, docs), name)
    ok(world.tessr(clone, "setup", "converge"), "converge")
    return clone


def reached(world: World) -> Path:
    """A clone of a project of three registries at rest, its remote inside its own `.git`, copied from one template."""
    def build(builder: World, name: str) -> Path:
        remote = builder.seeded_remote(DECISIONS + TASKS + LEXICON, REACHED_DOCS)
        clone = builder.clone(remote, name)
        ok(builder.tessr(clone, "setup", "converge"), "converge")
        ok(builder.tessr(clone, "retire", "DEC-3", "--reason", "old", "--force", "--now"), "retire")
        remote.rename(clone / ".git/origin.git")
        return clone

    clone = world.from_template("reached", "next-forward", build)
    world.git(clone, "remote", "set-url", "origin", str(clone / ".git/origin.git"))
    world.git(clone, "fetch", "-q", "origin")
    return clone


def shell(world: World, repo: Path, line: str) -> subprocess.CompletedProcess:
    """`line` run as a reader pastes it, this build's `tessr` first on the PATH."""
    return run_bounded(["sh", "-c", line], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")


def said(result: Result) -> str:
    """What a command printed on both streams, its line breaks read as spaces."""
    return " ".join((result.out + result.err).split())


def followed(world: World, repo: Path, typed: str) -> list[str]:
    """`typed` run, then the `next:` of its refusal as printed, then `typed` again, until it passes: the lines run, in
    order. A refused step's own `next:` is followed in its place. Fails on a refusal that prints no `next:`, on a line
    that names no command or a value to choose, and on a line already run: that route returns to where it was."""
    ran: list[str] = []
    asked = typed
    for _ in range(STEPS):
        answer = shell(world, repo, asked)
        if answer.returncode == 0:
            if asked == typed:
                return ran
            asked = typed
            continue
        lines = printed_nexts(answer.stderr)
        assert lines, f"{asked}: refused with no next: after {ran}\n{answer.stderr}"
        line = lines[0]
        assert line not in ran, f"{typed}: the route returns to a line already run, {line!r}, after {ran}"
        ran.append(line)
        commands = command_lines(line)
        assert commands, f"{asked}: a next: that names no command, {line!r}, after {ran}"
        assert "<" not in commands[0], f"{typed}: the route leaves its reader a value to choose, {line!r}, after {ran}"
        if typed in line and run_route(line, lambda command: shell(world, repo, command)).returncode == 0:
            return ran
        asked = typed if typed in line else commands[0]
    raise AssertionError(f"{typed}: not reached in {STEPS} steps: {ran}")


def test_a_restore_drafted_on_a_branch_prints_a_commit_its_reader_can_run(world):
    # refs: AC-39, AC-445, ADR-26.2.24.7
    """The line AC-445 quotes, in the words row 20 of ADR-26.2.24.7's table rules: a landing in words is a clause of its
    own. Each command line of it runs, and the line of the Moves file is committed."""
    clone = project(world)
    ok(world.tessr(clone, "retire", "DEC-1", "--reason", "gone", "--force", "--now"), "retire")
    world.git(clone, "switch", "-q", "-c", "work")
    restored = world.tessr(clone, "ledger", "restore", "DEC-1")
    ok(restored, "restore")
    line = [text for text in (restored.out + restored.err).splitlines() if text.startswith("next: ")][-1]
    line = line.removeprefix("next: ")
    ran = run_route(line, lambda command: shell(world, clone, command))
    assert ran.returncode == 0, f"{line}\n{ran.stderr}"
    assert grammar_defects(line, None) == [], line
    assert line == ('git add .tessera/moves && git commit -m "Restore DEC-1"; '
                    "land that commit on main (merge or pull request)"), line
    assert world.git(clone, "show", "--format=", "--name-only", "HEAD") == ".tessera/moves", line


def test_the_catalogue_does_not_refuse_the_root_a_declaration_accepts(world):
    # refs: ADR-26.2.19
    """`tessr setup declare .` is accepted, and `E-DECLARE-PATH` is no longer raised for the root (RUL-182.1), so
    `tessr explain E-DECLARE-PATH` does not list the root among the paths refused."""
    clone = project(world)
    ok(world.tessr(clone, "setup", "declare", ".", "--key", "root", "--prefix", "RT", "--plan"), "declare the root")
    explained = world.tessr(clone, "explain", "E-DECLARE-PATH")
    ok(explained, "explain")
    assert "the root of the working tree" not in said(explained), explained.out


def test_find_is_served_from_the_folder_above_its_clone(world):
    # refs: AC-553, ADR-37.2.3
    """`find` is a read, served at the folder above as `brief` is: the clone's answer, naming the clone."""
    above = world.root / "ws"
    above.mkdir()
    clone = project(world, name="ws/widget")
    ok(world.tessr(clone, "find", "decisions", "cache"), "find in the clone")
    found = world.tessr(above, "find", "decisions", "cache", "--json")
    assert found.code == 0, found.out + found.err
    assert found.json()["clone"] == "widget" and found.json()["hits"], found.out


def test_every_list_line_of_a_brief_of_a_name_of_two_words_runs(world):
    # refs: ADR-26.2.24.2, AC-199
    """UGD-20.1: a command in a message runs as written, a declared name between double quotes."""
    docs = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nThe Read Model is here.\n",
            "docs/lexicon.md": "| Name | Aliases | Meaning |\n|---|---|---|\n| Read Model | | A view. |\n"}
    clone = project(world, DECISIONS + LEXICON, docs)
    briefed = world.tessr(clone, "brief", "Read Model", "--short")
    ok(briefed, "brief")
    lists = [line.removeprefix("list: ") for line in briefed.out.splitlines() if line.startswith("list: ")]
    assert lists, f"the brief prints no list: line to run:\n{briefed.out}"
    refused = [(line, ran.stderr) for line in lists for ran in [shell(world, clone, line)] if ran.returncode != 0]
    assert refused == [], refused


def test_a_mint_with_an_unknown_key_leaves_its_reader_a_route_that_ends(world):
    # refs: AC-417, ADR-26.2.24.2
    """The `next:` AC-417 gives, the declaration of a Global registry, runs; the same command typed again is not sent
    to it a second time, where `E-DECLARE-TAKEN` refuses it."""
    clone = project(world)
    first = world.tessr(clone, "mint", "adr", "Use queues")
    assert first.code == 1 and "E-MINT-REGISTRY" in first.err, first.err
    (line,) = printed_nexts(first.err)
    ran = run_route(line, lambda command: shell(world, clone, command))
    assert ran.returncode == 0, f"{line}\n{ran.stderr}"
    again = world.tessr(clone, "mint", "adr", "Use queues")
    assert line not in printed_nexts(again.err), f"the same line again, already run: {line}\n{again.err}"


def test_a_name_minted_before_its_global_registry_lands_is_bound_by_following_the_next_lines(world):
    # refs: AC-414, ADR-32.2.11
    """The working tree declares the Global registry's key and the default branch does not: the refusal says so, and its
    `next:` lines land the declaration and bind the name."""
    clone = project(world)
    ok(world.tessr(clone, "setup", "declare", "docs/terms.md", "--global"), "declare")
    refused = world.tessr(clone, "mint", "lexicon", "Door")
    assert refused.code == 1, refused.out
    assert "lexicon is declared in your working tree and not yet on origin/main" in said(refused), refused.err
    followed(world, clone, 'tessr mint lexicon "Door"')
    ok(world.tessr(clone, "brief", "Door"), "the name bound")


@pytest.mark.parametrize("operand", ["docs/specs", "docs/specs/a.md"])
def test_a_folder_adopted_before_its_declaration_lands_is_not_declared_again(world, operand):
    # refs: AC-414, ADR-32.2.11
    """The working tree declares the folder with the prefix `SPEC`: no `next:`, for the folder or a file of it,
    proposes another declaration, and the lines followed reach the adoption's plan."""
    clone = project(world)
    (clone / "docs/specs").mkdir()
    write_lf(clone / "docs/specs/a.md", "# A spec\n\nBody.\n")
    ok(world.tessr(clone, "setup", "declare", "docs/specs", "--prefix", "SPEC"), "declare")
    refused = world.tessr(clone, "adopt", operand, "--plan")
    assert refused.code == 1, refused.out
    assert "tessr setup declare" not in refused.err, refused.err
    followed(world, clone, f"tessr adopt {operand} --plan")


def test_a_title_of_two_words_left_unquoted_is_answered_with_the_command_quoted(world):
    # refs: ADR-26.2.24.7
    """For a refused command, the command corrected, as it was typed: the `next:` is the mint with its title as one
    operand, and it grants the number. AC-268 lists no `mint` with a word too many, so its `--help` is not owed here."""
    clone = project(world)
    refused = world.tessr(clone, "mint", "decisions", "two", "words")
    assert refused.code == 1 and "E-CLI-USAGE" in refused.err, refused.err
    (line,) = printed_nexts(refused.err)
    assert command_lines(line) == ['tessr mint decisions "two words"'], refused.err
    ran = shell(world, clone, command_lines(line)[0])
    assert ran.returncode == 0, ran.stderr


@pytest.mark.parametrize("typed", ["tessr check", "tessr brief DEC-1", "tessr status"])
def test_a_branch_older_than_the_configuration_is_sent_to_merge_the_default_branch(world, typed):
    # refs: AC-39, AC-421, ADR-26.2.24.2
    """`main` holds the configuration and the checked-out branch, forked before it landed, does not: the `next:` is the
    merge AC-421 gives the commit hook there, never a declaration, and the command then passes."""
    clone = project(world)
    world.git(clone, "switch", "-q", "--orphan", "old")
    world.git(clone, "checkout", "main", "--", "docs")
    world.git(clone, "commit", "-q", "-m", "before Tessera")
    world.git(clone, "switch", "-q", "main")
    world.git(clone, "merge", "-q", "--allow-unrelated-histories", "--no-edit", "old")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "switch", "-q", "old")
    ran = followed(world, clone, typed)
    assert [command for line in ran for command in command_lines(line)] == ["git merge origin/main"], ran


def test_an_adoption_on_a_branch_behind_a_relocation_is_sent_to_merge_the_default_branch(world):
    # refs: AC-39, ADR-26.2.24.2
    """`main` moved the storage of `decisions` and the branch changed no configuration: it has no commit to land, so the
    `next:` lines end, by the merge `tessr check` names for a branch behind a relocation (`E-CHECK-RELOCATE`)."""
    clone = project(world)
    world.git(clone, "branch", "behind")
    ok(world.tessr(clone, "registry", "move", "decisions", "--path", "docs/adr"), "move")
    world.git(clone, "add", "-A")
    world.git(clone, "commit", "-q", "-m", "relocate")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "switch", "-q", "behind")
    write_lf(clone / "docs/dec/n.md", "# New\n\nBody.\n")
    refused = world.tessr(clone, "adopt", "docs/dec/n.md", "--plan")
    assert refused.code == 1 and "E-ADOPT-CONFIG" in refused.err, refused.err
    (line,) = printed_nexts(refused.err)
    assert "git merge origin/main" in command_lines(line), line
    assert shell(world, clone, "git merge origin/main").returncode == 0, "the merge"
    ok(world.tessr(clone, "check"), "check, the branch merged")


def test_the_retirement_named_for_a_registry_removed_runs_on_a_branch_that_declares_it(world):
    # refs: AC-39, ADR-26.2.24.2
    """The Global registry's removal landed while its Entries are active. `E-CONVERGE-REMOVED` names a retirement to run
    "on a branch that still declares it": a command a line names runs where the line says to run it."""
    clone = project(world, DECISIONS + LEXICON, {**DOCS, "docs/lexicon.md": REACHED_DOCS["docs/lexicon.md"]})
    world.git(clone, "branch", "declares")
    toml = clone / ".tessera/registries.toml"
    write_lf(toml, toml.read_text("utf-8").replace(LEXICON, ""))
    world.git(clone, "commit", "-q", "-a", "-m", "remove the lexicon")
    world.git(clone, "push", "-q", "origin", "main")
    refused = world.tessr(clone, "init")
    assert refused.code == 1 and "E-CONVERGE-REMOVED" in refused.err, refused.out + refused.err
    (line,) = printed_nexts(refused.err)
    world.git(clone, "switch", "-q", "declares")
    for command in command_lines(line)[:1]:
        ran = shell(world, clone, command)
        assert ran.returncode == 0, f"{line}\n{command}: {ran.stderr}"


READ_REFUSALS = [
    'tessr mint DEC "Use queues"', 'tessr mint decsions "Use queues"', "tessr breif DEC-1", "tessr brief Raed",
    "tessr brief E-CITE-UNKNOWN", "tessr brief Nowhere", "tessr brief DEC-1.9", "tessr brief DEC-1 --list nope",
    "tessr brief DEC-1 --offset 5", "tessr brief DEC-1 --list cites --short", "tessr explain E-NOPE",
    "tessr relink DEC-1 docs/dec/z.md", "tessr ledger restore DEC-1",
    "tessr ledger restore DEC-9", "tessr ledger restore --name Ledger", "tessr setup declare docs/dec",
    "tessr setup horizon nope", "tessr mint", "tessr nope", "tessr setup nope", "tessr system nope", "tessr kb export",
    "tessr find decisions zzzz body", "tessr ledger restore DEC-3 --plan"]
"""Commands that write nothing, refused or answered, and print a `next:` line that names a command."""
TO_REACH = {
    "a registry declared, not landed": (
        "mkdir docs/n && tessr setup declare docs/n --prefix NEW", 'tessr mint n "First"'),
    "a reset of a registry not landed": (
        "mkdir docs/n && tessr setup declare docs/n --prefix NEW", "tessr ledger reset n --plan"),
    "a mark that cannot be read": ("echo '{' > .git/tessera/high-water.json", 'tessr mint decisions "x"'),
    "a Ledger the remote lost": (
        "git push -q origin :refs/tessera/alloc/decisions", 'tessr mint decisions "x"'),
    "a remote of another name": ("git remote rename origin up", "tessr status"),
    "a configuration file deleted": ("rm .tessera/registries.toml", "tessr check"),
    "a stale Citation": (
        "sed -i 's/It follows DEC-1/It follows DEC-1.1-first/' docs/dec/DEC-2.md && git commit -qam cite && "
        "git push -q origin main && sed -i 's/^## 1. First/## 3. First/' docs/dec/DEC-1.md && "
        "git commit -qam move", "tessr check"),
    "a tree behind its default branch": (
        'git switch -qc old && git switch -q main && tessr mint decisions "New" && git add -A && '
        "git commit -qm new && git push -q origin main && git switch -q old", "tessr brief DEC-4"),
    "an Entry put back before its restore": (
        "git rm -q docs/dec/DEC-3.md && git commit -qm rm && git push -q origin main",
        "tessr ledger restore DEC-3 --plan"),
}
"""A state, by the commands that make it, and the command refused there that its `next:` lines are to let pass."""
TO_RUN = {
    "a folder declared": "mkdir docs/n && echo '# N' > docs/n/a.md && tessr setup declare docs/n --prefix NEW",
    "a folder adopted": "echo '# N' > docs/dec/n.md && tessr adopt docs/dec --plan",
    "a horizon": "tessr setup horizon HEAD",
    "the agents' files": "tessr setup agents",
    "a restore on main": "tessr ledger restore DEC-3",
    "a draft started": "git switch -qc work && tessr draft start",
    "a draft stopped": ("git switch -qc work && tessr draft start && git add -A && git commit -qm draft && "
                        'tessr mint decisions "D" && git add -A && git commit -qm d && tessr draft stop'),
    "a provisional number granted": 'tessr mint decisions "P" --provisional && tessr sync',
}
"""Commands that pass, the last of each printing the line that lands or finishes what it wrote."""


def test_the_next_line_of_a_command_that_writes_nothing_runs_as_printed(world):
    # refs: AC-39, ADR-26.2.24.2
    """The first command of the `next:` each prints exits 0, and prints no line that sends the reader back to it."""
    clone = reached(world)
    wrong = []
    for typed in READ_REFUSALS:
        answer = shell(world, clone, typed)
        lines = printed_nexts(answer.stderr) or printed_nexts("\n".join(f"  {x}" for x in answer.stdout.splitlines()))
        commands = [command for line in lines[:1] for command in command_lines(line)]
        if not commands:
            wrong.append(f"{typed}: prints no command to run next: {answer.stdout}{answer.stderr}")
            continue
        ran = shell(world, clone, commands[0])
        if ran.returncode != 0 or commands[0] in printed_nexts(ran.stderr):
            wrong.append(f"{typed}: {commands[0]!r} exits {ran.returncode}: {ran.stderr}")
    assert wrong == [], "\n".join(wrong)


@pytest.mark.parametrize("state", TO_REACH)
def test_the_next_lines_of_a_refusal_reach_what_was_typed(world, state):
    # refs: AC-39, ADR-26.2.24.2
    """`followed`: each line as printed, no line twice, until the command typed first passes."""
    made, typed = TO_REACH[state]
    clone = reached(world)
    built = shell(world, clone, made)
    assert built.returncode == 0, built.stdout + built.stderr
    assert followed(world, clone, typed), f"{typed}: passes at once, so no line was judged"


@pytest.mark.parametrize("act", TO_RUN)
def test_the_last_next_line_of_a_command_that_passes_runs_as_printed(world, act):
    # refs: AC-39, ADR-26.2.24.7
    """Every command line of the last `next:`, in order, exits 0."""
    clone = reached(world)
    done = shell(world, clone, TO_RUN[act])
    assert done.returncode == 0, done.stdout + done.stderr
    printed = [text.strip() for text in (done.stdout + "\n" + done.stderr).splitlines()]
    lines = [text.removeprefix("next: ") for text in printed if text.startswith("next: ") and "setup hooks" not in text]
    assert lines, f"no next: line:\n{done.stdout}{done.stderr}"
    ran = run_route(lines[-1], lambda command: shell(world, clone, command))
    assert ran.returncode == 0, f"{lines[-1]}\n{ran.stdout}{ran.stderr}"
