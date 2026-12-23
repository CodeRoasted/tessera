"""The blocks of the User guide its replay leaves out (`not run`) that a reader copies: the commands for a CI system
other than GitHub's (UG-11.5), the lines that uninstall (UG-1.6), and each configuration block (UG-12, UG-13, UG-15,
UG-16). Each is read from the page and run or judged as the reader would, so an edit of either side reddens here."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.world import FORMS_REGISTRIES, REPO, git_shell, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

pytestmark = pytest.mark.reads_repository

GUIDE = REPO / "docs/user-guide"


def blocks(chapter: str, language: str) -> list[str]:
    """The fenced blocks of `language` of a chapter, in page order, the indentation of a list item removed."""
    text = (GUIDE / chapter).read_text("utf-8")
    found = re.finditer(r"^( *)```([a-z]*)\n(.*?)^\1```$", text, re.M | re.S)
    return ["\n".join(line.removeprefix(block[1]) for line in block[3].splitlines()) + "\n"
            for block in found if block[2] == language]


def shell(world, cwd: Path, script: str):
    return run_bounded([git_shell("sh"), "-c", script], cwd=cwd, env=world.env, capture_output=True, encoding="utf-8")


def landed(world) -> tuple[Path, Path]:
    """A remote whose `main` holds DEC-1 and a file citing it, and the clone that landed them."""
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clone = world.clone(remote, "clone")
    for argv in (("setup", "converge"), ("mint", "dec", "One")):
        assert world.tessr(clone, *argv).code == 0
    write_lf(clone / "notes.md", "# Notes\n\nAs DEC-1 says.\n")
    world.commit_all(clone, "DEC-1 and what cites it")
    world.git(clone, "push", "-q", "origin", "main")
    return remote, clone


def test_the_commands_for_another_ci_system_exit_with_checks_code(world):
    """In a checkout with its full history and no ledger: 0 on a commit with no finding, and 1, the finding printed, on
    one that cites a number nobody took, though the last commands of the block succeed."""
    script = next(block for block in blocks("011-ci.md", "") if "tessr check --tree HEAD --fetched" in block)
    remote, clone = landed(world)
    job = world.clone(remote, "job")
    passed = shell(world, job, script)
    assert (passed.returncode, "0 findings" in passed.stdout) == (0, True), passed.stdout + passed.stderr
    write_lf(clone / "more.md", "# More\n\nAs DEC-7 says.\n")
    world.commit_all(clone, "Cite a number nobody took")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(job, "pull", "-q", "origin", "main")
    failed = shell(world, job, script)
    assert "error[E-CITE-UNKNOWN]: more.md:3:4" in failed.stderr, failed.stdout + failed.stderr
    assert failed.returncode == 1, f"check refused the commit, and the job exits {failed.returncode}"


def test_the_uninstall_lines_remove_the_hooks_and_the_ledger_refspecs_and_no_other_value(world):
    """After both lines, a commit passes with no `tessr` to run, git's own fetch asks for the branches as before, and
    it brings no ref of the Ledger."""
    text = " ".join((GUIDE / "001-start-here.md").read_text("utf-8").split())
    hooks = re.search(r"`(cd \"\$\(git rev-parse --git-path hooks\)\" && rm [a-z -]+)`", text)[1]
    lines = re.search(r"`(git config --unset-all remote\.origin\.fetch '[^']+')`", text)[1]
    _, clone = landed(world)
    before = world.git(clone, "config", "--get-all", "remote.origin.fetch")
    assert world.tessr(clone, "setup", "hooks").code == 0
    assert "refs/tessera/" in world.git(clone, "config", "--get-all", "remote.origin.fetch")
    for line in (hooks, lines):
        ran = shell(world, clone, line)
        assert ran.returncode == 0, f"{line}:\n{ran.stdout}{ran.stderr}"
    assert world.git(clone, "config", "--get-all", "remote.origin.fetch") == before
    write_lf(clone / "bad.md", "# Bad\n\nAs DEC-9 says.\n")
    world.commit_all(clone, "No hook judges it")
    for ref in world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/").split():
        world.git(clone, "update-ref", "-d", ref)
    world.git(clone, "fetch", "-q")
    assert world.git(clone, "for-each-ref", "refs/tessera/") == "", "git fetch still brings the ledgers"


MINIMAL = "schema = <schema>"
SETTING = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "notes"\n\n[allocator]\nremote = "origin"\n\n'
TABLES = {
    "spec": '[registries.spec]\nprefix = "SPEC"\ntitle = "Specs"\ncounter_start = 1\n\n'
            '[registries.spec.storage]\nkind = "directory"\npath = "docs/spec"\n\n',
    "roadmap": '[registries.roadmap]\nprefix = "RM"\ntitle = "Roadmap"\ncounter_start = 1\n\n',
}
"""What a block that shows one table of a Registry leaves to the reader: the Registry's own table and its storage."""


@pytest.mark.parametrize(("chapter", "registry"), [
    ("015-configuration.md", "decisions"), ("015-configuration.md", "roadmap"),
    ("012-names-and-glossaries.md", "rulings"), ("013-task-lists.md", "tasks"),
    ("016-changing-a-registry.md", "spec"),
])
def test_each_configuration_block_of_the_guide_is_one_the_tool_accepts(world, chapter, registry):
    block = next(block for block in blocks(chapter, "toml") if f"[registries.{registry}" in block)
    given = block.replace("<schema>", str(SCHEMA_VERSION)) if MINIMAL in block else \
        SETTING + ("" if f"[registries.{registry}]" in block else TABLES[registry]) + block
    repo = world.repo("reader")
    world.git(repo, "remote", "add", "origin", str(world.bare()))
    (repo / ".tessera").mkdir()
    write_lf(repo / ".tessera/registries.toml", given)
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert (valid.code, valid.out) == (0, "valid (worktree)\n"), f"{valid.err}{valid.out}{given}"
