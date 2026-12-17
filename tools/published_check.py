"""The check of a release once PyPI holds it: what a stranger installs is the version released, and the cloud plugin's
MCP door, started as a cloud session starts it, answers within the host's first-turn wait.

    python3 tools/published_check.py <version> [--find-links DIR] [--limit-s SECONDS] [--uvx PATH]

Run from a clone of the default branch once the release pull request has merged, so this tree's cloud plugin pins
`<version>` (AC-588). It names each step and its measure, and stops at the first that fails:

1. **The pin.** `.claude/plugins/tessera-cloud/.claude-plugin/plugin.json` states `version` `<version>` and its one
   server runs `uvx --from tessr==<version> …`, and the project's server file `.mcp.json` declares that server, the
   same command and arguments (ADR-12.2).
2. **The install.** In a new virtual environment, `pip install --no-cache-dir tessr==<version>` installs it from the
   index, and `tessr --version` prints `tessr <version>, build ` and the build's digest.
3. **The door, cold.** In a scratch clone of this tree, the plugin's server command, run as the manifest states it
   with an empty uv cache of its own (a cloud session holds none), answers MCP `initialize` and `tools/list`, names
   itself at `<version>` and lists the door's tools, its `tools/list` answer within `--limit-s` of its start (2 s by
   default: a server that misses the host's first-turn wait never reaches the model). The time includes uv's
   resolution and download from the index. The same command run again on that cache, its engine stopped first so
   that it starts one as the cold run did, is measured and printed, never judged: the two differ by the download.

The scratch (the environment, the clone, the uv cache) is a temporary directory, removed at the end; the engine the
door started in the scratch clone is stopped first. Nothing outside it is written; the network is the package index
alone. `--find-links DIR` installs from the wheels in DIR and no index, which is how the tests rehearse it before
an upload. `--uvx` names the uvx to run, by default the one on PATH.

Exit 0: every step passes. Exit 1: a step fails, named. Exit 2: the check cannot run (no uvx, a bad argument)."""

from __future__ import annotations

import argparse
import json
import os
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


def installed(version: str, scratch: Path, links: list[str]) -> Path:
    """Step 2: the venv's `tessr`, once it prints `version`."""
    venv = scratch / "venv"
    env = clean_environment()
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, capture_output=True, timeout=ANSWER_S,
                   env=env)
    bin_dir = venv / ("Scripts" if os.name == "nt" else "bin")
    pip = subprocess.run([str(bin_dir / "python"), "-m", "pip", "install", "--quiet", "--no-cache-dir",
                          "--disable-pip-version-check", *links, f"tessr=={version}"],
                         capture_output=True, text=True, timeout=ANSWER_S, env=env)
    if pip.returncode != 0:
        raise Failed(f"pip install tessr=={version}: exit {pip.returncode}: {pip.stderr.strip()[-600:]}")
    tessr = bin_dir / f"tessr{'.exe' if os.name == 'nt' else ''}"
    told = subprocess.run([str(tessr), "--version"], capture_output=True, text=True, timeout=ANSWER_S,
                          env=env).stdout.strip()
    if not told.startswith(f"tessr {version}, build "):
        raise Failed(f"tessr --version printed {told!r}, not tessr {version}, build <digest>")
    say(f"installed in a new environment: {told}")
    return tessr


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
                raise Failed(f"{' '.join(argv[:3])}: the server ended before answering, exit {server.wait(5)}: "
                             f"{server.stderr.read().strip()[-600:]}")
            answer = json.loads(line)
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
    for answer in answers.values():
        if "error" in answer:
            raise Failed(f"{' '.join(argv[:3])}: the server answered an error: {answer['error']}")
    return elapsed, answers[1]["result"].get("serverInfo", {}), [tool["name"] for tool in
                                                               answers[2]["result"].get("tools", [])]


def started(version: str, argv: list[str], scratch: Path, uvx: str, links: list[str], limit: float,
            tessr: Path) -> None:
    """Step 3, then the warm measure."""
    served = scratch / "served"
    subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(REPO), str(served)], check=True,
                   capture_output=True, timeout=ANSWER_S)
    env = {**clean_environment(), "UV_CACHE_DIR": str(scratch / "uv-cache")}
    command = [uvx, *links, *argv[1:]]
    def stop() -> None:
        subprocess.run([str(tessr), "system", "engine", "stop"], cwd=served, capture_output=True, timeout=ANSWER_S,
                       env=clean_environment())

    try:
        cold, info, tools = door(command, served, env)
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
    options = parser.parse_args(argv)
    try:
        if not options.uvx:
            raise Unrunnable("no uvx on PATH: install uv, or name it with --uvx")
        if options.find_links and not options.find_links.is_dir():
            raise Unrunnable(f"--find-links {options.find_links}: no such folder")
        links = ["--no-index", "--find-links", str(options.find_links.resolve())] if options.find_links else []
        command = pinned(options.version)
        say(f"the cloud plugin and {PROJECT_SERVERS} pin tessr=={options.version}")
        with tempfile.TemporaryDirectory(prefix="tessr-published-check-") as scratch:
            tessr = installed(options.version, Path(scratch), links)
            started(options.version, command, Path(scratch), options.uvx, links, options.limit_s, tessr)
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
