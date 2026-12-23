"""One numbering over several folders: the repositories its tests start from, a clone of a bare remote whose
configuration and documents have landed, and the readings they share.

The fixtures are cut from three public projects: `keps/<group>/<n>-<title>/README.md`, a group of one folder or two;
two prefixes in one `documentation` folder; and two pull requests of one day that gave one number to two documents,
in two folders."""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from support.paste import printed_nexts
from support.recording_git import recorded, recording, subcommand_at
from support.world import Result, World, run_bounded, write_lf

HEAD = 'schema = 15\n\n[project]\nname = "folders"\n'
MARKED = "**/{n}-{title}/README.md"
KEPS = "refs/tessera/alloc/keps"
OLD = "**/20200309-*/**"
"""The `exclude` line of the first fixture: a dated folder, deleted, whose digits read as a number."""


def registry(key: str, prefix: str, path: str, file_name: str, *, candidates: str = "named",
             exclude: tuple[str, ...] = (), include: tuple[str, ...] = (), reused: dict[int, str] | None = None) -> str:
    """The tables of one directory Registry."""
    lists = "".join(f"{name} = [{', '.join(f'{chr(34)}{line}{chr(34)}' for line in lines)}]\n"
                    for name, lines in (("exclude", exclude), ("include", include)) if lines)
    deleted = "".join(f'{number} = "{commit}"\n' for number, commit in (reused or {}).items())
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "The {key}"\ncounter_start = 1\n'
            f'\n[registries.{key}.storage]\nkind = "directory"\npath = "{path}"\nfile_name = "{file_name}"\n'
            f'candidates = "{candidates}"\n{lists}'
            + (f"\n[registries.{key}.reused]\n{deleted}" if deleted else ""))


def keps(file_name: str = MARKED, *, path: str = "keps", **options) -> str:
    """The configuration of the Registry `keps`, prefix `KEP`, alone."""
    return HEAD + registry("keps", "KEP", path, file_name, **options)


def text(title: str, body: str = "") -> str:
    """A document that no other of the fixtures equals: its title stands in its body too."""
    return f"# {title}\n\n{body or f'What {title} is about.'}\n"


def shown(result: Result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def ok(result: Result) -> Result:
    assert result.code == 0, shown(result)
    return result


@dataclass
class Project:
    """A clone and its bare remote, `origin`."""

    world: World
    clone: Path
    remote: Path

    def tessr(self, *argv: str, **options) -> Result:
        return self.world.tessr(self.clone, *argv, **options)

    def git(self, *argv: str) -> str:
        return self.world.git(self.clone, *argv)

    def write(self, files: dict[str, str]) -> None:
        for path, content in files.items():
            (self.clone / path).parent.mkdir(parents=True, exist_ok=True)
            write_lf(self.clone / path, content)

    def configure(self, registries: str) -> None:
        self.world.write_config(self.clone, registries)

    def commit(self, message: str = "a change") -> str:
        """Everything in the working tree committed past the hook."""
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", message)
        return self.git("rev-parse", "HEAD")

    def push(self) -> None:
        """`HEAD` landed on the Default branch."""
        self.git("push", "-q", "--no-verify", "origin", "HEAD:main")

    def land(self, files: dict[str, str] | None = None, message: str = "a change") -> str:
        self.write(files or {})
        commit = self.commit(message)
        self.push()
        return commit

    def init(self) -> Result:
        return ok(self.tessr("init"))

    def refs(self) -> dict[str, str]:
        return self.world.remote_refs(self.remote)

    def ledger(self, name: str, key: str = "keps") -> str:
        """The file `name` of the remote's Ledger of `key`."""
        held = self.world.ledger_file(self.remote, f"refs/tessera/alloc/{key}", name)
        assert held is not None, f"the Ledger of {key} holds no file {name}"
        return held

    def rows(self, key: str = "keps") -> dict[int, tuple[str, str]]:
        """Each number of the remote's Ledger of `key`: its state and its Locator."""
        rows = (line.split("\t") for line in self.ledger("entries", key).splitlines())
        return {int(row[0]): (row[1], row[2]) for row in rows}

    def counter(self, key: str = "keps") -> int:
        return int(self.ledger("counter", key))

    def path_of(self, address: str) -> str:
        """Where the working tree binds `address`."""
        return ok(self.tessr("resolve", address, "--json")).json()["path"]

    def files(self) -> dict[str, bytes]:
        """Every file of the working tree outside `.git`, with its bytes."""
        return {path.relative_to(self.clone).as_posix(): path.read_bytes() for path in sorted(self.clone.rglob("*"))
                if ".git" not in path.relative_to(self.clone).parts and path.is_file() and not path.is_symlink()}

    def paste(self, line: str) -> Result:
        """`line`, a `next:`, run as printed by `sh` from the clone's root, `tessr` on `PATH`."""
        done = run_bounded(["sh", "-c", line], cwd=self.clone, env=self.world.env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, encoding="utf-8")
        return Result(done.returncode, done.stdout, done.stderr)

    def hooked_commit(self, message: str = "a commit") -> Result:
        """`git commit` of what is staged, the commit hook run."""
        done = run_bounded(["git", "commit", "-q", "-m", message], cwd=self.clone, env=self.world.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
        return Result(done.returncode, done.stdout, done.stderr)

    def stop(self) -> None:
        ok(self.tessr("system", "engine", "stop"))


def project(world: World, registries: str, files: dict[str, str], name: str = "one",
            deleted: dict[str, str] | None = None) -> Project:
    """`registries` and `files` landed on a new remote; the files of `deleted` landed first, then removed by a commit
    of their own, so that the history alone holds them. No Ledger exists yet."""
    remote = world.bare(f"{name}.git")
    clone = world.repo(name)
    made = Project(world, clone, remote)
    made.git("remote", "add", "origin", str(remote))
    if deleted:
        made.write(deleted)
        made.commit("documents that a later commit deletes")
        for path in deleted:
            made.git("rm", "-q", path)
        made.git("commit", "-q", "-m", "delete them")
    made.configure(registries)
    made.write(files)
    made.commit("the configuration and its documents")
    made.push()
    world.record_default(clone, remote)
    return made


def second_clone(made: Project, name: str) -> Project:
    """A fresh clone of the project's remote, the Ledgers fetched."""
    clone = made.world.clone(made.remote, name)
    fresh = Project(made.world, clone, made.remote)
    ok(fresh.tessr("system", "fetch"))
    return fresh


FIRST = {"keps/sig-a/2-two/README.md": text("Two", "After KEP-3, and before KEP-5."),
         "keps/sig-b/5-five/README.md": text("Five"),
         "keps/sig-b/addons/3-three/README.md": text("Three")}
"""The documents of the first fixture: three numbers in three folders of two depths, the document of 2 citing the
others."""
DATED = {"keps/sig-a/20200309-old/README.md": text("Old")}
TWO_MORE = {"keps/sig-b/1-one/README.md": text("One"), "keps/sig-b/4-four/README.md": text("Four")}


def first_fixture(world: World, more: dict[str, str] | None = None, exclude: tuple[str, ...] = (OLD,),
                  name: str = "one") -> Project:
    """The first fixture, its Ledger created by `tessr init`: `FIRST` and `more`, a deleted dated folder, one marked
    template."""
    made = project(world, keps(exclude=exclude), {**FIRST, **(more or {})}, name, DATED)
    made.init()
    return made


def located(result: Result) -> list[tuple[str, str]]:
    """The (code, path) of each finding a `tessr check` or a commit hook printed on standard error, in order, an
    unfinished one included."""
    found = re.findall(r"^tessr: (?:error\[(E-[A-Z-]+)\]|notice\[unfinished\]: (E-[A-Z-]+)): ([^\s:]+?)(?::[\d:]+)?: ",
                       result.err, re.M)
    return [(refused or unfinished, path) for refused, unfinished, path in found]


def nexts(result: Result) -> list[str]:
    return printed_nexts(result.err)


def unplanned(line: str) -> str:
    """A printed `next:` without its last `--plan`: the act itself."""
    assert line.endswith(" --plan"), f"the next line is no plan: {line!r}"
    return line.removesuffix(" --plan")


def read_lines(result: Result) -> list[str]:
    """The lines that say a grown reach was read."""
    return [line for line in result.out.splitlines() if line.startswith("read: ")]


def processes(made: Project, name: str, *argv: str) -> tuple[Result, Counter]:
    """`tessr <argv>` in the clone, its engine started afresh by a first `tessr status`, and the git processes that the
    command and the engine started for it, counted by subcommand; those of the `status` are not among them."""
    made.stop()
    env, log = recording(made.world, f"recording-{name}")
    ok(made.tessr("status", env=env))
    assert recorded(log), "the recording git recorded nothing, so a count proves nothing"
    log.unlink()
    result = made.tessr(*argv, env=env)
    return result, started(log)


def started(log: Path) -> Counter:
    """The git processes `log` records, counted by subcommand."""
    return Counter(argv[at] if (at := subcommand_at(argv)) is not None else "no subcommand" for argv in recorded(log))
