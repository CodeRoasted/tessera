"""A `git` on root's `PATH` that changes the user's clone between two gits of one command (ADR-3.2.2, "Another
account"): the change is made just after a git that a test names, so no test waits for a race."""

from __future__ import annotations

import json
from pathlib import Path

from support.accounts import ROOT, Accounts, lines
from support.appending import APPEND
from support.world import write_sitecustomize

EVERY = 1_000_000


class Between:
    """Runs the shell line `then` just after each git from the `first`-th to the `last`-th of a command, where that git's
    words hold `asked`, and `undo` just before the next git. A git that runs beside another waits for its turn at either.
    What each did is `log`."""

    def __init__(self, two: Accounts, then: str, undo: str = ":"):
        self.two = two
        self.log, self.plan = two.open_log("between"), two.open_log("plan")
        folder = self.log.parent
        self.path = two.program("between/git", f"""turn() {{ while ! mkdir "{folder}/turn" 2>/dev/null; do sleep 0.01; done; }}
turn
printf '%s ' git "$@" | tr '\\n' ' ' >> "{self.log}"; echo >> "{self.log}"
count=$(grep -c '^git ' "{self.log}")
if [ -e "{folder}/done" ]; then {undo}; rm "{folder}/done"; fi
rmdir "{folder}/turn"
"{two.git_program}" "$@"; code=$?
IFS= read -r plan < "{self.plan}"
first=${{plan%% *}}; plan=${{plan#* }}; last=${{plan%% *}}; asked=${{plan#* }}
turn
if [ "$count" -ge "$first" ] && [ "$count" -le "$last" ] && [ ! -e "{folder}/done" ]; then
  case " $* " in *"$asked"*) if {then}; then echo changed >> "{self.log}"; : > "{folder}/done"; fi;; esac
fi
rmdir "{folder}/turn"
exit $code
""").parent

    def environment(self, uid: int = ROOT, **changed) -> dict[str, str]:
        return self.two.environment(uid, PATH=f"{self.path}:{self.two.path}", **changed)

    def ready(self, first: int = 1, last: int = EVERY, asked: str = "") -> None:
        """The next command is the one whose gits are counted."""
        self.two.as_root("sh", "-c", 'cd "$1" && rm -rf turn done && : > log && printf "%s\\n" "$2" > "$3"', "sh",
                         str(self.log.parent), f"{first} {last} {asked}", str(self.plan))

    def gits(self) -> int:
        return sum(line.startswith("git ") for line in lines(self.log))

    def changes(self) -> int:
        return lines(self.log).count("changed")


AT_OPEN = APPEND + r"""
import json, os, sys, threading
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "at-open.json")

def watch():
    try:
        with open(PLAN) as file:
            plan = json.load(file)
    except FileNotFoundError:
        return
    if os.geteuid() != 0 or not any("tessr" in word for word in sys.orig_argv):
        return
    at, aside, by, kind, first, name = *(plan[key] for key in ("at", "aside", "by", "kind", "first")), os.path.basename(plan["at"])
    lock, busy, there = threading.RLock(), threading.local(), []

    def take_away():
        os.unlink(at)
        os.rename(aside, at)
        there.clear()

    def seen(event, args):
        if getattr(busy, "now", False) or not (there or event == "open"):
            return
        busy.now = True
        try:
            with lock:
                if there and (event == "open" or there[0] == threading.get_ident()):
                    take_away()
                asked = args[0] if event == "open" else None
                asked = os.fsdecode(asked) if isinstance(asked, (str, bytes, os.PathLike)) else ""
                if os.path.basename(asked) != name or asked not in (name, at) or not os.path.lexists(at):
                    return
                if args[2] & (os.O_WRONLY | os.O_RDWR):
                    return
                _append(plan["opened"], ".")
                if os.stat(plan["opened"]).st_size >= first:
                    os.rename(at, aside)
                    (os.symlink if kind.startswith("a link") else os.link)(by, at)
                    there.append(threading.get_ident())
                    _append(plan["told"], "put\n")
        except BaseException as error:
            _append(plan["told"], f"failed: {type(error).__name__}\n")
        finally:
            busy.now = False

    sys.addaudithook(seen)

watch()
"""
"""Runs in each `tessr` process of root's, client and engine. At the moment when such a process asks the system for the
file `at`, from the `first`-th time on, `by` stands there; at the process's next step, the user's own is back."""


class AtOpen:
    """Root's file `by` put at the place `at` of the user's at each opening of it by root's own process, and there for that
    opening alone."""

    def __init__(self, two: Accounts, at: Path, aside: Path, by: Path, kind: str):
        self.two, self.opened, self.told = two, two.open_log("opened"), two.open_log("told")
        self.plan = {"at": str(at), "aside": str(aside), "by": str(by), "kind": kind, "opened": str(self.opened),
                     "told": str(self.told)}
        folder = Path(two.world.root) / "at-open"
        write_sitecustomize(folder, AT_OPEN)
        two.as_root("cp", *map(str, folder.glob("*.py")), str(two.package))

    def ready(self, first: int) -> None:
        self.two.write(ROOT, self.two.package / "at-open.json", json.dumps({**self.plan, "first": first}))
        self.two.as_root("truncate", "-s", "0", str(self.opened), str(self.told))

    def openings(self) -> int:
        return self.opened.stat().st_size

    def changes(self) -> int:
        told = lines(self.told)
        assert set(told) <= {"put"}, f"the harness failed to change the file: {told}"
        return len(told)

    def end(self) -> None:
        self.two.as_root("rm", "-f", str(self.two.package / "at-open.json"))


class Kept:
    """A folder as it is now, which `back` puts at its place again."""

    def __init__(self, two: Accounts, folder: Path, name: str = "kept"):
        self.two, self.folder, self.copy = two, folder, two.root / name
        two.as_root("cp", "-a", str(folder), str(self.copy))

    def back(self) -> None:
        self.two.kill_engines()
        self.two.as_root("sh", "-c", 'rm -rf "$1" && cp -a "$2" "$1"', "sh", str(self.folder), str(self.copy))


def unfetched(two) -> dict[str, str]:
    """The environment in which root's git tells what a clone holds, and fetches nothing."""
    return two.environment(ROOT, GIT_NO_LAZY_FETCH="1", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="safe.directory", GIT_CONFIG_VALUE_0="*")


def partial(two, uid: int, folder: Path) -> tuple[Path, Path, str]:
    """A partial clone of `uid`'s in `folder`, on a commit behind the remote's branch, which lacks a document of that branch
    that cites a number never allocated; its remote; and the id of what it lacks."""
    first = two.clone(uid)
    remote, clone, git = first.parent / "clone.git", folder / "partial", two.git_program
    for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        two.ok(uid, git, "config", key, "true", cwd=remote)
    two.ok(uid, git, "clone", "-q", "--filter=blob:none", f"file://{remote}", str(clone))
    two.write(uid, first / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nThe remote's, which cites DEC-999.\n")
    for argv in (("add", "docs/dec/DEC-1.md"), ("commit", "-q", "-m", "edited"), ("push", "-q", "origin", "main")):
        two.ok(uid, git, *argv, cwd=first)
    two.ok(uid, git, "fetch", "-q", cwd=clone)
    blob = two.ok(uid, git, "rev-parse", "origin/main:docs/dec/DEC-1.md", cwd=clone)
    assert two.run(ROOT, git, "cat-file", "-e", blob, cwd=clone, env=unfetched(two)).code, "the premise: the clone lacks it"
    return clone, remote, blob
