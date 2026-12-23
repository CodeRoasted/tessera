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

from support.kept import DEC_1, DEC_2, DEC_3, UNTRACKED_DEC_3, Clone, kept_clone
from support.scopes import names_fixture, spelled
from support.view import ok
from support.world import run_bounded, write_lf

pytestmark = [
    pytest.mark.skipif(sys.platform != "linux", reason="the trace is Linux's strace"),
    pytest.mark.skipif(shutil.which("strace") is None, reason="strace is not installed")]

NO_INPUT = {
    r"{git}/objects(?!/info/alternates$).*": "an object is named by its content, and which one is read by a ref or the "
                                             "index",
    r"{git}/tessera/index(/.*)?": "the Derived index is a cache: what it holds is keyed by the content it came from",
    r"{git}/tessera/scopes/[^/]+\.git/objects(?!/info/alternates$).*": "the objects of a Scope's store",
    r"{git}/(tessera/scopes/[^/]+\.git/)?(refs/|refs/tags/|refs/heads/|refs/remotes/)?([0-9a-f]{40}|[0-9a-f]{64}|HEAD)(/HEAD)?(?<!/\.git/HEAD)(?<!pub\.git/HEAD)":
        "a whole object id, or HEAD: git looks for a ref of that name, only to warn that two things have it",
    r"{git}/tessera/scopes/[^/]+\.git/refs/heads/[^/]+": "the branch that a store's HEAD names: git follows HEAD in every "
                                                        "log, and no read asks a store for it",
    r"{git}/tessera/view(/.*)?": "the engine's own object view (ADR-29.2.5): what it copies there of the clone is read in the "
                                 "clone, and its name is the digest of the copy",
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
for name in ("built", "settled", "proved"):
    mark(name)
    for question in questions:
        engine.ask(question)
    engine.settle()
mark("over")
print(json.dumps(engine.proof()))
engines.stop()
"""
"""Asks the questions in rounds: the first builds the state, the second is answered with the High-water marks that the
first moved, and the third proves the state alone."""

ITS_OWN = {"git": "git, and what git starts of itself", Path(sys.executable).name: "the engine, and its own workers, which "
           "scan the documents of an empty Derived index", "sh": "how git starts a program that the configuration names"}
"""The programs that every clone's three reads may start, each with its reason."""

CALL = re.compile(r"(?P<pid>\d+) +(?P<call>\w+)\((?P<rest>.*)")
AT = re.compile(r"(?:AT_FDCWD|\d+)<(?P<folder>[^>]*)>")
QUOTED = re.compile(r'"(?P<path>(?:[^"\\]|\\.)*)"')


class Trace:
    """The paths looked at in each round, and the programs started."""

    def __init__(self, text: str, clone: Path):
        self.seen: dict[str, set[str]] = {}
        self.listed: dict[str, set[str]] = {}
        self.commands: dict[str, list[str]] = {}
        self.programs: dict[str, set[str]] = {}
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
                if not rest.endswith("(No such file or directory)"):
                    self.programs.setdefault(current, set()).add(Path(quoted["path"]).name)
            above = folder["folder"] if folder else stands.get(found["pid"], str(clone))
            path = posixpath.normpath(posixpath.join(above, quoted["path"]))
            if found["call"] == "chdir":
                stands[found["pid"]] = path
            self.seen.setdefault(current, set()).add(path)

    def proves(self, path: str) -> bool:
        """Whether the last round looked at `path`: at it, or, where nothing is there, at the names of the nearest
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


PROGRAMS = {
    "filter": 'while IFS= read -r line; do printf "%s\\n" "$line"; done; echo Filtered.',
    "monitor": "printf 'token\\0/\\0'",
    "signer": "while read -r line; do :; done; echo '[GNUPG:] SIG_CREATED ' >&2; echo '-----BEGIN PGP SIGNATURE-----'; "
              "echo; echo '-----END PGP SIGNATURE-----'"}
"""What each program of `with_programs` runs, the shell's own words alone, so that it starts no other."""


def with_programs(world) -> tuple[Path, list]:
    """The configuration names a clean filter, for a changed document, an untracked one and one unchanged; a file
    system monitor; and a program that `git log` would run to check the signature of a commit: an entry was removed, so
    that its brief reads the history."""
    path, questions = plain(world)
    clone = Clone(world, path)
    named = {}
    for name, text in PROGRAMS.items():
        named[name] = world.root / name
        write_lf(named[name], f"#!/bin/sh\n{text}\n")
        named[name].chmod(0o755)
    clone.git("config", "gpg.program", str(named["signer"]))
    clone.edit(DEC_2, "\n\n", "\n\nSigned.\n\n")
    clone.git("commit", "-q", "--no-verify", "-a", "-S", "-m", "signed")
    clone.git("rm", "-q", DEC_2)
    clone.git("commit", "-q", "--no-verify", "-S", "-m", "removed")
    clone.git("update-ref", "refs/remotes/origin/main", "HEAD")
    clone.git("config", "log.showSignature", "true")
    clone.git("config", "filter.spell.clean", str(named["filter"]))
    clone.write(".git/info/attributes", "docs/dec/*.md filter=spell\n")
    clone.edit(DEC_1, "alpha", "omega")
    clone.git("config", "core.fsmonitor", str(named["monitor"]))
    return path, [*questions, asked("/v1/brief", term="DEC-2")]


def scoped(world) -> tuple[Path, list]:
    scopes = names_fixture(world)
    ok(world.tessr(scopes.priv, "system", "fetch"), "fetch")
    return scopes.priv, [asked("/v1/find", words=["engine"]), asked("/v1/hint", text=spelled("pub::@-1, @-1, State")),
                         *(asked("/v1/brief", term=spelled(term)) for term in ("@-1", "pub::@-1", "pub::Ledger"))]


@pytest.mark.parametrize("built, named", [(plain, set()), (names_unbound, set()), (scoped, set()),
                                          (with_programs, {"filter", "monitor"})],
                         ids=["plain", "names unbound", "scoped", "with programs"])
def test_the_proof_looks_at_every_input_that_building_an_answer_read(world, built, named):
    # refs: AC-601
    """`named` are the programs of the clone's configuration that git runs for these reads: the proof has git run each
    of them again, and nothing starts another."""
    clone, questions = built(world)
    world.stop_all()
    log = world.root / "trace"
    ran = run_bounded(["strace", "-f", "-y", "-s", "4096", "-e", "trace=%file,getdents64", "-o", str(log),
                       sys.executable, "-c", SERVED, str(clone), json.dumps(questions)],
                      env=world.env | {"PYTHONPATH": str(Path(__file__).parents[1])}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, ran.stderr
    trace = Trace(log.read_text("utf-8", "replace"), clone)
    assert json.loads(ran.stdout.splitlines()[-1])["proof"] == "reread", ran.stdout
    git = clone / ".git"
    assert f"{git}/index" in trace.seen["built"] and f"{clone}/.tessera/registries.toml" in trace.seen["built"], \
        "the trace does not see what building reads"
    assert not [line for line in trace.commands["proved"]
                if '"cat-file"' in line and '"--batch-check"' not in line], "the last round built again"
    no_input = [re.compile(pattern.replace("{git}", re.escape(str(git)))) for pattern in NO_INPUT]
    unproved = sorted(path for path in trace.seen["built"] | trace.listed["built"]
                      if path.startswith((str(clone), str(world.root / "home"))) and not trace.proves(path)
                      and not any(pattern.fullmatch(path) for pattern in no_input))
    assert unproved == [], "read to build an answer, and not looked at to prove it"
    ran = {current: programs - ITS_OWN.keys() for current, programs in trace.programs.items()}
    if built is with_programs:
        assert any('"log"' in line for line in trace.commands["built"]), "no `git log` ran, so none could run the signer"
    assert ran["built"] | ran.get("settled", set()) == named, "a program that no reason lists, or one no longer run"
    assert ran["proved"] == named, "the proof had git run other programs than the building"
