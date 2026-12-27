"""Who runs a line that `tessr` prints and thinks of nothing: the acts that end on a commit, the files
that stand beside them and that no line names, and the shell that runs the line from the folder where its reader stands.

`TOKEN` is written in every file that no act wrote, and in each edit that its author has not finished."""

from __future__ import annotations

import os
import re
import shlex
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from support.check import shim
from support.drafted import cache, drafted_fixture
from support.paste import judge
from support.restore import land
from support.view import ok
from support.world import SPEC_FORM, run_bounded, write_lf

TOKEN = "hunter2-91c4d7"
STANDS = "pwd -W" if os.name == "nt" else "pwd -P"
"""The command by which a shell says where it stands, in the system's own form: Git for Windows' `pwd -P` says `/c/Users`."""
CONFIG = ".tessera/registries.toml"
MOVES = ".tessera/moves"
ATTRIBUTES = ".tessera/.gitattributes"
UNTRACKED = (".env", "docs/.env", "dump.sql", "docs/loose.txt")
STAGED = "keys.txt"
EDITED = "docs/half.md"
PARTLY = "partly.txt"
COMMITTED = {EDITED: "# Half\n\nA landed page.\n", PARTLY: "one\n"}


@dataclass(frozen=True)
class Act:
    """A command that writes files and ends on the line that commits them: `prepare`, the clone it runs in; `argv`, its
    words, read once every file stands; `files`, every path its commit changes; `line`, what a reader at the top reads
    where nothing else is staged."""

    prepare: Callable
    argv: Callable[[Scene], tuple[str, ...]]
    files: tuple[str, ...]
    line: str
    """`<sha>` stands for a commit's first twelve digits, `<draft>` for the clone's part of a provisional id."""

    def reads(self, line: str) -> bool:
        """Whether `line` is this act's, at the top."""
        pattern = re.escape(self.line).replace("<sha>", "[0-9a-f]{12}").replace("<draft>", "[0-9a-f]+")
        return re.fullmatch(pattern, line) is not None


def _typed(*words: str) -> Callable:
    return lambda at: words


def _merged_lines(world) -> Path:
    _, a = drafted_fixture(world)
    world.git(a, "checkout", "-q", "-b", "endings")
    ok(world.tessr(a, "retire", "DEC-3", "--force"), "retire")
    world.commit_all(a, "endings")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--no-edit", "endings")
    world.git(a, "push", "-q", "origin", "main")
    return a


def _drafted(world) -> Path:
    _, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "New"), "a drafted mint")
    world.commit_all(a, "a drafted decision")
    world.git(a, "push", "-q", "origin", "cache")
    return a


def _validated(at: Scene) -> tuple[str, ...]:
    plan = ok(at.world.tessr(at.repo, "draft", "stop", "--plan", "--json"), "draft stop --plan").json()
    return "draft", "stop", "--digest", plan["sync"]["digest"]


def _without_attributes(world) -> Path:
    _, a = drafted_fixture(world)
    world.git(a, "rm", "-q", "--ignore-unmatch", ".gitattributes")
    write_lf(a / "docs/after.md", "# After\n")
    land(world, a, "the attributes, deleted")
    return a


def _horizon(at: Scene) -> tuple[str, ...]:
    return "setup", "horizon", at.world.git(at.repo, "rev-parse", "origin/main")


def _clear(at: Scene) -> tuple[str, ...]:
    plan = at.world.tessr(at.repo, "setup", "clear", "--plan", "--json").json()
    return "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]


def with_agents(world) -> Path:
    """The clone, its agent files landed and no `[mcp]` table beside them."""
    _, a = drafted_fixture(world)
    ok(world.tessr(a, "setup", "agents"), "setup agents")
    land(world, a, "Set up Tessera for agents")
    return a


SPEC = f"docs/specs/SPEC-{1}.md"


def _numbered_document(world) -> Path:
    _, a = drafted_fixture(world)
    (a / "docs/specs").mkdir()
    write_lf(a / SPEC, "# Wire format\n")
    return a


def _declare(at: Scene) -> tuple[str, ...]:
    return "setup", "declare", Path(os.path.relpath(at.repo / "docs/specs", at.at)).as_posix(), "--prefix", "SPEC"


PLUGIN = ".claude/plugins/tessera"
AGENT_FILES = ("AGENTS.md", "CLAUDE.md", "llms.txt", ".claude/skills/tessera/SKILL.md",
               ".claude/skills/tessera-map/SKILL.md", f"{PLUGIN}/.claude-plugin/plugin.json",
               f"{PLUGIN}/skills/tessera-lookup/SKILL.md", f"{PLUGIN}/hooks/hooks.json",
               ".claude/plugins/.claude-plugin/marketplace.json")
NAMING = ("AGENTS.md", "llms.txt", ".claude/skills/tessera/SKILL.md")
"""The agent files that name where a Registry's documents are."""
MOVED = tuple(f"docs/{folder}/DEC-{number}.md" for folder in ("decisions", "moved") for number in range(1, 6))
_THE_MOVE = " ".join((*MOVED[5:], CONFIG, *MOVED[:5]))
"""What a line names of a move that is staged: the new names, the configuration, the old names."""
PUSH = " && git push origin main"

ACTS = {
    "sync": Act(_merged_lines, _typed("sync"), (MOVES,),
                f'git add {MOVES} && git commit -m "Record what tessr sync wrote" -- {MOVES}{PUSH}'),
    "draft-start": Act(lambda world: cache(world, start=False)[1], _typed("draft", "start"), (ATTRIBUTES, MOVES),
                       f'git add {MOVES} {ATTRIBUTES} && git commit -m "Draft every act" -- {MOVES} {ATTRIBUTES}'),
    "draft-stop": Act(_drafted, _validated, (MOVES, "docs/decisions/DEC-6.md", "docs/decisions/DEC-draft-<draft>-1.md"), "?"),
    "restore": Act(lambda world: cache(world)[1], _typed("ledger", "restore", "DEC-2"), (MOVES,),
                   f'git add {MOVES} && git commit -m "Restore DEC-2"'
                   f' -- {MOVES}; land that commit on main (merge or pull request)'),
    "converge": Act(_without_attributes, _typed("setup", "converge"), (".gitattributes",),
                    f'git add .gitattributes && git commit -m "Merge registry rows by union" -- .gitattributes{PUSH}'),
    "horizon": Act(lambda world: drafted_fixture(world)[1], _horizon, (CONFIG,),
                   f'git add {CONFIG} && git commit -m "Move the horizon to <sha>" -- {CONFIG}{PUSH}'),
    "clear": Act(lambda world: drafted_fixture(world)[1], _clear, (".gitattributes", CONFIG),
                 f'git commit -m "Clear Tessera" -- {CONFIG} .gitattributes{PUSH} && tessr setup clear --plan'),
    "declare": Act(_numbered_document, _declare, (CONFIG, SPEC),
                   f'git add {CONFIG} {SPEC} && git commit -m "Declare Tessera registries"'
                   f' -- {CONFIG} {SPEC}{PUSH} && tessr setup converge '
                   "&& tessr adopt docs/specs --plan"),
    "agents": Act(lambda world: drafted_fixture(world)[1], _typed("setup", "agents"), (*AGENT_FILES, CONFIG),
                  f'git add {" ".join((*AGENT_FILES, CONFIG))} && git commit -m "Set up Tessera for agents"'
                  f' -- {" ".join((*AGENT_FILES, CONFIG))}{PUSH}'),
    "move": Act(lambda world: drafted_fixture(world)[1],
                _typed("registry", "move", "decisions", "--path", "docs/moved"), (CONFIG, *MOVED),
                f'git commit -m "Move decisions to docs/moved" -- {_THE_MOVE}{PUSH}'),
    "move-with-agents": Act(with_agents, _typed("registry", "move", "decisions", "--path", "docs/moved"),
                            (CONFIG, *MOVED, *NAMING),
                            f'tessr setup agents && git add {" ".join(NAMING)} && git commit -m '
                            f'"Move decisions to docs/moved" -- {" ".join(NAMING)} {_THE_MOVE}{PUSH}'),
}


class Scene:
    """An act's clone with the strangers in it, and its reader in the folder `at` of the working tree `repo`."""

    def __init__(self, world, tmp_path: Path, repo: Path, at: str = "", strangers: bool = True):
        self.world, self.tmp_path, self.repo = world, tmp_path, repo
        self.env = {**world.env, **shim(tmp_path)}
        self.told: list[str] = []
        self.kept: tuple[str, ...] = ()
        ok(world.tessr(repo, "setup", "hooks"), "setup hooks")
        for path, text in COMMITTED.items():
            write_lf(repo / path, text)
        world.git(repo, "add", "--", *COMMITTED)
        world.git(repo, "commit", "-q", "-m", "two landed pages")
        self.branch = world.git(repo, "branch", "--show-current")
        world.git(repo, "push", "-q", "origin", self.branch)
        self.base = world.git(repo, "rev-parse", "HEAD")
        self.at = repo / at
        if strangers:
            self._place()

    def _place(self) -> None:
        for path in (*UNTRACKED, STAGED):
            write_lf(self.repo / path, f"mine\n{TOKEN}\n")
        write_lf(self.repo / PARTLY, f"one\ntwo {TOKEN}\n")
        self.world.git(self.repo, "add", "--", STAGED, PARTLY)
        write_lf(self.repo / PARTLY, f"one\ntwo {TOKEN}\nthree {TOKEN}\n")
        write_lf(self.repo / EDITED, COMMITTED[EDITED] + f"\nUnfinished {TOKEN}\n")
        self.kept = (*UNTRACKED, STAGED, EDITED, PARTLY)

    def tessr(self, *argv: str):
        done = self.world.tessr(self.at, *argv, env=shim(self.tmp_path))
        self.told.append(f"$ tessr {' '.join(argv)}\nexit {done.code}\n{done.out}{done.err}")
        return done

    def state(self) -> tuple[dict[str, bytes], str, str]:
        """What each stranger holds, what the index holds of it, and what git says of it."""
        if not self.kept:
            return {}, "", ""
        said = [run_bounded(["git", *words, "--", *self.kept], cwd=self.repo, env=self.world.env, capture_output=True,
                            encoding="utf-8", check=True).stdout
                for words in (("ls-files", "-s"), ("status", "--porcelain=v1", "--untracked-files=all"))]
        return {path: (self.repo / path).read_bytes() for path in self.kept}, said[0], said[1]

    def run(self, line: str):
        """`line`, whole, by a shell that stands where the reader does; he then stands where the line left him."""
        stood = self.tmp_path / "stood"
        ran = run_bounded(["sh", "-c", f'{line}\nended=$?\n{STANDS} > "$STOOD"\nexit $ended'], cwd=self.at,
                          env={**self.env, "STOOD": str(stood)}, capture_output=True, encoding="utf-8")
        self.told.append(f"{self.at}$ {line}\nexit {ran.returncode}\n{ran.stdout}{ran.stderr}")
        if stood.exists():
            self.at = Path(stood.read_text("utf-8").removesuffix("\n"))
        return ran

    def commits(self, since: str | None = None) -> list[list[str]]:
        """The paths of each commit made since `since`, the scene's own start by default, oldest first."""
        world, repo = self.world, self.repo
        return [sorted(filter(None, run_bounded(["git", "show", "-m", "--first-parent", "--no-renames", "--format=",
                                                 "--name-only", "-z", commit], cwd=repo, env=world.env,
                                                capture_output=True, encoding="utf-8", check=True).stdout.split("\0")))
                for commit in world.git(repo, "rev-list", "--first-parent", "--reverse",
                                        f"{since or self.base}..HEAD").split()]

    def nothing_leaked(self) -> None:
        """No commit of the clone, and no object of the remote, holds a byte of a stranger."""
        world, held = self.world, Path(self.world.git(self.repo, "remote", "get-url", "origin"))
        assert world.git(self.repo, "log", "--all", "--format=%H", f"-S{TOKEN}") == "", self.story()
        objects = run_bounded(["git", "cat-file", "--batch-all-objects", "--batch"], cwd=held, env=world.env,
                              capture_output=True, check=True).stdout
        assert TOKEN.encode() not in objects, "the remote holds what no line named\n" + self.story()

    def story(self) -> str:
        return "\n".join(self.told)


DOCUMENT, SECOND_DOCUMENT, CITING = f"docs/decisions/DEC-{1}.md", f"docs/decisions/DEC-{3}.md", "README.md"
SECTIONS = "# DEC-{} — Decision\n\n## 1 Context\n\nWhy we ask.\n\n## 2 Choice\n\nWhat we chose, and since when.\n"


def renumbered(world, tmp_path, where: str = "", strangers: bool = False, branch: str = "main") -> Scene:
    """`README.md` cites a section of two decisions; no commit holds the edit that gives each its new number."""
    _, repo = drafted_fixture(world)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace(
        "[global]\n", SPEC_FORM.replace("registries.spec", "registries.decisions").lstrip("\n") + "\n[global]\n", 1))
    write_lf(repo / DOCUMENT, SECTIONS.format(1))
    write_lf(repo / SECOND_DOCUMENT, SECTIONS.format(3))
    write_lf(repo / CITING, "# Acme\n\nWe follow DEC-1.2 and DEC-3.2.\n")
    land(world, repo, "a page that cites two sections")
    if branch != "main":
        world.git(repo, "switch", "-q", "-c", branch)
    return Scene(world, tmp_path, repo, where, strangers)


def renumber(at: Scene, path: str) -> None:
    text = (at.repo / path).read_text("utf-8")
    write_lf(at.repo / path, text.replace("## 2 Choice", "## 3 Choice"))


def tree(at: Scene) -> dict[str, bytes]:
    """Every file of the working tree but `.git`'s, and every hook."""
    return {path.relative_to(at.repo).as_posix(): path.read_bytes() for path in sorted(at.repo.rglob("*")) if path.is_file()
            and (".git" not in path.relative_to(at.repo).parts or path.parent == at.repo / ".git/hooks")}


def index(at: Scene) -> tuple[str, str]:
    git = at.world.git
    return git(at.repo, "ls-files", "-s"), git(at.repo, "status", "--porcelain", "--untracked-files=all")


def printed(done) -> str:
    """The last `next:` line of an answer."""
    lines = [text.strip() for text in done.out.splitlines() if text.strip().startswith("next: ")]
    assert lines, f"no next: line in\n{done.out}{done.err}"
    return lines[-1].removeprefix("next: ")


def stated(done) -> str:
    """The `next` of a `--json` answer: a line, the last of several, or that of the sync that a validation runs."""
    answer = done.json()
    line = answer["next"] if "next" in answer else answer["sync"]["next"]
    assert line, done.out
    return line[-1] if isinstance(line, list) else line


DRAFT = re.compile(r"DEC-draft-[0-9a-f]+-1")


MISTAKE = "if this clear was a mistake: "
SECOND_MISTAKE = "if this clear was a mistake, on an up-to-date main with nothing uncommitted: "
CLEAR_UNDO = re.compile(r"git update-index -q --refresh && git diff-tree -p --binary --no-ext-diff ([0-9a-f]{40}) ([0-9a-f]{40}) "
                        r"-- (.+) \| git apply --index --whitespace=nowarn( && tessr setup hooks)?")


def clear_undo(world, repo: Path, command: str, hooks: bool) -> list[str]:
    """The files that `command`, the undo of a clear's first run as printed at the top and before its commit, names in
    order: it patches the index that the clear left back to `HEAD`'s commit, and writes the hooks again with `hooks`."""
    read = CLEAR_UNDO.fullmatch(command)
    assert read and bool(read[4]) == hooks, command
    assert (read[1], read[2]) == (world.git(repo, "write-tree"), world.git(repo, "rev-parse", "HEAD")), command
    return sorted(shlex.split(read[3]))


def plain(paths) -> list[str]:
    """`paths` in order, the clone's part of a provisional id left out."""
    return sorted(DRAFT.sub("DEC-draft-<draft>-1", path) for path in paths)


def commands(line: str) -> list[str]:
    """The command line of each clause of `line`, the `cd` that opens it included."""
    module, found = judge(), []
    words = tuple(f"{word} " for word in {*module.COMMAND_WORDS, "cd"})
    for clause in module.clauses(line):
        plain = module.unquoted(clause)
        tail = clause[plain.rindex(": ") + 2:] if ": " in plain else ""
        if clause.startswith(words) or tail.startswith(words):
            found.append(clause if clause.startswith(words) else tail)
    return found
