"""AC-287: `check`, `brief` and `resolve`, run from the command line, fetch the ledgers at most once, when a first
judgement meets a number above this clone's ledger view, then judge again and answer that second judgement alone; the
stamp says which ledgers the answer read (DEC-26.2.8).

The determinism claim is the stamp's: equal stamps, equal answers. A run that fetched says `ledgers: fetched by this
run`, a run told the ledgers were fetched says `ledgers: stated fetched (--fetched)`, and the two answer the same at the
same heads; `brief` and `resolve` end their stamp with the digest of the heads they read. The doors that must never
reach the network (`--fetched`, `--propose`, the MCP door, the language server, and the commit hook but for a commit
refused only for numbers above the view, RUL-187) are proved by the remote itself: it serves every fetch through a wrapper of `git upload-pack` that counts it, and can hold
one until the test lets it go.

Every scenario is a real bare remote and real clones driven through the CLI, the MCP door and the language server:
the property spans the client's request, the engine's door gate, its serial queue and git's transport, and no unit
below them holds all four."""

from __future__ import annotations

import json
import re
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from tessr.engine.engine import Progress
from tessr.engine.service import Service
from tessr.foundation import gitio
from tessr.foundation.gitio import Git
from tessr.registries.allocator import Allocator

from support.appending import APPEND
from support.check import located, stamp_block
from support.lazy import NOTES, REGISTRIES, Remote, citing, landed, refs, stale_pair, view
from support.lsp import Session
from support.mcp import CLIENT, Mcp, engine_post
from support.serving import serve_in_thread
from support.view import ok
from support.world import SRC, WAIT_SECONDS, Result, finished, path_first, run_bounded, write_lf, write_sitecustomize

DEADLINE = 5.0
"""The lazy fetch's fixed deadline (DEC-26.2.8), which the tests marked `lazy_fetch_deadline` prove, their engines
keeping it; every other test's engines give the lazy fetch the harness's `WAIT_SECONDS` (`LAZY_FETCH_ENV`),
so that a fetch they need never fails because a loaded runner served it in more than 5 s."""
SLACK = 1.0
"""AC-287's allowance over the deadline: a run against a remote that never answers takes at most 6 s more than one
against a closed port, whose fetch fails at once (`gave_up_in`)."""
PAUSE = 60.0
"""How long the engine attempts no lazy fetch after one that failed or passed its deadline (DEC-26.2.8)."""
DIGEST_LINE = re.compile(r"^ledgers: ([0-9a-f]{12})( \(fetched by this run\))?$")


def test_ac287_check_fetches_once_and_judges_the_granted_number(world):
    """A cites DEC-3, granted and landed by B: one fetch, DEC-3 judged granted, the stamp's ledgers line saying the
    run fetched, the head under `dec` the remote's; A's view is the remote's afterwards."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    with remote.count() as served:
        result = world.tessr(clone, "check", "--verbose")
    assert served == [1], f"fetches served: {served}\n{result.out}{result.err}"
    assert (result.code, result.err) == (0, ""), result.out + result.err
    stamp = stamp_block(result.out)
    assert (stamp.fetched, stamp.ledgers) == ("fetched by this run", {"dec": remote.ledger()}), result.out
    assert view(world, clone) == remote.ledger()


def test_ac287_the_answer_is_the_answer_of_fetched_at_the_same_heads(world):
    """Equal stamps, equal answers: A cites DEC-9 and DEC-8, never granted. Its check serves exactly one fetch, and its
    findings and their `next:` lines are byte for byte those `check --fetched` prints next, which serves none; the two
    stamps differ by the ledgers clause alone. A second clone at the same commit and heads prints the lazy run's
    bytes again: the answer is a function of the stamp's inputs."""
    remote, minter, (first, second) = stale_pair(world, "A", "A2")
    citing(world, first, "See DEC-9 and DEC-8.")
    world.git(second, "fetch", "-q", first.as_posix(), "HEAD")
    world.git(second, "reset", "-q", "--hard", "FETCH_HEAD")
    landed(world, minter, "Four")
    with remote.count() as served:
        lazy = world.tessr(first, "check", "--verbose")
    with remote.count() as stated_served:
        stated = world.tessr(first, "check", "--verbose", "--fetched")
    assert (served, stated_served) == ([1], [0]), (served, stated_served)
    assert lazy.code == stated.code == 1, lazy.out + lazy.err
    assert located(lazy) == [("E-CITE-UNKNOWN", f"{NOTES}:3:5"), ("E-CITE-UNKNOWN", f"{NOTES}:3:15")], lazy.err
    assert lazy.err == stated.err, f"the lazy run's findings:\n{lazy.err}\n--fetched's:\n{stated.err}"
    assert "  next: correct the id" in lazy.err.splitlines() and any(
        ": DEC-9 was never allocated, though the ledgers were just fetched; " in line
        for line in lazy.err.splitlines()), lazy.err
    lazy_stamp, stated_stamp = stamp_block(lazy.out), stamp_block(stated.out)
    assert (lazy_stamp.fetched, stated_stamp.fetched) == ("fetched by this run", "stated fetched (--fetched)")
    assert (lazy_stamp.coordinate, lazy_stamp.configuration, lazy_stamp.ledgers) == \
        (stated_stamp.coordinate, stated_stamp.configuration, stated_stamp.ledgers) == \
        (lazy_stamp.coordinate, lazy_stamp.configuration, {"dec": remote.ledger()}), (lazy.out, stated.out)
    again = world.tessr(second, "check", "--verbose")
    assert (again.code, again.out, again.err) == (lazy.code, lazy.out, lazy.err), \
        f"equal stamps, unequal answers:\n{lazy.out}{lazy.err}\n---\n{again.out}{again.err}"


def test_ac287_no_number_above_the_view_no_fetch(world):
    remote, _, (clone,) = stale_pair(world, "A")
    world.git(clone, "fetch", "-q", "origin")
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    citing(world, clone, "See DEC-3 and DEC-1.")
    with remote.count() as served:
        result = world.tessr(clone, "check", "--verbose")
    assert served == [0] and (result.code, result.err) == (0, ""), (served, result.out, result.err)
    assert stamp_block(result.out).fetched == "", result.out
    assert "\nledgers:\n" in result.out, result.out


def hooked(world, clone: Path) -> Result:
    """`tessr system pre-commit` as the commit hook runs it: a refusal's whole output on standard output,
    which the harness's reading of a command's streams does not expect of any other command."""
    proc = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=clone, env=world.env,
                       capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    return Result(proc.returncode, proc.stdout, proc.stderr)


def test_ac287_the_gates_and_the_doors_never_fetch(world):
    """No fetch is served by `--fetched`, `--propose`, the MCP door's `check`, `brief` and `resolve` (nor a request
    with the MCP door's headers that asks for a lazy fetch), or the language server's diagnostics; each still meets a
    number above the view. The staged tree and the commit hook fetch once (RUL-187, below)."""
    remote, _, (clone,) = stale_pair(world, "A")
    write_lf(clone / NOTES, "# Notes\n\nSee DEC-3.\n")
    world.git(clone, "add", NOTES)
    proposed = b"# Notes\n\nSee DEC-3.\n"
    runs = {"check --fetched": lambda: world.tessr(clone, "check", "--verbose", "--fetched"),
            "check --propose": lambda: world.tessr(clone, "check", "--verbose", "--propose", NOTES, stdin=proposed)}
    for what, run in runs.items():
        with remote.count() as served:
            result = run()
        assert served == [0], f"{what} served {served[0]} fetches:\n{result.out}{result.err}"
        assert "DEC-3" in result.err + result.out, f"{what} met no number above the view:\n{result.out}{result.err}"
    mcp = Mcp(world, clone)
    try:
        with remote.count() as served:
            checked = mcp.data("check", {"tree": "worktree"})
            briefed = mcp.tool("brief", {"address": "DEC-3"})
            resolved = mcp.tool("resolve", {"address": "DEC-3"})
            status, raw = engine_post(world, clone, "POST", "/v1/check", {"tree": "worktree", "lazy_fetch": True},
                                      client=CLIENT)
    finally:
        mcp.close()
    assert served == [0], f"the MCP door served {served[0]} fetches"
    with remote.count() as asked:
        for body in ({"tree": "worktree", "fetched": True, "lazy_fetch": True},
                     {"tree": "worktree", "changed": True, "lazy_fetch": True,
                      "propose": {"path": NOTES, "text": proposed.decode("utf-8")}}):
            answered, _ = engine_post(world, clone, "POST", "/v1/check", body, door=False)
            assert answered == 200, (body, answered)
    assert asked == [0], f"the engine honoured a lazy fetch beside --fetched or --propose: {asked}"
    assert any(error["code"] == "E-CITE-UNKNOWN" for error in checked["errors"]), checked
    assert briefed.get("isError") and resolved.get("isError"), (briefed, resolved)
    assert status == 200 and b'"fetched":null' in raw, raw
    session = Session(world, clone)
    try:
        with remote.count() as served:
            uri = session.open(NOTES)
            diagnostics = session.diagnostics(uri)
    finally:
        session.close()
    assert served == [0], f"the language server served {served[0]} fetches"
    assert [item["code"] for item in diagnostics] == ["E-CITE-UNKNOWN"], diagnostics


def staged_notes(world, clone: Path, text: str) -> None:
    write_lf(clone / NOTES, f"# Notes\n\n{text}\n")
    world.git(clone, "add", NOTES)


def test_ac287_the_commit_hook_fetches_once_for_a_commit_refused_only_above_the_view(world):
    """RUL-187: the staged tree's judgement, the commit hook's, `brief` and `resolve` of the staged tree each serve one
    fetch for a number granted and pulled since the clone last fetched the ledgers, and pass on it; a commit that passes serves none, and so
    does a commit refused for another finding beside the number above the view."""
    remote, minter, (clone,) = stale_pair(world, "A")
    runs = {"check --tree staged": lambda number: world.tessr(clone, "check", "--verbose", "--tree", "staged"),
            "system pre-commit": lambda number: hooked(world, clone),
            "brief --tree staged": lambda number: world.tessr(clone, "brief", number, "--tree", "staged"),
            "resolve --tree staged": lambda number: world.tessr(clone, "resolve", number, "--tree", "staged")}
    for at, (what, run) in enumerate(runs.items()):
        number = f"DEC-{3 + at}"
        staged_notes(world, clone, f"See {number}.")
        with remote.count() as served:
            result = run(number)
        assert served == [1] and result.code == 0, f"{what} served {served[0]} fetches:\n{result.out}{result.err}"
        assert landed(world, minter, f"Again {at}") == f"DEC-{4 + at}"
        world.git(clone, "pull", "-q", "origin", "main")
    staged_notes(world, clone, "See DEC-1.")
    with remote.count() as served:
        passed = hooked(world, clone)
    assert served == [0] and passed.code == 0, (served, passed)
    write_lf(clone / "docs/dec/no-number.md", "# No number\n")
    staged_notes(world, clone, "See DEC-9.")
    world.git(clone, "add", "docs/dec/no-number.md")
    with remote.count() as served:
        refused = hooked(world, clone)
    assert served == [0] and refused.code == 1, (served, refused)
    assert "E-ENTRY-UNREGISTERED" in refused.out and "E-CITE-UNKNOWN" in refused.out, refused.out


def test_ac287_the_commit_hook_says_a_typo_in_one_round_and_fails_soft_offline(world):
    """A commit citing DEC-9, never granted: the hook fetches once and says `correct the id`, its stamp `(fetched by
    this run)`. With `origin` at a closed port it fails soft, as a run that never tried, within the deadline, and the
    next commit within 60 s attempts no fetch."""
    remote, _, (clone,) = stale_pair(world, "A")
    staged_notes(world, clone, "See DEC-9.")
    with remote.count() as served:
        typo = hooked(world, clone)
    assert served == [1] and typo.code == 1, (served, typo)
    assert "  next: correct the id" in typo.out.splitlines() and "(fetched by this run)" in typo.out, typo.out
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine")
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", f"git://127.0.0.1:{closed_port()}/remote.git")
    failed = hooked(world, clone)
    assert failed.code == 1 and "  next: tessr system fetch && tessr check --tree staged --fetched" in failed.out, \
        failed.out
    world.git(clone, "remote", "set-url", "origin", url)
    with remote.count() as served:
        again = hooked(world, clone)
    assert served == [0] and (again.code, again.out) == (failed.code, failed.out), (served, again, failed)


def test_ac287_fetched_never_fetches_even_with_no_ledger_in_the_view(world):
    """`--fetched` states the ledgers were just fetched: a clone holding none is then refused `E-CHECK-LEDGER`, whose
    `next:` names the refresh, its stamp giving no credit to the statement (AC-134), and still no fetch is made, by the
    command line or by a request from the CLI door that asks for a lazy fetch beside `fetched` (the engine's own
    guard)."""
    remote, _, _ = stale_pair(world)
    fresh = remote.counting(world.clone(remote.path, "fresh"))
    with remote.count() as served:
        stated = world.tessr(fresh, "check", "--verbose", "--fetched")
        status, raw = engine_post(world, fresh, "POST", "/v1/check",
                                  {"tree": "worktree", "fetched": True, "lazy_fetch": True}, door=False)
    assert served == [0], f"--fetched served {served[0]} fetches:\n{stated.out}{stated.err}"
    assert located(stated) == [("E-CHECK-LEDGER", "refs/tessera/alloc/dec")], stated.err
    assert "stated fetched" not in stated.out + stated.err, stated.out + stated.err
    assert status == 200 and b'"E-CHECK-LEDGER"' in raw and b'"fetched":null' in raw, raw


def test_ac287_local_mode_attempts_none(world):
    """In local mode the clone's ledgers are its own: a number above the counter is a wrong id, and no fetch is
    attempted, though an `origin` the remote serves is configured."""
    remote = Remote(world, world.bare("served.git"))
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    world.git(repo, "remote", "add", "origin", remote.path.as_posix())
    world.git(repo, "push", "-q", "origin", "main")
    remote.counting(repo)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    citing(world, repo, "See DEC-4.")
    with remote.count() as served:
        result = world.tessr(repo, "check", "--verbose")
    assert served == [0] and located(result) == [("E-CITE-UNKNOWN", f"{NOTES}:3:5")], (served, result.err)
    assert stamp_block(result.out).fetched == "", result.out


def test_ac287_the_lazy_fetch_moves_no_branch_and_reads_the_same_configuration(world):
    """Ledgers only: no ref under `refs/remotes/` and no branch moves, though B landed a commit A has not fetched, and
    the configuration line is the one a run that fetched nothing prints."""
    remote, minter, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-9.")
    landed(world, minter, "Four")
    tracking, branches = refs(world, clone, "refs/remotes/"), refs(world, clone, "refs/heads/")
    stated = world.tessr(clone, "check", "--verbose", "--fetched")
    with remote.count() as served:
        lazy = world.tessr(clone, "check", "--verbose")
    assert served == [1], lazy.out
    assert (refs(world, clone, "refs/remotes/"), refs(world, clone, "refs/heads/")) == (tracking, branches)
    assert stamp_block(lazy.out).configuration == stamp_block(stated.out).configuration, (lazy.out, stated.out)
    assert view(world, clone) == remote.ledger()


def started(world, clone: Path, *argv: str) -> subprocess.Popen:
    """`tessr <argv>` started in `clone`, its streams piped, not waited for."""
    return subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=clone, env=world.env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def fetch_begun(remote: Remote, proc: subprocess.Popen, served: int, what: str) -> None:
    """Wait until the remote has begun serving a fetch after `served`, `proc` still running, within `WAIT_SECONDS`: a
    bound on a defect, which the time the run takes to reach its fetch on a loaded runner never decides."""
    begun = time.monotonic()
    while remote.served() == served:
        assert proc.poll() is None, f"{what} ended before its fetch began: {finished(proc, what + ', ended early')}"
        assert time.monotonic() - begun < WAIT_SECONDS, f"{what}: no fetch began within {WAIT_SECONDS:.0f} s"
        time.sleep(0.02)


def held_check(world, remote: Remote, clone: Path, rewrite, *argv: str) -> tuple[int, str, str]:
    """`tessr check`, or `tessr <argv>`, in `clone` while the remote holds its lazy fetch: once the fetch has begun,
    `rewrite()` changes the working tree, then the remote lets the fetch go. The run's exit, output and error output."""
    argv = argv or ("check", "--verbose")
    write_lf(remote.held, "held\n")
    served = remote.served()
    proc = started(world, clone, *argv)
    try:
        fetch_begun(remote, proc, served, f"tessr {' '.join(argv)}")
        rewrite()
    finally:
        remote.held.unlink()
    code, out, err = finished(proc, "tessr check, its fetch held")
    return code, out.decode("utf-8"), err.decode("utf-8")


def test_ac287_a_held_fetch_judges_the_tree_as_the_run_started(world):
    """While the remote holds the fetch, the test rewrites the citing file to cite DEC-1; once released, the working
    tree is no longer the one the stamp names, so the answer is the first judgement's: the file as it was when the run
    started, DEC-9 refused with the refresh's `next:`, under the first judgement's stamp, its ledgers line bare."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-9.")
    before = stamp_block(world.tessr(clone, "check", "--verbose", "--fetched").out).coordinate
    code, out, err = held_check(world, remote, clone, lambda: write_lf(clone / NOTES, "# Notes\n\nSee DEC-1.\n"))
    findings = [line for line in err.splitlines() if line.startswith("tessr: ")]
    assert code == 1 and any("DEC-9" in line for line in findings) and not any("DEC-1" in line for line in findings), \
        out + err
    assert "  next: tessr system fetch && tessr check --fetched\n" in err, err
    stamp = stamp_block(out)
    assert (stamp.fetched, stamp.coordinate) == ("", before), out



def test_ac287_a_write_during_a_brief_s_fetch_gives_the_first_answer(world):
    """`tessr brief DEC-3` in A, the test rewriting a committed file while the remote holds the lazy fetch: the
    working tree is no longer the one the brief's stamp names, so the answer is the first, the refusal of a number
    above the view with the refresh's `next:`. The fetch itself moved the view: the brief run next answers the Entry."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-1.")
    code, out, err = held_check(world, remote, clone, lambda: write_lf(clone / NOTES, "# Notes\n\nRewritten.\n"),
                                "brief", "DEC-3")
    assert code == 1 and "DEC-3" in err and "tessr system fetch" in err, out + err
    again = world.tessr(clone, "brief", "DEC-3")
    assert again.code == 0 and "node: DEC-3" in again.out, again.out + again.err


def test_ac287_a_git_add_during_the_fetch_gives_the_first_answer(world):
    """The citing file, modified before the run, staged by `git add` while the remote holds the lazy fetch: the
    working tree's stamp is unchanged, its bytes are, but the index is not the one the run read, which the reads
    beside the tree's own listing see; the answer is the first judgement's, under its coordinate, `ledgers:` bare."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-9.")
    write_lf(clone / NOTES, "# Notes\n\nSee DEC-9, edited.\n")
    before = stamp_block(world.tessr(clone, "check", "--verbose", "--fetched").out).coordinate
    code, out, err = held_check(world, remote, clone, lambda: world.git(clone, "add", NOTES))
    assert code == 1 and "  next: tessr system fetch && tessr check --fetched\n" in err, out + err
    stamp = stamp_block(out)
    assert (stamp.fetched, stamp.coordinate) == ("", before), out

DRAFT = "docs/draft.md"


def never_fetched(world, remote: Remote, name: str) -> tuple[Path, str]:
    """A clone of AC-287's remote that never fetched the ledgers, its notes committed citing DEC-3 and its draft
    modified to cite DEC-2: its first judgement stops at `E-CHECK-LEDGER` before it reads either. Returns the clone and
    the coordinate `tessr check --fetched` prints there, which serves no fetch."""
    clone = remote.counting(world.clone(remote.path, name))
    write_lf(clone / NOTES, "# Notes\n\nSee DEC-3.\n")
    write_lf(clone / DRAFT, "# Draft\n\nNothing cited.\n")
    world.commit_all(clone, "notes and draft")
    write_lf(clone / DRAFT, "# Draft\n\nSee DEC-2.\n")
    with remote.count() as stated_served:
        stated = world.tessr(clone, "check", "--verbose", "--fetched")
    assert stated_served == [0] and located(stated) == [("E-CHECK-LEDGER", "refs/tessera/alloc/dec")], stated.err
    before = stamp_block(stated.out).coordinate
    assert "1 path differs" in before, before
    return clone, before


def test_ac287_a_first_judgement_stopped_at_e_check_ledger_judges_the_files_it_never_read(world):
    """A clone that never fetched the ledgers: its first judgement stops at `E-CHECK-LEDGER` before it reads a citing
    file. With the working tree left alone during the fetch, the second judgement reads the notes and the draft as the
    stamp names them, DEC-3 and DEC-2, both granted, under the first judgement's coordinate."""
    remote, _, _ = stale_pair(world)
    clone, before = never_fetched(world, remote, "fresh")
    code, out, err = held_check(world, remote, clone, lambda: None)
    assert (code, err) == (0, ""), out + err
    stamp = stamp_block(out)
    assert (stamp.fetched, stamp.coordinate, stamp.ledgers) == ("fetched by this run", before,
                                                                {"dec": remote.ledger()}), out


def test_ac287_a_write_during_the_fetch_sends_the_run_back_to_its_first_judgement(world):
    """The same clone, the test rewriting both citing files to cite DEC-9 while the remote holds the lazy fetch: the
    notes, committed and unmodified when the run started, and the draft, modified then. The working tree is no longer
    the one the stamp names, so no byte written during the fetch is judged: the answer is the first judgement's,
    `E-CHECK-LEDGER`, exit 2, under its coordinate, its ledgers line bare."""
    remote, _, _ = stale_pair(world)
    clone, before = never_fetched(world, remote, "fresh")

    def rewrite() -> None:
        for path in (NOTES, DRAFT):
            write_lf(clone / path, "# Rewritten\n\nSee DEC-9.\n")

    code, out, err = held_check(world, remote, clone, rewrite)
    assert code == 2 and "E-CHECK-LEDGER" in err and "DEC-9" not in err, out + err
    stamp = stamp_block(out)
    assert (stamp.fetched, stamp.coordinate) == ("", before), out


JUDGED_SHIM = APPEND + '''import os
import time

from tessr.citations import check

_run = check.run


def _stamped(*args, **kwargs):
    try:
        return _run(*args, **kwargs)
    finally:
        _append(os.environ["TESSR_TEST_JUDGED_AT"], repr(time.monotonic()) + "\\n")


check.run = _stamped
'''
"""The engine's `check.run`, writing the instant each judgement ended to `TESSR_TEST_JUDGED_AT`: right after its first,
a run asks for its lazy fetch. `time.monotonic` is one clock for every process of the machine."""


def judgements_stamped(world) -> Path:
    """Every engine this world starts from now on stamps the end of each judgement to the file returned."""
    log = world.root / "judged-at"
    write_sitecustomize(world.root / "judged-at-shim", JUDGED_SHIM)
    world.env.update({"PYTHONPATH": path_first(world.root / "judged-at-shim", str(SRC)),
                      "TESSR_TEST_JUDGED_AT": str(log)})
    return log


def gave_up_in(log: Path, ended: float, what: str) -> None:
    """The run that ended at `ended`, whose judgements `log` stamps, waited for a fetch that never came the deadline,
    and `SLACK` more at most: counted from its first judgement to its answer. That is the time it takes beyond a run
    whose fetch fails at once; the starts of the client and its engine, which differ by more than the slack from one run
    to the next on a loaded machine (2026-12-24), are no part of it."""
    stamps = [float(line) for line in log.read_text("utf-8").splitlines()]
    assert len(stamps) == 1, f"{what} judged {len(stamps)} times, once expected: no fetch came"
    waited = ended - stamps[0]
    assert DEADLINE <= waited <= DEADLINE + SLACK, (
        f"{what} answered {waited:.2f} s after its first judgement, expected {DEADLINE:g} s to {DEADLINE + SLACK:g} s")


@pytest.mark.lazy_fetch_deadline
def test_ac287_a_check_queued_behind_a_held_sync_gives_up_at_the_deadline(world):
    """The deadline counts from the moment the run asks for the fetch, its wait in the engine's queue included: while
    a `tessr sync` whose fetch the remote holds is ahead of it in the queue, `tessr check` takes at most 6 s more than
    a run against a closed port, and prints its bytes, those of a run that never tried: the stale `next:`, and
    `ledgers:` bare. Its fetch, started by the queue once the sync is done and its deadline long past, runs no git:
    the remote serves the sync's fetch and the next `sync --plan`'s, and none between."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    judged_at = judgements_stamped(world)
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", f"git://127.0.0.1:{closed_port()}/remote.git")
    closed = world.tessr(clone, "check", "--verbose")
    world.git(clone, "remote", "set-url", "origin", url)
    assert stamp_block(closed.out).fetched == "" and "  next: tessr system fetch && tessr check --fetched\n" in closed.err, \
        closed.out + closed.err
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, which forgets the closed port's pause")
    write_lf(remote.held, "held\n")
    served = remote.served()
    sync = started(world, clone, "sync")
    try:
        fetch_begun(remote, sync, served, "tessr sync")
        write_lf(judged_at, "")
        code, out, err = finished(started(world, clone, "check", "--verbose"), "tessr check, queued behind a held sync")
        ended = time.monotonic()
    finally:
        remote.held.unlink()
    sync_code, synced, sync_err = finished(sync, "tessr sync, its fetch held")
    assert sync_code == 0, synced.decode("utf-8") + sync_err.decode("utf-8")
    gave_up_in(judged_at, ended, "the check queued behind a held sync")
    assert (code, out.decode("utf-8"), err.decode("utf-8")) == (closed.code, closed.out, closed.err), \
        f"queued:\n{out.decode('utf-8')}{err.decode('utf-8')}\nclosed port:\n{closed.out}{closed.err}"
    ok(world.tessr(clone, "system", "fetch"), "system fetch, queued behind the check's late fetch")
    assert remote.served() - served == 2, \
        f"the remote served {remote.served() - served} fetches: the sync's, the plan's, and a fetch past its deadline"


def test_ac287_a_fetch_the_queue_starts_past_its_deadline_runs_no_git(world, monkeypatch):
    """The lazy fetch's job, started by the serial queue: past its deadline it reads no desired state and starts no
    git process, its answer carrying its own null coordinate so the queue locates none; before it, git is given what
    remains of the deadline, never the whole 5 s again."""
    _, _, (clone,) = stale_pair(world, "A")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so the service is this test's alone")
    service = Service(clone)
    given: list[float] = []
    monkeypatch.setattr(Allocator, "fetch_within", lambda allocator, seconds: given.append(seconds) or None)
    deadline = time.monotonic() + 2.0
    assert service.lazy_fetch(deadline) == {"fetched": None}
    assert len(given) == 1 and 0 < given[0] <= 2.0, given

    def refused(*args, **kwargs):
        raise AssertionError(f"a lazy fetch past its deadline started a process: {args}")

    with monkeypatch.context() as patched:
        patched.setattr(subprocess, "Popen", refused)
        patched.setattr(subprocess, "run", refused)
        assert service.lazy_fetch(time.monotonic()) == {"fetched": None, "coordinate": None}
    assert len(given) == 1, given


def test_ac287_the_json_says_how_fresh_the_ledgers_were(world):
    """`check --json` holds `fetched`: `"run"` after the lazy fetch, null when no fetch was made, `"stated"` under
    `--fetched`. `brief --json` and `resolve --json` hold `ledger_digest`, the 12 characters their text prints, and
    `fetched`, `"run"` after their fetch, else null. The MCP door's `check`, `brief` and `resolve` answer
    `"fetched": null`, with the same digest."""
    _, _, (checker, briefer, resolver) = stale_pair(world, "A", "C", "D")
    citing(world, checker, "See DEC-3.")
    answers = [world.tessr(checker, "check", *argv, "--json").json() for argv in ((), (), ("--fetched",))]
    assert [answer["fetched"] for answer in answers] == ["run", None, "stated"], answers
    digests = {}
    for clone, verb in ((briefer, "brief"), (resolver, "resolve")):
        fetched = ok(world.tessr(clone, verb, "DEC-3", "--json"), f"{verb} --json").json()
        text = digest_line(ok(world.tessr(clone, verb, "DEC-3", "--verbose"), verb).out)
        again = ok(world.tessr(clone, verb, "DEC-3", "--json"), f"{verb} --json again").json()
        assert (fetched["fetched"], again["fetched"]) == ("run", None), (fetched, again)
        assert fetched["ledger_digest"] == again["ledger_digest"] == text.group(1), (fetched, again, text.group(0))
        digests[verb] = text.group(1)
    mcp = Mcp(world, checker)
    try:
        checked = mcp.data("check", {"tree": "worktree"})
        briefed = mcp.data("brief", {"address": "DEC-3"})
        resolved = mcp.data("resolve", {"address": "DEC-3"})
    finally:
        mcp.close()
    assert (checked["fetched"], briefed["fetched"], resolved["fetched"]) == (None, None, None), \
        (checked, briefed, resolved)
    assert briefed["ledger_digest"] == resolved["ledger_digest"] == digests["brief"] == digests["resolve"], \
        (briefed, resolved, digests)


def silent_port() -> tuple[socket.socket, int]:
    """A port that accepts a connection and never answers: listening, never reading."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    return listener, listener.getsockname()[1]


def closed_port() -> int:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


@pytest.mark.lazy_fetch_deadline
def test_ac287_offline_gives_up_within_the_deadline(world):
    """With `origin` at a port that accepts and never answers, `check` takes at most 6 s more than with `origin` at a
    closed port, and both print the bytes of a run that never tried: the stale `next:`, and `ledgers:` bare."""
    _, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    judged_at = judgements_stamped(world)
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so the checks start one that stamps")
    listener, silent = silent_port()
    answers = []
    try:
        for port in (silent, closed_port()):
            world.git(clone, "remote", "set-url", "origin", f"git://127.0.0.1:{port}/remote.git")
            write_lf(judged_at, "")
            answers.append(world.tessr(clone, "check", "--verbose"))
            if port == silent:
                gave_up_in(judged_at, time.monotonic(), "the check of a remote that never answers")
            ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, which forgets the pause")
    finally:
        listener.close()
    hung, closed = answers
    assert (hung.code, hung.out, hung.err) == (closed.code, closed.out, closed.err), (hung, closed)
    assert stamp_block(hung.out).fetched == "" and "  next: tessr system fetch && tessr check --fetched\n" in hung.err, hung.err


def test_ac287_a_regressed_ledger_ends_the_run(world):
    """The remote's `dec` ledger set back to its parent: A's lazy fetch meets a ledger that lost a grant, and the run
    gives no verdict, `E-ALLOC-REGRESSION`, the exit its code has."""
    remote, _, (clone,) = stale_pair(world, "A")
    ok(world.tessr(clone, "system", "fetch"), "system fetch brings A's mark to the remote's head")
    citing(world, clone, "See DEC-9.")
    world.git(remote.path, "update-ref", "refs/tessera/alloc/dec", "refs/tessera/alloc/dec~1")
    result = world.tessr(clone, "check", "--json")
    error = result.error()
    codes = [item["code"] for item in error] if isinstance(error, list) else [error["code"]]
    assert (result.code, codes) == (1, ["E-ALLOC-REGRESSION"]), result.out


def digest_line(output: str) -> re.Match:
    found = [match for line in output.splitlines() if (match := DIGEST_LINE.match(line))]
    assert len(found) == 1, f"one ledgers line, found {len(found)}:\n{output}"
    return found[0]


def test_ac287_resolve_and_brief_fetch_once_and_stamp_the_heads_they_read(world):
    """`resolve DEC-3` and `brief DEC-3` each serve one fetch and answer the entry, their stamp ending with the
    digest of the heads and `(fetched by this run)`; again, they serve none and print the same 12 characters bare.
    Two clones holding the same heads print the same digest; a clone whose head differs prints another."""
    remote, minter, (resolver, briefer, behind) = stale_pair(world, "C", "D", "E")
    digests = {}
    for clone, verb in ((resolver, "resolve"), (briefer, "brief")):
        with remote.count() as served:
            first = ok(world.tessr(clone, verb, "DEC-3", "--verbose"), f"{verb} DEC-3")
        with remote.count() as again_served:
            again = ok(world.tessr(clone, verb, "DEC-3", "--verbose"), f"{verb} DEC-3 again")
        assert (served, again_served) == ([1], [0]), (verb, served, again_served)
        fetched, bare = digest_line(first.out), digest_line(again.out)
        assert fetched.group(2) == " (fetched by this run)" and bare.group(2) is None, (first.out, again.out)
        assert fetched.group(1) == bare.group(1), (first.out, again.out)
        if verb == "resolve":
            assert first.out.splitlines()[-1] == fetched.group(0), first.out
            assert first.out.startswith("DEC-3\tdocs/dec/DEC-3.md:"), first.out
        else:
            assert first.out.splitlines()[2] == fetched.group(0), first.out
            assert "resolved: address DEC-3" in first.out, first.out
        digests[verb] = fetched.group(1)
    assert digests["resolve"] == digests["brief"], digests
    landed(world, minter, "Four")
    ok(world.tessr(behind, "system", "fetch"), "system fetch moves E's head past C's and D's")
    other = digest_line(ok(world.tessr(behind, "resolve", "DEC-3", "--verbose"), "resolve in E").out)
    assert other.group(1) != digests["resolve"], (other.group(0), digests)
    payload = ok(world.tessr(resolver, "resolve", "DEC-3", "--json"), "resolve --json").json()
    assert (payload["ledger_digest"], payload["fetched"]) == (digests["resolve"], None), payload


# -- the pause after a failed lazy fetch -----------------------------------------------------------------------------


def failed_then_restored(world, remote: Remote, clone: Path, port: int) -> Result:
    """`tessr check` in `clone` with `origin` at `port`, whose fetch fails there; `origin` then restored to the
    counting remote. Returns the failed run, which served nothing."""
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", f"git://127.0.0.1:{port}/remote.git")
    with remote.count() as served:
        failed = world.tessr(clone, "check", "--verbose")
    world.git(clone, "remote", "set-url", "origin", url)
    assert served == [0] and stamp_block(failed.out).fetched == "", (served, failed)
    assert "  next: tessr system fetch && tessr check --fetched\n" in failed.err, failed.err
    return failed


def assert_paused(world, remote: Remote, clone: Path, failed: Result, what: str) -> None:
    """`tessr check` in `clone`, its remote reachable, attempts no lazy fetch and prints the failed run's bytes."""
    with remote.count() as served:
        paused = world.tessr(clone, "check", "--verbose")
    assert served == [0], f"after {what}, a check within the pause served {served[0]} fetches:\n{paused.out}{paused.err}"
    assert (paused.code, paused.out, paused.err) == (failed.code, failed.out, failed.err), \
        f"after {what}, the paused run:\n{paused.out}{paused.err}\nthe failed run:\n{failed.out}{failed.err}"


def assert_fetches(world, remote: Remote, clone: Path, what: str) -> None:
    """`tessr check` in `clone` serves one lazy fetch, and says so in its stamp."""
    with remote.count() as served:
        fetched = world.tessr(clone, "check", "--verbose")
    assert served == [1], f"{what}: the check served {served[0]} fetches:\n{fetched.out}{fetched.err}"
    assert stamp_block(fetched.out).fetched == "fetched by this run", f"{what}:\n{fetched.out}{fetched.err}"


def test_ac287_a_failed_lazy_fetch_pauses_the_next_for_60_s(world):
    """A check whose fetch fails at a closed port: with `origin` restored, the next check attempts no fetch, the remote
    serving none, and prints the failed run's bytes, its exit included. A stopped engine forgets the pause."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    failed = failed_then_restored(world, remote, clone, closed_port())
    assert_paused(world, remote, clone, failed, "a fetch refused at a closed port")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, which forgets the pause")
    assert_fetches(world, remote, clone, "after the engine's stop")


@pytest.mark.lazy_fetch_deadline
def test_ac287_a_lazy_fetch_past_its_deadline_pauses_the_next_for_60_s(world):
    """A check whose fetch passes its deadline at a port that never answers prints the bytes of one whose fetch failed
    at a closed port; with `origin` restored, the next check attempts no fetch, the remote serving none, and prints
    them again. No fetch here has to succeed, so no runner's load decides the verdict."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    failed = failed_then_restored(world, remote, clone, closed_port())
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, which forgets the pause")
    listener, silent = silent_port()
    try:
        hung = failed_then_restored(world, remote, clone, silent)
    finally:
        listener.close()
    assert (hung.code, hung.out, hung.err) == (failed.code, failed.out, failed.err), (hung, failed)
    assert_paused(world, remote, clone, hung, "a fetch past its deadline")


def cite_landed(world, minter: Path, clone: Path, title: str, number: str) -> None:
    """B lands `number` titled `title`; `clone` pulls `main`, which leaves its ledger view behind, and cites it."""
    assert landed(world, minter, title) == number
    world.git(clone, "pull", "-q", "--rebase", "origin", "main")
    citing(world, clone, f"See {number}.")


def test_ac287_an_explicit_fetch_fetches_within_the_pause_and_ends_it(world):
    """Within the pause, `tessr system fetch` and `tessr sync` each serve one fetch, and once one has succeeded the
    next check meeting a number above the view serves its lazy fetch."""
    remote, minter, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    for argv, after in ((("system", "fetch"), ("Four", "DEC-4")), (("sync",), ("Six", "DEC-6"))):
        if argv == ("sync",):
            cite_landed(world, minter, clone, "Five", "DEC-5")
        failed = failed_then_restored(world, remote, clone, closed_port())
        assert_paused(world, remote, clone, failed, "a fetch refused at a closed port")
        with remote.count() as served:
            ok(world.tessr(clone, *argv), f"tessr {' '.join(argv)} within the pause")
        assert served == [1], f"tessr {' '.join(argv)} within the pause served {served[0]} fetches"
        cite_landed(world, minter, clone, *after)
        assert_fetches(world, remote, clone, f"after tessr {' '.join(argv)} succeeded")


def test_ac287_a_successful_lazy_fetch_opens_no_pause(world):
    """Online nothing changes: a check's lazy fetch succeeds, B lands another number, and the next check citing it
    serves its own lazy fetch."""
    remote, minter, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    assert_fetches(world, remote, clone, "the first check")
    cite_landed(world, minter, clone, "Four", "DEC-4")
    assert_fetches(world, remote, clone, "a check after a successful lazy fetch")


def test_ac287_the_pause_ends_after_60_s(world, monkeypatch):
    """The engine served in this process, its pause counted on a clock the test moves: after a fetch refused at a
    closed port, a check 59.999 s later attempts none and prints the failed run's bytes; at 60 s, the next serves one
    fetch."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so this process's serves the clone")
    now = [1000.0]
    served = serve_in_thread(world, monkeypatch, clone)
    served.engine.service.clock = lambda: now[0]
    failed = failed_then_restored(world, remote, clone, closed_port())
    now[0] = 1000.0 + PAUSE - 0.001
    assert_paused(world, remote, clone, failed, "a fetch refused at a closed port, 59.999 s later")
    now[0] = 1000.0 + PAUSE
    assert_fetches(world, remote, clone, "60 s after the refused fetch")


@pytest.mark.lazy_fetch_deadline
def test_ac287_a_lazy_fetch_that_waited_past_its_deadline_pauses_the_next(world, monkeypatch):
    """The engine served in this process, its serial queue held by a job the test releases: a check's lazy fetch waits
    behind it past its deadline, the run answering as one whose fetch failed; with the queue released and the remote
    reachable, the next check attempts no fetch, the remote serving none, and prints the same bytes."""
    remote, _, (clone,) = stale_pair(world, "A")
    citing(world, clone, "See DEC-3.")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so this process's serves the clone")
    served = serve_in_thread(world, monkeypatch, clone)
    release = threading.Event()
    held = served.engine.enqueue(lambda: {"released": release.wait(WAIT_SECONDS), "coordinate": None},
                                 Progress("a job holding the queue"))
    try:
        with remote.count() as count:
            queued = world.tessr(clone, "check", "--verbose")
    finally:
        release.set()
    assert held.result(WAIT_SECONDS)["released"], "the job holding the queue was never released"
    assert count == [0] and stamp_block(queued.out).fetched == "", (count, queued)
    assert "  next: tessr system fetch && tessr check --fetched\n" in queued.err, queued.err
    assert_paused(world, remote, clone, queued, "a lazy fetch that waited in the queue past its deadline")



JUDGE_SHIM = APPEND + '''import os

from tessr.citations import check

_run = check.run


def _logged(*args, **kwargs):
    _append(os.environ["TESSR_TEST_JUDGED"], "judged\\n")
    return _run(*args, **kwargs)


check.run = _logged
'''
"""The engine's `check.run`, logging each judgement it runs, one line each, to `TESSR_TEST_JUDGED`."""


def git_logged(world, name: str) -> tuple[dict[str, str], Path]:
    """An environment under which every git process traces its start to the returned file (`GIT_TRACE2_EVENT`), on
    every OS where a `git` on `PATH` that logs would be passed over on Windows, whose process creation finds `git.exe`
    alone, and whose engine logs each judgement it runs to the file beside it with the suffix `.judged`: the engine a run
    starts inherits it, so every git process the run and its engine start is counted, never git's own children."""
    folder = world.root / f"{name}-bin"
    folder.mkdir()
    log = world.root / f"{name}.log"
    write_sitecustomize(folder, JUDGE_SHIM)
    return {"GIT_TRACE2_EVENT": str(log), "PYTHONPATH": path_first(folder, str(SRC)),
            "TESSR_TEST_JUDGED": f"{log.as_posix()}.judged"}, log


def commands(log: Path, run: Callable[[], Result]) -> tuple[Result, Counter]:
    """`run`'s result and the git processes it started, by subcommand, each a trace's `start` event whose session id
    names no parent, with the judgements it ran under `judged`."""
    write_lf(log, "")
    judged = Path(f"{log.as_posix()}.judged")
    write_lf(judged, "")
    result = run()
    words = Counter()
    for line in log.read_text("utf-8").splitlines():
        event = json.loads(line)
        if event.get("event") != "start" or "/" in event.get("sid", ""):
            continue
        args = event["argv"][1:]
        words[next((arg for index, arg in enumerate(args) if not arg.startswith("-")
                    and (index == 0 or args[index - 1] not in ("-C", "-c"))), "?")] += 1
    words["judged"] = len(judged.read_text("utf-8").splitlines())
    return result, words


def test_ac287_a_fetch_that_moves_nothing_answers_fetched_s_bytes_and_judges_once(world, monkeypatch):
    """The remote's ledgers equal the clone's view and A's working tree cites DEC-99, above it: `check` fetches once,
    moves no ref, and prints `check --fetched`'s bytes but for the stamp's clause and `"fetched": "run"`; the git
    processes it starts are `--fetched`'s plus the lazy fetch's own, counted from the job itself, served as the engine
    serves it (`gitio.serve`), and no other. Once a
    ledger moves on the remote, the same run judges twice and answers the second judgement."""
    remote, minter, (clone,) = stale_pair(world, "A")
    ok(world.tessr(clone, "system", "fetch"), "the view brought to the remote's ledgers")
    assert view(world, clone) == remote.ledger()
    citing(world, clone, "See DEC-99.")
    env, log = git_logged(world, "engine")
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine")
    before = refs(world, clone, "refs/tessera/")
    for argv in (("check", "--fetched"), ("check",), ("check", "--json", "--fetched"), ("check", "--json")):
        world.tessr(clone, *argv, env=env)
    with remote.count() as stated_served:
        stated, stated_git = commands(log, lambda: world.tessr(clone, "check", "--verbose", "--fetched", env=env))
    with remote.count() as served:
        lazy, lazy_git = commands(log, lambda: world.tessr(clone, "check", "--verbose", env=env))
    assert (served, stated_served) == ([1], [0]), (served, stated_served, lazy.out, lazy.err)
    assert refs(world, clone, "refs/tessera/") == before, "the fetch moved no ref"
    assert lazy.code == stated.code == 1 and lazy.err == stated.err, f"{lazy.err}\n---\n{stated.err}"
    assert "  next: correct the id" in lazy.err.splitlines() and any(
        ": DEC-99 was never allocated, though the ledgers were just fetched; " in line
        for line in lazy.err.splitlines()), lazy.err
    assert lazy.out != stated.out and lazy.out.replace("fetched by this run", "<fetched>") == \
        stated.out.replace("stated fetched (--fetched)", "<fetched>"), f"{lazy.out}\n---\n{stated.out}"
    lazy_json = world.tessr(clone, "check", "--json", env=env).json()
    stated_json = world.tessr(clone, "check", "--json", "--fetched", env=env).json()
    assert (lazy_json.pop("fetched"), stated_json.pop("fetched")) == ("run", "stated")
    assert lazy_json == stated_json
    ok(world.tessr(clone, "system", "engine", "stop"), "stop the engine, so the fetch job is this test's alone")

    service = Service(clone)
    spawned: list[tuple[str, ...]] = []
    real = Git.popen
    monkeypatch.setattr(Git, "popen", lambda self, args, *rest: spawned.append(tuple(args)) or real(self, args, *rest))
    for attempt in (1, 2):
        spawned.clear()
        assert gitio.serve(lambda: service.lazy_fetch(time.monotonic() + DEADLINE))["fetched"] is not None
    monkeypatch.undo()
    job = Counter(next(arg for arg in args if not arg.startswith("-")) for args in spawned)
    assert (lazy_git["judged"], stated_git["judged"]) == (1, 1), "the judgement runs once"
    assert lazy_git - stated_git == job and stated_git - lazy_git == Counter(), (
        f"the lazy run started {dict(lazy_git - stated_git)} beyond --fetched, the fetch's own being {dict(job)}; "
        f"--fetched started {dict(stated_git - lazy_git)} the lazy run did not")

    world.git(remote.path, "update-ref", "refs/tessera/reset/dec/1", remote.ledger())
    with remote.count() as reset_served:
        reset, reset_git = commands(log, lambda: world.tessr(clone, "check", "--verbose", env=env))
    assert reset_served == [1] and reset.err == stated.err, f"{reset.err}\n---\n{stated.err}"
    assert reset_git["judged"] == 2, f"a fetch that moved a reset ref alone judges twice, not {reset_git['judged']}"

    landed(world, minter, "Four")
    with remote.count() as moved_served:
        moved, moved_git = commands(log, lambda: world.tessr(clone, "check", "--verbose", env=env))
    stated_after = world.tessr(clone, "check", "--verbose", "--fetched", env=env)
    assert moved_served == [1] and moved.err == stated_after.err, f"{moved.err}\n---\n{stated_after.err}"
    assert moved_git["judged"] == 2, f"a fetch that moved a ledger judges twice, not {moved_git['judged']}"
    world.tessr(clone, "system", "engine", "stop")
