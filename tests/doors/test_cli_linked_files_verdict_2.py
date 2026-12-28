"""What refutes the second build of the refusal of a linked file: a folder of the clone that `tessr setup clear` takes for
a file, a refusal that comes after a file is written, and a hooks folder that the account reaches through its git directory.
Beside them, what held: each file for agents by its own name, each spelling of a hooks folder, and a folder that leads out,
whatever stands at its end."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from support.landedrepo import CONFIG
from support.linked import SECRET, Clone, outcome, stranger
from support.world import SYMLINKS, Result, run_bounded, write_lf

pytestmark = SYMLINKS
WINDOWS = pytest.mark.skipif(os.name != "nt", reason="elsewhere the system and git's shell read a path alike")

SKILL = ".claude/skills/tessera/SKILL.md"
FOR_AGENTS = ("AGENTS.md", "CLAUDE.md", "llms.txt", SKILL, ".claude/skills/tessera-map/SKILL.md",
              ".claude/plugins/tessera/.claude-plugin/plugin.json", ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md",
              ".claude/plugins/tessera/hooks/hooks.json", ".claude/plugins/.claude-plugin/marketplace.json")
"""The files that `tessr setup agents` writes, as its answer lists them."""
HOOK = f"#!/bin/sh\ntessr system pre-commit --{SECRET}\n"


def refused(result: Result, name: str) -> bool:
    return result.code == 2 and f"error[E-ENGINE-UNREACHABLE]: {name}: " in result.err


def test_setup_clear_plans_over_a_tessera_folder_that_is_a_link_to_a_folder_of_the_clone(world):
    # refs: AC-634
    clone = stranger(world)
    shutil.move(clone.path / ".tessera", clone.path / "settings")
    clone.link(".tessera", "settings")
    clone.commit()
    plan = clone.run("setup", "clear", "--plan")
    assert (plan.code, "delete .tessera" in plan.out) == (0, True), outcome(plan)


def test_setup_clear_plans_over_a_file_of_the_tessera_folder_that_tessera_does_not_name(world):
    # refs: AC-634
    clone = stranger(world, files={"docs/plain.md": "# Plain\n"})
    clone.link(".tessera/notes.md", "../docs/plain.md")
    clone.commit()
    plan = clone.run("setup", "clear", "--plan")
    assert (plan.code, "delete .tessera/notes.md" in plan.out) == (0, True), outcome(plan)


@pytest.mark.parametrize("act", ["draft start", "retire DEC-2 --reason gone --force"])
def test_an_act_refused_for_the_attributes_beside_the_moves_file_has_written_nothing(world, act):
    # refs: AC-634
    clone = stranger(world)
    clone.link(".tessera/.gitattributes", clone.secret)
    clone.commit()
    result = clone.run(*act.split())
    assert refused(result, ".tessera/.gitattributes"), outcome(result)
    assert world.git(clone.path, "status", "--porcelain") == ""


def spellings(clone) -> dict[str, str]:
    """Each way to spell the folder `hk` of the tree, the links it needs made outside the tree or in its git directory."""
    root, path = clone.world.root, clone.path
    (root / "alias").symlink_to(path)
    (root / "farm").symlink_to(path / "hk")
    (path / ".git/hk").symlink_to("../hk")
    whole = (path / "hk").as_posix()
    twice = f"//localhost/{whole.replace(':', '$', 1)}" if os.name == "nt" else f"/{whole}"  # Windows reads a share there
    return {"plain": "hk", "dot": "./hk", "slash": "hk/", "up": "docs/../hk", "past-git": ".git/../hk", "absent": "nought/../hk",
            "beside": f"../{path.name}/hk", "absolute": str(path / "hk"), "two-slashes": twice,
            "alias": str(root / "alias/hk"), "farm": "../farm", "alias-past-git": str(root / "alias/.git/../hk"),
            "in-the-git-directory": ".git/hk"}


@pytest.mark.parametrize("way", ["plain", "dot", "slash", "up", "past-git", "absent", "beside", "absolute", "two-slashes",
                                 "alias", "farm", "alias-past-git", "in-the-git-directory"])
def test_a_linked_hook_of_the_tree_is_not_opened_however_its_folder_is_spelled(world, way):
    # refs: AC-634, AC-635
    clone = stranger(world, HOOK)
    clone.link("hk/pre-commit", clone.secret)
    world.git(clone.path, "config", "core.hooksPath", spellings(clone)[way])
    for command in ("setup hooks", "setup clear --plan"):
        result = clone.run(*command.split())
        assert (refused(result, "hk/pre-commit"), clone.reads()) == (True, []), outcome(result)
    assert sorted(hook.name for hook in (clone.path / "hk").iterdir()) == ["pre-commit"]


@pytest.mark.parametrize("hook", ["pre-commit", "pre-merge-commit", "post-merge", "post-rewrite"])
def test_each_hook_of_the_tree_that_is_a_link_is_refused_unread(world, hook):
    # refs: AC-634, ADR-26.2.18
    clone = stranger(world, f"#!/bin/sh\ntessr system {hook} --{SECRET}\n")
    clone.link(f"hk/{hook}", clone.secret)
    world.git(clone.path, "config", "core.hooksPath", "hk")
    for command in ("setup hooks", "setup clear --plan"):
        result = clone.run(*command.split())
        assert (refused(result, f"hk/{hook}"), clone.reads()) == (True, []), outcome(result)
        assert SECRET not in outcome(result)
    assert [name.name for name in (clone.path / "hk").iterdir()] == [hook]


def test_a_hooks_folder_that_cannot_be_made_is_no_defect_of_tessera(world):
    # refs: AC-320
    clone = stranger(world)
    world.git(clone.path, "config", "core.hooksPath", "docs/plain.md/hooks")
    write_lf(clone.path / "docs/plain.md", "# Plain\n")
    result = clone.run("setup", "hooks")
    assert result.code != 0 and "Traceback" not in result.err and "E-ENGINE-INTERNAL" not in result.err, outcome(result)


@pytest.mark.parametrize("name", ["hk/post-rewrite", "hk/post-merge", CONFIG])
def test_setup_hooks_refused_for_its_last_hook_or_for_the_configuration_has_written_none(world, name):
    # refs: AC-634
    clone = stranger(world, HOOK)
    (clone.path / "hk").mkdir()
    clone.link(name, clone.secret)
    world.git(clone.path, "config", "core.hooksPath", "hk")
    before = sorted(hook.name for hook in (clone.path / "hk").iterdir())
    result = clone.run("setup", "hooks")
    assert refused(result, name), outcome(result)
    assert sorted(hook.name for hook in (clone.path / "hk").iterdir()) == before


def test_a_hooks_folder_spelled_past_a_link_is_the_one_that_the_system_opens(world):
    # refs: AC-634, AC-635
    clone = stranger(world, HOOK)
    (clone.path / "deep/er").mkdir(parents=True)
    clone.link("way", "deep/er")
    clone.link("deep/hk/pre-commit", clone.secret)
    world.git(clone.path, "config", "core.hooksPath", "way/../hk")
    result = clone.run("setup", "hooks")
    named = "way/../hk" if os.name == "nt" else "deep/hk/pre-commit"  # Windows opens another folder than git, and is refused both
    assert (refused(result, named), clone.reads()) == (True, []), outcome(result)


def test_a_hooks_folder_outside_that_a_link_of_the_tree_leads_to_is_refused(world):
    # refs: AC-634
    clone = stranger(world, HOOK)
    beside = clone.secret.parent.parent / "beside"
    beside.mkdir()
    (beside / "pre-commit").symlink_to(clone.secret)
    clone.link("way", clone.secret.parent)
    world.git(clone.path, "config", "core.hooksPath", "way/../beside")
    result = clone.run("setup", "hooks")
    assert (result.code, "error[E-ENGINE-UNREACHABLE]: way" in result.err, clone.reads()) == (2, True, []), outcome(result)
    assert [hook.name for hook in beside.iterdir()] == ["pre-commit"]


def junction(path: Path, to: Path) -> None:
    import _winapi  # Windows only

    _winapi.CreateJunction(str(to), str(path))


@WINDOWS
@pytest.mark.parametrize("lead", ["link", "junction"])
@pytest.mark.parametrize("spelled", ["way/../hk", "way/in/../../hk"])
def test_a_hooks_folder_that_windows_and_git_take_for_two_stands_for_no_command(world, lead, spelled):
    # refs: AC-320, AC-634
    """Tessera's own hooks stand where Windows leads. git runs the hook of the other folder, and each command that tells
    whether the hooks stand says that none does, or is refused."""
    clone = stranger(world, HOOK)
    world.git(clone.path, "config", "core.hooksPath", "hk")
    assert clone.run("setup", "hooks").code == 0
    hooks = {hook.name: hook.read_bytes() for hook in (clone.path / "hk").iterdir()}
    (clone.path / "deep/er/in").mkdir(parents=True)
    (clone.path / "deep/hk").mkdir()
    write_lf(clone.path / "deep/hk/pre-commit", "#!/bin/sh\necho the hook that git runs\n")
    clone.link("way", "deep/er") if lead == "link" else junction(clone.path / "way", clone.path / "deep/er")
    world.git(clone.path, "config", "core.hooksPath", spelled)
    ran = run_bounded(["git", "commit", "--allow-empty", "-m", "a change"], cwd=clone.path, env=world.env, capture_output=True,
                      encoding="utf-8")
    assert (ran.returncode, "the hook that git runs" in ran.stdout + ran.stderr) == (0, True), ran
    for command in ("setup hooks", "setup clear --plan"):
        result = clone.run(*command.split())
        assert refused(result, spelled) and "way is a link to " in result.err, outcome(result)
        assert "core.hooksPath by a path with no .. after a link" in result.err, outcome(result)
    minted = clone.run("mint", "dec", "A title")
    assert (minted.code, "notice[hook]: this clone has no pre-commit hook" in minted.err) == (0, True), outcome(minted)
    assert {hook.name: hook.read_bytes() for hook in (clone.path / "hk").iterdir()} == hooks
    assert [hook.name for hook in (clone.path / "deep/hk").iterdir()] == ["pre-commit"]


def test_the_hooks_folder_of_the_git_directory_may_be_the_accounts_link_out_of_the_clone(world):
    # refs: AC-634
    clone = stranger(world)
    shared = world.root / "shared"
    shared.mkdir()
    shutil.rmtree(clone.path / ".git/hooks")
    (clone.path / ".git/hooks").symlink_to(shared)
    result = clone.run("setup", "hooks")
    assert (result.code, sorted(hook.name for hook in shared.iterdir())) == \
        (0, ["post-merge", "post-rewrite", "pre-commit", "pre-merge-commit"]), outcome(result)


def test_a_hook_that_the_account_links_in_its_own_folder_outside_the_clone_is_read(world):
    # refs: AC-634
    clone = stranger(world, "#!/bin/sh\ntessr system pre-commit || exit $?\n")
    shared = world.root / "shared"
    shared.mkdir()
    (shared / "pre-commit").symlink_to(clone.secret)
    world.git(clone.path, "config", "core.hooksPath", "../shared")
    result = clone.run("setup", "hooks")
    kept = [line for line in result.out.splitlines() if line.startswith("unchanged ") and line.endswith("/shared/pre-commit")]
    assert (result.code, len(kept), "notice[hook]" in result.err) == (0, 1, False), outcome(result)
    assert os.readlink(shared / "pre-commit").removeprefix("\\\\?\\") == str(clone.secret)  # Windows writes a full path so


@pytest.mark.parametrize("name", FOR_AGENTS)
def test_each_file_for_agents_is_refused_by_its_own_name_and_status_names_it(world, name):
    # refs: AC-634, AC-635
    clone = stranger(world, files={"AGENTS.md": "# Ours\n"})
    assert clone.run("setup", "agents", "--edit", "AGENTS.md").code == 0
    clone.commit("the files for agents")
    clone.link(name, clone.secret)
    clone.commit()
    for command in ("setup agents", "setup agents --plan"):
        result = clone.run(*command.split())
        assert refused(result, name), outcome(result)
    told = clone.run("status")
    notice = [line for line in told.out.splitlines() if line.startswith("notice[agents]: ")]
    assert (told.code, len(notice)) == (0, 1) and name in notice[0], outcome(told)
    assert (world.git(clone.path, "status", "--porcelain"), clone.reads(), clone.holding()) == ("", [], [])


@pytest.mark.parametrize("link, file", [("CLAUDE.md", "AGENTS.md"), ("AGENTS.md", "CLAUDE.md")])
def test_setup_clear_takes_the_block_out_of_the_one_file_of_the_pair(world, link, file):
    # refs: AC-634, AC-635
    clone = stranger(world, files={file: "# Ours\n"})
    clone.link(link, file)
    assert clone.run("setup", "agents", "--edit", file).code == 0
    clone.commit()
    plan = clone.run("setup", "clear", "--plan")
    cut = [line for line in plan.out.splitlines() if line.startswith("remove lines ")]
    assert (plan.code, len(cut), link in plan.out) == (0, 1, False) and f" of {file}, " in cut[0], outcome(plan)


def test_setup_declare_does_not_open_a_linked_hook_of_the_tree(world):
    # refs: AC-634
    clone = stranger(world, HOOK)
    clone.link("hk/pre-commit", clone.secret)
    world.git(clone.path, "config", "core.hooksPath", "hk")
    result = clone.run("setup", "declare", "docs/more", "--prefix", "MORE")
    assert (result.code, clone.reads()) == (0, []), outcome(result)


def test_the_pair_is_refused_where_its_text_passes_a_folder_that_is_a_link(world):
    # refs: AC-635
    """Windows takes `way/..` off the text before it follows a link, so there the text names `AGENTS.md`: the pair."""
    clone = stranger(world, files={"AGENTS.md": "# Ours\n", "deep/AGENTS.md": "# Others\n", "deep/er/note.md": "# Note\n"})
    clone.link("way", "deep/er")
    clone.link("CLAUDE.md", "way/../AGENTS.md")
    clone.commit()
    result = clone.run("setup", "agents", "--plan")
    if os.path.samefile(os.path.realpath(clone.path / "CLAUDE.md"), clone.path / "AGENTS.md"):
        assert (result.code, "# Others" in result.out + result.err) == (0, False), outcome(result)
    else:
        assert refused(result, "CLAUDE.md"), outcome(result)


def test_a_configuration_never_committed_that_links_to_nothing_is_refused_as_one_that_links_to_a_file(world):
    # refs: AC-634
    clone = stranger(world)
    path = world.repo("fresh")
    fresh, answers = Clone(world, path, clone.secret), []
    for target in (clone.secret, clone.secret.parent / "nought"):
        fresh.link(CONFIG, target)
        result = fresh.run("status")
        assert refused(result, CONFIG), outcome(result)
        answers.append(result.err.replace(str(target), "<target>"))
    assert answers[0] == answers[1]


@pytest.mark.skipif(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="this account enters every folder")
@pytest.mark.parametrize("folder, command", [(".tessera", "check"), (".tessera", "status"), (".tessera", "mint dec T"),
                                             (".claude", "setup agents --plan"), (".claude/skills", "setup agents")])
def test_a_folder_that_leads_out_gives_one_answer_whatever_stands_at_its_end(world, folder, command):
    # refs: AC-634
    clone = stranger(world)
    outside = clone.secret.parent
    closed = outside / "closed"
    closed.mkdir()
    write_lf(closed / "registries.toml", f"{SECRET} = 1\n")
    closed.chmod(0)
    answers = {}
    try:
        for what, target in {"a file": clone.secret, "a folder": outside, "a closed folder": closed, "in it": closed / "x",
                             "nothing": outside / "nought", "too long a name": outside / ("n" * 300)}.items():
            clone.link(folder, target)
            result = clone.run(*command.split())
            assert result.code == 2 and f"make {folder} a folder of the clone" in result.err, f"{what}: {outcome(result)}"
            answers[what] = result.err.replace(str(target), "<target>")
    finally:
        closed.chmod(0o755)
    assert len(set(answers.values())) == 1, answers
    assert clone.reads() == []
