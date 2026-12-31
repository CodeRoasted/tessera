"""A number that landed and was removed is given to no other document, and its own document keeps it: on real git, where
the history, the default branch and the Ledger say what was removed (ADR-2.2, *A removed number is never given again*).
The rule itself is judged on every case in `test_granting_every_case.py`; here, each place it reads from, and each line
that it prints, run as printed."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.installed import run_line
from support.ledgerlanded import ADR, CONFIG, REGISTRIES, configured, intact, land, mint, write_lf
from support.straycopy import stray
from support.view import ok
from support.world import Result

OLD, OTHER, SEVEN = "docs/adr/005-old.md", "docs/adr/005-other.md", "docs/adr/007-seven.md"
TEXT, ANOTHER = "# Old\n\nThe text of the old one.\n", "# Another\n\nNothing to do with the old one.\n"
SEVENTH = "# Seven\n\nThe text of seven.\n"


def removed(world, a: Path, path: str = OLD, text: str = TEXT, beside: dict[str, str] | None = None) -> str:
    """`path` landed by hand and removed, `beside` landed with the removal; the removing commit."""
    land(world, a, f"{path} by hand", {path: text})
    (a / path).unlink()
    return land(world, a, f"{path} removed", beside)


def below(world) -> tuple[Path, Path, str]:
    """The remote, clone `a` and the commit that removed DOC-5, which landed by hand below the counter, at 7: no act has
    recorded it since."""
    remote, a = intact(world)
    land(world, a, "DOC-7", {SEVEN: SEVENTH})
    ok(world.tessr(a, "adopt", SEVEN), "the claim of DOC-7")
    return remote, a, removed(world, a)


def first_ledger(world) -> tuple[Path, Path]:
    """The remote and a clone: DOC-2 was removed before the first Ledger, which records it removed."""
    seed = world.repo("seed")
    for name in ("001-one", "002-two", "003-three"):
        write_lf(seed / f"docs/adr/{name}.md", f"# {name}\n\nIts text.\n")
    world.commit_all(seed, "three documents")
    (seed / "docs/adr/002-two.md").unlink()
    world.write_config(seed, REGISTRIES)
    world.commit_all(seed, "one removed, and the configuration")
    remote = world.bare()
    world.git(seed, "push", "-q", str(remote), "HEAD:main")
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    assert rows(world, remote)[2][0] == "removed", "the premise"
    return remote, clone


def rows(world, remote: Path) -> dict[int, tuple[str, str]]:
    """Each row of the Ledger `adr` on the remote: its state and its locator."""
    lines = (line.split("\t") for line in (world.ledger_file(remote, ADR, "entries") or "").splitlines())
    return {int(number): (state, locator) for number, state, locator, _ in lines}


def refused(result: Result, code: str, exits: int = 1) -> str:
    """The `next:` of the one refusal of `result`, `code`, which `check` calls unfinished before the commit."""
    said = result.err + result.out
    assert (result.code, re.findall(r"(?:error\[|\[unfinished\]: )([A-Z-]+)", said)) == (exits, [code]), said
    return said.split("  next: ", 1)[1].splitlines()[0]


def typed(world, repo: Path, line: str) -> None:
    """`line` run as printed, then what its plan names to apply it."""
    planned = run_line(world, repo, line)
    assert planned.returncode == 0, f"{line}\n{planned.stdout}{planned.stderr}"
    if line.endswith("--plan"):
        apply = planned.stdout.strip().splitlines()[-1]
        assert apply.startswith("next: tessr "), planned.stdout
        ok(world.tessr(repo, *apply.split()[2:]), apply)


def choice(line: str, *conditions: str) -> list[str]:
    """The command that follows each of `conditions` in a `next:` that offers a choice."""
    found = []
    for condition in conditions:
        assert line.startswith(f"{condition}: "), line
        clause, _, line = line[len(condition) + 2:].partition("; ")
        found.append(clause)
    assert line == "", line
    return found


PRINTS = re.compile(r"(?:mkdir [^;]*?&& )?git (?:show \S+|restore \S+ -- \S+)")
"""What a `next:` gives to run for the text of a removed document, whether it prints it or writes it."""


def tree(repo: Path) -> dict[str, bytes | None]:
    """Each file and folder of the clone's working tree, and the bytes of each file."""
    return {path.relative_to(repo).as_posix(): path.read_bytes() if path.is_file() else None
            for path in repo.rglob("*") if ".git" not in path.relative_to(repo).parts}


def put_back(world, repo: Path, line: str, path: str, text: str) -> None:
    """What a person does with a `next:` that brings `path` back: he runs its command, which prints `text` and changes no byte
    of the tree, writes what it printed at `path`, and adopts it."""
    before = tree(repo)
    ran = run_line(world, repo, PRINTS.search(line)[0])
    assert tree(repo) == before, f"the line writes in the tree: {line}"
    assert (ran.returncode, ran.stdout) == (0, text), (line, ran.stderr)
    write_lf(repo / path, ran.stdout)
    typed(world, repo, f"tessr adopt {path} --plan")


@pytest.mark.parametrize("brought", [OTHER, OLD], ids=["another document", "the same document"])
@pytest.mark.parametrize("beside", ["alone", "with the greatest", "once the greatest is claimed"])
def test_a_removed_number_goes_to_its_own_document_alone(world, brought, beside):
    # refs: AC-draft-38e81b-7
    """DOC-5 was removed, then DOC-7 landed. Alone, DOC-5 is below a landed number, which no act passes (AC-621), its own
    document's included."""
    remote, a = intact(world)
    commit = removed(world, a, beside={SEVEN: SEVENTH})
    fresh = world.clone(remote, "fresh")
    if beside == "once the greatest is claimed":
        ok(world.tessr(fresh, "adopt", SEVEN), "the claim of DOC-7")
        assert rows(world, remote).get(5) == ("removed", "005-old.md"), "the claim records what was removed"
    write_lf(fresh / brought, TEXT if brought == OLD else ANOTHER)
    before = world.git(remote, "for-each-ref")
    said = world.tessr(fresh, "adopt", brought, *([SEVEN] if beside == "with the greatest" else []))
    if brought == OLD and beside != "alone":
        ok(said, "the same document")
        assert rows(world, remote)[5] == ("active", "005-old.md")
        return
    refused(said, "E-ALLOC-LANDED" if brought == OLD else "E-ADOPT-NUMBER-TAKEN")
    assert world.git(remote, "for-each-ref") == before, "nothing is adopted"
    if brought == OTHER:
        assert (f"{OTHER}: DOC-5 is {OLD}, which {commit[:12]} removed; a removed number is never given again; "
                "expected that document as it was, found another text") in said.err, said.err


@pytest.mark.parametrize("way", ["a new record", "that document, edited"])
def test_each_way_out_of_a_removed_number_runs_as_printed(world, way):
    # refs: AC-draft-38e81b-7
    """The document is back with one word changed, its title kept."""
    remote, a, commit = below(world)
    edited = TEXT.replace("text", "word")
    write_lf(a / OLD, edited)
    said = refused(world.tessr(a, "adopt", OLD), "E-ADOPT-NUMBER-TAKEN")
    new, _, same = said.partition("; if it is that document, edited: ")
    another = "docs/adr/another.md"
    assert new == f"if it is a new record: mv -n {OLD} {another} && tessr adopt {another} --plan", said
    assert same == f"put back the text that this prints, adopt it, then edit it again: git show {commit}^:{OLD}", said
    if way == "a new record":
        typed(world, a, new.partition(": ")[2])
        assert rows(world, remote)[8] == ("active", "another.md") and rows(world, remote)[5][0] == "removed"
    else:
        put_back(world, a, same, OLD, TEXT)
        assert rows(world, remote)[5] == ("active", "005-old.md")
        write_lf(a / OLD, edited)
    ok(world.tessr(a, "check"), "check")


@pytest.mark.parametrize("there", [True, False], ids=["a file there", "no file there"])
@pytest.mark.parametrize("scene", ["above the counter", "another document", "that document, edited"])
def test_no_line_that_brings_a_removed_document_back_writes_in_the_tree(world, scene, there):
    # refs: AC-draft-38e81b-7
    """The author may have written the document again at its place, a text that git does not hold: the line prints the old
    one, and changes no byte."""
    if scene == "above the counter":
        remote, a = intact(world)
        commit = removed(world, a)
    else:
        remote, a, commit = below(world)
    again = {OLD: "# Old\n\nWritten again this morning.\n"} if there or scene == "that document, edited" else {}
    for path, text in {**again, **({OTHER: ANOTHER} if scene == "another document" else {})}.items():
        write_lf(a / path, text)
    if scene == "above the counter":
        line = refused(world.tessr(a, "mint", "adr", "x"), "E-ALLOC-LANDED")
    else:
        line = refused(world.tessr(a, "adopt", OTHER if scene == "another document" else OLD), "E-ADOPT-NUMBER-TAKEN")
    if not there:
        (a / OLD).unlink(missing_ok=True)
    before = tree(a)
    ran = run_line(world, a, PRINTS.search(line)[0])
    assert tree(a) == before, f"the line writes in the tree: {line}"
    assert (ran.returncode, ran.stdout) == (0, TEXT), (line, ran.stderr)
    assert f"git show {commit}^:{OLD}" in line, line


def test_the_same_document_returns_at_another_place_and_is_edited_then(world):
    # refs: AC-draft-38e81b-7
    remote, clone = first_ledger(world)
    write_lf(clone / "docs/adr/002-moved.md", "# 002-two\n\nIts text.\n")
    world.git(clone, "add", "docs/adr/002-moved.md")
    named = refused(world.tessr(clone, "check"), "E-ENTRY-UNREGISTERED")
    assert named.startswith("tessr adopt docs/adr/002-moved.md"), named
    ok(world.tessr(clone, "adopt", "docs/adr/002-moved.md"), "the same document")
    assert rows(world, remote)[2] == ("active", "002-moved.md")
    write_lf(clone / "docs/adr/002-moved.md", "# 002-two\n\nIts text, edited.\n")
    ok(world.tessr(clone, "check"), "check")
    land(world, clone, "DOC-2 is back")
    (clone / "docs/adr/002-moved.md").unlink()
    land(world, clone, "and gone again")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    assert rows(world, remote)[2] == ("active", "002-moved.md"), "an Entry's deletion leaves it unbound"


@pytest.mark.parametrize("back", ["its text", "its title", "neither"])
def test_an_entry_whose_file_is_gone_is_known_by_its_text_or_its_title(world, back):
    # refs: AC-draft-38e81b-7
    remote, a = intact(world)
    place = "docs/adr/002-two.md"
    text, same = (a / place).read_text("utf-8"), back != "neither"
    back = {"its text": text, "its title": text + "\nRewritten.\n", "neither": ANOTHER}[back]
    (a / place).unlink()
    land(world, a, "its file is gone")
    before = world.git(remote, "rev-parse", ADR)
    write_lf(a / place, back)
    world.git(a, "add", place)
    checked = world.tessr(a, "check")
    assert world.git(remote, "rev-parse", ADR) == before, "no row changes"
    if same:
        ok(checked, "it is DOC-2")
        return
    another = "docs/adr/another.md"
    relink, new = choice(refused(checked, "E-ENTRY-UNREGISTERED"), "if this file is DOC-2, rewritten", "if it is a new record")
    assert (relink, new) == (f"tessr relink DOC-2 {place}", f"git mv {place} {another} && tessr adopt {another} --plan")
    (a / place).unlink()
    write_lf(a / "docs/adr/002-other.md", back)
    offered = refused(world.tessr(a, "adopt", "docs/adr/002-other.md"), "E-ADOPT-NUMBER-TAKEN")
    assert offered.startswith("if this file is DOC-2, rewritten: tessr relink DOC-2 docs/adr/002-other.md; "), offered


TASKED = REGISTRIES + """
[registries.tasks]
prefix = "TK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""


@pytest.mark.parametrize("brought", ["the same row", "another row"])
def test_a_removed_row_goes_back_to_its_own_text_alone(world, brought):
    # refs: AC-draft-38e81b-7
    empty, row = "# Tasks\n", "\n## TK-5 — By hand\n\nIts text.\n"
    remote = world.seeded_remote(TASKED, {"docs/tasks.md": empty})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    land(world, a, "TK-5 by hand", {"docs/tasks.md": empty + row})
    commit = land(world, a, "TK-5 removed", {"docs/tasks.md": empty})
    write_lf(a / "docs/tasks.md", empty + (row if brought == "the same row" else row.replace("Its text", "A new one")))
    said = world.tessr(a, "adopt", "docs/tasks.md")
    if brought == "the same row":
        assert "TK-5" in ok(said, "the same row").out
        return
    assert refused(said, "E-ADOPT-NUMBER-TAKEN") == (
        "if it is a new row: change its key, then adopt it; if it is that row, edited: put back the text that this "
        f"prints, adopt it, then edit it again: git show {commit}^:docs/tasks.md")


@pytest.mark.parametrize(("place", "what", "same"), [
    ("DEC-4.md", "neither", False), ("DEC-4.md", "its title", True), ("old/DEC-4.md", "its text", True)])
def test_a_number_that_another_head_gave_goes_to_the_document_it_records(world, place, what, same):
    # refs: AC-draft-38e81b-7
    """DEC-4 stands in a head that the Ledger lost, kept under another name; its file never landed."""
    s = stray(world)
    text = "# DEC-4 — Harbour\n\nIts text.\n"
    write_lf(s.author / "docs/dec/DEC-4.md", text)
    s.ok(s.author, "adopt", "docs/dec/DEC-4.md")
    s.put("dec-bak", s.at("dec"))
    s.put("dec", s.head)
    repo = s.clone("new")
    write_lf(repo / "docs/dec" / place, {"its text": text, "its title": text + "\nMore.\n",
                                         "neither": "# DEC-4 — Another\n\nAnother text.\n"}[what])
    said = s.run(repo, "adopt", f"docs/dec/{place}")
    ok(said, what) if same else refused(said, "E-ADOPT-NUMBER-TAKEN")


@pytest.mark.parametrize("act", ["mint", "converge"])
def test_the_ledger_records_what_was_removed_for_the_first_that_had_it(world, act):
    # refs: AC-draft-38e81b-8
    """Two documents had DOC-5, one after the other, below the counter."""
    remote, a, commit = below(world)
    removed(world, a, OTHER, ANOTHER)
    if act == "mint":
        assert mint(world, a, "Eight") == ["DOC-8"]
    else:
        ok(world.tessr(a, "setup", "converge"), "converge")
    entries = world.ledger_file(remote, ADR, "entries").splitlines()
    text = world.git(a, "rev-parse", f"{commit}^:{OLD}")
    assert f"5\tremoved\t005-old.md\t{text}" in entries, entries
    assert f"remove 5 {commit}" in world.ledger_file(remote, ADR, "op").splitlines()


def horizon(world, repo: Path) -> Result:
    return world.tessr(repo, "setup", "horizon", world.git(repo, "rev-parse", "HEAD"))


def test_the_horizon_frees_no_removed_number(world):
    # refs: AC-draft-38e81b-8
    remote, a, _ = below(world)
    line = refused(horizon(world, a), "E-HORIZON-REMOVED")
    assert line == "tessr setup converge"
    typed(world, a, line)
    ok(horizon(world, a), "the move, once the Ledger holds DOC-5")
    land(world, a, "the horizon moves")
    fresh = world.clone(remote, "fresh")
    write_lf(fresh / OTHER, ANOTHER)
    refused(world.tessr(fresh, "adopt", OTHER), "E-ADOPT-NUMBER-TAKEN")
    (fresh / OTHER).unlink()
    write_lf(fresh / OLD, TEXT)
    ok(world.tessr(fresh, "adopt", OLD), "the same document")


@pytest.mark.parametrize("way", ["gone for good", "wanted back"])
def test_above_the_counter_a_removed_number_stops_the_mint_and_the_horizon_with_the_same_ways_out(world, way):
    # refs: AC-draft-38e81b-8
    remote, a = intact(world)
    commit = removed(world, a, SEVEN, SEVENTH)
    kept = (f'if it was written by hand and is gone for good, land the line that keeps 7 from every document: '
            f'[registries.adr.reused] 7 = "{commit}" in {CONFIG}; if you want it back: ')
    lines = []
    for said, code in ((world.tessr(a, "mint", "adr", "x"), "E-ALLOC-LANDED"), (horizon(world, a), "E-HORIZON-REMOVED")):
        assert kept in (line := refused(said, code)) and "DOC-7" in said.err, said.err
        lines.append(line.partition(kept)[2])
    assert lines == [f"put back the text that this prints, then adopt it: git show {commit}^:{SEVEN}"] * 2, lines
    if way == "wanted back":
        put_back(world, a, lines[0], SEVEN, SEVENTH)
        assert rows(world, remote)[7] == ("active", "007-seven.md")
        return
    land(world, a, "7 is kept", configured(a, "", f'\n[registries.adr.reused]\n7 = "{commit}"\n'))
    ok(horizon(world, a), "the move, once a line holds DOC-7")
    land(world, a, "the horizon moves")
    fresh = world.clone(remote, "fresh")
    assert mint(world, fresh, "x", "y", "z") == ["DOC-5", "DOC-6", "DOC-8"]
    write_lf(fresh / "docs/adr/007-other.md", ANOTHER)
    refused(world.tessr(fresh, "adopt", "docs/adr/007-other.md"), "E-ADOPT-NUMBER-TAKEN")


@pytest.mark.parametrize("late", [False, True], ids=["excluded before the deletion", "excluded after it"])
def test_an_excluded_file_that_is_gone_keeps_its_number_and_stops_no_mint(world, late):
    # refs: AC-draft-38e81b-7
    remote, a = intact(world)
    declared = (a / CONFIG).read_text("utf-8")
    excluded = configured(a, 'file_name = "{n:03}-{title}.md"\n', 'file_name = "{n:03}-{title}.md"\nexclude = ["005-*.md"]\n')
    land(world, a, "DOC-5 by hand", {OLD: TEXT})
    if not late:
        land(world, a, "excluded", excluded)
    (a / OLD).unlink()
    land(world, a, "removed")
    if late:
        land(world, a, "excluded", excluded)
    fresh = world.clone(remote, "fresh")
    assert mint(world, fresh, "x", "y") == ["DOC-6", "DOC-7"]
    land(world, fresh, "the pattern is out", {CONFIG: declared})
    write_lf(fresh / OTHER, ANOTHER)
    refused(world.tessr(fresh, "adopt", OTHER), "E-ADOPT-NUMBER-TAKEN")
    (fresh / OTHER).unlink()
    write_lf(fresh / OLD, TEXT)
    ok(world.tessr(fresh, "adopt", OLD), "the same document")


def test_a_cut_clone_gives_no_number(world):
    # refs: AC-draft-38e81b-8
    remote, a, _ = below(world)
    land(world, a, "a later commit", {"README.md": "Later.\n"})
    cut = world.root / "cut"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(cut))
    world.clones.append(cut)
    before = world.git(remote, "for-each-ref")
    write_lf(cut / OTHER, ANOTHER)
    write_lf(cut / "docs/adr/loose.md", "# Loose\n")
    for argv in (("mint", "adr", "x"), ("adopt", OTHER), ("adopt", "docs/adr/loose.md")):
        assert refused(world.tessr(cut, *argv), "E-RESOLVE-SHALLOW", exits=2) == "git fetch --unshallow", argv
    assert world.git(remote, "for-each-ref") == before
    ok(world.tessr(cut, "mint", "adr", "--provisional", "x"), "a draft gives no number")
    world.git(cut, "fetch", "-q", "--unshallow")
    assert mint(world, cut, "x") == ["DOC-8"]


@pytest.mark.parametrize("first", ["the return", "the removal", "no return"])
def test_a_return_survives_a_reset(world, first):
    # refs: AC-draft-38e81b-8
    """Two heads after the first Ledger, which records DOC-2 removed: each gives DOC-4, and one has the return before it.
    The reset runs on the head that `first` names, and joins the other."""
    remote, a = first_ledger(world)
    kept = world.git(remote, "rev-parse", ADR)
    if first != "no return":
        write_lf(a / "docs/adr/002-two.md", "# 002-two\n\nIts text.\n")
        ok(world.tessr(a, "adopt", "docs/adr/002-two.md"), "the return")
    assert mint(world, a, "Four") == ["DOC-4"]
    land(world, a, "what this side holds")
    returned = world.git(remote, "rev-parse", ADR)
    world.git(remote, "update-ref", ADR, kept)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "adopt", "docs/adr/004-four.md"), "DOC-4 on the other side")
    current, joined = world.git(remote, "rev-parse", ADR), returned
    if first == "the return":
        current, joined = returned, current
        world.git(remote, "update-ref", ADR, current)
    world.git(remote, "update-ref", "refs/tessera/keep", joined)
    c = world.clone(remote, "c")
    world.git(c, "fetch", "-q", "origin", "refs/tessera/keep:refs/keep")
    reset = ("ledger", "reset", "adr", "--include", joined)
    plan = ok(world.tessr(c, *reset, "--plan", "--json"), "the reset's plan").json()
    ok(world.tessr(c, *reset, "--confirm", "adr", "--digest", plan["digest"]), "the reset")
    assert rows(world, remote)[2] == (("removed" if first == "no return" else "active"), "002-two.md")
