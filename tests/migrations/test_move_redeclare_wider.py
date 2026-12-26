"""A storage change that the tree alone makes too wide (ADR-8.2, AC-345): a file `HEAD` holds, and that its own
configuration does not make a candidate, is refused `E-ENTRY-UNREGISTERED` with the one `next:` that keeps it out of the
Registry first, by the full check and by the commit hook alike; followed, each commit passes the hook and each merge
commit passes `tessr check --tree HEAD` before it lands."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.caused import assert_refused_alike, judged, placed, write
from support.view import ok
from support.world import run_bounded, write_lf

CONFIGURATION = ".tessera/registries.toml"
UNREGISTERED = "E-ENTRY-UNREGISTERED"
DEC = """\
schema = 15

[project]
name = "wider"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
exclude = ["notes.md"]
"""
ENTRY, NOTES, GUIDE = "docs/dec/a.md", "docs/dec/notes.md", "docs/other/guide.md"
FILES = {ENTRY: "# A decision\n\nDecided.\n", NOTES: "# Notes\n\nNo record.\n", GUIDE: "# Guide\n\nNo record.\n"}


def patterns(*names: str, key: str = "dec") -> str:
    """The `next:` that lands the patterns first, on another branch than `main`, in Remote mode."""
    listed = ", ".join(f'"{name}"' for name in names)
    return (f"land the patterns {listed} added to registries.{key}.storage.exclude alone on main (merge or pull request), "
            "then this change")


def landed(world, registries: str, files: dict[str, str], *adopted: str) -> tuple[Path, Path]:
    """The remote and a clone of it with the hook installed: `files` on `main`, the Ledgers converged, `adopted`
    adopted."""
    remote = world.seeded_remote(registries, files)
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    if world.git(clone, "status", "--porcelain"):
        world.commit_all(clone, "the union merge of the rows")
        world.git(clone, "push", "-q", "origin", "main")
    if adopted:
        ok(world.tessr(clone, "adopt", *adopted), "adopt")
    ok(world.tessr(clone, "setup", "hooks"), "the hooks")
    return remote, clone


def configure(repo: Path, old: str, new: str) -> None:
    text = (repo / CONFIGURATION).read_text("utf-8")
    assert text.count(old) == 1, f"{old!r} is not once in the configuration:\n{text}"
    write_lf(repo / CONFIGURATION, text.replace(old, new))


def on(world, repo: Path, branch: str) -> None:
    """A new branch off `main`, its working tree clean."""
    world.git(repo, "switch", "-q", "-c", branch, "main")


def commit(world, repo: Path, message: str) -> None:
    """What the working tree holds, committed through the hook."""
    world.git(repo, "add", "-A")
    done = run_bounded(["git", "commit", "-q", "-m", message], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")
    assert done.returncode == 0, f"the hook refuses {message!r}:\n{done.stdout}{done.stderr}"


def land(world, repo: Path) -> None:
    """The checked-out branch merged into `main` by a merge commit that passes `check --tree HEAD`, then pushed."""
    branch = world.git(repo, "branch", "--show-current")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", f"Merge {branch}", branch)
    found = judged(world, repo, tree="HEAD")
    assert found == (0, []), f"the merge commit of {branch} is refused: {found}"
    world.git(repo, "push", "-q", "origin", "main")


def bound(world, repo: Path, address: str, path: str) -> None:
    """`address` resolves to `path`: bound at the place its row records, or followed there from it."""
    resolved = ok(world.tessr(repo, "resolve", address, "--json"), f"resolve {address}").json()
    assert resolved["state"] in ("bound", "followed") and resolved["path"] == path, resolved


def refused(world, repo: Path, files: list[str], next_: str) -> None:
    """The staged change is refused at `files` alone, by the full check, `--changed` and the hook, each `next_`."""
    errors = assert_refused_alike(world, repo, [(UNREGISTERED, path) for path in files])
    assert {error["next"] for error in errors} == {next_}, \
        f"the one next of every finding:\n  actual:   {sorted({error['next'] for error in errors})}\n  expected: {next_}"


# -- a directory Registry that holds an Entry ------------------------------------------------------------------------------------

WIDER = patterns("dec/notes.md", "other/guide.md")


def widened(world, repo: Path, branch: str = "topic") -> None:
    """On a new branch, `dec` stored at `docs`, staged alone."""
    on(world, repo, branch)
    configure(repo, 'path = "docs/dec"', 'path = "docs"')
    world.git(repo, "add", "-A")


def excluded(world, repo: Path, *names: str) -> None:
    """The patterns `names`, added alone on a branch, landed."""
    on(world, repo, "patterns")
    listed = "".join(f', "{name}"' for name in names)
    configure(repo, 'exclude = ["notes.md"]', f'exclude = ["notes.md"{listed}]')
    commit(world, repo, "Keep the files that are no records out")
    land(world, repo)


def test_ac345_a_path_the_tree_alone_makes_too_wide_lands_its_patterns_first(world):
    _, repo = landed(world, DEC, FILES, "docs/dec")
    widened(world, repo)
    refused(world, repo, [NOTES, GUIDE], WIDER)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "past the hook")
    code, errors = judged(world, repo, tree=world.git(repo, "rev-parse", "HEAD"))
    assert (code, placed(errors)) == (1, [(UNREGISTERED, NOTES), (UNREGISTERED, GUIDE)]), errors
    assert {error["next"] for error in errors} == {WIDER}, errors


def test_ac345_the_patterns_then_the_wider_path_each_pass_the_hook_and_land(world):
    _, repo = landed(world, DEC, FILES, "docs/dec")
    bound(world, repo, "DEC-1", ENTRY)
    excluded(world, repo, "dec/notes.md", "other/guide.md")
    bound(world, repo, "DEC-1", ENTRY)
    widened(world, repo)
    commit(world, repo, "Store the decisions in docs")
    bound(world, repo, "DEC-1", ENTRY)
    land(world, repo)
    bound(world, repo, "DEC-1", ENTRY)
    on(world, repo, "guide")
    configure(repo, ', "other/guide.md"', "")
    commit(world, repo, "Take the guide's pattern back")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--ff-only", "guide")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "adopt", GUIDE), "adopt the guide")
    bound(world, repo, "DEC-2", GUIDE)


def test_ac345_a_new_file_beside_the_wider_path_waits_for_the_patterns_then_is_unstaged(world):
    _, repo = landed(world, DEC, FILES, "docs/dec")
    new = "docs/dec/new.md"
    widened(world, repo, "first")
    write(repo, {new: "# New\n\nText.\n"})
    world.git(repo, "add", "-A")
    refused(world, repo, [new, NOTES, GUIDE], WIDER)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "kept aside")
    excluded(world, repo, "dec/notes.md", "other/guide.md")
    widened(world, repo)
    write(repo, {new: "# New\n\nText.\n"})
    world.git(repo, "add", "-A")
    refused(world, repo, [new],
            f'git restore --staged -- {new} && git commit -m "Change the storage of dec" -- .tessera/registries.toml; then '
            "land that commit on main "
            f"(merge or pull request), and adopt again: git fetch origin && tessr adopt {new} --plan")


def test_ac345_a_path_that_gives_the_place_of_an_entry_to_another_file_renames_the_entry_first(world):
    _, repo = landed(world, DEC, {**FILES, "docs/a.md": "# Another page\n\nNo record.\n"}, "docs/dec")
    widened(world, repo, "first")
    refused(world, repo, [ENTRY, NOTES, GUIDE],
            "land the rename of docs/dec/a.md, whose place docs/a.md takes, alone on main (merge or pull request), run "
            "tessr sync, then make this change again")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "kept aside")
    named = "docs/dec/first.md"
    on(world, repo, "rename")
    world.git(repo, "mv", ENTRY, named)
    commit(world, repo, "Give DEC-1 a place of its own")
    land(world, repo)
    ok(world.tessr(repo, "sync"), "sync")
    widened(world, repo, "second")
    refused(world, repo, ["docs/a.md", NOTES, GUIDE], patterns("a.md", "dec/notes.md", "other/guide.md"))
    world.git(repo, "commit", "-q", "--no-verify", "-m", "kept aside too")
    excluded(world, repo, "a.md", "dec/notes.md", "other/guide.md")
    widened(world, repo)
    commit(world, repo, "Store the decisions in docs")
    land(world, repo)
    bound(world, repo, "DEC-1", named)


def test_ac345_a_pattern_escapes_the_wildmatch_characters_of_a_file_name(world):
    """A `next:` repeats no such name, so `found` ends with the patterns: read as the list they stand in, landed, they match
    the file they name."""
    odd = "docs/other/[a-z].md"
    _, repo = landed(world, DEC, {ENTRY: FILES[ENTRY], odd: "# Odd\n\nNo record.\n"}, "docs/dec")
    widened(world, repo, "first")
    errors = assert_refused_alike(world, repo, [(UNREGISTERED, odd)])
    assert errors[0]["next"] == ("land a pattern for each file named above, added to registries.dec.storage.exclude alone on "
                                 "main (merge or pull request), then this change")
    _, told, listed = errors[0]["found"].partition("; the patterns: ")
    assert told, errors[0]["found"]
    names = tomllib.loads(f"names = [{listed}]")["names"]
    assert len(names) == 1 and names != ["other/[a-z].md"], names
    world.git(repo, "commit", "-q", "--no-verify", "-m", "kept aside")
    on(world, repo, "patterns")
    configure(repo, 'exclude = ["notes.md"]', f'exclude = ["notes.md", {listed}]')
    commit(world, repo, "Keep the odd file out")
    land(world, repo)
    widened(world, repo)
    commit(world, repo, "Store the decisions in docs")
    land(world, repo)


# -- a File registry -----------------------------------------------------------------------------------------------------------------

RULES = """\
schema = 15

[project]
name = "wider-rows"

[registries.rules]
prefix = "RL"
title = "Rules"
counter_start = 1

[registries.rules.storage]
kind = "file"
path = "docs/rules.md"

[registries.rules.rows]
on = "heading"
level = 2
"""
ROW = "# Rules\n\n## RL-1 — One\n\nFirst rule.\n"
MORE = "docs/more.md"
SECOND = "\n## RL-2 — Two\n\nSecond rule.\n"


def test_ac345_a_file_registry_s_new_file_lands_without_the_row_it_brings(world):
    _, repo = landed(world, RULES, {"docs/rules.md": ROW, MORE: ROW + SECOND})
    bound(world, repo, "RL-1", "docs/rules.md")
    on(world, repo, "topic")
    configure(repo, 'path = "docs/rules.md"', f'path = "{MORE}"')
    world.git(repo, "add", "-A")
    refused(world, repo, [MORE],
            f"land this change without the row RL-2 of {MORE} on main (merge or pull request), then write it back and "
            f"adopt it: git fetch origin && tessr adopt {MORE}#RL-2 --plan")
    write_lf(repo / MORE, ROW)
    commit(world, repo, "Store the rules in more.md")
    land(world, repo)
    on(world, repo, "back")
    write_lf(repo / MORE, ROW + SECOND)
    planned = ok(world.tessr(repo, "adopt", f"{MORE}#RL-2", "--plan"), "the adoption's plan")
    assert planned.out.splitlines()[-1] == f"next: tessr adopt '{MORE}#RL-2'" or \
        planned.out.splitlines()[-1] == f"next: tessr adopt {MORE}#RL-2", planned.out
    ok(world.tessr(repo, "adopt", f"{MORE}#RL-2"), "the adoption")
    commit(world, repo, "Write the second rule back")
    bound(world, repo, "RL-2", MORE)


# -- a Registry whose Ledger has granted no number ----------------------------------------------------------------------------------------

ADR = """\
schema = 15

[project]
name = "wider-empty"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
STORED = 'path = "docs/adr"\n'
REDECLARED = 'path = "technical_docs/adr"\nfile_name = "{n:03}-{title}.md"\n'
DOCUMENTS = {"technical_docs/adr/001-a.md": "# A\n\nText.\n", "technical_docs/adr/002-b.md": "# B\n\nText.\n",
             "technical_docs/adr/README.md": "# Decisions\n\nThe index.\n",
             "technical_docs/adr/notes.md": "# Notes\n"}
NEW = "technical_docs/adr/003-c.md"


def redeclared(world, repo: Path, *excluded: str) -> None:
    """`adr` redeclared over its documents with `excluded`, a new document beside it, both staged."""
    listed = ", ".join(f'"{name}"' for name in excluded)
    text = (repo / CONFIGURATION).read_text("utf-8")
    kept = "".join(line for line in text.splitlines(keepends=True) if not line.startswith("exclude = "))
    write_lf(repo / CONFIGURATION, kept.replace(STORED, f"{REDECLARED}exclude = [{listed}]\n"))
    write(repo, {NEW: "# C\n\nText.\n"})
    world.git(repo, "add", "-A")


def test_ac345_an_empty_registry_names_the_one_file_its_template_does_not_number(world):
    _, repo = landed(world, ADR, DOCUMENTS)
    on(world, repo, "first")
    redeclared(world, repo, "README.md")
    refused(world, repo, ["technical_docs/adr/001-a.md", "technical_docs/adr/002-b.md", NEW,
                          "technical_docs/adr/notes.md"], patterns("notes.md", key="adr"))
    world.git(repo, "commit", "-q", "--no-verify", "-m", "kept aside")
    on(world, repo, "patterns")
    configure(repo, STORED, f'{STORED}exclude = ["notes.md"]\n')
    commit(world, repo, "Keep the notes out")
    land(world, repo)
    on(world, repo, "topic")
    redeclared(world, repo, "README.md", "notes.md")
    commit(world, repo, "Redeclare adr over its documents")
    land(world, repo)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    for number, path in enumerate(("technical_docs/adr/001-a.md", "technical_docs/adr/002-b.md", NEW), 1):
        bound(world, repo, f"ADR-{number}", path)


def test_ac345_an_empty_registry_names_each_file_that_states_one_number(world):
    # refs: ADR-8.2
    """Two files that state one number keep the projection from deciding as an unnumbered one does."""
    twice = {"technical_docs/adr/001-a.md": "# A\n\nText.\n", "technical_docs/adr/001-b.md": "# B\n\nText.\n",
             "technical_docs/adr/002-c.md": "# C\n\nText.\n"}
    _, repo = landed(world, ADR, twice)
    on(world, repo, "topic")
    configure(repo, STORED, REDECLARED)
    world.git(repo, "add", "-A")
    errors = [error for error in judged(world, repo)[1] if error["code"] == UNREGISTERED]
    assert [error["next"] for error in errors] == [patterns("001-a.md", "001-b.md", key="adr")] * len(twice), errors


# -- during a merge -----------------------------------------------------------------------------------------------------

def _patterns(world) -> tuple[Path, str]:
    _, repo = landed(world, DEC, FILES, "docs/dec")
    return repo, WIDER


def _rename(world) -> tuple[Path, str]:
    _, repo = landed(world, DEC, {ENTRY: FILES[ENTRY], "docs/a.md": "# Another page\n\nNo record.\n"}, "docs/dec")
    return repo, ("land the rename of docs/dec/a.md, whose place docs/a.md takes, alone on main (merge or pull request), run "
                  "tessr sync, then make this change again")


def _rows(world) -> tuple[Path, str]:
    _, repo = landed(world, RULES, {"docs/rules.md": ROW, MORE: ROW + SECOND})
    return repo, (f"land this change without the row RL-2 of {MORE} on main (merge or pull request), then write it back and "
                  f"adopt it: git fetch origin && tessr adopt {MORE}#RL-2 --plan")


SPLITS = pytest.mark.parametrize("split", [_patterns, _rename, _rows], ids=["patterns", "rename", "rows"])
BROUGHT = "guide/brought.md"


def _change(world, repo: Path) -> None:
    """The storage change of each split, staged."""
    old, new = ('path = "docs/dec"', 'path = "docs"') if "docs/dec" in (repo / CONFIGURATION).read_text("utf-8") else \
        ('path = "docs/rules.md"', f'path = "{MORE}"')
    configure(repo, old, new)
    world.git(repo, "add", CONFIGURATION)


def _tried(world, repo: Path) -> set[str]:
    """Each `next:` of the commit that the hook refuses."""
    ran = run_bounded(["git", "commit", "--no-edit", "-m", "try"] if not (repo / ".git/MERGE_HEAD").exists() else
                      ["git", "commit", "--no-edit"], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    said = ran.stdout + ran.stderr
    assert ran.returncode != 0 and f"error[{UNREGISTERED}]" in said, said
    lines = said.splitlines()
    return {lines[at + 1].strip().removeprefix("next: ") for at, text in enumerate(lines) if f"error[{UNREGISTERED}]" in text}


def _brings(world, repo: Path, theirs: str) -> None:
    """The branch `theirs` brings a page, and off `main` the storage change too, past the hook; `side` holds a page of its
    own, and merges `theirs`, its commit still to make."""
    git = world.git
    on(world, repo, "side")
    write(repo, {"side.md": "# Side\n"})
    commit(world, repo, "A page of ours")
    git(repo, "switch", "-q", "main")
    if theirs != "main":
        on(world, repo, theirs)
        _change(world, repo)
    write(repo, {BROUGHT: "# Brought\n"})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "A page")
    git(repo, "push", "-q", "origin", theirs)
    git(repo, "switch", "-q", "side")
    git(repo, "merge", "-q", "--no-commit", "--no-ff", theirs)


FIRST = ("if you staged a change of your own in this merge: take it out of the index, keep what the merge brought, finish "
         "the merge, then commit that change alone; if the merge brought it all: undo the merge, then ")


@SPLITS
def test_a_split_of_a_change_staged_in_a_merge_is_followed_and_keeps_what_the_merge_brought(world, split):
    # refs: AC-345, ADR-8.2, ADR-26.2.24.2
    git = world.git
    repo, everyday = split(world)
    _brings(world, repo, "main")
    _change(world, repo)
    assert _tried(world, repo) == {FIRST + everyday}
    git(repo, "restore", "--staged", "--", CONFIGURATION)
    ended = run_bounded(["git", "commit", "--no-edit"], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert ended.returncode == 0, ended.stdout + ended.stderr
    assert git(repo, "rev-list", "--parents", "-n", "1", "HEAD").count(" ") == 2, "no merge commit"
    assert git(repo, "show", f"HEAD:{BROUGHT}") == "# Brought" and (repo / BROUGHT).is_file(), "the document is lost"
    assert git(repo, "status", "--porcelain") == f"M {CONFIGURATION}", "the reader's change is not kept, unstaged"
    git(repo, "add", CONFIGURATION)
    assert _tried(world, repo) == {everyday}


@SPLITS
def test_a_split_of_a_change_that_the_merge_brought_undoes_it_and_loses_no_document(world, split):
    # refs: AC-345, ADR-8.2, ADR-26.2.24.2
    git = world.git
    repo, everyday = split(world)
    _brings(world, repo, "theirs")
    stood = git(repo, "rev-parse", "HEAD")
    assert _tried(world, repo) == {FIRST + everyday}
    git(repo, "merge", "--abort")
    assert (git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain")) == (stood, "")
    assert (repo / "side.md").is_file() and git(repo, "show", f"theirs:{BROUGHT}") == "# Brought"


def test_a_split_names_the_operation_under_way(world):
    # refs: AC-345, ADR-26.2.24.2
    repo, everyday = _patterns(world)
    on(world, repo, "side")
    write(repo, {BROUGHT: "# Brought\n"})
    commit(world, repo, "A page")
    world.git(repo, "revert", "--no-commit", "HEAD")
    _change(world, repo)
    assert _tried(world, repo) == {FIRST.replace("merge", "revert") + everyday}
