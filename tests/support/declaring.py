"""Who declares a folder with `tessr setup declare` and follows its `next:` (AC-318): the repository of those tests, the
reader who runs each printed line whole, and the commits he leaves. Those tests, and those of every line that names a
landing, share them."""

from __future__ import annotations

import re
from pathlib import Path

from support.check import shim
from support.paste import judge
from support.routes import command_lines
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
DRAFTS = {"docs/specs/wire-format.md": "# Wire format\n", "docs/specs/auth-handshake.md": "# Auth handshake\n"}
LANDING = re.compile(r"\bland (?:that|the) commit\b")
AGENTS = "tessr setup agents"
STEPS = 12
"""More command lines than any route of these tests holds: a route that loops ends here."""


def configuration(remote: bool) -> str:
    return ('schema = 15\n\n[project]\nname = "acme"\n' + ("" if remote else 'default_branch = "main"\n')
            + f'\n[allocator]\nremote = "{"origin" if remote else ""}"\n'
            '\n[registries.adr]\nprefix = "ADR"\ntitle = "Decisions"\ncounter_start = 1\n\n[registries.adr.storage]\n'
            'kind = "directory"\npath = "docs/adr"\n')


def project(world, tmp_path: Path, remote: bool, configured: bool) -> Path:
    """The repository on `main`, its working tree clean, the commit hook installed."""
    seed = world.repo("seed" if remote else "acme")
    write_lf(seed / "README.md", "# Acme\n")
    if configured:
        (seed / ".tessera").mkdir()
        write_lf(seed / CONFIG, configuration(remote))
    world.commit_all(seed, "start")
    repo = seed
    if remote:
        bare = world.bare("acme.git")
        world.git(seed, "remote", "add", "origin", str(bare))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, bare)
        repo = world.clone(bare, "acme")
    for step in ([("setup", "converge")] if configured else []) + [("setup", "hooks")]:
        done = world.tessr(repo, *step, env=shim(tmp_path))
        assert done.code == 0, done.out + done.err
    return repo


TELLS = "tessr: notice[unregistered]: "
"""The notice that the commit hook prints in the middle of a route, which has its own line for the same documents."""


class Reader:
    """Who follows a `next:` in `repo`; `squash`, how what it says to land is landed."""

    def __init__(self, world, tmp_path: Path, repo: Path, remote: bool, squash: bool):
        self.world, self.repo, self.remote, self.squash = world, repo, remote, squash
        self.env = {**world.env, **shim(tmp_path)}
        self.told: list[str] = []
        self.landings = 0

    def sh(self, line: str):
        ran = run_bounded(["sh", "-c", line], cwd=self.repo, env=self.env, capture_output=True, encoding="utf-8")
        self.told.append(f"$ {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}")
        return ran

    def land(self) -> None:
        self.landings += 1
        git, at = self.world.git, self.repo
        merged = git(self.repo, "rev-parse", "HEAD")
        if self.remote:
            git(self.repo, "push", "-q", "-f", "origin", "HEAD:refs/heads/topic")
            at = self.world.clone(Path(git(self.repo, "remote", "get-url", "origin")), f"host-{self.landings}")
        else:
            left = git(self.repo, "rev-parse", "--abbrev-ref", "HEAD")
            git(self.repo, "switch", "-q", "main")
        if self.squash:
            git(at, "merge", "-q", "--squash", merged)
            git(at, "commit", "-q", "-m", f"land {self.landings}, squashed")
        else:
            git(at, "merge", "-q", "--no-ff", "-m", f"land {self.landings}", merged)
        if self.remote:
            git(at, "push", "-q", "origin", "HEAD:main")
        else:
            git(self.repo, "switch", "-q", left)
        self.told.append(f"# landed {self.landings}")

    def follow(self, line: str) -> None:
        """`line`, then the last `next:` of what its last command prints, to the end."""
        steps = 0
        waiting = judge().clauses(line)
        while waiting:
            clause = waiting.pop(0)
            if LANDING.search(clause):
                self.land()
            for command in command_lines(clause):
                steps += 1
                assert steps <= STEPS, "the route does not end:\n" + "\n".join(self.told)
                ran = self.sh(command)
                said = (ran.stdout + "\n" + ran.stderr).splitlines()
                printed = [text.strip()[len("next: "):] for before, text in zip(["", *said], said)
                           if text.strip().startswith("next: ") and AGENTS not in text and not before.startswith(TELLS)]
                if ran.returncode != 0:
                    assert "error[E-DECLARE-KNOWN]" in ran.stderr, "a command of the route fails:\n" + "\n".join(self.told)
                    waiting = []
                if printed and (command.endswith("--plan") or not waiting):
                    waiting = [*judge().clauses(printed[-1]), *waiting]


def adopted(world, repo: Path, remote: bool) -> list[str]:
    where = Path(world.git(repo, "remote", "get-url", "origin")) if remote else repo
    held = world.git(where, "cat-file", "-p", "refs/tessera/alloc/specs:entries")
    return [row.split("\t")[0] for row in held.splitlines()]


def declared(world, tmp_path, repo, *argv: str) -> str:
    done = world.tessr(repo, "setup", "declare", *argv, env=shim(tmp_path))
    assert done.code == 0, done.out + done.err
    return done.out.splitlines()[-1].removeprefix("next: ")


def commits(world, repo, base: str) -> list[list[str]]:
    """The paths each commit since `base` changed, oldest first."""
    return [sorted(world.git(repo, "show", "--no-renames", "--format=", "--name-only", commit).split("\n"))
            for commit in world.git(repo, "rev-list", "--reverse", f"{base}..HEAD").split()]
