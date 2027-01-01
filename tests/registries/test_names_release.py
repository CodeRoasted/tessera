"""AC-257: a retired name becomes plain words only by an explicit release, landed with the commit that removes it, and
a name is never granted twice (ADR-23.2.4).

Every clause runs the CLI on the repository of AC-256 once the branch `rename` landed on `main` with its `readdress`
(`support.names.landed`): "Ledger" (`GLOBAL-2`) is retired, succeeded by "Allocation ledger", and `main` no longer
declares it. `docs/z.md`, written and staged (a citation is read in a tracked file), cites "Ledger" twice, so the plan has lines to list and the
release counts to sign. What a refusal must leave untouched is read from the ledger and the clone; what an act records
is read from its ledger commit, and the counts it signed from a second producer, the plan run before it. The word
decommissioned in one commit, and the fallback onto "Engine", start from the names fixture itself."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import stamp_block
from support.names import (LEDGER_REF, NAMES, NUMBER, RECORD, clone_state, drop_row, errors, findings, gid,
                           landed, ledger_commit, ledger_head, name_bindings, name_citers, named_fixture,
                           names_fixture, record_configuration, refusal, renamed, worktree_stamp)
from support.world import write_lf

LEDGER = NUMBER["Ledger"]
ENGINE = NUMBER["Engine"]
LEDGER_ROW = 5
"""The line of the row declaring "Ledger" before the rename lands: the fixture's first row."""
ENGINE_ROW = 13
"""The line of the row declaring "Engine": the fixture's ninth and last row."""
SIGNER = "Test <test@example.invalid>"
Z = "docs/z.md"
INDEX_ROW = 14
"""The line of the row declaring "Ledger index", the fixture's tenth, below its nine."""


def cited(world, repo: Path) -> Path:
    """`landed` with `docs/z.md` citing "Ledger" on two lines, staged and not committed."""
    write_lf(repo / Z, "# Z\n\nthe Ledger again\n\nand the Ledger once more\n")
    world.git(repo, "add", Z)
    return repo


def release(world, repo: Path, name: str = "Ledger", *flags: str):
    now = () if "--plan" in flags else ("--now",)
    return world.tessr(repo, "retire", *now, "--name", name, "--release", *flags, "--json")


# -- the plan and the act -----------------------------------------------------------------------------------------


def selection(configuration: dict) -> dict:
    """`check --json`'s configuration less its `baseline`, which is null on this fixture, and its `loosens`, both of which
    `check` alone reports (UGD-7.1): the configuration a plan names is the one `check` selects."""
    assert configuration["baseline"] is None, configuration
    return {key: value for key, value in configuration.items() if key not in ("baseline", "loosens")}

def test_ac257_the_release_plan_lists_every_line_citing_the_name_and_what_it_becomes_and_writes_nothing(world):
    repo = cited(world, landed(world))
    before = clone_state(world, repo)
    plan = release(world, repo, "Ledger", "--plan")
    assert plan.code == 0, plan.out + plan.err
    planned = plan.json()["release"]
    assert [(line["path"], line["line"], line["column"], line["becomes"]) for line in planned["lines"]] == [
        (Z, 3, 5, []), (Z, 5, 9, [])], "each line, and what each becomes: plain words, no shorter name there"
    assert planned["next"][0] == "tessr fix name --plan", "a recorded successor names the readdress first"
    assert clone_state(world, repo) == before, "the plan wrote"


def test_ac257_the_release_is_one_signed_ledger_commit_recording_the_counts_its_plan_printed(world):
    repo = cited(world, landed(world))
    plan = release(world, repo, "Ledger", "--plan")
    counted = (plan.json()["release"]["citations"], plan.json()["release"]["files"])
    assert counted == (2, 1), plan.out
    stamp, head = worktree_stamp(world, repo), ledger_head(world, repo)
    act = release(world, repo)
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", f"{head}..{LEDGER_REF}").splitlines() == [ledger_head(world, repo)], \
        "one ledger commit"
    assert name_bindings(world, repo)["Ledger"] == (LEDGER, "released")
    author, op, message = ledger_commit(world, repo)
    assert (author, op) == (SIGNER, f"release-name {LEDGER} Ledger\n"), (author, op)
    assert message.splitlines() == [f'Release "Ledger" of {gid(LEDGER)}', "",
                                     f'release "Ledger": 2 citations in 1 file at {stamp}'], message


def test_ac257_a_released_name_written_in_prose_is_plain_words(world):
    repo = cited(world, landed(world))
    held = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (held.code, findings(held)) == (1, [("E-CITE-NAME-RETIRED", f"{Z}:3:5"),
                                               ("E-CITE-NAME-RETIRED", f"{Z}:5:9")]), \
        f"before the release the staged prose is refused: {held.out}"
    assert release(world, repo).code == 0
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (0, []), staged.out
    assert [citer for citer in name_citers(world, repo, "Allocation ledger", "staged") if citer[0] == Z] == [], \
        "brief lists no citation of a released name"


@pytest.mark.parametrize("plan", [(), ("--plan",)], ids=["act", "plan"])
def test_ac257_a_release_while_the_working_tree_declares_the_name_is_refused_at_its_row_and_writes_nothing(world, plan):
    repo = renamed(world)
    world.git(repo, "checkout", "-q", "main")
    assert "| Ledger |" in (repo / NAMES).read_text(encoding="utf-8"), "main's working tree declares Ledger"
    before, head = clone_state(world, repo), ledger_head(world, repo)
    refused = release(world, repo, "Ledger", *plan)
    error = refused.json()["refusal"] if plan else refused.error()
    if plan:
        assert "release" in refused.json(), "a release plan computes all the same, then gives the refusal (ADR-26.2.24.3)"
    assert (refused.code, error["code"], error["location"]) == (1, "E-RETIRE-RELEASE", "global#Ledger"), refused.out
    assert f"{NAMES}:{LEDGER_ROW}" in f'{error["message"]} {error["found"]}', \
        f"the refusal names the row that declares the name: {error}"
    assert (clone_state(world, repo), ledger_head(world, repo)) == (before, head)


# -- a released name is never granted again -----------------------------------------------------------------------

def test_ac257_minting_a_retired_or_released_name_is_refused_naming_its_state(world):
    repo = landed(world)
    for state in ("retired", "released"):
        if state == "released":
            assert release(world, repo).code == 0
        before = clone_state(world, repo)
        minted = world.tessr(repo, "mint", "global", "Ledger", "--json")
        code, error, message = refusal(minted)
        assert (code, error) == (1, "E-NAME-TAKEN") and f"({state})" in message, minted.out
        assert clone_state(world, repo) == before


def test_ac257_a_row_declaring_a_released_name_is_refused_alone_and_the_entry_keeps_its_own_row(world):
    repo = landed(world)
    assert release(world, repo).code == 0
    text = (repo / NAMES).read_text(encoding="utf-8")
    write_lf(repo / NAMES, text.replace("| Allocation ledger |", "| Ledger |  | by hand |\n| Allocation ledger |", 1))
    world.git(repo, "add", NAMES)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (1, [("E-NAME-RELEASED", f"{NAMES}:5:3")]), \
        f"no E-NAME-DUPLICATE beside it: a released name binds no row: {staged.out}"
    resolved = world.tessr(repo, "resolve", gid(LEDGER), "--tree", "staged", "--json")
    assert (resolved.code, resolved.json()["path"], resolved.json()["lines"]) == (0, NAMES, [6, 6]), \
        f"the entry stays bound by its own row, below the hand row: {resolved.out}"


# -- the refusals' order, each writing nothing --------------------------------------------------------------------

def test_ac257_releasing_an_entrys_one_active_name_is_refused_for_the_entry_before_the_default_branch(world):
    repo = landed(world)
    before = clone_state(world, repo)
    refused = release(world, repo, "Allocation ledger")
    assert refusal(refused)[:2] == (1, "E-RETIRE-NAME"), \
        f"main declares the name too, yet the ledger's refusal comes first: {refused.out}"
    assert clone_state(world, repo) == before


def test_ac257_a_successor_for_a_retired_or_released_name_is_refused_and_one_beside_a_release_is_a_usage_error(world):
    repo = landed(world)
    for state in ("retired", "released"):
        if state == "released":
            assert release(world, repo).code == 0
        before = clone_state(world, repo)
        refused = world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Gate", "--json")
        error = refused.error()
        assert (refused.code, error["code"]) == (1, "E-RETIRE-STATE") and state in error["found"], refused.out
        assert clone_state(world, repo) == before
        usage = release(world, repo, "Ledger", "--by", "Gate")
        assert refusal(usage)[:2] == (1, "E-CLI-USAGE"), f"a release names no successor ({state}): {usage.out}"
        assert clone_state(world, repo) == before


# -- a release in the act that retires the name -------------------------------------------------------------------

def test_ac257_releasing_an_active_name_retires_and_releases_it_in_one_signed_ledger_commit(world):
    repo = landed(world)
    world.git(repo, "checkout", "-q", "-b", "valve")
    minted = world.tessr(repo, "mint", "global", "Valve", "--alias", "VLV", "--json")
    assert minted.code == 0, minted.out + minted.err
    valve = minted.json()["number"]
    write_lf(repo / "docs/v.md", "# V\n\nthe VLV opens\n")
    world.commit_all(repo, "Valve, cited as VLV")
    assert "Valve" not in world.git(repo, "show", f"main:{NAMES}"), "the row of Valve is not on main"
    before, head = clone_state(world, repo), ledger_head(world, repo)
    declared = release(world, repo, "VLV")
    assert refusal(declared)[:2] == (1, "E-RETIRE-RELEASE"), f"the working tree declares VLV: {declared.out}"
    usage = release(world, repo, "VLV", "--by", "Valve 2")
    assert refusal(usage)[:2] == (1, "E-CLI-USAGE"), f"a release names no successor: {usage.out}"
    assert (clone_state(world, repo), ledger_head(world, repo)) == (before, head)
    text = (repo / NAMES).read_text(encoding="utf-8")
    assert text.count("| Valve | VLV |") == 1, text
    write_lf(repo / NAMES, text.replace("| Valve | VLV |", "| Valve |  |"))
    plan = release(world, repo, "VLV", "--plan")
    assert plan.code == 0, plan.out + plan.err
    [retired] = plan.json()["names"]
    counts = {"retire": (retired["citations"], retired["files"]),
              "release": (plan.json()["release"]["citations"], plan.json()["release"]["files"])}
    assert counts == {"retire": (1, 1), "release": (1, 1)}, plan.out
    stamp, head = worktree_stamp(world, repo), ledger_head(world, repo)
    act = release(world, repo, "VLV")
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", f"{head}..{LEDGER_REF}").splitlines() == [ledger_head(world, repo)], \
        "one ledger commit"
    assert (act.json()["plan"], act.json()["ledger"], "configuration" in act.json()) == (
        False, ledger_head(world, repo), False), f"an act carries its commit, a plan the configuration: {act.out}"
    author, op, message = ledger_commit(world, repo)
    assert (author, op) == (SIGNER, f"retire-name {valve} VLV\nrelease-name {valve} VLV\n"), (author, op)
    assert message.splitlines() == [f'Retire "VLV" of {gid(valve)}', "",
                                     f'retire "VLV": 1 citation in 1 file at {stamp}',
                                     f'release "VLV": 1 citation in 1 file at {stamp}'], message
    bindings = name_bindings(world, repo)
    assert (bindings["Valve"], bindings["VLV"]) == ((valve, "active"), (valve, "released")), bindings


# -- a release reddens only a tree that declares the name while the default branch does not -----------------------

def indexed(world) -> tuple[Path, int]:
    """`landed` with `docs/record.md` a record writing `the Ledger index`, "Ledger index" minted on `main` in a row,
    the branch `old-index` made from `main`, then on `main` "Ledger index" retired with its entry and its row removed.
    The number of "Ledger index"."""
    repo = landed(world)
    record_configuration(world, repo)
    write_lf(repo / RECORD, "# Record\n\nthe Ledger index\n")
    world.commit_all(repo, "the record")
    minted = world.tessr(repo, "mint", "global", "Ledger index", "--json")
    assert minted.code == 0, minted.out + minted.err
    index = minted.json()["number"]
    world.commit_all(repo, "Ledger index")
    world.git(repo, "branch", "old-index")
    retired = world.tessr(repo, "retire", "--now", gid(index), "--force")
    assert retired.code == 0, retired.out + retired.err
    drop_row(repo, "Ledger index")
    world.commit_all(repo, "the row of Ledger index removed")
    return repo, index


def record_names(result) -> list[tuple[str, int, str, str]]:
    """The name citations a `check --json` lists under `records`: path, line, span and the address cited."""
    return [(item["path"], item["line"], item["span"], item["address"]) for item in result.json()["history"]
            if item["kind"] == "name"]


def test_ac257_the_plan_lists_a_records_citation_falling_back_onto_a_shorter_name(world):
    repo, index = indexed(world)
    main = world.tessr(repo, "check", "--tree", "main", "--json")
    assert (main.code, record_names(main)) == (0, [(RECORD, 3, "Ledger index", gid(index))]), main.out
    before = clone_state(world, repo)
    plan = release(world, repo, "Ledger index", "--plan")
    assert plan.code == 0, plan.out + plan.err
    [line] = plan.json()["release"]["lines"]
    assert (line["path"], line["line"], [(item["name"], item["address"], item["verdict"]) for item in line["becomes"]]) \
        == (RECORD, 3, [("Ledger", gid(LEDGER), "history")]), \
        f"the difference of two scans: the span falls back onto 'Ledger', in a record: {plan.out}"
    assert "tessr fix name --plan" not in plan.json()["release"]["next"], "no successor, no readdress"
    assert clone_state(world, repo) == before, "the plan wrote"
    assert release(world, repo, "Ledger index").code == 0
    after = world.tessr(repo, "check", "--tree", "main", "--json")
    assert (after.code, record_names(after)) == (0, [(RECORD, 3, "Ledger", gid(LEDGER))]), after.out


def test_ac257_a_branch_still_declaring_the_released_name_is_refused_at_its_row_until_it_merges_main(world):
    repo, _ = indexed(world)
    before = world.tessr(repo, "check", "--tree", "old-index", "--json")
    assert (before.code, findings(before)) == (0, []), before.out
    assert release(world, repo, "Ledger index").code == 0
    after = world.tessr(repo, "check", "--tree", "old-index", "--json")
    assert (after.code, findings(after)) == (1, [("E-NAME-RELEASED", f"{NAMES}:{INDEX_ROW}:3")]), after.out
    [error] = errors(after)
    assert error["next"].startswith("if this branch has not merged the release yet: git merge main; "), error
    world.git(repo, "checkout", "-q", "old-index")
    world.git(repo, "merge", "-q", "--no-edit", "main")
    merged = world.tessr(repo, "check", "--tree", "old-index", "--json")
    assert (merged.code, findings(merged)) == (0, []), merged.out


# -- a word decommissioned in one commit ----------------------------------------------------------------------------

A = "docs/a.md"


def engine_cited(world) -> tuple[Path, str]:
    """The names fixture with `DEC-2`, "Engine and errors", and `docs/a.md` writing "Engine" at a sentence start and
    mid-sentence, landed on `main`; the branch `stale` made from `main`, and `decom` made from it and checked out.
    The path of `DEC-2`'s file."""
    repo = names_fixture(world)
    minted = world.tessr(repo, "mint", "dec", "Engine and errors", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "DEC-2"), minted.out + minted.err
    dec = minted.json()["path"]
    assert (repo / dec).read_text(encoding="utf-8").startswith("# DEC-2 — Engine and errors\n"), dec
    write_lf(repo / A, "# A\n\nEngine starts first.\n\nAfter it, the Engine runs.\n")
    world.commit_all(repo, "DEC-2, and a.md writing Engine")
    world.git(repo, "branch", "stale")
    world.git(repo, "checkout", "-q", "-b", "decom")
    return repo, dec


def engine_lines(world, repo: Path, tree: str) -> list[tuple[str, int, str | None]]:
    """The citations of "Engine" `brief` lists in `tree`, by name."""
    return sorted(citer for citer in name_citers(world, repo, gid(ENGINE), tree) if citer[2] == "Engine")


def test_ac257_an_entry_is_decommissioned_in_one_commit_its_prose_unchanged_and_main_green_throughout(world):
    repo, dec = engine_cited(world)
    lines = [(A, 3, "Engine"), (A, 5, "Engine"), (dec, 1, "Engine")]
    main = world.tessr(repo, "check", "--tree", "main", "--json")
    assert (main.code, findings(main)) == (0, []), main.out
    assert engine_lines(world, repo, "main") == sorted(lines), "the three lines cite Engine on main"
    before, head = clone_state(world, repo), ledger_head(world, repo)
    refused = world.tessr(repo, "retire", "--now", gid(ENGINE), "--force", "--release", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["location"]) == (1, "E-RETIRE-RELEASE", "global#Engine"), refused.out
    assert f"{NAMES}:{ENGINE_ROW}" in f'{error["message"]} {error["found"]}', error
    for argv in (("DEC-1", "--release"),):
        usage = world.tessr(repo, "retire", "--now", *argv, "--json")
        assert refusal(usage)[:2] == (1, "E-CLI-USAGE"), f"retire {argv}: {usage.out}"
    assert (clone_state(world, repo), ledger_head(world, repo)) == (before, head), "a refusal wrote"
    drop_row(repo, "Engine")
    unstaged = clone_state(world, repo)
    plan = world.tessr(repo, "retire", gid(ENGINE), "--force", "--release", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    [planned] = plan.json()["releases"]
    assert (planned["name"], sorted((line["path"], line["line"], line["becomes"]) for line in planned["lines"])) == (
        "Engine", [(A, 3, []), (A, 5, []), (dec, 1, [])]), f"the three lines, each plain words: {plan.out}"
    assert (clone_state(world, repo), ledger_head(world, repo)) == (unstaged, head), "the plan wrote"
    stamp = worktree_stamp(world, repo)
    act = world.tessr(repo, "retire", "--now", gid(ENGINE), "--force", "--release", "--json")
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", f"{head}..{LEDGER_REF}").splitlines() == [ledger_head(world, repo)], \
        "one ledger commit"
    assert (act.json()["ledger"], "configuration" in act.json()) == (ledger_head(world, repo), False), \
        f"an act carries its commit, a plan the configuration in its place: {act.out}"
    author, op, message = ledger_commit(world, repo)
    assert (author, op) == (SIGNER, f"retire {ENGINE}\nretire-name {ENGINE} Engine\nrelease-name {ENGINE} Engine\n"), \
        (author, op)
    assert message.splitlines() == [f"Retire {gid(ENGINE)}", "", f'retire "Engine": 3 citations in 2 files at {stamp}',
                                     f'release "Engine": 3 citations in 2 files at {stamp}'], message
    assert name_bindings(world, repo)["Engine"] == (ENGINE, "released")
    resolved = world.tessr(repo, "resolve", gid(ENGINE), "--json")
    assert (resolved.code, resolved.json()["state"]) == (0, "retired"), resolved.out
    held = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (held.code, findings(held)) == (0, []), f"the index declares Engine, as main does: {held.out}"
    assert engine_lines(world, repo, "staged") == sorted(lines), "the release is not in effect in the index yet"
    world.git(repo, "add", NAMES)
    for scope in ((), ("--changed",)):
        staged = world.tessr(repo, "check", "--tree", "staged", *scope, "--json")
        assert (staged.code, findings(staged)) == (0, []), f"the removing commit's check {scope}: {staged.out}"
    assert engine_lines(world, repo, "staged") == [], "Engine is plain words in the removing commit"
    world.git(repo, "commit", "-q", "-m", "Engine decommissioned")
    assert world.git(repo, "diff", "--name-only", "main", "decom").splitlines() == [NAMES], \
        "the commit changes the declaring file alone: the prose is byte-unchanged"
    for tree in ("main", "stale"):
        before_landing = world.tessr(repo, "check", "--tree", tree, "--json")
        assert (before_landing.code, findings(before_landing)) == (0, []), \
            f"{tree} before decom lands: {before_landing.out}"
        assert engine_lines(world, repo, tree) == sorted(lines), f"{tree} still cites Engine"
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-edit", "decom")
    landed_main = world.tessr(repo, "check", "--tree", "main", "--json")
    assert (landed_main.code, findings(landed_main)) == (0, []), landed_main.out
    assert engine_lines(world, repo, "main") == [], "Engine is plain words on main once decom lands"
    stale = world.tessr(repo, "check", "--tree", "stale", "--json")
    assert (stale.code, findings(stale)) == (1, [("E-NAME-RELEASED", f"{NAMES}:{ENGINE_ROW}:3")]), stale.out
    [error] = errors(stale)
    assert error["next"].startswith("if this branch has not merged the release yet: git merge main; "), error
    world.git(repo, "checkout", "-q", "stale")
    world.git(repo, "merge", "-q", "--no-edit", "main")
    merged = world.tessr(repo, "check", "--tree", "stale", "--json")
    assert (merged.code, findings(merged)) == (0, []), merged.out


def test_a_decommission_prints_its_plan_as_a_plan_and_its_act_as_done(world):
    repo = names_fixture(world)
    write_lf(repo / A, "# A\n\nAfter it, the Engine runs.\n")
    world.commit_all(repo, "a.md cites Engine")
    drop_row(repo, "Engine")
    plan = world.tessr(repo, "retire", gid(ENGINE), "--force", "--release", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert [line for line in plan.out.splitlines() if line.startswith((gid(ENGINE), '"Engine"'))] == [
        f"{gid(ENGINE)}\twould be retired", '"Engine" would make 1 citation in 1 file',
        f'{gid(ENGINE)}\twould release "Engine": 1 citation in 1 file'], plan.out
    act = world.tessr(repo, "retire", "--now", gid(ENGINE), "--force", "--release")
    assert act.code == 0, act.out + act.err
    assert [line for line in act.out.splitlines() if line.startswith((gid(ENGINE), '"Engine"'))] == [
        f"{gid(ENGINE)}\tretired", '"Engine" makes 1 citation in 1 file',
        f'{gid(ENGINE)}\treleased "Engine": 1 citation in 1 file'], f"the act reads as done, not planned: {act.out}"
    assert "next:" not in act.out, act.out


def test_ac257_a_decommissioned_names_span_falls_back_onto_the_shorter_name_its_plan_lists(world):
    repo = names_fixture(world)
    minted = world.tessr(repo, "mint", "global", "Engine room", "--json")
    assert minted.code == 0, minted.out + minted.err
    room = minted.json()["number"]
    write_lf(repo / A, "# A\n\nThe Engine room is warm.\n")
    world.commit_all(repo, "Engine room, cited")
    drop_row(repo, "Engine room")
    plan = world.tessr(repo, "retire", gid(room), "--force", "--release", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    [planned] = plan.json()["releases"]
    assert [(line["path"], line["line"], [(item["name"], item["address"], item["span"], item["verdict"])
                                          for item in line["becomes"]]) for line in planned["lines"]] == [
        (A, 3, [("Engine", gid(ENGINE), "Engine", "resolves")])], f"N7 takes the shorter name: {plan.out}"
    act = world.tessr(repo, "retire", "--now", gid(room), "--force", "--release", "--json")
    assert act.code == 0, act.out + act.err
    world.git(repo, "add", NAMES)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (0, []), staged.out
    assert (A, 3, "Engine") in name_citers(world, repo, "Engine", "staged"), "the span now cites Engine"


def test_an_entrys_names_are_released_at_once_in_the_names_records_order_the_one_retired_before_included(world):
    """Decommissioning an entry releases every name the ledger binds to it and has not released, the one
    retired before included, in the names record's order, each plan computed with all of them released at once."""
    repo = names_fixture(world)
    minted = world.tessr(repo, "mint", "global", "Boiler room", "--alias", "Boiler", "--json")
    assert minted.code == 0, minted.out + minted.err
    boiler = minted.json()["number"]
    write_lf(repo / A, "# A\n\nThe Boiler room is warm.\n\nAfter it, the Boiler hums.\n")
    world.commit_all(repo, "Boiler room, cited by both its names")
    alias = world.tessr(repo, "retire", "--now", "--name", "Boiler", "--json")
    assert alias.code == 0, alias.out + alias.err
    order = [name for name, (number, _) in name_bindings(world, repo).items() if number == boiler]
    assert sorted(order) == ["Boiler", "Boiler room"], order
    before, head = clone_state(world, repo), ledger_head(world, repo)
    refused = world.tessr(repo, "retire", "--now", gid(boiler), "--force", "--release", "--json")
    assert (refused.code, refused.error()["location"]) == (1, f"global#{order[0]}"), \
        f"the first declared name in the names record's order: {refused.out}"
    assert (clone_state(world, repo), ledger_head(world, repo)) == (before, head), "the refusal wrote"
    drop_row(repo, "Boiler room")
    plan = world.tessr(repo, "retire", gid(boiler), "--force", "--release", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    assert {planned["name"]: [(line["path"], line["line"], line["becomes"]) for line in planned["lines"]]
            for planned in plan.json()["releases"]} == {"Boiler room": [(A, 3, [])], "Boiler": [(A, 5, [])]}, \
        f"released at once, the span of Boiler room never falls back onto Boiler: {plan.out}"
    assert [planned["name"] for planned in plan.json()["releases"]] == order, plan.out
    act = world.tessr(repo, "retire", "--now", gid(boiler), "--force", "--release", "--json")
    assert act.code == 0, act.out + act.err
    _, op, _ = ledger_commit(world, repo)
    assert op == "".join([f"retire {boiler}\n", f"retire-name {boiler} Boiler room\n"]
                         + [f"release-name {boiler} {name}\n" for name in order]), op
    bindings = name_bindings(world, repo)
    assert (bindings["Boiler room"], bindings["Boiler"]) == ((boiler, "released"), (boiler, "released")), bindings
    world.git(repo, "add", NAMES)
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (0, []), f"both lines are plain words: {staged.out}"


def test_ac257_a_retired_entrys_remaining_names_are_released_alone_and_none_left_is_refused(world):
    repo = names_fixture(world)
    write_lf(repo / A, "# A\n\nAfter it, the Engine runs.\n")
    world.commit_all(repo, "a.md cites Engine")
    retired = world.tessr(repo, "retire", "--now", gid(ENGINE), "--force", "--json")
    assert retired.code == 0, retired.out + retired.err
    drop_row(repo, "Engine")
    head = ledger_head(world, repo)
    for plan in ((), ("--plan",)):
        both = world.tessr(repo, "retire", gid(ENGINE), "--by", "DEC-1", "--release", *(plan or ("--now",)), "--json")
        assert refusal(both)[:2] == (1, "E-CLI-USAGE"), f"a first successor and a release are two acts {plan}: {both.out}"
        assert ledger_head(world, repo) == head, f"the refusal {plan} wrote"
    plan = world.tessr(repo, "retire", gid(ENGINE), "--release", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    [planned] = plan.json()["releases"]
    assert (planned["name"], planned["citations"], planned["files"]) == ("Engine", 1, 1), plan.out
    stamp = worktree_stamp(world, repo)
    act = world.tessr(repo, "retire", "--now", gid(ENGINE), "--release", "--json")
    assert act.code == 0, act.out + act.err
    assert world.git(repo, "rev-list", f"{head}..{LEDGER_REF}").splitlines() == [ledger_head(world, repo)]
    author, op, message = ledger_commit(world, repo)
    assert (author, op) == (SIGNER, f"release-name {ENGINE} Engine\n"), (author, op)
    assert message.splitlines() == [f"Release {gid(ENGINE)}", "",
                                     f'release "Engine": 1 citation in 1 file at {stamp}'], \
        f"the counts its plan printed, at the working tree's coordinate: {message}"
    before = clone_state(world, repo)
    again = world.tessr(repo, "retire", "--now", gid(ENGINE), "--release", "--json")
    assert refusal(again)[:2] == (1, "E-RETIRE-STATE"), f"no name left to release: {again.out}"
    assert clone_state(world, repo) == before
    superseded = world.tessr(repo, "retire", "--now", gid(ENGINE), "--by", "DEC-1", "--json")
    assert superseded.code == 0, superseded.out + superseded.err
    _, op, message = ledger_commit(world, repo)
    assert (op, message.splitlines()) == (f"supersede {ENGINE} DEC-1\n", [f"Supersede {gid(ENGINE)}"]), (op, message)
    resolved = world.tessr(repo, "resolve", gid(ENGINE), "--json")
    assert [hop["address"] for hop in resolved.json().get("superseded_by", [])] == ["DEC-1"], resolved.out


# -- a release reads the working tree under the configuration check selects ------------------------------------------

def test_ac257_a_release_reads_the_working_tree_under_the_configuration_check_selects(world):
    repo = named_fixture(world)
    write_lf(repo / A, "# A\n\nThe DR holds it.\n")
    world.commit_all(repo, "a.md cites DR")
    assert (A, 3, "DR") in name_citers(world, repo, "Decisions", "main"), "The DR holds it. cites DR before"
    before, head = clone_state(world, repo), ledger_head(world, repo)
    declared = release(world, repo, "DR")
    error = declared.error()
    assert (declared.code, error["code"], error["location"]) == (1, "E-RETIRE-RELEASE", "global#DR"), declared.out
    assert ".tessera/registries.toml" in f'{error["message"]} {error["found"]}', error
    assert (clone_state(world, repo), ledger_head(world, repo)) == (before, head), "the refusal wrote"
    config = repo / ".tessera/registries.toml"
    text = config.read_text(encoding="utf-8")
    assert text.count('names = ["Decisions", "DR"]\n') == 1, text
    write_lf(config, text.replace('names = ["Decisions", "DR"]\n', 'names = ["Decisions"]\n', 1))
    checked = world.tessr(repo, "check", "--verbose", "--tree", "worktree")
    assert stamp_block(checked.out).configuration == "configuration: worktree (edits dec)", checked.out
    selected = selection(world.tessr(repo, "check", "--tree", "worktree", "--json").json()["configuration"])
    edited = clone_state(world, repo)
    plan = release(world, repo, "DR", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert [(line["path"], line["line"], line["becomes"]) for line in plan.json()["release"]["lines"]] == [
        (A, 3, [])], f"The DR holds it. becomes plain words: {plan.out}"
    assert plan.json()["configuration"] == selected, \
        f"the plan names the configuration check selects: {plan.json()['configuration']} != {selected}"
    assert (clone_state(world, repo), ledger_head(world, repo)) == (edited, head), "the plan wrote"
    act = release(world, repo, "DR")
    assert act.code == 0, act.out + act.err
    world.git(repo, "add", ".tessera/registries.toml")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged)) == (0, []), staged.out
    assert [citer for citer in name_citers(world, repo, "Decisions", "staged") if citer[0] == A] == [], \
        "The DR holds it. is no citation"


def test_a_retire_plan_prints_in_text_the_configuration_line_check_stamps(world):
    """UGD-7.1: `retire --name --release --plan`, `retire <id> --release --plan` and `retire --name --plan` print in text
    the line `check --tree worktree` stamps, as every configured verb's plan does; an act prints none."""
    repo = named_fixture(world)
    config = repo / ".tessera/registries.toml"
    text = config.read_text(encoding="utf-8")
    assert text.count('names = ["Decisions", "DR"]\n') == 1, text
    write_lf(config, text.replace('names = ["Decisions", "DR"]\n', 'names = ["Decisions"]\n', 1))
    stamped = stamp_block(world.tessr(repo, "check", "--verbose", "--tree", "worktree").out).configuration
    assert stamped == "configuration: worktree (edits dec)", stamped
    for words in (("retire", "--name", "DR", "--release", "--plan"), ("retire", "--name", "Engine", "--by", "Motor",
                  "--plan"), ("retire", gid(ENGINE), "--force", "--release", "--plan")):
        if words[1] == gid(ENGINE):
            drop_row(repo, "Engine")
        plan = world.tessr(repo, *words)
        assert plan.code == 0, (words, plan.out, plan.err)
        assert plan.out.splitlines()[-1] == stamped, (words, plan.out)
    act = world.tessr(repo, "retire", "--now", "--name", "DR", "--release")
    assert act.code == 0 and "configuration:" not in act.out, (act.out, act.err)


# -- ADR-34.2.8: a name's state is printed ----------------------------------------------------------------------------

def test_a_names_retirement_its_successor_and_its_release_are_printed_by_status_and_brief(world):
    """The first step of every recovery is to read the state (ADR-34.2.8): `tessr status <the Global registry>` prints,
    under the Entry, `"Ledger" · retired · succeeded by "Allocation ledger"` once the rename landed, then `"Ledger" ·
    released`, its recorded successor kept, once released; `--json` holds the same in the item's `names`. `tessr brief "Ledger"` prints the retired
    name's own state on its `resolved:` line, where the node line prints its Entry as bound, and `--json` holds it as
    `resolved.name_state`; an active name's brief prints none."""
    repo = cited(world, landed(world))
    entry = gid(LEDGER)

    def under_entry() -> tuple[list[str], list[dict]]:
        listed = world.tessr(repo, "status", "global").out.splitlines()
        at = next(at for at, line in enumerate(listed) if line.startswith(f"{entry} "))
        items = world.tessr(repo, "status", "global", "--json").json()["entries"]
        return listed[at:at + 3], next(item["names"] for item in items if item["address"] == entry)

    lines, names = under_entry()
    assert lines[1:] == ['  "Ledger" · retired · succeeded by "Allocation ledger"', f"{gid(LEDGER + 1)} "
                         f'"Acceptance criteria" · bound · {NAMES}:6'], lines
    assert lines[0].startswith(f'{entry} "Allocation ledger" · bound · '), lines
    assert names == [{"name": "Ledger", "state": "retired", "successor": "Allocation ledger",
                      "restored_from": None}], names
    brief = world.tessr(repo, "brief", "Ledger")
    assert brief.code == 0, brief.out + brief.err
    resolved, node = brief.out.splitlines()[1:3]
    assert resolved == 'resolved: name "Ledger" · retired · succeeded by "Allocation ledger"', brief.out
    assert node.startswith('node: Allocation ledger · ') and node.endswith(" · bound"), brief.out
    answered = world.tessr(repo, "brief", "Ledger", "--json").json()["resolved"]
    assert answered["name_state"] == {"state": "retired", "successor": "Allocation ledger",
                                    "restored_from": None}, answered
    active = world.tessr(repo, "brief", "Allocation ledger", "--json").json()["resolved"]
    assert "name_state" not in active and world.tessr(repo, "brief", "Allocation ledger").out.splitlines()[1] == \
        'resolved: name "Allocation ledger"', active

    released_ = release(world, repo)
    assert released_.code == 0, released_.out + released_.err
    lines, names = under_entry()
    assert lines[1] == '  "Ledger" · released · succeeded by "Allocation ledger"', lines
    assert names == [{"name": "Ledger", "state": "released", "successor": "Allocation ledger",
                      "restored_from": None}], \
        f"a release keeps the successor its retirement recorded: {names}"
