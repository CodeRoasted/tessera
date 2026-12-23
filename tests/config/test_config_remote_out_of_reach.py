"""UG-1.3: exit 2 says that Tessera could not judge because the remote is out of reach, and that no file of the user's is
wrong. Tessera asks the remote for its default branch in a clone that records no HEAD for it, or holds no ref of it, and
a remote that does not answer there ends the command. A remote that answers, and names a branch the clone does not
hold, is another case and is not here: tests/config/test_config_remote_head.py holds it."""

from __future__ import annotations

import http.server
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.remotes import Silent
from support.world import refusing_port, write_lf, write_sitecustomize

exits_one = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "E-CONFIG-SOURCE exits 1 whatever its cause, a remote that does not answer included, where UG-1.3 says 2"))

SHORT = "import tessr.config.config\ntessr.config.config.ASK_SECONDS = 0.5\n"
"""A `sitecustomize` that gives a remote half a second to answer, not 5: the wait is not what is judged."""
JUDGING = (("check",), ("check", "--tree", "staged"), ("status",), ("sync",), ("sync", "--plan"),
           ("mint", "dec", "A title"), ("mint", "dec", "A title", "--provisional"), ("adopt", "docs/dec"),
           ("setup", "converge"), ("setup", "converge", "--plan"), ("setup", "validate"), ("draft", "start"),
           ("system", "fetch"), ("system", "pre-commit"))
"""One run for each way a command reads the Default branch: judge, list, grant, draft, converge, fetch, the hook."""


@contextmanager
def refused_port() -> Iterator[str]:
    with refusing_port() as port:
        yield f"git://127.0.0.1:{port}/origin.git"


@contextmanager
def silent() -> Iterator[str]:
    listener = Silent()
    try:
        yield listener.url("git")
    finally:
        listener.close()


class Unauthorized(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="origin"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *_args) -> None:
        pass


@contextmanager
def credentials_refused() -> Iterator[str]:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Unauthorized)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/origin.git"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(10)


def no_head_recorded(world) -> tuple[Path, Path]:
    """The remote, and a clone that holds its `main` and records no HEAD for it."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    world.git(clone, "remote", "set-head", "origin", "--delete")
    return remote, clone


def exits(world, repo: Path, *commands: tuple[str, ...]) -> dict[str, tuple[int, str]]:
    """Each command's exit code and the code of its error. A command that is not refused at all ends in `pytest.fail`,
    which the marks do not expect."""
    found = {}
    for argv in commands:
        result = world.tessr(repo, *argv)
        said = result.out + result.err
        if "error[E-" not in said:
            pytest.fail(f"{argv} is not refused: {said}")
        found[" ".join(argv)] = (result.code, said.partition("error[")[2].partition("]")[0])
    return found


def all_two(found: dict[str, tuple[int, str]]) -> None:
    wrong = {command: ended for command, ended in found.items() if ended[0] != 2}
    assert not wrong, f"exit 1 for a remote out of reach: {wrong}"


@exits_one
def test_a_deleted_remote_ends_every_command_with_exit_2_in_a_clone_that_records_no_head(world):
    remote, clone = no_head_recorded(world)
    remote.rename(remote.with_name("away.git"))
    write_lf(clone / "staged.txt", "a change for the hook\n")
    world.git(clone, "add", "staged.txt")
    all_two(exits(world, clone, *JUDGING))


@exits_one
@pytest.mark.parametrize("remote_that", [refused_port, silent, credentials_refused],
                         ids=["refuses the connection", "never answers", "refuses the credentials"])
def test_a_remote_over_the_network_out_of_reach_ends_check_with_exit_2(world, tmp_path, remote_that):
    """The three ends git gives another wording or none: a connection refused, a wait that ran out, a login asked."""
    _, clone = no_head_recorded(world)
    write_sitecustomize(tmp_path / "short", SHORT)
    world.env["PYTHONPATH"] = f"{tmp_path / 'short'}:{world.env['PYTHONPATH']}"
    with remote_that() as url:
        world.git(clone, "config", "http.proxy", "")
        world.git(clone, "remote", "set-url", "origin", url)
        all_two(exits(world, clone, ("check",)))


@exits_one
def test_a_remote_never_fetched_and_out_of_reach_ends_every_command_with_exit_2(world):
    """The clone holds no ref of the remote: another refusal than the one of a clone that holds its branches."""
    remote, clone = no_head_recorded(world)
    world.git(clone, "remote", "remove", "origin")
    world.git(clone, "remote", "add", "origin", str(remote.with_name("missing.git")))
    write_lf(clone / "staged.txt", "a change for the hook\n")
    world.git(clone, "add", "staged.txt")
    all_two(exits(world, clone, *JUDGING))


@exits_one
def test_init_with_a_remote_out_of_reach_exits_2_and_writes_nothing(world):
    """The first command a user runs, in a repository made by `git init` and `git remote add`."""
    repo = world.repo("new")
    write_lf(repo / "README.md", "# New\n")
    world.commit_all(repo, "first commit")
    world.git(repo, "remote", "add", "origin", str(world.root / "missing.git"))
    found = exits(world, repo, ("init", "--defaults"))
    assert world.git(repo, "status", "--porcelain") == ""
    all_two(found)
