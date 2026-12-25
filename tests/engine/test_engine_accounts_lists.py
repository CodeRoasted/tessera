"""What root's `tessr` does where a folder of the user's clone changed, or is a link to one that root closed (ADR-3.2.2,
"Another account"): it tells no name that the folder holds, gives nothing of root's away, and writes over nothing."""

from __future__ import annotations

import json
import secrets
from pathlib import Path

import pytest

from support.accountgits import Between
from support.accounts import ROOT, Accounts, lines, refused
from support.appending import APPEND
from support.world import write_sitecustomize


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


LISTED = [".git/tessera/scopes", ".git/tessera/objectviews", ".git/objects/pack", ".tessera/kb", "docs/dec"]
ASKED = {"check": ("check",), "status": ("status",), "find": ("find", "dec", "first"), "fetch": ("system", "fetch"),
         "mint": ("mint", "dec", "Next"), "clear": ("setup", "clear", "--plan"), "sync": ("sync",)}


@pytest.mark.parametrize("place", LISTED)
def test_no_name_in_a_folder_that_root_closed_is_told_or_deleted(two, place):
    # refs: AC-draft-6aa761-1
    """The user puts a link to it in the clone, which root trusts. Its names are such as `tessr` looks for there."""
    clone, closed, word = two.clone(two.user), two.root / "closed", secrets.token_hex(8)
    two.trusts(clone, clone.with_name("clone.git"))
    names = [f"{word}.git/", f"{word}.git.failed", f"{word}.git.unread", f"pack-{word}.keep", f"pack-{word}.promisor", f"pack-{word}.pack",
             f"{word}.kb.zip", f"DEC-8-{word}.md", f"DEC-9-{word}.md/", f"{word}/"]
    two.as_root("sh", "-c", 'mkdir -m 0700 "$1" && cd "$1" && shift && for n; do case "$n" in */) mkdir "$n";; *) : > "$n";; esac; done',
                "sh", str(closed), *names)
    at, before = clone / place, two.tree(closed)
    two.ok(two.user, "sh", "-c", 'mkdir -p "$(dirname "$1")" && { [ ! -e "$1" ] || mv "$1" "$1.aside"; } && ln -s "$2" "$1"', "sh",
           str(at), str(closed))
    for name, argv in ASKED.items():
        said = two.tessr(ROOT, clone, *argv)
        assert two.tree(closed) == before, f"{name} changed root's folder: {said}"
        assert word not in (said.out + said.err).decode("utf-8", "replace"), f"{name} tells a name of root's folder: {said}"
    two.kill_engines()
    told = two.run(two.user, "grep", "-rl", word, str(clone))
    assert told.out == b"", f"the user reads a name in {told}"


def test_the_line_that_repairs_a_pack_lists_no_folder_behind_a_link(two):
    # refs: AC-draft-6aa761-1
    """The folder of packs is a link to one that root closed, which holds the clone's own pack, damaged, and another name.
    Such a line names each `.keep` that it finds beside a damaged pack."""
    clone, closed, word = two.clone(two.user), two.root / "closed", secrets.token_hex(8)
    two.trusts(clone, clone.with_name("clone.git"))
    two.ok(two.user, two.git_program, "repack", "-qad", cwd=clone)
    packs = clone / ".git/objects/pack"
    two.ok(two.user, "sh", "-c", 'cd "$1" && chmod u+w *.pack && for p in *.pack; do printf XXXXXXXXXXXXXXXX | dd of="$p" bs=1 seek=40 conv=notrunc '
           '2>/dev/null; done && : > "pack-$2.keep"', "sh", str(packs), word)
    own = two.tessr(two.user, clone, "check")
    assert word in own.err.decode(), f"the premise: the line for the clone's own folder names that file: {own}"
    two.kill_engines()
    two.as_root("sh", "-c", 'cp -R "$1" "$2" && chown -R 0:0 "$2" && chmod 0700 "$2" && rm -rf "$1" && ln -s "$2" "$1" && '
                            'rm -rf "$1/../../tessera"', "sh", str(packs), str(closed))
    for argv in (("check",), ("brief", "DEC-1"), ("mint", "dec", "Next")):
        said = two.tessr(ROOT, clone, *argv)
        assert said.code != 0 and word not in (said.out + said.err).decode("utf-8", "replace"), f"{argv}: {said}"


@pytest.mark.parametrize("after", [" push ", " fetch --quiet "], ids=["the push", "the fetch after it"])
def test_a_file_put_where_root_s_mint_makes_a_new_one_is_not_written_over(two, after):
    # refs: AC-draft-6aa761-1
    """The user writes the document's file once its number is granted, where `tessr` saw none before the push."""
    clone = two.clone(two.user)
    two.trusts(clone, clone.with_name("clone.git"))
    place = clone / "docs/dec/DEC-2.md"
    between = Between(two, f'grep -q " push " "{two.root}/open-between/log" && [ ! -e "{place}" ] && '
                           f'printf "hers\\n" > "{place}" && chown {two.user} "{place}"')
    between.ready(asked=after)
    said = two.tessr(ROOT, clone, "mint", "dec", "Next", env=between.environment())
    assert between.changes(), f"the premise: she writes the file once the number is granted: {said}"
    assert two.as_root("cat", str(place)) == "hers", f"her file is written over: {said}"
    assert said.code != 0 and str(place.relative_to(clone)) in (said.out + said.err).decode(), said


SWAPPED = APPEND + """
import json, os, sys
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "swapped.json")) as file:
    PLAN = json.load(file)
made, busy = [], []

def seen(event, args):
    if busy or event not in ("os.mkdir", "open"):
        return
    name = os.path.basename(os.fsdecode(args[0])) if isinstance(args[0], (str, bytes)) else ""
    if name != os.path.basename(PLAN["at"]):
        return
    if event == "os.mkdir":
        made.append(name)
    elif made and os.path.isdir(PLAN["at"]) and not os.listdir(PLAN["at"]):
        busy.append(True)
        os.rename(PLAN["at"], PLAN["at"] + ".aside")
        os.rename(PLAN["by"], PLAN["at"])
        _append(PLAN["told"], "swapped\\n")

if os.geteuid() == 0 and any("tessr" in word for word in sys.orig_argv):
    sys.addaudithook(seen)
"""


def test_a_folder_of_root_s_put_where_tessr_just_made_one_is_not_given_away(two):
    # refs: AC-draft-6aa761-1
    """`tessr` gives the folder of the Registry that it makes to the clone's owner. Before it opens it, another of root's
    takes its place, with a file in it."""
    clone, told, by = two.clone(two.user), two.open_log("swapped"), two.root / "filled"
    two.trusts(clone, clone.with_name("clone.git"))
    at = clone / "docs/dec"
    two.ok(two.user, "mv", str(at), str(clone / "aside"))
    two.as_root("sh", "-c", 'mkdir -m 0700 "$1" && echo secret > "$1/file"', "sh", str(by))
    folder = Path(two.world.root) / "swaps"
    write_sitecustomize(folder, SWAPPED)
    two.write(ROOT, two.package / "swapped.json", json.dumps({"at": str(at), "by": str(by), "told": str(told)}))
    two.as_root("cp", *map(str, folder.glob("*.py")), str(two.package))
    said = two.tessr(ROOT, clone, "mint", "dec", "Next")
    assert lines(told) == ["swapped"], f"the premise: root's folder took its place: {said}"
    owner = two.as_root("sh", "-c", 'find "$1" -name file -exec stat -c %u "$(dirname "$1")" {} + ; stat -c %u "$1"', "sh", str(at))
    assert owner.split()[-1] == "0", f"root's folder is given to the user: {owner}, {said}"
    assert two.run(two.user, "cat", str(at / "file")).code != 0


STARTED = APPEND + """
import sys
if "tessr.engine.engine" in sys.orig_argv:
    _append({told!r}, "started\\n")
"""


@pytest.mark.parametrize("left", ["index", "engine.log", "."])
def test_no_engine_starts_where_root_left_what_it_could_not_write(two, left):
    # refs: AC-draft-6aa761-1
    """The client says so before it starts one, which could only fail."""
    clone, told = two.clone(two.user), two.open_log("starts")
    folder = Path(two.world.root) / "starts"
    write_sitecustomize(folder, STARTED.replace("{told!r}", repr(str(told))))
    two.as_root("cp", *map(str, folder.glob("*.py")), str(two.package))
    assert two.tessr(two.user, clone, "check").code == 1 and lines(told), "the premise: the user is served, by an engine"
    two.kill_engines()
    two.as_root("truncate", "-s", "0", str(told))
    place = clone / ".git/tessera" / left
    kind = two.as_root("sh", "-c", 'test -e "$1" && chown 0:0 "$1" && chmod go-rwx "$1" && echo there', "sh", str(place))
    assert kind == "there", place
    refused(two.tessr(two.user, clone, "check"), found="root")
    assert lines(told) == [], "an engine was started"
