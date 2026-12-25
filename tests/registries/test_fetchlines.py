"""AC-320, AC-288, AC-354 and AC-11 (ADR-2.2): `tessr setup hooks` writes the four ledger refspecs into
`remote.<R>.fetch`, so `git fetch` and `git pull` bring the ledgers; `tessr system fetch` and `tessr sync` keep them
right where a clone holds one; `tessr setup clear` removes them; and the High-water mark follows what a command reads
while no command reads a Ledger behind it.

Every scenario is AC-287's fixture (`support.lazy`): a bare remote whose default branch declares `dec`, a minter `B`
that lands DEC-1 to DEC-3, and clones of it. A mark moves on the engine's serial queue after the command answered, so
a test reads the High-water file after `tessr system engine stop`, which that queue serves after every job before it."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from support.lazy import Remote, landed, stale_pair, view
from support.view import ok
from support.world import local_repo_with, run_bounded, write_lf

FOUR = ["+refs/tessera/alloc/*:refs/tessera/fetched/{r}/*", "+refs/tessera/reset/*:refs/tessera/fetched-reset/{r}/*",
        "+refs/tessera/floor/*:refs/tessera/fetched-floor/{r}/*",
        "+refs/tessera/cleared*:refs/tessera/fetched-cleared/{r}*"]
BRANCHES = "+refs/heads/*:refs/remotes/{r}/*"
WROTE = "wrote remote.{r}.fetch: {n}, so git fetch and git pull bring the ledgers"


def four(remote: str = "origin") -> list[str]:
    return [line.format(r=remote) for line in FOUR]


def fetch_values(world, clone: Path, remote: str = "origin") -> list[str]:
    return world.git(clone, "config", "--get-all", f"remote.{remote}.fetch", check=False).splitlines()


def git_run(world, clone: Path, *argv: str) -> subprocess.CompletedProcess:
    """`git <argv>` in `clone`, never raising: a commit the hook refuses exits 1, and the test reads both streams."""
    return run_bounded(["git", *argv], cwd=clone, env=world.env, capture_output=True, encoding="utf-8")


def mark(world, clone: Path, key: str = "dec") -> str | None:
    """The High-water mark of `key` once every queued job of `clone`'s engine has run."""
    world.tessr(clone, "system", "engine", "stop")
    path = clone / ".git/tessera/high-water.json"
    return json.loads(path.read_text("utf-8")).get(key, {}).get("ledger") if path.exists() else None


def unreachable(remote: Path) -> Path:
    """`remote` moved aside, so no clone reaches it; the path to move it back from."""
    away = remote.with_name(remote.name + ".away")
    remote.rename(away)
    return away


def hooked(world, name: str) -> tuple[Remote, Path, Path]:
    """The remote, B, and a clone `name` converged, its hooks and lines written by `tessr setup hooks`."""
    remote, minter, (clone,) = stale_pair(world, name, pull=False)
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    ok(world.tessr(clone, "setup", "hooks"), "setup hooks")
    return remote, minter, clone


# -- AC-320: tessr setup hooks writes the lines ---------------------------------------------------------------------

def test_ac320_setup_hooks_adds_the_four_lines_after_the_branches_value_then_leaves_them(world):
    _, _, (clone,) = stale_pair(world, "A", pull=False)
    before = world.git(clone, "config", "--local", "--list")
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin")]
    written = ok(world.tessr(clone, "setup", "hooks"), "setup hooks")
    assert written.out.splitlines()[3:] == [WROTE.format(r="origin", n="4 lines")], written.out
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin"), *four()]
    after = world.git(clone, "config", "--local", "--list").splitlines()
    assert [line for line in after if line not in before.splitlines()] == \
        [f"remote.origin.fetch={value}" for value in four()], after
    again = ok(world.tessr(clone, "setup", "hooks"), "setup hooks again")
    assert again.out.splitlines()[3:] == ["unchanged remote.origin.fetch"], again.out
    answer = ok(world.tessr(clone, "setup", "hooks", "--json"), "setup hooks --json").json()
    assert answer["fetch"] == {"remote": "origin", "wrote": [], "removed": [], "kept": False}, answer


def test_ac320_a_line_removed_by_hand_is_written_back_and_counted(world):
    _, _, clone = hooked(world, "A")
    world.git(clone, "config", "--local", "--fixed-value", "--unset", "remote.origin.fetch", four()[2])
    written = ok(world.tessr(clone, "setup", "hooks", "--json"), "setup hooks --json").json()
    assert written["fetch"] == {"remote": "origin", "wrote": [four()[2]], "removed": [], "kept": False}, written
    world.git(clone, "config", "--local", "--fixed-value", "--unset", "remote.origin.fetch", four()[0])
    text = ok(world.tessr(clone, "setup", "hooks"), "setup hooks").out.splitlines()
    assert text[3:] == [WROTE.format(r="origin", n="1 line")], text
    assert sorted(fetch_values(world, clone)) == sorted([BRANCHES.format(r="origin"), *four()])


def test_ac320_a_renamed_remote_loses_its_lines_and_the_named_remote_gains_them(world):
    remote, _, clone = hooked(world, "A")
    world.git(clone, "remote", "rename", "origin", "fork")
    world.git(clone, "remote", "add", "origin", str(remote.path))
    world.git(clone, "fetch", "-q", "origin")
    world.git(clone, "remote", "set-head", "origin", "--auto")
    result = ok(world.tessr(clone, "setup", "hooks"), "setup hooks")
    assert result.out.splitlines()[3:] == [
        "removed remote.fork.fetch: 4 lines that fetched into another remote's ledger view",
        WROTE.format(r="origin", n="4 lines")], result.out
    assert fetch_values(world, clone, "fork") == [BRANCHES.format(r="fork")]
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin"), *four()]
    answer = ok(world.tessr(clone, "setup", "hooks", "--json"), "setup hooks --json").json()
    assert answer["fetch"]["removed"] == [], answer


def test_ac320_the_json_holds_the_values_written_and_removed_in_full(world):
    """`git remote rename` carries the lines to the new name unchanged (git 2.43.0): the removed values are `origin`'s
    four, under `fork`."""
    remote, _, clone = hooked(world, "A")
    world.git(clone, "remote", "rename", "origin", "fork")
    world.git(clone, "remote", "add", "origin", str(remote.path))
    world.git(clone, "fetch", "-q", "origin")
    answer = ok(world.tessr(clone, "setup", "hooks", "--json"), "setup hooks --json").json()
    assert answer["fetch"] == {"remote": "origin", "wrote": four(), "kept": False,
                               "removed": [{"remote": "fork", "value": value} for value in four()]}, answer


def test_ac320_no_line_in_local_mode_nor_for_a_remote_the_clone_lacks_and_none_over_an_empty_key(world):
    local = local_repo_with(world, {})
    result = ok(world.tessr(local, "setup", "hooks", "--json"), "setup hooks in local mode").json()
    assert "fetch" not in result and "next" not in result, result
    assert all("remote." not in line for line in ok(world.tessr(local, "setup", "hooks"), "hooks").out.splitlines())
    _, _, (clone,) = stale_pair(world, "A", pull=False)
    world.git(clone, "remote", "rename", "origin", "other")
    result = ok(world.tessr(clone, "setup", "hooks"), "setup hooks with no origin")
    assert all("remote." not in line for line in result.out.splitlines()), result.out
    world.git(clone, "remote", "rename", "other", "origin")
    world.git(clone, "config", "--local", "--unset-all", "remote.origin.fetch")
    kept = ok(world.tessr(clone, "setup", "hooks"), "setup hooks over an empty key")
    assert kept.out.splitlines()[3:] == [
        "kept remote.origin.fetch: it holds no value, and a first one would stop git fetch from fetching origin's "
        "branches"], kept.out
    assert fetch_values(world, clone) == []


def test_ac320_it_ends_on_the_fetch_while_the_view_holds_no_ledger(world):
    remote = Remote(world, world.seeded_remote())
    landed_clone = world.clone(remote.path, "B")
    ok(world.tessr(landed_clone, "setup", "converge"), "converge in B")
    clone = world.clone(remote.path, "A")
    lines = ok(world.tessr(clone, "setup", "hooks"), "setup hooks").out.splitlines()
    assert lines[-1] == "next: tessr system fetch", lines
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    lines = ok(world.tessr(clone, "setup", "hooks"), "setup hooks again").out.splitlines()
    assert not any(line.startswith("next:") for line in lines), lines


def test_ac320_a_pull_brings_the_ledgers_and_the_commit_passes_offline(world):
    """B mints DEC-4 and lands a commit citing it; `git pull` here, then, with the remote unreachable, a commit citing
    DEC-4 passes the commit hook. Pulled as `git pull origin main`, which names its own refspec, it is refused
    E-CITE-UNKNOWN, as in a clone without the lines."""
    remote, minter, clone = hooked(world, "A")
    twin = world.clone(remote.path, "A2")
    ok(world.tessr(twin, "system", "fetch"), "system fetch in A2")
    ok(world.tessr(twin, "setup", "hooks"), "setup hooks in A2")
    assert landed(world, minter, "Four") == "DEC-4"
    world.git(clone, "pull", "-q")
    world.git(twin, "pull", "-q", "origin", "main")
    away = unreachable(remote.path)
    try:
        write_lf(clone / "docs/cites.md", "# Cites\n\nSee DEC-4.\n")
        world.git(clone, "add", "-A")
        passed = git_run(world, clone, "commit", "-q", "-m", "cite DEC-4")
        assert passed.returncode == 0, passed.stdout + passed.stderr
        write_lf(twin / "docs/cites.md", "# Cites\n\nSee DEC-4.\n")
        world.git(twin, "add", "-A")
        refused = git_run(world, twin, "commit", "-q", "-m", "cite DEC-4")
        assert refused.returncode == 1 and "error[E-CITE-UNKNOWN]: docs/cites.md:3:5: DEC-4" in refused.stderr, \
            refused.stdout + refused.stderr
    finally:
        away.rename(remote.path)


# -- AC-288: tessr system fetch and tessr sync keep the lines right --------------------------------------------------

def test_ac288_system_fetch_and_sync_repair_the_lines_where_a_clone_holds_one(world):
    _, _, (clone, twin) = stale_pair(world, "A", "A2", pull=False)
    for repo in (clone, twin):
        world.git(repo, "config", "--local", "--add", "remote.origin.fetch", four()[0])
    planned = ok(world.tessr(clone, "system", "fetch", "--plan"), "system fetch --plan").out.splitlines()
    assert planned[0] == WROTE.replace("wrote", "would write").format(r="origin", n="3 lines"), planned
    assert planned[1].startswith("git fetch --prune --no-auto-maintenance --no-write-fetch-head --end-of-options origin"), planned
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin"), four()[0]]
    fetched = ok(world.tessr(clone, "system", "fetch"), "system fetch").out.splitlines()
    assert fetched[0] == WROTE.format(r="origin", n="3 lines") and fetched[1].startswith("fetched from origin"), \
        fetched
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin"), *four()]
    again = ok(world.tessr(clone, "system", "fetch"), "system fetch again").out.splitlines()
    assert again[0].startswith("fetched from origin"), again
    planned = ok(world.tessr(twin, "sync", "--plan"), "sync --plan").out.splitlines()
    assert planned[0] == WROTE.replace("wrote", "would write").format(r="origin", n="3 lines"), planned
    assert planned[1].startswith("read from origin (not fetched)"), planned
    synced = ok(world.tessr(twin, "sync"), "sync").out.splitlines()
    assert synced[0] == WROTE.format(r="origin", n="3 lines") and synced[1].startswith("fetched from origin"), synced
    assert fetch_values(world, twin) == [BRANCHES.format(r="origin"), *four()]


def test_ac288_after_a_rename_system_fetch_moves_the_lines_to_the_named_remote(world):
    remote, _, clone = hooked(world, "A")
    world.git(clone, "remote", "rename", "origin", "fork")
    world.git(clone, "remote", "add", "origin", str(remote.path))
    world.git(clone, "fetch", "-q", "origin")
    world.git(clone, "remote", "set-head", "origin", "--auto")
    fetched = ok(world.tessr(clone, "system", "fetch"), "system fetch").out.splitlines()
    assert fetched[:2] == ["removed remote.fork.fetch: 4 lines that fetched into another remote's ledger view",
                           WROTE.format(r="origin", n="4 lines")], fetched
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin"), *four()]
    assert fetch_values(world, clone, "fork") == [BRANCHES.format(r="fork")]
    assert view(world, clone) == remote.ledger()


def test_ac288_a_clone_with_no_line_gains_none_and_a_mint_and_a_lazy_fetch_write_none(world):
    _, minter, (clone,) = stale_pair(world, "A")
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    ok(world.tessr(clone, "sync"), "sync")
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin")]
    world.git(clone, "config", "--local", "--add", "remote.origin.fetch", four()[0])
    ok(world.tessr(clone, "mint", "dec", "Five"), "mint")
    landed(world, minter, "Six")
    world.git(clone, "pull", "-q", "origin", "main")
    write_lf(clone / "docs/cites.md", "# Cites\n\nSee DEC-6.\n")
    world.tessr(clone, "check")
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin"), four()[0]]


# -- AC-354: tessr setup clear removes the lines -----------------------------------------------------------------------

def test_ac354_the_clear_removes_every_line_of_tesseras_and_lists_each(world):
    """A clone whose `.tessera/` was removed from the Default branch's history holds the four lines of `origin` and
    one under `fork`: the clear's plan lists each, the run removes each and no other value, and a `git fetch` then
    creates no ref under `refs/tessera/`."""
    remote, _, clone = hooked(world, "A")
    world.git(clone, "config", "--local", "--add", "remote.fork.fetch", four("fork")[0])
    world.git(clone, "config", "--local", "remote.fork.url", str(remote.path))
    world.git(clone, "pull", "-q")
    world.git(clone, "rm", "-q", "-r", ".tessera")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "Remove Tessera")
    world.git(clone, "push", "-q", "origin", "main")
    plan = ok(world.tessr(clone, "setup", "clear", "--plan"), "clear --plan")
    listed = [f"remove remote.origin.fetch {value}, which tessr setup hooks wrote" for value in four()]
    assert all(line in plan.out.splitlines() for line in listed), plan.out
    assert f"remove remote.fork.fetch {four('fork')[0]}, which tessr setup hooks wrote" in plan.out.splitlines()
    digest = plan.out.splitlines()[[line.startswith("digest ") for line in plan.out.splitlines()].index(True)][7:]
    cleared = ok(world.tessr(clone, "setup", "clear", "--confirm", clone.name, "--digest", digest), "clear")
    assert all(f"removed remote.origin.fetch {value}" in cleared.out.splitlines() for value in four()), cleared.out
    assert fetch_values(world, clone) == [BRANCHES.format(r="origin")]
    assert fetch_values(world, clone, "fork") == []
    world.git(clone, "fetch", "-q", "origin")
    assert world.git(clone, "for-each-ref", "refs/tessera/") == ""


# -- AC-11: the mark follows what a command reads, and no command reads behind it ------------------------------------

def test_ac11_a_command_moves_the_mark_to_the_head_git_fetched_and_a_plan_moves_none(world):
    remote, minter, clone = hooked(world, "A")
    first = mark(world, clone)
    landed(world, minter, "Four")
    world.git(clone, "fetch", "-q")
    assert view(world, clone) == remote.ledger() != first
    assert mark(world, clone) == first, "git's fetch moves no mark"
    ok(world.tessr(clone, "sync", "--plan"), "sync --plan")
    assert mark(world, clone) == first, "a plan moves no mark"
    for command in (("check",), ("status",), ("brief", "DEC-1"), ("check", "--tree", "staged")):
        world.git(clone, "update-ref", "refs/tessera/fetched/origin/dec", remote.ledger())
        assert ok(world.tessr(clone, *command), " ".join(command)).code == 0
        assert mark(world, clone) == remote.ledger(), command
        world.tessr(clone, "system", "engine", "stop")
        write_lf(clone / ".git/tessera/high-water.json", json.dumps({"dec": {"ledger": first, "counter": 3}}))


def test_ac11_a_ledger_forced_back_is_read_at_the_mark_and_refused_at_the_next_mint(world):
    remote, minter, clone = hooked(world, "A")
    a_head = remote.ledger()
    assert landed(world, minter, "Four") == "DEC-4"
    world.git(clone, "pull", "-q")
    ok(world.tessr(clone, "status"), "status")
    b_head = remote.ledger()
    assert mark(world, clone) == b_head
    world.git(remote.path, "update-ref", "refs/tessera/alloc/dec", a_head)
    world.git(clone, "fetch", "-q")
    assert view(world, clone) == a_head
    status = ok(world.tessr(clone, "status", "--json"), "status --json").json()
    assert status["registries"][0]["counter"] == 4, status
    assert mark(world, clone) == b_head
    write_lf(clone / "docs/cites.md", "# Cites\n\nSee DEC-4.\n")
    world.git(clone, "add", "-A")
    assert ok(world.tessr(clone, "check", "--tree", "staged"), "check --tree staged").code == 0
    committed = git_run(world, clone, "commit", "-q", "-m", "cite DEC-4")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    minted = world.tessr(clone, "mint", "dec", "Five")
    assert minted.code == 1 and "error[E-ALLOC-REGRESSION]" in minted.err and b_head in minted.err, minted.err
    assert remote.ledger() == a_head


def test_ac11_with_no_command_between_the_fetches_the_mint_passes_over_the_number_that_was_given(world):
    # refs: AC-11, AC-636
    """The other clone's DEC-4 never lands: a landed one would stop the grant (`E-ALLOC-LANDED`, ADR-2.2)."""
    remote, minter, clone = hooked(world, "A")
    a_head = remote.ledger()
    assert ok(world.tessr(minter, "mint", "dec", "Four", "--json"), "mint").json()["id"] == "DEC-4"
    world.git(clone, "fetch", "-q")
    assert view(world, clone) == remote.ledger() != a_head
    world.git(remote.path, "update-ref", "refs/tessera/alloc/dec", a_head)
    world.git(clone, "fetch", "-q")
    assert mark(world, clone) == a_head
    minted = ok(world.tessr(clone, "mint", "dec", "Five", "--json"), "mint").json()
    assert minted["id"] == "DEC-5", minted


def test_ac11_a_view_one_commit_back_is_read_at_the_mark_this_clone_was_granted(world):
    remote, _, clone = hooked(world, "A")
    before = view(world, clone)
    minted = ok(world.tessr(clone, "mint", "dec", "Five", "--json"), "mint").json()
    world.git(clone, "update-ref", "refs/tessera/fetched/origin/dec", before)
    write_lf(clone / "docs/cites.md", f"# Cites\n\nSee {minted['id']}.\n")
    assert ok(world.tessr(clone, "check"), "check").code == 0
    assert remote.ledger() != before


def test_ac11_a_line_under_another_remote_keeps_every_mark_where_it_is(world):
    remote, minter, clone = hooked(world, "A")
    first = mark(world, clone)
    world.git(clone, "config", "--local", "--add", "remote.fork.fetch", four("fork")[0].replace("fork/", "origin/"))
    landed(world, minter, "Four")
    world.git(clone, "fetch", "-q", "origin")
    ok(world.tessr(clone, "status"), "status")
    assert mark(world, clone) == first
    assert view(world, clone) == remote.ledger()


def test_ac11_a_fetch_of_tesseras_checks_the_refs_as_fetched(world):
    remote, minter, clone = hooked(world, "A")
    a_head = remote.ledger()
    landed(world, minter, "Four")
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    world.git(remote.path, "update-ref", "refs/tessera/alloc/dec", a_head)
    refused = world.tessr(clone, "system", "fetch")
    assert refused.code == 1 and "error[E-ALLOC-REGRESSION]" in refused.err, refused.err


def test_ac11_a_move_that_arrives_after_the_mark_moved_changes_nothing(tmp_path):
    """Rule 2's write, on the engine's queue after the command answered: each move is written only while the mark is
    the one the read found, so a move that arrives after a fetch took the mark elsewhere changes nothing."""
    from tessr.foundation.runtime import Runtime
    from tessr.registries.allocator import Advance, advance

    runtime = Runtime(tmp_path / ".git")
    assert advance(runtime, [Advance("dec", None, "a" * 40, 1)]) == ["dec"], "the premise: a first mark"
    late = Advance("dec", "b" * 40, "c" * 40, 3)
    assert advance(runtime, [late]) == [], "a move read against another mark is not written"
    assert runtime.high_water()["dec"] == {"ledger": "a" * 40, "counter": 1}
    current = Advance("dec", "a" * 40, "c" * 40, 3)
    assert advance(runtime, [current]) == ["dec"]
    assert runtime.high_water()["dec"] == {"ledger": "c" * 40, "counter": 3}
