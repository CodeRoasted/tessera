"""The fixture of the first question's three criteria (AC-draft-41622a-1, AC-draft-41622a-2, AC-draft-48d3fb-1),
AC-560's with the MCP door admitting Claude Code: a bare remote whose Ledger grants `DOC-1`, its copy `mirror` with no
Ledger, clones that never fetched, and the questions of one door, whose waits are read on the engine's steered clock
(`support.steered`)."""

from __future__ import annotations

import json
import queue
import shutil
import subprocess
import sys
from pathlib import Path

from support.hint import unhurried_hint
from support.mcp import Mcp
from support.steered import FETCH, Remote, Steered, until
from support.world import World, command_shim, git_shell, path_first
from tessr.config.config import SCHEMA_VERSION

DOC, LOG = "refs/tessera/alloc/doc", "refs/tessera/alloc/log"
VIEW = "refs/tessera/fetched/origin/"
ADMITTED = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "fetched"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[mcp]
clients = ["claude-code"]
max_calls_per_minute = 6000
"""
BESIDE = ADMITTED + """
[registries.log]
prefix = "LOG"
title = "Logs"
counter_start = 1

[registries.log.storage]
kind = "directory"
path = "docs/log"
"""
NOTES = {"docs/doc/DOC-1.md": "# DOC-1 — Notes\n\nA note.\n"}
LOGS = {"docs/log/LOG-1.md": "# LOG-1 — First log\n\nA log.\n"}
BRIEF = {"address": "DOC-1"}
READS = [("resolve", BRIEF), ("cites", BRIEF), ("citers", BRIEF), ("check", {}), ("list", {"registry": "doc"}),
         ("find", {"registry": "doc", "title": "Notes"})]
"""The door's other tools that read the Ledgers, `hint` apart, each with a question the fixture answers."""
GOING_ON = "ask again: the fetch goes on"
CHECK_NETWORK = "check the network, then ask again; if origin is only slow: tessr system fetch, which waits longer"
FORKED = ("if nobody has numbered this repository yet, its owner starts the first ledger at a terminal; if its numbers "
          "are taken on another remote: git remote rename origin fork && git remote add origin <the URL of the "
          "repository you forked> && git fetch origin && git remote set-head origin --auto; then ask again")
RUNNING = "; another is running"
REPLY_SECONDS = 30.0
"""How long a question that waits for nothing may take on the machine's clock: a bound on a defect."""


def seeded(world: World, registries: str = ADMITTED, files: dict[str, str] | None = None, remote: str = "origin") -> Path:
    """The bare remote whose main branch holds `registries`, its allocator naming `remote`, and `files`, each entry's
    number granted on its Ledger by a first clone's convergence. The one place where these tests start a Ledger."""
    files = NOTES if files is None else files

    def build(builder: World, name: str) -> Path:
        bare = builder.seeded_remote(registries, files, remote=remote)
        first = builder.clone(bare, "first")
        if remote != "origin":
            builder.git(first, "remote", "rename", "origin", remote)
        converged = builder.tessr(first, "setup", "converge", "--json")
        assert converged.code == 0, converged.out + converged.err
        assert builder.remote_refs(bare), "the remote holds no ledger"
        assert bare.name == name
        return bare

    return world.from_template("remote.git", f"first-question-{len(registries)}-{len(files)}-{remote}", build)


def mirrored(world: World, remote: Path) -> Path:
    """`mirror`: `remote`'s commits, and no Ledger."""
    mirror = world.root / "mirror.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(mirror))
    for ref in world.remote_refs(mirror):
        world.git(mirror, "update-ref", "-d", ref)
    return mirror


def cloned(world: World, remote: Path, name: str = "widget", origin: str = "origin", idle: float = 1e6
           ) -> tuple[Path, Remote, Steered]:
    """A fresh clone of `remote` at `name`, its remote named `origin`, what it reaches that remote through, and its
    engine's clock."""
    clone = world.clone(remote, name)
    if origin != "origin":
        world.git(clone, "remote", "rename", "origin", origin)
    return clone, Remote(world, clone, origin), Steered(world, clone, idle)


def ledger_refs(world: World, clone: Path) -> dict[str, str]:
    """Every ref under `refs/tessera/` the clone holds."""
    return world.remote_refs(clone)


def moved_away(world: World, clone: Path, name: str = "origin") -> str:
    """The clone's remote `name` set to a path that holds no repository; the first line git writes on a fetch of it."""
    world.git(clone, "remote", "set-url", name, str(world.root / "missing.git"))
    proc = subprocess.run(["git", "fetch", "--upload-pack=git-upload-pack", name], cwd=clone,
                          env={**world.env, "LC_ALL": "C"}, capture_output=True, encoding="utf-8", timeout=60)
    assert proc.returncode != 0 and proc.stderr, proc
    return proc.stderr.splitlines()[0].strip()


def in_shell(world: World, clone: Path, command: str) -> subprocess.CompletedProcess:
    """`command` run as a reader pastes it, in the clone."""
    return subprocess.run([git_shell("sh"), "-c", command], cwd=clone, env=world.env, capture_output=True,
                          encoding="utf-8", timeout=120)


def refusal(found: str, then: str, remote: str = "origin") -> str:
    """The refusal of a question in a clone that never fetched its ledgers, whole (AC-draft-41622a-1)."""
    return (f"tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc: this clone has never fetched its ledgers; expected the "
            f"ledgers of {remote}, found {found}.\n  next: {then}")


def failed(reason: str, remote: str = "origin", more: str = "") -> str:
    """The refusal of a question whose last fetch git ended with `reason`."""
    return refusal(f"a fetch that failed: {reason}{more}",
                   f"to see what fails: git ls-remote {remote}; once it answers, ask again", remote)


class Door:
    """One `tessr system mcp` session, its questions asked without waiting for their answers."""

    def __init__(self, world: World, folder: Path, steered: Steered):
        self.steered, self.mcp = steered, Mcp(world, folder)
        self.replies: dict[int, dict] = {}
        self.ids = 100

    def ask(self, tool: str = "brief", arguments: dict | None = None) -> int:
        """A question sent, the engine having read it and turned since: it is answered by now, or waits."""
        read = self.steered.requests()
        self.post(tool, arguments)
        until(lambda: self.steered.requests() > read or self.answered(self.ids), f"{tool} read by the engine")
        self.steered.settle()
        return self.ids

    def post(self, tool: str = "brief", arguments: dict | None = None) -> int:
        """A question written to the door, which sends one at a time to the engine."""
        self.ids += 1
        self.mcp.post(self.ids, "tools/call", {"name": tool, "arguments": BRIEF if arguments is None else arguments})
        return self.ids

    def answered(self, ident: int) -> bool:
        while True:
            try:
                message = self.mcp.incoming.get_nowait()
            except queue.Empty:
                return ident in self.replies
            assert message is not None, f"the door exited: {self.mcp.errors.so_far().decode('utf-8', 'replace')}"
            if "id" in message:
                self.replies[message["id"]] = message

    def answer(self, ident: int) -> tuple[bool, str]:
        """Whether the question was refused, and its text; it waits for nothing more on the engine's clock."""
        until(lambda: self.answered(ident), f"an answer at {self.steered.now:g} s of the engine's clock", REPLY_SECONDS)
        result = self.replies[ident]["result"]
        return result.get("isError") is True, "".join(part["text"] for part in result["content"])

    def refused(self, ident: int | None = None) -> str:
        """The text of the refusal of a question already sent, or of one sent now."""
        wrong, text = self.answer(self.ask() if ident is None else ident)
        assert wrong, f"answered, not refused: {text}"
        return text.rstrip("\n")

    def refused_at_once(self) -> str:
        """The refusal of a question sent now, the git of the fetch it starts held until it is answered: a remote that
        sends at once would otherwise have it wait for that fetch, or not, as the machine goes. That fetch has ended on
        return."""
        ended = len(self.steered.outcomes())
        self.steered.shut(FETCH)
        text = self.refused()
        self.steered.held(FETCH)
        self.steered.open(FETCH)
        self.steered.ended(ended + 1)
        return text

    def served(self, ident: int | None = None) -> dict:
        """The entry a question already sent, or one sent now, is answered with."""
        wrong, text = self.answer(self.ask() if ident is None else ident)
        assert not wrong, f"refused: {text}"
        found = json.loads(text)
        assert found["node"]["address"] == "DOC-1" and found["fetched"] is None, found
        return found

    def waits(self, ident: int) -> None:
        assert not self.answered(ident), f"answered at {self.steered.now:g} s: {self.replies[ident]}"


def first_asked(world: World, clone: Path, remote: Remote, steered: Steered, folder: Path | None = None
                ) -> tuple[Door, int]:
    """A door started at 0 s of the engine's clock, its first question sent then, while the git of the fetch its
    admission asked for is held; git let start at 0.5 s. The question's 20 s thus end before a silent fetch's."""
    steered.shut(FETCH)
    door = Door(world, folder or clone, steered)
    steered.held(FETCH)
    first = door.ask()
    steered.at(0.5)
    steered.open(FETCH)
    remote.reached(1)
    steered.settle()
    return door, first


def fetched(world: World, clone: Path, steered: Steered) -> dict[str, str]:
    """The clone once `tessr system fetch` brought its ledgers and its engine stopped; its refs under `refs/tessera/`."""
    done = world.tessr(clone, "system", "fetch")
    assert done.code == 0, done.out + done.err
    stopped(world, clone)
    refs = ledger_refs(world, clone)
    assert VIEW + "doc" in refs, refs
    return refs


def stopped(world: World, clone: Path) -> None:
    assert world.tessr(clone, "system", "engine", "stop").code == 0


def unseen(world: World, clone: Path) -> None:
    """The clone's view of the remote's ledgers deleted, its High-water marks kept: a clone that saw them."""
    for ref in world.remote_refs(clone, VIEW):
        world.git(clone, "update-ref", "-d", ref)


def told_by_fetch(world: World, clone: Path) -> str:
    """What `tessr system fetch` refuses with in a copy of `clone`, whose engine does not run."""
    copy = clone.with_name(f"{clone.name}-copy")
    shutil.copytree(clone, copy, symlinks=True)
    world.git(copy, "config", "--unset", "remote.origin.uploadpack")
    result = world.tessr(copy, "system", "fetch")
    assert result.code != 0 and result.err, result.out + result.err
    return result.err.rstrip("\n")


def as_found(told: str) -> str:
    """What a hint's `found` and the engine's log hold of the refusal `told`: its code, `: `, the rest of its first line."""
    code, rest = told.splitlines()[0].removeprefix("tessr: error[").split("]: ", 1)
    return f"{code}: {rest}"


def other_history(world: World, remote: Path, ref: str = DOC) -> str:
    """A commit that holds the Ledger of `ref` as it is, its history begun again."""
    message = world.git(remote, "log", "-1", "--format=%B", ref)
    return world.git(remote, "commit-tree", f"{ref}^{{tree}}", "-m", message)


def session_start(world: World, clone: Path) -> dict | None:
    """What the session's hook prints in `clone`, run as Claude Code runs it, None for nothing. Its engine is started
    first, by a hint asked of the command line, which never fetches; the hook's own deadline is lifted."""
    assert world.tessr(clone, "system", "hint", "nothing named").code == 0
    proc = subprocess.run([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code", "--session"],
                          cwd=clone, env={**world.env, **unhurried_hint(world)}, input=b"", capture_output=True,
                          timeout=REPLY_SECONDS)
    assert (proc.returncode, proc.stderr) == (0, b""), proc
    return json.loads(proc.stdout) if proc.stdout else None


def git_that_fails(world: World, line: str) -> None:
    """A `git` first on the world's `PATH` whose `fetch` writes `line` and fails."""
    real = shutil.which("git", path=world.env["PATH"])
    command_shim(world.root / "failing-git", "git", f"""import subprocess, sys
if "fetch" in sys.argv[1:]:
    sys.stderr.write({line!r} + "\\n")
    sys.exit(128)
sys.exit(subprocess.run([{real!r}, *sys.argv[1:]]).returncode)
""")
    world.env["PATH"] = path_first(world.root / "failing-git", world.env["PATH"])

