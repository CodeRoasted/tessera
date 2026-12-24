"""AC-381 and AC-382 (ADR-8.2): a tree that repairs a refused configuration, or changes the mode, is judged by the
configuration its rule names, and what fetches for it reads that same configuration: the lazy fetch of a run that
meets a number above the clone's view, and `tessr system fetch`. No refusal of the fetch stands in place of a finding.

The fixture: a bare `origin` whose `main` declares `dec`, holding `DEC-1` and `DEC-2`, and a clone whose view of the
Ledger stops at `DEC-2`; where a test cites `DEC-3`, another clone has since granted it and landed its file, which the
clone pulled. The hooks a clone holds run this checkout through a `tessr` on `PATH` (`shim`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import offline, shim
from support.landed import config, findings, land, landed_repo, ran, write
from support.world import run_bounded, write_lf

CITING = "notes.md"
UNKNOWN, GRANTED = "DEC-88", "DEC-3"
EXPECTED = [("E-CITE-UNKNOWN", f"{CITING}:1:5")]
NOTICE = "tessr: notice[config]: the default branch's configuration is refused (E-CONFIG-SCHEMA at registries.dec.title)"
VIEW = "refs/tessera/fetched/origin/dec"


def broken(valid: str) -> str:
    return valid.replace('title = "Decisions"', "title = 7")


def local(remote: str) -> str:
    """The configuration `remote`, moved to Local mode."""
    out = remote.replace('remote = "origin"', 'remote = ""').replace(
        'name = "landed"\n', 'name = "landed"\ndefault_branch = "main"\n')
    assert out.count('remote = ""') == 1 and out.count("default_branch") == 1, out
    return out


def staged(world, repo: Path, files: dict[str, str]) -> None:
    write(repo, files)
    world.git(repo, "add", "-A")


def clone_before(world, cited: str) -> Path:
    """The clone before its change, its view of the Ledger stopping at `DEC-2`; for a `cited` `DEC-3`, its `main` holds
    that Entry, granted by another clone since."""
    repo = landed_repo(world)
    if cited != GRANTED:
        return repo
    remote = remote_of(world, repo)
    other = world.clone(remote, "other")
    assert ran(world.tessr(other, "mint", "dec", "Three", "--json")).json()["id"] == GRANTED
    land(world, other)
    world.git(repo, "pull", "-q", "--ff-only", "origin", "main")
    assert world.git(repo, "rev-parse", VIEW) != granted(world, repo), "the premise: git pull leaves the Ledger's view"
    return repo


def remote_of(world, repo: Path) -> Path:
    return Path(world.git(repo, "remote", "get-url", "origin"))


def granted(world, repo: Path) -> str:
    """The head of `dec`'s Ledger on the remote."""
    return world.remote_refs(remote_of(world, repo))["refs/tessera/alloc/dec"]


def repairing(world, cited: str) -> Path:
    """The clone, its `main` holding a refused configuration, with the repair staged beside a Citation of `cited`."""
    repo = clone_before(world, cited)
    valid = config(repo).read_text("utf-8")
    land(world, repo, {".tessera/registries.toml": broken(valid)}, "a title that is no string, past the hook")
    staged(world, repo, {".tessera/registries.toml": valid, CITING: f"See {cited}.\n"})
    return repo


def leaving(world, cited: str) -> Path:
    """The clone with the move to Local mode staged beside a Citation of `cited`."""
    repo = clone_before(world, cited)
    staged(world, repo, {".tessera/registries.toml": local(config(repo).read_text("utf-8")),
                         CITING: f"See {cited}.\n"})
    return repo


def judged(world, repo: Path, *argv: str):
    return world.tessr(repo, "check", "--tree", "staged", *argv, "--json")


def committed(world, repo: Path, tmp_path: Path):
    """`git commit` of what is staged, through the hook; the completed commit, its two streams in `stdout`."""
    env = shim(tmp_path)
    ran(world.tessr(repo, "setup", "hooks", env=env))
    done = run_bounded(["git", "commit", "-m", "the change"], cwd=repo, env={**world.env, **env}, capture_output=True,
                       encoding="utf-8")
    done.stdout += done.stderr
    return done


def codes(printed: str) -> list[str]:
    """Each refusal of the output of a commit: its code and location, as `<code>]: <location>`."""
    return [line.removeprefix("tessr: error[") for line in printed.splitlines() if line.startswith("tessr: error[")]


@pytest.mark.parametrize("change", [repairing, leaving])
def test_a_ledger_fetched_before_shows_the_unknown_citation(world, change):
    # refs: AC-381, AC-382
    result = judged(world, change(world, UNKNOWN), "--fetched")
    assert findings(result) == EXPECTED, result.out


@pytest.mark.parametrize("change", [repairing, leaving])
def test_the_lazy_fetch_shows_the_unknown_citation(world, change):
    # refs: AC-381, AC-382
    repo = change(world, UNKNOWN)
    result = judged(world, repo)
    assert findings(result) == EXPECTED, result.out
    if change is repairing:
        assert result.json()["repair"]["code"] == "E-CONFIG-SCHEMA", result.out


def test_a_lazy_fetch_that_fails_leaves_the_repairs_first_judgement(world):
    # refs: AC-381
    repo = repairing(world, UNKNOWN)
    with offline(world, repo):
        result = judged(world, repo)
    assert findings(result) == EXPECTED, result.out
    assert result.json()["repair"]["code"] == "E-CONFIG-SCHEMA", result.out


@pytest.mark.parametrize("fetch", ["succeeds", "fails"])
def test_the_commit_hook_refuses_a_repair_for_its_unknown_citation_alone(world, tmp_path, fetch):
    # refs: AC-381
    repo = repairing(world, UNKNOWN)
    if fetch == "fails":
        with offline(world, repo):
            done = committed(world, repo, tmp_path)
    else:
        done = committed(world, repo, tmp_path)
    refused = codes(done.stdout)
    assert done.returncode != 0 and len(refused) == 1 and refused[0].startswith(
        f"E-CITE-UNKNOWN]: {CITING}:1:5: "), done.stdout
    assert any(line.startswith(NOTICE) for line in done.stdout.splitlines()), done.stdout


@pytest.mark.parametrize("change", [repairing, leaving])
def test_a_number_another_clone_granted_passes(world, change):
    # refs: AC-381, AC-382
    result = judged(world, change(world, GRANTED))
    assert findings(result) == [] and result.code == 0, result.out


def test_the_commit_hook_passes_a_repair_citing_a_number_another_clone_granted(world, tmp_path):
    # refs: AC-381
    done = committed(world, repairing(world, GRANTED), tmp_path)
    assert done.returncode == 0, done.stdout
    assert any(line.startswith(NOTICE) for line in done.stdout.splitlines()), done.stdout


@pytest.mark.parametrize("change", [repairing, leaving])
@pytest.mark.parametrize("where", ["this clone", "a fresh clone"])
def test_system_fetch_brings_the_ledgers_the_change_is_judged_with(world, change, where):
    # refs: AC-381, AC-382
    repo = change(world, GRANTED)
    if where == "a fresh clone":
        fresh = world.clone(remote_of(world, repo), "fresh")
        assert "refs/tessera/" not in world.git(fresh, "for-each-ref", "--format=%(refname)"), "the premise: no Ledger"
        for name in (".tessera/registries.toml", CITING):
            write_lf(fresh / name, (repo / name).read_text("utf-8"))
        world.git(fresh, "add", "-A")
        repo = fresh
    done = world.tessr(repo, "system", "fetch")
    assert done.code == 0, done.out + done.err
    assert world.git(repo, "rev-parse", VIEW) == granted(world, repo), "the view is the remote's Ledger"
    for argv in ((), ("--tree", "staged", "--fetched")):
        result = world.tessr(repo, "check", *argv, "--json")
        assert findings(result) == [] and result.code == 0, (argv, result.out)


def test_system_fetch_during_the_move_to_a_remote_exits_0_and_moves_no_ref(world):
    # refs: AC-382
    remote = config(landed_repo(world)).read_text("utf-8")
    repo = world.repo("moving")
    write(repo, {".tessera/registries.toml": local(remote), "docs/dec/DEC-1.md": "# One\n"})
    world.commit_all(repo, "Local mode")
    ran(world.tessr(repo, "setup", "converge"))
    bare = world.bare("moving.git")
    world.git(repo, "remote", "add", "origin", str(bare))
    world.git(repo, "push", "-q", "origin", "main")
    world.record_default(repo, bare)
    staged(world, repo, {".tessera/registries.toml": remote})
    before = world.git(repo, "for-each-ref")
    done = world.tessr(repo, "system", "fetch")
    assert done.code == 0, done.out + done.err
    assert world.git(repo, "for-each-ref") == before
