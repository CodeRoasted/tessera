"""A storage change that the tree alone makes too wide (ADR-8.2, AC-345): a file that stood, and that the new storage
alone makes a candidate, is told and refuses nothing; what the change adds, or puts at an Entry's place, is refused with
the line that ends it. The full check, `--changed` and the commit hook say so alike, and each merge commit passes
`tessr check --tree HEAD`."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.caused import assert_hook, assert_refused_alike, judged, write
from support.following import excluded as done_as_said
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


def question(*files: str, names: str, key: str = "dec") -> str:
    """The line of `files`, told because the new storage alone takes them (AC-draft-9b013e-1): `names`, the exclusion's items."""
    asks = ("if it is a record of {}", "if it is not") if len(files) == 1 else ("if all are records of {}", "if none is")
    last = "" if len(files) == 1 else "; if some are: adopt those by name, and exclude the others"
    return (f"{asks[0].format(key)}, once this has landed: tessr adopt {' '.join(files)} --plan; {asks[1]}: add {names} to "
            f"exclude under [registries.{key}.storage] in .tessera/registries.toml{last}")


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


def told(world, repo: Path, files: list[str], next_: str, tree: str = "staged") -> None:
    """The judged tree passes, and the full check and, of the staged tree, `--changed` tell `files` alone, the last with
    `next_`; the hook passes too."""
    for argv in ([], ["--changed"]) if tree == "staged" else ([],):
        answer = world.tessr(repo, "check", "--tree", tree, *argv, "--json")
        said = answer.json()
        assert (answer.code, said["errors"]) == (0, []), answer.out + answer.err
        listed = said["unregistered"]
        assert [item["path"] for item in listed] == files and listed[-1]["next"] == next_, listed
    if tree == "staged":
        assert_hook(world, repo, 0, [])


# -- a directory Registry that holds an Entry ------------------------------------------------------------------------------------

WIDER = question(NOTES, GUIDE, names='"dec/notes.md", "other/guide.md"')
RENAMED = "git mv docs/a.md docs/<another name>.md"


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


def test_ac345_a_path_that_takes_files_that_stood_tells_them_in_every_tree(world):
    # refs: AC-draft-2b4b1f-3, AC-draft-9b013e-1, ADR-8.2
    _, repo = landed(world, DEC, FILES, "docs/dec")
    widened(world, repo)
    told(world, repo, [NOTES, GUIDE], WIDER)
    commit(world, repo, "Store the decisions in docs")
    told(world, repo, [NOTES, GUIDE], WIDER, tree="HEAD")
    bound(world, repo, "DEC-1", ENTRY)
    land(world, repo)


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


def test_ac345_a_new_file_beside_the_wider_path_is_refused_alone_and_waits_for_the_change(world):
    # refs: AC-draft-2b4b1f-3, AC-draft-9b013e-1, ADR-8.2
    """What stood is told; what the change adds under the path that the Default branch reads is refused, and the line of its
    first route is followed to the adoption."""
    _, repo = landed(world, DEC, FILES, "docs/dec")
    new = "docs/dec/new.md"
    widened(world, repo)
    write(repo, {new: "# New\n\nText.\n"})
    world.git(repo, "add", "-A")
    refused(world, repo, [new],
            f"if it is a record of dec, land the change of registries.dec.storage without {new}, then add it back: git "
            f'fetch origin && tessr adopt {new} --plan; if it is not: add "dec/new.md" to exclude under '
            "[registries.dec.storage] in .tessera/registries.toml, in the same commit")
    world.git(repo, "rm", "-q", "--cached", new)
    (repo / new).unlink()
    commit(world, repo, "Store the decisions in docs")
    land(world, repo)
    write(repo, {new: "# New\n\nText.\n"})
    world.git(repo, "fetch", "origin")
    ok(world.tessr(repo, "adopt", new, "--plan"), "the adoption's plan")
    ok(world.tessr(repo, "adopt", new), "the adoption")
    bound(world, repo, "DEC-2", new)


def test_ac345_a_path_that_gives_the_place_of_an_entry_to_another_file_renames_that_file(world):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    _, repo = landed(world, DEC, {**FILES, "docs/a.md": "# Another page\n\nNo record.\n"}, "docs/dec")
    widened(world, repo)
    refused(world, repo, ["docs/a.md"], RENAMED)
    bound(world, repo, "DEC-1", ENTRY)
    world.git(repo, "mv", "docs/a.md", "docs/page.md")
    commit(world, repo, "Store the decisions in docs")
    land(world, repo)
    ok(world.tessr(repo, "sync"), "sync")
    bound(world, repo, "DEC-1", ENTRY)


def test_ac345_a_pattern_escapes_the_wildmatch_characters_of_a_file_name(world):
    # refs: AC-draft-9b013e-1, ADR-26.2.24.7
    """Done as the line says, the exclusion takes out the file that it names and not the one that it would match unescaped."""
    odd, plain = "docs/other/[a-z].md", "docs/other/b.md"
    _, repo = landed(world, DEC, {ENTRY: FILES[ENTRY], odd: "# Odd\n\nNo record.\n", plain: "# B\n\nText.\n"}, "docs/dec")
    widened(world, repo)
    listed = world.tessr(repo, "check", "--tree", "staged", "--json").json()["unregistered"]
    assert {item["path"] for item in listed} == {odd, plain}, listed
    line = next(item["next"] for item in listed if item["path"] == odd)
    text = (repo / CONFIGURATION).read_text("utf-8")
    write_lf(repo / CONFIGURATION, done_as_said(text, line.rpartition("if it is not: ")[2]))
    world.git(repo, "add", "-A")
    told(world, repo, [plain], question(plain, names='"other/b.md"'))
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
    # refs: AC-draft-9b013e-1, ADR-26.2.21
    """The row states a number that nobody granted, and `adopt` refuses a storage in flight, `E-ADOPT-CONFIG`: a line that
    names the adoption alone leads back to this refusal."""
    _, repo = landed(world, RULES, {"docs/rules.md": ROW, MORE: ROW + SECOND})
    bound(world, repo, "RL-1", "docs/rules.md")
    on(world, repo, "topic")
    configure(repo, 'path = "docs/rules.md"', f'path = "{MORE}"')
    world.git(repo, "add", "-A")
    errors = assert_refused_alike(world, repo, [(UNREGISTERED, MORE)])
    assert "land the change of registries.rules.storage without " in errors[0]["next"], errors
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


def test_ac345_an_empty_registry_tells_the_one_file_its_template_does_not_number(world):
    # refs: AC-345, AC-draft-2b4b1f-3
    _, repo = landed(world, ADR, DOCUMENTS)
    on(world, repo, "topic")
    redeclared(world, repo, "README.md")
    notes = "technical_docs/adr/notes.md"
    told(world, repo, [notes], question(notes, names='"notes.md"', key="adr"))
    commit(world, repo, "Redeclare adr over its documents")
    land(world, repo)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    for number, path in enumerate(("technical_docs/adr/001-a.md", "technical_docs/adr/002-b.md", NEW), 1):
        bound(world, repo, f"ADR-{number}", path)


def test_ac345_an_empty_registry_whose_files_state_one_number_twice_says_a_way_that_ends(world):
    # refs: AC-draft-9b013e-1, ADR-8.2, ADR-26.2.21
    """Two files that state one number keep the initialisation from deciding, so each file is refused; `adopt` refuses a
    storage in flight, `E-ADOPT-CONFIG`: a line that names the adoption alone leads back to this refusal."""
    twice = {"technical_docs/adr/001-a.md": "# A\n\nText.\n", "technical_docs/adr/001-b.md": "# B\n\nText.\n",
             "technical_docs/adr/002-c.md": "# C\n\nText.\n"}
    _, repo = landed(world, ADR, twice)
    on(world, repo, "topic")
    configure(repo, STORED, REDECLARED)
    world.git(repo, "add", "-A")
    errors = assert_refused_alike(world, repo, [(UNREGISTERED, path) for path in twice])
    stuck = [error["next"] for error in errors if re.search(r"(?:^|claim it: )tessr adopt ", error["next"])]
    assert stuck == [], "\n".join(stuck)


# -- during a merge -----------------------------------------------------------------------------------------------------

def _told(world) -> Path:
    return landed(world, DEC, FILES, "docs/dec")[1]


def _rename(world) -> Path:
    return landed(world, DEC, {ENTRY: FILES[ENTRY], "docs/a.md": "# Another page\n\nNo record.\n"}, "docs/dec")[1]


def _rows(world) -> Path:
    return landed(world, RULES, {"docs/rules.md": ROW, MORE: ROW + SECOND})[1]


CHANGES = pytest.mark.parametrize("started", [_told, _rename, _rows], ids=["told", "rename", "rows"])
BROUGHT = "guide/brought.md"


def _change(world, repo: Path) -> None:
    """The storage change of each case, staged."""
    old, new = ('path = "docs/dec"', 'path = "docs"') if "docs/dec" in (repo / CONFIGURATION).read_text("utf-8") else \
        ('path = "docs/rules.md"', f'path = "{MORE}"')
    configure(repo, old, new)
    world.git(repo, "add", CONFIGURATION)


def _ended(world, repo: Path) -> None:
    """The commit under way made through the hook, each `next:` that it is refused with followed as printed."""
    message = [] if (repo / ".git/MERGE_HEAD").exists() else ["-m", "the change"]
    for _ in range(3):
        ran = run_bounded(["git", "commit", "--no-edit", *message], cwd=repo, env=world.env, capture_output=True,
                          encoding="utf-8")
        said = ran.stdout + ran.stderr
        if ran.returncode == 0:
            return
        assert f"error[{UNREGISTERED}]" in said, said
        lines = said.splitlines()
        for line in {lines[at + 1].strip().removeprefix("next: ") for at, text in enumerate(lines)
                     if f"error[{UNREGISTERED}]" in text}:
            command = line.rpartition(": ")[2].replace("<another name>", "page")
            done = run_bounded(["sh", "-c", command], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
            assert done.returncode == 0, f"$ {command}\n{done.stdout}{done.stderr}"
    raise AssertionError(f"the lines do not end the refusal:\n{said}")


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


@CHANGES
@pytest.mark.parametrize("theirs", ["main", "theirs"], ids=["staged-in-it", "brought-by-it"])
def test_a_storage_change_in_a_merge_ends_with_it_and_keeps_what_the_merge_brought(world, started, theirs):
    # refs: AC-343, AC-draft-2b4b1f-3, ADR-8.2, ADR-26.2.24.2
    git, repo = world.git, started(world)
    _brings(world, repo, theirs)
    if theirs == "main":
        _change(world, repo)
    _ended(world, repo)
    assert git(repo, "rev-list", "--parents", "-n", "1", "HEAD").count(" ") == 2, "no merge commit"
    assert git(repo, "show", f"HEAD:{BROUGHT}") == "# Brought" and (repo / BROUGHT).is_file(), "the document is lost"
    assert git(repo, "show", "HEAD:side.md") == "# Side" and git(repo, "status", "--porcelain") == ""
    assert judged(world, repo, tree="HEAD") == (0, [])
    if started is not _rows:
        assert 'path = "docs"\n' in git(repo, "show", f"HEAD:{CONFIGURATION}") + "\n"
        bound(world, repo, "DEC-1", ENTRY)


def test_a_storage_change_in_a_revert_ends_with_it(world):
    # refs: AC-343, AC-draft-2b4b1f-4, ADR-26.2.24.2
    repo = _rename(world)
    on(world, repo, "side")
    write(repo, {BROUGHT: "# Brought\n"})
    commit(world, repo, "A page")
    world.git(repo, "revert", "--no-commit", "HEAD")
    _change(world, repo)
    _ended(world, repo)
    assert not (repo / BROUGHT).exists() and world.git(repo, "status", "--porcelain") == ""
    bound(world, repo, "DEC-1", ENTRY)
