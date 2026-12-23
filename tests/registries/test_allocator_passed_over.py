"""No grant gives a number that a file of another format in the storage states: each passes over it, names it, and the
number stays free for its file. The base case is defect 10 of the adoption study, `0001-a.md` beside `0002-b.txt`."""

from __future__ import annotations

import re

import pytest

from support.formats import MD, RST, counter, land, landed, peps, registry, rst, second, write
from support.view import ok

ENDINGS = (".md", ".rst", ".adoc", ".asciidoc", ".txt", ".org", ".textile", ".html")


def at_nine(world, file_name: str = MD, **more):
    """`peps` with its counter at 9, by the document its own format states."""
    path = "peps/" + file_name.replace("{n:04}", "0009")
    return landed(world, peps(file_name, **more), {path: rst("Nine")})


def mint(world, clone, *titles: str, key: str = "peps", plan: bool = False):
    first, *others = titles or ("New",)
    also = [word for title in others for word in ("--also", title)]
    return ok(world.tessr(clone, "mint", key, first, *also, *(["--plan"] if plan else [])), "mint")


def granted(result) -> list[int]:
    return [int(number) for number in re.findall(r"^(?:would mint )?[A-Z]+-(\d+)\t", result.out, re.M)]


def passed(result) -> list[str]:
    return [line for line in (result.out + result.err).splitlines() if "passed over" in line]


@pytest.mark.parametrize("own, ending", [(MD, ending) for ending in ENDINGS if ending != ".md"]
                         + [(RST, ending) for ending in ENDINGS if ending != ".rst"])
def test_a_mint_passes_over_the_number_a_file_of_another_format_states(world, own, ending):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world, own)
    write(clone, {f"peps/pep-0010{ending}": "Ten\n"})
    line = f"passed over PEP-10: peps/pep-0010{ending} states it"
    plan = mint(world, clone, plan=True)
    assert (granted(plan), passed(plan)) == ([11], [line]), plan.out
    assert "would mint PEP-11" in plan.out and counter(world, clone, "peps") == 9, plan.out
    done = mint(world, clone)
    assert (granted(done), passed(done)) == ([11], [line]), done.out
    assert counter(world, clone, "peps") == 11
    unknown = world.tessr(clone, "resolve", "PEP-10")
    assert unknown.code == 1 and "whose counter skipped it" in unknown.err, unknown.out + unknown.err


def test_the_mixed_folder_of_a_drafted_template_gives_four(world):
    # refs: AC-draft-198223-8
    """The template is the one `tessr setup declare` drafts for this folder: under the default one, `0001-a.md` is refused
    at 1, `E-ADOPT-NAME-NUMBER`."""
    _, clone = landed(world, registry("notes", "NOTE", "{n:04}-{title}.md", candidates="all"),
                      {"notes/0001-a.md": "# A\n", "notes/0002-b.txt": "B\n", "notes/0003-c.txt": "C\n"})
    assert counter(world, clone, "notes") == 1
    done = mint(world, clone, key="notes")
    assert granted(done) == [4], done.out
    assert passed(done) == ["passed over NOTE-2: notes/0002-b.txt states it",
                            "passed over NOTE-3: notes/0003-c.txt states it"], done.out


def test_the_first_grant_of_an_empty_registry_passes_over_the_files_beside_it(world):
    # refs: AC-draft-198223-8
    _, clone = landed(world, registry("notes", "NOTE", None),
                      {"notes/0001-a.rst": rst("A"), "notes/0002-b.rst": rst("B")})
    assert granted(mint(world, clone, key="notes")) == [3]


def test_a_batch_passes_over_each_number_between_its_grants(world):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world)
    write(clone, {"peps/pep-0010.txt": "Ten\n", "peps/pep-0012.rst": rst("Twelve")})
    plan, done = mint(world, clone, "One", "Two", plan=True), mint(world, clone, "One", "Two")
    assert granted(plan) == granted(done) == [11, 13], plan.out + done.out
    assert (clone / "peps/pep-0011.md").exists() and (clone / "peps/pep-0013.md").exists()


def test_a_validated_draft_passes_over_it(world):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world)
    world.git(clone, "checkout", "-q", "-b", "work")
    ok(world.tessr(clone, "draft", "start"), "draft start")
    ident = ok(world.tessr(clone, "mint", "peps", "Drafted", "--json"), "mint").json()["id"]
    write(clone, {"peps/pep-0010.txt": "Ten\n"})
    world.commit_all(clone, "draft")
    world.git(clone, "push", "-q", "origin", "work")
    plan = ok(world.tessr(clone, "draft", "stop", "--plan"), "plan")
    assert f"would grant {ident} -> PEP-11 peps/pep-0011.md" in plan.out, plan.out
    assert "passed over PEP-10: peps/pep-0010.txt states it" in plan.out, plan.out
    digest = re.search(r"--digest (\S+)", plan.out)[1]
    done = ok(world.tessr(clone, "draft", "stop", "--digest", digest), "draft stop")
    assert f"granted {ident} -> PEP-11 peps/pep-0011.md" in done.out, done.out


def test_the_adoption_of_a_file_with_no_number_passes_over_it(world):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world, candidates="all")
    write(clone, {"peps/pep-0010.txt": "Ten\n", "peps/notes.md": "# Notes\n"})
    plan = ok(world.tessr(clone, "adopt", "peps/notes.md", "--plan"), "plan")
    assert "would adopt PEP-11\tpeps/notes.md" in plan.out, plan.out
    done = ok(world.tessr(clone, "adopt", "peps/notes.md"), "adopt")
    assert "adopted PEP-11\tpeps/notes.md" in done.out, done.out
    assert "passed over PEP-10: peps/pep-0010.txt states it" in done.out, done.out


def test_a_file_that_the_fetched_default_branch_alone_holds_is_passed_over(world):
    # refs: AC-draft-198223-8
    remote, clone = at_nine(world)
    other = second(world, remote)
    write(other, {"peps/pep-0010.txt": "Ten\n"})
    land(world, other, "ten, as text")
    world.git(clone, "checkout", "-q", "-b", "work")
    world.git(clone, "fetch", "-q", "origin")
    assert not (clone / "peps/pep-0010.txt").exists()
    done = mint(world, clone)
    assert (granted(done), len(passed(done))) == ([11], 1), done.out


def test_a_mint_that_lost_its_race_passes_over_them_on_the_new_head(world):
    # refs: AC-draft-198223-8
    """`left` wrote the Ledger's last two commits, so its next mint pushes on the head it holds, with no fetch before
    it (ADR-2.2): `right` having minted meanwhile, that push loses and the retry computes on the new head."""
    remote, left = at_nine(world)
    write(left, {f"peps/pep-{n:04}.txt": "Text\n" for n in (10, 12, 14, 16)})
    land(world, left, "four text files")
    right = second(world, remote, "right")
    assert [granted(mint(world, left)) for _ in range(2)] == [[11], [13]]
    assert granted(mint(world, right)) == [15]
    assert granted(mint(world, left)) == [17]


def test_two_clones_that_mint_at_once_share_no_number_and_take_none_a_file_states(world):
    # refs: AC-draft-198223-8
    from concurrent.futures import ThreadPoolExecutor

    remote, left = at_nine(world)
    write(left, {f"peps/pep-{n:04}.txt": "Text\n" for n in (10, 12, 14)})
    land(world, left, "three text files")
    right = second(world, remote, "right")
    with ThreadPoolExecutor(2) as pool:
        done = list(pool.map(lambda clone: [granted(mint(world, clone))[0] for _ in range(3)], (left, right)))
    assert sorted(done[0] + done[1]) == [11, 13, 15, 16, 17, 18], done


@pytest.mark.parametrize("own, ending", [(MD, ".txt"), (RST, ".md")])
def test_the_file_renamed_to_the_registrys_format_is_adopted_at_its_number(world, own, ending):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world, own)
    write(clone, {f"peps/pep-0010{ending}": "Ten\n"})
    assert granted(mint(world, clone)) == [11]
    target = "peps/" + own.replace("{n:04}", "0010")
    (clone / f"peps/pep-0010{ending}").rename(clone / target)
    taken = ok(world.tessr(clone, "adopt", target), "adopt")
    assert f"adopted PEP-10\t{target}" in taken.out, taken.out
    assert granted(mint(world, clone)) == [12]


@pytest.mark.parametrize("excluded", ["storage", "citations.exclude", "citations.history"])
def test_an_excluded_file_is_passed_over_all_the_same(world, excluded):
    # refs: AC-draft-198223-8
    where = excluded.partition(".")[2]
    tables = f'\n[citations]\n{where} = ["peps/*.txt"]\n' if where else ""
    storage = "" if where else 'exclude = ["*.txt"]\n'
    _, clone = at_nine(world, storage=storage, tables=tables)
    write(clone, {"peps/pep-0010.txt": "Ten\n"})
    assert granted(mint(world, clone)) == [11]


def test_a_shape_that_detection_tries_states_a_number_too(world):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world)
    write(clone, {"peps/0010-ten.txt": "Ten\n", "peps/PEP-11.rst": rst("Eleven")})
    assert granted(mint(world, clone)) == [12]


def test_a_year_alone_is_passed_over(world):
    # refs: AC-draft-198223-8
    _, clone = landed(world, peps(MD, start=2024), {"peps/2024-notes.txt": "Notes\n"})
    assert granted(mint(world, clone)) == [2025]


@pytest.mark.parametrize("path", ["peps/pep-0009.html", "peps/pep-0004.txt", "peps/0010-a.png", "peps/eip-10.txt",
                                  "peps/readme.txt", "elsewhere/pep-0010.txt"])
def test_a_file_that_states_no_number_to_come_changes_no_grant_and_prints_no_line(world, path):
    # refs: AC-draft-198223-8
    _, clone = at_nine(world)
    write(clone, {path: "Text\n"})
    done = mint(world, clone)
    assert (granted(done), passed(done)) == ([10], []), done.out


def test_a_name_that_a_date_leads_states_no_number(world):
    # refs: AC-draft-198223-8
    """The counter stands where a year read as a number would bar the grant."""
    _, clone = landed(world, peps(MD, start=2024), {"peps/2024-05-01-a.txt": "Text\n"})
    done = mint(world, clone)
    assert (granted(done), passed(done)) == ([2024], []), done.out
