"""A number that a grant gives back is one that a purge or a clear holds for another document, never one in use (ADR-2.2, *A
grant counts from the greatest counter on record*): what this clone cannot prove, and what the same commit gave above the
record, stay."""
from __future__ import annotations

import re

from registries.test_ledger_landed import ADR, CONFIG, REGISTRIES, configured, intact, land, mint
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
    plan = ok(world.tessr(repo, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
    ok(world.tessr(repo, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    land(world, repo, "adr again", {CONFIG: declared})


def rows(world, remote) -> dict[str, str]:
    return dict(re.findall(r"^(\d+)\t(\w+)", world.ledger_file(remote, ADR, "entries"), re.M))


def test_a_clone_that_lacks_the_deleted_head_releases_no_number(world):
    # refs: AC-draft-32b49e-1
    """DOC-5 is a draft's, validated and not landed; another clone is given DOC-6, purges at 6, and the head at counter 5 is
    pushed back. The clone that validated never held the head at 6."""
    remote, a = intact(world)
    b = world.clone(remote, "b")
    drafting(world, b, "Drafted")
    assert "-> DOC-5 " in ok(world.tessr(b, "draft", "stop"), "the validation").out
    world.git(b, "stash", "-qu")
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Six") == ["DOC-6"]
    (a / "docs/adr/006-six.md").unlink()
    held = world.git(remote, "rev-parse", ADR)
    purged(world, a)
    world.git(a, "push", "-q", "origin", f"{kept}:{ADR}")
    assert world.git(b, "cat-file", "-t", held, check=False) == "", "the premise: b lacks the deleted head"
    again = world.tessr(b, "draft", "stop")
    said = again.out + again.err
    assert rows(world, remote)["5"] == "active", f"DOC-5, a number in use, was released: {said}"
    assert "-> DOC-7 " not in said and "-> DOC-6 " not in said, f"one draft, two numbers: {said}"
    if again.code:
        assert held in said, f"refused, it names the head it lacks: {said}"
    else:
        assert "-> DOC-5 " in said, said


def test_a_number_above_the_record_stays_with_the_draft_that_landed_under_it(world):
    # refs: AC-draft-32b49e-1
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
