"""A Registry whose storage is reached through a link to a folder, or to a file, of the clone: git lists no file below a
link, so an Entry written there is one that nobody reads. The mint is refused before a number is taken, and its `next:`
line, done as printed, brings the Registry back with every number it had."""

from __future__ import annotations

import os
import subprocess

import pytest

from support.landedrepo import CONFIG, commit, configure, unhooked
from support.leading import (CITES, DEC, NAMES_FILE, TASKS_FILE, landing_place, moved, standing)
from support.linked import Clone, outcome
from support.world import SYMLINKS, Result, run_bounded, write_lf

pytestmark = SYMLINKS

PLAIN = {CITES: "# Prose\n\nSee DEC-1.1.\n"}


def named(path: str) -> str:
    """`path` in the words of a `next:`: between double quotes where it holds a space (ADR-26.2.24.14)."""
    return f'"{path}"' if " " in path else path


def declare(path: str, key: str) -> str:
    return (f'set path = "{path}" in [registries.{key}.storage] of {CONFIG}, commit it with every file of {named(path)}, land that '
            f"change on main, then run the command again")


def relocated(world, link: str, to: str, true: str, landed: bool = True) -> Clone:
    """A clone whose Default branch holds what stood at `link` at `true`, and a link to it, of the text `to`, in its
    place; with `landed` false the working tree alone holds both."""
    clone = landing_place(world, PLAIN, branch=None)
    (clone.path / true).parent.mkdir(parents=True, exist_ok=True)
    if landed:
        world.git(clone.path, "mv", link, true)
    else:
        os.rename(clone.path / link, clone.path / true)
    clone.link(link, to)
    if landed:
        land(clone, "the folder is a link")
    return clone


def land(clone: Clone, message: str) -> None:
    unhooked(clone.world, clone.path, message, push=True)
    clone.world.git(clone.path, "fetch", "-q")


def refusal(clone: Clone, command: str, *names: str) -> tuple[Result, dict]:
    """What `command` is refused with, in a clone that it leaves as it was; `found` names each of `names`."""
    before = standing(clone)
    result = clone.run(*command.split(), "--json")
    assert (result.code != 0, moved(before, standing(clone))) == (True, []), outcome(result)
    error = result.error()
    error = error[0] if isinstance(error, list) else error
    assert [name for name in names if name not in error["found"]] == [], error
    return result, error


SHAPES = {"a-folder": (DEC, "kept", "docs/kept", "docs/kept"),
          "a-space": (DEC, "kept here", "docs/kept here", "docs/kept here"),
          "one-higher": ("docs", "documents", "documents", "documents/dec"),
          "elsewhere": (DEC, "../decisions/of/ours", "decisions/of/ours", "decisions/of/ours")}


@pytest.mark.parametrize("landed", [True, False], ids=["landed", "on-the-disk"])
@pytest.mark.parametrize("link, to, true, declared", SHAPES.values(), ids=SHAPES)
def test_a_mint_through_a_link_to_a_folder_of_the_clone_names_the_folder_to_declare(world, link, to, true, declared, landed):
    # refs: AC-draft-32c1f8-7
    clone = relocated(world, link, to, true, landed)
    for command in ("mint dec New", "mint dec New --provisional", "mint dec New --also Newer",
                    "registry move dec --path new/dec"):
        result, error = refusal(clone, command, link, true)
        assert (result.code, error["code"], error["next"]) == (1, "E-CONVERGE-PATH", declare(declared, "dec")), command


def test_a_link_to_a_link_of_the_clone_names_the_folder_at_its_end(world):
    # refs: AC-draft-32c1f8-7
    clone = relocated(world, DEC, "hop", "docs/kept")
    clone.link("docs/hop", "kept")
    land(clone, "a link to a link")
    result, error = refusal(clone, "mint dec New", DEC, "docs/kept")
    assert (result.code, error["code"], error["next"]) == (1, "E-CONVERGE-PATH", declare("docs/kept", "dec"))


@pytest.mark.parametrize("landed", [True, False], ids=["landed", "on-the-disk"])
@pytest.mark.parametrize("folder", ["kept", "kept here"])
def test_the_line_done_as_printed_brings_every_number_back(world, folder, landed):
    # refs: AC-draft-32c1f8-7
    clone = relocated(world, DEC, folder, f"docs/{folder}", landed)
    _, error = refusal(clone, "mint dec New")
    setting, _, rest = error["next"].partition(f" in [registries.dec.storage] of {CONFIG}, ")
    assert rest == f"commit it with every file of {named(f'docs/{folder}')}, land that change on main, then run the command again", error
    configure(clone.path, f'path = "{DEC}"', setting.removeprefix("set "))
    done = commit(world, clone.path, "the true folder declared")
    assert done.returncode == 0, done.stdout
    world.git(clone.path, "push", "-q", "--no-verify", "origin", "HEAD:main")
    world.git(clone.path, "fetch", "-q")
    checked = clone.run("check")
    assert checked.code == 0, outcome(checked)
    bound = [clone.run("resolve", f"DEC-{number}", "--json").json()["path"] for number in (1, 2)]
    assert bound == [f"docs/{folder}/DEC-001-first.md", f"docs/{folder}/DEC-002-second.md"]
    minted = clone.run("mint", "dec", "New", "--json")
    assert (minted.code, (clone.path / f"docs/{folder}/DEC-003-new.md").is_file()) == (0, True), outcome(minted)


FILES = {"rows": (TASKS_FILE, "docs/tasks/real.md", ("mint tasks New", "mint tasks New --provisional"),
                  f"in [registries.tasks.storage] of {CONFIG}, "),
         "names": (NAMES_FILE, "docs/names/real.md", ("mint lexicon Widget",), CONFIG)}


@pytest.mark.parametrize("file, true, commands, line", FILES.values(), ids=FILES)
def test_a_file_of_rows_that_is_a_link_is_refused_and_its_true_file_declared(world, file, true, commands, line):
    # refs: AC-draft-32c1f8-7
    clone = relocated(world, file, "real.md", true)
    for command in commands:
        result, error = refusal(clone, command, file, true)
        assert (result.code, error["code"], f'"{true}"' in error["next"], line in error["next"]) == \
            (1, "E-CONVERGE-PATH", True, True), error
    configure(clone.path, f'"{file}"', f'"{true}"')
    land(clone, "the true file declared")
    checked = clone.run("check")
    assert checked.code == 0, outcome(checked)
    before = (clone.path / true).read_bytes()
    minted = clone.run(*commands[0].split())
    after = (clone.path / true).read_bytes()
    assert (minted.code, len(after) > len(before), os.readlink(clone.path / file)) == (0, True, "real.md"), outcome(minted)


@pytest.mark.parametrize("file, command", [(TASKS_FILE, "mint tasks New"), (TASKS_FILE, "mint tasks New --provisional"),
                                           (NAMES_FILE, "mint lexicon Widget")])
def test_a_file_of_rows_that_is_a_link_out_of_the_clone_is_refused_unread(world, file, command):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone = landing_place(world)
    clone.secret.write_bytes((clone.path / file).read_bytes())
    clone.link(file, clone.secret)
    result, error = refusal(clone, command, file)
    assert (result.code, error["code"]) == (2, "E-ENGINE-UNREACHABLE"), error


def test_a_registry_is_moved_into_no_folder_reached_through_a_link(world):
    # refs: AC-draft-32c1f8-7
    clone = landing_place(world, {**PLAIN, "docs/kept/ours.md": "Ours.\n"})
    clone.link("docs/far", "kept")
    clone.commit()
    result, error = refusal(clone, "registry move dec --path docs/far/dec", "docs/far", "docs/kept")
    assert (result.code, error["code"], "docs/kept/dec" in error["next"]) == (1, "E-CONVERGE-PATH", True), error


def pasted(clone: Clone, line: str) -> subprocess.CompletedProcess:
    """The command that a `next:` begins with, run in a shell as printed."""
    return run_bounded(["sh", "-c", line.partition(", ")[0]], cwd=clone.path, env=clone.world.env, capture_output=True, encoding="utf-8")


def recorded_as_a_link(clone: Clone, text: str) -> str:
    """The index's entry of the tasks file made a link of the text `text`: that entry."""
    world, spare = clone.world, clone.world.root / "text"
    write_lf(spare, text)
    world.git(clone.path, "update-index", "--cacheinfo", f"120000,{world.git(clone.path, 'hash-object', '-w', str(spare))},{TASKS_FILE}")
    return world.git(clone.path, "ls-files", "-s", TASKS_FILE)


@pytest.mark.parametrize("staged", ["true.md", "other.md"], ids=["as-committed", "staged-since"])
@pytest.mark.parametrize("rows", [False, True], ids=["its-text", "the-reader-s-rows"])
def test_the_line_that_has_git_forget_a_link_loses_no_text_of_the_reader(world, staged, rows):
    # refs: AC-draft-32c1f8-7, ADR-26.2.24.2
    """It leaves the file, and git refuses it where the index alone holds a text. Nothing smaller serves: git keeps the plain
    file a link when it is added."""
    clone = landing_place(world)
    path = clone.path / TASKS_FILE
    ours = path.read_text(encoding="utf-8") + "\nWritten by the reader.\n"
    world.git(clone.path, "config", "core.symlinks", "false")
    write_lf(path, "true.md")
    recorded_as_a_link(clone, "true.md")
    unhooked(world, clone.path, "the file is a link")
    write_lf(path, ours if rows else staged)
    write_lf(clone.path / "other.txt", "Staged too.\n")
    world.git(clone.path, "add", "other.txt", TASKS_FILE)
    assert world.git(clone.path, "ls-files", "-s", TASKS_FILE).startswith("120000 "), "added, it is still a link"
    entry = recorded_as_a_link(clone, staged)
    held = path.read_bytes()
    _, error = refusal(clone, "mint tasks New", TASKS_FILE)
    ran = pasted(clone, error["next"])
    alone = staged == "other.md" and rows
    assert (ran.returncode != 0, world.git(clone.path, "ls-files", "-s", TASKS_FILE)) == (alone, entry if alone else ""), ran
    assert path.read_bytes() == held and world.git(clone.path, "ls-files", "other.txt") == "other.txt"
    if not alone:
        write_lf(path, ours)
        assert clone.run("mint", "tasks", "New").code == 0
        world.git(clone.path, "add", TASKS_FILE)
        assert world.git(clone.path, "ls-files", "-s", TASKS_FILE).startswith("100644 ")
        assert "Written by the reader." in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("file, command, line", [
    (TASKS_FILE, "mint tasks New", "New"), (TASKS_FILE, "mint tasks New --provisional", "New"),
    (NAMES_FILE, "mint lexicon Widget", "Widget"), (NAMES_FILE, f"mint lexicon Widget --in {NAMES_FILE}", "Widget")])
def test_a_file_of_rows_that_git_records_as_a_link_takes_no_row_where_it_is_written_as_a_plain_file(world, file, command, line):
    # refs: AC-draft-32c1f8-7
    """As git does on Windows for an account that makes no link: no link stands on the disk, and git reads no row there."""
    clone = landing_place(world)
    rows = (clone.path / file).read_text(encoding="utf-8")
    world.git(clone.path, "config", "core.symlinks", "false")
    write_lf(clone.path / file, "true.md")
    written = world.git(clone.path, "hash-object", "-w", file)
    world.git(clone.path, "update-index", "--cacheinfo", f"120000,{written},{file}")
    unhooked(world, clone.path, "the file is a link")
    assert (world.git(clone.path, "status", "--porcelain"), (clone.path / file).is_symlink()) == ("", False), "the premise"
    result, error = refusal(clone, command, file, "link")
    assert (result.code, error["code"]) == (1, "E-CONVERGE-PATH"), error
    assert error["next"].startswith(f"git rm --cached {file}, put the rows in {file} itself, "), error["next"]
    pasted(clone, error["next"])
    write_lf(clone.path / file, rows)
    again = clone.run(*command.split())
    assert again.code == 0 and line in (clone.path / file).read_text(encoding="utf-8"), outcome(again)


@pytest.mark.skipif(os.name == "nt", reason="git writes a link as a plain file there, whose rows no reader finds")
@pytest.mark.parametrize("staged", [False, True], ids=["on-the-disk", "staged"])
@pytest.mark.parametrize("file, commands, lines", [
    (TASKS_FILE, ("mint tasks New", "mint tasks Newer --provisional"), ("New", "Newer")),
    (NAMES_FILE, ("mint lexicon Widget", f"mint lexicon Gadget --in {NAMES_FILE}"), ("Widget", "Gadget"))])
def test_a_plain_file_put_in_the_place_of_a_link_takes_rows_where_check_reads_them(world, file, commands, lines, staged):
    # refs: AC-draft-32c1f8-7
    clone = landing_place(world)
    path = clone.path / file
    rows = path.read_text(encoding="utf-8")
    path.rename(path.with_name("true.md"))
    clone.link(file, "true.md")
    clone.commit()
    path.unlink()
    write_lf(path, rows)
    if staged:
        world.git(clone.path, "add", file)
    judged = clone.run("check")
    assert judged.code == 0, outcome(judged)
    for command, line in zip(commands, lines):
        ran = clone.run(*command.split())
        assert ran.code == 0 and line in path.read_text(encoding="utf-8"), outcome(ran)
    judged = clone.run("check")
    assert judged.code == 0, outcome(judged)
