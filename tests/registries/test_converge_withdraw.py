"""Withdrawing a fully retired registry (UGD-17's `prefixes` record, DEC-1.2; RUL-103): AC-129.

A refusal's `next:` names the declaration to restore by its table: `[registries.<key>]` for a registry,
`[global]` for the global registry, its `key` named when it is not the default (`global.key`); a withdrawn
ledger that gave numbers keeps its prefix for ever (ADR-1.2). The global registry's cases use
the prefix `LEX`, which this repository does not declare.

One prefix, one Ledger (ADR-1.2, ADR-1.3): an undeclared Ledger guards its prefix when it gave a number. Those cases run on a clone of a scratch
bare remote, as a person's clone stands, with the prefixes `IDL` and `IDX`, which this repository does not declare. The
state in which two Ledgers record one prefix is one the guard now forbids, so it is built by hand: `adr`'s Ledger is
given the commit an earlier convergence wrote when `adr` took the prefix of the removed empty `idle` (op `prefix IDL`),
with a fixed minter, and pushed. Determinism: every file, prefix and key is fixed; no clock is read."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.scratch import VIEW, scratch_ledgers, transplanted
from support.world import local_repo_with, run_bounded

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
schema = 15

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
    # refs: AC-129, AC-draft-bcc7b7-3
    """Declared again for another folder, with another title."""
    repo = plan_repo(world, "resume")
    retire(world, repo, 1, 2, 3)
    withdraw(world, repo)
    assert world.tessr(repo, "setup", "converge").code == 0
    for path in (repo / "docs/plan").glob("*.md"):
        path.unlink()
    declare(world, repo, registries(ADR_DECLARATION, PLAN_DECLARATION.replace('"Plans"', '"Roadmaps"').replace("docs/plan", "docs/roadmap")),
            "plan again, elsewhere")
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
def test_ug5_2_the_withdrawn_global_registrys_prefix_names_its_table(world, key):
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
    world.write_config(clone, registries_text)
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")


def every_ref(world, remote: Path, clone: Path) -> tuple[dict[str, str], str]:
    return world.remote_refs(remote), refs(world, clone)


def refusal(result, location: str, message: str, next_text: str, afar: str | None = None) -> None:
    """Exit 1 with one `E-CONVERGE-PREFIX` at `location`, its message `message` and its `next:` `next_text`, as a person
    reads them. `afar`: the refused registry when the command's arguments do not name it, whose message then starts
    `while converging registry <afar> (not among your arguments): `."""
    assert (result.code, codes(result)) == (1, ["E-CONVERGE-PREFIX"]), result.err
    lines = [line for line in result.err.splitlines() if SHAPE.match(line)]
    context = "" if afar is None else f"while converging registry {afar} (not among your arguments): "
    assert lines[0].startswith(f"tessr: error[E-CONVERGE-PREFIX]: {location}: {context}{message}; expected "), \
        result.err
    assert next_line(result) == f"  next: {next_text}", result.err


def staged_codes(world, clone: Path) -> tuple[int, list[tuple[str, str]]]:
    checked = world.tessr(clone, "check", "--tree", "staged", "--json")
    return checked.code, [(error["code"], error["location"]) for error in checked.json().get("errors", [])]


IDLE_NEXT = "if it is that registry: declare it again in [registries.idle]; if not: choose another prefix"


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


@pytest.mark.parametrize("commits", [1, 2])
def test_ac129_an_undeclared_ledger_that_gave_no_number_guards_no_prefix(world, commits):
    """A Ledger of two commits gave none either: its second records the prefix IDM."""
    remote, clone = (idle_removed if commits == 1 else idle_renamed_then_removed)(world)
    idle = world.remote_refs(remote)["refs/tessera/alloc/idle"]
    assert world.git(remote, "rev-list", "--count", idle) == str(commits), "the premise: the number of commits it holds"
    world.write_config(clone, registries(adr_on("IDL")))
    world.git(clone, "add", ".tessera/registries.toml")
    assert staged_codes(world, clone) == (0, [])
    pushed(world, clone, registries(adr_on("IDL")), "adr takes IDL")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert [(action["action"], action["registry"]) for action in converged.json()["actions"]] == [
        ("record-prefix", "adr")], converged.out
    minted = world.tessr(clone, "mint", "adr", "Second", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "IDL-1"), minted.out + minted.err
    assert world.remote_refs(remote)["refs/tessera/alloc/idle"] == idle, "the empty Ledger stands as it was"


# -- one prefix, one owner: Ledgers that already record it (ADR-1.2) ------------------------------------------------
#
# Each Ledger of these fixtures is written by this build in a repository of its own, where no other Ledger records its
# prefix, and pushed into the fixture's remote: the state a build before the guard left when two clones' Ledgers met.
# T22 changed how a Ledger is read, not how it is written (`registries/ledger.py` writes as origin/main's does), so
# these are the bytes such a build wrote.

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


@pytest.mark.parametrize("key", EMPTY_KEYS)
def test_ac129_the_inert_ledger_declared_again_under_idx_is_accepted(world, key):
    """Declared again under IDX, `key` passes `check --tree staged`; landed, `converge`, `mint key` (`IDX-1`) and `mint
    adr` exit 0, and `IDL-1` resolves as `adr`'s."""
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


@pytest.mark.parametrize("declaring", DECLARING_KEYS)
def test_ac129_two_ledgers_that_each_gave_a_number_under_a_prefix_leave_it_to_the_one_declared(world, declaring):
    """`idle`'s Ledger gave IDL-1, an active row whose document is nowhere, and so did `declaring`'s. `declaring` alone is
    declared, then `idle` beside it under IDX: nothing is refused, and each gives its next number."""
    x = scratch_ledgers(world, "x", registries(emptied("idle", "IDL")), (("mint", "idle", "One"),))
    y = scratch_ledgers(world, "y", registries(emptied(declaring, "IDL")), (("mint", declaring, "One"),))
    page = f"docs/{declaring}/IDL-1.md"
    _, clone = transplanted(world, {page: (y / page).read_text("utf-8"), NOTE: "see IDL-1\n"},
                            registries(emptied(declaring, "IDL")), {"idle": x, declaring: y})
    for tables, given in ((registries(emptied(declaring, "IDL")), {declaring: "IDL-2"}),
                          (registries(emptied(declaring, "IDL"), emptied("idle", "IDX")), {declaring: "IDL-3", "idle": "IDX-2"})):
        if "idle" in given:
            pushed(world, clone, tables, "idle declared again under IDX")
        assert findings(world, clone, "HEAD") == []
        assert resolved(world, clone, "IDL-1") == ("bound", page)
        converged = world.tessr(clone, "setup", "converge")
        assert converged.code == 0, converged.err
        for key, entry in given.items():
            minted = world.tessr(clone, "mint", key, "Another", "--json")
            assert (minted.code, minted.json()["id"]) == (0, entry), minted.out + minted.err


def prefix_refusals(result) -> list[tuple[str, str]]:
    """Each `E-CONVERGE-PREFIX` a `--json` answer carries, by location and message, whether it refused or judged."""
    payload = result.json()
    found = payload.get("errors") or ([payload["error"]] if "error" in payload else [])
    return [(error["location"], error["message"]) for error in found if error["code"] == "E-CONVERGE-PREFIX"]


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


@pytest.mark.parametrize("fact", ["fetched-reset", "local-reset"])
def test_ac129_an_empty_ledger_granted_its_ids_once_any_fact_says_so(world, fact):
    """The boundary of a Ledger that gave no number: `idle`'s undeclared Ledger holds no row, and a reset of it, which may
    have joined one that gave some: a `refs/tessera/reset/idle/1` ref on the remote, seen in the clone's view, or the same ref
    in the clone alone. Without either the switch is accepted, as the test above shows."""
    remote, clone = idle_removed(world)
    head = world.git(clone, "rev-parse", "refs/tessera/fetched/origin/idle")
    assert world.git(clone, "rev-list", "--count", head) == "1", "the premise: the number of commits the Ledger holds"
    assert "\t" not in (world.ledger_file(remote, "refs/tessera/alloc/idle", "entries") or ""), "the premise: no row"
    if fact == "fetched-reset":
        world.git(clone, "push", "-q", "origin", f"{head}:refs/tessera/reset/idle/1")
    else:
        world.git(clone, "update-ref", "refs/tessera/reset/idle/1", head)
    pushed(world, clone, registries(adr_on("IDL")), "adr takes IDL")
    world.git(clone, "fetch", "-q", "origin", *VIEW)
    before = every_ref(world, remote, clone)
    for tree in ("staged", "default"):
        judged = world.tessr(clone, "check", "--tree", tree, "--json")
        assert prefix_refusals(judged) == [("registries.adr.prefix", GRANTED_ITS_IDS)], f"{tree}: {judged.out}"
    for argv in (("setup", "converge",), ("mint", "adr", "Second")):
        refusal(world.tessr(clone, *argv), "registries.adr.prefix", GRANTED_ITS_IDS, IDLE_NEXT)
        assert every_ref(world, remote, clone) == before, f"{argv}: a refused switch wrote a Ledger"
