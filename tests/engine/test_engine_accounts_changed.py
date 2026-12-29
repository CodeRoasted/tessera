"""A file of the clone that somebody changes while root's command is about to rewrite it (ADR-3.2.2, "Another
account"): nothing is written over what stands there, and the refusal says what the command found.

The change is made between two gits of the command (`support.accountgits`), or, where no git runs between the read and the
write, once the command has rewritten the first of many documents. A test says when the change came too late to judge."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from support.accountgits import Between, Kept
from support.accounts import PYTHON, ROOT, Accounts, refused
from support.environment import REGISTRIES
from support.world import WAIT_SECONDS

MINE = "The user's own line.\n"
ROWS = REGISTRIES.replace("[mcp]", """[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[mcp]""")


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def text(two, path: Path) -> str | None:
    said = two.run(ROOT, "cat", str(path))
    return said.out.decode("utf-8") if said.code == 0 else None


MANY = 60
CHANGES = {"other text": ("printf '%s' \"$2\" >> \"$1\"", "holds other text"), "gone": ('rm "$1"', "is gone")}


def many(two, clone: Path, cited: str) -> list[Path]:
    """`MANY` documents of the clone that cite `cited`, which one command rewrites one after the other, in the order of
    their names."""
    paths = [clone / f"docs/notes/{at:03}.md" for at in range(MANY)]
    source = "import pathlib, sys\nfor name in sys.argv[2:]:\n    pathlib.Path(name).parent.mkdir(exist_ok=True)\n" \
             "    pathlib.Path(name).write_text(sys.argv[1], 'utf-8')\n"
    two.ok(two.user, PYTHON, "-I", "-c", source, f"# Notes\n\nSee {cited}.\n", *map(str, paths))
    return paths


CHANGED = """import os, subprocess, sys, time
first, last, line, mine, begun = sys.argv[1:]
before, there = os.stat(first).st_ino, os.stat(last).st_ino
ready = subprocess.Popen(["sh", "-c", "echo; read go; " + line, "sh", last, mine], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
ready.stdout.readline()
open(begun, "w").close()
while os.stat(first).st_ino == before:
    time.sleep(0.0002)
early = os.stat(last).st_ino == there
ready.communicate(b"go")
assert ready.returncode == 0
print("early" if early else "late")
"""
"""Makes the change to the last of many documents once the first is rewritten, and prints whether the last was not. The shell
that makes it waits, started before: on a loaded machine its start outlasts the writing of all the others."""


def changed_between(two, paths: list[Path], line: str, *argv: str):
    """What root's `tessr <argv>` says where the last of `paths` is changed by `line` once it has rewritten the first: it
    has read them all by then. A run whose change came after the last was written judges nothing: it starts again."""
    kept, begun = Kept(two, two.root / f"clones-{two.user}"), two.root / "begun"
    for _ in range(5):
        kept.back()
        two.as_root("rm", "-f", str(begun))
        watch = two.left_running(ROOT, PYTHON, "-I", "-c", CHANGED, str(paths[0]), str(paths[-1]), line, MINE, str(begun),
                                 cwd=two.root, env=two.environment(ROOT))
        until = time.monotonic() + WAIT_SECONDS
        while two.run(ROOT, "test", "-e", str(begun)).code != 0:
            assert time.monotonic() < until, "the watch did not begin"
        said = two.tessr(ROOT, paths[0].parents[2], *argv)
        out, _ = watch.communicate(timeout=WAIT_SECONDS)
        if out.split() == [b"early"]:
            return said
    raise AssertionError(f"the premise: the change is made between the read and the write: {said}")


@pytest.mark.parametrize("change", sorted(CHANGES))
def test_a_document_that_changed_since_root_s_fix_read_it_is_not_written_over(two, change):
    # refs: AC-draft-6aa761-1
    """A section of `DEC-1` has another name than the one that the documents cite."""
    clone = two.clone(two.user)
    entry = clone / "docs/dec" / next(path for path in two.tree(clone / "docs/dec") if path.startswith("DEC-1"))
    two.ok(two.user, "rm", str(clone / "docs/dec/DEC-7.md"))
    two.write(two.user, entry, "# DEC-1 — First\n\n## Before\n\nThe text that is kept.\n")
    paths = many(two, clone, "DEC-1.before")
    for argv in (("add", "-A"), ("commit", "-q", "-m", "cited")):
        two.ok(two.user, two.git_program, *argv, cwd=clone)
    two.write(two.user, entry, "# DEC-1 — First\n\n## After\n\nThe text that is kept.\n")
    two.trusts(clone, two.root / f"clones-{two.user}/clone.git")
    line, left = CHANGES[change]
    said = changed_between(two, paths, line, "fix")
    assert text(two, paths[0]) == "# Notes\n\nSee DEC-1.after.\n", "the premise: tessr fix rewrites a document"
    refused(said, found=f"{paths[-1]}, which {left}", following="run the command again")
    assert b"the file changed after this command read it" in said.err, said
    expected = None if change == "gone" else "# Notes\n\nSee DEC-1.before.\n" + MINE
    assert text(two, paths[-1]) == expected, "what the user left is there as it was"


@pytest.mark.parametrize("change", ["other text", "a link"])
def test_a_file_of_rows_that_changed_after_the_push_of_a_mint_is_not_written_over(two, change):
    # refs: AC-draft-6aa761-1
    """The number is granted by then: a refusal gives the row to write by hand, and never says to mint again. What other
    text the mint reads after the push, it keeps."""
    clone, outside = two.clone(two.user, registries=ROWS), two.root / "outside"
    first = two.tessr(two.user, clone, "mint", "rul", "One")
    assert first.code == 0, first
    two.stop(two.user, clone)
    two.trusts(clone, two.root / f"clones-{two.user}/clone.git")
    file = clone / "docs/rulings.md"
    before = text(two, file)
    two.write(ROOT, outside, "Outside.\n")
    between = Between(two, f"printf '%s' \"{MINE}\" >> \"{file}\"" if change == "other text"
                      else f'mv "{file}" "{file}.kept" && ln -s "{outside}" "{file}"')
    between.ready(asked=" push ")
    said = two.tessr(ROOT, clone, "mint", "rul", "Two", env=between.environment())
    assert between.changes() == 1, f"the premise: the change is made after the push: {said}"
    assert text(two, outside) == "Outside.\n", "root's command wrote through the link"
    if change == "other text" and said.code == 0:
        after = text(two, file)
        assert after.startswith(before + MINE) and "RUL-2" in after, f"both texts are there: {after!r}"
        return
    following = refused(said, found=str(file), code="E-MINT-WRITE")
    assert "write the row" in following and "docs/rulings.md" in following and "tessr mint" not in following, following
    assert following.startswith(f"have {two.user} run this: "), f"the user writes the row, not root: {following}"
    assert b"RUL-2" in said.err and b"Two" in said.err, f"the refusal holds the row: {said}"
    kept = text(two, file.with_name("rulings.md.kept") if change == "a link" else file)
    assert kept == before + (MINE if change == "other text" else ""), f"what the user left is there as it was: {kept!r}"


@pytest.mark.parametrize("change", ["other text", "a link"])
def test_a_document_that_changed_after_the_push_of_a_sync_is_left_to_the_next(two, change):
    # refs: AC-draft-6aa761-1
    """The documents cite a draft that the sync grants its number: the last changes once the Ledger holds the number. Other
    text that the sync reads after that, it keeps, and rewrites the Citation beside it."""
    clone, outside = two.clone(two.user), two.root / "outside"
    said = two.tessr(two.user, clone, "mint", "dec", "Later", "--provisional", "--json")
    assert said.code == 0, said
    draft = json.loads(said.out)["id"]
    two.stop(two.user, clone)
    paths = many(two, clone, draft)
    two.trusts(clone, two.root / f"clones-{two.user}/clone.git")
    two.write(ROOT, outside, "Outside.\n")
    line = CHANGES[change][0] if change == "other text" else \
        f'cp -p "$1" "$1.kept" && ln -s "{outside}" "$1.new" && mv -f "$1.new" "$1"'  # so a document is there at each moment
    said = changed_between(two, paths, line, "sync")
    assert text(two, paths[0]) == "# Notes\n\nSee DEC-2.\n", "the premise: tessr sync rewrites a document"
    assert text(two, outside) == "Outside.\n", "root's command wrote through the link"
    if change == "other text" and said.code == 0:
        assert text(two, paths[-1]) == f"# Notes\n\nSee DEC-2.\n{MINE}", "both texts are there"
        return
    refused(said, found=str(paths[-1]), code="E-SYNC-CONFLICT")
    if change == "a link":
        two.ok(two.user, "mv", f"{paths[-1]}.kept", str(paths[-1]))
    own = f"# Notes\n\nSee {draft}.\n" + (MINE if change == "other text" else "")
    assert text(two, paths[-1]) == own, "what the user left is there as it was"
    two.kill_engines()
    again = two.tessr(ROOT, clone, "sync")
    assert again.code == 0 and text(two, paths[-1]) == own.replace(draft, "DEC-2"), f"the next sync writes what is left: {again}"
