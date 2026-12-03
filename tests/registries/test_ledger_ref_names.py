"""AC-470 (ADR-2.2, ADR-13.2): no two refs Tessera writes differ only in case. The grammar of a Registry's key (lower
case) and of a prefix (upper case) makes every ref name distinct under case folding: a configuration that breaks it is
refused by `check` and by `setup declare`, and after every act that writes refs, a mint, a reset, a withdrawal and its
purge, a fetch and a clear, every ref under `refs/tessera/` is in the grammar, and no two are equal once lower-cased."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from support.world import World, local_repo_with, write_lf

CONFIG = ".tessera/registries.toml"
THREE = """\
schema = 14

[project]
name = "refs"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
KEY, EPOCH, PREFIX = r"[a-z0-9-]+", r"[0-9]+", r"[A-Z0-9]+"
OWN = [rf"refs/tessera/alloc/{KEY}", rf"refs/tessera/reset/{KEY}/{EPOCH}", rf"refs/tessera/floor/{PREFIX}",
       r"refs/tessera/cleared"]
MIRRORS = [rf"refs/tessera/fetched/origin/{KEY}", rf"refs/tessera/fetched-reset/origin/{KEY}/{EPOCH}",
           rf"refs/tessera/fetched-floor/origin/{PREFIX}", r"refs/tessera/fetched-cleared/origin"]


def tessera_refs(world: World, repo: Path) -> list[str]:
    return [line for line in world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/").splitlines()
            if line]


def defects(names: list[str], mirrored: bool) -> list[str]:
    """Each name out of the grammar, then each pair equal once lower-cased."""
    grammar = OWN + (MIRRORS if mirrored else [])
    found = [name for name in names if not any(re.fullmatch(pattern, name) for pattern in grammar)]
    folded: dict[str, str] = {}
    for name in names:
        if name.lower() in folded:
            found.append(f"{folded[name.lower()]} and {name}")
        folded[name.lower()] = name
    return found


def test_ac470_a_key_with_an_upper_case_letter_or_a_prefix_with_a_lower_case_one_is_refused(world):
    repo = local_repo_with(world, {}, registries=THREE, name="grammar")
    base = (repo / CONFIG).read_text("utf-8")
    for text, location in ((base + NOTES.replace("registries.notes", "registries.Notes"),
                            f"{CONFIG}#registries.Notes"),
                           (base + NOTES.replace('prefix = "NOTE"', 'prefix = "Note"'),
                            f"{CONFIG}#registries.notes.prefix")):
        write_lf(repo / CONFIG, text)
        checked = world.tessr(repo, "check", "--json")
        assert checked.code != 0 and any(error["code"] == "E-CONFIG-SCHEMA" and error["location"] == location
                                         for error in checked.json()["errors"]), (location, checked.out)
    write_lf(repo / CONFIG, base)
    before = (repo / CONFIG).read_bytes()
    for key, prefix, location in (("Notes", "NOTE", f"{CONFIG}#registries.Notes"),
                                  ("notes", "Note", f"{CONFIG}#registries.notes.prefix")):
        (repo / "docs/notes").mkdir(parents=True, exist_ok=True)
        write_lf(repo / "docs/notes/a.md", "# A\n")
        declared = world.tessr(repo, "setup", "declare", "docs/notes", "--key", key, "--prefix", prefix)
        assert declared.code != 0 and "E-CONFIG-SCHEMA" in declared.err and location in declared.err, \
            (key, prefix, declared.err)
        assert (repo / CONFIG).read_bytes() == before, "a refused declaration writes nothing"


def test_ac470_every_ref_written_is_in_the_grammar_and_distinct_once_lower_cased(world):
    remote = world.seeded_remote(THREE + NOTES)
    first, second = world.clone(remote, "first"), world.clone(remote, "second")
    for clone in (first, second):
        assert world.tessr(clone, "setup", "converge").code == 0
    for key in ("adr", "plan", "notes"):
        assert world.tessr(first, "mint", key, f"One of {key}").code == 0
    world.commit_all(first, "minted")
    world.git(first, "push", "-q", "origin", "main")
    reset = world.tessr(first, "ledger", "reset", "plan", "--floor", "5", "--plan", "--json").json()
    assert world.tessr(first, "ledger", "reset", "plan", "--floor", "5", "--confirm", "plan", "--digest",
                       reset["digest"]).code == 0
    assert world.tessr(first, "retire", "--now", "NOTE-1", "--force", "--reason", "withdrawn").code == 0
    assert world.tessr(second, "system", "fetch").code == 0, "the second clone saw the head the purge deletes"
    shutil.rmtree(first / "docs/notes")
    write_lf(first / CONFIG, (first / CONFIG).read_text("utf-8").replace(NOTES, ""))
    world.commit_all(first, "withdraw notes")
    world.git(first, "push", "-q", "origin", "main")
    assert world.tessr(first, "setup", "converge").code == 0
    purge = world.tessr(first, "ledger", "purge", "notes", "--plan", "--json").json()
    purged = world.tessr(first, "ledger", "purge", "notes", "--confirm", "notes", "--digest", purge["digest"])
    assert purged.code == 0, purged.out + purged.err
    for clone in (first, second):
        assert world.tessr(clone, "system", "fetch").code == 0
    for repo, mirrored in ((remote, False), (first, True), (second, True)):
        names = tessera_refs(world, repo)
        assert any("reset/" in name for name in names) and any("floor/" in name for name in names), names
        assert defects(names, mirrored) == [], (repo.name, names)

    copy = world.root / "copy"
    shutil.copytree(world.root, copy, symlinks=True, ignore=shutil.ignore_patterns("copy", "tessera"))
    cleared_remote, cleared = copy / remote.name, copy / first.name
    world.git(cleared, "remote", "set-url", "origin", str(cleared_remote))
    world.git(cleared, "rm", "-q", "-r", ".tessera")
    world.git(cleared, "commit", "-q", "-m", "Remove Tessera")
    world.git(cleared, "push", "-q", "origin", "main")
    plan = world.tessr(cleared, "setup", "clear", "--plan", "--json").json()
    done = world.tessr(cleared, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"])
    assert done.code == 0, done.out + done.err
    for repo, mirrored in ((cleared_remote, False), (cleared, True)):
        assert defects(tessera_refs(world, repo), mirrored) == [], tessera_refs(world, repo)


def test_ac470_in_local_mode_every_ref_is_its_own_and_in_the_grammar(world):
    repo = local_repo_with(world, {}, registries=THREE, name="local")
    for key in ("adr", "plan"):
        assert world.tessr(repo, "mint", key, f"One of {key}").code == 0
    reset = world.tessr(repo, "ledger", "reset", "plan", "--floor", "5", "--plan", "--json").json()
    assert world.tessr(repo, "ledger", "reset", "plan", "--floor", "5", "--confirm", "plan", "--digest",
                       reset["digest"]).code == 0
    names = tessera_refs(world, repo)
    assert any("reset/" in name for name in names) and defects(names, False) == [], names
