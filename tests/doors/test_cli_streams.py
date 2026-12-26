"""The CLI's standard output and error are UTF-8 with LF line ends whatever the locale's code page (AC-188): a
title outside the code page prints, and a piped `--json` is UTF-8 holding it. The code page is forced
with PYTHONIOENCODING, which every OS honours, so the guard runs on Linux too.

A refusal prints the one message shape on standard error, whatever git's text it quotes: its error line, then its
`next:`
line, and no line between them even when git's words span several lines."""

from __future__ import annotations

import io
import json
import os
import re
import sys

from support.world import FORMS_REGISTRIES, local_repo_with, run_bounded
from tessr.doors import cli

TITLE = "Use → Postgres 中"
CODE_PAGE = {"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}


def test_a_title_outside_the_code_page_prints_as_utf8(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n"})
    minted = world.tessr(repo, "mint", "dec", TITLE, "--json", env=CODE_PAGE)
    assert minted.code == 0 and minted.json()["id"] == "DEC-2", f"exit {minted.code}: {minted.out}{minted.err}"
    listed = world.tessr(repo, "status", "dec", "--json", env=CODE_PAGE)
    assert listed.code == 0, f"exit {listed.code}: {listed.err}"
    titles = [entry["title"] for entry in json.loads(listed.out)["entries"]]
    assert TITLE in titles, f"list --json under cp1252 lost the title: {titles}"
    human = world.tessr(repo, "status", "dec", env=CODE_PAGE)
    assert human.code == 0 and TITLE in human.out and "\r" not in human.out, repr(human.out)
    refused = world.tessr(repo, "resolve", "DEC-9", env=CODE_PAGE)
    assert refused.code == 1 and refused.err.startswith("tessr: error[") and "\r" not in refused.err, repr(refused.err)


def test_a_refusal_quoting_git_on_several_lines_prints_the_one_shape(world):
    remote = world.seeded_remote(FORMS_REGISTRIES)
    clone = world.clone(remote, "clone")
    remote.rename(remote.with_name("remote-away.git"))
    world.clones.append(clone)
    argv = [sys.executable, "-m", "tessr", "mint", "dec", "Offline"]
    found = run_bounded([*argv, "--json"], cwd=clone, env=world.env, capture_output=True)
    error = json.loads(found.stdout)["error"]
    assert error["code"] == "E-ALLOC-REMOTE" and error["found"].count(" | ") >= 2 and "\n" not in error["found"], \
        f"git's lines are joined on one: {error}"
    human = run_bounded(argv, cwd=clone, env=world.env, capture_output=True)
    lines = human.stderr.decode("utf-8").splitlines()
    assert human.returncode == 2 and len(lines) == 2, f"exit {human.returncode}, stderr lines {lines}"
    assert re.fullmatch(r"tessr: error\[E-ALLOC-REMOTE\]: origin: .+; expected .+, found .+[^.]\.", lines[0]), lines[0]
    assert lines[1].startswith("  next: "), lines[1]


def test_an_unbuffered_standard_output_stays_unbuffered_once_a_reader_may_leave(monkeypatch):
    """Under `python -u` or `PYTHONUNBUFFERED` the text layer writes each print straight to the descriptor. The
    wrapper that survives a reader who leaves keeps that: what is written reaches the pipe at once, with no flush and
    no line end, as a person who asked for unbuffered output watches it."""
    read, write = os.pipe()
    try:
        monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.FileIO(write, "w", closefd=False), write_through=True))
        monkeypatch.setattr(sys, "stderr", io.StringIO())
        cli._reader_may_leave()
        assert type(sys.stdout.buffer) is cli._ReaderMayLeave, type(sys.stdout.buffer)
        sys.stdout.write("no line end")
        os.set_blocking(read, False)  # an empty pipe raises at once, on Windows too, where select takes sockets alone
        try:
            reached = os.read(read, 64)
        except BlockingIOError:
            reached = b""
        assert reached == b"no line end", f"the write waited in a buffer: the pipe held {reached!r}"
    finally:
        os.close(read)
        os.close(write)
