"""`check` told what the work was before git wrote it again (ADR-6.2, ADR-8.2, AC-640): `--was <O>` gives the
rewritten commit the verdict of the merge that git did not write down. The expected value is always git's own merge of O,
judged with nothing told, beside the literal finding. Random histories: test_check_was_property.py."""

from __future__ import annotations

import pytest

from support.oddfiles import UNREADABLE, failing_reader
from support.rewritten import (BEFORE, CITING, CONFIGURATION, DEC_1, JOBS, NOTES, ROWS, ROWS_STALE, SHIFTED, STALE, desk,
                               either, forked, listing, moved, rebased)
from support.world import deletable, run_bounded, write_lf
from tessr.doors.client import Client

UNHOOKED = ("-c", "core.hooksPath=/dev/null")


def as_the_merge(here, old: str, base: str = "main") -> list:
    """What `check` told `old` finds in `HEAD`: the codes, places and expected values that it finds in git's merge of `old`,
    their trees equal. What a finding says it found can differ: the rebase meets each commit alone, the merge all at once."""
    merge = here.merged(old, base)
    assert here.must("rev-parse", f"{merge}^{{tree}}") == here.must("rev-parse", "HEAD^{tree}"), "the merge's tree"
    found, told = here.verdict("--tree", merge), here.told(old)
    assert [finding[:3] for finding in told] == [finding[:3] for finding in found], "the told verdict is the merge's"
    return told


# -- one verdict -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("notes, expected", [(CITING, [STALE]), (ROWS, ROWS_STALE)], ids=["sentence", "rows"])
def test_a_rebased_commit_told_its_old_tip_gets_the_verdict_of_the_merge(world, notes, expected):
    # refs: AC-640, ADR-6.2
    here, old = rebased(world, notes)
    assert here.verdict("--tree", "HEAD") == [], "told nothing, the commit is read as it stands"
    assert as_the_merge(here, old) == expected


def page(*sections: tuple[str, str]) -> str:
    """`DEC-1` in headings: each `(title, text)`."""
    return "# DEC-1 — Rules\n" + "".join(f"\n## {title}\n\n{text}\n" for title, text in sections)


def test_a_line_put_before_the_changes_of_its_section_gets_the_verdict_of_the_merge(world):
    # refs: AC-640
    """`topic` gives a section another title, gives it its own back, then cites it. `main` adds a namesake, which takes its
    Address. The rebase puts the line first: between the two titles, the namesake alone has the title."""
    here = desk(world)
    quiet, beta = ("Quiet", "Text of quiet."), ("Beta", "Text two.")
    here.land({DEC_1: page(quiet, ("Alpha", "Text one."), beta)})
    old = here.topic({DEC_1: page(quiet, ("Gamma", "Text one."), beta)}, {DEC_1: page(quiet, ("Alpha", "Text one."), beta)},
                     {NOTES: "It is DEC-1.alpha.\n"})
    assert here.verdict("--tree", "HEAD") == []
    main = here.land({DEC_1: page(("Alpha", "Another section."), quiet, ("Alpha", "Text one."), beta)})
    here.must("switch", "-q", "-C", "topic", main)
    here.must(*UNHOOKED, "cherry-pick", old, f"{old}~2", f"{old}~1")
    assert [code for code, *_ in as_the_merge(here, old)] == ["E-CITE-IDENTITY"]


CITED, OTHER = ("Alpha", "Text one."), ("Alpha", "Another section.")
LATER = {
    "the namesake is left alone": ("alpha", page(CITED), page(OTHER, CITED), page(OTHER, ("Omega", "Text one."))),
    "a new section has the title and the address": ("1", BEFORE, listing("Omega.", "Beta."), listing("Alpha.", "Omega.", "Beta.")),
    "a new section has the title": ("1", BEFORE, listing("Omega.", "Beta."), listing("Omega.", "Beta.", "Alpha."))}
"""The Address cited, the page there, what `main` makes of it, then what the commit after the rebase does."""


@pytest.mark.parametrize("cited, before, landed, then", LATER.values(), ids=LATER)
def test_the_question_of_a_rebase_is_still_asked_after_the_next_commit(world, cited, before, landed, then):
    # refs: AC-640, ADR-6.2
    """No commit written after the rebase says what the line meant before it."""
    here = desk(world)
    here.land({DEC_1: before, "other.md": "Main moves.\n"})
    old = here.topic({NOTES: f"It is DEC-1.{cited}.\n"})
    here.land({DEC_1: landed})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert [code for code, *_ in as_the_merge(here, old)] == ["E-CITE-IDENTITY"]
    here.commit({DEC_1: then})
    assert [code for code, *_ in here.told(old)] == ["E-CITE-IDENTITY"]


X, Y, REST = ("Alpha {#x}", "Text one."), ("Alpha {#y}", "Another section."), ("Beta", "Text two.")
SECTION_AFTER = {
    "its own section first": ([page(X, REST), page(X, REST, Y)], []),
    "the namesake first": ([page(REST, Y), page(X, REST, Y)], ["E-CITE-IDENTITY"]),
    "its own section dropped": ([page(REST, Y)], ["E-CITE-IDENTITY"]),
    "a page between that cannot be read": ([page(REST) + f"\n{UNREADABLE}\n", page(X, REST)], ["E-CITE-IDENTITY"])}
"""The pages after the line, and what `check` told the old tip finds."""


@pytest.mark.parametrize("pages, codes", SECTION_AFTER.values(), ids=SECTION_AFTER)
def test_a_line_put_before_its_section_means_it_or_is_asked_about_and_no_repair_moves_it(world, pages, codes):
    # refs: AC-640, ADR-6.2
    """`topic` adds a section, the line that cites it, then a namesake of another text."""
    failing_reader(world)
    here, line = desk(world), "It is DEC-1.x.\n"
    here.land({DEC_1: page(REST)})
    old = here.topic({DEC_1: page(X, REST)}, {NOTES: line}, {DEC_1: page(X, REST, Y)})
    here.must("switch", "-q", "-C", "topic", here.land({"other.md": "Main moves.\n"}))
    for files in ({NOTES: line}, *({DEC_1: text} for text in pages)):
        here.commit(files)
    assert [code for code, *_ in here.told(old)] == codes
    planned, done = here.tessr("fix", "--plan", "--was", old), here.tessr("fix", "--was", old)
    assert "+It is" not in planned.out and here.must("status", "--porcelain") == "", planned.out + done.out


LABELS = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "code"
syntax = "{label}. "
required = false
"""
ONE, TWO = ("D1. Alpha", "Text one."), ("D2. Alpha", "Another section.")
OWN_FIRST, NAMESAKE_FIRST = [page(ONE, REST), page(ONE, REST, TWO)], [page(REST, TWO), page(ONE, REST, TWO)]


@pytest.mark.parametrize("declared", ["by main", "after the line"])
@pytest.mark.parametrize("pages, found", [(OWN_FIRST, ("E-CITE-STALE", "DEC-1.D1")), (NAMESAKE_FIRST, ("E-CITE-IDENTITY", '"D1. Alpha"'))],
                         ids=["its own section first", "the namesake first"])
def test_a_line_put_before_its_section_is_compared_by_the_titles_that_two_forms_leave(world, pages, found, declared):
    # refs: AC-640, ADR-6.2, AC-280
    """The old work reads the heading `D1. Alpha` whole, the new one reads `D1. ` as a label."""
    here, line = desk(world), {NOTES: "It is DEC-1.d1-alpha.\n"}
    here.land({DEC_1: page(REST)})
    old = here.topic({DEC_1: page(ONE, REST)}, line, {DEC_1: page(ONE, REST, TWO)})
    form = {CONFIGURATION: here.read(CONFIGURATION) + LABELS}
    here.must("switch", "-q", "-C", "topic", here.land(form if declared == "by main" else {"other.md": "Main moves.\n"}))
    for files in (line, {"other.md": "Work.\n"} if declared == "by main" else form, *({DEC_1: text} for text in pages)):
        here.commit(files)
    assert [(code, expected) for code, _, expected, _ in here.told(old)] == [found]


def test_an_old_line_enters_at_the_first_page_that_holds_its_section_and_not_at_a_later_one(world):
    # refs: AC-640, ADR-6.2
    """The line is written beside a namesake, which the rewrite drops; the section then gets another text, which the line follows."""
    here, line = desk(world), {NOTES: "It is DEC-1.x.\n"}
    here.land({DEC_1: page(REST)})
    old = here.topic({DEC_1: page(X, REST)}, {DEC_1: page(X, REST, Y)}, line)
    here.must("switch", "-q", "-C", "topic", here.land({"other.md": "Main moves.\n"}))
    for files in (line, {DEC_1: page(X, REST)}, {DEC_1: page((X[0], "Its text edited."), REST)}):
        here.commit(files)
    assert here.told(old) == []


def test_a_section_that_the_fork_held_is_asked_about_when_a_later_commit_brings_it_back(world):
    # refs: AC-640, ADR-6.2
    """`main` adds the section, then the work cites it, then `main` takes it out: a commit after the rewrite is no proof."""
    here, line = desk(world), {NOTES: "It is DEC-1.x.\n"}
    here.land({DEC_1: page(REST)}, {DEC_1: page(X, REST)})
    old = here.topic(line)
    here.must("switch", "-q", "-C", "topic", here.land({DEC_1: page(REST)}))
    for files in (line, {DEC_1: page(X, REST)}):
        here.commit(files)
    assert [code for code, *_ in here.told(old)] == ["E-CITE-IDENTITY"]


MOVED = "docs/dec/v2/DEC-1.md"


HAD = {"nowhere": (page(REST), page(REST)), "at the fork and with the line": (page(X, REST), page(X, REST)),
       "at the fork alone": (page(X, REST), page(REST)), "a namesake with the line alone": (page(REST), page(REST, Y))}


@pytest.mark.parametrize("told", [True, False], ids=["known to the record", "known by its file name"])
@pytest.mark.parametrize("fork, entered", HAD.values(), ids=HAD)
def test_a_document_moved_edited_and_tied_back_is_not_absent_where_it_had_its_other_name(world, fork, entered, told):
    # refs: AC-640, ADR-6.2
    """The document has its first name at the fork and at the line. One commit then moves it, edits it and ties it back, and a later
    one brings the section. A page that lacks the title is passed over, known by the record or, for a document retitled since, by the number
    that its file name states."""
    here, line = desk(world), {NOTES: "It is DEC-1.x.\n"}

    def titled(text: str) -> str:
        return text if told else text.replace("Rules", "Another title")
    here.land({DEC_1: titled(fork)})
    old = here.topic(line) if fork == page(X, REST) else here.topic({DEC_1: titled(page(X, REST))}, line)
    here.must("switch", "-q", "-C", "topic", here.land({"other.md": "Main moves.\n"}))
    here.commit({DEC_1: titled(entered), **line})
    here.write({DEC_1: None, MOVED: titled(page(("Gamma", "Text three."), REST))})
    done = here.tessr("relink", "DEC-1", MOVED)
    assert done.code == 0, done.out + done.err
    here.commit({})
    here.commit({MOVED: titled(page(X, REST))})
    passed = (fork, entered) == HAD["nowhere"]
    assert [code for code, *_ in here.told(old)] == ([] if passed else ["E-CITE-IDENTITY"])
    here.tessr("fix", "--was", old)
    assert here.read() == line[NOTES]


@pytest.mark.parametrize("sections, codes", [([(X, REST)], []), ([(REST, Y), (X, REST, Y)], ["E-CITE-IDENTITY"])],
                         ids=["its own section", "the namesake first"])
def test_a_line_put_before_the_row_of_its_section_means_it_or_is_asked_about(world, sections, codes):
    # refs: AC-640, ADR-6.2
    """A row that the work creates in the file of a Registry: the file is there, and the row is not."""
    here, line = desk(world, jobs=True), {NOTES: "It is JOB-2.x.\n"}
    table = here.read(JOBS)

    def row(*held: tuple[str, str]) -> dict[str, str]:
        return {JOBS: f"{table}\n## JOB-2 — Two\n" + "".join(f"\n### {title}\n\n{text}\n" for title, text in held)}
    here.commit(row(X, REST))
    assert here.tessr("adopt", JOBS).code == 0
    here.must("reset", "-q", "--hard", "origin/main")
    old = here.topic(row(X, REST), line, row(X, REST, Y))
    here.must("switch", "-q", "-C", "topic", here.land({"other.md": "Main moves.\n"}))
    for files in (line, row(REST), *(row(*held) for held in sections)):
        here.commit(files)
    assert [code for code, *_ in here.told(old)] == codes


@pytest.mark.parametrize("declared", ["by main", "by the work"])
def test_the_page_at_the_fork_is_read_in_its_own_form(world, declared):
    # refs: AC-640, ADR-6.2, AC-280
    """At the fork, `D2. Alpha` is the whole title of a namesake, which `main` then drops. The labels are declared since."""
    here, line = desk(world), {NOTES: f"It is DEC-1.{'d1-alpha' if declared == 'by main' else 'D1'}.\n"}
    form = {CONFIGURATION: here.read(CONFIGURATION) + LABELS}
    main, work = (form, {}) if declared == "by main" else ({}, form)
    here.land({DEC_1: page(*([TWO] if declared == "by main" else []), REST)})
    old = here.topic({DEC_1: page(ONE, REST), **work}, line)
    here.must("switch", "-q", "-C", "topic", here.land({DEC_1: page(REST), "other.md": "Main moves.\n", **main}))
    for files in ({"more.md": "Work.\n", **work}, line, {DEC_1: page(ONE, REST)}):
        here.commit(files)
    assert [(code, expected) for code, _, expected, _ in here.told(old)] == (
        [("E-CITE-STALE", "DEC-1.D1")] if declared == "by main" else [])


CREATED = {
    "with its own section": ([page(X, REST), page(X, REST, Y)], []),
    "its own section next": ([page(REST), page(X, REST), page(X, REST, Y)], []),
    "with the namesake": ([page(REST, Y), page(X, REST, Y)], ["E-CITE-IDENTITY"]),
    "with the namesake alone": ([page(REST, Y)], ["E-CITE-IDENTITY"]),
    "the namesake next": ([page(REST), page(REST, Y), page(X, REST, Y)], ["E-CITE-IDENTITY"])}
"""What the commits after the line make of a document that the work creates."""


@pytest.mark.parametrize(("pages", "codes", "within"), [
    *(pytest.param(*case, False, id=name) for name, case in CREATED.items()),
    pytest.param(*CREATED["its own section next"], True, id="its own section next, the document within the commit of the line")])
def test_a_line_put_before_the_document_of_its_section_means_it_or_is_asked_about_and_no_repair_moves_it(world, pages, codes, within):
    # refs: AC-640, ADR-6.2
    """As above, neither `main` nor the fork holding the document. A file of its folder that is no Entry tells nothing of it."""
    here, line, path = desk(world), "It is DEC-3.x.\n", "docs/dec/DEC-3.md"
    pages = [text.replace("DEC-1", "DEC-3") for text in (*pages, page(X, REST), page(X, REST, Y))]
    here.commit({path: pages[-1]})
    assert here.tessr("adopt", path).code == 0
    here.must("reset", "-q", "--hard", "origin/main")
    here.land({"docs/dec/README.md": "# About\n\nDecisions.\n"})
    old = here.topic({path: pages[-2]}, {NOTES: line}, {path: pages[-1]})
    here.must("switch", "-q", "-C", "topic", here.land({"other.md": "Main moves.\n"}))
    made = pages[:-2]
    for files in ({NOTES: line, path: made.pop(0)} if within else {NOTES: line}, *({path: text} for text in made)):
        here.commit(files)
    assert [code for code, *_ in here.told(old)] == codes
    done = here.tessr("fix", "--was", old)
    assert here.read() == line, done.out + done.err


def test_the_finding_names_the_rewrite_and_each_of_the_two_meanings(world):
    # refs: AC-640, ADR-6.2, ADR-26.2.24.7
    here, old = rebased(world)
    assert here.check_lines("--tree", "HEAD", "--was", old, code=1) == [moved("rewrite", old), either(old)]


def test_a_section_reworded_on_main_gets_the_merges_finding(world):
    # refs: AC-640, AC-243
    here, old = rebased(world, after=listing("Alpha, at last.", "Beta."))
    assert [code for code, *_ in as_the_merge(here, old)] == ["E-CITE-IDENTITY"]


def test_an_address_that_holds_nothing_has_the_repair_alone(world):
    # refs: AC-640, ADR-6.2
    here = desk(world)
    here.land({DEC_1: listing("Alpha.", "Beta.", "Gamma.")})
    old = here.topic({NOTES: "Gamma is DEC-1.3.\n"})
    here.land({DEC_1: BEFORE})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert len(as_the_merge(here, old)) == 1
    _, step = here.check_lines("--tree", "HEAD", "--was", old, code=1)
    assert step == f"  next: if the section moved: tessr fix renumber --was {old[:12]} --plan DEC-1.3=<its new address>"


# -- the author's own line ---------------------------------------------------------------------------------------------------

def test_a_line_the_author_reworded_in_the_new_commit_is_his_writing(world):
    # refs: AC-640, RUL-27
    here, old = rebased(world)
    assert here.told(old) == [STALE]
    here.write({NOTES: "The first is DEC-1.1.\n"})
    here.must("commit", "-q", "--no-verify", "-a", "--amend", "--no-edit")
    assert here.told(old) == []


def test_a_line_the_solution_of_a_conflict_wrote_is_his_writing_and_the_one_it_kept_is_not(world):
    # refs: AC-640, RUL-27
    here = desk(world)
    here.land({NOTES: "First.\n"})
    old = here.topic({NOTES: "Alpha is DEC-1.1.\nBeta is DEC-1.2.\n"})
    here.land({DEC_1: SHIFTED, NOTES: "First, as main says.\n"})
    assert here.git(*UNHOOKED, "rebase", "main").returncode != 0, "the two sides conflict"
    here.write({NOTES: "Now DEC-1.1 is new.\nBeta is DEC-1.2.\n"})
    here.must("add", "-A")
    here.env["GIT_EDITOR"] = "true"
    here.must(*UNHOOKED, "rebase", "--continue")
    assert here.told(old) == [("E-CITE-STALE", "notes.md:2:9", "DEC-1.3", "DEC-1.2")]


def test_a_line_that_main_holds_itself_is_not_the_authors(world):
    # refs: AC-640, ADR-6.2
    """`main` wrote the same sentence once the item was inserted: it means the new item there."""
    here = desk(world)
    old = here.topic({NOTES: CITING, "own.md": "The first, DEC-1.1.\n"})
    here.land({DEC_1: SHIFTED}, {NOTES: CITING})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.told(old) == [("E-CITE-STALE", "own.md:1:12", "DEC-1.2", "DEC-1.1")]


# -- followed ----------------------------------------------------------------------------------------------------------------

BODY = "# Notes\n\nOne line.\nAnother line.\nA third line.\nA fourth line.\n\n"


@pytest.mark.parametrize("held", [pytest.param(BODY, marks=pytest.mark.slow), BODY.replace("Another", "A second")],
                         ids=["unchanged", "edited"])
@pytest.mark.parametrize("path", [pytest.param("renamed.md", marks=pytest.mark.slow), "docs/moved/notes.md"])
def test_the_file_renamed_on_main_is_followed(world, held, path):
    # refs: AC-640, ADR-6.2
    here = desk(world)
    here.land({NOTES: BODY})
    old = here.topic({NOTES: BODY + CITING})
    here.land({DEC_1: SHIFTED, NOTES: None, path: held})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert as_the_merge(here, old) == [("E-CITE-STALE", f"{path}:8:10", "DEC-1.2", "DEC-1.1")]


@pytest.mark.slow
def test_a_row_of_a_file_registry_of_headings_is_judged_too(world):
    # refs: AC-640
    here = desk(world, jobs=True)
    text = here.read(JOBS)
    old = here.topic({JOBS: text + "\nAlpha is DEC-1.1.\n"})
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    [(code, place, expected, _)] = as_the_merge(here, old)
    assert (code, expected) == ("E-CITE-STALE", "DEC-1.2") and place.startswith(f"{JOBS}:"), place


@pytest.mark.slow
def test_a_linked_worktree_gives_the_same_finding(world):
    # refs: AC-640
    here, old = forked(world)
    here.must("switch", "-q", "main")
    beside = here.repo.parent / "beside"
    here.must("worktree", "add", "-q", str(beside), "topic")
    world.clones.append(beside)
    here.must(*UNHOOKED, "rebase", "-q", "main", cwd=beside)
    assert here.told(old, cwd=beside) == [STALE]


@pytest.mark.slow
def test_in_local_mode_the_finding_is_given_before_the_branch_lands_and_after(world):
    # refs: AC-640, ADR-6.2
    here, old = forked(world, local=True)
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.told(old) == [STALE], "before it lands"
    here.must("switch", "-q", "main")
    here.must(*UNHOOKED, "merge", "-q", "--ff-only", "topic")
    assert here.told(old) == [STALE], "the Default branch holds the rewritten commits: they are those O does not hold"


def test_once_the_rebased_branch_is_pushed_to_main_the_finding_is_given_still(world):
    # refs: AC-640, ADR-6.2
    here, old = rebased(world)
    here.must("push", "-q", "--no-verify", "origin", "topic:main")
    here.must("fetch", "-q", "origin")
    assert here.must("rev-parse", "origin/main") == here.at()
    assert here.told(old) == [STALE]


@pytest.mark.slow
def test_a_rebase_onto_another_base_is_judged(world):
    # refs: AC-640
    here = desk(world)
    here.topic({"other.md": "Not cited.\n"}, name="under")
    old = here.topic({NOTES: CITING}, start="under")
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "rebase", "-q", "--onto", "main", "under", "topic")
    assert not (here.repo / "other.md").exists(), "the branch under it was left behind"
    assert here.told(old) == [STALE]


@pytest.mark.slow
def test_a_tree_that_drafts_gives_the_same_finding(world):
    # refs: AC-640
    here, old = forked(world)
    started = here.tessr("draft", "start")
    assert started.code == 0, started.out + started.err
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert "drafting: on" in here.tessr("status").out
    assert here.told(old) == [STALE]


@pytest.mark.parametrize("tree", ["staged", "worktree"])
def test_the_lines_not_yet_committed_are_read_with_the_old_tip_too(world, tree):
    # refs: AC-640, ADR-6.2
    here, old = forked(world)
    here.must("switch", "-q", "main")
    here.must("checkout", old, "--", NOTES)
    if tree == "worktree":
        here.must("reset", "-q", "--", NOTES)
        here.must("add", "-N", NOTES)
    assert here.verdict("--tree", tree) == []
    assert here.told(old, tree) == [STALE]
    assert here.check_lines("--tree", tree, "--was", old, code=1)[0] == moved("rewrite", old), "`moved`: it is made"


# -- what the contract states as a difference -----------------------------------------------------------------------------

def test_a_line_older_than_the_fork_put_back_by_the_author_is_refused_by_the_merge_alone(world):
    # refs: AC-640, AC-243, ADR-6.2
    here = desk(world)
    here.land({NOTES: CITING})
    old = here.topic({"own.md": "A file.\n"})
    here.land({NOTES: "Nothing cited.\n"}, {DEC_1: SHIFTED})
    here.must("switch", "-q", "--detach", "main")
    here.must("merge", "-q", "--no-ff", "--no-commit", "--no-verify", old)
    here.write({NOTES: CITING})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "-m", "the merge, the line put back")
    assert here.verdict("--tree", "HEAD") == [STALE], "the merge knows the line's own commit"
    tree = here.must("rev-parse", "HEAD^{tree}")
    here.must("switch", "-q", "topic")
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.write({NOTES: CITING})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--amend", "--no-edit")
    assert here.must("rev-parse", "HEAD^{tree}") == tree
    assert here.told(old) == [], "in the rewritten commit the line is his writing"


def test_a_section_edited_then_renamed_by_the_branch_is_followed_by_the_rebase_alone(world):
    # refs: AC-640, ADR-6.2
    """The one step of a merge meets a section with another title and another text; the rebase meets each alone."""
    here = desk(world)
    first = "# DEC-2 — Scope\n\n## Reach\n\nAll of it, and no more than that.\n"
    here.land({"docs/dec/DEC-2.md": first})
    edited = first.replace("All of it, and no more than that.", "Everything that a reader can open.")
    old = here.topic({NOTES: "Reach is DEC-2.reach.\n"}, {"docs/dec/DEC-2.md": edited},
                     {"docs/dec/DEC-2.md": edited.replace("## Reach", "## Extent"), NOTES: "Reach is DEC-2.extent.\n"},
                     {"own.md": "Last.\n"})
    here.land({DEC_1: SHIFTED})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    assert here.told(old) == [], "each step is followed"


def test_a_line_moved_to_another_file_in_the_same_work_is_read_as_new_writing(world):
    # refs: ADR-6.2, UG-10.2
    here, old = rebased(world, "Kept, DEC-2.\nAlpha is DEC-1.1.\n")
    here.write({NOTES: "Kept, DEC-2.\n", "elsewhere.md": "# Elsewhere\n\nText.\n\n" + CITING})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--amend", "--no-edit")
    assert here.check_lines("--tree", "HEAD", "--was", old) == [], "no finding, and no notice says so"


PLACES = {"worktree": ("--tree", "worktree"), "staged": ("--tree", "staged")}


@pytest.mark.parametrize("end", ["\n", "\r\n", ""], ids=["lf", "crlf", "no-last-newline"])
@pytest.mark.parametrize("state", ["unstaged", "announced", "staged"])
def test_text_not_committed_is_judged_line_by_line_as_it_stands(world, state, end):
    # refs: AC-640, ADR-6.2
    """O's line is written again by hand, between a line `main` holds and one of the author's own: that line alone is O's."""
    here = desk(world)
    here.land({"held.md": "Beta is DEC-1.2.\n"})
    name = "loose.md" if state == "announced" else "held.md"
    old = here.topic({name: "Beta is DEC-1.2.\n" + CITING})
    here.land({DEC_1: SHIFTED, "held.md": "Beta is DEC-1.3.\n"})
    here.must("switch", "-q", "-c", "again", "main")
    text = (end or "\n").join(("Beta is DEC-1.3.", "Alpha is DEC-1.1.", "The first is DEC-1.1 now.")) + end
    write_lf(here.repo / name, text)
    if state != "unstaged":
        here.must("add", *(["-N"] if state == "announced" else []), name)
    assert here.verdict("--tree", "worktree", "--was", old) == [(STALE[0], f"{name}:2:10", *STALE[2:])]


def test_the_staged_text_and_the_working_text_of_one_file_are_judged_each_as_it_stands(world):
    # refs: AC-640, ADR-6.2
    here = desk(world)
    old = here.topic({NOTES: CITING})
    here.land({DEC_1: SHIFTED})
    here.must("switch", "-q", "-c", "again", "main")
    here.write({NOTES: CITING})
    here.must("add", "-A")
    here.write({NOTES: "A line above.\n\nAlpha is DEC-1.1.\n"})
    assert here.verdict(*PLACES["staged"], "--was", old) == [STALE]
    assert here.verdict(*PLACES["worktree"], "--was", old) == [(STALE[0], "notes.md:3:10", *STALE[2:])]
    here.write({NOTES: "Alpha is DEC-1.2.\n"})
    assert here.verdict(*PLACES["worktree"], "--was", old) == []
    assert here.verdict(*PLACES["staged"], "--was", old) == [STALE]


# -- what `--was` takes ------------------------------------------------------------------------------------------------------

def test_a_commit_the_work_was_not_rewritten_from_gives_the_plain_verdict(world):
    # refs: AC-640, ADR-8.2
    here, old = rebased(world)
    assert here.told(old) == [STALE]
    for told in ("main", "HEAD", "main~1"):
        assert here.told(told) == [], told


@pytest.mark.parametrize("told", ["nosuch", "unrelated", "0" * 39 + "1"])
def test_a_commit_the_clone_does_not_hold_or_of_another_history_is_refused(world, told):
    # refs: AC-640, ADR-8.2
    here, _ = rebased(world)
    if told == "unrelated":
        here.must("branch", "unrelated", here.must("commit-tree", "-m", "alone", "HEAD^{tree}"))
    for command in (("check",), ("fix",), ("fix", "--plan")):
        result = here.tessr(*command, "--was", told)
        assert result.code == 1 and "error[E-CLI-USAGE]" in result.err, f"{command}: {result.out}{result.err}"
        assert "\n  next: find it in the branch's reflog: git reflog\n" in result.err, result.err


@pytest.mark.parametrize("argv", [("--changed", "--tree", "staged"), ("--propose",), ("--was", "HEAD")],
                         ids=["changed", "propose", "twice"])
def test_was_is_refused_beside_what_compares_other_trees_and_a_second_time(world, argv):
    # refs: AC-640, ADR-8.2
    here, old = rebased(world)
    result = here.tessr("check", "--was", old, *argv)
    assert result.code == 1 and "error[E-CLI-USAGE]" in result.err, result.out + result.err
    assert "--was is no option" not in result.err, result.err


def test_the_stamp_says_which_question_was_asked(world):
    # refs: AC-640, ADR-8.2, UGD-7
    here, old = rebased(world)
    told, plain = here.tessr("check", "--tree", "HEAD", "--was", old), here.tessr("check", "--tree", "HEAD")
    assert f", was {old[:12]}" in told.out + told.err, told.out + told.err
    assert ", was " not in plain.out + plain.err, plain.out + plain.err


def test_fix_confirm_takes_no_old_tip(world):
    # refs: ADR-8.2
    here, old = rebased(world)
    result = here.tessr("fix", "confirm", "--was", old)
    assert result.code == 1 and "error[E-CLI-USAGE]" in result.err, result.out + result.err
    planned = here.tessr("fix", "--plan", "--was", old)
    assert "error[" not in planned.out + planned.err and "+Alpha is DEC-1.2." in planned.out, planned.out + planned.err


def test_the_engine_takes_the_old_tips_in_a_field_of_the_request(world):
    # refs: UGD-21, ADR-8.2
    here, old = rebased(world)
    body = {"tree": "HEAD", "changed": False, "index_file": None}

    def asked(**more) -> dict:
        return Client(here.repo).request("POST", "/v1/check", {**body, **more})[1]

    assert asked()["errors"] == []
    told = asked(was=[old])
    assert "error" not in told, told["error"]
    assert [(error["code"], error["location"], error["expected"]) for error in told["errors"]] == [STALE[:3]]
    for refused in ({"was": ["f" * 40]}, {"was": [old], "tree": "staged", "changed": True}):
        assert asked(**refused)["error"]["code"] == "E-CLI-USAGE", refused


def test_no_command_leaves_a_trace_of_the_old_tip(world):
    # refs: AC-640, ADR-6.2
    here, old = rebased(world)

    def state() -> tuple:
        folder = {path.relative_to(here.repo).as_posix(): path.read_bytes() for path in sorted((here.repo / ".tessera").rglob("*"))
                  if path.is_file()}
        return here.must("for-each-ref"), here.must("--git-dir", str(here.remote), "for-each-ref"), folder, \
            (here.repo / ".git/config").read_bytes()

    before = state()
    assert before[2][CONFIGURATION], "the folder is read"
    assert here.told(old) == [STALE]
    here.tessr("fix", "--plan", "--was", old)
    done = here.tessr("fix", "--was", old)
    assert done.code == 0 and here.read() == "Alpha is DEC-1.2.\n", done.out + done.err
    assert state() == before
    kept = run_bounded(["grep", "-rlE", f"{old}|{old[:12]}", ".git/tessera"], cwd=here.repo, capture_output=True,
                       encoding="utf-8").stdout.split()
    assert [path for path in kept if "/index" not in path and not path.endswith(".log")] == [], "no clone state records O"


@pytest.mark.parametrize("damage", ["none", "missing", "cut"])
@pytest.mark.parametrize("whose", ["the-last", "an-older-one"])
def test_an_old_work_of_which_the_clone_lost_a_document_is_refused(world, whose, damage):
    # refs: AC-640, ADR-6.2
    """O and the commit before it changed the document that the line cites, each in its way, and `whose` wrote the line. No
    engine read them before: one that did still knows what the document held."""
    here = desk(world)
    works = [{DEC_1: listing("Alpha.", "Beta.", "Gamma.")}, {DEC_1: listing("Alpha.", "Beta.", "Gamma.", "Delta.")}]
    works[1 if whose == "the-last" else 0][NOTES] = CITING
    old = here.topic({"plain.md": "Not cited.\n"}, *works)
    oid = here.must("rev-parse", f"{old if whose == 'the-last' else old + '~'}:{DEC_1}")
    lost = here.repo / ".git/objects" / oid[:2] / oid[2:]
    here.must("reset", "-q", "--soft", "HEAD~2")
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    if damage == "none":
        assert here.verdict("--was", old) == [STALE]
        return
    held = lost.read_bytes()
    deletable(lost).unlink()
    if damage == "cut":
        lost.write_bytes(held[:9])
    done = here.tessr("check", "--was", old)
    printed = done.out + done.err
    assert done.code != 0 and "error[E-" in printed and "0 findings" not in printed, printed
