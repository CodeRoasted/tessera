"""AC-353 (ADR-6.2, ADR-13; RUL-158.4): a Registry restarts its numbers from 1 by the purge of its Ledger and a move of
the horizon past it, and every `next:` line of the route runs as printed. Every remote is a local bare repository."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from support.check import stamp_block
from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded, write_lf

HEAD = """\
schema = 14

[project]
name = "restart"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
PLAN = """
[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "directory"
path = "docs/plan"
"""
DECLARE = "mkdir -p docs/plan && tessr setup declare docs/plan --key plan --prefix PLN"


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return json.loads(result.out) if result.out.startswith("{") else result


def printed(world, repo: Path, line: str):
    """A printed command run as a reader pastes it, through a POSIX shell, `tessr` on its PATH as this build."""
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    ran = run_bounded([git_shell("sh"), "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\n{ran.stdout}\n{ran.stderr}"
    return ran


def last_next(text: str) -> str:
    return [line for line in text.splitlines() if line.startswith("next: ")][-1][len("next: "):]


class Restart:
    def __init__(self, remote: Path, repo: Path, deleted: str, purge: dict, applied):
        self.remote, self.repo, self.deleted, self.purge, self.applied = remote, repo, deleted, purge, applied

    @property
    def read(self) -> str:
        return self.purge["read"]


def purged(world) -> Restart:
    """AC-353's fixture: `plan` declared, PLN-1 to PLN-7 granted and committed, retired, their files deleted by one
    commit, then withdrawn by the next, converged; then `tessr ledger purge plan`, planned and confirmed, in a clone
    holding the commit hook."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + PLAN)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    repo = world.clone(remote, "a")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    ids = [ok(world.tessr(repo, "mint", "plan", f"Plan {n}", "--json"), "mint")["id"] for n in range(1, 8)]
    assert ids == [f"PLN-{n}" for n in range(1, 8)], ids
    world.commit_all(repo, "seven plans")
    world.git(repo, "push", "-q", "origin", "main")
    for entry in ids:
        ok(world.tessr(repo, "retire", "--now", entry, "--force", "--reason", "done", "--json"), f"retire {entry}")
    shutil.rmtree(repo / "docs/plan")
    deleted = world.commit_all(repo, "drop the plans")
    world.write_config(repo, HEAD)
    world.commit_all(repo, "withdraw plan")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the withdrawal")
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    plan = ok(world.tessr(repo, "ledger", "purge", "plan", "--plan", "--json"), "purge --plan")
    applied = world.tessr(repo, "ledger", "purge", "plan", "--confirm", "plan", "--digest", plan["digest"])
    ok(applied, "purge")
    return Restart(remote, repo, deleted, plan, applied)


def test_ac353_the_purge_writes_the_floor_with_its_commit_and_names_both_routes(world):
    fx = purged(world)
    tip = world.git(fx.repo, "rev-parse", "origin/main")
    assert fx.read == tip, fx.purge
    floor = world.git(fx.remote, "cat-file", "-p", "refs/tessera/floor/PLN:purged").split("\t")
    assert (floor[0], floor[2], floor[3]) == ("plan", "7", tip), floor
    assert last_next(fx.applied.out) == (
        f"to number PLN from 1 again, move the horizon and land that move before you declare it again: tessr setup "
        f"horizon {tip}; to keep its numbers taken, declare it again: {DECLARE}")


def test_ac353_the_route_restarts_plan_at_1_and_every_next_runs_as_printed(world):
    fx = purged(world)
    route = last_next(fx.applied.out)
    move = route.split("; ")[0].rsplit(": ", 1)[1]
    moved = printed(world, fx.repo, move)
    short = fx.read[:12]
    assert moved.stdout.splitlines()[0] == (
        f"tessr: notice[horizon]: plan: the horizon {short} frees PLN-1 to PLN-7 (the floor ref of PLN at 7, and 7 deleted "
        "files, lie behind it); an old id outside the repository now points at a different document"), moved.stdout
    printed(world, fx.repo, last_next(moved.stdout))
    ok(world.tessr(fx.repo, "setup", "converge"), "converge the move")
    declared = printed(world, fx.repo, DECLARE)
    world.git(fx.repo, "add", ".tessera/registries.toml")
    judged = world.tessr(fx.repo, "check", "--tree", "staged", "--verbose")
    assert judged.code == 0, judged.out + judged.err
    assert stamp_block(judged.out).ledgers["plan"] == "absent, judged as its initialisation: counter 0, adopted none"
    printed(world, fx.repo, last_next(declared.stdout))
    minted = ok(world.tessr(fx.repo, "mint", "plan", "First again", "--json"), "mint")
    assert minted["id"] == "PLN-1", minted
    assert world.tessr(fx.repo, "check").code == 0


def test_ac353_declared_again_without_the_move_the_numbers_stay_taken(world):
    fx = purged(world)
    declared = printed(world, fx.repo, DECLARE)
    assert "notice[horizon]" not in declared.stdout + declared.stderr
    world.git(fx.repo, "add", ".tessera/registries.toml")
    judged = world.tessr(fx.repo, "check", "--tree", "staged", "--verbose")
    assert judged.code == 0, judged.out + judged.err
    assert "notice[horizon]" not in judged.out
    assert stamp_block(judged.out).ledgers["plan"] == "absent, judged as its initialisation: counter 7, adopted none"
    printed(world, fx.repo, last_next(declared.stdout))
    assert ok(world.tessr(fx.repo, "mint", "plan", "Eighth", "--json"), "mint")["id"] == "PLN-8"


def test_ac353_a_horizon_before_the_purge_frees_no_number_of_its_prefix(world):
    fx = purged(world)
    moved = world.tessr(fx.repo, "setup", "horizon", fx.deleted)
    assert moved.code == 0, moved.out + moved.err
    assert not [line for line in moved.out.splitlines() if "PLN-" in line], moved.out
    printed(world, fx.repo, last_next(moved.out))
    ok(world.tessr(fx.repo, "setup", "converge"), "converge the move")
    declared = printed(world, fx.repo, DECLARE)
    printed(world, fx.repo, last_next(declared.stdout))
    assert ok(world.tessr(fx.repo, "mint", "plan", "Eighth", "--json"), "mint")["id"] == "PLN-8"


def test_ac353_a_move_after_the_declaration_frees_what_no_row_holds_and_keeps_the_counter(world):
    fx = purged(world)
    declared = printed(world, fx.repo, DECLARE)
    printed(world, fx.repo, last_next(declared.stdout))
    assert ok(world.tessr(fx.repo, "mint", "plan", "Eighth", "--json"), "mint")["id"] == "PLN-8"
    world.git(fx.repo, "add", "-A")
    world.git(fx.repo, "commit", "-q", "-m", "PLN-8")
    world.git(fx.repo, "push", "-q", "origin", "main")
    moved = printed(world, fx.repo, f"tessr setup horizon {fx.read}")
    assert moved.stdout.splitlines()[0] == (
        f"tessr: notice[horizon]: plan: the horizon {fx.read[:12]} frees PLN-1 to PLN-7, the numbers at or below the "
        "floor ref of PLN at 7 that no row holds, which adoption no longer refuses; its rows keep every grant; an old id "
        "outside the repository now points at a different document"), moved.stdout
    printed(world, fx.repo, last_next(moved.stdout))
    ok(world.tessr(fx.repo, "setup", "converge"), "converge the move")
    assert ok(world.tessr(fx.repo, "mint", "plan", "Ninth", "--json"), "mint")["id"] == "PLN-9"
    write_lf(fx.repo / "docs/plan/PLN-3.md", "# PLN-3 — Again\n\nBody.\n")
    adopted = world.tessr(fx.repo, "adopt", "docs/plan/PLN-3.md", "--json")
    assert "E-ADOPT-FLOOR" not in adopted.out + adopted.err, adopted.out + adopted.err


FILE_PLAN = """
[registries.plan]
prefix = "PLN"
title = "Plans"
counter_start = 1

[registries.plan.storage]
kind = "file"
path = "docs/plan.md"

[registries.plan.rows]
on = "heading"
level = 2
"""


def test_ac353_a_file_registrys_route_restores_its_table_from_git_show(world):
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + FILE_PLAN)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    repo = world.clone(remote, "a")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    for n in range(1, 8):
        ok(world.tessr(repo, "mint", "plan", f"Plan {n}", "--json"), "mint")
    declared = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "seven rows")
    declared = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "push", "-q", "origin", "main")
    for n in range(1, 8):
        ok(world.tessr(repo, "retire", "--now", f"PLN-{n}", "--force", "--reason", "done", "--json"), "retire")
    (repo / "docs/plan.md").unlink()
    world.write_config(repo, HEAD)
    world.commit_all(repo, "withdraw plan")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the withdrawal")
    plan = ok(world.tessr(repo, "ledger", "purge", "plan", "--plan", "--json"), "purge --plan")
    applied = ok(world.tessr(repo, "ledger", "purge", "plan", "--confirm", "plan", "--digest", plan["digest"]), "purge")
    assert last_next(applied.out) == (
        "to number PLN from 1 again, move the horizon and land that move before you declare it again: tessr setup "
        f"horizon {plan['read']}; to keep its numbers taken, restore the table declaring plan, which this prints, and "
        f"land it: git show {declared}:.tessera/registries.toml"), applied.out
    shown = printed(world, repo, f"git show {declared}:.tessera/registries.toml")
    assert "[registries.plan]" in shown.stdout, shown.stdout


def test_ac353_a_purge_that_writes_no_floor_prints_no_next(world):
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + PLAN)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    repo = world.clone(remote, "a")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    world.write_config(repo, HEAD)
    world.commit_all(repo, "withdraw plan")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the withdrawal")
    plan = ok(world.tessr(repo, "ledger", "purge", "plan", "--plan", "--json"), "purge --plan")
    applied = ok(world.tessr(repo, "ledger", "purge", "plan", "--confirm", "plan", "--digest", plan["digest"]), "purge")
    assert not [line for line in applied.out.splitlines() if line.startswith("next: ")], applied.out


def test_ac353_a_floor_line_of_three_fields_is_refused_as_malformed(world):
    from tessr.foundation.gitio import Git
    from tessr.registries import ledger

    fx = purged(world)
    git = Git(fx.repo)
    floor = world.git(fx.remote, "rev-parse", "refs/tessera/floor/PLN")
    head = world.git(fx.remote, "cat-file", "-p", f"{floor}:purged").split("\t")[1]
    built = ledger._build(git, {"prefix": b"PLN\n", "counter": b"7\n", "purged": f"plan\t{head}\t7\n".encode()}, (),
                          "Floor PLN at 7\n")
    built.write(git)
    world.git(fx.repo, "push", "-q", "--force", "origin", f"{built.commit}:refs/tessera/floor/PLN")
    world.git(fx.repo, "fetch", "-q", "origin", "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")
    for argv in (("setup", "horizon", fx.read, "--plan", "--json"), ("setup", "converge", "--json"),
                 ("ledger", "purge", "plan", "--plan", "--json")):
        refused = world.tessr(fx.repo, *argv)
        assert refused.code != 0, (argv, refused.out)
        assert "the floor is malformed" in refused.out + refused.err, (argv, refused.out + refused.err)
