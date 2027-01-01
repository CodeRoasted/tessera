"""What a refusal prints where a command could write over its reader's work, or publish it: a document or the
configuration to put back at a path where something stands, a commit to split while another file is staged, a commit
that ends a merge. Where no command can, the line says it in words; where one can, it runs to its end."""

from __future__ import annotations

import re
import shlex

import pytest

from support.check import shim
from support.drafted import drafted_fixture
from support.printed import CONFIG, STAGED, TOKEN, Scene, commands, index, tree
from support.restore import DEC3, decisions_fixture, land
from support.view import ok
from support.world import local_repo_with, run_bounded, write_lf

BESIDE = "keeping the work that stands there"
ODD = pytest.mark.parametrize("folder", ["docs/our notes", "docs/what's new", "-notes"], ids=["space", "quote", "dash"])


def after_error(done, code: str) -> str:
    """The `next:` of the refusal `code`, of an answer that holds one such finding."""
    said = (done.out + done.err).splitlines()
    at = [number for number, text in enumerate(said) if f"error[{code}]" in text]
    assert done.code == 1 and len(at) == 1, done.out + done.err
    return next(text for text in said[at[0]:] if text.strip().startswith("next: ")).strip().removeprefix("next: ")


# -- a path to put a file back at ---------------------------------------------------------------------------------------

def _edited(at: Scene, path: str) -> None:
    at.world.git(at.repo, "rm", "-q", "--cached", "--", path)
    write_lf(at.repo / path, (at.repo / path).read_text("utf-8") + TOKEN)


def _ignored(at: Scene, path: str) -> None:
    at.world.git(at.repo, "rm", "-q", "--ignore-unmatch", "--", path)
    write_lf(at.repo / ".git/info/exclude", f"/{path}\n")
    write_lf(at.repo / path, f"A draft {TOKEN}\n")
    assert at.world.git(at.repo, "check-ignore", "--", path) == path, "the premise: git ignores it"


def _folder(at: Scene, path: str) -> None:
    at.world.git(at.repo, "rm", "-q", "--ignore-unmatch", "--", path)
    (at.repo / path).mkdir(parents=True)
    write_lf(at.repo / path / "mine.txt", TOKEN)


def _staged(at: Scene, path: str) -> None:
    """A version that no commit holds, in the index alone."""
    write_lf(at.repo / path, f"# DEC-3 — Three\n\n{TOKEN}\n")
    at.world.git(at.repo, "add", "--", path)
    (at.repo / path).unlink()


TAKEN = {"edited": _edited, "ignored": _ignored, "folder": _folder, "staged": _staged}


def unbound(at: Scene, how: str) -> str:
    """The line of `E-ENTRY-UNBOUND` for DEC-3, judged where its document is missing."""
    return after_error(at.tessr("check", "--tree", "worktree" if how == "staged" else "staged"), "E-ENTRY-UNBOUND")


def kept_by(at: Scene, line: str, path: str) -> None:
    """Every command of `line` that holds no placeholder, run as pasted, leaves what stands at `path`, and what the
    index holds there."""
    def standing() -> tuple:
        there = {name: data for name, data in tree(at).items() if name == path or name.startswith(path + "/")}
        return there, at.world.git(at.repo, "ls-files", "-s", "--", path)

    before = standing()
    for command in commands(line):
        if "<" not in command:
            at.run(command)
    assert standing() == before, at.story()


@pytest.mark.parametrize("how", TAKEN)
def test_a_document_is_put_back_in_words_where_something_stands(world, tmp_path, how):
    # refs: AC-305, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    TAKEN[how](at, DEC3)
    line = unbound(at, how)
    assert line.startswith(f"origin/main binds DEC-3 at {DEC3}: put its document there and stage it, {BESIDE}; to bind "
                           "it to another file: tessr relink DEC-3 "), line
    assert "git checkout" not in line, line
    kept_by(at, line, DEC3)


@pytest.mark.parametrize("how", ["ignored", "folder", "staged"])
def test_a_retired_document_is_put_back_in_words_where_something_stands(world, tmp_path, how):
    # refs: AC-445, ADR-26.2.24.2
    _, repo = decisions_fixture(world)
    world.git(repo, "rm", "-q", DEC3)
    land(world, repo, "DEC-3's file deleted")
    at = Scene(world, tmp_path, repo, strangers=False)
    TAKEN[how](at, DEC3)
    line = after_error(at.tessr("ledger", "restore", "DEC-3", "--plan"), "E-RESTORE-UNBOUND")
    assert line.startswith(f"commit DEC-3's document at {DEC3}, {BESIDE}, ") or \
        line.startswith(f"commit DEC-3's document at {DEC3}, {BESIDE}; "), line
    assert "git checkout" not in line and line.endswith("tessr ledger restore DEC-3 --plan"), line
    kept_by(at, line, DEC3)


def moved_to(world, repo, folder: str) -> str:
    """DEC-3's document, `decisions` moved to `folder` and landed."""
    ok(world.tessr(repo, "registry", "move", "decisions", f"--path={folder}"), "registry move")
    land(world, repo, "Move decisions")
    return f"{folder}/DEC-3.md"


@ODD
def test_a_document_of_an_odd_name_comes_back_by_the_printed_command_where_the_path_is_free(world, tmp_path, folder):
    # refs: AC-305, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    path = moved_to(world, repo, folder)
    at = Scene(world, tmp_path, repo)
    before, held = tree(at), index(at)
    world.git(repo, "rm", "-q", "--", path)
    line = unbound(at, "")
    [put] = [command for command in commands(line) if command.startswith("git checkout ")]
    assert [word.removeprefix(":(literal)") for word in shlex.split(put)] == ["git", "checkout", "origin/main", "--", path], line
    assert at.run(put).returncode == 0, at.story()
    assert (tree(at), index(at)) == (before, held), at.story()
    _edited(at, path)
    line = unbound(at, "")
    assert f": put its document there and stage it, {BESIDE}; " in line and "git checkout" not in line, line


@ODD
def test_a_retired_document_of_an_odd_name_is_landed_by_the_printed_line_alone(world, tmp_path, folder):
    # refs: AC-445, ADR-26.2.24.2
    _, repo = decisions_fixture(world)
    path = moved_to(world, repo, folder)
    world.git(repo, "rm", "-q", "--", path)
    land(world, repo, "DEC-3's file deleted")
    at = Scene(world, tmp_path, repo)
    held = at.state()
    line = after_error(at.tessr("ledger", "restore", "DEC-3", "--plan"), "E-RESTORE-UNBOUND")
    [put] = commands(line)
    assert at.run(put).returncode == 0, at.story()
    assert at.commits() == [[path]] and at.state() == held, at.story()
    at.nothing_leaked()


def test_a_configuration_deleted_over_a_staged_change_is_put_back_in_words(world, tmp_path):
    # refs: AC-557, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + f"# {TOKEN}\n")
    world.git(repo, "add", CONFIG)
    (repo / CONFIG).unlink()
    line = after_error(at.tessr("status"), "E-CONFIG-SOURCE")
    assert line == f"restore the file: put {CONFIG} back as you staged it", line
    kept_by(at, line, CONFIG)


def foldered(world, tmp_path) -> tuple[Scene, bytes]:
    """A folder of its reader's where the configuration stood, and the configuration's bytes."""
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    whole = (repo / CONFIG).read_bytes()
    (repo / CONFIG).unlink()
    (repo / CONFIG).mkdir()
    write_lf(repo / CONFIG / "mine.txt", TOKEN)
    return at, whole


def test_a_folder_at_the_configurations_path_is_moved_aside_first(world, tmp_path):
    # refs: AC-557, ADR-26.2.24.2
    at, whole = foldered(world, tmp_path)
    line = after_error(at.tessr("status"), "E-CONFIG-SOURCE")
    assert line == f"restore the file: move the folder at its path aside, then put {CONFIG} back as HEAD holds it", line
    assert commands(line) == [], "a command that runs before the folder is moved"
    (at.repo / CONFIG).rename(at.repo / "aside")
    world.git(at.repo, "restore", "--", CONFIG)
    assert (at.repo / CONFIG).read_bytes() == whole and at.tessr("status").code == 0, at.story()
    assert (at.repo / "aside/mine.txt").read_text("utf-8") == TOKEN, at.story()


def test_a_folder_over_a_staged_change_of_the_configuration_is_moved_aside_in_words(world, tmp_path):
    # refs: AC-557, ADR-26.2.24.2
    at, whole = foldered(world, tmp_path)
    blob = at.tmp_path / "staged.toml"
    blob.write_bytes(whole + f"# {TOKEN}\n".encode())
    held = world.git(at.repo, "hash-object", "-w", "--no-filters", str(blob))
    world.git(at.repo, "update-index", "--cacheinfo", f"100644,{held},{CONFIG}")
    line = after_error(at.tessr("status"), "E-CONFIG-SOURCE")
    assert line == f"restore the file: move the folder at its path aside, then put {CONFIG} back as you staged it", line
    kept_by(at, line, CONFIG)


def test_the_line_of_a_folder_at_the_configurations_path_run_too_soon_keeps_the_folder(world, tmp_path):
    # refs: AC-557, ADR-26.2.24.2
    at, _ = foldered(world, tmp_path)
    kept_by(at, after_error(at.tessr("status"), "E-CONFIG-SOURCE"), CONFIG)


# -- a commit to split --------------------------------------------------------------------------------------------------

FORMS = """\
schema = 15

[project]
name = "notes"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
NOTES, BROUGHT, NEW = "docs/dec/notes.md", "docs/dec/brought.md", "docs/dec/new.md"
CHANGED = 'path = "docs/dec"\nfile_name = "DEC-{n:03}-{title}.md"\n'
WAITS = f"if it is a record of dec, land the change of registries.dec.storage without {NEW}, then add it back: "
KEPT_OUT = ('; if it is not: add exclude = ["new.md"] under [registries.dec.storage] in .tessera/registries.toml, in the '
            'same commit')


def changed_storage(world, repo) -> None:
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('path = "docs/dec"\n', CHANGED))
    world.git(repo, "add", CONFIG)


def with_notes(world, remote: bool = False):
    """`dec` with one Entry, and `docs/dec/notes.md` committed and never adopted."""
    files = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}
    if remote:
        repo = world.clone(world.seeded_remote(FORMS, files), "clone")
        ok(world.tessr(repo, "setup", "converge"), "converge")
    else:
        repo = local_repo_with(world, files, FORMS, "notes", adopt=("docs/dec",))
    write_lf(repo / NOTES, "# Notes\n\nNo number.\n")
    world.git(repo, "add", NOTES)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "notes")
    if remote:
        world.git(repo, "push", "-q", "origin", "main")
    return repo


def at_the_hook(world, tmp_path, repo, *words: str):
    return run_bounded(["git", *words], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")


def test_an_adoption_that_waits_for_a_storage_change_is_put_in_words_and_publishes_nothing(world, tmp_path):
    # refs: AC-draft-9b013e-1, ADR-26.2.24.2, ADR-26.2.24.7
    at = Scene(world, tmp_path, with_notes(world, remote=True))
    changed_storage(world, at.repo)
    write_lf(at.repo / NEW, "# New\n\nNo number.\n")
    world.git(at.repo, "add", NEW)
    held, stood = at.state(), world.git(at.repo, "rev-parse", "HEAD")
    line = after_error(at.tessr("check", "--tree", "staged"), "E-ENTRY-UNREGISTERED")
    assert line == f"{WAITS}git fetch origin && tessr adopt {NEW} --plan{KEPT_OUT}", line
    for command in commands(line):
        at.run(command)
    assert world.git(at.repo, "rev-parse", "HEAD") == stood and at.state() == held, at.story()
    at.nothing_leaked()
    world.git(at.repo, "commit", "-q", "-m", "The storage alone", "--", CONFIG)
    assert at.commits() == [[CONFIG]] and at.state() == held, at.story()


@pytest.mark.parametrize("beside", [STAGED, "a file it's in.txt", "-x"])
def test_a_proved_move_beside_a_staged_file_is_split_in_words(world, tmp_path, beside):
    # refs: AC-383, ADR-8.2, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    new = f"docs/decisions/DEC-{3}-three.md"
    world.git(repo, "mv", DEC3, new)
    write_lf(repo / new, f"# Another body entirely\n\n{TOKEN}\n")
    alone = after_error(at.tessr("check"), "E-ENTRY-UNBOUND")
    split = "to keep the move git proves, commit it alone, then the edit"
    choice = f"; to bind it to the new path instead: tessr relink DEC-3 {new}"
    assert alone == f'{split}: git commit -m "Move DEC-3"{choice}', alone
    write_lf(repo / beside, TOKEN)
    world.git(repo, "add", "--", beside)
    line = after_error(at.tessr("check"), "E-ENTRY-UNBOUND")
    assert line == split + choice, line


# -- a merge whose commit the hook refuses ------------------------------------------------------------------------------

def no_way_that_loses(line: str) -> None:
    assert "git commit" not in line and "git restore" not in line and "finish" not in line, line


def test_a_merge_refused_beside_a_storage_change_is_finished_and_keeps_the_document_it_brought(world, tmp_path):
    # refs: AC-draft-2b4b1f-3, AC-draft-9b013e-1, ADR-8.2, ADR-26.2.24.2
    """What the merge brings is told; the document that the change adds is refused, and its exclusion ends the merge."""
    git, repo = world.git, with_notes(world)
    git(repo, "switch", "-q", "-c", "side")
    write_lf(repo / "side.md", "# Side\n")
    world.commit_all(repo, "side")
    git(repo, "switch", "-q", "main")
    write_lf(repo / BROUGHT, "# Brought\n\nNo number.\n")
    git(repo, "add", BROUGHT)
    git(repo, "commit", "-q", "--no-verify", "-m", "a document")
    git(repo, "switch", "-q", "side")
    ok(world.tessr(repo, "setup", "hooks"), "setup hooks")
    git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    changed_storage(world, repo)
    write_lf(repo / NEW, "# New\n\nNo number.\n")
    git(repo, "add", NEW)
    said = at_the_hook(world, tmp_path, repo, "commit", "--no-edit")
    line = after_error(world.tessr(repo, "check", "--tree", "staged"), "E-ENTRY-UNREGISTERED")
    assert said.returncode != 0 and f"next: {line}\n" in said.stdout + said.stderr, said.stdout + said.stderr
    no_way_that_loses(line)
    assert line == f"{WAITS}tessr adopt {NEW} --plan{KEPT_OUT}", line
    for command in commands(line):
        run_bounded(["sh", "-c", command], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace(CHANGED, CHANGED + 'exclude = ["new.md"]\n'))
    git(repo, "add", CONFIG)
    ended = at_the_hook(world, tmp_path, repo, "commit", "--no-edit")
    assert ended.returncode == 0, ended.stdout + ended.stderr
    assert f"2 files of dec have no number: {BROUGHT}, {NOTES}\n" in ended.stdout + ended.stderr
    assert git(repo, "show", f"HEAD:{BROUGHT}").startswith("# Brought") and (repo / BROUGHT).is_file()
    assert git(repo, "rev-list", "--parents", "-n", "1", "HEAD").count(" ") == 2 and not git(repo, "status", "--porcelain")


def test_a_merge_refused_for_a_move_and_its_edit_is_finished(world, tmp_path):
    # refs: AC-345, AC-383, ADR-8.2, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    git = world.git
    git(repo, "switch", "-q", "-c", "side")
    write_lf(repo / "side.md", "# Side\n")
    world.commit_all(repo, "side")
    git(repo, "switch", "-q", "main")
    write_lf(repo / "docs/brought.md", "# Brought\n")
    world.commit_all(repo, "main goes on")
    git(repo, "switch", "-q", "side")
    ok(world.tessr(repo, "setup", "hooks"), "setup hooks")
    git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    new = f"docs/decisions/DEC-{3}-three.md"
    git(repo, "mv", DEC3, new)
    write_lf(repo / new, f"# Another body entirely\n\n{TOKEN}\n")
    refused = at_the_hook(world, tmp_path, repo, "commit", "-a", "--no-edit")
    assert refused.returncode != 0 and "error[E-ENTRY-UNBOUND]" in refused.stdout + refused.stderr, refused.stderr
    line = after_error(world.tessr(repo, "check"), "E-ENTRY-UNBOUND")
    no_way_that_loses(line)
    assert line.startswith("to keep the move git proves, commit it alone, then the edit; "), line
    ended = at_the_hook(world, tmp_path, repo, "commit", "--no-edit")
    assert ended.returncode == 0, ended.stdout + ended.stderr
    assert git(repo, "show", "HEAD:docs/brought.md") == "# Brought" and TOKEN in (repo / new).read_text("utf-8")
    assert git(repo, "diff", "--name-only") == new and git(repo, "log", "-S" + TOKEN, "--format=%H") == ""


# -- the clear's second run ---------------------------------------------------------------------------------------------

@pytest.fixture
def cleared_twice(world, tmp_path) -> tuple[Scene, str]:
    """A project cleared whole, its configuration's removal landed, and the undo that the second run printed."""
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    out = ""
    for _ in range(2):
        plan = world.tessr(repo, "setup", "clear", "--plan", "--json").json()
        done = ok(at.tessr("setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
        out = done.out
        if world.git(repo, "status", "--porcelain"):
            land(world, repo, "Clear Tessera")
    [line] = [text for text in out.splitlines() if text.startswith("if this clear was a mistake")]
    return at, line


def restored(at: Scene) -> bool:
    remote = at.world.git(at.repo, "remote", "get-url", "origin")
    ran = run_bounded(["git", "-C", remote, "cat-file", "-e", f"main:{CONFIG}"], env=at.world.env, capture_output=True)
    return ran.returncode == 0


def test_the_undo_of_a_second_clear_stops_on_a_staged_file_and_passes_when_run_again(world, cleared_twice):
    # refs: AC-450, ADR-34.2.6, ADR-26.2.24.2
    at, line = cleared_twice
    said, command = re.fullmatch(r"(if this clear was a mistake, .+?): (git push .+)", line).groups()
    assert said == "if this clear was a mistake, on an up-to-date main with nothing uncommitted", line
    write_lf(at.repo / "new.txt", TOKEN)
    world.git(at.repo, "add", "new.txt")
    before = tree(at), index(at), world.git(at.repo, "rev-parse", "HEAD")
    assert at.run(command).returncode != 0, at.story()
    assert (tree(at), index(at), world.git(at.repo, "rev-parse", "HEAD")) == before and not restored(at), at.story()
    world.git(at.repo, "commit", "-q", "-m", "My file")
    assert at.run(command).returncode == 0, at.story()
    assert restored(at) and (at.repo / CONFIG).is_file(), at.story()
    assert (at.repo / "new.txt").read_text("utf-8") == TOKEN, at.story()


def test_the_undo_of_a_second_clear_run_on_another_branch_leaves_main_and_loses_nothing(world, cleared_twice):
    # refs: AC-450, ADR-34.2.6, ADR-26.2.24.2
    at, line = cleared_twice
    command = line.partition(": ")[2]
    world.git(at.repo, "switch", "-q", "-c", "aside")
    assert at.run(command).returncode == 0 and not restored(at), at.story()
    world.git(at.repo, "switch", "-q", "main")
    assert at.run(command).returncode == 0 and restored(at), at.story()


def test_a_later_commit_on_the_same_lines_stops_the_undo_of_a_second_clear_on_a_conflict(world, cleared_twice):
    # refs: AC-450, UC-6, ADR-26.2.24.2
    """The stated limit, and the reader's way out of it."""
    at, line = cleared_twice
    (at.repo / CONFIG).parent.mkdir(exist_ok=True)
    write_lf(at.repo / CONFIG, f"# {TOKEN}\n")
    world.git(at.repo, "add", CONFIG)
    world.git(at.repo, "commit", "-q", "--no-verify", "-m", "another configuration")
    assert at.run(line.partition(": ")[2]).returncode != 0 and not restored(at), at.story()
    assert TOKEN in (at.repo / CONFIG).read_text("utf-8"), at.story()
    write_lf(at.repo / CONFIG, world.git(at.repo, "show", f"{at.base}:{CONFIG}") + "\n")
    world.git(at.repo, "add", CONFIG)
    assert at.run("GIT_EDITOR=true git revert --continue && git push origin main").returncode == 0, at.story()
    assert restored(at), at.story()


# -- the limits ---------------------------------------------------------------------------------------------------------

def test_a_named_file_is_committed_whole_and_a_push_takes_the_earlier_commits(world, tmp_path):
    # refs: ADR-26.2.24.2
    """The stated limit: what its reader wrote in a file the line names, and committed on the branch, goes with it."""
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    write_lf(repo / "earlier.md", "# Earlier\n")
    world.git(repo, "add", "earlier.md")
    world.git(repo, "commit", "-q", "-m", "Earlier")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + "# my own words\n")
    done = ok(at.tessr("setup", "horizon", world.git(repo, "rev-parse", "origin/main")), "horizon")
    [line] = [text.removeprefix("next: ") for text in done.out.splitlines() if text.startswith("next: ")]
    assert at.run(line).returncode == 0, at.story()
    assert at.commits() == [["earlier.md"], [CONFIG]], at.story()
    assert "# my own words" in world.git(repo, "show", f"origin/main:{CONFIG}"), at.story()


def test_a_named_file_that_cites_a_document_no_commit_holds_stops_at_the_hook(world, tmp_path):
    # refs: ADR-26.2.24.2
    """The stated limit: nothing is committed, nothing is pushed."""
    _, repo = drafted_fixture(world)
    at = Scene(world, tmp_path, repo, strangers=False)
    write_lf(repo / "AGENTS.md", "# Ours\n\nWe wait for DEC-77.\n")
    done = ok(at.tessr("setup", "agents", "--edit", "AGENTS.md"), "setup agents")
    [line] = [text.removeprefix("next: ") for text in done.out.splitlines() if text.startswith("next: ")]
    remote = world.git(repo, "ls-remote", "origin")
    ran = at.run(line)
    assert ran.returncode != 0 and "DEC-77" in ran.stdout + ran.stderr, at.story()
    assert at.commits() == [] and world.git(repo, "ls-remote", "origin") == remote, at.story()


def test_a_merge_replaces_an_ignored_file_and_a_staged_version_stays_among_the_objects(world, tmp_path):
    # refs: ADR-26.2.24.2
    """The stated limits, which are git's own: the merge that a landing in words asks for, and the `git add` of a line."""
    _, repo = drafted_fixture(world)
    git, at = world.git, Scene(world, tmp_path, repo, strangers=False)
    git(repo, "switch", "-q", "-c", "side")
    write_lf(repo / "local.txt", "theirs\n")
    git(repo, "add", "local.txt")
    git(repo, "commit", "-q", "-m", "side")
    git(repo, "switch", "-q", "main")
    write_lf(repo / ".git/info/exclude", "/local.txt\n")
    write_lf(repo / "local.txt", TOKEN)
    assert at.run("git merge --no-ff --no-edit side").returncode == 0, at.story()
    assert (repo / "local.txt").read_text("utf-8") == "theirs\n", "git keeps it: the limit's words can go"
    shared = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, f"{shared}# {TOKEN}\n")
    git(repo, "add", CONFIG)
    write_lf(repo / CONFIG, shared)
    done = ok(at.tessr("setup", "horizon", git(repo, "rev-parse", "origin/main")), "horizon")
    [line] = [text.removeprefix("next: ") for text in done.out.splitlines() if text.startswith("next: ")]
    assert at.run(line).returncode == 0, at.story()
    lost = [text.split()[-1] for text in git(repo, "fsck", "--no-reflogs", "--lost-found").splitlines() if "dangling blob" in text]
    assert any(TOKEN in git(repo, "cat-file", "blob", blob) for blob in lost), "the staged version is gone"
