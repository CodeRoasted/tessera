"""After two branches write one number in two folders, no `next:` gives the number to the second document. This
criterion waits for the repair of the `next:` that names `tessr relink` for another document (defect 1 of the adoption
study), which no piece owns yet: AC-draft-7a1c9d-15 keeps its mark, so its tests state it here and by no refs line.
They are red until both the mark `**/` and that repair are built."""

from __future__ import annotations

import re

import pytest

from support.folders import Project, first_fixture, located, nexts, ok, second_clone, shown, text

ONE_7, TWO_7 = "keps/sig-a/7-one/README.md", "keps/sig-b/7-two/README.md"
HELD = ("active", "sig-a/7-one/README.md")
COMMAND = re.compile(r"(?:tessr|git|mv|mkdir) ")


def two_branches(world) -> tuple[Project, Project]:
    """The clone whose branch `one` adopted `KEP-7` in `sig-a`, and another clone whose branch `two`, cut from the same
    commit, stages another document at 7 in `sig-b`, the Ledger fetched since."""
    one = first_fixture(world)
    two = second_clone(one, "two")
    one.git("switch", "-q", "-c", "one")
    one.write({ONE_7: text("One document", "It decides how pods are named.")})
    ok(one.tessr("adopt", ONE_7))
    one.commit("branch one adopts")
    one.git("push", "-q", "--no-verify", "origin", "one")
    assert one.rows()[7] == HELD
    two.git("switch", "-q", "-c", "two")
    two.write({TWO_7: text("Two is another document", "Something else entirely: a table of ports.")})
    two.git("add", "-A")
    ok(two.tessr("system", "fetch"))
    return one, two


def obeyed(made: Project, printed: list[str], when: str) -> None:
    """No line of `printed` names `tessr relink`, and each one that is a command, run as printed, leaves the number at
    the first document."""
    assert printed, f"{when}: a refusal prints a next line"
    for line in printed:
        assert "tessr relink" not in line, f"{when}: {line}"
    for line in filter(COMMAND.match, printed):
        made.paste(line)
        assert made.rows()[7] == HELD, f"{when}: {line!r} gave the number to the second document"


def test_before_the_merge_the_hook_and_check_never_offer_the_number(world):
    """AC-draft-7a1c9d-15, waiting."""
    one, two = two_branches(world)
    ok(two.tessr("setup", "hooks"))
    refused = two.hooked_commit("another document")
    assert refused.code != 0 and TWO_7 in refused.err, shown(refused)
    obeyed(two, nexts(refused), "the commit hook")
    judged = two.tessr("check")
    assert judged.code == 1, shown(judged)
    obeyed(two, nexts(judged), "tessr check")
    assert one.rows()[7] == HELD


@pytest.mark.parametrize("order", [("one", "two"), ("two", "one")], ids="-then-".join)
def test_after_the_merge_check_never_offers_the_number(world, order):
    """AC-draft-7a1c9d-15, waiting."""
    _, two = two_branches(world)
    two.commit("another document, past the hook")
    two.git("fetch", "-q", "origin")
    two.git("branch", "-q", "one", "origin/one")
    two.git("switch", "-q", "-c", "merged", "main")
    for branch in order:
        two.git("merge", "-q", "--no-ff", "--no-verify", "-m", f"merge {branch}", branch)
    judged = two.tessr("check")
    assert judged.code == 1 and [path for _, path in located(judged)] == [TWO_7], shown(judged)
    obeyed(two, nexts(judged), "tessr check on the merge")


def test_the_entrys_own_file_renamed_and_edited_still_gets_its_relink(world):
    """AC-draft-7a1c9d-15, waiting: the repair must not silence the `next:` where it is right."""
    one, _ = two_branches(world)
    renamed = "keps/sig-b/7-one/README.md"
    held = (one.clone / ONE_7).read_text("utf-8")
    one.git("mv", "keps/sig-a/7-one", "keps/sig-b/7-one")
    one.write({renamed: held + "\nOne more line.\n"})
    one.commit("rename and edit")
    judged = one.tessr("check")
    assert judged.code == 1 and f"tessr relink KEP-7 {renamed}" in nexts(judged), shown(judged)
