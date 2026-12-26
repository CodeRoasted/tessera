"""Refs that hold no Ledger, no floor and no witness (ADR-1.2, ADR-29.2.4): whoever may push chooses the object of a ref and
each byte of its files. Each command answers as over a plain commit of the default branch at the same ref."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.lacking import emptied, ended, loose
from support.recording_git import recorded, recording
from support.straycopy import (ALLOC, BASE, CHECK, CONVERGE, DEC, FETCH, HEAD, MINT, NOTES, OTHER, REGRESSED, Stray, answer, local,
                               nexts, refused_at, stray)
from support.straycopy import withdrawn as withdrawn_dec
from support.unfetched import declared
from support.world import run_bounded, write_lf

SYNC, STATUS = ("sync", "--plan"), ("status",)
RESET, PURGE = ("ledger", "reset", "dec", "--plan"), ("ledger", "purge", "rulings", "--plan")
READ_BY_PLANS = (FETCH, CHECK, STATUS, SYNC, RESET, PURGE, MINT, CONVERGE)
LONG = b"9" * 4400
"""More digits than Python reads as one number."""
BLOB = b"0" * 40


def withdrawn(world) -> Stray:
    """`rulings` retired whole and no longer declared: what a purge can plan."""
    s = stray(world)
    s.ok(s.author, "retire", "--now", "RLG-1", "--force", "--reason", "done")
    s.land(HEAD + DEC, {"docs/rulings/RLG-1.md": None}, "Withdraw the rulings")
    s.ok(s.early, *FETCH)
    return s


def written(s: Stray, base: str, files: dict[str, bytes]) -> str:
    """A commit with no parent in the store: the files of the commit `base`, `files` in the place of its own."""
    def git(*argv: str, data: bytes = b"") -> str:
        return run_bounded(["git", *argv], cwd=s.store, env=s.world.env, input=data, capture_output=True,
                           check=True).stdout.decode("ascii").strip()

    tree = {name: line.split()[2] for line, name in (row.split("\t") for row in git("ls-tree", base).splitlines())} if base else {}
    tree.update((name, git("hash-object", "-w", "--stdin", data=data)) for name, data in files.items())
    listed = "".join(f"100644 blob {oid}\t{name}\n" for name, oid in sorted(tree.items())).encode("ascii")
    return git("commit-tree", git("mktree", data=listed), "-m", "Pushed by hand")


def as_a_commit(s: Stray, ref: str, value: str) -> None:
    """`READ_BY_PLANS` over `value` at `ref`, against the same over a plain commit there."""
    plain = s.world.git(s.store, "rev-parse", "main")
    answers = []
    for held in (plain, value):
        s.world.git(s.store, "update-ref", ref, held)
        answers.append(s.answers(s.early, *READ_BY_PLANS))
    assert answers[1] == answers[0]
    assert s.world.git(s.store, "rev-parse", ref) == value, "it is left untouched"


@pytest.mark.parametrize("what", ["a tag", "a tree", "a blob"])
@pytest.mark.parametrize("ref", [ALLOC + "dec-bak", "refs/tessera/floor/ZZZ", "refs/tessera/reset/dec/7", "refs/tessera/cleared"])
def test_an_object_of_another_kind_answers_as_a_commit(world, ref, what):
    # refs: AC-draft-5339d3-1, ADR-1.2, ADR-13.2
    s = withdrawn(world)
    plain = world.git(s.remote, "rev-parse", "main")
    as_a_commit(s, ref, {"a tag": lambda: s.tagged(plain),
                         "a tree": lambda: world.git(s.remote, "rev-parse", f"{s.head}^{{tree}}"),
                         "a blob": lambda: world.git(s.remote, "rev-parse", f"{s.head}:registry")}[what]())


BEYOND = {"counter": b"9\n", "entries": b"9\tactive\tDEC-9.md\t" + BLOB + b"\n", "granted": b"9\t2026-01-01\n"}
LEDGERS = {"a counter of 4400 digits": {"counter": LONG + b"\n"},
           "a counter that is no UTF-8": {"counter": b"\xff\n"},
           "a row of 4400 digits": {"entries": LONG + b"\tactive\tDEC-4.md\t" + BLOB + b"\n"},
           "rows that are no UTF-8": {"entries": b"9\tactive\t\xff.md\t" + BLOB + b"\n"},
           "an epoch of 4400 digits": {"epoch": LONG + b"\n"},
           "a grant day of 4400 digits": {"granted": LONG + b"\t2026-01-01\n"},
           "prefixes that are no UTF-8": {"prefixes": b"\xff\n"},
           "a key that is no UTF-8": {"registry": b"\xff\n"},
           "a draft given no number": {"map": b"draft\tDEC-draft-aaaaaa-1\tDEC-x\n"},
           "a draft given 4400 digits": {"map": b"draft\tDEC-draft-aaaaaa-1\tDEC-" + LONG + b"\n"}}


@pytest.mark.parametrize("what", LEDGERS)
def test_a_ledger_whose_bytes_do_not_read_answers_as_a_commit(world, what):
    # refs: ADR-1.2, ADR-34.2.5
    """The files are those of a Ledger that gave `DEC-9`, far beyond the remote's, but for one."""
    s = withdrawn(world)
    as_a_commit(s, ALLOC + "dec-bak", written(s, s.head, {**BEYOND, **LEDGERS[what]}))


def test_the_ledger_those_files_are_taken_from_reads(world):
    # refs: ADR-2.2
    """The control: with every file whole, it is a copy, and its number counts."""
    s = withdrawn(world)
    s.put("dec-bak", written(s, s.head, {**BEYOND, "map": b"draft\tDEC-draft-aaaaaa-1\tDEC-9\n"}))
    s.ok(s.early, *FETCH)
    assert [(one["of"], one["counter"], one["contained"]) for one in s.copies(s.early)] == [("dec", 9, False)]


@pytest.mark.parametrize("files", [{"prefix": b"ZZZ\n", "counter": LONG + b"\n"}, {"prefix": b"\xff\n", "counter": b"3\n"},
                                   {"prefix": b"ZZZ\n", "counter": b"3\n", "purged": b"\xff\n"}],
                         ids=["4400 digits", "a prefix that is no UTF-8", "a purge that is no UTF-8"])
def test_a_floor_whose_bytes_do_not_read_fails_no_command_for_a_defect(world, files):
    # refs: ADR-13.2, ADR-29.2.4
    s = withdrawn(world)
    world.git(s.remote, "update-ref", "refs/tessera/floor/ZZZ", written(s, "", files))
    found = s.answers(s.early, *READ_BY_PLANS)
    assert {argv: said for argv, said in found.items() if said[0] == 2 or "E-ENGINE-INTERNAL" in str(said)} == {}


def test_a_commit_that_is_no_ledger_takes_no_prefix(world):
    # refs: ADR-1.2
    """At the declared key `notes`, a commit whose `prefixes` file alone reads, and names the prefix of `plans`, which has no
    Ledger yet."""
    s = stray(world)
    s.land(BASE + NOTES + declared("plans", "PLN"), {}, "Declare the notes and the plans")
    commands = (FETCH, CHECK, MINT, OTHER, ("mint", "notes", "x"), ("mint", "plans", "x"), CONVERGE)
    answers = []
    for held in (world.git(s.remote, "rev-parse", "main"), written(s, "", {"prefixes": b"PLN\n"})):
        s.put("notes", held)
        answers.append(s.answers(s.early, *commands))
    assert answers[1] == answers[0]
    assert answers[1][MINT] == answers[1][OTHER] == (0, []), answers[1]


@pytest.mark.parametrize("what", ["a tree", "a tag of a tree", "a blob"])
def test_the_way_out_of_what_leads_to_no_commit_at_a_declared_key_is_its_deletion(world, what):
    # refs: ADR-1.2, UGD-16.2
    s = stray(world)
    s.land(BASE + NOTES, {}, "Declare the notes")
    held = world.git(s.remote, "rev-parse", f"{s.head}^{{tree}}" if "tree" in what else f"{s.head}:registry")
    value = s.put("notes", s.tagged(held) if "tag" in what else held)
    line = s.deletion("notes", value)
    write_lf(s.early / "docs/dec/loose.md", "# Loose\n\nA text.\n")
    s.ok(s.early, *FETCH)
    for argv in (("mint", "notes", "x"), CHECK, SYNC, ("adopt", "docs/dec/loose.md", "--plan")):
        result = s.run(s.early, *argv)
        assert answer(result) == (1, [(REGRESSED, ALLOC + "notes")]), f"{argv}: {result.out}{result.err}"
        following, = nexts(result)
        assert line in following and "ledger reset" not in following, f"{argv}: {following}"
    assert s.answers(s.early, MINT, OTHER) == {MINT: (0, []), OTHER: (0, [])}
    s.printed(s.early, line)
    s.ok(s.early, *CONVERGE, "--new-ledger", "notes")
    assert s.given(s.early, "notes") == "NOTE-1"


DELETES = ("--force-with-lease", "update-ref -d", f" :{ALLOC}")
"""What a printed deletion of a ref holds, in either mode."""


@pytest.mark.parametrize("held", ["a tag, its commit gone", "a tag, its commit unreadable", "a commit, gone",
                                  "a commit, unreadable"])
@pytest.mark.parametrize("engine", ["one that read it before", "a new one"])
def test_a_ledger_that_the_clone_cannot_read_is_never_said_to_be_deleted(world, held, engine):
    # refs: ADR-1.2, ADR-29.2.5
    """The ref of `dec` leads to its Ledger's head on the remote. What this clone lost says nothing of what the ref leads to."""
    s = stray(world)
    value = s.put("dec", s.tagged(s.head) if "tag" in held else s.head)
    repo = s.clone("new")
    s.run(repo, *FETCH)
    assert world.git(repo, "rev-parse", "refs/tessera/fetched/origin/dec") == value
    if engine == "a new one":
        ended(world, repo)
    lost = loose(world, repo / ".git")[s.head]
    lost.unlink() if "gone" in held else emptied(lost)
    said = {}
    for argv in (RESET, CHECK, MINT, ("mint", "dec", "x", "--plan"), OTHER, ("ledger", "purge", "dec", "--plan"), SYNC, STATUS, FETCH):
        result = s.run(repo, *argv)
        said[argv] = result.out + result.err
        assert s.at("dec") is not None, argv
    assert {argv: text for argv, text in said.items() if any(one in text for one in DELETES)} == {}


def test_a_deletion_is_not_printed_again_once_the_copy_s_commit_is_lost(world):
    # refs: ADR-1.2, ADR-29.2.5
    """One engine answers both plans, so it remembers what it read of the copy."""
    s = local(world)
    copy = s.put("dec-bak", s.rootless(s.head))
    purge = ("ledger", "purge", "dec-bak", "--plan")
    refused_at(s, s.author, [purge], ALLOC + "dec-bak", s.choice("dec-bak", copy))
    loose(world, s.author / ".git")[copy].unlink()
    result = s.run(s.author, *purge)
    assert result.code == 2 and "error[E-GIT]" in result.err, result.out + result.err
    assert not any(one in result.err for one in DELETES), result.err


def test_the_purge_of_a_ledger_whose_ref_is_a_tag_of_its_head_is_applied(world):
    # refs: ADR-13.2
    s = stray(world)
    last = withdrawn_dec(s)
    s.put("dec-bak", None)
    s.put("dec", s.tagged(last))
    purge = ("ledger", "purge", "dec")
    repo = s.clone("new")
    digest = s.ok(repo, *purge, "--plan", "--json").json()["digest"]
    s.ok(repo, *purge, "--confirm", "dec", "--digest", digest)
    assert s.at("dec") is None
    assert world.ledger_file(s.remote, "refs/tessera/floor/DEC", "counter") == "3\n"


def test_a_ref_that_holds_no_ledger_costs_a_mint_no_git_process(world):
    # refs: ADR-1.2, AC-475
    """The clone gave the last number, and so pushes first: it keeps its own id, so nothing here is a copy of a template."""
    world.templates = None
    s = stray(world)

    def cost(name: str, repo: Path) -> int:
        s.ok(repo, *FETCH)
        s.ok(repo, *MINT)  # what a first mint after a fetch settles is paid
        s.ok(repo, "system", "engine", "stop")
        env, log = recording(world, name)
        result = world.tessr(repo, *MINT, env=env)
        assert result.code == 0, result.out + result.err
        s.ok(repo, "system", "engine", "stop")
        return len(recorded(log))

    bare = cost("without", s.author)
    s.put("junk", world.git(s.remote, "rev-parse", "main"))
    assert cost("beside", s.author) <= bare
