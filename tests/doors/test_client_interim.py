"""ADR-3.3.4's exception, ADR-33.2.3 (AC-428): every door takes an interim answer it did not ask for, `102 Processing`
before the go-ahead or before a final status, and reads the final answer after it, as the engine sends one while a
foreign scope fetch receives bytes. The doors: the CLI, the commit hook, the LSP door, the MCP door and the Prompt hint,
each reaching the clone's real engine through a proxy that writes an interim answer, carrying the engine's proof, before
every status line the engine sends (`support.interjecting`). The client's own reading of interim answers, their proof
and the wait each restarts, is proved against a scripted engine (`support.scripted`)."""

from __future__ import annotations

import json
import sys
import time

import pytest

from support.brief import brief_repo
from support.check import shim
from support.hint import unhurried_hint
from support.interjecting import Interjecting
from support.lsp import Session, citations_of
from support.mcp import Mcp, declare_mcp
from support.scripted import WHOLE, Paced, Scripted
from support.unprinted import own_fields
from support.world import run_bounded, write_lf
from tessr.doors.client import Client
from tessr.foundation.errors import TesseraError
from tessr.foundation.wire import build_digest

INTERJECTED = 2
"""The interim answers the proxy writes before each status line: more than one, so a door that skips one and takes the
next as final fails."""


def proxied(world, repo):
    """The clone's engine started, then the interjecting proxy in front of it."""
    assert world.tessr(repo, "status").code == 0
    return Interjecting(repo, interjected=INTERJECTED)


def test_the_cli_takes_its_answer_after_interim_answers_it_did_not_ask_for(world):
    repo = brief_repo(world)
    direct = [world.tessr(repo, *argv) for argv in (("check", "--json"), ("brief", "DEC-2", "--json"))]
    proxy = proxied(world, repo)
    try:
        through = [world.tessr(repo, *argv) for argv in (("check", "--json"), ("brief", "DEC-2", "--json"))]
    finally:
        proxy.close()
    assert [(one.code, one.out) for one in through] == [(one.code, one.out) for one in direct], through
    assert proxy.written >= 2 * INTERJECTED, f"the proxy wrote {proxy.written} interim answers: it was not in the path"


def test_the_commit_hook_takes_its_answer_after_interim_answers(world, tmp_path):
    repo = brief_repo(world)
    environment = shim(tmp_path)
    assert world.tessr(repo, "setup", "hooks", env=environment).code == 0
    write_lf(repo / "docs/notes.md", "See DEC-2.\n")
    world.git(repo, "add", "docs/notes.md")
    proxy = proxied(world, repo)
    try:
        done = run_bounded(["git", "commit", "-q", "-m", "notes cite DEC-2"], cwd=repo,
                           env={**world.env, **environment}, capture_output=True, encoding="utf-8")
    finally:
        proxy.close()
    assert done.returncode == 0, done.stdout + done.stderr
    assert any(b"/v1/check" in line for line in proxy.requests), f"the hook asked no check: {proxy.requests}"
    assert proxy.written >= INTERJECTED, "the proxy wrote no interim answer"


def test_the_lsp_door_takes_its_answer_after_interim_answers(world):
    repo = brief_repo(world)
    path, line, column, address = citations_of(repo)[0]
    session = Session(world, repo)
    direct = session.request("textDocument/hover", session.at(path, line, column + 1))
    proxy = proxied(world, repo)
    try:
        through = session.request("textDocument/hover", session.at(path, line, column + 1))
    finally:
        proxy.close()
    session.close()
    assert direct is not None and through == direct, (address, through, direct)
    assert proxy.written >= INTERJECTED, "the proxy wrote no interim answer"


def test_the_mcp_door_takes_its_answer_after_interim_answers(world):
    repo = brief_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    direct = session.tool("resolve", {"address": "DEC-2"})
    proxy = proxied(world, repo)
    try:
        through = session.tool("resolve", {"address": "DEC-2"})
    finally:
        proxy.close()
    assert session.close() == 0
    assert not through.get("isError") and through == direct, (through, direct)
    assert proxy.written >= INTERJECTED, "the proxy wrote no interim answer"


def test_the_prompt_hint_takes_its_answer_after_interim_answers(world):
    """The hint door as Claude Code runs it, its engine warm and its deadline lifted (`unhurried_hint`): what it
    prints after the interim answers is the property, not how soon a loaded machine lets it print."""
    repo = brief_repo(world)
    assert world.tessr(repo, "system", "hint", "warm the DEC-2 tables").code == 0
    prompt = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-2 say"}).encode("utf-8")
    proxy = proxied(world, repo)
    try:
        proc = run_bounded([sys.executable, "-m", "tessr", "system", "hint", "--hook", "claude-code"], cwd=repo,
                           env={**world.env, **unhurried_hint(world)}, input=prompt, capture_output=True)
    finally:
        proxy.close()
    assert proc.returncode == 0 and b"DEC-2" in proc.stdout, (proc.stdout, proc.stderr)
    assert proxy.written >= INTERJECTED, "the proxy wrote no interim answer"


# -- the client against a scripted engine ------------------------------------------------------------------------------

PROCESSING = b"HTTP/1.1 102 Processing\r\n\r\n"
BOUND = 1.0
"""The answer bound of the scripted engine in the wait tests, in seconds."""


@pytest.mark.parametrize("path", ["/v1/check", "/v1/sync"])
def test_interim_answers_before_the_final_status_are_skipped_whatever_the_request(world, path):
    repo = world.repo("interim")
    engine = Scripted(repo, build_digest(), [Paced([(0.0, PROCESSING), (0.0, PROCESSING), (0.0, WHOLE)])])
    try:
        answer = Client(repo).request("POST", path, {"plan": False})
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}), answer
    assert len(engine.paths) == 1, f"the request was sent again: {engine.paths}"


def test_the_wait_starts_again_with_each_interim_answer(world):
    """Interim answers every 0.6 s for 3 s, under an answer bound of 1 s: the request is answered, three bounds past
    its sending."""
    repo = world.repo("interim")
    parts = [(0.6, PROCESSING)] * 5 + [(0.6, WHOLE)]
    engine = Scripted(repo, build_digest(), [Paced(parts)], answer_seconds=BOUND)
    try:
        began = time.monotonic()
        answer = Client(repo).request("POST", "/v1/fetch", {"plan": False})
        took = time.monotonic() - began
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}) and took >= 3 * BOUND, (answer, took)


def test_no_answer_within_the_bound_of_the_last_interim_answer_is_lost(world):
    repo = world.repo("interim")
    engine = Scripted(repo, build_digest(), [Paced([(0.3, PROCESSING), (0.3, PROCESSING)], hold=True)],
                      answer_seconds=BOUND)
    try:
        began = time.monotonic()
        with pytest.raises(TesseraError) as lost:
            Client(repo).request("POST", "/v1/fetch", {"plan": False})
        took = time.monotonic() - began
    finally:
        engine.stop()
    error = lost.value.diagnostics[0].to_json()
    assert error["code"] == "E-ENGINE-LOST", error
    assert error["found"] == ("no answer within 1 seconds of the last interim answer, 2 interim answers in all"), error
    assert 0.6 + BOUND <= took < 0.6 + 3 * BOUND, f"lost {took:.2f} s after sending, the last interim at 0.6 s"


def test_an_interim_answer_without_the_proof_after_the_go_ahead_is_a_lost_answer(world):
    repo = world.repo("interim")
    engine = Scripted(repo, build_digest(), [Paced([(0.0, PROCESSING), (0.0, WHOLE)], proved=False)])
    try:
        with pytest.raises(TesseraError) as lost:
            Client(repo).request("POST", "/v1/sync", {"plan": False})
    finally:
        engine.stop()
    error = lost.value.diagnostics[0].to_json()
    assert error["code"] == "E-ENGINE-LOST" and error["found"] == (
        "an interim answer (status 102) without the engine's proof, after a go-ahead that carried it"), error


def test_an_interim_answer_before_the_go_ahead_is_skipped(world):
    repo = world.repo("interim")
    engine = Scripted(repo, build_digest(), [WHOLE], ahead=[PROCESSING, PROCESSING])
    try:
        answer = Client(repo).request("POST", "/v1/sync", {"plan": False})
    finally:
        engine.stop()
    assert answer == (200, {"answered": True}) and engine.go_aheads == [0], (answer, engine.go_aheads)
    assert [own_fields(body) for body in engine.bodies] == [{"plan": False}], engine.bodies


def test_an_interim_answer_without_the_proof_before_the_go_ahead_is_a_peer_that_is_not_the_engine(world, monkeypatch):
    """No body is sent past it: the request counts as not sent, is sent again within the start deadline, and fails
    `E-ENGINE-UNREACHABLE` naming the answers that did not prove the key."""
    import tessr.doors.client as client

    monkeypatch.setattr(client, "START_TIMEOUT_SECONDS", 1.0)
    repo = world.repo("interim")
    engine = Scripted(repo, build_digest(), [WHOLE] * 10_000, ahead=[PROCESSING], ahead_proved=False,
                      hang_ups=range(10_000))
    try:
        with pytest.raises(TesseraError) as refused:
            Client(repo).request("POST", "/v1/sync", {"plan": False})
    finally:
        engine.stop()
    error = refused.value.diagnostics[0].to_json()
    assert error["code"] == "E-ENGINE-UNREACHABLE" and "did not prove the engine's key" in error["found"], error
    assert engine.bodies and not any(engine.bodies), f"a body was sent past an unproven interim answer: {engine.bodies[:3]}"
