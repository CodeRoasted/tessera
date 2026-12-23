"""A word of the command line that is not UTF-8 is refused `E-CLI-USAGE` before the parser reads the line and before any
engine is asked, in every command but the two that a shell or a prompt runs (ADR-3.3.11)."""

from __future__ import annotations

import os

import pytest

from support.odd import NOT_UTF8, SHOWN, Watched, odd_repo, one_error, said
from tessr.doors.client import Client

pytestmark = pytest.mark.skipif(
    os.name == "nt", reason="a Windows command line is UTF-16, so no byte of it is invalid UTF-8")

REFUSAL = {"code": "E-CLI-USAGE", "location": "tessr", "message": "a word of the command line is not UTF-8",
           "expected": "words in UTF-8", "found": f'"{SHOWN}"', "next": "write the word in UTF-8"}
COMMANDS = pytest.mark.parametrize("argv", [
    ("brief", NOT_UTF8), ("find", NOT_UTF8, "x"), ("find", "dec", NOT_UTF8), ("resolve", NOT_UTF8),
    ("mint", "dec", NOT_UTF8), ("adopt", NOT_UTF8), ("explain", NOT_UTF8), ("kb", "verify", NOT_UTF8),
    ("frob", NOT_UTF8)], ids=lambda argv: " ".join("W" if word == NOT_UTF8 else word for word in argv))
FORMS = pytest.mark.parametrize("form", [(), ("--json",)], ids=["text", "json"])


def refused_as_not_utf8(result) -> None:
    if result.out:
        error = one_error(result)
        assert (error["code"], error["found"]) == (REFUSAL["code"], REFUSAL["found"]), \
            f"{error['code']}: {error['message']}"
        assert {key: error.get(key) for key in REFUSAL} == REFUSAL
        assert (result.json()["exit"], result.err) == (1, "")
    else:
        assert result.err.startswith("tessr: error[E-CLI-USAGE]: tessr: a word"), result.err[:200]
        assert result.err.strip() == said(REFUSAL)
    assert result.code == 1


@FORMS
@COMMANDS
def test_a_word_that_is_not_utf8_is_refused_and_starts_no_engine(world, argv, form):
    # refs: AC-draft-bd6c7f-1
    repo = odd_repo(world)
    refused = Watched(world).tessr(repo, *argv, *form)
    assert bool(refused.out) == bool(form), (refused.out, refused.err)
    refused_as_not_utf8(refused)
    assert not (repo / ".git/tessera/engine.json").exists() and not Client(repo).engine_running(), "an engine started"
    assert world.engine_starts() == [], "an engine is starting"


@COMMANDS
def test_a_running_engine_receives_no_request_for_a_word_that_is_not_utf8(world, argv):
    # refs: AC-draft-bd6c7f-1
    """`status` is the control: the count sees a request that is sent."""
    repo, watched = odd_repo(world), Watched(world)
    assert watched.tessr(repo, "status").code == 0
    before = watched.requests()
    assert "GET /v1/status" in before, before
    refused = watched.tessr(repo, *argv, "--json")
    assert watched.requests() == before, "the refused command sent a request"
    refused_as_not_utf8(refused)


@pytest.mark.parametrize("argv, code", [(("brief", "café"), "E-BRIEF-TERM"), (("find", "café", "x"), None)],
                         ids=["brief", "find"])
def test_green_control_a_word_in_utf8_keeps_its_own_refusal(world, argv, code):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build: `café` in UTF-8 names nothing, and each command says so in its own words."""
    refused = Watched(world).tessr(odd_repo(world), *argv, "--json")
    error = one_error(refused)
    assert refused.code == 1 and error["message"] != REFUSAL["message"], error
    assert code is None or error["code"] == code, error


@pytest.mark.parametrize("argv", [("system", "complete", "--", NOT_UTF8),
                                  ("system", "complete", "--", "brief", NOT_UTF8),
                                  ("system", "hint", NOT_UTF8)], ids=["complete", "complete an operand", "hint"])
def test_green_control_the_two_exempt_commands_exit_0_on_a_word_that_is_not_utf8(world, argv):
    # refs: AC-draft-bd6c7f-1
    """Satisfied before the build, and what a refusal placed before every command would break: nothing is proposed."""
    done = Watched(world).tessr(odd_repo(world), *argv)
    assert (done.code, done.err) == (0, ""), (done.code, done.out, done.err)
    proposed = done.out.splitlines()[1 if argv[1] == "complete" else 0:]  # a completion's first line is its kind
    assert proposed == [], done.out
