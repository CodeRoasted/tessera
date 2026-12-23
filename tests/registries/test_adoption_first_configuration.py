"""AC-421: the first configuration of a repository with history (ADR-8.2, ADR-26.2.3). `tessr init`'s draft installs
the commit hooks; a commit that holds no configuration while none has landed passes the hook with nothing printed;
the commit of the first configuration is judged by its own configuration and passes with the configuration notice;
every refusal before the first landing names `init`'s step 2 line, which ends with `tessr init`. On AC-421's fixture:
a remote whose `main` holds three commits of `docs/adr/001-a.md` and `docs/adr/002-b.md` and no `.tessera/`, and a
clone of it; and on a repository with no remote and the same three commits. Every commit through the hook runs the
hook git installed, with a `tessr` on `PATH` that runs this checkout (`support.check.shim`)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from support.routes import run_route
from support.terminal import POSIX_ONLY
from support.check import offline, shim
from support.lsp import Session
from support.world import run_bounded, write_lf
from tessr import product_version
from tessr.foundation.wire import INSTALL_LINE, hook_guard

DOCUMENTS = (("docs/adr/001-a.md", "# A\n\nThe first decision.\n"),
             ("docs/adr/002-b.md", "# B\n\nThe second decision, after ADR-1.\n"))
"""The two documents of the fixture; `002-b.md` cites `ADR-1` on its line 3, where the editor's reads are asked."""
CITATION = (2, 27)
"""Where `002-b.md` writes `ADR-1`: its 0-based line and the column of its `A`."""
DRAFT_NEXT = 'git add .tessera && git commit -m "Declare Tessera registries" && git push origin main && tessr init'
"""`init`'s draft `next:` on `main` with the remote `origin`, `.tessera` not committed (ADR-26.2.3's table)."""
PUSH_NEXT = "git push origin main && tessr init"
"""ADR-26.2.3's row on `main` with a remote, `.tessera` committed."""
FIRST_NOTICE = ("tessr: notice[config]: the default branch holds no configuration, and this tree declares the first one: "
                "land it")
def hook_script(hook: str, version: str) -> str:
    """The four lines `tessr setup hooks` writes at `hook` (AC-463): its marker, the guard for its name, its gate."""
    return (f"#!/bin/sh\n# Tessera {hook} hook (tessr {version}); edits are replaced.\n{hook_guard(hook, INSTALL_LINE)}\n"
            f"exec tessr system {hook}\n")
"""The bytes `tessr setup hooks` writes at each hook's path (ADR-26.2.18)."""


def history(world, repo: Path) -> None:
    """The fixture's three commits on `main` in `repo`: `001-a.md`, then `002-b.md`, then an edit of `001-a.md`."""
    (repo / "docs/adr").mkdir(parents=True)
    for rel, text in DOCUMENTS:
        write_lf(repo / rel, text)
        world.git(repo, "add", rel)
        world.git(repo, "commit", "-q", "-m", f"Add {rel}")
    write_lf(repo / DOCUMENTS[0][0], DOCUMENTS[0][1] + "\nStill in force.\n")
    world.git(repo, "commit", "-q", "-am", "Edit 001-a.md")


def cloned(world, name: str) -> Path:
    """A clone of a remote whose `main` holds the fixture's history and no `.tessera/`, `main` checked out, no hook
    installed. Each call makes its own remote."""
    seed = world.repo(f"{name}-seed")
    history(world, seed)
    remote = world.bare(f"{name}.git")
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    world.git(seed, "push", "-q", str(remote), "main")
    repo = world.clone(remote, name)
    assert not (repo / ".git/hooks/pre-commit").exists()
    return repo


def committed(world, repo: Path, tmp_path: Path, *argv: str) -> subprocess.CompletedProcess:
    """`git commit <argv>` through the hooks git runs in `repo`, its standard streams captured."""
    return run_bounded(["git", "commit", *argv], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def refused_next(world, repo: Path, *argv: str) -> str:
    """The `next:` of `tessr <argv>`, which must be refused `E-CONFIG-SOURCE` with exit 1."""
    result = world.tessr(repo, *argv, "--json")
    assert result.code == 1, f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
    error = result.error()
    assert error["code"] == "E-CONFIG-SOURCE", error
    return error["next"]


def hover(world, repo: Path):
    """The editor's hover on `ADR-1` in `002-b.md`, in a session of its own."""
    session = Session(world, repo)
    try:
        return session.request("textDocument/hover", {"textDocument": {"uri": (repo / DOCUMENTS[1][0]).as_uri()},
                                                       "position": {"line": CITATION[0], "character": CITATION[1]}})
    finally:
        session.close()


def test_ac421_init_writes_the_draft_and_the_three_hooks_and_names_the_commit_last(world):
    repo = cloned(world, "acme")
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    assert (repo / ".tessera/registries.toml").is_file()
    for hook in ("pre-commit", "pre-merge-commit", "post-merge"):
        written = (repo / ".git/hooks" / hook).read_text("utf-8")
        assert written == hook_script(hook, product_version()), written
    assert init.out.splitlines()[-1] == f"next: {DRAFT_NEXT}", init.out
    again = cloned(world, "acme-json")
    answer = world.tessr(again, "init", "--defaults", "--json")
    assert answer.code == 0, answer.out + answer.err
    assert [step["step"] for step in answer.json()["steps"]] == ["draft", "hooks"], answer.out
    assert answer.json()["next"] == DRAFT_NEXT, answer.out


def test_ac421_before_the_configuration_is_committed_a_commit_holding_none_passes_the_hook_silently(world, tmp_path):
    for name, deleted in (("acme", False), ("acme-deleted", True)):
        repo = cloned(world, name)
        assert world.tessr(repo, "init", "--defaults").code == 0
        if deleted:
            for path in sorted((repo / ".tessera").iterdir()):
                path.unlink()
            (repo / ".tessera").rmdir()
        write_lf(repo / "other.txt", "unrelated work\n")
        world.git(repo, "add", "other.txt")
        done = committed(world, repo, tmp_path, "-q", "-m", "Other work")
        assert done.returncode == 0, f"{name}: exit {done.returncode}\n{done.stdout}{done.stderr}"
        assert done.stdout == "" and done.stderr == "", f"{name}: the hook printed\n{done.stdout}{done.stderr}"


def test_ac421_before_the_configuration_is_committed_every_refusal_names_inits_line(world):
    repo = cloned(world, "acme")
    assert world.tessr(repo, "init", "--defaults").code == 0
    for argv in (("mint", "adr", "X"), ("sync",), ("adopt", "docs/adr"), ("status",)):
        assert refused_next(world, repo, *argv) == DRAFT_NEXT, argv


def test_ac421_the_first_configurations_commit_passes_the_hook_with_the_notice_and_writes_no_ledger(world, tmp_path):
    repo = cloned(world, "acme")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "add", ".tessera")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert staged.code == 0, staged.out + staged.err
    assert staged.json()["projected"]["adr"]["adopted"] == ["ADR-1", "ADR-2"], \
        "each Registry is judged as its initialisation, the ledgers never fetched"
    done = committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries")
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    assert (done.stdout + done.stderr).splitlines() == [FIRST_NOTICE, f"  next: {PUSH_NEXT}"], done.stdout + done.stderr
    assert world.git(repo, "for-each-ref", "refs/tessera") == "", "the hook's adoption wrote a ledger"


def test_ac421_until_the_push_every_refusal_names_the_landing_and_a_provisional_mint_is_served(world, tmp_path):
    repo = cloned(world, "acme")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "add", ".tessera")
    assert committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries").returncode == 0
    for argv in (("mint", "adr", "X"), ("sync",), ("adopt", "docs/adr"), ("retire", "--now", "ADR-1"), ("status",)):
        assert refused_next(world, repo, *argv) == PUSH_NEXT, argv
    assert hover(world, repo) is None, "the editor answered from a configuration no default branch holds"
    world.git(repo, "switch", "-q", "-c", "feature")
    landing = "land the commit of .tessera on main (merge or pull request), and set up this clone: git fetch origin && tessr init"
    for argv in (("mint", "adr", "X"), ("sync",), ("adopt", "docs/adr"), ("retire", "--now", "ADR-1"), ("status",)):
        assert refused_next(world, repo, *argv) == landing, argv
    drafted = world.tessr(repo, "mint", "adr", "Draft", "--provisional", "--json")
    assert drafted.code == 0, drafted.out + drafted.err
    assert world.git(repo, "for-each-ref", "refs/tessera") == "", "a provisional mint wrote a ledger"


def test_ac421_after_the_landing_the_registry_holds_both_documents_and_its_configuration_stays(world, tmp_path):
    repo = cloned(world, "acme")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "add", ".tessera")
    assert committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries").returncode == 0
    landed = run_bounded(["sh", "-c", PUSH_NEXT], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                         encoding="utf-8")
    assert landed.returncode == 0, landed.stdout + landed.stderr
    status = world.tessr(repo, "status", "adr", "--json")
    assert status.code == 0, status.out + status.err
    assert {entry["address"]: (entry["state"], entry["path"]) for entry in status.json()["entries"]} == {
        "ADR-1": ("bound", DOCUMENTS[0][0]), "ADR-2": ("bound", DOCUMENTS[1][0])}, status.out
    minted = world.tessr(repo, "mint", "adr", "X", "--json")
    assert minted.code == 0 and minted.json()["id"] == "ADR-3", minted.out + minted.err
    assert hover(world, repo) is not None, "the editor does not answer from the clone once the configuration landed"
    world.git(repo, "rm", "-q", ".tessera/registries.toml")
    removed = committed(world, repo, tmp_path, "-q", "-m", "Drop the configuration")
    assert removed.returncode == 1 and "E-CONFIG-SOURCE" in removed.stdout + removed.stderr, \
        removed.stdout + removed.stderr
    assert "git merge" not in removed.stdout + removed.stderr, "a commit removing the configuration was told to merge"


def test_ac421_a_hook_tessera_did_not_write_is_kept_and_named_until_it_runs_the_gate(world):
    repo = cloned(world, "acme")
    foreign = "#!/bin/sh\nnpx lint-staged\n"
    write_lf(repo / ".git/hooks/pre-commit", foreign)
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    assert (repo / ".git/hooks/pre-commit").read_text("utf-8") == foreign
    for hook in ("pre-merge-commit", "post-merge"):
        assert (repo / ".git/hooks" / hook).read_text("utf-8") == hook_script(hook, product_version()), hook
    assert init.out.splitlines()[-4:] == [
        "tessr: notice[hook]: .git/hooks/pre-commit: a pre-commit hook Tessera did not write, and tessr cannot see "
        "whether it runs tessr system pre-commit: commits are checked here only if it does",
        "  next: make this line the first command of that hook, or add it to the configuration of the tool that "
        'runs it: "tessr system pre-commit || exit $?"',
        "wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers",
        f"next: {DRAFT_NEXT}"], init.out
    for path in sorted((repo / ".tessera").iterdir()):
        path.unlink()
    answer = world.tessr(repo, "init", "--defaults", "--json")
    assert answer.code == 0, answer.out + answer.err
    assert answer.json()["steps"][-1] == {"step": "hooks", "answer": {
        "hooks": [{"path": ".git/hooks/pre-merge-commit", "changed": False},
                  {"path": ".git/hooks/post-merge", "changed": False}],
        "foreign": [".git/hooks/pre-commit"],
        "fetch": {"remote": "origin", "wrote": [], "removed": [], "kept": False}, "next": "tessr system fetch"}}, \
        answer.out
    write_lf(repo / ".git/hooks/pre-commit", foreign + "# tessr system pre-commit\n")
    commented = world.tessr(repo, "setup", "hooks")
    assert commented.code == 0 and "notice[hook]" in commented.out, "a comment was read as the gate line"
    write_lf(repo / ".git/hooks/pre-commit", "#!/bin/sh\ntessr system pre-commit || exit $?\nnpx lint-staged\n")
    gated = world.tessr(repo, "setup", "hooks")
    assert (gated.code, gated.out.splitlines(), gated.err) == (
        0, ["unchanged .git/hooks/pre-commit", "unchanged .git/hooks/pre-merge-commit", "unchanged .git/hooks/post-merge",
            "unchanged remote.origin.fetch", "next: tessr system fetch"], ""), gated.out + gated.err


def test_ac421_in_an_unborn_repository_the_first_commit_holds_an_unnumbered_document_unregistered(world, tmp_path):
    repo = world.repo("unborn")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-a.md", "# A\n")
    write_lf(repo / "docs/adr/notes.md", "Notes.\n")
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    assert all((repo / ".git/hooks" / hook).is_file() for hook in ("pre-commit", "pre-merge-commit", "post-merge"))
    line = 'git add .tessera docs/adr && git commit -m "Declare Tessera registries" && tessr init'
    assert init.out.splitlines()[-1] == f"next: {line}", init.out
    ran = run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    status = world.tessr(repo, "status", "adr", "--json")
    assert [(entry["address"], entry["state"]) for entry in status.json()["entries"]] == [("ADR-1", "bound")], \
        status.out
    adopted = world.tessr(repo, "adopt", "docs/adr/notes.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    assert [row["id"] for row in adopted.json()["registries"][0]["adopted"]] == ["ADR-2"], adopted.out


def test_ac421_in_local_mode_each_refusal_names_the_commit_or_the_landing_where_the_user_stands(world, tmp_path):
    repo = world.repo("solo")
    history(world, repo)
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    assert all((repo / ".git/hooks" / hook).is_file() for hook in ("pre-commit", "pre-merge-commit", "post-merge"))
    assert refused_next(world, repo, "mint", "adr", "X") == \
        'git add .tessera && git commit -m "Declare Tessera registries" && tessr init'
    world.git(repo, "switch", "-q", "-c", "feature")
    assert refused_next(world, repo, "mint", "adr", "X") == (
        'git add .tessera && git commit -m "Declare Tessera registries"; then land that commit on main (merge or '
        "cherry-pick), and set up this clone: tessr init")
    world.git(repo, "add", ".tessera")
    done = committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries")
    landing = "land the commit of .tessera on main (merge or cherry-pick), and set up this clone: tessr init"
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    assert (done.stdout + done.stderr).splitlines() == [FIRST_NOTICE, f"  next: {landing}"], done.stdout + done.stderr
    assert refused_next(world, repo, "mint", "adr", "X") == landing


def test_ac421_a_hook_that_execs_the_gate_is_recognised(world):
    repo = cloned(world, "acme")
    write_lf(repo / ".git/hooks/pre-commit", "#!/usr/bin/env bash\n# the gate first\n\nexec tessr system pre-commit\n")
    hooked = world.tessr(repo, "setup", "hooks")
    assert (hooked.code, hooked.out.splitlines()) == (
        0, ["unchanged .git/hooks/pre-commit", "wrote .git/hooks/pre-merge-commit", "wrote .git/hooks/post-merge"]), \
        hooked.out + hooked.err


# -- the first-contact routes, each run as its `next:` prints it -------------------------------------------------------

UNGRANTED = f"ADR-{99}"
"""An id the fixture's Registry never grants, written by the documents a commit adds."""


def run_line(world, repo: Path, tmp_path: Path, line: str) -> subprocess.CompletedProcess:
    """`line`, a printed `next:`, run as printed by `sh` in `repo`, with the `tessr` of this checkout first on `PATH`."""
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def last_next(printed: str) -> str:
    lines = [line.strip() for line in printed.splitlines() if line.strip().startswith("next: ")]
    assert lines, f"no next: line in\n{printed}"
    return lines[-1][len("next: "):]


def bound(world, repo: Path, key: str) -> dict[str, tuple[str, str]]:
    status = world.tessr(repo, "status", key, "--json")
    assert status.code == 0, status.out + status.err
    return {entry["address"]: (entry["state"], entry["path"]) for entry in status.json()["entries"]}


def test_ac421_the_drafts_next_with_a_remote_runs_whole_as_printed_and_lands_both_documents(world, tmp_path):
    repo = cloned(world, "acme")
    init = world.tessr(repo, "init", "--defaults")
    ran = run_line(world, repo, tmp_path, last_next(init.out))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "error[" not in ran.stdout + ran.stderr, ran.stdout + ran.stderr
    assert FIRST_NOTICE in ran.stdout + ran.stderr, "the first configuration's commit was not judged by the hook"
    assert bound(world, repo, "adr") == {"ADR-1": ("bound", DOCUMENTS[0][0]), "ADR-2": ("bound", DOCUMENTS[1][0])}


def test_ac421_the_drafts_next_in_local_mode_runs_whole_as_printed_and_lands_both_documents(world, tmp_path):
    repo = world.repo("solo")
    history(world, repo)
    init = world.tessr(repo, "init", "--defaults")
    ran = run_line(world, repo, tmp_path, last_next(init.out))
    assert ran.returncode == 0 and "error[" not in ran.stdout + ran.stderr, ran.stdout + ran.stderr
    assert bound(world, repo, "adr") == {"ADR-1": ("bound", DOCUMENTS[0][0]), "ADR-2": ("bound", DOCUMENTS[1][0])}


def test_ac421_an_empty_repositorys_draft_next_runs_whole_as_printed(world, tmp_path):
    repo = world.repo("void")
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    ran = run_line(world, repo, tmp_path, last_next(init.out))
    assert ran.returncode == 0 and "error[" not in ran.stdout + ran.stderr, ran.stdout + ran.stderr
    assert bound(world, repo, "adr") == {}


def test_ac421_the_first_configurations_commit_refuses_a_citation_its_own_configuration_refuses(world, tmp_path):
    """Judged by its own configuration, the first configuration's commit is judged whole: a document it adds citing
    an id its Registry never grants is refused, and the commit is not made."""
    repo = cloned(world, "acme")
    assert world.tessr(repo, "init", "--defaults").code == 0
    write_lf(repo / "docs/adr/003-c.md", f"# C\n\nAfter {UNGRANTED}.\n")
    world.git(repo, "add", ".tessera", "docs/adr/003-c.md")
    done = committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries")
    assert done.returncode == 1 and "error[E-CITE-UNKNOWN]" in done.stdout + done.stderr, done.stdout + done.stderr
    assert world.git(repo, "rev-list", "--count", "HEAD").strip() == "3", "the refused commit was made"


def test_ac421_before_the_landing_a_commit_on_the_branch_holding_the_configuration_is_judged(world, tmp_path):
    """The configuration committed and not pushed: a later commit on that branch holds it, so it is judged by it."""
    repo = cloned(world, "acme")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "add", ".tessera")
    assert committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries").returncode == 0
    write_lf(repo / "notes.md", f"After {UNGRANTED}.\n")
    world.git(repo, "add", "notes.md")
    done = committed(world, repo, tmp_path, "-q", "-m", "Notes")
    assert done.returncode == 1 and "error[E-CITE-UNKNOWN]" in done.stdout + done.stderr, done.stdout + done.stderr


def test_ac421_after_the_landing_a_configuration_moved_away_is_refused_by_the_hook(world, tmp_path):
    repo = cloned(world, "acme")
    init = world.tessr(repo, "init", "--defaults")
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    world.git(repo, "mv", ".tessera/registries.toml", ".tessera/registries.toml.bak")
    done = committed(world, repo, tmp_path, "-q", "-m", "Park the configuration")
    assert done.returncode == 1 and "E-CONFIG-SOURCE" in done.stdout + done.stderr, done.stdout + done.stderr


def test_ac421_a_second_clone_that_never_ran_init_mints_after_the_landed_ledger_and_is_told_its_commits_are_unchecked(
        world, tmp_path):
    repo = cloned(world, "acme")
    init = world.tessr(repo, "init", "--defaults")
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    other = world.clone(Path(world.git(repo, "remote", "get-url", "origin").strip()), "other")
    minted = world.tessr(other, "mint", "adr", "C")
    assert (minted.code, minted.out.splitlines()) == (0, ["ADR-3\tdocs/adr/003-c.md"]), minted.out + minted.err
    assert minted.err.splitlines()[-2:] == [
        "tessr: notice[hook]: this clone has no pre-commit hook: its commits are not checked",
        "  next: tessr setup hooks"], minted.err


# -- foreign hooks: kept, named, and the gate they run -----------------------------------------------------------------

HUSKY_H = """\
#!/usr/bin/env sh
[ "$HUSKY" = "2" ] && set -x
n=$(basename "$0")
s=$(dirname "$(dirname "$0")")/$n
[ ! -f "$s" ] && exit 0
[ "${HUSKY-}" = "0" ] && exit 0
export PATH="node_modules/.bin:$PATH"
sh -e "$s" "$@"
c=$?
[ $c != 0 ] && echo "husky - $n script failed (code $c)"
exit $c
"""
"""husky 9's `.husky/_/h`, every wrapper's body: it runs `.husky/<hook>` under `sh -e` (husky 9.1, trimmed of its
deprecation notices)."""
HUSKY_WRAPPER = '#!/usr/bin/env sh\n. "$(dirname "$0")/h"\n'
"""husky 9's `.husky/_/<hook>`, which git runs through `core.hooksPath = .husky/_`."""
LEFTHOOK = """\
#!/bin/sh

if [ "$LEFTHOOK_VERBOSE" = "1" -o "$LEFTHOOK_VERBOSE" = "true" ]; then
  set -x
fi

if [ "$LEFTHOOK" = "0" ]; then
  exit 0
fi

call_lefthook()
{
  if lefthook -h >/dev/null 2>&1
  then
    lefthook "$@"
  else
    echo "Can't find lefthook in PATH"
  fi
}

call_lefthook run "pre-commit" "$@"
"""
"""The hook `lefthook install` writes at `.git/hooks/pre-commit`, trimmed of its other lookups."""
PRE_COMMIT_FRAMEWORK = """\
#!/usr/bin/env bash
# File generated by pre-commit: https://pre-commit.com
# ID: 138fd403232d2ddd5efb44317e38bf03
ARGS=(hook-impl --config=.pre-commit-config.yaml --hook-type=pre-commit)
HERE="$(cd "$(dirname "$0")" && pwd)"
ARGS+=(--hook-dir "$HERE" -- "$@")
exec python3 -mpre_commit "${ARGS[@]}"
"""
"""The hook `pre-commit install` writes, its interpreter lookup trimmed."""


def landed_clone(world, tmp_path: Path, name: str) -> Path:
    """A clone of AC-421's fixture whose first configuration has landed through the draft's `next:`."""
    repo = cloned(world, name)
    init = world.tessr(repo, "init", "--defaults")
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    return repo


def refused_by_the_hook(world, repo: Path, tmp_path: Path) -> subprocess.CompletedProcess:
    """A document citing an id never granted, committed through the hooks git runs in `repo`."""
    write_lf(repo / "docs/adr/003-c.md", f"# C\n\nAfter {UNGRANTED}.\n")
    world.git(repo, "add", "docs/adr/003-c.md")
    return committed(world, repo, tmp_path, "-q", "-m", "C")


def test_ac421_husky_9s_wrappers_are_kept_and_named_and_the_line_in_its_script_gates_the_commit(world, tmp_path):
    repo = cloned(world, "acme")
    (repo / ".husky/_").mkdir(parents=True)
    write_lf(repo / ".husky/_/h", HUSKY_H)
    for hook in ("pre-commit", "pre-merge-commit", "post-merge"):
        write_lf(repo / ".husky/_" / hook, HUSKY_WRAPPER)
        (repo / ".husky/_" / hook).chmod(0o755)
    write_lf(repo / ".husky/pre-commit", "tessr system pre-commit\n")
    world.git(repo, "config", "core.hooksPath", ".husky/_")
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    assert [line for line in init.out.splitlines() if "notice[hook]" in line] == [
        f"tessr: notice[hook]: .husky/_/{hook}: a {hook} hook Tessera did not write, and tessr cannot see whether it "
        f"runs tessr system {hook}: {checked} checked here only if it does"
        for hook, checked in (("pre-commit", "commits are"), ("pre-merge-commit", "merges are"),
                              ("post-merge", "merge commits are"))], init.out
    for hook in ("pre-commit", "pre-merge-commit", "post-merge"):
        assert (repo / ".husky/_" / hook).read_text("utf-8") == HUSKY_WRAPPER, hook
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    done = refused_by_the_hook(world, repo, tmp_path)
    assert done.returncode == 1 and "error[E-CITE-UNKNOWN]" in done.stdout + done.stderr, done.stdout + done.stderr


def test_ac421_lefthooks_and_the_pre_commit_frameworks_hooks_are_kept_and_named(world):
    """And a hook that runs another `tessr system` command than the gate is no gate."""
    for name, script in (("lefthook", LEFTHOOK), ("framework", PRE_COMMIT_FRAMEWORK),
                         ("fetch", "#!/bin/sh\nexec tessr system fetch\n")):
        repo = cloned(world, name)
        write_lf(repo / ".git/hooks/pre-commit", script)
        init = world.tessr(repo, "init", "--defaults")
        assert init.code == 0, f"{name}: {init.out}{init.err}"
        assert (repo / ".git/hooks/pre-commit").read_text("utf-8") == script, name
        assert "tessr: notice[hook]: .git/hooks/pre-commit: a pre-commit hook Tessera did not write" in init.out, name
        for hook in ("pre-merge-commit", "post-merge"):
            assert (repo / ".git/hooks" / hook).read_text("utf-8") == hook_script(hook, product_version()), name


def test_ac421_a_hand_written_hook_holding_a_recognised_gate_line_refuses_what_it_refuses(world, tmp_path):
    """The two forms ADR-26.2.18 recognises, each the hook's first command, carry the gate's verdict to its exit."""
    for name, script in (("exec", "#!/bin/bash\nexec tessr system pre-commit\n"),
                         ("exit", "#!/bin/sh\ntessr system pre-commit || exit $?\necho linted\n")):
        repo = landed_clone(world, tmp_path, name)
        write_lf(repo / ".git/hooks/pre-commit", script)
        (repo / ".git/hooks/pre-commit").chmod(0o755)
        hooks = world.tessr(repo, "setup", "hooks")
        assert hooks.out.splitlines()[0] == "unchanged .git/hooks/pre-commit", f"{name}: {hooks.out}"
        done = refused_by_the_hook(world, repo, tmp_path)
        assert done.returncode == 1 and "error[E-CITE-UNKNOWN]" in done.stdout + done.stderr, f"{name}: {done.stdout}{done.stderr}"


def test_ac421_a_hook_whose_gate_line_may_lose_its_verdict_is_named_at_that_line(world):
    repo = cloned(world, "acme")
    write_lf(repo / ".git/hooks/pre-commit", "#!/bin/sh\n# tessr system pre-commit, then the linter\n"
                                             "tessr system pre-commit\necho linted\n")
    hooked = world.tessr(repo, "setup", "hooks")
    assert (hooked.code, hooked.err) == (0, ""), hooked.out + hooked.err
    assert hooked.out.splitlines() == [
        "wrote .git/hooks/pre-merge-commit", "wrote .git/hooks/post-merge",
        "tessr: notice[hook]: .git/hooks/pre-commit:3: this line runs tessr system pre-commit, but only the hook's "
        "first command, in one of two exact forms, is known to run with its verdict",
        '  next: make it the first command of that hook, after its #! line: "tessr system pre-commit || exit $?"'], \
        hooked.out
    answer = world.tessr(repo, "setup", "hooks", "--json")
    assert (answer.json()["foreign"], answer.json()["lost"]) == (
        [".git/hooks/pre-commit"], [{"path": ".git/hooks/pre-commit", "line": 3, "runs": "tessr system pre-commit"}]), answer.out
    write_lf(repo / ".git/hooks/pre-commit", "#!/bin/sh\n  tessr   system pre-commit ||  exit $?\necho linted\n")
    exact = world.tessr(repo, "setup", "hooks")
    assert exact.out.splitlines()[:3] == ["unchanged .git/hooks/pre-commit", "unchanged .git/hooks/pre-merge-commit",
                                          "unchanged .git/hooks/post-merge"], exact.out


# -- the forked branch once the configuration has landed, and the gate lines recognised word by word -------------------

def forked_commit(world, repo: Path, tmp_path: Path) -> subprocess.CompletedProcess:
    """A commit through the hooks on a branch forked before the landing, citing an id never granted."""
    world.git(repo, "switch", "-q", "-c", "old", "HEAD~1")
    assert not (repo / ".tessera").exists()
    return refused_by_the_hook(world, repo, tmp_path)


def test_ac421_after_the_landing_a_forked_branchs_commit_is_judged_while_another_remote_holds_no_configuration(
        world, tmp_path):
    """A second remote, `aaa`, whose recorded HEAD names a branch with no configuration, does not hide the landing on
    `origin`: the commit is judged."""
    repo = landed_clone(world, tmp_path, "acme")
    upstream = world.bare("upstream.git")
    world.git(upstream, "symbolic-ref", "HEAD", "refs/heads/main")
    world.git(repo, "push", "-q", str(upstream), "HEAD~1:refs/heads/main")
    world.git(repo, "remote", "add", "aaa", str(upstream))
    world.git(repo, "fetch", "-q", "aaa")
    world.git(repo, "remote", "set-head", "aaa", "--auto")
    done = forked_commit(world, repo, tmp_path)
    assert done.returncode == 1 and "error[E-CONFIG-SOURCE]" in done.stdout + done.stderr, done.stdout + done.stderr


def test_ac421_after_the_landing_a_commit_unstaging_the_configuration_is_judged_with_no_head_recorded(world, tmp_path):
    """The working tree still holds the configuration, so the default branch is located by it, not by a remote's
    recorded HEAD, which this clone lacks."""
    repo = landed_clone(world, tmp_path, "acme")
    world.git(repo, "remote", "set-head", "origin", "-d")
    world.git(repo, "rm", "-q", "--cached", ".tessera/registries.toml")
    done = committed(world, repo, tmp_path, "-q", "-m", "Unstage the configuration")
    assert done.returncode == 1 and "E-CONFIG-SOURCE" in done.stdout + done.stderr, done.stdout + done.stderr


def hook_answer(world, repo: Path, script: bytes) -> dict:
    """`tessr setup hooks --json` with `script` at the clone's pre-commit path."""
    path = repo / ".git/hooks/pre-commit"
    path.write_bytes(script)
    path.chmod(0o755)
    answer = world.tessr(repo, "setup", "hooks", "--json")
    assert answer.code == 0, answer.out + answer.err
    return answer.json()


def test_ac421_a_gate_line_is_compared_word_by_word_and_the_first_lost_line_is_named(world):
    repo = cloned(world, "acme")
    lost = [{"path": ".git/hooks/pre-commit", "line": 2, "runs": "tessr system pre-commit"}]
    for script, foreign, named in (
            (b"#!/bin/sh\nexec\ttessr\tsystem   pre-commit\n", None, None),
            (b"#!/bin/sh\n  tessr system pre-commit\t|| exit $?\necho linted\n", None, None),
            (b"#!/bin/sh\nexec tessr system pre-commit --verbose\ntessr system pre-commit\n", [lost[0]["path"]], lost),
            (b"#!/bin/sh\n", [lost[0]["path"]], None),
            (b"#!/bin/sh\n# exec tessr system pre-commit\n", [lost[0]["path"]], None)):
        answer = hook_answer(world, repo, script)
        assert (answer.get("foreign"), answer.get("lost")) == (foreign, named), (script, answer)


def test_ac421_a_closed_list_of_set_lines_may_precede_the_gate_line(world):
    repo = cloned(world, "acme")
    for strict in ("set -e", "set -u", "set -eu", "set -ue", "set -o errexit", "set -o nounset",
                   "  set   -o\tnounset  # strict", "set -e # stop at the first failure"):
        script = f"#!/bin/sh\n{strict}\n\nexec tessr system pre-commit\n".encode()
        answer = hook_answer(world, repo, script)
        assert (answer.get("foreign"), answer.get("lost")) == (None, None), (strict, answer)
        shown = world.tessr(repo, "setup", "hooks")
        assert (shown.code, shown.out.splitlines()[0], shown.err) == (0, "unchanged .git/hooks/pre-commit", ""), \
            (strict, shown.out, shown.err)
    lost = [{"path": ".git/hooks/pre-commit", "line": 3, "runs": "tessr system pre-commit"}]
    for loose in ("set -o pipefail", "set +e", "set -ex", "set -e -u", "set -eux", "set -o errexit -o nounset",
                  "set -euo pipefail", "set -e; true", "set -e && true", "set", "set -o", "set -E"):
        script = f"#!/bin/sh\n{loose}\nexec tessr system pre-commit\n".encode()
        answer = hook_answer(world, repo, script)
        assert (answer.get("foreign"), answer.get("lost")) == ([lost[0]["path"]], lost), (loose, answer)
    after = hook_answer(world, repo, b"#!/bin/sh\nnpx lint-staged\nset -e\nexec tessr system pre-commit\n")
    assert after.get("foreign") == [".git/hooks/pre-commit"], after


def test_ac421_a_further_declarations_next_ends_with_init_only_where_the_hook_does_not_carry_the_gate(world, tmp_path):
    repo = landed_clone(world, tmp_path, "acme")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/a.md", "# A\n")
    tails = []
    for script in (b"#!/bin/sh\nexec tessr system pre-commit\n",
                   b"#!/bin/sh\ntessr system pre-commit\necho linted\n"):
        hook_answer(world, repo, script)
        declared = world.tessr(repo, "setup", "declare", "docs/notes", "--prefix", "NOTE")
        assert declared.code == 0, declared.out + declared.err
        tails.append(last_next(declared.out).endswith("; then, once adopted: tessr init"))
        world.git(repo, "checkout", "-q", "--", ".tessera/registries.toml")
    assert tails == [False, True], tails


def test_ac421_in_local_mode_a_forked_branchs_commit_is_judged_once_the_configuration_landed(world, tmp_path):
    """The silent pass holds only while the default branch holds no configuration. Local mode has no remote
    HEAD record, and `_unjudged` reads `all([])`, true."""
    repo = world.repo("solo")
    history(world, repo)
    init = world.tessr(repo, "init", "--defaults")
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    done = forked_commit(world, repo, tmp_path)
    assert done.returncode == 1, f"passed silently: {done.stdout!r} {done.stderr!r}"


def test_ac421_a_clone_with_no_remote_head_record_judges_a_forked_branchs_commit(world, tmp_path):
    """A clone made by git init, remote add and fetch, or one whose record was deleted, records no origin/HEAD."""
    repo = landed_clone(world, tmp_path, "acme")
    world.git(repo, "remote", "set-head", "origin", "-d")
    done = forked_commit(world, repo, tmp_path)
    assert done.returncode == 1, f"passed silently: {done.stdout!r} {done.stderr!r}"
    assert last_next(done.stdout + done.stderr) == "git fetch origin && git remote set-head origin --auto", \
        done.stdout + done.stderr


def test_ac421_a_stale_remote_head_record_is_trusted_and_set_head_repairs_it(world, tmp_path):
    """ADR-8.2: a `HEAD` record naming a branch the clone holds is the default branch for every command. Recorded at
    `legacy`, a branch the default branch was renamed from, which holds no configuration, the hook passes a forked
    branch's commit as every command reads that record; once `git remote set-head origin --auto` repairs it, the same
    commit is refused, its `next:` the merge that brings the configuration."""
    repo = landed_clone(world, tmp_path, "acme")
    world.git(repo, "push", "-q", "origin", "HEAD~1:refs/heads/legacy")
    world.git(repo, "fetch", "-q", "origin")
    world.git(repo, "remote", "set-head", "origin", "legacy")
    done = forked_commit(world, repo, tmp_path)
    assert done.returncode == 0, f"the stale record was not trusted: {done.stdout!r} {done.stderr!r}"
    world.git(repo, "reset", "-q", "--soft", "HEAD~1")
    world.git(repo, "remote", "set-head", "origin", "--auto")
    again = committed(world, repo, tmp_path, "-q", "-m", "C")
    assert again.returncode == 1 and "next: git merge origin/main" in again.stdout + again.stderr, \
        again.stdout + again.stderr


def test_ac421_a_recognised_gate_line_the_hook_never_reaches_is_no_gate(world, tmp_path):
    """The notice tells the user to add the line to that hook; added after the pre-commit framework's `exec`, or after
    an `exit`, it is recognised (no notice, `unchanged`) and never runs: a refused commit is made."""
    for name, script in (("after-exit", b"#!/bin/sh\nexit 0\ntessr system pre-commit || exit $?\n"),
                         ("after-exec", b"#!/bin/sh\nexec true\ntessr system pre-commit || exit $?\n"),
                         ("function", b"#!/bin/sh\ngate() {\n  exec tessr system pre-commit\n}\necho linted\n"),
                         ("continuation", b"#!/bin/sh\necho linted \\\nexec tessr system pre-commit\n"),
                         ("heredoc", b"#!/bin/sh\ncat <<EOF\nexec tessr system pre-commit\nEOF\n"),
                         ("if-exit", b"#!/bin/sh\nif true; then exit 0; fi\ntessr system pre-commit || exit $?\n"),
                         ("and-exit", b"#!/bin/sh\ntrue && exit 0\ntessr system pre-commit || exit $?\n"),
                         ("python", b"#!/usr/bin/env python3\nexec tessr system pre-commit\n"),
                         ("no-shebang", b"exec tessr system pre-commit\n"),
                         ("shell-option", b"#!/bin/sh -e\nexec tessr system pre-commit\n")):
        repo = landed_clone(world, tmp_path, name)
        answer = hook_answer(world, repo, script)
        done = refused_by_the_hook(world, repo, tmp_path)
        assert answer.get("foreign") or done.returncode == 1, f"{name}: recognised {answer}, commit exit {done.returncode}"


def test_ac421_a_crlf_hook_git_cannot_run_is_not_recognised_as_the_gate(world, tmp_path):
    repo = landed_clone(world, tmp_path, "crlf")
    answer = hook_answer(world, repo, b"#!/bin/sh\r\nexec tessr system pre-commit\r\n")
    done = refused_by_the_hook(world, repo, tmp_path)
    assert answer.get("foreign"), f"recognised; the hook then fails: {(done.stdout + done.stderr).strip()}"


def test_ac421_an_exact_gate_line_with_a_trailing_comment_is_recognised(world, tmp_path):
    repo = landed_clone(world, tmp_path, "comment")
    answer = hook_answer(world, repo, b"#!/bin/sh\nexec tessr system pre-commit # the gate\n")
    assert "lost" not in answer, f"named a line that carries the verdict as lost: {answer}"


def test_ac421_a_crlf_hook_is_named_for_its_line_endings(world):
    repo = cloned(world, "acme")
    (repo / ".git/hooks").mkdir(parents=True, exist_ok=True)
    (repo / ".git/hooks/pre-commit").write_bytes(b"#!/bin/sh\r\nexec tessr system pre-commit\r\n")
    printed = world.tessr(repo, "setup", "hooks")
    assert printed.code == 0, printed.out + printed.err
    assert printed.out.splitlines()[-2] == (
        "tessr: notice[hook]: .git/hooks/pre-commit: its lines end in CR LF, which the shell cannot run as written"), \
        printed.out
    assert printed.out.splitlines()[-1] == "  next: convert that hook's line endings to LF, then: tessr setup hooks", printed.out


# -- the default branch located, and nothing else, says whether a configuration landed (ADR-8.2) -----------------------

def old_branch_clone(world, tmp_path, *options: str) -> Path:
    """After the landing, a clone of the remote holding only `old`, a branch forked before it, with Tessera's hooks."""
    repo = landed_clone(world, tmp_path, "acme")
    remote = Path(world.git(repo, "remote", "get-url", "origin").strip())
    world.git(repo, "push", "-q", "origin", "HEAD~1:refs/heads/old")
    world.git(repo, "tag", "v1", "main")
    world.git(repo, "push", "-q", "origin", "v1")
    target = remote.parent / f"only-old{len(options)}"
    world.git(remote.parent, "clone", "-q", *options, "--branch", "old", remote.as_uri(), str(target))
    assert world.tessr(target, "setup", "hooks").code == 0
    return target


# -- silent passes the tip rule still lets through ---------------------------------------------------------------------

def test_ac421_a_single_branch_clone_of_a_branch_forked_before_the_landing_judges_its_commits(world, tmp_path):
    repo = old_branch_clone(world, tmp_path, "--single-branch")
    done = refused_by_the_hook(world, repo, tmp_path)
    assert done.returncode == 1, "passed silently: no branch tip of this clone holds the configuration"
    assert "tessr: error[E-CONFIG-SOURCE]: refs/remotes/origin/HEAD: the clone records no default branch for remote " \
           "origin, so the hook cannot tell whether Tessera has landed" in done.stderr, done.stderr
    assert last_next(done.stdout + done.stderr) == ("git remote set-branches --add origin '*' && git fetch origin && "
                                                    "git remote set-head origin --auto"), done.stderr
    fixed = run_line(world, repo, tmp_path, last_next(done.stdout + done.stderr))
    assert fixed.returncode == 0, fixed.stdout + fixed.stderr
    merged = refused_by_the_hook(world, repo, tmp_path)
    assert merged.returncode == 1 and last_next(merged.stdout + merged.stderr) == "git merge origin/main", \
        merged.stdout + merged.stderr


def test_ac421_a_shallow_clone_of_a_branch_forked_before_the_landing_judges_its_commits(world, tmp_path):
    repo = old_branch_clone(world, tmp_path, "--depth", "1")
    done = refused_by_the_hook(world, repo, tmp_path)
    assert done.returncode == 1, "passed silently"


def test_ac421_a_tag_holding_the_configuration_judges_the_commit(world, tmp_path):
    repo = old_branch_clone(world, tmp_path, "--single-branch", "--no-tags")
    world.git(repo, "fetch", "-q", "origin", "tag", "v1")
    done = refused_by_the_hook(world, repo, tmp_path)
    assert done.returncode == 1, "passed silently: the tag v1 holds the configuration"


def test_ac421_a_gate_line_the_shell_never_runs_is_not_recognised(world, tmp_path):
    for name, script in (("function", b"#!/bin/sh\ngate() {\n  exec tessr system pre-commit\n}\necho linted\n"),
                         ("continuation", b"#!/bin/sh\necho linted \\\nexec tessr system pre-commit\n"),
                         ("heredoc", b"#!/bin/sh\ncat <<EOF\nexec tessr system pre-commit\nEOF\n"),
                         ("if-exit", b"#!/bin/sh\nif true; then exit 0; fi\ntessr system pre-commit || exit $?\n"),
                         ("and-exit", b"#!/bin/sh\ntrue && exit 0\ntessr system pre-commit || exit $?\n")):
        repo = landed_clone(world, tmp_path, name)
        answer = hook_answer(world, repo, script)
        done = refused_by_the_hook(world, repo, tmp_path)
        assert answer.get("foreign") or done.returncode == 1, f"{name}: recognised {answer}, commit exit 0"


# -- over-refusal: an unrelated commit refused before the landing, its next a dead end ---------------------------------

def unrelated(world, repo, tmp_path):
    write_lf(repo / "work.txt", "unrelated work\n")
    world.git(repo, "add", "work.txt")
    return committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")


def test_ac421_before_the_push_an_unrelated_commit_on_another_branch_passes(world, tmp_path):
    """The draft committed on main, its push not made yet (a protected branch, a review): work goes on elsewhere."""
    repo = cloned(world, "acme")
    world.tessr(repo, "init", "--defaults")
    world.git(repo, "add", ".tessera")
    assert committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries").returncode == 0
    world.git(repo, "switch", "-q", "-c", "work", "origin/main")
    done = unrelated(world, repo, tmp_path)
    assert done.returncode == 0, f"refused, next: {last_next(done.stdout + done.stderr)}"


def test_ac421_in_local_mode_an_unrelated_commit_on_main_passes_while_the_configuration_waits_on_its_branch(
        world, tmp_path):
    repo = world.repo("solo")
    history(world, repo)
    world.tessr(repo, "init", "--defaults")
    world.git(repo, "switch", "-q", "-c", "setup")
    world.git(repo, "add", ".tessera")
    assert committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries").returncode == 0
    world.git(repo, "switch", "-q", "main")
    done = unrelated(world, repo, tmp_path)
    assert done.returncode == 0, f"refused, next: {last_next(done.stdout + done.stderr)}"


def test_ac421_a_teammate_with_hooks_commits_unrelated_work_while_the_setup_branch_is_in_review(world, tmp_path):
    a = cloned(world, "acme")
    world.tessr(a, "init", "--defaults")
    world.git(a, "switch", "-q", "-c", "tessera-setup")
    world.git(a, "add", ".tessera")
    committed(world, a, tmp_path, "-q", "-m", "Declare Tessera registries")
    world.git(a, "push", "-q", "origin", "tessera-setup")
    b = world.clone(Path(world.git(a, "remote", "get-url", "origin").strip()), "mate")
    assert world.tessr(b, "setup", "hooks").code == 0
    done = unrelated(world, b, tmp_path)
    assert done.returncode == 0, f"refused, next: {last_next(done.stdout + done.stderr)}"



def test_ac421_a_clone_of_an_empty_remote_commits_unrelated_work_silently(world, tmp_path):
    """ADR-8.2: a remote the clone records no ref of, cloned empty, is a default branch with no commit yet."""
    remote = world.bare("empty.git")
    repo = world.clone(remote, "fresh")
    assert world.tessr(repo, "setup", "hooks").code == 0
    write_lf(repo / "work.txt", "work\n")
    world.git(repo, "add", "work.txt")
    done = committed(world, repo, tmp_path, "-q", "-m", "Work")
    assert (done.returncode, done.stdout, done.stderr) == (0, "", ""), done.stdout + done.stderr


def test_ac421_only_a_shell_named_alone_on_the_first_line_runs_the_gate_line_as_its_first_command(world):
    repo = cloned(world, "acme")
    for script in (b"#!/usr/bin/env python3\nexec tessr system pre-commit\n", b"exec tessr system pre-commit\n",
                   b"#!/bin/sh -e\nexec tessr system pre-commit\n", b"#!/usr/bin/env bash -e\nexec tessr system pre-commit\n"):
        answer = hook_answer(world, repo, script)
        assert answer.get("foreign") == [".git/hooks/pre-commit"], (script, answer)
    for script in (b"#!/bin/sh\nexec tessr system pre-commit\n", b"#!/usr/local/bin/bash\n\n# gate\n"
                   b"tessr system pre-commit || exit $? # first\n", b"#!/usr/bin/env zsh\nexec tessr system pre-commit\n"):
        answer = hook_answer(world, repo, script)
        assert "foreign" not in answer, (script, answer)


# -- every remote's default branch located, each refusal's next run as printed -----------------------------------------

def test_ac421_a_fork_remote_with_no_head_record_is_located_by_its_next_and_the_branch_then_told_to_merge(
        world, tmp_path):
    """A fork's `upstream`, added and fetched by hand, records no HEAD: a commit on a branch forked before the landing is
    refused at that record, its `next:` runs as printed, and the same commit is then refused with the merge of the
    default branch that holds the configuration; on `main`, which holds it, unrelated work passes."""
    repo = landed_clone(world, tmp_path, "acme")
    upstream = world.bare("upstream.git")
    world.git(upstream, "symbolic-ref", "HEAD", "refs/heads/main")
    world.git(repo, "push", "-q", str(upstream), "HEAD~1:refs/heads/main")
    world.git(repo, "remote", "add", "upstream", str(upstream))
    world.git(repo, "fetch", "-q", "upstream")
    # git 2.48 and later record a fetched remote's HEAD (`remote.<name>.followRemoteHEAD`), earlier ones never did:
    # the record is removed so that every git leaves the fork's `upstream` as a hand-made fetch leaves it before 2.48
    world.git(repo, "update-ref", "--no-deref", "-d", "refs/remotes/upstream/HEAD")
    world.git(repo, "switch", "-q", "-c", "old", "HEAD~1")
    done = unrelated(world, repo, tmp_path)
    assert done.returncode == 1 and "refs/remotes/upstream/HEAD" in done.stderr, done.stdout + done.stderr
    nxt = last_next(done.stdout + done.stderr)
    assert nxt == "git fetch upstream && git remote set-head upstream --auto", nxt
    assert run_line(world, repo, tmp_path, nxt).returncode == 0
    again = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
    assert again.returncode == 1 and last_next(again.stdout + again.stderr) == "git merge origin/main", \
        again.stdout + again.stderr
    world.git(repo, "reset", "-q", "--hard")
    world.git(repo, "switch", "-q", "main")
    assert unrelated(world, repo, tmp_path).returncode == 0


def test_ac421_in_local_mode_a_remote_pushed_to_is_located_by_the_next_on_a_forked_branch(world, tmp_path):
    repo = world.repo("solo")
    history(world, repo)
    init = world.tessr(repo, "init", "--defaults")
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    world.git(repo, "remote", "add", "origin", str(world.bare("solo-remote.git")))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.git(repo, "switch", "-q", "-c", "old", "HEAD~1")
    done = unrelated(world, repo, tmp_path)
    nxt = last_next(done.stdout + done.stderr)
    assert done.returncode == 1 and nxt == "git fetch origin && git remote set-head origin --auto", \
        done.stdout + done.stderr
    assert run_line(world, repo, tmp_path, nxt).returncode == 0
    again = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
    assert again.returncode == 1 and last_next(again.stdout + again.stderr) == "git merge origin/main", \
        again.stdout + again.stderr


def test_ac421_a_shebang_is_read_as_the_kernel_reads_it_and_an_option_on_it_is_named(world):
    repo = cloned(world, "acme")
    for script, recognised in ((b"#! /bin/sh\nexec tessr system pre-commit\n", True),
                               (b"#!/bin/sh   \nexec tessr system pre-commit\n", True),
                               (b"#!/usr/bin/env zsh\ntessr system pre-commit || exit $?\necho after\n", True),
                               (b"#!/bin/sh -e\nexec tessr system pre-commit\n", False),
                               (b"#!/usr/bin/env -S bash -e\nexec tessr system pre-commit\n", False),
                               (b"\xef\xbb\xbf#!/bin/sh\nexec tessr system pre-commit\n", False)):
        answer = hook_answer(world, repo, script)
        assert (answer["hooks"][0]["path"] == ".git/hooks/pre-commit") is recognised, (script, answer)
        assert answer.get("lost") == (None if recognised else [{"path": ".git/hooks/pre-commit", "line": 2, "runs": "tessr system pre-commit"}]), \
            (script, answer)


def test_ac421_a_remote_whose_tracking_refs_are_all_pruned_is_not_read_as_cloned_empty(world, tmp_path):
    """After the landing, every refs/remotes/origin/* gone (the remote re-pointed and pruned, say): the working tree
    holds the configuration, `locate_coordinate` fails, and `_landed_defaults` returns [] as for a remote cloned
    empty, so a commit removing the configuration passes silently."""
    repo = landed_clone(world, tmp_path, "acme")
    for ref in world.git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes/").split():
        world.git(repo, "update-ref", "--no-deref", "-d", ref)
    assert world.git(repo, "for-each-ref", "refs/remotes/") == "" and \
        world.git(repo, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False) == ""
    world.git(repo, "rm", "-q", "--cached", ".tessera/registries.toml")
    done = committed(world, repo, tmp_path, "-q", "-m", "Drop the configuration")
    assert done.returncode == 1, "a commit removing the landed configuration passed silently"


def test_ac421_a_dangling_remote_head_record_is_unlocated_not_cloned_empty(world, tmp_path):
    """origin/main pruned, origin/HEAD left naming it: the record names a branch the clone does not hold, which the
    hook refuses with its fetch and set-head next, unless no other remote-tracking ref remains."""
    repo = landed_clone(world, tmp_path, "acme")
    world.git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    done = forked_commit(world, repo, tmp_path)
    assert done.returncode == 1, "passed silently"


def test_ac421_in_local_mode_a_remote_added_before_its_first_push_hides_nothing(world, tmp_path):
    """Local mode, landed on main; `git remote add origin <url>` made, nothing pushed or fetched yet: the hook takes
    the remotes' path, finds no ref of origin, and passes a forked branch's commit silently."""
    repo = world.repo("solo")
    history(world, repo)
    init = world.tessr(repo, "init", "--defaults")
    assert run_line(world, repo, tmp_path, last_next(init.out)).returncode == 0
    world.git(repo, "remote", "add", "origin", str(world.bare("solo-remote.git")))
    done = forked_commit(world, repo, tmp_path)
    assert done.returncode == 1, "passed silently"



# -- AC-421: a clone of a remote created empty (ADR-26.2.3) ------------------------------------------------------------

EMPTY_ROUTE = ('git add .tessera docs/adr && git commit -m "Declare Tessera registries" && git push origin main && '
               "git remote set-head origin --auto && tessr init")
STALE_NEXT = "git fetch origin && git remote set-head origin --auto"


def empty_clone(world, name: str) -> tuple[Path, Path]:
    """A bare remote whose `HEAD` names `refs/heads/main` and which holds no commit, cloned, then
    `docs/adr/0001-a.md` and `docs/adr/notes.md` written in the clone; the clone and the remote."""
    remote = world.bare(f"{name}.git")
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    repo = world.clone(remote, name)
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-a.md", "# A\n")
    write_lf(repo / "docs/adr/notes.md", "Notes.\n")
    return repo, remote


def test_ac421_a_clone_of_a_remote_created_empty_reaches_the_set_up_by_the_printed_lines(world, tmp_path):
    repo, remote = empty_clone(world, "fresh")
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 0, init.out + init.err
    assert (repo / ".tessera/registries.toml").is_file()
    assert all((repo / ".git/hooks" / hook).is_file() for hook in ("pre-commit", "pre-merge-commit", "post-merge"))
    assert init.out.splitlines()[-1] == f"next: {EMPTY_ROUTE}", init.out
    before = [world.tessr(repo, *argv) for argv in (("init",), ("status",), ("mint", "adr", "X"), ("check",))]
    assert all(STALE_NEXT not in result.out + result.err for result in before), [r.out + r.err for r in before]
    again = before[0]
    assert again.code == 1 and again.out.splitlines()[1:] == [
        "unchanged .git/hooks/pre-commit", "unchanged .git/hooks/pre-merge-commit", "unchanged .git/hooks/post-merge",
        "unchanged remote.origin.fetch"], again.out
    assert again.err.splitlines()[-1] == f"  next: {EMPTY_ROUTE}", again.err
    ran = run_line(world, repo, tmp_path, EMPTY_ROUTE)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "error[" not in ran.stdout + ran.stderr, ran.stdout + ran.stderr
    status = world.tessr(repo, "status", "adr", "--json")
    assert [(entry["address"], entry["state"]) for entry in status.json()["entries"]] == [("ADR-1", "bound")], \
        status.out
    assert "refs/tessera/alloc/adr" in world.remote_refs(remote), "the remote holds no Ledger of adr"
    check = world.tessr(repo, "check", "--json")
    unregistered = [error["location"] for error in check.json()["errors"] if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert unregistered == [] or all("notes.md" in where for where in unregistered), check.out


def test_ac421_a_clone_holding_a_branch_of_its_remote_and_no_head_record_is_no_empty_remote(world, tmp_path):
    """`refs/remotes/origin/HEAD` deleted from a clone holding `origin/main`: `init` asks the remote and reads
    `origin/main` as it does with the record (AC-272); with the remote unreachable, it is refused at the record, never
    read as a remote created empty."""
    repo = landed_clone(world, tmp_path, "acme")
    recorded = world.tessr(repo, "init")
    world.git(repo, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
    assert world.git(repo, "rev-parse", "--verify", "-q", "refs/remotes/origin/main")
    init = world.tessr(repo, "init")
    assert (init.code, init.out, init.err) == (recorded.code, recorded.out, recorded.err), \
        f"with the record: {recorded.out}{recorded.err}\nwith none: {init.out}{init.err}"
    world.git(repo, "remote", "set-url", "origin", str(tmp_path / "missing.git"))
    init = world.tessr(repo, "init")
    assert init.code == 1 and "E-CONFIG-SOURCE" in init.err and "refs/remotes/origin/HEAD" in init.err, init.err
    assert "git remote set-head origin --auto && tessr init" not in init.err, "read as a remote created empty"


def test_ac421_a_head_record_left_naming_a_pruned_branch_is_no_empty_remote(world, tmp_path):
    repo = landed_clone(world, tmp_path, "acme")
    world.git(repo, "update-ref", "--no-deref", "-d", "refs/remotes/origin/main")
    assert world.git(repo, "for-each-ref", "refs/remotes/origin/") == ""
    init = world.tessr(repo, "init")
    assert init.code == 1 and "E-CONFIG-SOURCE" in init.err, init.err
    assert "git remote set-head origin --auto && tessr init" not in init.err, "read as a remote created empty"


# -- AC-299: the declaration's commit holds the documents its adoption numbers (ADR-26.2.21) ---------------------------

def test_ac299_the_e_init_empty_route_commits_the_documents_it_adopts(world, tmp_path):
    repo = world.repo("odd")
    (repo / "notes").mkdir()
    write_lf(repo / "notes/a.md", "# A\n")
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 1 and "E-INIT-EMPTY" in init.err, init.err
    declared = run_line(world, repo, tmp_path, "tessr setup declare notes --prefix NOTE")
    assert declared.returncode == 0, declared.stdout + declared.stderr
    line = last_next(declared.stdout + declared.stderr)
    assert line.startswith("git add .tessera/registries.toml notes && "), line
    ran = run_route(line, lambda command: run_line(world, repo, tmp_path, command))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "notes/a.md" in world.git(repo, "ls-files").split()
    planned = last_next(ran.stdout + ran.stderr)
    assert planned == "tessr adopt notes --plan; then, once adopted: tessr init", ran.stdout + ran.stderr
    adopted = run_route(planned, lambda command: run_line(world, repo, tmp_path, command))
    assert adopted.returncode == 0, adopted.stdout + adopted.stderr
    status = world.tessr(repo, "status", "notes", "--json")
    assert [(entry["address"], entry["path"]) for entry in status.json()["entries"]] == [("NOTE-1", "notes/a.md")], \
        status.out


def test_ac299_with_history_a_declaration_commits_each_folder_holding_an_untracked_document(world, tmp_path):
    repo = landed_clone(world, tmp_path, "acme")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/a.md", "# A\n")
    write_lf(repo / "docs/adr/003-draft.md", "# Draft\n")
    declared = world.tessr(repo, "setup", "declare", "docs/notes", "--prefix", "NOTE")
    assert declared.code == 0, declared.out + declared.err
    assert last_next(declared.out).startswith("git add .tessera/registries.toml docs/notes && git commit "), \
        "the commit names a folder only the declaration adds: " + declared.out


def test_the_line_a_declaration_with_an_untracked_document_prints_runs_and_lands_the_document(world, tmp_path):
    # refs: ADR-26.2.21, ADR-26.2.24.2
    """In a clone whose hooks are installed, the printed line runs whole, and the commit it makes holds the document the
    declaration's registry numbers."""
    repo = landed_clone(world, tmp_path, "acme")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/a.md", "# A\n")
    declared = world.tessr(repo, "setup", "declare", "docs/notes", "--prefix", "NOTE")
    assert declared.code == 0, declared.out + declared.err
    ran = run_line(world, repo, tmp_path, last_next(declared.out))
    assert ran.returncode == 0, f"{last_next(declared.out)}\n{ran.stdout}{ran.stderr}"
    assert "docs/notes/a.md" in world.git(repo, "ls-tree", "-r", "--name-only", "origin/main").splitlines()


# -- AC-286: a clone whose ledgers were never fetched says so (ADR-26.2.4) ---------------------------------------------


def test_ac286_a_fresh_clone_fetches_once_and_a_failed_fetch_names_the_fetch_then_status(world, tmp_path):
    """ADR-26.2.4 as amended on 2026-12-08: in a fresh clone of a remote whose `main` declares `adr` and whose Ledger
    holds two granted numbers, `tessr status adr` from the command line fetches once and prints the counter 2 and both
    numbers. With the remote unreachable, the counter is unknown, no count and no number is printed, and the last line
    is the fetch then the same `status`; run as printed once the remote is reachable, the counter and both numbers
    follow."""
    repo = landed_clone(world, tmp_path, "acme")
    origin = Path(world.git(repo, "remote", "get-url", "origin").strip())
    fresh = world.clone(origin, "fresh")
    first = world.tessr(fresh, "status", "adr")
    assert first.code == 0, first.out + first.err
    assert "counter 2 · 2 active" in first.out.splitlines()[0], f"the run fetched the Ledger:\n{first.out}"
    assert [line.split(" ", 1)[0] for line in first.out.splitlines()[1:3]] == ["ADR-1", "ADR-2"], first.out
    other = world.clone(origin, "other")
    with offline(world, other):
        shown = world.tessr(other, "status", "adr")
        overview = world.tessr(other, "status")
        answer = world.tessr(other, "status", "adr", "--json").json()
    assert shown.code == 0, shown.out + shown.err
    lines = shown.out.splitlines()
    assert "counter unknown (ledgers not fetched)" in lines[0] and "active" not in lines[0], shown.out
    assert not any(line.startswith("ADR-") for line in lines), shown.out
    assert lines[-1] == "next: tessr system fetch && tessr status adr", shown.out
    assert any(line.split()[:3] == ["adr", "ADR", "unknown"] for line in overview.out.splitlines()), overview.out
    assert overview.out.splitlines()[-1] == "next: tessr system fetch && tessr status", overview.out
    assert (answer["kind"]["counter"], answer["kind"]["fetched"]) == (None, False), answer
    ran = run_line(world, other, tmp_path, answer["next"])
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "counter 2 · 2 active" in ran.stdout, f"the route, run as printed, answers as the first run:\n{ran.stdout}"


# -- an empty hosted remote whose default branch is not main -----------------------------------------------------------

def test_ac421_an_empty_hosted_remote_whose_head_names_trunk_lands_the_first_configuration_by_the_printed_next(
        world, tmp_path):
    """The host's new repository names `trunk` (or `master`) as its HEAD: the clone, empty, checks out that branch, the
    draft names it the default branch, and its `next:`, run whole, pushes it, records the remote's HEAD and converges."""
    for head in ("trunk", "master"):
        bare = world.bare(f"hosted-{head}.git")
        world.git(bare, "symbolic-ref", "HEAD", f"refs/heads/{head}")
        repo = world.clone(bare, f"clone-{head}")
        (repo / "docs/adr").mkdir(parents=True)
        write_lf(repo / "docs/adr/0001-a.md", "# A\n")
        init = world.tessr(repo, "init", "--defaults")
        assert init.code == 0 and f"default branch: {head}" in init.out.splitlines(), init.out + init.err
        line = last_next(init.out)
        assert line == (f'git add .tessera docs/adr && git commit -m "Declare Tessera registries" && git push origin '
                        f"{head} && git remote set-head origin --auto && tessr init"), line
        ran = run_line(world, repo, tmp_path, line)
        assert ran.returncode == 0 and "error[" not in ran.stdout + ran.stderr, ran.stdout + ran.stderr
        assert world.git(repo, "symbolic-ref", "refs/remotes/origin/HEAD").strip() == f"refs/remotes/origin/{head}"
        assert bound(world, repo, "adr") == {"ADR-1": ("bound", "docs/adr/0001-a.md")}


def test_ac421_a_clone_with_no_ledgers_fetched_reads_its_counter_unknown_and_exits_0(world, tmp_path):
    repo = landed_clone(world, tmp_path, "acme")
    other = world.clone(Path(world.git(repo, "remote", "get-url", "origin").strip()), "other")
    with offline(world, other):
        shown = world.tessr(other, "status", "adr")
    assert shown.code == 0, shown.out + shown.err
    assert "counter unknown" in shown.out and "next: tessr system fetch && tessr status adr" in shown.out, shown.out
    assert run_line(world, other, tmp_path, "tessr system fetch").returncode == 0
    assert bound(world, other, "adr") == {"ADR-1": ("bound", DOCUMENTS[0][0]), "ADR-2": ("bound", DOCUMENTS[1][0])}


# -- AC-421: a remote the clone holds no ref of is asked, and the draft's line merges it first (ADR-26.2.3) ------------

def hosted(world, name: str, readme: bool) -> Path:
    bare = world.bare(f"{name}.git")
    world.git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
    if readme:
        seed = world.clone(bare, f"{name}-seed")
        write_lf(seed / "README.md", "# Hosted with a README\n")
        world.git(seed, "add", "README.md")
        world.git(seed, "commit", "-q", "-m", "Initial commit")
        world.git(seed, "push", "-q", "origin", "main")
    return bare


def documents(repo: Path) -> None:
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/0001-a.md", "# A\n")


def landed_by_the_printed_lines(world, repo: Path, tmp_path: Path) -> list[str]:
    """Each printed next run as printed, then git's own advice (`git pull`), until one fails or none is printed."""
    trail = []
    init = world.tessr(repo, "init", "--defaults")
    line = last_next(init.out + init.err)
    for _ in range(4):
        code, shown = typed_line(world, repo, tmp_path, line)
        trail.append(f"{line} -> {code}: {shown.strip().splitlines()[-1:]}")
        if code == 0:
            return trail
        line = last_next(shown)
    return trail


def typed_line(world, repo: Path, tmp_path: Path, line: str) -> tuple[int, str]:
    """`line`, a printed `next:`, typed at a terminal as a person runs it, each question `tessr init` asks answered with
    Enter, its default (`support.guide_replay.at_terminal`): its exit and what the terminal showed."""
    from support.guide_replay import Command, at_terminal

    exits, shown = at_terminal(Command(line, 0, ()), repo, {**world.env, **shim(tmp_path)})
    if repo not in world.clones:
        world.clones.append(repo)
    return exits, shown.decode("utf-8", "replace")


@POSIX_ONLY
def test_ac421_a_remote_added_to_an_existing_repository_holding_a_readme_lands_by_the_printed_lines(world, tmp_path):
    """The commonest hosted start: the host's repository created with a README, a local repository of documents, `git
    remote add origin`, never fetched. Read as empty, the draft's next pushes; git rejects it (fetch first) and advises
    `git pull`, which refuses to merge unrelated histories. No printed line gets out."""
    repo = world.repo("local")
    documents(repo)
    world.git(repo, "remote", "add", "origin", str(hosted(world, "readme", True)))
    trail = landed_by_the_printed_lines(world, repo, tmp_path)
    assert trail[-1].split(" -> ")[1].startswith("0"), "\n".join(trail)


@POSIX_ONLY
def test_ac421_an_empty_clone_whose_teammate_pushed_first_lands_by_the_printed_lines(world, tmp_path):
    bare = hosted(world, "team", False)
    a = world.clone(bare, "a")
    b = world.clone(bare, "b")
    write_lf(b / "README.md", "# Team\n")
    world.git(b, "add", "README.md")
    world.git(b, "commit", "-q", "-m", "README")
    world.git(b, "push", "-q", "origin", "main")
    documents(a)
    trail = landed_by_the_printed_lines(world, a, tmp_path)
    assert trail[-1].split(" -> ")[1].startswith("0"), "\n".join(trail)


def test_ac421_a_clone_that_never_fetched_judges_its_commits_once_the_remote_holds_a_configuration(world, tmp_path):
    """A repository built by `git init` and `git remote add`, never fetched, its hooks installed, while the remote
    holds a landed configuration: asked, the remote holds branches, so a commit citing an ungranted id is refused
    through the hook with the fetch, the record and `tessr init`."""
    landed = landed_clone(world, tmp_path, "acme")
    mate = world.repo("mate")
    world.git(mate, "remote", "add", "origin", world.git(landed, "remote", "get-url", "origin").strip())
    assert world.tessr(mate, "setup", "hooks").code == 0
    (mate / "docs/adr").mkdir(parents=True)
    write_lf(mate / "docs/adr/003-c.md", f"# C\n\nAfter ADR-{99}.\n")
    world.git(mate, "add", "docs/adr/003-c.md")
    done = committed(world, mate, tmp_path, "-q", "-m", "C")
    shown = done.stdout + done.stderr
    assert done.returncode == 1, "passed silently"
    assert "error[E-CONFIG-SOURCE]: refs/remotes/origin/HEAD:" in shown and last_next(shown) == FETCH_ROUTE, shown


FETCH_ROUTE = "git fetch origin && git remote set-head origin --auto && tessr init"


@POSIX_ONLY
@pytest.mark.parametrize("history_of_its_own", [False, True])
def test_ac421_a_remote_added_holding_a_readme_is_asked_then_merged_first(world, tmp_path, history_of_its_own):
    repo = world.repo("local")
    documents(repo)
    if history_of_its_own:
        world.commit_all(repo, "Documents")
    world.git(repo, "remote", "add", "origin", str(hosted(world, "readme", True)))
    assert ls_remotes(world, repo, tmp_path, "init", "--defaults") == 1
    init = world.tessr(repo, "init", "--defaults")
    assert init.code == 1 and not (repo / ".tessera").exists(), init.out + init.err
    assert "error[E-CONFIG-SOURCE]: refs/remotes/origin/HEAD: the clone holds no ref of remote origin, which holds " \
           "branches: fetch it before Tessera reads its default branch" in init.err, init.err
    assert last_next(init.err) == FETCH_ROUTE, init.err
    code, shown = typed_line(world, repo, tmp_path, FETCH_ROUTE)
    merge = "git merge --no-edit --allow-unrelated-histories origin/main && " if history_of_its_own \
        else "git merge --no-edit origin/main && "
    assert last_next(shown).startswith(merge), shown
    code, shown = typed_line(world, repo, tmp_path, last_next(shown))
    assert code == 0, shown
    assert (repo / "README.md").is_file() and (repo / "docs/adr/0001-a.md").is_file()
    status = world.tessr(repo, "status", "adr", "--json")
    assert [(entry["address"], entry["state"]) for entry in status.json()["entries"]] == [("ADR-1", "bound")], \
        status.out


def ls_remotes(world, repo: Path, tmp_path: Path, *argv: str) -> int:
    """How many `git ls-remote` one `tessr <argv>` runs in `repo`, its engine started for it with git's trace, read
    once the command has answered: the engine's stop, a command of its own, is not counted."""
    world.tessr(repo, "system", "engine", "stop")
    trace = tmp_path / f"trace-{len(list(tmp_path.glob('trace-*')))}"
    world.tessr(repo, *argv, env={"GIT_TRACE2": str(trace)})
    read = trace.read_text("utf-8") if trace.exists() else ""
    world.tessr(repo, "system", "engine", "stop")
    return sum(1 for line in read.splitlines() if "cmd_name ls-remote" in line)


def test_ac421_an_empty_remote_is_asked_once_per_command_before_the_push_and_never_after(world, tmp_path):
    repo, _ = empty_clone(world, "fresh")
    assert ls_remotes(world, repo, tmp_path, "init", "--defaults") == 1
    assert ls_remotes(world, repo, tmp_path, "status") == 1
    ran = run_line(world, repo, tmp_path, EMPTY_ROUTE)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ls_remotes(world, repo, tmp_path, "status") == 0


def test_ac421_a_remote_that_does_not_answer_refuses_with_the_fetch(world, tmp_path):
    repo = world.repo("away")
    documents(repo)
    world.git(repo, "remote", "add", "origin", str(world.root / "gone.git"))
    world.write_config(repo, remote="origin")
    status = world.tessr(repo, "status")
    assert status.code == 1 and "refs/remotes/origin/HEAD" in status.err, status.err
    assert last_next(status.err) == "git fetch origin", status.err
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "add", "docs")
    done = committed(world, repo, tmp_path, "-q", "-m", "Documents")
    assert done.returncode == 1 and last_next(done.stdout + done.stderr) == "git fetch origin", \
        done.stdout + done.stderr


def test_ac421_a_remote_that_does_not_answer_within_the_bound_refuses_with_the_fetch(world, tmp_path):
    repo = world.repo("slow")
    documents(repo)
    hanging = tmp_path / "hanging-upload-pack"
    write_lf(hanging, "#!/bin/sh\nexec sleep 60\n")
    hanging.chmod(0o755)
    world.git(repo, "remote", "add", "origin", str(hosted(world, "slow", True)))
    world.git(repo, "config", "remote.origin.uploadpack", hanging.as_posix())  # git runs it with sh, which reads `\\` as an escape
    world.write_config(repo, remote="origin")
    status = world.tessr(repo, "status", "--json")
    assert status.code == 1, status.out + status.err
    errors = status.json()["error"]
    errors = errors if isinstance(errors, list) else [errors]
    assert [(error["code"], error["location"], error["found"], error["next"]) for error in errors] == [
        ("E-CONFIG-SOURCE", "refs/remotes/origin/HEAD", "the remote did not answer within 5 s", "git fetch origin")], \
        errors


def test_ac421_a_refused_side_effect_asks_the_remote_once_whatever_reads_it_after(world, tmp_path):
    repo = world.repo("teammate")
    documents(repo)
    world.git(repo, "remote", "add", "origin", str(hosted(world, "teammate", True)))
    world.write_config(repo, remote="origin")
    assert ls_remotes(world, repo, tmp_path, "mint", "adr", "X") == 1
    minted = world.tessr(repo, "mint", "adr", "X")
    assert minted.code == 1 and last_next(minted.err) == FETCH_ROUTE, minted.out + minted.err


# -- the merge route through a conflict, the request's memory, and offline commits -------------------------------------

@POSIX_ONLY
def test_ac421_a_merge_route_through_a_conflict_lands_by_gits_resolution_then_inits_next(world, tmp_path):
    """Both histories hold a README.md: the draft's merge line stops at git's conflict; resolved as git says and
    committed through the hook, `tessr init` prints the rest of the landing, which runs and binds the document."""
    repo = world.repo("local")
    documents(repo)
    write_lf(repo / "README.md", "# Mine\n")
    world.commit_all(repo, "Documents")
    world.git(repo, "remote", "add", "origin", str(hosted(world, "readme", True)))
    code, shown = typed_line(world, repo, tmp_path, FETCH_ROUTE)
    merge = last_next(shown)
    assert merge.startswith("git merge --no-edit --allow-unrelated-histories origin/main && "), shown
    code, shown = typed_line(world, repo, tmp_path, merge)
    assert code == 1 and "fix conflicts and then commit the result" in shown, shown
    write_lf(repo / "README.md", "# Mine\n\n# Hosted with a README\n")
    world.git(repo, "add", "README.md")
    resolved = committed(world, repo, tmp_path, "--no-edit")
    assert resolved.returncode == 0, resolved.stdout + resolved.stderr
    code, shown = typed_line(world, repo, tmp_path, "tessr init")
    rest = last_next(shown)
    assert rest == 'git add .tessera && git commit -m "Declare Tessera registries" && git push origin main && tessr init', \
        shown
    code, shown = typed_line(world, repo, tmp_path, rest)
    assert code == 0, shown
    assert bound(world, repo, "adr") == {"ADR-1": ("bound", "docs/adr/0001-a.md")}


def test_ac421_a_warm_engine_asks_an_unfetched_remote_again_on_each_request_as_a_cold_one_does(world, tmp_path):
    """The ask is remembered per request, never across requests: once a teammate pushes to the empty remote, the warm
    engine's next answer is the cold engine's, byte for byte, and the hook refuses with the fetch route."""
    repo, remote = empty_clone(world, "fresh")
    assert world.tessr(repo, "init", "--defaults").code == 0
    before = world.tessr(repo, "status")
    assert before.code == 1 and "the remote holds no commit yet" in before.err, before.err
    mate = world.clone(remote, "mate")
    write_lf(mate / "README.md", "# Team\n")
    world.git(mate, "add", "README.md")
    world.git(mate, "commit", "-q", "-m", "README")
    world.git(mate, "push", "-q", "origin", "main")
    warm = world.tessr(repo, "status")
    world.tessr(repo, "system", "engine", "stop")
    cold = world.tessr(repo, "status")
    assert (warm.code, warm.out, warm.err) == (cold.code, cold.out, cold.err), (warm.err, cold.err)
    assert "which holds branches" in warm.err and last_next(warm.err) == FETCH_ROUTE, warm.err


def test_ac421_offline_a_clone_that_fetched_its_remote_asks_nothing_and_commits(world, tmp_path):
    """A remote the clone holds refs of is never asked: with it unreachable, a commit before the landing (the draft
    written) and one after it pass the hook, and `status` runs no `git ls-remote`."""
    drafted = cloned(world, "drafted")
    assert world.tessr(drafted, "init", "--defaults").code == 0
    landed = landed_clone(world, tmp_path, "landed")
    for repo in (drafted, landed):
        world.git(repo, "remote", "set-url", "origin", str(tmp_path / "unreachable.git"))
        write_lf(repo / "work.txt", "unrelated work\n")
        world.git(repo, "add", "work.txt")
        done = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
        assert done.returncode == 0, done.stdout + done.stderr
    assert ls_remotes(world, landed, tmp_path, "status") == 0


# -- AC-421: offline, the commit hook reads the remote a clone was made from as cloned, empty (ADR-26.2.3) ----------

def offline_lines(remote: str) -> list[str]:
    """The commit hook's notice on a remote it reads as cloned, empty, since it does not answer (ADR-26.2.3)."""
    return [f"tessr: notice[config]: {remote} does not answer and this clone holds no ref of it: the hook reads it as "
            "empty, as it was when this clone was made, so a configuration landed there since is not seen",
            f"  next: once {remote} answers, record it: git fetch {remote}"]


def test_ac421_an_empty_clone_offline_commits_unrelated_work_with_the_notice(world, tmp_path):
    """A repository just created on a host, cloned empty, the draft written (its hooks installed), then offline: the
    remote the clone holds no ref of is asked and does not answer; the hook reads it as cloned, so the unrelated
    commit passes, with the notice."""
    repo, _ = empty_clone(world, "fresh")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "remote", "set-url", "origin", str(tmp_path / "unreachable.git"))
    write_lf(repo / "work.txt", "unrelated work\n")
    world.git(repo, "add", "work.txt")
    done = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
    assert done.returncode == 0, done.stdout + done.stderr
    assert (done.stdout + done.stderr).splitlines() == offline_lines("origin"), done.stdout + done.stderr
    write_lf(repo / "more.txt", "more work\n")
    world.git(repo, "add", "more.txt")
    again = committed(world, repo, tmp_path, "-q", "-m", "More work")
    assert (again.returncode, (again.stdout + again.stderr).splitlines()) == (0, offline_lines("origin")), \
        again.stdout + again.stderr


def test_ac421_an_empty_clone_offline_judges_the_first_configuration_by_its_own(world, tmp_path):
    repo, _ = empty_clone(world, "fresh")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "remote", "set-url", "origin", str(tmp_path / "unreachable.git"))
    world.git(repo, "add", ".tessera", "docs/adr")
    done = committed(world, repo, tmp_path, "-q", "-m", "Declare Tessera registries")
    shown = (done.stdout + done.stderr).splitlines()
    assert done.returncode == 0, done.stdout + done.stderr
    assert shown[:3] == [*offline_lines("origin"), FIRST_NOTICE], shown
    write_lf(repo / "docs/adr/0002-b.md", f"# B\n\nAfter ADR-{99}.\n")
    world.git(repo, "add", "docs/adr/0002-b.md")
    refused = committed(world, repo, tmp_path, "-q", "-m", "B")
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert (refused.stdout + refused.stderr).splitlines()[:2] == offline_lines("origin"), \
        refused.stdout + refused.stderr
    status = world.tessr(repo, "status")
    assert status.code == 1 and "refs/remotes/origin/HEAD" in status.err, status.err
    assert last_next(status.err) == "git fetch origin", status.err


def test_ac421_offline_the_hook_reads_as_cloned_only_the_upstream_of_the_branch_checked_out(world, tmp_path):
    """A remote added by `git remote add`, which records no upstream, keeps the refusal in the hook; so does a clone
    whose branch checked out names another remote as its upstream, or none."""
    repo, _ = empty_clone(world, "fresh")
    assert world.tessr(repo, "init", "--defaults").code == 0
    world.git(repo, "remote", "set-url", "origin", str(tmp_path / "unreachable.git"))
    write_lf(repo / "work.txt", "unrelated work\n")
    world.git(repo, "add", "work.txt")
    world.git(repo, "config", "--unset", "branch.main.remote")
    done = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
    assert done.returncode == 1 and last_next(done.stdout + done.stderr) == "git fetch origin", \
        done.stdout + done.stderr
    world.git(repo, "config", "branch.main.remote", "elsewhere")
    done = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
    assert done.returncode == 1 and last_next(done.stdout + done.stderr) == "git fetch origin", \
        done.stdout + done.stderr


def test_ac421_offline_only_the_commit_hook_reads_an_empty_clones_remote_as_cloned_and_it_asks_again_once_back(
        world, tmp_path):
    """An empty clone, the draft written, its remote unreachable: the hook passes unrelated work with the offline
    notice, while `check`, `check --tree staged`, `status`, `mint` and `sync` keep their refusal; once the remote
    answers, holding the teammate's landed configuration, the next commit asks it and is refused with the fetch route."""
    repo, remote = empty_clone(world, "fresh")
    assert world.tessr(repo, "init", "--defaults").code == 0
    url = world.git(repo, "remote", "get-url", "origin").strip()
    mate = world.clone(remote, "mate")
    drafted = world.tessr(mate, "init", "--defaults")
    assert run_line(world, mate, tmp_path, last_next(drafted.out)).returncode == 0
    world.git(repo, "remote", "set-url", "origin", str(tmp_path / "unreachable.git"))
    write_lf(repo / "work.txt", "unrelated work\n")
    world.git(repo, "add", "work.txt")
    done = committed(world, repo, tmp_path, "-q", "-m", "Unrelated work")
    assert done.returncode == 0 and "tessr: notice[config]: origin does not answer" in done.stdout + done.stderr, \
        done.stdout + done.stderr
    for argv in (("check",), ("check", "--tree", "staged"), ("status",), ("mint", "adr", "X"), ("sync",)):
        refused = world.tessr(repo, *argv)
        assert refused.code == 1 and "error[E-CONFIG-SOURCE]" in refused.out + refused.err, (argv, refused.err)
        assert "notice[config]: origin does not answer" not in refused.out + refused.err, argv
    world.git(repo, "remote", "set-url", "origin", url)
    write_lf(repo / "more.txt", "more work\n")
    world.git(repo, "add", "more.txt")
    back = committed(world, repo, tmp_path, "-q", "-m", "More work")
    assert back.returncode == 1 and last_next(back.stdout + back.stderr) == FETCH_ROUTE, back.stdout + back.stderr
