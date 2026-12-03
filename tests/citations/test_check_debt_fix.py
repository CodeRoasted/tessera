"""AC-396 (ADR-26.2.25.7, RUL-184): `tessr fix` rewrites inside a debt file only when a path names it, never inside
history, and writes no byte of the configuration; the other rewriters treat a debt file as a normal one; no `next:`
offers to list a file in `citations.debt`."""

from __future__ import annotations

from pathlib import Path

from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

ONE = "ADR-0" + "01"
"""`ADR-1` zero-padded, spelled so that this file cites nothing."""
TWO = "ADR-0" + "02"
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "paid"

[citations]
history = ["hist.md"]
debt = ["debt.md"]

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{{PREFIX}}-{{n:03}}.md"
"""
FILES = {f"docs/adr/{ONE}.md": "# ADR-1 — One\n\nThe first.\n", f"docs/adr/{TWO}.md": "# ADR-2 — Two\n\nThe second.\n",
         "debt.md": f"See {ONE}.\n", "hist.md": f"See {ONE}.\n"}
CONFIG = ".tessera/registries.toml"
MIGRATED_ENTRY = "# ADR-1 — One\n\n## Options\n\n### Option A\n\nThe first.\n"
ANCHORED = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""
"""`adr`'s anchored form: each heading labelled by an explicit anchor, so the section `option-a` under `options` of
the first record is addressed by its anchor alone (`NESTED` becomes `ANCHORED_A`)."""
SECTION = "ADR" + "-1."
"""The first record's Address followed by a section's dot, spelled so that this file cites no section."""
PLAN, FIRST = SECTION + "plan", SECTION + "first"
NESTED, ANCHORED_A = SECTION + "options.option-a", SECTION + "option-a"


def paid_clone(world, name: str) -> Path:
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    payload = world.tessr(clone, "check", "--json").json()
    assert [item["code"] for item in payload["debt"]] == ["E-CITE-PADDED"] and payload["errors"] == [], payload
    return clone


DEBT_LEFT = "1 left in debt (each has one rewrite: tessr check --debt lists them)"


def test_ac396_a_bare_fix_leaves_a_debt_file_and_counts_it(world):
    clone = paid_clone(world, "left")
    before = {name: (clone / name).read_bytes() for name in ("debt.md", "hist.md", CONFIG)}
    planned = world.tessr(clone, "fix", "--plan")
    assert planned.out.splitlines()[0] == ("fix: 0 planned, 0 not planned, 1 in debt not planned (each has one "
                                            "rewrite: tessr check --debt lists them)"), planned.out
    plan = world.tessr(clone, "fix", "--plan", "--json").json()["fix_plan"]
    assert (plan["paths"], plan["debt_left"], plan["outside_left"]) == ([], 1, 0), plan
    assert [(item["location"].split(":")[0], item["planned"], item["outside"]) for item in plan["rewrites"]] == [
        ("debt.md", False, True)], plan["rewrites"]
    fixed = world.tessr(clone, "fix")
    assert (fixed.code, fixed.out) == (0, f"fixed: 0 rewritten, 0 left, {DEBT_LEFT}\n"), fixed.out + fixed.err
    assert {name: (clone / name).read_bytes() for name in before} == before


def test_ac396_fix_with_a_path_pays_debt_down_and_never_touches_history_or_the_configuration(world):
    clone = paid_clone(world, "paid")
    config = (clone / CONFIG).read_bytes()
    listed = world.tessr(clone, "check", "--debt", "--json").json()
    assert [item["next"] for item in listed["debt"]] == ["tessr fix debt.md"], listed["debt"]
    planned = world.tessr(clone, "fix", "debt.md", "--plan", "--json").json()["fix_plan"]
    assert "+++ b/debt.md" in planned["diff"] and "hist.md" not in planned["diff"] and CONFIG not in planned["diff"], \
        planned["diff"]
    assert (planned["planned"], planned["not_planned"], planned["paths"]) == (1, 0, ["debt.md"]), planned
    fixed = world.tessr(clone, "fix", "debt.md")
    assert (fixed.code, fixed.out) == (0, "wrote debt.md (not committed)\nfixed: 1 rewritten, 0 left\n"
                                          "next: git add debt.md\n"), fixed.out + fixed.err
    assert (clone / "debt.md").read_text("utf-8") == "See ADR-1.\n"
    assert (clone / "hist.md").read_text("utf-8") == f"See {ONE}.\n" and (clone / CONFIG).read_bytes() == config
    listed = world.tessr(clone, "check", "--debt", "--json").json()
    assert listed["debt"] == [] and [item["code"] for item in listed["errors"]] == ["E-DEBT-STALE"], listed


def scoped_clone(world, name: str) -> Path:
    """`paid_clone` with `notes/old.md` in `citations.debt` and `plain.md`, in no list, each holding `TWO`."""
    remote = world.seeded_remote(REGISTRIES.replace('debt = ["debt.md"]', 'debt = ["debt.md", "notes/old.md"]'),
                                 {**FILES, "notes/old.md": f"See {TWO}.\n"})
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / "plain.md", f"See {TWO}.\n")
    world.commit_all(clone, "a plain file")
    return clone


def rewritten(world, clone: Path, *paths: str) -> list[str]:
    plan = world.tessr(clone, "fix", *paths, "--plan", "--json").json()["fix_plan"]
    return sorted(line[len("+++ b/"):] for line in plan["diff"].splitlines() if line.startswith("+++ b/"))


def test_ac396_paths_name_files_and_folders_and_a_bare_fix_writes_outside_debt(world):
    clone = scoped_clone(world, "scoped")
    assert rewritten(world, clone, "notes") == ["notes/old.md"]
    assert rewritten(world, clone, "notes/old.md", "debt.md") == ["debt.md", "notes/old.md"]
    assert rewritten(world, clone, ".") == ["debt.md", "notes/old.md", "plain.md"]
    assert rewritten(world, clone) == ["plain.md"]
    fixed = world.tessr(clone, "fix", "debt.md")
    assert (fixed.code, fixed.out.splitlines()[1]) == (1, "fixed: 1 rewritten, 0 left, 1 outside the paths (each has "
                                                          f"one rewrite: tessr check lists them), {DEBT_LEFT}"), \
        fixed.out + fixed.err
    assert (clone / "plain.md").read_text("utf-8") == f"See {TWO}.\n"


def test_ac396_a_path_naming_nothing_is_refused_and_an_action_word_stays_the_action(world):
    clone = paid_clone(world, "named")
    gone = world.tessr(clone, "fix", "gone.md")
    assert gone.code == 1 and "error[E-CLI-USAGE]" in gone.err and \
        "gone.md names no file or folder of the working tree" in gone.err, gone.err
    assert (clone / "debt.md").read_text("utf-8") == f"See {ONE}.\n"
    history = world.tessr(clone, "fix", "hist.md")
    assert history.out == f"fixed: 0 rewritten, 0 left, {DEBT_LEFT}\n" and \
        (clone / "hist.md").read_text("utf-8") == f"See {ONE}.\n", history.out + history.err
    write_lf(clone / "name", f"See {TWO}.\n")
    action = world.tessr(clone, "fix", "name", "--plan", "--json")
    assert "fix_plan" not in action.json(), action.out
    taken = world.tessr(clone, "fix", "./name", "--plan", "--json")
    assert taken.json()["fix_plan"]["paths"] == ["name"], taken.out


def test_ac396_registry_move_rewrites_a_debt_file_and_leaves_history(world):
    clone = paid_clone(world, "rewritten")
    world.tessr(clone, "fix", "debt.md")
    linked = f"See [one](docs/adr/{ONE}.md).\n"
    write_lf(clone / "debt.md", linked + f"And {TWO}.\n")
    write_lf(clone / "hist.md", linked)
    world.git(clone, "commit", "-q", "-am", "both link ADR-1's file")
    moved = world.tessr(clone, "registry", "move", "adr", "--path", "docs/decisions")
    assert moved.code == 0, moved.out + moved.err
    assert (clone / "debt.md").read_text("utf-8") == f"See [one](docs/decisions/{ONE}.md).\nAnd {TWO}.\n"
    assert (clone / "hist.md").read_text("utf-8") == linked


def test_ac396_fix_renumber_rewrites_a_debt_file_and_leaves_history(world):
    """`PLAN` cited from `debt.md` and from `hist.md`, then its heading and body rewritten in place, the plan written
    anew as `FIRST`: the debt file's Citation is refused `E-CITE-IDENTITY`, a debt finding, and `fix renumber
    PLAN=FIRST` rewrites it as a normal file's, never the history's."""
    entry = "# ADR-1 — One\n\n## Plan {#plan}\n\nThe first plan, kept as written.\n"
    remote = world.seeded_remote(REGISTRIES + ANCHORED, {**FILES, f"docs/adr/{ONE}.md": entry,
                                                         "debt.md": f"See {PLAN} and {TWO}.\n",
                                                         "hist.md": f"See {PLAN}.\n"})
    clone = world.clone(remote, "renumbered")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    write_lf(clone / f"docs/adr/{ONE}.md", "# ADR-1 — One\n\n## Another matter {#plan}\n\nA wholly other text.\n\n"
             "## The plan, redrafted {#first}\n\nWritten anew.\n")
    world.git(clone, "commit", "-q", "-am", "the plan rewritten under the anchor first; another matter takes its anchor")
    listed = world.tessr(clone, "check", "--debt", "--json").json()
    assert ("E-CITE-IDENTITY", "debt.md") in [(item["code"], item["location"].split(":")[0]) for item in listed["debt"]], \
        listed
    renumbered = world.tessr(clone, "fix", "renumber", f"{PLAN}={FIRST}", "--json")
    assert renumbered.code == 0, renumbered.out + renumbered.err
    assert [(item["path"], item["from"], item["to"]) for item in renumbered.json()["rewrites"]] == [
        ("debt.md", PLAN, FIRST)], renumbered.out
    assert (clone / "debt.md").read_text("utf-8") == f"See {FIRST} and {TWO}.\n"
    assert (clone / "hist.md").read_text("utf-8") == f"See {PLAN}.\n", "fix renumber rewrote history"


def test_ac396_sync_rewrites_a_provisional_id_in_a_debt_file_and_leaves_history(world):
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, "synced")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.tessr(clone, "fix", "debt.md")
    world.git(clone, "commit", "-q", "-am", "debt.md paid")
    world.git(clone, "push", "-q", "origin", "main")
    offline = remote.with_name("away.git")
    remote.rename(offline)
    minted = world.tessr(clone, "mint", "adr", "Drafted", "--provisional", "--json")
    offline.rename(remote)
    assert minted.code == 0, minted.out + minted.err
    draft = minted.json()["id"]
    write_lf(clone / "debt.md", f"See {draft}.\n")
    write_lf(clone / "hist.md", f"See {draft}.\n")
    world.git(clone, "checkout", "-q", "-b", "drafts")
    world.commit_all(clone, "a draft, cited from debt and from history")
    synced = world.tessr(clone, "sync", "--json")
    assert synced.code == 0, synced.out + synced.err
    mapping = synced.json()["mappings"][0]
    granted = mapping["id"]
    assert mapping["provisional"] == draft and "debt.md" in mapping["rewritten"] and \
        "hist.md" not in mapping["rewritten"], synced.out
    assert (clone / "debt.md").read_text("utf-8") == f"See {granted}.\n", synced.out
    assert (clone / "hist.md").read_text("utf-8") == f"See {draft}.\n", "sync rewrote history"


def test_ac396_registry_migrate_rewrites_a_debt_file_and_leaves_history(world):
    nested = NESTED
    remote = world.seeded_remote(REGISTRIES, {**FILES, f"docs/adr/{ONE}.md": MIGRATED_ENTRY,
                                              "debt.md": f"See {nested} and {TWO}.\n", "hist.md": f"See {nested}.\n"})
    clone = world.clone(remote, "migrated")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.write_config(clone, REGISTRIES + ANCHORED)
    migrated = world.tessr(clone, "registry", "migrate", "adr", "--json")
    assert migrated.code == 0, migrated.out + migrated.err
    assert [(item["path"], item["from"], item["to"]) for item in migrated.json()["rewrites"]] == [
        ("debt.md", nested, ANCHORED_A)], migrated.out
    assert (clone / "debt.md").read_text("utf-8") == f"See {ANCHORED_A} and {TWO}.\n"
    assert (clone / "hist.md").read_text("utf-8") == f"See {nested}.\n", "registry migrate rewrote history"


def test_ac396_no_next_offers_to_list_a_file_in_debt(world):
    clone = paid_clone(world, "offered")
    write_lf(clone / "plain.md", "See ADR-9 and [x](gone.md).\n")
    payload = world.tessr(clone, "check", "--debt", "--json").json()
    nexts = [item["next"] for item in [*payload["errors"], *payload["debt"]]]
    assert nexts and not any("citations.debt" in text for text in nexts), nexts


THREE = "ADR-0" + "03"


def test_ac396_a_padded_id_onto_a_removed_entry_is_a_debt_finding(world):
    """`ADR-3` removed before convergence, its padded spelling written in `debt.md`: a debt finding, never an error,
    whose `next:` names the removed Entry, and `tessr fix` withholds its rewrite there as everywhere
    (ADR-26.2.24.1)."""
    remote = world.seeded_remote(REGISTRIES, {**FILES, f"docs/adr/{THREE}.md": "# ADR-3 — Three\n\nThe third.\n"})
    clone = world.clone(remote, "removed")
    world.git(clone, "rm", "-q", f"docs/adr/{THREE}.md")
    world.git(clone, "commit", "-q", "-m", "remove ADR-3")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    write_lf(clone / "debt.md", f"See {THREE}.\n")
    listed = world.tessr(clone, "check", "--debt", "--json").json()
    assert [(item["code"], item["found"]) for item in listed["debt"]] == [("E-CITE-PADDED", THREE)], listed["debt"]
    assert listed["errors"] == [], listed["errors"]
    assert listed["debt"][0]["next"].startswith("if it means the removed ADR-3, read it first, then write ADR-3: tessr brief ADR-3"), \
        listed["debt"][0]
    fixed = world.tessr(clone, "fix", "--json")
    assert fixed.code == 0 and fixed.json()["written"] == [], fixed.out
    assert [item["planned"] for item in fixed.json()["fix_plan"]["rewrites"]] == [False], fixed.out
    assert (clone / "debt.md").read_text("utf-8") == f"See {THREE}.\n", "fix wrote a rewrite onto a removed entry"


def test_ac389_no_file_under_tessera_or_git_holds_a_count_of_debt(world, tmp_path):
    """The notice's counts are read from the trees on every run (ADR-8.2): after `check` has judged and printed the
    debt, no file under `.tessera/` or `.git` holds the words `debt` beside a count, nor the debt list's identities."""
    clone = paid_clone(world, "uncounted")
    write_lf(clone / "debt.md", f"See {ONE}.\nAnd {TWO}.\n")
    world.git(clone, "add", "debt.md")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert staged["debt_grown"]["files"] == [{"path": "debt.md", "added": 1, "before": 1, "after": 2}], staged
    world.tessr(clone, "status")
    marks = (b'"debt_grown"', b'"since_adoption"', b'"at_adoption"', b'debt.md (1 \xe2\x86\x92 2)')
    holding = [str(path.relative_to(clone)) for root in (clone / ".tessera", clone / ".git") if root.exists()
               for path in root.rglob("*") if path.is_file() and any(mark in path.read_bytes() for mark in marks)]
    assert holding == [], holding
