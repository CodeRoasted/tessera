"""AC-347 and AC-366 (ADR-26.2.21): a number two files state bars no file-name template; the proposal leaves both files
out by its `exclude`, says so on a `duplicate:` line, and `init` and `setup declare` ask which one is the record; an
incumbent kept says why with `not proposed:`; a refusal of the pair met at the gate names the choice, and prints no
`notice[config]`.

The fixture is rust-lang/rfcs's shape, small: a folder `text` declared with the prefix `RFC`, whose files are named
`<nnnn>-<title>.md`, two of them stating `RFC-3`, and two files under `text/x/` whose names state no number."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.terminal import POSIX_ONLY, Asked
from support.world import World, write_lf

TEXT = {"text/0001-one.md": "# One\n", "text/0002-two.md": "# Two\n", "text/0003-a.md": "# A\n",
        "text/0003-b.md": "# B\n", "text/0004-four.md": "# Four\n", "text/0005-five.md": "# Five\n",
        "text/x/a.md": "# Companion\n", "text/x/b.md": "# Companion\n"}
DUPLICATE = "  duplicate: RFC-3 is stated by 2 files, none numbered: text/0003-a.md, text/0003-b.md"
CONFIG = ".tessera/registries.toml"


def clone_of(world: World, files: dict[str, str], name: str = "rfcs") -> Path:
    """A clone of a remote whose `main` holds `files` and no `.tessera/`."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name)


def test_ac347_a_pair_of_one_number_bars_no_template_and_both_files_are_excluded(world):
    clone = clone_of(world, {path: text for path, text in TEXT.items() if not path.startswith("text/x/")})
    planned = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert planned.code == 0, planned.out + planned.err
    lines = planned.out.splitlines()
    assert '+file_name = "{n:04}-{title}.md"' in lines, planned.out
    assert '+exclude = ["0003-a.md", "0003-b.md"]' in lines, planned.out
    assert DUPLICATE in lines and not any("rename:" in line for line in lines), planned.out
    declared = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC")
    assert declared.code == 0 and DUPLICATE in declared.out.splitlines(), declared.out + declared.err
    world.commit_all(clone, "Declare text")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert world.tessr(clone, "check", "--tree", "default").code == 0


def test_ac347_a_folder_of_duplicates_alone_is_proposed_no_template_and_a_kept_incumbent_says_why(world):
    alone = clone_of(world, {"text/3-a.md": "# A\n", "text/3-b.md": "# B\n"}, "alone")
    planned = world.tessr(alone, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert "+file_name" not in planned.out and "duplicate:" not in planned.out, planned.out
    kept = clone_of(world, {"text/1-x.md": "# X\n", "text/2-y.md": "# Y\n", "text/3-a.md": "# A\n",
                            "text/3-b.md": "# B\n"}, "kept")
    planned = world.tessr(kept, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert "  not proposed: {n}-{title}.md numbers 2 files and finds 2 duplicates of them" in \
        planned.out.splitlines(), planned.out


def test_ac347_a_refused_template_is_named_with_its_first_refused_path(world):
    clone = clone_of(world, {"text/1-x.md": "# X\n", "text/2-y.md": "# Y\n", "text/0003-z.md": "# Z\n"}, "refusing")
    planned = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert any(line.startswith("  not proposed: ") and " and refuses 1 (text/" in line
               for line in planned.out.splitlines()), planned.out


def test_ac347_the_first_commit_of_both_candidates_names_the_choice_and_no_config_notice(world):
    clone = clone_of(world, TEXT, "gate")
    assert world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC").code == 0
    text = (clone / CONFIG).read_text("utf-8")
    write_lf(clone / CONFIG, text.replace('exclude = ["0003-a.md", "0003-b.md"]\n', ""))
    world.git(clone, "add", "-A")
    checked = world.tessr(clone, "check", "--tree", "staged")
    assert checked.code != 0, checked.out + checked.err
    assert ("if both are records, rename one to a name stating no number: git mv text/0003-b.md <new path>; if one "
            "is not: exclude it in registries.text.storage.exclude") in checked.err, checked.err
    assert "notice[config]" not in checked.out + checked.err, checked.out


@POSIX_ONLY
def test_ac366_init_asks_which_file_is_the_record(world):
    """At a terminal, after the folder's key, prefix and title, `init` asks once for the pair; `1` keeps the first file
    a candidate and excludes the other; Enter elsewhere keeps every default."""
    clone = clone_of(world, TEXT, "asked")
    terminal = Asked(world, clone, "init")
    for prompt, answer in (("Project name [asked]", ""), ("Scope [asked] (from origin's URL)", ""),
                           ("Declare it, exclude it, or judge it as it stands? [judge]", "declare"),
                           ("  key [text]", ""), ("  prefix", "RFC")):
        terminal.answer(prompt, answer)
    shown = terminal.answer("text: 2 files state RFC-3. Which one is the record? [neither]\n  1 text/0003-a.md\n"
                            "  2 text/0003-b.md", "3")
    assert "text: 2 files state RFC-3." in shown, terminal.printed()
    terminal.answer("refused: answer a number from 1 to 2, or neither", "1")
    done = terminal.finish()
    assert done.code == 0, done.shown()
    assert 'exclude = ["0003-b.md"]' in (clone / CONFIG).read_text("utf-8")


def test_a_debt_declared_beside_unnumbered_candidates_judges_the_default_branch(world):
    """rust-lang/rfcs's day one: the declaration lists a folder as debt, and two files of it state no number; the
    debt's growth judges the commit before the configuration, which holds none, and the judgement of the Default
    branch answers its findings, never `E-ENGINE-INTERNAL`."""
    clone = clone_of(world, {**{path: text for path, text in TEXT.items() if "0003-" not in path},
                             "text/0005-five.md": "# Five\n\nSee RFC-99.\n"}, "debt")
    declared = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--debt", "text")
    assert declared.code == 0, declared.out + declared.err
    world.commit_all(clone, "Declare text")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    judged = world.tessr(clone, "check", "--tree", "default", "--json")
    assert judged.code == 1 and "E-ENGINE-INTERNAL" not in judged.out, judged.out
    assert {error["code"] for error in judged.json()["errors"]} == {"E-ENTRY-UNREGISTERED"}, judged.out


COUNCIL = {"text/0001-one.md": "# One\n", "text/0002-two.md": "# Two\n", "text/0003-council.md": "# Council\n",
           "text/0003-council/motivation.md": "# Motivation\n", "text/0003-council/council-ja.md": "# 評議会\n"}
"""rust-lang/rfcs's `text/3392-leadership-council/`, small: an Entry's own folder, named as its file is less `.md`,
holding its annexes and translations."""


def test_ac347_files_in_an_entry_s_own_folder_are_proposed_no_candidates(world):
    """When every file of the folder whose name states no number lies in the folder of an Entry the template numbers,
    the declaration proposes `candidates = "named"`, says why, and prints no hint; the first adoption numbers the
    three entries alone, and `check` finds no unregistered file."""
    clone = clone_of(world, COUNCIL, "council")
    planned = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert planned.code == 0, planned.out + planned.err
    lines = planned.out.splitlines()
    assert '+candidates = "named"' in lines and '+file_name = "{n:04}-{title}.md"' in lines, planned.out
    assert ("  candidates \"named\": every file the template does not name lies in an entry's own folder "
            "(text/0003-council/)") in lines, planned.out
    assert not any("hint:" in line for line in lines), planned.out
    assert "  not candidates: 2 files the template does not name (0003-council/council-ja.md …)" in lines, planned.out
    assert world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC").code == 0
    world.commit_all(clone, "Declare text")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    checked = world.tessr(clone, "check", "--tree", "default", "--json")
    assert checked.code == 0 and "E-ENTRY-UNREGISTERED" not in checked.out, checked.out


@pytest.mark.parametrize("folder", ["drafts", "0009-orphan"])
def test_ac347_a_folder_that_is_no_entry_s_keeps_the_hint(world, folder):
    """One file outside an Entry's own folder, in a folder whose name states no number or states one no file of the
    folder holds, keeps the default: every file a candidate, and the hint."""
    clone = clone_of(world, {**COUNCIL, f"text/{folder}/idea.md": "# Idea\n"}, f"council-{folder}")
    planned = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert planned.code == 0 and '+candidates = "named"' not in planned.out.splitlines(), planned.out
    assert ("  hint: 3 files of text are not numbered; if they are not records: tessr setup declare text --prefix RFC "
            "--candidates named") in planned.out.splitlines(), planned.out


def test_ac347_without_a_terminal_record_names_the_record(world):
    """`setup declare --record <path>`, with no terminal, keeps that file a candidate and excludes the other; the plan
    with no `--record` names the option; a file of no duplicate, or a second file of one number, is refused
    `E-DECLARE-RECORD` and nothing is written."""
    clone = clone_of(world, {path: text for path, text in TEXT.items() if not path.startswith("text/x/")}, "record")
    planned = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--plan")
    assert ("  record: when one file of a duplicate is the record, name it: tessr setup declare text --prefix RFC "
            "--record <path>") in planned.out.splitlines(), planned.out
    named = world.tessr(clone / "text", "setup", "declare", ".", "--prefix", "RFC", "--record", "0003-b.md", "--plan")
    assert named.code == 0 and '+exclude = ["0003-a.md"]' in named.out.splitlines(), \
        "--record is read from the current directory, as the folder is\n" + named.out + named.err
    assert "  record:" not in named.out, named.out
    for given, found in ((["text/0001-one.md"], "text/0001-one.md"),
                         (["text/0003-a.md", "text/0003-b.md"], "text/0003-a.md and text/0003-b.md")):
        refused = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--json",
                              *[part for path in given for part in ("--record", path)])
        assert refused.code == 1 and refused.json()["error"]["code"] == "E-DECLARE-RECORD", refused.out + refused.err
        assert refused.json()["error"]["found"] == found, refused.out
        assert not (clone / CONFIG).exists(), "a refused --record wrote the configuration"
    declared = world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--record", "text/0003-b.md")
    assert declared.code == 0, declared.out + declared.err
    world.commit_all(clone, "Declare text")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    resolved = world.tessr(clone, "resolve", "RFC-3", "--json")
    assert resolved.code == 0 and resolved.json()["path"] == "text/0003-b.md", resolved.out + resolved.err


def test_ac347_a_registry_with_a_ledger_is_proposed_no_change_of_candidates(world):
    """Declared by hand with every file a candidate, and its Ledger created: `setup detect` proposes no `candidates`
    line for a Registry whose Ledger exists, and keeps the hint."""
    clone = clone_of(world, COUNCIL, "council-ledger")
    world.write_config(clone, remote="origin", registries=(
        'schema = 14\n\n[project]\nname = "ledger"\n\n[registries.text]\nprefix = "RFC"\ntitle = "Text"\ncounter_start = 1\n\n[registries.text.storage]\n'
        'kind = "directory"\npath = "text"\nfile_name = "{n:04}-{title}.md"\n'))
    world.commit_all(clone, "Declare text")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    planned = world.tessr(clone, "setup", "detect", "--plan")
    assert planned.code == 0 and "+candidates" not in planned.out and "entry's own folder" not in planned.out, \
        planned.out
