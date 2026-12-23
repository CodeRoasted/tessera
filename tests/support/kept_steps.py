"""The changes that the kept state's tests make to a clone (AC-601): each a step, called with the clone, which returns
once the change's last system call has. A step that needs a value of the clone reads it when it is taken."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

from support.kept import DEC_1, DEC_2, DEC_3, FILES, UNTRACKED_DEC_3, Clone
from support.world import run_bounded

Step = Callable[[Clone], object]
IGNORES = "/docs/dec/DEC-3.md\n"
"""An ignore rule for the one document that git does not track."""
ALPHA, OTHER = "Beacon alpha", "Beacon omega"
"""Two titles of one length."""


def git(*args: str) -> Step:
    return lambda clone: clone.git(*args)


def wrote(rel: str, text: str) -> Step:
    return lambda clone: clone.write(rel, text)


def beside(name: str, text: str) -> Step:
    """A file outside the clone."""
    return lambda clone: clone.write(f"../beside/{name}", text)


def appended(rel: str, text: str) -> Step:
    return lambda clone: clone.write(rel, clone.at(rel).read_text("utf-8") + text)


def edited(rel: str, old: str, new: str) -> Step:
    return lambda clone: clone.edit(rel, old, new)


def renamed(rel: str, to: str) -> Step:
    return lambda clone: clone.at(rel).rename(clone.at(to))


def removed(rel: str) -> Step:
    return lambda clone: clone.at(rel).unlink()


def made(rel: str) -> Step:
    return lambda clone: clone.at(rel).mkdir(parents=True)


def outside(clone: Clone, name: str) -> Path:
    path = clone.path.parent / "beside" / name
    path.parent.mkdir(exist_ok=True)
    return path


def linked(rel: str, name: str, text: str | None = None) -> Step:
    """`rel` replaced by a symbolic link to the file `name` outside the clone, which holds `text`, or what `rel` held."""
    def step(clone: Clone) -> None:
        path, target = clone.at(rel), outside(clone, name)
        target.write_bytes(path.read_bytes() if text is None else text.encode("utf-8"))
        path.unlink(missing_ok=True)
        path.parent.mkdir(exist_ok=True)
        path.symlink_to(target)
    return step


def dangling(rel: str, name: str) -> Step:
    """`rel` replaced by a symbolic link to the file `name` outside the clone, which is absent."""
    def step(clone: Clone) -> None:
        linked(rel, name)(clone)
        outside(clone, name).unlink()
    return step


def configured(key: str, name: str, *option: str) -> Step:
    """The git setting `key` naming the file `name` outside the clone."""
    return lambda clone: clone.git("config", *option, key, outside(clone, name).as_posix())


def same_size_and_time(clone: Clone) -> None:
    path = clone.path / DEC_1
    held = path.stat()
    clone.edit(DEC_1, ALPHA, OTHER)
    os.utime(path, ns=(held.st_atime_ns, held.st_mtime_ns))
    assert (path.stat().st_size, path.stat().st_mtime_ns) == (held.st_size, held.st_mtime_ns)


def replaced(clone: Clone) -> None:
    fresh = clone.write("../beside/new.md", FILES[DEC_1].replace(ALPHA, OTHER))
    os.replace(fresh, clone.path / DEC_1)


def hard_linked(rel: str, name: str) -> Step:
    return lambda clone: os.link(clone.at(rel), outside(clone, name))


def through_the_link(name: str, text: str) -> Step:
    def step(clone: Clone) -> None:
        with open(outside(clone, name), "r+b") as handle:
            handle.write(text.encode("utf-8"))
            handle.truncate()
    return step


def without_info(clone: Clone) -> None:
    for path in clone.at(".git/info").iterdir():
        path.unlink()
    clone.at(".git/info").rmdir()


def packed_line_changed(clone: Clone) -> None:
    """The Ledger ref moved in `packed-refs` alone, as `git pack-refs` leaves it: no loose file changes."""
    tip = clone.git("rev-parse", "refs/keep/new")
    path = clone.at(".git/packed-refs")
    lines = path.read_text("utf-8").splitlines()
    moved = [f"{tip} {line.split(' ', 1)[1]}" if line.endswith(" refs/tessera/fetched/origin/dec") else line
             for line in lines]
    assert moved != lines
    path.write_bytes(("\n".join(moved) + "\n").encode("utf-8"))


def new_ledger_kept_aside(clone: Clone) -> None:
    clone.git("fetch", "-q", "origin", "refs/tessera/alloc/dec:refs/keep/new")
    clone.git("pack-refs", "--all")


def replaced_blob(clone: Clone) -> None:
    """A replace ref over the blob of `DEC-1`, which the index and the default branch hold."""
    text = clone.write("../beside/blob.md", FILES[DEC_1].replace(ALPHA, OTHER))
    clone.git("replace", clone.git("rev-parse", f"HEAD:{DEC_1}"), clone.git("hash-object", "-w", str(text)))


def replaced_commit(clone: Clone) -> None:
    """A replace ref over the default branch's commit, whose replacement titles a Registry otherwise."""
    replacement(clone)
    clone.git("replace", clone.git("rev-parse", "refs/remotes/origin/main"), clone.git("rev-parse", "refs/keep/other"))


def replacement(clone: Clone) -> None:
    """`refs/keep/other`: the default branch's commit with one title of its configuration changed, and no other
    difference; the working tree and the index are left as they were."""
    main = clone.git("rev-parse", "refs/remotes/origin/main")
    text = clone.git("cat-file", "blob", f"{main}:.tessera/registries.toml").replace('"Rulings"', '"Judgments"') + "\n"
    blob = clone.git("hash-object", "-w", str(clone.write("../beside/other.toml", text)))
    index = {"GIT_INDEX_FILE": str(outside(clone, "other-index"))}
    world = clone.world
    run = lambda *args: ok_git(world, clone.path, index, *args)
    run("read-tree", main)
    run("update-index", "--cacheinfo", f"100644,{blob},.tessera/registries.toml")
    tree = run("write-tree")
    clone.git("update-ref", "refs/keep/other", clone.git("commit-tree", tree, "-p", f"{main}^", "-m", "other")
              if clone.git("rev-list", "--count", main) != "1" else clone.git("commit-tree", tree, "-m", "other"))


def ok_git(world, path: Path, env: dict[str, str], *args: str) -> str:
    done = run_bounded(["git", *args], cwd=path, env={**world.env, **env}, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def removed_entry(clone: Clone) -> None:
    """`DEC-2` removed by the last commit of the default branch: its brief shows the text that the commit before it
    held."""
    clone.git("rm", "-q", DEC_2)
    clone.git("commit", "-q", "--no-verify", "-m", "removed")
    clone.git("update-ref", "refs/remotes/origin/main", "HEAD")


def head_named_in(name: str) -> Step:
    """The id of `HEAD` in a file of the git directory: the clone reads as cut there."""
    return lambda clone: clone.write(f".git/{name}", clone.git("rev-parse", "HEAD") + "\n")


def mark_of_a_grant_held_elsewhere(clone: Clone) -> None:
    """`DEC-3` untracked, and a High-water mark of `dec` at the grant of it, a commit that this clone does not hold."""
    clone.write(DEC_3, UNTRACKED_DEC_3)
    origin = clone.git("remote", "get-url", "origin")
    grant = clone.world.git(Path(origin), "rev-parse", "refs/tessera/alloc/dec")
    clone.write("../beside/grant", grant)
    marks = clone.at(".git/tessera/high-water.json")
    held = json.loads(marks.read_text("utf-8")) if marks.exists() else {}
    marks.write_text(json.dumps({**held, "dec": {"ledger": grant, "counter": 3}}), "utf-8")


def granted_objects_borrowed(clone: Clone) -> None:
    objects = Path(clone.git("remote", "get-url", "origin")) / "objects"
    clone.write(".git/objects/info/alternates", f"{objects.as_posix()}\n")


def grant_fetched_by_its_id(clone: Clone) -> None:
    refs = clone.git("for-each-ref")
    clone.git("-c", "gc.auto=0", "-c", "maintenance.auto=false", "fetch", "-q", "--no-tags", "origin",
              outside(clone, "grant").read_text("utf-8"))
    assert clone.git("for-each-ref") == refs, "the fetch moved a ref"


def filtered(to: str) -> Step:
    """The program of the clean filter `spell`, rewritten: git reads `alpha` as `to` in every document it converts."""
    return lambda clone: clone.write("../beside/spell.sh", f"exec sed s/alpha/{to}/\n")


def filter_set(rel: str) -> Step:
    """`rel` converted by the clean filter `spell`."""
    def step(clone: Clone) -> None:
        filtered("gamma")(clone)
        clone.write(".git/info/attributes", f"{rel} filter=spell\n")
        clone.git("config", "filter.spell.clean", f'sh "{outside(clone, "spell.sh").as_posix()}"')
    return step


def monitored(changed: str) -> Step:
    """The program that `core.fsmonitor` names, rewritten: it says that `changed` was written since git last asked."""
    return lambda clone: clone.write("../beside/monitor.sh", f"#!/bin/sh\nprintf 'token\\0{changed}'\n").chmod(0o755)


def monitor_set(clone: Clone) -> None:
    """`core.fsmonitor` set to a program that says that nothing was written, and git's index made to believe it."""
    monitored("")(clone)
    clone.git("config", "core.fsmonitor", outside(clone, "monitor.sh").as_posix())
    clone.git("update-index", "--fsmonitor")
    clone.git("status")


def other_default_branch(clone: Clone) -> None:
    clone.git("update-ref", "refs/remotes/origin/other", "HEAD")


def another_commit(clone: Clone) -> None:
    """`HEAD` on a commit that lacks `DEC-2`, its document gone from the working tree and the index too."""
    clone.git("rm", "-q", DEC_2)
    clone.git("commit", "-q", "--no-verify", "-m", "without DEC-2")


def back_to(rev: str) -> Step:
    return lambda clone: clone.git("reset", "-q", "--hard", rev)


def nothing_declared(clone: Clone) -> None:
    """The default branch, as last fetched, declares no registry: every question is refused, with a `next:` line that
    names what to do from the branch checked out. `side` is at the same commit."""
    tree = clone.git("write-tree", "--prefix=docs/")
    clone.git("update-ref", "refs/remotes/origin/main", clone.git("commit-tree", tree, "-p", "HEAD", "-m", "bare"))
    clone.git("branch", "side")


def user_file(rel: str, text: str) -> Step:
    """A file of the user's home, its text formatted with the folder outside the clone."""
    def step(clone: Clone) -> None:
        path = Path(clone.world.env["HOME"]) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.format(beside=outside(clone, "").as_posix()).encode("utf-8"))
    return step


def user_setting(clone: Clone) -> None:
    clone.git("config", "--global", "core.excludesFile", outside(clone, "ignore").as_posix())


def in_git_order(folder: str) -> tuple[Step, ...]:
    """The files that make `folder` a repository, one at a time, in the order in which `git init` writes them."""
    return (made(f"{folder}/.git/refs/heads"), wrote(f"{folder}/.git/HEAD", "ref: refs/heads/main\n"),
            made(f"{folder}/.git/objects"),
            wrote(f"{folder}/.git/config", "[core]\n\trepositoryformatversion = 0\n\tbare = false\n"))


def git_file(clone: Clone) -> None:
    clone.world.git(clone.path.parent, "init", "-q", "--bare", "beside/apart.git")
    clone.write("docs/dec/notes/.git", f"gitdir: {outside(clone, 'apart.git').as_posix()}\n")


def moved_in(clone: Clone) -> None:
    clone.write("../beside/folder/new.md", "# New\n\nThe beacon of DEC-1.\n")
    outside(clone, "folder").rename(clone.at("docs/dec/moved"))
