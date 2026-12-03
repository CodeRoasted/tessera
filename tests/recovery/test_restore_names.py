"""AC-446: `tessr ledger restore --name` returns a retired or released name to its Entry, and its plan lists every span
that cites again (ADR-34.2.3, ADR-34.2.8, UG-9.6, UG-12.1).

AC-446's repository (`fixture`): a remote whose Global registry `lexicon`, prefix `LEX`, declared in
`docs/lexicon.md`, binds, each minted by `tessr mint` in clone A:

- `LEX-1` "Ledger" with the alias "Allocation record", retired, its row standing: a Tombstone;
- `LEX-2` "Gate", renamed: "Gate" retired with the successor "Gateway", which the rename bound; the row reads
  `| Gateway | Gate |`, so "Gate" stands as a Tombstone;
- `LEX-3` "Floor" with the aliases "Horizon" and "Ledger view", each retired then released, its row reduced to
  `| Floor | |` and landed: "Horizon" is plain words in prose, and "the Ledger view" cites the shorter "Ledger";
- `LEX-4` "Fence" with the alias "Wall": "Wall" retired by an act of its own, then the Entry retired by its Address,
  which retired "Fence"; the row stands.

`docs/prose.md` writes each name in prose. Every act and every landing is pushed to the remote; clone B, where a test
needs another clone, is cloned after the fixture."""

from __future__ import annotations


from support.names import NUMBER, names_fixture as local_fixture
from support.paste import paste_defects
from support.view import ok
from support.restore import (LEXICON, LEXICON_REF, PROSE, REMOTE_LEXICON, SIGNER, apply_name, default_check,
                             hand_commit, land, names, names_fixture, plan_name, rows, under, untouched_repo)
from support.world import write_lf

def test_ac446_a_retired_name_whose_row_stands_is_restored_at_once_by_one_signed_commit(world):
    remote, a = names_fixture(world)
    assert under(world, a, "LEX-1") == ['  "Allocation record" · retired'], "status before the act"
    before = untouched_repo(world, remote, a)
    staged = world.tessr(a, "check", "--tree", "staged")
    assert staged.code == 0, staged.out
    planned = plan_name(world, a, "Allocation record")
    assert untouched_repo(world, remote, a) == before, "the plan wrote"
    [listed] = planned["names"]
    assert (listed["state"], listed["becomes"], listed["citations"]) == ("retired", "active", 1), listed
    assert [line["was"] for line in listed["lines"]] == [{"name": "Allocation record", "address": "LEX-1"}], \
        "a Tombstone's citation cited the retired name itself"
    text = ok(world.tessr(a, "ledger", "restore", "--name", "Allocation record", "--plan"), "plan text").out
    assert text.splitlines()[0] == 'restore "Allocation record" of LEX-1: retired -> active', text
    assert '"Allocation record" makes 1 citation in 1 file' in text, text
    head = world.git(a, "rev-parse", LEXICON_REF)
    applied = apply_name(world, a, "Allocation record")
    assert applied.code == 0, applied.out + applied.err
    assert world.git(a, "rev-list", f"{head}..{LEXICON_REF}").splitlines() == [world.git(a, "rev-parse", LEXICON_REF)]
    assert world.git(remote, "rev-parse", REMOTE_LEXICON) == world.git(a, "rev-parse", LEXICON_REF)
    assert world.ledger_file(a, LEXICON_REF, "op") == "restore-name 1 Allocation record\n"
    assert names(world, a)["Allocation record"] == ["1", "active", ""], \
        "active, bound to the same number, no fifth field: the default branch declares it, so it is restored at once"
    assert world.git(a, "log", "-1", "--format=%an <%ae>", LEXICON_REF) == SIGNER, "signed"
    message = world.git(a, "log", "-1", "--format=%B", LEXICON_REF).splitlines()
    assert message[:2] == ['Restore "Allocation record" of LEX-1', ""] and message[2].startswith(
        'restore "Allocation record": 1 citation in 1 file at '), message
    assert world.tessr(a, "check", "--tree", "staged").code == 0
    assert under(world, a, "LEX-1") == [], "status after the act: every name of LEX-1 active"


def test_ac446_a_released_name_is_refused_tree_until_its_row_is_back_then_its_plan_lists_every_span_that_cites_again(
        world):
    remote, a = names_fixture(world)
    assert under(world, a, "LEX-3") == ['  "Horizon" · released', '  "Ledger view" · released']
    before = untouched_repo(world, remote, a)
    for name in ("Horizon", "Ledger view"):
        refusal = world.tessr(a, "ledger", "restore", "--name", name, "--plan", "--json")
        assert refusal.code == 1, refusal.out + refusal.err
        error = refusal.error()
        assert (error["code"], error["location"]) == ("E-RESTORE-TREE", f"lexicon#{name}"), error
        assert paste_defects(error["next"]) == [], error["next"]
    assert untouched_repo(world, remote, a) == before, "a refusal wrote"
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon, Ledger view", "Fence | Wall")
    horizon = plan_name(world, a, "Horizon")
    [listed] = horizon["names"]
    assert [(line["path"], line["line"], line["was"]) for line in listed["lines"]] == [(PROSE, 7, None)], listed
    text = ok(world.tessr(a, "ledger", "restore", "--name", "Horizon", "--plan"), "plan text").out.splitlines()
    assert text[:3] == ['restore "Horizon" of LEX-3: released -> active', text[1], "returns with it: nothing"] and \
        text[1].startswith("undoes: Release \"Horizon\" of LEX-3 ("), text
    assert text[3:6] == ['"Horizon" makes 1 citation in 1 file', f"  {PROSE}:7:5: The Horizon moves.",
                         "    was plain words"], text
    view = plan_name(world, a, "Ledger view")
    [line] = view["names"][0]["lines"]
    assert (line["line"], line["was"]) == (9, {"name": "Ledger", "address": "LEX-1"}), \
        f"the span the shorter name cited is listed with both entries: {view}"
    assert '    was "Ledger" (LEX-1)' in ok(world.tessr(a, "ledger", "restore", "--name", "Ledger view", "--plan"),
                                            "plan text").out.splitlines()
    applied = apply_name(world, a, "Horizon")
    assert applied.code == 0, applied.out + applied.err
    message = world.git(a, "log", "-1", "--format=%B", LEXICON_REF).splitlines()
    assert message[2].startswith('restore "Horizon": 1 citation in 1 file at '), message
    cited = ok(world.tessr(a, "brief", "Horizon", "--json"), "brief Horizon").json()["cited_by"]
    assert sum(len(group["citers"]) for group in cited) == listed["citations"] == 1, \
        "the count the plan printed is the count check then holds for the name"


def test_ac446_a_restore_made_at_once_is_read_as_before_by_the_default_branch_until_its_row_lands(world):
    remote, a = names_fixture(world)
    world.git(a, "branch", "early")
    default_before = default_check(world, a)
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon", "Fence | Wall")
    assert apply_name(world, a, "Horizon").code == 0
    assert names(world, a)["Horizon"] == ["3", "active", "", "released"], \
        "the state it was restored from, kept while the default branch does not declare it"
    assert default_check(world, a) == default_before, "the Default branch reads it as before the restore"
    assert under(world, a, "LEX-3", "--tree", "default") == ['  "Horizon" · restored from released',
                                                             '  "Ledger view" · released'], "status of the default tree"
    assert under(world, a, "LEX-3") == ['  "Ledger view" · released'], "the working tree declares it: active"
    assert ok(world.tessr(a, "resolve", "LEX-3", "--tree", "default", "--json"), "resolve").json()["state"] == \
        "bound", "its Entry keeps the active name Floor, so it reads bound wherever the restore is not in effect"
    world.git(a, "add", LEXICON)
    committed = world.tessr(a, "system", "pre-commit")
    assert committed.code == 0, committed.out + committed.err
    land(world, a, "Horizon's row back")
    world.git(a, "checkout", "-q", "early")
    write_lf(a / "docs/decisions/DEC-1.md", "# DEC-1 — One\n\nBody, edited on a branch forked before the row came "
                                             "back.\n")
    world.commit_all(a, "a branch forked after the release landed, before the row came back")
    refused = world.tessr(a, "check", "--json")
    assert refused.code == 1, refused.out
    unbound = [error for error in refused.json()["errors"] if error["code"] == "E-NAME-UNBOUND"]
    assert [error["message"] for error in unbound] == [
        'the name "Horizon" of LEX-3 is bound in the ledger and no declaring row declares it any more'], unbound
    assert unbound[0]["next"].startswith('merge origin/main, whose tree declares "Horizon": git merge origin/main; '), \
        unbound
    world.git(a, "merge", "-q", "--no-edit", "origin/main")
    merged = world.tessr(a, "check")
    assert merged.code == 0, merged.out


def test_ac446_restoring_a_renamed_name_leaves_its_successor_active_and_rewrites_no_file(world):
    remote, a = names_fixture(world)
    assert under(world, a, "LEX-2") == ['  "Gate" · retired · succeeded by "Gateway"']
    files = world.git(a, "status", "--porcelain=v1"), (a / PROSE).read_bytes(), (a / LEXICON).read_bytes()
    planned = plan_name(world, a, "Gate")
    assert planned["removes"] == {"successor": None, "name_successor": "Gateway"}, planned
    assert apply_name(world, a, "Gate").code == 0
    assert (names(world, a)["Gate"], names(world, a)["Gateway"]) == (["2", "active", ""], ["2", "active", ""])
    assert (world.git(a, "status", "--porcelain=v1"), (a / PROSE).read_bytes(), (a / LEXICON).read_bytes()) == files
    assert under(world, a, "LEX-2") == []


def test_ac446_a_retirement_after_a_restore_that_never_landed_returns_the_name_to_released(world):
    remote, a = names_fixture(world)
    b = world.clone(remote, "b")
    default_before = default_check(world, b)
    assert "Horizon" in (b / PROSE).read_text("utf-8")
    rows(b, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon, Ledger view", "Fence | Wall")
    assert apply_name(world, b, "Horizon").code == 0
    world.git(b, "checkout", "-q", "--", LEXICON)
    retired = world.tessr(b, "retire", "--now", "--name", "Horizon")
    assert retired.code == 0, retired.out + retired.err
    assert world.ledger_file(b, LEXICON_REF, "op") == "retire-name 3 Horizon\nrelease-name 3 Horizon\n"
    assert names(world, b)["Horizon"] == ["3", "released", ""], "released again, the fifth field emptied"
    assert default_check(world, b) == default_before


def test_ac446_a_name_of_a_retired_entry_returns_the_entry_with_it_in_one_commit(world):
    remote, a = names_fixture(world)
    assert under(world, a, "LEX-4") == ['  "Fence" · retired', '  "Wall" · retired']
    planned = plan_name(world, a, "Fence")
    assert planned["entry"] == {"state": "retired", "becomes": "active"}, planned
    assert ok(world.tessr(a, "ledger", "restore", "--name", "Fence", "--plan"), "text").out.splitlines()[2] == \
        "returns with it: LEX-4"
    head = world.git(a, "rev-parse", LEXICON_REF)
    assert apply_name(world, a, "Fence").code == 0
    assert world.git(a, "rev-list", "--count", f"{head}..{LEXICON_REF}") == "1"
    assert world.ledger_file(a, LEXICON_REF, "op") == "restore 4\nrestore-name 4 Fence\n"
    entries = dict(line.split("\t", 2)[:2] for line in world.ledger_file(a, LEXICON_REF, "entries").splitlines())
    assert entries["4"] == "active"
    assert under(world, a, "LEX-4") == ['  "Wall" · retired'], "Wall, retired by an act of its own, stays"


def test_ac446_a_global_entry_restored_by_its_address_returns_each_name_its_retirement_retired(world):
    remote, a = names_fixture(world)
    planned = ok(world.tessr(a, "ledger", "restore", "LEX-4", "--plan", "--json"), "plan LEX-4").json()
    assert [item["name"] for item in planned["names"]] == ["Fence"], planned
    digest = planned["digest"]
    applied = world.tessr(a, "ledger", "restore", "LEX-4", "--now", "--confirm", "lexicon", "--digest", digest)
    assert applied.code == 0, applied.out + applied.err
    assert world.ledger_file(a, LEXICON_REF, "op") == "restore 4\nrestore-name 4 Fence\n"
    assert world.git(a, "log", "-1", "--format=%s", LEXICON_REF) == "Restore LEX-4"
    assert (names(world, a)["Fence"][1], names(world, a)["Wall"][1]) == ("active", "retired")


def test_ac446_a_global_entry_whose_retirement_retired_no_name_is_refused_state(world):
    """The one an epoch retires (ADR-34.2.4): its names ended by acts of their own. Written by hand here, as a reset of
    the Global registry is not built yet: a child of the Ledger's head whose `op` retires LEX-2 and retires no name,
    its names record holding "Gate" and "Gateway" retired."""
    remote, a = names_fixture(world)
    head = world.git(a, "rev-parse", LEXICON_REF)
    entries = world.ledger_file(a, LEXICON_REF, "entries").replace("2\tactive\t", "2\tretired\t")
    record = world.ledger_file(a, LEXICON_REF, "names").replace("Gateway\t2\tactive\t", "Gateway\t2\tretired\t")
    commit = hand_commit(world, a, head, {"entries": entries, "names": record, "op": "retire 2\n"})
    world.git(a, "push", "-q", "origin", f"{commit}:{REMOTE_LEXICON}")
    world.git(a, "fetch", "-q", "origin", f"+{REMOTE_LEXICON}:{LEXICON_REF}")
    refusal = world.tessr(a, "ledger", "restore", "LEX-2", "--plan", "--json")
    assert refusal.code == 1, refusal.out + refusal.err
    error = refusal.error()
    assert error["code"] == "E-RESTORE-STATE" and error["next"].startswith(
        'restore one of its names, and LEX-2 returns with it: tessr ledger restore --name "Gate'), error


def test_ac446_an_active_name_and_a_name_never_bound_are_refused_state(world):
    remote, a = names_fixture(world)
    before = untouched_repo(world, remote, a)
    for name, found in (("Ledger", '"Ledger" active'), ("Nowhere", '"Nowhere" never bound')):
        refusal = world.tessr(a, "ledger", "restore", "--name", name, "--plan", "--json")
        assert refusal.code == 1, refusal.out + refusal.err
        assert (refusal.error()["code"], refusal.error()["found"]) == ("E-RESTORE-STATE", found), refusal.error()
    assert untouched_repo(world, remote, a) == before


def test_ac446_a_global_entry_returned_with_a_name_its_default_branch_no_longer_declares_reads_retired_there(world):
    """`LEX-4`'s row and its prose leave the Default branch; the row is written back in the working tree, and
    "Fence" restored: the Entry returns with it, and the Default branch, which declares neither, reads both as
    before the restore."""
    remote, a = names_fixture(world)
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | ")
    write_lf(a / PROSE, (a / PROSE).read_text("utf-8").replace("The Fence and the Wall stand.\n", "The end.\n"))
    land(world, a, "LEX-4's row and prose removed")
    before = default_check(world, a)
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | ", "Fence | Wall")
    assert apply_name(world, a, "Fence").code == 0
    assert names(world, a)["Fence"] == ["4", "active", "", "retired"]
    assert default_check(world, a) == before
    default = ok(world.tessr(a, "resolve", "LEX-4", "--tree", "default", "--json"), "resolve default").json()
    worktree = ok(world.tessr(a, "resolve", "LEX-4", "--json"), "resolve worktree").json()
    assert (default["state"], worktree["state"]) == ("retired", "bound"), (default, worktree)
    items = ok(world.tessr(a, "status", "lexicon", "--tree", "default", "--json"), "status").json()["entries"]
    [item] = [item for item in items if item["address"] == "LEX-4"]
    assert item["names"] == [{"name": "Fence", "state": "active", "successor": None, "restored_from": "retired"},
                             {"name": "Wall", "state": "retired", "successor": None, "restored_from": None}], item


def test_ac446_retiring_an_entry_returns_each_name_whose_restore_never_landed_to_the_state_it_was_restored_from(
        world):
    remote, a = names_fixture(world)
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon", "Fence | Wall")
    assert apply_name(world, a, "Horizon").code == 0
    world.git(a, "checkout", "-q", "--", LEXICON)
    retired = world.tessr(a, "retire", "--now", "LEX-3", "--force")
    assert retired.code == 0, retired.out + retired.err
    assert world.ledger_file(a, LEXICON_REF, "op") == (
        "retire 3\nretire-name 3 Floor\nretire-name 3 Horizon\nrelease-name 3 Horizon\n")
    record = names(world, a)
    assert (record["Floor"], record["Horizon"], record["Ledger view"]) == (
        ["3", "retired", ""], ["3", "released", ""], ["3", "released", ""]), record


def test_ac446_in_local_mode_a_plan_computed_before_another_ledger_act_is_refused_moved(world):
    repo = local_fixture(world)
    ok(world.tessr(repo, "retire", "--now", "--name", "AC"), "retire AC")
    digest = ok(world.tessr(repo, "ledger", "restore", "--name", "AC", "--plan", "--json"), "plan").json()["digest"]
    ok(world.tessr(repo, "mint", "global", "Another"), "another ledger act")
    head = world.git(repo, "rev-parse", "refs/tessera/alloc/global")
    refused = world.tessr(repo, "ledger", "restore", "--name", "AC", "--now", "--confirm", "global", "--digest", digest,
                          "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-RESTORE-MOVED"), refused.out + refused.err
    assert world.git(repo, "rev-parse", "refs/tessera/alloc/global") == head
    again = ok(world.tessr(repo, "ledger", "restore", "--name", "AC", "--plan", "--json"), "plan again").json()
    applied = world.tessr(repo, "ledger", "restore", "--name", "AC", "--now", "--confirm", "global", "--digest",
                          again["digest"])
    assert applied.code == 0, applied.out + applied.err
    assert world.ledger_file(repo, "refs/tessera/alloc/global", "op") == \
        f"restore-name {NUMBER['Acceptance criteria']} AC\n"


def test_ac446_a_retirement_of_a_restored_name_whose_row_landed_is_any_retirement_and_empties_the_fifth_field(world):
    remote, a = names_fixture(world)
    rows(a, "Ledger | Allocation record", "Gateway | Gate", "Floor | Horizon", "Fence | Wall")
    assert apply_name(world, a, "Horizon").code == 0
    land(world, a, "Horizon's row back")
    ok(world.tessr(a, "system", "fetch"), "fetch the landing")
    retired = world.tessr(a, "retire", "--now", "--name", "Horizon")
    assert retired.code == 0, retired.out + retired.err
    assert world.ledger_file(a, LEXICON_REF, "op") == "retire-name 3 Horizon\n"
    assert names(world, a)["Horizon"] == ["3", "retired", ""], "retired, never released, and no fifth field"
