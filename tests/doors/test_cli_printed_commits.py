"""Every line that ends an act on its commit, run whole by a reader who thinks of nothing (`support.printed`): beside a
`.env`, a dump, a file staged for something else and an edit begun, from the top, from a folder below it and in a linked
worktree. What reaches the remote is what the line names, and every other file ends as it was, in the index too."""

from __future__ import annotations

import re
import shlex
import tomllib
from pathlib import Path

import pytest

from support.check import shim
from support.declaring import AGENTS, LANDING, STEPS, Reader
from support.drafted import drafted_fixture
from support.paste import judge
from support.printed import (ACTS, AGENT_FILES, CITING, CONFIG, DOCUMENT, MOVED, MOVES, NAMING, SECOND_DOCUMENT, SECTIONS, STAGED, STANDS, TOKEN,
                             Scene, commands, plain, printed, renumber, renumbered, stated, with_agents)
from support.restore import land
from support.view import ok
from support.world import run_bounded, write_lf

EVERY_ACT = pytest.mark.parametrize("name", ACTS)

def scene(world, tmp_path, name: str, where: str = "top", strangers: bool = True) -> Scene:
    repo = ACTS[name].prepare(world)
    if where == "linked-worktree":
        branch, linked = world.git(repo, "branch", "--show-current"), world.root / "linked"
        loose = world.git(repo, "ls-files", "--others", "--exclude-standard").splitlines()
        world.git(repo, "checkout", "-q", "--detach")
        world.git(repo, "worktree", "add", "-q", str(linked), branch)
        world.clones.append(linked)
        for path in loose:
            (linked / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).rename(linked / path)
        repo = linked
    return Scene(world, tmp_path, repo, "" if where == "top" else "docs", strangers)


def acted(at: Scene, name: str) -> str:
    done = at.tessr(*ACTS[name].argv(at))
    assert done.code == 0, at.story()
    return printed(done)


def named(line: str, program: str) -> list[list[str]]:
    """The words after `program` in each command of `line`, as a shell reads them."""
    return [words[2:] for command in commands(line) for part in command.split(" && ")
            for words in [shlex.split(part)] if words[:2] == program.split()]


@pytest.mark.parametrize("where", ["top", "subfolder", "linked-worktree"])
@EVERY_ACT
def test_a_printed_commit_holds_what_its_line_names_and_leaves_the_rest(world, tmp_path, name, where):
    # refs: AC-296, AC-348, ADR-26.2.24.2
    at = scene(world, tmp_path, name, where)
    line, before = acted(at, name), at.state()
    [first, *_] = commands(line)
    ran = at.run(first)
    assert ran.returncode == 0, "the line fails where its reader stands\n" + at.story()
    assert [plain(paths) for paths in at.commits()] == [plain(ACTS[name].files)], at.story()
    assert at.state() == before, "a file that no line named has changed\n" + at.story()
    at.nothing_leaked()
    if at.branch == "main":
        assert world.git(at.repo, "rev-parse", "origin/main") == world.git(at.repo, "rev-parse", "HEAD"), at.story()


@EVERY_ACT
def test_beside_a_staged_file_the_commit_names_its_own(world, tmp_path, name):
    # refs: AC-296, AC-348, ADR-26.2.24.2
    at = scene(world, tmp_path, name)
    line = acted(at, name)
    [committed] = named(line, "git commit")
    assert "--" in committed, line
    own = committed[committed.index("--") + 1:]
    assert plain(own) == plain(ACTS[name].files), line
    assert all(set(added) <= set(own) for added in named(line, "git add")), line


# -- what a reader reads ------------------------------------------------------------------------------------------------

@EVERY_ACT
def test_a_line_printed_over_an_index_with_nothing_else_takes_nothing_that_is_staged_since(world, tmp_path, name):
    # refs: AC-39, AC-296, AC-348, ADR-26.2.24.2
    """The line is the same whatever the index holds, and names its files: pasted later, it commits them alone."""
    at = scene(world, tmp_path, name, strangers=False)
    line = acted(at, name)
    if name == "draft-stop":
        assert re.fullmatch(r"git add (\S+ \S+ \S+) && git commit -m \"Validate the draft\" -- \1; until this commit, .+; "
                            r"land that commit on main \(merge or pull request\)", line), line
        assert [plain(added) for added in named(line, "git add")] == [plain(ACTS[name].files)], line
    else:
        assert ACTS[name].reads(line), line
    write_lf(at.repo / "since.txt", TOKEN)
    write_lf(at.repo / "README.md", f"# Acme\n\n{TOKEN}\n")
    world.git(at.repo, "add", "since.txt", "README.md")
    staged = world.git(at.repo, "ls-files", "-s", "since.txt", "README.md")
    assert at.run(commands(line)[0]).returncode == 0, at.story()
    assert [plain(paths) for paths in at.commits()] == [plain(ACTS[name].files)], at.story()
    assert world.git(at.repo, "ls-files", "-s", "since.txt", "README.md") == staged, at.story()
    assert {"since.txt", "README.md"} <= set(world.git(at.repo, "diff", "--cached", "--name-only").splitlines()), at.story()
    at.nothing_leaked()


@EVERY_ACT
def test_below_the_top_the_same_line_opens_with_the_top(world, tmp_path, name):
    # refs: AC-39, ADR-26.2.24.2
    at = scene(world, tmp_path, name, "subfolder", strangers=False)
    line = acted(at, name)
    opening = f"cd {at.repo.as_posix()} && "
    assert commands(line) and all(command.startswith(opening) and command.count(opening) == 1
                                  for command in commands(line)), line
    if name != "draft-stop":
        assert ACTS[name].reads(line.replace(opening, "")), line


@pytest.mark.parametrize("name", [name for name in ACTS if name != "clear"])
def test_json_writes_the_line_of_the_top_from_every_folder(world, tmp_path, name):
    # refs: AC-39, ADR-26.2.24.2
    """Each act but the clear, which a person answers at a terminal and `--json` never asks (AC-354)."""
    at = scene(world, tmp_path, name, "subfolder", strangers=False)
    done = at.tessr(*ACTS[name].argv(at), "--json")
    assert done.code == 0, at.story()
    line = stated(done)
    assert "cd " not in line, line
    if name != "draft-stop":
        assert ACTS[name].reads(line), line


# -- the lines of a refusal ---------------------------------------------------------------------------------------------

def refused(at: Scene, *argv: str) -> str:
    done = at.tessr(*argv)
    assert done.code == 1, at.story()
    return done.err.splitlines()[-1].removeprefix("  next: ")


NOTES = ('[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.notes.storage]\n'
         'kind = "directory"\npath = "docs/notes"\n\n')


@pytest.mark.parametrize("where", ["top", "subfolder"])
def test_a_mint_that_waits_for_a_declaration_lands_the_configuration_alone(world, tmp_path, where):
    # refs: ADR-26.2.24.2
    at = scene(world, tmp_path, "move", where)
    write_lf(at.repo / CONFIG, (at.repo / CONFIG).read_text("utf-8").replace("[global]\n", NOTES + "[global]\n", 1))
    before = at.state()
    assert at.run(refused(at, "mint", "notes", "X")).returncode == 0, at.story()
    assert at.commits() == [[CONFIG]], at.story()
    assert at.state() == before, at.story()
    at.nothing_leaked()


@pytest.mark.parametrize("where", ["top", "subfolder"])
def test_records_brought_into_a_registry_are_committed_by_name_never_with_their_folder(world, tmp_path, where):
    # refs: ADR-26.2.24.2
    """The records of another numbering, in two folders, which a first mint names with their moves: `docs/dec` holds a
    `.env` and a page nobody declared."""
    records = ["dec-001-git.md", "dec-002-markdown.md", "notes/dec-003-cache.md", "notes/dec-004-queue.md"]
    remote = world.seeded_remote('schema = 15\n\n[project]\nname = "acme"\n\n[registries.dec]\nprefix = "DEC"\ntitle = '
                                 '"Decisions"\ncounter_start = 1\n\n[registries.dec.storage]\nkind = "directory"\npath = '
                                 '"docs/dec"\n', {name: f"# {name[-8:-3]}\n" for name in [*records, "docs/a.txt"]})
    repo = world.clone(remote, "a")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    at = Scene(world, tmp_path, repo, "" if where == "top" else "docs")
    (repo / "docs/dec").mkdir(exist_ok=True)
    write_lf(repo / "docs/dec/.env", TOKEN)
    write_lf(repo / "docs/dec/dump.sql", TOKEN)
    before = at.state()
    line = refused(at, "mint", "dec", "Use Postgres")
    [route] = commands(line)
    assert at.run(route).returncode == 0, at.story()
    moved = [f"docs/dec/{Path(name).name}" for name in records]
    assert at.commits()[0] == sorted([CONFIG, *records, *moved]), at.story()
    assert at.state() == before, at.story()
    at.nothing_leaked()


# -- a move and the agent files, each its own commit --------------------------------------------------------------------

def names_its_own_storage(world, repo: Path, base: str) -> None:
    """At every commit since `base`, the agent files name the folder that the configuration of that commit declares."""
    for commit in world.git(repo, "rev-list", f"{base}..HEAD").split():
        held = world.git(repo, "ls-tree", "-r", "--name-only", commit).splitlines()
        path = tomllib.loads(world.git(repo, "show", f"{commit}:{CONFIG}"))["registries"]["decisions"]["storage"]["path"]
        for name in set(NAMING) & set(held):
            assert path in world.git(repo, "show", f"{commit}:{name}"), f"{name} at {commit} names another folder"


def step(at: Scene, name: str) -> None:
    assert at.run(commands(acted(at, name))[0]).returncode == 0, at.story()


@pytest.mark.parametrize("where", ["top", "subfolder"])
def test_the_move_then_the_agent_files(world, tmp_path, where):
    # refs: AC-348, ADR-26.2.21, ADR-26.2.24.2
    at = scene(world, tmp_path, "move", where)
    before = at.state()
    step(at, "move")
    step(at, "agents")
    assert at.commits() == [sorted([CONFIG, *MOVED]), sorted([*AGENT_FILES, CONFIG])], at.story()
    names_its_own_storage(world, at.repo, at.base)
    assert at.state() == before, at.story()


@pytest.mark.parametrize("where", ["top", "subfolder"])
def test_the_agent_files_then_the_move(world, tmp_path, where):
    # refs: AC-348, ADR-26.2.21, ADR-26.2.24.2
    at = scene(world, tmp_path, "move", where)
    before = at.state()
    step(at, "agents")
    step(at, "move-with-agents")
    assert at.commits() == [sorted([*AGENT_FILES, CONFIG]), sorted([CONFIG, *MOVED, *NAMING])], at.story()
    names_its_own_storage(world, at.repo, at.base)
    assert at.state() == before, at.story()


@pytest.mark.parametrize("staged", [False, True], ids=["alone", "beside-strangers"])
def test_the_agent_files_run_between_a_move_and_its_commit_are_staged_for_it(world, tmp_path, staged):
    # refs: AC-348, ADR-26.2.21, ADR-26.2.24.2
    at = scene(world, tmp_path, "move-with-agents", strangers=staged)
    line, before = acted(at, "move-with-agents"), at.state()
    between = acted(at, "agents")
    assert between == f"git add {' '.join(NAMING)}", at.story()
    assert at.run(between).returncode == 0 and at.commits() == [], at.story()
    assert at.run(line).returncode == 0, at.story()
    assert at.commits() == [sorted([CONFIG, *MOVED, *NAMING])], at.story()
    names_its_own_storage(world, at.repo, at.base)
    assert at.state() == before, at.story()


def test_the_agent_files_beside_a_configuration_edited_by_hand_are_staged_alone(world, tmp_path):
    # refs: AC-348, ADR-26.2.21, ADR-26.2.24.2
    at = scene(world, tmp_path, "move")
    write_lf(at.repo / CONFIG, (at.repo / CONFIG).read_text("utf-8").replace("[registries.decisions]\n",
                                                                         "[registries.decisions]\n# mine\n", 1))
    assert acted(at, "agents") == f"git add {' '.join(AGENT_FILES)}", at.story()


# -- what a move brings -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside-strangers"])
@pytest.mark.parametrize("count", [4, 14])
def test_a_move_commits_the_images_and_every_document_of_the_folder(world, tmp_path, count, beside):
    # refs: AC-348, ADR-26.2.24.2
    repo = with_agents(world)
    brought = ["scheme.png", "parts/table.csv"]
    (repo / "docs/decisions/parts").mkdir()
    for name in brought:
        write_lf(repo / "docs/decisions" / name, "bytes\n")
    for number in range(6, 6 + count):
        ok(world.tessr(repo, "mint", "decisions", f"Decision {number}"), "mint")
    world.commit_all(repo, "more documents")
    world.git(repo, "push", "-q", "origin", "main")
    standing = world.git(repo, "ls-files", "docs/decisions").splitlines()
    at = Scene(world, tmp_path, repo, strangers=beside)
    if beside:
        write_lf(repo / "docs/decisions/.env", TOKEN)
        write_lf(repo / "docs/decisions/loose.md", f"# Loose {TOKEN}\n")
    line, before = acted(at, "move-with-agents"), at.state()
    assert at.run(line).returncode == 0, at.story()
    moved = [path.replace("docs/decisions", "docs/moved", 1) for path in standing]
    assert at.commits() == [sorted([CONFIG, *NAMING, *standing, *moved])], at.story()
    assert at.state() == before, at.story()
    at.nothing_leaked()


@pytest.mark.parametrize("folder", ["docs/my moves", "docs/l'été", "-moved", "docs/a $5 & b"],
                         ids=["a-space", "a-quote-and-an-accent", "a-leading-dash", "a-dollar"])
@pytest.mark.parametrize("where", ["top", "subfolder"])
def test_a_folder_that_a_shell_reads_otherwise_is_moved_and_committed_whole(world, tmp_path, folder, where):
    # refs: AC-39, ADR-26.2.24.2
    at = scene(world, tmp_path, "move", where)
    done = at.tessr("registry", "move", "decisions", f"--path={folder}")
    assert done.code == 0, at.story()
    before = at.state()
    assert at.run(printed(done)).returncode == 0, at.story()
    assert at.commits() == [sorted([CONFIG, *(f"{held}/DEC-{number}.md" for held in ("docs/decisions", folder)
                                              for number in range(1, 6))])], at.story()
    assert world.git(at.repo, "log", "-1", "--format=%s") == f"Move decisions to {folder}", at.story()
    assert at.state() == before, at.story()


LINKING = "README.md"
DECISIONS = "tessr registry move decisions --path docs/moved"


def moved_once(world, tmp_path, where: str = "", beside: bool = False, branch: str = "main",
               page: str = "") -> tuple[Scene, str]:
    """`notes` moved on `branch` and not committed, with a page outside it whose link the move mended, `page` added
    to it: the line that commits it."""
    _, repo = drafted_fixture(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace(
        "[global]\n", NOTES.replace("docs/notes", "docs/old") + "[global]\n", 1))
    (repo / "docs/old").mkdir()
    write_lf(repo / "docs/old/NOTE-1.md", "# NOTE-1 — One\n")
    write_lf(repo / LINKING, "# Acme\n\nRead [the first note](docs/old/NOTE-1.md).\n" + page)
    land(world, repo, "a second registry, and a page that links it")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    at = Scene(world, tmp_path, repo, where, strangers=beside)
    line = printed(ok(at.tessr("registry", "move", "notes", "--path", "docs/new"), "the first move"))
    assert "docs/new/NOTE-1.md" in (repo / LINKING).read_text("utf-8"), "the premise: the first move mends the link"
    return at, line


def everything(at: Scene) -> tuple:
    """Every file of the working tree, the index, `HEAD` and the remote's branches."""
    git, repo = at.world.git, at.repo
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return files, git(repo, "ls-files", "-s"), git(repo, "rev-parse", "HEAD"), git(repo, "ls-remote", "--heads", "origin")


FIRST_MOVE = sorted([CONFIG, LINKING, "docs/new/NOTE-1.md", "docs/old/NOTE-1.md"])


TOGETHER = "commit the moves of decisions and notes together"
WAITS = "commit the move in flight, then run it again: "


@pytest.mark.parametrize("where, beside", [("", False), ("docs", True)], ids=["top-alone", "subfolder-beside-strangers"])
def test_two_moves_share_the_commit_that_their_reader_makes(world, tmp_path, where, beside):
    # refs: AC-348, ADR-26.2.24.2
    at, _ = moved_once(world, tmp_path, where, beside, branch="two")
    strangers, before = at.state(), everything(at)
    second = ("registry", "move", "decisions", "--path", "docs/moved")
    assert at.tessr(*second, "--plan").code == 0 and everything(at) == before, at.story()
    line = printed(ok(at.tessr(*second), "the second move"))
    assert line == TOGETHER and at.state() == strangers, line
    both = sorted({*FIRST_MOVE, *MOVED})
    assert set(both) <= set(world.git(at.repo, "diff", "--cached", "--name-only", "--no-renames").splitlines()), at.story()
    at.at = at.repo
    assert at.run(f'git commit -m "Two moves" -- {" ".join(both)}').returncode == 0, at.story()
    assert at.commits() == [both] and at.state() == strangers, at.story()
    at.nothing_leaked()
    if not beside:
        merged = at.run("git switch main && git merge --no-ff --no-edit two && git push origin main")
        assert merged.returncode == 0, "the hook refuses the merge of the two moves\n" + at.story()
        assert ok(world.tessr(at.repo, "check"), "check of the merge"), at.story()


def test_two_moves_with_stale_agent_files_write_them_again_before_the_commit(world, tmp_path):
    # refs: AC-348, ADR-26.2.21, ADR-26.2.24.2
    repo = with_agents(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace("[global]\n", NOTES + "[global]\n", 1))
    (repo / "docs/notes").mkdir()
    write_lf(repo / "docs/notes/NOTE-1.md", "# NOTE-1 — One\n")
    ok(world.tessr(repo, "setup", "agents"), "setup agents")
    land(world, repo, "a second registry")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    at = Scene(world, tmp_path, repo)
    held = at.state()
    ok(at.tessr("registry", "move", "notes", "--path", "docs/new"), "the first move")
    line = printed(ok(at.tessr("registry", "move", "decisions", "--path", "docs/moved"), "the second move"))
    command, _, words = line.partition("; ")
    assert command == f"tessr setup agents && git add {' '.join(NAMING)}" and words == TOGETHER, line
    assert at.run(command).returncode == 0, at.story()
    files = sorted([CONFIG, *MOVED, *NAMING, "docs/new/NOTE-1.md", "docs/notes/NOTE-1.md"])
    assert at.run(f'git commit -m "Two moves" -- {" ".join(files)}').returncode == 0, at.story()
    assert at.commits() == [files] and at.state() == held, at.story()
    for name in NAMING:
        text = world.git(repo, "show", f"HEAD:{name}")
        assert "docs/moved" in text and "docs/new" in text and "docs/notes" not in text, f"{name} is stale\n{text}"
    at.nothing_leaked()


def refused_over(at: Scene, *move: str) -> str:
    """The refusal of a move over what an earlier one left, which writes nothing: its error line; its `next:` repeats
    the command as typed, planned or not."""
    before = everything(at)
    for flags in (("--plan",), ()):
        done = at.tessr("registry", "move", *move, *flags)
        [error] = [text for text in done.err.splitlines() if "error[E-REWRITE-DIRTY]" in text]
        assert done.code == 1 and everything(at) == before, "a refused move has written\n" + at.story()
        assert done.err.splitlines()[-1] == "  next: " + WAITS + " ".join(["tessr registry move", *move, *flags]), at.story()
    return error


def test_a_second_move_over_the_files_of_the_first_waits_for_its_commit_and_then_makes_its_own(world, tmp_path):
    # refs: AC-348, AC-49, ADR-26.2.24.2
    at, first_line = moved_once(world, tmp_path, branch="two")
    move = ("notes", "--path", "docs/third")
    error = refused_over(at, *move)
    assert LINKING in error and "docs/new/NOTE-1.md" in error, error
    assert at.run(commands(first_line)[0]).returncode == 0, at.story()
    second_line = printed(ok(at.tessr("registry", "move", *move), "the second move"))
    assert at.run(commands(second_line)[0]).returncode == 0, at.story()
    assert at.commits() == [FIRST_MOVE, sorted([CONFIG, LINKING, "docs/new/NOTE-1.md", "docs/third/NOTE-1.md"])], at.story()
    merged = at.run("git switch main && git merge --no-ff --no-edit two && git push origin main")
    assert merged.returncode == 0, "the hook refuses the merge of the two moves\n" + at.story()


def test_a_move_of_another_registry_waits_where_both_mend_one_page(world, tmp_path):
    # refs: AC-348, AC-49, ADR-26.2.24.2
    at, _ = moved_once(world, tmp_path, page=f"Read [the first decision]({DOCUMENT}).\n")
    error = refused_over(at, "decisions", "--path", "docs/moved")
    assert LINKING in error and CONFIG not in error, error


def test_a_move_beside_a_move_and_another_change_of_the_configuration_is_refused(world, tmp_path):
    # refs: AC-348, ADR-26.2.24.2
    at, _ = moved_once(world, tmp_path)
    write_lf(at.repo / CONFIG, (at.repo / CONFIG).read_text("utf-8").replace('title = "Notes"', 'title = "Our notes"'))
    before = everything(at)
    done = at.tessr("registry", "move", "decisions", "--path", "docs/moved")
    assert done.code == 1 and f"tessr: error[E-REWRITE-DIRTY]: {CONFIG}: " in done.err, at.story()
    assert everything(at) == before, at.story()


def test_a_registry_with_no_entry_moves_twice_before_one_commit(world, tmp_path):
    # refs: AC-348, ADR-26.2.24.2
    _, repo = drafted_fixture(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace("[global]\n", NOTES + "[global]\n", 1))
    land(world, repo, "a registry with no entry")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    at = Scene(world, tmp_path, repo)
    ok(at.tessr("registry", "move", "notes", "--path", "docs/new"), "the first move")
    line = printed(ok(at.tessr("registry", "move", "notes", "--path", "docs/third"), "the second move"))
    assert at.run(line).returncode == 0, at.story()
    assert at.commits() == [[CONFIG]] and 'path = "docs/third"' in world.git(repo, "show", f"origin/main:{CONFIG}"), \
        at.story()
    at.nothing_leaked()


def test_a_configuration_edited_by_hand_is_committed_before_a_move_under_other_words(world, tmp_path):
    # refs: AC-49, AC-348, ADR-26.2.24.2
    at = scene(world, tmp_path, "move", strangers=False)
    write_lf(at.repo / CONFIG, (at.repo / CONFIG).read_text("utf-8").replace("[registries.decisions]\n",
                                                                         "[registries.decisions]\n# mine\n", 1))
    before = everything(at)
    line = refused(at, *ACTS["move"].argv(at))
    assert line == f"commit those changes, then run it again: {DECISIONS}", line
    assert everything(at) == before, at.story()


# -- a sync beside its reader's own change ------------------------------------------------------------------------------

@pytest.mark.parametrize("branch, where, strangers, staged", [
    ("main", "", False, True), ("main", "docs", True, False), ("topic", "", True, True), ("topic", "", False, False),
], ids=["staged", "unstaged-beside-strangers", "staged-on-a-branch", "unstaged-on-a-branch"])
def test_a_sync_leaves_the_commit_of_its_readers_change_to_its_reader(world, tmp_path, branch, where, strangers, staged):
    # refs: AC-275, ADR-26.2.24.2
    at = renumbered(world, tmp_path, where, strangers, branch)
    renumber(at, DOCUMENT)
    if staged:
        world.git(at.repo, "add", DOCUMENT)
    before, head = at.state(), world.git(at.repo, "rev-parse", "HEAD")
    line = printed(ok(at.tessr("sync"), "sync"))
    names = CITING if staged else f"{CITING} {DOCUMENT}"
    assert line.replace(f"cd {at.repo.as_posix()} && ", "") == f"git add {names}; commit that with your change to {DOCUMENT}", line
    [adds] = commands(line)
    assert at.run(adds).returncode == 0 and at.state() == before, at.story()
    assert world.git(at.repo, "rev-parse", "HEAD") == head, "the line commits its reader's change\n" + at.story()
    ran = at.run(f'cd {at.repo.as_posix()} && git commit -m "Renumber the choice" -- {CITING} {DOCUMENT}')
    assert ran.returncode == 0, "the hook refuses the commit that the words describe\n" + at.story()
    assert at.commits() == [sorted([CITING, DOCUMENT])] and at.state() == before, at.story()


def test_a_sync_names_every_change_of_its_reader_that_it_follows(world, tmp_path):
    # refs: AC-275, ADR-26.2.24.2
    at = renumbered(world, tmp_path)
    renumber(at, DOCUMENT)
    renumber(at, SECOND_DOCUMENT)
    world.git(at.repo, "add", SECOND_DOCUMENT)
    line = printed(ok(at.tessr("sync"), "sync"))
    adds, words = line.split("; ", 1)
    assert adds == f"git add {CITING} {DOCUMENT}", line
    assert words == f"commit that with your change to {DOCUMENT} and {SECOND_DOCUMENT}", line


def test_a_validation_that_rewrites_a_debt_file_leaves_the_commit_to_its_reader(world, tmp_path):
    # refs: AC-275, ADR-26.2.24.2, ADR-34.2.11.3
    at = renumbered(world, tmp_path, branch="work")
    text = (at.repo / CONFIG).read_text("utf-8")
    assert "[citations]" not in text, "the premise: the fixture declares no table of citations"
    write_lf(at.repo / CONFIG, text.replace("[registries.", f'[citations]\ndebt = ["{CITING}"]\n\n[registries.', 1))
    world.git(at.repo, "commit", "-q", "--no-verify", "-m", "The debt", "--", CONFIG)
    world.git(at.repo, "push", "-q", "origin", "work", "work:main")
    assert at.run(printed(ok(at.tessr("draft", "start"), "draft start")).split("; ")[0]).returncode == 0, at.story()
    ok(at.tessr("mint", "decisions", "New"), "a drafted mint")
    world.commit_all(at.repo, "a drafted decision")
    world.git(at.repo, "push", "-q", "origin", "work")
    renumber(at, DOCUMENT)
    line = printed(ok(at.tessr(*ACTS["draft-stop"].argv(at)), "draft stop"))
    add, *words = line.split("; ")
    assert add.startswith("git add ") and {MOVES, CITING, DOCUMENT} <= set(add.split(" ")), line
    assert words == [f"commit that with your change to {DOCUMENT}",
                     "until this commit, the branch still drafts and cannot land"], line
    head = world.git(at.repo, "rev-parse", "HEAD")
    assert at.run(add).returncode == 0 and world.git(at.repo, "rev-parse", "HEAD") == head, at.story()
    assert at.run('git commit -m "Validate, with my change"').returncode == 0, at.story()
    assert world.git(at.repo, "status", "--porcelain") == "", at.story()


def test_a_sync_beside_a_document_renamed_edited_and_relinked_leaves_one_commit_to_make(world, tmp_path):
    # refs: AC-275, ADR-26.2.24.2
    at = renumbered(world, tmp_path)
    renamed = "docs/decisions/the-choice.md"
    write_lf(at.repo / "docs/links.md", f"# Links\n\n[The choice](decisions/{Path(DOCUMENT).name}).\n")
    land(world, at.repo, "a page that links it")
    base = world.git(at.repo, "rev-parse", "HEAD")
    world.git(at.repo, "mv", DOCUMENT, renamed)
    write_lf(at.repo / renamed, SECTIONS.format(1).replace("## 2 Choice", "## 3 Choice").replace(
        "Why we ask.", "Another reason altogether, told at length in the words of today.\n" * 6))
    ok(at.tessr("relink", "DEC-1", renamed), "relink")
    write_lf(at.repo / "docs/links.md", f"# Links\n\n[The choice](decisions/{Path(renamed).name}).\n")
    line = printed(ok(at.tessr("sync"), "sync"))
    adds, words = line.split("; ", 1)
    assert CITING in adds and words.startswith("commit that with your change to ") and renamed in words, line
    assert "git commit" not in line and "git push" not in line, line
    ran = at.run(f'{adds} && git add {MOVES} {renamed} docs/links.md && git commit -m "Rename and renumber"')
    assert ran.returncode == 0, "the hook refuses the whole change\n" + at.story()
    assert at.commits(base) == [sorted([CITING, MOVES, DOCUMENT, renamed, "docs/links.md"])], at.story()


# -- the first configuration of a repository with documents -------------------------------------------------------------

OLD, UNNUMBERED = ["docs/adr/001-a.md", "docs/adr/002-b.md"], ["docs/adr/003-c.md", "docs/adr/notes.md"]
BESIDE = ("docs/adr/.env", ".env", "docs/adr/dump.sql", STAGED)


class Standing(Reader):
    """The reader whose shell keeps the folder that a line leaves it in."""

    def __init__(self, world, tmp_path: Path, repo: Path, at: str, remote: bool, squash: bool):
        super().__init__(world, tmp_path, repo, remote, squash)
        self.at, self.stood = repo / at, tmp_path / "stood"
        self.env["STOOD"] = str(self.stood)

    def sh(self, line: str):
        ran = run_bounded(["sh", "-c", f'{line}\nended=$?\n{STANDS} > "$STOOD"\nexit $ended'], cwd=self.at, env=self.env,
                          capture_output=True, encoding="utf-8")
        self.told.append(f"{self.at}$ {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}")
        self.at = Path(self.stood.read_text("utf-8").removesuffix("\n"))
        return ran

    def follow(self, line: str) -> None:
        """`line`, then the last `next:` of what each line prints, a refusal of `tessr init` that waits for the landing
        among them; the line that names the agent files ends the route."""
        waiting = judge().clauses(line)
        for _ in range(STEPS * 2):
            if not waiting:
                return
            clause = waiting.pop(0)
            if LANDING.search(clause):
                self.land()
            for command in commands(clause):
                ran = self.sh(command)
                then = last_next(ran.stdout) or last_next(ran.stderr)
                if ran.returncode != 0:
                    assert "error[E-CONFIG-SOURCE]" in ran.stderr and then, "\n".join(self.told)
                    waiting = []
                if then and AGENTS not in then and (command.endswith("--plan") or not waiting):
                    waiting = [*judge().clauses(then), *waiting]
        raise AssertionError("the route does not end\n" + "\n".join(self.told))


def last_next(text: str) -> str:
    return next((line.strip().removeprefix("next: ") for line in reversed(text.splitlines())
                 if line.strip().startswith("next: ")), "")


def first(world, history: bool, remote: bool) -> Path:
    """A repository that never held a configuration: its two numbered documents committed with `history`, else beside
    the others and never committed; a clone of its remote, an empty one with no `history`."""
    documents = {path: f"# {path[9:12]}\n" for path in OLD}
    bare = world.bare("acme.git") if remote else None
    if remote and not history:
        repo = world.clone(bare, "acme")
    else:
        seed = repo = world.repo("seed" if remote else "acme")
        if history:
            (seed / "docs/adr").mkdir(parents=True)
            for path, text in documents.items():
                write_lf(seed / path, text)
            world.commit_all(seed, "two decisions")
        if remote:
            world.git(seed, "remote", "add", "origin", str(bare))
            world.git(seed, "push", "-q", "origin", "main")
            world.record_default(seed, bare)
            repo = world.clone(bare, "acme")
    (repo / "docs/adr").mkdir(parents=True, exist_ok=True)
    for path, text in {**({} if history else documents), "docs/adr/003-c.md": "# C\n", "docs/adr/notes.md": "# Notes\n",
                       **{path: TOKEN for path in BESIDE}}.items():
        write_lf(repo / path, text)
    world.git(repo, "add", STAGED)
    return repo


def nested(world, repo: Path) -> Path:
    """Another repository inside the documents' folder, which nobody declared."""
    inner = repo / "docs/adr/vendor"
    inner.mkdir()
    world.git(inner, "init", "-q")
    write_lf(inner / "004-theirs.md", "# Theirs\n")
    world.commit_all(inner, "theirs")
    write_lf(inner / "loose.txt", TOKEN)
    return inner


def drafted_line(world, tmp_path, repo: Path, at: str) -> str:
    done = world.tessr(repo / at, "init", "--defaults", env=shim(tmp_path))
    assert done.code == 0, done.out + done.err
    return printed(done)


DOCUMENTS = ('git add docs/adr/003-c.md docs/adr/notes.md && git commit -m "Add the documents" -- docs/adr/003-c.md '
             "docs/adr/notes.md && git push origin main")


def test_init_lands_the_documents_and_then_its_configuration(world, tmp_path):
    # refs: AC-421, ADR-26.2.24.2
    repo = first(world, history=True, remote=True)
    assert drafted_line(world, tmp_path, repo, "") == (
        f'{DOCUMENTS} && git add {CONFIG} && git commit -m "Declare Tessera registries" -- {CONFIG} && git push origin main '
        "&& tessr init")


ROUTES = pytest.mark.parametrize("branch, squash", [("main", False), ("topic", False), ("topic", True)],
                                 ids=["on-main", "merged", "squashed"])


def followed(world, tmp_path, repo: Path, at: str, remote: bool, squash: bool = False) -> tuple[Standing, str]:
    """`tessr init` in `at` and its `next:` to the last: every stranger as it was, and none of them landed."""
    git = world.git
    mine = {path: (repo / path).read_bytes() for path in BESIDE}
    inner = nested(world, repo)
    inside = git(inner, "rev-parse", "HEAD"), git(inner, "status", "--porcelain")
    base = git(repo, "rev-parse", "--verify", "-q", "HEAD", check=False)
    reader = Standing(world, tmp_path, repo, at, remote, squash)
    reader.follow(drafted_line(world, tmp_path, repo, at))
    told = "\n".join(reader.told)
    assert {path: (repo / path).read_bytes() for path in BESIDE} == mine, told
    assert git(repo, "diff", "--cached", "--name-only") == STAGED, told
    assert (git(inner, "rev-parse", "HEAD"), git(inner, "status", "--porcelain")) == inside, told
    held = Path(git(repo, "remote", "get-url", "origin")) if remote else repo
    landed = git(held, "ls-tree", "-r", "--name-only", "main").splitlines()
    assert sorted(set(landed) - {".gitattributes"}) == sorted([CONFIG, *OLD, *UNNUMBERED]), told
    rows = git(held, "cat-file", "-p", "refs/tessera/alloc/adr:entries").splitlines()
    assert len(rows) == 4, told
    return reader, base


@pytest.mark.parametrize("at", ["", "docs"], ids=["top", "subfolder"])
@ROUTES
def test_inits_line_followed_to_its_last_adopts_every_document_and_lands_nothing_else(world, tmp_path, branch,
                                                                                         squash, at):
    # refs: AC-421, ADR-26.2.24.2
    repo = first(world, history=True, remote=True)
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    followed(world, tmp_path, repo, at, True, squash)


@pytest.mark.parametrize("at", ["", "docs"], ids=["top", "subfolder"])
@pytest.mark.parametrize("history, remote", [(True, False), (False, False), (False, True)],
                         ids=["local", "no-commit", "an-empty-remote"])
def test_init_with_no_remote_or_no_commit_takes_nothing_else(world, tmp_path, history, remote, at):
    # refs: AC-421, ADR-26.2.24.2
    repo = first(world, history=history, remote=remote)
    followed(world, tmp_path, repo, at, remote)


# -- another repository's folder ----------------------------------------------------------------------------------------

def test_in_another_repository_inside_this_one_the_line_commits_in_that_one(world, tmp_path):
    # refs: AC-39, AC-421, ADR-26.2.24.2
    at = scene(world, tmp_path, "move")
    inner = at.repo / "docs/lib"
    (inner / "docs/adr").mkdir(parents=True)
    world.git(inner, "init", "-q")
    world.clones.append(inner)
    write_lf(inner / "docs/adr/0001-a.md", "# A\n")
    world.commit_all(inner, "theirs")
    outside = world.git(at.repo, "rev-parse", "HEAD"), at.state()
    at.at = inner / "docs"
    line = printed(at.tessr("init", "--defaults"))
    assert line.startswith(f"cd {inner.as_posix()} && git add {CONFIG} && git commit "), at.story()
    assert at.run(f'cd {inner.as_posix()} && git add {CONFIG} && git commit -m "Declare Tessera registries" -- {CONFIG}').returncode == 0
    assert world.git(inner, "show", "--format=", "--name-only", "HEAD") == CONFIG, at.story()
    assert (world.git(at.repo, "rev-parse", "HEAD"), at.state()) == outside, at.story()
