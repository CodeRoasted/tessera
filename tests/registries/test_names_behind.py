"""A branch that is behind a change of `main` merges it first (ADR-5.2, AC-draft-90a03e-2), in words, and is never locked in:
after the merge no line names it again, and each number lands on its own document."""

from __future__ import annotations

import pytest

from support.exchanged import ADOPTING, EXCHANGE, REGISTRIES, SHIFT, Names, at, document, hooked, new_text, relink
from support.filenames import NAME, UNREGISTERED, Author, choice, findings, lands_right, right


def forked(world, on_main, **options) -> Names:
    """A branch `work` that lacks what `on_main` then did on `main`."""
    names = Names(world, **options)
    names.git("branch", "-q", "side")
    names.on_main(lambda: on_main(names))
    names.git("checkout", "-q", "side")
    names.git("checkout", "-q", "-B", "work")
    return names


CHANGES = {
    "moved": lambda names: names.renamed([("old", "fourth")]),
    "changed": lambda names: [names.append("old"), names.retitle("old", "Cold room")],
    "deleted": lambda names: names.git("rm", "-q", at("old"))}


@pytest.mark.parametrize("remote", [False, True], ids=["local", "remote"])
@pytest.mark.parametrize("edited", [False, True], ids=["moved", "moved and edited"])
@pytest.mark.parametrize("change", CHANGES)
def test_a_file_that_main_changed_since_the_fork_waits_for_the_merge(world, tmp_path, change, edited, remote):
    # refs: AC-draft-90a03e-2
    names = forked(world, CHANGES[change], remote=remote, registries=REGISTRIES + ADOPTING)
    names.renamed([("old", "third")])
    if edited:
        names.append("third")
        names.git("add", "-A")
    found = findings(names)
    assert not [line for line in found.values() if at("third") in line], found
    assert found.get((UNREGISTERED, at("third")), None if edited else f"merge {names.main}") == f"merge {names.main}"
    refusal = names.refusal(lambda: names.service.relink("DEC-5", at("third")))
    assert (refusal["code"], refusal["next"]) == ("E-RELINK-TARGET", f"merge {names.main}")
    assert names.moves() == []
    if not edited:
        return  # git alone says whose it is, so nothing is withheld
    plan = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert [item["path"] for item in plan["withheld"]] == [at("third")], plan
    said = "\n".join(hooked(world, names, tmp_path))
    assert f"({names.main} changed it since this branch forked)" in said, said


@pytest.mark.parametrize("when", ["in the merge", "once committed"])
@pytest.mark.parametrize("edited", [False, True], ids=["moved", "moved and edited"])
def test_after_the_merge_that_kept_the_file_its_relink_answers_and_no_merge_is_named(world, edited, when):
    # refs: AC-draft-90a03e-2, AC-28
    names = forked(world, CHANGES["moved"])
    names.renamed([("old", "third")])
    if edited:
        names.append("third")
    names.commit("moved here")
    mine = names.text("third")
    names.world.git(names.repo, "merge", "-q", "--no-commit", "--no-ff", "main", check=False)
    for name in ("old", "fourth"):
        names.git("rm", "-q", "-f", "--ignore-unmatch", at(name))
    names.holds({"third": mine})
    tree = "staged"
    if when == "once committed":
        names.commit("merged")
        tree = "HEAD"
    found = findings(names, tree)
    assert not [line for line in found.values() if "merge" in line], found
    assert relink(5, "third") in " ".join(found.values()) or not edited and not found  # what git moved is followed
    author = Author(names, {5: "third", 6: "other"}).until_green()
    right(names, author)
    lands_right(names, author)


def test_a_shift_over_a_move_of_main_merges_it_then_gets_the_answer_of_the_merged_tree(world):
    # refs: AC-draft-90a03e-2, AC-draft-90a03e-1
    """Accepted before the merge, a relink would land, and git's own merge would put one document at the other's name."""
    names = forked(world, lambda names: names.renamed([("other", "fourth")]))
    names.renamed(SHIFT)
    assert findings(names)[NAME, at("other")] == "merge main"
    names.commit("the shift")
    names.git("merge", "-q", "--no-ff", "-m", "Merge main", "main")
    assert names.text("fourth") == document(5), "the premise: git carries one document to the other's new name"
    assert findings(names)[NAME, at("fourth")] == choice("fourth")
    author = Author(names, {5: "fourth", 6: "third"}).until_green()
    right(names, author)
    lands_right(names, author)


def test_a_new_page_that_the_branch_wrote_where_main_changed_gets_its_own_finding(world):
    # refs: AC-draft-90a03e-2
    names = forked(world, lambda names: names.write("docs/adr/fresh.md", new_text("Of main")))
    names.holds({"fresh": new_text("Of the branch")})
    line = findings(names)[UNREGISTERED, at("fresh")]
    assert "merge" not in line and f"tessr adopt {at('fresh')} --plan" in line, line


def test_a_branch_behind_a_commit_beside_it_gets_the_lines_of_its_own_names(world):
    # refs: AC-draft-90a03e-2, AC-draft-90a03e-1
    names = forked(world, lambda names: names.write("docs/beside.md", "# Beside\n"))
    names.renamed(EXCHANGE)
    assert findings(names) == {(NAME, at("old")): choice("old"), (NAME, at("other")): choice("other")}


def test_a_late_edit_of_a_document_that_main_edited_too_asks_for_no_merge(world):
    # refs: AC-draft-90a03e-2
    """Nothing is asked of a document at its own place, whoever changed it since."""
    names = forked(world, lambda names: names.append("old"))
    names.append("old", "\nA line of the branch.\n")
    names.git("add", "-A")
    assert names.errors() == []
