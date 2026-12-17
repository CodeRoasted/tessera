"""The check of a release once PyPI holds it: what a stranger installs is the version released, and the cloud plugin's
MCP door, started as a cloud session starts it, answers within the host's first-turn wait.

    python3 tools/published_check.py <version> [--find-links DIR] [--limit-s SECONDS] [--uvx PATH]
                                     [--index-wait-s SECONDS] [--index-retry-s SECONDS]

Run from a checkout of the default branch once the release pull request has merged, so this tree's cloud plugin pins
`<version>` (AC-588): a clone, or a worktree, detached or not. It names each step and its measure, and stops at the
first that fails:

1. **The pin.** `.claude/plugins/tessera-cloud/.claude-plugin/plugin.json` states `version` `<version>` and its one
   server runs `uvx --from tessr==<version> …`, and the project's server file `.mcp.json` declares that server, the
   same command and arguments (ADR-12.2).
2. **The install.** In a new virtual environment, `pip install --no-cache-dir tessr==<version>` installs it from the
   index, and `tessr --version` prints `tessr <version>, build ` and the build's digest.
3. **The door, cold.** In a scratch clone of this tree's commit, checked out on the default branch and recording it
   as its remote's HEAD as a clone of the public repository does, the plugin's server command, run as the manifest states it
   with an empty uv cache of its own (a cloud session holds none), answers MCP `initialize` and `tools/list`, names
   itself at `<version>` and lists the door's tools, its `tools/list` answer within `--limit-s` of its start (2 s by
   default: a server that misses the host's first-turn wait never reaches the model). The time includes uv's
   resolution and download from the index. The same command run again on that cache, its engine stopped first so
   that it starts one as the cold run did, is measured and printed, never judged: the two differ by the download. An
   error the door answers fails the step with its code and message.

The default branch is the one this clone records as its remote's HEAD, else the branch it has checked out; with
neither, the check cannot run. An index serves a new upload a few minutes after it (its pages are cached): when pip or
uv finds no `<version>`, the step is tried again every `--index-retry-s` (15 s) until `--index-wait-s` (300 s) have
passed, each wait printed, and a cold start tried again keeps an empty uv cache of its own.

The scratch (the environment, the clone, the uv cache) is a temporary directory, removed at the end; the engine the
door started in the scratch clone is stopped first. Nothing outside it is written; the network is the package index
alone. `--find-links DIR` installs from the wheels in DIR and no index, which is how the tests rehearse it before
an upload. `--uvx` names the uvx to run, by default the one on PATH.

Exit 0: every step passes. Exit 1: a step fails, named. Exit 2: the check cannot run (no uvx, a bad argument)."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MANIFEST = ".claude/plugins/tessera-cloud/.claude-plugin/plugin.json"
PROJECT_SERVERS = ".mcp.json"
"""The project's server file, which a hosted session starts beside the plugin, its `SERVER` the plugin's (ADR-12.2)."""
SERVER = "tessera"
INDEX_WAIT_S = 300.0
"""How long a step waits for the index to serve a version it does not serve yet, in seconds."""
INDEX_RETRY_S = 15.0
"""How long it waits between two tries, in seconds."""
LAGGING = re.compile(r"No matching distribution found for tessr==|no version of tessr==", re.IGNORECASE)
"""pip's and uv's words for a version the index does not serve."""
LIMIT_S = 2.0
"""The cold start's bound, in seconds, from the server's start to its `tools/list` answer."""
ANSWER_S = 120.0
"""How long a step waits for a process before it fails: far beyond any start a release should have."""
PROTOCOL = "2025-06-18"
TITLE = "published check"


def clean_environment() -> dict[str, str]:
    """This process's environment with nothing that would make a run read another copy of tessr or another index: a
    `PYTHONPATH` naming a source tree would let the installed `tessr` import it, and an index setting would bypass the
    one the check reads."""
    dropped = {"PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL",
               "PIP_FIND_LINKS", "PIP_NO_INDEX", "UV_INDEX_URL", "UV_EXTRA_INDEX_URL", "UV_FIND_LINKS", "UV_NO_INDEX",
               "UV_OFFLINE", "UV_CACHE_DIR"}
    return {name: value for name, value in os.environ.items() if name not in dropped}


class Failed(Exception):
    """A step failed: exit 1, with this message."""


class Unrunnable(Exception):
    """The check cannot run: exit 2, with this message."""


class Lagging(Failed):
    """The index does not serve the version yet: tried again until the wait is spent."""


class Waiting:
    """The index wait one run shares between its steps: `--index-wait-s` in all, a try every `--index-retry-s`."""

    def __init__(self, version: str, wait_s: float, retry_s: float):
        self.version, self.retry_s = version, retry_s
        self.deadline = time.monotonic() + wait_s
        self.started = time.monotonic()

    def tried(self, step):
        """`step()`'s value, tried again after each `Lagging` while the wait lasts."""
        while True:
            try:
                return step()
            except Lagging as lagging:
                left = self.deadline - time.monotonic()
                if left <= 0:
                    raise Failed(f"the index did not serve tessr=={self.version} within "
                                 f"{time.monotonic() - self.started:.0f} s: {lagging}") from None
                pause = min(self.retry_s, left)
                say(f"the index does not serve tessr=={self.version} yet; trying again in {pause:.0f} s "
                    f"({time.monotonic() - self.started:.0f} s waited)")
                time.sleep(pause)


def say(line: str) -> None:
    print(f"{TITLE}: {line}", flush=True)


def pinned(version: str) -> list[str]:
    """The cloud plugin's server command, once step 1 holds."""
    manifest = json.loads((REPO / MANIFEST).read_text("utf-8"))
    server = manifest.get("mcpServers", {}).get(SERVER, {})
    argv = [server.get("command", ""), *server.get("args", [])]
    if manifest.get("version") != version or argv[:3] != ["uvx", "--from", f"tessr=={version}"]:
        raise Failed(f"{MANIFEST} states version {manifest.get('version')} and runs {' '.join(argv[:3])}, not "
                     f"uvx --from tessr=={version}: run this from a clone of the default branch once the release "
                     "pull request has merged")
    project = json.loads((REPO / PROJECT_SERVERS).read_text("utf-8")).get("mcpServers", {}).get(SERVER)
    if project != server:
        raise Failed(f"{PROJECT_SERVERS} runs its {SERVER} server as {json.dumps(project, sort_keys=True)}, and "
                     f"{MANIFEST} as {json.dumps(server, sort_keys=True)}: a release states the same server in both")
    return argv


def installed(version: str, scratch: Path, links: list[str], waiting: Waiting) -> Path:
    """Step 2: the venv's `tessr`, once it prints `version`."""
    venv = scratch / "venv"
    env = clean_environment()
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, capture_output=True, timeout=ANSWER_S,
                   env=env)
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")

    def install() -> None:
        pip = subprocess.run([str(bin_dir / "python"), "-m", "pip", "install", "--quiet", "--no-cache-dir",
                              "--disable-pip-version-check", *links, f"tessr=={version}"],
                             capture_output=True, text=True, timeout=ANSWER_S, env=env)
        if pip.returncode != 0:
            said = f"pip install tessr=={version}: exit {pip.returncode}: {pip.stderr.strip()[-600:]}"
            raise (Lagging if LAGGING.search(pip.stderr) else Failed)(said)

    waiting.tried(install)
    tessr = bin_dir / f"tessr{'.exe' if os.name == 'nt' else ''}"
    told = subprocess.run([str(tessr), "--version"], capture_output=True, text=True, timeout=ANSWER_S,
                          env=env).stdout.strip()
    if not told.startswith(f"tessr {version}, build "):
        raise Failed(f"tessr --version printed {told!r}, not tessr {version}, build <digest>")
    say(f"installed in a new environment: {told}")
    return tessr


def refusal(error: dict) -> str:
    """A JSON-RPC error as its code and message; a refused start's (ADR-12.2), whose `data.error` holds the engine's
    diagnostics, as the JSON-RPC code and its first diagnostic's code, message and `next:` line."""
    data = error.get("data") if isinstance(error.get("data"), dict) else {}
    engine = data.get("error")
    first = (engine[0] if engine else None) if isinstance(engine, list) else engine
    if isinstance(first, dict) and first.get("code"):
        return f"error {error.get('code')}, {first['code']}: {first.get('message', '')}" + \
            (f"; next: {first['next']}" if first.get("next") else "")
    return f"error {error.get('code')}: {error.get('message', '')}"


def default_branch() -> str:
    """The default branch of this clone: the branch it records as its remote's HEAD, else the branch it has checked
    out."""
    for argv in (["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
                 ["symbolic-ref", "--quiet", "--short", "HEAD"]):
        named = subprocess.run(["git", *argv], cwd=REPO, capture_output=True, text=True, timeout=ANSWER_S)
        if named.returncode == 0 and named.stdout.strip():
            return named.stdout.strip().removeprefix("origin/")
    raise Unrunnable("this checkout records no HEAD for origin and has no branch checked out, so the check cannot "
                     "name the default branch: git remote set-head origin --auto")


def served_clone(served: Path, branch: str) -> None:
    """A clone of this tree's commit as a clone of the public repository holds it: `branch` checked out, its
    remote-tracking ref at that commit, and the remote's HEAD recorded as `branch`."""
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True,
                            timeout=ANSWER_S).stdout.strip()
    for argv, cwd in ((["clone", "--quiet", "--no-hardlinks", "--no-checkout", str(REPO), str(served)], REPO),
                      (["fetch", "--quiet", "origin", "HEAD"], served),
                      (["checkout", "--quiet", "-B", branch, commit], served),
                      (["update-ref", f"refs/remotes/origin/{branch}", commit], served),
                      (["symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{branch}"], served)):
        subprocess.run(["git", *argv], cwd=cwd, check=True, capture_output=True, timeout=ANSWER_S)


def door(argv: list[str], cwd: Path, env: dict[str, str]) -> tuple[float, dict, list[str]]:
    """The seconds from `argv`'s start to its `tools/list` answer, its `serverInfo` and its tools' names."""
    start = time.monotonic()
    server = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        requests = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                     "params": {"protocolVersion": PROTOCOL, "capabilities": {},
                                "clientInfo": {"name": "published-check", "version": "1"}}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        server.stdin.write("".join(json.dumps(request) + "\n" for request in requests))
        server.stdin.flush()
        answers = {}
        while len(answers) < 2:
            line = server.stdout.readline()
            if not line:
                said = server.stderr.read().strip()
                raise (Lagging if LAGGING.search(said) else Failed)(
                    f"{' '.join(argv[:3])}: the server ended before answering, exit {server.wait(5)}: {said[-600:]}")
            answer = json.loads(line)
            if answer.get("id") in (1, 2) and "error" in answer:
                raise Failed(f"{' '.join(argv[:3])}: the server answered "
                             f"{'initialize' if answer['id'] == 1 else 'tools/list'} with {refusal(answer['error'])}")
            if answer.get("id") in (1, 2):
                answers[answer["id"]] = answer
            if time.monotonic() - start > ANSWER_S:
                raise Failed(f"{' '.join(argv[:3])}: no answer within {ANSWER_S:.0f} s")
        elapsed = time.monotonic() - start
    finally:
        server.stdin.close()
        try:
            server.wait(10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(10)
    return elapsed, answers[1]["result"].get("serverInfo", {}), [tool["name"] for tool in
                                                               answers[2]["result"].get("tools", [])]


def started(version: str, argv: list[str], scratch: Path, uvx: str, links: list[str], limit: float,
            tessr: Path, branch: str, waiting: Waiting) -> None:
    """Step 3, then the warm measure."""
    served = scratch / "served"
    served_clone(served, branch)
    command = [uvx, *links, *argv[1:]]
    caches = iter(range(1, 1000))
    env = {}

    def stop() -> None:
        subprocess.run([str(tessr), "system", "engine", "stop"], cwd=served, capture_output=True, timeout=ANSWER_S,
                       env=clean_environment())

    def cold_start() -> tuple[float, dict, list[str]]:
        """The cold start on an empty uv cache of its own, a new one for each try."""
        env.clear()
        env.update({**clean_environment(), "UV_CACHE_DIR": str(scratch / f"uv-cache-{next(caches)}")})
        return door(command, served, env)

    try:
        cold, info, tools = waiting.tried(cold_start)
        if info.get("version") != version or not tools:
            raise Failed(f"the door named itself {info} and listed {tools}, not tessr {version} and its tools")
        say(f"the cloud plugin's door, cold (empty uv cache): tools/list answered in {cold:.2f} s, "
            f"{len(tools)} tools ({', '.join(tools)}), version {info['version']}")
        stop()
        warm, _, _ = door(command, served, env)
        say(f"the same, warm (uv cache filled, engine started again): {warm:.2f} s (measured, not judged)")
    finally:
        stop()
    if cold > limit:
        raise Failed(f"the cold start took {cold:.2f} s, over the {limit:.2f} s bound: a cloud session's first turn "
                     "would not see the door's tools")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tools/published_check.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("version")
    parser.add_argument("--find-links", type=Path, help="install from the wheels in this folder and no index")
    parser.add_argument("--limit-s", type=float, default=LIMIT_S)
    parser.add_argument("--uvx", default=shutil.which("uvx"))
    parser.add_argument("--index-wait-s", type=float, default=INDEX_WAIT_S)
    parser.add_argument("--index-retry-s", type=float, default=INDEX_RETRY_S)
    options = parser.parse_args(argv)
    try:
        if not options.uvx:
            raise Unrunnable("no uvx on PATH: install uv, or name it with --uvx")
        if options.find_links and not options.find_links.is_dir():
            raise Unrunnable(f"--find-links {options.find_links}: no such folder")
        links = ["--no-index", "--find-links", str(options.find_links.resolve())] if options.find_links else []
        command = pinned(options.version)
        branch = default_branch()
        say(f"the cloud plugin and {PROJECT_SERVERS} pin tessr=={options.version}")
        waiting = Waiting(options.version, options.index_wait_s, options.index_retry_s)
        with tempfile.TemporaryDirectory(prefix="tessr-published-check-") as scratch:
            tessr = installed(options.version, Path(scratch), links, waiting)
            started(options.version, command, Path(scratch), options.uvx, links, options.limit_s, tessr, branch,
                    waiting)
    except Unrunnable as error:
        say(f"cannot run: {error}")
        return 2
    except Failed as error:
        say(f"failed: {error}")
        return 1
    say(f"tessr {options.version} passes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
