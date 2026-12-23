"""AC-draft-bd6c7f-1's fixture, and what its tests read of it: a clone of a local bare remote, its ledgers fetched,
every file tracked, whose Registry `dec` holds `DEC-1` to `DEC-3` and whose Global registry (prefix `LEX`) declares the
name Ledger in `docs/lexicon.md`; `tessr check` exits 0 on it."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from support.appending import APPEND
from support.world import SRC, path_first, write_lf, write_sitecustomize

REGISTRIES = """\
schema = 15

[project]
name = "odd"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""
FILES = {
    "docs/dec/DEC-1.md": "# DEC-1 \u2014 One engine\n\nEvery side effect runs in one process.\n",
    "docs/dec/DEC-2.md": "# DEC-2 \u2014 One cache\n\nThe cache is derived.\n",
    "docs/dec/DEC-3.md": "# DEC-3 \u2014 One log\n\nThe log is appended.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | The allocation history. |\n",
    "notes.md": "Notes.\n",
}
MOVES = ".tessera/moves"
CONFIG = ".tessera/registries.toml"
NOT_UTF8 = os.fsdecode(b"caf\xe9") if os.name != "nt" else ""
"""`café` as a Latin-1 terminal sends it, its last byte no UTF-8, as Python holds it: `caf`, then a lone surrogate."""
SHOWN = "caf\\udce9"
"""`NOT_UTF8` as every refusal shows it: the byte escaped, in ASCII."""


def odd_repo(world) -> Path:
    """The fixture, built once per session and copied for each test (`World.from_template`); the copies share the bare
    remote, which no test here writes to."""
    return world.from_template("odd", "odd-inputs", _built)


def _built(world, name: str) -> Path:
    remote = world.seeded_remote(REGISTRIES, FILES)
    repo = world.clone(remote, name)
    for argv in (("adopt", "docs/dec", "--json"), ("system", "fetch"), ("check", "--json")):
        done = world.tessr(repo, *argv)
        assert done.code == 0, (argv, done.out, done.err)
    return repo


def odd_repo_of_its_own(world) -> Path:
    """The fixture built for this test alone, its bare remote too: for a test whose command writes to the remote."""
    return _built(world, "odd")


def noted(world, text: str, path: str = "notes.md") -> Path:
    """The fixture whose `path` holds `text`, committed."""
    repo = odd_repo(world)
    write_lf(repo / path, text)
    world.commit_all(repo, "an odd input")
    return repo


NINES = re.compile(r"9{9,}")


def digits_aside(value: Any) -> Any:
    """`value`, an answer's JSON, each run of 9 nines or more written `<n>`: two answers equal so say one thing of two
    numbers."""
    return json.loads(NINES.sub("<n>", json.dumps(value)))


def whole(error: dict[str, Any], nines: int) -> None:
    """`error`, the refusal of a number of `nines` nines, writes it whole: every run of nines of its `message` and of
    its `found` is that long, and `found` holds one. The runs are compared, not the token, whose leading zero `found`
    drops. A run is one nine or more, so a number cut to any length is seen."""
    runs = {key: [len(run) for run in re.findall("9+", error[key])] for key in ("message", "found")}
    assert runs["found"], f"found holds no nine: {error['found'][:200]}"
    assert {length for lengths in runs.values() for length in lengths} == {nines}, (nines, runs)


def one_error(result) -> dict[str, Any]:
    """The one error of a refused `--json` answer, whether the verb writes one object or a list of one."""
    error = result.error()
    errors = error if isinstance(error, list) else [error]
    assert len(errors) == 1, (result.code, errors)
    return errors[0]


def said(error: dict[str, Any]) -> str:
    """`error` as the text form prints it: the message shape's two lines."""
    return (f"tessr: error[{error['code']}]: {error['location']}: {error['message']}; expected {error['expected']}, "
            f"found {error['found']}.\n  next: {error['next']}")


REQUESTS_ENV = "TESSR_TEST_REQUESTS"
REQUESTS_SHIM = APPEND + """
import os as _odd_os
import sys as _odd_sys
if "tessr.engine.engine" in _odd_sys.orig_argv and _odd_os.environ.get("TESSR_TEST_REQUESTS"):
    import http.server as _odd_server
    _odd_parsed = _odd_server.BaseHTTPRequestHandler.parse_request

    def _odd_counted(self):
        parsed = _odd_parsed(self)
        _append(_odd_os.environ["TESSR_TEST_REQUESTS"], self.requestline + "\\n")
        return parsed

    _odd_server.BaseHTTPRequestHandler.parse_request = _odd_counted
"""
"""An engine process under this writes the first line of each request it reads to the file `REQUESTS_ENV` names, before
it serves the request: what a client sent, whatever became of the answer. It wraps the standard library's own reader."""
WAITS_SHIM = """
import tessr.doors.client as _odd_client
_odd_client.START_TIMEOUT_SECONDS = _odd_client.LOCK_WAIT_SECONDS = 2.0
"""
"""The client's deadlines cut to 2 s, so that a client which sends a request again until its deadline fails in seconds.
No passing test waits for them."""


class Watched:
    """A world's `tessr` whose engine records the requests it reads (`REQUESTS_SHIM`), its client's deadlines 2 s."""

    def __init__(self, world, shim: str = "", env: dict[str, str] | None = None):
        self.world = world
        self.log = world.root / "requests"
        directory = world.root / "watched-shim"
        write_sitecustomize(directory, REQUESTS_SHIM + WAITS_SHIM + shim)
        self.env = {"PYTHONPATH": path_first(directory, str(SRC)), REQUESTS_ENV: str(self.log), **(env or {})}

    def tessr(self, repo: Path, *argv: str):
        """`tessr <argv>` in `repo`. A refusal of the harness (AC-2) quotes the command line: a word that is not UTF-8
        is escaped there, since pytest-xdist cannot send it to its controller and stops the whole run."""
        try:
            return self.world.tessr(repo, *argv, env=self.env)
        except AssertionError as refused:
            raise AssertionError(str(refused).encode("utf-8", "backslashreplace").decode("utf-8")) from None

    def requests(self, path: str = "") -> list[str]:
        """The requests the engine has read, each `<METHOD> <path>`; those of `path` alone when given."""
        lines = self.log.read_text("utf-8").splitlines() if self.log.exists() else []
        named = [line.rsplit(" ", 1)[0] for line in lines]
        return [name for name in named if not path or name.split(" ")[1] == path]


CLOSABLE = pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0,
                              reason="mode 0 stops neither root nor an account on Windows from reading a file")


@contextmanager
def closed(path: Path) -> Iterator[None]:
    """`path` at mode 0 while the block runs, then its first mode again."""
    mode = path.stat().st_mode & 0o777
    path.chmod(0)
    try:
        yield
    finally:
        path.chmod(mode)
