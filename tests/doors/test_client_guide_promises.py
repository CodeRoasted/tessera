"""What the README and the User guide promise of a reader's machine (README, UG-1, UG-6.3, UG-17.3, UC-7.12): Tessera
sends nothing anywhere but to the repository's own remote, and keeps nothing outside the clone, the text of a prompt
included. AC-15 traces the commands that write; this traces the reads, the setup and the prompt hint's two hooks, and
starts neither the MCP door nor the language server."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys

import pytest

from support.world import FORMS_REGISTRIES, run_bounded, write_lf

CONNECTED = re.compile(r'(?:connect|sendto)\(.*?sa_family=AF_INET6?.*?inet_(?:addr\("|pton\(AF_INET6, ")([^"]+)"')
OPENED = re.compile(r'(?:open|openat|creat)\((?:[^,"]*<([^>]*)>, )?"([^"]*)"(?:, ([A-Z_|]+))?.*?\) = \d')
"""A file opened: the directory a relative path starts from, the path, and its flags (`creat` has none)."""
WRITING = ("O_WRONLY", "O_RDWR", "O_CREAT")
MARKER = "zebra-quokka-1729"


@pytest.mark.skipif(sys.platform != "linux" or shutil.which("strace") is None,
                    reason="the trace is Linux's strace")
def test_the_reads_the_setup_and_the_hint_hooks_reach_the_engine_alone_and_leave_nothing_outside_the_clone(world):
    """The remote is a local repository, which git reaches with no connection: every address connected to or sent a
    datagram is the engine's, on the loopback. Of the files opened for writing, by the commands, by git and by the
    engine, those still there at the end lie in the clone, wherever else they could have been, and none of the clone's
    holds the prompt's text."""
    clone = world.clone(world.seeded_remote(FORMS_REGISTRIES), "clone")
    for argv in (("setup", "converge"), ("mint", "dec", "One"), ("system", "engine", "stop")):
        assert world.tessr(clone, *argv).code == 0
    text = f"{MARKER} asks about DEC-1"
    prompt = world.root / "prompt.json"
    write_lf(prompt, json.dumps({"prompt": text, "cwd": str(clone), "session_id": "s",
                                 "hook_event_name": "UserPromptSubmit"}))
    commands = ["system hint --hook claude-code --session", f"system hint --hook claude-code < {prompt}",
                f"system hint '{text}'", "check", "brief DEC-1", "setup agents", "system engine stop"]
    script = "\n".join(["set -e", *(f"{sys.executable} -m tessr {command}" for command in commands)])
    trace = world.root / "trace.txt"
    ran = run_bounded(["strace", "-f", "-qq", "-y", "--seccomp-bpf", "-e", "trace=connect,sendto,open,openat,creat",
                       "-o", str(trace), "sh", "-c", script], cwd=clone, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert 'DEC-1 "One"' in ran.stdout, "no hint answered the prompt"
    traced = trace.read_text("utf-8", "replace")
    reached = {found[1] for found in CONNECTED.finditer(traced)}
    assert reached == {"127.0.0.1"}, f"connected to {sorted(reached)}"
    written = {os.path.normpath(os.path.join(start or clone, path)) for start, path, flags in OPENED.findall(traced)
               if not flags or any(flag in flags for flag in WRITING)}
    assert any(path.startswith(f"{clone}/") for path in written), "the trace saw no file written"
    own = (f"{clone}/", f"{world.root}/engine-starts/", "/dev/")
    left = sorted(path for path in written if not path.startswith(own) and os.path.exists(path))
    assert left == [], f"left outside the clone: {left}"
    holding = [str(path) for path in clone.rglob("*") if path.is_file() and MARKER.encode() in path.read_bytes()]
    assert holding == [], f"the prompt's text was written: {holding}"
