"""No input is read without being proved (AC-601, *The trace*): each file or folder that the engine, or a
git it starts, opens or looks for while it builds the three reads is looked at again by the proof, at the next
question. `strace` sees both, git's own reads included, so an input that neither a test nor a record names is found.

A path that the proof does not look at again is one of `NO_INPUT`, with the reason why it cannot change an answer.
Looking is not proving: that each input's change is in the next answer is `test_service_kept_state`'s subject."""

from __future__ import annotations

import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

import pytest

from support.kept import DEC_3, UNTRACKED_DEC_3, kept_clone
from support.scopes import names_fixture, spelled
from support.view import ok
from support.world import run_bounded

pytestmark = [
    pytest.mark.skipif(sys.platform != "linux", reason="the trace is Linux's strace"),
    pytest.mark.skipif(shutil.which("strace") is None, reason="strace is not installed")]

NO_INPUT = {
    r"{git}/objects(?!/info/alternates$).*": "an object is named by its content, and which one is read by a ref or the "
                                             "index",
    r"{git}/tessera/index(/.*)?": "the Derived index is a cache: what it holds is keyed by the content it came from",
    r"{git}/tessera/scopes/[^/]+\.git/objects(?!/info/alternates$).*": "the objects of a Scope's store",
    r"{git}/(tessera/scopes/[^/]+\.git/)?([0-9a-f]{40}|[0-9a-f]{64})": "a whole object id: git looks for a ref of that "
                                                                       "name to warn of it, and reads the object",
    r"{git}/tessera/\.high-water\.json\..*\.tmp": "what the engine writes before it renames it into place",
}
"""The paths under the clone or the user's home that building an answer looks at and proving one need not, as patterns
over the git directory, each with its reason."""

SERVED = """
import json, os, sys
from pathlib import Path
from support.kept import Engines

def mark(name):
    try:
        os.stat("/marked/" + name)
    except OSError:
        pass

questions = json.loads(sys.argv[2])
engines = Engines()
engine = engines.start(Path(sys.argv[1]))
for name in ("built", "proved"):
    mark(name)
    for question in questions:
        engine.ask(question)
mark("over")
print(json.dumps(engine.proof()))
engines.stop()
"""
"""Asks the questions twice: the first round builds the state, the second proves it."""

CALL = re.compile(r"(?P<pid>\d+) +(?P<call>\w+)\((?P<rest>.*)")
AT = re.compile(r"(?:AT_FDCWD|\d+)<(?P<folder>[^>]*)>")
QUOTED = re.compile(r'"(?P<path>(?:[^"\\]|\\.)*)"')


class Trace:
    """The paths looked at in each round, and the git commands started."""

    def __init__(self, text: str, clone: Path):
        self.seen: dict[str, set[str]] = {}
        self.listed: dict[str, set[str]] = {}
        self.commands: dict[str, list[str]] = {}
        current = "started"
        stands: dict[str, str] = {}
        for line in text.splitlines():
            found = CALL.match(line)
            if not found:
                continue
            rest = found["rest"]
            marked = re.search(r'"/marked/(\w+)"', rest)
            if marked:
                current = marked[1]
                continue
            folder = AT.match(rest)
            if found["call"] == "getdents64":
                if folder:
                    self.listed.setdefault(current, set()).add(folder["folder"])
                continue
            quoted = QUOTED.search(rest)
            if not quoted:
                continue
            if found["call"] == "execve":
                self.commands.setdefault(current, []).append(rest)
            above = folder["folder"] if folder else stands.get(found["pid"], str(clone))
            path = posixpath.normpath(posixpath.join(above, quoted["path"]))
            if found["call"] == "chdir":
                stands[found["pid"]] = path
            self.seen.setdefault(current, set()).add(path)

    def proves(self, path: str) -> bool:
        """Whether the second round looked at `path`: at it, or, where nothing is there, at the names of the nearest
        folder above it that exists."""
        if path in self.seen["proved"] | self.listed["proved"]:
            return True
        if Path(path).exists() or Path(path).is_symlink():
            return False
        above = Path(path).parent
        while not above.exists():
            above = above.parent
        return str(above) in self.listed["proved"]


def asked(path: str, **body) -> tuple:
    return path, {"tree": "worktree", **body}, None


def plain(world) -> tuple[Path, list]:
    clone = kept_clone(world)
    clone.fetch_ledgers()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    return clone.path, [asked("/v1/find", words=["beacon"]), asked("/v1/brief", term="DEC-1"),
                        asked("/v1/hint", text="DEC-1, DEC-3 and the Lantern"), asked("/v1/brief", term="DEC-99")]


def names_unbound(world) -> tuple[Path, list]:
    path, questions = plain(world)
    world.git(path, "update-ref", "-d", "refs/tessera/fetched/origin/global")
    return path, questions


def scoped(world) -> tuple[Path, list]:
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    return scopes.priv, [asked("/v1/find", words=["engine"]), asked("/v1/hint", text=spelled("pub::@-1, @-1, State")),
                         *(asked("/v1/brief", term=spelled(term)) for term in ("@-1", "pub::@-1", "pub::Ledger"))]


@pytest.mark.parametrize("built", [plain, names_unbound, scoped])
def test_the_proof_looks_at_every_input_that_building_an_answer_read(world, built):
    clone, questions = built(world)
    world.stop_all()
    log = world.root / "trace"
    ran = run_bounded(["strace", "-f", "-y", "-s", "4096", "-e", "trace=%file,getdents64", "-o", str(log),
                       sys.executable, "-c", SERVED, str(clone), json.dumps(questions)],
                      env=world.env | {"PYTHONPATH": str(Path(__file__).parents[1])}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, ran.stderr
    trace = Trace(log.read_text("utf-8", "replace"), clone)
    assert json.loads(ran.stdout.splitlines()[-1])["proof"] == "digest", ran.stdout
    git = clone / ".git"
    assert f"{git}/index" in trace.seen["built"] and f"{clone}/.tessera/registries.toml" in trace.seen["built"], \
        "the trace does not see what building reads"
    assert not [line for line in trace.commands["proved"] if '"cat-file"' in line], "the second round built again"
    no_input = [re.compile(pattern.replace("{git}", re.escape(str(git)))) for pattern in NO_INPUT]
    unproved = sorted(path for path in trace.seen["built"] | trace.listed["built"]
                      if path.startswith((str(clone), str(world.root / "home"))) and not trace.proves(path)
                      and not any(pattern.fullmatch(path) for pattern in no_input))
    assert unproved == [], "read to build an answer, and not looked at to prove it"
