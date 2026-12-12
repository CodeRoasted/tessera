"""The Tessera clones below a folder that is no Tessera clone (ADR-37.2.2): the search `client.clones_below` reads, the
refusals a door gives when it finds several or reads past its bound (AC-555), and `E-CONFIG-SOURCE`'s `next:` line,
read from what the `HEAD` commit holds (AC-557)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from support.hint import unhurried_hint
from support.mcp import Mcp
from support.world import local_repo_with, write_lf
from tessr.doors import client

REGISTRIES = """\
schema = 14

[project]
name = "{name}"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"
"""
DOC_1 = {"docs/doc/DOC-1.md": "# DOC-1 — One\n\nThe body.\n"}
RESTORE_NEXT = "restore the file: git checkout HEAD -- .tessera/registries.toml"
UNDECLARED_NEXT = ("if the project has a clone elsewhere: run the command inside it; "
                   "if this repository is the project: tessr init")
SEARCH_ENTRIES = 10_000
"""The search's bound, as ADR-37.2.2 decides it: a literal, so that a change of the build's constant fails here."""
NAMED_CLONES = 10
HOOK_PROMPT = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "how does the Ledger work"}).encode()


def bare_clone(world, path: Path, name: str) -> Path:
    """A Tessera clone no command has read: a git repository whose one commit holds its configuration, project `name`,
    and `DOC-1`. A door that reads it would start its engine, and write its runtime under `.git/tessera`."""
    path.mkdir(parents=True)
    world.git(path, "init", "-q", "-b", "main")
    world.write_config(path, REGISTRIES.format(name=name), remote="")
    for rel, text in DOC_1.items():
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(path / rel, text)
    world.commit_all(path, "configuration")
    return path


def unread(*clones: Path) -> list[str]:
    """The clones of `clones` whose engine ran: those holding the runtime an engine writes."""
    return [str(clone) for clone in clones if (clone / ".git/tessera").exists()]


def refusal(world, folder: Path, *argv: str) -> dict:
    """The one refusal `tessr <argv> --json` run in `folder` answers, its exit 1: the door's own is one object, the
    engine's a list of one."""
    result = world.tessr(folder, *argv, "--json")
    assert result.code == 1, f"tessr {' '.join(argv)} in {folder}: exit {result.code}\n{result.out}{result.err}"
    error = result.error()
    if isinstance(error, list):
        assert len(error) == 1, error
        error = error[0]
    return error


# -- The search -----------------------------------------------------------------------------------------------------

def mark_clone(path: Path, git_file: bool = False) -> None:
    """`path` made a Tessera clone as the search sees one, with no git behind it: a configuration file, and `.git` a
    directory, or a file as a linked worktree's."""
    (path / ".tessera").mkdir(parents=True)
    (path / ".tessera/registries.toml").write_bytes(b"")
    if git_file:
        (path / ".git").write_bytes(b"gitdir: elsewhere\n")
    else:
        (path / ".git").mkdir()


def test_search_finds_clones_one_and_two_levels_down_in_byte_order(tmp_path):
    """Byte order of the whole path: `a-b` before `a/c`, though the walk reads `a` before `a-b`."""
    for rel in ("widget", "group/gizmo", "Zeta", "group/a-b", "a/c", "a-b"):
        mark_clone(tmp_path / rel)
    mark_clone(tmp_path / "wt", git_file=True)
    assert client.clones_below(tmp_path) == ["Zeta", "a-b", "a/c", "group/a-b", "group/gizmo", "widget", "wt"]


def test_search_skips_what_is_no_candidate(tmp_path):
    """A dot-name, 3 levels down, inside a candidate, through a symbolic link, a directory with no configuration
    file, one whose configuration file is a directory, and one whose `.git` is missing are not found."""
    mark_clone(tmp_path / "widget")
    mark_clone(tmp_path / ".hidden/gizmo")
    mark_clone(tmp_path / "deep/a/b/gizmo")
    mark_clone(tmp_path / "widget/vendor/gizmo")
    mark_clone(tmp_path / "group/.dot")
    (tmp_path / "other/.git").mkdir(parents=True)
    (tmp_path / "odd/.tessera/registries.toml").mkdir(parents=True)
    (tmp_path / "odd/.git").mkdir()
    (tmp_path / "nogit/.tessera").mkdir(parents=True)
    (tmp_path / "nogit/.tessera/registries.toml").write_bytes(b"")
    try:
        os.symlink(tmp_path / "widget", tmp_path / "alias", target_is_directory=True)
        os.symlink(tmp_path / "widget", tmp_path / "group/alias", target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"this machine makes no symbolic link: {exc}")
    assert client.clones_below(tmp_path) == ["widget"]


def test_search_bound_counts_every_entry_read(tmp_path):
    """The folder's entries and those of each level-1 directory that is no clone count, dot-names among them; a
    clone's inside does not. At the bound the search answers; one entry past it, it answers None."""
    mark_clone(tmp_path / "widget")
    for name in ("a", "b", "c"):
        (tmp_path / "widget" / name).write_bytes(b"")
    many = tmp_path / "many"
    many.mkdir()
    (many / ".dot").write_bytes(b"")
    for number in range(SEARCH_ENTRIES - 3):
        (many / f"f{number}").write_bytes(b"")
    assert client.clones_below(tmp_path) == ["widget"], "2 entries in the folder, 9 998 in many: at the bound"
    (many / "one-more").write_bytes(b"")
    assert client.clones_below(tmp_path) is None, "10 001 entries read: past the bound"


def test_search_bound_holds_at_level_one(tmp_path):
    for number in range(SEARCH_ENTRIES + 1):
        (tmp_path / f"f{number}").write_bytes(b"")
    assert client.clones_below(tmp_path) is None


def test_search_of_an_unreadable_or_missing_folder_finds_nothing(tmp_path):
    assert client.clones_below(tmp_path / "missing") == []


# -- Several clones, a folder too wide: AC-555's refusals -------------------------------------------------------------

def test_root_several_clones_are_refused_naming_them(world):
    ws3 = world.root / "ws3"
    clones = [bare_clone(world, ws3 / rel, rel.rsplit("/", 1)[-1]) for rel in ("widget", "gadget", "group/gizmo")]
    error = refusal(world, ws3, "brief", "DOC-1")
    assert (error["code"], error["location"], error["found"], error["next"]) == (
        "E-ROOT-CLONES", str(ws3), "gadget, group/gizmo, widget",
        "run the command inside the clone it is about, one of: gadget, group/gizmo, widget"), error
    text = world.tessr(ws3, "brief", "DOC-1")
    assert text.code == 1 and "E-ROOT-CLONES" in text.err and text.out == "", text
    assert unread(*clones) == [], "no engine is started in any clone"


def test_root_at_most_ten_names_then_a_count(world):
    folder = world.root / "dozen"
    for number in range(1, 13):
        bare_clone(world, folder / f"c{number:02}", f"c{number:02}")
    error = refusal(world, folder, "brief", "DOC-1")
    names = ", ".join(f"c{number:02}" for number in range(1, NAMED_CLONES + 1)) + " (+2 more)"
    assert (error["code"], error["found"]) == ("E-ROOT-CLONES", names), error
    assert error["next"].endswith(f"one of: {names}"), error


def test_root_worktrees_of_one_repository_are_several_clones(world):
    folder = world.root / "wts"
    widget = bare_clone(world, folder / "widget", "widget")
    world.git(widget, "worktree", "add", "-q", "-b", "side", str(folder / "widget-wt"))
    error = refusal(world, folder, "brief", "DOC-1")
    assert (error["code"], error["found"]) == ("E-ROOT-CLONES", "widget, widget-wt"), error


def test_root_one_clone_below_is_refused_as_before(world):
    """One clone below a folder that is no git working tree: the command is refused `E-GIT`, as in any folder outside
    a clone, and the clone is not read."""
    ws = world.root / "ws"
    widget = bare_clone(world, ws / "widget", "widget")
    result = world.tessr(ws, "brief", "DOC-1", "--json")
    error = result.error()
    assert (result.code, error["code"], error["location"], error["message"]) == (
        2, "E-GIT", str(ws), "not inside a git working tree"), result
    assert unread(widget) == []


def test_root_a_clone_whose_configuration_is_not_committed_yet_is_read(world):
    """A working tree whose configuration file is written and not committed, as `tessr init` leaves it, is its own
    clone: the clones below it are not searched."""
    repo = world.repo("fresh")
    world.write_config(repo, REGISTRIES.format(name="fresh"), remote="")
    for rel in ("widget", "gadget"):
        bare_clone(world, repo / rel, rel)
    result = world.tessr(repo, "status", "--json")
    assert "E-ROOT-CLONES" not in result.out, result


def test_root_every_command_needing_a_clone_is_refused_but_init_and_setup(world):
    """A write and the engine's own commands are refused too, since no clone is chosen; `init` and `setup` act on the
    folder's own repository, here none, and are refused `E-GIT` as before."""
    ws3 = world.root / "ws3"
    for rel in ("widget", "gadget"):
        bare_clone(world, ws3 / rel, rel)
    for argv in (("status",), ("check",), ("resolve", "DOC-1"), ("mint", "doc", "Next step"),
                 ("system", "engine", "status"), ("system", "hint", "Ledger")):
        assert refusal(world, ws3, *argv)["code"] == "E-ROOT-CLONES", argv
    for argv in (("init", "--plan"), ("setup", "validate")):
        result = world.tessr(ws3, *argv, "--json")
        assert (result.code, result.error()["code"]) == (2, "E-GIT"), (argv, result)


def test_root_the_hint_stays_silent_and_the_mcp_door_refuses(world):
    ws3 = world.root / "ws3"
    for rel in ("widget", "gadget", "group/gizmo"):
        bare_clone(world, ws3 / rel, rel.rsplit("/", 1)[-1])
    hooked = world.tessr(ws3, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world), stdin=HOOK_PROMPT)
    assert (hooked.code, hooked.out, hooked.err) == (0, "", ""), hooked
    door = Mcp(world, ws3)
    answer = door.initialized
    assert answer["error"]["code"] == -32000 and answer["error"]["data"]["error"]["code"] == "E-ROOT-CLONES", answer
    assert door.close() == 1


def test_root_the_bound_is_ten_thousand_entries(world):
    big = world.root / "big"
    bare_clone(world, big / "widget", "widget")
    bare_clone(world, big / "gadget", "gadget")
    many = big / "many"
    many.mkdir()
    for number in range(SEARCH_ENTRIES - 3):
        (many / f"f{number:04}").write_bytes(b"")
    assert refusal(world, big, "brief", "DOC-1")["code"] == "E-ROOT-CLONES", "10 000 entries read: the search answers"
    (many / "one-more").write_bytes(b"")
    error = refusal(world, big, "brief", "DOC-1")
    assert (error["code"], error["location"], error["next"]) == (
        "E-ROOT-WIDE", str(big), "run the command inside the project's clone"), error
    assert "10 000 entries" in error["message"], error
    assert unread(big / "widget", big / "gadget") == []


# -- AC-557 ---------------------------------------------------------------------------------------------------------

def test_ac557_a_repository_that_never_declared_registries(world):
    sp0 = world.repo("sp0")
    write_lf(sp0 / "README.md", "A repository.\n")
    world.commit_all(sp0, "readme")
    error = refusal(world, sp0, "brief", "DOC-1")
    assert (error["code"], error["next"]) == ("E-CONFIG-SOURCE", UNDECLARED_NEXT), error
    text = world.tessr(sp0, "brief", "DOC-1")
    assert text.code == 1 and "restore" not in text.err and "again" not in text.err, text.err


def test_ac557_a_clone_whose_file_was_deleted_is_not_looked_past(world):
    widget = local_repo_with(world, DOC_1, registries=REGISTRIES.format(name="widget"), name="widget",
                             adopt=("docs/doc",))
    bare_clone(world, widget / "vendor/gizmo", "gizmo")
    bare_clone(world, widget / "vendor/gadget", "gadget")
    (widget / ".tessera/registries.toml").unlink()
    error = refusal(world, widget, "brief", "DOC-1")
    assert (error["code"], error["next"]) == ("E-CONFIG-SOURCE", RESTORE_NEXT), error
    assert unread(widget / "vendor/gizmo", widget / "vendor/gadget") == [], "no clone below is read, nor searched for"
    world.git(widget, "checkout", "HEAD", "--", ".tessera/registries.toml")
    restored = world.tessr(widget, "brief", "DOC-1", "--json")
    assert restored.code == 0 and "error" not in restored.json() and '"DOC-1"' in restored.out, restored
