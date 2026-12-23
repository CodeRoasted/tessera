"""A withdrawn name stays withdrawn: whatever file or column declares the names now, and whichever act would grant it
again (ADR-23.2.3, ADR-23.2.4); and a registry's one name is renamed by the command `check` prints (ADR-23.2.6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.installed import CONFIGURATION, LEXICON, edit, findings, installed, land, ok, \
    rename_row, run_line, with_names
from support.world import write_lf

RETIRED = ("E-CITE-NAME-RETIRED", "page.md")


def renamed(world) -> Path:
    """A clone whose name "Engine" was renamed "Turbine", its row rewritten, all landed."""
    repo, _ = installed(world)
    with_names(world, repo, "Engine")
    ok(world, repo, "retire", "--name", "Engine", "--by", "Turbine", "--now")
    rename_row(repo, "Engine", "Turbine")
    land(world, repo, "Engine is now Turbine")
    return repo


def written(world, repo: Path) -> list[tuple[str, str]]:
    """What `check` says of a new page that writes the withdrawn name."""
    write_lf(repo / "page.md", "The Engine starts.\n")
    world.git(repo, "add", "page.md")
    found = findings(world.tessr(repo, "check", "--tree", "staged", "--json"))
    world.git(repo, "rm", "-qf", "page.md")
    return found


def test_a_withdrawn_name_stays_withdrawn_once_its_declaring_file_moved(world):
    # refs: ADR-23.2.2, ADR-23.2.3, ADR-23.2.4
    repo = renamed(world)
    assert written(world, repo) == [RETIRED]
    edit(repo / CONFIGURATION, f'files = ["{LEXICON}"]', f'files = ["{LEXICON}", "docs/names.md"]')
    write_lf(repo / "docs/names.md", "# Names\n")
    land(world, repo, "Add the new path")
    write_lf(repo / "docs/names.md", (repo / LEXICON).read_text("utf-8"))
    write_lf(repo / LEXICON, "# Lexicon\n")
    land(world, repo, "Move the rows")
    assert written(world, repo) == [RETIRED]
    edit(repo / CONFIGURATION, f'files = ["{LEXICON}", "docs/names.md"]', 'files = ["docs/names.md"]')
    land(world, repo, "Drop the old path")
    assert written(world, repo) == [RETIRED], "no act released the name, and the move brought it back"


def test_a_withdrawn_name_stays_withdrawn_once_its_column_is_renamed(world):
    # refs: ADR-23.2.3, ADR-23.2.4
    repo = renamed(world)
    edit(repo / CONFIGURATION, 'column = "Name"', 'column = "Term"')
    edit(repo / LEXICON, "| Name |", "| Term |")
    land(world, repo, "The names' column is headed Term")
    assert written(world, repo) == [RETIRED], "no act released the name, and the column's new heading brought it back"


def test_a_branch_that_names_another_column_is_read_by_its_own_configuration(world):
    # refs: AC-448, ADR-34.2.4, ADR-23.2.3
    # `main` heads the names' column Term, `early` still Name: the plan of a reset lists each name a branch declares and
    # no history binds, those of `early` included.
    repo = renamed(world)
    world.git(repo, "switch", "-q", "-c", "early")
    with open(repo / LEXICON, "a", encoding="utf-8", newline="\n") as handle:
        handle.write("| Flywheel | | |\n")
    world.git(repo, "commit", "-q", "--no-verify", "-am", "A name not yet minted")
    world.git(repo, "switch", "-q", "main")
    edit(repo / CONFIGURATION, 'column = "Name"', 'column = "Term"')
    edit(repo / LEXICON, "| Name |", "| Term |")
    land(world, repo, "The names' column is headed Term")
    plan = ok(world, repo, "ledger", "reset", "lexicon", "--plan", "--json").json()
    assert plan["declared"] == ["Flywheel"], plan


def test_a_registrys_one_name_is_renamed_by_the_command_check_prints(world):
    # refs: AC-259, ADR-23.2.6
    repo, _ = installed(world)
    edit(repo / CONFIGURATION, "[registries.adr]\n", '[registries.adr]\nnames = ["Decisions"]\n')
    with_names(world, repo)
    edit(repo / CONFIGURATION, 'names = ["Decisions"]', 'names = ["Records"]')
    world.git(repo, "add", "-A")
    errors = world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]
    printed = {error["next"] for error in errors}
    assert printed == {'tessr retire --name "Decisions" --by "Records" --plan'}, errors
    ran = run_line(world, repo, printed.pop())
    assert ran.returncode == 0, ran.stdout + ran.stderr


def with_aliases(world) -> Path:
    """A clone whose one entry has the names "Gate", "Door" and "Arch", landed."""
    repo, _ = installed(world)
    with_names(world, repo)
    ok(world, repo, "mint", "lexicon", "Gate", "--alias", "Door", "--alias", "Arch")
    land(world, repo, "Gate, also Door and Arch")
    return repo


def test_a_retired_name_of_the_same_entry_is_never_its_successor(world):
    # refs: AC-256, ADR-23.2.4
    repo = with_aliases(world)
    ok(world, repo, "retire", "--name", "Door", "--now")
    edit(repo / LEXICON, "| Gate | Door, Arch |", "| Gate | Arch |")
    land(world, repo, "Door withdrawn")
    refused = world.tessr(repo, "retire", "--name", "Gate", "--by", "Door", "--now", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-NAME-TAKEN", refused.out + refused.err


def test_adopt_binds_no_row_that_holds_a_released_name(world):
    # refs: AC-257, ADR-23.2.2
    repo = with_aliases(world)
    ok(world, repo, "retire", "--name", "Door", "--now")
    edit(repo / LEXICON, "| Gate | Door, Arch |", "| Gate | Arch |")
    ok(world, repo, "retire", "--name", "Door", "--release", "--now")
    land(world, repo, "Door is a plain word again")
    with open(repo / LEXICON, "a", encoding="utf-8", newline="\n") as handle:
        handle.write("| Portal | Door | |\n")
    refused = world.tessr(repo, "adopt", f"{LEXICON}#Portal", "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-NAME-RELEASED", refused.out + refused.err


@pytest.mark.parametrize("argv", [("mint", "lexicon", "Valve", "--alias", "C++"),
                                  ("adopt", f"{LEXICON}#Valve")], ids=["mint", "adopt"])
def test_a_refused_alias_is_located_at_that_alias(world, argv):
    # refs: ADR-23.2.2
    repo, _ = installed(world)
    with_names(world, repo)
    if argv[0] == "adopt":
        with open(repo / LEXICON, "a", encoding="utf-8", newline="\n") as handle:
            handle.write("| Valve | C++ | |\n")
    refused = world.tessr(repo, *argv, "--json")
    error = refused.error()
    error = error[0] if isinstance(error, list) else error
    assert (error["code"], error["location"]) == ("E-NAME-SHAPE", "lexicon#C++"), refused.out
