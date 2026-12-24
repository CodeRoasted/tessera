"""A shift and an exchange of file names, from the findings of the branch to the default branch (AC-28, ADR-5.2): each
finding gives its own relink line, the lines clear them, and the branch lands by any merge with each number on its own
document, before `tessr sync` and after it."""

from __future__ import annotations

import itertools

import pytest

from support.exchanged import ENDS, Names, at, document, exchanged, own, relink, relinks, with_its_lines

HOWS = ("fast-forward", "rebase", "merge", "squash")


def told(errors: list[dict]) -> list[tuple[str, str, str, str]]:
    """Each finding: its code, its location, the end of its message that says where a document stands, its `next:`."""
    return sorted((error["code"], error["location"], error["message"][error["message"].rfind("its document stands at"):]
                   if "its document stands at" in error["message"] else error["message"], error["next"])
                  for error in errors)


def refused(act: str) -> list[tuple[str, str, str, str]]:
    homes = {"DEC-5": at("old"), "DEC-6": at("other"), "DEC-7": at("last")}
    found = [("E-ENTRY-UNBOUND", homes[entry], f"its document stands at {path}", f"tessr relink {entry} {path}")
             for entry, (path, _) in ENDS[act].items()]
    if act == "shift":
        found.append(("E-ENTRY-UNREGISTERED", at("third"), f"the file is DEC-6's document, moved from {at('other')}",
                      relink(6, "third")))
    return sorted(found)


@pytest.mark.parametrize("commits", [1, 2], ids=["one-commit", "two-commits"])
@pytest.mark.parametrize("act", ["shift", "exchange", "turn"])
def test_each_number_of_a_change_of_names_is_refused_with_its_own_relink(world, act, commits):
    # refs: AC-28, ADR-5.2
    """In the staged tree, in the working tree, where an unregistered file is unfinished work, and in `HEAD`."""
    names = exchanged(world, act, commits)
    assert told(names.errors("staged")) == refused(act)
    worktree = names.answer("worktree")
    assert told(worktree["errors"]) == [each for each in refused(act) if each[0] == "E-ENTRY-UNBOUND"]
    assert told(worktree.get("unfinished", [])) == [each for each in refused(act) if each[0] != "E-ENTRY-UNBOUND"]
    names.commit()
    assert told(names.errors("HEAD")) == refused(act)


@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_with_changed_a_change_of_names_gets_the_same_findings(world, act):
    # refs: AC-28
    names = exchanged(world, act)
    assert told(names.errors("staged", changed=True)) == refused(act)
    worktree = names.answer("worktree", changed=True)
    assert told([*worktree["errors"], *worktree.get("unfinished", [])]) == refused(act)
    names.commit()
    assert told(names.errors("HEAD", changed=True)) == refused(act)


@pytest.mark.parametrize("act, order", [(act, order) for act, count in (("shift", 2), ("exchange", 2), ("turn", 3))
                                        for order in ([*range(count)], [*reversed(range(count))])],
                         ids=lambda value: value if isinstance(value, str) else "".join(map(str, value)))
def test_the_lines_clear_every_finding_in_either_order(world, act, order):
    # refs: AC-28
    names = exchanged(world, act)
    lines = relinks(act)
    for index in order:
        names.run(lines[index])
    assert names.moves() == ["\t".join(lines[index].split()[1:]) for index in order]
    for tree in ("staged", "worktree"):
        answer = names.answer(tree)
        assert (answer["errors"], answer.get("unfinished", [])) == ([], [])
        assert names.ends(*numbers(act), tree=tree) == ENDS[act]


def numbers(act: str) -> list[int]:
    return [int(entry[4:]) for entry in ENDS[act]]


def lands(names: Names, act: str, how: str) -> None:
    """`work` landed on `main`: nothing is found and each number is on its own document, before `tessr sync` and after
    it, and the sync deletes the lines it recorded."""
    names.land(how)
    assert names.errors("default") == [], f"landed by a {how}"
    assert names.ends(*numbers(act), tree="default") == ENDS[act]
    names.service.sync()
    assert names.moves() == [], "recorded, the lines go"
    names.commit("what sync wrote")
    names.push()
    assert names.errors("default") == []
    assert names.ends(*numbers(act), tree="default") == ENDS[act]


@pytest.mark.parametrize("how", HOWS)
@pytest.mark.parametrize("commits", [1, 2], ids=["one-commit", "two-commits"])
@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_landed_in_local_mode_each_number_is_on_its_own_document(world, act, commits, how):
    # refs: AC-28
    lands(with_its_lines(world, act, commits), act, how)


@pytest.mark.parametrize("act, commits, how", [
    (act, 1 + index % 2, how) for (index, how), act in itertools.product(enumerate(HOWS), ("shift", "exchange"))])
def test_landed_through_a_remote_each_number_is_on_its_own_document(world, act, commits, how):
    # refs: AC-28
    lands(with_its_lines(world, act, commits, remote=True), act, how)


def test_three_names_that_turn_land_each_number_on_its_own_document(world):
    # refs: AC-28
    lands(with_its_lines(world, "turn"), "turn", "squash")


@pytest.mark.parametrize("act, remote, how", [
    ("shift", False, "merge"), ("exchange", False, "squash"), ("shift", True, "squash"), ("exchange", True, "merge")])
def test_a_tree_that_drafts_lands_a_change_of_names_by_the_same_lines(world, act, remote, how):
    # refs: AC-28
    names = exchanged(world, act, remote=remote, drafting=True)
    assert told(names.errors("staged")) == refused(act)
    for line in relinks(act):
        names.run(line)
    assert names.errors("staged") == []
    names.commit("the lines")
    names.service.draft_stop(False, names.service.draft_stop(True)["sync"]["digest"])
    names.commit("Validate the draft")
    assert names.errors("HEAD") == []
    assert names.ends(*numbers(act), tree="HEAD") == ENDS[act]
    lands(names, act, how)


@pytest.mark.parametrize("how", HOWS)
def test_both_files_edited_after_their_lines_still_land_each_on_its_number(world, how):
    # refs: AC-28
    names = with_its_lines(world, "exchange")
    for name in ("old", "other"):
        names.append(name)
    names.git("add", "-A")
    assert names.errors("staged") == []
    names.commit("both edited")
    lands(names, "exchange", how)


LINKED = "\nIt follows [the plan]({}).\n"
REFORMED = {"links": lambda text: text.replace("../plan.md", "../plans/first.md"),
            "line-endings": lambda text: text.replace("\n", "\r\n")}


@pytest.mark.parametrize("changed", [("old",), ("old", "other")], ids=["one-file", "both-files"])
@pytest.mark.parametrize("form", [*REFORMED])
def test_an_exchange_whose_links_or_line_endings_alone_changed_is_one(world, form, changed):
    # refs: AC-28, ADR-5.2
    """The move rule's two forms: a document is the same Entry whatever its link destinations and its line endings."""
    texts = {name: document(number) + LINKED.format("../plan.md") for number, name in ((5, "old"), (6, "other"))}
    names = Names(world, texts=texts, extra={"docs/plan.md": "# Plan\n", "docs/plans/first.md": "# First\n"})
    held = {"old": texts["other"], "other": texts["old"]}
    names.holds({name: REFORMED[form](text) if name in changed else text for name, text in held.items()})
    assert names.held(at("old"), "staged") != texts["other"], "the premise: the file changed"
    assert told(names.errors("staged")) == refused("exchange")
    for line in relinks("exchange"):
        names.run(line)
    names.commit("the exchange")
    names.lands("squash", own(_5="other", _6="old"))
