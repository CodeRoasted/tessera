"""An Entry that moves between the folders of its Registry, and a file that moves into another Registry's names. Red
until the mark `**/` is built (rule T5), and until two registries may share a folder (rule S3)."""

from __future__ import annotations

import re

from support.folders import (FIRST, HEAD, first_fixture, keps, located, nexts, ok, project, registry, shown, text)

TWO, MOVED = "keps/sig-a/2-two/README.md", "keps/sig-b/2-two/README.md"


def test_an_exact_move_to_another_folder_keeps_the_number_and_the_ledger_follows(world):
    # refs: AC-draft-7a1c9d-7
    made = first_fixture(world)
    made.git("mv", "keps/sig-a/2-two", "keps/sig-b/2-two")
    made.git("commit", "-q", "--no-verify", "-m", "move it")
    ok(made.tessr("check"))
    assert ok(made.tessr("brief", "KEP-2", "--json")).json()["node"]["path"] == MOVED
    made.push()
    ok(made.tessr("sync"))
    assert made.rows()[2] == ("active", "sig-b/2-two/README.md")


def test_a_whole_folder_renamed_moves_every_entry_below_it(world):
    # refs: AC-draft-7a1c9d-7
    made = first_fixture(world)
    for before, after in (("keps/sig-a", "keps/sig-c"), ("keps/sig-b", "keps/sig-d")):
        made.git("mv", before, after)
    made.land()
    ok(made.tessr("check"))
    ok(made.tessr("sync"))
    assert {number: locator for number, (_, locator) in made.rows().items() if number < 10} == {
        2: "sig-c/2-two/README.md", 3: "sig-d/addons/3-three/README.md", 5: "sig-d/5-five/README.md"}


def test_a_move_with_an_edit_is_refused_and_the_printed_relink_clears_it(world):
    # refs: AC-draft-7a1c9d-7
    made = first_fixture(world)
    made.git("mv", "keps/sig-a/2-two", "keps/sig-b/2-two")
    made.write({MOVED: FIRST[TWO] + "\nEdited on the way.\n"})
    made.commit("move and edit")
    judged = made.tessr("check")
    assert judged.code == 1 and ("E-ENTRY-UNREGISTERED", MOVED) in located(judged), shown(judged)
    relink = f"tessr relink KEP-2 {MOVED}"
    assert relink in nexts(judged), shown(judged)
    ok(made.paste(relink))
    ok(made.tessr("check"))
    assert made.path_of("KEP-2") == MOVED


def test_a_copy_in_another_folder_is_a_second_file_and_the_entry_stays(world):
    # refs: AC-draft-7a1c9d-7
    made = first_fixture(world)
    made.write({MOVED: FIRST[TWO]})
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and located(judged) == [("E-ENTRY-UNREGISTERED", MOVED)], shown(judged)
    assert made.path_of("KEP-2") == TWO


def test_an_entry_that_is_one_file_takes_no_neighbour_with_it(world):
    # refs: AC-draft-7a1c9d-7
    """`keps/sig-a` is the folder of `7.md`, not its own directory. The commit relocates the Registry (another text of
    the same template), moves `7.md` alone and adds a picture in `sig-b`, which the unchanged pattern matched there all
    along; read as moved with `7.md`, the picture would come from `sig-a`, where nothing matched it, and the commit
    would be refused `E-CHECK-RELOCATE`."""
    listed = '\n[citations]\nexclude = ["keps/sig-b/*.png"]\n'
    made = project(world, keps("**/{n}.md") + listed, {"keps/sig-a/7.md": text("Seven"), "keps/sig-b/8.md": text("Eight"),
                                                      "keps/sig-a/pic.png": "a picture\n"})
    made.init()
    made.git("switch", "-q", "-c", "move")
    made.git("mv", "keps/sig-a/7.md", "keps/sig-b/7.md")
    made.write({"keps/sig-b/new.png": "another picture\n"})
    made.configure(keps("**/{n:01}.md") + listed)
    made.git("add", "-A")
    judged = ok(made.tessr("check", "--tree", "staged", "--json"))
    assert judged.json()["configuration"].get("relocates") == ["keps"], judged.json()["configuration"]
    assert made.path_of("KEP-7") == "keps/sig-b/7.md"


def test_a_file_renamed_into_another_registrys_names_leaves_its_entry_unbound(world):
    # refs: AC-draft-7a1c9d-7
    made = project(world, HEAD + registry("rules", "SA", "documentation", "SA{n:04}.md")
                   + registry("alternative", "SX", "documentation", "SX{n:04}.md"),
                   {"documentation/SA1000.md": text("A rule"), "documentation/SX1101.md": text("Another rule")})
    made.init()
    made.git("mv", "documentation/SA1000.md", "documentation/SX1000.md")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and sorted(located(judged)) == [
        ("E-ENTRY-UNBOUND", "documentation/SA1000.md"), ("E-ENTRY-UNREGISTERED", "documentation/SX1000.md")], \
        shown(judged)
    reported = [line for line in judged.err.splitlines()
                if re.match(r"tessr: error\[E-ENTRY-UNREGISTERED\]", line)]
    assert "registry alternative" in reported[0] and "registry rules" not in reported[0], reported
