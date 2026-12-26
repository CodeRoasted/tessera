"""What an engine remembers of a command serves its environment alone, asked from outside (ADR-3.2.2): every read of the
endpoint table is asked in an environment whose git lies, then in another. No list here says what the engine remembers.

The lying git is first on one caller's `PATH`. For the engine it runs each command that reads an object by its id as it
is, since what git says of an object may be shared, and every other command in another clone of the same remote, whose
files, branch and settings differ; or it fails that command. For the command's own process it is the real git. So whatever
of the first caller's an engine gives the second shows as that other clone's files, or as a failure."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.environment import (base, engine_pid, environment_repo, ignoring, real_git, run, script, sent, started,
                                 stopped)
from support.view import ok
from support.world import WAIT_SECONDS, path_first, run_bounded, within, write_lf
from tessr.foundation.wire import ENDPOINTS, READ

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the lying git is a POSIX shell script")
TEXT = "# DEC-1 — First\n\nBefore DEC-2, and DEC-999.\n"
BODIES: dict[tuple[str, str], dict | None] = {
    ("GET", "/v1/status"): None,
    ("GET", "/v1/kinds"): None,
    ("POST", "/v1/list"): {"registry": "dec", "tree": "worktree"},
    ("POST", "/v1/find"): {"registry": "dec", "words": ["zebra"], "tree": "worktree"},
    ("POST", "/v1/registry"): {"registry": "dec", "tree": "worktree"},
    ("POST", "/v1/validate"): {"source": "worktree"},
    ("POST", "/v1/resolve"): {"address": "DEC-2", "tree": "worktree"},
    ("POST", "/v1/cites"): {"address": "DEC-1"},
    ("POST", "/v1/citers"): {"address": "DEC-1"},
    ("POST", "/v1/brief"): {"term": "DEC-2", "tree": "worktree"},
    ("POST", "/v1/check"): {"tree": "worktree", "changed": False, "fetched": False, "first": True},
    ("POST", "/v1/rewritten"): {"was": ["HEAD"], "rewrite": "rebase"},
    ("POST", "/v1/graph"): {"tree": "worktree"},
    ("POST", "/v1/hint"): {"text": "what does DEC-2 say of the zebra?", "tree": "worktree"},
    ("POST", "/v1/session"): {},
    ("POST", "/v1/locate"): {"path": "docs/dec/DEC-1.md", "line": 3, "character": 9, "tree": "worktree"},
    ("POST", "/v1/complete"): {"path": "docs/dec/DEC-1.md", "text": "See DEC-", "line": 1, "character": 8},
    ("POST", "/v1/citations"): {"path": "docs/dec/DEC-1.md", "text": TEXT, "tree": "worktree"},
    ("POST", "/v1/text-links"): {"text": "see DEC-2 and DEC-1", "tree": "worktree", "units": "utf-16"},
    ("POST", "/v1/rename"): {"path": "docs/dec/DEC-1.md", "line": 1, "character": 3, "name": "Else"},
    ("GET", "/v1/door"): None,
    ("POST", "/v1/door/admit"): {"door": "mcp", "client": "claude-code"},
    ("POST", "/v1/kb/import"): {"path": "none.zip"},
    ("POST", "/v1/rewritten"): {"was": ["HEAD~1"], "rewrite": "rebase"},
}
"""A body for each read of the endpoint table."""
OF_THE_ENGINE = {("GET", "/v1/engine")}
"""The read whose answer speaks of the engine, and is no command's."""
ASKS = """import json, sys
from pathlib import Path
from tessr.doors.client import Client
from tessr.foundation.errors import TesseraError
client = Client(Path.cwd())
out = []
for method, path, body in json.load(sys.stdin):
    try:
        out.append(client.request(method, path, body))
    except TesseraError as error:
        out.append(["refused", repr(error), repr(getattr(error, "diagnostics", None))])
print(json.dumps(out, sort_keys=True))
"""
OBJECT_COMMANDS = "blame|cat-file|diff-tree|log|ls-tree|merge-base|rev-list|show"


def answers(clone: Path, environment: dict[str, str]) -> dict[tuple[str, str], object]:
    """Each read of `BODIES` asked in `environment`, one after the other, by one process."""
    rows = [(method, path, body) for (method, path), body in BODIES.items()]
    done = run_bounded([sys.executable, "-c", ASKS], cwd=clone, env=environment, capture_output=True,
                       input=json.dumps(rows).encode())
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return dict(zip(BODIES, json.loads(done.stdout), strict=True))


def lying(world, clone: Path, other: Path, fails: bool) -> Path:
    """The folder of the git that lies to the engine, and a line in `lies` for each lie."""
    lie = ("exit 1" if fails else f"""n=$#
while [ $n -gt 0 ]; do
    a=$1; shift
    case "$a" in "{clone}"*) a="{other}${{a#"{clone}"}}";; esac
    set -- "$@" "$a"; n=$((n - 1))
done
case "$GIT_DIR" in "{clone}"*) export GIT_DIR="{other}${{GIT_DIR#"{clone}"}}";; esac
case "$GIT_WORK_TREE" in "{clone}"*) export GIT_WORK_TREE="{other}${{GIT_WORK_TREE#"{clone}"}}";; esac
cd "{other}" && exec "$git" "$@\"""")
    return script(world.root / "lying/git", f"""git="{real_git(world)}"
case "$(ps -o command= -p $PPID)" in *tessr.engine.engine*) ;; *) exec "$git" "$@";; esac
skip=no; word=
for a in "$@"; do
    if [ $skip = yes ]; then skip=no; continue; fi
    case "$a" in -C|-c) skip=yes;; -*) ;; *) word=$a; break;; esac
done
case "$word" in {OBJECT_COMMANDS}) exec "$git" "$@";; esac
echo "$word" >> "{world.root / 'lies'}"
{lie}
""").parent


def differing(world, clone: Path) -> Path:
    """Another clone of the remote: on another branch, whose Entry has another title and whose configuration names the
    Registry otherwise; without the untracked document, and with a setting that would hide it."""
    other = world.clone(world.root / "remote.git", "other")
    ok(world.tessr(other, "setup", "converge"), "the other clone's ledgers")
    stopped(world, other)
    world.git(other, "switch", "-q", "-c", "elsewhere")
    write_lf(other / "docs/dec/DEC-1.md", "# DEC-1 — Elsewhere\n\nAnother text.\n")
    config = other / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace('title = "Decisions"', 'title = "Elsewhere"'))
    world.commit_all(other, "elsewhere")
    world.git(other, "update-ref", "refs/remotes/origin/main", "HEAD")
    world.git(other, "config", "core.excludesFile", str(ignoring(world)))
    write_lf(other / "docs/notes.md", "# Notes\n\nSee DEC-998.\n")
    return other


def test_each_read_of_the_endpoint_table_has_a_body():
    # refs: AC-draft-6aa761-1
    """A green control: a read added later must be asked here too."""
    assert {(row.method, row.path) for row in ENDPOINTS if row.cls == READ} == {*BODIES, *OF_THE_ENGINE}


@pytest.mark.parametrize("fails", [False, True], ids=["another clone's answers", "failures"])
def test_nothing_that_a_lying_git_told_one_caller_reaches_another(world, fails):
    # refs: AC-draft-6aa761-1
    """Three environments and one engine, which the third started: the lie, asked twice so that it is kept, then the
    plain caller, whose answers are its own, those of a fresh engine with no Derived index."""
    clone, here = environment_repo(world), base(world)
    other = differing(world, clone)
    told_apart = {**here, "SESSION_NAME": "plain"}
    owned = []
    for _ in range(2):
        stopped(world, clone)
        owned.append(answers(clone, told_apart))
    assert owned[0] == owned[1], "the premise: an own answer is the same twice"
    served = [path for (_, path), answer in owned[0].items() if answer[0] == 200]
    assert len(served) >= len(BODIES) - 2, f"the premise: the bodies are served: {owned[0]}"
    lie = {**here, "PATH": path_first(lying(world, clone, other, fails), here["PATH"]), "SESSION_NAME": "lie"}
    pid = started(world, clone, here)
    for _ in range(2):
        lied = answers(clone, lie)
    differ = [path for (method, path), answer in lied.items() if answer != owned[0][method, path]]
    assert len(differ) > len(BODIES) // 2, (
        f"the lying git is no git of its own caller's commands: it shows in {len(differ)} of {len(BODIES)} reads: {differ}")
    said = answers(clone, told_apart)
    assert engine_pid(clone) == pid
    wrong = [f"--- {method} {path}: {json.dumps(answer)[:600]}\n... where its own answer is: "
             f"{json.dumps(owned[0][method, path])[:600]}"
             for (method, path), answer in said.items() if answer != owned[0][method, path]]
    assert not wrong, f"{len(wrong)} reads give what another caller's git said:\n" + "\n".join(wrong)


def test_the_links_of_a_session_are_the_same_whichever_engine_runs(world):
    # refs: AC-draft-6aa761-1
    """The Claude Code mod sends the few variables its host gives it (ADR-3.2.2). The clone requires a clean
    filter that the session's `PATH` alone holds, as `git-lfs` can be: a git without it fails. A green control on a tool that
    converts no text for a link."""
    clone, here = environment_repo(world), base(world)
    write_lf(clone / ".git/info/attributes", "*.md filter=told\n")
    world.git(clone, "config", "filter.told.clean", "told-filter")
    world.git(clone, "config", "filter.told.required", "true")
    holds = script(world.root / "holds/told-filter", "exec cat\n").parent
    session = {name: here[name] for name in ("PATH", "HOME")} | {"PATH": path_first(holds, here["PATH"])}

    def links() -> object:
        status, text = sent(clone, "POST", "/v1/text-links", {"text": "see DEC-2 and DEC-999", "tree": "worktree",
                                                               "units": "utf-16", "environment": session,
                                                               "worktree": str(clone)})
        assert status == 200, text
        return json.loads(text)["links"]

    started(world, clone, {**here, "PATH": session["PATH"]})
    owned = links()
    assert [link["address"] for link in owned] == ["DEC-2", "DEC-999"], f"the premise: two links: {owned}"
    pid = started(world, clone, here)
    run(world, clone, here, "check")
    assert links() == owned, "drawn by an engine that a command of another PATH started"
    assert engine_pid(clone) == pid


def test_two_loops_of_fifty_commands_at_once_each_have_their_own_answers(world):
    # refs: AC-draft-6aa761-1
    """One git ignores the document and the other does not. Each loop is one process that sends what the commands send,
    so that the engine nearly always has a request of each environment at once: a process for each command would spend
    its time starting, and the requests would seldom meet."""
    clone, first = environment_repo(world), base(world)
    second = {**first, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile",
              "GIT_CONFIG_VALUE_0": str(ignoring(world))}
    asked = [(method, path, BODIES[method, path]) for method, path in (
        ("POST", "/v1/check"), ("POST", "/v1/find"), ("POST", "/v1/registry"), ("POST", "/v1/brief"),
        ("POST", "/v1/hint"))]
    environments = {"first": first, "second": second}
    owned = {}
    for name, environment in environments.items():
        stopped(world, clone)
        whole = answers(clone, environment)
        owned[name] = [whole[method, path] for method, path, _ in asked]
    same = [asked[at][1] for at in range(5) if owned["first"][at] == owned["second"][at]]
    assert not same, f"the premise: two own answers to each: {same}"
    pid = started(world, clone, first)
    loops = {name: subprocess.Popen([sys.executable, "-c", ASKS], cwd=clone, env=environment, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE) for name, environment in environments.items()}
    for proc in loops.values():
        proc.stdin.write(json.dumps(asked * 10).encode())
        proc.stdin.close()
    said = {name: json.loads(within(proc.stdout.read, f"the loop of {name}")) for name, proc in loops.items()}
    for proc in loops.values():
        proc.stdout.close()
        assert proc.wait(WAIT_SECONDS) == 0
    wrong = [f"--- {name}, command {at}, {asked[at % 5][1]}: {json.dumps(answer)[:500]}\n... where its own answer is: "
             f"{json.dumps(owned[name][at % 5])[:500]}"
             for name, given in said.items() for at, answer in enumerate(given) if answer != owned[name][at % 5]]
    assert engine_pid(clone) == pid
    assert [len(given) for given in said.values()] == [50, 50]
    assert not wrong, f"{len(wrong)} of 100 answers are not their own command's, the first:\n" + "\n".join(wrong[:3])
