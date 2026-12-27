"""A link on the way to a document, below the folder where its Registry keeps them: every folder of every document that a
command will write or move is judged before the first number and before the first file. And where the way goes through the
clone's own root, or changes while the command runs."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from support.failingwrites import FailingWrites
from support.landedrepo import CONFIG, MOVES, REGISTRIES, unhooked, write
from support.leading import (CITES, DEC, ROWS_AND_NAMES, TASKS, TASKS_FILE, changed, held, landing_place, ledgers, moved,
                             standing)
from support.linked import Clone, outcome, way_out
from support.question import at_a_console
from support.world import SYMLINKS, Result, World, write_sitecustomize

pytestmark = SYMLINKS

PLAIN = 'file_name = "{PREFIX}-{n:03}-{title}.md"'
OWN_FOLDER, SHARED_FOLDER = "{n}-{title}/README.md", "accepted/{PREFIX}-{n:03}-{title}.md"
"""A template that gives each document a folder of its own, and one that keeps them all in one folder below the storage."""
SHAPES = {OWN_FOLDER: ("docs/dec/1-first/README.md", "docs/dec/2-second/README.md"),
          SHARED_FOLDER: ("docs/dec/accepted/DEC-001-first.md", "docs/dec/accepted/DEC-002-second.md")}
OUT, MISSING, NOTHING, GIT, INSIDE = "out", "missing", "nothing", "git", "inside"
WAYS = (OUT, MISSING, NOTHING, GIT, INSIDE)
UNREACHABLE, CONVERGE = (2, "E-ENGINE-UNREACHABLE"), (1, "E-CONVERGE-PATH")


UNSTARTED = f"""
[registries.aa]
prefix = "AA"
title = "First"
counter_start = 1

[registries.aa.storage]
kind = "directory"
path = "docs/aa"
file_name = "{OWN_FOLDER}"
"""


def templated(world: World, template: str, branch: str | None = "work") -> Clone:
    first = SHAPES[template][0].removeprefix("docs/")
    return landing_place(world, {CITES: f"# Prose\n\nSee DEC-1.1 and [the first](../{first}).\n"},
                         (REGISTRIES + ROWS_AND_NAMES).replace(PLAIN, f'file_name = "{template}"'), branch, SHAPES[template])


def lead(clone: Clone, link: str, way: str) -> None:
    """`link`, a folder of the clone, become a link that leads `way`, and committed; what it held is where it leads."""
    place, up = clone.path / link, "../" * link.count("/")
    away = {OUT: clone.secret.parent / "away", INSIDE: clone.path / "docs/kept"}.get(way)
    if away is not None:
        if place.is_dir():
            shutil.move(place, away)
        else:
            write(away, {"kept.txt": "Kept.\n"})
    clone.link(link, {OUT: away, INSIDE: f"{up}docs/kept", GIT: f"{up}.git/info", NOTHING: clone.secret.parent / "gone",
                      MISSING: f"nowhere/../{up}../outside/new"}[way])
    clone.commit()


def error_of(result: Result) -> dict:
    error = result.error()
    return error[0] if isinstance(error, list) else error


def refused(clone: Clone, link: str, way: str, act) -> None:
    """`act` changes nothing, takes no number, and is refused for `link`, with the way out that serves it there."""
    before = standing(clone)
    result = act(clone)
    after = moved(before, standing(clone))
    assert after == [], f"{after}; {outcome(result)}"
    error = error_of(result)
    assert (result.code, error["code"]) == (CONVERGE if way == INSIDE else UNREACHABLE), error
    assert (link in error["found"], error["next"]) == (True, way_out(link, "folder")), error
    assert "/any" not in outcome(result), "a refusal names a file that is not there"


def typed(*argv: str):
    return lambda clone: clone.run(*argv, "--json")


def confirmed(*argv: str):
    """`argv` with the digest of its plan, both in the tree as it stands; the plan's answer where it is refused itself."""
    def act(clone: Clone) -> Result:
        planned = clone.run(*argv, "--plan", "--json")
        answer = planned.json()
        digest = answer.get("digest") or answer.get("sync", {}).get("digest")
        return clone.run(*argv, "--digest", digest, "--json") if digest else planned
    return act


def folder_again(clone: Clone, link: str) -> None:
    """The way out, done: `link` a folder of the clone, which holds what the link led to in it."""
    place = clone.path / link
    led = Path(os.path.realpath(place))
    place.unlink()
    if led.is_dir() and led.is_relative_to(os.path.realpath(clone.path)) and ".git" not in led.parts:
        shutil.move(led, place)
    else:
        place.mkdir()
    clone.commit()


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("template, link", [(OWN_FOLDER, "docs/dec/3-third"), (SHARED_FOLDER, "docs/dec/accepted")],
                         ids=["own", "shared"])
def test_a_mint_judges_the_folder_of_its_own_document(world, template, link, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone = templated(world, template)
    lead(clone, link, way)
    refused(clone, link, way, typed("mint", "dec", "Third"))
    folder_again(clone, link)
    done = clone.run("mint", "dec", "Third", "--json")
    assert (done.code, done.json()["id"], (clone.path / done.json()["path"]).is_file()) == (0, "DEC-3", True), outcome(done)


@pytest.mark.parametrize("way", WAYS)
def test_a_mint_of_two_judges_both_before_the_first_number(world, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone = templated(world, OWN_FOLDER)
    lead(clone, "docs/dec/4-fourth", way)
    refused(clone, "docs/dec/4-fourth", way, typed("mint", "dec", "Third", "--also", "Fourth"))


def unstarted(world: World, way: str) -> tuple[Clone, str]:
    """A clone whose landed Registry `aa` has no Ledger yet and holds one draft, and the folder of its first document, a
    link that leads `way`."""
    clone = landing_place(world, {"docs/aa/notes.txt": "Kept.\n"}, branch=None)
    write(clone.path, {CONFIG: (clone.path / CONFIG).read_text("utf-8") + UNSTARTED})
    unhooked(world, clone.path, "a Registry whose numbers nobody started", push=True)
    world.git(clone.path, "fetch", "-q")
    world.git(clone.path, "switch", "-q", "-c", "work")
    assert clone.run("draft", "start").code == 0
    assert clone.run("mint", "aa", "New", "--provisional").code == 0
    lead(clone, "docs/aa/1-new", way)
    return clone, "docs/aa/1-new"


@pytest.mark.parametrize("way", [OUT, INSIDE])
@pytest.mark.parametrize("command", ["mint aa New", "mint aa New --plan", "sync", "sync --plan", "draft stop",
                                     "draft stop --plan"])
def test_the_folder_of_a_first_document_is_judged_before_its_ledger_is_started(world, command, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone, link = unstarted(world, way)
    if not command.startswith("draft"):
        (clone.path / MOVES).unlink()
        clone.commit()
    refused(clone, link, way, typed(*command.split()))
    assert "refs/tessera/alloc/aa" not in ledgers(clone)


@pytest.mark.parametrize("way", [OUT, INSIDE])
def test_the_owner_is_asked_to_start_no_ledger_for_a_folder_that_is_refused(world, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone, link = unstarted(world, way)
    ran = at_a_console(world, clone.path, "draft", "stop", typed="y\n")
    assert (ran.code != 0, "[y/N]" in outcome(ran), way_out(link, "folder") in ran.err) == (True, False, True), \
        outcome(ran)
    assert "refs/tessera/alloc/aa" not in ledgers(clone)


@pytest.mark.parametrize("command", ["mint dec Third", "sync"])
@pytest.mark.parametrize("way", [OUT, INSIDE])
def test_a_number_that_another_clone_takes_meanwhile_is_judged_again_before_it_is_granted(world, command, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone, remote, ref = templated(world, OWN_FOLDER), world.root / "remote.git", "refs/tessera/alloc/dec"
    was = world.git(remote, "rev-parse", ref)
    other = world.clone(remote, "other")
    assert world.tessr(other, "mint", "dec", "Another").code == 0
    taken = world.git(remote, "rev-parse", ref)
    world.git(remote, "update-ref", ref, was)
    if command == "sync":
        assert clone.run("mint", "dec", "Third", "--provisional").code == 0
    lead(clone, "docs/dec/4-third", way)
    clone.run("system", "engine", "stop")
    faults = FailingWrites(world)
    world.env.update(faults.env)
    faults.arm(clone.path, race=(remote, ref, taken))
    before = standing(clone)
    result = clone.run(*command.split(), "--json")
    after = [what for what in moved(before, standing(clone)) if not what.startswith("the ledgers: ")]
    assert (result.code != 0, after, world.git(remote, "rev-parse", ref)) == (True, [], taken), outcome(result)
    assert error_of(result)["next"] == way_out("docs/dec/4-third", "folder"), outcome(result)


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("command", ["sync", "draft stop"])
def test_a_grant_judges_every_draft_before_the_first_number(world, command, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone = templated(world, OWN_FOLDER)
    if command == "draft stop":
        assert clone.run("draft", "start").code == 0
    for title in ("Third", "Fourth"):
        assert clone.run("mint", "dec", title, "--provisional").code == 0
    lead(clone, "docs/dec/4-fourth", way)
    refused(clone, "docs/dec/4-fourth", way, confirmed(*command.split()))
    folder_again(clone, "docs/dec/4-fourth")
    done = confirmed(*command.split())(clone)
    assert (done.code, (clone.path / "docs/dec/4-fourth/README.md").is_file()) == (0, True), outcome(done)


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("folder", ["docs/dec", "docs/new"])
def test_a_registry_move_judges_every_document_before_the_first_file(world, folder, way):
    # refs: AC-draft-32c1f8-6, AC-draft-32c1f8-7
    clone = landing_place(world)
    link = f"{folder}/2-second"
    lead(clone, link, way)
    argv = ("registry", "move", "dec", *(() if folder == DEC else ("--path", folder)), "--template", OWN_FOLDER)
    refused(clone, link, way, typed(*argv))
    folder_again(clone, link)
    done = clone.run(*argv)
    assert (done.code, (clone.path / link / "README.md").is_file()) == (0, True), outcome(done)
    checked = clone.run("check")
    assert checked.code == 0, outcome(checked)


# -- a true folder that no declaration can name, and the clone's own root --------------------------------------------

def the_root(clone: Clone) -> str:
    for name in os.listdir(clone.path / DEC):
        (clone.path / DEC / name).rename(clone.path / name)
    return ".."


def a_quoted_name(clone: Clone) -> str:
    (clone.path / DEC).rename(clone.path / 'docs/ke"pt')
    return 'ke"pt'


def two_lines(clone: Clone) -> str:
    (clone.path / DEC).rename(clone.path / "docs/kept\nhere")
    return "kept\nhere"


def another_repository(clone: Clone) -> str:
    (clone.path / "docs/nested").mkdir()
    clone.world.git(clone.path / "docs/nested", "init", "-q")
    (clone.path / DEC).rename(clone.path / "docs/nested/dec")
    return "nested/dec"


NAMED_ON_WINDOWS = pytest.mark.skipif(os.name == "nt", reason="Windows makes no folder of such a name")


@pytest.mark.parametrize("true", [the_root, pytest.param(a_quoted_name, marks=NAMED_ON_WINDOWS),
                                  pytest.param(two_lines, marks=NAMED_ON_WINDOWS), another_repository])
def test_a_storage_that_no_declaration_can_name_is_made_a_folder_again(world, true):
    # refs: AC-draft-32c1f8-7
    clone = landing_place(world)
    to = true(clone)
    shutil.rmtree(clone.path / DEC, ignore_errors=True)
    clone.link(DEC, to)
    for argv in (("mint", "dec", "New"), ("mint", "dec", "New", "--provisional")):
        refused(clone, DEC, INSIDE, typed(*argv))


@pytest.mark.skipif(os.name == "nt", reason="git for Windows finds its hooks by another way")
def test_the_hooks_of_a_folder_that_is_the_root_are_named_at_the_root(world):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    clone.link("hooks", ".")
    world.git(clone.path, "config", "core.hooksPath", "hooks")
    ran = clone.run("setup", "hooks", "--json")
    named = [hook["path"] for hook in ran.json()["hooks"]]
    again = clone.run("setup", "hooks")
    assert (ran.code, "pre-commit" in named, [name for name in named if "/" in name]) == (0, True, []), outcome(ran)
    assert ((clone.path / "pre-commit").is_file(), "unchanged pre-commit" in again.out.splitlines()) == (True, True), \
        outcome(again)


def printed(result: Result, begins: str) -> str:
    """The one `next:` line that begins so, less what follows the command."""
    [line] = [line for line in (result.out + result.err).splitlines() if line.strip().startswith(f"next: {begins}")]
    return line.strip().removeprefix("next: ").partition("; ")[0]


def test_a_file_reached_through_a_link_to_the_root_is_named_and_staged_at_the_root(world):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    draft = clone.run("mint", "dec", "Third", "--provisional", "--json").json()["id"]
    write(clone.path, {"notes/cited.md": f"# Notes\n\nSee {draft}.\n"})
    clone.commit()
    (clone.path / "notes/cited.md").rename(clone.path / "cited.md")
    (clone.path / "notes").rmdir()
    clone.link("notes", ".")
    ran = clone.run("sync")
    assert (ran.code, (clone.path / "cited.md").read_text("utf-8")) == (0, "# Notes\n\nSee DEC-3.\n"), outcome(ran)
    assert ("cited.md" in ran.out, "notes/" in outcome(ran)) == (True, False), outcome(ran)
    staged = clone.shell(printed(ran, "git add ").partition(" && ")[0])
    assert staged.returncode == 0, staged.stderr


# -- each `next:` line, to its end -----------------------------------------------------------------------------------

def test_the_line_of_a_refused_move_moves_the_file_where_the_link_led(world):
    # refs: AC-draft-32c1f8-7
    clone = landing_place(world, {"docs/kept here/ours.md": "Ours.\n"})
    clone.link("docs/far", "kept here")
    clone.commit()
    error = error_of(clone.run("registry", "move", "tasks", "--path", "docs/far/tasks.md", "--json"))
    assert (error["code"], error["next"].startswith("tessr registry move tasks ")) == ("E-CONVERGE-PATH", True), error
    ran = clone.shell(error["next"])
    assert (ran.returncode, (clone.path / "docs/kept here/tasks.md").is_file()) == (0, True), ran.stdout + ran.stderr
    checked = clone.run("check")
    assert checked.code == 0, outcome(checked)


def test_the_line_of_a_refused_declaration_declares_the_file_where_the_link_led(world):
    # refs: AC-draft-32c1f8-7
    clone = landing_place(world, {"docs/kept here/ours.md": "Ours.\n"}, REGISTRIES, None)
    clone.link("docs/far", "kept here")
    clone.commit()
    before = standing(clone)
    refusal = clone.run("setup", "declare", "--global", "docs/far/words.md", "--json")
    error = error_of(refusal)
    assert (error["code"], moved(before, standing(clone))) == ("E-CONVERGE-PATH", []), error
    ran = clone.shell(error["next"])
    assert (ran.returncode, (clone.path / "docs/kept here/words.md").is_file()) == (0, True), ran.stdout + ran.stderr
    assert 'files = ["docs/kept here/words.md"]' in (clone.path / CONFIG).read_text("utf-8")
    unhooked(world, clone.path, "the names", push=True)
    world.git(clone.path, "fetch", "-q")
    minted = clone.run("mint", "lexicon", "Widget")
    assert (minted.code, "| Widget |" in (clone.path / "docs/kept here/words.md").read_text("utf-8")) == (0, True), \
        outcome(minted)


# -- a storage that is a link when its drafts are granted --------------------------------------------------------------

@pytest.mark.parametrize("command", ["sync", "draft stop"])
@pytest.mark.parametrize("how", ["on-the-disk", "committed"])
@pytest.mark.parametrize("registry, link, to, true", [
    ("dec", DEC, "kept", "docs/kept"), ("tasks", TASKS_FILE, "real.md", f"{TASKS}/real.md")])
def test_no_draft_is_granted_in_a_storage_reached_through_a_link(world, command, how, registry, link, to, true):
    # refs: AC-draft-32c1f8-7
    clone = landing_place(world)
    if command == "draft stop":
        assert clone.run("draft", "start").code == 0
    assert clone.run("mint", registry, "Third", "--provisional").code == 0
    clone.commit()
    (clone.path / link).rename(clone.path / true)
    clone.link(link, to)
    if how == "committed":
        clone.commit()
    before = standing(clone)
    result = confirmed(*command.split())(clone)
    assert (result.code, moved(before, standing(clone))) == (1, []), outcome(result)
    error = error_of(result)
    assert (error["code"], error["next"].startswith(f'set path = "{true}" in [registries.{registry}.storage] of {CONFIG}, ')) \
        == ("E-CONVERGE-PATH", True), error


# -- a folder that becomes a link while the command runs ---------------------------------------------------------------

SWAP = """
import os as _os, sys as _sys
def _texts(event, args):
    if event == "subprocess.Popen":
        return [_os.fsdecode(arg) for arg in args[1]] if isinstance(args[1], (list, tuple)) else []
    return [_os.path.basename(_os.fsdecode(arg)) for arg in args[:2] if isinstance(arg, (str, bytes, _os.PathLike))]
def _swap(event, args, _done=[], _folder={folder!r}, _outside={outside!r}):
    if _done or event not in {events!r} or event == "open" and not (args[2] or 0) & _os.O_CREAT:
        return
    if any(word in text for word in {words!r} for text in _texts(event, args)) and _os.path.isdir(_folder):
        _done.append(1)
        _os.rename(_folder, _folder + "-was")
        _os.symlink(_outside, _folder)
_sys.addaudithook(_swap)
"""
"""A `sitecustomize` that puts a link in the place of `folder` as the system is asked for the first of `events` that names
one of `words`: after whatever judged the folder, and just before the step."""


def swapped(clone: Clone, folder: str, events: tuple[str, ...], *words: str) -> None:
    clone.run("system", "engine", "stop")
    write_sitecustomize(clone.world.root / "engine-starts-shim", SWAP.format(
        folder=str(clone.path / folder), outside=str(clone.secret.parent), events=events, words=words))


FROM_A_FOLDER = pytest.mark.skipif(os.open not in os.supports_dir_fd, reason="this system names no file from an open folder: a folder "
    "swapped for a link while the file is written is followed there, and nothing refuses it")
MOVES_A_FILE = ("subprocess.Popen", "open", "os.rename", "os.link")


@FROM_A_FOLDER
@pytest.mark.parametrize("events, words, folder", [
    (MOVES_A_FILE, "DEC-001-first.md", "docs/far/near"), (("os.mkdir",), "near", "docs/far")],
    ids=["a-file", "a-folder"])
def test_a_move_whose_folder_becomes_a_link_moves_nothing_out(world, events, words, folder):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world, {"docs/far/ours.md": "Ours.\n"})
    before = held(clone.secret.parent)
    swapped(clone, folder, events, words)
    ran = clone.run("registry", "move", "dec", "--path", "docs/far/near")
    assert (clone.path / folder).is_symlink(), f"the folder was never swapped: {outcome(ran)}"
    assert changed(before, held(clone.secret.parent)) == [], outcome(ran)


@FROM_A_FOLDER
@pytest.mark.parametrize("registry, folder, given", [("dec", DEC, "DEC-3"), ("tasks", TASKS, "JOB-1")])
def test_a_folder_that_becomes_a_link_after_the_grant_is_told_with_the_number(world, registry, folder, given):
    # refs: AC-draft-32c1f8-6
    clone = landing_place(world)
    before = held(clone.secret.parent)
    swapped(clone, folder, ("subprocess.Popen",), f"refs/tessera/alloc/{registry}")
    ran = clone.run("mint", registry, "New", "--json")
    assert (clone.path / folder).is_symlink(), f"the folder was never swapped: {outcome(ran)}"
    error = error_of(ran)
    assert (error["code"], given in error["message"], changed(before, held(clone.secret.parent))) == \
        ("E-MINT-WRITE", True, []), error
