"""The ordinary acts, which take no number from its document (ADR-5.2, *A place keeps its Entry's document*): an edit, a
rewrite, a new title, a template filled in, the host's squash, one's own, an amend, a rebase, a merge by hand, a
cherry-pick, a branch that is behind, a validated draft. Each is judged once in its three kinds of place, with all that
`check` says of it: no finding, and the changed title told where the branch changed one. The pair of each of them, a
second document refused, is in `test_kept_places_taken.py`."""

from __future__ import annotations

import json

import pytest

from support.coins import HERS, KINDS, Clone, Coins, local, place, refusal, storage, told
from tessr.engine.service import MintRequest

every_kind = pytest.mark.parametrize("kind", KINDS)


def said(clone: Clone, tree: str = "HEAD") -> tuple[list, list[dict]]:
    return clone.verdict(tree)


def title(clone: Clone, number: int, was: str, now: str, how: str) -> tuple[list, list[dict]]:
    """No finding, and this one title told."""
    return [], [told(clone.kind, number, was, now, how, clone.main)[0]]


def minting(world, kind: str) -> Clone:
    """The first author alone, COIN-3 "Gamma" minted with no draft and committed on her branch."""
    a = Coins(world, kind).a
    a.branch("work")
    assert a.minted() == 3
    return a


def landed_as(clone: Clone, how: str, number: int, now: str) -> None:
    """The branch landed: nothing is said on `main` nor on the branch, and the number leads to the document `now`."""
    clone.land(how)
    assert (said(clone, "default"), said(clone)) == (([], []), ([], []))
    assert clone.ends(number, tree="default") == {number: (place(clone.kind, number), now)}


# -- a document that has landed ----------------------------------------------------------------------------------------

LANDED = {
    "its body edited": (lambda b: b.did(2, "Beta", "b, and more"), "Beta"),
    "rewritten whole under its title": (lambda b: b.did(2, "Beta", "Not one word of it is left."), "Beta"),
    "retitled": (lambda b: b.did(2, "Omega", "b"), "Omega"),
    "retitled and rewritten in one commit": (lambda b: b.did(2, "Omega", "Not one word of it is left."), "Omega"),
    "retitled twice": (lambda b: (b.did(2, "Psi", "b"), b.did(2, "Omega", "b")), "Omega"),
    "retitled, then its title put back": (lambda b: (b.did(2, "Psi", "b"), b.did(2, "Beta", "b")), "Beta"),
    "deleted, then written again under another title": (
        lambda b: (b.drop(2), b.save("deleted"), b.did(2, "Omega", "Written again.")), "Omega"),
    "its rows in another order": (lambda b: (b.holds([(2, "Omega", "b"), (1, "Alpha", "a")]), b.save()), "Omega"),
}


@pytest.mark.parametrize("act", LANDED)
@every_kind
def test_an_edit_of_a_landed_document_keeps_its_number(world, kind, act):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    does, now = LANDED[act]
    does(b)
    assert said(b) == (([], []) if now == "Beta" else title(b, 2, "Beta", now, "landed"))
    assert b.ends(2) == {2: (place(kind, 2), now)}
    landed_as(b, "squash", 2, now)


@every_kind
def test_a_new_title_is_told_in_the_staged_tree_and_in_the_working_tree(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.put(2, "Omega", "b")
    assert said(b, "worktree") == title(b, 2, "Beta", "Omega", "landed")
    b.stage()
    assert said(b, "staged") == title(b, 2, "Beta", "Omega", "landed")


@pytest.mark.parametrize("text", ("", "No heading at all.\n", "---\ntitle: Alpha\n---\n# COIN-1 — Alpha\n\nbody\n"))
def test_a_landed_file_emptied_or_left_without_its_title_gives_no_finding_of_the_rule(world, text):
    # refs: AC-draft-753603-1, AC-draft-753603-2
    b = Coins(world, "file").b
    b.branch("work")
    b.write(place("file", 1), text)
    b.save()
    found, notices = said(b)
    assert [entry for entry in found if entry[0].startswith("E-ENTRY")] == notices == []


def test_a_template_filled_in_and_copied_again_asks_only_for_the_copys_number(world):
    # refs: AC-draft-753603-2, ADR-5.2
    """COIN-3 is granted under the template's title; `main` holds it filled in, then the blank is copied anew."""
    blank = "# Title\n\nFill me in.\n"
    a = Coins(world, "file").a
    a.branch("work")
    a.write("docs/coins/one.md", blank)
    a.adopt("docs/coins/one.md")
    a.save("the blank, adopted")
    a.land()
    a.write("docs/coins/one.md", "# Filled\n\nWith its text.\n")
    a.save("filled in")
    a.land()
    a.branch("again")
    a.write("docs/coins/again.md", blank)
    a.save("the blank, copied again")
    found = a.found()
    assert ([(code, printed) for code, _, printed in found], a.answer().get("retitled", [])) == (
        [("E-ENTRY-UNREGISTERED", "tessr adopt docs/coins/again.md --plan")], [])
    assert a.ends(3) == {3: ("docs/coins/one.md", "Filled")}


# -- a number that has not landed ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("how", ("merge", "squash"))
@every_kind
def test_a_minted_document_filled_in_then_retitled_keeps_its_number(world, kind, how):
    # refs: AC-draft-753603-2
    a = minting(world, kind)
    a.did(3, "Gamma", "Filled in.")
    assert said(a) == ([], [])
    a.did(3, "Renamed", "Filled in.")
    assert said(a) == title(a, 3, "Gamma", "Renamed", "asks")
    landed_as(a, how, 3, "Renamed")


@every_kind
def test_a_rebase_of_the_two_commits_keeps_the_number(world, kind):
    # refs: AC-draft-753603-2
    """Each commit is replayed onto a `main` that has moved, its row beside the others."""
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    a.on_main(lambda: a.write("beside.md", "# Beside\n"))
    a.git("rebase", "-q", "origin/main")
    assert said(a) == title(a, 3, "Gamma", "Renamed", "asks")
    landed_as(a, "squash", 3, "Renamed")


@every_kind
def test_a_cherry_pick_commit_by_commit_keeps_the_number(world, kind):
    # refs: AC-draft-753603-2
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    a.branch("picked")
    a.git("cherry-pick", "work~1", "work")
    assert said(a) == title(a, 3, "Gamma", "Renamed", "asks")
    landed_as(a, "squash", 3, "Renamed")


@every_kind
def test_a_merge_of_main_keeps_the_number(world, kind):
    # refs: AC-draft-753603-2
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    a.on_main(lambda: a.put(1, "Alpha", "edited on main"))
    a.merge("origin/main", [(1, "Alpha", "edited on main"), (2, "Beta", "b"), (3, "Renamed", HERS)])
    assert said(a) == title(a, 3, "Gamma", "Renamed", "asks")


@every_kind
def test_a_branch_stacked_on_it_keeps_the_number_before_and_after_the_squash(world, kind):
    # refs: AC-draft-753603-2
    a = minting(world, kind)
    a.git("checkout", "-q", "-b", "stacked")
    a.did(3, "Renamed", HERS)
    assert said(a) == title(a, 3, "Gamma", "Renamed", "asks")
    a.git("checkout", "-q", "work")
    a.land("squash")
    a.git("checkout", "-q", "stacked")
    assert said(a) == title(a, 3, "Gamma", "Renamed", "landed")
    a.git("rebase", "-q", "--onto", "origin/main", "work", "stacked")
    assert said(a) == title(a, 3, "Gamma", "Renamed", "landed")
    landed_as(a, "squash", 3, "Renamed")


@every_kind
def test_the_branch_of_a_landed_squash_is_told_its_next_title_as_one_of_a_landed_document(world, kind):
    # refs: AC-draft-753603-2
    a = minting(world, kind)
    a.did(3, "Renamed", HERS)
    a.land("squash")
    a.did(3, "Again", HERS)
    assert said(a) == title(a, 3, "Renamed", "Again", "landed")


# -- the one question ------------------------------------------------------------------------------------------------------

def squashed(a: Clone) -> None:
    a.minted()
    a.did(3, "Renamed", HERS)
    a.squash()


def amended(a: Clone) -> None:
    a.minted()
    a.put(3, "Renamed", HERS)
    a.stage()
    a.git("commit", "-q", "--amend", "-m", "mint, amended")


def before_its_first_commit(a: Clone) -> None:
    a.mint("Gamma")
    a.did(3, "Renamed", HERS)


def copied(a: Clone) -> None:
    a.minted()
    a.did(3, "Renamed", HERS)
    a.branch("copy")
    a.git("checkout", "-q", "work", "--", "docs")
    a.save("its file alone, on a new branch")


ERASED = {"his own squash": squashed, "an amend": amended, "a title changed before the first commit":
          before_its_first_commit, "its file alone copied to a new branch": copied}


@pytest.mark.parametrize("act", ERASED)
@every_kind
def test_a_first_title_that_no_commit_shows_is_asked_about(world, kind, act):
    # refs: AC-draft-753603-2
    a = Coins(world, kind).a
    a.branch("work")
    ERASED[act](a)
    assert said(a) == ([refusal(kind, 3, "given", "Gamma", "Renamed")], [])


@every_kind
def test_a_draft_retitled_before_its_validation_is_never_asked_about(world, kind):
    # refs: AC-draft-753603-2
    """The validation reads the title at the grant, so the author's own squash after it erases nothing."""
    a = Coins(world, kind).a
    a.branch("work")
    a.service.draft_start()
    if kind == "file":
        a.write("docs/coins/shard.md", "# Gamma\n\nDrafted.\n")
        a.adopt("docs/coins/shard.md")
        a.save("drafted")
        a.write("docs/coins/shard.md", "# Renamed\n\nDrafted.\n")
    else:
        a.service.mint([MintRequest("coins", "Gamma", False)])
        a.save("drafted")
        a.write(storage(kind), a.text(storage(kind)).replace("Gamma", "Renamed"))
    a.save("retitled")
    for tree in ("worktree", "staged"):
        drafting = a.answer(tree)
        assert (drafting["errors"], drafting.get("retitled", [])) == ([], []), tree
    a.service.draft_stop()
    a.save("validated")
    assert (said(a), a.ends(3)[3][1]) == (([], []), "Renamed")
    a.squash()
    assert (said(a), a.ends(3)[3][1]) == (([], []), "Renamed")


# -- a branch that is behind ---------------------------------------------------------------------------------------------------

BEHIND = {"left as it was": lambda b: None,
          "a commit elsewhere": lambda b: (b.write("beside.md", "# Beside\n"), b.save()),
          "the body of the document edited": lambda b: b.did(2, "Beta", "edited on the branch")}


@pytest.mark.parametrize("act", BEHIND)
@every_kind
def test_a_title_that_main_alone_changed_is_not_told(world, kind, act):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.on_main(lambda: b.put(2, "Omega", "b"))
    BEHIND[act](b)
    b.write("untold.md", "# Untold\n")
    b.stage()
    assert [said(b, tree) for tree in ("HEAD", "staged", "worktree")] == [([], [])] * 3
    briefed = json.dumps(b.service.brief("COIN-2", "HEAD"))
    assert "Beta" in briefed and "Omega" not in briefed
    b.git("reset", "-q", "--hard")
    b.did(2, "Psi", "b")
    assert said(b) == title(b, 2, "Omega", "Psi", "landed")


@every_kind
def test_a_merge_by_hand_that_keeps_the_branchs_title_tells_the_one_main_holds(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.did(2, "Psi", "b")
    b.on_main(lambda: b.put(2, "Omega", "edited on main"))
    b.merge("origin/main", [(1, "Alpha", "a"), (2, "Psi", "edited on main")])
    assert said(b) == title(b, 2, "Omega", "Psi", "landed")
    landed_as(b, "squash", 2, "Psi")


@every_kind
def test_a_merge_of_a_retitled_main_changes_nothing_and_is_told_nothing(world, kind):
    # refs: AC-draft-753603-2
    b = Coins(world, kind).b
    b.branch("work")
    b.write("beside.md", "# Beside\n")
    b.save()
    b.on_main(lambda: b.put(2, "Omega", "b"))
    b.merge("origin/main", "theirs")
    assert (said(b), b.ends(2)) == (([], []), {2: (place(kind, 2), "Omega")})


@every_kind
def test_local_mode_tells_a_new_title_on_its_own_main(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    clone = local(world, kind)
    clone.branch("work")
    clone.did(2, "Omega", "b")
    assert said(clone) == title(clone, 2, "Beta", "Omega", "landed")
    landed_as(clone, "squash", 2, "Omega")


# -- a configuration that changes, with a title --------------------------------------------------------------------------------

def moved_path(b: Clone) -> None:
    old, new = storage(b.kind), storage(b.kind).replace("coins", "money")
    b.put(2, "Omega", "b")
    b.git("add", "-A")
    b.git("mv", old, new)
    b.write(".tessera/registries.toml", b.text(".tessera/registries.toml").replace(f'"{old}"', f'"{new}"'))


def moved_title_column(b: Clone) -> None:
    b.put(2, "Omega", "b")
    b.write("docs/coins.md", b.text("docs/coins.md").replace("| Id | Name |", "| Id | Label |"))
    b.write(".tessera/registries.toml", b.text(".tessera/registries.toml").replace('"Name"', '"Label"'))


def moved_prefix(b: Clone) -> None:
    """Each id in the text changes with it, and a folder's files keep their names (UG-16.4)."""
    b.put(2, "Omega", "b")
    prefixed(b)


def prefixed(b: Clone) -> None:
    """The prefix `MON` in the configuration and in every document's text."""
    for path in [place("file", number) for number, _, _ in b.rows()] if b.kind == "file" else [storage(b.kind)]:
        b.write(path, b.text(path).replace("COIN-", "MON-"))
    b.write(".tessera/registries.toml", b.text(".tessera/registries.toml").replace('prefix = "COIN"', 'prefix = "MON"'))


CONFIGURED = [*[(kind, act) for act in (moved_path, moved_prefix) for kind in KINDS],
              ("table", moved_title_column)]


@pytest.mark.parametrize("kind, act", CONFIGURED, ids=lambda value: getattr(value, "__name__", value))
def test_a_configuration_that_changes_takes_no_document_from_its_number(world, kind, act):
    # refs: AC-draft-753603-2
    """The change and a new title in one commit."""
    b = Coins(world, kind).b
    b.branch("work")
    act(b)
    b.save("the configuration and a title")
    assert b.found() == []
    b.land("squash")
    assert b.found("default") == []


def synced(b: Clone) -> None:
    """The branch landed by a squash: `main` passes, `tessr sync` there deletes every relink line, and it still does."""
    b.land("squash")
    assert b.found("default") == []
    b.git("checkout", "-q", "main")
    b.sync()
    assert b.moves() == []
    b.save("what sync wrote")
    b.push("main")
    assert b.found("default") == []


def test_files_renamed_with_the_prefix_are_each_relinked_once(world):
    # refs: AC-draft-753603-2
    """A move and an edit in one step, which git does not follow: refused, and each line is run as printed."""
    b = Coins(world, "file").b
    b.branch("work")
    moved_prefix(b)
    b.stage()
    for number in (1, 2):
        b.git("mv", place("file", number), f"docs/coins/MON-{number}.md")
    b.save("the prefix, a title and the names")
    printed = {error["location"].split(":")[0]: error["next"] for error in b.errors()
               if error["code"] == "E-ENTRY-UNREGISTERED"}
    lines = [f"tessr relink MON-{number} docs/coins/MON-{number}.md" for number in (1, 2)]
    assert set(printed) == {"docs/coins/MON-1.md", "docs/coins/MON-2.md"}
    assert printed["docs/coins/MON-1.md"] == lines[0]
    choice = printed["docs/coins/MON-2.md"]
    assert choice.startswith("if it is ") and f": {lines[1]}; if it is a new document: " in choice, choice
    for line in lines:
        b.run(line)
    b.save("the lines")
    assert b.found() == []
    synced(b)
    for number, title in ((1, "Alpha"), (2, "Omega")):
        path = b.service.resolve(f"MON-{number}", "HEAD")["path"]
        assert (path, title in b.text(path)) == (f"docs/coins/MON-{number}.md", True)


@every_kind
def test_the_relink_asked_under_a_new_prefix_runs_as_printed_to_its_landing(world, kind):
    # refs: AC-draft-753603-2, ADR-5.2
    a = minting(world, kind)
    a.put(3, "Renamed", HERS)
    prefixed(a)
    a.save("the prefix and a title")
    a.squash()
    stands = place(kind, 3) if kind == "file" else f"{storage(kind)}#MON-3"
    line = f"tessr relink MON-3 {stands}"
    printed = [error["next"] for error in a.errors() if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert len(printed) == 1 and printed[0].startswith(f'if it is MON-3, "Gamma": {line}; if it is a new document: '), printed
    a.run(line)
    a.save("the line")
    assert a.found() == []
    synced(a)
    node = a.service.resolve("MON-3", "HEAD")
    assert "Renamed" in a.text(node["path"]).split("\n")[node["lines"][0] - 1]
