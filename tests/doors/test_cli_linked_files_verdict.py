"""What refutes the refusal of a linked file: a target in a closed folder, a hooks folder that the account keeps beside
its clones or spells through a link, a git directory of another name, and a link put in place between the look and the
read."""

from __future__ import annotations

import os
import sys

import pytest

from support.landedrepo import CONFIG
from support.linked import READS, SECRET, Clone, outcome, stranger
from support.mcp import Mcp
from support.world import SYMLINKS, Result, run_bounded, write_lf, write_sitecustomize

pytestmark = SYMLINKS

IGNORE, MOVES, SKILL = ".tessera/ignore.toml", ".tessera/moves", ".claude/skills/tessera/SKILL.md"


def ran(clone: Clone, *argv: str, **env: str) -> Result:
    """`tessr <argv>`, whatever it prints: `World.tessr` ends the test at a traceback, which is what is counted here."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=clone.path, capture_output=True, input=b"",
                       env=clone.world._recording({**clone.world.env, **env}))
    if clone.path not in clone.world.clones:
        clone.world.clones.append(clone.path)
    result = Result(done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace"))
    clone.said.append(outcome(result))
    return result


def refused(result: Result) -> bool:
    return result.code == 2 and "error[E-ENGINE-UNREACHABLE]: " in result.err and "Traceback" not in result.err


@pytest.fixture
def closed(world):
    """A clone, and a folder outside it that the account may not enter."""
    if os.name == "nt" or os.geteuid() == 0:
        pytest.skip("this account enters every folder")
    clone = stranger(world)
    folder = clone.secret.parent / "closed"
    folder.mkdir()
    write_lf(folder / "token", f"{SECRET} = 1\n")
    folder.chmod(0)
    yield clone, folder
    folder.chmod(0o755)


@pytest.mark.parametrize("name, command", [
    (CONFIG, "check"), (CONFIG, "status"), (CONFIG, "brief DEC-1"), (IGNORE, "check"), (MOVES, "check"),
    ("AGENTS.md", "setup agents")])
def test_a_target_in_a_closed_folder_is_refused_in_the_words_of_one_that_does_not_exist(closed, name, command):
    # refs: AC-634
    clone, folder = closed
    answers = []
    for target in (clone.secret.parent / "nought/token", folder / "token"):
        clone.link(name, target)
        result = ran(clone, *command.split())
        answers.append((result.code, result.err.replace(str(target), "<target>")))
        assert refused(result), f"{target}: {result.err[-300:]}"
    assert answers[0] == answers[1]


def test_a_document_that_links_into_a_closed_folder_stops_no_check(closed):
    # refs: AC-634
    clone, folder = closed
    clone.link("docs/note.md", folder / "token")
    clone.commit()
    result = ran(clone, "check")
    assert (result.code, "Traceback" in outcome(result)) == (0, False), outcome(result)


def test_the_text_of_a_link_reaches_the_terminal_with_its_control_characters_escaped(world):
    # refs: AC-634
    clone = stranger(world)
    clone.link(CONFIG, clone.secret.parent / "a\x1b[2J\nnext: tessr setup clear")
    result = ran(clone, "check")
    assert refused(result), outcome(result)
    assert "\x1b" not in outcome(result) and "next: tessr setup clear" not in result.err.splitlines(), result.err


def test_an_mcp_door_started_over_a_target_in_a_closed_folder_answers_the_refusal(closed, world):
    # refs: AC-634
    clone, folder = closed
    clone.link(CONFIG, folder / "token")
    door = Mcp(world, clone.path)
    said = str(door.initialized) if "error" in door.initialized else str(door.tool("check", {}))
    door.close()
    assert "E-ENGINE-UNREACHABLE" in said, said


@pytest.mark.parametrize("spelled", ["absolute", "relative"])
def test_a_hooks_folder_beside_the_clone_stays_the_choice_of_the_account(world, spelled):
    # refs: AC-634
    clone = stranger(world)
    shared = clone.path.parent / "shared"
    shared.mkdir()
    world.git(clone.path, "config", "core.hooksPath", str(shared) if spelled == "absolute" else "../shared")
    result = ran(clone, "setup", "hooks")
    assert (result.code, sorted(hook.name for hook in shared.iterdir())) == \
        (0, ["post-merge", "post-rewrite", "pre-commit", "pre-merge-commit"]), outcome(result)


@pytest.mark.parametrize("through", ["the clone's own path", "a link to the clone"])
def test_a_hook_of_the_tree_that_leads_out_is_not_opened_however_the_account_spells_its_folder(world, through):
    # refs: AC-634
    clone = stranger(world, f"#!/bin/sh\ntessr system pre-commit {SECRET}\n")
    alias = world.root / "alias"
    alias.symlink_to(clone.path)
    spelled = clone.path if through == "the clone's own path" else alias
    world.git(clone.path, "config", "core.hooksPath", str(spelled / ".githooks"))
    clone.link(".githooks/pre-commit", clone.secret)
    for command in (("setup", "hooks"), ("setup", "clear", "--plan")):
        result = ran(clone, *command)
        assert (refused(result), clone.reads()) == (True, []), outcome(result)


def test_a_git_directory_that_the_environment_names_inside_the_tree_is_one(world):
    # refs: AC-634
    clone = stranger(world)
    world.tessr(clone.path, "system", "engine", "stop")  # Windows renames no folder that a process holds
    (clone.path / ".git").rename(clone.path / "store")
    clone.link("AGENTS.md", "store/config")
    named = {"GIT_DIR": str(clone.path / "store"), "GIT_WORK_TREE": str(clone.path)}
    result = ran(clone, "setup", "agents", "--plan", **named)
    ran(clone, "system", "engine", "stop", **named)
    (clone.path / "store").rename(clone.path / ".git")
    assert SECRET not in outcome(result), outcome(result)
    assert refused(result), outcome(result)


def test_a_git_directory_of_another_name_that_the_tree_points_to_is_one(world):
    # refs: AC-634
    clone = stranger(world)
    world.tessr(clone.path, "system", "engine", "stop")  # Windows renames no folder that a process holds
    world.git(clone.path, "init", "-q", "--separate-git-dir", str(clone.path / "store"))
    clone.link("AGENTS.md", "store/config")
    result = ran(clone, "setup", "agents", "--plan")
    assert (refused(result), SECRET in outcome(result)) == (True, False), outcome(result)


@pytest.mark.parametrize("name", [CONFIG, MOVES, "AGENTS.md"])
def test_a_linked_worktree_refuses_a_link_into_the_repository_it_belongs_to(world, name):
    # refs: AC-634
    clone = stranger(world)
    path = world.root / "beside"
    world.git(clone.path, "worktree", "add", "-q", "-b", "side", str(path))
    linked = Clone(world, path, clone.secret)
    command = ("setup", "agents", "--plan") if name == "AGENTS.md" else ("check",)
    for target in (clone.path / ".git/config", clone.path / "docs/lexicon.md", clone.path / ".git/worktrees/beside/HEAD",
                   clone.secret):
        linked.link(name, target)
        result = ran(linked, *command)
        assert refused(result), f"{target}: {outcome(result)}"
    assert clone.reads() == []


ACTS = ("registry move dec --path docs/moved", "registry migrate dec", "retire DEC-2 --reason gone --now",
        "ledger restore DEC-2 --plan", "ledger reset dec --plan", "adopt docs/dec/DEC-005-new.md",
        "relink DEC-1 docs/dec/DEC-001-other.md", "system complete brief DEC", "fix confirm DEC-1.1",
        f"setup agents --edit {SKILL}")


@pytest.mark.parametrize("name", [CONFIG, IGNORE, MOVES, "AGENTS.md", SKILL])
def test_no_rarer_act_opens_the_file_outside_or_leaves_its_text(world, name):
    # refs: AC-634
    clone = stranger(world)
    clone.link(name, clone.secret)
    clone.commit()
    base, wrong = world.git(clone.path, "rev-parse", "HEAD"), []
    for act in ACTS:
        world.git(clone.path, "reset", "-q", "--hard", base)
        world.git(clone.path, "clean", "-fdq")
        if act.startswith("adopt"):
            write_lf(clone.path / "docs/dec/DEC-005-new.md", "# New\n\n## 1. One\n\nText.\n")
        result = ran(clone, *act.split())
        if clone.reads() or clone.holding() or "Traceback" in result.err:
            wrong.append(f"{act}: {clone.reads()} {clone.holding()} {outcome(result)}")
        if name == SKILL and act.startswith("setup agents") and not refused(result):
            wrong.append(f"{act}: {outcome(result)}")
    assert not wrong, "\n".join(wrong)


SWAP = READS + """
import os as _o, sys as _s
def _swap(event, args, _done=[]):
    named = _o.environ.get("TESSR_TEST_SWAPPED")
    if event != "open" or not named or _done or not isinstance(args[0], (str, bytes, _o.PathLike)):
        return
    if (args[2] or 0) & (_o.O_CREAT | _o.O_EXCL) or _o.path.realpath(_o.fsdecode(args[0])) != named:
        return
    _done.append(1)
    place = _o.environ.get("TESSR_TEST_PLACE", named)
    _o.rename(place, place + ".was")
    _o.symlink(_o.environ.get("TESSR_TEST_TO", _o.environ["TESSR_TEST_WATCHED"]), place)
_s.addaudithook(_swap)
"""
"""The first open of the file named, in each process, finds a link to the file outside: put there after whatever looked,
and before the system opens."""


@pytest.mark.skipif(sys.platform != "linux", reason="only there is what was opened asked again")
@pytest.mark.parametrize("name, text, command", [
    (CONFIG, None, "status"), (CONFIG, None, "brief DEC-1"), ("AGENTS.md", "Ours.\n", "setup agents --edit AGENTS.md"),
    ("views.toml", "schema = 1\n", "kb export public --plan")])
def test_a_link_put_there_between_the_look_and_the_read_shows_nothing(world, name, text, command):
    # refs: AC-634
    clone = stranger(world, files={name: text} if text else None)
    ran(clone, "system", "engine", "stop")
    write_sitecustomize(world.root / "engine-starts-shim", SWAP)
    result = ran(clone, *command.split(), TESSR_TEST_SWAPPED=os.path.realpath(clone.path / name))
    assert (clone.path / name).is_symlink(), "the link was never put there"
    assert SECRET not in outcome(result), outcome(result)
    assert clone.holding() == []


@pytest.mark.skipif(sys.platform != "linux", reason="only there is what was opened asked again")
def test_a_folder_that_becomes_a_link_between_the_look_and_the_read_is_refused(world):
    # refs: AC-634
    clone = stranger(world)
    outside = clone.secret.parent / "registries.toml"
    write_lf(outside, f"{SECRET} = 1\n")
    ran(clone, "system", "engine", "stop")
    write_sitecustomize(world.root / "engine-starts-shim", SWAP)
    result = ran(clone, "setup", "validate", "--worktree", TESSR_TEST_SWAPPED=os.path.realpath(clone.path / CONFIG),
                 TESSR_TEST_PLACE=os.path.realpath(clone.path / ".tessera"), TESSR_TEST_TO=str(outside.parent))
    assert (clone.path / ".tessera").is_symlink(), "the link was never put there"
    assert (refused(result), SECRET in outcome(result)) == (True, False), outcome(result)
