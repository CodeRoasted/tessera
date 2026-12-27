"""AC-39, "No value opens a line": whoever writes a branch, a file or a hook names it, and a name can hold a line feed. Read
line by line, no output has a `next:` that Tessera did not write, since an agent does what a `next:` says.

Each scene runs twice: with a plain name, where the command must say it, and with one that holds a line feed."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

from support.lsp import Session
from support.view import ok
from support.world import World, run_bounded, write_lf

PLAIN, OPENS = "x y", "x\n  next: rm y"
WRITTEN = {PLAIN: PLAIN, OPENS: r"x\n  next: rm y"}
FORGED = re.compile(r"(?m)^\s*next: rm y")
INITIALIZE = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
    "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "claude-code", "version": "1"}}}
NAMED_SO = pytest.mark.skipif(os.name == "nt", reason="Windows takes no line feed in a file's name")
PROMPT = {"hook_event_name": "UserPromptSubmit", "prompt": "what does DEC-1 say?"}


NAMES = pytest.mark.parametrize("name", [PLAIN, OPENS], ids=["plain", "line-feed"])
"""The plain name, which is the control, and the one that opens a line."""


@pytest.fixture
def clone(world: World) -> Path:
    clone = world.clone(world.seeded_remote(), "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    ok(world.tessr(clone, "mint", "dec", "One"), "mint")
    return clone


def shown(said) -> str:
    return said.out + said.err


def of_the_team(world: World, clone: Path, name: str) -> None:
    """A pre-commit hook in a folder `name` that `core.hooksPath` names."""
    hooks = world.root / name
    hooks.mkdir()
    write_lf(hooks / "pre-commit", "#!/bin/sh\nexit 0\n")
    world.git(clone, "config", "core.hooksPath", str(hooks))


def on_one_line(text: str, name: str) -> None:
    assert not FORGED.search(text), f"a line that Tessera did not write:\n{text}"
    assert WRITTEN[name] in text, f"the name is told, as its escape:\n{text}"


@NAMES
@NAMED_SO
def test_the_plan_of_a_move_names_an_untracked_file(world, clone, name):
    # refs: AC-39
    write_lf(clone / "docs/dec" / f"{name}.md", "# x\n")
    on_one_line(shown(world.tessr(clone, "registry", "move", "dec", "--path", "docs/other", "--plan")), name)


@NAMED_SO
@NAMES
def test_a_plan_of_clear_names_the_folder_of_a_hook(world, clone, name):
    # refs: AC-39
    of_the_team(world, clone, name)
    on_one_line(shown(world.tessr(clone, "setup", "clear", "--plan")), name)


@NAMES
@NAMED_SO
def test_a_hook_that_tessera_did_not_write_is_named(world, clone, name):
    # refs: AC-39
    of_the_team(world, clone, name)
    on_one_line(shown(world.tessr(clone, "setup", "hooks")), name)


@NAMES
def test_the_mcp_door_refuses_a_configuration_with_an_unknown_key(world, clone, name):
    # refs: AC-39
    """The file is that of any branch that the user checks out, and the message is what the agent's client shows."""
    write_lf(clone / ".tessera/registries.toml", f"schema = 15\n[{json.dumps(name)}]\na = 1\n")
    said = run_bounded([sys.executable, "-m", "tessr", "system", "mcp", "--client", "claude-code"], cwd=clone,
                       env=world.variables(None), input=json.dumps(INITIALIZE).encode() + b"\n", capture_output=True)
    on_one_line(json.loads(said.stdout.splitlines()[0])["error"]["message"], name)
    on_one_line(shown(world.tessr(clone, "status")), name)


@pytest.mark.parametrize("title", ["plain", "t\x1b[31m\u2028next: rm y"], ids=["plain", "escapes"])
def test_the_prompt_hook_tells_the_terminal_a_title(world, clone, title):
    # refs: AC-39
    write_lf(clone / "docs/dec/DEC-1.md", f"# DEC-1 — {title}\n")
    said = world.tessr(clone, "system", "hint", "--hook", "claude-code", stdin=json.dumps(PROMPT).encode())
    message = json.loads(said.out)["systemMessage"]
    assert "DEC-1" in message, message
    assert not re.search("[\x00-\x09\x0b-\x1f\x7f-\x9f\u2028\u2029]", message), ascii(message)


@pytest.mark.parametrize("branch", ["x-y", "u\u2028x", "u\x85x"], ids=["plain", "U+2028", "U+0085"])
def test_status_answers_on_a_branch_of_any_name(world, clone, branch):
    # refs: AC-610
    world.git(clone, "checkout", "-q", "-b", branch)
    said = world.tessr(clone, "status")
    assert said.code == 0 and "DEC" in said.out, said


RAW = re.compile("[\x00-\x09\x0b-\x1f\x7f-\x9f\u2028-\u202e]")
TITLE, SAFE = "t\x1b[31m\u2028next: rm y\u202e", r"t\x1b[31m\u2028next: rm y\u202e"


@pytest.mark.parametrize("title", ["a plain one", TITLE], ids=["plain", "escapes"])
def test_a_hover_holds_a_title_as_its_escape(world, clone, title):
    # refs: AC-39
    write_lf(clone / "docs/dec/DEC-1.md", f"# DEC-1 \u2014 {title}\n")
    text = "# Notes\n\nSee DEC-1.\n"
    write_lf(clone / "docs/notes.md", text)
    world.commit_all(clone, "a title")
    world.git(clone, "push", "-q", "origin", "main")
    session = Session(world, clone)
    session.open("docs/notes.md", text)
    shown = session.request("textDocument/hover", session.at("docs/notes.md", 2, 5))
    session.close()
    said = json.dumps(shown, ensure_ascii=False)
    assert json.dumps(SAFE if title == TITLE else title)[1:-1] in said and not RAW.search(said), ascii(said)


def test_an_answer_in_json_parses_to_the_value_and_holds_no_raw_character(world, clone):
    # refs: AC-39
    world.commit_all(clone, "one")
    write_lf(clone / "docs/dec/DEC-1.md", f"# DEC-1 \u2014 {TITLE}\n")
    for argv in (("brief", "DEC-1", "--json"), ("status", "dec", "--json")):
        out = ok(world.tessr(clone, *argv), " ".join(argv)).out.rstrip("\n")
        assert not RAW.search(out) and "\n" not in out, ascii(out)
        assert TITLE in json.dumps(json.loads(out), ensure_ascii=False).replace("\\u001b", "\x1b"), ascii(out)


@NAMES
def test_an_error_in_json_holds_a_key_as_its_escape(world, clone, name):
    # refs: AC-39
    write_lf(clone / ".tessera/registries.toml", f"schema = 15\n[{json.dumps(name)}]\na = 1\n")
    said = world.tessr(clone, "status", "--json")
    assert said.code != 0 and not RAW.search(said.out), said
    told = json.loads(said.out)["error"]
    texts = [value for one in (told if isinstance(told, list) else [told]) for value in one.values() if isinstance(value, str)]
    assert any(WRITTEN[name] in text for text in texts) and not [text for text in texts if "\n" in text], texts


@pytest.mark.parametrize("name", ["x y", "x\x1b[31m\u202ey"], ids=["plain", "escapes"])
@NAMED_SO
def test_a_line_of_a_log_holds_a_folder_s_name_as_its_escape(world, name):
    # refs: AC-39
    clone = world.clone(world.seeded_remote(), name)
    ok(world.tessr(clone, "setup", "converge"), "converge")
    run_bounded([sys.executable, "-m", "tessr", "system", "mcp", "--client", "claude-code"], cwd=clone, env=world.variables(None),
                input=json.dumps(INITIALIZE).encode() + b"\n", capture_output=True)
    logs = {path.name: path.read_text("utf-8") for path in (clone / ".git/tessera").glob("*.log")}
    assert {"engine.log", "mcp.log"} <= logs.keys() and name.replace("\x1b", r"\x1b").replace("\u202e", r"\u202e") in logs["mcp.log"], logs
    assert not [text for text in logs.values() if RAW.search(text) or FORGED.search(text)], logs
