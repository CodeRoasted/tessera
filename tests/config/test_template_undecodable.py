"""A name that holds a byte that is no UTF-8 is not portable: each command given one refuses it before anything is
written, its engine goes on serving, and the name is printed by an escape and in no command.

Each command runs over a repository of its own, as text and then as JSON, so the second answer is also the engine's next
one. A control runs the same command over the same name with characters in the byte's place that every system can
write, which is accepted."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

import pytest

from support.kb import unzipped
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
BYTE, PORTABLE = "\udcff", "ée\u0301\U0001f389日"
"""`\\udcff` is how Python writes the byte 0xFF in a file's name and in an argument. `PORTABLE` holds a letter with its
accent, one with a combining accent, an emoji and an ideograph."""
ESCAPE = re.compile(r"\\(?:xff|udcff|377)", re.I)
"""The ways an escape of the byte is written."""
DOCUMENT, FOLDER = "docs/adr/a{}b.md", "docs/n{}x"
STORAGE_KEY = ".tessera/registries.toml#registries.adr.storage."
NAMED, EXCLUDING = 'candidates = "named"\n', 'exclude = ["x/**"]\n'


def one_entry(world: World, storage: str = "", text: str = "# DOC-1 — One\n\nIts text.\n") -> Path:
    """`DOC-1`, holding `text`, committed and in its Ledger; `storage`, more lines of the storage table."""
    key = f"undecodable-{hashlib.sha256((storage + text).encode()).hexdigest()[:12]}"
    return world.from_template("repo", key, lambda builder, name: local_repo_with(
        builder, {"docs/adr/DOC-1.md": text}, CONFIG + storage, name, adopt=("docs/adr",)))


def write(repo: Path, path: str, text: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / path, text)


def holding(path: str, storage: str = "") -> Callable[[World, str], Path]:
    """A repository with `path` untracked beside `DOC-1`."""
    def made(world: World, char: str) -> Path:
        repo = one_entry(world, storage)
        write(repo, path.replace("{}", char), "# Two\n")
        return repo
    return made


untracked = holding(DOCUMENT)


def staged(world: World, char: str) -> Path:
    repo = untracked(world, char)
    world.git(repo, "add", "-A")
    return repo


def committed(world: World, char: str) -> Path:
    repo = untracked(world, char)
    world.commit_all(repo, "two")
    return repo


def moving(storage: str = "", land: bool = True) -> Callable[[World, str], Path]:
    """The file of `DOC-1` moved to the name, its bytes kept: staged, and committed where `land`."""
    def made(world: World, char: str) -> Path:
        repo = one_entry(world, storage)
        (repo / "docs/adr/DOC-1.md").rename(repo / DOCUMENT.format(char))
        world.git(repo, "add", "-A")
        if land:
            world.git(repo, "commit", "-q", "-m", "moved")
        return repo
    return made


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
        return tuple(word.replace("{}", char) for word in self.argv)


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
    **both("move", entry_alone, ("registry", "move", "adr", "--path", FOLDER), "E-CONFIG-SCHEMA",
           STORAGE_KEY + "path"),
    **both("move to a template", entry_alone, ("registry", "move", "adr", "--template", "{n}-{}.md"), "E-CONFIG-SCHEMA",
           STORAGE_KEY + "file_name"),
    "mint": Case(entry_alone, ("mint", "adr", "A {} title"), "E-MINT-TITLE", None, False),
}
JUDGE = {
    "check": Case(untracked, ("check",), "E-FORM-PORTABLE", DOCUMENT),
    "check staged": Case(staged, ("check", "--tree", "staged"), "E-FORM-PORTABLE", DOCUMENT),
    "check HEAD": Case(committed, ("check", "--tree", "HEAD"), "E-FORM-PORTABLE", DOCUMENT),
}
REFUSED = {
    "adopt a numbered name": Case(holding("docs/adr/DOC-2{}.md"), ("adopt", "docs/adr/DOC-2{}.md"), "E-FORM-PORTABLE",
                                  "docs/adr/DOC-2{}.md"),
    "adopt the folder of a numbered name": Case(holding("docs/adr/0003-{}.md"), ("adopt", "docs/adr"),
                                                "E-FORM-PORTABLE", "docs/adr/0003-{}.md"),
    "adopt into a named storage": Case(holding(DOCUMENT, NAMED), ("adopt", DOCUMENT), "E-FORM-PORTABLE", DOCUMENT),
    "adopt a followed Entry's file": Case(moving(), ("adopt", DOCUMENT), "E-FORM-PORTABLE", DOCUMENT),
    "check a named storage": Case(holding("docs/adr/DOC-7{}.md", NAMED), ("check",), "E-FORM-PORTABLE",
                                  "docs/adr/DOC-7{}.md"),
    "check a move": Case(moving(), ("check", "--tree", "HEAD"), "E-FORM-PORTABLE", DOCUMENT),
    "check a staged move": Case(moving(land=False), ("check", "--tree", "staged"), "E-FORM-PORTABLE", DOCUMENT),
    "check a move in a named storage": Case(moving(NAMED), ("check", "--tree", "HEAD"), "E-FORM-PORTABLE", DOCUMENT),
    "adopt no document": Case(holding("docs/adr/a{}b.txt"), ("adopt", "docs/adr/a{}b.txt"), "E-ADOPT-OUTSIDE",
                              "docs/adr/a{}b.txt"),
    "adopt an excluded document": Case(holding("docs/adr/x/{}.md", EXCLUDING), ("adopt", "docs/adr/x/{}.md"),
                                       "E-ADOPT-OUTSIDE", "docs/adr/x/{}.md"),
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


@pytest.mark.parametrize("case", [*ACT.values(), *JUDGE.values(), *REFUSED.values()],
                         ids=[*ACT, *JUDGE, *REFUSED])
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


EDITED = "# DOC-1 — One\n\nIts text.\n\nAnd another line.\n"
BOTH = pytest.mark.parametrize("char", [BYTE, PORTABLE], ids=["byte 0xFF", "portable"])


def nexts(world: World, repo: Path, *argv: str) -> dict[str, str]:
    """The `next:` of each refusal, by its code."""
    return {error["code"]: error["next"] for error in refusals(world.tessr(repo, *argv, "--json").json())}


@BOTH
@pytest.mark.parametrize("land", [True, False], ids=["committed", "staged"])
def test_an_unbound_entry_s_next_offers_the_name_only_where_it_is_portable(world, char, land):
    # refs: AC-draft-0815be-1
    repo = one_entry(world) if land else moving(land=False)(world, char)
    (repo / "docs/adr/DOC-1.md").unlink(missing_ok=True)
    write_lf(repo / DOCUMENT.format(char), EDITED)
    if land:
        world.commit_all(repo, "moved and edited")
    said = nexts(world, repo, "check")["E-ENTRY-UNBOUND"]
    assert ("relink DOC-1" in said and PORTABLE in said) if char == PORTABLE else not names_it(said), ascii(said)


@BOTH
def test_a_link_to_an_ignored_file_offers_its_name_only_where_it_is_portable(world, char):
    # refs: AC-draft-0815be-1, ADR-8.2
    name = f"a{char}.log"
    repo = one_entry(world, text=f"# DOC-1 — One\n\nSee [x]({quote(os.fsencode(name))}).\n")
    write_lf(repo / ".gitignore", "*.log\n")
    write_lf(repo / "docs/adr" / name, "text\n")
    world.commit_all(repo, "ignored")
    said = nexts(world, repo, "check")["E-LINK-TARGET"]
    assert ("git add -f" in said and PORTABLE in said) if char == PORTABLE else not names_it(said), ascii(said)


@BOTH
def test_the_notice_of_a_number_offers_the_name_only_where_it_is_portable(world, char):
    # refs: AC-draft-0815be-1
    repo = holding("docs/adr/0019-{}.md", NAMED)(world, char)
    world.commit_all(repo, "a name that starts with a number")
    judged = answer(world, repo, "check")
    assert judged is not None, "the byte is printed raw"
    said = re.search(r"notice\[name\]: (.*)\n  next: (.*)", judged.out)
    assert judged.code == 0 and said, ascii(judged.out + judged.err)
    assert PORTABLE in said[2] if char == PORTABLE else ESCAPE.search(said[1]) and not names_it(said[2]), ascii(said[0])


def test_the_count_by_folder_shows_a_folder_s_name_by_an_escape(world):
    # refs: AC-draft-0815be-1
    repo = untracked(world, BYTE)
    write(repo, f"docs/adr/d{BYTE}/x.md", "# Three\n")
    world.commit_all(repo, "two folders")
    judged = answer(world, repo, "check")
    assert judged is not None, "the byte is printed raw"
    assert re.search(r"by folder:(?:\n .*)*docs/adr/d\\", judged.out), ascii(judged.out)


def test_the_refused_title_is_asked_for_in_utf_8(world):
    # refs: AC-draft-0815be-1
    (error,) = refusals(world.tessr(one_entry(world), "mint", "adr", f"A {BYTE} title", "--json").json())
    assert "UTF-8" in error["next"] and "UTF-8" in error["expected"], error


def test_a_relink_to_another_name_that_is_not_portable_is_drafted(world):
    # refs: UGD-16.1.6
    repo = one_entry(world)
    (repo / "docs/adr/DOC-1.md").unlink()
    write_lf(repo / "docs/adr/con.md", "# Quite another text\n")
    world.commit_all(repo, "moved and rewritten")
    ok(world.tessr(repo, "relink", "DOC-1", "docs/adr/con.md"), "relink")


def test_a_folder_that_holds_such_a_name_is_declared_in_a_plan(world):
    # refs: AC-draft-0815be-1
    repo = one_entry(world)
    for name in ("0001-x.md", "0003-y.md", "0005-z.md", f"NX-2-{BYTE}.md"):
        write(repo, f"docs/notes/{name}", "# A note\n")
    world.commit_all(repo, "notes")
    ok(world.tessr(repo, "setup", "declare", "docs/notes", "--prefix", "NX", "--plan", "--json"), "declare")


def test_a_move_to_the_name_waits_and_sync_says_so(world):
    # refs: AC-draft-0815be-1
    repo = moving()(world, BYTE)
    before = state(world, repo)
    for argv in (("sync", "--plan"), ("sync",)):
        said = answer(world, repo, *argv)
        assert said is not None, "the byte is printed raw"
        waits = said.out.splitlines().count("not recorded: the move of DOC-1, which waits for a file name in UTF-8")
        assert (said.code, waits, "nothing to sync" in said.out) == (0, 1, False), ascii(said.out + said.err)
        assert state(world, repo) == before, f"{argv} wrote"
    (repo / DOCUMENT.format(BYTE)).rename(repo / "docs/adr/ab.md")
    world.commit_all(repo, "a name in UTF-8")
    recorded = ok(world.tessr(repo, "sync"), "sync").out
    assert "recorded move DOC-1 docs/adr/DOC-1.md -> docs/adr/ab.md" in recorded, recorded


def test_a_sync_names_each_move_that_waits_and_records_the_others(world):
    # refs: AC-draft-0815be-1
    notes = CONFIG[CONFIG.index("[registries.adr]"):].replace("adr", "notes").replace("DOC", "NOTE")
    moves = {"docs/adr/DOC-1.md": f"docs/adr/a{BYTE}.md", "docs/adr/DOC-2.md": f"docs/adr/b{BYTE}.md",
             "docs/adr/DOC-3.md": "docs/adr/c.md", "docs/notes/NOTE-1.md": f"docs/notes/d{BYTE}.md"}
    repo = local_repo_with(world, {path: f"# {Path(path).stem} — Text\n\nOf {path} alone.\n" for path in moves},
                           CONFIG + "\n" + notes, adopt=("docs/adr", "docs/notes"))
    for old, new in moves.items():
        (repo / old).rename(repo / new)
    world.commit_all(repo, "moved")
    waiting = ["DOC-1", "DOC-2", "NOTE-1"]
    lines = [f"not recorded: the move of {entry}, which waits for a file name in UTF-8" for entry in waiting]
    planned = ok(world.tessr(repo, "sync", "--plan", "--json"), "the plan").json()
    assert sorted(planned["waiting"]) == waiting, planned
    said = ok(world.tessr(repo, "sync"), "sync").out
    assert sorted(line for line in said.splitlines() if line.startswith("not recorded")) == lines, said
    assert [line for line in said.splitlines() if line.startswith("recorded")] == [
        "recorded move DOC-3 docs/adr/DOC-3.md -> docs/adr/c.md"], said
    synced = ok(world.tessr(repo, "sync", "--json"), "sync").json()
    assert sorted(synced["waiting"]) == waiting, synced
    for number, new in enumerate(new for new in moves.values() if BYTE in new):
        (repo / new).rename(repo / Path(new).parent / f"e{number}.md")
    world.commit_all(repo, "names in UTF-8")
    for argv in (("--plan", "--json"), ("--json",)):
        assert "waiting" not in ok(world.tessr(repo, "sync", *argv), "sync").json(), argv


def test_a_registry_s_move_rewrites_every_link_into_its_folder(world):
    # refs: AC-draft-0815be-1
    repo, line = one_entry(world), "[one]({0}DOC-1.md) [x]({0}a%FFb.txt) [y]({0}a%FFb.txt#z) [é]({0}é.txt)\n"
    for name in (f"a{BYTE}b.txt", "é.txt"):
        write_lf(repo / "docs/adr" / name, "text\n")
    folders = {"A.md": ("docs/adr/", "docs/new/"), "README.md": ("docs/adr/", "docs/new/"),
               "docs/guide.md": ("adr/", "new/"), "Z.md": ("docs/adr/", "docs/new/")}
    for name, (old, _) in folders.items():
        write_lf(repo / name, line.format(old))
    (repo / "A.md").chmod(0o755)
    world.commit_all(repo, "links")
    before = state(world, repo)
    move = ("registry", "move", "adr", "--path", "docs/new", "--json")
    ok(world.tessr(repo, *move, "--plan"), "the plan")
    assert state(world, repo) == before, "the plan wrote"
    moved = world.tessr(repo, *move)
    stale = [name for name, (_, new) in folders.items() if (repo / name).read_text("utf-8") != line.format(new)]
    kept = state(world, repo) == before
    assert moved.code == 0 and not stale, f"exit {moved.code}, nothing written: {kept}, stale: {stale}\n{moved.out}"
    assert [name for name in folders if os.access(repo / name, os.X_OK)] == ["A.md"], "a file's mode changed"
    ok(world.tessr(repo, "check"), "every link resolves")


def test_an_entry_that_moves_keeps_its_link_to_the_name(world):
    # refs: AC-draft-0815be-1
    repo = one_entry(world, text="# DOC-1 — One\n\nSee [x](../f/a%FFb.txt).\n")
    write(repo, f"docs/f/a{BYTE}b.txt", "text\n")
    (repo / "docs/adr/DOC-1.md").chmod(0o755)
    world.commit_all(repo, "the file")
    move = ("registry", "move", "adr", "--path", "deep/er/adr", "--json")
    ok(world.tessr(repo, *move, "--plan"), "the plan")
    ok(world.tessr(repo, *move), "the move")
    assert "](../../../docs/f/a%FFb.txt)" in (repo / "deep/er/adr/DOC-1.md").read_text("utf-8")
    assert os.access(repo / "deep/er/adr/DOC-1.md", os.X_OK), "the moved file lost its mode"
    ok(world.tessr(repo, "check"), "the link resolves")


@BOTH
def test_an_export_of_a_commit_that_holds_the_name_is_refused_by_its_check(world, char):
    # refs: AC-draft-0815be-1
    repo = moving()(world, char)
    write_lf(repo / "views.toml", 'schema = 1\n\n[views.full]\ninclude = ["adr"]\ndangling = "allow"\n')
    world.commit_all(repo, "a view")
    ok(world.tessr(repo, "system", "identity"), "identity")
    exported = world.tessr(repo, "kb", "export", "full", "--out", str(world.root / "out.kb.zip"), "--json")
    codes = [error["code"] for error in refusals(exported.json())]
    assert (exported.code, codes) == ((1, ["E-KB-CHECK"]) if char == BYTE else (0, [])), exported.out
    assert (world.root / "out.kb.zip").exists() == (char == PORTABLE)


@BOTH
@pytest.mark.parametrize("withheld", [False, True], ids=["nothing withheld", "an Entry withheld"])
def test_an_export_names_a_citing_file_outside_every_registry_only_where_nothing_is_withheld(world, char, withheld):
    # refs: AC-draft-0815be-1
    repo = one_entry(world)
    ok(world.tessr(repo, "mint", "adr", "Two"), "mint")
    write_lf(repo / f"notes{char}.md", "See DOC-1.\n")
    write_lf(repo / "views.toml", 'schema = 1\n\n[views.full]\ninclude = ["adr"]\ndangling = "allow"\n'
             + 'exclude = ["DOC-2"]\n' * withheld)
    world.commit_all(repo, "a citing file")
    ok(world.tessr(repo, "check", "--tree", "HEAD"), "check")
    ok(world.tessr(repo, "system", "identity"), "identity")
    ok(world.tessr(repo, "kb", "export", "full", "--out", str(world.root / "out.kb.zip")), "the export")
    members = unzipped((world.root / "out.kb.zip").read_bytes())
    if withheld:
        assert not [name for name, data in members.items() if b"notes" in data]
        return
    nodes = {node["address"]: node for node in map(json.loads, members["nodes.jsonl"].decode("utf-8").splitlines())}
    (citer,) = nodes["DOC-1"]["outside_citers"]
    assert citer["path"] == f"notes{char}.md".replace(BYTE, r"\udcff"), citer


@BOTH
@pytest.mark.parametrize("dangling", ["block", "redact"])
@pytest.mark.parametrize("form", ["text", "json"])
def test_an_export_s_plan_reads_a_shown_path_that_holds_the_name_and_a_withheld_address(world, char, dangling, form):
    # refs: AC-draft-0815be-1
    repo = one_entry(world)
    ok(world.tessr(repo, "mint", "adr", "Two"), "mint")
    (repo / "docs/adr/DOC-1.md").rename(repo / f"docs/adr/a{char}-DOC-2.md")
    write_lf(repo / "views.toml", 'schema = 1\n\n[views.part]\ninclude = ["adr"]\nexclude = ["DOC-2"]\n'
             f'dangling = "{dangling}"\n')
    world.commit_all(repo, "moved")
    ok(world.tessr(repo, "system", "identity"), "identity")
    planned = answer(world, repo, "kb", "export", "part", "--plan", *(["--json"] if form == "json" else []))
    assert planned is not None, "the byte is printed raw"
    said, path = ok(planned, "the plan").out, f"docs/adr/a{char}-DOC-2.md".replace(BYTE, r"\udcff")
    if form == "text":
        assert f"{path}  holds DOC-2" in said, said
    else:
        assert [place["path"] for place in json.loads(said)["residue"]] == [path], said
