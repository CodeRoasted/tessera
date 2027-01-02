"""The page of an old commit, for a document whose file name states no number (ADR-6.2, AC-679): found by the record, or not told, and
then asked. A section is put above the cited one with each move, so that a page not found shows. A page that was a draft is in
`test_identity_draft_shift.py`."""

from __future__ import annotations

from pathlib import Path

import pytest

from tessr.citations import meaning
from tessr.citations.citations import Citation
from tessr.citations.identity import OUTSIDE, Verdict

from support.keptmeaning import REGISTRIES, land
from support.landedrepo import CONFIG, unhooked, write
from support.world import write_lf

OLD, MID, LAST = "docs/dec/page.md", "docs/dec/mid.md", "docs/dec/last/page.md"
NOTES, LINE = "notes.md", "We hold DEC-1.1 here.\n"
TEXT = "It is long enough, so that git sees one page under its two names, whatever its title is.\n"


def page(*sections: str, title: str = "Page") -> str:
    return f"# {title}\n\n{TEXT}" + "".join(f"\n## {n}. {name}\n\nThe text of {name}.\n" for n, name in enumerate(sections, 1))


BEFORE, SHIFTED = page("One", "Two"), page("New", "One", "Two")


def adopted(world) -> Path:
    """`DEC-1` adopted at `OLD`, landed; on the branch `work`."""
    registries = REGISTRIES.replace('file_name = "{PREFIX}-{n}.md"\n', "") + '\n[allocator]\nremote = "origin"\n'
    remote, repo = world.bare(), world.repo("repo")
    write(repo, {CONFIG: registries, OLD: BEFORE})
    world.commit_all(repo, "the page")
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.record_default(repo, remote)
    for argv in (("setup", "converge"), ("adopt", OLD)):
        done(world, repo, *argv)
    world.git(repo, "switch", "-q", "-c", "work")
    return repo


def done(world, repo: Path, *argv: str) -> None:
    ran = world.tessr(repo, *argv)
    assert ran.code == 0, ran.out + ran.err


def step(world, repo: Path, message: str, files: dict[str, str]) -> None:
    write(repo, files)
    unhooked(world, repo, message)


def moved(world, repo: Path, old: str, new: str, text: str) -> None:
    """The page moved and written again, not committed."""
    (repo / new).parent.mkdir(parents=True, exist_ok=True)
    world.git(repo, "mv", old, new)
    write_lf(repo / new, text)


def renamed(world, repo: Path, old: str, new: str) -> None:
    """The page renamed on `main`, as its text stands, and recorded there."""
    world.git(repo, "switch", "-q", "main")
    moved(world, repo, old, new, (repo / old).read_text("utf-8"))
    unhooked(world, repo, "renamed", push=True)
    done(world, repo, "sync")


def stale(world, repo: Path, tree: str = "HEAD") -> None:
    """The one finding of `tree` leads the line to where its section is now, and `tessr fix` ends it."""
    found = world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]
    assert [(one["code"], one["location"], one["expected"]) for one in found] == [("E-CITE-STALE", f"{NOTES}:1:9", "DEC-1.2")], found
    done(world, repo, "fix")
    assert (repo / NOTES).read_text("utf-8") == LINE.replace("1.1", "1.2")
    done(world, repo, "check")


@pytest.mark.parametrize("names", [(OLD, LAST), (OLD, MID, LAST)], ids=["renamed once", "renamed before the branch and after it"])
def test_a_line_of_a_branch_is_led_through_the_renames_of_main(world, names):
    # refs: AC-679
    repo = adopted(world)
    if len(names) == 3:
        renamed(world, repo, OLD, MID)
    world.git(repo, "switch", "-q", "-C", "work")
    step(world, repo, "the line", {NOTES: LINE})
    renamed(world, repo, *names[-2:])
    step(world, repo, "a section above", {LAST: SHIFTED})
    world.git(repo, "switch", "-q", "work")
    world.git(repo, "merge", "-q", "--no-verify", "--no-edit", "main")
    stale(world, repo)


@pytest.mark.parametrize("how", ["merge", "squash", "rebase"])
@pytest.mark.parametrize("synced", [False, True], ids=["not recorded", "recorded"])
def test_a_page_moved_retitled_and_relinked_in_one_commit_is_the_page_of_the_line(world, how, synced):
    # refs: AC-679
    repo = adopted(world)
    world.git(repo, "switch", "-q", "main")
    step(world, repo, "the line", {NOTES: LINE})
    world.git(repo, "switch", "-q", "-C", "work")
    moved(world, repo, OLD, LAST, page("New", "One", "Two", title="Another title"))
    done(world, repo, "relink", "DEC-1", LAST)
    unhooked(world, repo, "moved, retitled and relinked")
    land(world, repo, how)
    world.git(repo, "push", "-q", "--no-verify", "origin", "main")
    if synced:
        done(world, repo, "sync")
        write(repo, {NOTES: LINE})
    stale(world, repo)


def test_a_relink_that_is_not_committed_is_read(world):
    # refs: AC-679
    repo = adopted(world)
    step(world, repo, "the line", {NOTES: LINE})
    moved(world, repo, OLD, LAST, page("New", "One", "Two", title="Another title"))
    unhooked(world, repo, "moved and edited")
    done(world, repo, "relink", "DEC-1", LAST)
    for tree in ("staged", "worktree"):
        world.git(repo, "add", "-A")
        stale(world, repo, tree)
        write(repo, {NOTES: LINE})


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "another file at its old name"])
@pytest.mark.parametrize("title", ["One", "Won"], ids=["the title kept", "a new title"])
def test_a_page_that_nothing_tells_is_asked_about_and_one_answer_ends_it(world, title, beside):
    # refs: AC-679
    """The page is retitled, so no record holds its text, and the line is written after that."""
    repo, at = adopted(world), OLD
    if beside:
        renamed(world, repo, OLD, MID)
        world.git(repo, "switch", "-q", "-C", "work")
        at = MID
    step(world, repo, "retitled", {at: page("One", "Two", title="Retitled")})
    step(world, repo, "the line", {NOTES: LINE, **({OLD: page(title, title="A stranger")} if beside else {})})
    if beside:
        world.git(repo, "rm", "-q", OLD)
    moved(world, repo, at, LAST, page(title, "Two", "Three", title="Another title"))
    done(world, repo, "relink", "DEC-1", LAST)
    unhooked(world, repo, "moved, edited and relinked")
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [error["code"] for error in found] == ["E-CITE-HISTORY"], found
    assert "where nothing tells which file was DEC-1" in found[0]["message"] and "tessr fix confirm" in found[0]["next"], found
    done(world, repo, "fix", "confirm", "DEC-1.1")
    done(world, repo, "check")
    unhooked(world, repo, "answered")
    write(repo, {LAST: page("New", title, "Two", "Three", title="Another title")})
    stale(world, repo, "worktree")


def test_a_section_that_was_not_there_is_said_with_its_proof_or_not_at_all():
    # refs: AC-679
    for told in (meaning.Absent("it was not there"), meaning.Untold()):
        with pytest.raises(TypeError):
            bool(told)
    with pytest.raises((TypeError, ValueError)):
        Verdict(Citation(NOTES, 1, 8, 15, "DEC-1.1"), OUTSIDE)


@pytest.mark.parametrize("stood", [LAST, MID], ids=["of the same name", "of the same text"])
def test_the_page_of_a_merged_branch_is_the_file_that_the_merge_brought_in(world, stood):
    # refs: AC-679
    """Nothing else names it: the branch moved it and wrote it again, beside another file that is no Entry's."""
    repo, again = adopted(world), page("One", "Two", title="Said another way").replace(TEXT, "Every sentence of it is written anew, for other readers.\n")
    moved(world, repo, OLD, stood, again)
    step(world, repo, "the page, a line and a file beside it", {
        NOTES: LINE, "docs/dec/beside.md": "# Beside\n\nIt waits for its number.\n", ".tessera/moves": f"relink\tDEC-1\t{stood}\n"})
    if stood != LAST:
        moved(world, repo, stood, LAST, again)
        step(world, repo, "the page moved as it stands", {".tessera/moves": f"relink\tDEC-1\t{LAST}\n"})
    world.git(repo, "rm", "-q", "docs/dec/beside.md")
    unhooked(world, repo, "the file beside it is gone")
    land(world, repo, "merge")
    step(world, repo, "a section put above", {LAST: again.replace("## 1. One", "## 1. New\n\nIt is new.\n\n## 2. One").replace("## 2. Two", "## 3. Two")})
    stale(world, repo)
