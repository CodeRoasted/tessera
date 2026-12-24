"""A second document takes a number's place, and is refused (ADR-5.2, *A place keeps its Entry's document*): written by
hand under a number granted elsewhere, before the first lands and after; kept by the wrong side of a merge; left by a
union merge beside the first; written under a retired number, or one whose document is gone. In a table, under a heading
and in a file named by its number. Each end is read as id, place and title: a number that leads to the other document
passes every check, so no exit code is a proof here."""

from __future__ import annotations

import pytest

from support.check import shim
from support.coins import (HERS, HIS, KINDS, MOVES, Clone, Coins, another, choice, edited_or_new, local, place, refusal,
                           storage, two_numbers, way_out)
from support.world import run_bounded, write_lf

every_kind = pytest.mark.parametrize("kind", KINDS)
rows_alone = pytest.mark.parametrize("kind", ("table", "heading"))


def stands(clone: Clone, number: int, tree: str = "HEAD") -> str:
    """The location of the one `E-ENTRY-UNREGISTERED`, its column cut, which must be at the document of `number`."""
    found = [error["location"] for error in clone.errors(tree) if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert len(found) == 1, found
    return found[0]


def at(clone: Clone, title: str) -> str:
    """Where the document `title` stands in the working tree: its file, or its file and its line."""
    if clone.kind == "file":
        return next(place("file", number) for number, name, _ in clone.rows() if name == title)
    lines = clone.text(storage(clone.kind)).split("\n")
    return f"{storage(clone.kind)}:{next(row for row, line in enumerate(lines, 1) if title in line)}"


def is_refused(clone: Clone, number: int, standing: str, was: str, title: str, tree: str = "HEAD") -> None:
    """`check` gives the finding at the second document `title`, whole, and gives its message and its `next:` for every
    other finding, all of them citations of the number; `COIN-<number>` leads to no document."""
    code, sentence, printed = refusal(clone.kind, number, standing, was, title, clone.main)
    found = clone.errors(tree)
    assert [entry for entry in clone.found(tree) if not entry[0].startswith("E-CITE-")] == [(code, sentence, printed)]
    assert {(error["message"], error["next"]) for error in found} == {(sentence.partition("; expected")[0], printed)}
    assert stands(clone, number, tree).startswith(at(clone, title))
    code, title_read = clone.ends(number, tree=tree)[number]
    nowhere = code == "retired" if standing == "retired" else code.startswith("E-")
    assert (nowhere, title_read) == (True, ""), f"COIN-{number} leads to {code}, {title_read!r}"


# -- a number granted elsewhere ----------------------------------------------------------------------------------------

@every_kind
def test_a_second_document_is_refused_before_the_first_one_lands(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    is_refused(b, 3, "given", "Gamma", "Delta")
    assert [error["code"] for error in b.errors()].count("E-CITE-PENDING") == 1, "n.md cites it"
    assert b.ends(1, 2) == {1: (place(kind, 1), "Alpha"), 2: (place(kind, 2), "Beta")}


@every_kind
def test_resolve_and_brief_give_the_same_message_and_the_same_next(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    for ask in (lambda: b.service.resolve("COIN-3", "HEAD"), lambda: b.service.brief("COIN-3", "HEAD")):
        refused = b.refused(ask)
        assert (refused["code"], refused["message"], refused["next"]) == (
            "E-RESOLVE-PENDING", another(kind, 3, "given", "Gamma"), choice(kind, 3, "Gamma", "Delta"))


@pytest.mark.parametrize("how", ("merge", "squash"))
@every_kind
def test_a_second_document_is_refused_once_the_first_one_has_landed(world, kind, how):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, kind)
    a.land(how)
    b.fetch()
    is_refused(b, 3, "landed", "Gamma", "Delta")
    assert a.ends(3, tree="default") == {3: (place(kind, 3), "Gamma")}


@every_kind
def test_a_second_document_is_refused_after_a_merge_that_kept_the_wrong_side(world, kind):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    b.merge("origin/main", "ours")
    is_refused(b, 3, "landed", "Gamma", "Delta")


@every_kind
def test_no_relink_gives_a_landed_number_to_the_second_document(world, kind):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    for merged in (False, True):
        if merged:
            b.merge("origin/main", "ours")
        refused = b.refused(lambda: b.service.relink("COIN-3", place(kind, 3)))
        assert (refused["code"], refused["next"]) == ("E-RELINK-TARGET", way_out(kind, 3, "Delta")), merged
        assert b.moves() == []


@every_kind
def test_a_relink_line_written_by_hand_gives_no_landed_number_to_the_second_document(world, kind):
    # refs: AC-draft-753603-1, AC-draft-753603-2
    """The line counts only while the default branch holds no document at the place."""
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    b.write(MOVES, f"relink\tCOIN-3\t{place(kind, 3)}\n")
    b.save("the line, typed")
    is_refused(b, 3, "landed", "Gamma", "Delta")


# -- which side a merge kept, before the first lands ---------------------------------------------------------------------

@every_kind
def test_merging_the_first_branch_and_keeping_his_own_side_is_refused(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    b.merge("origin/first", "ours")
    is_refused(b, 3, "given", "Gamma", "Delta")


@every_kind
def test_merging_the_first_branch_and_keeping_her_side_passes_with_no_notice(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    b.merge("origin/first", "theirs")
    assert b.verdict() == ([], [])
    assert b.ends(3) == {3: (place(kind, 3), "Gamma")}


# -- a union merge -----------------------------------------------------------------------------------------------------

def two_rows(clone: Clone, number: int, own: str, other: str, tree: str = "HEAD") -> None:
    """One `E-FORM-ROWS`, at the row `other`, which names the row `own` as the Entry's."""
    lines = clone.text(storage(clone.kind)).split("\n")
    of = {title: next(row for row, line in enumerate(lines, 1) if title in line) for title in (own, other)}
    assert clone.found(tree) == [
        ("E-FORM-ROWS", f"two rows have one key, and COIN-{number} is the one of line {of[own]}, \"{own}\"; expected "
                        f"COIN-{number} on one row, found \"{other}\".", edited_or_new(clone.kind, number, other))]
    assert clone.errors(tree)[0]["location"].startswith(f"{storage(clone.kind)}:{of[other]}:")


@pytest.mark.parametrize("first", ("Gamma", "Delta"))
@rows_alone
def test_two_rows_of_one_key_name_the_entrys_row_whichever_comes_first(world, kind, first):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, kind)
    b.did(3, "Delta", "His text, edited in a second commit.")
    b.write("n.md", "No citation.\n")
    b.save()
    a.land()
    b.fetch()
    both = [(3, "Gamma", HERS), (3, "Delta", "His text, edited in a second commit.")]
    b.merge("origin/main", [*b.rows()[:2], *(both if first == "Gamma" else both[::-1])])
    two_rows(b, 3, "Gamma", "Delta")
    refused = b.refused(lambda: b.adopt(storage(kind)))
    assert (refused["code"], refused["next"]) == ("E-ADOPT-DUPLICATE", edited_or_new(kind, 3, "Delta"))
    assert refused["location"].startswith(at(b, "Delta") + ":")


def test_git_leaves_both_rows_of_a_table_and_the_finding_names_the_entrys(world):
    # refs: AC-draft-753603-1
    """The merge as git makes it, by the union line that `tessr setup converge` wrote."""
    a, b = two_numbers(world, "table")
    b.did(3, "Delta", "His text, edited in a second commit.")
    b.write("n.md", "No citation.\n")
    b.save()
    a.land()
    b.fetch()
    b.git("merge", "-q", "--no-edit", "origin/main")
    assert sorted(title for number, title, _ in b.rows() if number == 3) == ["Delta", "Gamma"]
    two_rows(b, 3, "Gamma", "Delta")


@rows_alone
def test_two_rows_of_a_number_not_landed_name_the_one_it_was_given_to(world, kind):
    # refs: AC-draft-753603-1, ADR-9.2
    _, b = two_numbers(world, kind)
    b.write("n.md", "No citation.\n")
    b.save()
    b.merge("origin/first", [*b.rows(), (3, "Gamma", HERS)])
    two_rows(b, 3, "Gamma", "Delta")


@pytest.mark.parametrize("titles", (("Gamma", "Gamma"), ("Delta", "Epsilon")))
@rows_alone
def test_two_rows_that_both_have_the_title_or_neither_name_none(world, kind, titles):
    # refs: AC-draft-753603-1, ADR-9.2
    a, b = two_numbers(world, kind)
    a.land()
    b.fetch()
    b.branch("both")
    b.holds([*b.rows()[:2], *((3, title, f"text {row}") for row, title in enumerate(titles))])
    b.save()
    found = b.found()
    assert [code for code, _, _ in found] == ["E-FORM-ROWS"]
    assert "two rows have one key" in found[0][1] and "is the one of line" not in found[0][1]
    assert "tessr mint" not in found[0][2] and "relink" not in found[0][2]


@rows_alone
def test_two_rows_of_one_entry_are_made_one_and_no_number_is_given(world, kind):
    # refs: AC-draft-753603-1
    """The branch retitled the row, `main` edited another cell of it."""
    coins = Coins(world, kind)
    b = coins.b
    b.branch("retitle")
    b.did(2, "Omega", "b")
    b.on_main(lambda: b.put(2, "Beta", "edited on main"))
    b.merge("origin/main", [(1, "Alpha", "a"), (2, "Beta", "edited on main"), (2, "Omega", "b")])
    two_rows(b, 2, "Beta", "Omega")
    before = b.numbers()
    b.holds([(1, "Alpha", "a"), (2, "Omega", "edited on main")])
    b.save("the two rows made one")
    found, told = b.verdict()
    assert (found, [(item["id"], item["was"], item["title"]) for item in told]) == ([], [("COIN-2", "Beta", "Omega")])
    assert b.ends(2) == {2: (place(kind, 2), "Omega")}
    b.fetch()
    assert b.numbers() == before == [1, 2]


# -- a number that has ended, or whose document is gone --------------------------------------------------------------------

@every_kind
def test_a_retired_number_takes_no_second_document(world, kind):
    # refs: AC-draft-753603-1
    coins = Coins(world, kind)
    a, b = coins.a, coins.b
    a.branch("end")

    def ends() -> None:
        a.service.retire("COIN-2", "gone", force=True, now=True)
        a.drop(2)

    a.on_main(ends)
    b.fetch()
    b.branch("again")
    b.did(2, "Zeta")
    is_refused(b, 2, "retired", "Beta", "Zeta")
    assert "COIN-2 · retired" in world.tessr(b.repo, "status", "coins").out
    refused = b.refused(lambda: b.service.relink("COIN-2", place(kind, 2)))
    assert refused["next"] == way_out(kind, 2, "Zeta")


def gone(world, kind: str) -> Clone:
    """`main` retitled COIN-2 to "Omega", then deleted its document; the number is active."""
    b = Coins(world, kind).b
    b.branch("work")
    b.on_main(lambda: b.put(2, "Omega", "b"))
    b.on_main(lambda: b.drop(2))
    b.branch("work")
    return b


@every_kind
def test_a_second_document_at_the_place_of_one_that_main_deleted_is_refused(world, kind):
    # refs: AC-draft-753603-1
    b = gone(world, kind)
    b.did(2, "Zeta")
    is_refused(b, 2, "deleted", "Omega", "Zeta")


@pytest.mark.parametrize("title", ("Omega", "Beta"))
@every_kind
def test_a_deleted_document_written_again_under_a_title_main_held_passes(world, kind, title):
    # refs: AC-draft-753603-1
    b = gone(world, kind)
    b.did(2, title, "A body of its own.")
    assert b.verdict() == ([], [])
    assert b.ends(2) == {2: (place(kind, 2), title)}


@pytest.mark.parametrize("title", ("Gamma", "Omega", "Psi", "Zeta"))
@every_kind
def test_a_title_that_the_landed_document_has_left_counts_too(world, kind, title):
    # refs: AC-draft-753603-1
    """A branch forked before COIN-3 landed as "Gamma"; `main` has retitled it to "Omega", then to "Psi"."""
    a, b = two_numbers(world, kind)
    a.land()
    a.on_main(lambda: a.put(3, "Omega", HERS))
    a.on_main(lambda: a.put(3, "Psi", HERS))
    b.fetch()
    b.did(3, title, "A body of its own.")
    if title == "Zeta":
        is_refused(b, 3, "landed", "Psi", "Zeta")
    else:
        assert b.verdict() == ([], [])


# -- a place left empty --------------------------------------------------------------------------------------------------

def test_a_second_file_moved_with_its_bytes_unchanged_is_not_the_entrys(world):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, "file")
    b.git("mv", place("file", 3), "docs/coins/delta.md")
    b.save("moved")
    assert b.ends(3) == {3: ("E-RESOLVE-PENDING", "")}
    a.land()
    b.fetch()
    assert b.ends(3) == {3: ("E-RESOLVE-PENDING", "")}
    stated = {error["code"]: error["next"] for error in b.errors()
              if error["location"].startswith("docs/coins/delta.md")}
    assert stated.pop("E-ENTRY-UNREGISTERED") == way_out("file", 3, "Delta")
    assert set(stated) == {"E-CITE-PENDING"}, "its first line, in a file that is no entry, cites COIN-3"
    assert not [error for error in b.errors() if "relink COIN-3" in error["next"]], b.errors()
    b.merge("origin/main", "theirs")
    assert b.ends(3) == {3: (place("file", 3), "Gamma")}


# -- the hook and adopt ----------------------------------------------------------------------------------------------------

@every_kind
def test_adopt_gives_the_second_document_no_number_while_it_states_the_first(world, kind):
    # refs: AC-draft-753603-1
    a, b = two_numbers(world, kind)
    for standing in ("given", "landed"):
        printed = refusal(kind, 3, standing, "Gamma", "Delta")[2]
        for path in {place(kind, 3), storage(kind)}:
            refused = b.refused(lambda: b.adopt(path))
            assert (refused["code"], refused["next"]) == ("E-ADOPT-NUMBER-TAKEN", printed), (standing, path)
        if standing == "given":
            a.land()
            b.fetch()
    assert b.numbers() == [1, 2, 3]


@every_kind
def test_the_commit_hook_withholds_the_second_document_and_refuses_the_commit(world, kind, tmp_path):
    # refs: AC-draft-753603-1
    coins = Coins(world, kind, configured=lambda text: text + "\n[policy]\nadopt_on_commit = true\n")
    a, b = coins.a, coins.b
    a.branch("first")
    a.minted()
    a.push("first")
    b.fetch()
    b.branch("second")
    assert world.tessr(b.repo, "setup", "hooks").code == 0
    b.put(3, "Delta", HIS)
    b.stage()
    before = world.git(coins.bare, "for-each-ref")
    commit = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=b.repo, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    said = (commit.stdout + commit.stderr).splitlines()
    path = place(kind, 3)
    assert f"withheld\t{path}\t(another document at the place of COIN-3)" in said, said
    assert f"  next: {choice(kind, 3, 'Gamma', 'Delta')}" in said, said
    assert (commit.returncode != 0, world.git(coins.bare, "for-each-ref")) == (True, before)
    held = b.service.adopt_staged(None)
    assert held["withheld"] == [{"registry": "coins", "path": path, "place": "COIN-3"}], held


# -- everywhere alike --------------------------------------------------------------------------------------------------------

@every_kind
def test_the_staged_tree_and_the_working_tree_give_the_same_finding(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    b.git("reset", "-q", "--soft", "HEAD~1")
    is_refused(b, 3, "given", "Gamma", "Delta", tree="staged")
    is_refused(b, 3, "given", "Gamma", "Delta", tree="worktree")


@every_kind
def test_a_tree_that_drafts_gives_the_same_finding(world, kind):
    # refs: AC-draft-753603-1
    """Among its errors, not among what a draft has yet to finish."""
    _, b = two_numbers(world, kind)
    b.service.draft_start()
    b.save("draft every act")
    found = [(error["code"], f"{error['message']}; expected {error['expected']}, found {error['found']}.",
              error["next"]) for error in b.answer()["errors"] if error["code"].startswith("E-ENTRY")]
    assert found == [refusal(kind, 3, "given", "Gamma", "Delta")]
    assert b.ends(3) == {3: ("E-RESOLVE-PENDING", "")}


@every_kind
def test_local_mode_gives_the_same_finding_with_its_own_main(world, kind):
    # refs: AC-draft-753603-1
    clone = local(world, kind)
    clone.branch("first")
    clone.minted()
    clone.branch("second")
    clone.did(3, "Delta", HIS)
    is_refused(clone, 3, "given", "Gamma", "Delta")
    clone.git("checkout", "-q", "first")
    clone.land()
    clone.git("checkout", "-q", "second")
    is_refused(clone, 3, "landed", "Gamma", "Delta")


@every_kind
def test_a_branch_that_moves_the_registry_gives_the_same_finding(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    old, new = storage(kind), storage(kind).replace("coins", "money")
    b.git("mv", old, new)
    b.write(".tessera/registries.toml", b.text(".tessera/registries.toml").replace(f'"{old}"', f'"{new}"'))
    b.write("n.md", "No citation.\n")
    b.save("the Registry's path changes")
    code, sentence, printed = refusal(kind, 3, "given", "Gamma", "Delta")
    assert b.found() == [(code, sentence, printed.replace(old, new))]
    assert b.ends(3)[3][1] == ""


@every_kind
def test_a_shallow_clone_gets_no_verdict(world, kind):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, kind)
    b.did(1, "Alpha", "One more commit.")
    b.push("second")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", "--no-single-branch", "-b", "second",
              b.git("remote", "get-url", "origin") and (b.repo.parent / "remote.git").as_uri(), str(shallow))
    clone = Clone(world, shallow, kind)
    clone.git("remote", "set-head", "origin", "main")
    clone.fetch()
    answered = world.tessr(shallow, "check", "--tree", "HEAD", "--json")
    found = answered.json()
    codes = {error["code"] for error in found.get("errors", [])} or {found["error"]["code"]}
    assert (answered.code != 0, codes) == (True, {"E-CHECK-SHALLOW"})


# -- what is not judged ------------------------------------------------------------------------------------------------------

def test_a_file_whose_name_holds_its_title_is_not_judged(world):
    # refs: AC-draft-753603-1
    coins = Coins(world, "file", at_root="titled", configured=lambda text: text.replace(
        "{PREFIX}-{n}.md", "{n}-{title}.md"), rows=[], files={"docs/coins/1-alpha.md": "# Alpha\n\na\n"})
    a, b = coins.a, coins.b
    a.branch("first")
    assert a.mint("Gamma") == 2
    a.save()
    path = next(path.relative_to(a.repo).as_posix() for path in (a.repo / "docs/coins").glob("2-*.md"))
    a.push("first")
    b.fetch()
    b.branch("second")
    b.write(path, "# Delta\n\nhis\n")
    b.save()
    assert b.verdict() == ([], [])


def test_a_table_keyed_by_its_text_is_not_judged(world):
    # refs: AC-draft-753603-1
    head = "# Coins\n\n| Name | Note |\n|---|---|\n"
    coins = Coins(world, "table", at_root="texts", rows=[], files={"docs/names.md": head}, configured=lambda text: text
                  .replace('column = "Id"\nkey = "id"\ntitle_column = "Name"', 'column = "Name"\nkey = "text"')
                  .replace("docs/coins.md", "docs/names.md"))
    a, b = coins.a, coins.b
    a.branch("first")
    assert a.mint("Gamma") == 1
    a.save()
    a.push("first")
    b.fetch()
    b.branch("second")
    write_lf(b.repo / "docs/names.md", head + "| Gamma | another text |\n")
    b.save()
    assert b.verdict() == ([], [])


@pytest.mark.parametrize("kind", ("table", "file"))
def test_a_document_with_no_title_is_not_judged(world, kind):
    # refs: AC-draft-753603-1
    """A heading row has none only by losing its id with it, so it is left out."""
    _, b = two_numbers(world, kind)
    if kind == "table":
        b.put(3, "", HIS)
    else:
        b.write(place(kind, 3), f"{HIS}\n")
    b.save("no title")
    assert b.verdict() == ([], [])


def test_a_heading_that_states_the_number_with_no_title_is_no_row_of_it(world):
    # refs: AC-draft-753603-1
    _, b = two_numbers(world, "heading")
    b.write(storage("heading"), b.text(storage("heading")).replace("## COIN-3 — Delta", "## COIN-3"))
    b.save("no title")
    found, notices = b.verdict()
    assert [message for _, message, _ in found if "is another document" in message] == notices == []
    assert b.ends(3) == {3: ("E-RESOLVE-PENDING", "")}
