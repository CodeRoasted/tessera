"""AC-453: an act that ends or rebinds what a citation means writes a line of the Moves file by default, read as made
in every tree that holds it, and `--now` writes the Ledger at once (ADR-34.2.9, UG-3.1).

Every clause runs the CLI on AC-453's repository (`support.drafted.drafted_fixture`). What an act must leave untouched
is read from every ref of the clone and of the remote, never from its own words; what it records, from the Ledger."""

from __future__ import annotations

from support.drafted import (DECISIONS_REF, LEXICON_REF, drafted_fixture, ended_names, every_ref, findings,
                             moves_lines, rows, second, state_of)
from support.restore import land, names, refused
from support.view import ok
from support.world import write_lf


def test_ac453_each_act_writes_one_line_names_its_generation_and_leaves_every_ref_unchanged(world):
    remote, a = drafted_fixture(world)
    rows(a, "Gate | Door", "Wall | ")
    land(world, a, "Fence removed from its row")
    before = every_ref(world, remote, a)
    world.git(a, "mv", "docs/decisions/DEC-1.md", "docs/decisions/one.md")
    write_lf(a / "docs/decisions/one.md", "# DEC-1 — Decision 1\n\nBody, edited.\n")
    acts = [(("retire", "DEC-3", "--force"), "retire\tDEC-3\t0"),
            (("retire", "DEC-4", "--by", "DEC-5"), "retire\tDEC-4\t0\tDEC-5"),
            (("retire", "--name", "Gate"), "retire-name\tGate\t0"),
            (("retire", "--name", "Fence", "--release"), "retire-name\tFence\t0"),
            (("relink", "DEC-1", "docs/decisions/one.md"), "relink\tDEC-1\tdocs/decisions/one.md"),
            (("ledger", "restore", "DEC-2"), "restore\tDEC-2\t1"),
            (("ledger", "restore", "DEC-3"), "restore\tDEC-3\t1")]
    for argv, line in acts:
        result = ok(world.tessr(a, *argv), " ".join(argv))
        assert line in moves_lines(a), f"{argv}: {moves_lines(a)}"
        assert "(not committed)" in result.out, result.out
        assert every_ref(world, remote, a) == before, f"{argv} moved a ref"
    assert "release-name\tFence\t1" in moves_lines(a), moves_lines(a)
    assert len(moves_lines(a)) == 8, moves_lines(a)


def test_ac453_a_line_is_read_as_made_in_the_trees_that_hold_it_and_nowhere_else(world):
    remote, a = drafted_fixture(world)
    rows(a, "Gate | Door", "Wall | ")
    land(world, a, "Fence removed from its row")
    for argv in (("retire", "DEC-3", "--force", "--reason", "obsolete"), ("retire", "DEC-4", "--by", "DEC-5"),
                 ("retire", "--name", "Gate"), ("retire", "--name", "Fence", "--release"), ("ledger", "restore", "DEC-2")):
        ok(world.tessr(a, *argv), " ".join(argv))

    def read(*tree: str) -> tuple:
        retired = state_of(world, a, "DEC-3", *tree)
        return (retired["state"] + (f" {retired['reason']}" if retired.get("reason") else ""),
                state_of(world, a, "DEC-4", *tree).get("superseded_by"),
                state_of(world, a, "DEC-2", *tree)["state"], ended_names(world, a, "LEX-1", *tree),
                ended_names(world, a, "LEX-2", *tree))

    made = ("retired obsolete", [{"address": "DEC-5", "title": "Decision 5", "state": "bound"}], "bound",
            ['  "Gate" · retired'], ['  "Fence" · released'])
    assert read() == made, read()
    world.git(a, "add", "-A")
    assert read("--tree", "staged") == made, read("--tree", "staged")
    world.git(a, "commit", "-q", "-m", "drafted acts")
    assert read("--tree", "HEAD") == made, read("--tree", "HEAD")
    assert findings(world, a, "--tree", "HEAD") == [], findings(world, a, "--tree", "HEAD")
    assert read("--tree", "default") == ("bound", None, "retired", [], []), read("--tree", "default")


def test_ac453_the_hook_passes_a_commit_of_drafted_lines_and_counts_them_in_one_notice(world):
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "setup", "hooks"), "hooks")
    world.git(a, "checkout", "-q", "-b", "withdraw")
    ok(world.tessr(a, "retire", "DEC-3", "--force"), "retire DEC-3")
    ok(world.tessr(a, "retire", "DEC-4", "--by", "DEC-5"), "retire DEC-4")
    world.git(a, "add", "-A")
    checked = ok(world.tessr(a, "check", "--tree", "staged"), "check --tree staged")
    notices = [line for line in (checked.out + checked.err).splitlines() if "notice[draft]" in line]
    assert notices == ["tessr: notice[draft]: branch withdraw holds 2 drafted acts, read as made here; tessr sync "
                       "records them once the branch lands"], checked.err
    committed = world.tessr(a, "system", "pre-commit")
    assert committed.code == 0, committed.out + committed.err


def test_ac453_a_deleted_line_undoes_its_act(world):
    remote, a = drafted_fixture(world)
    before = (state_of(world, a, "DEC-3")["state"], state_of(world, a, "DEC-2")["state"])
    ok(world.tessr(a, "retire", "DEC-3", "--force"), "retire DEC-3")
    ok(world.tessr(a, "ledger", "restore", "DEC-2"), "restore DEC-2")
    assert (state_of(world, a, "DEC-3")["state"], state_of(world, a, "DEC-2")["state"]) == ("retired", "bound")
    write_lf(a / ".tessera/moves", "")
    assert (state_of(world, a, "DEC-3")["state"], state_of(world, a, "DEC-2")["state"]) == before == ("bound",
                                                                                                      "retired")


def test_ac453_now_writes_one_ledger_commit_and_no_line_and_a_restore_keeps_its_key_and_digest(world):
    remote, a = drafted_fixture(world)
    head = world.git(a, "rev-parse", DECISIONS_REF)
    ok(world.tessr(a, "retire", "DEC-3", "--force", "--now"), "retire --now")
    assert world.git(a, "rev-list", f"{head}..{DECISIONS_REF}").splitlines() == [world.git(a, "rev-parse",
                                                                                            DECISIONS_REF)]
    assert world.ledger_file(a, DECISIONS_REF, "acts") == "retire\t2\t\nretire\t3\t\n"
    assert moves_lines(a) == []
    for argv in ((), ("--confirm", "decisions"), ("--digest", "0" * 16)):
        result = world.tessr(a, "ledger", "restore", "DEC-2", "--now", *argv, "--json")
        refused(result, "E-RESTORE-CONFIRM")
    assert moves_lines(a) == []


def test_ac453_now_records_the_landed_lines_first(world):
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "retire", "--name", "Fence", "--now"), "retire Fence")
    rows(a, "Gate | Door", "Wall | ")
    ok(world.tessr(a, "retire", "--name", "Fence", "--release"), "release Fence, drafted")
    land(world, a, "Fence released")
    assert names(world, a)["Fence"][1] == "retired", "the release is a line, not recorded"
    b = second(world, remote)
    before = findings(world, b, "--tree", "default")
    rows(b, "Gate | Door", "Fence | Wall")
    plan = ok(world.tessr(b, "ledger", "restore", "--name", "Fence", "--plan", "--json"), "plan").json()
    result = world.tessr(b, "ledger", "restore", "--name", "Fence", "--now", "--confirm", "lexicon", "--digest",
                         plan["digest"])
    assert result.code == 0, result.out + result.err
    ops = [world.git(b, "show", f"{LEXICON_REF}~{n}:op") for n in (1, 0)]
    assert ops == ["release-name 2 Fence", "restore-name 2 Fence"], ops
    assert findings(world, b, "--tree", "default") == before


def test_ac453_relink_now_is_refused_while_the_default_branch_binds_the_entry(world):
    remote, a = drafted_fixture(world)
    before = every_ref(world, remote, a)
    world.git(a, "mv", "docs/decisions/DEC-1.md", "docs/decisions/one.md")
    write_lf(a / "docs/decisions/one.md", "# DEC-1 — Decision 1\n\nBody, edited.\n")
    error = refused(world.tessr(a, "relink", "DEC-1", "docs/decisions/one.md", "--now", "--json"), "E-RELINK-BOUND")
    assert error["next"] == ("relink it without --now, and land its line with the move: tessr relink DEC-1 "
                             "docs/decisions/one.md"), error
    assert every_ref(world, remote, a) == before and moves_lines(a) == []


def test_ac453_relink_now_records_an_entry_the_default_branch_holds_pending(world):
    remote, a = drafted_fixture(world)
    world.git(a, "checkout", "-q", "-b", "never-landed")
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint DEC-6")
    world.commit_all(a, "DEC-6")
    world.git(a, "checkout", "-q", "main")
    write_lf(a / "docs/decisions/six.md", "# DEC-6 — Six\n\nBody.\n")
    ok(world.tessr(a, "relink", "DEC-6", "docs/decisions/six.md", "--now"), "relink --now")
    entries = world.ledger_file(a, DECISIONS_REF, "entries")
    assert "6\tactive\tsix.md\t" in entries and moves_lines(a) == [], entries
    assert world.ledger_file(a, DECISIONS_REF, "op") == "relink 6\n"


def test_ac453_a_rename_binds_its_successor_at_once_and_drafts_the_retirement(world):
    remote, a = drafted_fixture(world)
    head = world.git(a, "rev-parse", LEXICON_REF)
    ok(world.tessr(a, "retire", "--name", "Gate", "--by", "Gateway"), "rename")
    assert world.git(a, "rev-list", f"{head}..{LEXICON_REF}").splitlines() == [world.git(a, "rev-parse", LEXICON_REF)]
    assert world.ledger_file(a, LEXICON_REF, "op") == "bind 1 Gateway\n"
    assert names(world, a)["Gate"][1] == "active" and moves_lines(a) == ["retire-name\tGate\t0\tGateway"]
    b = second(world, remote)
    refused(world.tessr(b, "mint", "lexicon", "Gateway", "--json"), "E-NAME-TAKEN")


def test_ac453_a_grant_stays_immediate(world):
    remote, a = drafted_fixture(world)
    head = world.git(a, "rev-parse", DECISIONS_REF)
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint")
    assert world.git(a, "rev-parse", DECISIONS_REF) != head
    write_lf(a / "docs/decisions/seven.md", "# Seven\n\nBody.\n")
    head = world.git(a, "rev-parse", DECISIONS_REF)
    ok(world.tessr(a, "adopt", "docs/decisions/seven.md"), "adopt")
    assert world.git(a, "rev-parse", DECISIONS_REF) != head
    head = world.git(a, "rev-parse", LEXICON_REF)
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint lexicon")
    assert world.git(a, "rev-parse", LEXICON_REF) != head and moves_lines(a) == []
    before = every_ref(world, remote, a)
    drafted = ok(world.tessr(a, "mint", "lexicon", "Portico", "--provisional"), "mint lexicon --provisional")
    provisional, path, marked = drafted.out.splitlines()[0].split("\t")
    assert (provisional.startswith("LEX-draft-"), path, marked) == (True, "docs/lexicon.md", "(provisional)"), \
        drafted.out
    assert f"draft\t{provisional}\tdocs/lexicon.md#portico" in moves_lines(a), moves_lines(a)
    assert "| Portico |" in (a / "docs/lexicon.md").read_text(encoding="utf-8")
    assert every_ref(world, remote, a) == before and "Portico" not in names(world, a)


def test_ac453_a_drafted_line_names_a_decimal_generation_and_a_retirement_holds_no_empty_last_field():
    """UG-8.4's grammar of a drafted act: its generation in decimal, `0` or a number with no leading zero; a
    `retire` line's successor may be empty only before a reason. Any other such line is `E-MOVES-LINE`."""
    from tessr.registries import moves as movesfile

    read = movesfile.parse(b"retire\tDEC-1\t0\nretire\tDEC-1\tx\nretire\tDEC-1\t01\nretire\tDEC-1\t0\t\n"
                           b"retire\tDEC-1\t0\t\tobsolete\nrestore-name\tGate\t3\nrelease-name\tGate\n")
    assert [line.fields is not None for line in read.lines] == [True, False, False, False, True, True, False]
    assert [error.code for error in read.errors()] == ["E-MOVES-LINE"] * 4


def test_ac453_a_drafted_correction_names_a_retired_entrys_successor(world):
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "retire", "DEC-2", "--by", "DEC-1"), "correct DEC-2's successor")
    assert moves_lines(a) == ["retire\tDEC-2\t1\tDEC-1"]
    hops = state_of(world, a, "DEC-2")["superseded_by"]
    assert [hop["address"] for hop in hops] == ["DEC-1"], hops
    assert state_of(world, a, "DEC-2", "--tree", "default").get("superseded_by") is None
