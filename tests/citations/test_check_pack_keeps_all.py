"""No line that repairs a store takes an object out of it, whatever names it (AC-draft-5017b5-1): an operation of git's in
progress, a pack that the user keeps, nothing at all; and what a real kill or another disk leaves is repaired."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

import pytest

from support.catfile import engine_pid
from support.damage import is_whole, object_damaged
from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.lacking import CHECKS, ask, commands, egit, emptied, ended, forgotten, loose, repaired
from support.world import SRC, World, path_first, run_bounded, write_lf, write_sitecustomize, deletable, remove_tree

QUIET = {"GIT_EDITOR": "true", "GIT_SEQUENCE_EDITOR": "true"}
OPERATIONS = {"a merge with its autostash": (("merge", "--autostash", "--no-ff", "side"), ("commit", "--no-edit")),
              "a cherry-pick": (("cherry-pick", "side"), ("cherry-pick", "--continue")),
              "a revert": (("revert", "HEAD~1"), ("revert", "--continue")),
              "a rebase with its autostash": (("rebase", "--autostash", "side"), ("rebase", "--continue"))}


def git(world: World, tree: Path, *argv: str) -> int:
    return run_bounded(["git", *argv], cwd=tree, env={**world.env, **QUIET}, capture_output=True).returncode


def stopped(world: World, tree: Path, operation: str) -> None:
    """`operation` stopped in `tree` at a conflict in `docs/own.md`, with an edit that is not committed."""
    def committed(text: str) -> None:
        write_lf(tree / "docs/own.md", text)
        world.git(tree, "add", "docs/own.md", "docs/spare.md")
        world.git(tree, "commit", "-q", "--no-verify", "-m", f"it says{text.strip('# \n')}")

    start = world.git(tree, "symbolic-ref", "--short", "HEAD")
    write_lf(tree / "docs/spare.md", "Spare.\n")
    committed("# Base\n")
    world.git(tree, "checkout", "-q", "-b", "side")
    committed("# Theirs\n")
    world.git(tree, "checkout", "-q", start)
    if operation == "a revert":
        committed("# Between\n")
    committed("# Ours\n")
    write_lf(tree / "docs/spare.md", "Spare, edited and never committed.\n")
    assert git(world, tree, *OPERATIONS[operation][0]) != 0, "the operation met no conflict"
    world.git(tree, "branch", "-q", "-D", "side")


def objects(world: World, repo: Path) -> set[str]:
    """Every object that the store holds, by the names in its packs and its files: a damaged pack is not read."""
    store = repo / ".git/objects"
    found = {path.parent.name + path.name for path in store.glob("??/*")}
    for index in store.glob("pack/*.idx"):
        listed = run_bounded(["git", "show-index"], cwd=repo, env=world.env, input=index.read_bytes(), capture_output=True,
                             check=True).stdout.decode()
        found |= {row.split()[1] for row in listed.splitlines()}
    return found


def packed(world: World, repo: Path, *kept: str) -> Path:
    """Every object of the store in one pack, each whole there, and `kept` in a second that has a `.keep` file: the first."""
    store = repo / ".git/objects"
    held = objects(world, repo)
    aside = Path(tempfile.mkdtemp(dir=store))  # on its disk: git cannot move a pack to another
    names = []
    for oids in (held - set(kept), set(kept)):
        if oids:
            done = run_bounded(["git", "pack-objects", "-q", "--window=0", str(aside / "pack")], cwd=repo, env=world.env,
                               input="".join(f"{oid}\n" for oid in sorted(oids)).encode(), capture_output=True, check=True)
            names.append(f"pack-{done.stdout.decode().strip()}")
    for path in [*store.glob("pack/*"), *store.glob("??/*")]:
        deletable(path).unlink()
    for path in aside.iterdir():
        shutil.copyfile(path, store / "pack" / path.name)
    remove_tree(aside)
    if kept:
        write_lf(store / f"pack/{names[1]}.keep", "")
    return store / f"pack/{names[0]}.pack"


def spoilt(world: World, where: str, operation: str) -> tuple[Path, Path, dict, set[str], str]:
    """A clone, the working tree where `operation` is stopped, its answers, its objects and the `next:` line. No reflog
    names anything, one object has no name at all, and an object that `origin` holds is damaged."""
    repo = tree = whole_clone(world, hiding_fixture(world), "lossy")
    if where == "a linked worktree":
        tree = world.root / "linked"
        world.git(repo, "worktree", "add", "-q", "-b", "beside", str(tree))
        world.clones.append(tree)
    stopped(world, tree, operation)
    write_lf(world.root / "unnamed", "Nothing names this.\n")
    unnamed = world.git(repo, "hash-object", "-w", str(world.root / "unnamed"))
    write_lf(world.root / "kept", "In a pack that the user keeps.\n")
    kept = world.git(repo, "hash-object", "-w", str(world.root / "kept"))
    wanted = ask(world, tree, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    ended(world, tree)
    for index in (repo / ".git").rglob("tessera/index"):
        shutil.rmtree(index)
    for log in [path for path in (repo / ".git").rglob("logs") if path.is_dir()]:
        shutil.rmtree(log)
    pack, held = packed(world, repo, kept), objects(world, repo)
    assert {unnamed, kept} <= held
    object_damaged(world, repo, pack, world.git(repo, "rev-parse", "origin/main:docs/bad.md"))
    line = next(error for answer in ask(world, tree, CHECKS).values() if (error := egit(answer)))["next"]
    return repo, tree, wanted, held, line


@pytest.mark.parametrize("where", ["the clone", "a linked worktree"])
@pytest.mark.parametrize("operation", list(OPERATIONS))
def test_the_line_of_a_damaged_pack_leaves_an_operation_in_progress_whole(world, operation, where):
    # refs: AC-draft-5017b5-1
    repo, tree, wanted, held, line = spoilt(world, where, operation)
    repaired(world, repo, line, where=tree)
    gone = held - objects(world, repo)
    assert gone == set(), f"{len(gone)} of {len(held)} objects have left the store"
    is_whole(world, repo)
    assert ask(world, tree, CHECKS) == wanted
    write_lf(tree / "docs/own.md", "# Settled\n")
    world.git(tree, "add", "docs/own.md")
    assert git(world, tree, *OPERATIONS[operation][1]) == 0, f"{operation} does not go on"
    assert (tree / "docs/own.md").read_text("utf-8") == "# Settled\n"
    assert (tree / "docs/spare.md").read_text("utf-8") == "Spare, edited and never committed.\n"


# -- a variable that leads git elsewhere ----------------------------------------------------------------------------

LEADING = {"GIT_ALTERNATE_OBJECT_DIRECTORIES": "{repo}/.git/objects", "GIT_COMMON_DIR": "{repo}/.git",
           "GIT_NAMESPACE": "elsewhere", "GIT_OBJECT_DIRECTORY": "{repo}/.git/objects",
           "GIT_QUARANTINE_PATH": "{repo}/.git/objects", "GIT_REFERENCE_BACKEND": "files://{repo}/.git",
           "GIT_WORK_TREE": "{repo}"}
"""The variables that a line unsets, each with a value that leads to the clone itself, as a hook of git's has them."""
EXPORTED = [("GIT_DIR",)] + [(name,) for name in LEADING if name != "GIT_WORK_TREE"] + [(name, "GIT_DIR") for name in LEADING]
KINDS = ["the pack", "an object, beside a ref whose own is lost"]


def leading(repo: Path, names: tuple[str, ...]) -> dict[str, str]:
    return {name: str(repo / ".git") if name == "GIT_DIR" else LEADING[name].format(repo=repo) for name in names}


def refs_and_settings(repo: Path) -> dict[str, bytes]:
    folder = repo / ".git"
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in (folder / "config", folder / "packed-refs", folder / "HEAD", *(folder / "refs").rglob("*"))
            if path.is_file()}


def led_astray(world: World, kind: str, name: str = "lossy") -> tuple[Path, dict, set[str]]:
    """A clone with a commit that was never pushed and a linked worktree, damaged; its answers and its objects."""
    source = world.root / "repo"
    repo = whole_clone(world, source if source.exists() else hiding_fixture(world), name)
    write_lf(repo / "docs/own.md", f"# Never pushed, of {name}\n")
    world.git(repo, "add", "docs/own.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", f"never pushed, of {name}")
    world.git(repo, "worktree", "add", "-q", "-b", "beside", str(world.root / f"linked-{name}"))
    spoilt_one = world.git(repo, "rev-parse", "origin/main:docs/bad.md")
    held = objects(world, repo)
    pack = packed(world, repo)
    if kind != "the pack":
        write_lf(repo / ".git/refs/heads/gone", "0123456789" * 4 + "\n")
    wanted = ask(world, repo, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    forgotten(world, repo)
    if kind == "the pack":
        object_damaged(world, repo, pack, spoilt_one)
    else:
        for path in pack.parent.glob(f"{pack.stem}.*"):
            shutil.move(path, world.root / path.name)
        run_bounded(["git", "unpack-objects", "-q"], cwd=repo, env=world.env, input=(world.root / pack.name).read_bytes(),
                    capture_output=True, check=True)
        deletable(loose(world, repo / ".git")[spoilt_one]).unlink()
    return repo, wanted, held


def line_of(world: World, repo: Path, env: dict[str, str], running: bool = False) -> tuple[str, str]:
    """The `next:` of a command of `env`, and its one command: of an engine that it started or, where `running`, of one
    that a command with none of these variables did."""
    if running:
        world.tessr(repo, "status")
        pid = engine_pid(repo)
    line = next(error for answer in ask(world, repo, CHECKS, env).values() if (error := egit(answer)))["next"]
    assert not running or engine_pid(repo) == pid, "the premise: the engine that ran answers"
    (command,) = commands(line)
    ended(world, repo)
    return line, command


@pytest.mark.parametrize("names", [(), *EXPORTED], ids=lambda names: " and ".join(names) or "none")
@pytest.mark.parametrize("kind", KINDS)
def test_a_variable_that_leads_git_elsewhere_neither_stops_the_line_nor_harms(world, kind, names):
    # refs: AC-draft-5017b5-1
    repo, wanted, held = led_astray(world, kind)
    env, before = leading(repo, names), refs_and_settings(repo)
    line, command = line_of(world, repo, env, running=True)
    first, _, rest = command.partition(" && ")
    unset = set(first.split()[1:]) if first.startswith("unset ") else set()
    wanted_unset = set() if names == ("GIT_DIR",) else set(names)  # left as it is, it leads to this clone
    assert unset == wanted_unset and "unset " not in rest, line
    assert ("; in fish, set -e stands for unset" in line) is bool(wanted_unset), line
    repaired(world, repo, line, env=env)
    assert held - objects(world, repo) == set(), line
    assert refs_and_settings(repo) == before, line
    assert ask(world, repo, CHECKS) == wanted, line


@pytest.mark.parametrize("name", ["GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY"])
def test_a_line_that_unsets_a_variable_repairs_from_a_linked_worktree_and_from_any_folder(world, name):
    # refs: AC-draft-5017b5-1
    """Once the variable is gone, each git of the line still finds the clone, wherever the shell is."""
    repo, _, held = led_astray(world, "the pack")
    tree = world.root / "linked-lossy"
    world.clones.append(tree)
    env = leading(repo, (name,))
    line, _ = line_of(world, tree, env)
    repaired(world, repo, line, env=env, where=world.root)
    assert held - objects(world, repo) == set(), line
    is_whole(world, repo)


def test_where_a_variable_names_another_clone_the_line_repairs_that_one(world):
    # refs: AC-draft-5017b5-1
    other, wanted, held = led_astray(world, "the pack", "another")
    here = whole_clone(world, world.root / "repo", "here")
    before = {path: path.read_bytes() for path in (here / ".git/objects").rglob("*") if path.is_file()}
    env = {"GIT_COMMON_DIR": str(other / ".git")}
    line, _ = line_of(world, here, env)
    for command in commands(line):
        done = run_bounded(["sh", "-c", command], cwd=here, env={**world.env, **env}, capture_output=True)
        assert done.returncode == 0, f"{command}: {done.stderr!r}"
    assert held - objects(world, other) == set(), line
    assert {path: path.read_bytes() for path in (here / ".git/objects").rglob("*") if path.is_file()} == before, line
    assert ask(world, other, CHECKS) == wanted, line


ASTRAY = {"a healthy branch, in a linked worktree": ("GIT_REFERENCE_BACKEND", "linked", None),
          "a healthy branch, in the main worktree": ("GIT_REFERENCE_BACKEND", "main", None),
          "a broken branch": ("GIT_COMMON_DIR", "main", "refs/heads/topic"),
          "a broken branch of a linked worktree": ("GIT_COMMON_DIR", "linked", "refs/heads/beside"),
          "a broken HEAD": ("GIT_REFERENCE_BACKEND", "main", "HEAD"),
          "a broken HEAD of a linked worktree": ("GIT_COMMON_DIR", "linked", "worktrees/linked-one/HEAD")}
"""Each case: the variable that names the other clone, where the command runs, and what is broken in this one."""


def with_branches(world: World, name: str) -> Path:
    """A clone and a linked worktree, their branches `topic` and `beside` at commits of its own."""
    repo = whole_clone(world, world.root / "repo", name)
    world.git(repo, "checkout", "-q", "-b", "topic")
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", f"topic of {name}")
    tree = world.root / f"linked-{name}"
    world.git(repo, "worktree", "add", "-q", "-b", "beside", str(tree))
    world.clones.append(tree)
    world.git(tree, "commit", "-q", "--allow-empty", "--no-verify", "-m", f"beside of {name}")
    return repo


@pytest.mark.parametrize("case", list(ASTRAY))
def test_the_line_of_a_ref_leaves_each_healthy_one_of_two_clones_at_its_commit(world, case):
    # refs: AC-draft-5017b5-1
    """Run as printed where a variable names the other clone. What is still broken then has a line that repairs it."""
    variable, where, broken = ASTRAY[case]
    hiding_fixture(world)
    repo, other = with_branches(world, "one"), with_branches(world, "two")
    trees = [repo, world.root / "linked-one", other, world.root / "linked-two"]
    tree = trees[1] if where == "linked" else repo
    asks = (*CHECKS, ("status",))
    healthy = ask(world, tree, asks)
    assert not any(egit(answer) for answer in healthy.values()), healthy
    ended(world, tree)

    def heads() -> dict[str, str]:
        """Each branch and `HEAD` of both clones, but what is broken."""
        found = {}
        for at in trees:
            for name in ("HEAD", "refs/heads/topic", "refs/heads/beside"):
                found[f"{at.name} {name}"] = world.git(at, "rev-parse", "--verify", "-q", name, check=False)
        return found

    before = heads()
    if broken is not None:
        write_lf(repo / ".git" / broken, "ref: refs/../config\n" if broken.endswith("HEAD") else "word\n")
    standing = {name: oid for name, oid in heads().items() if oid == before[name]}
    value = str(other / ".git")
    env = {variable: f"files://{value}" if variable == "GIT_REFERENCE_BACKEND" else value}
    error = next((error for answer in ask(world, tree, asks, env).values() if (error := egit(answer))), None)
    ended(world, tree)
    if error is not None:
        line = error["next"]
        said = commands(line.replace("<branch>", "beside" if where == "linked" else "topic"))
        assert all(command.startswith(f"unset {variable} && ") for command in said), line
        for command in said:
            run_bounded(["sh", "-c", command], cwd=tree, env={**world.env, **env}, capture_output=True)
        assert {name: oid for name, oid in heads().items() if name in standing} == standing, line
    for _ in range(3):
        if (error := next((error for answer in ask(world, tree, asks).values() if (error := egit(answer))), None)) is None:
            break
        repaired(world, repo, error["next"], branch="beside" if where == "linked" else "topic", where=tree)
    assert heads() == before
    assert ask(world, tree, asks) == healthy


MOVES = ["the index of a pack", "a partial clone's pack", "the last move", "an object left empty"]


@pytest.mark.parametrize("names", [(), ("GIT_NAMESPACE",), ("GIT_OBJECT_DIRECTORY", "GIT_DIR")],
                         ids=lambda names: " and ".join(names) or "none")
@pytest.mark.parametrize("what", MOVES)
def test_each_line_that_moves_or_deletes_a_file_first_unsets_what_leads_git_elsewhere(world, what, names):
    # refs: AC-draft-5017b5-1
    """The line that writes the index of a pack again moves nothing: it only repairs, with the variables or without."""
    source = hiding_fixture(world)
    if what == "a partial clone's pack":
        repo = partial_clone(world, source, "lossy", "blob:none")
        wanted = ask(world, repo, CHECKS)
        forgotten(world, repo)
        path = max((repo / ".git/objects/pack").glob("*.pack"), key=lambda one: one.stat().st_size)
        path.chmod(0o644)
        path.write_bytes(path.read_bytes()[:len(path.read_bytes()) // 2] + bytes(path.stat().st_size // 2))
    else:
        repo = whole_clone(world, source, "lossy")
        wanted = ask(world, repo, CHECKS)
        pack = packed(world, repo)
        forgotten(world, repo)
        if what == "the index of a pack":
            index = pack.with_suffix(".idx")
            index.chmod(0o644)
            index.write_bytes(index.read_bytes()[:-30] + bytes(30))
        elif what == "the last move":
            (repo / ".git/repair").mkdir()
            shutil.copytree(repo / ".git/objects/pack", repo / ".git/repair/pack")
            (repo / ".git/objects/pack").rename(repo / ".git/objects/repair")
        else:
            data = pack.read_bytes()
            remove_tree(pack.parent)
            pack.parent.mkdir()
            run_bounded(["git", "unpack-objects", "-q"], cwd=repo, env=world.env, input=data, capture_output=True, check=True)
            emptied(loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD:docs/bad.md")])
    env = leading(repo, names)
    line, command = line_of(world, repo, env)
    first, _, rest = command.partition(" && ")
    unset = set(first.split()[1:]) if first.startswith("unset ") else set()
    assert bool(re.search(r"(^|&& )(mv|rm) ", command)) is (what != "the index of a pack"), line
    if what != "the index of a pack" or not names:
        assert unset == set(names) and "unset " not in rest, line
        assert ("; in fish, set -e stands for unset" in line) is bool(names), line
    repaired(world, repo, line, env=env)
    assert ask(world, repo, CHECKS) == wanted, line


@pytest.mark.parametrize("shell", ["bash", "zsh", "fish"])
def test_a_line_that_unsets_a_variable_runs_in_each_shell(world, shell):
    # refs: AC-draft-5017b5-1
    """As printed it changes no file in fish, where it runs with `set -e` in the place of `unset`, as it says."""
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")
    repo, wanted, held = led_astray(world, "the pack")
    env = leading(repo, ("GIT_OBJECT_DIRECTORY", "GIT_DIR"))
    line, command = line_of(world, repo, env)
    if shell == "fish":
        def files() -> dict[Path, bytes]:
            return {path: path.read_bytes() for path in repo.rglob("*") if path.is_file()}

        before = files()
        done = run_bounded([shell, "-c", command], cwd=repo, env={**world.env, **env}, capture_output=True)
        assert done.returncode != 0 and files() == before, done
        command = command.replace("unset ", "set -e ", 1)
    done = run_bounded([shell, "-c", command], cwd=repo, env={**world.env, **env}, capture_output=True)
    assert done.returncode == 0, f"{command}: {done.stderr!r}"
    assert held - objects(world, repo) == set(), line
    assert ask(world, repo, CHECKS) == wanted, line


# -- another disk ----------------------------------------------------------------------------------------------------

OTHER = Path("/dev/shm")


@pytest.fixture
def elsewhere(world):
    if not OTHER.is_dir() or OTHER.stat().st_dev == world.root.stat().st_dev:
        pytest.skip("this machine has no second disk to put a store on")
    folder = Path(tempfile.mkdtemp(prefix="kleio-store-", dir=OTHER))
    yield folder
    for repo in world.clones:
        ended(world, repo)
    remove_tree(folder)


def halves(source: Path, target: Path, how: str) -> None:
    """What `mv`, killed at work from one disk to another, leaves of the move of a folder."""
    files = sorted(source.iterdir())
    if how == "in its copy":
        target.mkdir()
        for path in files[:len(files) // 2 + 1]:
            (target / path.name).write_bytes(path.read_bytes()[:path.stat().st_size // 2])
        return
    shutil.copytree(source, target)
    for path in files[:len(files) // 2] if how == "as it deletes" else files:
        deletable(path).unlink()


LEFT = pytest.mark.xfail(strict=True, reason="the next line does not end this move: both packs are whole, one in "
                                             "`repair/pack`, one in `objects/repair`, and the store has neither")


@pytest.mark.parametrize("killed", ["never", "in its copy", pytest.param("as it deletes", marks=LEFT),
                                    pytest.param("before it deletes the folder", marks=LEFT)])
def test_the_line_repairs_a_store_on_another_disk_and_what_its_kill_left_there(world, elsewhere, killed):
    # refs: AC-draft-5017b5-1
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    write_lf(repo / "docs/own.md", "# Never pushed\n")
    world.git(repo, "add", "docs/own.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "never pushed")
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    shutil.copytree(repo / ".git/objects", elsewhere / "objects")
    remove_tree(repo / ".git/objects")
    (repo / ".git/objects").symlink_to(elsewhere / "objects")
    pack, held = packed(world, repo), objects(world, repo)
    object_damaged(world, repo, pack, world.git(repo, "rev-parse", "origin/main:docs/bad.md"))
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    if killed != "never":
        (command,) = commands(line)
        parts = command.split(" && ")
        assert parts[-2] == "mv .git/objects/pack .git/repair/", parts
        run_bounded(["sh", "-c", " && ".join(parts[:-2])], cwd=repo, env=world.env, capture_output=True, check=True)
        halves(repo / ".git/objects/pack", repo / ".git/repair/pack", killed)
        found = ask(world, repo, CHECKS)
        line = next(error for answer in found.values() if (error := egit(answer)))["next"]
    repaired(world, repo, line)
    assert held - objects(world, repo) == set(), line
    assert ask(world, repo, CHECKS) == wanted, line
    is_whole(world, repo)


# -- a request that is killed ----------------------------------------------------------------------------------------

KILLER = """import os, signal, sys
_moves = []

def _killed(event, args):
    if event == "os.rename" and os.path.join("objects", "pack") in os.fsdecode(args[1]) and not os.path.exists({mark!r}):
        _moves.append(args)
        if len(_moves) == {at}:
            with open({mark!r}, "w") as file:
                file.write(" ".join(os.listdir(os.path.dirname(os.fsdecode(args[1])))))
            os.kill(os.getpid(), signal.SIGKILL)

sys.addaudithook(_killed)
"""


@pytest.mark.skipif(os.name == "nt", reason="no signal kills a process of Windows")
@pytest.mark.parametrize("at", [2, 3])
def test_an_engine_killed_as_it_stores_a_fetched_pack_leaves_one_that_the_next_request_reads(world, at):
    # refs: AC-draft-5017b5-1
    """Killed by SIGKILL, once, before its `at`-th file of the pack is moved; the client then asks a new engine."""
    source = hiding_fixture(world)
    asks = (("check", "--tree", "HEAD~2"),)
    wanted = ask(world, whole_clone(world, source, "healthy"), asks)
    repo = partial_clone(world, source, "partial", "blob:none")
    before = {path.name for path in (repo / ".git/objects/pack").iterdir()}
    folder, mark = world.root / "killer", world.root / "killed"
    write_sitecustomize(folder, KILLER.format(at=at, mark=str(mark)))
    ask(world, repo, asks, {"PYTHONPATH": path_first(folder, str(SRC))})
    ended(world, repo)
    left = {Path(name).suffix for name in set(mark.read_text("utf-8").split()) - before}
    assert left and not {".pack", ".idx"} <= left, f"the engine was not killed between two files: {left}"
    assert ask(world, repo, asks) == wanted
    folder = repo / ".git/objects/pack"
    names = {suffix: {path.stem for path in folder.glob(f"pack-*{suffix}")} for suffix in (".pack", ".idx")}
    assert names[".pack"] == names[".idx"], names


# -- two more clones -------------------------------------------------------------------------------------------------

def test_an_object_lost_beside_a_lost_branch_is_brought_in_a_sha_256_clone(world):
    # refs: AC-draft-5017b5-1
    source, far = hiding_fixture(world), world.root / "far"
    world.git(world.root, "init", "-q", "--object-format=sha256", "-b", "main", str(far))
    exported = run_bounded(["git", "fast-export", "--signed-tags=strip", "main"], cwd=source, env=world.env,
                           capture_output=True, check=True).stdout
    run_bounded(["git", "fast-import", "--quiet"], cwd=far, env=world.env, input=exported, capture_output=True, check=True)
    world.git(far, "reset", "-q", "--hard", "main")
    repo = world.root / "lossy"
    world.git(world.root, "clone", "-q", far.as_uri(), str(repo))
    world.clones.append(repo)
    write_lf(repo / ".git/refs/heads/gone", "0123456789abcdef" * 4 + "\n")
    wanted = ask(world, repo, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    forgotten(world, repo)
    deletable(loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD:docs/bad.md")]).unlink()
    line = next(error for answer in ask(world, repo, CHECKS).values() if (error := egit(answer)))["next"]
    assert "no-refs" in line, line
    repaired(world, repo, line)
    assert ask(world, repo, CHECKS) == wanted


@pytest.mark.skipif(os.name == "nt" or os.name == "posix" and os.geteuid() == 0, reason="this account reads a file whatever its mode")
def test_a_pack_that_the_account_may_not_read_is_not_called_damaged(world):
    # refs: AC-draft-5017b5-1
    """Its bytes are whole: once it can be read, the answers are the wanted ones, and no history is taken again."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo, CHECKS)
    pack = packed(world, repo)
    forgotten(world, repo)
    for path in (pack, pack.with_suffix(".idx")):
        path.chmod(0)
        found = ask(world, repo, CHECKS)
        path.chmod(0o444)
        lines = [error["next"] for answer in found.values() if (error := egit(answer))]
        assert lines and not [line for line in lines if re.search("damaged|index of a pack", line)], lines
        forgotten(world, repo)
        assert ask(world, repo, CHECKS) == wanted
