"""Withdrawing a fully retired registry (UG-16.5, UGD-17's `prefixes` record, DEC-1.2; RUL-103): AC-129.

A refusal's `next:` names the declaration to restore by its table (UG-15): `[registries.<key>]` for a registry,
`[global]` for the global registry, its `key` named when it is not the default (UG-15.1's `global.key`); a withdrawn
ledger's prefix is freed by `tessr ledger purge` of that ledger (UG-16.5, UGD-20, UG-18.3). The global registry's cases use
the prefix `LEX`, which this repository does not declare.

One prefix, one Ledger (ADR-1.2, ADR-1.3): an empty undeclared Ledger guards its prefix, and a Registry declared again
whose Ledger records a prefix another declared Registry declares is refused. Those cases run on a clone of a scratch
bare remote, as a person's clone stands, with the prefixes `IDL` and `IDX`, which this repository does not declare. The
state in which two Ledgers record one prefix is one the guard now forbids, so it is built by hand: `adr`'s Ledger is
given the commit an earlier convergence wrote when `adr` took the prefix of the removed empty `idle` (op `prefix IDL`),
with a fixed minter, and pushed. Determinism: every file, prefix and key is fixed; no clock is read."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.fixing import offered
from support.scratch import VIEW, scratch_ledgers, transplanted
from support.world import local_repo_with, run_bounded, write_lf

SHAPE = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: (\S+?): .+; expected .+, found .+\.$")

ADR_DECLARATION = """\
[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
PLAN_DECLARATION = """\
[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""
GLOBAL_DECLARATION = """\
[global]
prefix = "LEX"
files = ["docs/names.md"]
{key}
[global.rows]
on = "table"
column = "Name"
"""
HEAD = """\
schema = 14

[project]
name = "withdraw"

"""
FILES = {f"docs/plan/PLN-{number}.md": f"# PLN-{number} — Plan {number}\n\nBody.\n" for number in (1, 2, 3)}
FILES["docs/adr/DEC-1.md"] = "# DEC-1 — First\n\nBody.\n"


def registries(*declarations: str) -> str:
    return HEAD + "\n".join(declarations)


def codes(result) -> list[str]:
    return [match.group(1) for match in map(SHAPE.match, result.err.splitlines()) if match]


def next_line(result) -> str:
    lines = [line for line in result.err.splitlines() if line.startswith("  next: ")]
    assert len(lines) == 1, result.err
    return lines[0]


def refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


def plan_repo(world, name: str) -> Path:
    return local_repo_with(world, FILES, registries(ADR_DECLARATION, PLAN_DECLARATION),
                           name)


def retire(world, repo: Path, *numbers: int) -> None:
    for number in numbers:
        retired = world.tessr(repo, "retire", "--now", f"PLN-{number}", "--force", "--reason", "done")
        assert retired.code == 0, retired.err


def declare(world, repo: Path, registries_text: str, message: str) -> None:
    world.write_config(repo, registries_text, remote="")
    world.commit_all(repo, message)


def withdraw(world, repo: Path) -> None:
    declare(world, repo, registries(ADR_DECLARATION), "withdraw plan")


def ledger_file(world, repo: Path, key: str, name: str) -> str:
    return world.git(repo, "cat-file", "-p", f"refs/tessera/alloc/{key}:{name}")


def test_ac129_a_fully_retired_registry_is_withdrawn(world):
    repo = plan_repo(world, "withdrawn")
    assert ledger_file(world, repo, "plan", "prefixes") == "PLN", "the initial commit records the prefix"
    retire(world, repo, 1, 2, 3)
    withdraw(world, repo)
    before = refs(world, repo)
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert (converged.code, converged.json()["actions"]) == (0, []), converged.out + converged.err
    assert refs(world, repo) == before, "a withdrawal writes no ref"
    status = world.tessr(repo, "status", "--json")
    assert status.code == 0, status.err
    undeclared = status.json()["undeclared"]
    assert [(item["ref"], item["status"], item["counter"]) for item in undeclared] == [
        ("refs/tessera/alloc/plan", "undeclared", 3)], undeclared
    human = world.tessr(repo, "status")
    assert "ledger refs/tessera/alloc/plan at counter 3, no longer declared (prefixes PLN)" in human.out, human.out
    minted = world.tessr(repo, "mint", "adr", "Second", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "DEC-2"), minted.out + minted.err
    write_lf(repo / "docs/notes.md", "PLN-2 is ordinary text now, and so is PLN-9.\n")
    world.commit_all(repo, "a note naming a withdrawn id")
    checked = world.tessr(repo, "check", "--tree", "default")
    assert (checked.code, checked.err) == (0, ""), checked.err


def test_ac129_an_active_row_refuses_the_withdrawal(world):
    repo = plan_repo(world, "active")
    retire(world, repo, 1, 2)
    withdraw(world, repo)
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refused = world.tessr(repo, *argv)
        assert (refused.code, codes(refused)) == (1, ["E-CONVERGE-REMOVED"]), f"{argv}: {refused.err}"
        assert "PLN-3" in refused.err, f"{argv}: the active entry is named: {refused.err}"
        assert "restore [registries.plan]" in next_line(refused), f"{argv}: the table to restore: {refused.err}"


def plumbing(world, repo: Path, argv: list[str], stdin: str) -> str:
    proc = run_bounded(["git", *argv], cwd=repo, env=world.env, input=stdin.encode("utf-8"), capture_output=True)
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return proc.stdout.decode("utf-8").strip()


def strip_prefixes(world, repo: Path, key: str) -> None:
    """Advance the ledger to a head as a version that recorded no prefix writes it: the same tree without `prefixes`."""
    ref = f"refs/tessera/alloc/{key}"
    head = world.git(repo, "rev-parse", ref)
    listing = world.git(repo, "ls-tree", ref)
    kept = "\n".join(line for line in listing.splitlines() if not line.endswith("\tprefixes")) + "\n"
    tree = plumbing(world, repo, ["mktree"], kept)
    argv = ["commit-tree", tree, "-p", head, "-m", "a ledger commit of a version that recorded no prefix"]
    commit = plumbing(world, repo, argv, "")
    world.git(repo, "update-ref", ref, commit, head)


def test_ac129_convergence_stamps_a_head_without_prefixes(world):
    repo = plan_repo(world, "stamp")
    retire(world, repo, 1, 2, 3)
    strip_prefixes(world, repo, "plan")
    old = world.git(repo, "rev-parse", "refs/tessera/alloc/plan")
    withdraw(world, repo)
    refused = world.tessr(repo, "setup", "converge")
    assert (refused.code, codes(refused)) == (1, ["E-CONVERGE-REMOVED"]), refused.err
    assert "next: restore [registries.plan] on the default branch" in refused.err, refused.err
    world.git(repo, "revert", "--no-edit", "HEAD")
    stamped = world.tessr(repo, "setup", "converge", "--json")
    assert stamped.code == 0, stamped.err
    assert [(action["action"], action["registry"]) for action in stamped.json()["actions"]] == [
        ("record-prefix", "plan")], stamped.out
    head = world.git(repo, "rev-parse", "refs/tessera/alloc/plan")
    assert world.git(repo, "rev-parse", f"{head}^") == old, "exactly one ledger commit"
    assert ledger_file(world, repo, "plan", "op") == "prefix PLN"
    assert ledger_file(world, repo, "plan", "prefixes") == "PLN"
    again = world.tessr(repo, "setup", "converge", "--json")
    assert (again.code, again.json()["actions"]) == (0, []), again.out
    assert world.git(repo, "rev-parse", "refs/tessera/alloc/plan") == head, "a second convergence writes none"
    world.git(repo, "revert", "--no-edit", "HEAD")
    assert world.tessr(repo, "setup", "converge").code == 0, "the stamped head may be withdrawn"


def test_ac129_the_same_key_resumes_the_ledger(world):
    repo = plan_repo(world, "resume")
    retire(world, repo, 1, 2, 3)
    withdraw(world, repo)
    assert world.tessr(repo, "setup", "converge").code == 0
    world.git(repo, "revert", "--no-edit", "HEAD")
    minted = world.tessr(repo, "mint", "plan", "Fourth", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "PLN-4"), minted.out + minted.err
    resolved = world.tessr(repo, "resolve", "PLN-2", "--json")
    assert resolved.json().get("state") == "retired", resolved.out + resolved.err


def test_ac129_the_prefix_under_another_key_is_refused(world):
    repo = plan_repo(world, "prefix")
    retire(world, repo, 1, 2, 3)
    withdraw(world, repo)
    assert world.tessr(repo, "setup", "converge").code == 0
    other = PLAN_DECLARATION.replace("registries.plan", "registries.roadmap").replace("docs/plan", "docs/roadmap")
    declare(world, repo, registries(ADR_DECLARATION, other), "plan's prefix under another key")
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refused = world.tessr(repo, *argv)
        assert (refused.code, codes(refused)) == (1, ["E-CONVERGE-PREFIX"]), f"{argv}: {refused.err}"
        assert "refs/tessera/alloc/plan" in refused.err, f"{argv}: the withdrawn ledger is named: {refused.err}"
        line = next_line(refused)
        assert "[registries.plan]" in line, f"{argv}: the table that resumes the ledger: {refused.err}"
        assert "tessr ledger purge plan" in line, f"{argv}: the purge that frees the prefix: {refused.err}"


def global_repo(world, name: str, key: str) -> Path:
    """`adr` beside a global registry under `key` (prefix `LEX`), `adr` listing its title in `names`: its ledger's
    creation binds "Decisions" to `LEX-1`, and "Ledger" is minted as `LEX-2`."""
    declaration = GLOBAL_DECLARATION.format(key="" if key == "global" else f'key = "{key}"\n')
    files = {"docs/adr/DEC-1.md": FILES["docs/adr/DEC-1.md"], "docs/names.md": "| Name |\n|---|\n"}
    named = ADR_DECLARATION.replace('title = "Decisions"\n', 'title = "Decisions"\nnames = ["Decisions"]\n')
    repo = local_repo_with(world, files, registries(named, declaration), name)
    minted = world.tessr(repo, "mint", key, "Ledger", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "LEX-2"), minted.out + minted.err
    world.commit_all(repo, "LEX-2")
    return repo


def assert_global_table(line: str, key: str) -> None:
    assert "[global]" in line, line
    if key != "global":
        assert f'key = "{key}"' in line, line


@pytest.mark.parametrize("key", ["global", "lex"])
def test_ug5_2_the_global_registry_removed_with_an_active_name_names_its_table(world, key):
    repo = global_repo(world, f"global-active-{key}", key)
    withdraw(world, repo)
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refused = world.tessr(repo, *argv)
        assert (refused.code, codes(refused)) == (1, ["E-CONVERGE-REMOVED"]), f"{argv}: {refused.err}"
        line = next_line(refused)
        assert "restore [global]" in line, f"{argv}: {refused.err}"
        assert_global_table(line, key)


@pytest.mark.parametrize("key", ["global", "lex"])
def test_ug5_2_the_withdrawn_global_registrys_prefix_names_its_table_and_its_purge(world, key):
    repo = global_repo(world, f"global-prefix-{key}", key)
    for address in ("LEX-1", "LEX-2"):
        retired = world.tessr(repo, "retire", "--now", address, "--force", "--reason", "done")
        assert retired.code == 0, retired.err
    withdraw(world, repo)
    assert world.tessr(repo, "setup", "converge").code == 0, "the fully retired global registry is withdrawn"
    other = PLAN_DECLARATION.replace("registries.plan", "registries.roadmap").replace("docs/plan", "docs/roadmap")
    declare(world, repo, registries(ADR_DECLARATION, other.replace('"PLN"', '"LEX"')), "LEX under another key")
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refused = world.tessr(repo, *argv)
        assert (refused.code, codes(refused)) == (1, ["E-CONVERGE-PREFIX"]), f"{argv}: {refused.err}"
        assert f"refs/tessera/alloc/{key}" in refused.err, f"{argv}: the withdrawn ledger is named: {refused.err}"
        line = next_line(refused)
        assert_global_table(line, key)
        assert f"tessr ledger purge {key}" in line, f"{argv}: the purge that frees the prefix: {refused.err}"


# -- one prefix, one Ledger: an empty undeclared Ledger guards its prefix (ADR-1.2, ADR-1.3) ----------------------

def emptied(key: str, prefix: str) -> str:
    """The declaration of a registry `key` under `prefix` that never grants a number."""
    return f"""\
[registries.{key}]
prefix = "{prefix}"
title = "Idle"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
"""


def adr_on(prefix: str) -> str:
    return ADR_DECLARATION.replace('prefix = "DEC"', f'prefix = "{prefix}"')


def pushed(world, clone: Path, registries_text: str, message: str) -> None:
    """`registries_text` committed on main and pushed: landed."""
    world.write_config(clone, registries_text)
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")


def every_ref(world, remote: Path, clone: Path) -> tuple[dict[str, str], str]:
    return world.remote_refs(remote), refs(world, clone)


def refusal(result, location: str, message: str, next_text: str, afar: str | None = None) -> None:
    """Exit 1 with one `E-CONVERGE-PREFIX` at `location`, its message `message` and its `next:` `next_text`, as a person
    reads them. `afar`: the refused registry when the command's arguments do not name it, whose message then starts
    `while converging registry <afar> (not among your arguments): ` (UG-15.1)."""
    assert (result.code, codes(result)) == (1, ["E-CONVERGE-PREFIX"]), result.err
    lines = [line for line in result.err.splitlines() if SHAPE.match(line)]
    context = "" if afar is None else f"while converging registry {afar} (not among your arguments): "
    assert lines[0].startswith(f"tessr: error[E-CONVERGE-PREFIX]: {location}: {context}{message}; expected "), \
        result.err
    assert next_line(result) == f"  next: {next_text}", result.err


def staged_codes(world, clone: Path) -> tuple[int, list[tuple[str, str]]]:
    checked = world.tessr(clone, "check", "--tree", "staged", "--json")
    return checked.code, [(error["code"], error["location"]) for error in checked.json().get("errors", [])]


IDLE_GUARD = ("the prefix IDL is recorded by the undeclared registry idle, whose ledger refs/tessera/alloc/idle "
              "granted no number")
IDLE_NEXT = ("if it is that registry: declare it again in [registries.idle]; if nothing cites that ledger's ids: tessr "
             "ledger purge idle --plan; if something does: choose another prefix")


def idle_removed(world) -> tuple[Path, Path]:
    """`adr` (DEC) beside `idle` (IDL), converged on a scratch remote, `idle` then removed and converged: its empty
    Ledger, undeclared, records IDL."""
    remote = world.seeded_remote(registries(ADR_DECLARATION, emptied("idle", "IDL")))
    clone = world.clone(remote, "acme")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert world.ledger_file(remote, "refs/tessera/alloc/idle", "prefixes") == "IDL\n", "idle's Ledger records IDL"
    pushed(world, clone, registries(ADR_DECLARATION), "remove idle")
    withdrawn = world.tessr(clone, "setup", "converge", "--json")
    assert (withdrawn.code, withdrawn.json()["actions"]) == (0, []), withdrawn.out + withdrawn.err
    return remote, clone


def test_ac129_an_empty_undeclared_ledgers_prefix_refuses_the_staged_switch(world):
    _, clone = idle_removed(world)
    world.write_config(clone, registries(adr_on("IDL")))
    world.git(clone, "add", ".tessera/registries.toml")
    assert staged_codes(world, clone) == (1, [("E-CONVERGE-PREFIX", "registries.adr.prefix")])


def test_ac129_an_empty_undeclared_ledgers_prefix_refuses_converge_and_mint(world):
    remote, clone = idle_removed(world)
    pushed(world, clone, registries(adr_on("IDL")), "adr takes IDL")
    before = every_ref(world, remote, clone)
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refusal(world.tessr(clone, *argv), "registries.adr.prefix", IDLE_GUARD, IDLE_NEXT)
        assert every_ref(world, remote, clone) == before, f"{argv}: a refused switch wrote a Ledger"


def test_ac129_the_purged_empty_ledger_frees_its_prefix_and_leaves_no_floor(world):
    remote, clone = idle_removed(world)
    pushed(world, clone, registries(adr_on("IDL")), "adr takes IDL")
    plan = world.tessr(clone, "ledger", "purge", "idle", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    purged = world.tessr(clone, "ledger", "purge", "idle", "--confirm", "idle", "--digest", plan.json()["digest"], "--json")
    assert purged.code == 0, purged.out + purged.err
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert [(action["action"], action["registry"]) for action in converged.json()["actions"]] == [
        ("record-prefix", "adr")], converged.out
    assert "refs/tessera/floor/IDL" not in world.remote_refs(remote), world.remote_refs(remote)
    assert "refs/tessera/floor/IDL" not in refs(world, clone), refs(world, clone)


# -- one prefix, one owner: Ledgers that already record it (ADR-1.2) ------------------------------------------------
#
# Each Ledger of these fixtures is written by this build in a repository of its own, where no other Ledger records its
# prefix, and pushed into the fixture's remote: the state a build before the guard left when two clones' Ledgers met.
# T22 changed how a Ledger is read, not how it is written (`registries/ledger.py` writes as origin/main's does), so
# these are the bytes such a build wrote. Only the op-and-entries clause writes a commit by hand: no build writes a
# Ledger whose `entries` and `op` disagree.

NOTE = "docs/note.md"
"""The file citing `IDL-1`, as the criterion names it."""
EMPTY_KEYS = [pytest.param("idle", id="adr-before-idle"), pytest.param("abeyant", id="abeyant-before-adr")]
"""The inert Ledger's key on either side of `adr` in key order."""
DECLARING_KEYS = [pytest.param("adr", id="declaring-before-idle"), pytest.param("zed", id="declaring-after-idle")]
"""The key of the Registry declaring the shared prefix, on either side of `idle` in key order."""


def ledger_prefixes(world, remote: Path, key: str) -> str | None:
    return world.ledger_file(remote, f"refs/tessera/alloc/{key}", "prefixes")


def one_owner(world, key: str) -> tuple[Path, Path]:
    """`adr` declaring IDL, its Ledger owning IDL (it granted `IDL-1`, cited in `docs/note.md`), and `key`'s empty
    undeclared Ledger recording IDL and owning nothing."""
    y = scratch_ledgers(world, "y", registries(adr_on("IDL")), (("mint", "adr", "First"),))
    x = scratch_ledgers(world, "x", registries(emptied(key, "IDL")))
    remote, clone = transplanted(world, {"docs/adr/IDL-1.md": (y / "docs/adr/IDL-1.md").read_text("utf-8"),
                                         NOTE: "IDL-1 is the first decision.\n"},
                                 registries(adr_on("IDL")), {"adr": y, key: x})
    assert (ledger_prefixes(world, remote, "adr"), ledger_prefixes(world, remote, key)) == ("IDL\n", "IDL\n"), \
        "the premise: two Ledgers record IDL"
    return remote, clone


def no_purge(*results) -> None:
    for result in results:
        assert "tessr ledger purge" not in result.out + result.err, f"a message of these clauses names purge: {result.err}"


def findings(world, clone: Path, tree: str) -> list[tuple[str, str]]:
    checked = world.tessr(clone, "check", "--tree", tree, "--json")
    return [(error["code"], error["location"]) for error in checked.json().get("errors", [])]


def resolved(world, clone: Path, address: str) -> tuple[str, str | None]:
    result = world.tessr(clone, "resolve", address, "--json")
    payload = result.json()
    return (payload["state"], payload.get("path")) if result.code == 0 else (payload["error"]["code"], None)


@pytest.mark.parametrize("key", EMPTY_KEYS)
def test_ac129_a_registry_keeps_the_prefix_its_own_ledger_owns(world, key):
    """`converge` and `mint adr` accept `adr`, whose Ledger owns IDL, beside the inert Ledger that only records it."""
    remote, clone = one_owner(world, key)
    before = world.remote_refs(remote)
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.err
    assert world.remote_refs(remote) == before, "accepting adr wrote a Ledger"
    minted = world.tessr(clone, "mint", "adr", "Second", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "IDL-2"), minted.out + minted.err
    no_purge(converged, minted)


@pytest.mark.parametrize("key", EMPTY_KEYS)
def test_ac129_the_inert_ledger_declared_again_under_idx_is_accepted_and_adn_rewrites_once(world, key):
    """Declared again under IDX, `key` passes `check --tree staged`; landed, `converge`, `mint key` (`IDX-1`) and `mint
    adr` exit 0, and `IDL-1` resolves as `adr`'s. With `adr` then switched to ADN, `IDL-1` is `E-CITE-STALE` with the
    one rewrite `ADN-1`, a former prefix of `adr` alone, and `key` minting `IDX-2` changes no verdict."""
    remote, clone = one_owner(world, key)
    again = registries(adr_on("IDL"), emptied(key, "IDX"))
    world.write_config(clone, again)
    world.git(clone, "add", ".tessera/registries.toml")
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert staged.code == 0, staged.err
    pushed(world, clone, again, f"{key} declared again under IDX")
    converged = world.tessr(clone, "setup", "converge")
    minted = world.tessr(clone, "mint", key, "First", "--json")
    adr = world.tessr(clone, "mint", "adr", "Second", "--json")
    assert (converged.code, minted.code, adr.code) == (0, 0, 0), converged.err + minted.out + adr.out
    assert minted.json()["id"] == "IDX-1", minted.out
    assert resolved(world, clone, "IDL-1") == ("bound", "docs/adr/IDL-1.md"), "IDL-1 resolves as adr's"
    world.commit_all(clone, "IDX-1 and IDL-2")
    world.git(clone, "push", "-q", "origin", "main")

    pushed(world, clone, registries(adr_on("ADN"), emptied(key, "IDX")), "adr takes ADN")
    switched = world.tessr(clone, "setup", "converge")
    assert switched.code == 0, switched.err
    found = findings(world, clone, "default")
    assert ("E-CITE-STALE", f"{NOTE}:1:1") in found, found
    rewrites = {error["location"]: error["rewrites"] for error in offered(world, clone)}
    assert [rewrite["new"] for rewrite in rewrites[f"{NOTE}:1:1"]] == ["ADN-1"], "the one rewrite, adr's"
    later = world.tessr(clone, "mint", key, "Second", "--json")
    assert (later.code, later.json()["id"]) == (0, "IDX-2"), later.out
    assert findings(world, clone, "default") == found, "the inert Ledger minting changed a verdict"
    no_purge(staged, converged, minted, adr, switched, later)


@pytest.mark.parametrize("key", EMPTY_KEYS)
def test_ac129_declaring_the_inert_ledger_again_under_the_shared_prefix_is_a_configuration_error(world, key):
    """Declared again under IDL itself, beside `adr` declaring it: `E-CONFIG-SEMANTIC`, two registries with one prefix,
    before any Ledger is read. `fresh` is a clone that holds no Ledger at all, so a check that read one would name it
    missing (`E-CHECK-LEDGER`). The criterion names the code alone, so its location is not pinned."""
    remote, clone = one_owner(world, key)
    again = registries(adr_on("IDL"), emptied(key, "IDL"))
    fresh = world.clone(remote, "fresh")
    assert refs(world, fresh) == "", "the premise: the clone holds no Ledger"
    for repo in (fresh, clone):
        world.write_config(repo, again)
        world.git(repo, "add", ".tessera/registries.toml")
        code, found = staged_codes(world, repo)
        assert (code, [error for error, _ in found]) == (1, ["E-CONFIG-SEMANTIC"]), (repo.name, found)
    pushed(world, clone, again, f"{key} declared again under IDL")
    before = every_ref(world, remote, clone)
    refused = world.tessr(clone, "setup", "converge", "--json")
    errors = refused.error() if isinstance(refused.error(), list) else [refused.error()]
    assert (refused.code, [error["code"] for error in errors]) == (1, ["E-CONFIG-SEMANTIC"]), refused.out
    assert every_ref(world, remote, clone) == before, "a refused configuration wrote a Ledger"


def two_owners(world, declaring: str) -> tuple[Path, Path]:
    """`idle`'s Ledger owning IDL (it granted `IDL-1` and `IDL-2`, both retired) and `declaring`'s owning IDL too (it
    granted `IDL-1`), both written alone; the fixture's `main` declaring `declaring` under IDL and `idle` under IDX,
    `docs/note.md` citing `IDL-1` and `IDL-2`."""
    x = scratch_ledgers(world, "x", registries(emptied("idle", "IDL")),
                        (("mint", "idle", "One"), ("mint", "idle", "Two"), ("retire", "--now", "IDL-1", "--reason", "gone"),
                         ("retire", "--now", "IDL-2", "--reason", "gone")))
    y = scratch_ledgers(world, "y", registries(emptied(declaring, "IDL")), (("mint", declaring, "One"),))
    page = f"docs/{declaring}/IDL-1.md"
    return transplanted(world, {page: (y / page).read_text("utf-8"), NOTE: "see IDL-1 and IDL-2\n"},
                        registries(emptied(declaring, "IDL"), emptied("idle", "IDX")), {"idle": x, declaring: y})


def prefix_refusals(result) -> list[tuple[str, str]]:
    """Each `E-CONVERGE-PREFIX` a `--json` answer carries, by location and message, whether it refused or judged."""
    payload = result.json()
    found = payload.get("errors") or ([payload["error"]] if "error" in payload else [])
    return [(error["location"], error["message"]) for error in found if error["code"] == "E-CONVERGE-PREFIX"]


TWO_OWNERS = "the prefix IDL names numbers granted by two ledgers, refs/tessera/alloc/{0} and refs/tessera/alloc/{1}"
TWO_OWNERS_NEXT = "declare {0} under another prefix, then rewrite each IDL token to the id it means"


def two_owner_message(declaring: str) -> str:
    return TWO_OWNERS.format(*sorted((declaring, "idle")))


@pytest.mark.parametrize("declaring", DECLARING_KEYS)
def test_ac129_two_owners_refuse_the_registry_that_declares_the_prefix_alone(world, declaring):
    """With `declaring` declaring IDL: `check --tree staged` and, once landed, `converge`, `mint <declaring>` and `mint
    idle` exit 1 with one `E-CONVERGE-PREFIX`, at `registries.<declaring>.prefix` alone, and write no Ledger; each
    `IDL-<n>` token is read as `declaring`'s, `IDL-1` resolving and `IDL-2` `E-CITE-UNKNOWN`, never stale, and
    `tessr fix --plan` plans no rewrite of either. `check` gives the same refusal on the default branch and HEAD."""
    remote, clone = two_owners(world, declaring)
    location = f"registries.{declaring}.prefix"
    write_lf(clone / "docs/touched.md", "A staged change.\n")
    world.git(clone, "add", "docs/touched.md")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert staged.code == 1, staged.out
    assert prefix_refusals(staged) == [(location, two_owner_message(declaring))], staged.out
    tokens = [(error["code"], error["location"]) for error in staged.json()["errors"]
              if error["location"].startswith(NOTE)]
    assert tokens == [("E-CITE-UNKNOWN", f"{NOTE}:1:15")], f"IDL-1 resolves, IDL-2 is unknown: {tokens}"
    world.commit_all(clone, "a staged change")
    world.git(clone, "push", "-q", "origin", "main")
    before = every_ref(world, remote, clone)
    results = []
    for argv in (("setup", "converge",), ("mint", declaring, "Two"), ("mint", "idle", "Three")):
        result = world.tessr(clone, *argv, "--json")
        results.append(result)
        assert (result.code, [where for where, _ in prefix_refusals(result)]) == (1, [location]), f"{argv}: {result.out}"
        assert every_ref(world, remote, clone) == before, f"{argv}: a refused command wrote a Ledger"
    assert prefix_refusals(results[0]) == prefix_refusals(staged), "check and convergence disagree"
    for tree in ("default", "HEAD"):
        judged = world.tessr(clone, "check", "--tree", tree, "--json")
        assert (judged.code, prefix_refusals(judged)) == (1, prefix_refusals(staged)), f"--tree {tree}: {judged.out}"
    offers = offered(world, clone)
    assert all(error["rewrites"] == [] for error in offers if error["location"].startswith(NOTE)), offers
    no_purge(*results, world.tessr(clone, "check", "--tree", "default"))


def stale_tokens(world, clone: Path) -> dict[str, tuple[str, str]]:
    """Each `E-CITE-STALE` of `docs/note.md` on the default branch: its location, and its message and `next:`."""
    checked = world.tessr(clone, "check", "--tree", "default", "--json")
    return {error["location"]: (error["message"], error["next"]) for error in checked.json()["errors"]
            if error["code"] == "E-CITE-STALE" and error["location"].startswith(NOTE)}


@pytest.mark.parametrize("declaring", DECLARING_KEYS)
def test_ac129_two_owners_neither_declaring_the_prefix_offer_both_rewrites_and_plan_none(world, declaring):
    """With `declaring` switched to ADN: the configuration passes `check --tree staged` with no prefix refusal and
    `converge`; each `IDL-<n>` token is `E-CITE-STALE` naming both rewrites, `ADN-<n>` and `IDX-<n>`, and `tessr fix
    --plan` plans none of them; `resolve` and `brief` of `IDL-1` exit 1 with `E-RESOLVE-ADDRESS`. With `idle`
    withdrawn instead, each token names `ADN-<n>` and no `IDX-<n>`."""
    remote, clone = two_owners(world, declaring)
    switched = registries(emptied(declaring, "ADN"), emptied("idle", "IDX"))
    world.write_config(clone, switched)
    world.git(clone, "add", ".tessera/registries.toml")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert prefix_refusals(staged) == [], staged.out
    pushed(world, clone, switched, f"{declaring} takes ADN")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0 and prefix_refusals(converged) == [], converged.out
    tokens = stale_tokens(world, clone)
    assert sorted(tokens) == [f"{NOTE}:1:15", f"{NOTE}:1:5"], tokens
    for at, n in ((f"{NOTE}:1:5", 1), (f"{NOTE}:1:15", 2)):
        assert f"ADN-{n}" in tokens[at][1] and f"IDX-{n}" in tokens[at][1], tokens[at]
    offers = offered(world, clone)
    assert all(error["rewrites"] == [] for error in offers if error["location"].startswith(NOTE)), offers
    for verb in ("resolve", "brief"):
        answered = world.tessr(clone, verb, "IDL-1", "--json")
        assert (answered.code, answered.error()["code"]) == (1, "E-RESOLVE-ADDRESS"), answered.out
    results = [converged, world.tessr(clone, "check", "--tree", "default"), world.tessr(clone, "resolve", "IDL-1")]

    pushed(world, clone, registries(emptied(declaring, "ADN")), "idle withdrawn")
    withdrawn = world.tessr(clone, "setup", "converge", "--json")
    assert withdrawn.code == 0 and prefix_refusals(withdrawn) == [], withdrawn.out
    tokens = stale_tokens(world, clone)
    for at, n in ((f"{NOTE}:1:5", 1), (f"{NOTE}:1:15", 2)):
        assert f"ADN-{n}" in tokens[at][1] and f"IDX-{n}" not in tokens[at][1], tokens[at]
    no_purge(*results, withdrawn, world.tessr(clone, "check", "--tree", "default"), world.tessr(clone, "resolve", "IDL-1"))


def committed_by_hand(world, clone: Path, key: str, files: dict[str, str], message: str) -> None:
    """A commit on `key`'s Ledger, its head's tree with `files` written over it, pushed to `origin`: a Ledger no build
    writes, for the one clause about one."""
    fetched = f"refs/tessera/fetched/origin/{key}"
    head = world.git(clone, "rev-parse", fetched)
    blobs = {name: plumbing(world, clone, ["hash-object", "-w", "--stdin"], text) for name, text in files.items()}
    kept = [line for line in world.git(clone, "ls-tree", fetched).splitlines() if line.split("\t")[1] not in blobs]
    listing = "\n".join(kept + [f"100644 blob {blob}\t{name}" for name, blob in blobs.items()]) + "\n"
    tree = plumbing(world, clone, ["mktree"], listing)
    commit = plumbing(world, clone, ["commit-tree", tree, "-p", head, "-m", message], "")
    world.git(clone, "push", "-q", "origin", f"{commit}:refs/tessera/alloc/{key}")
    world.git(clone, "fetch", "-q", "origin", *VIEW)


@pytest.mark.parametrize("said", ["entries-only", "op-only"])
def test_ac129_ownership_reads_the_op_lines_when_entries_disagree(world, said):
    """`idle`'s inert Ledger gains one commit by hand. `entries-only`: its `entries` claims `adr`'s row under IDL,
    retired so that `idle` may stay withdrawn, and its `op` records no number, so it owns nothing and `adr` is accepted. `op-only`: its `op` reads `mint 1 Hand` and
    its `entries` holds no row, so it owns IDL beside `adr` and `adr` is refused."""
    remote, clone = one_owner(world, "idle")
    if said == "entries-only":
        row = world.ledger_file(clone, "refs/tessera/fetched/origin/adr", "entries")
        assert row and row.startswith("1\t"), f"the premise: adr's Ledger holds its row: {row!r}"
        claimed = row.replace("\tactive\t", "\tretired\t", 1)
        committed_by_hand(world, clone, "idle", {"entries": claimed, "op": "granted\n"}, "entries without op")
    else:
        committed_by_hand(world, clone, "idle", {"op": "mint 1 Hand\n"}, "op without entries")
    converged = world.tessr(clone, "setup", "converge", "--json")
    if said == "entries-only":
        assert converged.code == 0, f"judged by op, idle owns nothing: {converged.out}"
    else:
        assert (converged.code, prefix_refusals(converged)) == (1, [("registries.adr.prefix",
                                                                     two_owner_message("adr"))]), converged.out


GRANTED_ITS_IDS = ("the prefix IDL is recorded by the registry idle, no longer declared, whose ledger "
                   "refs/tessera/alloc/idle granted its ids")
def idle_renamed_then_removed(world) -> tuple[Path, Path]:
    """`idle` converged under IDL, then under IDM, which writes its Ledger's second commit and no row, then removed."""
    remote = world.seeded_remote(registries(ADR_DECLARATION, emptied("idle", "IDL")))
    clone = world.clone(remote, "acme")
    assert world.tessr(clone, "setup", "converge").code == 0
    pushed(world, clone, registries(ADR_DECLARATION, emptied("idle", "IDM")), "idle takes IDM")
    stamped = world.tessr(clone, "setup", "converge")
    assert stamped.code == 0, stamped.err
    pushed(world, clone, registries(ADR_DECLARATION), "remove idle")
    assert world.tessr(clone, "setup", "converge").code == 0
    return remote, clone


@pytest.mark.parametrize("fact", ["fetched-reset", "local-reset", "second-commit"])
def test_ac129_an_empty_ledger_granted_its_ids_once_any_fact_purge_floors_on_holds(world, fact):
    """Item 3 of T22, the boundary of `granted no number`: `idle`'s undeclared Ledger holds no row, and one of the facts
    held in refs by which `tessr ledger purge` would leave a floor: a `refs/tessera/reset/idle/1` ref on the remote, seen in
    the clone's view; the same ref in the clone alone; or a commit beyond its first. The switch of `adr` onto IDL
    then reads `granted its ids`, by `converge` and by `mint adr`, and writes no ref; without any of them, the
    tests above read `granted no number`."""
    if fact == "second-commit":
        remote, clone = idle_renamed_then_removed(world)
    else:
        remote, clone = idle_removed(world)
    head = world.git(clone, "rev-parse", "refs/tessera/fetched/origin/idle")
    assert world.git(clone, "rev-list", "--count", head) == ("2" if fact == "second-commit" else "1"), \
        "the premise: the number of commits the Ledger holds"
    assert "\t" not in (world.ledger_file(remote, "refs/tessera/alloc/idle", "entries") or ""), "the premise: no row"
    if fact == "fetched-reset":
        world.git(clone, "push", "-q", "origin", f"{head}:refs/tessera/reset/idle/1")
    elif fact == "local-reset":
        world.git(clone, "update-ref", "refs/tessera/reset/idle/1", head)
    pushed(world, clone, registries(adr_on("IDL")), "adr takes IDL")
    world.git(clone, "fetch", "-q", "origin", *VIEW)
    before = every_ref(world, remote, clone)
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refusal(world.tessr(clone, *argv), "registries.adr.prefix", GRANTED_ITS_IDS, IDLE_NEXT)
        assert every_ref(world, remote, clone) == before, f"{argv}: a refused switch wrote a Ledger"
    if fact == "fetched-reset":
        plan = world.tessr(clone, "ledger", "purge", "idle", "--plan", "--json")
        assert plan.code == 0, plan.out + plan.err
        assert (plan.json()["granted"], [floor["prefix"] for floor in plan.json()["floors"]]) == (True, ["IDL"]), \
            "purge reads the same fact and plans a floor"

# -- one prefix, one owner: the texts as AC-129 writes them (2026-11-11) ---------------------------------------------

def test_ac129_two_owner_texts_as_the_criterion_writes_them(world):
    """`adr` and `idle`, both owning IDL. Declaring IDL: the refusal's `next:`. Switched to ADN: the token's message,
    `expected` and `next:`, and `resolve`'s and `brief`'s `E-RESOLVE-ADDRESS`, each `next:` naming its own verb. `idle`
    withdrawn: the token's `next:` and `resolve`'s name what the withdrawn registry's id calls for. Every text is
    compared, and every difference reported at once."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    def holds(what: str, found: str, part: str) -> None:
        if part not in found:
            differ.append(f"{what}: {part!r} not in {found!r}")

    remote, clone = two_owners(world, "adr")
    refused = world.tessr(clone, "setup", "converge", "--json").error()
    same("the refusal's message", refused["message"], two_owner_message("adr"))
    same("the refusal's next", refused["next"], TWO_OWNERS_NEXT.format("adr"))

    pushed(world, clone, registries(emptied("adr", "ADN"), emptied("idle", "IDX")), "adr takes ADN")
    assert world.tessr(clone, "setup", "converge").code == 0
    checked = world.tessr(clone, "check", "--tree", "default", "--json").json()
    token = next(error for error in checked["errors"] if error["location"] == f"{NOTE}:1:5")
    same("the token's code", token["code"], "E-CITE-STALE")
    same("the token's message", token["message"], "IDL-1 is written in IDL, under which two ledgers granted numbers, "
         "refs/tessera/alloc/adr and refs/tessera/alloc/idle")
    same("the token's expected", token["expected"], "ADN-1 or IDX-1")
    same("the token's next", token["next"], "rewrite it as ADN-1 if it means that of registry adr; or rewrite it as "
         "IDX-1 if it means that of registry idle")
    for verb in ("resolve", "brief"):
        answered = world.tessr(clone, verb, "IDL-1", "--json")
        error = answered.error()
        same(f"{verb}'s exit and code", (answered.code, error["code"]), (1, "E-RESOLVE-ADDRESS"))
        same(f"{verb}'s message", error["message"], "the address does not resolve as written (IDL is a former prefix "
             "under which the ledgers of registries adr and idle granted numbers)")
        same(f"{verb}'s next", error["next"], f"tessr {verb} ADN-1 if it means that of registry adr; or tessr {verb} "
             "IDX-1 if it means that of registry idle")

    pushed(world, clone, registries(emptied("adr", "ADN")), "idle withdrawn")
    assert world.tessr(clone, "setup", "converge").code == 0
    checked = world.tessr(clone, "check", "--tree", "default", "--json").json()
    for at, n in ((f"{NOTE}:1:5", 1), (f"{NOTE}:1:15", 2)):
        token = next(error for error in checked["errors"] if error["location"] == at)
        holds(f"the withdrawn case's token {n} next", token["next"], f"ADN-{n}")
        holds(f"the withdrawn case's token {n} next", token["next"],
              f"write it as code if it means IDL-{n} of registry idle, no longer declared")
    error = world.tessr(clone, "resolve", "IDL-1", "--json").error()
    holds("the withdrawn case's resolve next", error["next"], "none if it means IDL-1 of registry idle, no longer declared")
    assert not differ, "\n".join(differ)
