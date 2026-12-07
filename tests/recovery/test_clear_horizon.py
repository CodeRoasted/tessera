"""AC-354's bullets that need the horizon's build (ADR-6.2, ADR-13; RUL-158, RUL-159): a horizon reached by the restart
of a Registry's numbers survives a clear, a branch carrying an older horizon is refused once the clear lands, the
clear's plan names the move that frees numbers, and a reinstall that reads from the root refuses a number given to two
documents. Every remote is a local bare repository."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded, utc_day, write_lf

HEAD = """\
schema = 14

[project]
name = "acme"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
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
file_name = "{PREFIX}-{n}-{title}.md"
"""
CLEARED = "refs/tessera/cleared"


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return json.loads(result.out) if result.out.startswith("{") else result


def printed(world, repo: Path, line: str, code: int = 0):
    """A printed command run as a reader pastes it, through a POSIX shell, `tessr` on its PATH as this build."""
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    ran = run_bounded([git_shell("sh"), "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == code, f"{line}: exit {ran.returncode}\n{ran.stdout}\n{ran.stderr}"
    return ran


def last_next(text: str) -> str:
    return [line for line in text.splitlines() if line.startswith("next: ")][-1][len("next: "):]


def pushed(world, repo: Path, message: str) -> str:
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", message)
    world.git(repo, "push", "-q", "origin", "main")
    return world.git(repo, "rev-parse", "HEAD")


class Restarted:
    def __init__(self, remote: Path, repo: Path, deleted: str, start: str):
        self.remote, self.repo, self.deleted, self.start = remote, repo, deleted, start


def purged_plan(world) -> tuple[Path, Path, str, str]:
    """`adr` and `plan` declared; `PLN-1` minted as `docs/plan/PLN-1-old.md`, retired, its file deleted (the deleting
    commit returned), `plan` withdrawn and its Ledger purged: the remote, the clone, the deletion and the purge's
    commit."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, HEAD + PLAN)
    (seed / "docs/adr").mkdir(parents=True)
    write_lf(seed / f"docs/adr/ADR-{1}.md", "# ADR-1 — First\n\nBody.\n")
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    repo = world.clone(remote, "a")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    assert ok(world.tessr(repo, "mint", "plan", "Old", "--json"), "mint")["id"] == "PLN-1"
    pushed(world, repo, "the old PLN-1")
    ok(world.tessr(repo, "retire", "--now", "PLN-1", "--force", "--reason", "done", "--json"), "retire")
    shutil.rmtree(repo / "docs/plan")
    deleted = pushed(world, repo, "drop the old PLN-1")
    world.write_config(repo, HEAD)
    pushed(world, repo, "withdraw plan")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the withdrawal")
    plan = ok(world.tessr(repo, "ledger", "purge", "plan", "--plan", "--json"), "purge --plan")
    ok(world.tessr(repo, "ledger", "purge", "plan", "--confirm", "plan", "--digest", plan["digest"]), "purge")
    return remote, repo, deleted, plan["read"]


def restarted(world) -> Restarted:
    """`purged_plan`, then the horizon moved to the purge's commit S1 and landed through the hook, `plan` declared
    again as printed and `PLN-1` granted again to `docs/plan/PLN-1-new.md`."""
    remote, repo, deleted, start = purged_plan(world)
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    moved = printed(world, repo, f"tessr setup horizon {start}")
    printed(world, repo, last_next(moved.stdout))
    ok(world.tessr(repo, "setup", "converge"), "converge the move")
    (repo / "docs/plan").mkdir(parents=True)
    write_lf(repo / "docs/plan/PLN-1-new.md", "# PLN-1 — New\n\nAnother document.\n")
    declared = printed(world, repo, "tessr setup declare docs/plan --key plan --prefix PLN")
    printed(world, repo, last_next(declared.stdout))
    assert "docs/plan/PLN-1-new.md" in world.git(repo, "ls-files").split(), "the declaration's commit left it out"
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "setup", "converge"), "converge the declaration")
    world.git(repo, "fetch", "-q", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    assert [(row[0], row[2]) for row in plan_rows(world, repo)] == [("1", "PLN-1-new.md")]
    return Restarted(remote, repo, deleted, start)


def cleared(world, repo: Path) -> str:
    """The clear's two runs (ADR-13.2): the first planned, confirmed and its `next:` run as printed, which lands its
    commit and plans the second; the second confirmed. The second run's last line, the move that frees the numbers."""
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan")
    applied = ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "clear")
    assert "notice[horizon]" not in applied.out + applied.err, applied.out
    printed(world, repo, last_next(applied.out))
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the second run's plan")
    second = ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]),
                "the second run")
    return second.out.splitlines()[-1]


def plan_rows(world, repo: Path) -> list[list[str]]:
    text = world.git(repo, "cat-file", "-p", "refs/tessera/fetched/origin/plan:entries")
    return [line.split("\t") for line in text.splitlines()]


def test_ac354_a_horizon_reached_by_a_restart_survives_the_clear_and_the_reinstall_adopts_the_new_document(world):
    fx = restarted(world)
    last = cleared(world, fx.repo)
    tip = world.git(fx.repo, "rev-parse", "HEAD")
    assert last == ("to free these numbers when Tessera is installed again, once tessr init has drafted its "
                    f"configuration: tessr setup horizon {tip}"), last
    witness = world.remote_refs(fx.remote)[CLEARED]
    assert world.git(fx.remote, "cat-file", "-p", f"{witness}:start") == fx.start
    drafted = world.tessr(fx.repo, "init", "--defaults")
    assert drafted.code == 0, drafted.out + drafted.err
    assert f"horizon: {fx.start[:12]}, the newest ever declared on main" in drafted.out.splitlines(), drafted.out
    printed(world, fx.repo, last_next(drafted.out))
    ok(world.tessr(fx.repo, "setup", "converge"), "converge the reinstall")
    if "registries.plan" not in (fx.repo / ".tessera/registries.toml").read_text("utf-8"):
        declared = printed(world, fx.repo,
                           "tessr setup declare docs/plan --key plan --prefix PLN")
        printed(world, fx.repo, last_next(declared.stdout))
    converged = world.tessr(fx.repo, "setup", "converge")
    assert converged.code == 0 and "E-HISTORY-NUMBER" not in converged.err, converged.out + converged.err
    world.git(fx.repo, "fetch", "-q", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    rows = plan_rows(world, fx.repo)
    assert [(row[0], row[1], row[2]) for row in rows] == [("1", "active", "PLN-1-new.md")], rows


def test_ac462_the_second_runs_last_line_run_once_init_drafted_writes_the_move(world):
    """AC-462, AC-461: the second run's last line, run as printed once `tessr init` has drafted the configuration,
    writes the move of the horizon to the commit that run read."""
    fx = restarted(world)
    last = cleared(world, fx.repo)
    command = last.split(": ", 1)[1]
    drafted = world.tessr(fx.repo, "init", "--defaults")
    assert drafted.code == 0, drafted.out + drafted.err
    moved = printed(world, fx.repo, command)
    assert "wrote the working-tree configuration (not committed)" in moved.stdout, moved.stdout
    tip = world.git(fx.repo, "rev-parse", "HEAD")
    assert f'start = "{tip}"' in (fx.repo / ".tessera/registries.toml").read_text("utf-8")


def test_ac354_a_branch_carrying_an_older_horizon_merged_after_the_clear_is_refused(world):
    remote, repo, deleted, start = purged_plan(world)
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    for target in (deleted, start):
        moved = printed(world, repo, f"tessr setup horizon {target}")
        printed(world, repo, last_next(moved.stdout))
        ok(world.tessr(repo, "setup", "converge"), "converge the move")
        if target == deleted:
            world.git(repo, "branch", "side")
    cleared(world, repo)
    side = world.clone(remote, "side-clone")
    world.git(side, "fetch", "-q", str(repo), "side:side")
    world.git(side, "fetch", "-q", "origin", "+refs/tessera/cleared:refs/tessera/fetched-cleared/origin")
    world.git(side, "checkout", "-q", "side")
    text = (side / ".tessera/registries.toml").read_text("utf-8").replace("Architecture decision records", "Decisions")
    write_lf(side / ".tessera/registries.toml", text)
    world.commit_all(side, "side edits the configuration")
    world.git(side, "checkout", "-q", "main")
    world.git(side, "merge", "-q", "--no-ff", "-m", "merge side", "side", check=False)
    world.git(side, "checkout", "--theirs", ".")
    world.git(side, "add", "-A")
    world.git(side, "commit", "-q", "--no-edit")
    judged = world.tessr(side, "check", "--tree", "HEAD", "--json")
    errors = judged.json()["errors"]
    refusal = next(error for error in errors if error["code"] == "E-CHECK-START")
    assert refusal["found"] == f"{deleted[:12]}, which does not descend from the horizon {start[:12]}", refusal
    assert refusal["next"] == "tessr fix", refusal
    world.tessr(side, "fix")
    assert f'start = "{start}"' in (side / ".tessera/registries.toml").read_text("utf-8")
    after = world.tessr(side, "check", "--tree", "worktree", "--json").json()["errors"]
    assert "E-CHECK-START" not in [error["code"] for error in after], after


def test_ac354_a_reinstall_from_the_root_refuses_a_number_given_to_two_documents(world):
    remote, repo, deleted, _ = purged_plan(world)
    cleared(world, repo)
    (repo / "docs/plan").mkdir(parents=True)
    write_lf(repo / "docs/plan/PLN-1-new.md", "# PLN-1 — New\n\nAnother document.\n")
    added = pushed(world, repo, "a new PLN-1")
    drafted = world.tessr(repo, "init", "--defaults")
    assert drafted.code == 0 and "horizon:" not in drafted.out, drafted.out + drafted.err
    printed(world, repo, last_next(drafted.out))
    ok(world.tessr(repo, "setup", "converge"), "converge the reinstall")
    if "registries.plan" not in (repo / ".tessera/registries.toml").read_text("utf-8"):
        declared = printed(world, repo, "tessr setup declare docs/plan --key plan --prefix PLN", code=1)
        assert "error[E-HISTORY-NUMBER]: PLN-1:" in declared.stderr, declared.stdout + declared.stderr
        assert "next: tessr setup declare docs/plan --key plan --prefix PLN --reused PLN-1" in declared.stderr, \
            declared.stderr
        with (repo / ".tessera/registries.toml").open("a", encoding="utf-8", newline="\n") as configuration:
            configuration.write('\n[registries.plan]\nprefix = "PLN"\ntitle = "Plan"\ncounter_start = 1\n\n'
                                '[registries.plan.storage]\nkind = "directory"\npath = "docs/plan"\n'
                                'file_name = "{PREFIX}-{n}-{title}.md"\n')
        world.git(repo, "add", "-A")
        landing = printed(world, repo, 'git commit -q -m "declare plan"', code=1)
        assert "E-HISTORY-NUMBER at PLN-1" in landing.stdout + landing.stderr, landing.stdout + landing.stderr
        (repo / ".git/hooks/pre-commit").unlink()
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "-m", "declare plan, as a clone without the hook lands it")
        world.git(repo, "push", "-q", "origin", "main")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 1, converged.out + converged.err
    lines = [line for line in converged.err.splitlines() if line.startswith(("tessr: error", "  next:"))]
    assert lines == [
        f"tessr: error[E-HISTORY-NUMBER]: PLN-1: docs/plan/PLN-1-old.md stated 1 until commit {deleted[:12]} of "
        f"{utc_day(world, repo, deleted)} deleted it, and docs/plan/PLN-1-new.md, another document, states it from "
        f"commit {added[:12]} of {utc_day(world, repo, added)}; expected one document per number in the history from "
        "the root, found two.",
        f"  next: move the horizon past the deletion: tessr setup horizon {deleted}"], converged.err
    moved = printed(world, repo, lines[1][len("  next: "):].split(": ", 1)[1])
    assert "wrote the working-tree configuration (not committed)" in moved.stdout, moved.stdout


def bare_repository(world, horizon: bool, local: bool = False) -> tuple[Path | None, Path, str]:
    """A repository declaring `adr` over one document, with no Ledger, reset ref or floor anywhere, and, with
    `horizon`, `[horizon] start` at its first commit S1: the remote (None in Local mode), the clone and S1."""
    seed = world.repo("seed")
    write_lf_dir(seed / f"docs/adr/ADR-{1}.md", "# ADR-1 — First\n\nBody.\n")
    s1 = world.commit_all(seed, "S1")
    world.write_config(seed, HEAD + (f'\n[horizon]\nstart = "{s1}"\n' if horizon else ""), "" if local else "origin")
    world.commit_all(seed, "configuration")
    if local:
        return None, seed, s1
    remote = world.bare()
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    return remote, world.clone(remote, "a"), s1


def write_lf_dir(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_lf(path, text)


def test_ac354_a_horizon_with_no_ledger_is_still_recorded_by_the_witness(world):
    remote, repo, s1 = bare_repository(world, horizon=True)
    first = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan")
    applied = ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", first["digest"]), "clear")
    assert world.remote_refs(remote) == {}, "the first run moves nothing on the remote"
    printed(world, repo, last_next(applied.out))
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the second run's plan")
    assert plan["remote_refs"] == [] and plan["witness"]["start"] == s1, plan
    ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "the second run")
    refs = world.remote_refs(remote)
    assert sorted(refs) == [CLEARED], refs
    assert world.git(remote, "cat-file", "-p", f"{refs[CLEARED]}:start") == s1
    again = world.tessr(repo, "setup", "clear", "--plan")
    assert (again.code, again.out.strip()) == (0, "nothing to clear"), again.out + again.err


def test_ac354_with_no_horizon_and_nothing_on_the_remote_no_witness_is_created(world):
    remote, repo, _ = bare_repository(world, horizon=False)
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan")
    assert plan["remote_refs"] == [] and plan["witness"] is None, plan
    ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "clear")
    assert world.remote_refs(remote) == {}


def test_ac354_in_local_mode_the_witness_is_kept_with_the_horizon_and_the_commit_runs(world):
    _, repo, s1 = bare_repository(world, horizon=True, local=True)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan")
    applied = ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "clear")
    assert last_next(applied.out) == 'git commit -m "Clear Tessera" && tessr setup clear --plan', applied.out
    printed(world, repo, last_next(applied.out))
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the second run's plan")
    ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "the second run")
    refs = world.remote_refs(repo)
    assert sorted(refs) == [CLEARED], refs
    assert world.git(repo, "cat-file", "-p", f"{refs[CLEARED]}:start") == s1


def test_ac354_nothing_to_clear_applies_with_no_confirmation(world):
    remote, repo, _ = bare_repository(world, horizon=False)
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan")
    ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "clear")
    printed(world, repo, 'git commit -m "Clear Tessera" && git push origin main')
    world.tessr(repo, "status")
    planned = world.tessr(repo, "setup", "clear", "--plan")
    assert (planned.code, planned.out.strip()) == (0, "nothing to clear"), planned.out + planned.err
    bare = world.tessr(repo, "setup", "clear")
    assert (bare.code, bare.out.strip()) == (0, "nothing to clear"), bare.out + bare.err


def test_ac354_a_clone_left_with_only_its_views_is_cleared_under_its_folders_name(world):
    remote, repo, _ = bare_repository(world, horizon=True)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    other = world.clone(remote, "other")
    ok(world.tessr(other, "setup", "converge"), "converge in other")
    ok(world.tessr(other, "setup", "hooks"), "hooks in other")
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "clear --plan")
    applied = ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "clear")
    printed(world, repo, last_next(applied.out))
    world.tessr(other, "system", "engine", "stop")
    world.git(other, "pull", "-q", "--ff-only")
    assert not (other / ".tessera/registries.toml").exists()
    text = ok(world.tessr(other, "setup", "clear", "--plan"), "clear --plan in other").out
    assert text.splitlines()[0].startswith("clear other"), text
    assert "refs/tessera/fetched/origin/adr" in text and ".git/hooks/pre-commit" in text, text
    assert "delete refs/tessera/alloc/adr at" in text, f"the second run, in any clone, deletes the ledgers:\n{text}"
    planned = ok(world.tessr(other, "setup", "clear", "--plan", "--json"), "clear --plan --json in other")
    ok(world.tessr(other, "setup", "clear", "--confirm", "other", "--digest", planned["digest"]), "clear in other")
    assert world.git(other, "for-each-ref", "refs/tessera/") == ""
    assert sorted(world.remote_refs(remote)) == [CLEARED], world.remote_refs(remote)


def test_ac354_a_draft_from_a_rewritten_history_is_refused_by_convergence(world):
    """The configuration's history rewritten so that its newest start is an ancestor of S1 while the witness holds
    S1: the clearing clone, whose refs the clear removed, drafts that ancestor, and convergence, which fetches,
    refuses it."""
    remote, repo, deleted, start = purged_plan(world)
    ok(world.tessr(repo, "setup", "hooks"), "hooks")
    for target in (deleted, start):
        moved = printed(world, repo, f"tessr setup horizon {target}")
        printed(world, repo, last_next(moved.stdout))
        ok(world.tessr(repo, "setup", "converge"), "converge the move")
    cleared(world, repo)
    world.git(repo, "reset", "-q", "--hard", "HEAD~1")
    world.write_config(repo, HEAD + f'\n[horizon]\nstart = "{deleted}"\n')
    world.commit_all(repo, "a rewritten configuration, its start older")
    world.git(repo, "rm", "-q", "-r", ".tessera")
    world.commit_all(repo, "Clear Tessera again")
    world.git(repo, "push", "-q", "--force", "origin", "main")
    drafted = world.tessr(repo, "init", "--defaults")
    assert f"horizon: {deleted[:12]}" in drafted.out, drafted.out + drafted.err
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    world.git(repo, "push", "-q", "origin", "main")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 1, converged.out
    assert (converged.json()["error"]["code"], converged.json()["error"]["next"]) == ("E-CONVERGE-START", "tessr fix")


# -- the older horizon after a clear, judged before the first configuration's own --------------------------------------

def older_side(world, fetch_witness: bool) -> tuple[Path, str, str]:
    """AC-354's branch carrying an older horizon, edited and merged into `main` after the clear landed, in a second
    clone that fetched the clear's witness by hand or not; the merge left uncommitted, its conflict taken from the
    branch: the clone, the older start and S1."""
    remote, repo, deleted, start = purged_plan(world)
    for target in (deleted, start):
        moved = printed(world, repo, f"tessr setup horizon {target}")
        printed(world, repo, last_next(moved.stdout))
        ok(world.tessr(repo, "setup", "converge"), "converge the move")
        if target == deleted:
            world.git(repo, "branch", "side")
    cleared(world, repo)
    side = world.clone(remote, "side-clone")
    world.git(side, "fetch", "-q", str(repo), "side:side")
    if fetch_witness:
        world.git(side, "fetch", "-q", "origin", f"+{CLEARED}:refs/tessera/fetched-cleared/origin")
    world.git(side, "checkout", "-q", "side")
    text = (side / ".tessera/registries.toml").read_text("utf-8").replace("Architecture decision records", "Decisions")
    write_lf(side / ".tessera/registries.toml", text)
    world.commit_all(side, "side edits the configuration")
    world.git(side, "checkout", "-q", "main")
    world.git(side, "merge", "-q", "--no-ff", "--no-commit", "side", check=False)
    world.git(side, "checkout", "--theirs", ".")
    world.git(side, "add", "-A")
    return side, deleted, start


def start_refusal(errors: list[dict]) -> dict:
    refused = [error for error in errors if error["code"] == "E-CHECK-START"]
    assert refused, f"no E-CHECK-START among {[error['code'] for error in errors]}"
    return refused[0]


def test_ac354_an_older_horizon_merged_after_the_clear_is_refused_by_the_commit_hook(world):
    side, deleted, start = older_side(world, fetch_witness=True)
    ok(world.tessr(side, "setup", "hooks"), "hooks")
    done = printed(world, side, "git commit -q --no-edit", code=1)
    assert "error[E-CHECK-START]" in done.stdout + done.stderr, done.stdout + done.stderr
    assert f"found {deleted[:12]}, which does not descend from the horizon {start[:12]}" in done.stdout + done.stderr


def test_ac354_an_older_horizon_merged_after_the_clear_is_refused_where_the_witness_was_never_fetched_by_hand(world):
    side, deleted, start = older_side(world, fetch_witness=False)
    world.git(side, "commit", "-q", "--no-edit")
    refusal = start_refusal(world.tessr(side, "check", "--tree", "HEAD", "--json").json()["errors"])
    assert refusal["found"] == f"{deleted[:12]}, which does not descend from the horizon {start[:12]}", refusal


def test_ac354_an_older_horizon_merged_after_the_clear_is_refused_by_the_hook_where_the_witness_was_never_fetched(
        world):
    side, deleted, start = older_side(world, fetch_witness=False)
    ok(world.tessr(side, "setup", "hooks"), "hooks")
    done = printed(world, side, "git commit -q --no-edit", code=1)
    assert "error[E-CHECK-START]" in done.stdout + done.stderr, done.stdout + done.stderr


def test_ac354_the_newest_start_reached_by_a_merge_on_the_first_parent_path_refuses_an_older_one(world):
    """The start moved to S1 on a branch merged into `main` with a merge commit, then the configuration removed as a
    clear's commit removes it: a fresh clone, holding neither the witness nor a Ledger head, walks `main`'s first-parent
    history, meets S1 at the merge, and refuses a branch carrying S0 merged after."""
    remote = world.bare()
    seed = world.repo("seed")
    write_lf_dir(seed / f"docs/adr/ADR-{1}.md", "# ADR-1 — First\n\nBody.\n")
    s0 = world.commit_all(seed, "S0")
    world.write_config(seed, HEAD + f'\n[horizon]\nstart = "{s0}"\n', "origin")
    world.commit_all(seed, "configuration at S0")
    world.git(seed, "branch", "side")
    world.git(seed, "switch", "-q", "-c", "move")
    write_lf(seed / f"docs/adr/ADR-{1}.md", "# ADR-1 — First\n\nBody, edited.\n")
    s1 = world.commit_all(seed, "S1")
    world.write_config(seed, HEAD + f'\n[horizon]\nstart = "{s1}"\n', "origin")
    world.commit_all(seed, "move the horizon to S1")
    world.git(seed, "switch", "-q", "main")
    world.git(seed, "merge", "-q", "--no-ff", "-m", "merge the move", "move")
    world.git(seed, "rm", "-q", "-r", ".tessera")
    world.git(seed, "commit", "-q", "-m", "Clear Tessera")
    world.git(seed, "switch", "-q", "side")
    text = (seed / ".tessera/registries.toml").read_text("utf-8").replace("Architecture decision records", "Decisions")
    write_lf(seed / ".tessera/registries.toml", text)
    world.commit_all(seed, "side edits the configuration")
    world.git(seed, "switch", "-q", "main")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main", "side")
    fresh = world.clone(remote, "fresh")
    world.git(fresh, "fetch", "-q", "origin", "side:side")
    world.git(fresh, "merge", "-q", "--no-ff", "--no-commit", "side", check=False)
    world.git(fresh, "checkout", "--theirs", ".")
    world.git(fresh, "add", "-A")
    world.git(fresh, "commit", "-q", "--no-edit")
    refusal = start_refusal(world.tessr(fresh, "check", "--tree", "HEAD", "--json").json()["errors"])
    assert refusal["found"] == f"{s0[:12]}, which does not descend from the horizon {s1[:12]}", refusal


@pytest.mark.parametrize("fetched", ["after-both-moves", "between-the-moves"])
def test_ac354_a_teammate_clone_holding_ledger_heads_refuses_an_older_horizon_committed_after_the_clear(world, fetched):
    """ADR-6.2: while the Desired state holds no configuration, the gate always walks, and takes the newest of the
    clone's Ledger heads, its view of the witness and the history's start. A teammate's clone fetched the Ledgers
    before the clear, after both moves of the horizon or between them, its heads then recording the older start, and
    pulls the clear with git alone: on the branch carrying the older start, the commit of its configuration, a tree
    that installs Tessera again, is refused `E-CHECK-START` through the hook."""
    remote, repo, deleted, start = purged_plan(world)
    mate = None
    for target in (deleted, start):
        moved = printed(world, repo, f"tessr setup horizon {target}")
        printed(world, repo, last_next(moved.stdout))
        ok(world.tessr(repo, "setup", "converge"), "converge the move")
        if target == deleted:
            world.git(repo, "branch", "side")
            if fetched == "between-the-moves":
                mate = world.clone(remote, "mate")
                ok(world.tessr(mate, "system", "fetch"), "fetch")
    if mate is None:
        mate = world.clone(remote, "mate")
        ok(world.tessr(mate, "system", "fetch"), "fetch")
    ok(world.tessr(mate, "setup", "hooks"), "hooks")
    cleared(world, repo)
    world.git(mate, "pull", "-q", "--no-rebase", "origin", "main")
    world.git(mate, "fetch", "-q", str(repo), "side:side")
    world.git(mate, "checkout", "-q", "side")
    text = (mate / ".tessera/registries.toml").read_text("utf-8").replace("Architecture decision records", "Decisions")
    write_lf(mate / ".tessera/registries.toml", text)
    world.git(mate, "add", "-A")
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    done = run_bounded([git_shell("sh"), "-c", "git commit -q -m 'side edits the configuration'"], cwd=mate, env=env,
                       capture_output=True,
                       encoding="utf-8")
    assert done.returncode == 1 and "E-CHECK-START" in done.stdout + done.stderr, done.stdout + done.stderr
