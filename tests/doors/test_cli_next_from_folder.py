"""Every `next:` runs as printed, from the state it describes (ADR-26.2.24.2): a `next:` printed in a folder of the clone
run in that folder, one that names a file whose name starts with `-`, one printed where git ignores the configuration,
and one that lands a Global registry declared and not landed (ADR-32.2.11)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import shim
from support.paste import printed_nexts
from support.scopes import LEXICON, HEADER, PREFIX, initialised
from support.view import ok
from support.world import local_repo_with, padded_storage, run_bounded, write_lf

NOTES = padded_storage("""\
schema = 15

[project]
name = "folder"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
""", "docs/notes", 3)
PADDED = "See NOTE-" + "001.\n"
"""A Citation `tessr fix` rewrites, under the strict cite policy."""


def pasted(world, folder: Path, line: str, tmp_path: Path):
    return run_bounded(["sh", "-c", line], cwd=folder, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def said(result) -> str:
    """The one `next:` a command's standard output ends on, or its standard error."""
    [line] = [text.strip()[len("next: "):] for text in result.out.splitlines() if text.strip().startswith("next: ")] \
        or printed_nexts(result.err)
    return line


@pytest.mark.parametrize("folder, path", [("sub", "sub/more.md"), ("sub", "other/more.md"), (".", "-more.md")],
                         ids=["a file below the folder", "a file beside the folder", "a name starting with a dash"])
def test_the_git_add_fix_names_stages_what_it_wrote(world, tmp_path, folder, path):
    # refs: AC-289, ADR-26.2.24.2
    repo = local_repo_with(world, {"docs/notes/NOTE-001.md": "# NOTE-1 — One\n", "sub/kept.md": "Kept.\n", path: PADDED},
                           registries=NOTES, adopt=("docs/notes",))
    fixed = ok(world.tessr(repo / folder, "fix"), "fix")
    assert (repo / path).read_text("utf-8") == "See NOTE-1.\n", fixed.out
    ran = pasted(world, repo / folder, said(fixed), tmp_path)
    assert ran.returncode == 0, f"in {folder}, next: {said(fixed)}\n{ran.stderr}"
    assert world.git(repo, "diff", "--cached", "--name-only") == path


def test_the_commit_setup_agents_names_runs_in_the_folder_it_was_run_in(world, tmp_path):
    # refs: AC-296, ADR-26.2.24.2
    repo = local_repo_with(world, {"docs/notes/NOTE-001.md": "# NOTE-1 — One\n", "sub/kept.md": "Kept.\n"},
                           registries=NOTES, adopt=("docs/notes",))
    line = said(ok(world.tessr(repo / "sub", "setup", "agents"), "setup agents"))
    ran = pasted(world, repo / "sub", line, tmp_path)
    assert ran.returncode == 0, f"in sub, next: {line}\n{ran.stderr}"


def test_the_adoption_check_names_runs_in_the_folder_it_was_run_in(world, tmp_path):
    # refs: ADR-26.2.24.2
    repo = local_repo_with(world, {"docs/notes/NOTE-001.md": "# NOTE-1 — One\n", "sub/kept.md": "Kept.\n"},
                           registries=NOTES, adopt=("docs/notes",))
    write_lf(repo / "docs/notes/NOTE-002.md", "# Two\n")
    world.git(repo, "add", "-A")
    judged = world.tessr(repo / "sub", "check")
    [line] = [found for found in printed_nexts(judged.err) if found.startswith("tessr adopt ")]
    ran = pasted(world, repo / "sub", line, tmp_path)
    assert ran.returncode == 0, f"in sub, next: {line}\n{ran.stderr}"


def test_the_landing_a_first_declaration_names_runs_in_the_folder_it_was_run_in(world, tmp_path):
    # refs: AC-318, ADR-26.2.24.2
    repo = world.repo("first")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/NOTE-1.md", "# One\n")
    world.commit_all(repo, "a note")
    line = said(ok(world.tessr(repo / "docs", "setup", "declare", "notes", "--prefix", "NOTE"), "declare"))
    ran = pasted(world, repo / "docs", line, tmp_path)
    assert ran.returncode == 0, f"in docs, next: {line}\n{ran.stderr}"


def test_init_names_a_landing_that_lands_a_configuration_git_ignores(world, tmp_path):
    # refs: ADR-26.2.3, ADR-26.2.24.2
    remote = world.bare()
    clone = world.clone(remote, "clone")
    write_lf(clone / ".gitignore", ".*\n")
    (clone / "docs/adr").mkdir(parents=True)
    write_lf(clone / "docs/adr/0001-one.md", "# One\n")
    world.git(clone, "add", "-f", ".gitignore", "docs")
    world.git(clone, "commit", "-q", "-m", "a decision")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "remote", "set-head", "origin", "--auto")
    line = said(ok(world.tessr(clone, "init", "--defaults"), "the draft"))
    ran = pasted(world, clone, line, tmp_path)
    held = world.git(remote, "ls-tree", "-r", "--name-only", "main").splitlines()
    assert ".tessera/registries.toml" in held, f"next: {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}"


@pytest.mark.parametrize("argv", [("mint", "lexicon", "Ledger"), ("ledger", "reset", "lexicon", "--plan")],
                         ids=["mint", "ledger reset"])
def test_a_global_registry_declared_and_not_landed_is_told_to_land(world, tmp_path, argv):
    # refs: AC-414, ADR-32.2.11
    clone = initialised(world, world.bare("names.git"), "clone")
    write_lf(clone / "docs/lexicon.md", f"# Names\n\n{HEADER}")
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + LEXICON)
    world.git(clone, "add", "docs/lexicon.md")
    refused = world.tessr(clone, *argv)
    assert refused.code == 1, refused.out
    assert "lexicon is declared in your working tree and not yet on origin/main" in refused.err, refused.err
    if argv[0] == "mint":
        [line] = printed_nexts(refused.err)
        ran = pasted(world, clone, line, tmp_path)
        assert ran.returncode == 0 and "TERM-" in ran.stdout, f"next: {line}\n{ran.stdout}{ran.stderr}"
    assert PREFIX in config.read_text("utf-8")


def test_the_next_printed_above_a_clone_runs_for_a_path_typed_from_there(world, tmp_path):
    # refs: ADR-26.2.24.2, ADR-37.2.3
    ws = world.root / "ws"
    clone = local_repo_with(world, {"docs/notes/NOTE-001.md": "# NOTE-1 — One\n", "sub/more.md": PADDED},
                            registries=NOTES, name="ws/widget", adopt=("docs/notes",))
    line = said(world.tessr(ws, "fix", "widget/sub/more.md"))
    assert (clone / "sub/more.md").read_text("utf-8") == PADDED, "nothing is written from above"
    ran = pasted(world, ws, line, tmp_path)
    assert ran.returncode == 0, f"in ws, next: {line}\n{ran.stderr}"
    assert (clone / "sub/more.md").read_text("utf-8") == "See NOTE-1.\n"


def test_the_commands_the_commit_hook_and_fix_name_end_on_a_commit(world, tmp_path):
    # refs: ADR-26.2.5, ADR-26.2.24.2
    repo = local_repo_with(world, {"docs/notes/NOTE-001.md": "# NOTE-1 — One\n"}, registries=NOTES,
                           adopt=("docs/notes",))
    ok(world.tessr(repo, "setup", "hooks"), "the hooks")
    write_lf(repo / "more.md", PADDED)
    world.git(repo, "add", "-A")
    ok(world.tessr(repo, "fix"), "a first fix, whose git add is missed")
    commit = 'git commit -q -m "a note"'
    refused = pasted(world, repo, commit, tmp_path)
    assert refused.returncode == 1 and "E-CITE-PADDED" in refused.stderr, refused.stderr
    [line] = printed_nexts(refused.stderr)
    followed = [line]
    if line.startswith("tessr fix"):
        again = pasted(world, repo, line, tmp_path)
        followed += [text.strip()[len("next: "):] for text in again.stdout.splitlines()
                     if text.strip().startswith("next: ")]
        assert len(followed) == 2, f"next: {line}, which prints no next:\n{again.stdout}"
    pasted(world, repo, followed[-1], tmp_path)
    done = pasted(world, repo, commit, tmp_path)
    assert done.returncode == 0, f"followed {followed}\n{done.stderr}"
