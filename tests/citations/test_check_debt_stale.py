"""AC-392 (ADR-8.2): an entry of the judged tree's own `citations.debt` naming a file that holds no finding counted as
debt is `E-DEBT-STALE`, located at the entry's string, judged on the full check and under `--changed` alike, where the change
makes it stale; an entry removed is read from the tree as a tightening; a debt file moved whole,
its entry rewritten in the same commit, keeps its debt; the code is never ignorable; `registry move` rewrites the
entry."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from support.check import shim
from support.world import run_bounded, write_lf
from tessr.citations.check import moved_whole
from tessr.config.config import SCHEMA_VERSION
from tessr.foundation.gitio import Git

DEBT = 'debt = ["a.md", "b.md"]\n'
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "stale"

[citations]
{DEBT}
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
A_LINE = "See NOTE-9.\n"
B_LINE = "See [the target](target.md).\n"
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n\nThe first note.\n", "a.md": A_LINE, "b.md": B_LINE}
CONFIG = ".tessera/registries.toml"
A_AT = f"{CONFIG}:7:9"
B_AT = f"{CONFIG}:7:17"
STALE = "{path} is listed in citations.debt and holds no finding counted as debt; expected a file that holds debt, found "
NEXT = 'remove "{path}" from citations.debt in .tessera/registries.toml'
FIXED_NEXT = "tessr fix"
"""The `next:` of a paid entry whose file stands (ADR-8.2): `tessr fix` deletes it."""
MOVED_NEXT = NEXT + "; if the file moved, write its new path in place of the old one in the commit that moves it"


def stale_clone(world, tmp_path: Path, name: str = "stale", registries: str = REGISTRIES,
                files: dict[str, str] | None = None) -> Path:
    """AC-392's fixture on a remote, `notes` binding `NOTE-1`, the Ledger converged and pushed, the commit hook set."""
    remote = world.seeded_remote(registries, {**FILES, **(files or {})})
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    hooked = world.tessr(clone, "setup", "hooks", env=shim(tmp_path))
    assert hooked.code == 0, hooked.out + hooked.err
    return clone


def relisted(clone: Path, debt: str) -> None:
    """The clone's configuration with its `debt` line replaced by `debt`, every other byte kept."""
    text = (clone / CONFIG).read_text("utf-8")
    assert text.count(DEBT) == 1, text
    write_lf(clone / CONFIG, text.replace(DEBT, debt))


def commit(world, clone: Path, tmp_path: Path, message: str):
    return run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env={**world.env, **shim(tmp_path)},
                       capture_output=True, encoding="utf-8")


def debt_path(item: dict) -> str:
    return item["location"].rsplit(":", 2)[0]


def stale_items(payload: dict) -> list[tuple[str, str, str, str]]:
    return [(item["location"], item["message"], item["found"], item["next"]) for item in payload["errors"]
            if item["code"] == "E-DEBT-STALE"]


def test_ac392_a_paid_file_is_refused_by_the_hook_until_its_entry_is_removed(world, tmp_path):
    clone = stale_clone(world, tmp_path)
    write_lf(clone / "a.md", "See NOTE-1.\n")
    world.git(clone, "add", "a.md")
    refused = commit(world, clone, tmp_path, "a.md paid")
    printed = refused.stdout + refused.stderr
    assert refused.returncode == 1, printed
    assert (f"tessr: error[E-DEBT-STALE]: {A_AT}: {STALE.format(path='a.md')}a file with no such finding.\n"
            "  next: tessr fix\n") in printed, printed
    assert "E-DEBT-STALE" not in printed.replace(f"error[E-DEBT-STALE]: {A_AT}", ""), \
        f"b.md, which holds its debt, is not stale: {printed}"
    relisted(clone, 'debt = ["b.md"]\n')
    world.git(clone, "add", CONFIG)
    passed = commit(world, clone, tmp_path, "a.md paid, its entry removed")
    assert passed.returncode == 0, passed.stdout + passed.stderr
    payload = world.tessr(clone, "check", "--json").json()
    assert stale_items(payload) == [] and [debt_path(item) for item in payload["debt"]] == ["b.md"], payload


def test_ac392_a_deleted_file_names_the_move_in_its_next(world, tmp_path):
    clone = stale_clone(world, tmp_path, "deleted")
    world.git(clone, "rm", "-q", "b.md")
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert stale_items(payload) == [(B_AT, STALE.format(path="b.md").split(";")[0], "no such file",
                                     MOVED_NEXT.format(path="b.md"))], payload["errors"]
    refused = commit(world, clone, tmp_path, "b.md removed")
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert f"found no such file.\n  next: {MOVED_NEXT.format(path='b.md')}\n" in refused.stdout + refused.stderr


def test_ac392_a_debt_file_moved_whole_keeps_its_debt_and_one_edited_does_not(world, tmp_path):
    clone = stale_clone(world, tmp_path, "moved")
    (clone / "docs").mkdir(exist_ok=True)
    world.git(clone, "mv", "b.md", "docs/b.md")
    relisted(clone, 'debt = ["a.md", "docs/b.md"]\n')
    world.git(clone, "add", CONFIG)
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert payload["errors"] == [], payload["errors"]
    assert sorted(debt_path(item) for item in payload["debt"]) == ["a.md", "docs/b.md"], payload["debt"]
    write_lf(clone / "docs/b.md", B_LINE + "One more line.\n")
    world.git(clone, "add", "docs/b.md")
    edited = commit(world, clone, tmp_path, "b.md moved and edited")
    assert edited.returncode == 1, edited.stdout + edited.stderr
    assert "error[E-LINK-TARGET]: docs/b.md:1:" in edited.stdout + edited.stderr, edited.stdout + edited.stderr
    write_lf(clone / "docs/b.md", B_LINE)
    world.git(clone, "add", "docs/b.md")
    moved = commit(world, clone, tmp_path, "b.md moved whole")
    assert moved.returncode == 0, moved.stdout + moved.stderr


def test_ac392_an_entry_history_matches_is_stale(world, tmp_path):
    registries = REGISTRIES.replace(DEBT, 'history = ["b.md"]\n' + DEBT)
    clone = stale_clone(world, tmp_path, "historic", registries)
    payload = world.tessr(clone, "check", "--tree", "default", "--json").json()
    assert stale_items(payload) == [(f"{CONFIG}:8:17", STALE.format(path="b.md").split(";")[0],
                                     "a file citations.history matches", FIXED_NEXT)], payload["errors"]


def test_ac392_an_entry_made_stale_by_the_file_its_link_missed_is_refused_by_the_hook(world, tmp_path):
    clone = stale_clone(world, tmp_path, "elsewhere")
    write_lf(clone / "target.md", "The target.\n")
    world.git(clone, "add", "target.md")
    full = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert stale_items(full) == [(B_AT, STALE.format(path="b.md").split(";")[0], "a file with no such finding",
                                  FIXED_NEXT)], full["errors"]
    changed = world.tessr(clone, "check", "--tree", "staged", "--changed", "--json").json()
    assert changed["errors"] == full["errors"], changed["errors"]
    refused = commit(world, clone, tmp_path, "target.md added")
    printed = refused.stdout + refused.stderr
    assert refused.returncode == 1 and f"tessr: error[E-DEBT-STALE]: {B_AT}: " in printed, printed
    relisted(clone, 'debt = ["a.md"]\n')
    world.git(clone, "add", CONFIG)
    passed = commit(world, clone, tmp_path, "target.md added, the entry removed")
    assert passed.returncode == 0, passed.stdout + passed.stderr


@pytest.mark.parametrize("edited,text", [("target.md", "The target, edited.\n"), ("b.md", B_LINE + "One more line.\n")])
def test_ac392_an_entry_stale_at_head_stops_no_commit_to_either_file(world, tmp_path, edited, text):
    clone = stale_clone(world, tmp_path, "before")
    write_lf(clone / "target.md", "The target.\n")
    world.git(clone, "add", "target.md")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "target.md added past the hook")
    assert stale_items(world.tessr(clone, "check", "--tree", "HEAD", "--json").json()) != [], "stale at HEAD"
    write_lf(clone / edited, text)
    world.git(clone, "add", edited)
    passed = commit(world, clone, tmp_path, f"{edited} edited")
    assert passed.returncode == 0, passed.stdout + passed.stderr


def test_ac392_an_ignore_entry_for_a_stale_entry_is_refused(world, tmp_path):
    ignored = ('schema = 1\n\n[[ignore]]\ncode = "E-DEBT-STALE"\npath = ".tessera/registries.toml"\n'
               'reason = "kept for later"\n')
    clone = stale_clone(world, tmp_path, "unignorable", files={".tessera/ignore.toml": ignored})
    payload = world.tessr(clone, "check", "--tree", "default", "--json").json()
    assert [(item["code"], item["found"]) for item in payload["errors"] if item["code"] == "E-IGNORE-CODE"] == \
        [("E-IGNORE-CODE", "E-DEBT-STALE")], payload["errors"]


def test_ac392_registry_move_rewrites_the_debt_entry_in_the_write_that_moves_the_file(world, tmp_path):
    registries = REGISTRIES.replace(DEBT, 'debt = ["docs/notes/old/a.md"]\n') + 'exclude = ["old/**"]\n'
    clone = stale_clone(world, tmp_path, "relocated", registries, {"docs/notes/old/a.md": A_LINE})
    moved = world.tessr(clone, "registry", "move", "notes", "--path", "docs/kept")
    assert moved.code == 0, moved.out + moved.err
    assert 'debt = ["docs/kept/old/a.md"]' in (clone / CONFIG).read_text("utf-8")
    assert (clone / "docs/kept/old/a.md").read_text("utf-8") == A_LINE
    payload = world.tessr(clone, "check", "--json").json()
    assert stale_items(payload) == [], payload["errors"]
    assert [debt_path(item) for item in payload["debt"]] == ["docs/kept/old/a.md"], payload["debt"]
    world.git(clone, "add", "-A")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert stale_items(staged) == [] and [debt_path(item) for item in staged["debt"]] == ["docs/kept/old/a.md"], staged


def test_ac392_a_copy_is_no_move_and_an_excluded_entry_is_stale(world, tmp_path):
    registries = REGISTRIES.replace(DEBT, 'exclude = ["a.md"]\n' + DEBT)
    clone = stale_clone(world, tmp_path, "copied", registries)
    (clone / "docs").mkdir(exist_ok=True)
    write_lf(clone / "docs/b.md", B_LINE)
    relisted(clone, 'debt = ["a.md", "docs/b.md"]\n')
    world.git(clone, "add", "-A")
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert ("E-LINK-TARGET", "docs/b.md") in [(item["code"], debt_path(item)) for item in payload["errors"]], \
        f"a file copied, its old path kept, takes no debt: {payload['errors']}"
    assert [debt_path(item) for item in payload["debt"]] == ["b.md"], payload["debt"]
    assert ("a file citations.exclude matches", FIXED_NEXT) in \
        [(found, next_action) for _, _, found, next_action in stale_items(payload)], payload["errors"]


def test_ac392_a_configuration_change_under_changed_judges_every_debt_file(world, tmp_path):
    """Each keeps its entry, and `--json` lists the debt of the changed files alone (ADR-26.2.25.5)."""
    clone = stale_clone(world, tmp_path, "configured")
    text = (clone / CONFIG).read_text("utf-8")
    write_lf(clone / CONFIG, text.replace('name = "stale"', 'name = "renamed"'))
    world.git(clone, "add", CONFIG)
    changed = world.tessr(clone, "check", "--tree", "staged", "--changed", "--json").json()
    assert stale_items(changed) == [], changed["errors"]
    full = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert sorted(debt_path(item) for item in full["debt"]) == ["a.md", "b.md"], full["debt"]
    assert changed["debt"] == [], changed["debt"]


FOLDER_NEXT = ('replace "docs" in citations.debt in .tessera/registries.toml with the path of each of its files that '
               'holds a finding: "docs/c.md"')


def test_ac392_an_entry_naming_a_folder_names_its_files_that_hold_a_finding(world, tmp_path):
    """ADR-8.2 as amended on 2026-11-30, RUL-169.1: debt is held per file, so an entry naming a folder is stale, `found
    a folder.`, its `next:` replacing it by each file under it that holds a finding debt takes (`docs/c.md`, never
    `docs/d.md`, which holds none, nor `docs/e.md`, which an entry lists already); with none left, it removes the
    entry."""
    clone = stale_clone(world, tmp_path, "folder", files={"docs/c.md": "See NOTE-7.\n", "docs/d.md": "Nothing.\n",
                                                                 "docs/e.md": "See NOTE-6.\n"})
    relisted(clone, 'debt = ["a.md", "b.md", "docs", "docs/e.md"]\n')
    world.git(clone, "add", CONFIG)
    docs_at = f"{CONFIG}:7:25"
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert stale_items(payload) == [(docs_at, STALE.format(path="docs").split(";")[0], "a folder", FOLDER_NEXT)], \
        payload["errors"]
    refused = commit(world, clone, tmp_path, "docs listed as debt")
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert (f"tessr: error[E-DEBT-STALE]: {docs_at}: {STALE.format(path='docs')}a folder.\n  next: {FOLDER_NEXT}\n"
            in refused.stdout + refused.stderr), refused.stdout + refused.stderr
    write_lf(clone / "docs/c.md", "See NOTE-1.\n")
    payload = world.tessr(clone, "check", "--json").json()
    assert stale_items(payload) == [(docs_at, STALE.format(path="docs").split(";")[0], "a folder",
                                     NEXT.format(path="docs"))], payload["errors"]


def test_ac392_a_finding_debt_never_takes_keeps_no_entry(world, tmp_path):
    """ADR-8.2 as amended on 2026-11-30: only a finding debt takes, a C4 or C5 one, keeps an entry; an Entry's finding
    in the listed file, which stays a finding in a debt file, leaves the entry stale."""
    clone = stale_clone(world, tmp_path, "entry-finding")
    write_lf(clone / "docs/notes/NOTE-7.md", "# NOTE-7 — Seventh\n\nNever minted.\n")
    relisted(clone, 'debt = ["a.md", "b.md", "docs/notes/NOTE-7.md"]\n')
    world.git(clone, "add", "-A")
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    codes = sorted(item["code"] for item in payload["errors"] if item["location"].startswith("docs/notes/NOTE-7.md"))
    assert codes and not any(code.startswith(("E-CITE-", "E-LINK-")) for code in codes), payload["errors"]
    assert [item[2] for item in stale_items(payload)] == ["a file with no such finding"], payload["errors"]


def test_ac392_tessr_fix_removes_a_paid_entry_and_leaves_one_it_cannot_prove(world, tmp_path):
    """`a.md` paid: `tessr fix --plan` prints the entry's removal as a diff of the configuration and writes nothing;
    `tessr fix` writes it, changes no other byte, counts it in `fixed:`, and `check` then holds no `E-DEBT-STALE`. An
    entry of a file gone keeps its `next:`, and `fix` leaves it, counted among those it left."""
    clone = stale_clone(world, tmp_path, "fixed")
    write_lf(clone / "a.md", "See NOTE-1.\n")
    before = (clone / CONFIG).read_bytes()
    planned = world.tessr(clone, "fix", "--plan")
    assert '-debt = ["a.md", "b.md"]\n+debt = ["b.md"]\n' in planned.out, planned.out
    assert (clone / CONFIG).read_bytes() == before
    fixed = world.tessr(clone, "fix")
    assert fixed.code == 0 and "fixed: 1 rewritten" in fixed.out, fixed.out + fixed.err
    assert (clone / CONFIG).read_bytes() == before.replace(b'debt = ["a.md", "b.md"]', b'debt = ["b.md"]')
    assert stale_items(world.tessr(clone, "check", "--json").json()) == []
    world.git(clone, "rm", "-q", "b.md")
    gone = world.tessr(clone, "fix")
    assert gone.code == 1 and "1 left" in gone.out, gone.out + gone.err
    assert b'debt = ["b.md"]' in (clone / CONFIG).read_bytes()


@pytest.mark.parametrize("key", ["exclude", "history"])
def test_ac392_tessr_fix_removes_an_entry_whose_file_another_list_takes(world, tmp_path, key):
    clone = stale_clone(world, tmp_path, "taken", REGISTRIES.replace(DEBT, f'{key} = ["a.md"]\n' + DEBT))
    before = (clone / CONFIG).read_bytes()
    assert [(found, following) for _, _, found, following in stale_items(world.tessr(clone, "check", "--json").json())] == \
        [(f"a file citations.{key} matches", FIXED_NEXT)]
    planned = world.tessr(clone, "fix", "--plan")
    assert '-debt = ["a.md", "b.md"]\n+debt = ["b.md"]\n' in planned.out and (clone / CONFIG).read_bytes() == before, \
        planned.out
    fixed = world.tessr(clone, "fix")
    assert fixed.code == 0 and "fixed: 1 rewritten, 0 left" in fixed.out, fixed.out + fixed.err
    assert (clone / CONFIG).read_bytes() == before.replace(b'debt = ["a.md", "b.md"]', b'debt = ["b.md"]')
    assert world.tessr(clone, "check").code == 0


def test_ac392_tessr_fix_leaves_an_entry_that_names_a_folder_and_counts_it(world, tmp_path):
    """Beside it, `fix` leaves the finding of `docs/c.md`, which no entry lists by its path."""
    clone = stale_clone(world, tmp_path, "folder-left", REGISTRIES.replace(DEBT, 'debt = ["a.md", "b.md", "docs"]\n'),
                        {"docs/c.md": "See NOTE-7.\n"})
    before = (clone / CONFIG).read_bytes()
    planned = world.tessr(clone, "fix", "--plan")
    assert planned.code == 1 and "fix: 0 planned, 2 not planned" in planned.out, planned.out + planned.err
    fixed = world.tessr(clone, "fix")
    assert fixed.code == 1 and "fixed: 0 rewritten, 2 left" in fixed.out, fixed.out + fixed.err
    assert (clone / CONFIG).read_bytes() == before
    assert [(found, following) for _, _, found, following in stale_items(world.tessr(clone, "check", "--json").json())] == \
        [("a folder", FOLDER_NEXT)]


def first_day_clone(world, name: str, debt: str) -> Path:
    """AC-392's first-day fixture: a remote whose default branch holds `docs/notes/NOTE-1.md` and `a.md`, which holds no
    finding, and no configuration; the clone's working tree declares `notes` over `docs/notes`, its `citations.debt`
    line `debt`."""
    seed = world.repo(f"{name}-seed")
    for rel, text in {"docs/notes/NOTE-1.md": FILES["docs/notes/NOTE-1.md"], "a.md": "No finding here.\n"}.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    remote = world.bare(f"{name}.git")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = world.clone(remote, name)
    world.write_config(clone, REGISTRIES.replace(DEBT, debt))
    return clone


def test_ac392_before_the_first_landing_tessr_fix_judges_the_tree_by_its_own_configuration(world, tmp_path):
    """ADR-8.2, *a declaration drops the entries it pays*: before the first landing, `tessr fix` judges the working tree
    by its own first configuration, as `check --tree worktree` does, so the `next: tessr fix` that check prints for a
    paid entry removes it, and the commit then passes."""
    clone = first_day_clone(world, "first-day", 'debt = ["a.md"]\n')
    checked = world.tessr(clone, "check", "--json")
    payload = checked.json()
    assert checked.code == 1 and [(item[2], item[3]) for item in stale_items(payload)] == [
        ("a file with no such finding", FIXED_NEXT)], (
        f"check must refuse the paid entry with its next: tessr fix, exit {checked.code}\n{checked.out}{checked.err}")
    before = (clone / CONFIG).read_bytes()
    planned = world.tessr(clone, "fix", "--plan")
    assert planned.code == 1 and "fix: 1 planned, 0 not planned" in planned.out.splitlines(), (
        f"fix --plan before the first landing must plan the removal the check names and exit as check judges the "
        f"tree, which still lists the entry, exit {planned.code}\n"
        f"{planned.out}{planned.err}")
    assert '-debt = ["a.md"]\n+debt = []\n' in planned.out, planned.out
    assert (clone / CONFIG).read_bytes() == before, "a plan wrote the configuration"
    fixed = world.tessr(clone, "fix")
    assert fixed.code == 0 and "fixed: 1 rewritten, 0 left" in fixed.out, fixed.out + fixed.err
    assert (clone / CONFIG).read_bytes() == before.replace(b'debt = ["a.md"]', b"debt = []")
    world.git(clone, "add", CONFIG)
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert staged.code == 0, (f"the commit fix's write leaves must pass the gate, exit {staged.code}\n"
                              f"{staged.out}{staged.err}")


def test_ac392_before_the_first_landing_tessr_fix_plans_nothing_on_a_tree_check_passes(world, tmp_path):
    clone = first_day_clone(world, "first-day-clean", "")
    checked = world.tessr(clone, "check")
    assert checked.code == 0, checked.out + checked.err
    planned = world.tessr(clone, "fix", "--plan")
    assert planned.code == 0 and "fix: 0 planned, 0 not planned" in planned.out.splitlines(), (
        f"fix --plan on a first-day tree check passes must plan nothing and exit 0, exit {planned.code}\n"
        f"{planned.out}{planned.err}")


@pytest.mark.skipif(os.name == "nt", reason="Windows refuses a quote and a carriage return in a file name")
@pytest.mark.parametrize("name", ['"{stem}"', "{stem}\r"], ids=["quoted", "trailing-cr"])
def test_ac392_a_move_is_judged_by_the_new_paths_own_bytes(tmp_path, name):
    """A new path one line of `git hash-object --stdin-paths` cannot carry (it drops a trailing carriage return and
    C-unquotes a line that opens with `"`) is hashed from its own bytes: `old.md`, gone, is no move to such a path whose
    lookalike, ignored, holds its blob, and `other.md` is a move to one that holds its blob itself, beside a lookalike
    that does not."""
    run_bounded(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    for args in (["config", "user.email", "t@example.com"], ["config", "user.name", "T"]):
        run_bounded(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "old.md").write_bytes(b"old\n")
    (tmp_path / "other.md").write_bytes(b"other\n")
    run_bounded(["git", "add", "old.md", "other.md"], cwd=tmp_path, check=True, capture_output=True)
    run_bounded(["git", "commit", "-q", "-m", "old"], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "old.md").unlink()
    (tmp_path / "other.md").unlink()
    (tmp_path / ".gitignore").write_bytes(b"x.md\ny.md\n")
    (tmp_path / "x.md").write_bytes(b"old\n")
    (tmp_path / "y.md").write_bytes(b"unrelated\n")
    (tmp_path / name.format(stem="x.md")).write_bytes(b"new\n")
    (tmp_path / name.format(stem="y.md")).write_bytes(b"other\n")
    got = moved_whole(Git(tmp_path), ["old.md", "other.md"])
    expected = {"other.md": name.format(stem="y.md")}
    assert got == expected, (f"moved_whole of old.md (b'old\\n', as its ignored lookalike x.md) and other.md "
                             f"(b'other\\n', its ignored lookalike y.md b'unrelated\\n'):\n  got      {got!r}\n  expected {expected!r}")
