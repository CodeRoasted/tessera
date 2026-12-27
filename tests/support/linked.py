"""A file that Tessera names itself, turned into a symbolic link by whoever wrote the branch, and the search that says
where a word of the link's target went.

`Clone` is a landed repository whose branch commits the link, as a pull request would, checked out. `SECRET` stands in
the target alone: a file outside the clone, a setting of `.git/config`, or a file of the clone (`KEPT`). `holding` then
reads the bytes of every place a command can leave text in, git's objects unpacked, and names each place that holds the
word: a message that names no secret proves nothing of what was written. An exit code proves nothing either, so no search
reads one."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from support.appending import APPEND
from support.landedrepo import REGISTRIES, landed
from support.world import Result, World, git_shell, run_bounded, write_lf, write_sitecustomize

SECRET = "zqxsecretqzx"
"""A word no message, path or object holds of itself; searched whatever its case."""
OUTSIDE, GIT_CONFIG = "outside", "git-config"
TARGETS = (OUTSIDE, GIT_CONFIG)
IGNORED, UNTRACKED, DECRYPTED = "ignored", "untracked", "decrypted"
KEPT = {IGNORED: ".env", UNTRACKED: "cred.json", DECRYPTED: "s.env"}
"""The files of the clone that hold the word: one that git ignores, one that it neither tracks nor ignores, and one that
it tracks in cipher, which a filter puts in clear on the disk."""
RULES = "docs/rules.md"
"""An ordinary tracked document of the clone, watched as the files of `KEPT` are."""


def way_out(name: str, what: str = "file") -> str:
    """The `next:` of the refusal: of a link at the file's own name `name`, wherever it leads, or of one in the place of the
    folder `name` above it."""
    if what == "folder":
        return f"make {name} a folder of the clone, not a link, then run the command again"
    return (f"if you made this link, put the text in {name} itself, then run the command again (another name may be a link "
            f"to {name}); if someone else's change brought the link, remove it, and copy nothing from where it leads")

READS = APPEND + """
import os as _os, sys as _sys
def _audit(event, args, _watched=_os.environ.get("TESSR_TEST_WATCHED"), _busy=[]):
    if event != "open" or not _watched or _busy or not isinstance(args[0], (str, bytes, _os.PathLike)):
        return
    flags, name = args[2] or 0, _os.fsdecode(args[0])
    if flags & _os.O_EXCL:
        return
    _busy.append(1)
    try:
        if flags & getattr(_os, "O_DIRECTORY", 0) and _os.path.isdir(name):
            return
        if _os.path.realpath(name) in (_watched, *_os.environ["TESSR_TEST_KEPT"].split(_os.pathsep)):
            _append(_os.environ["TESSR_TEST_OPENED"],
                    "the engine\\n" if "tessr.engine.engine" in _sys.orig_argv else "the command\\n")
    finally:
        _busy.clear()
_sys.addaudithook(_audit)
def _open(path, flags, *mode, dir_fd=None, _open=_os.open, **named):
    if dir_fd is not None and _os.path.isdir("/proc/self/fd") and not _os.path.isabs(path):
        _audit("open", (_os.path.join(_os.readlink(f"/proc/self/fd/{dir_fd}"), _os.fsdecode(path)), None, flags))
    return _open(path, flags, *mode, dir_fd=dir_fd, **named)
_os.open = _open
"""
"""A `sitecustomize` that records which processes of the world opened a watched file, by whatever path, a line each. An
exclusive creation opens no file that stands, and follows no link. A folder opened as one (`O_DIRECTORY`), which gives no
byte of any file, is passed over where it is a folder that stands there. The system's own event tells a name below an open
folder by that name alone, so on Linux `os.open` says the whole path."""


def outcome(result: Result) -> str:
    return f"exit {result.code}\n{result.out}{result.err}"


@dataclass
class Clone:
    """A clone of a landed repository, `path`, its bare remote and the file outside, `secret`, whose text is `text`."""

    world: World
    path: Path
    secret: Path
    said: list[str] = field(default_factory=list)

    def keep(self, kind: str, text: str = f"{SECRET} = 1\n") -> str:
        """The file of the clone of `KEPT[kind]`, made to hold `text`; its name. The one in cipher is committed, by itself."""
        name = KEPT[kind]
        write_lf(self.path / name, text)
        if kind == DECRYPTED:
            for way in ("clean", "smudge"):
                self.world.git(self.path, "config", f"filter.cipher.{way}", "tr a-z n-za-m")
            write_lf(self.path / ".git/info/attributes", f"{name} filter=cipher\n")
            self.world.git(self.path, "add", "--", name)
            self.world.git(self.path, "commit", "-q", "--no-verify", "--allow-empty", "-m", "a secret in cipher")
        elif kind == IGNORED:
            write_lf(self.path / ".git/info/exclude", f"{name}\n")
        return name

    def target(self, kind: str) -> Path:
        """The file that holds the word: the one outside, the clone's own git configuration, or one of `KEPT`."""
        return self.secret if kind == OUTSIDE else self.path / KEPT.get(kind, ".git/config")

    def beside(self) -> Path:
        """A copy of the file outside, in a folder whose name begins as the clone's own does."""
        other = Path(f"{self.path}-other")
        other.mkdir(exist_ok=True)
        write_lf(other / "token", self.secret.read_text("utf-8"))
        return other / "token"

    def link(self, name: str, to: str | Path) -> None:
        """`name` a link that holds `to`, whatever stood there."""
        place = self.path / name
        place.parent.mkdir(parents=True, exist_ok=True)
        if place.is_symlink() or place.is_file():
            place.unlink()
        elif place.is_dir():
            shutil.rmtree(place)
        os.symlink(to, place)

    def commit(self, message: str = "a stranger's change") -> None:
        """The whole tree committed past the hook, where it holds a change, but the files of `KEPT`: git adds
        no file that it ignores."""
        self.world.git(self.path, "add", "-A", "--", ".", *(f":(exclude){name}" for name in (KEPT[UNTRACKED], KEPT[DECRYPTED])))
        self.world.git(self.path, "commit", "-q", "--no-verify", "--allow-empty", "-m", message)

    def run(self, *argv: str) -> Result:
        """`tessr <argv>`, what it printed kept for `holding`."""
        result = self.world.tessr(self.path, *argv)
        self.said.append(f"tessr {' '.join(argv)}: {outcome(result)}")
        return result

    def shell(self, line: str) -> subprocess.CompletedProcess:
        """`line` typed in the clone's shell, `tessr` the build under test."""
        done = run_bounded([git_shell("sh"), "-c", line], cwd=self.path, env=self.world.env, capture_output=True,
                           encoding="utf-8", errors="replace")
        self.said.append(f"{line}: exit {done.returncode}\n{done.stdout}{done.stderr}")
        return done

    def reads(self) -> list[str]:
        """Who opened the file outside, or one of `KEPT` or `RULES`: the engine, the command, both or neither."""
        record = Path(self.world.env["TESSR_TEST_OPENED"])
        return sorted(set(record.read_text("utf-8").splitlines())) if record.exists() else []

    def holding(self) -> list[str]:
        """Each place that holds the word, the targets themselves aside: what a command printed, a file below the world's
        folder (the tree, the engine's log and index, the home folder, the remote), a link's own text, and an object of
        a git directory."""
        word = SECRET.encode()
        own = {self.secret, self.path / ".git/config", Path(f"{self.path}-other") / "token",
               *(self.path / name for name in KEPT.values())}
        found = [f"printed by {said.partition(':')[0]}" for said in self.said if SECRET in said.lower()]
        for folder, folders, files in os.walk(self.world.root):
            here = Path(folder)
            for name in [*files, *(each for each in folders if (here / each).is_symlink())]:
                full = here / name
                if full in own:
                    continue
                try:
                    data = os.fsencode(os.readlink(full)) if full.is_symlink() else full.read_bytes()
                except OSError:
                    continue  # a socket, or a file an engine replaced since the folder was listed
                if word in data.lower() or word in name.lower().encode():
                    found.append(full.relative_to(self.world.root).as_posix())
            if "objects" in folders and "HEAD" in files:
                objects = run_bounded(["git", "--git-dir", folder, "cat-file", "--batch-all-objects", "--batch"],
                                      cwd=folder, env=self.world.env, capture_output=True)
                assert objects.returncode == 0, objects.stderr
                if word in objects.stdout.lower():
                    found.append(f"an object of {here.relative_to(self.world.root).as_posix()}")
        return found


LEXICON = """
[registries.lexicon]
prefix = "TERM"
title = "Names"
counter_start = 1

[registries.lexicon.storage]
kind = "file"
path = "docs/lexicon.md"

[registries.lexicon.rows]
on = "table"
column = "Name"
key = "text"

[mcp]
clients = ["claude-code"]
"""
"""What the landed configuration declares beside its decisions: a table of rows, for which `tessr setup converge` keeps a
line in `.gitattributes`, and the MCP door's client."""
FILES = {"docs/lexicon.md": "# Names\n\n| Name | Meaning |\n|---|---|\n", "docs/more/first.md": "# A first note\n"}


def stranger(world: World, text: str = f"{SECRET} = 1\n", files: dict[str, str | bytes] | None = None) -> Clone:
    """A clone on the branch `stranger`, whose remote's `main` holds `files` beside the landed documents; the file
    outside holds `text`, `.git/config` a setting whose value is the word, and every process records whether it opens the
    file outside, or one of `KEPT` or `RULES`."""
    write_sitecustomize(world.root / "engine-starts-shim", READS)
    folder = world.root / "outside"
    folder.mkdir()
    secret = folder / "token"
    write_lf(secret, text)
    kept = [os.path.join(os.path.realpath(world.root), clone, name) for clone in ("landed", "plain")
            for name in (*KEPT.values(), RULES)]
    world.env.update(TESSR_TEST_WATCHED=os.path.realpath(secret), TESSR_TEST_OPENED=str(world.root / "opened"),
                     TESSR_TEST_KEPT=os.pathsep.join(kept))
    path = landed(world, {**FILES, **(files or {})}, REGISTRIES + LEXICON)
    world.git(path, "config", "vendor.token", SECRET)
    world.git(path, "switch", "-q", "-c", "stranger")
    return Clone(world, path, secret)



def swapping(name: Path, to: Path, at: int) -> str:
    """A `sitecustomize` that records the reads as `READS` does, in which the `at`-th open of the file `name`, in each
    process, finds a link to `to` there: put after whatever looked, and before the system opens."""
    return READS + f"""
def _swap(event, args, _seen=[], _name={os.path.realpath(name)!r}):
    if event != "open" or len(_seen) >= {at} or not isinstance(args[0], (str, bytes, _os.PathLike)):
        return
    if (args[2] or 0) & (_os.O_CREAT | _os.O_EXCL) or _os.path.realpath(_os.fsdecode(args[0])) != _name:
        return
    _seen.append(1)
    if len(_seen) == {at}:
        _os.rename(_name, _name + ".was")
        _os.symlink({str(to)!r}, _name)
_sys.addaudithook(_swap)
"""
