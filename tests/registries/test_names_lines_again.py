"""Relink lines met a second time (AC-28, ADR-5.2): one the Ledger has recorded since and moved on from, one that brings
its Entry back, and two that disagree. Each notice is read beside the binding it speaks of."""

from __future__ import annotations

import pytest

from support.check import shim
from support.exchanged import (ACTS, MOVES, REGISTRIES, Names, at, exchanged,
                               line_of, new_text, own, relink)
from support.filenames import A_NEW_NAME, name_line
from support.world import local_repo_with, run_bounded, write_lf
from tessr.engine.service import Service


def old(line: int, was: str, now: str) -> str:
    return (f"tessr: notice[moves]: {MOVES}:{line} puts DEC-5 at {at(was)}, where the Ledger had it before; DEC-5 is at "
            f"{at(now)} now, so the line counts for nothing, and tessr sync deletes it")


def moved(names: Names, name: str, to: str) -> None:
    """DEC-5's document taken from `name` to `to` by a line, landed and recorded."""
    names.renamed([(name, to)])
    names.run(relink(5, to))
    names.commit(f"DEC-5 at {to}")
    names.lands("squash", own(_5=to, _6="other"))
    names.git("checkout", "-q", "-B", "work", "main")


def twice_moved(world, **options) -> Names:
    """DEC-5 recorded at `third.md`, then at `fourth.md`, where it stands."""
    names = Names(world, **options)
    moved(names, "old", "third")
    moved(names, "third", "fourth")
    return names


def notices(names: Names) -> list[str]:
    return names.told("moves")


# -- a line the Ledger moved on from ---------------------------------------------------------------------------------

def test_a_recorded_line_typed_by_hand_binds_nothing_and_sync_deletes_it(world):
    # refs: AC-28, ADR-5.2
    names = twice_moved(world)
    names.typed((5, "third"))
    assert (names.errors(), names.ends(5)) == ([], own(_5="fourth"))
    assert notices(names) == [old(1, "third", "fourth")]
    assert names.answer()["old_lines"] == [{"line": 1, "id": "DEC-5", "path": at("third"), "at": at("fourth")}]
    names.commit("a line of long ago")
    names.land("squash")
    names.git("checkout", "-q", "main")
    synced = world.tessr(names.repo, "sync")
    assert f"deleted relink line DEC-5 {at('third')} (recorded)" in synced.out.splitlines(), synced.out + synced.err
    assert (names.moves(), names.ends(5)) == ([], own(_5="fourth"))
    names.git("add", "-A")
    assert "old_lines" not in names.answer() and notices(names) == []


def test_a_branch_forked_before_the_sync_merges_its_line_back_and_it_counts_for_nothing(world):
    # refs: AC-28, ADR-5.2
    """`sync` deleted the file with its last line, and git asks: the branch keeps it, for the line it wrote itself."""
    names = Names(world)
    names.renamed([("old", "third")])
    names.run(relink(5, "third"))
    names.commit("DEC-5 at third")
    names.land("squash")
    names.git("checkout", "-q", "-b", "behind", "main")
    names.renamed([("other", "aside")])
    names.run(relink(6, "aside"))
    names.commit("DEC-6 aside")
    names.git("checkout", "-q", "main")
    names.recorded()
    moved(names, "third", "fourth")
    names.git("checkout", "-q", "behind")
    world.git(names.repo, "merge", "-q", "--no-edit", "main", check=False)
    names.commit("main merged, this branch's moves file kept")
    lines = names.moves()
    assert line_of(5, "third") in lines and line_of(6, "aside") in lines, "the premise: the old line came back"
    ends = own(_5="fourth", _6="aside")
    assert (names.errors("HEAD"), names.ends(5, 6)) == ([], ends)
    assert notices(names) == [old(lines.index(line_of(5, "third")) + 1, "third", "fourth")]
    names.git("checkout", "-q", "-B", "work")
    names.lands("squash", ends)


def test_an_old_line_is_no_conflict_with_the_relink_that_follows_it(world):
    # refs: AC-28, ADR-5.2
    names = twice_moved(world)
    names.typed((5, "third"))
    names.renamed([("fourth", "fifth")])
    names.run(relink(5, "fifth"))
    ends = own(_5="fifth", _6="other")
    assert (names.errors(), names.ends(5, 6)) == ([], ends)
    names.commit("moved on")
    names.lands("squash", ends)


def test_an_entry_with_an_old_line_retires(world):
    # refs: AC-28, ADR-5.2
    names = twice_moved(world)
    names.typed((5, "third"))
    names.commit("a line of long ago")
    retired = world.tessr(names.repo, "retire", "DEC-5", "--force")
    assert retired.code == 0, retired.err
    names.typed((6, "third"))
    names.git("mv", at("other"), at("third"))
    refusal = names.refusal(lambda: names.service.retire("DEC-6", "", force=True))
    assert refusal["code"] == "E-RETIRE-STATE", "the control: a line that counts refuses it"


def test_the_hook_that_passes_prints_the_notice_of_an_old_line(world, tmp_path):
    # refs: AC-28, ADR-5.2
    names = twice_moved(world)
    names.typed((5, "third"))
    said = committed(world, names, tmp_path)
    assert old(1, "third", "fourth") in said.splitlines(), said


def committed(world, names: Names, tmp_path) -> str:
    """What a commit that the hook lets pass prints."""
    assert world.tessr(names.repo, "setup", "hooks").code == 0
    commit = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=names.repo, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    assert commit.returncode == 0, commit.stdout + commit.stderr
    return commit.stdout + commit.stderr


# -- the same relink again -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("written", ["by-relink", "by-hand"])
def test_a_document_that_goes_back_edited_is_bound_by_the_bytes_of_its_first_line(world, written):
    # refs: AC-28, ADR-5.2
    names = twice_moved(world)
    names.renamed([("fourth", "third")])
    names.append("third")
    names.git("add", "-A")
    if written == "by-relink":
        names.run(relink(5, "third"))
    else:
        names.typed((5, "third"))
    ends = own(_5="third", _6="other")
    assert (names.moves(), names.errors(), names.ends(5, 6)) == ([line_of(5, "third")], [], ends)
    assert notices(names) == []
    names.commit("back, edited")
    names.lands("squash", ends)


def test_two_lines_of_one_entry_conflict_where_its_document_stands_at_the_older_one(world):
    # refs: AC-28, ADR-5.2
    names = twice_moved(world)
    names.renamed([("fourth", "third")])
    names.typed((5, "third"), (5, "fifth"))
    assert {error["code"] for error in names.errors()} == {"E-MOVES-CONFLICT"}
    assert sorted(error["location"].split(":")[1] for error in names.errors()) == ["1", "2"]
    names.untyped(5)
    names.typed((5, "third"))
    assert (names.errors(), names.ends(5)) == ([], own(_5="third"))


UNTITLED = {"old": "The cold store keeps it.\n", "other": "A night shift is two people.\n"}


def test_an_untitled_document_back_and_edited_beside_another_file_takes_a_new_name(world):
    # refs: AC-28, ADR-5.2
    """The line would be read as an old one: nothing tells whose the file at the recorded path is."""
    names = Names(world, texts=UNTITLED)
    here = {}
    for name, to in (("old", "third"), ("third", "fourth")):
        names.renamed([(name, to)])
        names.run(relink(5, to))
        names.commit(f"DEC-5 at {to}")
        names.land("squash")
        names.recorded()
        names.git("checkout", "-q", "-B", "work", "main")
        here = names.ends(5)
    assert here["DEC-5"][0] == at("fourth"), "the premise: recorded there"
    names.renamed([("fourth", "third")])
    names.append("third")
    names.holds({"fourth": "Written today, with no title.\n"})
    before = names.moves()
    refusal = names.refusal(lambda: names.service.relink("DEC-5", at("third")))
    assert (refusal["code"], refusal["next"]) == (
        "E-RELINK-TARGET", f"rename {at('third')} to {A_NEW_NAME}, then: tessr relink DEC-5 {A_NEW_NAME}")
    assert names.moves() == before
    names.run(f"git mv {at('third')} {at('fifth')}")
    names.run(relink(5, "fifth"))
    assert names.ends(5)["DEC-5"][0] == at("fifth")


ROW = REGISTRIES.replace('kind = "directory"\npath = "docs/adr"\n',
                         'kind = "file"\npath = "docs/adr.md"\n\n[registries.adr.rows]\non = "heading"\nlevel = 2\n')


def test_a_row_that_goes_back_to_its_first_key_is_bound_by_the_same_line(world):
    # refs: AC-28, ADR-5.2
    def page(title: str, more: str = "") -> str:
        return f"# Decisions\n\n## {title}\n\nThe text of it.{more}\n\n## Beta\n\nThe text of Beta.\n"

    repo = local_repo_with(world, {"docs/adr.md": page("Alpha")}, ROW, adopt=("docs/adr.md",))
    for title, key, more in (("Gamma", "gamma", ""), ("Delta", "delta", ""), ("Gamma", "gamma", " One word more.")):
        write_lf(repo / "docs/adr.md", page(title, more))
        relinked = world.tessr(repo, "relink", "DEC-5", f"docs/adr.md#{key}")
        assert relinked.code == 0, relinked.err
        world.git(repo, "add", "-A")
        answer = service(repo).check("staged", False, None)
        assert answer["errors"] == [] and not {"old_lines", "lines_again"} & set(answer), title
        world.commit_all(repo, title)
        assert world.tessr(repo, "sync").code == 0
        held = (repo / MOVES).read_text("utf-8") if (repo / MOVES).exists() else ""
        assert "relink" not in held, f"{title}, recorded"
        world.commit_all(repo, "what sync wrote")
        assert service(repo).resolve("DEC-5", "HEAD")["path"] == "docs/adr.md"
        assert service(repo).check("HEAD", False, None)["errors"] == []


def service(repo) -> Service:
    built = Service(repo)
    built.begin_operation()
    return built


def test_a_line_to_a_former_name_counts_for_nothing_while_the_document_stands_at_the_recorded_one_too(world):
    # refs: AC-28, ADR-5.2
    """The document at both names: the copy at the former one needs a name of its own."""
    names = Names(world)
    names.on_main(lambda: [names.renamed([("old", "fresh")]), names.run(relink(5, "fresh"))])
    names.recorded()
    names.holds({"old": names.text("fresh")})
    names.typed((5, "old"))
    answer = names.answer()
    assert [(error["location"], error["next"]) for error in answer["errors"]] == [(at("old"), name_line("old"))]
    assert "DEC-5" in str(answer["old_lines"]), answer
    assert names.ends(5) == own(_5="fresh")


# -- typed by hand ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("act", list(ACTS))
def test_a_line_typed_for_another_entrys_document_leaves_the_tree_refused(world, act):
    # refs: AC-28, AC-30
    """Each number of the act typed to a file that holds another one's document."""
    names = exchanged(world, act)
    wrong = {number: at(to) for number, to in {5: {"shift": "third"}.get(act, "old"), 6: "other"}.items()}
    for number, path in wrong.items():
        names.typed((number, path))
        assert names.errors() != []
        assert names.wrong_offers() == []
        names.untyped(number)


def test_a_new_page_at_the_name_of_an_old_line_is_asked_for_and_never_taken(world):
    # refs: AC-28, AC-30
    names = twice_moved(world)
    names.typed((5, "third"))
    names.holds({"third": new_text("Arrivals")})
    assert names.ends(5) == own(_5="fourth")
    assert names.lines() == {("E-ENTRY-UNREGISTERED", at("third")): name_line("third")}
