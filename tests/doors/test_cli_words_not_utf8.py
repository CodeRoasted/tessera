"""A word of the command line that is not valid UTF-8, given to `tessr brief` or `tessr find`: the engine is there and
answers, so the word is refused as the caller's, never `E-ENGINE-UNREACHABLE` after the start deadline (UGD-20.2,
UG-19). Which code refuses it, and in which words, is not decided, so no test here names one."""

from __future__ import annotations

import os

import pytest

from support.brief import brief_repo
from support.world import shortened_client_waits
from tessr.foundation.errors import CATALOG

LATIN_1 = b"caf\xe9"
"""`café` as a Latin-1 terminal sends it: its last byte is no UTF-8."""
DEADLINE_SECONDS = 2.0
"""The client's start deadline here, so that a client which waits it out does so in seconds; the engine already runs."""


@pytest.mark.skipif(os.name == "nt", reason="a Windows command line is UTF-16, so no byte of it is invalid UTF-8")
@pytest.mark.parametrize("word", ["café", os.fsdecode(LATIN_1) if os.name != "nt" else ""],
                         ids=["UTF-8", "not UTF-8"])
@pytest.mark.parametrize("command", ["brief", "find"])
def test_a_word_that_is_not_utf8_is_refused_by_an_engine_that_answers(world, tmp_path, command, word):
    # refs: UGD-20.2, UG-19
    """The word names no Entry and no Registry, so both spellings are refused. The engine's log says that the request
    was answered the first time: a request sent again until the deadline leaves one traceback for each."""
    repo = brief_repo(world)
    assert world.tessr(repo, "status").code == 0
    waits = shortened_client_waits(tmp_path / "waits", DEADLINE_SECONDS)
    refused = world.tessr(repo, command, word, "--json", env=waits)
    error = refused.error()
    assert not error["code"].startswith("E-ENGINE-"), (refused.code, error)
    assert error["code"] in CATALOG and refused.code == CATALOG[error["code"]].exit, (refused.code, error)
    log = (repo / ".git/tessera/engine.log").read_text("utf-8")
    assert "Traceback" not in log, log[-2000:]
