"""What the README and the User guide promise of a reader's machine (README, UG-1, UG-6.3, UG-17.3, UC-7.12): Tessera
sends nothing anywhere but to the repository's own remote, and keeps nothing outside the clone, the text of a prompt
included. AC-15 traces the commands that write; this traces the reads, the setup and the doors."""

from __future__ import annotations

import json
import re
import shutil
import sys

import pytest

from support.world import FORMS_REGISTRIES, run_bounded, write_lf

CONNECTED = re.compile(r'(?:connect|sendto)\(.*?sa_family=AF_INET6?.*?inet_(?:addr\("|pton\(AF_INET6, ")([^"]+)"')
MARKER = "zebra-quokka-1729"


@pytest.mark.skipif(sys.platform != "linux" or shutil.which("strace") is None,
                    reason="the trace is Linux's strace")
def test_the_reads_the_setup_and_the_doors_reach_the_engine_alone_and_leave_nothing_outside_the_clone(world):
    """The remote is a local repository, which git reaches with no connection: every address connected to or sent a
    datagram is the engine's, on the loopback. The home directory holds the bytes it held, and no file under the
    world holds the prompt's text."""
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clone = world.clone(remote, "clone")
    for argv in (("setup", "converge"), ("mint", "dec", "One")):
        assert world.tessr(clone, *argv).code == 0
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    prompt = world.root / "prompt.json"
    write_lf(prompt, json.dumps({"prompt": f"{MARKER} asks about DEC-1", "cwd": str(clone), "session_id": "s",
                                 "hook_event_name": "UserPromptSubmit"}))
    tessr = f"{sys.executable} -m tessr"
    commands = ["check", "brief DEC-1", "find dec one", "init --plan", "setup agents", f"system hint '{MARKER} asks about DEC-1'",
                f"system hint --hook claude-code < {prompt}", "system graph --json", "system engine stop"]
    script = world.root / "flow.sh"
    write_lf(script, "\n".join(["set -e", *(f"{tessr} {command} > /dev/null" for command in commands)]) + "\n")
    home = world.root / "home"

    def kept() -> dict[str, bytes]:
        return {str(path.relative_to(home)): path.read_bytes() for path in home.rglob("*") if path.is_file()}

    before = kept()
    trace = world.root / "trace.txt"
    ran = run_bounded(["strace", "-f", "-qq", "-e", "trace=connect,sendto", "-o", str(trace), "sh", str(script)],
                      cwd=clone, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    reached = {found[1] for found in CONNECTED.finditer(trace.read_text("utf-8", "replace"))}
    assert reached == {"127.0.0.1"}, f"connected to {sorted(reached)}"
    assert kept() == before, "a command wrote in the home directory"
    prompt.unlink()
    trace.unlink()
    script.unlink()
    holding = [str(path) for path in world.root.rglob("*") if path.is_file() and MARKER.encode() in path.read_bytes()]
    assert holding == [], f"the prompt's text was written: {holding}"
