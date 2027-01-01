"""A number that a grant gives back is one that a purge or a clear holds for another document, never one in use (ADR-2.2, *A
grant counts from the greatest counter on record*): what the same commit gave above the record stays,
and what this clone lacks is fetched. The limit is at the end."""
from __future__ import annotations

import re

import pytest

from support import oldrecords
from support.ledgerlanded import ADR, CONFIG, REGISTRIES, configured, intact, land, mint, undone
from support.view import ok
from support.world import write_lf

FLOOR = "refs/tessera/floor/DOC"


def drafting(world, repo, *titles: str) -> None:
    """`repo` on the branch `work`, pushed, which drafts a document for each of `titles`."""
    world.git(repo, "switch", "-qc", "work")
    ok(world.tessr(repo, "draft", "start"), "draft start")
    for title in titles:
        ok(world.tessr(repo, "mint", "adr", title), "a draft")
    world.commit_all(repo, "drafts")
    world.git(repo, "push", "-q", "origin", "work")


def purged(world, repo) -> None:
    """The Ledger of `adr` purged by `repo`, on `main`, and declared again."""
    declared = (repo / CONFIG).read_text("utf-8")
    table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
    land(world, repo, "adr is removed", configured(repo, table, ""))
    oldrecords.purged(world, repo, "adr")
    land(world, repo, "adr again", {CONFIG: declared})


def rows(world, remote) -> dict[str, str]:
    return dict(re.findall(r"^(\d+)\t(\w+)", world.ledger_file(remote, ADR, "entries"), re.M))


def test_a_number_above_the_record_stays_with_the_draft_that_landed_under_it(world):
    # refs: AC-621
    """One commit gives DOC-5, which a floor that arrives with it holds, and DOC-6. Before the first clone reads the remote
    back, another clone validates the same branch and lands it: its DOC-6 stays."""
    remote, a = intact(world)
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five") == ["DOC-5"]
    (a / "docs/adr/005-five.md").unlink()
    world.git(remote, "update-ref", ADR, kept)
    purged(world, a)
    world.git(a, "push", "-q", "origin", f"{kept}:{ADR}")
    floor = world.git(remote, "rev-parse", FLOOR)
    world.git(remote, "update-ref", "-d", FLOOR)
    first, other = world.clone(remote, "first"), world.clone(remote, "other")
    drafting(world, first, "Taken", "Above")
    world.git(other, "fetch", "-q")
    world.git(other, "switch", "-q", "work")
    once, told = world.root / "once", world.root / "told"
    hook = remote / "hooks/post-receive"
    hook.parent.mkdir(exist_ok=True)
    write_lf(hook, f"""#!/bin/sh
grep -q {ADR} || exit 0
[ -f '{once.as_posix()}' ] && exit 0
: > '{once.as_posix()}'
git update-ref {FLOOR} {floor}
unset $(git rev-parse --local-env-vars)
cd '{other.as_posix()}' || exit 1
exec > '{told.as_posix()}' 2>&1 < /dev/null
tessr draft stop && git add -A && git commit -qm validated --no-verify && git push -q origin HEAD:main
""")
    hook.chmod(0o755)
    said = ok(world.tessr(first, "draft", "stop"), "the validation").out
    seen = told.read_text("utf-8")
    assert re.search(r"-> DOC-6 .*above", seen) and "005-" not in seen, f"the premise: the other clone was told DOC-6: {seen}"
    landed = world.git(remote, "ls-tree", "--name-only", "main", "docs/adr/")
    assert "docs/adr/006-above.md" in landed.splitlines(), f"the premise: and landed it: {landed}"
    held = rows(world, remote)
    assert (held["5"], held["6"]) == ("released", "active"), f"DOC-6 landed, and was released: {held}, {said}"
    assert re.search(r"-> DOC-6 .*above", said), said
    ok(world.tessr(other, "system", "fetch"), "fetch")
    ok(world.tessr(other, "check"), "what landed is checked")


@pytest.mark.parametrize("where", ["the clone that was stopped", "a clone that never held the deleted head"])
def test_a_validation_stopped_between_its_two_pushes_gives_the_draft_a_number_above_the_record(world, where):
    # refs: AC-621
    """DOC-3 was another document's, and an old purge recorded it; the head at counter 2 was pushed back. A validation gave
    DOC-3 to a draft before it read the record, and was stopped: its first push stands, and nothing of it in the tree."""
    remote, _ = undone(world, "a purge")
    floor = world.git(remote, "rev-parse", FLOOR)
    world.git(remote, "update-ref", "-d", FLOOR)
    first = world.clone(remote, "first")
    drafting(world, first, "Drafted")
    second = world.clone(remote, "second")
    assert "-> DOC-3 " in ok(world.tessr(first, "draft", "stop"), "the premise: the first push").out
    world.git(first, "checkout", "-qf", "HEAD")
    world.git(first, "clean", "-qfd")
    world.git(remote, "update-ref", FLOOR, floor)
    repo = first
    if where != "the clone that was stopped":
        repo = second
        world.git(repo, "switch", "-q", "work")
        deleted = world.git(remote, "cat-file", "-p", f"{FLOOR}:purged").split("\t")[1]
        assert world.git(repo, "cat-file", "-t", deleted, check=False) == "", "the premise: it lacks the deleted head"
    again = ok(world.tessr(repo, "draft", "stop"), "the validation, again").out
    held = rows(world, remote)
    assert "-> DOC-4 " in again and (held["3"], held["4"]) == ("released", "active"), f"{held}: {again}"
    ok(world.tessr(repo, "check"), "check")
    assert mint(world, world.clone(remote, "last"), "Next") == ["DOC-5"]


def test_a_number_that_landed_in_the_draft_s_own_document_stays_its_number_below_a_record(world):
    # refs: AC-621
    """The one `map` line that is obeyed at or below a record: `main` states DOC-3 in this draft's document, landed before the
    record came back."""
    remote, _ = undone(world, "a purge")
    floor = world.git(remote, "rev-parse", FLOOR)
    world.git(remote, "update-ref", "-d", FLOOR)
    first = world.clone(remote, "first")
    drafting(world, first, "Drafted")
    second = world.clone(remote, "second")
    world.git(second, "switch", "-q", "work")
    assert "-> DOC-3 " in ok(world.tessr(first, "draft", "stop"), "the validation").out
    world.commit_all(first, "validated")
    world.git(first, "push", "-q", "origin", "HEAD:main")
    world.git(remote, "update-ref", FLOOR, floor)
    said = ok(world.tessr(second, "draft", "stop"), "the validation of the branch, in another clone").out
    assert "-> DOC-4 " not in said and rows(world, remote)["3"] == "active", f"DOC-3 is in use on main: {said}"
    assert list(rows(world, remote)) == ["1", "2", "3"], rows(world, remote)
    ok(world.tessr(second, "system", "fetch"), "fetch")
    ok(world.tessr(second, "check"), "check")


def taken_back(world, remote, repo) -> None:
    """The stated limit: DOC-5 is released, no document but this one ever had it, and the draft is DOC-6, checked."""
    again = ok(world.tessr(repo, "draft", "stop"), "the validation, again").out
    held = rows(world, remote)
    assert (held["5"], held["6"]) == ("released", "active") and "-> DOC-6 " in again, f"{held}: {again}"
    ok(world.tessr(repo, "check"), "check")
    asked = world.tessr(repo, "resolve", "DOC-5")
    assert asked.code == 1 and "E-RESOLVE-RELEASED" in asked.err, asked.out + asked.err


def test_a_number_above_every_head_the_floor_lists_is_taken_back(world):
    # refs: AC-621
    """A stated limit: nobody can tell whose the number was, and it is given to nobody else. DOC-5 is a draft's. The remote is
    rewound below it, and a clone that saw it purges: the floor stands at 5, and the head deleted at counter 4. The clone
    that validated pushes its own head back."""
    remote, a = intact(world)
    kept = world.git(remote, "rev-parse", ADR)
    b = world.clone(remote, "b")
    drafting(world, b, "Drafted")
    assert "-> DOC-5 " in ok(world.tessr(b, "draft", "stop"), "the validation").out
    world.git(b, "stash", "-qu")
    mine = world.git(remote, "rev-parse", ADR)
    ok(world.tessr(a, "system", "fetch"), "DOC-5 is seen")
    world.git(remote, "update-ref", ADR, kept)
    purged(world, a)
    assert world.git(remote, "cat-file", "-p", f"{FLOOR}:counter") == "5", "the premise"
    world.git(b, "push", "-q", "origin", f"{mine}:{ADR}")
    taken_back(world, remote, b)


def test_a_number_is_taken_back_where_the_floor_lists_a_head_that_is_no_ledger(world):
    # refs: AC-621
    """The same limit: the floor's `purged` line names a commit that every clone holds and that is no Ledger."""
    remote, a = intact(world)
    b = world.clone(remote, "b")
    drafting(world, b, "Drafted")
    assert "-> DOC-5 " in ok(world.tessr(b, "draft", "stop"), "the validation").out
    world.git(b, "stash", "-qu")
    kept = world.git(remote, "rev-parse", ADR)
    purged(world, a)
    world.git(a, "push", "-q", "origin", f"{kept}:{ADR}")
    line = world.git(remote, "cat-file", "-p", f"{FLOOR}:purged")
    work = world.root / "purged"
    write_lf(work, line.replace(kept, world.git(remote, "rev-parse", "main")) + "\n")
    blob = world.git(a, "hash-object", "-w", str(work))
    world.git(a, "fetch", "-q", "origin", f"{FLOOR}:refs/heads/floor")
    world.git(a, "switch", "-q", "floor")
    world.git(a, "update-index", "--cacheinfo", f"100644,{blob},purged")
    world.git(a, "commit", "-q", "--no-verify", "-m", "a line that names no Ledger")
    world.git(a, "push", "-q", "origin", f"HEAD:{FLOOR}")
    taken_back(world, remote, b)
