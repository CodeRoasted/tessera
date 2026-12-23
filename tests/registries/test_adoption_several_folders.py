"""One Registry over several folders: what an adoption takes, a number two folders state, a folder that appears later,
and the folder that every proposed path keeps. Red until the mark `**/` is built: `tessr init` refuses the
configuration, rule T5."""

from __future__ import annotations

import re

import pytest

from support.folders import (FIRST, HEAD, OLD, first_fixture, keps, located, nexts, ok, project, registry, second_clone,
                             shown, text, unplanned)
from support.world import write_lf

TWO, OTHER = "keps/sig-a/2-two/README.md", "keps/sig-b/2-other/README.md"
THREE_MORE = {"keps/sig-a/3-three/README.md": text("Three"), "keps/sig-b/5-five/README.md": text("Five"),
              "keps/sig-b/6-six/README.md": text("Six")}
ONE_7, TWO_7 = "keps/sig-a/7-one/README.md", "keps/sig-b/7-two/README.md"


def excluded(plan: str) -> set[str]:
    """The lines of the `exclude` a printed diff writes."""
    written = re.search(r"^\+exclude = \[(.*)\]$", plan, re.M)
    assert written, f"the plan writes no exclude:\n{plan}"
    return set(re.findall(r'"([^"]+)"', written[1]))


def test_an_adoption_takes_every_folder_and_the_next_number_stands_above_them_all(world):
    # refs: AC-draft-7a1c9d-3
    made = project(world, keps(exclude=(OLD,)), FIRST, deleted={"keps/sig-a/20200309-old/README.md": text("Old")})
    before = {path: data for path, data in made.files().items() if path.endswith(".md")}
    made.init()
    assert {number: locator for number, (_, locator) in made.rows().items()} == {
        2: "sig-a/2-two/README.md", 3: "sig-b/addons/3-three/README.md", 5: "sig-b/5-five/README.md"}
    assert {path: made.files().get(path) for path in before} == before, "the adoption changed a document"
    ok(made.tessr("check"))
    cites = ok(made.tessr("brief", "KEP-2", "--json")).json()["cites"]
    assert [(cited["address"], cited["state"], cited["path"]) for cited in cites] == [
        ("KEP-3", "bound", "keps/sig-b/addons/3-three/README.md"), ("KEP-5", "bound", "keps/sig-b/5-five/README.md")]
    planned = ok(made.tessr("mint", "keps", "Six", "--in", "keps/sig-a", "--plan"))
    assert "would mint KEP-6\tkeps/sig-a/6-six/README.md" in planned.out.splitlines(), shown(planned)


def test_a_number_deleted_in_any_folder_stays_taken(world):
    # refs: AC-draft-7a1c9d-3
    made = first_fixture(world, exclude=())
    planned = ok(made.tessr("mint", "keps", "Six", "--in", "keps/sig-a", "--plan"))
    assert "would mint KEP-20200310\tkeps/sig-a/20200310-six/README.md" in planned.out.splitlines(), shown(planned)


def test_a_first_mint_beside_unregistered_files_of_the_folders_names_their_adoption(world):
    # refs: AC-draft-7a1c9d-3
    made = project(world, HEAD + registry("dec", "DEC", "docs/dec", "**/{PREFIX}-{n}.md"), {"README.md": text("Read")})
    made.init()
    made.land({"docs/dec/a/DEC-4.md": text("Fourth"), "docs/dec/a/DEC-7.md": text("Seventh")})
    before = made.refs()
    refused = made.tessr("mint", "dec", "New", "--in", "docs/dec/b", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MINT-NUMBERING"), shown(refused)
    assert refused.error()["next"] == "tessr adopt docs/dec", refused.error()
    assert made.refs() == before, "a refused mint moved a ref"
    ok(made.paste(refused.error()["next"]))
    assert {number: locator for number, (_, locator) in made.rows("dec").items()} == {4: "a/DEC-4.md", 7: "a/DEC-7.md"}
    minted = ok(made.tessr("mint", "dec", "New", "--in", "docs/dec/b"))
    assert "DEC-8\tdocs/dec/b/DEC-8.md" in minted.out.splitlines(), shown(minted)


def test_at_adoption_a_number_two_folders_state_goes_to_neither_until_one_is_chosen(world):
    # refs: AC-draft-7a1c9d-4
    made = project(world, keps(), {TWO: text("Two"), OTHER: text("Other"), **THREE_MORE})
    planned = ok(made.tessr("setup", "detect", "keps", "--plan"))
    assert excluded(planned.out) == {"sig-a/2-two/README.md", "sig-b/2-other/README.md"}, shown(planned)
    lines = [line.strip() for line in planned.out.splitlines() if line.strip().startswith("duplicate: ")]
    assert lines == [f"duplicate: KEP-2 is stated by 2 files, none numbered: {TWO}, {OTHER}"], shown(planned)
    ok(made.tessr("setup", "detect", "keps"))
    made.land()
    made.init()
    assert sorted(made.rows()) == [3, 5, 6], "neither of the two is adopted, and no Entry holds 2"
    made.configure(keps(exclude=("sig-a/2-two/README.md",)))
    made.land()
    ok(made.tessr("adopt", OTHER))
    assert made.rows()[2] == ("active", "sig-b/2-other/README.md")
    ok(made.tessr("check"))


def test_a_second_file_written_by_hand_in_another_folder_is_refused_and_nothing_is_granted(world):
    # refs: AC-draft-7a1c9d-4
    made = first_fixture(world)
    again = "keps/sig-b/2-again/README.md"
    made.write({again: text("Again")})
    made.git("add", "-A")
    before = made.refs()
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and located(judged) == [("E-ENTRY-UNREGISTERED", again)], shown(judged)
    refused = made.tessr("adopt", again, "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (1, "E-ADOPT-NUMBER-TAKEN", again), \
        shown(refused)
    assert "sig-a/2-two/README.md" in refused.error()["found"], refused.error()
    assert made.refs() == before, "a refused adoption moved a ref"


@pytest.mark.parametrize("order", [("one", "two"), ("two", "one")], ids="-then-".join)
def test_two_branches_that_write_one_number_merge_and_the_second_file_is_refused(world, order):
    # refs: AC-draft-7a1c9d-4
    made = first_fixture(world)
    made.git("switch", "-q", "-c", "one")
    made.write({ONE_7: text("One document")})
    ok(made.tessr("adopt", ONE_7))
    made.commit("branch one adopts")
    made.git("switch", "-q", "-c", "two", "main")
    made.write({TWO_7: text("Two is another document")})
    made.commit("branch two writes past the hook")
    made.git("switch", "-q", "-c", "merged", "main")
    for branch in order:
        made.git("merge", "-q", "--no-ff", "--no-verify", "-m", f"merge {branch}", branch)
    judged = made.tessr("check")
    assert judged.code == 1 and located(judged) == [("E-ENTRY-UNREGISTERED", TWO_7)], shown(judged)
    assert ok(made.tessr("brief", "KEP-7", "--json")).json()["node"]["path"] == ONE_7


def test_a_folder_that_appears_later_is_read_with_no_change_of_configuration(world):
    # refs: AC-draft-7a1c9d-10
    made = first_fixture(world)
    eight = "keps/sig-new/wg/8-eight/README.md"
    made.write({eight: text("Eight")})
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and located(judged) == [("E-ENTRY-UNREGISTERED", eight)], shown(judged)
    assert nexts(judged) == [f"tessr adopt {eight} --plan"], shown(judged)
    adopted = ok(made.paste(unplanned(nexts(judged)[0])))
    assert f"KEP-8\t{eight}" in adopted.out, shown(adopted)
    ok(made.hooked_commit("eight"))
    minted = ok(made.tessr("mint", "keps", "Nine", "--in", "keps/sig-new/wg"))
    assert "KEP-9\tkeps/sig-new/wg/9-nine/README.md" in minted.out.splitlines(), shown(minted)
    assert made.git("diff", "--name-only", "origin/main", "--", ".tessera") == ""


def test_the_rename_of_a_name_that_states_the_prefix_keeps_the_folder(world):
    # refs: AC-draft-7a1c9d-14
    made = project(world, keps("**/{n}-{title}.md"), {"keps/sig-a/2-two.md": text("Two")})
    made.init()
    made.write({"keps/sig-a/kep-9-x.md": text("Nine")})
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and located(judged) == [("E-FORM-NAME", "keps/sig-a/kep-9-x.md")], shown(judged)
    command = re.search(r"(git mv .+? && tessr adopt \S+) --plan", nexts(judged)[0])
    assert command and "keps/9-x.md" not in nexts(judged)[0], f"the folder is lost: {nexts(judged)}"
    ok(made.paste(command[1]))
    assert made.rows()[9] == ("active", "sig-a/9-x.md")


def test_the_rename_of_an_unnumbered_adoption_keeps_the_folder(world):
    # refs: AC-draft-7a1c9d-14
    made = project(world, keps("**/{n}-{title}.md", candidates="all"), {"keps/sig-a/2-two.md": text("Two")})
    made.init()
    made.write({"keps/sig-a/kep-3-b.md": text("Three")})
    refused = made.tessr("adopt", "keps/sig-a/kep-3-b.md", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-ADOPT-NAME-NUMBER"), shown(refused)
    command = re.search(r"(mv \S+ \S+ && tessr adopt \S+) --plan", refused.error()["next"])
    assert command, refused.error()["next"]
    ok(made.paste(command[1]))
    assert made.rows()[3] == ("active", "sig-a/3-b.md")


def test_the_rename_lines_of_detect_keep_the_folder(world):
    # refs: AC-draft-7a1c9d-14
    made = project(world, keps("**/{n}-{title}.md"), {
        "keps/sig-a/2-two.md": text("Two"), "keps/sig-a/3-three.md": text("Three"), "keps/sig-a/0008-y.md": text("Y")})
    planned = ok(made.tessr("setup", "detect", "keps", "--plan"))
    renames = [line.strip().removeprefix("rename: ") for line in planned.out.splitlines()
               if line.strip().startswith("rename: ")]
    assert len(renames) == 1, shown(planned)
    ok(made.paste(renames[0]))
    assert (made.clone / "keps/sig-a/8-y.md").is_file(), f"{renames[0]} left {sorted(made.files())}"


def test_a_file_from_outside_is_asked_for_its_folder_and_a_page_of_an_entry_gets_no_notice(world):
    # refs: AC-draft-7a1c9d-14
    made = first_fixture(world)
    made.write({"docs/kep-9-x.md": text("Nine"), "keps/sig-a/2-two/01-notes.md": text("Notes")})
    refused = made.tessr("adopt", "docs/kep-9-x.md", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-ADOPT-OUTSIDE"), shown(refused)
    told = refused.error()["next"]
    assert "<folder>" in told and not re.match(r"(?:tessr|git|mv|mkdir) ", told), told
    made.git("add", "-A")
    judged = ok(made.tessr("check", "--tree", "staged"))
    assert "01-notes.md" not in judged.out + judged.err, shown(judged)
    assert "01-notes.md" not in ok(made.tessr("status")).out


def test_the_clone_that_adopts_and_the_clone_that_reads_agree_on_every_folder(world):
    # refs: AC-draft-7a1c9d-3
    """The Ledger holds the folder: a second clone binds each number where the first adopted it, and changes nothing."""
    made = first_fixture(world)
    other = second_clone(made, "two")
    ok(other.tessr("check"))
    assert other.path_of("KEP-3") == "keps/sig-b/addons/3-three/README.md"
    before = made.refs()
    write_lf(other.clone / "notes.md", "# Notes\n\nKEP-5 decides it.\n")
    ok(other.tessr("check"))
    assert made.refs() == before
