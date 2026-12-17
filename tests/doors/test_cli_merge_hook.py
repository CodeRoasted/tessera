"""AC-320, AC-463: `tessr setup hooks` installs a `pre-merge-commit` hook beside the `pre-commit` hook, both running
the one gate, so a merge git completes on its own is refused when it holds a finding, and both refusing with a `next:`
where no `tessr` is on the PATH (ADR-26.2.18)."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from support.union import fetched_clone, git_run, landed_remote, merge_head, shown, union_remote
from support.world import REPO, write_lf
from tessr.foundation.wire import INSTALL_LINE, INSTALL_LINES_WRITTEN, hook_guard

PRE_COMMIT = ".git/hooks/pre-commit"
PRE_MERGE = ".git/hooks/pre-merge-commit"
NOT_COMMITTING = "Not committing merge; use 'git commit' to complete the merge."
HOOKS_NEXT = ("make this line the first command of that hook, or add it to the configuration of the tool that runs it: "
              '"tessr system pre-commit || exit $?"')
RISK_ROW = "| RISK-1 | Supplier outage |  |"
WROTE_FETCH = "wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers"
UNCHANGED_FETCH = "unchanged remote.origin.fetch"
FETCH_NEXT = "next: tessr system fetch"
"""What `tessr setup hooks` prints after the hooks' lines in a clone of a remote whose ledgers it never fetched
(ADR-2.2): the fetch lines it writes, then the fetch that brings the ledgers."""


def version(world, repo: Path) -> str:
    printed = world.tessr(repo, "--version")
    return printed.out.split(" ", 1)[1].split(",", 1)[0]


def script(mark: str, version_text: str, line: str = INSTALL_LINE) -> bytes:
    """The four-line hook a build of `version_text` wrote at `mark`, its guard naming the install `line`."""
    return (f"#!/bin/sh\n# Tessera {mark} hook (tessr {version_text}); edits are replaced.\n{hook_guard(mark, line)}\n"
            "exec tessr system pre-commit\n").encode("utf-8")


def clone(world, name: str = "clone") -> Path:
    remote, _ = union_remote(world)
    return world.clone(remote, name)


def test_ac320_setup_hooks_writes_both_hooks_then_leaves_them(world):
    repo = clone(world)
    written = world.tessr(repo, "setup", "hooks")
    assert (written.code, written.out.splitlines()) == (
        0, [f"wrote {PRE_COMMIT}", f"wrote {PRE_MERGE}", WROTE_FETCH, FETCH_NEXT]), shown(written)
    assert (repo / PRE_MERGE).read_bytes() == script("pre-merge-commit", version(world, repo))
    assert (repo / PRE_COMMIT).read_bytes() == script("pre-commit", version(world, repo))
    for hook in (PRE_COMMIT, PRE_MERGE):
        assert os.name == "nt" or stat.S_IMODE((repo / hook).stat().st_mode) == 0o755, hook
    before = {hook: ((repo / hook).read_bytes(), (repo / hook).stat().st_mtime_ns) for hook in (PRE_COMMIT, PRE_MERGE)}
    again = world.tessr(repo, "setup", "hooks")
    assert again.out.splitlines() == [f"unchanged {PRE_COMMIT}", f"unchanged {PRE_MERGE}", UNCHANGED_FETCH,
                                      FETCH_NEXT], shown(again)
    answer = world.tessr(repo, "setup", "hooks", "--json").json()
    assert answer["hooks"] == [{"path": PRE_COMMIT, "changed": False}, {"path": PRE_MERGE, "changed": False}], answer
    assert "path" not in answer and "changed" not in answer, answer
    assert {hook: ((repo / hook).read_bytes(), (repo / hook).stat().st_mtime_ns) for hook in before} == before


def test_ac320_a_clone_set_up_by_an_earlier_build_gains_the_merge_hook_by_setup_hooks_and_by_init(world):
    remote, _ = union_remote(world)
    for command in (("setup", "hooks"), ("init",)):
        repo = world.clone(remote, f"clone-{command[-1]}")
        (repo / PRE_COMMIT).parent.mkdir(parents=True, exist_ok=True)
        (repo / PRE_COMMIT).write_bytes(script("pre-commit", version(world, repo)))
        (repo / PRE_COMMIT).chmod(0o755)
        result = world.tessr(repo, *command)
        assert result.code == 0, shown(result)
        lines = result.out.splitlines()
        at = lines.index(f"unchanged {PRE_COMMIT}")
        assert lines[at:at + 2] == [f"unchanged {PRE_COMMIT}", f"wrote {PRE_MERGE}"], (command, shown(result))


def test_ac320_both_hooks_go_where_core_hooks_path_names(world):
    repo = clone(world)
    world.git(repo, "config", "core.hooksPath", ".githooks")
    written = world.tessr(repo, "setup", "hooks")
    assert written.out.splitlines() == ["wrote .githooks/pre-commit", "wrote .githooks/pre-merge-commit", WROTE_FETCH,
                                        FETCH_NEXT], shown(written)
    assert not (repo / PRE_COMMIT).exists() and not (repo / PRE_MERGE).exists()


def test_ac320_an_earlier_builds_merge_hook_is_replaced_and_the_users_own_is_kept_with_the_notice(world):
    repo = clone(world)
    (repo / PRE_MERGE).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / PRE_MERGE, "#!/bin/sh\n# Tessera pre-merge-commit hook (tessr 0.0.1); edits are replaced.\n"
                               "exec tessr system pre-commit\n")
    replaced = world.tessr(repo, "setup", "hooks")
    assert replaced.out.splitlines() == [f"wrote {PRE_COMMIT}", f"wrote {PRE_MERGE}", WROTE_FETCH, FETCH_NEXT], \
        shown(replaced)
    assert (repo / PRE_MERGE).read_bytes() == script("pre-merge-commit", version(world, repo))
    (repo / PRE_COMMIT).unlink()
    write_lf(repo / PRE_MERGE, "#!/bin/sh\n# the team's merge hook\nexit 0\n")
    foreign = (repo / PRE_MERGE).read_bytes()
    kept = world.tessr(repo, "setup", "hooks")
    assert (kept.code, kept.err) == (0, ""), shown(kept)
    assert kept.out.splitlines() == [
        f"wrote {PRE_COMMIT}",
        f"tessr: notice[hook]: {PRE_MERGE}: a pre-merge-commit hook Tessera did not write, and tessr cannot see "
        "whether it runs the gate: commits are checked here only if it does",
        f"  next: {HOOKS_NEXT}", UNCHANGED_FETCH, FETCH_NEXT], shown(kept)
    assert (repo / PRE_MERGE).read_bytes() == foreign, "setup hooks replaced a hook it did not write"
    assert (repo / PRE_COMMIT).read_bytes() == script("pre-commit", version(world, repo))


def owner_branches(world, tmp_path) -> tuple[Path, dict[str, str]]:
    """A clone of the landed union remote, its hooks installed, where `side` and `main` each set `RISK-1`'s `Owner`
    cell to another value, each committed: a union merge keeps both rows."""
    remote, env = landed_remote(world, tmp_path)
    repo = fetched_clone(world, remote, "clone")
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "switch", "-q", "-c", "side")
    for branch, owner in (("side", "Ann"), ("main", "Bob")):
        world.git(repo, "switch", "-q", branch)
        risks = repo / "docs/risks.md"
        write_lf(risks, risks.read_text("utf-8").replace(RISK_ROW, f"| RISK-1 | Supplier outage | {owner} |"))
        committed = git_run(repo, env, "commit", "-q", "-am", f"{owner} owns RISK-1")
        assert committed.returncode == 0, committed
    return repo, env


def test_ac320_a_merge_union_keeps_a_row_twice_in_stops_and_completes_once_repaired(world, tmp_path):
    repo, env = owner_branches(world, tmp_path)
    head = world.git(repo, "rev-parse", "HEAD")
    merged = git_run(repo, env, "merge", "--no-edit", "side")
    printed = merged.stdout + merged.stderr
    assert merged.returncode == 1 and "error[E-FORM-ROWS]: docs/risks.md" in printed, merged
    assert printed.rstrip("\n").splitlines()[-1] == NOT_COMMITTING, merged
    assert world.git(repo, "rev-parse", "HEAD") == head and merge_head(world, repo), "the merge made a commit"
    assert "docs/risks.md" in world.git(repo, "diff", "--cached", "--name-only"), "the merged file is not staged"
    risks = repo / "docs/risks.md"
    write_lf(risks, risks.read_text("utf-8").replace("| RISK-1 | Supplier outage | Ann |\n", ""))
    world.git(repo, "add", "docs/risks.md")
    completed = git_run(repo, env, "commit", "--no-edit")
    assert completed.returncode == 0, completed
    assert len(world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3, "no merge commit"


def test_ac320_merge_no_verify_skips_the_hook(world, tmp_path):
    repo, env = owner_branches(world, tmp_path)
    merged = git_run(repo, env, "merge", "--no-edit", "--no-verify", "side")
    assert merged.returncode == 0 and not merge_head(world, repo), merged


def test_ac320_a_pull_that_merges_a_finding_stops_the_same_way(world, tmp_path):
    remote, env = landed_remote(world, tmp_path)
    first, second = fetched_clone(world, remote, "first"), fetched_clone(world, remote, "second")
    assert world.tessr(second, "setup", "hooks").code == 0
    world.git(second, "config", "pull.rebase", "false")
    for repo, owner in ((first, "Ann"), (second, "Bob")):
        risks = repo / "docs/risks.md"
        write_lf(risks, risks.read_text("utf-8").replace(RISK_ROW, f"| RISK-1 | Supplier outage | {owner} |"))
        assert git_run(repo, env, "commit", "-q", "-am", f"{owner} owns RISK-1").returncode == 0
    world.git(first, "push", "-q", "origin", "main")
    pulled = git_run(second, env, "pull", "--no-edit", "origin", "main")
    assert pulled.returncode == 1 and "E-FORM-ROWS" in pulled.stdout + pulled.stderr and merge_head(world, second), \
        pulled


def test_ac320_a_merge_of_two_minted_rows_completes(world, tmp_path):
    remote, env = landed_remote(world, tmp_path)
    repo = fetched_clone(world, remote, "clone")
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "switch", "-q", "-c", "side")
    for branch, title in (("side", "Vendor lock-in"), ("main", "Key person")):
        world.git(repo, "switch", "-q", branch)
        assert world.tessr(repo, "mint", "risk", title).code == 0
        assert git_run(repo, env, "commit", "-q", "-am", title).returncode == 0
    merged = git_run(repo, env, "merge", "--no-edit", "side")
    assert merged.returncode == 0, merged
    assert len(world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3, "no merge commit"
    text = (repo / "docs/risks.md").read_text("utf-8")
    assert "| Vendor lock-in |" in text and "| Key person |" in text, text


def test_ac320_setup_help_describes_the_hooks(world):
    repo = clone(world)
    helped = world.tessr(repo, "setup", "-h")
    assert any(line.split() == ["hooks", *"install the hooks: tessr check on what you commit or merge".split()]
               for line in helped.out.splitlines()), shown(helped)


@pytest.mark.reads_repository
def test_ac463_the_hooks_install_line_is_the_first_hours_and_every_form_a_build_wrote_is_recognised(world):
    """AC-463: the `next:` of a hook that finds no `tessr` is the install line of the first hour's chapter; `setup
    clear` deletes a three-line hook and a four-line hook of any version and keeps one with a byte changed; a hook
    Tessera did not write that holds the guard for its own name before the gate is recognised, and one holding the
    other hook's guard is named, its gate line lost."""
    chapter = (REPO / "docs/user-guide/001-start-here.md").read_text("utf-8")
    assert f"```\n{INSTALL_LINE}\n```" in chapter, "the first hour's install block is not the hook's next: line"
    repo = clone(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    earlier = (b"#!/bin/sh\n# Tessera pre-commit hook (tessr 0.0.1); edits are replaced.\n"
               b"exec tessr system pre-commit\n")
    current = script("pre-merge-commit", "0.0.2")
    for path, text in ((PRE_COMMIT, earlier), (PRE_MERGE, current)):
        (repo / path).write_bytes(text)
    plan = world.tessr(repo, "setup", "clear", "--plan", "--json").json()
    assert sorted(plan["hooks"]) == [PRE_COMMIT, PRE_MERGE], plan
    (repo / PRE_MERGE).write_bytes(current.replace(b"is refused", b"is refuse!"))
    plan = world.tessr(repo, "setup", "clear", "--plan", "--json").json()
    assert plan["hooks"] == [PRE_COMMIT], f"a four-line hook with one byte changed is kept: {plan}"
    own = f"#!/bin/sh\n# the gate\n{hook_guard('pre-commit', INSTALL_LINE)}\nexec tessr system pre-commit\n".encode(
        "utf-8")
    (repo / PRE_COMMIT).write_bytes(own)
    shown = world.tessr(repo, "setup", "hooks")
    assert (shown.code, shown.out.splitlines()[0], shown.err) == (0, "unchanged .git/hooks/pre-commit", ""), (
        shown.out + shown.err)
    other = (f"#!/bin/sh\n# the gate\n{hook_guard('pre-merge-commit', INSTALL_LINE)}\nexec tessr system pre-commit\n"
             .encode("utf-8"))
    (repo / PRE_COMMIT).write_bytes(other)
    answer = world.tessr(repo, "setup", "hooks", "--json").json()
    assert answer.get("lost") == [{"path": PRE_COMMIT, "line": 4}], answer


@pytest.mark.parametrize("line", INSTALL_LINES_WRITTEN)
def test_ac463_a_hook_an_earlier_build_wrote_keeps_its_line_until_setup_hooks_rewrites_it(world, line):
    """AC-463: a four-line hook whose guard names an install line an earlier build wrote, with no `tessr` on the PATH,
    refuses the commit with that line as its `next:`; `setup clear --plan` lists it for deletion; `setup hooks`
    rewrites it to the current line and prints `wrote`. A hook Tessera did not write holding that guard before the
    gate is reported `unchanged`, with nothing on standard error."""
    assert line != INSTALL_LINE
    repo = clone(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    old = script("pre-commit", "0.0.2", line)
    (repo / PRE_COMMIT).write_bytes(old)
    write_lf(repo / "note.md", "Note.\n")
    world.git(repo, "add", "note.md")
    committed = git_run(repo, {**world.env, "PATH": "/usr/bin:/bin"}, "commit", "-q", "-m", "note")
    assert committed.returncode != 0 and committed.stderr.splitlines()[1:2] == [f"  next: {line}"], (
        committed.stdout + committed.stderr)
    plan = world.tessr(repo, "setup", "clear", "--plan", "--json").json()
    assert PRE_COMMIT in plan["hooks"], f"a hook with the {line!r} guard is not listed for deletion: {plan}"
    rewritten = world.tessr(repo, "setup", "hooks")
    assert (rewritten.code, rewritten.out.splitlines()[0]) == (0, f"wrote {PRE_COMMIT}"), shown(rewritten)
    assert (repo / PRE_COMMIT).read_bytes() == script("pre-commit", version(world, repo)), "not the current hook"
    foreign = (f"#!/bin/sh\n# the gate\n{hook_guard('pre-commit', line)}\nexec tessr system pre-commit\n"
               .encode("utf-8"))
    (repo / PRE_COMMIT).write_bytes(foreign)
    kept = world.tessr(repo, "setup", "hooks")
    assert (kept.code, kept.out.splitlines()[0], kept.err) == (0, f"unchanged {PRE_COMMIT}", ""), shown(kept)


def test_ac463_a_merge_with_no_tessr_on_the_path_stops_at_the_merge_hooks_refusal(world):
    repo = clone(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "checkout", "-q", "-b", "side")
    write_lf(repo / "side.md", "Side.\n")
    world.git(repo, "add", "side.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "side")
    world.git(repo, "checkout", "-q", "-")
    write_lf(repo / "main.md", "Main.\n")
    world.git(repo, "add", "main.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "main")
    merged = git_run(repo, {**world.env, "PATH": "/usr/bin:/bin"}, "merge", "--no-edit", "side")
    lines = merged.stderr.splitlines()
    assert merged.returncode != 0 and lines[:2] == [
        "tessr: error[E-HOOK-TESSR]: pre-merge-commit: this hook runs tessr, which is not on the PATH git gave it, so "
        "the merge is not checked and is refused; expected tessr on PATH, or no Tessera hook in this clone, found the "
        "hook and no tessr.", f"  next: {INSTALL_LINE}"], merged.stderr
    assert "Not committing merge" in merged.stdout + merged.stderr, merged.stdout + merged.stderr
    assert merge_head(world, repo), "the refused merge left no MERGE_HEAD"
