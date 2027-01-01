"""Which numbers a reset keeps: the document states its number where a run of digits in its path is that number, or where
its row's key is its id, whatever the configuration of the day says (ADR-13.2, RUL-53)."""

from __future__ import annotations

import pytest

from support.installed import CONFIGURATION, edit, land, ok
from support.landed import HEAD, landed_repo
from support.ledgerstates import set_ref
from support.stale import (ALLOC, PLACES, RESET, and_back, applied, cloned, confirmed, digest, keeps, plan, prefix_changed,
                           printed, recorded, renamed_by_the_template, sound, stale, synced, template)
from support.world import write_lf

moves = pytest.mark.parametrize("move", list(PLACES), ids=["the prefix", "file_name", "a relink line"])


def released(answer: dict) -> list[tuple[str, str]]:
    return [(item["id"], item["reason"]) for item in answer["released"]]


# -- a move that no sync has recorded, in the clones that know least --------------------------------------------------

@pytest.mark.parametrize("clone", ["never fetched the ledgers", "one commit deep", "its Ledger deleted"])
@moves
def test_a_move_no_sync_recorded_is_kept_in_the_clone_that_knows_least(world, move, clone):
    # refs: AC-637, ADR-13.2, RUL-53
    remote, author, old = stale(world)
    move(world, author)
    land(world, author, "A move")
    options: tuple[str, ...] = ()
    if clone == "never fetched the ledgers":
        repo = cloned(world, remote, "never", fetched=False)
    elif clone == "one commit deep":
        repo = cloned(world, remote, "tip", "--depth", "1")
    else:
        repo, options = old, ("--floor", "9")
        set_ref(world, remote, ALLOC, None)
    lines = printed(world, repo, *options)
    keeps(lines, *(("REC-1", "REC-2") if move is prefix_changed else ("DEC-1", "DEC-2")))
    if options:
        assert any(line.startswith("floor 9 ") for line in lines), "\n".join(lines)


def test_a_storage_that_becomes_one_file_of_rows_keyed_by_id_keeps_both(world):
    # refs: AC-637, ADR-13.2, RUL-53
    remote, author, old = stale(world)
    edit(author / CONFIGURATION, 'kind = "directory"\npath = "docs/adr"\n',
         'kind = "file"\npath = "docs/adr.md"\n\n[registries.adr.rows]\non = "heading"\nlevel = 2\n')
    world.git(author, "rm", "-rq", "docs/adr")
    (author / "docs").mkdir(exist_ok=True)
    write_lf(author / "docs/adr.md", "# Decisions\n\n## DEC-1 — One\n\nThe text of One.\n\n## DEC-2 — Two\n\nThe text of Two.\n")
    land(world, author, "One file for all decisions")
    for repo in (cloned(world, remote, "fresh"), old):
        keeps(printed(world, repo), "DEC-1", "DEC-2")


# -- the name alone ---------------------------------------------------------------------------------------------------

def test_a_name_that_the_new_template_reads_as_another_number_is_kept_at_its_own(world):
    # refs: AC-637, ADR-13.2, RUL-53
    remote, author, old = stale(world)
    template(author, "{title}-{n}.md")
    land(world, author, "The number last")
    minted = ok(world, author, "mint", "adr", "10 tips", "--json").json()
    assert (minted["id"], minted["path"]) == ("DEC-3", "docs/adr/10-tips-3.md"), minted
    land(world, author, "Ten tips")
    template(author, "{n}-{title}.md")
    land(world, author, "The number first")
    for repo in (cloned(world, remote, "fresh"), old):
        keeps(printed(world, repo), "DEC-1", "DEC-2", "DEC-3")


@pytest.mark.parametrize("landed", [True, False], ids=["landed", "waiting on a branch"])
def test_a_file_left_under_its_name_is_kept_once_the_horizon_is_past_the_change(world, landed):
    # refs: AC-637, ADR-13.2, RUL-53
    remote, author, old = stale(world)
    world.git(author, "switch", "-q", "-c", "later")
    minted = ok(world, author, "mint", "adr", "Three", "--json").json()
    assert minted["path"] == "docs/adr/DEC-3.md", minted
    world.git(author, "add", "-A")
    world.git(author, "commit", "-q", "--no-verify", "-m", "A third decision")
    world.git(author, "switch", "-q", "main")
    if landed:
        world.git(author, "merge", "-q", "--no-ff", "-m", "Land it", "later")
    renamed_by_the_template(world, author)
    land(world, author, "A new template")
    ok(world, author, "sync")
    head = land(world, author, "What the sync wrote")
    ok(world, author, "setup", "horizon", head)
    land(world, author, "The horizon, past the change")
    for repo in (cloned(world, remote, "fresh"), old):
        keeps(printed(world, repo), "DEC-1", "DEC-2", "DEC-3")


# -- one grant, two places --------------------------------------------------------------------------------------------

def test_a_move_recorded_from_a_relink_line_since_deleted_is_kept_where_it_was_recorded(world):
    # refs: AC-637, ADR-13.2
    remote, author, old = stale(world)
    first = world.remote_refs(remote)[ALLOC]
    and_back(world, old, "DEC-2")
    set_ref(world, remote, ALLOC, first)
    moves_file = author / ".tessera/moves"
    [move] = [one for one in PLACES if one.__name__ == "relinked"]
    move(world, author)
    land(world, author, "A move, with its line")
    ok(world, author, "sync")
    land(world, author, "What the sync wrote")
    assert "relink" not in (moves_file.read_text("utf-8") if moves_file.exists() else ""), "the sync deletes the line"
    lines = printed(world, old)
    assert len([line for line in lines if line.startswith("parent ")]) == 2, "\n".join(lines)
    keeps(lines, "DEC-1", "DEC-2")
    applied(world, old)
    assert recorded(world, remote) == [["active", place] for place in PLACES[move]]
    sound(world, old)


@pytest.mark.parametrize("held, kept", [(("a",), "a"), (("a", "b"), "b"), ((), "b")],
                         ids=["main holds this clone's", "main holds both", "main holds neither"])
def test_a_grant_that_each_history_moved_elsewhere_is_kept_at_the_place_main_holds_else_at_the_remotes(world, held, kept):
    # refs: AC-637, ADR-13.2
    # `author` recorded the move to a/; the remote's Ledger went back, and `old` recorded the move on to b/.
    remote, author, old = stale(world)
    first = world.remote_refs(remote)[ALLOC]
    text = (author / "docs/adr/DEC-2.md").read_text("utf-8")

    def hold(message: str, *places: str) -> None:
        world.git(author, "rm", "-rq", "--ignore-unmatch", "docs/adr/a", "docs/adr/b", "docs/adr/DEC-2.md")
        for place in places:
            (author / f"docs/adr/{place}").mkdir(parents=True, exist_ok=True)
            write_lf(author / f"docs/adr/{place}/DEC-2.md", text)
        land(world, author, message)

    hold("To a", "a")
    ok(world, author, "sync")
    assert recorded(world, remote)[1] == ["active", "a/DEC-2.md"]
    set_ref(world, remote, ALLOC, first)
    hold("On to b", "b")
    synced(world, old)
    assert recorded(world, remote)[1] == ["active", "b/DEC-2.md"]
    hold("Where main leaves it", *held)
    answer = plan(world, author)
    assert (len(answer["parents"]), answer["kept"], answer["released"]) == (2, ["DEC-1", "DEC-2"], []), answer
    applied(world, author)
    assert recorded(world, remote) == [["active", "DEC-1.md"], ["active", f"{kept}/DEC-2.md"]]


def test_a_place_that_both_histories_left_is_no_change_of_either(world):
    # refs: AC-637, ADR-13.2
    # Both record the move to a/, and one the move on to b/. Eight older commits of both record the place before a/.
    remote, author, old = stale(world)
    for _ in range(4):
        and_back(world, author, "DEC-1")
    text = (author / "docs/adr/DEC-2.md").read_text("utf-8")

    def moved(*places: str) -> None:
        world.git(author, "rm", "-rq", "--ignore-unmatch", "docs/adr/a", "docs/adr/b", "docs/adr/DEC-2.md")
        for place in places:
            (author / f"docs/adr/{place}").mkdir(parents=True, exist_ok=True)
            write_lf(author / f"docs/adr/{place}/DEC-2.md", text)
        land(world, author, f"To {places or 'nowhere'}")

    moved("a")
    ok(world, author, "sync")
    both = world.remote_refs(remote)[ALLOC]
    synced(world, old)
    moved("b")
    ok(world, author, "sync")
    assert recorded(world, remote)[1] == ["active", "b/DEC-2.md"]
    set_ref(world, remote, ALLOC, both)
    and_back(world, old, "DEC-1")
    moved()
    answer = plan(world, author)
    assert (len(answer["parents"]), answer["kept"], answer["released"]) == (2, ["DEC-1", "DEC-2"], []), answer
    applied(world, author)
    assert recorded(world, remote) == [["active", "DEC-1.md"], ["active", "b/DEC-2.md"]]


def test_a_ledger_started_again_from_the_files_as_they_are_now_named_keeps_both(world):
    # refs: AC-637, ADR-13.2
    remote, author, old = stale(world)
    set_ref(world, remote, ALLOC, None)
    renamed_by_the_template(world, author)
    land(world, author, "A new template")
    again = cloned(world, remote, "again", fetched=False)
    ok(world, again, "setup", "converge", "--new-ledger", "adr")
    ok(world, again, "adopt", "docs/adr")
    assert recorded(world, remote) == [["active", "R001.md"], ["active", "R002.md"]]
    lines = printed(world, old)
    assert len([line for line in lines if line.startswith("parent ")]) == 2, "\n".join(lines)
    keeps(lines, "DEC-1", "DEC-2")


def test_a_clone_too_shallow_to_prove_that_two_grants_are_one_document_releases_nothing(world):
    # refs: AC-637, ADR-13.2
    # The histories share no commit: that DEC-1.md became R001.md is told by the commits of main alone.
    remote, author, _ = stale(world)
    tip = cloned(world, remote, "tip", "--depth", "1")
    set_ref(world, remote, ALLOC, None)
    renamed_by_the_template(world, author)
    land(world, author, "A new template")
    again = cloned(world, remote, "again", fetched=False)
    ok(world, again, "setup", "converge", "--new-ledger", "adr")
    ok(world, again, "adopt", "docs/adr")
    world.git(tip, "fetch", "-q", "--depth", "1", "origin", "main")
    refused = world.tessr(tip, *RESET, "--plan", "--json")
    assert refused.code == 2, refused.out + refused.err
    error = refused.error()
    assert error["code"] == "E-RESOLVE-SHALLOW" and "git fetch --unshallow" in error["next"], error
    world.git(tip, "fetch", "-q", "--unshallow")
    keeps(printed(world, tip), "DEC-1", "DEC-2")


# -- one number, two documents at one path ------------------------------------------------------------------------------

def given_twice(world, remotes: str, clones: str):
    """DEC-3 minted by `author` in the remote's history, titled `remotes`, and by `old` in one of its own, titled
    `clones`; both stand at `DEC-3.md`, and `main` holds the first."""
    remote, author, old = stale(world)
    both = world.remote_refs(remote)[ALLOC]
    assert ok(world, old, "mint", "adr", clones, "--json").json()["path"] == "docs/adr/DEC-3.md"
    set_ref(world, remote, ALLOC, both)
    assert ok(world, author, "mint", "adr", remotes, "--json").json()["path"] == "docs/adr/DEC-3.md"
    land(world, author, "A third decision")
    return remote, author, old


def said_twice(lines: list[str]) -> list[str]:
    return [line for line in lines if "two histories gave it" in line]


def test_a_number_that_two_histories_gave_under_two_titles_is_kept_and_told(world):
    # refs: AC-637, ADR-13.2
    _, _, old = given_twice(world, "Harbour gate", "Day shift")
    lines = printed(world, old)
    assert len([line for line in lines if line.startswith("parent ")]) == 2, "\n".join(lines)
    keeps(lines, "DEC-1", "DEC-2", "DEC-3")
    told = 'kept DEC-3: two histories gave it to docs/adr/DEC-3.md, as "Harbour gate" and as "Day shift"'
    assert said_twice(lines) == [told], "\n".join(lines)
    assert lines[lines.index("kept 3: DEC-1, DEC-2, DEC-3") + 1] == told, "under `kept`"
    assert plan(world, old)["kept_twice"] == [
        {"id": "DEC-3", "number": 3, "path": "docs/adr/DEC-3.md", "titles": ["Harbour gate", "Day shift"]}]


@pytest.mark.parametrize("why", ["one title", "one grant"])
def test_a_number_that_both_histories_mean_alike_is_kept_with_no_word(world, why):
    # refs: AC-637, ADR-13.2
    if why == "one title":
        _, _, old = given_twice(world, "Harbour gate", "Harbour gate")
    else:
        remote, author, old = stale(world)
        minted = ok(world, author, "mint", "adr", "Day shift", "--json").json()
        land(world, author, "A third decision")
        both = world.remote_refs(remote)[ALLOC]
        synced(world, old)
        and_back(world, old, "DEC-1")
        set_ref(world, remote, ALLOC, both)
        and_back(world, author, "DEC-2")
        write_lf(author / minted["path"], "# Harbour gate\n\nThe text under its later title.\n")
        land(world, author, "A new title")
    lines = printed(world, old)
    assert len([line for line in lines if line.startswith("parent ")]) == 2, "\n".join(lines)
    keeps(lines, "DEC-1", "DEC-2", "DEC-3")
    assert said_twice(lines) == [], "\n".join(lines)
    assert "kept_twice" not in plan(world, old)


# -- what is released, and what is kept by chance ---------------------------------------------------------------------

def test_an_unnumbered_file_that_landed_is_released(world):
    # refs: AC-637, ADR-13.2, RUL-53
    remote, author, old = stale(world)
    write_lf(author / "docs/adr/loose.md", "# Loose\n")
    assert "DEC-3" in ok(world, author, "adopt", "docs/adr/loose.md").out
    land(world, author, "A loose document")
    for repo in (cloned(world, remote, "fresh"), old):
        answer = plan(world, repo)
        assert (answer["kept"], released(answer)) == (["DEC-1", "DEC-2"], [("DEC-3", "unnumbered")]), answer


def test_an_unnumbered_file_renamed_to_its_number_is_kept_by_its_move_or_its_relink_line_alone(world):
    # refs: AC-637, ADR-13.2
    remote, author, old = stale(world)
    for name, number in (("loose", 3), ("free", 4), ("lost", 5)):
        write_lf(author / f"docs/adr/{name}.md", f"# {name}\n\nThe text of {name}, which no other file holds.\n")
        assert f"DEC-{number}" in ok(world, author, "adopt", f"docs/adr/{name}.md").out
    land(world, author, "Three documents without a number")
    for name, number in (("loose", 3), ("free", 4), ("lost", 5)):
        world.git(author, "mv", f"docs/adr/{name}.md", f"docs/adr/DEC-{number}.md")
    write_lf(author / "docs/adr/DEC-4.md", "# Written anew\n\nNothing of the first text is left here.\n")
    write_lf(author / "docs/adr/DEC-5.md", "# Another text\n\nWhat stood here before is gone, and no line says so.\n")
    ok(world, author, "relink", "DEC-4", "docs/adr/DEC-4.md")
    land(world, author, "Their numbers are their names")
    for repo in (cloned(world, remote, "fresh"), old):
        answer = plan(world, repo)
        assert (answer["kept"], released(answer)) == (["DEC-1", "DEC-2", "DEC-3", "DEC-4"], [("DEC-5", "unnumbered")]), answer


def test_a_row_keyed_by_its_text_is_released_whatever_digits_it_holds(world):
    # refs: AC-637, ADR-13.2, RUL-53
    rows = ('\n[registries.adr]\nprefix = "DEC"\ntitle = "Tips"\ncounter_start = 1\n\n[registries.adr.storage]\n'
            'kind = "file"\npath = "docs/tips.md"\n\n[registries.adr.rows]\non = "table"\ncolumn = "Tip"\nkey = "text"\n')
    author = landed_repo(world, HEAD + rows, {"docs/tips.md": "| Tip | Note |\n|---|---|\n"})
    for number in (1, 2):
        assert f"DEC-{number}" in ok(world, author, "mint", "adr", f"Tip {number}").out
    land(world, author, "Two tips")
    answer = plan(world, author)
    assert (answer["kept"], released(answer)) == ([], [("DEC-1", "unnumbered"), ("DEC-2", "unnumbered")]), answer


def test_a_number_kept_by_chance_is_said_in_the_plan_and_ended_by_retire(world):
    # refs: AC-637, ADR-13.2, RUL-53
    remote, author, old = stale(world)
    for number, name in ((3, "loose"), (4, "more")):
        write_lf(author / f"docs/adr/{name}.md", f"# {name}\n\nThe text of {name}, which no other file holds.\n")
        assert f"DEC-{number}" in ok(world, author, "adopt", f"docs/adr/{name}.md").out
    land(world, author, "Two files adopted by mistake")
    (author / "docs/adr/4").mkdir()
    for name, path in (("loose", "chapter-3.md"), ("more", "4/notes.md")):
        world.git(author, "mv", f"docs/adr/{name}.md", f"docs/adr/{path}")
    land(world, author, "Moved to names that hold their numbers by chance")
    for repo in (cloned(world, remote, "fresh"), old):
        lines = printed(world, repo)
        keeps(lines, "DEC-1", "DEC-2", "DEC-3", "DEC-4")
        assert [line for line in lines if line.startswith("kept DEC-")] == [
            "kept DEC-3: its path holds 3 (docs/adr/chapter-3.md)",
            "kept DEC-4: its path holds 4 (docs/adr/4/notes.md)"], "\n".join(lines)
        assert plan(world, repo)["kept_by_path"] == [
            {"id": "DEC-3", "number": 3, "path": "docs/adr/chapter-3.md"},
            {"id": "DEC-4", "number": 4, "path": "docs/adr/4/notes.md"}]
    ok(world, author, "retire", "DEC-3", "--now", "--force")
    answer = plan(world, author)
    assert (answer["retired"], answer["kept"]) == (["DEC-3"], ["DEC-1", "DEC-2", "DEC-4"]), answer
    assert answer["kept_by_path"] == [{"id": "DEC-4", "number": 4, "path": "docs/adr/4/notes.md"}], answer


# -- offline ----------------------------------------------------------------------------------------------------------

def test_offline_the_plan_and_the_apply_are_refused_and_move_nothing(world):
    # refs: AC-637, ADR-13.2
    remote, _, old = stale(world)
    confirming = digest(world, old, "--floor", "10")
    away = remote.with_name("away.git")
    remote.rename(away)
    before = (world.remote_refs(away, "refs/"), world.remote_refs(old, "refs/"))
    for refused in (world.tessr(old, *RESET, "--floor", "10", "--plan", "--json"),
                    confirmed(world, old, confirming, "--floor", "10")):
        assert refused.code == 2, refused.out + refused.err
        error = refused.error()
        assert error["code"] == "E-ALLOC-REMOTE", error
        assert error["next"].endswith("once it answers, run it again: tessr ledger reset adr --plan"), error
    assert (world.remote_refs(away, "refs/"), world.remote_refs(old, "refs/")) == before
