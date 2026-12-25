"""The clauses of AC-28 on names that change hands where no pair of relink lines is the whole answer: one line alone, a
document put over another's, an Entry that is retired, a name that states its number, an act typed by hand, a branch
that is behind. Another Entry's document is never offered, and each printed line is followed to its end."""

from __future__ import annotations

import pytest

from support.check import shim
from support.exchanged import (ACTS, ENDS, HOMES, REGISTRIES, SUBJECTS, Names, actions, answered, at, back_in_a_round,
                               beside, changed_or_right, document, exchanged, new_text, offers, own, plan, refused,
                               relink, relinks, with_its_lines)
from support.world import run_bounded

BACK = f"git mv {at('other')} {at('old')}"
UNBOUND, UNREGISTERED = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED"
STUB = "# Title\n\nWhat was decided, and why.\n"
TEMPORARY = REGISTRIES.replace("counter_start = 5\n", 'counter_start = 5\nlifetime = "temporary"\n')
NUMBERED = REGISTRIES + 'file_name = "{PREFIX}-{n}-{title}.md"\n'


def choice(number: int, name: str) -> str:
    """AC-30's `next:` of an unregistered file beside one unbound Entry."""
    return f"if it is that entry: {relink(number, name)}; if it is a new document: tessr adopt {at(name)} --plan"


def checkout(*paths: str, main: str = "main") -> str:
    return f"git checkout {main} -- {' '.join(paths)}"


MAIN = own(_5="old", _6="other")


# -- one line alone --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("act, number, left", [
    ("exchange", 5, {(UNBOUND, at("other")): relink(6, "old")}),
    ("exchange", 6, {(UNBOUND, at("old")): relink(5, "other")}),
    ("shift", 5, {(UNBOUND, at("other")): relink(6, "third"), (UNREGISTERED, at("third")): relink(6, "third")}),
    ("shift", 6, {(UNBOUND, at("old")): relink(5, "other"), (UNREGISTERED, at("third")): relink(5, "other")})])
def test_one_line_alone_leaves_the_other_entry_refused_and_binds_nothing(world, act, number, left):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, act)
    names.run(relinks(act)[number - 5])
    assert names.lines() == left
    missing = relinks(act)[6 - number]
    ends = names.ends(5, 6)
    if act == "exchange":
        assert ends == {"DEC-5": (at("old"), SUBJECTS[6]), "DEC-6": (at("other"), SUBJECTS[5])}
    else:
        code, line = ends["DEC-5"]
        assert (code, line) == (UNBOUND, missing if number == 5 else relink(5, "other"))
    names.run(missing)
    assert (names.errors(), names.ends(5, 6)) == ([], ENDS[act])


# -- a document put over another's -----------------------------------------------------------------------------------

OVER = f"to put the name back: {BACK}; if the text is DEC-6's new version: tessr retire DEC-5 --by DEC-6"


def put_over(world, commits: int = 1, **options) -> Names:
    """`git mv -f old.md other.md`, in one commit or as a deletion and then a rename."""
    names = Names(world, **options)
    if commits == 2:
        names.git("rm", "-q", at("other"))
        names.commit("other.md deleted")
    names.git("mv", "-f", at("old"), at("other"))
    names.commit("old.md put at other.md")
    return names


@pytest.mark.parametrize("commits", [1, 2], ids=["one-commit", "two-commits"])
def test_a_document_put_over_anothers_gets_the_choice_and_the_other_entry_no_finding(world, commits):
    # refs: AC-28, ADR-5.2
    names = put_over(world, commits)
    [error] = names.errors()
    assert (error["code"], error["location"], error["next"]) == (UNBOUND, at("old"), OVER)
    assert error["message"].endswith(f'its document, "{SUBJECTS[5]}", stands at {at("other")}, over DEC-6\'s, which no file here holds')
    ends = names.ends(5, 6)
    assert ends["DEC-5"][1] == OVER and ends["DEC-6"] == (at("other"), SUBJECTS[5])


@pytest.mark.parametrize("how", ["merge", "squash"])
def test_retired_for_the_other_the_moved_entry_leads_to_it_and_the_branch_lands(world, how):
    # refs: AC-28
    names = put_over(world)
    assert names.lines() == {(UNBOUND, at("old")): OVER}
    names.run("tessr retire DEC-5 --by DEC-6")
    assert names.errors() == []
    names.commit("DEC-5 retired")
    names.land(how)

    def ends() -> None:
        assert names.errors("default") == []
        answer = names.service.resolve("DEC-5", "default")
        assert (answer["state"], [hop["address"] for hop in answer["superseded_by"]]) == ("retired", ["DEC-6"])
        assert names.ends(6, tree="default") == {"DEC-6": (at("other"), SUBJECTS[5])}

    ends()
    names.service.sync()
    names.commit("what sync wrote")
    ends()


@pytest.mark.parametrize("route", ["restored", "retired"])
def test_the_name_put_back_leaves_the_other_entry_its_file_or_its_successor(world, route):
    # refs: AC-28
    names = put_over(world)
    names.run(BACK)
    [error] = names.errors()
    assert (error["code"], error["location"]) == (UNBOUND, at("other"))
    if route == "restored":
        assert checkout(at("other")) in error["next"]
        names.run(checkout(at("other")))
        assert names.ends(5, 6) == MAIN
    else:
        assert "tessr retire DEC-6 --by <its successor>" in error["next"]
        names.run("tessr retire DEC-6 --by DEC-5")
        assert names.service.resolve("DEC-6", "staged")["state"] == "retired"
        assert names.ends(5) == own(_5="old")
    assert names.errors() == []


@pytest.mark.parametrize("beside", ["unregistered-file", "temporary-registry"])
def test_beside_an_unregistered_file_or_in_a_temporary_registry_the_name_is_put_back_alone(world, beside):
    # refs: AC-28, ADR-5.2
    names = put_over(world, registries=TEMPORARY if beside == "temporary-registry" else REGISTRIES)
    if beside == "unregistered-file":
        names.holds({"new": new_text("Arrivals")})
    lines = names.lines()
    assert lines.get((UNBOUND, at("old"))) == BACK
    assert set(lines.values()) == {BACK}


@pytest.mark.parametrize("how", ["fast-forward", "merge", "squash"])
def test_landed_with_no_check_the_restore_never_brings_back_the_other_text(world, how):
    # refs: AC-28, ADR-5.2
    names = put_over(world)
    before = names.git("rev-parse", "main").strip()
    names.land(how)
    assert names.lines("default") == {(UNBOUND, at("old")): OVER}
    names.run(BACK)
    [error] = names.errors()
    assert (error["code"], error["location"]) == (UNBOUND, at("other"))
    for line in (error["next"], names.ends(6)["DEC-6"][1]):
        assert line.startswith(f"to restore it: put {at('other')} back") and "git checkout" not in line, line
    names.git("checkout", "-q", before, "--", at("other"))
    assert (names.errors(), names.ends(5, 6)) == ([], MAIN)


def test_one_of_two_equal_texts_deleted_keeps_its_restore_from_main(world):
    # refs: AC-28
    names = Names(world, texts={"old": STUB, "other": STUB})
    names.git("rm", "-q", at("other"))
    [error] = names.errors()
    assert error["location"] == at("other") and checkout(at("other")) in error["next"], error


# -- another Entry's document is never offered -----------------------------------------------------------------------

def test_two_equal_texts_moved_to_new_names_are_told_apart_by_their_author_alone(world):
    # refs: AC-28
    names = Names(world, texts={"old": STUB, "other": STUB, "last": document(7)})
    names.renamed([("old", "first"), ("other", "second"), ("last", "old")])
    back = f"git mv {at('old')} {at('last')}"
    lines = names.lines()
    assert {key: lines.get(key) for key in ((UNBOUND, at("last")), (UNREGISTERED, at("first")),
                                        (UNREGISTERED, at("second")))} == dict.fromkeys(
        ((UNBOUND, at("last")), (UNREGISTERED, at("first")), (UNREGISTERED, at("second"))), back)
    names.run(back)
    lines = names.lines()
    assert names.ends(7) == own(_7="last")
    for name in ("first", "second"):
        assert lines.get((UNREGISTERED, at(name))) == (
            f"if it is one of the unbound entries DEC-5, DEC-6: tessr relink <its id> {at(name)}; if it is a new "
            f"document: {plan(name)}")


def test_a_new_file_beside_a_shift_waits_for_its_lines_and_is_then_adopted(world):
    # refs: AC-28
    names = exchanged(world, "shift")
    names.holds({"new": new_text("Arrivals")})
    assert names.lines().get((UNREGISTERED, at("new"))) == relink(5, "other")
    for line in relinks("shift"):
        names.run(line)
    assert names.lines() == {(UNREGISTERED, at("new")): plan("new")}


def test_beside_a_shift_the_file_of_a_pending_entry_keeps_its_own_relink(world):
    # refs: AC-28, AC-30
    names = Names(world)
    minted = world.tessr(names.repo, "mint", "adr", "Shard", "--json")
    assert minted.code == 0 and minted.json()["id"] == "DEC-7", minted.out + minted.err
    (names.repo / minted.json()["path"]).rename(names.repo / at("shard"))
    names.renamed(ACTS["shift"])
    names.git("add", "-A")
    assert names.text("shard").startswith("# DEC-7 — Shard\n")
    lines = names.lines()
    assert lines.get((UNREGISTERED, at("shard"))) == relink(7, "shard")
    assert (lines.get((UNBOUND, at("old"))), lines.get((UNREGISTERED, at("third")))) == (relink(5, "other"), relink(6, "third"))


def test_a_shift_whose_last_file_was_edited_and_retitled_puts_the_first_name_back(world):
    # refs: AC-28
    names = exchanged(world, "shift")
    names.append("third")
    names.retitle("third")
    names.git("add", "-A")
    assert names.lines() == {(UNBOUND, at("old")): BACK, (UNREGISTERED, at("third")): BACK}
    names.run(BACK)
    lines = names.lines()
    assert set(lines) == {(UNBOUND, at("other")), (UNREGISTERED, at("third"))}
    assert lines.get((UNREGISTERED, at("third"))) == choice(6, "third")
    names.run(relink(6, "third"))
    assert (names.errors(), names.ends(5, 6)) == ([], {**own(_5="old"), "DEC-6": (at("third"), f"{SUBJECTS[6]}, as numbered")})


def test_a_shift_whose_first_document_was_edited_and_retitled_never_offers_it_the_other(world):
    # refs: AC-28
    names = exchanged(world, "shift")
    names.append("other")
    names.retitle("other")
    names.git("add", "-A")
    lines = names.lines()
    assert lines.get((UNREGISTERED, at("third"))) == beside(6, "other", "third")
    for line in (lines.get((UNBOUND, at("old"))), names.ends(5)["DEC-5"][1]):
        assert offers(line) == set() and "tessr relink DEC-5 <its file>" in line, line


@pytest.mark.parametrize("recorded", [False, True], ids=["drafted", "recorded"])
@pytest.mark.parametrize("retired", [5, 6])
def test_a_shift_with_a_retired_entry_puts_the_name_back(world, retired, recorded):
    # refs: AC-28, AC-29, ADR-5.2
    names = Names(world)
    names.retired_on_main(retired, recorded)
    names.renamed(ACTS["shift"])
    active = 11 - retired
    lines = names.lines()
    assert lines.get((UNBOUND, at(HOMES[active]))) == BACK
    assert set(lines.values()) == {BACK}
    names.run(BACK)
    if retired == 6:
        third_back = f"git mv {at('third')} {at('other')}"
        assert names.lines() == {(UNREGISTERED, at("third")): third_back}
        names.run(third_back)
    assert names.errors() == []
    assert names.ends(active) == (own(_5="old") if active == 5 else own(_6="third"))


ROUND = changed_or_right(back_in_a_round("old", "other"), "old", "other")
"""The choice of an exchange that no relink line can hold."""


@pytest.mark.parametrize("edited", [False, True], ids=["as-they-were", "edited"])
@pytest.mark.parametrize("where, recorded", [("branch", False), ("branch", True), ("main", True)],
                         ids=["drafted", "recorded", "landed-with-no-check"])
@pytest.mark.parametrize("retired", [5, 6])
def test_an_exchange_with_a_retired_entry_gets_the_git_mv_round_or_new_titles_and_keeps_every_edit(
        world, retired, where, recorded, edited):
    # refs: AC-28, ADR-5.2
    """Each action is followed on the same tree, with a line of the author's that nothing has staged."""
    names = Names(world)
    names.retired_on_main(retired, recorded)
    active = 11 - retired

    def act() -> None:
        names.renamed(ACTS["exchange"])
        if edited:
            names.append("old")
            names.append("other")

    if where == "main":
        names.on_main(act)
    else:
        act()
        names.commit()
    assert names.lines() == {(UNBOUND, at(HOMES[active])): ROUND}
    start = names.git("rev-parse", "HEAD")
    for index, title in ((0, SUBJECTS[active]), (1, f"{SUBJECTS[11 - active]}, as numbered")):
        names.git("checkout", "-q", "-B", "work", start)
        names.append("old", "\nA line that nobody staged.\n")
        for line in actions(ROUND, at("fresh"))[index]:
            names.run(line)
        assert (names.errors(), names.ends(active)) == ([], {f"DEC-{active}": (at(HOMES[active]), title)})
        assert "A line that nobody staged." in names.text("other" if index == 0 else "old")
        names.commit("the choice made")


@pytest.mark.parametrize("lines_written", [False, True], ids=["before-the-lines", "after-them"])
def test_a_shift_then_a_second_rename_gives_the_last_places_and_no_move_notice_of_the_displaced(world, lines_written):
    # refs: AC-28
    names = exchanged(world, "shift")
    names.commit("the shift")
    names.renamed([("other", "last")])
    names.commit("the second rename")
    lines = [relink(5, "last"), relink(6, "third")]
    if lines_written:
        for line in lines:
            names.run(line)
        assert names.errors() == []
        assert names.ends(5, 6) == own(_5="last", _6="third")
    else:
        assert [names.lines().get((UNBOUND, at(home))) for home in ("old", "other")] == lines
    assert "DEC-6" not in [item["id"] for item in names.answer().get("unfollowed", [])]


@pytest.mark.parametrize("way", [0, 1], ids=["put-back", "new-titles"])
def test_two_numbered_names_whose_bytes_are_exchanged_get_the_git_mv_round_or_new_titles(world, way):
    # refs: AC-28, ADR-5.2
    first, second = at("DEC-5-a"), at("DEC-6-b")
    names = Names(world, texts={}, extra={first: document(5), second: document(6)}, registries=NUMBERED)
    assert names.ends(5, 6) == {"DEC-5": (first, SUBJECTS[5]), "DEC-6": (second, SUBJECTS[6])}, "the premise"
    names.holds({first: document(6), second: document(5)})
    line = changed_or_right(back_in_a_round(first, second), first, second)
    assert names.lines() == {(UNBOUND, first): line, (UNBOUND, second): line}
    for run in actions(line, at("fresh"))[way]:
        names.run(run)
    titles = SUBJECTS if way == 0 else {5: f"{SUBJECTS[6]}, as numbered", 6: f"{SUBJECTS[5]}, as numbered"}
    assert names.errors() == []
    assert names.ends(5, 6) == {"DEC-5": (first, titles[5]), "DEC-6": (second, titles[6])}


@pytest.mark.parametrize("act, line", [("shift", BACK), ("exchange", ROUND)])
def test_in_a_temporary_registry_the_names_are_put_back_by_git_mv_and_no_relink_is_offered(world, act, line):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, act, registries=TEMPORARY)
    lines = names.lines()
    assert lines and set(lines.values()) == {line}
    for run in [BACK] if act == "shift" else actions(line, at("fresh"))[0]:
        names.run(run)
    assert names.errors() == []
    assert names.ends(5, 6) == (MAIN if act == "exchange" else own(_5="old", _6="third"))


def test_a_blank_copied_again_is_never_offered_to_an_unbound_entry_and_is_accepted_when_typed(world):
    # refs: AC-28, ADR-5.2
    names = Names(world, texts={"old": STUB, "other": document(6), "last": document(7)},
                  extra={"docs/templates/decision.md": STUB})
    names.holds({"old": new_text("Filled in"), "third": STUB, "last": None})
    lines = names.lines()
    assert lines.get((UNREGISTERED, at("third"))) == plan("third")
    for line in (lines.get((UNBOUND, at("last"))), names.ends(7)["DEC-7"][1]):
        assert offers(line) == set() and "tessr relink DEC-7 <its file>" in line, line
    names.run(relink(7, "third"))
    assert names.errors() == []
    assert names.ends(7) == {"DEC-7": (at("third"), "Title")}


# -- typed by hand ---------------------------------------------------------------------------------------------------

def test_a_relink_typed_for_anothers_document_is_refused_and_writes_nothing(world):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, "shift")
    refused = names.refusal(lambda: names.service.relink("DEC-5", at("third")))
    assert (refused["code"], refused["found"], refused["next"]) == \
        ("E-RELINK-TARGET", "DEC-6's document", relink(5, "other"))
    assert names.moves() == []


def test_the_displaced_document_adopted_by_hand_leaves_three_numbers_on_three_files(world):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, "shift")
    names.service.adopt([at("third")], False)
    names.git("add", "-A")
    assert names.lines() == {(UNBOUND, at("old")): BACK, (UNBOUND, at("other")): BACK}
    names.run(BACK)
    assert set(names.lines()) == {(UNBOUND, at("other"))}
    names.run(checkout(at("other")))
    assert names.errors() == []
    assert names.ends(5, 6, 7) == {**MAIN, "DEC-7": (at("third"), SUBJECTS[6])}


WITHHELD = {"registry": "adr", "path": at("third"), "moved": "DEC-6", "from": at("other")}
WITHHELD_LINE = f"withheld\t{at('third')}\t(the document of DEC-6, moved from {at('other')})"


@pytest.mark.parametrize("drafting", [False, True], ids=["planned", "drafted"])
def test_the_adoption_of_the_folder_withholds_the_displaced_document(world, drafting):
    # refs: AC-28, AC-30
    names = exchanged(world, "shift", drafting=drafting)
    names.holds({"new": new_text("Arrivals")})
    flags = [] if drafting else ["--plan"]
    told = world.tessr(names.repo, "adopt", "docs/adr", *flags)
    assert told.code == 0, told.err
    assert [line for line in told.out.splitlines() if line.startswith("withheld")] == [WITHHELD_LINE], told.out
    assert at("new") in told.out and told.out.count(at("third")) == 1, told.out
    if drafting:
        written = "\n".join(names.moves())
        assert at("new") in written and at("third") not in written, written
    else:
        answer = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
        assert answer["withheld"] == [WITHHELD]


ADOPTING = "\n[policy]\nadopt_on_commit = true\n"


def hooked(world, names: Names, tmp_path) -> list[str]:
    """The lines a commit prints when the hook that adopts refuses it; the Ledger stays as it was."""
    head = names.git("rev-parse", "refs/tessera/alloc/adr")
    names.git("add", "-A")
    assert world.tessr(names.repo, "setup", "hooks").code == 0
    commit = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=names.repo, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    said = commit.stdout + commit.stderr
    assert commit.returncode != 0, said
    assert names.git("rev-parse", "refs/tessera/alloc/adr") == head, said
    return said.splitlines()


def test_the_commit_hook_withholds_the_displaced_document_for_the_same_reason(world, tmp_path):
    # refs: AC-28, AC-30
    names = exchanged(world, "shift", registries=REGISTRIES + ADOPTING)
    assert WITHHELD_LINE in hooked(world, names, tmp_path)


# -- the default branch ----------------------------------------------------------------------------------------------

def behind(world, act: str, remote: bool) -> Names:
    """On `behind`, forked before `main` landed and recorded `act`, with a commit of its own; with a remote, the local
    `main` is left where the branch forked."""
    names = with_its_lines(world, act, remote=remote)
    base = names.git("rev-parse", "main").strip()
    names.land("merge")
    names.service.sync()
    names.commit("what sync wrote")
    names.push()
    names.branch("behind", base)
    if remote:
        names.git("branch", "-q", "-f", "main", base)
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a commit of the branch's own")
    return names


@pytest.mark.parametrize("remote", [False, True], ids=["local", "remote"])
@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_a_branch_behind_a_landed_change_of_names_merges_it_and_relinks_nothing(world, act, remote):
    # refs: AC-28, ADR-5.2
    names = behind(world, act, remote)
    errors = names.errors("HEAD")
    assert {error["next"] for error in errors} == {f"git merge {names.main}"}
    assert {entry for entry in ("DEC-5", "DEC-6") if any(entry in error["message"] for error in errors)} == \
        {"DEC-5", "DEC-6"}
    assert names.errors("staged", changed=True) == names.errors("HEAD", changed=True) == []
    for number, home in ((5, "old"), (6, "other")):
        names.refusal(lambda number=number, home=home: names.service.relink(f"DEC-{number}", at(home)))
    assert names.moves() == []
    names.git("merge", "-q", "--no-edit", names.main)
    assert (names.errors("HEAD"), names.ends(5, 6, tree="HEAD")) == ([], ENDS[act])


@pytest.mark.parametrize("remote", [False, True], ids=["local", "remote"])
@pytest.mark.parametrize("act", ["shift", "exchange"])
def test_a_branch_that_never_merges_takes_the_files_alone(world, act, remote):
    # refs: AC-28, ADR-5.2
    names = behind(world, act, remote)
    taken = [path for path, _ in ENDS[act].values()]
    assert names.errors() != []
    names.run(checkout(*sorted(taken), main=names.main))
    if act == "shift":
        names.git("rm", "-q", at("old"))
    assert (names.errors(), names.ends(5, 6)) == ([], ENDS[act])


def behind_an_edit(world, registries: str = REGISTRIES) -> Names:
    """`behind` a shift whose two documents `main` edited after it recorded them."""
    names = with_its_lines(world, "shift", registries=registries)
    base = names.git("rev-parse", "main").strip()
    names.land("merge")
    names.recorded()
    names.on_main(lambda: [names.append(name) for name in ("other", "third")])
    names.branch("behind", base)
    return names


BEHIND = f"withheld\t{at('old')}\t(main changed it since this branch forked)"


@pytest.mark.parametrize("edited", [False, True], ids=["as-forked", "edited-there"])
def test_a_file_the_branch_did_not_create_is_merged_and_never_adopted(world, edited):
    # refs: AC-28, AC-30, ADR-5.2
    names = behind_an_edit(world)
    if edited:
        names.append("old", "\nA line of the branch alone.\n")
    names.write("docs/apart.md", "# Apart\n")
    names.commit("a commit of the branch's own")
    assert names.lines().get((UNREGISTERED, at("old"))) == "git merge main"
    told = world.tessr(names.repo, "adopt", "docs/adr", "--plan")
    assert [line for line in told.out.splitlines() if line.startswith("withheld")] == [BEHIND], told.out + told.err
    answer = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert answer["withheld"] == [{"registry": "adr", "path": at("old"), "behind": "main"}]
    if not edited:
        names.git("merge", "-q", "--no-edit", "main")
        assert (names.errors("HEAD"), names.ends(5, 6, tree="HEAD")) == ([], ENDS["shift"])


def test_the_hook_withholds_a_file_the_branch_did_not_create(world, tmp_path):
    # refs: AC-28, AC-30
    names = behind_an_edit(world, REGISTRIES + ADOPTING)
    names.append("old", "\nA line of the branch alone.\n")
    assert BEHIND in hooked(world, names, tmp_path)


def test_a_new_page_at_a_name_the_branch_saw_freed_is_adopted(world):
    # refs: AC-28, ADR-5.2
    """The branch holds the recorded shift and lacks a later commit of `main`."""
    names = with_its_lines(world, "shift")
    names.land("merge")
    names.recorded()
    names.on_main(lambda: names.append("other"))
    names.git("checkout", "-q", "-B", "work", "main~1")
    names.holds({"old": new_text("Arrivals")})
    assert names.lines() == {(UNREGISTERED, at("old")): plan("old")}
    names.run(plan("old"))
    assert (names.errors(), names.ends(5, 6, 7)) == ([], {**ENDS["shift"], "DEC-7": (at("old"), "Arrivals")})


def test_an_edit_that_main_alone_made_leaves_the_two_lines_of_the_shift_and_merges_nothing(world):
    # refs: AC-28, ADR-5.2
    names = Names(world)
    names.git("checkout", "-q", "main")
    names.append("other")
    names.commit("main edits other.md")
    names.git("checkout", "-q", "work")
    names.renamed(ACTS["shift"])
    assert answered(names.lines()) == refused("shift")
    for line in relinks("shift"):
        names.run(line)
    assert (names.errors(), names.ends(5, 6)) == ([], ENDS["shift"])


@pytest.mark.parametrize("remote", [False, True], ids=["local", "remote"])
def test_a_branch_behind_another_commit_gets_the_choices_of_its_own_exchange(world, remote):
    # refs: AC-28
    names = Names(world, remote=remote)
    names.git("checkout", "-q", "main")
    names.write("docs/beside.md", "# Beside\n")
    names.commit("a commit of main's own")
    names.push()
    names.git("checkout", "-q", "work")
    names.renamed(ACTS["exchange"])
    assert answered(names.lines()) == refused("exchange")


def test_with_a_remote_the_names_are_put_back_by_the_same_git_mv_round(world):
    # refs: AC-28
    names = exchanged(world, "exchange", remote=True, registries=TEMPORARY)
    lines = names.lines()
    assert lines and set(lines.values()) == {ROUND}
    for line in actions(ROUND, at("fresh"))[0]:
        names.run(line)
    assert (names.errors(), names.ends(5, 6)) == ([], MAIN)


@pytest.mark.parametrize("commits", [1, 2], ids=["one-commit", "two-commits"])
@pytest.mark.parametrize("on", ["main", "a-branch"])
def test_a_shift_landed_with_no_check_is_cleared_by_the_same_lines(world, on, commits):
    # refs: AC-28, ADR-5.2
    names = exchanged(world, "shift", commits)
    names.commit()
    names.land("squash" if commits == 1 else "fast-forward")
    lines = names.lines("default")
    assert (lines.get((UNBOUND, at("old"))), lines.get((UNBOUND, at("other")))) == (relink(5, "other"), relink(6, "third"))
    assert {line for (code, _), line in lines.items() if code == UNREGISTERED} <= {relink(6, "third")}
    if on == "a-branch":
        names.branch("repair")
    for line in relinks("shift"):
        names.run(line)
    names.commit("the lines")
    assert (names.errors("HEAD"), names.ends(5, 6, tree="HEAD")) == ([], ENDS["shift"])


def test_an_exchange_undone_before_it_is_recorded_deletes_its_lines_and_lands(world):
    # refs: AC-28, ADR-5.2
    names = with_its_lines(world, "exchange")
    names.land("merge")
    names.git("checkout", "-q", "-B", "work")
    names.renamed(ACTS["exchange"])
    keep = "keep the one line that says where DEC-{} is: edit or delete the line in .tessera/moves"
    assert names.lines() == {(UNBOUND, at("other")): keep.format(5), (UNBOUND, at("old")): keep.format(6)}
    names.git("rm", "-q", "-f", ".tessera/moves")
    assert (names.errors(), names.ends(5, 6)) == ([], MAIN)
    names.commit("the lines deleted")
    names.land("squash")
    assert (names.errors("default"), names.ends(5, 6, tree="default")) == ([], MAIN)
