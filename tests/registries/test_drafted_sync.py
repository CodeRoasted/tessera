"""AC-454: `tessr sync` records the drafted acts of the Default branch once, in the order of their lines, and its plan
ends with a digest that `--digest` applies or refuses (ADR-34.2.9).

Every clause runs the CLI on AC-453's repository (`support.drafted.drafted_fixture`), once a branch holding its lines
has landed on `main`. What a sync records is read from its Ledger commit; what a refusal leaves, from every ref and
file of the clone and of the remote."""

from __future__ import annotations

import os

import pytest

from support.drafted import (DECISIONS_REF, LEXICON_REF, drafted_fixture, every_ref, findings, moves_lines, second)
from support.paste import paste_defects
from support.restore import land, names, refused
from support.view import ok
from support.world import run_bounded, write_lf


def landed(world, a) -> None:
    """A branch holding three drafted acts of `decisions` and one of `lexicon`, merged into `main` and pushed."""
    world.git(a, "checkout", "-q", "-b", "endings")
    for argv in (("retire", "DEC-3", "--force"), ("retire", "DEC-4", "--by", "DEC-5"), ("ledger", "restore", "DEC-2"),
                 ("retire", "--name", "Door")):
        ok(world.tessr(a, *argv), " ".join(argv))
    world.commit_all(a, "endings")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--no-edit", "endings")
    world.git(a, "push", "-q", "origin", "main")


LINES = ["retire\tDEC-3\t0", "retire\tDEC-4\t0\tDEC-5", "restore\tDEC-2\t1", "retire-name\tDoor\t0"]


def test_ac454_the_plan_lists_each_act_in_order_writes_nothing_and_ends_with_a_digest(world):
    remote, a = drafted_fixture(world)
    landed(world, a)
    before = every_ref(world, remote, a)
    plan = ok(world.tessr(a, "sync", "--plan", "--json"), "sync --plan").json()
    assert [item["line"] for item in plan["acts"]] == LINES, plan["acts"]
    assert every_ref(world, remote, a) == before and moves_lines(a) == LINES
    text = ok(world.tessr(a, "sync", "--plan"), "sync --plan text").out.splitlines()
    assert text[-1] == f"digest {plan['digest']}", text


def test_ac454_sync_writes_one_commit_per_registry_in_line_order_and_deletes_only_its_lines(world):
    remote, a = drafted_fixture(world)
    landed(world, a)
    moves = (a / ".tessera/moves").read_bytes()
    (a / ".tessera/moves").write_bytes(b"# kept\n" + moves)
    before = findings(world, a, "--tree", "default")
    heads = {ref: world.git(a, "rev-parse", ref) for ref in (DECISIONS_REF, LEXICON_REF)}
    synced = ok(world.tessr(a, "sync"), "sync")
    for ref, op in ((DECISIONS_REF, "retire 3\nretire 4\nsupersede 4 DEC-5\nrestore 2\n"),
                    (LEXICON_REF, "retire-name 1 Door\n")):
        assert world.git(a, "rev-list", f"{heads[ref]}..{ref}").splitlines() == [world.git(a, "rev-parse", ref)], ref
        assert world.ledger_file(a, ref, "op") == op, ref
    assert (a / ".tessera/moves").read_bytes() == b"# kept\n", "the lines it recorded, and no other byte, deleted"
    assert all(f"recorded {line}" in synced.out for line in LINES), synced.out
    assert findings(world, a, "--tree", "default") == before
    heads = {ref: world.git(a, "rev-parse", ref) for ref in (DECISIONS_REF, LEXICON_REF)}
    again = ok(world.tessr(a, "sync"), "second sync")
    assert {ref: world.git(a, "rev-parse", ref) for ref in heads} == heads, again.out


def test_ac454_a_sync_that_wrote_the_moves_file_ends_with_its_commit_and_landing(world):
    """The lines a sync deletes leave `.tessera/moves` changed in the working tree: its last line is the `next:` that
    commits the file and pushes it, which runs pasted whole and leaves the tree clean; a sync that writes no line of the
    file prints no `next:`, and its JSON's `"next"` is null."""
    remote, a = drafted_fixture(world)
    landed(world, a)
    synced = ok(world.tessr(a, "sync", "--json"), "sync").json()
    line = 'git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves && git push origin main'
    assert synced["next"] == line, f"the next of a sync that deleted {len(synced['deleted_lines'])} lines: {synced}"
    assert paste_defects(line) == [], line
    world.git(a, "checkout", "-q", "--", ".tessera/moves")
    printed = ok(world.tessr(a, "sync"), "the same deletion, printed").out.splitlines()
    assert printed[-1] == f"next: {line}", printed
    ran = run_bounded(["sh", "-c", line], cwd=a, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert world.git(a, "status", "--porcelain") == "" and world.git(remote, "rev-parse", "main") == world.git(
        a, "rev-parse", "HEAD"), "the next committed and pushed every change the sync made"
    again = ok(world.tessr(a, "sync", "--json"), "a sync that writes nothing").json()
    assert again["next"] is None, again
    assert "next:" not in ok(world.tessr(a, "sync"), "printed").out, "a sync that writes nothing names no commit"
    write_lf(a / ".tessera/moves", "retire\tDEC-3\t0\n")
    untracked = ok(world.tessr(a, "sync", "--json"), "an inert line of a file git never tracked").json()
    assert (untracked["deleted_lines"], untracked["next"]) == ([{"line": "retire\tDEC-3\t0"}], None), \
        f"a file git never tracked, deleted whole, leaves nothing to commit: {untracked}"
    assert world.git(a, "status", "--porcelain") == ""


def test_ac454_a_line_another_clone_recorded_is_deleted_with_no_ledger_commit_and_inert(world):
    remote, a = drafted_fixture(world)
    landed(world, a)
    b = second(world, remote)
    ok(world.tessr(a, "sync"), "sync in A")
    assert moves_lines(b) == LINES
    head = world.git(remote, "rev-parse", "refs/tessera/alloc/decisions")
    ok(world.tessr(b, "sync"), "sync in B")
    assert world.git(remote, "rev-parse", "refs/tessera/alloc/decisions") == head and moves_lines(b) == []
    world.git(b, "checkout", "-q", "--", ".tessera/moves")
    assert findings(world, b) == [], "inert in a tree that still holds them"


def test_ac454_the_plan_names_a_line_another_clone_recorded_as_the_sync_that_deletes_it_does(world):
    """A line of the working tree's Moves file that another clone's sync recorded: `tessr sync --plan` lists it as
    `would delete drafted line <line> (recorded)`, the words the applied sync then prints with `deleted`."""
    remote, a = drafted_fixture(world)
    landed(world, a)
    b = second(world, remote)
    ok(world.tessr(a, "sync"), "sync in A")
    plan = ok(world.tessr(b, "sync", "--plan"), "sync --plan in B").out.splitlines()
    synced = ok(world.tessr(b, "sync"), "sync in B").out.splitlines()
    assert [line for line in plan if line.startswith("would delete")] == [
        f"would delete drafted line {line} (recorded)" for line in LINES], "\n".join(plan)
    assert [line for line in synced if line.startswith("deleted")] == [
        f"deleted drafted line {line} (recorded)" for line in LINES], "\n".join(synced)


def test_ac454_a_retirement_and_its_restore_landed_together_are_each_recorded_once(world):
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "retire", "--name", "Door"), "retire Door")
    ok(world.tessr(a, "ledger", "restore", "--name", "Door"), "restore Door")
    assert moves_lines(a) == ["retire-name\tDoor\t0", "restore-name\tDoor\t1"]
    land(world, a, "Door retired and restored")
    before = findings(world, a, "--tree", "default")
    b = second(world, remote)
    ok(world.tessr(a, "sync"), "first sync")
    assert world.ledger_file(a, LEXICON_REF, "op") == "retire-name 1 Door\nrestore-name 1 Door\n"
    assert names(world, a)["Door"][1] == "active", names(world, a)
    for count in (2, 3):
        head = world.git(remote, "rev-parse", "refs/tessera/alloc/lexicon")
        ok(world.tessr(b, "sync"), f"sync {count}")
        world.git(b, "checkout", "-q", "--", ".tessera/moves")
        assert world.git(remote, "rev-parse", "refs/tessera/alloc/lexicon") == head
        assert findings(world, b, "--tree", "default") == before


def test_ac454_a_branch_records_none_of_its_own_endings(world):
    remote, a = drafted_fixture(world)
    world.git(a, "checkout", "-q", "-b", "endings")
    ok(world.tessr(a, "retire", "DEC-3", "--force"), "retire DEC-3")
    head = world.git(a, "rev-parse", DECISIONS_REF)
    ok(world.tessr(a, "sync"), "sync on the branch")
    assert world.git(a, "rev-parse", DECISIONS_REF) == head and moves_lines(a) == ["retire\tDEC-3\t0"]


def test_ac454_the_digest_applies_its_plan_and_a_mint_meanwhile_refuses_it_moved(world):
    remote, a = drafted_fixture(world)
    landed(world, a)
    digest = ok(world.tessr(a, "sync", "--plan", "--json"), "plan").json()["digest"]
    b = second(world, remote)
    assert ok(world.tessr(b, "sync", "--plan", "--json"), "plan in B").json()["digest"] == digest, \
        "two clones of one tree and one Ledger print one digest"
    ok(world.tessr(b, "mint", "decisions", "Six"), "mint in B")
    before = every_ref(world, remote, a), (a / ".tessera/moves").read_bytes()
    refused(world.tessr(a, "sync", "--digest", digest, "--json"), "E-SYNC-MOVED")
    assert (every_ref(world, remote, a), (a / ".tessera/moves").read_bytes()) == before
    moved = ok(world.tessr(a, "sync", "--plan", "--json"), "plan again").json()["digest"]
    ok(world.tessr(b, "retire", "DEC-1", "--force", "--now"), "an act in B that changes no line of the plan")
    refused(world.tessr(a, "sync", "--digest", moved, "--json"), "E-SYNC-MOVED")
    fresh = ok(world.tessr(a, "sync", "--plan", "--json"), "plan again").json()["digest"]
    ok(world.tessr(a, "sync", "--digest", fresh), "sync --digest")
    assert moves_lines(a) == []


def test_ac454_a_recorded_restore_removes_the_successor_its_retirement_named(world):
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "retire", "DEC-4", "--by", "DEC-5", "--now"), "retire DEC-4 --now")
    ok(world.tessr(a, "ledger", "restore", "DEC-4"), "restore DEC-4, drafted")
    land(world, a, "DEC-4 restored")
    ok(world.tessr(a, "sync"), "sync")
    assert world.ledger_file(a, DECISIONS_REF, "op") == "restore 4\n"
    assert "4\t" not in [line[:2] for line in (world.ledger_file(a, DECISIONS_REF, "superseded") or "").splitlines()]


def test_a_sync_rewrites_every_citation_of_its_grant_in_a_file_that_is_not_utf_8_too(world):
    # refs: ADR-26.2.7
    """The plan lists the Citation in the latin-1 file, so the sync that grants the number rewrites it there, every
    other byte kept, and in the files after it."""
    remote, a = drafted_fixture(world)
    drafted = ok(world.tessr(a, "mint", "decisions", "Six", "--provisional", "--json"), "a draft").json()["id"]
    for name in ("a.md", "z.md"):
        write_lf(a / name, f"See {drafted}.\n")
    (a / "latin.md").write_bytes(b"caf\xe9: see " + drafted.encode("ascii") + b".\n")
    world.git(a, "add", "a.md", "latin.md", "z.md")
    planned = ok(world.tessr(a, "sync", "--plan"), "the plan")
    assert all(f"{name}:1:" in planned.out for name in ("a.md", "latin.md", "z.md")), planned.out
    synced = world.tessr(a, "sync")
    read = {name: (a / name).read_bytes() for name in ("a.md", "latin.md", "z.md")}
    assert read == {"a.md": b"See DEC-6.\n", "latin.md": b"caf\xe9: see DEC-6.\n", "z.md": b"See DEC-6.\n"}, (
        f"exit {synced.code}: {synced.err[-200:]}")
    assert synced.code == 0, synced.err


@pytest.mark.parametrize("odd", [b"caf\xe9", b"\xed\xa0\x80", b"\xe2\x82", b"\xf0\x9f\x98", b"\xc0\xaf", b"\x80\x80",
                                 "\U0001f600".encode() + b"\xff", "\ufffd".encode()],
                         ids=["latin-1", "surrogate", "cut at 3", "cut at 4", "overlong", "continuations", "emoji", "U+FFFD"])
def test_a_sync_keeps_every_byte_around_a_citation_and_in_a_link_s_fragment(world, odd):
    # refs: ADR-26.2.7
    remote, a = drafted_fixture(world)
    drafted = ok(world.tessr(a, "mint", "decisions", "Six", "--provisional", "--json"), "a draft").json()["id"]
    text = (odd + b" DRAFT " + odd + b" DRAFT\n[" + odd + b"](docs/decisions/DRAFT.md#a" + odd + b"z) DRAFT " + odd + b"\n")
    (a / "odd.md").write_bytes(text.replace(b"DRAFT", drafted.encode("ascii")))
    world.git(a, "add", "odd.md")
    ok(world.tessr(a, "sync"), "sync")
    assert (a / "odd.md").read_bytes() == text.replace(b"DRAFT", b"DEC-6")


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="a mode that forbids reading, which root ignores")
def test_a_file_to_rewrite_that_cannot_be_read_stops_the_sync_before_any_grant(world):
    # refs: ADR-26.2.7
    remote, a = drafted_fixture(world)
    drafted = ok(world.tessr(a, "mint", "decisions", "Six", "--provisional", "--json"), "a draft").json()["id"]
    files = [a / name for name in ("a.md", "b.md")]
    for file in files:
        file.write_bytes(b"\xe9 " + drafted.encode("ascii") + b"\n")
    world.git(a, "add", "a.md", "b.md")
    before = world.remote_refs(remote)
    files[1].chmod(0)
    stopped = world.tessr(a, "sync")
    files[1].chmod(0o644)
    assert stopped.code != 0 and world.remote_refs(remote) == before, stopped.err
    ok(world.tessr(a, "sync"), "sync again")
    assert [file.read_bytes() for file in files] == [b"\xe9 DEC-6\n"] * 2
