"""AC-450: a purged or cleared Ledger that a clone still holds is put back by a push a command names (ADR-34.2.6).

The purge's world (`purged`): a remote whose `main` declares `decisions` (DEC) and `notes` (NOTE); clone A minted
DEC-1 and DEC-2, retired DEC-2 with the successor DEC-1, and raised the counter to 5 by a reset, epoch 1; then
`decisions` was withdrawn on `main` and its Ledger purged, planned and confirmed, in clone A. Every remote is a local
bare repository; a printed line runs through a POSIX shell, `tessr` on its PATH as this build."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

DECISIONS = """
[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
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
HEAD = f"schema = {SCHEMA_VERSION}\n\n[project]\nname = \"undo\"\n"
ALLOC = "refs/tessera/alloc/decisions"
FLOOR = "refs/tessera/floor/DEC"


def printed(world, repo: Path, line: str):
    """A printed line run as a reader pastes it."""
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    ran = run_bounded([git_shell("sh"), "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\n{ran.stdout}\n{ran.stderr}"
    return ran


def purged(world) -> tuple[Path, Path, str, str, dict]:
    """The remote, clone A, the deleted head, the purge's text output and `status decisions --json` before it."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + DECISIONS + NOTES)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    for title in ("One", "Two"):
        ok(world.tessr(a, "mint", "decisions", title), f"mint {title}")
    ok(world.tessr(a, "mint", "notes", "A note"), "mint a note")
    world.commit_all(a, "two decisions and a note")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "retire", "--now", "DEC-2", "--by", "DEC-1"), "retire DEC-2")
    reset = ok(world.tessr(a, "ledger", "reset", "decisions", "--floor", "5", "--plan", "--json"), "reset plan").json()
    ok(world.tessr(a, "ledger", "reset", "decisions", "--floor", "5", "--confirm", "decisions", "--digest",
                   reset["digest"]), "reset")
    before = ok(world.tessr(a, "status", "decisions", "--json"), "status before").json()
    deleted = world.git(remote, "rev-parse", ALLOC)
    world.write_config(a, HEAD + NOTES)
    world.commit_all(a, "withdraw decisions")
    world.git(a, "push", "-q", "origin", "main")
    plan = ok(world.tessr(a, "ledger", "purge", "decisions", "--plan", "--json"), "purge plan").json()
    applied = ok(world.tessr(a, "ledger", "purge", "decisions", "--confirm", "decisions", "--digest", plan["digest"]),
                 "purge")
    return remote, a, deleted, applied.out, before


def declare_again(world, repo: Path) -> None:
    world.write_config(repo, HEAD + DECISIONS + NOTES)
    world.commit_all(repo, "declare decisions again")
    world.git(repo, "push", "-q", "origin", "main")


def test_ac450_the_purge_names_the_way_back_and_its_floor_records_the_deleted_head(world):
    remote, a, deleted, out, _ = purged(world)
    purged_line = world.git(remote, "cat-file", "-p", f"{FLOOR}:purged").split("\t")
    assert purged_line[:2] == ["decisions", deleted], purged_line
    assert out.splitlines()[-2] == (f"if this purge was a mistake: declare decisions again, then tessr ledger reset "
                                    f"decisions --plan --include {deleted}"), out
    assert out.splitlines()[-1].startswith("next: "), "next: is the last line"


def test_ac450_declared_again_converge_and_check_name_the_reset_first_and_its_push_puts_every_row_back(world):
    remote, a, deleted, out, before = purged(world)
    floor = world.git(remote, "rev-parse", FLOOR)
    declare_again(world, a)
    undo = f"tessr ledger reset decisions --plan --include {deleted}"
    first = f"if the purge of decisions was a mistake, put its ledger back: {undo}; else "
    for argv in (("setup", "converge"), ("check",)):
        refused = world.tessr(a, *argv, "--json")
        assert refused.code in (1, 2), (argv, refused.out, refused.err)
        answer = refused.json()
        errors = answer["errors"] if "errors" in answer else (
            answer["error"] if isinstance(answer["error"], list) else [answer["error"]])
        named = [item for item in errors if item["code"] in ("E-ADOPT-FLOOR", "E-CHECK-LEDGER")]
        assert named and all(item["next"].startswith(first) for item in named), (argv, errors)
    plan = ok(world.tessr(a, "ledger", "reset", "decisions", "--plan", "--include", deleted, "--json"), "plan").json()
    assert (plan["kept"], plan["retired"]) == (["DEC-1"], ["DEC-2"]), plan
    push = f"git push origin {deleted}:{ALLOC}"
    assert plan["next"] == [f"restore it with: {push}"], plan["next"]
    text = ok(world.tessr(a, "ledger", "reset", "decisions", "--plan", "--include", deleted), "plan text").out
    assert "kept 1: DEC-1" in text.splitlines() and "retired 1: DEC-2" in text.splitlines(), text
    printed(world, a, push)
    ok(world.tessr(a, "system", "fetch"), "fetch the Ledger put back")
    after = ok(world.tessr(a, "status", "decisions", "--json"), "status after").json()
    assert (after["kind"]["counter"], after["entries"]) == (before["kind"]["counter"], before["entries"]), after
    assert world.tessr(a, "check", "--tree", "default").code == 0
    assert world.git(remote, "rev-parse", FLOOR) == floor, "the floor stays"
    assert ok(world.tessr(a, "mint", "decisions", "Four", "--json"), "mint").json()["id"] == "DEC-6"


def test_ac450_a_clone_that_does_not_hold_the_deleted_head_is_not_told_to_put_it_back(world):
    remote, a, deleted, out, _ = purged(world)
    declare_again(world, a)
    world.git(world.root, "clone", "-q", "--no-local", str(remote), "b")
    b = world.root / "b"
    assert run_bounded(["git", "cat-file", "-e", deleted], cwd=b, env=world.env).returncode != 0
    for argv in (("setup", "converge"), ("check",)):
        refused = world.tessr(b, *argv, "--json")
        assert refused.code in (1, 2) and "tessr ledger reset decisions --plan --include" not in refused.out + refused.err, \
            (argv, refused.out, refused.err)


CLEARED = HEAD + DECISIONS + """
[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""


def test_ac450_a_clear_run_by_mistake_is_put_back_by_the_restore_and_the_push_it_prints(world):
    """AC-450 as AC-462 amends it: each run of the clear names its own way back. The first's restores the tree and the
    hooks, nothing on the remote having moved; the second's pushes every Ledger back at its head, then reverts the
    commit that removed the configuration, so the ledgers stand again before it lands."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, CLEARED)
    (seed / "docs").mkdir()
    write_lf(seed / "docs/lexicon.md", "# Names\n\n| Name | Meaning |\n|---|---|\n")
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "mint", "decisions", "One"), "mint")
    ok(world.tessr(a, "mint", "lexicon", "Ledger"), "mint a name")
    world.commit_all(a, "a decision and a name")
    world.git(a, "push", "-q", "origin", "main")

    def read() -> dict:
        def below(result) -> list[str]:
            return [line for line in result.out.splitlines() if not line.startswith("stamp: ")]
        return {argv: below(world.tessr(a, *argv)) for argv in (("status",), ("status", "decisions"),
                                                                 ("status", "lexicon"), ("check", "--tree", "default"))}

    before = read()
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "clear plan").json()
    first = ok(world.tessr(a, "setup", "clear", "--confirm", "undo", "--digest", plan["digest"]), "clear").out
    undo = next(line for line in first.splitlines() if line.startswith("if this clear was a mistake: "))
    assert undo == "if this clear was a mistake: git restore --staged --worktree . && tessr setup hooks", first
    printed(world, a, undo.split(": ", 1)[1])
    assert world.git(a, "status", "--porcelain") == "", "the first run's way back leaves the tree as it was"
    assert read() == before, "status, each registry's status and check print what they printed before the clear"

    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "clear plan again").json()
    first = ok(world.tessr(a, "setup", "clear", "--confirm", "undo", "--digest", plan["digest"]), "clear again").out
    printed(world, a, next(line for line in first.splitlines() if line.startswith("next: "))[len("next: "):])
    removed = world.git(a, "rev-parse", "HEAD")
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the second run's plan").json()
    second = ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]),
                "the second run").out
    lines = second.splitlines()
    undo = next(line for line in lines if line.startswith("if this clear was a mistake: "))
    command = undo.split(": ", 1)[1]
    pushed = {item["ref"]: item["head"] for item in plan["remote_refs"]}
    assert command == (f"git push origin {' '.join(f'{oid}:{name}' for name, oid in sorted(pushed.items()))} && git "
                       f"revert --no-edit {removed} && git push origin main"), command
    assert set(pushed) >= {"refs/tessera/alloc/decisions", "refs/tessera/alloc/lexicon"}, pushed
    printed(world, a, command)
    assert {name: oid for name, oid in world.remote_refs(remote).items() if name in pushed} == pushed
    ok(world.tessr(a, "system", "fetch"), "fetch the ledgers put back")
    assert ok(world.tessr(a, "mint", "decisions", "Two", "--json"), "mint").json()["id"] == "DEC-2"


def test_ac450_a_clone_that_holds_no_declared_ledger_names_the_way_back_first_in_its_check(world):
    """`decisions` declared again alone: the clone holds no Ledger of any declared Registry, so `check` stops at
    `E-CHECK-LEDGER` before any projection, and names the way back first."""
    remote, a, deleted, out, _ = purged(world)
    world.write_config(a, HEAD + DECISIONS)
    world.commit_all(a, "declare decisions again, alone")
    world.git(a, "push", "-q", "origin", "main")
    judged = world.tessr(a, "check", "--json")
    assert judged.code != 0, judged.out
    [error] = [item for item in judged.json()["errors"] if item["code"] == "E-CHECK-LEDGER"]
    assert error["next"].startswith(f"if the purge of decisions was a mistake, put its ledger back: tessr ledger reset "
                                    f"decisions --plan --include {deleted}; else "), error


def test_ac450_in_local_mode_a_clear_is_put_back_by_the_update_ref_lines_it_prints(world):
    """AC-450 as AC-462 amends it, in Local mode: the second run's way back creates each deleted ref again by `git
    update-ref`, then reverts the commit that removed the configuration."""
    repo = world.repo("local")
    world.write_config(repo, CLEARED, remote="")
    (repo / "docs").mkdir()
    write_lf(repo / "docs/lexicon.md", "# Names\n\n| Name | Meaning |\n|---|---|\n")
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    ok(world.tessr(repo, "mint", "decisions", "One"), "mint")
    ok(world.tessr(repo, "mint", "lexicon", "Ledger"), "mint a name")
    world.commit_all(repo, "a decision and a name")
    heads = {name: world.git(repo, "rev-parse", name) for name in ("refs/tessera/alloc/decisions",
                                                                      "refs/tessera/alloc/lexicon")}
    before = [line for line in world.tessr(repo, "status", "decisions").out.splitlines() if not line.startswith("stamp")]
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear plan").json()
    first = ok(world.tessr(repo, "setup", "clear", "--confirm", "undo", "--digest", plan["digest"]), "clear").out
    printed(world, repo, next(line for line in first.splitlines() if line.startswith("next: "))[len("next: "):])
    removed = world.git(repo, "rev-parse", "HEAD")
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the second run's plan").json()
    second = ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]),
                "the second run").out
    undo = next(line for line in second.splitlines() if line.startswith("if this clear was a mistake: "))
    command = undo.split(": ", 1)[1]
    assert all(f"git update-ref {name} {oid} ''" in command for name, oid in heads.items()), command
    assert command.endswith(f" && git revert --no-edit {removed}"), command
    printed(world, repo, command)
    assert {name: world.git(repo, "rev-parse", name) for name in heads} == heads
    after = [line for line in world.tessr(repo, "status", "decisions").out.splitlines() if not line.startswith("stamp")]
    assert after == before, after


def test_ac450_a_registry_declared_under_the_purged_prefix_with_another_key_is_not_told_to_put_it_back(world):
    """The floor's `purged` line names `decisions`: a Registry `records` declared with the prefix DEC is another
    Registry, whose refusals name no way back to a Ledger that was never its own."""
    remote, a, deleted, out, _ = purged(world)
    world.write_config(a, HEAD + DECISIONS.replace("registries.decisions", "registries.records") + NOTES)
    world.commit_all(a, "declare records under the prefix DEC")
    world.git(a, "push", "-q", "origin", "main")
    for argv in (("setup", "converge"), ("check",)):
        refused = world.tessr(a, *argv, "--json")
        assert refused.code in (1, 2) and "--include" not in refused.out + refused.err, (argv, refused.out)
        assert "E-ADOPT-FLOOR" in refused.out + refused.err, (argv, refused.out)


def refused_declaration(world) -> tuple[Path, str, str]:
    """Clone A of `purged`, its hooks installed, `decisions` declared again and staged: the clone, the deleted head,
    and what the commit hook refuses the commit of that declaration with."""
    remote, a, deleted, _, _ = purged(world)
    ok(world.tessr(a, "setup", "hooks"), "setup hooks")
    world.write_config(a, HEAD + DECISIONS + NOTES)
    world.git(a, "add", "-A")
    command_shim(world.root / "hook-bin", "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(world.root / "hook-bin", world.env["PATH"])}
    committed = run_bounded(["git", "commit", "-q", "-m", "declare decisions again"], cwd=a, env=env,
                            capture_output=True, encoding="utf-8")
    assert committed.returncode != 0 and "error[E-CHECK-LEDGER]" in committed.stderr + committed.stdout, committed
    return a, deleted, committed.stdout + committed.stderr


def test_the_way_back_the_commit_hook_names_after_a_purge_runs_from_the_state_it_refuses(world):
    # refs: ADR-26.2.24.2, ADR-34.2.6
    """The hook refuses the declaration's commit and names the reset: a command that asks for that same commit first
    is no way back, and the one other the hook names renumbers the documents."""
    a, deleted, refused = refused_declaration(world)
    undo = f"tessr ledger reset decisions --plan --include {deleted}"
    assert undo in refused, refused
    ran = world.tessr(a, *undo.split()[1:])
    assert ran.code == 0, f"the hook's next: is refused in the state it was printed in:\n{ran.err}"


def test_a_reset_refused_for_an_unlanded_declaration_repeats_its_include(world):
    # refs: ADR-26.2.24.7
    """The `next:` of a refused command is that command, as it was typed: without its `--include`, the reset's plan
    no longer names the Ledger to put back."""
    a, deleted, _ = refused_declaration(world)
    ran = world.tessr(a, "ledger", "reset", "decisions", "--plan", "--include", deleted)
    again = [line for line in ran.err.splitlines() if "next: " in line and "tessr ledger reset decisions" in line]
    assert ran.code == 0 or again and all(f"--include {deleted}" in line for line in again), ran.err
