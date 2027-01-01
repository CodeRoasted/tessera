"""What a document's name holds, on real git: taken in place where `candidates = "numbered"` says so, left aside with one
line where nothing reads it, and passed over by every act that gives a number (ADR-5.2, *The number a name holds*). Which
name bears what is judged in `test_config_borne_numbers.py`, and the rule in `test_granting_every_case.py`."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from support.asked import exclusion
from support.ledgerlanded import ADR, CONFIG, REGISTRIES, configured, intact, land, mint, write_lf
from support.racing import raced
from support.view import ok
from support.world import Result, local_repo_with, one_start

DECLARED = """\
schema = 15

[project]
name = "acme"

[registries.d]
prefix = "%s"
title = "Documents"
counter_start = 1

[registries.d.storage]
kind = "directory"
path = "%s"
"""
NUMBERED = 'candidates = "numbered"\n'
QUEUE = "docs/adr/DOC-004-queue.md"
CHOICE = ('to take each number from its name: candidates = "numbered" in [registries.adr.storage]; if it is no record: '
          "%s; if it is a record of another number: tessr adopt {path} --plan")
"""The choice of AC-672, its exclusion aside."""
STORED = 'file_name = "{n:03}-{title}.md"\n'


def bound(world, store: Path, ref: str) -> dict[int, str]:
    return {int(line.split("\t")[0]): line.split("\t")[2] for line in world.ledger_file(store, ref, "entries").splitlines()}


def words(result: Result) -> str:
    return result.out + result.err


def three(world) -> tuple[Path, Path]:
    """The remote and clone `a`: DOC-1 to DOC-3 adopted from their names, the counter at 3."""
    remote = world.seeded_remote(REGISTRIES, {f"docs/adr/{name}.md": f"# {name}\n" for name in ("001-a", "002-b", "003-c")})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    return remote, a


@pytest.mark.parametrize(("prefix", "folder", "names", "following"), [
    ("BEP", "BEPs", {1: "BEP1.md", 3: "BEP-3.md", 20: "BEP20.md", 225: "BEP-225.md"}, "BEP-226"),
    ("DOC", "docs", {5: "archive/0005-e.md", 7: "2024-01-12-doc-7.md", 9: "d9-b-report.md", 229: "0229a-t.md",
                     20250131: "20250131-x.md"}, "DOC-20250132")], ids=["one style and another", "any text"])
def test_each_file_is_adopted_where_it_is_at_the_number_its_name_holds(world, prefix, folder, names, following):
    # refs: AC-672
    files = {f"{folder}/{name}": f"# The document {number}\n" for number, name in names.items()}
    repo = local_repo_with(world, {**files, f"{folder}/README.md": "# About\n"}, DECLARED % (prefix, folder) + NUMBERED)
    assert bound(world, repo, "refs/tessera/alloc/d") == names
    assert world.git(repo, "status", "--porcelain") == "", "no file moves"
    minted = ok(world.tessr(repo, "mint", "d", "New", "--json"), "the next").json()
    assert (minted["id"], minted["path"]) == (following, f"{folder}/{following}.md")
    ok(world.tessr(repo, "check"), "check")


def test_two_names_of_one_number_give_it_to_neither(world):
    # refs: AC-672
    repo = world.repo("two")
    world.write_config(repo, DECLARED % ("DOC", "docs") + NUMBERED, remote="")
    for name in ("0004-x.md", "DOC-004-y.md"):
        write_lf(repo / "docs" / name, f"# {name}\n")
    world.commit_all(repo, "two files hold 4")
    said = world.tessr(repo, "setup", "converge")
    assert said.code == 1 and "error[E-CONVERGE-DUPLICATE]" in said.err, words(said)
    assert world.git(repo, "for-each-ref", "refs/tessera/alloc/") == ""


def test_a_number_not_read_is_left_aside_and_said_once(world):
    # refs: AC-672
    remote, a = three(world)
    write_lf(a / "docs/adr/plain.md", "# Plain\n")
    write_lf(a / QUEUE, "# Queue\n")
    said = ok(world.tessr(a, "adopt", "docs/adr"), "the folder")
    assert set(bound(world, remote, ADR).values()) == {"001-a.md", "002-b.md", "003-c.md", "plain.md"}
    assert words(said).count("withheld") == 1 and ("withheld 1 file of docs/adr whose name holds a number that "
                                                   f"{{n:03}}-{{title}}.md does not read: {QUEUE} holds 4") in words(said)
    assert f"next: {CHOICE.format(path=QUEUE) % exclusion('adr', 'DOC-004-queue.md', refused=False)}" in words(said), words(said)
    world.git(a, "add", "-A")
    refusal, = world.tessr(a, "check", "--json").json()["unfinished"]
    assert (refusal["code"], refusal["location"], refusal["next"]) == (
        "E-ENTRY-UNREGISTERED", QUEUE, CHOICE.format(path=QUEUE) % exclusion("adr", "DOC-004-queue.md")), refusal
    assert refusal["message"].endswith("; its name holds 4"), refusal
    for n in range(51):
        write_lf(a / f"docs/adr/DOC-{100 + n}-x.md", f"# {n}\n")
    many = words(world.tessr(a, "adopt", "docs/adr"))
    assert many.count("withheld") == 1 and "withheld 52 files of docs/adr" in many, many


def test_a_file_named_by_its_own_path_is_drafted_with_the_same_words(world):
    # refs: AC-672
    remote, a = three(world)
    write_lf(a / QUEUE, "# Queue\n")
    before = world.git(remote, "rev-parse", ADR)
    said = words(ok(world.tessr(a, "adopt", "--provisional", QUEUE), "by its own path"))
    assert "(not numbered: the name holds 4)" in said and QUEUE in (a / ".tessera/moves").read_text("utf-8"), said
    assert world.git(remote, "rev-parse", ADR) == before, "a draft gives no number"


def test_a_file_adopted_by_its_own_path_keeps_that_number_when_the_declaration_comes_after(world):
    # refs: AC-672
    """The four words of the name's number, 4, are nobody's then: DOC-5 is the file's."""
    remote, a = three(world)
    write_lf(a / QUEUE, "# Queue\n")
    said = ok(world.tessr(a, "adopt", QUEUE), "by its own path")
    assert "(not numbered: the name holds 4)" in words(said), words(said)
    assert bound(world, remote, ADR)[5] == "DOC-004-queue.md" and 4 not in bound(world, remote, ADR)
    land(world, a, "every name's number", configured(a, STORED, STORED + NUMBERED))
    ok(world.tessr(a, "check"), "check where it is")
    (a / "docs/adr/archive").mkdir()
    world.git(a, "mv", QUEUE, "docs/adr/archive/DOC-004-queue.md")
    ok(world.tessr(a, "check"), "check where it moved")
    assert mint(world, a, "Next") == ["DOC-6"]
    world.git(a, "mv", "docs/adr/archive/DOC-004-queue.md", "docs/adr/DOC-005-queue.md")
    ok(world.tessr(a, "check"), "at the number it has")
    world.git(a, "mv", "docs/adr/DOC-005-queue.md", "docs/adr/DOC-009-queue.md")
    said = world.tessr(a, "check")
    assert said.code == 1 and "E-ENTRY-NAME" in words(said), words(said)


def test_an_entry_moved_to_another_number_is_refused_and_to_none_stays(world):
    # refs: AC-672
    repo = local_repo_with(world, {"docs/doc003-y.md": "# Y\n"}, DECLARED % ("DOC", "docs") + NUMBERED)
    world.git(repo, "mv", "docs/doc003-y.md", "docs/doc009-y.md")
    said = world.tessr(repo, "check")
    assert said.code == 1 and "E-ENTRY-NAME" in words(said), words(said)
    world.git(repo, "mv", "docs/doc009-y.md", "docs/queue.md")
    ok(world.tessr(repo, "check"), "check")
    assert "docs/queue.md" in ok(world.tessr(repo, "brief", "DOC-3"), "brief").out


@pytest.mark.parametrize("name", ["DOC-3.md", "doc003-y.md"], ids=["read by the template", "read by the declaration"])
def test_a_number_read_in_a_name_is_still_read_once_the_registry_is_one_file(world, name):
    # refs: AC-670
    repo = local_repo_with(world, {f"docs/adr/{name}": "# Y\n"}, DECLARED % ("DOC", "docs/adr") + NUMBERED)
    assert bound(world, repo, "refs/tessera/alloc/d") == {3: name}, "the premise"
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace('"directory"', '"file"').replace(
        '"docs/adr"', '"docs/all.md"').replace(NUMBERED, "") + '\n[registries.d.rows]\non = "heading"\nlevel = 2\n'
        'syntax = "{id} \u2014 {title}"\n')
    write_lf(repo / "docs/all.md", "# All\n\n## DOC-3 \u2014 Y\n\nIts text.\n")
    world.git(repo, "rm", "-q", f"docs/adr/{name}")
    world.commit_all(repo, "one file for all")
    ok(world.tessr(repo, "check"), "check")


@pytest.mark.parametrize(("held", "stored"), [
    (("DOC-004-queue.md",), ""), (("0004-queue.rst",), ""), (("archive/004-queue.md",), 'candidates = "named"\n'),
    (("004-x.md", "004-y.md"), 'exclude = ["004-*.md"]\n'), (("img-4.png",), None),
    (("DOC-004-queue.md", "0004-queue.rst"), ""), (("x-4.md", "DOC-004-queue.md", "0004-queue.rst"), "")],
    ids=["a style not read", "not markdown", "outside the naming", "two excluded", "an image", "two files",
         "three files"])
def test_a_mint_passes_over_a_number_that_a_file_of_the_folder_holds(world, held, stored):
    # refs: AC-671
    remote, a = three(world)
    config = configured(a, STORED, STORED + (stored or ""))
    land(world, a, "a file holds 4", {**config, **{f"docs/adr/{name}": "# Queue\n" for name in held}})
    said = ok(world.tessr(a, "mint", "adr", "Search"), "mint")
    assert said.out.startswith("DOC-4\t" if stored is None else "DOC-5\t"), words(said)
    assert words(said).count("DOC-4 is not given: ") == (stored is not None), words(said)
    if stored is not None:
        *others, last = [f"docs/adr/{name}" for name in sorted(held)]
        holders = f"{', '.join(others)} and {last}" if others else last
        holding = "holds it in its name" if len(held) == 1 else "hold it in their names"
        assert f"DOC-4 is not given: {holders} {holding}" in words(said), words(said)


@pytest.mark.parametrize("act", ["adoption", "commit hook", "validation", "Local mode"])
def test_every_act_passes_over_it(world, act):
    # refs: AC-671
    if act == "Local mode":
        a = remote = local_repo_with(world, {"docs/adr/001-a.md": "# A\n", "docs/adr/002-b.md": "# B\n",
                                             "docs/adr/003-c.md": "# C\n", QUEUE: "# Queue\n"}, REGISTRIES)
        assert mint(world, a, "Search") == ["DOC-5"]
        return
    remote, a = three(world)
    land(world, a, "a file holds 4", {QUEUE: "# Queue\n",
                                      **configured(a, "", "\n[policy]\nadopt_on_commit = true\n" if act == "commit hook" else "")})
    if act == "validation":
        world.git(a, "switch", "-qc", "work")
        ok(world.tessr(a, "mint", "adr", "--provisional", "Drafted"), "a draft")
        world.commit_all(a, "a draft")
        planned = ok(world.tessr(a, "sync", "--plan"), "the plan")
        assert "DOC-5" in planned.out and "DOC-4\t" not in planned.out, planned.out
        ok(world.tessr(a, "sync"), "sync")
    else:
        write_lf(a / "docs/adr/loose.md", "# Loose\n")
        if act == "adoption":
            assert "DOC-5\tdocs/adr/loose.md" in ok(world.tessr(a, "adopt", "docs/adr/loose.md", "--plan"), "the plan").out
            ok(world.tessr(a, "adopt", "docs/adr/loose.md"), "adopt")
        else:
            ok(world.tessr(a, "setup", "hooks"), "the hook")
            world.git(a, "add", "docs/adr/loose.md")
            world.git(a, "commit", "-q", "-m", "a loose document")
    assert set(bound(world, remote, ADR)) == {1, 2, 3, 5}


def test_a_thousand_numbered_files_cost_a_mint_no_git_process(world, tmp_path):
    # refs: AC-671
    asked = []
    for count in (20, 1000):
        seed, remote = world.repo(f"seed-{count}"), world.bare(f"remote-{count}")
        world.write_config(seed, REGISTRIES)
        for number in range(1, count + 1):
            write_lf(seed / f"docs/adr/{number:03}-x.md", f"# X {number}\n")
        world.commit_all(seed, "numbered files")
        world.git(seed, "push", "-q", str(remote), "HEAD:main")
        clone = world.clone(remote, f"clone-{count}")
        ok(world.tessr(clone, "setup", "converge"), "converge")
        trace = tmp_path / f"trace-{count}"
        world.stop_all()
        counted = {"GIT_TRACE2_EVENT": str(trace), **one_start(tmp_path / f"one-start-{count}")}
        said = ok(world.tessr(clone, "mint", "adr", "Queue", env=counted), "mint")
        ok(world.tessr(clone, "system", "engine", "stop"), "stop")
        assert said.out == f"DOC-{count + 1}\tdocs/adr/{count + 1:03}-queue.md\n"
        events = map(json.loads, trace.read_text("utf-8").splitlines())
        asked.append(Counter(event["name"] for event in events if event["event"] == "cmd_name"))
    assert asked[0]["push"] == 1, "the premise: the trace saw the mint"
    assert asked[0] == asked[1]


@pytest.mark.parametrize(("stored", "greatest"), [("", 5), (NUMBERED, 9)], ids=["the template alone", "numbered"])
def test_a_number_held_hides_no_landed_one(world, stored, greatest):
    # refs: AC-671
    remote, a = three(world)
    land(world, a, "by hand", {"docs/adr/DOC-004-q.md": "# Q\n", "docs/adr/005-hand.md": "# Hand\n",
                               "docs/adr/doc009-z.md": "# Z\n", **configured(a, STORED, STORED + stored)})
    said = world.tessr(a, "mint", "adr", "x")
    assert said.code == 1 and f"error[E-ALLOC-LANDED]: {ADR}: DOC-{greatest} landed on" in said.err, words(said)
    assert max(bound(world, remote, ADR)) == 3


@pytest.mark.parametrize("committed", [True, False], ids=["committed", "not committed"])
def test_a_file_of_the_branch_holds_its_number_and_stops_no_mint(world, committed):
    # refs: AC-671
    _, a = three(world)
    world.git(a, "switch", "-qc", "work")
    for name in ("004-mine.md", "009-mine.md"):
        write_lf(a / "docs/adr" / name, "# Mine\n")
    if committed:
        world.git(a, "add", "docs/adr")
        world.git(a, "commit", "-q", "--no-verify", "-m", "two files of the branch")
    said = ok(world.tessr(a, "mint", "adr", "Search"), "mint")
    assert said.out.startswith("DOC-5\t") and "DOC-4 is not given: docs/adr/004-mine.md holds it in its name" in words(said)


@pytest.mark.parametrize("moved", [True, False], ids=["its file lost its name", "it is where it was"])
def test_a_claim_stands_while_its_file_bears_the_number(world, moved):
    # refs: AC-671
    """Before the push of the adoption of `005-a.md`, `005-b.md` lands beside it."""
    remote, a = intact(world)
    claimed = "docs/adr/005-a.md"
    land(world, a, "DOC-5 by hand", {claimed: "# A\n\nIts text.\n"})
    fresh = world.clone(remote, "fresh")
    if moved:
        world.git(a, "mv", claimed, "docs/adr/a.md")
    write_lf(a / "docs/adr/005-b.md", "# B\n\nAnother text.\n")
    late = world.commit_all(a, "another file states 5")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/late")
    ran = raced(world, fresh, remote, "adopt", claimed, at="push", steps=[["update-ref", "refs/heads/main", late]])
    assert ran.acted and (ran.result.code, "error[E-ALLOC-LANDED]" in ran.result.err) == (int(moved), moved), words(ran.result)


def test_a_file_that_lands_between_the_fetch_and_the_push_holds_its_number(world):
    # refs: AC-671
    remote, a = intact(world)
    fresh = world.clone(remote, "fresh")
    write_lf(a / "docs/adr/0005-queue.rst", "Queue\n")
    late = world.commit_all(a, "a file holds 5")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/late")
    ran = raced(world, fresh, remote, "mint", "adr", "x", at="push", steps=[["update-ref", "refs/heads/main", late]])
    assert ran.acted and ran.result.code == 1, words(ran.result)
    assert world.git(fresh, "status", "--porcelain", "--untracked-files=all") == "", "a file was written"
    assert mint(world, fresh, "x") == ["DOC-6"]
