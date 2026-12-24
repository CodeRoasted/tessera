"""A withdrawn name stays withdrawn: whatever file or column declares the names now, and whichever act would grant it
again (ADR-23.2.3, ADR-23.2.4)."""

from __future__ import annotations

from pathlib import Path

from support.installed import CONFIGURATION, LEXICON, edit, findings, installed, land, ok, \
    rename_row, with_names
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
