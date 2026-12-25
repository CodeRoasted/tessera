"""A name that holds a byte that is no UTF-8 is not portable: each command given one refuses it before anything is
written, its engine goes on serving, and the name is printed by an escape and in no command.

Each command runs over a repository of its own, as text and then as JSON, so the second answer is also the engine's next
one. A control runs the same command over the same name with `é` in the byte's place, which is accepted."""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

import pytest

from support.view import ok
from support.world import World, local_repo_with, write_lf

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="names that only Linux file systems hold")

CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
BYTE, PORTABLE = "\udcff", "é"
"""`\\udcff` is how Python writes the byte 0xFF in a file's name and in an argument."""
ESCAPE = re.compile(r"\\(?:xff|udcff|377)", re.I)
"""The ways an escape of the byte is written."""
DOCUMENT, FOLDER = "docs/adr/a{}b.md", "docs/n{}x"
STORAGE_KEY = ".tessera/registries.toml#registries.adr.storage.path"


def one_entry(world: World, key: str = "undecodable-one-entry") -> Path:
    """`DOC-1`, committed and in its Ledger."""
    return world.from_template("repo", key, lambda builder, name: local_repo_with(
        builder, {"docs/adr/DOC-1.md": "# DOC-1 — One\n"}, CONFIG, name, adopt=("docs/adr",)))


def untracked(world: World, char: str) -> Path:
    repo = one_entry(world)
    write_lf(repo / DOCUMENT.format(char), "# Two\n")
    return repo


def staged(world: World, char: str) -> Path:
    repo = untracked(world, char)
    world.git(repo, "add", "-A")
    return repo


def committed(world: World, char: str) -> Path:
    repo = untracked(world, char)
    world.commit_all(repo, "two")
    return repo


def no_ledger(world: World, char: str) -> Path:
    repo = world.repo("repo")
    world.write_config(repo, CONFIG, "")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / DOCUMENT.format(char), "# Two\n")
    world.commit_all(repo, "two")
    return repo


def unbound(world: World, char: str) -> Path:
    """`DOC-1` moved and rewritten in one commit, so that git follows no move."""
    repo = one_entry(world)
    (repo / "docs/adr/DOC-1.md").unlink()
    write_lf(repo / DOCUMENT.format(char), "# Quite another text\n" + "\nOf other words.\n" * 9)
    world.commit_all(repo, "moved and rewritten")
    return repo


def folder(world: World, char: str) -> Path:
    repo = one_entry(world)
    (repo / FOLDER.format(char)).mkdir()
    write_lf(repo / FOLDER.format(char) / "NX-1.md", "# NX-1 — One\n")
    world.commit_all(repo, "a folder")
    return repo


def entry_alone(world: World, char: str) -> Path:
    return one_entry(world)


class Case(NamedTuple):
    """`argv` over the repository `made` builds, refused `code` at `location` where the contract names one; `{}` stands
    for the character in each. `named`: the refusal shows the name."""

    made: Callable[[World, str], Path]
    argv: tuple[str, ...]
    code: str
    location: str | None = None
    named: bool = True

    def typed(self, char: str) -> tuple[str, ...]:
        return tuple(word.format(char) for word in self.argv)


def both(name: str, made, argv: tuple[str, ...], *rest, other: str = "--plan") -> dict[str, Case]:
    """The command with the option `other` and without."""
    return {name: Case(made, argv, *rest), f"{name} {other}": Case(made, (*argv, other), *rest)}


ACT = {
    **both("adopt the document", untracked, ("adopt", DOCUMENT), "E-FORM-PORTABLE", DOCUMENT),
    **both("adopt its folder", untracked, ("adopt", "docs/adr"), "E-FORM-PORTABLE", DOCUMENT),
    "converge": Case(no_ledger, ("setup", "converge"), "E-FORM-PORTABLE", DOCUMENT),
    **both("relink", unbound, ("relink", "DOC-1", DOCUMENT), "E-RELINK-TARGET", other="--now"),
    **both("declare a folder", folder, ("setup", "declare", FOLDER, "--prefix", "NX"), "E-DECLARE-PATH"),
    **both("declare a document", folder, ("setup", "declare", FOLDER + "/NX-1.md", "--prefix", "NX"), "E-DECLARE-PATH"),
    **both("move", entry_alone, ("registry", "move", "adr", "--path", FOLDER), "E-CONFIG-SCHEMA", STORAGE_KEY),
    "mint": Case(entry_alone, ("mint", "adr", "A {} title"), "E-MINT-TITLE", None, False),
}
JUDGE = {
    "check": Case(untracked, ("check",), "E-FORM-PORTABLE", DOCUMENT),
    "check staged": Case(staged, ("check", "--tree", "staged"), "E-FORM-PORTABLE", DOCUMENT),
    "check HEAD": Case(committed, ("check", "--tree", "HEAD"), "E-FORM-PORTABLE", DOCUMENT),
}


def state(world: World, repo: Path) -> dict[str, object]:
    """What no refusal may change: the refs, the Ledgers' among them, git's configuration, its index and the tree."""
    return {"refs": world.git(repo, "for-each-ref"), "git configuration": (repo / ".git/config").read_bytes(),
            "index": world.git(repo, "ls-files", "--stage"),
            "tree": {str(path.relative_to(repo)): path.read_bytes() if path.is_file() else None
                     for path in repo.rglob("*") if ".git" not in path.relative_to(repo).parts}}


def engine(repo: Path) -> int | None:
    endpoint = repo / ".git/tessera/engine.json"
    return json.loads(endpoint.read_text("utf-8"))["pid"] if endpoint.exists() else None


def answer(world: World, repo: Path, *argv: str):
    """The command's result, or None where it printed bytes that are no UTF-8, which the harness cannot read."""
    try:
        return world.tessr(repo, *argv)
    except UnicodeDecodeError:
        return None


def names_it(line: str) -> bool:
    """Whether a command of the `next:` holds the byte, its escape included."""
    command = re.search(r"\b(?:tessr|git|mv|cd|mkdir) .*", line)
    return command is not None and (BYTE in command[0] or ESCAPE.search(command[0]) is not None)


def text_defects(result, case: Case) -> list[str]:
    if result is None:
        return ["text: the byte is printed raw"]
    out = [] if result.code == 1 else [f"text: exit {result.code}"]
    said = result.out + result.err
    told = re.findall(r"(?:error\[|notice\[unfinished\]: )(E-[A-Z-]+)\]?: (.*)", said)
    if [code for code, _ in told] != [case.code]:
        out.append(f"text: refused {[code for code, _ in told]}")
    if case.location and not any(ESCAPE.sub("{}", rest).startswith(case.location + ": ") for _, rest in told):
        out.append(f"text: no refusal at {case.location}")
    if case.named and not any(ESCAPE.search(rest) for _, rest in told):
        out.append("text: no refusal shows the name by an escape")
    nexts = re.findall(r"next: (.*)", said)
    return out + [f"text: a command holds the name: {line}" for line in nexts if names_it(line)]


def refusals(held: dict) -> list[dict]:
    """The errors of a JSON answer, those of a file git does not track (`unfinished`) included."""
    error = held.get("error", [])
    return [*(error if isinstance(error, list) else [error]), *held.get("errors", []), *held.get("unfinished", [])]


def json_defects(result, case: Case) -> list[str]:
    if result is None:
        return ["json: the byte is printed raw"]
    out = [] if result.code == 1 else [f"json: exit {result.code}"]
    held = result.json()
    errors = refusals(held)
    if [error["code"] for error in errors] != [case.code]:
        out.append(f"json: refused {[error['code'] for error in errors]}")
    where = [ESCAPE.sub("{}", error["location"]).replace(BYTE, "{}") for error in errors]
    if case.location and where != [case.location]:
        out.append(f"json: refused at {where}")
    nexts = [error["next"] for error in errors]
    return out + [f"json: a command holds the name: {line}" for line in nexts if names_it(line)]


def shown(defects: list[str]) -> str:
    return ascii(defects).replace("', ", "',\n  ")


@pytest.mark.parametrize("case", [*ACT.values(), *JUDGE.values()], ids=[*ACT, *JUDGE])
def test_a_name_that_is_no_utf_8_is_refused_and_nothing_is_written(world, case):
    # refs: AC-draft-0815be-1, UGD-16.1.6, ADR-4.2
    repo = case.made(world, BYTE)
    first = ("system", "fetch") if case.made is no_ledger else ("status",)
    ok(world.tessr(repo, *first), "a first answer")
    before, serving = state(world, repo), engine(repo)
    assert serving is not None, "no engine serves the clone"
    argv = case.typed(BYTE)
    wrong = text_defects(answer(world, repo, *argv), case)
    wrong += [f"text: changed {part}" for part, held in state(world, repo).items() if held != before[part]]
    wrong += json_defects(answer(world, repo, *argv, "--json"), case)
    wrong += [f"json: changed {part}" for part, held in state(world, repo).items() if held != before[part]]
    ok(world.tessr(repo, "status"), "the next command")
    if engine(repo) != serving:
        wrong.append("another engine answers")
    assert not wrong, shown(wrong)


@pytest.mark.parametrize("case", ACT.values(), ids=ACT)
def test_the_same_name_with_a_portable_character_is_accepted(world, case):
    # refs: UGD-16.1.6, ADR-4.2
    ok(world.tessr(case.made(world, PORTABLE), *case.typed(PORTABLE)), "a portable name")


@pytest.mark.parametrize("case", JUDGE.values(), ids=JUDGE)
def test_a_document_with_a_portable_character_waits_for_its_adoption_alone(world, case):
    # refs: UGD-16.1.6, ADR-4.2
    found = refusals(world.tessr(case.made(world, PORTABLE), *case.argv, "--json").json())
    assert [(error["code"], error["location"]) for error in found] == [
        ("E-ENTRY-UNREGISTERED", DOCUMENT.format(PORTABLE))], found


def test_the_document_renamed_takes_the_next_number(world):
    # refs: AC-draft-0815be-1
    repo = untracked(world, BYTE)
    answer(world, repo, "adopt", DOCUMENT.format(BYTE))
    (repo / DOCUMENT.format(BYTE)).rename(repo / "docs/adr/ab.md")
    adopted = ok(world.tessr(repo, "adopt", "docs/adr/ab.md", "--json"), "adopt")
    assert "DOC-2" in adopted.out and "DOC-3" not in adopted.out, adopted.out
    resolved = ok(world.tessr(repo, "resolve", "DOC-2", "--json"), "resolve")
    assert "docs/adr/ab.md" in resolved.out, resolved.out


@pytest.mark.parametrize("tracked", [True, False], ids=["tracked", "absent"])
@pytest.mark.parametrize("char", [BYTE, PORTABLE], ids=["byte 0xFF", "é"])
def test_a_link_s_percent_escape_is_a_byte_of_the_path(world, char, tracked):
    # refs: AC-draft-0815be-1, ADR-8.2
    repo, name = one_entry(world), f"a{char}b.txt"
    write_lf(repo / "docs/adr/DOC-1.md", f"# DOC-1 — One\n\nSee [x]({quote(os.fsencode(name))}).\n")
    if tracked:
        write_lf(repo / "docs/adr" / name, "text\n")
    world.commit_all(repo, "a link")
    for tree in ("HEAD", "worktree"):
        judged = answer(world, repo, "check", "--tree", tree)
        assert judged is not None, f"{tree}: the byte is printed raw"
        found = re.findall(r"error\[(E-[A-Z-]+)\]", judged.err)
        assert (judged.code, found) == ((0, []) if tracked else (1, ["E-LINK-TARGET"])), ascii(judged.err)
