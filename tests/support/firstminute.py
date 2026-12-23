"""The first minute of `tessr init` (ADR-draft-77aa66-1): a clone built from file names, a terminal session answered by
the words of each question, the verdict of `--plan --json`, a printed command run as pasted, and the audit of what a
command and its engine opened. A session never waits for a question that does not come: it reads the terminal until it
stands at any prompt, so a test against a build that asks otherwise fails at once with what was asked."""

from __future__ import annotations

import os
import re
import select
import subprocess
import time
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from support.appending import APPEND
from support.catfile import GitLog, is_batch
from support.terminal import END_OF_INPUT, Asked
from support.world import (SRC, TESSR_SHIM, WAIT_SECONDS, World, command_shim, git_shell, path_first, run_bounded,
                           write_lf, write_sitecustomize)

CONFIG = ".tessera/registries.toml"
BODY = "Text.\n"
NO = "tessr is not for these documents as they stand: "
NOTHING = "Type adr, links, or a folder to declare; Enter writes nothing [nothing]"
DOORS_NEXT = ("next: to begin decision records: mkdir -p docs/adr && tessr setup declare docs/adr; to check links alone: "
              "tessr init --links; to declare a folder, with a prefix such as ADR: tessr setup declare <folder> --prefix "
              "<PREFIX>")
"""The `next:` of a no and of a choose (section 2.3), one line."""
PROMPT_SETTLES = 0.3
"""Seconds with nothing more printed after a space before a session takes it for a prompt."""
QUESTIONS_AT_MOST = 40


def named(paths: Iterable[str], text: str = BODY) -> dict[str, str]:
    """A tree of `paths`, each file's root title its own path's words, no digit of its name in it: a document that
    states no number."""
    out = {}
    for path in paths:
        words = re.sub(r"[^A-Za-z]+", " ", path.rpartition("/")[2].rpartition(".")[0]).strip() or "Page"
        out[path] = f"# On {words}\n\n{text}"
    return out


def prose(count: int, folder: str = "pages") -> dict[str, str]:
    """`count` Markdown documents with no digit in their names."""
    letters = "abcdefghijklmnopqrstuvwxyz"
    return named(f"{folder}/page-{letters[i // 26]}{letters[i % 26]}.md" for i in range(count))


README = {"README.md": "# The project\n\nText.\n"}


def clone_of(world: World, files: dict[str, str], name: str = "corpus", depth: int | None = None) -> Path:
    """A clone of a remote whose `main` holds `files` in one commit, and no `.tessera/`."""
    return clone_of_steps(world, [("documents", files, ())], name, depth)[0]


def clone_of_steps(world: World, steps: list[tuple[str, dict[str, str], tuple[str, ...]]], name: str = "corpus",
                   depth: int | None = None) -> tuple[Path, dict[str, str]]:
    """A clone of a remote whose `main` holds one commit per step, `(message, written, deleted)`, each on a day of its
    own; and the commits by message."""
    remote, seed = world.bare(f"{name}.git"), world.repo(f"{name}-seed")
    commits: dict[str, str] = {}
    for day, (message, written, deleted) in enumerate(steps, 1):
        for rel, text in written.items():
            (seed / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(seed / rel, text)
        for rel in deleted:
            world.git(seed, "rm", "-q", rel)
        world.git(seed, "add", "-A")
        when = f"2026-01-{day:02d}T12:00:00Z"
        made = run_bounded(["git", "commit", "-q", "-m", message], cwd=seed, capture_output=True, encoding="utf-8",
                           env={**world.env, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})
        assert made.returncode == 0, made.stderr
        commits[message] = world.git(seed, "rev-parse", "HEAD")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    if depth is None:
        return world.clone(remote, name), commits
    path = world.root / name
    world.git(world.root, "clone", "-q", "--depth", str(depth), f"file://{remote}", str(path))
    world.clones.append(path)
    return path, commits


class Session:
    """What a terminal showed: `text`, whole; `questions`, each line that awaited an answer, in order; `answer`, the
    lines before the first question; `after`, those after the last answer; `code` and `err`."""

    def __init__(self, code: int, text: str, questions: list[str], answer: list[str], after: list[str], err: str):
        self.code, self.text, self.questions, self.answer, self.err = code, text, questions, answer, err
        self.after = after

    @property
    def first(self) -> str:
        return self.text.split("\n", 1)[0]

    @property
    def lines(self) -> list[str]:
        return self.text.splitlines()

    def shown(self) -> str:
        return f"exit {self.code}\nterminal:\n{self.text}\nstderr:\n{self.err}"


def _at_a_prompt(terminal: Asked) -> bool:
    """Reads until the terminal stands at a prompt, a last line that ends with a space, with nothing more printed for
    `PROMPT_SETTLES`; False once the process closed it."""
    until = time.monotonic() + WAIT_SECONDS
    while True:
        tail = bytes(terminal.shown[terminal.read_to:])
        waiting = tail.endswith(b" ") and not select.select([terminal.master], [], [], PROMPT_SETTLES)[0]
        if waiting:
            return True
        if terminal.closed:
            return False
        assert time.monotonic() < until, f"no question and no end; {terminal.printed()}"
        terminal._read(min(until, time.monotonic() + 1.0))


def session(world: World, repo: Path, answers: Iterable[tuple[str, str]] = (), *argv: str) -> Session:
    """`tessr init <argv>` at a terminal. Each question is answered by the first pair of `answers` not used yet whose
    words it holds, else by Enter. Past `QUESTIONS_AT_MOST` the input ends."""
    left = list(answers)
    terminal = Asked(world, repo, "init", *argv)
    questions: list[str] = []
    before = None
    while _at_a_prompt(terminal):
        printed = bytes(terminal.shown[terminal.read_to:]).decode("utf-8")
        terminal.read_to = len(terminal.shown)
        question = printed.rstrip(" ").rpartition("\n")[2]
        if before is None:
            before = printed.rstrip(" ").split("\n")[:-1]
        questions.append(question)
        if len(questions) > QUESTIONS_AT_MOST:
            os.write(terminal.master, END_OF_INPUT)
            continue
        at = next((i for i, (words, _) in enumerate(left) if words in question), None)
        os.write(terminal.master, (left.pop(at)[1] if at is not None else "").encode("utf-8") + b"\n")
    done = terminal.finish()
    text = bytes(terminal.shown).decode("utf-8")
    made = Session(done.code, text, questions, before if before is not None else text.splitlines(),
                   done.out.decode("utf-8").splitlines(), done.err.decode("utf-8"))
    assert not left, f"never asked: {[words for words, _ in left]}\n{made.shown()}"
    return made


LINKS_ALONE = """\
schema = 15

[project]
name = "corpus"

[allocator]
remote = "origin"

[links]
alone = true

[citations]
debt = ["docs/a.md"]
"""
"""A configuration that checks links alone, written by hand (section 2.6), for a clone whose `docs/a.md` holds a dead
link."""


def links_alone_landed(world: World, files: dict[str, str]) -> Path:
    """A clone whose `main` holds `files` and `LINKS_ALONE`, the hooks installed: no option of `init` made it, so a test
    of what the key means fails for the key."""
    repo = clone_of(world, {**files, CONFIG: LINKS_ALONE})
    hooked = world.tessr(repo, "setup", "hooks")
    assert hooked.code == 0, shown(hooked)
    return repo


def shown(result: Any) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def values(answer: Any, key: str) -> Iterator[Any]:
    """Every value `key` holds in a JSON answer, at any depth."""
    if isinstance(answer, dict):
        for name, value in answer.items():
            if name == key:
                yield value
            yield from values(value, key)
    elif isinstance(answer, list):
        for value in answer:
            yield from values(value, key)


def verdict(world: World, repo: Path) -> dict[str, Any]:
    """The one `verdict` of `tessr init --plan --json`."""
    planned = world.tessr(repo, "init", "--plan", "--json")
    assert planned.code == 0, shown(planned)
    found = list(values(planned.json(), "verdict"))
    assert len(found) == 1, f"one verdict in the answer, found {len(found)}: {planned.out}"
    return found[0]


def integers(value: Any) -> set[int]:
    """The integers a JSON value holds, at any depth."""
    if isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value}
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return set().union(*map(integers, items)) if items else set()


def pasted(world: World, repo: Path, line: str, code: int | None = 0):
    """A printed command run through a POSIX shell, `tessr` on its PATH as this build."""
    shim = world.root / "pasted-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    ran = run_bounded([git_shell("sh"), "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8",
                      stdin=subprocess.DEVNULL)
    if repo not in world.clones:
        world.clones.append(repo)
    assert code is None or ran.returncode == code, \
        f"{line}: exit {ran.returncode}, expected {code}\n{ran.stdout}\n{ran.stderr}"
    return ran


def last_next(text: str) -> str:
    found = [line.strip() for line in text.splitlines() if line.strip().startswith("next: ")]
    assert found, f"no next: line in:\n{text}"
    return found[-1][len("next: "):]


def state(world: World, repo: Path) -> dict[str, Any]:
    """What an answer that writes nothing leaves as it was: the working tree's files, the hooks, git's configuration,
    every ref of the clone and of its remote."""
    tree = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}
    hooks = {path.name: path.read_bytes() for path in sorted((repo / ".git/hooks").glob("*"))}
    return {"tree": tree, "folders": sorted(path.relative_to(repo).as_posix() for path in repo.rglob("*")
                                            if path.is_dir() and ".git" not in path.relative_to(repo).parts),
            "hooks": hooks, "config": (repo / ".git/config").read_bytes(),
            "refs": world.git(repo, "for-each-ref"), "remote": world.git(repo, "ls-remote", "origin")}


OPENED_SHIM = APPEND + '''import os
import sys

_ROOT = os.environ["TESSR_TEST_OPENED_ROOT"] + os.sep
_OPENED = os.environ["TESSR_TEST_OPENED_LOG"]


def _opened(event, args):
    if event != "open" or not args or not isinstance(args[0], (str, bytes)):
        return
    path = os.path.abspath(os.fsdecode(args[0]))
    if path.startswith(_ROOT) and path.endswith(".md"):
        _append(_OPENED, path[len(_ROOT):] + "\\n")


sys.addaudithook(_opened)
'''


class Opened:
    """The Markdown files of `repo` that `tessr` processes read, the engine's and its workers' among them: opened in the
    working tree (an audit hook in each process), or asked of `git cat-file --batch` as a blob."""

    def __init__(self, world: World, repo: Path, tmp_path: Path):
        self.world, self.repo = world, repo
        self.log = tmp_path / "opened.log"
        self.git = GitLog(tmp_path / "audited-git")
        shim = tmp_path / "opened-shim"
        write_sitecustomize(shim, OPENED_SHIM)
        self.env = {**self.git.env, "PYTHONPATH": path_first(shim, str(SRC)),
                    "TESSR_TEST_OPENED_ROOT": str(repo), "TESSR_TEST_OPENED_LOG": str(self.log)}

    def by(self, *argv: str) -> tuple[Any, set[str]]:
        """`tessr <argv>` with an engine of its own, its result, and the documents read."""
        self.world.tessr(self.repo, "system", "engine", "stop")
        self.log.unlink(missing_ok=True)
        self.git.clear()
        result = self.world.tessr(self.repo, *argv, env=self.env)
        self.world.tessr(self.repo, "system", "engine", "stop")
        read = set(self.log.read_text("utf-8").splitlines()) if self.log.exists() else set()
        blobs, paths = {}, set()
        for line in self.world.git(self.repo, "ls-files", "-s", "-z").split("\0"):
            if line:
                facts, _, path = line.partition("\t")
                paths.add(path)
                if path.endswith(".md"):
                    blobs.setdefault(facts.split()[1], set()).add(path)
        calls = self.git.calls_all()
        assert calls, "the audit recorded no git process: it reads nothing"
        for call in calls:
            assert "cat-file" not in call["argv"] or "--batch" in call["argv"] or "-e" in call["argv"] \
                or any(word.startswith("--batch-check") for word in call["argv"]) or "-t" in call["argv"], \
                f"a read the audit does not follow: {call['argv']}"
            if is_batch(call):
                for asked in self.git.asked(call["pid"]):
                    name = asked.decode("utf-8", "replace").strip()
                    read |= blobs.get(name, set())
                    path = name.partition(":")[2]
                    if path in paths and path.endswith(".md"):
                        read.add(path)
        return result, read


