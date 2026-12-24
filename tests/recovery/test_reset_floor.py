"""The floor of a reset, and what its plan says is released (ADR-13.2): `counter_start` raised after the first mint, a
`--floor` that raises nothing, a number that an earlier reset released, and a ref forced to another history between the
listing of a plan and its fetch, for a reset and for a purge. The last case is a trace that the model
`models/number-endings` finds: a reset planned in a clone that is behind a purge."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.endings import done, git, granted, minted, pulled, purged, pushes_named, started
from support.endings import land as declare
from support.landed import DEC, HEAD, config, land, landed_repo, ran
from support.recovery import diff_state, git_state
from support.world import World, command_shim, path_first, run_bounded

ALLOC = "refs/tessera/alloc/dec"
OTHER = DEC.split("[registries.dec.document]")[0].replace("dec", "job").replace("DEC", "JOB")


def reset_plan(world: World, repo: Path, *options: str) -> dict:
    return ran(world.tessr(repo, "ledger", "reset", "dec", "--plan", *options, "--json")).json()


def reset(world: World, repo: Path, *options: str) -> None:
    ran(world.tessr(repo, "ledger", "reset", "dec", *options, "--confirm", "dec", "--digest",
                    reset_plan(world, repo, *options)["digest"]))


def test_a_reset_starts_the_numbers_at_a_counter_start_raised_after_the_first_mint(world):
    # refs: AC-624, ADR-13.2
    repo = landed_repo(world)
    text = config(repo).read_text("utf-8")
    land(world, repo, {".tessera/registries.toml": text.replace("counter_start = 1", "counter_start = 100")})
    assert ran(world.tessr(repo, "mint", "dec", "Three", "--json")).json()["id"] == "DEC-3", "a mint reads the Ledger"
    land(world, repo)
    lines = ran(world.tessr(repo, "ledger", "reset", "dec", "--plan")).out.splitlines()
    assert "floor 99 (set by counter_start)" in lines, "\n".join(lines)
    reset(world, repo)
    assert ran(world.tessr(repo, "mint", "dec", "Hundred", "--json")).json()["id"] == "DEC-100"


def test_a_floor_of_zero_changes_nothing_and_one_below_it_is_a_usage_error(world):
    # refs: AC-624, ADR-13.2
    repo = landed_repo(world)

    def lines(*options: str) -> list[str]:
        text = ran(world.tessr(repo, "ledger", "reset", "dec", "--plan", *options)).out
        return [line for line in text.splitlines() if not line.lstrip().startswith(("W5 ", "digest "))]

    plain = lines()
    assert "floor 2 (set by W1)" in plain, plain
    assert lines("--floor", "0") == plain
    below = world.tessr(repo, "ledger", "reset", "dec", "--plan", "--floor", "-1", "--json")
    assert below.code != 0 and below.error()["code"] == "E-CLI-USAGE", below.out + below.err


def test_a_number_is_released_by_one_reset_alone(world):
    # refs: AC-624, ADR-13.2
    repo = landed_repo(world)
    land(world, repo, {"docs/dec/loose.md": "# Loose\n"})
    assert "DEC-3" in ran(world.tessr(repo, "adopt", "docs/dec/loose.md")).out
    first = reset_plan(world, repo)
    assert [item["id"] for item in first["released"]] == ["DEC-3"], "the control: the first reset releases it"
    reset(world, repo)
    lines = ran(world.tessr(repo, "ledger", "reset", "dec", "--plan")).out.splitlines()
    assert "released 0" in lines and "already released, unchanged: DEC-3" in lines, "\n".join(lines)
    second = reset_plan(world, repo)
    assert (second["released"], second["already_released"]) == ([], ["DEC-3"]), second
    reset(world, repo, "--floor", "10")
    remote = world.root / "remote.git"
    assert world.ledger_file(remote, ALLOC, "epoch") == "2\n", "the control: a second epoch landed"
    ops = world.ledger_file(remote, ALLOC, "op").splitlines()
    assert "reset 2" in ops and not [op for op in ops if op.startswith("release ")], ops
    assert (world.ledger_file(remote, "refs/tessera/reset/dec/1", "op") or "").count("release 3\n") == 1


def forced_before_the_fetch(world: World, remote: Path, commit: str) -> dict[str, str]:
    """An environment whose `git` moves the remote's ref to `commit` once, between a listing of `ALLOC` and the next
    fetch that names it. The engine must start in it."""
    listed, forced = world.root / "listed", world.root / "forced"
    program = str(Path(run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8",
                                   check=True).stdout.strip()) / "git")
    shim = command_shim(world.root / "forcing", "git", f"""import os, subprocess, sys
argv = sys.argv[1:]
listed, forced = {str(listed)!r}, {str(forced)!r}
if "fetch" in argv and {ALLOC!r} in argv and os.path.exists(listed) and not os.path.exists(forced):
    subprocess.run([{program!r}, "-C", {str(remote)!r}, "update-ref", {ALLOC!r}, {commit!r}], check=True)
    open(forced, "w").close()
if "ls-remote" in argv and {ALLOC!r} in argv:
    open(listed, "w").close()
sys.exit(subprocess.run([{program!r}, *argv]).returncode)
""")
    return {"PATH": path_first(shim.parent, world.env["PATH"])}


@pytest.mark.parametrize("button, code", [("reset", "E-RESET-MOVED"), ("purge", "E-PURGE-MOVED")])
def test_a_ref_forced_between_the_listing_and_the_fetch_is_planned_again(world, button, code):
    # refs: AC-624, ADR-13.2
    author = landed_repo(world, HEAD + DEC + OTHER)
    remote = world.root / "remote.git"
    if button == "purge":
        for entry in ("DEC-1", "DEC-2"):
            ran(world.tessr(author, "retire", entry, "--now", "--force"))
        land(world, author, {".tessera/registries.toml": HEAD + OTHER + '\n[allocator]\nremote = "origin"\n'})
    reader = world.root / "reader"
    world.git(world.root, "clone", "-q", remote.as_uri(), str(reader))  # a clone by path holds every object already
    world.clones.append(reader)
    listed = world.remote_refs(remote)[ALLOC]
    other = world.git(remote, "commit-tree", world.git(remote, "rev-parse", f"{ALLOC}^{{tree}}"), "-m", "another history")
    before = git_state(world, reader, remote)
    ran_plan = world.tessr(reader, "ledger", button, "dec", "--plan", "--json",
                           env=forced_before_the_fetch(world, remote, other))
    assert (world.root / "forced").exists() and world.remote_refs(remote)[ALLOC] == other != listed
    assert ran_plan.code == 1, ran_plan.out + ran_plan.err
    error = ran_plan.error()
    assert (error["code"], error["next"]) == (code, f"plan it again: tessr ledger {button} dec --plan"), error
    world.git(remote, "update-ref", ALLOC, listed)
    changed = diff_state({**before, "runtime": None}, {**git_state(world, reader, remote), "runtime": None})
    assert not changed, changed


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a reset's plan reads no floor, and names the push of a "
                   "head below it")
def test_a_reset_planned_in_a_clone_that_is_behind_a_purge_repeats_no_number(world):
    """ADR-13.2: a floor binds every later declaration of its prefix, so the next mint is above it."""
    remote, a = started(world)
    granted(world, a, "PLN-1")
    b = world.clone(remote, "b")
    done(world.tessr(b, "system", "fetch"), "fetch")
    granted(world, a, "PLN-2")
    declare(world, a, None)
    purged(world, a)
    declare(world, a)
    plan = done(world.tessr(pulled(world, b), "ledger", "reset", "plan", "--plan"), "reset --plan")
    for push in pushes_named(plan.out):
        git(world, b, *push)
    assert minted(world, b, 1) == ["PLN-3"]
