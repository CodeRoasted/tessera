"""AC-254: a name is declared by a ledger act, and its shape, its uniqueness and its states are judged (UG-12.1, UGD-17).

Every clause runs the CLI against the names fixture of AC-252 (`support.names`), whose `docs/names.md` holds the nine
minted rows on lines 5 to 13, so a row added by hand is line 14. What a refusal must leave untouched is read from the
ledger itself: its head, its counter and its names record, never from the refusal's own words."""

from __future__ import annotations

import pytest

from support.names import (GLOBAL_REGISTRIES, LEDGER_REF, NAMES_HEADER, NAMES_REGISTRIES, NUMBER, counter, findings,
                           landed, ledger_head, name_bindings, name_citers, names_configuration, names_fixture,
                           refusal)
from support.world import write_lf

NAMES = "docs/names.md"
HAND = 14
"""The line of a row appended by hand to the fixture's declaring table."""


def append_row(repo, row: str) -> None:
    with open(repo / NAMES, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(row + "\n")


def lines_of(found: list[tuple[str, str]]) -> set[int]:
    return {int(location.split(":")[1]) for _, location in found}


def staged(world, repo):
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", "--json")


# -- mint: one number, every name, one signed commit, one row ------------------------------------------------------

def test_ac254_mint_binds_a_name_and_its_alias_to_one_number_in_one_signed_commit_and_writes_one_row(world):
    repo = names_fixture(world)
    before, written = ledger_head(world, repo), (repo / NAMES).read_text(encoding="utf-8")
    minted = world.tessr(repo, "mint", "global", "Engine core", "--alias", "EC", "--json")
    assert minted.code == 0, minted.out + minted.err
    assert (minted.json()["id"], counter(world, repo)) == ("GLOBAL-11", 11), "one number, the next"
    assert world.git(repo, "rev-list", f"{before}..{LEDGER_REF}").splitlines() == [ledger_head(world, repo)], \
        "one ledger commit"
    bindings = name_bindings(world, repo)
    assert (bindings["Engine core"], bindings["EC"]) == ((11, "active"), (11, "active")), bindings
    author = world.git(repo, "log", "-1", "--format=%an <%ae>", LEDGER_REF)
    signer = world.git(repo, "var", "GIT_AUTHOR_IDENT").rsplit(" ", 2)[0]
    assert author == signer == "Test <test@example.invalid>", (author, signer)
    now = (repo / NAMES).read_text(encoding="utf-8")
    assert now == written + "| Engine core | EC |  |\n", now
    checked = staged(world, repo)
    assert (checked.code, findings(checked)) == (0, []), checked.out


# -- E-NAME-SHAPE --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["C++", "id / address", "X", "-Engine", "DEC-3"])
def test_ac254_mint_refuses_a_name_breaking_the_grammar_and_allocates_nothing(world, name):
    repo = names_fixture(world)
    before = ledger_head(world, repo)
    minted = world.tessr(repo, "mint", "global", "--json", "--", name)
    assert refusal(minted)[:2] == (1, "E-NAME-SHAPE"), minted.out + minted.err
    assert (ledger_head(world, repo), counter(world, repo)) == (before, 10), "no number allocated, no ledger commit"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"


def test_ac254_mint_refuses_an_alias_breaking_the_grammar_joined_to_its_option_and_allocates_nothing(world):
    """`--alias=-E` is the form a dash-led value needs on the command line, so the command line takes it and the
    grammar judges it."""
    repo = names_fixture(world)
    before = ledger_head(world, repo)
    minted = world.tessr(repo, "mint", "global", "Engine core", "--alias=-E", "--json")
    assert refusal(minted)[:2] == (1, "E-NAME-SHAPE"), minted.out + minted.err
    assert (ledger_head(world, repo), counter(world, repo)) == (before, 10), "no number allocated, no ledger commit"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"


# -- E-CLI-USAGE: a dash-led word the command line cannot take -------------------------------------------------------

def usage_refused(world, repo, *argv: str) -> dict:
    """The error of `tessr <argv> --json`, refused `E-CLI-USAGE` with exit 1, having allocated no number, written no
    ledger commit and no file."""
    before = ledger_head(world, repo)
    refused = world.tessr(repo, *argv, "--json")
    assert refusal(refused)[:2] == (1, "E-CLI-USAGE"), refused.out + refused.err
    assert (ledger_head(world, repo), counter(world, repo)) == (before, 10), "no number allocated, no ledger commit"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"
    return refused.error()


def test_ac254_mint_refuses_a_dash_led_operand_not_written_after_the_separator_naming_it_and_the_separator(world):
    error = usage_refused(world, names_fixture(world), "mint", "global", "-Engine")
    assert error == {"code": "E-CLI-USAGE", "location": "tessr mint", "message": "-Engine is no option of tessr mint",
                     "expected": "an option of tessr mint, or an operand written after --", "found": "-Engine",
                     "next": "write -- before an operand that starts with -; to list the options: tessr mint --help"}, error


def test_ac254_mint_refuses_a_dash_led_option_value_written_apart_naming_its_option_and_its_joined_form(world):
    """The advice for an option's value is its `=` form, never `--`: after `--`, `-E` would be read as the title."""
    error = usage_refused(world, names_fixture(world), "mint", "global", "Engine core", "--alias", "-E")
    assert error == {"code": "E-CLI-USAGE", "location": "tessr mint",
                     "message": "the value of --alias starts with - and reads as an option",
                     "expected": "a value of --alias joined to it by = when it starts with -", "found": "--alias -E",
                     "next": "join the value to its option: --alias=-E"}, error
    assert all("--" not in field.split() for field in error.values()), "never the separator"


BEFORE_THE_COMMAND = [
    "tessr: error[E-CLI-USAGE]: tessr: -x is no option of tessr; expected an option of tessr, or a command, found -x.",
    "  next: write the command first and its options after it; to list the commands: tessr --help"]
"""The two standard-error lines AC-254 quotes for `-x` written before the command."""


@pytest.mark.parametrize("words", [("-x", "mint", "global", "Gate"), ("-x", "status"), ("-x",)],
                         ids=["mint", "status", "alone"])
def test_ac254_a_dash_led_token_before_the_command_is_refused_naming_it_and_allocates_nothing(world, words):
    """AC-254's clause on the names fixture: before the command `tessr` takes only `-h` and `--help`. Every ref, the
    names ledger's included, is read before and after, so a refused `-x mint` that allocated is red. One-word name,
    so no quoting enters the lines."""
    repo = names_fixture(world)
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
    refused = world.tessr(repo, *words)
    assert world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)") == refs, ("a ref moved", refused.out)
    assert counter(world, repo) == 10, "no number allocated"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"
    assert (refused.code, refused.out, refused.err.splitlines()) == (1, "", BEFORE_THE_COMMAND), refused.err


def test_ac254_json_before_the_command_is_refused_as_json_naming_it(world):
    repo = names_fixture(world)
    refused = world.tessr(repo, "--json", "status")
    assert (refused.code, refused.error()) == (1, {
        "code": "E-CLI-USAGE", "location": "tessr", "message": "--json is no option of tessr",
        "expected": "an option of tessr, or a command", "found": "--json",
        "next": "write the command first and its options after it; to list the commands: tessr --help"}), refused.out


# -- E-NAME-TAKEN --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["ledger", "LEDGER"])
def test_ac254_mint_refuses_a_name_the_ledger_binds_naming_its_entry_and_state(world, name):
    repo = names_fixture(world)
    before = ledger_head(world, repo)
    minted = world.tessr(repo, "mint", "global", name, "--json")
    code, error, message = refusal(minted)
    assert (code, error) == (1, "E-NAME-TAKEN"), minted.out + minted.err
    assert f"GLOBAL-{NUMBER['Ledger']}" in message and "active" in message, message
    assert "which the default branch declares;" in message, message
    assert minted.error()["next"] == f"cite GLOBAL-{NUMBER['Ledger']} by its name, or declare another name", \
        "an active name the default branch declares is cited"
    assert (ledger_head(world, repo), counter(world, repo)) == (before, 10), "no number allocated, no ledger commit"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"


def test_ac257_mint_refuses_a_retired_name_saying_it_is_never_granted_again(world):
    """On `main` once the rename of AC-256 landed, "Ledger" is retired and no row declares it: the one `next:` a
    retired name gets, whatever the default branch declares. One-word name, so no quoting enters the `next:`."""
    repo = landed(world)
    before = (ledger_head(world, repo), counter(world, repo))
    minted = world.tessr(repo, "mint", "global", "Ledger", "--json")
    code, error, message = refusal(minted)
    assert (code, error) == (1, "E-NAME-TAKEN"), minted.out + minted.err
    assert f"GLOBAL-{NUMBER['Ledger']} (retired)" in message, message
    assert minted.error()["next"] == "declare another name: a retired or released name is never granted again", \
        minted.out
    assert (ledger_head(world, repo), counter(world, repo)) == before, "no number allocated, no ledger commit"
    assert world.git(repo, "status", "--porcelain") == "", "no file written"


def test_ac254_two_clones_minting_one_name_before_either_fetches_the_second_is_refused(world):
    """Two clones of one remote holding the fixture's configuration, its declaring table empty: clone `a` mints "Gate"
    and pushes its ledger; clone `b`, which has not fetched since it was cloned, then mints "Gate"."""
    remote = world.bare()
    seed = world.repo("seed")
    names_configuration(world, seed, remote="origin")
    (seed / "docs").mkdir()
    write_lf(seed / NAMES, NAMES_HEADER)
    world.commit_all(seed, "the names fixture's configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a, b = world.clone(remote, "a"), world.clone(remote, "b")
    first = world.tessr(a, "mint", "global", "Gate", "--json")
    assert (first.code, first.json()["id"]) == (0, "GLOBAL-2"), first.out + first.err
    second = world.tessr(b, "mint", "global", "Gate", "--json")
    assert refusal(second)[:2] == (1, "E-NAME-TAKEN"), second.out + second.err
    assert world.ledger_file(remote, LEDGER_REF, "counter") == "2\n", "no number allocated for the second"
    assert (b / NAMES).read_text(encoding="utf-8") == NAMES_HEADER, "the second wrote no row"


# -- E-NAME-DUPLICATE in a judged tree -----------------------------------------------------------------------------

@pytest.mark.parametrize("row", ["| engine |  |  |", "| Ledger |  |  |", "| Decisions |  |  |"])
def test_ac254_a_row_by_hand_colliding_with_a_name_or_a_title_is_refused_at_that_row(world, row):
    repo = names_fixture(world)
    append_row(repo, row)
    checked = staged(world, repo)
    assert (checked.code, findings(checked)) == (1, [("E-NAME-DUPLICATE", f"{NAMES}:{HAND}:3")]), checked.out


def test_ac254_a_second_row_declaring_an_alias_beside_a_new_name_is_refused_at_that_row(world):
    """"AC" is the alias of "Acceptance criteria" (line 6); the new row also holds the new name "Turbine", which no
    ledger act binds, so the staged tree refuses that name too, at the same row."""
    repo = names_fixture(world)
    append_row(repo, "| Turbine | AC |  |")
    checked = staged(world, repo)
    assert checked.code == 1, checked.out
    assert ("E-NAME-DUPLICATE", f"{NAMES}:{HAND}:13") in findings(checked), checked.out
    assert lines_of(findings(checked)) == {HAND}, checked.out


# -- E-NAME-UNREGISTERED -------------------------------------------------------------------------------------------

def test_ac254_a_row_by_hand_no_ledger_act_binds_is_refused_staged_and_allowed_in_the_working_tree(world):
    repo = names_fixture(world)
    append_row(repo, "| Door |  |  |")
    checked = staged(world, repo)
    assert (checked.code, findings(checked)) == (1, [("E-NAME-UNREGISTERED", f"{NAMES}:{HAND}:3")]), checked.out
    drafted = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (drafted.code, findings(drafted)) == (1, []), drafted.out


# -- adopt refuses a row the tree would refuse once bound ----------------------------------------------------------

@pytest.mark.parametrize("before", [False, True], ids=["after", "before"])
def test_ac254_adopt_refuses_a_row_declaring_an_alias_another_row_keeps(world, before):
    repo = names_fixture(world)
    lines = (repo / NAMES).read_text(encoding="utf-8").splitlines(keepends=True)
    accepted = next(index for index, line in enumerate(lines) if line.startswith("| Acceptance criteria |"))
    lines.insert(accepted if before else len(lines), "| Motor | AC |  |\n")
    write_lf(repo / NAMES, "".join(lines))
    head = ledger_head(world, repo)
    adopted = world.tessr(repo, "adopt", f"{NAMES}#Motor", "--json")
    assert refusal(adopted)[:2] == (1, "E-NAME-DUPLICATE"), adopted.out + adopted.err
    assert ledger_head(world, repo) == head, "no ledger commit"
    assert "Motor" not in name_bindings(world, repo)


def test_ac254_adopt_refuses_a_row_declaring_names_of_two_entries_and_check_refuses_it_at_that_row(world):
    repo = names_fixture(world)
    text = (repo / NAMES).read_text(encoding="utf-8")
    text = text.replace("| Ledger |  |  |\n", "| Ledger | Engine, Motor |  |\n").replace("| Engine |  |  |\n", "")
    write_lf(repo / NAMES, text)
    head = ledger_head(world, repo)
    adopted = world.tessr(repo, "adopt", f"{NAMES}#Motor", "--json")
    assert refusal(adopted)[:2] == (1, "E-NAME-DUPLICATE"), adopted.out + adopted.err
    assert ledger_head(world, repo) == head, "no ledger commit"
    checked = staged(world, repo)
    assert checked.code == 1, checked.out
    assert "E-NAME-DUPLICATE" in [code for code, _ in findings(checked)], checked.out
    assert lines_of(findings(checked)) == {5}, checked.out


# -- E-NAME-UNBOUND, and a pending entry -------------------------------------------------------------------------

def test_ac254_removing_a_bound_name_with_no_ledger_act_is_refused_naming_it(world):
    repo = names_fixture(world)
    write_lf(repo / NAMES, (repo / NAMES).read_text(encoding="utf-8").replace("| Engine |  |  |\n", ""))
    checked = staged(world, repo)
    found = [(error["code"], error["location"], error["found"]) for error in checked.json()["errors"]]
    assert (checked.code, found) == (1, [
        ("E-ENTRY-UNBOUND", NAMES, '"Engine" declared nowhere'),
        ("E-NAME-UNBOUND", NAMES, 'no row declares "Engine"'),
    ]), f"the name is unbound, and so is its entry, which no other name declares (UG-12.1): {checked.out}"


def test_ac254_a_branch_older_than_a_mint_judges_its_entry_pending(world):
    repo = names_fixture(world)
    world.git(repo, "branch", "older")
    minted = world.tessr(repo, "mint", "global", "Engine core", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "Engine core")
    world.git(repo, "checkout", "-q", "older")
    write_lf(repo / "docs/a.md", "# A\n\nThe Engine core runs it.\n")
    world.commit_all(repo, "prose naming Engine core")
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (judged.code, findings(judged)) == (0, []), judged.out


def test_ac254_a_pending_name_written_in_prose_is_no_citation(world):
    """On a branch older than the mint of "Engine core", `The Engine core runs it.` cites "Engine", the name its tree
    declares, never the pending "Engine core"; the same line on `main`, which declares it, cites "Engine core", so the
    span read on the older branch is the tree's judgement, not the matcher's."""
    repo = names_fixture(world)
    world.git(repo, "branch", "older")
    minted = world.tessr(repo, "mint", "global", "Engine core", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "GLOBAL-11"), minted.out + minted.err
    write_lf(repo / "docs/a.md", "# A\n\nThe Engine core runs it.\n")
    world.commit_all(repo, "Engine core, and prose naming it on main")
    assert ("docs/a.md", 3, "Engine core") in name_citers(world, repo, "GLOBAL-11", "main"), \
        "on main, which declares it, the line cites Engine core"
    world.git(repo, "checkout", "-q", "older")
    write_lf(repo / "docs/a.md", "# A\n\nThe Engine core runs it.\n")
    world.commit_all(repo, "prose naming Engine core on the older branch")
    spans = [citer for citer in name_citers(world, repo, "Engine", "HEAD") if citer[0] == "docs/a.md"]
    assert spans == [("docs/a.md", 3, "Engine")], f"the line cites Engine alone, Engine core being pending: {spans}"
    pending = world.tessr(repo, "brief", "GLOBAL-11", "--tree", "HEAD", "--json")
    assert refusal(pending)[:2] == (1, "E-RESOLVE-PENDING"), pending.out


def test_ac254_a_name_dropped_with_no_ledger_act_is_unbound_on_a_branch_that_merges_it_as_on_the_default_branch(world):
    """The branch `late`, made before "Valve" was minted, never held it on its own first-parent chain: the merge of
    `main` brings the history that declared it (ADR-23.2.2), so "Valve" is unbound there, never pending."""
    repo = names_fixture(world)
    world.git(repo, "branch", "late")
    minted = world.tessr(repo, "mint", "global", "Valve", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "Valve")
    write_lf(repo / NAMES, (repo / NAMES).read_text(encoding="utf-8").replace("| Valve |  |  |\n", ""))
    world.commit_all(repo, "Valve's row removed, with no ledger act and no hook")
    unbound = [("E-ENTRY-UNBOUND", NAMES), ("E-NAME-UNBOUND", NAMES)]
    on_main = world.tessr(repo, "check", "--tree", "main", "--json")
    assert (on_main.code, findings(on_main)) == (1, unbound), on_main.out
    assert '"Valve"' in on_main.json()["errors"][1]["found"], on_main.out
    world.git(repo, "checkout", "-q", "late")
    write_lf(repo / "docs/c.md", "# C\n\nA line of the late branch.\n")
    world.commit_all(repo, "late's own commit")
    world.git(repo, "merge", "-q", "--no-edit", "main")
    on_late = world.tessr(repo, "check", "--tree", "late", "--json")
    assert (on_late.code, findings(on_late)) == (1, unbound), on_late.out
    assert '"Valve"' in on_late.json()["errors"][1]["found"], on_late.out


# -- declaring the global registry is a declaration ----------------------------------------------------------------

@pytest.mark.parametrize("names, excluded", [
    (NAMES_HEADER + "| Ledger |  |  |\n", False),
    (NAMES_HEADER, False),
    (NAMES_HEADER, True),
], ids=["declaring-row", "header-alone", "citations-exclude-carried"])
def test_ac254_a_commit_declaring_the_global_registry_is_judged_by_its_own_configuration(world, names, excluded):
    """A commit adding `[global]` is judged by its own configuration, against its ledger's creation, which binds the
    declaring row it holds (ADR-23.2.6), and carries the `citations.exclude` pattern it adds, as a declaration that
    adds a Registry does (ADR-8.2)."""
    repo = world.repo("repo")
    world.write_config(repo, NAMES_REGISTRIES, remote="")
    world.commit_all(repo, "no global registry")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    registries = NAMES_REGISTRIES + GLOBAL_REGISTRIES
    world.write_config(repo, registries + '\n[citations]\nexclude = ["drafts/**"]\n' if excluded else registries,
                       remote="")
    write_lf(repo / NAMES, names)
    checked = staged(world, repo)
    assert (checked.code, findings(checked)) == (0, []), checked.out
    if names == NAMES_HEADER:
        return
    plan = world.tessr(repo, "adopt", NAMES, "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert plan.out.splitlines()[0] == f"would bind the row {NAMES}:5 to GLOBAL-2 (at ledger creation)", plan.out


# -- adopt <declaring file>: every unbound row, one ledger commit each, whole or nothing -----------------------------

HAND_ROWS = "| Gate |  |  |\n| Ledger | Ledgers |  |\n| Engine |  |  |\n"
"""Three rows written by hand in a fresh global registry's declaring file, in file order."""


def fresh_names(world, rows: str = HAND_ROWS):
    """A fresh global registry (its ledger created by a converge over the declaring file's header alone, "Decisions"
    bound to `GLOBAL-1`) whose declaring file then holds `rows` written by hand and committed, none of their names
    bound: the creation binds the rows its commit holds, and none is there yet (ADR-23.2.6)."""
    repo = world.repo("fresh")
    names_configuration(world, repo)
    (repo / "docs").mkdir()
    write_lf(repo / NAMES, NAMES_HEADER)
    world.commit_all(repo, "the declaring file's header")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.commit_all(repo, "Merge registry rows by union")
    write_lf(repo / NAMES, NAMES_HEADER + rows)
    world.commit_all(repo, "three rows by hand")
    return repo


def test_ac255_adopt_of_a_declaring_file_binds_every_unbound_row_in_file_order_one_commit_each(world):
    repo = fresh_names(world)
    before = ledger_head(world, repo)
    plan = world.tessr(repo, "adopt", NAMES, "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    assert [(item["path"], item["row"], [name["name"] for name in item["names"]]) for item in plan.json()["names"]] == \
        [(NAMES, 5, ["Gate"]), (NAMES, 6, ["Ledger", "Ledgers"]), (NAMES, 7, ["Engine"])], plan.out
    assert (ledger_head(world, repo), world.git(repo, "status", "--porcelain")) == (before, ""), "a plan writes nothing"
    adopted = world.tessr(repo, "adopt", NAMES, "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    assert [item["id"] for item in adopted.json()["names"]] == ["GLOBAL-2", "GLOBAL-3", "GLOBAL-4"], adopted.out
    commits = world.git(repo, "rev-list", "--reverse", f"{before}..{LEDGER_REF}").splitlines()
    assert [world.git(repo, "log", "-1", "--format=%s", commit) for commit in commits] == \
        ["Adopt GLOBAL-2", "Adopt GLOBAL-3", "Adopt GLOBAL-4"], "one ledger commit per row, in file order"
    bindings = name_bindings(world, repo)
    assert {name: bindings[name] for name in ("Gate", "Ledger", "Ledgers", "Engine")} == \
        {"Gate": (2, "active"), "Ledger": (3, "active"), "Ledgers": (3, "active"), "Engine": (4, "active")}, bindings
    again = world.tessr(repo, "adopt", NAMES, "--json")
    assert refusal(again)[:2] == (1, "E-ADOPT-KNOWN"), again.out + again.err
    assert counter(world, repo) == 4


def test_ac255_adopt_of_a_declaring_file_is_refused_whole_before_the_first_commit(world):
    repo = fresh_names(world, HAND_ROWS.replace("| Engine |  |  |\n", "| Engine | Gate |  |\n"))
    before = ledger_head(world, repo)
    adopted = world.tessr(repo, "adopt", NAMES, "--json")
    assert refusal(adopted)[:2] == (1, "E-NAME-DUPLICATE"), adopted.out + adopted.err
    assert (ledger_head(world, repo), counter(world, repo)) == (before, 1), "no ledger commit, no number"
    assert "E-ADOPT-OUTSIDE" not in adopted.out + adopted.err
