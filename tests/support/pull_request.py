"""One clone of a remote whose `main` holds a configuration, with the commit hook installed, and a branch that lands as a host
lands it: by a merge, a squash or a rebase. `check` is read whole at each step."""

from __future__ import annotations

from typing import Any, NamedTuple

from support.world import World, run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
WAYS = ("merge", "squash", "rebase")


class Verdict(NamedTuple):
    code: int
    errors: list[tuple[str, str]]
    """The code and the location of each finding, refused."""
    answer: dict[str, Any]
    said: str
    """What the same check prints, on standard output and then on standard error."""

    def next_of(self, location: str) -> str:
        return next(error["next"] for error in self.answer["errors"] if error["location"] == location)

    def notice(self, kind: str) -> list[str]:
        """The line of each notice of `kind`, and of its `next:` where it has one."""
        lines = self.said.splitlines()
        return [line + ("\n" + after if after.startswith("  next: ") else "") for line, after in zip(lines, [*lines[1:], ""])
                if line.startswith(f"tessr: notice[{kind}]")]


class Branch:
    """`repo`, on the branch `work`; `main` as `origin` holds it, its Ledgers started, the numbers of
    its files' names given, and `adopt` adopted."""

    def __init__(self, world: World, registries: str, files: dict[str, str], adopt: tuple[str, ...] = ()):
        self.world, self.registries = world, registries
        self.remote = world.seeded_remote(registries, files)
        self.repo = world.clone(self.remote, "clone")
        self.run("setup", "converge")
        if adopt:
            self.run("adopt", *adopt)
        if world.git(self.repo, "status", "--porcelain"):
            world.commit_all(self.repo, "what the start writes")
            world.git(self.repo, "push", "-q", "origin", "main")
        self.run("setup", "hooks")
        self.git("checkout", "-q", "-b", "work")

    def git(self, *args: str, check: bool = True) -> str:
        return self.world.git(self.repo, *args, check=check)

    def run(self, *argv: str) -> str:
        done = self.world.tessr(self.repo, *argv)
        assert done.code == 0, (argv, done.out + done.err)
        return done.out + done.err

    def put(self, files: dict[str, str | None]) -> Branch:
        """The files written, or deleted, and staged with every other change."""
        for path, text in files.items():
            if text is None:
                (self.repo / path).unlink()
            else:
                (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
                write_lf(self.repo / path, text)
        self.git("add", "-A")
        return self

    def configure(self, text: str) -> Branch:
        self.world.write_config(self.repo, text)
        self.git("add", "-A")
        return self

    def config(self) -> str:
        return (self.repo / CONFIG).read_text("utf-8")

    def check(self, tree: str = "staged") -> Verdict:
        answer = self.world.tessr(self.repo, "check", "--tree", tree, "--json")
        said = self.world.tessr(self.repo, "check", "--tree", tree)
        whole = answer.json()
        errors = whole["errors"] if "errors" in whole else [whole["error"]]
        assert said.code == answer.code, (said.out + said.err, answer.out)
        return Verdict(answer.code, [(each["code"], each["location"]) for each in errors], whole, said.out + said.err)

    def commit(self) -> tuple[int, str]:
        """The staged tree committed through the hook: git's exit code, and what the hook prints."""
        done = run_bounded(["git", "commit", "-q", "-m", "a change"], cwd=self.repo, env=self.world.env,
                           capture_output=True, encoding="utf-8")
        return done.returncode, done.stderr

    def past_the_hook(self) -> None:
        self.git("commit", "-q", "--no-verify", "-m", "a change that no hook judged")

    def land(self, way: str = "merge") -> None:
        """The branch on `origin`'s `main`, as a host puts it there, which runs no hook; the clone then synced, on `main`."""
        off = ("-c", f"core.hooksPath={self.world.root / 'no-hooks'}")
        self.git("fetch", "-q", "origin")
        if way == "rebase":
            self.git(*off, "rebase", "-q", "--force-rebase", "origin/main")
            self.git("checkout", "-q", "-B", "main")
        else:
            self.git("checkout", "-q", "-B", "main", "origin/main")
            self.git(*off, "merge", "-q", *(("--squash",) if way == "squash" else ("--no-ff",)), "work")
            if way == "squash":
                self.git(*off, "commit", "-q", "-m", "squashed")
        self.git(*off, "push", "-q", "origin", "main")
        self.git("branch", "-q", "-u", "origin/main", "main")

    def branch(self) -> None:
        self.git("checkout", "-q", "-B", "work", "origin/main")
