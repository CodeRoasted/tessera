"""AC-381 (ADR-8.2, RUL-167.10): a commit that repairs a configuration the default branch holds refused passes the
commit hook when its own configuration validates; what loosens judging, the ignore list here, comes from the newest
first-parent commit of the default branch whose configuration validated, never from the repair itself.

The fixture: a bare `origin` whose `main` declares `adr`, binds `ADR-1`, and holds `docs/old.md` citing a section
`ADR-1` never had, a finding its ignore list accepts; then a commit, pushed from a clone with no hook, that sets
`registries.adr.title = 7`. The clone under test has the hooks `tessr setup hooks` installs, and commits through them
with a `tessr` on `PATH` that runs this checkout (`shim`)."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
IGNORE = ".tessera/ignore.toml"
REGISTRIES = """\
schema = 15

[project]
name = "repaired"

[allocator]
remote = "origin"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
BROKEN = REGISTRIES.replace('title = "Decisions"', "title = 7")
FIRST = "ADR-1"
OLD_SECTION, NEW_SECTION = FIRST + ".9", FIRST + ".8"
ACCEPTED = f"""schema = 1

[[ignore]]
code = "E-CITE-SECTION"
path = "docs/old.md"
address = "{OLD_SECTION}"
count = 1
reason = "a quotation of a section that never was"
"""
NOTICE = ("tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at "
          "registries.adr.title), and this tree repairs it: land it")
REPAIR_NEXT = "repair .tessera/registries.toml and land it: the commit hook judges a repair by its own configuration"


def broken_main(world, tmp_path: Path) -> tuple[Path, Path]:
    """The seed, which pushed the refused configuration, and a clone of `origin`'s refused `main` with the hooks."""
    remote = world.bare("repaired.git")
    seed = world.repo("seed")
    (seed / "docs/adr").mkdir(parents=True)
    write_lf(seed / f"docs/adr/{FIRST}.md", "# One\n\nThe first decision.\n")
    write_lf(seed / "docs/old.md", f"# Old\n\nSee {OLD_SECTION}.\n")
    world.write_config(seed, REGISTRIES, remote=None)
    write_lf(seed / IGNORE, ACCEPTED)
    world.write_config(seed, REGISTRIES, remote=None)
    world.commit_all(seed, "adr and an accepted finding")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    converged = world.tessr(seed, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    clone = world.clone(remote, "clone")
    for step in (("system", "fetch"), ("setup", "hooks")):
        done = world.tessr(clone, *step, env=shim(tmp_path))
        assert done.code == 0, done.out + done.err
    world.write_config(seed, BROKEN, remote=None)
    world.commit_all(seed, "a title that is no string, committed with no hook")
    world.git(seed, "push", "-q", "origin", "main")
    world.git(clone, "pull", "-q", "--ff-only", "origin", "main")
    return seed, clone


def git(world, repo: Path, tmp_path: Path, *argv: str):
    """`git <argv>` with the commit hook calling this checkout; the completed process."""
    return run_bounded(["git", *argv], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def test_ac381_the_repair_passes_the_hook_with_the_notice_and_its_landing(world, tmp_path):
    _, clone = broken_main(world, tmp_path)
    world.write_config(clone, REGISTRIES, remote=None)
    committed = git(world, clone, tmp_path, "commit", "-am", "Repair the title")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    printed = (committed.stdout + committed.stderr).splitlines()
    assert NOTICE in printed and printed[printed.index(NOTICE) + 1] == "  next: git push origin main", printed


def test_ac381_the_ignore_list_comes_from_the_last_valid_configuration(world, tmp_path):
    _, clone = broken_main(world, tmp_path)
    world.write_config(clone, REGISTRIES, remote=None)
    world.git(clone, "add", CONFIG)
    checked = world.tessr(clone, "check", "--tree", "staged", "--json")
    answer = checked.json()
    assert checked.code == 0 and answer["errors"] == [], checked.out
    assert [item["location"] for item in answer["ignored"]] == ["docs/old.md:3:5"], checked.out
    assert answer["repair"] == {"code": "E-CONFIG-SCHEMA", "key": "registries.adr.title",
                                "next": "commit it, then push it: git push origin main"}, checked.out
    worktree = world.tessr(clone, "check", "--json").json()
    assert worktree["repair"]["next"] == "commit it, then push it: git push origin main", worktree
    done = git(world, clone, tmp_path, "commit", "-q", "-m", "Repair the title")
    assert done.returncode == 0, done.stdout + done.stderr
    committed = world.tessr(clone, "check", "--tree", "HEAD", "--json").json()
    assert committed["repair"]["next"] == "git push origin main", "a judged commit is pushed as it stands"


def test_ac381_an_ignore_entry_beside_the_repair_is_not_applied_to_its_own_judgement(world, tmp_path):
    _, clone = broken_main(world, tmp_path)
    world.write_config(clone, REGISTRIES, remote=None)
    write_lf(clone / "docs/new.md", f"# New\n\nSee {NEW_SECTION}.\n")
    write_lf(clone / IGNORE, ACCEPTED + ACCEPTED.split("\n", 2)[2].replace("docs/old.md", "docs/new.md")
             .replace(OLD_SECTION, NEW_SECTION))
    world.git(clone, "add", "-A")
    refused = git(world, clone, tmp_path, "commit", "-m", "Repair and accept a new finding")
    assert refused.returncode != 0, refused.stdout + refused.stderr
    assert f"tessr: error[E-CITE-SECTION]: docs/new.md:3:5: {NEW_SECTION}" in refused.stdout + refused.stderr, \
        refused.stdout + refused.stderr


def test_ac381_a_tree_refused_too_is_refused_at_its_own_key_and_the_default_branch_at_its_ref(world, tmp_path):
    _, clone = broken_main(world, tmp_path)
    world.write_config(clone, BROKEN.replace("title = 7", "title = 8"), remote=None)
    checked = world.tessr(clone, "check")
    assert checked.code != 0, checked.out + checked.err
    lines = [line for line in checked.err.splitlines() if line.startswith("tessr: error[E-CONFIG-SCHEMA]: ")]
    assert len(lines) == 2, checked.err
    assert lines[0].startswith(f"tessr: error[E-CONFIG-SCHEMA]: {CONFIG}#registries.adr.title: ") and "8" in lines[0], \
        checked.err
    assert lines[1].startswith(f"tessr: error[E-CONFIG-SCHEMA]: origin/main:{CONFIG}#registries.adr.title: "), \
        checked.err


def test_ac381_a_tree_holding_the_default_branchs_refused_file_states_its_defect_once_at_its_own_key(world, tmp_path):
    """The same defect on both sides, the configuration left unreadable, is stated once, at the tree (ADR-8.2), as
    AC-531 states for a rule that leaves it readable: no `main:` copy of the finding the tree states."""
    _, clone = broken_main(world, tmp_path)
    checked = world.tessr(clone, "check", "--json")
    found = [(error["code"], error["location"]) for error in checked.json()["errors"]]
    assert checked.code == 1 and found == [("E-CONFIG-SCHEMA", f"{CONFIG}#registries.adr.title")], checked.out


def test_ac381_mint_refuses_until_the_repair_lands_then_mints(world, tmp_path):
    _, clone = broken_main(world, tmp_path)
    refused = world.tessr(clone, "mint", "adr", "X")
    assert refused.code != 0 and refused.err.splitlines()[-1] == f"  next: {REPAIR_NEXT}", refused.err
    world.write_config(clone, REGISTRIES, remote=None)
    assert git(world, clone, tmp_path, "commit", "-qam", "Repair the title").returncode == 0
    world.git(clone, "push", "-q", "origin", "main")
    minted = world.tessr(clone, "mint", "adr", "X")
    assert minted.code == 0, minted.out + minted.err


def test_ac381_an_exclusion_beside_the_repair_grants_no_leniency(world, tmp_path):
    _, clone = broken_main(world, tmp_path)
    world.write_config(clone, REGISTRIES + '\n[citations]\nexclude = ["docs/new.md"]\n', remote=None)
    write_lf(clone / "docs/new.md", f"# New\n\nSee {NEW_SECTION}.\n")
    world.git(clone, "add", "-A")
    refused = git(world, clone, tmp_path, "commit", "-m", "Repair and exclude a new finding")
    assert refused.returncode != 0, refused.stdout + refused.stderr
    assert f"tessr: error[E-CITE-SECTION]: docs/new.md:3:5: {NEW_SECTION}" in refused.stdout + refused.stderr, \
        refused.stdout + refused.stderr


def test_ac381_an_ignore_entry_the_refused_commit_added_is_not_applied(world, tmp_path):
    """The ignore list comes from the last configuration that validated, never from the refused tip: an entry the
    refused commit itself added accepts nothing in the repair."""
    seed, clone = broken_main(world, tmp_path)
    write_lf(seed / "docs/new.md", f"# New\n\nSee {NEW_SECTION}.\n")
    write_lf(seed / IGNORE, ACCEPTED + ACCEPTED.split("\n", 2)[2].replace("docs/old.md", "docs/new.md")
             .replace(OLD_SECTION, NEW_SECTION).replace("E-CITE-SECTION", "E-CITE-HISTORY"))
    world.commit_all(seed, "a finding accepted by the refused configuration's commit")
    world.git(seed, "push", "-q", "origin", "main")
    world.git(clone, "pull", "-q", "--ff-only", "origin", "main")
    world.write_config(clone, REGISTRIES, remote=None)
    world.git(clone, "add", CONFIG)
    checked = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert checked.code == 1, checked.out
    answer = checked.json()
    assert ("E-CITE-HISTORY", "docs/new.md:3:5") in [(error["code"], error["location"]) for error in answer["errors"]], \
        checked.out
    assert [item["location"] for item in answer["ignored"]] == ["docs/old.md:3:5"], checked.out


def test_ac381_in_local_mode_the_repair_lands_by_its_commit_on_the_default_branch(world):
    """In Local mode there is no push: on the default branch, the repair's `next:` is its commit there."""
    local = REGISTRIES.replace('[project]\nname = "repaired"\n', '[project]\nname = "repaired"\ndefault_branch = "main"\n') \
        .replace('remote = "origin"', 'remote = ""')
    repo = world.repo("local")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / f"docs/adr/{FIRST}.md", "# One\n\nThe first decision.\n")
    world.write_config(repo, local, remote=None)
    world.commit_all(repo, "adr")
    world.write_config(repo, local.replace('title = "Decisions"', "title = 7"), remote=None)
    world.commit_all(repo, "a title that is no string, committed with no hook")
    world.write_config(repo, local, remote=None)
    checked = world.tessr(repo, "check", "--json")
    assert checked.json()["repair"]["next"] == "commit it on main, which lands it", checked.out
