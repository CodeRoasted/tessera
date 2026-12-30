"""AC-560 (ADR-22.2.5): the session's start fetches a clone's ledgers from its own remote, once, when it never
fetched them, and says so.

The fixture is a bare remote `origin` whose directory Registry `doc`, prefix `DOC`, grants `DOC-1` on its Ledger; a
fresh `git clone` of it, after which the remote gains a branch `other` and a tag `t1`; and a second bare repository,
`mirror`, holding the same commits and no ledger. The remote is reached through a recording `upload-pack`
(`remote.origin.uploadpack`), which logs each fetch the clone makes and can answer only after a pause or fail, so a test
counts the fetches and holds one. The session's hook is `tessr system hint --hook claude-code --session`, run as Claude
Code runs it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from unittest import mock

import pytest


from support.appending import APPEND
from support.doorengine import RecordingServer, held_engine
from support.hint import unhurried_hint
from support.mcp import Mcp, engine_post
from support.world import WAIT_SECONDS, local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.doors import hint
from tessr.doors.client import START_TIMEOUT_SECONDS, STARTING, Client
from tessr.foundation import notes
from tessr.foundation.wire import CLONE_HEADER, DOOR_HEADER, ENDPOINTS, HINT_DOOR, READ

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "fetched"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"
"""
FILES = {"docs/doc/DOC-1.md": "# DOC-1 — Notes\n\nA note.\n"}
ADMITTED = REGISTRIES + '\n[mcp]\nclients = ["claude-code"]\n'
"""The fixture's configuration with the MCP door admitting Claude Code, for the door's clauses."""
OFFLINE_SECONDS = 6.0
"""How long the door's read in a clone whose remote does not answer may take (AC-560)."""
ATTEMPTS = 3
"""How many times a read is timed at most: the least time is judged, since the machine's load only adds to one, and a wait
past its deadline is as long at each."""
HOOK_SECONDS = 60
"""How long a test waits for a hook to exit: a bound on a defect, never a condition of a pass."""
DEADLINE_SECONDS = 1.0
"""The door's deadline (ADR-22.2.5), counted from its start."""
SLOW_SECONDS = 3.0
"""How long the slow remote holds a fetch before it answers: past the door's deadline, within the fetch's 5 s."""
UPLOAD_PACK = APPEND + """import os, subprocess, sys, time
mode = {mode!r}
_append({log!r}, "fetch\\n")
if mode in ("slow", "slow-fail"):
    time.sleep({seconds})
while mode == "held" and not os.path.exists({log!r} + ".released"):
    time.sleep(0.05)
if mode in ("fail", "slow-fail"):
    sys.exit(1)
sys.exit(subprocess.call(["git", "upload-pack", *sys.argv[1:]]))
"""
"""The recording `upload-pack` the clone reaches its remote through: it logs each fetch, then serves it or fails it,
after `SLOW_SECONDS` when slow, and when held once `<log>.released` is there."""
RECORDER = APPEND + """import os, sys
_append({log!r}, " ".join([*sys.argv[1:], "GCM_INTERACTIVE=" + os.environ.get("GCM_INTERACTIVE", "unset")]) + "\\n")
sys.exit(1)
"""
"""A test askpass program or credential helper: it records each call, its arguments and the `GCM_INTERACTIVE` it was
given, and gives no credential."""
PROMPT = "see DOC-1"


@pytest.fixture(autouse=True)
def one_shell(world):
    """The session's hook, the commands and the doors of a test run in one environment, as from one shell: what an engine
    remembers of a fetch is its own environment's (ADR-3.2.2)."""
    world.env.update(unhurried_hint(world))


class HintDoor(Client):
    """The hint's door, in this process, whose requests bring the environment of the test's commands, as a Python that they
    start has it: macOS adds a name to it, and an engine keeps a failed fetch's pause for one environment alone."""

    def __init__(self, world, clone: Path):
        self._shell = json.loads(subprocess.check_output(
            [sys.executable, "-c", "import json, os; print(json.dumps(dict(os.environ)))"], env=world.variables(),
            timeout=WAIT_SECONDS))
        with mock.patch.dict(os.environ, self._shell, clear=True):
            super().__init__(clone, {DOOR_HEADER: HINT_DOOR})

    def request(self, *args, **kwargs):
        with mock.patch.dict(os.environ, self._shell, clear=True):
            return super().request(*args, **kwargs)


def session_remote(world, registries: str = REGISTRIES) -> Path:
    """The fixture's remote: the configuration (`registries`) and `DOC-1` on its main branch, `DOC-1` granted on its
    Ledger by a first clone's convergence, whose engine is then stopped."""
    remote = world.seeded_remote(registries, FILES)
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    first = world.clone(remote, "first")
    converged = world.tessr(first, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert world.remote_refs(remote) != {}, "the remote holds no ledger"
    assert world.tessr(first, "system", "engine", "stop").code == 0
    return remote


def fresh(world, remote: Path, name: str = "widget", mode: str | None = "serve",
          seconds: float = SLOW_SECONDS) -> tuple[Path, Path]:
    """A fresh clone of `remote` at `name`, reaching it through the recording `upload-pack` in `mode`, a slow one holding
    each fetch `seconds`; or through git's own with `mode` None, for a test that counts no fetch. Then the remote
    gains the branch `other` and the tag `t1`. The clone and the log of its fetches."""
    clone = world.clone(remote, name)
    world.clones.append(clone)
    log = world.root / f"{name.replace('/', '-')}-fetches.log"
    script = world.root / f"{name.replace('/', '-')}-upload-pack.py"
    if mode is not None:
        write_lf(script, UPLOAD_PACK.format(mode=mode, log=str(log), seconds=seconds))
        world.git(clone, "config", "remote.origin.uploadpack", f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"')
    world.git(remote, "branch", "-f", "other", "main")
    world.git(remote, "tag", "-f", "t1", "main")
    return clone, log


def fetches(log: Path) -> int:
    return len(log.read_text("utf-8").splitlines()) if log.exists() else 0


def ledger_refs(world, clone: Path) -> str:
    return world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/")


def fetched(world, clone: Path) -> float:
    """How long `clone` took to hold its remote's ledger refs, for `WAIT_SECONDS` at most."""
    start = time.monotonic()
    while not ledger_refs(world, clone):
        assert time.monotonic() - start < WAIT_SECONDS, f"no ledger ref {WAIT_SECONDS:.0f} s after the session's start"
        time.sleep(0.05)
    return time.monotonic() - start


def ended(world, clone: Path) -> None:
    """Until the engine has ended the session's fetch, for `WAIT_SECONDS` at most: the ledger refs land when git
    exits, before the fetch's job ends and marks it done, so a clone holding them may still have it running."""
    door = HintDoor(world, clone)
    start = time.monotonic()
    while door.request("POST", "/v1/session", {})[1].get("fetch") is not None:
        assert time.monotonic() - start < WAIT_SECONDS, "the session's fetch never ended"
        time.sleep(0.05)


def session(world, folder: Path, env: dict[str, str] | None = None) -> tuple[subprocess.CompletedProcess, float]:
    """The session's hook as Claude Code runs it in `folder`, timed from spawn to exit. With no `env`, its deadline is
    lifted (`support.hint`): a fresh clone's engine starting slower than the door's second, as on a loaded Windows
    runner, changes how long the door takes, never what it prints; a test of the deadline gives its own `env`."""
    start = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code", "--session"],
                              cwd=folder, env={**world.env, **(env or {})},
                              input=b"", capture_output=True,
                              timeout=HOOK_SECONDS)
    except subprocess.TimeoutExpired:
        raise AssertionError(f"the session's hook had not exited {HOOK_SECONDS} s after it started") from None
    return proc, time.monotonic() - start


def printed(proc: subprocess.CompletedProcess, case: str) -> dict | None:
    """What the hook printed, None for nothing, after its exit 0 and its empty standard error."""
    assert (proc.returncode, proc.stderr) == (0, b""), f"{case}: exit {proc.returncode}, stderr {proc.stderr!r}"
    return json.loads(proc.stdout) if proc.stdout else None


def answer(world, clone: Path) -> dict:
    result = world.tessr(clone, "system", "hint", "--json", PROMPT)
    assert result.code == 0, result.out + result.err
    return result.json()


def whole(world, clone: Path) -> dict:
    """The hint's answer once the background build is complete, for `WAIT_SECONDS` at most."""
    deadline = time.monotonic() + WAIT_SECONDS
    found = answer(world, clone)
    while found["partial"] and time.monotonic() < deadline:
        time.sleep(0.05)
        found = answer(world, clone)
    assert found["partial"] is False, found
    return found


def served(world, clone: Path) -> None:
    """An engine serving `clone` before the session's hook runs, started by a prompt's hint, which fetches nothing: the
    hook's request then queues the fetch, and its note is certain. The fetch of an engine that the hook starts may end
    before the hook's request, which then has nothing to say (AC-560)."""
    answer(world, clone)
    assert Client(clone).engine_running(), "no engine serves the clone: the hook would start one"
    assert ledger_refs(world, clone) == "", "the clone holds ledger refs before its session starts"


def untouched(world, clone: Path) -> dict:
    """Every ref of `clone` but its view of the ledgers, its index, git configuration and working tree."""
    refs = [line for line in world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)").splitlines()
            if not line.startswith("refs/tessera/")]
    return {"refs": refs, "index": (clone / ".git/index").read_bytes(), "config": (clone / ".git/config").read_bytes(),
            "tree": world.git(clone, "status", "--porcelain", "--ignored")}


def test_ac560_the_fetch_is_queued_once_and_never_waited_on(world):
    """In the fresh clone the session's hook prints the fetch's note and notice and exits before a fetch the remote
    holds `SLOW_SECONDS` has ended; once it has, the clone holds the ledgers, the hint is no longer `unfetched`, and
    `DOC-1` is an item of the whole answer."""
    clone, log = fresh(world, session_remote(world), mode="slow")
    proc, took = session(world, clone)
    held = ledger_refs(world, clone)
    assert printed(proc, "a fresh clone") == notes.fetching_output("origin")
    assert notes.fetching_output("origin") == {
        "systemMessage": "tessr: fetching this clone's ledgers from origin",
        "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": (
            "tessr: this clone lacks ledgers; tessr is fetching them from its remote origin in the "
            "background. Until that ends, the prompt hint names no address of their registries and says so.")}}
    assert held == "", f"the hook exited {took:.2f} s in, after the fetch the remote held {SLOW_SECONDS} s ended"
    fetched(world, clone)
    assert fetches(log) == 1, f"{fetches(log)} fetches"
    assert answer(world, clone).get("partial_reason") != "unfetched"
    assert ("DOC-1", "address") in [(item["address"], item["class"]) for item in whole(world, clone)["items"]]


def test_ac560_a_start_the_session_requested_fetches_anyway(world, tmp_path):
    """AC-560, amended on 2026-12-19: with no engine running and the engine the session's hook starts held until the
    hook has exited, so it serves only after the hook's 1 000 ms deadline whatever the machine's load, the hook exits 0
    printing nothing; once the engine serves, it queues the fetch from `origin` itself, and the clone then holds the
    remote's ledger refs. A prompt sent before then prints the `starting` line or the `unfetched` one."""
    clone, log = fresh(world, session_remote(world))
    released = tmp_path / "released"
    try:
        proc, took = session(world, clone, env=held_engine(tmp_path / "held-engine", released))
        ran = Client(clone).engine_running()
        before = ledger_refs(world, clone)
    finally:
        released.touch()
    assert printed(proc, "a session start whose engine serves after its deadline") is None, proc.stdout
    assert not ran, "an engine ran when the hook exited: its start was not held, so the case proves nothing"
    assert before == "", "the clone held ledger refs before the engine served"
    assert took < START_TIMEOUT_SECONDS, f"the hook took {took:.2f} s while its engine was held: it waited past its deadline"
    took_fetching = fetched(world, clone)
    assert fetches(log) == 1, f"{fetches(log)} fetches"
    ended(world, clone)
    assert answer(world, clone).get("partial_reason") != "unfetched", (took, took_fetching)


def test_ac560_only_the_ledgers_only_from_the_clones_own_remote(world):
    """The fetch brings the ledgers alone: no ref of `other`, no tag `t1`, and the clone's other refs, index, git
    configuration and working tree byte-unchanged."""
    clone, _ = fresh(world, session_remote(world), mode=None)
    served(world, clone)
    before = untouched(world, clone)
    assert printed(session(world, clone)[0], "a fresh clone") == notes.fetching_output("origin")
    fetched(world, clone)
    assert untouched(world, clone) == before
    assert "other" not in world.git(clone, "for-each-ref", "--format=%(refname)")
    assert world.git(clone, "tag", "--list") == ""


def test_ac560_a_remote_the_clone_does_not_have_fetches_nothing(world):
    """With `[allocator] remote` naming `upstream`, which the clone lacks, the session prints nothing in the clone and
    the folder's note and notice alone above it, and fetches nothing: no committed file names what the session
    reaches, and the engine's refusal (`E-CONFIG-SOURCE`) is never the session's to print."""
    remote = world.seeded_remote(REGISTRIES, FILES, remote="upstream")
    clone, log = fresh(world, remote)
    assert printed(session(world, clone)[0], "an allocator remote the clone lacks") is None
    above, _ = fresh(world, remote, "ws/widget")
    output = printed(session(world, world.root / "ws")[0], "above a clone whose allocator remote it lacks")
    assert output == notes.session_output(["widget"]), output
    time.sleep(DEADLINE_SECONDS)
    assert (fetches(log), ledger_refs(world, clone), ledger_refs(world, above)) == (0, "", "")


def test_ac560_a_scopes_url_is_never_reached(world):
    """A scope declared with `mirror`'s URL: the session's fetch brings the ledgers, and no scope's store is made."""
    remote = session_remote(world)
    mirror = world.root / "mirror.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(mirror))
    world.git(mirror, "for-each-ref", "--format=delete %(refname)", "refs/tessera/")
    seed = world.clone(remote, "seed-scope")
    config = seed / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + f'\n[scopes.lib]\nurl = "{mirror.as_posix()}"\n')
    world.commit_all(seed, "declare the scope lib")
    world.git(seed, "push", "-q", "origin", "HEAD:main")
    clone, _ = fresh(world, remote, mode=None)
    served(world, clone)
    assert printed(session(world, clone)[0], "a clone declaring a scope") == notes.fetching_output("origin")
    fetched(world, clone)
    assert not (clone / ".git/tessera/scopes").exists(), "a scope's store was made"


def test_ac560_never_twice_never_in_local_mode(world):
    """A second session's start after the fetch succeeded prints nothing and runs no fetch; nor does a session's start
    in a clone in Local mode. The first prints nothing either where the fetch of the engine that it started has ended
    before its request."""
    clone, log = fresh(world, session_remote(world))
    assert printed(session(world, clone)[0], "the first session") in (notes.fetching_output("origin"), None)
    fetched(world, clone)
    ended(world, clone)
    assert printed(session(world, clone)[0], "the second session") is None
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    assert printed(session(world, clone)[0], "a session on a new engine") is None
    assert fetches(log) == 1, f"{fetches(log)} fetches"
    local = local_repo_with(world, FILES, REGISTRIES, name="local")
    assert printed(session(world, local)[0], "a clone in Local mode") is None
    assert world.git(local, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/") == ""


def test_ac560_a_failure_is_silent_and_said_by_the_hint(world):
    """With the remote failing the fetch, the session prints its note and notice and exits 0; the next prompt's answer
    is `unfetched`, its line naming `tessr system fetch`. Within the pause, on the same engine, a session's start
    queues nothing and prints nothing, and `tessr check` runs no fetch."""
    clone, log = fresh(world, session_remote(world), mode="fail")
    served(world, clone)
    assert printed(session(world, clone)[0], "a failing remote") == notes.fetching_output("origin")
    start = time.monotonic()
    while fetches(log) == 0:
        assert time.monotonic() - start < WAIT_SECONDS, "the fetch was never tried"
        time.sleep(0.05)
    ended(world, clone)  # the remote logs a fetch as it begins, and the pause starts once it has failed
    found = answer(world, clone)
    assert found["partial_reason"] == "unfetched", found
    assert "tessr system fetch" in world.tessr(clone, "system", "hint", PROMPT).out
    assert printed(session(world, clone)[0], "a session within the pause") is None
    world.tessr(clone, "check")
    assert fetches(log) == 1, f"{fetches(log)} fetches: the pause queued another"
    assert ledger_refs(world, clone) == ""


class Unauthorized(BaseHTTPRequestHandler):
    """A remote that asks every request for a credential (`401`, Basic)."""

    def do_GET(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="tessera"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args) -> None:
        pass


def test_ac560_nothing_interactive(world):
    """With the remote asking for a credential, the askpass program is never called, the credential helper is called
    with `GCM_INTERACTIVE` reading `never`, and the fetch fails silently: the hint stays `unfetched`."""
    clone, _ = fresh(world, session_remote(world))
    server = RecordingServer(("127.0.0.1", 0), Unauthorized)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    asked = {name: world.root / f"{name}.log" for name in ("askpass", "helper")}
    python = Path(sys.executable).as_posix()
    for name, log in asked.items():
        write_lf(world.root / f"{name}.py", RECORDER.format(log=str(log)))
    try:
        world.git(clone, "config", "remote.origin.url", f"http://127.0.0.1:{server.server_address[1]}/repo.git")
        world.git(clone, "config", "core.askpass", f'"{python}" "{(world.root / "askpass.py").as_posix()}"')
        world.git(clone, "config", "credential.helper", f'!"{python}" "{(world.root / "helper.py").as_posix()}"')
        served(world, clone)
        assert printed(session(world, clone)[0], "a remote asking a credential") == notes.fetching_output("origin")
        start = time.monotonic()
        while not asked["helper"].exists():
            assert time.monotonic() - start < WAIT_SECONDS, "the credential helper was never asked"
            time.sleep(0.05)
        assert answer(world, clone)["partial_reason"] == "unfetched"
    finally:
        server.shutdown()
        serving.join(WAIT_SECONDS)
        server.server_close()
    assert not asked["askpass"].exists(), asked["askpass"].read_text("utf-8")
    calls = asked["helper"].read_text("utf-8").splitlines()
    assert calls and all(call.endswith("GCM_INTERACTIVE=never") for call in calls), calls


def test_ac560_a_read_row_sent_again_queues_one_fetch(world):
    """`POST /v1/session` with the hint's door header is answered `queued` while the remote holds the fetch, and the
    same when sent again, the remote asked for one fetch alone; with the MCP door's header it is refused
    `E-MCP-READONLY`; and the hint's door is still refused every row that is not a read."""
    clone, log = fresh(world, session_remote(world), mode="slow")
    door = HintDoor(world, clone)
    queued = (200, {"fetch": "queued", "remote": "origin"})
    first = door.request("POST", "/v1/session", {})
    second = door.request("POST", "/v1/session", {})
    assert (first[0], {key: first[1].get(key) for key in ("fetch", "remote")}) == queued, first
    assert (second[0], {key: second[1].get(key) for key in ("fetch", "remote")}) == queued, second
    fetched(world, clone)
    assert fetches(log) == 1, f"{fetches(log)} fetches"
    start = time.monotonic()
    while door.request("POST", "/v1/session", {})[1].get("fetch") is not None:
        assert time.monotonic() - start < WAIT_SECONDS, "still queued after the fetch ended"
        time.sleep(0.05)
    status, data = engine_post(world, clone, "POST", "/v1/session", {})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    for row in ENDPOINTS:
        if row.cls != READ:
            refused = door.request(row.method, row.path, {})
            assert refused[1]["error"]["code"] == "E-HINT-READONLY", (row, refused)


def test_ac560_a_resent_request_queues_no_second_fetch_of_a_failing_remote(world):
    """Sent again while a fetch the remote holds, then fails, is running, `POST /v1/session` answers `queued` and
    queues no second fetch: the remote is asked once, and the failure's pause answers `null` after it."""
    clone, log = fresh(world, session_remote(world), mode="slow-fail")
    door = HintDoor(world, clone)
    assert door.request("POST", "/v1/session", {})[1].get("fetch") == "queued"
    assert door.request("POST", "/v1/session", {})[1].get("fetch") == "queued"
    start = time.monotonic()
    while door.request("POST", "/v1/session", {})[1].get("fetch") is not None:
        assert time.monotonic() - start < WAIT_SECONDS, "still queued after the fetch failed"
        time.sleep(0.05)
    assert fetches(log) == 1, f"{fetches(log)} fetches"


def test_ac560_a_remote_serving_no_ledger_is_asked_once_per_engine(world):
    """A clone of `mirror`, which holds no ledger: the fetch succeeds and brings none, so the clone stays `unfetched`;
    the next session's start on the same engine queues nothing, and one on a new engine asks again, once."""
    mirror = world.root / "mirror.git"
    world.git(world.root, "clone", "-q", "--bare", str(session_remote(world)), str(mirror))
    for ref in world.git(mirror, "for-each-ref", "--format=%(refname)", "refs/tessera/").splitlines():
        world.git(mirror, "update-ref", "-d", ref)
    clone, log = fresh(world, mirror)
    served(world, clone)
    assert printed(session(world, clone)[0], "a remote with no ledger") == notes.fetching_output("origin")
    door = HintDoor(world, clone)
    start = time.monotonic()
    while fetches(log) == 0 or door.request("POST", "/v1/session", {})[1].get("fetch") is not None:
        assert time.monotonic() - start < WAIT_SECONDS, "the fetch never ended"
        time.sleep(0.05)
    assert (fetches(log), ledger_refs(world, clone)) == (1, "")
    assert printed(session(world, clone)[0], "the same engine") is None
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    served(world, clone)
    assert printed(session(world, clone)[0], "a new engine") == notes.fetching_output("origin")


def test_ac560_a_fetch_queued_behind_a_commands_fetch_fetches_nothing(world):
    """A session's fetch queued while `tessr system fetch` holds the serial queue finds the ledgers fetched when it
    starts, and fetches nothing: the remote is asked what `tessr system fetch` asks alone."""
    remote = session_remote(world)
    alone, alone_log = fresh(world, remote, "alone")
    assert world.tessr(alone, "system", "fetch").code == 0
    clone, log = fresh(world, remote, mode="slow")
    command = subprocess.Popen([sys.executable, "-m", "tessr", "system", "fetch"], cwd=clone, env=world.env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        start = time.monotonic()
        while fetches(log) == 0:
            assert time.monotonic() - start < WAIT_SECONDS, "tessr system fetch never reached the remote"
            time.sleep(0.05)
        door = HintDoor(world, clone)
        assert door.request("POST", "/v1/session", {})[1].get("fetch") == "queued"
    finally:
        assert command.wait(HOOK_SECONDS) == 0
    start = time.monotonic()
    while door.request("POST", "/v1/session", {})[1].get("fetch") is not None:
        assert time.monotonic() - start < WAIT_SECONDS, "the session's fetch never ended"
        time.sleep(0.05)
    assert fetches(log) == fetches(alone_log), f"{fetches(log)} fetches against {fetches(alone_log)} for the command"


def test_ac560_a_pause_started_while_the_fetch_is_queued_answers_queued(world):
    """A `tessr check` whose lazy fetch the remote holds, then fails, is running when the session asks: the session's
    fetch is queued behind it, and once the check's failure has started the lazy fetch's pause, a request sent again
    still answers `queued`, the fetch queued before the pause running after it."""
    clone, log = fresh(world, session_remote(world), mode="slow-fail")
    command = subprocess.Popen([sys.executable, "-m", "tessr", "check"], cwd=clone, env=world.env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        start = time.monotonic()
        while fetches(log) == 0:
            assert time.monotonic() - start < WAIT_SECONDS, "tessr check never reached the remote"
            time.sleep(0.05)
        door = HintDoor(world, clone)
        assert door.request("POST", "/v1/session", {})[1].get("fetch") == "queued"
    finally:
        command.wait(HOOK_SECONDS)
    resent = door.request("POST", "/v1/session", {})
    assert resent[1].get("fetch") == "queued", resent
    start = time.monotonic()
    while door.request("POST", "/v1/session", {})[1].get("fetch") is not None:
        assert time.monotonic() - start < WAIT_SECONDS, "the session's fetch never ended"
        time.sleep(0.05)
    assert fetches(log) == 2, f"{fetches(log)} fetches"


def test_the_session_door_names_its_clone_and_waits_on_no_engine_past_its_deadline(world, monkeypatch):
    """From the folder above, the door asks with the clone's path (`X-Tessera-Clone`), its start carrying the session's
    request; a door whose search ended past its deadline asks no engine and prints nothing, above the clone or in it,
    and requests a start of the clone's engine carrying the session's request, never waited for (ADR-22.2.5, amended
    on 2026-12-19)."""
    clone, _ = fresh(world, session_remote(world), "ws/widget")
    asked, starts = [], []

    def within(self, method, path, body, deadline, session=False):
        asked.append((path, self.headers.get(CLONE_HEADER), session))
        return STARTING

    monkeypatch.setattr(Client, "within", within)
    monkeypatch.setattr(Client, "request_start", lambda self, session=False: starts.append((self.worktree, session)))
    assert json.loads(hint._session(world.root / "ws", time.monotonic())) == notes.session_output(["widget"])
    assert asked == [("/v1/session", "widget", True)], asked
    late = time.monotonic() - DEADLINE_SECONDS
    assert (hint._session(world.root / "ws", late), hint._session(clone, late)) == (b"", b"")
    assert asked == [("/v1/session", "widget", True)], asked
    assert starts == [(clone, True), (clone, True)], f"above the clone and in it, each a start for the clone: {starts}"


def test_ac560_no_prompt_mcp_or_language_server_fetches(world):
    """The prompt's hook, in the fresh clone, fetches nothing; and of the doors only the session's sends `POST
    /v1/session`: no module of the MCP door, the language server or the command line names it."""
    clone, log = fresh(world, session_remote(world))
    for _ in range(2):
        proc = subprocess.run([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code"], cwd=clone,
                              env=world.env, input=json.dumps({"prompt": PROMPT}).encode("utf-8"),
                              capture_output=True, timeout=HOOK_SECONDS)
        assert proc.returncode == 0, proc
    time.sleep(DEADLINE_SECONDS)
    assert (fetches(log), ledger_refs(world, clone)) == (0, "")
    doors = Path(__file__).resolve().parents[2] / "src/tessr/doors"
    naming = sorted(path.name for path in doors.rglob("*.py") if "/v1/session" in path.read_text("utf-8"))
    assert naming == ["hint.py"], naming


def test_ac560_above_the_clone(world, tmp_path):
    """From a folder holding the clone as its one Tessera clone below, the session prints the folder's note, one space,
    the fetch's note, and the joined notice of 92 bytes; the fetch moves the clone's view. A clone named by 64 bytes of
    `w` gives a notice of at most 96 bytes, the remote `…` alone and the clone's name ending with `…`. An engine held
    past the deadline leaves the folder's note and notice alone."""
    remote = session_remote(world)
    clone, _ = fresh(world, remote, "ws/widget", mode=None)
    served(world, clone)
    output = printed(session(world, world.root / "ws")[0], "above the clone")
    folder = notes.session_output(["widget"])
    notice = "tessr: reading the Tessera clone widget, below this folder; fetching its ledgers from origin"
    assert output == {"systemMessage": notice, "hookSpecificOutput": {
        "hookEventName": "SessionStart", "additionalContext": folder["hookSpecificOutput"]["additionalContext"] + " "
        + notes.fetching_output("origin")["hookSpecificOutput"]["additionalContext"]}}, output
    assert len(notice.encode("utf-8")) == 92
    fetched(world, clone)
    long_name = "w" * 64
    world.clones.append(world.clone(remote, f"ws64/{long_name}"))
    served(world, world.clones[-1])
    cut = printed(session(world, world.root / "ws64")[0], "a clone named by 64 bytes")["systemMessage"]
    assert len(cut.encode("utf-8")) <= 96 and cut.endswith("from …") and ", below this folder" in cut, cut
    assert cut.split(" below this folder")[0].removesuffix(",").endswith("…"), cut
    world.clones.append(world.clone(remote, "wsheld/widget"))
    released = tmp_path / "released"
    try:
        held, _ = session(world, world.root / "wsheld", held_engine(tmp_path / "held-engine", released))
    finally:
        released.touch()
    assert printed(held, "an engine held past the deadline") == folder


def test_the_joined_notice_cuts_the_remote_first_then_the_clone():
    long_remote = notes._reading("widget", "r" * 40)
    assert long_remote.endswith("rrr…") and "clone widget," in long_remote and len(long_remote.encode()) <= 96
    both = notes._reading("w" * 64, "r" * 40)
    assert both.endswith("from …") and len(both.encode()) <= 96, both
    assert notes._reading("widget", "origin") == (
        "tessr: reading the Tessera clone widget, below this folder; fetching its ledgers from origin")
    assert notes.fetching_output("o" * 40)["systemMessage"] == "tessr: fetching this clone's ledgers from " + "o" * 32 \
        + "…"


# -- the MCP door's read waits for the session's fetch (ADR-22.2.5) ----------------------------------------------------

BRIEF = {"name": "brief", "arguments": {"address": "DOC-1"}}


def briefed(result: dict) -> dict:
    """The entry a door's `brief` answered, after its result is no error."""
    assert result.get("isError") is not True, result["content"][0]["text"]
    return json.loads(result["content"][0]["text"])


def refused_offline(result: dict) -> None:
    """A door's `brief` of `DOC-1` refused as a clone that never fetched its ledgers is: `E-CHECK-LEDGER` at the Ledger,
    its `next:` the fetch, then the read as sent."""
    text = result["content"][0]["text"]
    assert result.get("isError") is True, text
    assert text.startswith("tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/doc: "), text
    assert text.rstrip("\n").splitlines()[-1].strip() == "next: tessr system fetch && tessr brief DOC-1", text


def answers_in_time(read: Callable[[str], float]) -> None:
    """Assert that the least time of `read`, given a fresh clone's name, is under `OFFLINE_SECONDS`; none is taken after
    one that is."""
    took: list[float] = []
    while not took or (min(took) >= OFFLINE_SECONDS and len(took) < ATTEMPTS):
        took.append(read(f"widget-{len(took)}"))
    assert min(took) < OFFLINE_SECONDS, f"the door answered {', '.join(f'{seconds:.2f}' for seconds in took)} s in"


def test_ac560_the_mcp_doors_first_read_waits_for_the_sessions_fetch(world):
    """In the fresh clone, the MCP door started with no session hook run: two `brief` calls sent while the remote holds
    its fetch are both answered with the entry once it ends, `"fetched"` null, the remote asked for one fetch; the clone
    then holds the remote's ledger refs and no other new ref, its working tree, index and branches unchanged; and the
    door is still refused `POST /v1/session` and every side-effecting row, `E-MCP-READONLY`."""
    clone, log = fresh(world, session_remote(world, ADMITTED), mode="slow")
    before = untouched(world, clone)
    door = Mcp(world, clone)
    start = time.monotonic()
    door.post(10, "tools/call", BRIEF)
    door.post(11, "tools/call", BRIEF)
    answers = [briefed(door.reply(10)["result"]), briefed(door.reply(11)["result"])]
    took = time.monotonic() - start
    assert took >= SLOW_SECONDS - 0.5, f"the reads answered {took:.2f} s in, before the fetch the remote held ended"
    for answer in answers:
        assert answer.get("fetched", "absent") is None, answer
        assert answer["node"]["address"] == "DOC-1", answer["node"]
    assert fetches(log) == 1, f"{fetches(log)} fetches"
    new = world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/").splitlines()
    assert new and all(ref.startswith("refs/tessera/fetched") for ref in new), new
    assert untouched(world, clone) == before, "the door's read changed a ref, the index, the configuration or the tree"
    status, data = engine_post(world, clone, "POST", "/v1/session", {})
    assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    for row in ENDPOINTS:
        if row.cls != READ:
            status, data = engine_post(world, clone, row.method, row.path, {})
            assert json.loads(data)["error"]["code"] == "E-MCP-READONLY", (row, status, data)
    assert door.close() == 0


def test_ac560_the_mcp_door_offline_refuses_within_six_seconds_and_asks_once(world):
    """The fresh clone's remote set to a path that holds no repository: the door's `brief` answers within 6 s,
    `E-CHECK-LEDGER` with the fetch, then the read, as its `next:`; a second `brief` within 60 s runs no git fetch."""
    remote = session_remote(world, ADMITTED)

    def offline(name: str) -> float:
        clone, log = fresh(world, remote, name)
        world.git(clone, "remote", "set-url", "origin", str(world.root / "missing.git"))
        door = Mcp(world, clone)
        start = time.monotonic()
        refused_offline(door.tool("brief", BRIEF["arguments"]))
        took = time.monotonic() - start
        assert fetches(log) == 1, f"{fetches(log)} fetches"
        refused_offline(door.tool("brief", BRIEF["arguments"]))
        assert fetches(log) == 1, f"the second read within the pause fetched: {fetches(log)} fetches"
        assert door.close() == 0
        return took

    answers_in_time(offline)


def test_ac560_a_running_door_follows_a_fetch_made_elsewhere(world):
    """With the door's fetch failed as offline, and the remote restored, `tessr system fetch` run in a shell makes the
    same door's next `brief` answer the entry, the door and the engine not restarted."""
    clone, log = fresh(world, session_remote(world, ADMITTED))
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", str(world.root / "missing.git"))
    door = Mcp(world, clone)
    refused_offline(door.tool("brief", BRIEF["arguments"]))
    pid = json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"]
    world.git(clone, "remote", "set-url", "origin", url)
    fetched_here = world.tessr(clone, "system", "fetch")
    assert fetched_here.code == 0, fetched_here.out + fetched_here.err
    assert briefed(door.tool("brief", BRIEF["arguments"]))["node"]["address"] == "DOC-1"
    assert door.proc.poll() is None, "the door was restarted"
    assert json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))["pid"] == pid, "another engine answered"
    assert door.close() == 0


@pytest.mark.lazy_fetch_deadline
def test_ac560_the_mcp_doors_wait_ends_at_the_session_fetchs_deadline(world):
    """While `tessr system fetch` holds the serial queue, its fetch held by the remote until the door has answered, the
    door's `brief` waits for the session's fetch queued behind it no longer than that fetch's 5 s deadline: it answers
    within 6 s, refused as a clone that never fetched its ledgers."""
    remote = session_remote(world, ADMITTED)

    def queued_behind(name: str) -> float:
        clone, log = fresh(world, remote, name, mode="held")
        door = Mcp(world, clone)
        command = subprocess.Popen([sys.executable, "-m", "tessr", "system", "fetch"], cwd=clone, env=world.env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            start = time.monotonic()
            while fetches(log) == 0:
                assert time.monotonic() - start < WAIT_SECONDS, "tessr system fetch never reached the remote"
                time.sleep(0.05)
            start = time.monotonic()
            result = door.tool("brief", BRIEF["arguments"])
            took = time.monotonic() - start
            assert command.poll() is None, "the premise: the command's fetch was held until the door answered"
        finally:
            Path(f"{log}.released").touch()
            assert command.wait(HOOK_SECONDS) == 0
        refused_offline(result)
        assert door.close() == 0
        return took

    answers_in_time(queued_behind)
