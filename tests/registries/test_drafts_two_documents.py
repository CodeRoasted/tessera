"""AC-625: two documents under one Provisional id are given two numbers, and a draft validated twice is given
one (ADR-2.2). Every remote is a local bare repository.

Clones `a` and `b` have one clone part and one next `k`: `a`'s clone part is written into `b` (`TWIN`), or `b` is `a`
itself, its next `k` counted again from 1 (`LOST`). `a` drafts `Cache reads` and validates it first, as DEC-1."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.view import ok
from support.strangers import quoted
from support.world import Result, one_start
from support.world import write_lf as _write_lf

DEC, WIP = "refs/tessera/alloc/dec", "refs/tessera/alloc/wip"
TABLE = "| Work | Note |\n|---|---|\n"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "table"
column = "Work"
key = "text"
"""
TWIN, LOST = "a-shared-clone-part", "a-lost-sequence"


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def branch(world, repo: Path, name: str, start: str = "origin/main") -> None:
    world.git(repo, "switch", "-qc", name, "--no-track", start)
    ok(world.tessr(repo, "draft", "start"), "draft start")


def drafted(world, repo: Path, registry: str, title: str) -> str:
    return ok(world.tessr(repo, "mint", registry, title, "--json"), title).json()["id"]


def plan(world, repo: Path, commit: bool = True) -> Result:
    if commit and world.git(repo, "status", "--porcelain"):
        world.commit_all(repo, "drafts")
    return ok(world.tessr(repo, "draft", "stop", "--plan"), "draft stop --plan")


def validate(world, repo: Path, commit: bool = True) -> Result:
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", plan(world, repo, commit).out, re.M)[1]
    done = ok(world.tessr(repo, "draft", "stop", "--digest", digest), "the validation")
    world.commit_all(repo, "validated")
    return done


def share(world, a: Path, b: Path) -> None:
    """`b` given the clone part of `a`, the first 6 digits of its clone id. No engine of `b`'s holds the id that it had:
    one that a slow `status` starts second would serve on, and answer no client that reads the new one."""
    ok(world.tessr(b, "status", env=one_start(world.root / "one-start")), "b draws its clone id")
    world.tessr(b, "system", "engine", "stop")
    ids = [repo / ".git/tessera/clone-id" for repo in (a, b)]
    part = ids[0].read_text("ascii")[:6]
    _write_lf(ids[1], part + ids[1].read_text("ascii")[6:])


@dataclass
class Two:
    world: object
    remote: Path
    a: Path
    b: Path
    draft: str

    def map(self, ref: str = DEC) -> list[str]:
        return [line for line in (self.world.ledger_file(self.remote, ref, "map") or "").splitlines() if self.draft in line]

    def counter(self) -> int:
        return int(self.world.ledger_file(self.remote, DEC, "counter"))


def begun(world, how: str = TWIN) -> Two:
    """`a`'s draft committed on its branch and pushed as `cache` before it is validated, then validated as DEC-1."""
    remote = world.seeded_remote(REGISTRIES, {"docs/wip.md": TABLE})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    branch(world, a, "cache-work")
    draft = drafted(world, a, "dec", "Cache reads")
    write_lf(a / "notes/a.md", f"See {draft}.\n")
    world.commit_all(a, "a draft")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/cache")
    if how == TWIN:
        b = world.clone(remote, "b")
        share(world, a, b)
    else:
        b = a
    return Two(world, remote, a, b, draft)


def second(two: Two, how: str = TWIN, title: str = "Shard writes", validated: bool = True) -> None:
    """`a`'s validation, and `b`'s draft under the same Provisional id, on a branch of its own."""
    world, b = two.world, two.b
    if validated:
        validate(world, two.a)
    if how == LOST:
        world.tessr(b, "system", "engine", "stop")
        (b / ".git/tessera/provisional.json").unlink()
    branch(world, b, "shard-work")
    again = drafted(world, b, "dec", title)
    assert again == two.draft, "the premise: one Provisional id"
    write_lf(b / "notes/b.md", f"See {two.draft}.\n")


def held(world, repo: Path, entry_id: str) -> str:
    return ok(world.tessr(repo, "brief", entry_id), entry_id).out


@pytest.mark.parametrize("how", [TWIN, LOST])
def test_two_documents_under_one_provisional_id_are_given_two_numbers(world, how):
    # refs: AC-625
    two = begun(world, how)
    second(two, how)
    b = two.b
    ok(world.tessr(b, "system", "fetch"), "fetch")
    checked = ok(world.tessr(b, "check"), "check reads the draft as one never validated")
    assert "E-CITE-STALE" not in checked.out + checked.err, checked.out + checked.err
    assert f"docs/dec/{two.draft}.md" in ok(world.tessr(b, "resolve", two.draft), "resolve").out
    planned = plan(world, b)
    assert f"would grant {two.draft} -> DEC-2" in planned.out, planned.out
    validate(world, b)
    assert "Shard writes" in held(world, b, "DEC-2")
    assert (b / "notes/b.md").read_text("utf-8") == "See DEC-2.\n"
    assert len(two.map()) == 2 and two.counter() == 2, two.map()


def test_a_draft_validated_again_elsewhere_keeps_its_number(world):
    # refs: AC-625
    two = begun(world)
    validate(world, two.a)
    third = world.clone(two.remote, "third")
    world.git(third, "switch", "-qc", "cache-again", "--no-track", "origin/cache")
    planned = validate(world, third)
    assert (third / "docs/dec/DEC-1.md").is_file(), planned.out + planned.err
    assert two.counter() == 1 and len(two.map()) == 1


@pytest.mark.parametrize("merged", [False, True], ids=["on-its-branch", "by-a-merge"])
def test_a_draft_retitled_in_a_later_commit_keeps_its_number(world, merged):
    # refs: AC-625
    two = begun(world)
    validate(world, two.a)
    third = world.clone(two.remote, "third")
    world.git(third, "switch", "-qc", "f", "--no-track", "origin/cache")
    path = third / f"docs/dec/{two.draft}.md"
    text = path.read_text("utf-8")
    assert text.count("Cache reads") == 1, text
    write_lf(path, text.replace("Cache reads", "Cache every read"))
    world.commit_all(third, "retitled")
    if merged:
        world.git(third, "switch", "-qc", "g", "--no-track", "origin/cache")
        write_lf(third / "notes/g.md", "Another file.\n")
        world.commit_all(third, "g goes on")
        world.git(third, "merge", "-q", "--no-ff", "--no-edit", "f")
    validate(world, third)
    assert (third / "docs/dec/DEC-1.md").is_file() and two.counter() == 1 and len(two.map()) == 1, two.map()


def test_a_draft_validated_again_after_a_reset_joined_the_histories_keeps_its_number(world):
    # refs: AC-625
    """The remote loses the grant of DEC-1 and gives DEC-5 meanwhile; `a`, which saw it, joins both by a reset."""
    two = begun(world)
    validate(world, two.a)
    world.git(two.remote, "update-ref", DEC, f"{world.git(two.remote, 'rev-parse', DEC)}^")
    other = world.clone(two.remote, "other")
    write_lf(other / "docs/dec/DEC-5.md", "# DEC-5 — Five\n")
    ok(world.tessr(other, "adopt", "docs/dec/DEC-5.md"), "DEC-5, given while DEC-1 was lost")
    assert two.map() == [], "the premise: the remote lost the grant"
    assert world.tessr(two.a, "system", "fetch").code == 1, "the premise: `a` saw a head the remote lost"
    argv = ("ledger", "reset", "dec")
    digest = ok(world.tessr(two.a, *argv, "--plan", "--json"), "the reset's plan").json()["digest"]
    ok(world.tessr(two.a, *argv, "--confirm", "dec", "--digest", digest), "the reset")
    joined = world.git(two.remote, "rev-list", "--parents", "-1", DEC).split()
    assert len(joined) == 3, "the premise: both histories are joined"
    before = [line.split("\t")[0] for line in rows(world, two.remote)]
    third = world.clone(two.remote, "third")
    world.git(third, "switch", "-qc", "cache-again", "--no-track", "origin/cache")
    done = validate(world, third)
    assert [path.name for path in (third / "docs/dec").glob("DEC-*.md")] == ["DEC-1.md"], done.out + done.err
    assert (third / "notes/a.md").read_text("utf-8") == "See DEC-1.\n"
    assert [line.split("\t")[0] for line in rows(world, two.remote)] == before == ["1", "5"], before


def test_a_draft_retitled_before_its_first_commit_takes_a_second_number_elsewhere(world):
    # refs: AC-625
    """The commit pushed as `cache` holds `Cache reads`; `a` validates it as `Cache every read`, never committed so."""
    two = begun(world)
    path = two.a / f"docs/dec/{two.draft}.md"
    write_lf(path, path.read_text("utf-8").replace("Cache reads", "Cache every read"))
    validate(world, two.a, commit=False)
    third = world.clone(two.remote, "third")
    world.git(third, "switch", "-qc", "cache-again", "--no-track", "origin/cache")
    validate(world, third)
    assert (third / "docs/dec/DEC-2.md").is_file() and two.counter() == 2
    assert "Cache every read" in held(world, two.a, "DEC-1")


def test_merged_history_is_not_the_drafts(world):
    # refs: AC-625
    two = begun(world)
    validate(world, two.a)
    world.git(two.a, "push", "-q", "origin", "HEAD:main")
    branch(world, two.b, "shard-work")
    assert drafted(world, two.b, "dec", "Shard writes") == two.draft
    world.commit_all(two.b, "a draft")
    world.git(two.b, "fetch", "-q", "origin")
    world.git(two.b, "merge", "-q", "--no-ff", "--no-edit", "-X", "ours", "origin/main")
    validate(world, two.b)
    assert two.counter() == 2 and "Shard writes" in held(world, two.b, "DEC-2")
    assert "Cache reads" in held(world, two.b, "DEC-1")


def loose(world) -> tuple[Path, Path, str]:
    """`docs/dec/loose.md` drafted for adoption and pushed as `cache`, then granted DEC-1 from `a`."""
    remote = world.seeded_remote(REGISTRIES, {"docs/wip.md": TABLE})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    branch(world, a, "cache-work")
    write_lf(a / "docs/dec/loose.md", "# Loose\n\nA text.\n")
    ok(world.tessr(a, "adopt", "docs/dec/loose.md"), "a drafted adoption")
    line = next(text for text in (a / ".tessera/moves").read_text("utf-8").splitlines() if text.startswith("draft\t"))
    world.commit_all(a, "a drafted adoption")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/cache")
    validate(world, a)
    assert "docs/dec/loose.md" in ok(world.tessr(a, "resolve", "DEC-1"), "DEC-1").out
    third = world.clone(remote, "third")
    world.git(third, "switch", "-qc", "again", "--no-track", "origin/cache")
    return remote, third, line.split("\t")[1]


def rows(world, remote: Path, ref: str = DEC) -> list[str]:
    return [line for line in world.ledger_file(remote, ref, "entries").splitlines() if line[:1].isdigit()]


@pytest.mark.parametrize("moved", ["", "moved", "moved-and-edited"], ids=["as-it-stands", "moved", "moved-and-edited"])
def test_a_drafted_adoption_is_granted_once(world, moved):
    # refs: AC-625
    remote, third, _ = loose(world)
    if moved:
        world.git(third, "mv", "docs/dec/loose.md", "docs/dec/other.md")
        moves = (third / ".tessera/moves").read_text("utf-8")
        assert moves.count("docs/dec/loose.md") == 1, moves
        write_lf(third / ".tessera/moves", moves.replace("docs/dec/loose.md", "docs/dec/other.md"))
        if moved == "moved-and-edited":
            write_lf(third / "docs/dec/other.md", "# Another text altogether\n\nNo line of it stands.\n")
        world.commit_all(third, "moved")
    ran = world.tessr(third, "draft", "stop", "--plan")
    if ran.code == 0:
        ran = validate(world, third)
    assert len(rows(world, remote)) == 1, (rows(world, remote), ran.out + ran.err)
    if moved == "moved-and-edited":
        checked = world.tessr(third, "check")
        assert checked.code == 1 and "E-ENTRY-UNBOUND" in checked.out + checked.err, checked.out + checked.err
        ok(world.tessr(third, "relink", "DEC-1", "docs/dec/other.md"), "relink")
    else:
        assert ran.code == 0, ran.out + ran.err
    ok(world.tessr(third, "check"), "check")
    where = "docs/dec/other.md" if moved else "docs/dec/loose.md"
    assert where in ok(world.tessr(third, "resolve", "DEC-1"), "DEC-1").out


def test_a_drafted_row_whose_title_and_line_changed_in_one_commit_is_granted_once(world):
    # refs: AC-625
    remote = world.seeded_remote(REGISTRIES, {"docs/wip.md": TABLE})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    branch(world, a, "cache-work")
    write_lf(a / "docs/wip.md", TABLE + "| Cache reads |  |\n")
    ok(world.tessr(a, "adopt", "docs/wip.md#cache-reads"), "a drafted adoption")
    world.commit_all(a, "a drafted adoption")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/cache")
    validate(world, a)
    assert [line.split("\t")[:3] for line in rows(world, remote, WIP)] == [["1", "active", "#cache-reads"]]
    third = world.clone(remote, "third")
    world.git(third, "switch", "-qc", "again", "--no-track", "origin/cache")
    for path, old, new in (("docs/wip.md", "Cache reads", "Keep every answer"),
                           (".tessera/moves", "#cache-reads", "#keep-every-answer")):
        text = (third / path).read_text("utf-8")
        assert text.count(old) == 1, text
        write_lf(third / path, text.replace(old, new))
    world.commit_all(third, "another title")
    ran = world.tessr(third, "draft", "stop", "--plan")
    if ran.code == 0:
        ran = validate(world, third)
    assert len(rows(world, remote, WIP)) == 1, (rows(world, remote, WIP), ran.out + ran.err)
    checked = world.tessr(third, "check")
    assert checked.code == 1 and "E-ENTRY-UNBOUND" in checked.out + checked.err, checked.out + checked.err
    ok(world.tessr(third, "relink", "WIP-1", "docs/wip.md#keep-every-answer"), "relink")
    ok(world.tessr(third, "check"), "check")
    assert "Keep every answer" in ok(world.tessr(third, "brief", "WIP-1"), "WIP-1").out


def test_another_file_drafted_under_the_id_of_an_adoption_is_given_a_new_number(world):
    # refs: AC-625
    remote, third, draft = loose(world)
    world.git(third, "switch", "-qc", "else", "--no-track", "origin/main")
    write_lf(third / "docs/dec/elsewhere.md", "# Elsewhere\n\nOther words.\n")
    write_lf(third / ".tessera/moves", f"drafting\ndraft\t{draft}\tdocs/dec/elsewhere.md\n")
    world.commit_all(third, "another file")
    validate(world, third)
    assert len(rows(world, remote)) == 2
    assert "docs/dec/elsewhere.md" in ok(world.tessr(third, "resolve", "DEC-2"), "DEC-2").out


def test_a_citation_of_an_id_with_two_numbers_is_a_choice_and_nothing_rewrites_it(world):
    # refs: AC-625
    two = begun(world)
    second(two)
    third = world.clone(two.remote, "third")
    write_lf(third / "notes/c.md", f"See {two.draft}.\n")
    world.commit_all(third, "a citation")
    ok(world.tessr(third, "system", "fetch"), "fetch")
    one = world.tessr(third, "check")
    text = one.out + one.err
    assert one.code == 1 and "E-CITE-STALE" in text and "DEC-1" in text and "DEC-2" not in text, "the control: one number"
    validate(world, two.b)
    ok(world.tessr(third, "system", "fetch"), "fetch")
    said = world.tessr(third, "check")
    text = said.out + said.err
    assert said.code == 1 and "E-CITE-STALE" in text and 'DEC-1, "Cache reads"; DEC-2, "Shard writes"' in text, text
    assert ('  next: rewrite it as DEC-1 if it means "Cache reads"; or rewrite it as DEC-2 if it means "Shard writes"\n'
            in text), text
    for argv in (("fix",), ("sync",)):
        world.tessr(third, *argv)
        assert (third / "notes/c.md").read_text("utf-8") == f"See {two.draft}.\n", argv


@pytest.mark.parametrize("title", ["Say; go", 'Say "go" now', "It: go", "\u201cGo\u201d now"], ids=["operator", "quotes", "colon", "typographic"])
def test_the_choice_between_two_documents_names_the_one_whose_title_is_not_plain_by_its_id(world, title):
    # refs: AC-625, AC-647, ADR-26.2.24.14
    two = begun(world)
    second(two, title=title)
    third = world.clone(two.remote, "third")
    write_lf(third / "notes/c.md", f"See {two.draft}.\n")
    world.commit_all(third, "a citation")
    validate(world, two.b)
    ok(world.tessr(third, "system", "fetch"), "fetch")
    said = world.tessr(third, "check").err
    assert "  next: rewrite it as DEC-1 if it means \"Cache reads\"; or rewrite it as DEC-2 if it means the document of DEC-2\n" in said, said
    assert f"DEC-2, {quoted(title)}" in said, said


def test_two_rows_drafted_under_one_id_are_given_two_numbers(world):
    # refs: AC-625
    remote = world.seeded_remote(REGISTRIES, {"docs/wip.md": TABLE})
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(a, "setup", "converge"), "converge")
    for repo, title in ((a, "Cache reads"), (b, "Shard writes")):
        if repo is b:
            share(world, a, b)
        branch(world, repo, "work")
        drafted(world, repo, "wip", title)
        validate(world, repo)
    found = [line.split("\t")[:3] for line in world.ledger_file(remote, WIP, "entries").splitlines()]
    assert found == [["1", "active", "#cache-reads"], ["2", "active", "#shard-writes"]], found
    ids = {line.split("\t")[0] for line in world.ledger_file(remote, WIP, "map").splitlines() if "-draft-" in line}
    assert len(ids) == 1, "the premise: one Provisional id"


def test_one_title_in_both_clones_is_the_stated_limit(world):
    # refs: AC-625
    two = begun(world)
    second(two, title="Cache reads")
    write_lf(two.b / f"docs/dec/{two.draft}.md", (two.b / f"docs/dec/{two.draft}.md").read_text("utf-8") + "\nOther.\n")
    planned = plan(world, two.b)
    assert f"{two.draft} -> DEC-1" in planned.out and "DEC-2" not in planned.out, planned.out
    validate(world, two.b)
    assert two.counter() == 1
    world.git(two.b, "fetch", "-q", str(two.a), "cache-work")
    world.git(two.b, "merge", "-q", "FETCH_HEAD", check=False)
    assert "AA docs/dec/DEC-1.md" in world.git(two.b, "status", "--porcelain"), "git refuses the second merge"


def test_one_path_adopted_in_both_clones_is_the_stated_limit(world):
    # refs: AC-625
    remote = world.seeded_remote(REGISTRIES, {"docs/wip.md": TABLE})
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    ok(world.tessr(a, "setup", "converge"), "converge")
    share(world, a, b)
    ids = []
    for repo, text in ((a, "# Loose, of a\n\nIts text.\n"), (b, "# Loose, of b\n\nOther words.\n")):
        branch(world, repo, "work")
        write_lf(repo / "docs/dec/loose.md", text)
        ok(world.tessr(repo, "adopt", "docs/dec/loose.md"), "a drafted adoption")
        ids.append(next(line.split("\t")[1] for line in (repo / ".tessera/moves").read_text("utf-8").splitlines()
                        if line.startswith("draft\t")))
        world.commit_all(repo, "a drafted adoption")
    assert ids[0] == ids[1], "the premise: one Provisional id"
    validate(world, a)
    done = validate(world, b)
    assert "DEC-1" in done.out and "DEC-2" not in done.out + done.err, done.out + done.err
    assert [line.split("\t")[0] for line in rows(world, remote)] == ["1"]
    world.git(b, "fetch", "-q", str(a), "work")
    world.git(b, "merge", "-q", "FETCH_HEAD", check=False)
    assert "AA docs/dec/loose.md" in world.git(b, "status", "--porcelain"), "git refuses the second merge"
