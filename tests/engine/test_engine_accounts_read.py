"""Root gives nobody a text that they could not read (ADR-3.2.2, "Another account"): a file that root's `tessr` rewrites
is read in the clone that it opened, with no link followed, and keeps its owner and its mode. The user can put another
file at its name at any moment, so the exchange here is made at the very read, where no check made before can help."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.accounts import PYTHON, ROOT, Accounts, lines, refused
from support.appending import APPEND
from support.linked import way_out
from support.world import write_sitecustomize

NOTES = "docs/notes.md"
AT_THE_READ = APPEND.replace("{", "{{").replace("}", "}}") + """
import os, sys
busy = []
def back(*_, notes={notes!r}, aside={aside!r}):
    sys.setprofile(None)
    os.replace(aside, notes)
def exchanged(event, args, notes={notes!r}, aside={aside!r}, secret={secret!r}, plan={plan!r}, log={log!r}):
    if event != "open" or busy or os.geteuid() != 0 or not isinstance(args[0], (str, bytes)):
        return
    if os.path.basename(os.fsdecode(args[0])) != "notes.md":
        return
    busy.append(1)
    try:
        _append(log, "read\\n")
        with open(log) as file:
            count = file.read().count("read\\n")
        with open(plan) as file:
            at, kind = file.read().split(" ", 1)
        if count == int(at):
            os.rename(notes, aside)
            (os.link if kind == "a second name" else os.symlink)(secret, notes)
            _append(log, "exchanged\\n")
            if kind == "a link for a moment":
                sys.setprofile(back)
    finally:
        busy.clear()
sys.addaudithook(exchanged)
"""
"""In each process of root's `tessr`: just before the read that the plan counts, the document gives its name to a link to
root's file, or to a second name of it. A link for a moment is gone again as soon as the read has opened it, before the
process can ask anything else of the name."""
HELD = """import json, os, sys
root, sought, found = sys.argv[1], sys.argv[2:], []
for folder, _, files in os.walk(root):
    for name in files:
        path = os.path.join(folder, name)
        try:
            with open(path, "rb") as file:
                text = file.read()
        except OSError:
            continue
        found += [[path, line] for line in sought if line.encode() in text]
print(json.dumps(found))
"""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def with_a_draft(two, uid: int, clone: Path) -> str:
    """A document that cites a Provisional id, which `tessr sync` rewrites once it has given the final number."""
    said = two.tessr(uid, clone, "mint", "dec", "Later", "--provisional")
    assert said.code == 0, said
    two.stop(uid, clone)
    draft = re.search(rb"DEC-draft-\w+-\d+", said.out)[0].decode()
    two.write(uid, clone / NOTES, f"# Notes\n\nSee {draft}.\n")
    return draft


def test_a_document_that_root_s_sync_rewrites_keeps_its_owner_and_its_mode(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    with_a_draft(two, two.user, clone)
    two.ok(two.user, "chmod", "0640", str(clone / NOTES))
    two.trusts(clone, two.root / f"clones-{two.user}/clone.git")
    said = two.tessr(ROOT, clone, "sync")
    assert "See DEC-2." in two.as_root("cat", str(clone / NOTES)), f"the premise: root's sync rewrote it: {said}"
    mode, owner, *_ = two.tree(clone / "docs")["notes.md"]
    assert (f"{mode & 0o7777:04o}", owner) == ("0640", two.user)


@pytest.mark.parametrize("kind", ["a link", "a link for a moment", "a second name"])
def test_a_text_of_root_s_put_in_the_place_of_a_document_reaches_no_file_that_the_user_reads(two, kind):
    # refs: AC-draft-6aa761-1
    """The exchange is made at the first read of the document, then, in the clone as it was, at the second, and so on until
    the command makes no such read. Root's text cites the same id, so a `tessr` that rewrites it puts it in a file."""
    clone = two.clone(two.user)
    draft = with_a_draft(two, two.user, clone)
    clones, kept = two.root / f"clones-{two.user}", two.root / "kept"
    two.trusts(clone, clones / "clone.git")
    secret, plan, log = two.root / f"clones-{ROOT}/secret", two.root / "plan", two.open_log("reads")
    told = ("# Root alone reads this title", f"Root alone reads this. See {draft}.", "Root alone reads this too.")
    rewritten = told[1].replace(draft, "DEC-2")
    two.write(ROOT, secret, "\n\n".join(told) + "\n")
    two.as_root("chmod", "0600", str(secret))
    two.as_root("cp", "-a", str(clones), str(kept))
    folder = Path(two.world.root) / "at-the-read"
    write_sitecustomize(folder, AT_THE_READ.format(
        notes=str(clone / NOTES), aside=str(clones / "notes-aside"), secret=str(secret), plan=str(plan), log=str(log)))
    two.as_root("cp", *map(str, folder.glob("*.py")), str(two.package))
    wrong = []
    for at in range(1, 60):
        two.as_root("sh", "-c", 'rm -rf "$1" && cp -a "$2" "$1" && : > "$3" && printf "%s" "$4" > "$5"', "sh", str(clones),
                    str(kept), str(log), f"{at} {kind}", str(plan))
        said = two.tessr(ROOT, clone, "sync")
        two.kill_engines()
        if "exchanged" not in lines(log):
            break
        found = json.loads(two.ok(two.user, PYTHON, "-I", "-c", HELD, str(two.root), *told, rewritten))
        found = [one for one in found if not one[0].startswith((str(kept), str(two.world.root)))]
        if found:
            wrong.append(f"--- at read {at}: {found}\n{said}")
        assert two.as_root("cat", str(secret)) == "\n\n".join(told), f"root's own file is changed, at read {at}"
    assert at > 1, f"the premise: root's sync reads the document: {said}"
    assert "exchanged" not in lines(log), "the premise: each read of the document had its exchange"
    assert not wrong, "the user reads root's text:\n" + "\n".join(wrong)


REWRITTEN = {NOTES: ("sync",), ".tessera/moves": ("retire", "DEC-1", "--force"), ".git/tessera/high-water.json": ("mint", "dec", "Second")}


@pytest.mark.parametrize("name", REWRITTEN)
def test_a_link_in_the_place_of_a_file_that_root_rewrites_is_refused(two, name):
    # refs: AC-draft-6aa761-1
    """In root's own clone. What the link names holds the same bytes, so nothing but the link is wrong. A mint so refused
    takes no number."""
    clone, outside, remote = two.clone(ROOT), two.root / "outside", two.root / f"clones-{ROOT}/clone.git"
    with_a_draft(two, ROOT, clone)
    place, argv = clone / name, REWRITTEN[name]
    if argv[0] == "retire":
        assert two.tessr(ROOT, clone, "mint", "dec", "Second").code == 0
        assert two.tessr(ROOT, clone, "retire", "DEC-2", "--force").code == 0
        two.stop(ROOT, clone)
        assert place.exists(), "the premise: a retirement is written there"
    two.as_root("sh", "-c", 'mkdir "$1" && mv "$2" "$1/file" && ln -s "$1/file" "$2"', "sh", str(outside), str(place))
    ledgers = ("for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera")
    before = two.tree(outside), two.ok(ROOT, two.git_program, *ledgers, cwd=remote)
    said = two.tessr(ROOT, clone, *argv)
    two.kill_engines()
    assert two.tree(outside) == before[0], f"the file outside is changed: {said}"
    refused(said, found=str(place), following=way_out(str(place)) if name == ".tessera/moves"
            else f"make {place} a file of the clone, not a link, then run the command again")
    if argv[0] == "mint":
        assert two.ok(ROOT, two.git_program, *ledgers, cwd=remote) == before[1], "a refused mint moved the Ledger"
