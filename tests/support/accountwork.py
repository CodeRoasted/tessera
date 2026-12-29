"""A user's clone full of work found nowhere else, in which root's commands run or root holds a file, and the lines that
give the user a way out (ADR-3.2.2, "Another account"): what `next` must say, word by word, and what the clone must
still hold once it is done."""

from __future__ import annotations

import itertools
import json
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from support.accounts import IN_PLACE, ROOT, Accounts, refused
from support.environment import REGISTRIES
from support.world import configured

TWO_REGISTRIES = REGISTRIES.replace("[mcp]", """[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "directory"
path = "docs/rul"

[mcp]""")
UNCOMMITTED = "Found nowhere else.\n"
REPAIR = re.compile(r"^\s*next: (?:[^:]*, )?(?:[^:]* then )?(?:fetch the object|take again what is damaged|which git fetches again|"
                    r"write the index of a pack again): (.*?)(?:; (?:where |<repository> |\S*(?:'[^']*'\S*)*/pack keeps ).*)?$", re.M)
"""The line of `next` that brings back a missing object or a damaged pack (ADR-29.2.5), as the user pastes it."""
DIGESTS = """import hashlib, json, os, sys
out = {}
for folder, _, files in os.walk(sys.argv[1]):
    for name in files:
        path = os.path.join(folder, name)
        if not os.path.islink(path):
            with open(path, "rb") as file:
                out[os.path.relpath(path, sys.argv[1])] = hashlib.sha256(file.read()).hexdigest()
print(json.dumps(out))
"""


@dataclass
class Work:
    """The user's clone that root's commands run in, the tree the user works in, and what must be there at the end."""

    two: Accounts
    clone: Path
    tree: Path
    remote: Path | None
    held: str
    linked: list[Path] = field(default_factory=list)
    """Each linked worktree whose folder exists."""

    @property
    def git_dir(self) -> Path:
        return self.clone / ".git"

    def git(self, *argv: str) -> str:
        return self.two.ok(self.two.user, self.two.git_program, *argv, cwd=self.tree)

    def holds(self) -> str:
        """Each branch, each stash and the tip of the working tree, by its id."""
        return "\n".join((self.git("for-each-ref", "refs/heads"), self.git("stash", "list", "--format=%H"),
                          self.git("rev-parse", "HEAD")))

    def remote_given_back(self) -> None:
        """What root pushed is the user's in the remote, as on a server, which writes with one account."""
        self.two.as_root("chown", "-R", f"{self.two.user}:{self.two.user}", str(self.remote))

    def trees(self) -> None:
        """Three linked worktrees, each with a commit, a staged file and an uncommitted one of its own: inside the clone,
        beside it, and one whose folder is then deleted."""
        inside, outside, gone = self.clone / ".claude/worktrees/x", self.clone.with_name("it's outside"), self.clone.with_name("gone")
        for path in (inside, outside, gone):
            self.git("worktree", "add", "-q", "-b", f"of-{path.name.split()[-1]}", str(path))
            for name in ("committed", "staged", "uncommitted"):
                self.two.write(self.two.user, path / f"{name}-here.md", f"{name} in {path.name}\n")
            for argv in (("add", "committed-here.md"), ("commit", "-q", "--no-verify", "-m", "in it"), ("add", "staged-here.md")):
                self.two.ok(self.two.user, self.two.git_program, *argv, cwd=path)
        self.two.ok(self.two.user, "rm", "-rf", str(gone))
        self.linked = [inside, outside]

    def own(self, tree: Path) -> Path:
        """The folder of a linked worktree under the git directory."""
        return Path(self.two.ok(self.two.user, self.two.git_program, "rev-parse", "--absolute-git-dir", cwd=tree))

    def common(self, tree: Path) -> Path:
        """The git directory that a working tree shares, as git finds it from there."""
        said = self.two.ok(self.two.user, self.two.git_program, "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=tree)
        return Path(said)

    def ledgers(self, where: Path | None) -> str:
        if where is None:
            return ""
        return self.two.as_root(self.two.git_program, "-c", "safe.directory=*", "--git-dir", str(where), "for-each-ref",
                                "--format=%(refname) %(objectname)", "refs/tessera")

    def files(self) -> dict[str, str]:
        """The SHA-256 of each file of the git directory, what lies under `tessera/` aside."""
        found = json.loads(self.two.script_as_root(DIGESTS, str(self.git_dir)))
        return {path: digest for path, digest in found.items() if not path.startswith("tessera")}


def work(two: Accounts, place: str = "the clone") -> Work:
    """A clone that never fetched its ledgers, whose path holds a space and a quote, with the commit hook; a commit, a
    branch and two stashes that were never pushed, and an uncommitted file. Its remote has a new commit. The user works
    in the clone itself, or in a linked worktree."""
    first = two.clone(two.user, "first", registries=TWO_REGISTRIES)
    remote, clone = first.parent / "first.git", first.parent / "it's a clone"
    git = two.git_program

    def run(cwd: Path, *argv: str) -> None:
        two.ok(two.user, git, *argv, cwd=cwd)

    run(first.parent, "clone", "-q", f"file://{remote}", str(clone))
    for text in ("one", "two"):
        two.write(two.user, clone / "stashed.md", f"Stash {text}.\n")
        run(clone, "stash", "push", "-q", "-u", "-m", text)
    tree = clone
    if place != "the clone":
        tree = clone.with_name("it's linked")
        run(clone, "worktree", "add", "-q", "-b", "linked", str(tree))
    run(tree, "branch", "aside")
    two.write(two.user, tree / "committed.md", "Never pushed.\n")
    run(tree, "add", "committed.md")
    run(tree, "commit", "-q", "-m", "never pushed")
    assert two.tessr(two.user, clone, "setup", "hooks").code == 0
    two.kill_engines()
    two.ok(two.user, "rm", "-rf", str(clone / ".git/tessera"))
    two.write(two.user, tree / "uncommitted.md", UNCOMMITTED)
    two.write(two.user, first / "new.md", "New on the remote.\n")
    for argv in (("add", "new.md"), ("commit", "-q", "-m", "new"), ("push", "-q", "origin", "main")):
        run(first, *argv)
    refs = two.ok(two.user, git, "for-each-ref", "refs/tessera", cwd=clone)
    for ref in (line.split()[-1] for line in refs.splitlines()):
        run(clone, "update-ref", "-d", ref)
    two.trusts(clone, tree, remote)
    made = Work(two, clone, tree, remote, "")
    made.held = made.holds()
    return made


def local_work(two: Accounts) -> Work:
    """`work` in a repository with no remote: the clone alone holds its Ledgers. The user is on a branch behind `main`,
    whose `DEC-1` cites `DEC-999`."""
    clone = two.root / f"clones-{two.user}" / "it's a clone"
    made = Work(two, clone, clone, None, "")
    two.ok(two.user, two.git_program, "init", "-q", str(clone), cwd=clone.parent)
    two.write(two.user, clone / ".tessera/registries.toml", configured(TWO_REGISTRIES, ""))
    made.git("add", "-A")
    made.git("commit", "-q", "-m", "configuration")
    for argv in (("setup", "converge", "--new-ledger", "dec", "--new-ledger", "rul"), ("mint", "dec", "First")):
        said = two.tessr(two.user, clone, *argv)
        assert said.code == 0, f"{' '.join(argv)} in Local mode: {said}"
    made.git("add", "-A")
    made.git("commit", "-q", "-m", "first")
    made.git("branch", "topic")
    entry = next((clone / "docs/dec").glob("DEC-1*"))
    two.write(two.user, entry, "# DEC-1 \u2014 First\n\nIt cites DEC-999.\n")
    made.git("commit", "-q", "-a", "-m", "cites")
    made.git("checkout", "-q", "topic")
    for text in ("one", "two"):
        two.write(two.user, clone / "stashed.md", f"Stash {text}.\n")
        made.git("stash", "push", "-q", "-u", "-m", text)
    two.write(two.user, clone / "uncommitted.md", UNCOMMITTED)
    assert two.tessr(two.user, clone, "setup", "hooks").code == 0
    two.kill_engines()
    made.held = made.holds()
    return made


def root_works(made: Work) -> None:
    """Root's `check`, a mint in each Registry and a fetch, its engine ended. The user has the folder `tessera/` of
    the git directory back, or of the worktree's: its own way out is tested where it is alone."""
    two = made.two
    for argv in (("check",), ("mint", "dec", "Root's decision"), ("mint", "rul", "Root's ruling"), ("system", "fetch")):
        said = two.tessr(ROOT, made.tree, *argv)
        assert said.code == 0, f"root's {' '.join(argv)}: {said}"
    two.kill_engines()
    made.remote_given_back()
    two.as_root("find", str(made.git_dir), "-name", "tessera", "-type", "d", "-not", "-path", "*/refs/*", "-not", "-path",
                "*/logs/*", "-exec", "chown", "-R", f"{two.user}:{two.user}", "{}", "+")
    left = [path for path, (_, owner, *_) in two.tree(made.git_dir).items()
            if owner == ROOT and path.startswith(("objects/", "refs/"))]
    assert left, "the premise: root's git left files of root's in the git directory"


def told_in_place(made: Work, said) -> str:
    """The user's command is `E-GIT`, names a path of the git directory and root, and gives the line that copies."""
    following = refused(said, found="root", code="E-GIT")
    told = IN_PLACE.fullmatch(following)
    assert told is not None, f"`next` copies what is in the way, then puts the copy in its place: {following!r}"
    return told[1]


def no_ledger_moved(made: Work, before: tuple[str, str]) -> None:
    after = (made.ledgers(made.remote), made.ledgers(made.git_dir))
    assert after == before, f"a Ledger moved for a command that failed:\n{before}\n{after}"


DENIED = {"an object": ("check", "--tree", "default"), "a pack": ("check", "--tree", "default"),
          "the refs": ("check",), "a Registry's folder": ("mint", "rul", "Denied")}


def denied(made: Work, what: str) -> Path:
    """A path of the clone made root's, with no right for anyone else. The remote's branch holds a document that no
    commit of the user's does: the object is that document's, loose. The pack is the one that `git clone` made. Every
    Registry has granted a number whose document is gone, so that no document states the last one."""
    two = made.two
    first = made.clone.parent / "first" if made.remote else made.clone
    if made.remote:
        two.write(two.user, first / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nIt cites DEC-999.\n")
        for argv in (("add", "docs/dec/DEC-1.md"), ("commit", "-q", "-m", "cites"), ("push", "-q", "origin", "main")):
            two.ok(two.user, two.git_program, *argv, cwd=first)
    for registry in ("dec", "rul"):
        minted = two.tessr(two.user, first, "mint", registry, "Gone")
        assert minted.code == 0, minted
        if not made.remote:
            made.git("clean", "-fdq", "docs")
    objects, packs, branch = made.git_dir / "objects", [""], "main"
    if made.remote:
        packs, branch = two.ok(two.user, "sh", "-c", "ls pack/*.pack", cwd=objects).splitlines(), "origin/main"
        assert len(packs) == 1, f"the premise: git clone made one pack: {packs}"
        made.git("-c", "fetch.unpackLimit=1000", "fetch", "-q")
        assert two.tessr(two.user, made.tree, "system", "fetch").code == 0
    two.kill_engines()
    two.ok(two.user, "rm", "-rf", str(made.git_dir / "tessera/index"))
    blob = made.git("rev-parse", f"{branch}:docs/dec/DEC-1.md")
    path = {"an object": objects / blob[:2] / blob[2:], "a pack": objects / packs[0],
            "the refs": made.git_dir / "refs/tessera", "a Registry's folder": made.tree / "docs/rul"}[what]
    if what == "a Registry's folder":
        two.ok(two.user, "mkdir", "-p", str(path))
    two.as_root("sh", "-c", 'test -e "$1" && chown 0:0 "$1" && chmod "$2" "$1"', "sh", str(path),
                "go-w" if what == "a Registry's folder" else "go-rwx")
    return path


@dataclass
class Told:
    """The last answer, a copy of the whole clone, as the user reads it: its two steps to run, and where to go on."""

    copy: str
    repair: str | None
    there: Path
    whole: Path


def first_free(clone: Path) -> Path:
    return next(path for at in itertools.count(1) if not (path := clone.with_name(f"{clone.name}.{at}")).exists())


def last_answer(made: Work, tree: Path, linked: tuple[Path, ...]) -> tuple[str, Told]:
    """`next` for a command of the user's in `tree`, the linked worktrees named in this order. A step with nothing to do
    is not there: no worktree, no repair, and a mark in a repository with no remote alone."""
    q, copy = shlex.quote, first_free(made.clone)

    def moved(path: Path) -> Path:
        return copy / path.relative_to(made.clone) if path.is_relative_to(made.clone) else path

    steps = [f"printf 'gitdir: %s\\n' {q(str(moved(made.own(path))))} > {q(str(moved(path) / '.git'))}" for path in linked]
    if linked:
        steps.append(f"git -C {q(str(copy))} worktree repair {' '.join(q(str(moved(path))) for path in linked)}")
    if made.remote is None:
        steps.append(f"printf '%s\\n' {q(str(copy))} > {q(str(made.git_dir / 'tessera/left'))}")
    then = f"then tie to the copy what names the old clone: ( {'; '.join(steps)} ); " if steps else ""
    clone, there = q(str(made.clone)), moved(tree)
    text = (f"while no other git or tessr runs in this clone, copy it whole: ( cp -RP {clone} {q(str(copy))} ); go on without each "
            f"file that the copy names as one you may not read; at any other error, delete {q(str(copy))}, make room and copy "
            f"again; {then}run the command again in {q(str(there))}, and work no more in {clone}")
    return text, Told("", None, there, copy)


def told_to_copy(made: Work, said, path: Path, tree: Path | None = None) -> Told:
    """The user's command in `tree` is `E-GIT`, names `path` and root, and gives the last answer. Paths may be quoted in
    any way that a shell reads as the same words, and the worktrees come in any order."""
    following = refused(said, found=(str(path), "root"), code="E-GIT")
    wanted = [last_answer(made, tree or made.tree, linked) for linked in itertools.permutations(made.linked)]
    found = next((told for text, told in wanted if shlex.split(text) == shlex.split(following)), None)
    assert found is not None, f"`next` copies the whole clone:\n{following!r}\nand not, for example:\n{wanted[0][0]!r}"
    steps = re.fullmatch(r"while .*? whole: (\( cp .*? \)); go on .*? copy again; (?:then .*? clone: (\( .* \)); )?run the command .*", following)
    assert steps is not None, following
    return Told(steps[1], steps[2], found.there, found.whole)


def copied(made: Work, told: Told, code: int) -> None:
    """The user runs both steps as they are printed; `cp` exits `code`, 1 where it may not read a file."""
    said = made.two.run(made.two.user, "sh", "-c", told.copy, cwd=made.tree)
    assert said.code == code, f"cp names what it may not read: {said}"
    if told.repair is not None:
        made.two.ok(made.two.user, "sh", "-c", told.repair, cwd=made.tree)


def repair(said) -> str | None:
    """The line of `next` that brings an object or a pack back; None where the command says no such line."""
    told = REPAIR.search(said.err.decode("utf-8", "replace"))
    return None if told is None else told[1]


def answered(two: Accounts, tree: Path, *argv: str):
    """The user's command in `tree`, once each repair that `next` asks for is run as printed: each exits 0, and none is asked
    for twice."""
    asked: list[str] = []
    while True:
        said = two.tessr(two.user, tree, *argv)
        line = repair(said)
        if line is None:
            return said
        assert line not in asked and len(asked) < 40, f"the same repair asked again, or too many: {said}"
        asked.append(line)
        done = two.run(two.user, "sh", "-c", line, cwd=tree)
        assert done.code == 0, f"the repair as printed: {line}\n{done}"
