"""A `git` on root's `PATH` that changes the user's clone between two gits of one command (ADR-3.2.2, "Another
account"): the change is made just after a git that a test names, so no test waits for a race."""

from __future__ import annotations

from pathlib import Path

from support.accounts import ROOT, Accounts, lines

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
read first last asked < "{self.plan}"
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
