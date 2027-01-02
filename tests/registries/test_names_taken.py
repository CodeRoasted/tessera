"""A name that an Entry has had is given to no other one (ADR-5.2, RUL-13): the page written there later, the page that only
says where the document went, each act that would give the name, and the Entry that comes back."""

from __future__ import annotations

import pytest

from support.exchanged import ADOPTING, REGISTRIES, Names, at, document, hooked, new_text, own, relink
from support.filenames import UNREGISTERED, Author, asked, exclude, findings, landed, lands_right, messages, name_line, right
from support.world import write_lf

PAGE = new_text("Arrivals")


def left(world, edited: bool = True, recorded: bool = True, to: str = "cache", **options) -> Names:
    """DEC-5's document renamed `cache.md`, edited, retitled and relinked, landed, and recorded or not."""
    names = Names(world, **options)

    def act() -> None:
        names.renamed([("old", to)])
        if edited:
            names.append(to)
            names.retitle(to, "Cache")
            names.git("add", "-A")
            names.run(relink(5, to))
    landed(names, act, recorded)
    return names


def refused(names: Names, name: str, tree: str = "staged") -> None:
    """The one finding at `name`, and the same refusal of its adoption."""
    assert findings(names, tree) == {(UNREGISTERED, at(name)): name_line(name)}
    assert messages(names, tree)[at(name)].endswith("; DEC-5 has had this name")
    refusal = names.refusal(lambda: names.service.adopt([at(name)], False))
    assert (refusal["code"], refusal["next"]) == ("E-ADOPT-KNOWN", name_line(name))


# -- the link that would change its document -----------------------------------------------------------------------------

@pytest.mark.parametrize("recorded", [False, True], ids=["unrecorded", "recorded"])
def test_a_new_page_at_a_name_left_is_refused_and_its_adoption_too(world, recorded):
    # refs: AC-draft-90a03e-1, AC-675
    names = left(world, recorded=recorded)
    names.holds({"old": PAGE})
    refused(names, "old")
    names.commit("a page at the old name")
    refused(names, "old", "HEAD")
    author = Author(names, {5: "cache", 6: "other"}).until_green()
    right(names, author)
    lands_right(names, author)


@pytest.mark.parametrize("fate", ["refused", "renamed"])
def test_a_link_of_a_branch_written_before_the_move_is_dead_once_merged_and_never_anothers(world, fate):
    # refs: AC-draft-90a03e-1
    """`docs/late.md` links `old.md`. The page that a second branch writes there would have taken the link."""
    names = Names(world, extra={"docs/late.md": "# Late\n"})
    names.git("branch", "-q", "late")
    landed(names, lambda: names.renamed([("old", "cache")]), recorded=True)
    names.git("checkout", "-q", "late")
    names.write("docs/late.md", "# Late\n\nSee [the store](adr/old.md).\n")
    names.commit("a link to the old name")
    names.git("merge", "-q", "--no-edit", "main")
    names.git("checkout", "-q", "-B", "work")
    dead = [error for error in names.errors() if error["location"].startswith("docs/late.md")]
    assert len(dead) == 1 and "old.md" in str(dead[0]), dead
    names.holds({"old": PAGE})
    assert (UNREGISTERED, at("old")) in findings(names), "green, the link would lead to the page"
    if fate == "renamed":
        Author(names, {5: "cache", 6: "other"}).until_green(but=lambda error: error["location"].startswith("docs/late.md"))
        assert [error["location"].split(":")[0] for error in names.errors()] == ["docs/late.md"]


# -- a page that only says where the document went -----------------------------------------------------------------------

@pytest.mark.parametrize("edited", [False, True], ids=["moved alone", "moved and edited"])
@pytest.mark.parametrize("heading", ["Moved", "Cold store"])
def test_a_page_that_only_points_to_the_new_place_stays_there_once_excluded(world, heading, edited):
    # refs: AC-draft-90a03e-1, AC-465, AC-685
    names = left(world, edited=edited, extra={"docs/plan.md": "# Plan\n\nSee [the store](adr/old.md).\n"})
    names.holds({"old": f"# {heading}\n\nIt is at [the new place](cache.md).\n"})
    assert findings(names) == {(UNREGISTERED, at("old")): name_line("old")}
    exclude(names, "old")
    author = Author(names, {5: "cache", 6: "other"})
    assert names.errors() == []
    lands_right(names, author)
    assert names.held(at("old"), "default").startswith(f"# {heading}")
    assert names.refusal(lambda: names.service.relink("DEC-6", at("old")))["code"] == "E-RELINK-TARGET"


def test_a_page_added_in_the_commit_that_moves_and_edits_gets_the_exclusion_after_the_relink(world):
    # refs: AC-draft-90a03e-1, AC-draft-90a03e-2
    names = Names(world)
    names.renamed([("old", "cache")])
    names.append("cache")
    names.holds({"old": "# Moved\n\nIt is at [the new place](cache.md).\n"})
    assert relink(5, "cache") in findings(names)[UNREGISTERED, at("cache")]
    names.run(relink(5, "cache"))
    assert findings(names) == {(UNREGISTERED, at("old")): name_line("old")}
    author = Author(names, {5: "cache", 6: "other"}, pointers=("old",)).until_green()
    assert author.ran == [f"exclude {at('old')}"]
    lands_right(names, author)


def test_an_exclusion_frees_no_name_and_the_page_is_asked_about_again_without_it(world):
    # refs: AC-draft-90a03e-1
    names = left(world)
    names.holds({"old": PAGE})
    before = (names.repo / ".tessera/registries.toml").read_text("utf-8")
    exclude(names, "old")
    assert names.errors() == []
    landed(names, lambda: None)
    write_lf(names.repo / ".tessera/registries.toml", before)
    names.git("add", "-A")
    found = findings(names)
    assert found[UNREGISTERED, at("old")] == name_line("old")


# -- a name that no sync saw ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sync", ["after the two", "between them", "never"])
def test_a_name_that_the_history_alone_tells_is_a_name_of_the_entry(world, sync):
    # refs: AC-draft-90a03e-1
    names = Names(world)
    landed(names, lambda: names.renamed([("old", "b")]), recorded=sync == "between them")
    landed(names, lambda: names.renamed([("b", "c")]), recorded=sync == "after the two")
    names.holds({"b": PAGE})
    refused(names, "b")
    names.holds({"b": None, "old": PAGE})
    refused(names, "old")


def test_a_name_had_on_a_branch_alone_is_free(world):
    # refs: AC-draft-90a03e-1
    """A limit that ADR-5.2 states: the name is in no commit of the Default branch."""
    names = Names(world)
    names.renamed([("old", "b"), ("b", "c")], commits=2)
    landed(names, lambda: None)
    names.holds({"b": PAGE})
    names.run(f"tessr adopt {at('b')} --plan")
    assert names.errors() == []


@pytest.mark.parametrize("main_held_it", [False, True], ids=["a branch given up", "main held a file there"])
def test_a_name_that_the_ledger_recorded_is_free_where_main_never_held_a_file_there(world, main_held_it):
    # refs: AC-draft-90a03e-1, ADR-5.2
    """The owner has not confirmed this way yet. DEC-5 was recorded at `fresh.md` from a branch, then is again at `old.md`."""
    names = Names(world)
    names.renamed([("old", "fresh")])
    names.append("fresh")
    names.git("add", "-A")
    before = names.git("rev-parse", "main").strip()
    landed(names, lambda: names.run(relink(5, "fresh")), recorded=True)
    if main_held_it:
        names.on_main(lambda: names.holds({"fresh": None, "old": names.text("fresh")}))
    else:
        names.git("branch", "-q", "-f", "main", before)
        names.git("checkout", "-q", "-B", "work", "main")
        names.append("old", "\nSince.\n")
    names.run(relink(5, "old"))
    landed(names, lambda: None, recorded=True)
    assert names.ends(5)["DEC-5"][0] == at("old")
    names.holds({"fresh": PAGE})
    if main_held_it:
        assert findings(names) == {(UNREGISTERED, at("fresh")): name_line("fresh")}
        assert names.refusal(lambda: names.service.adopt([at("fresh")], False))["code"] == "E-ADOPT-KNOWN"
    else:
        names.run(f"tessr adopt {at('fresh')}")
        assert names.errors() == []


# -- the Entry comes back ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("edited", [False, True], ids=["as it was", "edited"])
@pytest.mark.parametrize("recorded", [False, True], ids=["unrecorded", "recorded"])
def test_an_entry_comes_back_to_a_name_that_it_had(world, recorded, edited):
    # refs: AC-draft-90a03e-1, AC-28
    names = left(world, edited=False, recorded=recorded)
    names.renamed([("cache", "old")])
    if edited:
        names.append("old")
        names.git("add", "-A")
    author = Author(names, {5: "old", 6: "other"}).until_green()
    lands_right(names, author)


@pytest.mark.parametrize("recorded", [False, True], ids=["unrecorded", "recorded"])
@pytest.mark.parametrize("edited", [False, True], ids=["moved alone", "moved with its line"])
def test_a_revert_of_the_move_passes(world, edited, recorded):
    # refs: AC-draft-90a03e-1
    names = Names(world)

    def act() -> None:
        names.renamed([("old", "cache")])
        if edited:
            names.run(relink(5, "cache"))
    landed(names, act)
    move = names.git("rev-parse", "main")
    if recorded:
        names.recorded()
        names.git("checkout", "-q", "-B", "work", "main")
    names.world.git(names.repo, "revert", "--no-commit", move, check=False)
    if names.git("ls-files", "-u"):
        names.git("checkout", "HEAD", "--", ".tessera/moves")
    names.git("add", "-A")
    assert (names.errors(), names.ends(5, 6)) == ([], own(_5="old", _6="other"))
    names.commit("the move taken back")
    names.lands("squash", own(_5="old", _6="other"))


# -- every other act -----------------------------------------------------------------------------------------------------

def retired(world, kept: bool, **options) -> Names:
    """DEC-5 retired on `main`, its file kept or deleted."""
    names = Names(world, **options)
    names.retired_on_main(5, recorded=True)
    if not kept:
        landed(names, lambda: names.holds({"old": None}))
    return names


OWNERS = {"left": lambda world, **options: left(world, **options),
          "retired, its file kept": lambda world, **options: retired(world, True, **options),
          "retired, its file gone": lambda world, **options: retired(world, False, **options)}


@pytest.mark.parametrize("owner", OWNERS)
def test_no_relink_takes_the_name_of_another(world, owner):
    # refs: AC-draft-90a03e-1, AC-28
    names = OWNERS[owner](world)
    names.holds({"old": document(6) + "\nEdited.\n"})
    names.git("rm", "-q", at("other"))
    refusal = names.refusal(lambda: names.service.relink("DEC-6", at("old")))
    assert refusal["code"] == "E-RELINK-TARGET", refusal
    assert names.moves() == []


@pytest.mark.parametrize("owner", ["left", "retired, its file gone"])
def test_no_mint_writes_at_the_name_of_another(world, owner):
    # refs: AC-draft-90a03e-1, AC-685
    """DEC-5 was at `N7.md`, which states no number. A later template, `N{n}.md`, gives that name to DEC-7. Where the name
    states a number that landed, `E-ALLOC-LANDED` may refuse it first (ADR-2.2)."""
    names = Names(world, texts={"N7": document(5), "other": document(6)})
    if owner == "left":
        landed(names, lambda: names.renamed([("N7", "cache")]), recorded=True)
    else:
        names.retired_on_main(5, recorded=True)
    if owner == "retired, its file gone":
        landed(names, lambda: names.holds({"N7": None}))

    def templated() -> None:
        path = names.repo / ".tessera/registries.toml"
        write_lf(path, path.read_text("utf-8").replace('path = "docs/adr"\n', 'path = "docs/adr"\nfile_name = "N{n}.md"\n'))
    landed(names, templated)
    if (names.repo / at("N7")).exists():
        names.git("rm", "-q", at("N7"))
        names.commit("the file taken away")
    head = names.git("rev-parse", "refs/tessera/alloc/adr")
    for plan in (["--plan"], []):
        minted = world.tessr(names.repo, "mint", "adr", "Arrivals", "--json", *plan)
        assert minted.code == 1 and minted.error()["code"] in ("E-MINT-EXISTS", "E-ALLOC-LANDED"), minted.out + minted.err
    assert names.git("rev-parse", "refs/tessera/alloc/adr") == head, "a number was given"
    assert not (names.repo / at("N7")).exists()


@pytest.mark.parametrize("owner", ["left", "retired, its file gone"])
def test_the_hook_and_the_adoption_of_the_folder_withhold_a_page_at_the_name_of_another(world, tmp_path, owner):
    # refs: AC-draft-90a03e-1
    names = OWNERS[owner](world, registries=REGISTRIES + ADOPTING)
    names.holds({"old": PAGE, "beside": new_text("Departures")})
    plan = world.tessr(names.repo, "adopt", "docs/adr", "--plan", "--json").json()
    assert [item["path"] for item in plan["withheld"]] == [at("old")], plan
    names.holds({"beside": None})
    said = "\n".join(hooked(world, names, tmp_path))
    assert at("old") in said and name_line("old") in said, said


def test_in_a_temporary_registry_the_name_of_another_is_refused_too(world):
    # refs: AC-draft-90a03e-1
    names = left(world, registries=REGISTRIES.replace('title = "Decisions"\n', 'title = "Decisions"\nlifetime = "temporary"\n'))
    names.holds({"old": PAGE})
    refused(names, "old")


@pytest.mark.parametrize("plan", [True, False], ids=["plan", "apply"])
def test_a_registry_move_gives_no_name_that_another_entry_has_had(world, plan):
    # refs: AC-draft-90a03e-1
    """DEC-5 had `6.md` for a time, which the new template gives to DEC-6."""
    names = Names(world)
    landed(names, lambda: names.renamed([("old", "6")]), recorded=True)
    landed(names, lambda: names.renamed([("6", "cache")]), recorded=True)
    ran = world.tessr(names.repo, "registry", "move", "adr", "--template", "{n}.md", *(["--plan"] if plan else []))
    assert ran.code == 1, ran.out
    assert at("6") in ran.err and "DEC-5" in ran.err, ran.err
    assert (names.repo / at("other")).exists() and not (names.repo / at("6")).exists()


def test_a_name_left_before_the_storage_moved_is_taken_below_the_new_path_too(world):
    # refs: AC-draft-90a03e-1, AC-684
    names = left(world)
    path = names.repo / ".tessera/registries.toml"

    def act() -> None:
        names.git("mv", "docs/adr", "docs/decisions")
        write_lf(path, path.read_text("utf-8").replace('"docs/adr"', '"docs/decisions"'))
    landed(names, act, recorded=True)
    write_lf(names.repo / "docs/decisions/old.md", PAGE)
    names.git("add", "-A")
    [error] = names.errors()
    assert (error["code"], error["location"]) == (UNREGISTERED, "docs/decisions/old.md")
    assert error["message"].endswith("; DEC-5 has had this name")


def test_a_page_at_a_name_left_that_landed_with_no_check_is_refused_on_main_and_not_told(world):
    # refs: AC-draft-90a03e-1, AC-683
    names = left(world)
    landed(names, lambda: names.holds({"old": PAGE}))
    assert findings(names, "default") == {(UNREGISTERED, at("old")): name_line("old")}
    assert names.answer("default").get("unregistered", []) == []
    names.git("checkout", "-q", "main")
    names.service.sync()
    assert findings(names, "default") == {(UNREGISTERED, at("old")): name_line("old")}


def test_a_copy_under_the_title_of_an_edited_document_is_asked_by_its_title_first(world):
    # refs: AC-draft-90a03e-2
    """`old.md` holds another text under DEC-5's title, so DEC-5 is settled, and the line at the copy frees it first."""
    names = Names(world)
    names.append("old")
    names.holds({"copy": document(5)})
    line = findings(names)[UNREGISTERED, at("copy")]
    assert line.startswith(f"if it is DEC-5, moved: give {at('old')} another title, then: tessr check"), line
    names.retitle("old", "Warm store")
    names.git("add", "-A")
    assert findings(names)[UNREGISTERED, at("copy")].startswith(f"if it is DEC-5: {relink(5, 'copy')}; ")
    assert messages(names)[at("copy")] == asked(5, "old")
    names.run(relink(5, "copy"))
    assert names.ends(5)["DEC-5"][0] == at("copy")
    assert [(code, where) for code, where in findings(names)] == [(UNREGISTERED, at("old"))]
