"""One hostile text in every place that a repository gives a stranger beside its configuration, the moves file, the ignore
list, the names of files, headings, links and declared names, and in the operands of commands: whatever a command prints, no word
of it stands in a `next:` outside a quoted operand (ADR-draft-32c1f8-13.2.10). `tests/config` holds the same of the configuration."""

from __future__ import annotations

import json
import os

import pytest

from support.rewritten import REGISTRIES
from support.strangers import HOSTILE, MARK, loose, unprinted
from support.world import World, local_repo_with, run_bounded, write_lf

GLOBAL = """
[global]
key = "names"
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
ID, BODY = "DEC-1", "0" * 40
FOREIGN = "xx::" + ID
"""An Address of a scope that nothing declares, in two pieces: this repository reads its own tests for citations."""
MOVES = ("retire\t{}\t1", "retire\tDEC-1\t1\t{}\t{}", "retire-name\t{}\t1\tVault", "retire-name\tVault\t1\t{}", "release-name\t{}\t1",
         "restore\t{}\t1", "relink\t{}\tdocs/dec/DEC-1.md", "relink\tDEC-1\t{}", "confirm\t{}\tA\tA\t" + BODY,
         "confirm\tDEC-1.1\t{}\t{}\t" + BODY, "section\t{}\tA\tDEC-1.2\tA\t" + BODY, "section\tDEC-1.1\t{}\tDEC-1.2\t{}\t" + BODY,
         "section\tDEC-1.1\tA\t{}\tA\t" + BODY, "released\t{}\tDEC-1", "released\tDEC-9\t{}", "draft\tDEC-draft-0a1b2c-1\t{}",
         "draft\t{}\tdocs/dec/x.md", "adopt\t{}", "{}")
"""The kinds of lines of the moves file, the text in each field that a stranger writes."""


def steps(world: World, repo, *argv: str) -> list[str]:
    """Each `next:` that a command prints, as text and in its `--json`, and nothing that a line cannot show."""
    env = {**world.env, "GIT_EDITOR": "false"}
    done = run_bounded(["tessr", *argv], cwd=repo, env=env, capture_output=True)
    text = (done.stdout + b"\n" + done.stderr).decode("utf-8", "surrogateescape")
    assert "Traceback" not in text and "E-ENGINE-INTERNAL" not in text, (argv, text[:1500])
    assert argv[0] == "brief" or not unprinted(done.stdout + done.stderr), (argv, done)
    out = [line.partition("next: ")[2] for line in text.split("\n") if line.lstrip().startswith("next: ")]
    answer = run_bounded(["tessr", *argv, "--json"], cwd=repo, env=env, capture_output=True).stdout.decode("utf-8")
    todo = [json.loads(answer)] if answer.startswith(("{", "[")) else []
    while todo:
        held = todo.pop()
        if isinstance(held, dict):
            for key, value in held.items():
                out += [value] if key in ("next", "apply") and isinstance(value, str) else []
                todo.append(value)
        elif isinstance(held, list):
            todo += held
    return out


def judged(world: World, repo, commands: tuple[tuple[str, ...], ...], least: int) -> None:
    told = [(argv, step) for argv in commands for step in steps(world, repo, *argv)]
    wrong = [(argv, step) for argv, step in told if loose(step)]
    assert len(told) >= least, f"{len(told)} next lines: the premise"
    assert not wrong, f"{len(wrong)} of {len(told)}: " + "\n".join(map(repr, wrong[:12]))


@pytest.fixture
def repo(world):
    return local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\n- Alpha.\n- Beta.\n",
                                   "docs/names.md": "# Names\n\n| Name | Meaning |\n|---|---|\n| Vault | a thing |\n"},
                           REGISTRIES + GLOBAL)


def test_no_word_of_a_text_in_the_moves_file_or_the_ignore_list_is_a_word_of_a_next(world, repo):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    kept = [text for text in HOSTILE if text.isprintable()]
    write_lf(repo / ".tessera/moves", "".join(line.replace("{}", text) + "\n" for text in kept for line in MOVES))
    judged(world, repo, (("check",), ("status",), ("fix", "--plan"), ("sync",)), 20)
    (repo / ".tessera/moves").unlink()
    items = "".join(f'[[ignore]]\ncode = {json.dumps(code)}\npath = {json.dumps(path)}\naddress = {json.dumps(address)}\n'
                    f'reason = {json.dumps(text)}\n\n' for text in HOSTILE for code, path, address in (
                        (text, "a.md", ID), ("E-CITE-UNKNOWN", text, ID), ("E-CITE-UNKNOWN", "a.md", text), ("E-LINK-TARGET", text, text)))
    write_lf(repo / ".tessera/ignore.toml", f"schema = 1\n\n{items}")
    judged(world, repo, (("check",), ("status",)), 10)


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such name")
def test_no_word_of_a_text_in_a_name_a_heading_or_a_link_is_a_word_of_a_next(world, repo):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    for number, text in enumerate(HOSTILE, start=2):
        write_lf(repo / f"docs/dec/{text}.md", f"# {text}\n\n## {text}\n\nSee DEC-1.9, DEC-77 and [a]({text}.md).\n")
        write_lf(repo / f"docs/dec/DEC-{number}-{text}.md", f"# DEC-{number} — {text}\n\n- {text}\n\nSee DEC-{number}.4.\n")
        write_lf(repo / f"{text}.md", f"# {text}\n\nSee DEC-1.7, WORD-1, WORD-9, {FOREIGN} and [b](<{text}>).\n")
    names = (repo / "docs/names.md").read_text("utf-8")
    write_lf(repo / "docs/names.md", names + "".join(f"| {text} | a thing |\n" for text in HOSTILE))
    world.git(repo, "add", "-A")
    judged(world, repo, (("check",), ("check", "--tree", "staged"), ("status",), ("fix", "--plan"), ("fix",), ("sync",),
                         ("adopt", "docs/dec", "--plan"), ("setup", "validate", "--worktree")), 40)


@pytest.mark.parametrize("text", HOSTILE, ids=["words", "double", "single", "expansion", "escape", "typographic"])
def test_no_word_of_an_operand_is_a_word_of_a_next(world, repo, text):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    judged(world, repo, (("brief", text), ("resolve", text), ("find", text), ("adopt", text, "--plan"), ("relink", ID, text),
                         ("retire", text), ("fix", "confirm", text), ("fix", "renumber", "--plan", f"{text}={text}"), ("mint", text, "A"),
                         ("mint", "names", text, "--plan"), ("explain", text), ("check", "--was", text), (text,)), 8)


@pytest.mark.parametrize("line, wrong", [('prefix = "DEC"', 'prefix = ["DEC"]'), ('prefix = "DEC"', "prefix = { a = 1 }")],
                         ids=["list", "table"])
def test_a_value_of_another_kind_in_the_configuration_is_refused_at_its_place(world, repo, line, wrong):
    # refs: ADR-draft-32c1f8-13.2.4, ADR-draft-32c1f8-13.2.5
    path = repo / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace(line, wrong, 1))
    done = run_bounded(["tessr", "check"], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert "error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registries.dec.prefix: " in done.stderr + done.stdout, done
    assert "E-ENGINE-INTERNAL" not in done.stderr + done.stdout and MARK not in done.stderr
