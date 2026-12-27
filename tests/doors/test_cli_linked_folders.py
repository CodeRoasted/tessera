"""A folder that a command writes in, made a link by whoever wrote the branch: refused before a number is taken where it
leads out of the clone or into its git directory, followed inside the clone, where every path printed is the true one. What
is no link of a branch goes on as before: the account's own hooks folder, and a clone reached through a link."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from support.landedrepo import REGISTRIES
from support.leading import (CITES, DEC, NAMES, PROSE, ROWS_AND_NAMES, TASKS, changed, held, landing_place, led_out, moved,
                             standing)
from support.linked import Clone, outcome, way_out
from support.world import SYMLINKS, Result, write_lf, write_sitecustomize

pytestmark = SYMLINKS

CLIENTS = '\n[mcp]\nclients = ["claude-code"]\n'
VIEWS = 'schema = 1\n\n[views.all]\ninclude = ["dec"]\n'
HOOKS = ["post-merge", "post-rewrite", "pre-commit", "pre-merge-commit"]


def lacks(result: Result, link: str) -> list[str]:
    """What `result`, given as JSON, lacks of the refusal of the link `link`."""
    if result.code != 2:
        return [f"exit {result.code}, not 2: {outcome(result)}"]
    error = result.error()
    error = error[0] if isinstance(error, list) else error
    return [f"{field}: {error[field]!r}" for field, right in (
        ("code", error["code"] == "E-ENGINE-UNREACHABLE"), ("found", link in error["found"]),
        ("next", error["next"] == way_out(link, "folder"))) if not right]


def refused(clone: Clone, link: str, *commands: str) -> list[str]:
    """What is wrong with each of `commands`, none of which may write, take a number or miss the refusal of `link`."""
    wrong = []
    for command in commands:
        before = standing(clone)
        found = lacks(clone.run(*command.split(), "--json"), link) + moved(before, standing(clone))
        if found:
            wrong.append(f"tessr {command}: {found}")
    return wrong


def the_folder(clone: Clone) -> str:
    led_out(clone, DEC)
    return DEC


def one_higher(clone: Clone) -> str:
    led_out(clone, "docs")
    return "docs"


def a_link_to_a_link(clone: Clone) -> str:
    led_out(clone, "docs/hop")
    clone.link(DEC, "hop")
    return DEC


def a_link_to_a_link_one_higher(clone: Clone) -> str:
    led_out(clone, "docs")
    (clone.path / "docs").rename(clone.path / "hop")
    clone.link("docs", "hop")
    return "docs"


def up_and_out(clone: Clone) -> str:
    clone.link(DEC, "../../outside")
    return DEC


def to_nothing(clone: Clone) -> str:
    clone.link(DEC, clone.secret.parent / "missing/deeper")
    return DEC


def into_the_git_directory(clone: Clone) -> str:
    clone.link(DEC, "../.git")
    return DEC


def below_the_git_directory(clone: Clone) -> str:
    clone.link(DEC, "../.git/info/missing")
    return DEC


@pytest.mark.parametrize("how", ["on-the-disk", "committed"])
@pytest.mark.parametrize("shape", [the_folder, one_higher, a_link_to_a_link, a_link_to_a_link_one_higher, up_and_out,
                                   to_nothing, into_the_git_directory, below_the_git_directory])
def test_a_mint_through_a_link_that_leads_out_is_refused_before_a_number(world, shape, how):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    link = shape(clone)
    if how == "committed":
        clone.commit()
    wrong = refused(clone, link, "mint dec New", "mint dec New --provisional")
    assert not wrong, "\n".join(wrong)


SWAP = """
import os as _os, sys as _sys
def _swap(event, args, _done=[], _folder={folder!r}, _outside={outside!r}):
    if event != "open" or _done or not isinstance(args[0], (str, bytes, _os.PathLike)):
        return
    if (args[2] or 0) & _os.O_CREAT and "DEC-003-new" in _os.path.basename(_os.fsdecode(args[0])):
        _done.append(1)
        _os.rename(_folder, _folder + "-was")
        _os.symlink(_outside, _folder)
_sys.addaudithook(_swap)
"""
"""A `sitecustomize` that puts a link in the place of `folder` as the system is asked to create the new Entry's file in it:
after whatever judged the folder, and by whatever name the file is then opened."""


@pytest.mark.skipif(os.open not in os.supports_dir_fd, reason="this system names no file from an open folder: a folder "
    "swapped for a link while the file is written is followed there, and nothing refuses it")
def test_a_folder_that_becomes_a_link_as_its_file_is_created_leads_nothing_out(world):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    clone.run("system", "engine", "stop")
    outside, folder = clone.secret.parent, clone.path / DEC
    write_sitecustomize(world.root / "engine-starts-shim", SWAP.format(folder=str(folder), outside=str(outside)))
    before = held(outside)
    ran = clone.run("mint", "dec", "New")
    assert folder.is_symlink(), f"the folder was never swapped: {outcome(ran)}"
    assert changed(before, held(outside)) == [], outcome(ran)


@pytest.mark.parametrize("folder, commands", [
    (TASKS, ("mint tasks New", "mint tasks New --provisional")), (NAMES, ("mint lexicon Widget",))])
def test_a_row_is_written_in_no_folder_outside(world, folder, commands):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    led_out(clone, folder)
    wrong = refused(clone, folder, *commands)
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("path", ["docs/far", "docs/far/dec", "docs/far/deep/dec"])
def test_a_registry_is_moved_into_no_folder_outside(world, path):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    led_out(clone, "docs/far")
    clone.commit()
    wrong = refused(clone, "docs/far", f"registry move dec --path {path}")
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("there", ["there", "not-there"])
@pytest.mark.parametrize("link, to, place", [
    (".claude/skills", "../.agents/skills", ".agents/skills"),
    (".claude/skills", "../.agents/our skills", ".agents/our skills"), (".claude", "shared", "shared/skills")])
def test_the_skills_go_to_the_true_folder_and_the_line_printed_stages_them(world, link, to, place, there):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world, registries=REGISTRIES + ROWS_AND_NAMES + CLIENTS)
    if there == "there":
        write_lf_below(clone.path / place / "ours/SKILL.md", "Ours.\n")
    clone.link(link, to)
    clone.commit("our folder of skills")
    ran = clone.run("setup", "agents")
    assert ran.code == 0, outcome(ran)
    skills = [f"{place}/{name}/SKILL.md" for name in ("tessera", "tessera-map")]
    assert [name for name in skills if not (clone.path / name).is_file()] == []
    said = (ran.out + ran.err).splitlines()
    wrote = [line.removeprefix("wrote ") for line in said if line.startswith("wrote ")]
    [line] = [line.strip().removeprefix("next: ") for line in said if line.strip().startswith("next: git add ")]
    assert ([name for name in skills if name not in wrote], [name for name in wrote if name.startswith(f"{link}/")]) == \
        ([], []), wrote
    staged = clone.shell(line.partition("; ")[0])
    assert staged.returncode == 0, staged.stdout + staged.stderr
    assert (world.git(clone.path, "status", "--porcelain", "-uall"), os.readlink(clone.path / link)) == ("", to)
    committed = world.git(clone.path, "ls-tree", "-r", "-z", "--name-only", "HEAD").split("\0")
    assert [name for name in wrote if name not in committed] == []
    again = clone.run("setup", "agents")
    assert (again.code, world.git(clone.path, "status", "--porcelain", "-uall")) == (0, ""), outcome(again)


def write_lf_below(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_lf(path, text)


def viewed(world, link: str | None = None, to: str | Path | None = None) -> Clone:
    """A clone that can export the view `all`, `link` a link to `to`, and a file of its own at `docs/kept/ours.md`."""
    clone = landing_place(world, files={"views.toml": VIEWS, "docs/kept/ours.md": "Ours.\n"})
    if link is not None:
        clone.link(link, to)
        clone.commit()
    ran = clone.run("system", "identity")
    assert ran.code == 0, outcome(ran)
    return clone


def test_a_file_written_through_a_folder_of_the_clone_is_named_where_it_stands(world):
    # refs: AC-draft-32c1f8-6
    clone = viewed(world, "docs/again", "kept")
    ran = clone.run("kb", "export", "all", "--out", "docs/again/all.kb.zip")
    assert (ran.code, sorted(os.listdir(clone.path / "docs/kept"))) == \
        (0, ["all.kb.manifest.json", "all.kb.zip", "ours.md"]), outcome(ran)
    said = outcome(ran)
    assert (str(Path("docs/kept/all.kb.zip")) in ran.out, "docs/again" in said, str(Path("docs/again")) in said) == \
        (True, False, False), said


def named(value: object) -> list[str]:
    """Every text of a JSON answer."""
    if isinstance(value, dict):
        return [text for each in value.values() for text in named(each)]
    return [text for each in value for text in named(each)] if isinstance(value, list) else \
        [value] if isinstance(value, str) else []


def cited_from_a_linked_folder(world, command: str) -> tuple[Clone, str, tuple[str, str]]:
    """Two drafts, cited and linked to twice on one line of a file whose folder is then a link on the disk alone, so that
    git lists the file at both names; the text of that file, and the drafts' ids."""
    clone = landing_place(world)
    if command == "draft stop":
        assert clone.run("draft", "start").code == 0
    ids = [clone.run("mint", "dec", title, "--provisional", "--json").json()["id"] for title in ("Third", "Fourth")]
    first, second = ids
    text = (f"# Prose\n\nSee {first}, {second} and {first}, in [a file](../dec/{first}.md) or "
            f"[another](../dec/{second}.md).\n\nThen {second}.\n")
    write_lf(clone.path / CITES, text)
    clone.commit("two drafts, cited")
    (clone.path / PROSE).rename(clone.path / "docs/kept")
    clone.link(PROSE, "kept")
    return clone, text, (first, second)


@pytest.mark.parametrize("command", ["sync", "draft stop"])
def test_a_file_that_git_lists_at_two_names_is_rewritten_once_its_ids_whole(world, command):
    # refs: AC-draft-32c1f8-6
    clone, text, (first, second) = cited_from_a_linked_folder(world, command)
    planned = clone.run(*command.split(), "--plan", "--json").json()
    ran = clone.run(*command.split(), "--digest", planned.get("digest") or planned["sync"]["digest"])
    assert ran.code == 0, outcome(ran)
    for draft, number, title in ((first, 3, "third"), (second, 4, "fourth")):
        text = text.replace(f"{draft}.md", f"DEC-{number:03}-{title}.md").replace(draft, f"DEC-{number}")
    assert ((clone.path / "docs/kept/cites.md").read_text("utf-8"), os.readlink(clone.path / PROSE)) == (text, "kept")
    assert "draft-" not in text


@pytest.mark.parametrize("command", ["sync", "draft stop"])
@pytest.mark.parametrize("form", ["text", "json"])
@pytest.mark.parametrize("act", ["plan", "apply"])
def test_a_grant_names_the_files_of_a_linked_folder_where_they_stand(world, command, form, act):
    # refs: AC-draft-32c1f8-6
    clone, _, _ = cited_from_a_linked_folder(world, command)
    how = ["--json"] if form == "json" else []
    ran = clone.run(*command.split(), "--plan", *(["--json"] if act == "apply" else how))
    if act == "apply":
        planned = ran.json()
        ran = clone.run(*command.split(), "--digest", planned.get("digest") or planned["sync"]["digest"], *how)
    assert ran.code == 0, outcome(ran)
    said = named(ran.json()) if form == "json" else outcome(ran).splitlines()
    rewrites = [line for line in said if "rewrite " in line] if form == "text" else \
        [json.dumps(link) for link in (ran.json().get("sync") or ran.json()).get("links", [])]
    assert len(rewrites) == len(set(rewrites)), f"a rewrite is told twice: {rewrites}"
    assert ([line for line in said if f"{PROSE}/" in line], any("docs/kept/cites.md" in line for line in said)) == \
        ([], True), outcome(ran)


@pytest.mark.parametrize("name", ["all.kb.zip", "all.kb.manifest.json"])
@pytest.mark.parametrize("target", ["inside", "outside"])
def test_a_link_in_the_place_of_the_file_itself_is_replaced_and_its_target_kept(world, name, target):
    # refs: AC-draft-32c1f8-6
    clone = viewed(world, name, "docs/kept/ours.md" if target == "inside" else world.root / "outside/kept.md")
    kept = clone.path / "docs/kept"
    before = held(kept), held(clone.secret.parent)
    ran = clone.run("kb", "export", "all")
    assert (held(kept), held(clone.secret.parent)) == before, outcome(ran)
    assert (ran.code, (clone.path / name).is_symlink(), (clone.path / name).is_file()) == (0, False, True), outcome(ran)


def test_a_file_that_the_person_names_outside_the_clone_is_written_there(world):
    # refs: AC-draft-32c1f8-6
    clone = viewed(world)
    ran = clone.run("kb", "export", "all", "--out", str(clone.secret.parent / "all.kb.zip"))
    assert (ran.code, (clone.secret.parent / "all.kb.zip").is_file()) == (0, True), outcome(ran)


def test_the_accounts_own_hooks_folder_outside_the_clone_is_written_as_before(world):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    own = world.root / "own hooks"
    own.mkdir()
    world.git(clone.path, "config", "core.hooksPath", str(own))
    before = standing(clone)
    ran = clone.run("setup", "hooks")
    assert (ran.code, sorted(os.listdir(own)), moved(before, standing(clone))) == (0, HOOKS, []), outcome(ran)
    assert "tessr system pre-commit" in (own / "pre-commit").read_text("utf-8")


def test_a_clone_reached_through_a_link_serves_every_command(world):
    # refs: AC-draft-32c1f8-6
    clone = viewed(world)
    clone.run("system", "engine", "stop")
    (world.root / "elsewhere").mkdir()
    alias = world.root / "elsewhere/alias"
    os.symlink(clone.path, alias, target_is_directory=True)
    wrong = []
    for command, written in (
            ("check", None), ("mint dec New", f"{DEC}/DEC-003-new.md"), ("mint tasks Chore", f"{TASKS}/tasks.md"),
            ("mint lexicon Widget", f"{NAMES}/names.md"), ("mint dec Draft --provisional", DEC), ("fix", None),
            ("sync", DEC), ("setup hooks", None), ("setup converge", None), ("setup agents", ".claude/skills"),
            ("kb export all --out docs/kept/all.kb.zip", "docs/kept"), ("retire DEC-2 --by DEC-1", ".tessera"),
            ("draft start", ".tessera"), ("brief DEC-1", None), ("status", None)):
        before = held(clone.path)
        ran = world.tessr(alias, *command.split(), env={"PWD": str(alias)})
        after = changed(before, held(clone.path))
        if ran.code != 0 or written is not None and not any(name.startswith(written) for name in after):
            wrong.append(f"tessr {command}: {outcome(ran)}")
        clone.commit()
    ran = world.tessr(alias, "registry", "move", "dec", "--path", "docs/near", env={"PWD": str(alias)})
    if ran.code != 0 or not (clone.path / "docs/near/DEC-001-first.md").is_file():
        wrong.append(f"tessr registry move: {outcome(ran)}")
    assert not wrong, "\n".join(wrong)
    assert (alias.is_symlink(), sorted(os.listdir(alias.parent))) == (True, ["alias"])
