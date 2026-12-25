"""Work that git writes again (ADR-6.2, ADR-26.2.18): a clone of a remote whose `main` holds `DEC-1`, a list, and a
branch `topic` that cites its items; then a rebase, an amend, a squash, or the merge each stands for. O is the tip the
branch had. The words a command must print are written here once, from the criteria AC-640 to -3."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from support.world import TEMPLATE_LEFT_BEHIND, World, run_bounded, write_lf

CONFIGURATION = ".tessera/registries.toml"
DEC_1, DEC_2, NOTES = "docs/dec/DEC-1.md", "docs/dec/DEC-2.md", "notes.md"
REGISTRIES = """\
schema = 15

[project]
name = "rewritten"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
CITING = "Alpha is DEC-1.1.\n"
"""The first fixture's `notes.md`: one sentence, its Citation at column 10."""
ROWS = "- DEC-1.1\n- DEC-1.2\n"
"""The second fixture's `notes.md`: two rows of bare ids, each Citation at column 3."""
SCOPE = "# DEC-2 — Scope\n\n## Reach\n\nAll of it.\n"
MOVE = 'mv "$(git rev-parse --git-path SQUASH_MSG)" "$(git rev-parse --git-path MERGE_MSG)"'
KEEP = f"{MOVE}; then commit the squash"
"""What keeps the lines of a refused squash as written: a command, then the commit in words, which is the author's."""
HOOKS = ("pre-commit", "pre-merge-commit", "post-merge", "post-rewrite")
SETTLE = "no later check repeats this: settle it before you push"
LEFT = "which you left"
LEFT_COMMITTED = ("tessr: the commit is not stopped, and no later check repeats this: settle it before your next commit or "
                  "rebase, which can move the addresses above")
"""The last line that the `pre-commit` hook prints after a reset, of lines told or not checked for their number."""
UNREAD = "tessr: notice[rewrite]: what a git reset may have moved is not checked: "
"""What the `pre-commit` hook says of what it cannot read, before the file and the error."""
GATES = {"pre-commit": "tessr system pre-commit || exit $?", "pre-merge-commit": "tessr system pre-merge-commit || exit $?",
         "post-merge": "tessr system post-merge || true", "post-rewrite": "tessr system post-rewrite $1 </dev/null || true"}
"""The line `tessr setup hooks` gives a project's own hook to begin with."""
STAGED = ("tessr: the squash is staged: settle this before you reset, stash or switch branch, since git then forgets the "
          "squash and no later check repeats this")
"""The last line that the `post-merge` hook prints of a squash that moved a Citation."""
UNHOOKED = ("-c", "core.hooksPath=/dev/null")
"""Git's options that leave every hook of the clone unrun."""


def listing(*items: str, number: int = 1, title: str = "Rules") -> str:
    """The text of `DEC-<number>`, whose list holds `items`."""
    return f"# DEC-{number} — {title}\n\n" + "".join(f"- {item}\n" for item in items)


BEFORE, SHIFTED = listing("Alpha.", "Beta."), listing("New.", "Alpha.", "Beta.")


# -- the words --------------------------------------------------------------------------------------------------------------

def said(text: str) -> list[str]:
    """The lines of `text` that Tessera printed, among git's own: each begins `tessr: `, or `  next: `. Git ends its
    progress lines with a carriage return, so one of Tessera's can follow it."""
    assert "Traceback" not in text, text
    return [line for line in re.split(r"[\r\n]+", text.replace("\x1b[K", "")) if line.startswith(("tessr: ", "  next: "))]


def moved(step: str, old: str, at: str = "notes.md:1:10", address: str = "DEC-1.1", title: str = "Alpha.",
          to: str = "DEC-1.2") -> str:
    """The finding of a Citation whose section another address holds now; `step` is `rebase`, `amend`, `squash` or
    `rewrite`."""
    verb = "moves" if step == "squash" else "moved"
    return (f'tessr: error[E-CITE-STALE]: {at}: {address} cites "{title}", which your {step} of {old[:12]} {verb} '
            f"unchanged to {to}; expected {to}, found {address}.")


def either(old: str | None, title: str = "Alpha.", now: str = "New.") -> str:
    """The `next:` of one line moved, a choice of two: `old` given, told by `--was`; None in a squash."""
    repair, keep = (f"tessr fix --was {old[:12]}", "nothing to do") if old else ("tessr fix", KEEP)
    return f'  next: if you meant "{title}": {repair}; if you meant "{now}": {keep}'


def anchor(address: str = "DEC-1.2", more: int = 0) -> str:
    opens = f"{address} and {more} more are positions in lists" if more else f"{address} is a position in a list"
    return (f"tessr: notice[anchor]: {opens}, so an item inserted above moves "
            f"{'them' if more else 'it'}: an Anchor, written {{#<name>}} before the item's text, keeps its citations on it")


def alike(old: str, count: int, *shown: str, path: str = NOTES) -> list[str]:
    """The notice of the lines alike that were not matched, and its command, which shows `shown`."""
    lines = (f"{count} lines alike are not checked: their number differs from" if count > 1 else
             "1 line alike is not checked: the number of such lines differs from")
    return [f"tessr: notice[rewrite]: {path}: {lines} {old[:12]}'s",
            f"  next: compare them by hand: git diff {old[:12]} -- {' '.join(shown or (path, DEC_1))}"]


def back(old: str, count: int, path: str = NOTES) -> list[str]:
    """The notice of the lines alike of which one is back, that no earlier commit accounts for, and its command."""
    lines = f"{count} lines alike are not checked: one of them is" if count > 1 else "1 line alike is not checked: it is"
    return [f"tessr: notice[rewrite]: {path}: {lines} back as an earlier commit of {old[:12]} wrote it",
            f"  next: compare them by hand: git diff {old[:12]} -- {path} {DEC_1}"]


def left(old: str, at: str = "notes.md:1:10", address: str = "DEC-1.1", meaning: str = "Alpha.", now: str = "New.") -> str:
    """The notice of one line of `old`, a commit left by a reset, written again beside another section."""
    return (f'tessr: notice[rewrite]: {at}: {address} cited "{meaning}" in {old[:12]}, {LEFT}, and cites "{now}" in this '
            "commit")


def choice(meaning: str = "Alpha.", repair: str = "write DEC-1.2", now: str = "New.") -> str:
    """The `next:` of one line: what to write in it, never a command, which would take the lines of the other parts too."""
    return f'  next: if you meant "{meaning}": {repair}; if you meant "{now}": nothing to do'


def many(old: str, count: int = 1, path: str = NOTES) -> str:
    """The notice of lines that the old work wrote for more than one section."""
    lines = "1 line is" if count == 1 else f"{count} lines are"
    return (f"tessr: notice[rewrite]: {path}: {lines} not checked: the history of {old[:12]} cites more than one section on "
            f"{'it' if count == 1 else 'each'}")


def right_yet_refused(old: str, step: str, at: str = "notes.md:1:10", address: str = "DEC-1.2",
                      title: str = "Alpha.") -> list[str]:
    """The notice of a right line that every later check refuses."""
    return [f'tessr: notice[rewrite]: {at}: {address} still names "{title}", as in {old[:12]}, but every later check refuses '
            f'it and tessr fix would make it wrong: your {step} put this line before the change that gives "{title}" that '
            "address", "  next: write this line with one more word, and commit it"]


def unchecked(old: str, step: str = "rebase") -> str:
    """The last line of the `post-rewrite` hook where it could not judge."""
    return (f"tessr: the {step} is made, and what it moved is not checked: once the above is settled, run: tessr check "
            f"--was {old[:12]}")


def every(old: str | None, address: str, now: str, count: int = 2) -> str:
    """The `next:` of one of `count` lines moved, each with a rewrite: `old` as for `either`."""
    repair, keep = (f"tessr fix --was {old[:12]}", "nothing to do") if old else ("tessr fix", KEEP)
    return f'  next: to repair all {count} lines: {repair}; to keep all {count} as written, {address} being "{now}" now: {keep}'


SOME = ("tessr: notice[rewrite]: each choice above takes all of these lines: to repair some and keep the others, first "
        "write the expected address in each line to repair, and commit it")
"""Said of lines that a commit holds, and by any `--was`."""
SOME_STAGED = SOME.removesuffix("commit it") + "stage it"
"""Said of a squash not yet committed."""


def kept(old: str, count: int = 1) -> list[str]:
    """The notice of the lines of a squash that their author keeps."""
    lines = "1 line that this squash moved is kept as written" if count == 1 else \
        f"{count} lines that this squash moved are kept as written"
    return [f"tessr: notice[squash]: {lines}", f"  next: to be asked again: tessr check --tree staged --was {old[:12]}"]


# -- the clone -------------------------------------------------------------------------------------------------------------

@dataclass
class Desk:
    """One clone of the team's, `repo`, whose remote is `remote`. `git` runs with the hooks the clone holds, and a git
    that fails is read by the test; `must` fails the test instead."""

    world: World
    repo: Path
    remote: Path | None
    env: dict[str, str] = field(default_factory=dict)

    def git(self, *argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return run_bounded(["git", *argv], cwd=cwd or self.repo, env={**self.world.env, "GIT_EDITOR": "false",
                                                                      **self.env},
                           capture_output=True, encoding="utf-8")

    def must(self, *argv: str, cwd: Path | None = None) -> str:
        done = self.git(*argv, cwd=cwd)
        assert done.returncode == 0, f"git {' '.join(argv)}: {done.returncode}\n{done.stdout}{done.stderr}"
        return done.stdout.strip()

    def at(self, revision: str = "HEAD") -> str:
        return self.must("rev-parse", "--verify", f"{revision}^{{commit}}")

    def write(self, files: dict[str, str | None]) -> None:
        for path, text in files.items():
            if text is None:
                (self.repo / path).unlink()
            else:
                (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
                write_lf(self.repo / path, text)

    def commit(self, files: dict[str, str | None], message: str = "work") -> str:
        """`files` committed past the hooks: what stood before the operation under test."""
        self.write(files)
        self.must("add", "-A")
        self.must("commit", "-q", "--no-verify", "-m", message)
        return self.at()

    def topic(self, *commits: dict[str, str | None], name: str = "topic", start: str = "main") -> str:
        """The branch `name` from `start`, one commit for each of `commits`; its tip."""
        self.must("switch", "-q", "-c", name, start)
        for number, files in enumerate(commits):
            self.commit(files, f"{name} {number}")
        return self.at()

    def land(self, *commits: dict[str, str | None]) -> str:
        """`main` moves on by `commits`, and is pushed; the branch checked out before is checked out again."""
        before = self.must("branch", "--show-current")
        self.must("switch", "-q", "main")
        for files in commits:
            self.commit(files, "main moves")
        if self.remote is not None:
            self.must("push", "-q", "origin", "main")
        tip = self.at()
        self.must("switch", "-q", before)
        return tip

    def said(self, *argv: str, code: int = 0, cwd: Path | None = None) -> list[str]:
        """What Tessera's hooks print while git runs `argv`, which exits `code`."""
        done = self.git(*argv, cwd=cwd)
        assert done.returncode == code, f"git {' '.join(argv)}: {done.returncode}\n{done.stdout}{done.stderr}"
        return said(done.stdout + "\n" + done.stderr)

    def sh(self, line: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        """A line pasted at a shell, as printed. No editor is set: one that is asked for fails the command."""
        return run_bounded(["sh", "-c", line], cwd=cwd or self.repo, capture_output=True, encoding="utf-8",
                           env={**self.world.env, "GIT_EDITOR": "false", **self.env})

    def keep(self, line: str = KEEP, message: tuple[str, ...] = ("--no-edit",),
             cwd: Path | None = None) -> subprocess.CompletedProcess:
        """The choice `line` followed to its end: its command pasted, which commits and stages nothing, then the commit
        that its words ask for."""
        command = line.removesuffix("; then commit the squash")
        assert command != line, f"the commit is not in words: {line}"
        before = self.at(), self.must("write-tree"), self.must("status", "--porcelain")
        moved = self.sh(command, cwd)
        assert moved.returncode == 0, f"{command}: {moved.returncode}\n{moved.stdout}{moved.stderr}"
        assert (self.at(), self.must("write-tree"), self.must("status", "--porcelain")) == before, command
        return self.git("commit", *message, cwd=cwd)

    def tessr(self, *argv: str, cwd: Path | None = None):
        return self.world.tessr(cwd or self.repo, *argv)

    def verdict(self, *argv: str, cwd: Path | None = None) -> list[tuple[str, str, str, str]]:
        """The findings of `check <argv>`: code, place, expected and found, in order; the exit agrees with them."""
        result = self.tessr("check", *argv, "--json", cwd=cwd)
        payload = result.json()
        assert "errors" in payload, f"check {' '.join(argv)} judged nothing: {result.out}{result.err}"
        assert result.code == (1 if payload["errors"] else 0), result.out + result.err
        return sorted((e["code"], e["location"], e["expected"], e["found"]) for e in payload["errors"])

    def told(self, old: str, tree: str = "HEAD", cwd: Path | None = None) -> list[tuple[str, str, str, str]]:
        return self.verdict("--tree", tree, "--was", old, cwd=cwd)

    def check_lines(self, *argv: str, code: int = 0, cwd: Path | None = None) -> list[str]:
        """What `check <argv>` says beside its summary and its stamp: findings, their `next:`, and notices."""
        result = self.tessr("check", *argv, cwd=cwd)
        assert result.code == code, result.out + result.err
        return [line for line in said(result.err + "\n" + result.out) if "notice[hook]" not in line]

    def read(self, path: str = NOTES) -> str:
        return (self.repo / path).read_text("utf-8")

    def merged(self, old: str, base: str = "main") -> str:
        """The commit that `git merge --no-ff` makes of `old` on `base`, on no branch; the checkout is as before."""
        before = self.must("branch", "--show-current") or self.at()
        self.must("switch", "-q", "--detach", base)
        self.must("merge", "-q", "--no-ff", "--no-verify", "--no-edit", old)
        tip = self.at()
        self.must("switch", "-q", *(("--detach",) if before == tip else ()), before)
        return tip


STALE = ("E-CITE-STALE", "notes.md:1:10", "DEC-1.2", "DEC-1.1")
"""The finding of the first fixture, as `Desk.verdict` gives it."""
ROWS_STALE = [("E-CITE-STALE", "notes.md:1:3", "DEC-1.2", "DEC-1.1"), ("E-CITE-STALE", "notes.md:2:3", "DEC-1.3", "DEC-1.2")]


JOBS = "docs/tasks.md"
WITH_JOBS = REGISTRIES + """
[registries.jobs]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/tasks.md"

[registries.jobs.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
"""`REGISTRIES` with a File registry whose rows are headings."""


def _built(world: World, name: str, local: bool = False, jobs: bool = False) -> Path:
    """`<name>/repo`, a clone of `<name>/origin.git`: `DEC-1` and `DEC-2` adopted and landed on `main`, the hooks
    installed, the engine's folder as a first command leaves it. `local`: a repository with no remote; `jobs`: a File
    registry beside `dec`, its first row landed."""
    case = world.root / name
    case.mkdir()
    repo = world.repo(f"{name}/repo")
    world.write_config(repo, WITH_JOBS if jobs else REGISTRIES, remote="" if local else "origin")
    documents = {DEC_1: BEFORE, DEC_2: SCOPE, **({JOBS: "# Tasks\n\n## JOB-1 — Seed\n\nOpen.\n"} if jobs else {})}
    for path, text in documents.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    world.commit_all(repo, "decisions")
    if not local:
        remote = world.bare(f"{name}/origin.git")
        world.git(repo, "remote", "add", "origin", str(remote))
        world.git(repo, "push", "-q", "-u", "origin", "main")
        world.record_default(repo, remote)
    for argv in (("setup", "converge"), ("adopt", "docs/dec", *([JOBS] if jobs else [])), ("setup", "hooks"), ("check",)):
        done = world.tessr(repo, *argv)
        assert done.code == 0, f"{argv}: {done.out}{done.err}"
    if world.git(repo, "status", "--porcelain"):
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "what the setup wrote")
        if not local:
            world.git(repo, "push", "-q", "origin", "main")
    return case


def desk(world: World, local: bool = False, jobs: bool = False) -> Desk:
    """`main` checked out in a clone whose remote holds the same: built once per session for each shape, and copied."""
    key = "rewritten" + "-local" * local + "-jobs" * jobs
    case = world.from_template("case", key, lambda builder, name: _built(builder, name, local, jobs))
    repo, remote = case / "repo", None if local else case / "origin.git"
    for left in TEMPLATE_LEFT_BEHIND:
        path = repo / ".git/tessera" / left
        shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
    if remote is not None:
        world.git(repo, "remote", "set-url", "origin", str(remote))
    world.clones.append(repo)
    world.owned.add(remote or repo)
    return Desk(world, repo, remote)


def forked(world: World, notes: str = CITING, after: str = SHIFTED, local: bool = False) -> tuple[Desk, str]:
    """The fixture of AC-640: `topic`, checked out, adds `notes`, and `main` inserts an item above; the desk
    and O."""
    here = desk(world, local)
    old = here.topic({NOTES: notes})
    here.land({DEC_1: after})
    return here, old


def corrected(world: World, notes: str = CITING, right: str = "Alpha is DEC-1.2.\n",
              beside: dict[str, str | None] | None = None,
              after: tuple[dict[str, str | None], ...] = ({"other.md": "Not cited.\n"},)) -> tuple[Desk, str]:
    """`forked`, then `topic` merges `main` and corrects its lines to `right` in the merge commit itself, the files
    `beside` with them, then makes the commits `after`: the desk, and O, the tip."""
    here, _ = forked(world, notes)
    here.must(*UNHOOKED, "merge", "-q", "--no-ff", "--no-commit", "main")
    here.write({NOTES: right, **(beside or {})})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--no-edit")
    for number, change in enumerate(after):
        here.commit(change, f"after {number}")
    return here, here.at()


def replayed_flat(here: Desk, onto: str = "main") -> None:
    """Every commit of `topic` written again on `onto`, its merges dropped, with no hook."""
    here.must(*UNHOOKED, "rebase", "-q", "--force-rebase", onto)


def dropping(here: Desk, *subjects: str) -> None:
    """The next `git rebase -i` of `here` drops the commits of these subjects."""
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR="sed -i.bak " + " ".join(
        f"-e '/ {subject}$/s/^pick/drop/'" for subject in subjects))


def swapping(here: Desk) -> None:
    """The next `git rebase -i` of `here` puts its second commit first."""
    here.env.update(GIT_EDITOR="true", GIT_SEQUENCE_EDITOR="sed -i.bak -e '1{h;d;}' -e '2{G;}'")


def squashed(world: World, notes: str = CITING, after: str = SHIFTED, local: bool = False) -> tuple[Desk, str]:
    """`forked`, then `git merge --squash topic` on `main`, staged and not committed."""
    here, old = forked(world, notes, after, local)
    here.must("switch", "-q", "main")
    here.must("merge", "-q", "--squash", "topic")
    assert here.must("diff", "--cached", "--name-only") == NOTES
    return here, old


def rebased(world: World, notes: str = CITING, after: str = SHIFTED) -> tuple[Desk, str]:
    """`forked`, then `git rebase main` with no hook: what a check told O is asked about."""
    here, old = forked(world, notes, after)
    here.must("-c", "core.hooksPath=/dev/null", "rebase", "-q", "main")
    return here, old
