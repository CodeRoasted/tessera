"""AC-347 and AC-366 (ADR-26.2.21): a number two files state bars no file-name template; the proposal leaves both files
out by its `exclude`, says so on a `duplicate:` line, and `init` and `setup declare` ask which one is the record; an
incumbent kept says why with `not proposed:`; a refusal of the pair met at the gate names the choice, and prints no
`notice[config]`.

The fixture is rust-lang/rfcs's shape, small: a folder `text` declared with the prefix `RFC`, whose files are named
`<nnnn>-<title>.md`, two of them stating `RFC-3`, and two files under `text/x/` whose names state no number."""

from __future__ import annotations

from pathlib import Path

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
