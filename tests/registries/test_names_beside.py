"""A text left beside its home (AC-28, ADR-5.2): an unregistered file holds the text that `main` holds at an Entry's
home, and that Entry's own file holds another. A document renamed with a stub at its old path and a page rewritten with
its old text kept leave one tree, so the finding asks. Each action is followed to the landing and past `tessr sync`."""

from __future__ import annotations

import pytest

from support.check import shim
from support.exchanged import (REGISTRIES, SUBJECTS, Names, actions, at, beside, document, new_text, offers, own, plan,
                               relink, unnumbered)
from support.world import run_bounded

UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"


def kept(world, how: str, **options) -> Names:
    """`old.md` rewritten, its text on `main` kept at `third.md`."""
    names = Names(world, **options)
    if how == "copied":
        names.holds({"third": names.text("old"), "old": new_text("Arrivals")})
    elif how == "restored":
        names.holds({"old": new_text("Arrivals")})
        names.commit("rewritten")
        names.git("checkout", "-q", "main", "--", at("old"))
        names.git("mv", at("old"), at("third"))
        names.git("checkout", "-q", "HEAD", "--", at("old"))
    else:
        names.holds({"third": names.text("old")})
        names.commit("copied")
        assert names.lines() == {(UNREGISTERED, at("third")): unnumbered("third")}, "the premise: a copy is a new document"
        names.append("old")
        names.git("add", "-A")
    return names


def stubbed(world, commits: int) -> Names:
    """`other.md` moved to `third.md`, a new text at `other.md`."""
    names = Names(world)
    names.renamed([("other", "third")])
    if commits == 2:
        names.commit("the move")
    names.holds({"other": new_text("Arrivals")})
    return names


def asks(names: Names, line: str, place: str, number: int) -> None:
    """The one finding of the tree, staged and committed; the Entry has no move notice, and `sync` writes it no line."""
    [error] = names.errors()
    assert (error["code"], error["location"], error["next"]) == (UNREGISTERED, at(place), line)
    assert error["message"].endswith("; adopting it gives it a number for good")
    names.commit()
    assert names.lines("HEAD") == {(UNREGISTERED, at(place)): line}
    assert f"DEC-{number}" not in [item["id"] for item in names.answer().get("unfollowed", [])]
    names.service.sync()
    assert names.moves() == []


@pytest.mark.parametrize("how", ["copied", "restored", "copied-then-edited"])
def test_an_old_text_kept_beside_its_rewritten_page_asks_which_is_the_entry(world, how):
    # refs: AC-28, ADR-5.2
    asks(kept(world, how), beside(5, "old", "third"), "third", 5)


@pytest.mark.parametrize("commits", [1, 2], ids=["one-commit", "two-commits"])
def test_a_document_renamed_under_a_new_text_asks_which_is_the_entry(world, commits):
    # refs: AC-28, ADR-5.2
    asks(stubbed(world, commits), beside(6, "other", "third"), "third", 6)


def test_a_move_of_main_not_yet_recorded_under_a_new_text_asks_at_the_moved_file(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.on_main(lambda: names.renamed([("old", "fourth")]))
    names.holds({"old": new_text("Arrivals")})
    asks(names, beside(5, "old", "fourth"), "fourth", 5)


def test_a_document_that_main_moved_takes_its_number_once_the_new_text_has_another_name(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.on_main(lambda: names.renamed([("old", "fourth")]))
    names.holds({"old": new_text("Arrivals")})
    for line in actions(beside(5, "old", "fourth"), at("new"))[0]:
        names.run(line)
    assert names.lines() == {(UNREGISTERED, at("new")): unnumbered("new")}
    names.run(plan("new"))
    ends = {**own(_5="fourth", _6="other"), "DEC-7": (at("new"), "Arrivals")}
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("settled")
    names.lands("squash", ends)


@pytest.mark.parametrize("how", ["merge", "squash"])
def test_a_page_rewritten_keeps_its_number_and_its_old_text_takes_the_next(world, how):
    # refs: AC-28, ADR-5.2
    names = kept(world, "copied")
    for line in actions(beside(5, "old", "third"), "")[1]:
        names.run(line)
    ends = {"DEC-5": (at("old"), "Arrivals"), **own(_6="other"), "DEC-7": (at("third"), SUBJECTS[5])}
    assert (names.errors(), names.ends(5, 6, 7)) == ([], ends)
    names.commit("adopted")
    names.lands(how, ends)


@pytest.mark.parametrize("when", ["same-commit", "later-commit"])
@pytest.mark.parametrize("act", ["renamed", "deleted"])
def test_a_document_moved_takes_its_number_once_the_new_text_is_out_of_its_name(world, act, when):
    # refs: AC-28, ADR-5.2
    """In a later commit git follows DEC-6 from `other.md` to the renamed text, and the choice opens with the relink."""
    names = stubbed(world, 1)
    if when == "later-commit":
        names.commit("the move and the new text")
    if act == "renamed":
        names.run(actions(beside(6, "other", "third"), at("fourth"))[0][0])
    else:
        names.git("rm", "-q", "-f", at("other"))
    if (act, when) == ("renamed", "later-commit"):
        assert names.lines().get((UNREGISTERED, at("third"))) == beside(6, None, "third")
    names.run(relink(6, "third"))
    ends = own(_5="old", _6="third")
    if act == "renamed":
        assert names.lines() == {(UNREGISTERED, at("fourth")): unnumbered("fourth")}
        names.run(plan("fourth"))
        ends["DEC-7"] = (at("fourth"), "Arrivals")
    numbers = [int(entry[4:]) for entry in ends]
    assert (names.errors(), names.ends(*numbers)) == ([], ends)
    names.commit("settled")
    names.lands("squash", ends)


def test_beside_a_deleted_page_the_text_is_offered_to_its_own_entry_alone(world):
    # refs: AC-28, ADR-5.2
    names = kept(world, "copied", numbers=(5, 6, 7))
    names.git("rm", "-q", at("last"))
    lines = names.lines()
    assert lines.get((UNREGISTERED, at("third"))) == beside(5, "old", "third")
    for line in (lines.get((UNBOUND, at("last"))), names.ends(7)["DEC-7"][1]):
        assert offers(line) == set() and "tessr relink DEC-7 <its file>" in line, line


def test_a_file_that_states_a_pending_number_is_relinked_to_it_whoever_had_its_text(world):
    # refs: AC-28, AC-30, ADR-5.2
    """The first answer that applies: a pending Entry's file before a text left beside its home."""
    names = Names(world, texts={}, registries=REGISTRIES + 'file_name = "{PREFIX}-{n}-{title}.md"\n',
                  extra={at("DEC-5-shard"): document(5).replace(SUBJECTS[5], "Shard"), at("DEC-6-b"): document(6)})
    minted = world.tessr(names.repo, "mint", "adr", "Shard", "--json")
    assert minted.code == 0 and minted.json()["id"] == "DEC-7", minted.out + minted.err
    (names.repo / minted.json()["path"]).unlink()
    names.holds({"DEC-7-moved": names.text("DEC-5-shard"), "DEC-5-shard": new_text("Arrivals")})
    assert names.lines().get((UNREGISTERED, at("DEC-7-moved"))) == relink(7, "DEC-7-moved")


REASON = f"withheld\t{at('third')}\t(it may be DEC-5, whose file {at('old')} holds another text)"


def test_the_adoption_of_the_folder_withholds_a_text_beside_its_home(world):
    # refs: AC-28, AC-30
    names = kept(world, "copied")
    told = world.tessr(names.repo, "adopt", "docs/adr", "--plan")
    assert [line for line in told.out.splitlines() if line.startswith("withheld")] == [REASON], told.out + told.err
    answer = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert answer["withheld"] == [{"registry": "adr", "path": at("third"), "text": "DEC-5", "file": at("old")}]


def test_the_commit_hook_withholds_a_text_beside_its_home(world, tmp_path):
    # refs: AC-28, AC-30
    names = kept(world, "copied", registries=REGISTRIES + "\n[policy]\nadopt_on_commit = true\n")
    head = names.git("rev-parse", "refs/tessera/alloc/adr")
    assert world.tessr(names.repo, "setup", "hooks").code == 0
    commit = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=names.repo, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    said = commit.stdout + commit.stderr
    assert commit.returncode != 0 and REASON in said.splitlines(), said
    assert names.git("rev-parse", "refs/tessera/alloc/adr") == head
