"""Throwaway worlds for `team_search.py`: a bare remote, two or three clones, a `git` that can fail or lie, and engines
that can be killed, or meet a full disk, at the k-th write step. Every fault is armed by a file and counts its hits."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

GIT = shutil.which("git") or "/usr/bin/git"
SRC = Path(__file__).resolve().parents[2] / "src"
COMMAND_SECONDS = 120
"""When the search stops waiting for a command; the bound it asserts is 30 s (`team_oracle.SLOW_SECONDS`)."""

HEAD = '''schema = 15

[project]
name = "team"

[allocator]
remote = "origin"
'''
DIRECTORY = '''
[registries.{key}]
prefix = "{prefix}"
title = "{key}"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
file_name = "{name}"
'''
LABELS = '''
[registries.spc.document]
kind = "markdown"

[[registries.spc.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true

[[registries.spc.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
scope = "parent"
'''
ROWS = '''
[registries.log]
prefix = "LOG"
title = "log"
counter_start = 1

[registries.log.storage]
kind = "file"
path = "docs/log.md"

[registries.log.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
'''
PREFIXES = {"dec": "DEC", "spc": "SPC", "log": "LOG", "tmp": "TMP"}
CONFIG = (HEAD + DIRECTORY.format(key="dec", prefix="DEC", name="{PREFIX}-{n:03}-{title}.md")
          + DIRECTORY.format(key="spc", prefix="SPC", name="{PREFIX}-{n}.md") + LABELS + ROWS)
"""`dec` has slugs for addresses, `spc` numbered labels, whose addresses pass from one section to another at each
insertion, and `log` is one file of heading rows, which two branches edit at once."""
TEMPORARY = DIRECTORY.format(key="tmp", prefix="TMP", name="{PREFIX}-{n}.md")

WRAPPER = r'''#!/bin/sh
# $TEAM_FAULT/<clone>.git holds "<mode> <word> <nth>"; absent, git runs untouched. nth 0 means every time.
p="$TEAM_FAULT/$TEAM_CLONE.git"
[ -f "$p" ] || exec __GIT__ "$@"
read -r mode word nth < "$p"
hit=
for a in "$@"; do [ "$a" = "$word" ] && hit=1 && break; done
[ -n "$hit" ] || exec __GIT__ "$@"
echo x >> "$p.seen"
[ "$nth" -eq 0 ] || [ "$(wc -l < "$p.seen")" -eq "$nth" ] || exec __GIT__ "$@"
echo "$mode $word" >> "$TEAM_FAULT/$TEAM_CLONE.hit"
case $mode in
  fail) echo "fatal: planned failure" >&2; exit 128;;
  lost) __GIT__ "$@" >/dev/null 2>&1; echo "fatal: the remote end hung up unexpectedly" >&2; exit 128;;
  liar) shift 0; n=$#; i=0
        while [ $i -lt $n ]; do a=$1; shift; set -- "$@" "$a"; [ "$a" = push ] && set -- "$@" --dry-run; i=$((i+1)); done
        exec __GIT__ "$@";;
  mute) exit 0;;
  stale) exec __GIT__ -c "url.$TEAM_STALE.insteadOf=$TEAM_REMOTE" "$@";;
  slow) sleep 4; exec __GIT__ "$@";;
  hang) sleep 12; echo "fatal: the remote end hung up unexpectedly" >&2; exit 128;;
  moved) sh "$TEAM_FAULT/$TEAM_CLONE.moved" >"$TEAM_FAULT/$TEAM_CLONE.moved.out" 2>&1 </dev/null; exec __GIT__ "$@";;
  stop) kill -9 $PPID; exit 137;;
  stopafter) __GIT__ "$@" >/dev/null 2>&1; kill -9 $PPID; exit 137;;
esac
exec __GIT__ "$@"
'''

SITE = r'''
import sys, os
_a = sys.orig_argv
if "tessr.engine.engine" in _a and os.environ.get("TEAM_FAULT"):
    import errno, signal, threading
    _dir, _clone = os.environ["TEAM_FAULT"], os.environ.get("TEAM_CLONE", "")
    _p, _hit = os.path.join(_dir, _clone + ".step"), os.path.join(_dir, _clone + ".hit")
    _n, _armed, _armed_at, _busy = [0], [None], [0], threading.local()
    def _note(path, text):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        os.write(fd, text.encode("utf-8", "replace")); os.close(fd)
    def _children():
        found = []
        for t in os.listdir("/proc/self/task"):
            with open(f"/proc/self/task/{t}/children") as h: found += [int(x) for x in h.read().split()]
        return found
    def _kill(pid):
        try: os.kill(pid, signal.SIGKILL)
        except OSError: pass
    def _step(kind, what, space):
        if getattr(_busy, "on", False) or what == "/dev/null" or what.startswith(_dir) or "__pycache__" in what: return
        _busy.on = True
        try:
            try:
                with open(_p) as h: order = h.read()
            except OSError: return
            if order != _armed[0]: _armed[:] = [order]; _n[0] = 0
            mode, k = order.split()[:2]; _n[0] += 1
            if k[0] == "@":  # the first step of a kind that names a text: @rename:.md
                if _armed[1:] == [order]: k = _armed_at[0]
                else:
                    if k[1:].split(":")[0] != kind or k.split(":", 1)[1] not in what: return
                    _armed[1:], _armed_at[0], k = [order], _n[0], _n[0]
            k = int(k)
            _note(_p + "s", f"{_n[0]} {kind} {what}"[:200].replace("\n", " ") + "\n")
            if _n[0] < k or (_n[0] > k and mode != "full"): return
            if _n[0] == k: _note(_hit, f"{mode} {kind}\n")
            if mode == "kill": _kill(os.getpid())
            if mode == "killall":
                for pid in _children(): _kill(pid)
                with open(os.path.join(_dir, _clone + ".client")) as h: _kill(int(h.read()))
                _kill(os.getpid())
            if mode == "client":
                with open(os.path.join(_dir, _clone + ".client")) as h: _kill(int(h.read()))
            if mode == "edit" and order.count("\n") > 2:
                target, line = order.split("\n")[1:3]
                if os.path.exists(target): _note(target, line + "\n"); _note(_hit, "edited\n")
            if mode in ("full", "fullonce") and space: raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), what)
        finally: _busy.on = False
    def _hook(event, args):
        if event == "open":
            f = args[2]
            if isinstance(f, int) and f & (os.O_WRONLY | os.O_RDWR | os.O_CREAT): _step("open", str(args[0]), True)
        elif event == "os.mkdir": _step("mkdir", str(args[0]), True)
        elif event in ("os.rename", "os.remove", "os.link", "os.symlink", "os.truncate"):
            _step(event[3:], str(args[0]), False)
        elif event == "subprocess.Popen": _step("git", " ".join(str(x) for x in list(args[1])[1:9]), False)
    sys.addaudithook(_hook)
    _fsync = os.fsync
    def _synced(fd): _step("fsync", "a file", True); return _fsync(fd)
    os.fsync = _synced
'''


class Ran:
    """One command that ended: its words, exit, output, seconds."""

    def __init__(self, argv, rc, out, err, seconds):
        self.argv, self.rc, self.out, self.err, self.seconds = list(argv), rc, out, err, seconds

    @property
    def text(self) -> str:
        return self.out + self.err

    @property
    def codes(self) -> list[str]:
        return re.findall(r"error\[(E-[A-Z-]+)\]", self.text) or re.findall(r'"code":"(E-[A-Z-]+)"', self.text)

    @property
    def nexts(self) -> list[str]:
        return ([line.strip()[6:] for line in self.text.splitlines() if line.strip().startswith("next: ")]
                or [json.loads(f'"{said}"') for said in re.findall(r'"next":"((?:[^"\\]|\\.)*)"', self.text)])


class World:
    """The clones and their remote under one folder. `git` runs the real git; `t` runs tessr, whose engine meets the
    wrapper and the armed faults."""

    def __init__(self, root: Path, clones: int, plant: str = "", disk: bool = False, config: str = CONFIG,
                 src: Path = SRC):
        self.root, self.fault, self.remote = root, root / "fault", root / "r.git"
        self.names, self.log, self.mounted, self.clock = [], [], [], 1_760_000_000
        self.spent = 0.0
        self.close_mounts(root)
        shutil.rmtree(root, ignore_errors=True)
        for name in ("home", "bin", "site", "fault"):
            (root / name).mkdir(parents=True)
        (root / "home/.gitconfig").write_text(
            "[user]\n\tname = T\n\temail = t@example.invalid\n[init]\n\tdefaultBranch = main\n[advice]\n"
            "\tdetachedHead = false\n[gc]\n\tauto = 0\n[core]\n\tfsync = none\n[merge]\n\tconflictStyle = merge\n")
        self._program("git", WRAPPER.replace("__GIT__", GIT))
        self._program("tessr", f'#!/bin/sh\nexec {sys.executable} -m tessr "$@"\n')
        (root / "site/sitecustomize.py").write_text(SITE + plant)
        self.base = {
            "HOME": str(root / "home"), "GIT_CONFIG_GLOBAL": str(root / "home/.gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
            "PATH": f"{root}/bin:/usr/bin:/bin", "PYTHONPATH": f"{root}/site:{src}", "LANG": "C.UTF-8",
            "PYTHONUTF8": "1", "XDG_CACHE_HOME": str(root / "home/.cache"), "TESSR_ENGINE_IDLE_SECONDS": "90",
            "TESSR_MINT_RETRY_SECONDS": "3",
            "TEAM_FAULT": str(self.fault), "TEAM_REMOTE": str(self.remote), "TEAM_STALE": str(root / "stale.git"),
            "PYTHONDONTWRITEBYTECODE": "1"}
        self.git(root, "init", "-q", "--bare", "r.git")
        self.git(root, "init", "-q", "seed")
        seed = root / "seed"
        (seed / ".tessera").mkdir()
        (seed / ".tessera/registries.toml").write_text(config)
        (seed / ".gitignore").write_text("*.ignored\n")
        self.git(seed, "add", "-A")
        self.git(seed, "commit", "-qm", "Declare the registries")
        self.git(seed, "push", "-q", str(self.remote), "main")
        for name in "abc"[:clones]:
            if disk and self.mount(root / name):
                self.mounted.append(name)
            self.git(root, "clone", "-q", str(self.remote), name)
            self.names.append(name)

    @classmethod
    def copy(cls, made: World, root: Path, plant: str, disk: bool) -> World:
        """`made`, its engines stopped, copied to `root`: each clone draws a clone id of its own there."""
        world = cls.__new__(cls)
        cls.close_mounts(root)
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        world.root, world.fault, world.remote = root, root / "fault", root / "r.git"
        world.names, world.log, world.mounted, world.clock = list(made.names), list(made.log), [], made.clock
        world.spent = 0.0
        world.base = {name: held.replace(str(made.root), str(root)) for name, held in made.base.items()}
        for path in made.root.iterdir():
            if path.name in made.names and disk and cls.mount(root / path.name):
                world.mounted.append(path.name)
            shutil.copytree(path, root / path.name, symlinks=True, dirs_exist_ok=True)
        (root / "site/sitecustomize.py").write_text(SITE + plant)
        for name in world.names:
            world.git(name, "remote", "set-url", "origin", str(world.remote), quiet=True)
            for left in ("engine.json", "engine.lock"):
                (root / name / ".git/tessera" / left).unlink(missing_ok=True)
        return world

    def _program(self, name: str, text: str) -> None:
        path = self.root / "bin" / name
        path.write_text(text)
        path.chmod(0o755)

    @staticmethod
    def mount(path: Path) -> bool:
        path.mkdir()
        return not subprocess.run(["mount", "-t", "tmpfs", "-o", "size=64m", "tmpfs", str(path)],
                                  capture_output=True).returncode

    @staticmethod
    def close_mounts(root: Path) -> None:
        for name in "abc":
            if os.path.ismount(root / name):
                subprocess.run(["umount", "-l", str(root / name)], capture_output=True)

    def space(self, clone: str, kilobytes: int | None) -> None:
        """Leaves `kilobytes` free on `clone`'s own file system; None gives the room back."""
        st = os.statvfs(self.root / clone)
        used = (st.f_blocks - st.f_bfree) * st.f_frsize // 1024
        size = "64m" if kilobytes is None else f"{used + kilobytes}k"
        subprocess.run(["mount", "-o", f"remount,size={size}", str(self.root / clone)], check=True)

    def env(self, clone: str) -> dict[str, str]:
        stamp = f"{self.clock} +0000"
        return {**self.base, "TEAM_CLONE": clone, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}

    def git(self, where, *args: str, check: bool = True, quiet: bool = False, raw: bool = False,
            feed: str | None = None):
        """The real git, no fault: its output, or with `check` off (exit, output)."""
        cwd = self.root / where
        env = self.env(cwd.name)
        done = subprocess.run([GIT, *args], cwd=cwd, env=env, capture_output=True, text=True, input=feed,
                              errors="surrogateescape", stdin=None if feed is not None else subprocess.DEVNULL)
        if not quiet:
            self.log.append(f"[{cwd.name}] $ git {' '.join(args)}"
                            + (f"   -> {done.returncode} {done.stderr.strip()[:300]}" if done.returncode else ""))
        if check and done.returncode:
            raise RuntimeError(f"git {' '.join(args)} in {cwd.name}: {done.stderr}")
        out = done.stdout if raw else done.stdout.strip()
        return out if check else (done.returncode, out)

    def start(self, clone: str, argv: list[str]):
        began = time.monotonic()
        process = subprocess.Popen(argv, cwd=self.root / clone, env=self.env(clone), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   errors="surrogateescape", start_new_session=True)
        (self.fault / f"{clone}.client").write_text(str(process.pid))
        return process, began

    def end(self, clone: str, argv: list[str], started) -> Ran:
        process, began = started
        try:
            out, err = process.communicate(timeout=COMMAND_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            out, err = process.communicate()
        ran = Ran(argv, process.returncode, out, err, time.monotonic() - began)
        self.spent += ran.seconds
        self.log.append(f"[{clone}] $ {' '.join(argv)}   ({ran.seconds:.1f} s)\n[{ran.rc}] {ran.text[:3000]}")
        return ran

    def t(self, clone: str, *args: str) -> Ran:
        argv = [str(self.root / "bin/tessr"), *args]
        ran = self.end(clone, ["tessr", *args], self.start(clone, argv))
        return ran

    def shell(self, clone: str, line: str) -> Ran:
        """A printed `next:` line, run as printed."""
        return self.end(clone, [line], self.start(clone, ["/bin/sh", "-c", line]))

    def arm(self, clone: str, fault: dict) -> None:
        kind = fault["kind"]
        if kind == "git":
            (self.fault / f"{clone}.git").write_text(f"{fault['mode']} {fault['word']} {fault['nth']}\n")
        elif kind == "step":
            (self.fault / f"{clone}.step").write_text(f"{fault['mode']} {fault['k']}\n" + fault.get("more", ""))
        elif kind == "disk":
            self.space(clone, fault["kb"])

    def disarm(self, clone: str) -> list[str]:
        """Ends the fault; what it hit, one line each."""
        if clone in self.mounted:
            self.space(clone, None)
        hits = self.fault / f"{clone}.hit"
        said = hits.read_text().splitlines() if hits.exists() else []
        for suffix in ("git", "git.seen", "step", "steps", "hit", "moved"):
            (self.fault / f"{clone}.{suffix}").unlink(missing_ok=True)
        return said

    def stop_engine(self, clone: str) -> None:
        try:
            pid = json.loads((self.root / clone / ".git/tessera/engine.json").read_text())["pid"]
            if b"tessr.engine" in Path(f"/proc/{pid}/cmdline").read_bytes():
                os.kill(pid, signal.SIGKILL)
        except (OSError, ValueError, KeyError):
            pass

    def close(self, keep: bool = False) -> None:
        for path in self.root.glob("*/.git/tessera/engine.json"):
            self.stop_engine(path.parents[2].name)
        self.close_mounts(self.root)
        if not keep:
            shutil.rmtree(self.root, ignore_errors=True)
