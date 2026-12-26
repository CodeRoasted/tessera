"""What a refused push quotes (UGD-18 item 8): one
reading of git's words for a mint's and a publish's push, a reset's and a purge's, in remote and local mode.

The words are git's standard error, then the `!` lines of its `--porcelain` report; never the report's other lines,
which on GitHub can name a ref that did not land (measured 2026-10-26). Every remote here is a local bare repository
whose `pre-receive` hook declines silently, so git's own words are all there is to quote.

AC-246 (UGD-18): a publish is judged by the read-back of the refs its push changes,
its hooks landing or moving a ref themselves; git's words are quoted only when nothing landed and nothing moved."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.world import write_lf
from tessr.foundation.gitio import Completed, push_refusal
from tessr.foundation.settings import RETRY_ENV

SILENT_HOOK = "#!/bin/sh\nexit 1\n"
DECLINED = "[remote rejected] (pre-receive hook declined)"

REGISTRIES = """\
schema = 15

[project]
name = "refused"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{n:04}-{title}.md"
"""
FILES = {f"docs/dec/{n:04}-{letter}.md": f"# DEC-{n} — {letter.upper()}\n\nBody {letter}.\n"
         for n, letter in zip(range(1, 4), "abc")}


# -- the reading itself -----------------------------------------------------------------------------------------

CASES = [
    pytest.param(
        Completed(1, b"To ../r.git\n!\tHEAD:refs/tessera/alloc/x\t[remote rejected] (pre-receive hook declined)\nDone\n",
                  b"error: failed to push some refs to '../r.git'\n"),
        "origin", "E-ALLOC-REMOTE",
        "git said: error: failed to push some refs to '../r.git' | "
        "!\tHEAD:refs/tessera/alloc/x\t[remote rejected] (pre-receive hook declined)",
        id="a silent pre-receive hook: standard error, then the refused ref; never To or Done"),
    pytest.param(
        Completed(1, b"To github.com:o/r.git\n*\tc:refs/tessera/reset/dec/1\t[new reference]\n"
                     b"!\tc:refs/tessera/alloc/dec\t[remote rejected] (failed)\nDone\n",
                  b"error: failed to push some refs to 'github.com:o/r.git'\n"),
        "origin", "E-ALLOC-REMOTE",
        "git said: error: failed to push some refs to 'github.com:o/r.git' | "
        "!\tc:refs/tessera/alloc/dec\t[remote rejected] (failed)",
        id="GitHub's report of a lost atomic push: the ref reported created is never quoted"),
    pytest.param(
        Completed(128, b"", b"ERROR: Permission to o/r.git denied to someone.\n"
                            b"fatal: Could not read from remote repository.\n\n"
                            b"Please make sure you have the correct access rights\nand the repository exists.\n"),
        "origin", "E-ALLOC-REMOTE",
        "git said: ERROR: Permission to o/r.git denied to someone. | fatal: Could not read from remote repository. | "
        "Please make sure you have the correct access rights | and the repository exists.",
        id="a standard-error line with no known prefix before git's fatal line is quoted"),
    pytest.param(Completed(1, b"", b""), "origin", "E-ALLOC-REMOTE", "no output from git", id="no output at all"),
    pytest.param(
        Completed(1, b"To o\nDone\n", b"remote: \r\nremote:\n\n"), "origin", "E-ALLOC-REMOTE", "no output from git",
        id="only a report and bare remote: lines: nothing to quote"),
    pytest.param(
        Completed(1, b"To https://github.com/o/r.git\n!\tc:refs/tessera/alloc/dec\t[remote rejected] (push declined "
                     b"due to repository rule violations)\nDone\n",
                  b"remote: error: GH013: Repository rule violations found for refs/tessera/alloc/dec.\r\n"
                  b"remote: \nerror: failed to push some refs to 'https://github.com/o/r.git'\n"),
        "origin", "E-ALLOC-REMOTE-RULESET",
        "git said: remote: error: GH013: Repository rule violations found for refs/tessera/alloc/dec. | "
        "error: failed to push some refs to 'https://github.com/o/r.git' | "
        "!\tc:refs/tessera/alloc/dec\t[remote rejected] (push declined due to repository rule violations)",
        id="GH013 in the quoted words gives the ruleset code"),
    pytest.param(
        Completed(128, b"", b"remote: This repository was archived so it is read-only.\n"
                            b"fatal: unable to access 'https://github.com/o/r.git/': The requested URL returned error: "
                            b"403\n"),
        "origin", "E-ALLOC-REMOTE-ARCHIVED",
        "git said: remote: This repository was archived so it is read-only. | fatal: unable to access "
        "'https://github.com/o/r.git/': The requested URL returned error: 403",
        id="archived with read-only in the quoted words gives the archived code"),
    pytest.param(
        Completed(1, b"To https://github.com/o/archived-read-only.git\n*\tc:refs/tessera/alloc/GH013\t[new reference]\n"
                     b"Done\n", b""),
        "origin", "E-ALLOC-REMOTE", "no output from git",
        id="a code is never chosen from words the quote leaves out"),
    pytest.param(
        Completed(128, b"", b"fatal: cannot lock ref 'refs/tessera/alloc/dec': Unable to create "
                            b"'/r/.git/refs/tessera/alloc/dec.lock': File exists.\n"),
        None, "E-GIT",
        "git said: fatal: cannot lock ref 'refs/tessera/alloc/dec': Unable to create "
        "'/r/.git/refs/tessera/alloc/dec.lock': File exists.",
        id="local mode: E-GIT, the same words"),
]


@pytest.mark.parametrize(("result", "remote", "code", "words"), CASES)
def test_a_refused_push_quotes_standard_error_then_the_refused_refs(result, remote, code, words):
    refusal = push_refusal(result, remote)
    assert (refusal.code, refusal.words) == (code, words), (
        f"expected {code} quoting {words!r}\n   found {refusal.code} quoting {refusal.words!r}\n"
        f"from stdout {result.stdout!r}\n     stderr {result.stderr!r}")


# -- every refused push of the product reads them so ------------------------------------------------------------

def decline_every_push(remote: Path) -> None:
    hook = remote / "hooks/pre-receive"
    write_lf(hook, SILENT_HOOK)
    hook.chmod(0o755)


def error_of(result, what: str) -> dict:
    assert result.code != 0, f"{what}: expected a refusal, exit 0\nstdout: {result.out}\nstderr: {result.err}"
    body = json.loads(result.out)
    errors = body["error"] if isinstance(body["error"], list) else [body["error"]]
    assert len(errors) == 1, f"{what}: expected one error, found {errors}"
    return errors[0]


def assert_quoted(error: dict, remote: Path, what: str, ref: str) -> None:
    """The refusal of a push to `remote` declined by its silent hook quotes git's error line and the `!` line of `ref`,
    and none of the report's other lines. Each tab of the report is written `\\t` (ADR-26.2.24.11)."""
    found = error["found"]
    expected = f"git said: error: failed to push some refs to '{remote}' | !\\t"
    assert error["code"] == "E-ALLOC-REMOTE", f"{what}: expected E-ALLOC-REMOTE, found {error}"
    assert expected in found and f":{ref}\\t{DECLINED}" in found, \
        f"{what}: the quote lacks git's error line or the refused {ref}:\n  expected {expected!r}…{DECLINED!r}\n" \
        f"  found {found!r}"
    for line in (f"To {remote}", "Done", "[new reference]"):
        assert line not in found, f"{what}: the quote holds the report's {line!r}: {found!r}"


def ok(result, what: str) -> dict:
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return json.loads(result.out)


def remote_clone(world) -> tuple[Path, Path]:
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, "a")
    ok(world.tessr(clone, "setup", "converge", "--json"), "converge")
    return remote, clone


def test_a_refused_mint_quotes_git_not_the_report(world):
    remote, clone = remote_clone(world)
    decline_every_push(remote)
    before = world.remote_refs(remote)
    error = error_of(world.tessr(clone, "mint", "dec", "refused", "--json"), "a mint the remote declines")
    assert_quoted(error, remote, "the mint", "refs/tessera/alloc/dec")
    assert world.remote_refs(remote) == before


def test_a_refused_reset_quotes_git_not_the_report(world):
    remote, clone = remote_clone(world)
    plan = ok(world.tessr(clone, "ledger", "reset", "dec", "--floor", "7", "--plan", "--json"), "reset --plan")
    decline_every_push(remote)
    before = world.remote_refs(remote)
    error = error_of(world.tessr(clone, "ledger", "reset", "dec", "--floor", "7", "--confirm", "dec", "--digest", plan["digest"],
                                 "--json"),
                     "a reset the remote declines")
    assert "nothing landed" in error["message"], error
    assert_quoted(error, remote, "the reset", "refs/tessera/alloc/dec")
    assert world.remote_refs(remote) == before


def test_a_refused_purge_quotes_git_not_the_report(world):
    remote, clone = remote_clone(world)
    for number in (1, 2, 3):
        ok(world.tessr(clone, "retire", "--now", f"DEC-{number}", "--force", "--reason", "done", "--json"), f"retire DEC-{number}")
    world.write_config(clone, REGISTRIES.replace("dec", "old").replace('prefix = "DEC"', 'prefix = "OLD"'))
    world.git(clone, "rm", "-rq", "docs/dec")
    world.git(clone, "add", ".tessera")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "withdraw dec")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "setup", "converge", "--json"), "converge after withdrawing dec")
    plan = ok(world.tessr(clone, "ledger", "purge", "dec", "--plan", "--json"), "purge --plan")
    decline_every_push(remote)
    before = world.remote_refs(remote)
    error = error_of(world.tessr(clone, "ledger", "purge", "dec", "--confirm", "dec", "--digest", plan["digest"], "--json"),
                     "a purge the remote declines")
    assert "nothing landed" in error["message"], error
    assert_quoted(error, remote, "the purge", "refs/tessera/floor/DEC")
    assert world.remote_refs(remote) == before


def local_clone(world, reset: bool, name: str = "local", files: dict[str, str] = FILES) -> Path:
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, remote="")
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "configuration and documents")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge in local mode")
    if reset:
        plan = ok(world.tessr(repo, "ledger", "reset", "dec", "--floor", "7", "--plan", "--json"), "local reset --plan")
        ok(world.tessr(repo, "ledger", "reset", "dec", "--floor", "7", "--confirm", "dec", "--digest", plan["digest"], "--json"),
           "local reset")
    return repo


def declare_declining_remote(world, repo: Path) -> Path:
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "declare the remote")
    world.git(repo, "push", "-q", "origin", "main")
    world.record_default(repo, remote)
    decline_every_push(remote)
    return remote


@pytest.mark.parametrize("reset", [False, True], ids=["a ledger alone", "a ledger and its reset ref"])
def test_a_refused_publish_quotes_git_not_the_report(world, reset):
    repo = local_clone(world, reset)
    remote = declare_declining_remote(world, repo)
    error = error_of(world.tessr(repo, "setup", "converge", "--json"), "a publish the remote declines")
    assert_quoted(error, remote, "the publish", "refs/tessera/alloc/dec")
    assert world.remote_refs(remote) == {}


def test_a_refused_local_mint_quotes_git_the_same_way(world):
    repo = local_clone(world, reset=False)
    lock = repo / ".git/refs/tessera/alloc/dec.lock"
    write_lf(lock, "")
    error = error_of(world.tessr(repo, "mint", "dec", "refused", "--json"), "a local mint whose ref is locked")
    lock.unlink()
    assert error["code"] == "E-GIT", error
    assert error["found"].startswith("git said: fatal: update_ref failed for ref 'refs/tessera/alloc/dec'"), \
        error["found"]


# -- AC-246: a publish is judged by its read-back -----------------------------------------------------------------

LEDGER = "refs/tessera/alloc/dec"
RESET = "refs/tessera/reset/dec/1"
KEPT = "refs/kept/ledger"
REASON = "ledger updates are frozen here"
LANDS_RESET = f"""#!/bin/sh
env -u GIT_QUARANTINE_PATH git update-ref {RESET} refs/held/reset || exit 2
exit 1
"""
LANDS_LEDGER = f"""#!/bin/sh
env -u GIT_QUARANTINE_PATH git update-ref {LEDGER} refs/held/ledger || exit 2
exit 1
"""
MOVES_LEDGER = f"""#!/bin/sh
env -u GIT_QUARANTINE_PATH git update-ref {LEDGER} refs/held/other || exit 2
exit 1
"""
DECLINES_LEDGER = f"""#!/bin/sh
while read old new ref; do
  if [ "$ref" = {LEDGER} ]; then echo "{REASON}" >&2; exit 1; fi
done
exit 0
"""
DECLINES = f"""#!/bin/sh
echo "{REASON}" >&2
exit 1
"""
BUILDS_ON = f"""#!/bin/sh
while read old new ref; do
  if [ "$ref" = {LEDGER} ]; then
    child=$(git -c user.name=minter -c user.email=minter@example.com commit-tree "$new^{{tree}}" -p "$new" \\
            -m "built on the published ledger") || exit 2
    git update-ref {LEDGER} "$child" "$new" || exit 2
  fi
done
"""


def publishing(world, reset: bool, *held: str) -> tuple[Path, Path]:
    """A local-mode repository (its registry `dec` reset when `reset`), a bare remote added and declared, main pushed
    to it with each `held` refspec; no hook yet. `KEPT` holds the Ledger's head: the clone's own ref is deleted once the
    remote is seen to hold it (ADR-2.2)."""
    repo = local_clone(world, reset)
    world.git(repo, "update-ref", KEPT, LEDGER)
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "declare the remote")
    world.git(repo, "push", "-q", "origin", "main", *held)
    world.record_default(repo, remote)
    return repo, remote


def set_hook(remote: Path, name: str, script: str | None) -> None:
    hook = remote / "hooks" / name
    if script is None:
        hook.unlink()
        return
    write_lf(hook, script)
    hook.chmod(0o755)


def local_ref(world, repo: Path, ref: str) -> str:
    return world.git(repo, "rev-parse", ref)


def published_head(world, repo: Path) -> str:
    """The Ledger's head as `repo` held it before its publication (`publishing`)."""
    return world.git(repo, "rev-parse", KEPT)


def read_back_of(world, remote: Path, found: str, reset: bool = True) -> None:
    """`found` states the read-back of the ledger and, when the registry was reset, of its reset ref: where each one
    stands on the remote."""
    refs = world.remote_refs(remote)
    for ref in (LEDGER, RESET) if reset else (LEDGER,):
        stated = f"{ref} at {refs[ref]}" if ref in refs else f"{ref} no ref"
        assert stated in found, f"found does not state the read-back {stated!r}: {found!r}"


def quotes_no_git(error: dict) -> None:
    for field, text in error.items():
        for words in ("git said", "no output from git"):
            assert words not in str(text), f"the error's {field} quotes git ({words!r}) though a ref moved: {error}"


def test_ac246_the_reset_ref_lands_and_the_ledger_does_not(world):
    repo, remote = publishing(world, True, f"{RESET}:refs/held/reset")
    set_hook(remote, "pre-receive", LANDS_RESET)
    error = error_of(world.tessr(repo, "setup", "converge", "--json"), "a publish whose reset ref alone landed")
    refs = world.remote_refs(remote)
    assert (LEDGER not in refs, refs.get(RESET)) == (True, local_ref(world, repo, RESET)), refs
    assert error["code"] == "E-ALLOC-REMOTE", f"expected the partial push's E-ALLOC-REMOTE, found {error}"
    message = error["message"]
    assert "the publish push did not complete as one transaction" in message, error
    assert message.index(RESET) < message.index("landed") < message.index(LEDGER), \
        f"the message does not name {RESET} as landed and {LEDGER} as not: {message!r}"
    read_back_of(world, remote, error["found"])
    quotes_no_git(error)
    assert error["next"] == "converge again: tessr setup converge", error
    set_hook(remote, "pre-receive", DECLINES_LEDGER)
    again = error_of(world.tessr(repo, "setup", "converge", "--json"), "the ledger declined again")
    assert again["code"] == "E-ALLOC-REMOTE" and REASON in again["found"].partition("git said: ")[2], \
        f"a refusal that moved nothing quotes the remote's reason after 'git said: ': {again}"
    set_hook(remote, "pre-receive", None)
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge once the hook is gone")
    refs = world.remote_refs(remote)
    assert (refs.get(LEDGER), refs.get(RESET)) == (published_head(world, repo), local_ref(world, repo, RESET)), refs


def test_ac246_the_ledger_lands_and_the_reset_ref_does_not(world):
    repo, remote = publishing(world, True, f"{LEDGER}:refs/held/ledger")
    set_hook(remote, "pre-receive", LANDS_LEDGER)
    error = error_of(world.tessr(repo, "setup", "converge", "--json"), "a publish whose ledger alone landed")
    refs = world.remote_refs(remote)
    assert (refs.get(LEDGER), RESET in refs) == (published_head(world, repo), False), refs
    assert error["code"] == "E-ALLOC-REMOTE", f"expected the partial push's E-ALLOC-REMOTE, found {error}"
    message = error["message"]
    assert "the publish push did not complete as one transaction" in message, error
    assert message.index(LEDGER) < message.index("landed") < message.index(RESET), \
        f"the message does not name {LEDGER} as landed and {RESET} as not: {message!r}"
    read_back_of(world, remote, error["found"])
    quotes_no_git(error)
    push = f"git push origin {local_ref(world, repo, RESET)}:{RESET}"
    assert push in error["next"], f"next does not hold {push!r}: {error['next']!r}"
    set_hook(remote, "pre-receive", None)
    converged = ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the partial publish")
    assert "publish-ledger" not in json.dumps(converged), f"the ledger is published already: {converged}"
    ok(world.tessr(repo, "mint", "dec", "after the publish", "--json"), "a mint after the partial publish")
    world.git(repo, *push.split()[1:])
    assert world.remote_refs(remote).get(RESET) == local_ref(world, repo, RESET), "next's push did not land"


@pytest.mark.parametrize("reset", [True, False], ids=["a ledger and its reset ref", "a ledger alone"])
def test_ac246_nothing_lands_and_nothing_moves(world, reset):
    repo, remote = publishing(world, reset)
    set_hook(remote, "pre-receive", DECLINES)
    error = error_of(world.tessr(repo, "setup", "converge", "--json"), "a publish the remote declines")
    assert error["code"] == "E-ALLOC-REMOTE" and REASON in error["found"].partition("git said: ")[2], \
        f"a refusal that moved nothing quotes the remote's reason after 'git said: ': {error}"
    assert world.remote_refs(remote) == {}


@pytest.mark.parametrize("reset", [True, False], ids=["a ledger and its reset ref", "a ledger alone"])
def test_ac246_nothing_lands_and_the_ledger_moves(world, reset):
    other = local_clone(world, False, "other", dict(list(FILES.items())[:1]))
    repo, remote = publishing(world, reset)
    world.git(other, "push", "-q", str(remote), f"{LEDGER}:refs/held/other")
    set_hook(remote, "pre-receive", MOVES_LEDGER)
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish during which the ledger moved")
    assert (result.code, error["code"]) == (1, "E-ALLOC-PUBLISH"), f"exit {result.code}: {error}"
    assert "nothing of this publish landed" in error["message"], error
    assert world.remote_refs(remote).get(LEDGER) == local_ref(world, other, LEDGER)
    read_back_of(world, remote, error["found"], reset)
    quotes_no_git(error)


@pytest.mark.parametrize("reset", [True, False], ids=["a ledger and its reset ref", "a ledger alone"])
def test_ac246_the_ledger_lands_and_is_built_on_before_the_read_back(world, reset):
    repo, remote = publishing(world, reset)
    set_hook(remote, "post-receive", BUILDS_ON)
    ok(world.tessr(repo, "setup", "converge", "--json"), "a publish built on before its read-back")
    landed = world.remote_refs(remote)[LEDGER]
    assert world.git(remote, "rev-parse", f"{landed}^") == published_head(world, repo), \
        "the hook did not build on the published ledger"


def test_ac246_a_ledger_alone_that_lands_is_published_never_a_partial_push(world):
    repo, remote = publishing(world, False, f"{LEDGER}:refs/held/ledger")
    set_hook(remote, "pre-receive", LANDS_LEDGER)
    ok(world.tessr(repo, "setup", "converge", "--json"), "a publish whose ledger landed though the push was declined")
    assert world.remote_refs(remote) == {LEDGER: published_head(world, repo)}


# -- AC-246: a reset name the remote holds at another commit (UGD-18, *A reset ref of another history on the remote*) -

OTHER_RESET = "refs/held/other-reset"
LANDS_LEDGER_HOLDS_RESET = f"""#!/bin/sh
env -u GIT_QUARANTINE_PATH git update-ref {LEDGER} refs/held/ledger || exit 2
env -u GIT_QUARANTINE_PATH git update-ref {RESET} {OTHER_RESET} || exit 2
exit 1
"""
HOLDS_RESET = f"""#!/bin/sh
env -u GIT_QUARANTINE_PATH git update-ref {RESET} {OTHER_RESET} || exit 2
exit 1
"""
LEFT_OUT = f"the publish left out the reset refs the remote holds at another commit: {RESET}"


def other_history(world) -> tuple[Path, str]:
    """A second local-mode repository whose `dec` was reset, of another history (one document, not three): the
    repository and its reset commit."""
    other = local_clone(world, True, "other", dict(list(FILES.items())[:1]))
    return other, local_ref(world, other, RESET)


def held_next(commit: str) -> str:
    return (f"the registry is published; {RESET} on the remote stays at {commit}, not this clone's reset{PLANNED_TWICE}"
            f"tessr ledger reset dec --plan --include {commit}")


def every_ref(world, repo: Path, remote: Path) -> tuple[str, str]:
    return (world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
            world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)"))


def plan_reads_the_other_history(world, repo: Path, remote: Path, next_: str, commit: str) -> None:
    """The plan command `next` names exits 0, lists `commit` among the reset's parents, and writes no ref."""
    command = next_.partition(PLANNED_TWICE)[2]
    assert command == f"tessr ledger reset dec --plan --include {commit}", f"next names no plan of {commit}: {next_!r}"
    before = every_ref(world, repo, remote)
    plan = ok(world.tessr(repo, *command.split()[1:], "--json"), f"the plan next names ({command})")
    parents = [parent["commit"] for parent in plan["parents"]]
    assert commit in parents, f"the plan does not list {commit} among the reset's parents: {parents}"
    assert every_ref(world, repo, remote) == before, "the plan wrote a ref"


def converge_finds_it_published(world, repo: Path, remote: Path, commit: str) -> None:
    converged = ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the publish that left out a held name")
    assert "publish-ledger" not in json.dumps(converged), f"the ledger is published already: {converged}"
    refs = world.remote_refs(remote)
    assert (refs.get(LEDGER), refs.get(RESET)) == (published_head(world, repo), commit), \
        f"the remote's ledger is not the local head, or its reset name moved from {commit}: {refs}"


def test_ac246_the_ledger_lands_and_the_reset_ref_is_held_at_another_commit(world):
    other, commit = other_history(world)
    repo, remote = publishing(world, True, f"{LEDGER}:refs/held/ledger")
    world.git(other, "push", "-q", str(remote), f"{RESET}:{OTHER_RESET}")
    set_hook(remote, "pre-receive", LANDS_LEDGER_HOLDS_RESET)
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish whose ledger landed and whose reset name another history holds")
    assert (result.code, error["code"]) == (2, "E-ALLOC-REMOTE"), f"exit {result.code}: {error}"
    refs = world.remote_refs(remote)
    assert (refs.get(LEDGER), refs.get(RESET)) == (published_head(world, repo), commit), refs
    message = error["message"]
    assert "the publish push did not complete as one transaction" in message, error
    assert message.index(LEDGER) < message.index("landed") < message.index(RESET), \
        f"the message does not name {LEDGER} as landed and {RESET} as not: {message!r}"
    read_back_of(world, remote, error["found"])
    quotes_no_git(error)
    assert error["next"] == held_next(commit), f"next:\n  expected {held_next(commit)!r}\n  found    {error['next']!r}"
    set_hook(remote, "pre-receive", None)
    converge_finds_it_published(world, repo, remote, commit)
    plan_reads_the_other_history(world, repo, remote, error["next"], commit)


def assert_left_out(world, result, repo: Path, remote: Path, commit: str) -> dict:
    """UGD-18, *Before the push*: the ledger published, the held name left out and named, `next` the plan."""
    error = error_of(result, "a publish whose reset name the remote holds at another commit")
    assert (result.code, error["code"]) == (2, "E-ALLOC-REMOTE"), f"exit {result.code}: {error}"
    assert error["message"] == LEFT_OUT, f"message:\n  expected {LEFT_OUT!r}\n  found    {error['message']!r}"
    assert error["location"] == LEDGER, error
    assert error["expected"] == ("no reset ref of another history of this registry on the remote, before or after "
                                 "the push"), error
    refs = world.remote_refs(remote)
    assert (refs.get(LEDGER), refs.get(RESET)) == (published_head(world, repo), commit), \
        f"the remote's ledger is not the local head, or its reset name moved from {commit}: {refs}"
    read_back_of(world, remote, error["found"])
    quotes_no_git(error)
    assert error["next"] == held_next(commit), f"next:\n  expected {held_next(commit)!r}\n  found    {error['next']!r}"
    return error


def test_ac246_the_reset_ref_is_held_at_another_commit_before_the_publish(world):
    """Reproduced at 2867455 with git 2.43.0 (UGD-18, *Before the push*): the other history's reset name reaches the
    remote first; pushed, it made git's client refuse the whole atomic publish as non-fast-forward, then every converge
    and mint after it."""
    other, commit = other_history(world)
    repo, remote = publishing(world, True)
    world.git(other, "push", "-q", str(remote), f"{RESET}:{RESET}")
    error = assert_left_out(world, world.tessr(repo, "setup", "converge", "--json"), repo, remote, commit)
    converge_finds_it_published(world, repo, remote, commit)
    ok(world.tessr(repo, "mint", "dec", "after the publish", "--json"), "a mint after the publish")
    plan_reads_the_other_history(world, repo, remote, error["next"], commit)


def test_ac246_the_reset_ref_held_at_another_commit_arrives_during_the_publish(world):
    other, commit = other_history(world)
    repo, remote = publishing(world, True)
    world.git(other, "push", "-q", str(remote), f"{RESET}:{OTHER_RESET}")
    set_hook(remote, "pre-receive", HOLDS_RESET)
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish during which another history's reset name arrived")
    assert (result.code, error["code"]) == (1, "E-ALLOC-PUBLISH"), f"exit {result.code}: {error}"
    assert LEDGER not in world.remote_refs(remote), world.remote_refs(remote)
    set_hook(remote, "pre-receive", None)
    error = assert_left_out(world, world.tessr(repo, "setup", "converge", "--json"), repo, remote, commit)
    converge_finds_it_published(world, repo, remote, commit)
    plan_reads_the_other_history(world, repo, remote, error["next"], commit)


# -- AC-246: the cases ruled 2026-11-05 (UGD-18, *Ref order*) ---------------------------------------------------------

TWO = "refs/tessera/reset/dec/2"
TEN = "refs/tessera/reset/dec/10"
FIVE = "refs/tessera/reset/dec/5"
PLANNED_TWICE = "; read whether the plan releases a number as granted twice before this reset: "


def deleting(*refs: str) -> str:
    """A `post-receive` hook deleting each of `refs` once the publish's push is received."""
    return "#!/bin/sh\n" + "".join(f"git update-ref -d {ref} || exit 2\n" for ref in refs)


def expect(error: dict, field: str, expected: str) -> None:
    assert error[field] == expected, f"{field}:\n  expected {expected!r}\n  found    {error[field]!r}"


def found_in_order(error: dict, refs: list[str]) -> None:
    """`found` names each of `refs`, the ledger first, in that order and no other."""
    named = [part.split(" ", 1)[0] for part in error["found"].split("; ")]
    assert named == refs, f"found names {named}, expected {refs}: {error['found']!r}"


def reset_again(world, repo: Path, floor: str) -> None:
    """A second reset of `dec` in `repo`, with the floor `floor`: its reset ref is `/2`."""
    plan = ok(world.tessr(repo, "ledger", "reset", "dec", "--floor", floor, "--plan", "--json"), "a second reset --plan")
    ok(world.tessr(repo, "ledger", "reset", "dec", "--floor", floor, "--confirm", "dec", "--digest", plan["digest"], "--json"),
       "a second reset")


def plan_lists(world, repo: Path, remote: Path, next_: str, listed: list[str], unlisted: list[str]) -> None:
    """The plan `next` names exits 0, lists each of `listed` among the reset's parents and none of `unlisted`, and
    writes no ref."""
    command = next_.partition(PLANNED_TWICE)[2]
    before = every_ref(world, repo, remote)
    plan = ok(world.tessr(repo, *command.split()[1:], "--json"), f"the plan next names ({command})")
    parents = [parent["commit"] for parent in plan["parents"]]
    assert all(commit in parents for commit in listed), f"the plan's parents {parents} lack one of {listed}"
    assert not any(commit in parents for commit in unlisted), f"the plan's parents {parents} hold one of {unlisted}"
    assert every_ref(world, repo, remote) == before, "the plan wrote a ref"


def test_ac246_a_name_held_before_the_push_and_deleted_during_it(world):
    other, held = other_history(world)
    repo, remote = publishing(world, True)
    world.git(other, "push", "-q", str(remote), f"{RESET}:{RESET}")
    set_hook(remote, "post-receive", deleting(RESET))
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish whose left-out name was deleted while it ran")
    assert (result.code, error["code"]) == (2, "E-ALLOC-REMOTE"), f"exit {result.code}: {error}"
    expect(error, "message", LEFT_OUT)
    assert f"{RESET} no ref" in error["found"], error["found"]
    mine = local_ref(world, repo, RESET)
    expect(error, "next", f"the registry is published; to publish its reset refs too, run git push origin {mine}:{RESET}; "
                          f"{RESET} on the remote was at {held} before this publish, not this clone's reset, and reads "
                          f"back as no ref{PLANNED_TWICE}tessr ledger reset dec --plan --include {held}")
    plan_lists(world, repo, remote, error["next"], [held], [])
    set_hook(remote, "post-receive", None)
    push = error["next"].partition("run git push ")[2].partition(";")[0]
    world.git(repo, "push", "-q", *push.split())
    assert world.remote_refs(remote).get(RESET) == mine, world.remote_refs(remote)
    converged = ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the reset ref was pushed")
    assert "publish-ledger" not in json.dumps(converged), converged


def ordered(world, deleted: bool) -> tuple[dict, str, str, Path, Path]:
    """This clone holding `/1`, `/2` and `/10`, the remote holding `/2` and `/10` of another history first, at P2 and
    P10; when `deleted`, a `post-receive` hook deletes both while the publish runs."""
    other, _ = other_history(world)
    other_head = local_ref(world, other, LEDGER)
    p2, p10 = local_ref(world, other, f"{LEDGER}~1"), other_head
    assert p2 != p10
    repo, remote = publishing(world, True)
    head = published_head(world, repo)
    world.git(repo, "update-ref", TWO, local_ref(world, repo, f"{LEDGER}~1"))
    world.git(repo, "update-ref", TEN, head)
    world.git(other, "push", "-q", str(remote), f"{p2}:{TWO}", f"{p10}:{TEN}")
    if deleted:
        set_hook(remote, "post-receive", deleting(TWO, TEN))
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish whose reset names /2 and /10 the remote holds at other commits")
    assert (result.code, error["code"]) == (2, "E-ALLOC-REMOTE"), f"exit {result.code}: {error}"
    return error, p2, p10, repo, remote


def test_ac246_the_order_of_reset_refs_is_by_epoch(world):
    error, p2, p10, _, _ = ordered(world, deleted=False)
    expect(error, "message", f"the publish left out the reset refs the remote holds at another commit: {TWO}, {TEN}")
    found_in_order(error, [LEDGER, RESET, TWO, TEN])
    expect(error, "next", f"the registry is published; {TWO} on the remote stays at {p2}, not this clone's reset; "
                          f"{TEN} on the remote stays at {p10}, not this clone's reset{PLANNED_TWICE}tessr ledger reset dec "
                          f"--plan --include {p10} --include {p2}")


def test_ac246_the_order_of_reset_refs_deleted_while_the_publish_runs(world):
    error, _, _, repo, _ = ordered(world, deleted=True)
    pushes = error["next"].partition("; to publish its reset refs too, run ")[2].partition("; refs/")[0]
    expected = (f"git push origin {local_ref(world, repo, TWO)}:{TWO}; "
                f"git push origin {local_ref(world, repo, TEN)}:{TEN}")
    assert pushes == expected, f"part 2:\n  expected {expected!r}\n  found    {pushes!r}\nnext: {error['next']!r}"


def twice_reset_other(world) -> tuple[Path, str, str]:
    """A second local-mode repository of another history whose `dec` was reset twice: R1 at `/1`, R2 at `/2`."""
    other, r1 = other_history(world)
    reset_again(world, other, "9")
    return other, r1, local_ref(world, other, TWO)


def test_ac246_a_reset_name_only_the_remote_holds(world):
    other, r1, r2 = twice_reset_other(world)
    repo, remote = publishing(world, True)
    world.git(other, "push", "-q", str(remote), f"{RESET}:{RESET}", f"{TWO}:{TWO}")
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish beside a reset name only the remote holds")
    assert (result.code, error["code"]) == (2, "E-ALLOC-REMOTE"), f"exit {result.code}: {error}"
    expect(error, "message", f"{LEFT_OUT}; the remote holds reset refs this clone does not, at commits outside the "
                             f"published ledger: {TWO}")
    expect(error, "expected", "no reset ref of another history of this registry on the remote, before or after the push")
    found_in_order(error, [LEDGER, RESET, TWO])
    assert f"{TWO} at {r2}" in error["found"], error["found"]
    expect(error, "next", f"the registry is published; {RESET} on the remote stays at {r1}, not this clone's reset; "
                          f"{TWO} on the remote stays at {r2}, not this clone's reset{PLANNED_TWICE}tessr ledger reset dec "
                          f"--plan --include {r2} --include {r1}")
    plan_lists(world, repo, remote, error["next"], [r2], [r1])
    converged = ok(world.tessr(repo, "setup", "converge", "--json"), "converge after the publish")
    assert "publish-ledger" not in json.dumps(converged), converged


def test_ac246_reset_names_only_the_remote_holds_beside_a_registry_never_reset(world):
    other, r1, r2 = twice_reset_other(world)
    repo, remote = publishing(world, False)
    world.git(other, "push", "-q", str(remote), f"{RESET}:{RESET}", f"{TWO}:{TWO}")
    result = world.tessr(repo, "setup", "converge", "--json")
    error = error_of(result, "a publish of a registry never reset beside two reset names only the remote holds")
    assert (result.code, error["code"]) == (2, "E-ALLOC-REMOTE"), f"exit {result.code}: {error}"
    expect(error, "message", "the remote holds reset refs this clone does not, at commits outside the published "
                             f"ledger: {RESET}, {TWO}")
    expect(error, "next", f"the registry is published; {RESET} on the remote stays at {r1}, not this clone's reset; "
                          f"{TWO} on the remote stays at {r2}, not this clone's reset{PLANNED_TWICE}tessr ledger reset dec "
                          f"--plan --include {r2} --include {r1}")


def test_ac246_a_reset_name_of_the_published_history_is_not_named(world):
    repo = local_clone(world, reset=False)
    head = local_ref(world, repo, LEDGER)
    remote = world.bare()
    world.git(repo, "remote", "add", "origin", str(remote))
    world.write_config(repo, REGISTRIES)
    world.commit_all(repo, "declare the remote")
    world.git(repo, "push", "-q", "origin", "main", f"{head}:{FIVE}")
    world.record_default(repo, remote)
    ok(world.tessr(repo, "setup", "converge", "--json"), "a publish beside a reset name of its own history")
    refs = world.remote_refs(remote)
    assert (refs.get(LEDGER), refs.get(FIVE)) == (head, head), refs


# -- AC-520: a refused Ledger write is pushed once more ----------------------------------------------------------

COUNTED_HOOK = """#!/bin/sh
cat > /dev/null
echo x >> "{count}"
n=$(wc -l < "{count}" | tr -d ' ')
if [ "$n" -le {refused} ]; then
    echo "{words} $n" >&2
    exit 1
fi
exit 0
"""
"""A `pre-receive` hook that counts every push it judges, one line each in `count`, and refuses the first `refused` of
them with `words` then the push's number: the count is the remote's own, never read from the client's output."""
TRANSIENT = "the remote could not store the push, refusal"
"""Words that name no refusal git or a host is known to give (`push_refusal`): no ruleset, no archived repository."""
RULESET = "error: GH013: Repository rule violations found for refs/tessera/alloc/dec. refusal"
"""Words that name GitHub's ruleset refusal, a permanent one (`E-ALLOC-REMOTE-RULESET`)."""
EVERY = 1000
"""More pushes than any mint makes: the hook refuses every one."""


def counted_remote(world, name: str, refused: int, words: str, like: Path | None = None,
                   env: dict[str, str] | None = None) -> tuple[Path, Path, Path]:
    """A clone `name` of a remote of its own, converged under `env`, whose hook counts the mint's pushes and refuses the
    first `refused` of them: the remote, the clone and the count file. The remote is seeded, or, given `like`, a bare
    copy of that remote as it stands. The converge starts the clone's engine, which keeps the settings of `env` (a
    setting is read when an engine starts, from the environment of the client that starts it)."""
    if like is None:
        remote = world.seeded_remote(REGISTRIES, FILES)
    else:
        remote = world.root / f"{name}.git"
        world.git(world.root, "clone", "-q", "--bare", str(like), str(remote))
        world.owned.add(remote)
    clone = world.clone(remote, name)
    ok(world.tessr(clone, "setup", "converge", "--json", env=env), "converge")
    count = remote / "pushes"
    set_hook(remote, "pre-receive", COUNTED_HOOK.format(count=count.as_posix(), refused=refused, words=words))
    return remote, clone, count


def pushes(count: Path) -> int:
    return len(count.read_text("utf-8").splitlines()) if count.exists() else 0


def entry_files(clone: Path) -> list[str]:
    return sorted(path.name for path in (clone / "docs/dec").iterdir())


def test_ac520_a_ledger_write_refused_once_is_pushed_once_more_and_grants_as_an_unrefused_mint(world):
    remote, clone, count = counted_remote(world, "refused-once", 1, TRANSIENT)
    _, twin, _ = counted_remote(world, "unrefused", 0, TRANSIENT, like=remote)
    minted = ok(world.tessr(clone, "mint", "dec", "Retried", "--json"), "a mint whose first push is refused")
    unrefused = ok(world.tessr(twin, "mint", "dec", "Retried", "--json"), "the same mint, never refused")
    assert pushes(count) == 2, f"the remote judged {pushes(count)} pushes: the refused one, then one more, expected"
    assert (minted["id"], minted["path"]) == (unrefused["id"], unrefused["path"]), (minted, unrefused)
    assert (clone / minted["path"]).read_bytes() == (twin / unrefused["path"]).read_bytes()


def test_ac520_a_ledger_write_refused_twice_is_refused_with_the_second_refusals_words(world):
    remote, clone, count = counted_remote(world, "refused-twice", EVERY, TRANSIENT)
    before, files = world.remote_refs(remote), entry_files(clone)
    error = error_of(world.tessr(clone, "mint", "dec", "Refused", "--json"), "a mint whose every push is refused")
    assert pushes(count) == 2, f"the remote judged {pushes(count)} pushes: two, and no third, expected"
    assert error["code"] == "E-ALLOC-REMOTE", error
    assert f"{TRANSIENT} 2" in error["found"] and f"{TRANSIENT} 1" not in error["found"], error["found"]
    assert world.remote_refs(remote) == before and entry_files(clone) == files, "a refused mint wrote something"


def test_ac520_a_ledger_write_refused_by_a_ruleset_is_not_pushed_again(world):
    remote, clone, count = counted_remote(world, "ruleset", EVERY, RULESET)
    before, files = world.remote_refs(remote), entry_files(clone)
    error = error_of(world.tessr(clone, "mint", "dec", "Ruled", "--json"), "a mint a ruleset refuses")
    assert pushes(count) == 1, f"the remote judged {pushes(count)} pushes: a permanent refusal is pushed once"
    assert error["code"] == "E-ALLOC-REMOTE-RULESET", error
    assert world.remote_refs(remote) == before and entry_files(clone) == files, "a refused mint wrote something"


HOOKS = [pytest.param(1, TRANSIENT, 2, None, id="refused once"),
         pytest.param(EVERY, TRANSIENT, 2, ("E-ALLOC-REMOTE", 2), id="refused every time"),
         pytest.param(EVERY, RULESET, 1, ("E-ALLOC-REMOTE-RULESET", 1), id="refused by a ruleset")]
"""Each counted hook of AC-520's and AC-246's amended clauses: how many pushes it refuses, with which words, then the
pushes the remote judges and the refusal's code and exit, None for a write that lands at its second push."""


def judged(result, count: Path, words: str, expected_pushes: int, refusal: tuple[str, int] | None,
           what: str) -> dict | None:
    """The pushes the remote judged and the outcome of `result`, against a hook of `HOOKS`: exit 0 where `refusal` is
    None, else refused with its code and exit, a refusal pushed twice quoting its second push's words and never its
    first's."""
    assert pushes(count) == expected_pushes, \
        f"{what}: the remote judged {pushes(count)} pushes, {expected_pushes} expected"
    if refusal is None:
        ok(result, what)
        return None
    error = error_of(result, what)
    assert (error["code"], result.code) == refusal, f"{what}: exit {result.code}: {error}"
    if expected_pushes == 2:
        assert f"{words} 2" in error["found"] and f"{words} 1" not in error["found"], error["found"]
    return error


@pytest.mark.parametrize("refused, words, expected_pushes, refusal", HOOKS)
def test_ac520_a_retry_budget_of_0_gives_a_refused_write_the_same_pushes_and_outcome(world, refused, words,
                                                                                    expected_pushes, refusal):
    spent = {RETRY_ENV: "0"}
    remote, clone, count = counted_remote(world, "budget-0", refused, words, env=spent)
    before, files = world.remote_refs(remote), entry_files(clone)
    result = world.tessr(clone, "mint", "dec", "Spent", "--json", env=spent)
    if judged(result, count, words, expected_pushes, refusal, "a mint with a retry budget of 0 seconds") is None:
        assert len(entry_files(clone)) == len(files) + 1, "the mint that landed wrote no entry file"
    else:
        assert world.remote_refs(remote) == before and entry_files(clone) == files, "a refused mint wrote something"


COUNTED_TRANSACTION = """#!/bin/sh
[ "$1" = prepared ] || exit 0
while read old new ref; do
    if [ "$ref" = {ref} ]; then
        echo x >> "{count}"
        echo "the ledger ref is frozen here" >&2
        exit 1
    fi
done
exit 0
"""
"""A `reference-transaction` hook that counts every transaction writing `ref`, one line each in `count`, and aborts it
before it commits: the count is git's own, never read from the client's output."""


def test_ac520_a_ledger_write_refused_in_local_mode_is_not_written_again(world):
    repo = local_clone(world, reset=False, name="local-refused")
    count = repo / ".git/ledger-writes"
    set_hook(repo / ".git", "reference-transaction", COUNTED_TRANSACTION.format(ref=LEDGER, count=count.as_posix()))
    head, files = local_ref(world, repo, LEDGER), entry_files(repo)
    error = error_of(world.tessr(repo, "mint", "dec", "Frozen", "--json"), "a local mint whose ledger write is refused")
    set_hook(repo / ".git", "reference-transaction", None)
    assert pushes(count) == 1, f"git judged {pushes(count)} ledger writes: a local write is made once, never again"
    assert error["code"] == "E-GIT", error
    assert local_ref(world, repo, LEDGER) == head and entry_files(repo) == files, "a refused mint wrote something"


@pytest.mark.parametrize("refused, words, expected_pushes, refusal", HOOKS)
def test_ac246_a_publish_that_lands_nothing_and_moves_nothing_is_pushed_once_more(world, refused, words,
                                                                                  expected_pushes, refusal):
    repo, remote = publishing(world, True)
    count = remote / "pushes"
    set_hook(remote, "pre-receive", COUNTED_HOOK.format(count=count.as_posix(), refused=refused, words=words))
    result = world.tessr(repo, "setup", "converge", "--json")
    error = judged(result, count, words, expected_pushes, refusal, "a publish the remote refuses")
    refs = world.remote_refs(remote)
    if error is None:
        assert (refs.get(LEDGER), refs.get(RESET)) == (published_head(world, repo), local_ref(world, repo, RESET)), \
            f"the second push landed both refs at the local commits: {refs}"
    else:
        assert error["found"].startswith("git said: "), error
        assert LEDGER not in refs and RESET not in refs, f"a refused publish landed a ref: {refs}"
