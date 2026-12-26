"""What a `next:` says of a key that no schema knows, of a declared name that succeeds another, of the folder of a Registry
with no Entry, and of a name that no line can show (ADR-draft-32c1f8-13.2.10): each repeated only where it is plain, in a command
only as one operand."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.rewritten import CITING, DEC_1, REGISTRIES
from support.strangers import RENAME, SHELLS, Bench, escaped, shown, unprinted, words_in
from support.world import World, local_repo_with, run_bounded, write_lf

CONFIGURATION, IGNORED = ".tessera/registries.toml", ".tessera/ignore.toml"
KEYS = {"plain": ("typo", "typo"), "colon": ("it: tessr sync; and", "the key named above"),
        "expansion": ("$(tessr sync)", "the key named above"), "typographic": ("a\u201d; b", "the key named above"),
        "escape": ("a\x1b[2Jb", "the key named above")}
"""By kind, a key and what the `next:` calls it."""
TABLES = {"top": (CONFIGURATION, "", CONFIGURATION), "project": (CONFIGURATION, "[project]", "[project]"),
          "policy": (CONFIGURATION, "[policy]", "[policy]"), "mcp": (CONFIGURATION, "[mcp]", "[mcp]"),
          "scope": (CONFIGURATION, "[scopes.aa]", "[scopes.aa]"),
          "registry": (CONFIGURATION, "[registries.dec]", "[registries.dec]"),
          "shape": (CONFIGURATION, "[registries.dec.shape]", "[registries.dec.shape]"),
          "ignore-top": (IGNORED, "", IGNORED), "ignore-item": (IGNORED, "[[ignore]]", "[ignore[0]]")}
"""By place, the file, the table that takes the key, and what the `next:` calls that table."""


def printed(world: World, repo: Path, *argv: str) -> list[str]:
    """The lines that a command prints on both streams, none of them holding what a line cannot show."""
    done = run_bounded(["tessr", *argv], cwd=repo, env=world.env, capture_output=True)
    assert not unprinted(done.stdout + done.stderr), done
    return (done.stdout + b"\n" + done.stderr).decode("utf-8").split("\n")


def steps(lines: list[str], holding: str) -> list[str]:
    """The `next:` of each finding whose line holds `holding`."""
    return [lines[at + 1].removeprefix("  next: ") for at, line in enumerate(lines)
            if line.startswith("tessr: error[") and holding in line]


def with_key(text: str, table: str, key: str) -> str:
    """`text`, the key `key` in its table `table`, at the top where it is empty."""
    line = f'"{key.encode("unicode_escape").decode("ascii") if not key.isprintable() else key}" = 1\n'.replace("\\x1b", "\\u001b")
    if not table:
        return line + text
    return text.replace(table + "\n", f"{table}\n{line}", 1) if table + "\n" in text else f"{text}\n{table}\n{line}"


# -- a key ---------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("place", TABLES)
def test_a_key_that_the_schema_does_not_know_is_named_in_its_next_only_where_it_is_plain(world, place):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    file, table, called = TABLES[place]
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"}, REGISTRIES)
    path = repo / file
    before = path.read_text("utf-8") if path.is_file() else \
        'schema = 1\n\n[[ignore]]\ncode = "E-LINK-TARGET"\npath = "a.md"\nreason = "none"\n'
    wrong = []
    for key, named in KEYS.values():
        write_lf(path, with_key(before, table, key))
        lines = printed(world, repo, "check")
        found = [line for line in lines if line.startswith("tessr: error[") and "unknown" in line]
        after = [lines[lines.index(line) + 1] for line in found]
        if after != [f"  next: remove {named} from {called}"] or escaped(key) not in found[0]:
            wrong.append((key, found, after))
    assert not wrong, wrong


# -- a declared name ----------------------------------------------------------------------------------------------------------------------------

NAMED = REGISTRIES + """
[global]
key = "names"
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""


@pytest.mark.parametrize("name", ["Vault", "Engine room", "New&Key", "It's here"])
def test_the_brief_of_a_retired_name_gives_its_successor_as_one_operand(world, tmp_path, name):
    # refs: AC-draft-b5b3dd-1, ADR-23.2.4, ADR-draft-32c1f8-13.2.10
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n", "docs/names.md":
                                   f"# Names\n\n| Name | Meaning |\n|---|---|\n| Older | a thing |\n| {name} | a thing |\n"}, NAMED)
    ended = world.tessr(repo, "retire", "--now", "WORD-1", "--by", "WORD-2")
    assert ended.code == 0, ended.out + ended.err
    step, = [line.removeprefix("next: ") for line in printed(world, repo, "brief", "WORD-1") if line.startswith("next: ")]
    empty = tmp_path / "empty"
    empty.mkdir()
    for shell in SHELLS:
        assert words_in(shell, step, empty) == [["tessr", "brief", name]], (shell, step)
    if name == "Vault":
        assert step == "tessr brief Vault"


# -- the folder of a Registry ---------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("folder, named", [("docs/rfc", "docs/rfc"), ("docs/the rfc", '"docs/the rfc"'),
                                           ("docs/none; to go on, a", "the folder named above"),
                                           ("docs/a\u201db", "the folder named above"), ("docs/a&&b", "the folder named above")],
                         ids=["plain", "space", "words", "typographic", "operator"])
def test_the_folder_of_a_registry_with_no_entry_is_named_in_a_next_only_where_it_is_plain(world, folder, named):
    # refs: AC-draft-b5b3dd-1, AC-341, ADR-draft-32c1f8-13.2.10
    registries = REGISTRIES.replace('path = "docs/dec"', f'path = "{folder}"')
    repo = local_repo_with(world, {"notes.md": "See DEC-4.\n"}, registries)
    lines = printed(world, repo, "check")
    step, = steps(lines, "error[E-CITE-UNKNOWN]")
    assert step.startswith(f"registry dec holds no entry at {named}: if DEC documents live in another folder, move the registry "
                           "there: tessr registry move dec --path "), step
    if named == "the folder named above":
        finding, = [line for line in lines if "error[E-CITE-UNKNOWN]" in line]
        assert folder in finding, f"nothing above names the folder: {finding}"
    assert steps(printed(world, repo, "resolve", "DEC-4"), "error[")[0].startswith(f"registry dec holds no entry at {named}: ")


# -- a name that no line shows ------------------------------------------------------------------------------------------------------------------------

@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such name")
@pytest.mark.parametrize("name", ["a\x1bb.md", "a\nb.md", "plain.md"], ids=["escape", "line-feed", "plain"])
def test_the_repair_of_such_a_file_ends_on_no_command_that_holds_its_escape(world, name):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    bench = Bench(world)
    bench.squashed(notes={name: CITING})
    output = bench.tessr("fix")
    lines = shown(output.replace(b"\nnext: ", b"\n  next: "))
    last = [line.removeprefix("  next: ") for line in lines if line.startswith("  next: ")][-1]
    assert (bench.here.repo / name).read_text("utf-8") == "Alpha is DEC-1.2.\n" and not unprinted(output), output
    if name == "plain.md":
        assert "plain.md" in last and last != RENAME, last
        return
    assert last == RENAME, last
    for line in output.decode("utf-8").split("\n"):
        if escaped(name) in line:
            assert not any(verb in line for verb in ("git add ", "git commit", "tessr ")), line


# -- an operand that a shell expands ----------------------------------------------------------------------------------------------------------------------

@pytest.mark.skipif(os.name == "nt", reason="the line is read by a POSIX shell")
@pytest.mark.parametrize("name", ["=ls.md", "~root.md", "~.md", "==.md"], ids=["equals", "home-of-another", "home", "two"])
def test_an_operand_that_begins_with_a_mark_a_shell_expands_stands_in_quotes(world, tmp_path, name):
    # refs: AC-draft-b5b3dd-1, AC-640, ADR-draft-32c1f8-13.2.10
    bench = Bench(world)
    old = bench.squashed(notes={name: "- DEC-1.1\n- DEC-1.2\n"})
    bench.write(name, "- DEC-1.1\n- DEC-1.2\n- DEC-1.1\n")
    bench.git("add", "-A")
    lines = shown(bench.tessr("check", "--tree", "staged", code=0))
    command = lines[1].partition("by hand: ")[2]
    assert command.startswith(f"git diff {old[:12]} -- ") and command.endswith(f" {DEC_1}"), command
    operand = command.removeprefix(f"git diff {old[:12]} -- ").removesuffix(f" {DEC_1}")
    assert operand[0] in "\"'" and operand[-1] == operand[0], operand
    empty = tmp_path / "empty"
    empty.mkdir()
    for shell in SHELLS:
        (_, _, _, _, given, _), = words_in(shell, command, empty)
        assert given in (name, f":(literal){name}"), (shell, command)
