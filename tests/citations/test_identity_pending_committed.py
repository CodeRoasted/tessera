"""Lines alike once they are committed (ADR-6.2): the history tells what each row means, a commit that folds a repair and
a row added later is asked about until a new commit answers, and a merge reads each row against the parent it is of."""

from __future__ import annotations

import itertools

import pytest

from support.pending import (ALPHA, BETA, FIX, GAMMA, NEW, ROWS, TWO, Scene, at, bare, cited_in_head, json_list, lines_of,
                             next_of_rows, numbers_of, rules)

START = (ALPHA, BETA, GAMMA)
INSERTED = (NEW, *START)
SENTENCE = "See {} for the cache.\n"
NEXT = next_of_rows(3, committed=True)


def squashed(world) -> tuple[Scene, str]:
    """A branch whose first commit inserts an item and repairs the two rows, and whose second adds a row for the new
    item, green at each commit; then squashed on `main`: the scene there, and the squash."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("checkout", "-q", "-b", "work")
    scene.items(*INSERTED)
    scene.fix()
    assert scene.text("list.md") == bare(2, 3)
    scene.commit("New, and the repair")
    assert scene.found("HEAD") == [], "the branch, repaired"
    scene.write("list.md", bare(1, 2, 3))
    scene.commit("a row for New")
    assert scene.found("HEAD") == [], "the branch, with its row added"
    scene.git("checkout", "-q", "main")
    scene.git("merge", "-q", "--squash", "work")
    return scene, scene.commit("the work, squashed")


def questions(scene: Scene, commit: str, tree: str = "HEAD") -> None:
    """The three rows are asked about, in the words for `commit`."""
    asked = scene.asked(tree)
    assert [(one.location, one.next) for one in asked] == [(f"list.md:{line}:3", NEXT) for line in (3, 4, 5)]
    for question, number, item in zip(asked, (1, 2, 3), INSERTED):
        assert question.message == (f'{at(number)} is "{item}" now, and nothing tells whether commit {commit[:12]} '
                                    "(Test) repaired these 3 lines")


def test_a_squash_that_folds_a_repair_and_an_added_row_is_asked_about_and_so_is_a_later_commit(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene, squash = squashed(world)
    questions(scene, squash)
    assert not scene.fix(), "`tessr fix` moved a row that is asked about"
    scene.write("other.md", "A file that cites nothing.\n")
    scene.commit("another file")
    questions(scene, squash)


ANSWERS = {"the rows as the branch meant them": (1, 2, 3), "the first two as they were before": (2, 3, 3)}


@pytest.mark.parametrize("meant", ANSWERS)
def test_a_new_commit_that_answers_every_row_ends_the_question(world, meant):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene, squash = squashed(world)
    rows = ANSWERS[meant]
    scene.write("list.md", "# List\n\n" + "".join(f"- {at(row)}, kept {place}\n" for place, row in enumerate(rows)))
    assert scene.found() == []
    assert not scene.fix()
    scene.commit("answered")
    assert scene.found("HEAD") == []
    scene.items(TWO, *INSERTED)
    scene.fix()
    assert numbers_of(scene.text("list.md")) == tuple(row + 1 for row in rows), "the answered rows are followed again"


def test_a_word_on_the_second_row_alone_leaves_the_two_others_asked_about_in_a_new_commit(world):
    # refs: ADR-6.2
    scene, squash = squashed(world)
    scene.write("list.md", f"# List\n\n- {at(1)}\n- {at(2)}, two\n- {at(3)}\n")
    scene.commit("answered in part")
    assert [one.location for one in scene.asked("HEAD")] == ["list.md:3:3", "list.md:5:3"]


def test_a_question_on_lines_alike_committed_past_the_hook_lasts(world):
    # refs: ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 2, 3))
    assert len(scene.asked()) == 3
    commit = scene.commit("past the hook")
    questions(scene, commit)
    assert not scene.fix()


@pytest.mark.parametrize("now", [(3, 2, 1), (3, 1, 2)], ids=["the other way", "the last on top"])
def test_a_question_lasts_through_a_commit_that_writes_the_rows_in_another_order(world, now):
    # refs: ADR-6.2
    """No row is answered, whichever of them git's blame gives to the new commit."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 2, 3))
    scene.commit("past the hook")
    scene.write("list.md", bare(*now))
    assert len(scene.asked()) == 3
    scene.commit("the rows in another order")
    assert len(scene.asked("HEAD")) == 3


def test_what_is_said_of_lines_alike_in_a_change_is_said_of_its_commit(world):
    # refs: ADR-6.2, AC-draft-e3d8c0-1
    """Every list of one to three rows in place of the rows 1, 2, over nine changes of the items, one state in three,
    each committed past the hook. An Address can hold another title than before it, or have held none. Of one row left
    alone, only a question is compared: the commit can be its author's word (RUL-27)."""
    changes = (INSERTED, (BETA, ALPHA, GAMMA), (BETA, GAMMA), (*INSERTED, "Last."), ("One.", BETA, GAMMA), ("One.", "Two.", GAMMA),
               ("One.", "Two."), (ALPHA, "Two.", GAMMA), (BETA, "Two."))
    states = [(items, now) for items in changes for size in (1, 2, 3)
              for now in itertools.product(range(1, len(items) + 1), repeat=size)][::3]
    scene = Scene(world)

    def put(number: int, items: tuple[str, ...], rows: tuple[int, ...]) -> None:
        scene.write(f"docs/dec/DEC-{number}.md", rules(*items, number=number))
        scene.write(f"lists/{number}.md", bare(*rows).replace("DEC-1.", f"DEC-{number}."))

    for number in range(3, 3 + len(states)):
        put(number, START, (1, 2))
    adopted = scene.tessr("adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out
    scene.commit("a list for each state")
    for number, (items, now) in enumerate(states, 3):
        put(number, items, now)

    def said(tree: str) -> dict[tuple[tuple[str, ...], tuple[int, ...]], list[tuple[int, str, str]]]:
        out: dict = {}
        for one in scene.found(tree):
            items, now = states[int(one.file[6:-3]) - 3]
            if one.asks or len(now) > 1:
                out.setdefault((items, now), []).append((one.line, one.code, one.expected))
        return out

    before = said("worktree")
    assert len(before) > 100
    scene.commit("each change, past the hook")
    after = said("HEAD")
    other = [state for state in {**before, **after} if after.get(state) != before.get(state)]
    assert not other, f"{len(other)} of {len(before)} lists read otherwise once committed: {other[:8]}"


@pytest.mark.parametrize("squash", [False, True], ids=["one after the other", "squashed into one"])
def test_the_rows_of_a_data_file_answered_in_two_commits_are_asked_about_again_once_squashed(world, squash):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, UGD-8.3.2.8
    """In a file that takes no word, an item is inserted and the rows are out in a commit, and written again in the next.
    The two are green, and so is `main` with both; the squash of the two holds what was asked about."""
    scene = Scene(world, {"rules.json": json_list(1, 2)})
    scene.git("switch", "-q", "-c", "work")
    scene.items(*INSERTED)
    scene.write("rules.json", json_list(1, 2, 3))
    assert len(scene.asked()) == 3
    scene.write("rules.json", json_list())
    assert scene.found() == []
    scene.commit("an item inserted, without the rows")
    scene.write("rules.json", json_list(1, 2, 3))
    assert scene.found() == []
    scene.commit("the rows again")
    assert scene.found("HEAD") == []
    scene.git("switch", "-q", "main")
    if squash:
        scene.git("merge", "-q", "--squash", "work")
        scene.commit("the answer, squashed")
        asked = scene.asked("HEAD")
        assert [one.next for one in asked] == [next_of_rows(3, committed=True)] * 3
        assert [cited_in_head(one.message) for one in asked] == [([], 0)] * 3, "a commit names no row of its parent"
    else:
        scene.git("merge", "-q", "--ff-only", "work")
        assert scene.found("HEAD") == []
        scene.items(TWO, *INSERTED)
        assert scene.fix() and scene.text("rules.json") == json_list(2, 3, 4)


def test_a_repair_a_commit_later_and_a_row_added_a_commit_later_are_green_at_each_commit(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2), "notes.md": SENTENCE.format(at(1))})
    scene.items(*INSERTED)
    scene.commit("New, and no repair")
    assert {one.next for one in scene.found("HEAD")} == {FIX}
    scene.fix()
    assert scene.text("list.md") == bare(2, 3)
    scene.commit("the repair")
    assert scene.found("HEAD") == []
    scene.write("list.md", bare(1, 2, 3))
    assert scene.found() == []
    scene.commit("a row for New")
    assert scene.found("HEAD") == []
    assert not scene.fix()


def test_an_insertion_taken_back_after_its_repair_was_committed_is_followed_back(world):
    # refs: AC-draft-e3d8c0-1
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.fix()
    scene.commit("New, and the repair")
    scene.items(*START)
    scene.fix()
    assert scene.text("list.md") == bare(1, 2)
    assert scene.found() == []


@pytest.mark.parametrize("shape", ROWS)
def test_the_row_left_alone_in_its_file_keeps_the_meaning_that_its_repair_gave_it(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """One change by commit: `New.` and the repair, then the row of `Beta.` out. The row left, `Alpha.`'s, has the bytes
    that `Beta.`'s had, so that blame gives it to the first commit, and no line of its file is alike to it any more."""
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(1, 2)})
    scene.items(*INSERTED)
    scene.fix()
    scene.commit("New, and the repair")
    scene.write(name, text(2))
    assert scene.found() == []
    scene.commit("the row of Beta out")
    assert scene.found("HEAD") == []
    assert not scene.fix(), f"the row of {ALPHA} was moved: {scene.text(name)}"
    scene.items(NEW, ALPHA, GAMMA, BETA)
    scene.commit("Beta and Gamma exchanged, which no row cites")
    assert scene.found("HEAD") == [], "a commit later"
    scene.items(NEW, TWO, *START)
    scene.fix()
    assert scene.text(name) == text(3)


def alone(scene: Scene) -> None:
    """Two commits of one change each: `New.` and the repair, then the row of `Beta.` out. The row 2 left is `Alpha.`'s,
    and blame gives it to the first commit of all, where it was `Beta.`'s."""
    scene.items(*INSERTED)
    scene.fix()
    scene.commit("New, and the repair")
    scene.write("list.md", bare(2))
    scene.commit("the row of Beta out")
    assert scene.found("HEAD") == []


WHERE = ["the working tree", "a commit", "a merged branch", "a renamed file"]


@pytest.mark.parametrize("where", WHERE)
@pytest.mark.parametrize("change", ["New taken back", "Alpha taken out"])
def test_a_row_that_blame_gives_to_its_neighbour_keeps_its_own_meaning(world, change, where):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """An item above `Beta.` goes, and `Beta.` is at 2 again: blame refuses nothing, and the row is `Alpha.`'s."""
    scene, file, back = Scene(world, {"list.md": bare(1, 2)}), "list.md", change == "New taken back"
    if where == "a merged branch":
        scene.git("checkout", "-q", "-b", "work")
    alone(scene)
    if where == "a renamed file":
        file = "renamed.md"
        scene.git("mv", "list.md", file)
        scene.commit("the file renamed")
        assert scene.found("HEAD") == []
    scene.items(*(START if back else (NEW, BETA, GAMMA)))
    if where != "the working tree":
        scene.commit(change)
    if where == "a merged branch":
        scene.git("checkout", "-q", "main")
        scene.write("other.md", "A file that cites nothing.\n")
        scene.commit("another file")
        scene.git("merge", "-q", "--no-ff", "-m", "merged", "work")
    (found,) = scene.found("worktree" if where == "the working tree" else "HEAD")
    assert (found.file, found.line) == (file, 3)
    if back:
        assert (found.code, found.next, found.expected) == ("E-CITE-STALE", FIX, at(1))
        scene.fix()
        assert scene.text(file) == bare(1)
    else:
        assert found.code == "E-CITE-IDENTITY" and f'cites "{ALPHA}"' in found.message, found


def test_a_row_keeps_its_meaning_when_the_item_of_the_row_it_stands_for_in_blame_is_taken_out(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The rows 1, 2, 3 are repaired to 1, 3, 4 and committed, and blame gives the 3 of `Beta.` to the first commit,
    where it was `Gamma.`'s. `Gamma.` and its row are then taken out: nothing that a row left means has gone."""
    scene = Scene(world, {"list.md": bare(1, 2, 3)})
    scene.items(ALPHA, NEW, BETA, GAMMA)
    scene.fix()
    assert scene.text("list.md") == bare(1, 3, 4)
    scene.commit("New, and the repair")
    scene.items(ALPHA, NEW, BETA)
    scene.write("list.md", bare(1, 3))
    assert scene.found() == []
    scene.commit("Gamma and its row out")
    assert scene.found("HEAD") == []


def past_the_hook(scene: Scene, name: str, text) -> str:
    """One commit that inserts `New.` and holds the rows 1 and 2."""
    scene.items(*INSERTED)
    scene.write(name, text(1, 2))
    return scene.commit("New, and two rows")


def by_a_squash(scene: Scene, name: str, text) -> str:
    """The same bytes: `New.` and the repair, then the row of `New.` on top, green at each commit, then squashed."""
    scene.git("checkout", "-q", "-b", "work")
    scene.items(*INSERTED)
    scene.fix()
    assert scene.text(name) == text(2), "the branch, repaired"
    scene.commit("New, and the repair")
    scene.write(name, text(1, 2))
    scene.commit("a row for New")
    assert scene.found("HEAD") == [], "the branch, with its row added"
    scene.git("checkout", "-q", "main")
    scene.git("merge", "-q", "--squash", "work")
    return scene.commit("the work, squashed")


def still_asked(scene: Scene, name: str, text, commit: str, tree: str) -> None:
    """The row 1, alone in its file, is asked about by the name of `commit`, and `tessr fix` leaves it."""
    (question,) = scene.asked(tree)
    assert (question.line, question.found) == (*lines_of(text(1), 1), at(1))
    assert question.message == (f'{at(1)} is "{NEW}" now, and nothing tells whether commit {commit[:12]} (Test) '
                                "repaired this line")
    assert question.next == next_of_rows(1, committed=True)
    assert not scene.fix(), f"`tessr fix` moved the row of {NEW}"


@pytest.mark.parametrize("folded", [past_the_hook, by_a_squash])
@pytest.mark.parametrize("shape", ROWS)
def test_a_list_of_one_again_keeps_the_question_of_the_commit_that_left_it(world, shape, folded):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """The row 1 stood for `Alpha.` before that commit and stands for `New.` since, or not: the row 2 taken out answers
    nothing."""
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(1)})
    commit = folded(scene, name, text)
    assert len(scene.asked("HEAD")) == 2
    scene.write(name, text(1))
    still_asked(scene, name, text, commit, "worktree")
    scene.commit("the row 2 out")
    still_asked(scene, name, text, commit, "HEAD")


def test_a_question_that_both_sides_hold_is_asked_in_their_merge(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """Left by a commit before the two sides part, and answered by neither: they agree on the rows, not on a meaning."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 2, 3))
    left = scene.commit("New, and a row added")
    scene.git("switch", "-q", "-c", "side")
    scene.write("list.md", "Above.\n\n" + bare(1, 2, 3))
    scene.commit("a line above")
    scene.git("switch", "-q", "main")
    scene.write("list.md", bare(1, 2, 3) + "\nBelow.\n")
    scene.commit("a line below")
    scene.git("merge", "-q", "--no-ff", "--no-commit", "side")
    assert [left[:12] in one.message for one in scene.asked("staged")] == [True] * 3
    scene.git("commit", "-q", "--no-verify", "-m", "merged")
    assert [left[:12] in one.message for one in scene.asked("HEAD")] == [True] * 3
    assert not scene.fix()


def test_a_question_left_on_a_line_stays_when_its_other_citation_is_edited(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """`DEC-1.1` is asked about, `DEC-2.1` beside it is not: an edit of the second answers nothing of the first."""
    def rows(*pairs: tuple[int, int]) -> str:
        return "# List\n\n" + "".join(f"- {at(first)} and {at(second, 2)}\n" for first, second in pairs)

    scene = Scene(world, {"list.md": rows((1, 1))})
    scene.items(*INSERTED)
    scene.write("list.md", rows((1, 1), (2, 1)))
    left = scene.commit("New, and a row added")
    scene.write("list.md", rows((1, 1)))
    scene.commit("the row out")
    scene.write("list.md", rows((1, 2)))
    (question,) = scene.asked()
    assert question.location == "list.md:3:3" and left[:12] in question.message
    assert not scene.fix()


def test_a_list_of_one_again_is_not_asked_about_where_the_repair_and_the_row_were_two_commits(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(1)})
    scene.items(*INSERTED)
    scene.fix()
    scene.commit("New, and the repair")
    scene.write("list.md", bare(1, 2))
    scene.commit("a row for New")
    scene.write("list.md", bare(1))
    assert scene.found() == []
    scene.commit("the row of Alpha out")
    assert scene.found("HEAD") == []
    assert not scene.fix()


@pytest.mark.parametrize("shape", ROWS)
def test_a_commit_that_changes_a_line_alone_before_and_after_it_is_never_asked_about(world, shape):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, RUL-27
    """`New.` is inserted and the row 1 written 3, past the hook: the commit is its author's word, for `Beta.`. Neither
    a row added below nor an item inserted above opens the question again."""
    name, text = ROWS[shape]
    scene = Scene(world, {name: text(1)})
    scene.items(*INSERTED)
    scene.write(name, text(3))
    assert len(scene.asked()) == 1, "nothing was asked: the case proves nothing"
    scene.commit("past the hook")
    assert scene.found("HEAD") == []
    scene.write(name, text(3, 4))
    assert scene.found() == []
    scene.commit("a row for Gamma")
    assert scene.found("HEAD") == []
    scene.items(TWO, *INSERTED)
    assert {one.next for one in scene.found()} == {FIX}
    scene.fix()
    assert scene.text(name) == text(4, 5)
    scene.commit("Two, and the repair")
    assert scene.found("HEAD") == []


def two_authors(world, onto: str, *rows: int) -> Scene:
    """One branch adds the row 3, for `Gamma.`; another inserts `New.` and repairs the two rows. The merge of the other
    into `onto` is in progress, its list written `rows`, and staged."""
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("branch", "added")
    scene.git("checkout", "-q", "-b", "inserted")
    scene.items(*INSERTED)
    scene.fix()
    scene.commit("New, and the repair")
    scene.git("checkout", "-q", "added")
    scene.write("list.md", bare(1, 2, 3))
    scene.commit("a row for Gamma")
    scene.git("checkout", "-q", onto)
    scene.world.git(scene.repo, "merge", "-q", "--no-commit", "--no-ff", {"added": "inserted", "inserted": "added"}[onto],
                    check=False)
    scene.items(*INSERTED)
    scene.write("list.md", bare(*rows))
    scene.add()
    return scene


@pytest.mark.parametrize("onto", ["added", "inserted"])
def test_the_rows_that_two_authors_wrote_alike_in_a_merge_are_both_asked_about(world, onto):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, AC-243
    """One of the two rows 3 is `Beta.`'s, repaired, and the other is `Gamma.`'s, as its author left it."""
    scene = two_authors(world, onto, 2, 3, 3)
    asked = scene.asked("staged")
    assert [(one.line, one.next) for one in asked] == [(line, next_of_rows(2)) for line in (4, 5)]
    assert [cited_in_head(one.message) for one in asked] == [([], 0)] * 2, "a merge has two sides: it names neither's rows"
    assert not scene.fix()
    scene.git("commit", "-q", "-m", "merged")
    assert [(one.line, one.next) for one in scene.asked("HEAD")] == [
        (line, next_of_rows(2, committed=True)) for line in (4, 5)]
    assert not scene.fix()
    scene.write("list.md", f"# List\n\n- {at(2)}\n- {at(3)}, Beta\n- {at(4)}, Gamma\n")
    assert scene.found() == []
    scene.commit("both answered")
    assert scene.found("HEAD") == []


@pytest.mark.parametrize("onto", ["added", "inserted"])
def test_the_rows_of_two_authors_all_repaired_in_their_merge_are_green_during_and_after(world, onto):
    # refs: AC-draft-e3d8c0-1, ADR-6.2, AC-243
    scene = two_authors(world, onto, 2, 3, 4)
    assert scene.found("staged") == []
    assert not scene.fix()
    scene.git("commit", "-q", "-m", "merged")
    assert scene.found("HEAD") == []
    assert not scene.fix()


def test_a_merge_in_progress_that_does_not_touch_the_file_reads_its_lone_row_as_on_a_commit(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.git("checkout", "-q", "-b", "other")
    scene.write("other.md", "A file that cites nothing.\n")
    scene.commit("another file")
    scene.git("checkout", "-q", "main")
    alone(scene)
    scene.git("merge", "-q", "--no-commit", "--no-ff", "other")
    assert (scene.repo / ".git" / "MERGE_HEAD").exists(), "no merge is in progress: the case proves nothing"
    assert scene.found() == [] and scene.found("staged") == []
    assert not scene.fix(), f"the row of {ALPHA} was moved"


@pytest.mark.parametrize("rows", [(1, 2), (2, 1)], ids=["in order", "the other way"])
def test_beside_the_row_of_an_item_taken_out_the_other_one_waits(world, rows):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    """`Alpha.` is taken out: the repair of `Beta.`'s row would write the bytes of `Alpha.`'s."""
    scene = Scene(world, {"list.md": bare(*rows)})
    scene.items(BETA, GAMMA)
    (gone,), (waits,) = lines_of(bare(*rows), 1), lines_of(bare(*rows), 2)

    def refused(tree: str) -> None:
        found = {one.line: one for one in scene.found(tree)}
        assert set(found) == {gone, waits}
        assert found[gone].code == "E-CITE-IDENTITY" and f'cites "{ALPHA}"' in found[gone].message
        assert found[waits].message == (f"{at(2)} cites a section that is at {at(1)} now, and line {gone}, alike to it, "
                                        "cites one that Tessera cannot follow")
        assert (found[waits].code, found[waits].expected, found[waits].found, found[waits].next) == (
            "E-CITE-STALE", at(1), at(2), f"answer line {gone} first")

    refused("worktree")
    assert not scene.fix()
    scene.commit("Alpha out, past the hook")
    refused("HEAD")


@pytest.mark.parametrize("rows", [(1, 2), (2, 1)], ids=["in order", "the other way"])
def test_an_item_taken_out_with_its_row_leaves_the_other_row_repaired(world, rows):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(*rows)})
    scene.items(BETA, GAMMA)
    scene.write("list.md", bare(2))
    scene.fix()
    assert scene.text("list.md") == bare(1)
    assert scene.found() == []
    assert not scene.fix()
    scene.commit("Alpha and its row out")
    assert scene.found("HEAD") == []


def test_a_repair_by_hand_to_the_bytes_of_a_row_whose_item_is_out_is_asked_about_with_it(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(BETA, GAMMA)
    scene.write("list.md", bare(1, 1))
    asked = scene.asked()
    assert [(one.line, one.next) for one in asked] == [(line, next_of_rows(2)) for line in (3, 4)]
    assert not scene.fix()
    scene.write("list.md", bare(1))
    assert scene.found() == []


def test_the_row_of_an_item_taken_out_is_refused_beside_a_row_added(world):
    # refs: AC-draft-e3d8c0-1, ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2)})
    scene.items(BETA, GAMMA)
    scene.write("list.md", bare(1, 2, 2))
    assert [one.line for one in scene.found() if one.code == "E-CITE-IDENTITY"] == [3]


def test_the_question_is_of_the_file_that_holds_it_alone(world):
    # refs: ADR-6.2
    scene = Scene(world, {"list.md": bare(1, 2), "other.md": bare(1, 2)})
    scene.items(*INSERTED)
    scene.write("list.md", bare(1, 2, 3))
    scene.write("other.md", bare(2, 3))
    scene.commit("one commit")
    asked = scene.asked("HEAD")
    assert [(one.file, one.line) for one in asked] == [("list.md", line) for line in lines_of(bare(1, 2, 3), 1, 2, 3)]
