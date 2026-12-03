"""The ledger's `superseded` file and `supersede` operation (UGD-17, UG-9.3, ADR-5.2): AC-210, and a head written
before the file, which names no successor. Every remote is a local bare repository."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessr.foundation.gitio import Git
from tessr.registries import ledger

REF = "refs/tessera/alloc/dec"
DOCUMENTS = {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — Number {number}\n\n## Why\n\nBody {number}.\n"
             for number in range(1, 13)}


def supersession_clone(world, name: str = "clone") -> tuple[Path, Path]:
    """A clone of a bare remote whose main branch holds DEC-1 to DEC-12, adopted by the ledger's creation."""
    remote = world.seeded_remote(extra=DOCUMENTS)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out
    return remote, clone


def commits(world, remote: Path) -> list[str]:
    return world.git(remote, "rev-list", REF).split()


def error(result) -> tuple[str, str]:
    body = result.error()
    return body["code"], body["location"]


def worktree_bytes(clone: Path) -> dict[str, bytes]:
    return {rel: (clone / rel).read_bytes() for rel in DOCUMENTS}


def test_ac210_retire_by_records_the_successor_in_the_tombstones_commit(world):
    remote, clone = supersession_clone(world)
    before, files = commits(world, remote), worktree_bytes(clone)
    result = world.tessr(clone, "retire", "--now", "DEC-4", "--by", "DEC-9", "--json")
    assert result.code == 0, result.out + result.err
    answer = json.loads(result.out)
    assert {key: answer[key] for key in ("id", "state", "reason", "by")} == {
        "id": "DEC-4", "state": "retired", "reason": "", "by": "DEC-9"}, result.out
    after = commits(world, remote)
    assert after[1:] == before and len(after) == len(before) + 1, (before, after)
    assert world.ledger_file(remote, REF, "superseded") == "4\tDEC-9\n"
    assert world.ledger_file(remote, REF, "op") == "retire 4\nsupersede 4 DEC-9\n"
    entries = world.ledger_file(remote, REF, "entries").splitlines()
    assert entries[3].split("\t")[:3] == ["4", "retired", "DEC-4.md"], entries
    assert worktree_bytes(clone) == files, "the superseded entry's file was touched"
    assert world.git(clone, "status", "--porcelain") == ""
    text = world.tessr(clone, "retire", "--now", "DEC-5", "--by", "DEC-9.why")
    assert (text.code, text.out.splitlines()[0]) == (0, "DEC-5\tretired\t(superseded by DEC-9.why)"), text.out
    assert world.ledger_file(remote, REF, "superseded") == "4\tDEC-9\n5\tDEC-9.why\n"


def test_ac210_a_retired_entry_gains_its_successor_and_a_later_by_corrects_it(world):
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-6", "--force", "--reason", "replaced").code == 0
    reasons_before = world.ledger_file(remote, REF, "entries")
    gained = world.tessr(clone, "retire", "--now", "DEC-6", "--by", "DEC-10", "--json")
    assert gained.code == 0, gained.out + gained.err
    assert world.ledger_file(remote, REF, "op") == "supersede 6 DEC-10\n"
    assert world.ledger_file(remote, REF, "superseded") == "6\tDEC-10\n"
    assert world.ledger_file(remote, REF, "entries") == reasons_before, "a supersede changed a row"
    assert world.git(remote, "log", "-1", "--format=%s", REF) == "Supersede DEC-6"
    resolved = world.tessr(clone, "resolve", "DEC-6", "--json").json()
    assert (resolved["reason"], resolved["superseded_by"][0]["address"]) == ("replaced", "DEC-10"), resolved
    assert world.tessr(clone, "retire", "--now", "DEC-7", "--force").code == 0
    corrected = world.tessr(clone, "retire", "--now", "DEC-6", "--by", "DEC-11", "--json")
    assert (corrected.code, corrected.json().get("replaces")) == (0, "DEC-10"), corrected.out
    assert world.ledger_file(remote, REF, "op") == "supersede 6 DEC-11\n"
    assert world.ledger_file(remote, REF, "superseded") == "6\tDEC-11\n", "a correction replaces its row's line"
    head = world.git(remote, "rev-parse", REF)
    same = world.tessr(clone, "retire", "--now", "DEC-6", "--by", "DEC-11", "--json")
    assert (same.code, same.json().get("unchanged")) == (0, True), same.out
    late_reason = world.tessr(clone, "retire", "--now", "DEC-7", "--by", "DEC-10", "--reason", "later", "--json")
    assert (late_reason.code, error(late_reason)[0]) == (1, "E-CLI-USAGE"), late_reason.out
    plain = world.tessr(clone, "retire", "--now", "DEC-6", "--json")
    assert (plain.code, error(plain)) == (1, ("E-RETIRE-STATE", "DEC-6")), plain.out
    assert world.git(remote, "rev-parse", REF) == head, "a refused retire wrote the ledger"


def test_ac210_a_successor_must_be_bound_in_the_default_branch_and_outside_the_entry(world):
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--force").code == 0
    minted = world.tessr(clone, "mint", "dec", "Only in the working tree", "--json").json()["id"]
    world.git(clone, "rm", "-q", "docs/dec/DEC-11.md")
    world.git(clone, "commit", "-q", "-m", "DEC-11 deleted")
    world.git(clone, "push", "-q", "origin", "main")
    (clone / "docs/dec/DEC-12.md").unlink()
    head = world.git(remote, "rev-parse", REF)
    refused = {
        "DEC-3": "the entry itself", "DEC-3.why": "an address inside it", "DEC-99": "never allocated",
        "DEC-4": "retired", minted: "pending in the default branch", "DEC-11": "unbound in the default branch",
        "DEC-2.nowhere": "no such section", "XYZ-1": "an undeclared prefix", "not an address": "no address",
    }
    for successor, why in refused.items():
        result = world.tessr(clone, "retire", "--now", "DEC-3", "--by", successor, "--json")
        assert (result.code, error(result)) == (1, ("E-RETIRE-BY", successor)), (why, result.out)
    assert world.git(remote, "rev-parse", REF) == head, "a refused successor wrote the ledger"
    deleted_in_worktree = world.tessr(clone, "retire", "--now", "DEC-3", "--by", "DEC-12", "--json")
    assert deleted_in_worktree.code == 0, "bound in the default branch's tree: the working tree is not judged"
    chain_back = world.tessr(clone, "retire", "--now", "DEC-12", "--by", "DEC-3", "--json")
    assert (chain_back.code, error(chain_back)) == (1, ("E-RETIRE-BY", "DEC-3")), chain_back.out


def test_ac210_every_later_commit_carries_the_successors(world):
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--by", "DEC-9").code == 0
    assert world.tessr(clone, "mint", "dec", "Thirteen").code == 0
    assert world.ledger_file(remote, REF, "op") == "mint 13 Thirteen\n"
    assert world.ledger_file(remote, REF, "superseded") == "4\tDEC-9\n"
    assert world.tessr(clone, "retire", "--now", "DEC-2", "--force").code == 0
    assert world.ledger_file(remote, REF, "superseded") == "4\tDEC-9\n"
    plan = world.tessr(clone, "ledger", "reset", "dec", "--plan", "--floor", "20", "--json")
    assert plan.code == 0, plan.out + plan.err
    applied = world.tessr(clone, "ledger", "reset", "dec", "--confirm", "dec", "--digest", plan.json()["digest"], "--floor", "20",
                          "--json")
    assert applied.code == 0, applied.out + applied.err
    assert world.ledger_file(remote, REF, "op").startswith("reset 1\n")
    assert world.ledger_file(remote, REF, "superseded") == "4\tDEC-9\n", "the reset dropped a successor"


def test_a_head_written_before_the_file_names_no_successor(world):
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--force", "--reason", "old").code == 0
    head = ledger.read_head(Git(clone), world.git(remote, "rev-parse", REF))
    assert world.ledger_file(remote, REF, "superseded") is None
    assert (head.superseded, head.successor(4), ledger.successors(head, str)) == ((), None, {}), head
    resolved = world.tessr(clone, "resolve", "DEC-4", "--json").json()
    assert "superseded_by" not in resolved, resolved
    assert world.tessr(clone, "resolve", "DEC-4").out.splitlines()[0] == "DEC-4\tretired\told"


def test_the_superseded_file_reads_its_own_lines_only():
    assert ledger.parse_superseded(b"") == ()
    assert ledger.parse_superseded(b"4\tDEC-9\n12\tNOTE-1.why\n") == ((4, "DEC-9"), (12, "NOTE-1.why"))
    for malformed in (b"4\tDEC-9", b"4 DEC-9\n", b"04\tDEC-9\n", b"4\t\n", b"4\tDEC-9\n4\tDEC-10\n", b"x\tDEC-9\n"):
        assert ledger.parse_superseded(malformed) is None, malformed
    assert ledger.superseded_text(((12, "DEC-1"), (4, "DEC-9"))) == b"4\tDEC-9\n12\tDEC-1\n"


def test_ac210_a_correction_replaces_the_successor_its_parent_kept_and_every_read_follows_it(world):
    """`DEC-4` superseded by `DEC-9`, then by `DEC-12`: the correction's parent still holds `4\\tDEC-9`; `resolve DEC-4`
    answers the chain `DEC-12` alone and `brief DEC-4` names it next. Its plan, and a plain retirement's, write
    nothing."""
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--by", "DEC-9").code == 0
    refs = world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)")
    index, files = (clone / ".git/index").read_bytes(), worktree_bytes(clone)
    for argv in (("retire", "DEC-4", "--by", "DEC-12", "--plan"), ("retire", "DEC-6", "--reason", "obsolete", "--force", "--plan")):
        assert world.tessr(clone, *argv).code == 0, argv
        assert (world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)"),
                (clone / ".git/index").read_bytes(), worktree_bytes(clone)) == (refs, index, files), f"{argv} wrote"
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--by", "DEC-12").code == 0
    assert world.ledger_file(remote, REF, "superseded") == "4\tDEC-12\n"
    assert world.ledger_file(remote, f"{REF}~1", "superseded") == "4\tDEC-9\n", "the parent keeps the earlier successor"
    chain = world.tessr(clone, "resolve", "DEC-4", "--json").json()["superseded_by"]
    assert [hop["address"] for hop in chain] == ["DEC-12"], chain
    brief = world.tessr(clone, "brief", "DEC-4")
    assert "next: tessr brief DEC-12" in brief.out + brief.err, brief.out


def test_ac210_a_successor_recorded_before_a_prefix_change_is_read_in_the_declared_prefix(world):
    """`4\\tDEC-12` recorded, then `dec` moves from DEC to REC: `resolve REC-4` answers the chain `REC-12`; `retire
    REC-4 --by DEC-12` is refused with the former prefix's rewrite, its `next:` the whole command, nothing written;
    `retire REC-4 --by REC-12` is unchanged."""
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--by", "DEC-12").code == 0
    world.write_config(clone, (clone / ".tessera/registries.toml").read_text("utf-8").split("[allocator]")[0]
                       .replace('prefix = "DEC"', 'prefix = "REC"'))
    world.git(clone, "add", "-A")
    world.git(clone, "commit", "-q", "-m", "dec takes REC")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    chain = world.tessr(clone, "resolve", "REC-4", "--json").json()["superseded_by"]
    assert [hop["address"] for hop in chain] == ["REC-12"], chain
    head = world.git(remote, "rev-parse", REF)
    former = world.tessr(clone, "retire", "--now", "REC-4", "--by", "DEC-12", "--json")
    assert former.code == 1 and former.error()["next"].endswith("tessr retire REC-4 --by REC-12"), former.out
    assert world.git(remote, "rev-parse", REF) == head, "a refused successor wrote the Ledger"
    same = world.tessr(clone, "retire", "--now", "REC-4", "--by", "REC-12", "--json")
    assert (same.code, same.json().get("unchanged")) == (0, True), same.out


def test_ac210_the_plan_lines_as_the_criterion_writes_them(world):
    remote, clone = supersession_clone(world)
    assert world.tessr(clone, "retire", "--now", "DEC-4", "--by", "DEC-9").code == 0
    correction = world.tessr(clone, "retire", "DEC-4", "--by", "DEC-12", "--plan")
    assert correction.out.splitlines()[0] == (
        'would record DEC-4 superseded by DEC-12 "Number 12" (was DEC-9 "Number 9")'), correction.out
    retirement = world.tessr(clone, "retire", "DEC-6", "--reason", "obsolete", "--force", "--plan")
    assert retirement.out.splitlines()[0] == 'would retire DEC-6 "Number 6"\treason: obsolete', retirement.out


# -- ADR-34.2.5: one reader decides what a Ledger commit is -----------------------------------------------------------

BLOB = "a" * 40


def test_an_entries_file_reads_its_rows_and_a_released_row_with_no_locator_and_no_blob():
    data = f"1\tactive\tDEC-1.md\t{BLOB}\n2\treleased\t\t\n3\tremoved\tDEC-3.md\t{'b' * 64}\n".encode()
    assert ledger.parse_entries(data) == (ledger.Row(1, "active", "DEC-1.md", BLOB), ledger.Row(2, "released", "", ""),
                                          ledger.Row(3, "removed", "DEC-3.md", "b" * 64))
    assert ledger.parse_entries(b"") == ()


@pytest.mark.parametrize("line", ["garbage", f"01\tactive\tDEC-1.md\t{BLOB}", f"x\tactive\tDEC-1.md\t{BLOB}",
                                  f"1\tbound\tDEC-1.md\t{BLOB}", "1\tactive\tDEC-1.md\tnot-a-blob",
                                  f"1\tactive\t\t{BLOB}", "1\tactive\t\t", f"1\tactive\tDEC-1.md\t{BLOB}\textra",
                                  "1\tretired\t\t"],
                         ids=["one field", "a padded number", "no number", "no state", "no blob", "no locator",
                              "an active row with neither", "five fields", "a retired row with neither"])
def test_an_entries_line_that_is_not_a_number_a_state_a_locator_and_a_blob_reads_as_no_ledger(line):
    assert ledger.parse_entries(f"{line}\n".encode()) is None, line


def test_an_entries_file_with_no_final_line_feed_or_not_utf8_reads_as_no_ledger():
    assert ledger.parse_entries(f"1\tactive\tDEC-1.md\t{BLOB}".encode()) is None
    assert ledger.parse_entries(b"1\tactive\t\xff.md\t" + BLOB.encode() + b"\n") is None


@pytest.mark.parametrize("name", ["registry", "prefixes"])
def test_a_head_whose_registry_or_prefixes_file_is_not_utf8_is_no_ledger_head(name):
    files = {"counter": ("c", b"1\n"), "registry": ("r", b"decisions\n"), "entries": ("e", f"1\tactive\tDEC-1.md\t{BLOB}\n".encode()),
             "granted": ("g", b"1\t2026-11-27\n"), "prefixes": ("p", b"DEC\n")}
    files[name] = (name, b"\xff\n")
    order = ledger.HEAD_FILES
    assert ledger._parsed_head("c" * 40, [files.get(item) for item in order]) is None
    files[name] = (name, b"decisions\n" if name == "registry" else b"DEC\n")
    assert ledger._parsed_head("c" * 40, [files.get(item) for item in order]) is not None


@pytest.mark.parametrize("acts", [b"retire\t1\t\n", b"retire\t1\tDEC-2\nretire-name\tGate\t\nrestore\t1\t\n"])
def test_a_heads_acts_are_read_in_order_and_give_each_entry_and_name_its_generation(acts):
    """ADR-34.2.9: the `acts` file, one `<kind>\t<key>\t<successor>` line per act recorded, in order; an Entry's
    generation is the count of its own."""
    files = {"counter": ("c", b"1\n"), "registry": ("r", b"decisions\n"),
             "entries": ("e", f"1\tactive\tDEC-1.md\t{BLOB}\n".encode()), "granted": ("g", b"1\t2026-11-27\n"),
             "acts": ("a", acts)}
    head = ledger._parsed_head("c" * 40, [files.get(item) for item in ledger.HEAD_FILES])
    assert head is not None and ledger.acts_text(head.acts) == acts
    assert len(head.acts_of("entry", "1")) == acts.count(b"\t1\t") and head.acts_of("name", "1") == []


def test_a_reset_s_acts_give_each_generation_every_act_a_history_recorded_then_the_join():
    """ADR-34.2.4: a line with a fourth field states an act at the generation it names, another history's at the same
    generation; a `join` or `join-name` line states the join's own generation, with no act; a later plain line is
    the generation after it."""
    acts = (b"retire\t1\tDEC-2\t0\nretire-name\tGate\t\t0\nretire\t1\tDEC-3\t0\nrestore\t1\t\t1\n"
            b"join\t1\t\t2\njoin-name\tGate\t\t1\nrestore\t1\t\n")
    files = {"counter": ("c", b"1\n"), "registry": ("r", b"decisions\n"),
             "entries": ("e", f"1\tactive\tDEC-1.md\t{BLOB}\n".encode()), "granted": ("g", b"1\t2026-11-27\n"),
             "acts": ("a", acts)}
    head = ledger._parsed_head("c" * 40, [files.get(item) for item in ledger.HEAD_FILES])
    assert head is not None and ledger.acts_text(head.acts) == acts
    assert head.acts_of("entry", "1") == [frozenset({("retire", "DEC-2"), ("retire", "DEC-3")}),
                                          frozenset({("restore", "")}), frozenset(), frozenset({("restore", "")})]
    assert head.acts_of("name", "Gate") == [frozenset({("retire-name", "")}), frozenset()]


@pytest.mark.parametrize("acts", [b"retire\t1\n", b"bind\t1\t\n", b"retire\tDEC-1\t\n", b"retire-name\t\t\n",
                                  b"retire\t1\t", b"\xff\t1\t\n", b"retire\t1\t\t1\n", b"retire\t1\t\t01\n",
                                  b"join\t1\tDEC-2\t0\n", b"retire\t1\t\t0\t0\n"])
def test_an_acts_file_that_does_not_parse_is_no_ledger_head(acts):
    """ADR-34.2.5's one reader: a line of another count of fields, of an unknown kind, an Entry's key that is no
    number, an empty name, a last line with no LF, no UTF-8, a generation its Entry has not reached or not in
    decimal, or a join with a successor is no Ledger head."""
    files = {"counter": ("c", b"1\n"), "registry": ("r", b"decisions\n"), "acts": ("a", acts)}
    assert ledger._parsed_head("c" * 40, [files.get(item) for item in ledger.HEAD_FILES]) is None


def test_the_acts_a_commit_records_are_read_from_its_op():
    """A retirement with its successor is one act, a correction alone another, a restore and a name's acts one each;
    a grant, a move or a reset records none (ADR-34.2.9)."""
    names = (ledger.NameBinding("Gate", 2, "retired", "Gateway"),)
    op = "mint 4 Four\nretire 1 obsolete\nsupersede 1 DEC-5\nsupersede 3 DEC-4\nrestore 2\nretire-name 2 Gate\nrelink 4\n"
    assert [recorded.line() for recorded in ledger.recorded_acts(op, ((1, "DEC-5"), (3, "DEC-4")), names)] == [
        "retire\t1\tDEC-5\n", "retire\t3\tDEC-4\n", "restore\t2\t\n", "retire-name\tGate\tGateway\n"]
