"""No declaration writes `check_links = false`: `tessr init` and `tessr setup declare` list the files that hold a refused
link in `citations.debt`, and the folder's other links stay judged (site-links C7,
`studies/adoption/designs/site-links-contract.md`, not minted). `setup detect` is `tests/config/test_detect_dead_links.py`'s,
`registry move` `tests/migrations/test_move_dead_links.py`'s."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.sites import (ADR, CONFIG, check, clone_of, commit, configuration, debt_of, lands_elsewhere, nexts, ok, project, refused, shown,
                           table, write)
from support.terminal import POSIX_ONLY, Asked
from support.world import World, write_lf

A, B, C = "0001-a.md", "0002-b.md", "0003-c.md"
RECORDS = {A: "# A\n\nSee [b](0002-b.md).\n", B: "# B\n\nText.\n", C: "# C\n\nSee [gone](gone.md).\n"}
FOLDER = "docs/adr"
UNKNOWN = f"{ADR}-99"


def under(folder: str) -> dict[str, str]:
    return {f"{folder}/{name}" if folder else name: text for name, text in RECORDS.items()}


def landed(world: World, repo: Path, printed: str) -> None:
    """The declaration landed by its own `next:`, run as printed: the hook passes and the records are adopted."""
    line = nexts(printed)[-1]
    assert line.endswith(" && git push origin main && tessr init"), line
    for part in line.split(" && "):
        if part == "tessr init":
            ok(world.tessr(repo, "init"))
        else:
            words = part.replace('"Declare Tessera registries"', "declare").removeprefix("git ").split()
            world.git(repo, *words)
    assert check(world, repo, "default").json()["errors"] == []


def unwritten(repo: Path) -> None:
    assert "check_links" not in (repo / CONFIG).read_text("utf-8"), (repo / CONFIG).read_text("utf-8")


def test_init_lists_the_file_that_holds_the_dead_link_and_the_folder_stays_judged(world):
    """site-links C7, its first two points and the notice of a citation added to a listed file."""
    repo = clone_of(world, under(FOLDER))
    drafted = ok(world.tessr(repo, "init", "--defaults"))
    unwritten(repo)
    assert "links not judged" not in drafted.out and debt_of(repo) == [f"{FOLDER}/{C}"], shown(drafted)
    landed(world, repo, drafted.out)
    world.git(repo, "mv", f"{FOLDER}/{B}", f"{FOLDER}/0002-z.md")
    assert ("E-LINK-TARGET", f"{FOLDER}/{A}:3:5") in refused(world, repo)
    world.git(repo, "reset", "-q", "--hard")
    write(repo, {f"{FOLDER}/{C}": RECORDS[C] + f"\nAnd {UNKNOWN}.\n"})
    world.git(repo, "add", "-A")
    made = commit(world, repo)
    assert made.returncode == 0 and "notice[debt]" in made.stdout + made.stderr, made.stdout + made.stderr


@POSIX_ONLY
@pytest.mark.parametrize(("answer", "listed"), [("", [f"{FOLDER}/{C}"]), ("fix", [])], ids=["enter", "fix"])
def test_init_asks_about_the_folder_as_about_any_other(world, answer, listed):
    """site-links 2.4: the question of ADR-26.2.25.2, for a folder whose one finding is a link."""
    repo = clone_of(world, under(FOLDER))
    terminal = Asked(world, repo, "init")
    for prompt in ("Project name", "Scope", "Declare it as a registry? [Y/n]", "key [adr]", f"prefix [{ADR}]", "title ["):
        terminal.answer(prompt, "")
    asked = terminal.answer("fix it? [debt]", answer)
    assert f"{FOLDER}: 1 finding in 1 file (E-LINK-TARGET 1). Keep it as debt" in asked, terminal.printed()
    done = terminal.finish()
    assert done.code == 0, done.shown()
    unwritten(repo)
    assert debt_of(repo) == listed, table(repo)


def test_declare_lists_the_same_file_in_place_of_init(world):
    """site-links C7: `tessr setup declare docs/adr --debt docs/adr`, landed by its own `next:`."""
    repo = clone_of(world, under(FOLDER))
    declared = ok(world.tessr(repo, "setup", "declare", FOLDER, "--debt", FOLDER))
    unwritten(repo)
    assert debt_of(repo) == [f"{FOLDER}/{C}"] and "check_links" not in declared.out, shown(declared)
    landed(world, repo, declared.out)


def beside_a_landed_registry(world: World) -> Path:
    """A landed configuration that declares `notes` alone."""
    text = configuration(storage="docs/notes").replace("registries.adr", "registries.notes").replace(f'"{ADR}"', '"NOTE"')
    return project(world, text, {"docs/notes/NOTE-1.md": "# One\n"})


def test_declare_asks_over_a_landed_configuration_that_does_not_list_the_file(world):
    """site-links C7: `E-DECLARE-ASK` with no terminal, then `--debt docs/adr` lists the file."""
    repo = beside_a_landed_registry(world)
    lands_elsewhere(world, repo, under(FOLDER))
    before = (repo / CONFIG).read_bytes()
    asked = world.tessr(repo, "setup", "declare", FOLDER, "--json")
    assert (asked.code, asked.error()["code"]) == (1, "E-DECLARE-ASK"), shown(asked)
    assert (repo / CONFIG).read_bytes() == before
    ok(world.tessr(repo, "setup", "declare", FOLDER, "--debt", FOLDER))
    unwritten(repo)
    assert debt_of(repo) == [f"{FOLDER}/{C}"], table(repo)


def test_untracked_documents_beside_a_landed_configuration_are_listed_nowhere(world):
    """site-links 2.4, "Where the debt is not computed": the line says so, and neither key is written."""
    repo = beside_a_landed_registry(world)
    write(repo, {"docs/drafts/first.md": "# First\n\nSee [gone](gone.md).\n"})
    declared = ok(world.tessr(repo, "setup", "declare", "docs/drafts", "--prefix", "DRF"))
    assert any(line.startswith("debt: not computed") for line in declared.out.splitlines()), shown(declared)
    unwritten(repo)
    assert debt_of(repo) == [], table(repo)


def test_records_at_the_repository_root_are_listed_the_same_way(world):
    """site-links C7: "With the documents at the repository root, the same holds". `init` declares no Registry there for
    names that state no prefix, so the root is declared by hand."""
    repo = clone_of(world, under(""))
    declared = ok(world.tessr(repo, "setup", "declare", ".", "--key", "adr", "--prefix", ADR, "--debt", C))
    unwritten(repo)
    assert debt_of(repo) == [C], shown(declared)
    landed(world, repo, declared.out)
    world.git(repo, "mv", B, "0002-z.md")
    assert ("E-LINK-TARGET", f"{A}:3:5") in refused(world, repo)


def test_with_the_target_present_no_file_is_listed(world):
    """site-links C7; the same folder with its target missing is listed, so the empty list is the target's doing."""
    missing = clone_of(world, under(FOLDER), "missing")
    ok(world.tessr(missing, "init", "--defaults"))
    assert debt_of(missing) == [f"{FOLDER}/{C}"], table(missing)
    for name, argv in (("init", ("init", "--defaults")), ("declare", ("setup", "declare", FOLDER))):
        repo = clone_of(world, {**under(FOLDER), f"{FOLDER}/gone.md": "# Here\n"}, name)
        ok(world.tessr(repo, *argv))
        unwritten(repo)
        assert debt_of(repo) == [], f"{name}: {table(repo)}"


def test_check_links_false_written_by_hand_stays_and_its_notice_too(world):
    """site-links C7, its last point: a guard, green before the change."""
    text = configuration().replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n")
    repo = project(world, text, under(FOLDER))
    ok(world.tessr(repo, "setup", "detect"))
    assert table(repo)["registries"]["adr"]["check_links"] is False, table(repo)
    write_lf(repo / CONFIG, text)
    status = ok(world.tessr(repo, "status"))
    assert "notice[links]" in status.out + status.err, shown(status)
