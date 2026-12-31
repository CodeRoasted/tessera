"""The git commands an engine starts, recorded and run again (ADR-29.2.5): a repository whose history gives git's
settings something to change, the requests that make the engine read it, and what each command was started with.

The history holds a configuration file that was renamed, a merge resolved by hand, a merged branch with a root commit of
its own, a submodule in a Registry's folder whose commit changed, a signed commit, an author's name written in
ISO-8859-1, a path with an accent and a `.mailmap`; and it cites a Scope that is fetched."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from support.catfile import GitLog, engine_pid, is_batch
from support.hiding import BAD
from support.hint import unhurried_hint
from support.identity import PLAN, RETITLED, SPEC_DOC, write
from support.names import GLOBAL_REGISTRIES, NAMES_HEADER
from support.scopes import scopes_fixture, spelled
from support.view import ok
from support.world import FORMS_REGISTRIES, World, local_repo_with, run_bounded, write_lf

OBJECT_COMMANDS = frozenset({"blame", "cat-file", "diff-tree", "log", "ls-tree", "merge-base", "rev-list", "show"})
CONFIGURATION = ".tessera/registries.toml"
AUTHOR = b"Zo\xe9"
"""An author's name as ISO-8859-1 writes it."""
VALUED = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})


def unguarded(env: dict[str, str]) -> list[str]:
    """What the `GIT_` variables `env` of a git that runs in the clone leave open: a replace ref, or a commit-graph."""
    graph = re.findall(r"'core\.commitgraph'?='?(\w*)", env.get("GIT_CONFIG_PARAMETERS", ""), re.IGNORECASE)  # read last
    return [what for what, missing in (("GIT_NO_REPLACE_OBJECTS=1", env.get("GIT_NO_REPLACE_OBJECTS") != "1"),
                                       ("core.commitGraph=false", graph[-1:] != ["false"])) if missing]


@dataclass(frozen=True)
class Call:
    """One git process: its arguments, the directory it ran in, the `GIT_` variables it was given, its input."""

    argv: tuple[str, ...]
    cwd: str
    env: dict[str, str]
    input: bytes

    @property
    def words(self) -> tuple[str, ...]:
        """The subcommand and its arguments, git's own options left out."""
        at = 0
        while at < len(self.argv) and self.argv[at].startswith("-"):
            at += 2 if self.argv[at] in VALUED else 1
        return self.argv[at:]

    @property
    def options(self) -> tuple[str, ...]:
        return self.argv[:len(self.argv) - len(self.words)]

    @property
    def settings(self) -> tuple[str, ...]:
        """The `-c <setting>` options, which are the command's own."""
        return tuple(word for at, option in enumerate(self.options) if option == "-c"
                     for word in self.options[at:at + 2])

    @property
    def command(self) -> str:
        """The subcommand; none for `git --version`."""
        return self.words[0] if self.words else ""

    @property
    def reads_objects(self) -> bool:
        return self.command in OBJECT_COMMANDS

    def shown(self) -> str:
        return " ".join(word if len(word) < 100 else f"{word[:97]}..." for word in self.argv)

    def run(self, world: World, more: dict[str, str] | None = None, prefix: tuple[str, ...] = ()) -> tuple[int, bytes]:
        """The same process again, `more` over its environment: its exit code and output."""
        env = {name: value for name, value in world.env.items() if not name.startswith("GIT_")}
        done = run_bounded([*prefix, "git", *self.argv], cwd=self.cwd, env={**env, "LC_ALL": "C", **self.env, **(more or {})},
                           input=self.input, capture_output=True)
        return done.returncode, done.stdout

    def in_clone(self, world: World, where: Path) -> tuple[int, bytes]:
        """The command run in the repository `where` as a user would, git's settings and all."""
        env = {name: value for name, value in world.env.items() if not name.startswith("GIT_CONFIG")}
        lent = {name: value for name, value in self.env.items() if name == "GIT_ALTERNATE_OBJECT_DIRECTORIES"}
        done = run_bounded(["git", "-C", str(where), "--no-replace-objects", *self.settings, *self.words],
                           env={**env, "LC_ALL": "C", **lent}, input=self.input, capture_output=True)
        return done.returncode, done.stdout


@dataclass
class Rich:
    """The repository, checked out at `older`, whose branch `newer` is a few commits further, and its Scope's store."""

    world: World
    repo: Path
    store: Path

    def git(self, *args: str, env: dict[str, str] | None = None) -> str:
        done = run_bounded(["git", *args], cwd=self.repo, env={**self.world.env, **(env or {})}, capture_output=True)
        assert done.returncode == 0, f"git {args}: {done.stderr!r}"
        return done.stdout.decode("utf-8", "surrogateescape").strip()


def rich(world: World) -> Rich:
    pub = scopes_fixture(world).pub_remote
    registries = FORMS_REGISTRIES + GLOBAL_REGISTRIES
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/names.md": NAMES_HEADER}, registries, name="rich")
    made = Rich(world, repo, repo / ".git/tessera/scopes/pub.git")
    git = made.git

    def commit(files: dict[str, str], message: str, *options: str) -> str:
        write(repo, files)
        git("add", "-A", "--", ":!docs/spec/part")
        git(*options, "commit", "-q", "--allow-empty", "-m", message)
        return git("rev-parse", "HEAD")

    ok(world.tessr(repo, "mint", "global", "Ledger"), "mint")
    commit({".mailmap": "Other Name <o@example.invalid> <test@example.invalid>\n"}, "a name")
    git("mv", CONFIGURATION, ".tessera/before.toml")
    commit({"docs/first.md": "# First\n"}, "the configuration under another name")
    git("mv", ".tessera/before.toml", CONFIGURATION)
    configuration = (repo / CONFIGURATION).read_text("utf-8")
    commit({CONFIGURATION: configuration + f'\n[scopes.pub]\nurl = "{pub.as_posix()}"\n'}, "the configuration, a scope")
    commit({"docs/plan.md": PLAN, "docs/z.md": "# Z\n\nSee SPEC-1.4.2.\n", "docs/café.md": "# Café\n\nSee SPEC-1.4.1.\n",
            "docs/scope.md": spelled("# Scope\n\nSee pub::@-1.2 and pub::@-9.\n")}, "citing documents")
    root = git("rev-parse", "HEAD")
    git("update-index", "--add", "--cacheinfo", f"160000,{root},docs/spec/part")
    commit({".gitmodules": '[submodule "part"]\n\tpath = docs/spec/part\n\turl = ./nowhere\n'}, "a submodule")
    git("branch", "side")
    git("branch", "older")
    git("checkout", "-q", "side")
    commit({"docs/plan.md": PLAN.replace("# Plan", "# Side plan"), "docs/side.md": "# Side\n\nSee SPEC-1.5.1.\n"}, "side")
    git("checkout", "-q", "main")
    commit({"docs/plan.md": PLAN.replace("# Plan", "# Main plan")}, "main")
    world.git(repo, "merge", "-q", "--no-commit", "side", check=False)
    commit({"docs/plan.md": PLAN.replace("# Plan", "# Both plans") + "By hand: SPEC-1.5.1.\n"}, "a merge resolved by hand")
    git("checkout", "-q", "--orphan", "alone")
    git("rm", "-q", "-r", "--cached", ".")
    write(repo, {"docs/alone.md": "# Alone\n\nSee SPEC-1.4.1 alone.\n"})
    git("add", "docs/alone.md")
    git("commit", "-q", "-m", "a root of its own")
    git("checkout", "-q", "-f", "main")
    git("merge", "-q", "--no-ff", "--allow-unrelated-histories", "-m", "the branch from nowhere", "alone")
    git("update-index", "--cacheinfo", f"160000,{git('rev-parse', 'HEAD')},docs/spec/part")
    git("commit", "-q", "-m", "the submodule moves")
    key = world.root / "key"
    run_bounded(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
    git("-c", "gpg.format=ssh", "-c", f"user.signingKey={key}.pub", "commit", "-q", "-S", "--allow-empty", "-m", "signed")
    write(repo, {"docs/spec/SPEC-1.md": RETITLED, "docs/names.md": NAMES_HEADER, "docs/bad.md": BAD})
    git("add", "-A", "--", ":!docs/spec/part")
    git("-c", "i18n.commitEncoding=ISO-8859-1", "-c", "gpg.format=ssh", "-c", f"user.signingKey={key}.pub", "commit", "-q",
        "-S", "-m", "retitled", env={"GIT_AUTHOR_NAME": AUTHOR.decode("latin-1") if os.name == "nt" else os.fsdecode(AUTHOR)})
    git("branch", "newer")
    git("checkout", "-q", "-f", "older")
    git("branch", "-f", "main", "older")
    git("checkout", "-q", "main")
    ok(world.tessr(repo, "system", "fetch"), "fetch the scope")
    assert made.store.is_dir()
    return made


HINT = b'{"hook_event_name": "UserPromptSubmit", "prompt": "what does SPEC-1.4.1 say of the ledger?"}'


def requests(made: Rich, env: dict[str, str]) -> dict[str, tuple[int, str]]:
    """What the engine answers, asked at one commit, at a later one, then with text staged and text not staged."""
    world, repo, answers = made.world, made.repo, {}

    def ask(when: str, *argv: str, stdin: bytes | None = None) -> None:
        result = world.tessr(repo, *argv, env=env, stdin=stdin)
        assert "E-ENGINE" not in result.out + result.err and "E-GIT" not in result.out + result.err, result
        answers[f"{when}: {' '.join(argv)}"] = (result.code, result.out)

    for when, revision in (("older", None), ("newer", "newer")):
        if revision is not None:
            made.git("merge", "-q", "--ff-only", revision)
        for tree in ("default", "HEAD"):
            ask(when, "check", "--tree", tree, "--json")
        ask(when, "find", "registry", "form", "--json")
        for address in ("SPEC-1", "SPEC-1.4.1", spelled("pub::@-1")):
            ask(when, "brief", address, "--json")
        ask(when, "status", "--json")
        hinted = world.tessr(repo, "system", "hint", "--hook", "claude-code", env={**env, **unhurried_hint(world)}, stdin=HINT)
        answers[f"{when}: hint"] = (hinted.code, hinted.out)
        assert hinted.code == 0 and "SPEC-1.4.1" in hinted.out, hinted
    write_lf(repo / "docs/plan.md", "# Staged\n\nAnd SPEC-1.4.1.\n" + (repo / "docs/plan.md").read_text("utf-8"))
    made.git("mv", "docs/z.md", "docs/y.md")
    made.git("add", "docs/plan.md")
    write_lf(repo / "docs/café.md", "# Not staged\n\n" + (repo / "docs/café.md").read_text("utf-8"))
    for tree in ("staged", "worktree"):
        ask("edited", "check", "--tree", tree, "--json")
    return answers


@dataclass
class Recorded:
    """Every git process the engine started for `requests`, and the answers it gave."""

    made: Rich
    calls: list[Call]
    answers: dict[str, tuple[int, str]]

    @property
    def object_calls(self) -> list[Call]:
        """Each different object command, once."""
        return list({(call.argv, call.input): call for call in self.calls if call.reads_objects}.values())

    def repository(self, call: Call) -> Path:
        """Where `call` reads its objects: the clone, or the Scope's store."""
        named = [call.cwd, *call.env.values(), *call.options]
        inside = any(str(self.made.store) in str(name) for name in named)
        return self.made.store if inside else self.made.repo


def recorded(world: World) -> Recorded:
    """`requests` of an engine whose every git process is logged. The objects a process was lent in a directory of
    their own are copied when it starts, since the engine deletes them, and the call reads the copy when it is run
    again."""
    made = rich(world)
    world.tessr(made.repo, "system", "engine", "stop")
    shutil.rmtree(made.repo / ".git/tessera/index")
    gitlog = GitLog(world.root)
    kept = world.root / "lent"
    kept.mkdir()
    env = {**gitlog.env, "TESSR_TEST_LENT": str(kept)}
    answers = requests(made, env)
    pid = engine_pid(made.repo)
    world.tessr(made.repo, "system", "engine", "stop")
    calls = []
    for call in gitlog.calls(pid):
        given = {name: _lent(value, kept) for name, value in call["env"].items()}
        # another process may have the number of a `cat-file` that has ended, as on Windows: its input is no part of it
        asked = gitlog.asked(call["pid"]) if is_batch(call) else []
        calls.append(Call(tuple(call["argv"]), call["cwd"], given, b"".join(asked)))
    return Recorded(made, calls, answers)


def _lent(value: str, kept: Path) -> str:
    """`value` with each object directory that was copied named by its copy."""
    return os.pathsep.join(str(copy) if (copy := kept / "".join(char if char.isalnum() else "_" for char in entry)).is_dir() else entry
                           for entry in value.split(os.pathsep))
