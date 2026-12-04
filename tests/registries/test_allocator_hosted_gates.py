"""Proof of the gates of AC-475's hosted test (tests/registries/test_allocator_hosted.py) that run before it measures:
its git runs in the environment that launched the suite, never in the suite's sandbox of the test process, and a
`git ls-remote` that fails says how. Each case runs a pytest of its own, with the suite's conftest (`-p conftest`), over
a copy of the hosted test, launched from an environment whose `HOME` holds the launcher's git configuration.

The hosted remote is `https://127.0.0.1:<port>/hosted.git`, the port bound and never listening, so a connection to it is
refused at once. In the launcher's configuration, a `url.<bare>.insteadOf` sends that URL to a bare repository on disk:

- with that configuration, `git ls-remote` answers only in the launcher's environment, and the test goes on to its next
  gates. The TCP probe and git's version are replaced in the copy's module by a plugin (`STOP`): the probe answers 0 ms
  and the version is 2.45.0, so the test stops at its version gate, the first that needs no network;
- without it, `git ls-remote` is refused, and the skip names git's exit and its last line.

Determinism: no clock, no network beyond a refused connection to 127.0.0.1; git's answers alone decide each outcome."""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
from pathlib import Path

from support.world import COMMAND_SECONDS, REPO, WINDOWS_ENVIRONMENT, run_bounded, write_lf

HOSTED_TEST = REPO / "tests/registries/test_allocator_hosted.py"

STOP = '''\
import pytest


@pytest.fixture(autouse=True)
def stop_at_the_version_gate(request, monkeypatch):
    monkeypatch.setattr(request.module, "connect_ms", lambda host, port: 0.0)
    monkeypatch.setattr(request.module, "git_version", lambda env, cwd: ("git version 2.45.0", (2, 45)))
'''


def skip_reason(tmp_path: Path, rewrite: bool) -> str:
    """The skip reason the hosted test prints when the launcher's git configuration sends the remote to a bare
    repository on disk (`rewrite`), or does not."""
    bare = tmp_path / "bare.git"
    run_bounded(["git", "init", "-q", "--bare", str(bare)], check=True, capture_output=True)
    run = tmp_path / "run"
    run.mkdir()
    write_lf(run / "pytest.ini", "[pytest]\n")
    write_lf(run / "stop_at_the_version_gate.py", STOP)
    write_lf(run / "test_hosted.py", HOSTED_TEST.read_text("utf-8"))
    home = tmp_path / "launcher-home"
    home.mkdir()
    with socket.socket() as refusing:
        refusing.bind(("127.0.0.1", 0))
        url = f"https://127.0.0.1:{refusing.getsockname()[1]}/hosted.git"
        if rewrite:
            write_lf(home / ".gitconfig", f'[url "{bare.as_posix()}"]\n\tinsteadOf = {url}\n')
        env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join([str(run), str(REPO / "tests")]),
               "LANG": "C.UTF-8", "PYTHONUTF8": "1", "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_TERMINAL_PROMPT": "0", "TESSR_HOSTED_REMOTE": url,
               **{name: os.environ[name] for name in WINDOWS_ENVIRONMENT if name in os.environ}}
        ran = subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", "-p", "stop_at_the_version_gate",
                              "-p", "no:cacheprovider", "-rs", f"--basetemp={tmp_path / 'basetemp'}",
                              "test_hosted.py"],
                             cwd=run, env=env, capture_output=True, encoding="utf-8", timeout=COMMAND_SECONDS)
    told = ran.stdout + ran.stderr
    assert ran.returncode == 0 and "1 skipped" in ran.stdout, told
    found = re.search(r"^SKIPPED \[1\] test_hosted\.py:\d+: (.*)$", ran.stdout, re.MULTILINE)
    assert found, told
    return found.group(1)


def test_the_hosted_test_s_git_reads_the_launcher_s_configuration(tmp_path: Path):
    reason = skip_reason(tmp_path, rewrite=True)
    assert reason.startswith("git version 2.45.0 is older than git 2.46"), reason


def test_a_refused_ls_remote_skips_naming_git_s_exit(tmp_path: Path):
    reason = skip_reason(tmp_path, rewrite=False)
    assert re.match(r"git ls-remote https://127\.0\.0\.1:\d+/hosted\.git exited [1-9]\d*: \S", reason), reason
    assert "within" not in reason, reason
