"""AC-256: a rename retires the name, never the entry, and a retired name is refused only where the tree no longer
declares it (ADR-23.2.4, ADR-23.2.2, UG-12.1).

Every clause runs the CLI against the names fixture of AC-252 (`support.names`: "Ledger" is `GLOBAL-2`, "Acceptance
criteria" with its alias "AC" `GLOBAL-3`, "Registry" `GLOBAL-4`, "Engine" `GLOBAL-10`). `main` writes `the Ledger` in
`docs/a.md`, as the criterion states, and `the Allocation ledger` in `docs/c.md`, so the
successor's preview has a citation to list and its count is no zero any reading would print. What a refusal must
leave untouched is read from the ledger and the clone, never from the refusal's own words; what an act records is read
from its ledger commit, and the counts it signed from a second producer, the plan run before it."""

from __future__ import annotations

import pytest

from support.names import (GLOBAL_REGISTRIES, LEDGER_REF, NAMED_REGISTRIES, NAMES, NUMBER, clone_state, drop_row,
                           errors, findings, gid, ledger_commit, ledger_head, name_bindings, name_citers, named_fixture,
                           names_fixture, refusal, rename_branch, renamed, worktree_stamp)
from support.world import write_lf

HAND = 14
"""The line of a row appended by hand to the fixture's declaring table."""
LEDGER, AC, REGISTRY, ENGINE = NUMBER["Ledger"], NUMBER["Acceptance criteria"], NUMBER["Registry"], NUMBER["Engine"]
SIGNER = "Test <test@example.invalid>"
RETIRED_LEDGER = ("E-CITE-NAME-RETIRED", "docs/a.md:3:5")


# -- a retired name is matched only where the tree's history declared it -----------------------------------------

def test_ac256_a_retired_name_is_refused_on_a_branch_only_once_it_merges_the_history_that_declared_it(world):
    repo = names_fixture(world)
    world.git(repo, "branch", "early")
    minted = world.tessr(repo, "mint", "global", "Gate", "--json")
    assert minted.code == 0, minted.out + minted.err
    gate = gid(minted.json()["number"])
    world.commit_all(repo, "Gate")
    world.git(repo, "checkout", "-q", "early")
    write_lf(repo / "docs/c.md", "# C\n\nthe Gate opens.\n")
    world.commit_all(repo, "the Gate opens")
    world.git(repo, "checkout", "-q", "main")
    retired = world.tessr(repo, "retire", "--now", gate, "--force", "--json")
    assert retired.code == 0, retired.out + retired.err
    drop_row(repo, "Gate")
    world.commit_all(repo, "Gate's row removed")

    before = world.tessr(repo, "check", "--tree", "early", "--json")
    assert (before.code, findings(before)) == (0, []), before.out
    assert ("docs/c.md", 3, "Gate") not in name_citers(world, repo, gate, "early"), \
        "a tree whose history never declared the retired name writes it as plain words"

    world.git(repo, "checkout", "-q", "early")
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    assert world.git(repo, "rev-parse", "-q", "--verify", "MERGE_HEAD"), "the merge is in progress"
    assert world.git(repo, "rev-parse", f"HEAD:{NAMES}") == world.git(repo, "rev-parse", f"MERGE_HEAD:{NAMES}") == \
        world.git(repo, "rev-parse", f":{NAMES}"), "the declaring file equals the file in both parents"
    during = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (during.code, findings(during)) == (1, [("E-CITE-NAME-RETIRED", "docs/c.md:3:5")]), \
        f"a staged tree during a merge gets the verdict of the merge commit it becomes: {during.out}"
    [gone] = errors(during)
    assert (gone["message"], gone["expected"], gone["next"]) == (
        '"Gate" is a retired name, retired with its entry, and this tree no longer declares it',
        "a name this tree declares", "write it as a common word, in lower case or in other words"), \
        f"a name retired with its entry, whose chain names no successor, is reworded by hand (ADR-26.2.24.7): {gone}"
    world.git(repo, "commit", "-q", "--no-edit")
    world.git(repo, "checkout", "-q", "main")
    after = world.tessr(repo, "check", "--tree", "early", "--json")
    assert (after.code, findings(after)) == (1, [("E-CITE-NAME-RETIRED", "docs/c.md:3:5")]), after.out


# -- the preview and the act ----------------------------------------------------------------------------------------

def test_ac256_the_plan_lists_both_names_citations_and_writes_nothing(world):
    repo = rename_branch(world)
    before = clone_state(world, repo)
    plan = world.tessr(repo, "retire", "--name", "Ledger", "--by", "Allocation ledger", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    previews = {item["name"]: [(line["path"], line["line"]) for line in item["lines"]]
                for item in plan.json()["names"]}
    assert previews == {"Ledger": [("docs/a.md", 3)], "Allocation ledger": [("docs/c.md", 3)]}, plan.out
    printed = world.tessr(repo, "retire", "--name", "Ledger", "--by", "Allocation ledger", "--plan").out.splitlines()
    counts = [line for line in printed if line.startswith('"')]
    assert counts == ['"Ledger" has 1 citation in 1 file', '"Allocation ledger" would make 1 citation in 1 file'], \
        "the retired name has its citations, which no act makes; its successor would make its own:\n" + "\n".join(printed)
    assert clone_state(world, repo) == before, "the plan wrote"


def test_ac256_the_rename_is_one_signed_ledger_commit_recording_the_counts_its_preview_printed(world):
    repo = rename_branch(world)
    plan = world.tessr(repo, "retire", "--name", "Ledger", "--by", "Allocation ledger", "--plan", "--json")
    counted = {item["name"]: (item["citations"], item["files"]) for item in plan.json()["names"]}
    assert counted == {"Ledger": (1, 1), "Allocation ledger": (1, 1)}, plan.out
    stamp, head = worktree_stamp(world, repo), ledger_head(world, repo)
    act = world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Allocation ledger")
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", f"{head}..{LEDGER_REF}").splitlines() == [ledger_head(world, repo)], \
        "one ledger commit"
    bindings = name_bindings(world, repo)
    assert (bindings["Ledger"], bindings["Allocation ledger"]) == ((LEDGER, "retired"), (LEDGER, "active")), bindings
    record = (world.ledger_file(repo, LEDGER_REF, "names") or "").splitlines()
    assert f"Ledger\t{LEDGER}\tretired\tAllocation ledger" in record, record
    resolved = world.tessr(repo, "resolve", gid(LEDGER), "--json")
    assert resolved.json()["state"] == "bound", resolved.out
    author, op, message = ledger_commit(world, repo)
    assert author == SIGNER == world.git(repo, "var", "GIT_AUTHOR_IDENT").rsplit(" ", 2)[0], author
    assert op == f"retire-name {LEDGER} Ledger\nbind {LEDGER} Allocation ledger\n", op
    assert message.splitlines() == [
        f'Retire "Ledger" of {gid(LEDGER)}, succeeded by "Allocation ledger"', "",
        f'retire "Ledger": 1 citation in 1 file at {stamp}',
        f'bind "Allocation ledger" to {gid(LEDGER)}: 1 citation in 1 file at {stamp}'], message


def test_ac256_the_default_branch_still_declaring_the_retired_name_stays_green_and_cites_it(world):
    repo = renamed(world)
    judged = world.tessr(repo, "check", "--tree", "main", "--json")
    assert (judged.code, findings(judged)) == (0, []), judged.out
    assert "Allocation ledger" not in judged.out, judged.out
    assert ("docs/a.md", 3, "Ledger") in name_citers(world, repo, gid(LEDGER), "main"), \
        "a tombstone the tree still declares resolves"


def test_ac256_a_staged_row_dropping_the_retired_name_refuses_its_prose_citation_and_the_commit_too(world):
    repo = renamed(world)
    write_lf(repo / NAMES, (repo / NAMES).read_text(encoding="utf-8").replace("| Ledger |", "| Allocation ledger |"))
    world.git(repo, "add", NAMES)
    assert world.git(repo, "diff", "--cached", "--name-only").splitlines() == [NAMES], "only the row changes"
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    changed = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
    for result in (staged, changed):
        assert (result.code, findings(result)) == (1, [RETIRED_LEDGER]), result.out
        [error] = errors(result)
        assert '"Allocation ledger"' in error["message"] and error["next"] == "tessr fix name --plan", error
    assert errors(changed) == errors(staged), "--changed judges every citation of an entry whose row changed"
    worktree = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (worktree.code, findings(worktree)) == (1, []), worktree.out
    world.git(repo, "commit", "-q", "-m", "the row declares Allocation ledger")
    committed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (committed.code, findings(committed)) == (1, [RETIRED_LEDGER]), committed.out


# -- what an entry's last active name refuses, and a name that is not its last -------------------------------------

@pytest.mark.parametrize("by", [(), ("--by", "Ledger")], ids=["no-by", "by-another-entrys-name"])
def test_ac256_retiring_an_entrys_one_active_name_is_refused_and_writes_nothing(world, by):
    repo = rename_branch(world)
    before = clone_state(world, repo)
    refused = world.tessr(repo, "retire", "--now", "--name", "Registry", *by, "--json")
    assert refusal(refused)[:2] == (1, "E-RETIRE-NAME"), refused.out
    assert refused.error()["next"] == (f"to keep {gid(REGISTRY)}, retire the name --by the name that replaces it; to "
                                       f"retire the entry with its names: tessr retire {gid(REGISTRY)} --force"), refused.out
    assert clone_state(world, repo) == before


def test_ac256_retiring_an_alias_is_one_signed_commit_and_its_entry_keeps_its_name(world):
    repo = rename_branch(world)
    head = ledger_head(world, repo)
    act = world.tessr(repo, "retire", "--now", "--name", "AC")
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", "--count", f"{head}..{LEDGER_REF}") == "1"
    author, op, message = ledger_commit(world, repo)
    assert (author, op) == (SIGNER, f"retire-name {AC} AC\n"), (author, op)
    assert message.splitlines()[:2] == [f'Retire "AC" of {gid(AC)}', ""], message
    bindings = name_bindings(world, repo)
    assert (bindings["Acceptance criteria"], bindings["AC"]) == ((AC, "active"), (AC, "retired")), bindings


# -- the refusals, in their order, each writing nothing ------------------------------------------------------------

REFUSALS = [
    (("--name", "Gate"), "E-RETIRE-STATE", "global#Gate", ['"Gate" unbound']),
    (("--name", "ledger"), "E-RETIRE-STATE", "global#ledger", ['"Ledger" is bound']),
    (("--name", "Ledger"), "E-RETIRE-STATE", "global#Ledger", ["retired", '"Allocation ledger"']),
    (("--name", "Engine", "--by", "Engine"), "E-CLI-USAGE", "--by", []),
    (("--name", "Gate", "--by", "Gate"), "E-CLI-USAGE", "--by", []),
    (("--name", "Acceptance criteria", "--by", "Ledger"), "E-NAME-TAKEN", "global#Ledger", [gid(LEDGER), "retired"]),
    (("--name", "Acceptance criteria", "--by", "Engine"), "E-NAME-TAKEN", "global#Engine", [gid(ENGINE), "active"]),
    (("--name", "Acceptance criteria", "--by", "C++"), "E-NAME-SHAPE", "global#C++", []),
]
"""Each refusal on the renamed branch: the arguments, the code, the location, and what its message or `found` names.
`--by` equal to the name is refused before the name is read; a successor is refused as `mint` refuses a name."""


@pytest.mark.parametrize("argv, code, location, named", REFUSALS,
                         ids=["unbound", "case-variant", "already-retired", "by-itself", "by-itself-unbound",
                              "by-a-retired-name", "by-an-active-name", "by-a-bad-shape"])
def test_ac256_a_refused_retirement_names_why_and_writes_nothing(world, argv, code, location, named):
    repo = renamed(world)
    before = clone_state(world, repo)
    refused = world.tessr(repo, "retire", "--now", *argv, "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["location"]) == (1, code, location), refused.out
    said = f'{error["message"]} {error.get("found", "")}'
    assert all(item in said for item in named), (named, said)
    assert clone_state(world, repo) == before


def test_ac256_a_successor_colliding_with_a_row_by_hand_is_refused_at_its_name_naming_the_row(world):
    repo = renamed(world)
    with open(repo / NAMES, "a", encoding="utf-8", newline="\n") as handle:
        handle.write("| Gate |  | by hand |\n")
    before = clone_state(world, repo)
    refused = world.tessr(repo, "retire", "--now", "--name", "Acceptance criteria", "--by", "gate", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["location"]) == (1, "E-NAME-DUPLICATE", "global#gate"), refused.out
    assert f"{NAMES}:{HAND}:" in error["message"], error
    assert clone_state(world, repo) == before


def test_ac256_the_ignore_list_never_reaches_a_retired_names_citation(world):
    repo = rename_branch(world)
    write_lf(repo / ".tessera/ignore.toml",
             'schema = 1\n\n[[ignore]]\npath = "docs/a.md"\ncode = "E-CITE-NAME-RETIRED"\nreason = "kept"\n')
    checked = world.tessr(repo, "check", "--json")
    assert (checked.code, findings(checked)) == (1, [("E-IGNORE-CODE", ".tessera/ignore.toml#ignore[0].code")]), \
        checked.out
    assert "a retired name is rewritten, or quoted in a code span" in errors(checked)[0]["message"], \
        f"the refusal says where the escape is, the line that writes the name (ADR-23.2.2): {checked.out}"


# -- a global entry retired by its address -------------------------------------------------------------------------

def test_ac256_retiring_a_global_entry_retires_every_active_name_in_one_signed_commit(world):
    repo = rename_branch(world)
    for number, names in ((ENGINE, ["Engine"]), (AC, ["AC", "Acceptance criteria"])):
        head = ledger_head(world, repo)
        act = world.tessr(repo, "retire", "--now", gid(number), "--force")
        assert act.code == 0, act.out + act.err
        assert world.git(repo, "rev-list", "--count", f"{head}..{LEDGER_REF}") == "1"
        assert world.tessr(repo, "resolve", gid(number), "--json").json()["state"] == "retired"
        author, op, message = ledger_commit(world, repo)
        assert (author, op) == (SIGNER, f"retire {number}\n" + "".join(f"retire-name {number} {name}\n"
                                                                        for name in names)), (author, op)
        lines = message.splitlines()
        assert lines[:2] == [f"Retire {gid(number)}", ""] and \
            [line.split(":")[0] for line in lines[2:]] == [f'retire "{name}"' for name in names], message
        bindings = name_bindings(world, repo)
        assert all(bindings[name] == (number, "retired") for name in names), bindings


def superseded(world):
    """The fixture with `Engine` written in `docs/a.md`, once `GLOBAL-<Engine>` is retired by `GLOBAL-<Ledger>`."""
    repo = names_fixture(world)
    write_lf(repo / "docs/a.md", "# A\n\nThe Engine runs.\n")
    world.commit_all(repo, "a")
    head = ledger_head(world, repo)
    act = world.tessr(repo, "retire", "--now", gid(ENGINE), "--by", gid(LEDGER))
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", "--count", f"{head}..{LEDGER_REF}") == "1"
    return repo


def test_ac256_a_global_entry_retired_by_a_successor_records_it_in_one_signed_commit(world):
    repo = superseded(world)
    author, op, _ = ledger_commit(world, repo)
    assert (author, op) == (SIGNER, f"retire {ENGINE}\nretire-name {ENGINE} Engine\nsupersede {ENGINE} "
                                    f"{gid(LEDGER)}\n"), (author, op)
    assert world.ledger_file(repo, LEDGER_REF, "superseded") == f"{ENGINE}\t{gid(LEDGER)}\n"


def test_ac256_every_read_meeting_the_retired_global_entry_follows_its_successor(world):
    repo = superseded(world)
    chain = [{"address": gid(LEDGER), "title": "Ledger", "state": "bound", "name": "Ledger"}]
    resolved = world.tessr(repo, "resolve", gid(ENGINE))
    assert resolved.out.splitlines()[0] == f'{gid(ENGINE)}\tretired\t(superseded by "Ledger", bound)', resolved.out
    assert world.tessr(repo, "resolve", gid(ENGINE), "--json").json()["superseded_by"] == chain
    lines = world.tessr(repo, "brief", gid(ENGINE)).out.splitlines()
    node = next(index for index, line in enumerate(lines) if line.startswith(f"node: {gid(ENGINE)} "))
    assert lines[node + 1:node + 3] == ['superseded by: "Ledger" · bound', "next: tessr brief Ledger"], lines
    suggested = world.tessr(repo, "resolve", f"{gid(ENGINE)}0", "--json")
    nine = next(item for item in suggested.error()["suggestions"] if item["address"] == gid(ENGINE))
    assert (nine["why"].endswith("retired"), nine["superseded_by"]) == (True, chain), nine
    hinted = world.tessr(repo, "system", "hint", f"what did {gid(ENGINE)} say?", "--json")
    [item] = hinted.json()["items"]
    assert (item["address"], item["why"], item["superseded_by"]) == (
        gid(ENGINE), 'retired; superseded by "Ledger"', chain), item


def test_ac256_a_name_retired_with_its_entry_names_the_chain_and_a_readdress_to_its_last_hops_name(world):
    repo = superseded(world)
    drop_row(repo, "Engine")
    world.git(repo, "add", NAMES)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (1, [("E-CITE-NAME-RETIRED", "docs/a.md:3:5")]), staged.out
    [error] = errors(staged)
    assert 'superseded by "Ledger"' in error["message"] and gid(LEDGER) not in error["message"] + error["expected"] \
        and error["next"] == 'tessr fix name "Engine" "Ledger" --plan', error


def test_a_name_retired_with_an_entry_of_no_successor_is_never_offered_a_readdress(world):
    repo = names_fixture(world)
    write_lf(repo / "docs/a.md", "# A\n\nThe Engine runs.\n")
    world.commit_all(repo, "a")
    assert world.tessr(repo, "retire", "--now", gid(ENGINE), "--force").code == 0
    drop_row(repo, "Engine")
    world.git(repo, "add", NAMES)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (1, [("E-CITE-NAME-RETIRED", "docs/a.md:3:5")]), staged.out
    [error] = errors(staged)
    assert "readdress" not in error.get("next", ""), error


def test_a_registrys_entry_retired_by_a_global_successor_records_and_follows_it(world):
    repo = names_fixture(world)
    act = world.tessr(repo, "retire", "--now", "DEC-1", "--by", gid(LEDGER), "--json")
    assert (act.code, act.json().get("by")) == (0, gid(LEDGER)), act.out + act.err
    assert world.ledger_file(repo, "refs/tessera/alloc/dec", "superseded") == f"1\t{gid(LEDGER)}\n"
    resolved = world.tessr(repo, "resolve", "DEC-1", "--json")
    assert resolved.json()["superseded_by"] == [{"address": gid(LEDGER), "title": "Ledger", "state": "bound",
                                                 "name": "Ledger"}], resolved.out


# -- ADR-26.2.24.7: a retired name that nothing replaces is reworded by hand -----------------------------------------

RECALL_ROW = "| Recall | Withdrawn, stale, Shelf, shelf, Parked |  |"
COMMON = "write it as a common word, in lower case or in other words"
OTHER = "write it in other words"


def withdrawn(world):
    """The names fixture with `Recall` declared under five aliases, four of them retired with no successor
    (`Withdrawn`; `stale`, declared in lower case; `Shelf`, whose lower-case form `shelf` the same row declares and
    the ledger binds) and `Parked` retired `--by "Recall"`; then the row holding `Recall` and `shelf` alone, and one
    prose line for each retired alias, all staged."""
    repo = names_fixture(world)
    minted = world.tessr(repo, "mint", "global", "Recall", "--alias", "Withdrawn", "--alias", "stale", "--alias",
                         "Shelf", "--alias", "shelf", "--alias", "Parked")
    assert minted.code == 0 and RECALL_ROW in (repo / NAMES).read_text("utf-8"), minted.out + minted.err
    world.commit_all(repo, "Recall and its aliases")
    for argv in (("Withdrawn",), ("stale",), ("Shelf",), ("Parked", "--by", "Recall")):
        retired = world.tessr(repo, "retire", "--now", "--name", *argv)
        assert retired.code == 0, retired.out + retired.err
    write_lf(repo / NAMES, (repo / NAMES).read_text("utf-8").replace(RECALL_ROW, "| Recall | shelf |  |"))
    write_lf(repo / "docs/notes.md", "# Notes\n\nthe Withdrawn item.\n\na stale item.\n\nthe Shelf item.\n\n"
                                     "the Parked item.\n")
    world.git(repo, "add", "-A")
    return repo


def test_a_retired_name_nothing_replaces_is_told_to_be_reworded_and_lower_case_only_where_it_clears(world):
    """A Citation of a name retired alone with no successor, which the tree no longer declares: `tessr fix name`
    proves no rewrite of it, so its `next:` is the edit by hand, the two lines byte for byte, and names no `tessr fix
    name`. Lower case is offered only where it cites nothing: a name declared in lower case, and a name whose
    lower-case form the ledger binds, are told `write it in other words`. A name retired `--by` keeps `tessr fix name
    --plan`, which rewrites its Citation. Doing what the `next:` says clears the finding."""
    repo = withdrawn(world)
    text = world.tessr(repo, "check", "--tree", "staged")
    lines = text.err.splitlines()
    at = lines.index('tessr: error[E-CITE-NAME-RETIRED]: docs/notes.md:3:5: "Withdrawn" is a retired name with no '
                     'successor, and this tree no longer declares it; expected no retired name, found the retired name '
                     '"Withdrawn".')
    assert lines[at + 1] == f"  next: {COMMON}", text.err
    found = {error["location"]: error["next"] for error in errors(world.tessr(repo, "check", "--tree", "staged",
                                                                               "--json"))}
    assert found == {"docs/notes.md:3:5": COMMON, "docs/notes.md:5:3": OTHER, "docs/notes.md:7:5": OTHER,
                     "docs/notes.md:9:5": "tessr fix name --plan"}, found
    assert [line for line in lines if line.startswith("  next: ") and "tessr fix name" in line] == \
        ["  next: tessr fix name --plan"], text.err

    fixed = world.tessr(repo, "fix", "name")
    assert fixed.code == 0 and "the Recall item." in (repo / "docs/notes.md").read_text("utf-8"), fixed.out + fixed.err
    write_lf(repo / "docs/notes.md", (repo / "docs/notes.md").read_text("utf-8")
             .replace("the Withdrawn item", "the withdrawn item").replace("a stale item", "an old item")
             .replace("the Shelf item", "the item put aside"))
    world.git(repo, "add", "-A")
    cleared = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (cleared.code, findings(cleared)) == (0, []), cleared.out
    lowered = world.tessr(repo, "check", "--tree", "staged")
    write_lf(repo / "docs/notes.md", (repo / "docs/notes.md").read_text("utf-8").replace("the item put aside",
                                                                                          "the shelf item"))
    world.git(repo, "add", "-A")
    cited = name_citers(world, repo, gid(counter_of(world, repo)), "staged")
    assert lowered.code == 0 and ("docs/notes.md", 7, "shelf") in cited, \
        f"`Shelf` in lower case is the name `shelf`, which cites Recall: lower case would not write a common word: {cited}"


def counter_of(world, repo) -> int:
    """The number of the fixture's last global entry, `Recall`."""
    return int(world.ledger_file(repo, LEDGER_REF, "counter"))


# -- ADR-26.2.24.11, ADR-34.2.8: status shows a tombstone, and every name that is not active ---------------------------

def test_status_shows_a_retired_names_row_and_every_name_of_an_entry_that_is_not_active(world):
    """A retired name whose row a declaring file still holds is a tombstone and no finding, so `tessr status <the
    Global registry>` is where it shows: a retired global entry is printed with its row, name and place, as a
    retired Entry's file is in any other Registry, its `--json` item holding the row's `title`, `path` and `line`.
    Under each entry, one line per name of it that is not active, in the names record's order, whether a row still
    declares it or not, its `--json` item's `names` holding the same (ADR-34.2.8). Once the row is gone, the retired
    entry's line holds the primary name its ledger row records, its number and its state."""
    repo = names_fixture(world)
    minted = world.tessr(repo, "mint", "global", "Recall", "--alias", "Withdrawn", "--alias", "Parked")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "Recall")
    for argv in (("--name", "Withdrawn"), ("--name", "Parked"), (gid(ENGINE), "--force", "--reason", "gone")):
        retired = world.tessr(repo, "retire", "--now", *argv)
        assert retired.code == 0, retired.out + retired.err
    names = (repo / NAMES).read_text("utf-8").splitlines()
    engine, recall = (next(at for at, line in enumerate(names, 1) if line.startswith(f"| {name} |"))
                      for name in ("Engine", "Recall"))
    listed = world.tessr(repo, "status", "global").out.splitlines()
    at = listed.index(f'{gid(ENGINE)} "Engine" · retired · {NAMES}:{engine}')
    assert listed[at + 1:at + 5] == ['  "Engine" · retired',
                                     f'{gid(ENGINE + 1)} "Recall" · bound · {NAMES}:{recall}',
                                     '  "Parked" · retired', '  "Withdrawn" · retired'], listed
    ledger = f'{gid(LEDGER)} "Ledger" · bound · {NAMES}:{names.index("| Ledger |  |  |") + 1}'
    assert listed[listed.index(ledger) + 1].startswith(f"{gid(LEDGER + 1)} "), \
        f"an entry whose every name is active has no line under it: {listed}"
    items = {item["address"]: item for item in world.tessr(repo, "status", "global", "--json").json()["entries"]}
    assert items[gid(ENGINE)] == {"address": gid(ENGINE), "title": "Engine", "state": "retired", "path": NAMES,
                                  "line": engine, "names": [{"name": "Engine", "state": "retired",
                                                             "successor": None, "restored_from": None}]}, items[gid(ENGINE)]
    assert [item["name"] for item in items[gid(ENGINE + 1)]["names"]] == ["Parked", "Withdrawn"] and \
        items[gid(LEDGER)]["names"] == [], items
    drop_row(repo, "Engine")
    write_lf(repo / NAMES, (repo / NAMES).read_text("utf-8").replace("Withdrawn, Parked", "Withdrawn"))
    after = world.tessr(repo, "status", "global", "--tree", "worktree").out.splitlines()
    at = after.index(f'{gid(ENGINE)} "Engine" · retired')
    assert after[at + 1:at + 5] == ['  "Engine" · retired',
                                    f'{gid(ENGINE + 1)} "Recall" · bound · {NAMES}:{recall - 1}',
                                    '  "Parked" · retired', '  "Withdrawn" · retired'], \
        f"a retired entry no row declares is printed with its ledger's primary name, and a retired name no row " \
        f"declares any more is listed still: {after}"
    world.commit_all(repo, "Engine's row removed, Parked's alias removed")
    drop_row(repo, "Recall")
    unbound = world.tessr(repo, "status", "global", "--tree", "worktree").out.splitlines()
    assert f"{gid(ENGINE + 1)} · unbound" in unbound, \
        f"an Entry that is not retired and that no row declares prints no name: {unbound}"
    retired = world.tessr(repo, "retire", "--now", gid(ENGINE + 1), "--force")
    assert retired.code == 0, retired.out + retired.err
    gone = world.tessr(repo, "status", "global", "--tree", "worktree").out.splitlines()
    assert f'{gid(ENGINE + 1)} "Recall" · retired' in gone, \
        f'the primary name is the one the row\'s locator records, not the first the names record binds, "Parked": {gone}'



def test_a_retired_registrys_entry_no_configuration_declares_prints_no_name_and_lists_its_names_under_it(world):
    """A registry's row in the global ledger is located at the registry's key (ADR-23.2.6), which records no name, and
    the names record keeps its names in byte order, "DR" before "Decisions": once the registry is no longer declared,
    its retired entry prints its number and state, with no name chosen by that order, and its names under it
    (ADR-34.2.8)."""
    repo = named_fixture(world)
    retired = world.tessr(repo, "retire", "--now", gid(1), "--force")
    assert retired.code == 0, retired.out + retired.err
    other = NAMED_REGISTRIES.replace("[registries.dec", "[registries.oth").replace('prefix = "DEC"', 'prefix = "OTH"') \
        .replace('names = ["Decisions", "DR"]', 'names = ["Others"]').replace('"docs/dec"', '"docs/oth"')
    world.write_config(repo, other + GLOBAL_REGISTRIES, remote="")
    listed = world.tessr(repo, "status", "global", "--tree", "worktree")
    assert listed.code == 0, listed.out + listed.err
    lines = listed.out.splitlines()
    at = lines.index(f"{gid(1)} · retired")
    assert lines[at + 1:at + 3] == ['  "DR" · retired', '  "Decisions" · retired'], lines
