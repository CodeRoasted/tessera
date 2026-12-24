"""The title told where it changed (ADR-5.2, ADR-26.2.24.7): the lines that `tessr check` and the commit hook print, on
which trees, and on which they print none. Each silence is paired with the same document told."""

from __future__ import annotations

import pytest

from support.check import shim
from support.coins import HERS, HIS, KINDS, Clone, Coins, place, relink, told, two_numbers
from support.world import run_bounded

every_kind = pytest.mark.parametrize("kind", KINDS)
NOTICE = "tessr: notice[title]"


def printed(clone: Clone, *arguments: str) -> tuple[int, list[str]]:
    """The exit code of `tessr check` and its lines on titles, each with the `next:` line under it."""
    ran = clone.world.tessr(clone.repo, "check", *arguments)
    return ran.code, titles(ran.out + ran.err)


def titles(text: str) -> list[str]:
    lines = text.splitlines()
    return [line for at, line in enumerate(lines)
            if line.startswith(NOTICE) or (at and lines[at - 1].startswith(NOTICE) and line.startswith("  next: "))]


def minting(world, kind: str) -> Clone:
    """COIN-3 "Gamma" minted and committed on the first author's branch."""
    a = Coins(world, kind).a
    a.branch("work")
    assert a.minted() == 3
    return a


def lined(clone: Clone, number: int = 3) -> None:
    """The relink line that the notice prints, run and committed."""
    clone.run(relink(clone.kind, number))
    clone.save("the line")


# -- the lines, as printed -----------------------------------------------------------------------------------------------

@every_kind
def test_a_landed_document_is_told_on_one_line(world, kind):
    # refs: AC-draft-753603-2, ADR-26.2.24.7
    b = Coins(world, kind).b
    b.branch("work")
    b.put(2, "Omega", "b")
    item, lines = told(kind, 2, "Beta", "Omega", "landed")
    b.stage()
    assert printed(b, "--tree", "staged") == (0, lines)
    b.save()
    assert printed(b, "--tree", "HEAD") == (0, lines)
    assert world.tessr(b.repo, "check", "--tree", "HEAD", "--json").json()["retitled"] == [item]


@every_kind
def test_a_document_that_has_not_landed_is_told_on_two_lines(world, kind):
    # refs: AC-draft-753603-2, ADR-26.2.24.7
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    item, lines = told(kind, 3, "Gamma", "Renamed", "asks")
    assert len(lines) == 2 and printed(a, "--tree", "HEAD") == (0, lines)
    assert world.tessr(a.repo, "check", "--tree", "HEAD", "--json").json()["retitled"] == [item]


@every_kind
def test_a_document_beside_its_relink_line_is_told_on_one_line(world, kind):
    # refs: AC-draft-753603-2, ADR-26.2.24.7
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    lined(a)
    item, lines = told(kind, 3, "Gamma", "Renamed", "line")
    assert len(lines) == 1 and printed(a, "--tree", "HEAD") == (0, lines)
    assert world.tessr(a.repo, "check", "--tree", "HEAD", "--json").json()["retitled"] == [item]


@every_kind
def test_two_documents_are_told_in_the_order_of_their_numbers(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.put(2, "Omega", "b")
    b.did(1, "Psi", "a")
    assert b.verdict() == ([], [told(kind, 1, "Alpha", "Psi", "landed")[0], told(kind, 2, "Beta", "Omega", "landed")[0]])


# -- the relink line admits any text, and says so ------------------------------------------------------------------------------

@every_kind
def test_another_text_written_beside_the_line_passes_and_is_named(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    """A limit that ADR-5.2 states: the line answers for the place, not for a text."""
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    lined(a)
    a.did(3, "Other", HIS)
    assert a.verdict() == ([], [told(kind, 3, "Gamma", "Other", "line")[0]])


@every_kind
def test_another_text_beside_a_landed_line_whose_document_main_deleted_is_named(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    lined(a)
    a.land()
    a.on_main(lambda: a.drop(3))
    a.branch("again")
    a.did(3, "Other", HIS)
    found, notices = a.verdict()
    assert (found, [(item["id"], item["title"], "on" in item, "next" in item) for item in notices]) == (
        [], [("COIN-3", "Other", False, False)])


# -- where none stands ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", (False, True), ids=("no line", "the line in the tree"))
@every_kind
def test_a_title_put_back_is_told_no_more(world, kind, line):
    # refs: AC-draft-753603-2
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    if line:
        lined(a)
    assert len(a.verdict()[1]) == 1
    a.did(3, "Gamma", HERS)
    assert a.verdict() == ([], [])


@every_kind
def test_a_commit_of_mains_own_is_told_nothing(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.did(2, "Omega", "b")
    assert len(b.verdict()[1]) == 1
    b.git("push", "-q", "origin", "HEAD:main")
    b.fetch()
    assert (b.verdict(), b.verdict("default")) == (([], []), ([], []))


@every_kind
def test_an_entry_that_a_finding_names_is_told_nothing_beside_it(world, kind):
    # refs: AC-draft-753603-2
    """One tree holds a second document at COIN-3 and a new title at COIN-2: the finding alone, and the notice alone."""
    _, b = two_numbers(world, kind)
    b.did(2, "Omega", "b")
    found, notices = b.verdict()
    assert {code for code, _, _ in found} >= {"E-ENTRY-UNREGISTERED"}
    assert notices == [told(kind, 2, "Beta", "Omega", "landed")[0]]


# -- the files that a request judges ------------------------------------------------------------------------------------------------

def hooked(clone: Clone, tmp_path) -> tuple[int, list[str]]:
    """The commit of what is staged through the installed hook, which runs this build."""
    done = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=clone.repo,
                       env={**clone.world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    return done.returncode, titles(done.stdout + done.stderr)


@pytest.mark.parametrize("landed", (True, False), ids=("landed", "not landed"))
@every_kind
def test_the_commit_hook_tells_the_titles_of_the_files_it_judges_and_no_other(world, kind, landed, tmp_path):
    # refs: AC-draft-753603-2, ADR-26.2.24.7
    a = Coins(world, kind).a if landed else minting(world, kind)
    if landed:
        a.branch("work")
    assert world.tessr(a.repo, "setup", "hooks").code == 0
    number, was, how = (2, "Beta", "landed") if landed else (3, "Gamma", "asks")
    a.put(number, "Omega", "b")
    a.stage()
    assert hooked(a, tmp_path) == (0, told(kind, number, was, "Omega", how)[1])
    a.write("beside.md", "# Beside\n")
    a.stage()
    assert hooked(a, tmp_path) == (0, [])


@every_kind
def test_a_check_of_the_changed_files_tells_their_titles_alone(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.did(2, "Omega", "b")
    b.write("beside.md", "# Beside\n")
    b.stage()
    assert b.answer("staged", changed=True).get("retitled", []) == []
    assert len(b.answer("staged").get("retitled", [])) == 1
    b.save()
    b.put(2, "Psi", "b")
    b.stage()
    assert b.answer("staged", changed=True).get("retitled", []) == [told(kind, 2, "Beta", "Psi", "landed")[0]]


# -- told, never refused: two limits that ADR-5.2 states -----------------------------------------------------------------------------

@every_kind
def test_a_rebase_that_keeps_its_own_side_is_told_as_a_new_title(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    b.git("rebase", "-q", "origin/main", check=False)
    b.holds([*[row for row in b.rows("origin/main") if row[0] != 3], (3, "Delta", HIS)])
    b.git("add", "-A")
    if (b.repo / ".git" / "rebase-merge").exists():
        b.git("-c", "core.editor=true", "rebase", "--continue")
    else:  # a union merge stopped at no conflict and left both rows
        b.git("commit", "-q", "--amend", "--no-edit")
    assert b.git("rev-parse", "HEAD~1") == b.git("rev-parse", "origin/main"), "the premise: one commit after main"
    assert b.verdict() == ([], [told(kind, 3, "Gamma", "Delta", "landed")[0]])


@every_kind
def test_one_commit_that_writes_a_document_over_a_landed_one_is_told_as_a_new_title(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    b = Coins(world, kind).b
    b.branch("work")
    b.did(2, "Delta", HIS)
    assert b.verdict() == ([], [told(kind, 2, "Beta", "Delta", "landed")[0]])


# -- beside the rule on names that change hands (AC-28): these need that rule too ---------------------------------------------------------

def exchange(clone: Clone, first: str = "Alpha", second: str = "Beta") -> None:
    """COIN-1.md and COIN-2.md hold each other's document, titled as given."""
    old, new = clone.text(place("file", 1)), clone.text(place("file", 2))
    clone.write(place("file", 1), new.replace("Beta", second))
    clone.write(place("file", 2), old.replace("Alpha", first))
    clone.save("exchanged")


def test_two_files_that_exchange_their_documents_are_the_exchange_alone(world):
    # refs: AC-draft-753603-2, AC-28
    b = Coins(world, "file").b
    b.branch("work")
    exchange(b)
    found, notices = b.verdict()
    assert ([code for code, _, _ in found if code.startswith("E-ENTRY")], notices) == (["E-ENTRY-UNBOUND"] * 2, [])


@pytest.mark.parametrize("first, second", (("Alpha, edited", "Beta"), ("Alpha, edited", "Beta, edited")))
def test_two_files_exchanged_and_edited_are_two_new_titles(world, first, second):
    # refs: AC-draft-753603-2, AC-28
    b = Coins(world, "file").b
    b.branch("work")
    exchange(b, first, second)
    assert b.verdict() == ([], [told("file", 1, "Alpha", second, "landed")[0],
                                told("file", 2, "Beta", first, "landed")[0]])


@pytest.mark.parametrize("commits", (1, 2))
def test_a_file_moved_away_with_another_written_at_its_name_is_the_choice_of_names_alone(world, commits):
    # refs: AC-draft-753603-2, AC-28
    b = Coins(world, "file").b
    b.branch("work")
    b.git("mv", place("file", 2), "docs/coins/beta.md")
    if commits == 2:
        b.save("moved")
    b.put(2, "Omega", HIS)
    b.save("another in its place")
    found, notices = b.verdict()
    assert notices == [] and found, "the choice of AC-28 stands, and no notice"
    assert not [message for _, message, _ in found if "is another document" in message], found
