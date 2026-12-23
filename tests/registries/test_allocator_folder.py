"""The folder of a mint: `--in` names it, and a mint that cannot say where it writes is refused before any number is
taken. Red until the mark `**/` is built: `tessr init` refuses the configuration, rule T5."""

from __future__ import annotations

import os
import re
import sys
import unicodedata

from support.folders import (FIRST, HEAD, MARKED, OLD, TWO_MORE, Project, first_fixture, ok, project, registry,
                             second_clone, shown, text)
from support.world import SRC, SYMLINKS, write_lf

SEVENTH = "**/7-*/**"
RACE = """#!/bin/sh
# Before the first push of the Ledger of keps, the other clone takes the next number, once.
grep -q ' refs/tessera/alloc/keps ' || exit 0
[ -e "{guard}" ] && exit 0
: > "{guard}"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX GIT_COMMON_DIR
cd "{other}" && PYTHONPATH="{src}" "{python}" -m tessr mint keps Taken --in keps/sig-b > "{log}" 2>&1
exit 0
"""


def refused_whole(made: Project, *argv: str) -> dict:
    """The one error of `tessr mint keps "Pod widget" <argv>`: exit 1, `E-MINT-FOLDER`, no ref of the remote moved, and
    no file of the working tree written or changed."""
    refs, files = made.refs(), made.files()
    refused = made.tessr("mint", "keps", "Pod widget", *argv, "--json")
    error = refused.error()
    assert (refused.code, error["code"]) == (1, "E-MINT-FOLDER"), f"{argv}: {shown(refused)}"
    assert made.refs() == refs, f"{argv}: a refused mint moved a ref"
    assert made.files() == files, f"{argv}: a refused mint wrote a file"
    return error


def test_a_mint_writes_in_the_folder_it_names(world):
    # refs: AC-draft-7a1c9d-5
    made = first_fixture(world, TWO_MORE)
    pod = "keps/sig-a/6-pod-widget/README.md"
    planned = ok(world.tessr(made.clone / "keps", "mint", "keps", "Pod widget", "--in", "sig-a", "--plan"))
    assert f"would mint KEP-6\t{pod}" in planned.out.splitlines(), shown(planned)
    minted = ok(made.tessr("mint", "keps", "Pod widget", "--in", "keps/sig-a"))
    assert f"KEP-6\t{pod}" in minted.out.splitlines(), shown(minted)
    assert "new folder" not in minted.out, shown(minted)
    assert (made.clone / pod).read_text("utf-8").splitlines()[0] == "# KEP-6 — Pod widget"
    assert made.counter() == 6
    below = ok(made.tessr("mint", "keps", "Below", "--in", "keps"))
    assert "KEP-7\tkeps/7-below/README.md" in below.out.splitlines(), shown(below)
    both = ok(made.tessr("mint", "keps", "First", "--also", "Second", "--in", "keps/sig-b/addons"))
    assert [line for line in both.out.splitlines() if line.startswith("KEP-")] == [
        "KEP-8\tkeps/sig-b/addons/8-first/README.md", "KEP-9\tkeps/sig-b/addons/9-second/README.md"], shown(both)


def test_a_folder_the_tree_does_not_hold_is_accepted_and_said(world):
    # refs: AC-draft-7a1c9d-5
    made = first_fixture(world, TWO_MORE)
    minted = ok(made.tessr("mint", "keps", "Pod widget", "--in", "keps/sig-new"))
    assert "new folder: keps/sig-new" in minted.out.splitlines(), shown(minted)
    assert (made.clone / "keps/sig-new/6-pod-widget/README.md").is_file()
    inside = ok(made.tessr("mint", "keps", "Part", "--in", "keps/sig-a/2-two"))
    assert (made.clone / "keps/sig-a/2-two/7-part/README.md").is_file(), shown(inside)


def test_a_mint_with_no_folder_names_the_fullest_ones_and_takes_no_number(world):
    # refs: AC-draft-7a1c9d-5
    spread = {f"keps/wg-{letter}/{number}-more/README.md": text(f"More {number}")
              for number, letter in enumerate("cdef", 10)}
    made = first_fixture(world, {**TWO_MORE, **spread})
    error = refused_whole(made)
    told = f"{error['message']} {error['expected']} {error['found']}"
    folders = re.findall(r"(keps/[^\s,;()]+) \((\d+)\)", told)
    assert len(folders) == 5, f"seven folders hold entries, and at most five are named: {told}"
    assert folders[0] == ("keps/sig-b", "3") and all(count == "1" for _, count in folders[1:]), told
    assert error["next"] == 'name the folder: tessr mint keps "Pod widget" --in <folder>', error


def test_the_folder_of_three_stands_before_the_folder_of_one(world):
    # refs: AC-draft-7a1c9d-5
    error = refused_whole(first_fixture(world, TWO_MORE))
    told = f"{error['message']} {error['expected']} {error['found']}"
    assert 0 <= told.find("keps/sig-b (3)") < told.find("keps/sig-a (1)"), told


def test_a_folder_that_cannot_hold_the_entry_is_refused_before_any_number(world):
    # refs: AC-draft-7a1c9d-5
    accented = unicodedata.normalize("NFC", "keps/sig-é")
    made = first_fixture(world, {**TWO_MORE, f"{accented}/notes.md": text("Notes")})
    for folder in ("docs", "keps/SIG-A", "keps/SIG-A/new", "keps/con", "keps/20200309-x",
                   unicodedata.normalize("NFD", accented), "keps/sig-a/2-two/README.md", ".", "keps/../docs"):
        refused_whole(made, "--in", folder)
    assert "KEP-6\t" in ok(made.tessr("mint", "keps", "Pod widget", "--in", "keps/sig-a")).out, \
        "a refusal took a number"


@SYMLINKS
def test_a_folder_reached_through_a_symbolic_link_is_refused(world):
    # refs: AC-draft-7a1c9d-5
    made = first_fixture(world, TWO_MORE)
    os.symlink("sig-a", made.clone / "keps/link", target_is_directory=True)
    for folder in ("keps/link", "keps/link/new"):
        refused_whole(made, "--in", folder)


def test_exclude_is_tested_again_on_the_number_a_lost_race_leaves(world):
    # refs: AC-draft-7a1c9d-5
    made = first_fixture(world, TWO_MORE, exclude=(OLD, SEVENTH))
    other = second_clone(made, "two")
    ok(other.tessr("status"))
    hook = made.clone / ".git/hooks/pre-push"
    guard, log = world.root / "raced", world.root / "raced.log"
    write_lf(hook, RACE.format(guard=guard, other=other.clone, src=SRC, python=sys.executable, log=log))
    hook.chmod(0o755)
    lost = made.tessr("mint", "keps", "Pod widget", "--in", "keps/sig-a", "--json")
    assert guard.exists(), f"the race did not run: the mint never pushed the Ledger\n{shown(lost)}"
    assert "KEP-6\t" in log.read_text("utf-8"), log.read_text("utf-8")
    assert (lost.code, lost.error()["code"]) == (1, "E-MINT-FOLDER"), shown(lost)
    assert made.counter() == 6, "6 is the other clone's, and 7 is granted to nobody"
    assert not list((made.clone / "keps/sig-a").glob("7-*"))


def test_a_registry_with_one_folder_takes_no_folder(world):
    # refs: AC-draft-7a1c9d-5
    """In one configuration, a Registry with the mark takes `--in` and a Registry without it does not. A Global registry
    is declared, where the refusal is `E-CLI-USAGE` today."""
    names = ('\n[global]\nfiles = ["names.md"]\n\n[global.rows]\non = "table"\ncolumn = "Term"\n')
    made = project(world, HEAD + registry("keps", "KEP", "keps", MARKED)
                   + registry("notes", "NOTE", "notes", "{n}-{title}.md") + names,
                   {**FIRST, "notes/1-one.md": text("One note"), "names.md": "# Names\n\n| Term | Text |\n|---|---|\n"})
    made.init()
    refused = made.tessr("mint", "notes", "Two", "--in", "notes", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-CLI-USAGE"), shown(refused)
    ok(made.tessr("mint", "keps", "Six", "--in", "keps/sig-a"))
