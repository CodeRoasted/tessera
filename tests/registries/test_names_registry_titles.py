"""AC-259: a Registry's title is a display string, never a name; its names are exactly the ones its `names` lists
(ADR-23.2.6, UGD-12).

Every clause runs the CLI on a local-mode repository declaring the Global registry `global` beside the directory
registry `dec`, titled "Decisions". Two ledgers start the groups:

- *the new rule's*: `dec` lists no `names`, and `tessr setup converge` creates the Global registry's Ledger under this build;
- *the old rule's*: the Ledger the build before this rule wrote for that same configuration, its creation binding the
  title "Decisions" to `GLOBAL-1` at `.tessera/registries.toml#dec`. Its tree is written here byte for byte as that
  build wrote it (`OLD_LEDGER`, read from a ledger the build of 2026-11-11 created), so the upgrade is judged on
  the very Ledger a repository already holds, never on one this build would write.

What an act writes is read from the Ledger itself (its head and names record), never from the act's own words."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import stamp_block
from support.names import (GLOBAL_REGISTRIES, LEDGER_REF, NAMES, NAMES_HEADER, NAMES_REGISTRIES, ledger_head,
                           name_bindings, names_fixture)
from support.world import write_lf

CONFIG = ".tessera/registries.toml"
TITLED = NAMES_REGISTRIES.replace('names = ["Decisions"]\n', "", 1)
"""The fixture's registries with `dec` titled "Decisions" and listing no `names`."""
PROSE = "# A\n\n## Decisions\n\nDecisions are logged.\n"
"""`docs/a.md`: the title written as a heading and at a sentence start."""
DISPLAY = 'dec: "Decisions" is a display string, no name; list it in names to declare it'
KEEP = 'list it in names to keep it (names = ["Decisions"]), or retire it: tessr retire --name "Decisions" --plan'
OLD_LEDGER = {
    "counter": "1\n",
    "entries": "1\tactive\t.tessera/registries.toml#dec\t3d284c394177bb7da00357adcc6489961e0176c0\n",
    "granted": "1\t2026-11-11\n",
    "names": "Decisions\t1\tactive\t\n",
    "op": "adopt 1\nbind 1 Decisions\n",
    "prefixes": "GLOBAL\n",
    "registry": "global\n",
}
"""The Global registry's Ledger as the build before this rule created it for `TITLED`: the title bound as the primary
name, its entry's blob that of the line `title = "Decisions"`."""


def line_of(repo: Path, text: str) -> int:
    lines = (repo / CONFIG).read_text(encoding="utf-8").splitlines()
    found = [number for number, line in enumerate(lines, start=1) if line == text]
    assert len(found) == 1, (text, found)
    return found[0]


def edit(repo: Path, old: str, new: str) -> None:
    text = (repo / CONFIG).read_text(encoding="utf-8")
    assert text.count(old) == 1, (old, text)
    write_lf(repo / CONFIG, text.replace(old, new))


def ok(result) -> None:
    assert result.code == 0, result.out + result.err


def errors(result) -> list[tuple[str, str, str]]:
    """The (code, location, next) of every error of a `check --json`, sorted."""
    return sorted((error["code"], error["location"], error.get("next", "")) for error in result.json()["errors"])


def titled(world, old_ledger: bool, registries: str = TITLED) -> Path:
    """`registries` beside the Global registry, `docs/a.md` holding `PROSE`, committed on `main` and converged, the
    Global registry's Ledger the old rule's (`OLD_LEDGER`, written before convergence) or the new rule's."""
    repo = world.repo("repo")
    world.write_config(repo, registries + GLOBAL_REGISTRIES, remote="")
    (repo / "docs").mkdir()
    write_lf(repo / NAMES, NAMES_HEADER)
    write_lf(repo / "docs/a.md", PROSE)
    world.commit_all(repo, "dec, the global registry and docs/a.md")
    if old_ledger:
        written = world.repo("old-ledger")
        for name, content in OLD_LEDGER.items():
            write_lf(written / name, content)
        world.git(written, "add", "-A")
        world.git(written, "-c", "user.name=Tessera", "-c", "user.email=tessera@invalid", "commit", "-q", "-m",
                  "Initialise ledger global")
        world.git(repo, "fetch", "-q", str(written), "HEAD")
        world.git(repo, "update-ref", LEDGER_REF, "FETCH_HEAD")
    ok(world.tessr(repo, "setup", "converge", "--json"))
    return repo


def check(world, repo: Path, tree: str):
    if tree == "staged":
        world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", tree, "--json")


# -- a Registry that lists no names is no Entry ---------------------------------------------------------------------

def test_ac259_a_registry_listing_no_names_gets_no_number_and_its_title_cites_nothing(world):
    repo = titled(world, old_ledger=False)
    assert "Decisions" not in name_bindings(world, repo), "the creation binds no name for dec"
    minted = world.tessr(repo, "mint", "global", "Ledger", "--json")
    assert (minted.code, minted.json()["number"]) == (0, 1), "dec took no number, so the first mint is GLOBAL-1"
    world.commit_all(repo, "Ledger")
    brief = world.tessr(repo, "brief", "Decisions", "--tree", "HEAD", "--json")
    assert (brief.code, brief.error()["code"]) == (1, "E-BRIEF-TERM"), \
        "the title is no name, so neither `## Decisions` nor `Decisions are logged.` cites anything"
    ok(check(world, repo, "HEAD"))


def test_ac259_adopt_plan_names_the_title_a_display_string_on_every_run_and_binds_nothing(world):
    repo = titled(world, old_ledger=False)
    head = ledger_head(world, repo)
    for run in ("before any act", "after a mint"):
        plan = world.tessr(repo, "adopt", CONFIG, "--plan")
        assert DISPLAY in plan.out.splitlines(), (run, plan.out + plan.err)
        data = world.tessr(repo, "adopt", CONFIG, "--plan", "--json")
        assert data.json()["display"] == [{"registry": "dec", "title": "Decisions"}], (run, data.out)
        assert "Decisions" not in name_bindings(world, repo), (run, "the plan binds nothing")
        if run == "before any act":
            assert ledger_head(world, repo) == head, "the plan writes no Ledger commit"
            ok(world.tessr(repo, "mint", "global", "Ledger", "--json"))


# -- a title the old rule bound -------------------------------------------------------------------------------------

def test_ac259_a_title_the_old_rule_bound_is_unbound_at_its_title_line_until_names_lists_it(world):
    """The Ledger binds "Decisions" to `dec`'s Entry from its title, and no version ever listed it in `names`: that
    title counts as declared in every version writing it as `dec`'s title, so the tree that no longer declares it is
    refused at the title line, and listing it keeps the binding, with no Ledger act."""
    repo = titled(world, old_ledger=True)
    head = ledger_head(world, repo)
    title = line_of(repo, 'title = "Decisions"')
    refused = check(world, repo, "HEAD")
    assert refused.code == 1, refused.out
    found = errors(refused)
    assert [(code, location.rsplit(":", 1)[0] if code == "E-NAME-UNBOUND" else location, nxt)
            for code, location, nxt in found] == [
        ("E-ENTRY-UNBOUND", CONFIG, KEEP), ("E-NAME-UNBOUND", f"{CONFIG}:{title}", KEEP)], found
    text = world.tessr(repo, "check", "--tree", "HEAD")
    assert f"  next: {KEEP}" in text.err.splitlines(), text.err
    edit(repo, 'title = "Decisions"\n', 'title = "Decisions"\nnames = ["Decisions"]\n')
    world.commit_all(repo, "names lists the title")
    ok(check(world, repo, "HEAD"))
    assert (ledger_head(world, repo), name_bindings(world, repo)) == (head, {"Decisions": (1, "active")}), \
        "listing the title keeps its binding and its number, with no Ledger act"


def test_ac259_a_bound_name_that_only_equals_a_title_the_ledger_binds_to_another_entry_is_pending(world):
    """Every version writes "Decisions" as `dec`'s title and none lists it in `names`; the Ledger binds "Decisions" to
    a declaring row minted in the working tree alone, another Entry: the title was a display string in every version,
    so the committed tree declares the name nowhere, ever, and the name is pending there, not unbound."""
    repo = titled(world, old_ledger=False)
    minted = world.tessr(repo, "mint", "global", "Decisions", "--json")
    assert (minted.code, minted.json()["number"]) == (0, 1), minted.out + minted.err
    checked = check(world, repo, "HEAD")
    assert (checked.code, errors(checked)) == (0, []), checked.out
    resolved = world.tessr(repo, "resolve", "GLOBAL-1", "--tree", "HEAD", "--json")
    assert (resolved.code, resolved.error()["code"]) == (1, "E-RESOLVE-PENDING"), resolved.out


# -- a title edit, and a title written as a name --------------------------------------------------------------------

@pytest.mark.parametrize("listed", [False, True], ids=["no-names", "names-lists-the-title"])
def test_ac259_a_title_edit_needs_no_ledger_act_and_changes_no_verdict(world, listed):
    repo = names_fixture(world) if listed else titled(world, old_ledger=False)
    if listed:
        write_lf(repo / "docs/a.md", PROSE)
        world.commit_all(repo, "docs/a.md")
    head = ledger_head(world, repo)
    ok(check(world, repo, "HEAD"))
    edit(repo, 'title = "Decisions"', 'title = "Records"')
    staged = check(world, repo, "staged")
    assert (staged.code, errors(staged)) == (0, []), staged.out
    configured = stamp_block(world.tessr(repo, "check", "--verbose", "--tree", "staged").out).configuration
    assert configured == "configuration: staged (edits dec)", configured
    assert ledger_head(world, repo) == head, "a title edit needs no Ledger act"


def test_ac259_a_title_repeated_in_names_or_equal_to_another_registrys_name_is_no_duplicate(world):
    repo = names_fixture(world)
    assert line_of(repo, 'title = "Decisions"') + 1 == line_of(repo, 'names = ["Decisions"]')
    ok(check(world, repo, "HEAD"))
    edit(repo, "\n[global]\n", '\n[registries.rec]\nprefix = "REC"\ntitle = "Decisions"\ncounter_start = 1\n\n'
         '[registries.rec.storage]\nkind = "directory"\npath = "docs/rec"\n\n[global]\n')
    staged = check(world, repo, "staged")
    assert (staged.code, errors(staged)) == (0, []), "rec's title is no name, so it collides with none"
    configured = stamp_block(world.tessr(repo, "check", "--verbose", "--tree", "staged").out).configuration
    assert configured == "configuration: staged (declares rec)", configured


def test_ac259_a_names_array_over_several_lines_locates_the_entry_at_its_primary_names_line(world):
    repo = titled(world, old_ledger=False, registries=TITLED.replace(
        'title = "Decisions"\n', 'title = "Decisions"\nnames = [\n    "Decisions",\n    "DR",\n]\n', 1))
    assert name_bindings(world, repo) == {"Decisions": (1, "active"), "DR": (1, "active")}
    entries = world.tessr(repo, "status", "global", "--json").json()["entries"]
    assert [(entry["address"], entry["path"], entry["line"]) for entry in entries] == [
        ("GLOBAL-1", CONFIG, line_of(repo, '    "Decisions",'))], entries

