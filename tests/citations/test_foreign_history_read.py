"""How `tessr fix` reads a Scope's history (ADR-33.2.6.2, ADR-29.2.4): by itself alone, for a rewrite it would write,
into a repository of its own that is gone before the answer, within 60 s in all, and, where any of it fails, with no
file written.

The fixture is `support.foreign_history`'s: `pub` moved the section `@-1.2` to `@-1.3` with its line, and `priv`, which
cites `pub::@-1.2`, fetched it. Every git Tessera starts goes through `Shim`, which names no command of the read: a
test takes their number from a run that succeeds, then fails, hangs or holds the k-th."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from support import foreign_history as fh
from support.foreign_history import (MOVED, SECOND, Kept, Kind, Section, Shim, Step, cited, counted, followed, goes,
                                     moved, unproved, written)
from support.lsp import Session
from support.mcp import Mcp, declare_mcp
from support.recording_git import marked
from support.remotes import Daemon, Silent, Throttle, bridged
from support.scopes import CITING, Scopes, spelled
from support.stale import ALLOC
from support.view import ok
from support.world import WAIT_SECONDS, Result, run_bounded, write_lf

CITED, REWRITTEN = "See pub::@-1.2.\n", "See pub::@-1.3.\n"
TWINS = "See pub::@-1.2 and twin::@-1.2.\n"
LATER = 3.0
"""How long after a `tessr fix` whose read hangs a second one is sent, in seconds."""
PARTIAL = ("config", "uploadpack.allowFilter")
WHOLE = "pub's history cannot be read whole ("
INTERRUPTED = WHOLE + "a change, or a stop of the engine, interrupted its read: run tessr fix again)"


def reads_of(world, scopes: Scopes, shim: Shim, **acts) -> int:
    """How many git processes read the history in one `tessr fix --plan` that proves its rewrite."""
    shim.acts(**acts)
    planned = world.tessr(scopes.priv, "fix", "--plan")
    assert counted(1, 0, planned=True) in planned.out.splitlines(), planned.out + planned.err
    assert shim.history(), "tessr fix --plan read no history of pub before it planned the rewrite of its section"
    return len(shim.history())


def reads_none(shim: Shim, kept: Kept, when: str) -> None:
    assert not shim.history(), f"{when} read a history: {shim.history()}"
    kept.same(when)


# -- who reads it --------------------------------------------------------------------------------------------------

def test_no_command_but_fix_no_hook_and_no_door_reads_a_scope_s_history(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    scopes = cited(world, [MOVED])
    declare_mcp(world, scopes.priv)
    world.git(scopes.priv, "push", "-q", "origin", "main")
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    engine = fh.engine_pid(world, scopes.priv)
    for argv in (("check",), ("check", "--tree", "staged"), ("sync",), ("brief", spelled("pub::@-1.2"))):
        shim.acts()
        world.tessr(scopes.priv, *argv)
        reads_none(shim, kept, "tessr " + " ".join(argv))
        assert fh.notes_of(scopes) == spelled(CITED), f"tessr {' '.join(argv)} rewrote the citation"
    stale = world.tessr(scopes.priv, "check", "--json").json()["errors"]
    assert [error["code"] for error in stale] == ["E-CITE-STALE"], stale

    shim.acts()
    write_lf(scopes.priv / CITING, spelled("Now, see pub::@-1.2.\n"))
    refused = run_bounded(["git", "commit", "-q", "-a", "-m", "the citing file"], cwd=scopes.priv, env=world.env,
                          capture_output=True, encoding="utf-8")
    assert refused.returncode != 0 and "E-CITE-STALE" in refused.stdout + refused.stderr, refused
    reads_none(shim, kept, "the commit hook")

    shim.acts()
    door = Mcp(world, scopes.priv)
    try:
        for tool in ("resolve", "brief", "cites", "citers"):
            door.tool(tool, {"address": spelled("pub::@-1.2")})
    finally:
        door.close()
    reads_none(shim, kept, "the MCP door")

    shim.acts()
    session = Session(world, scopes.priv)
    uri = session.open(CITING)
    shown = session.diagnostics(uri)
    assert [item["code"] for item in shown] == ["E-CITE-STALE"], shown
    at = {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 12}}
    session.call("textDocument/hover", at)
    session.call("textDocument/definition", at)
    session.call("textDocument/codeAction", {"textDocument": {"uri": uri}, "range": shown[0]["range"],
                                             "context": {"diagnostics": shown}})
    session.close()
    reads_none(shim, kept, "the language server")

    assert fh.engine_pid(world, scopes.priv) == engine, "another engine answered, whose git the shim did not see"
    reads_of(world, scopes, shim)


def test_fix_reads_no_history_where_no_rewrite_of_its_scope_is_offered(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    """No moved section cited, then one outside the paths of the run, then one in a debt file alone. Last, a path that
    names the debt file: that run reads the history, so the instrument sees one here."""
    scopes = cited(world, [MOVED])
    write_lf(scopes.priv / "docs/other.md", spelled("# Other\n\nSee pub::@-1.\n"))
    world.commit_all(scopes.priv, "priv: another file")
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    write_lf(scopes.priv / CITING, spelled(REWRITTEN))
    done = world.tessr(scopes.priv, "fix")
    assert (done.code, done.out) == (0, counted(0, 0) + "\n"), done.out + done.err
    reads_none(shim, kept, "tessr fix where no moved section is cited")

    write_lf(scopes.priv / CITING, spelled(CITED))
    shim.acts()
    outside = world.tessr(scopes.priv, "fix", "docs/other.md", "--json")
    assert outside.json()["fix_plan"]["outside_left"] == 1, outside.out + outside.err
    reads_none(shim, kept, "tessr fix of a path that cites no moved section")

    fh.in_debt(world, scopes, CITING)
    shim.acts()
    paid = world.tessr(scopes.priv, "fix")
    assert paid.code == 0 and "1 left in debt" in paid.out, paid.out + paid.err
    reads_none(shim, kept, "tessr fix where a debt file alone cites the moved section")
    world.tessr(scopes.priv, "fix", "--plan", CITING)
    assert shim.history(), "tessr fix of the debt file read no history before it planned its rewrite"



# -- what is asked of the remote -----------------------------------------------------------------------------------

THREE = Step([Section(5, "Second", SECOND.words), Section(6, "Third")],
             [goes(SECOND, 5), goes(Section(3, "Third"), 6), goes(Section(1, "Base"), 2, entry="@-3")],
             {"docs/adr/@-3.md": fh.document(Section(2, "Base"), entry="@-3 — Base"),
              "docs/aside.md": "# Aside\n\nAnother version of a file no one cites.\n"})
"""Three sections of two documents moved in one commit."""


def minted(world, pub: Path) -> None:
    assert ok(world.tessr(pub, "mint", "adr", "Base", "--json"), "mint in pub").json()["id"] == spelled("@-3")
    world.commit_all(pub, "pub: a third decision")


def test_forty_citations_of_three_moved_sections_take_three_fetches_and_the_contents_of_what_they_cite_alone(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2, ADR-29.2.4
    moved = {"@-1.2": "@-1.5", "@-1.3": "@-1.6", "@-3.1": "@-3.2"}
    lines = [f"Line {number}: pub::{sorted(moved)[number % 3]}.\n" for number in range(40)]
    scopes = cited(world, [
        minted, Step([SECOND, Section(3, "Third")], files={
            "docs/adr/@-3.md": fh.document(Section(1, "Base"), entry="@-3 — Base"),
            "docs/aside.md": "# Aside\n\nA file no one cites.\n"}),
        Step([SECOND, Section(3, "Third"), Section(4, "Passing")]), THREE], "".join(lines))
    world.git(scopes.pub_remote, *PARTIAL, "true")
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    shim.acts(lists=True)
    fixed = world.tessr(scopes.priv, "fix")
    fetches, objects = shim.fetches(), shim.objects()
    assert 1 <= len(fetches) <= 3, f"{len(fetches)} fetches of the history: {fetches}"
    written(fixed, scopes, "".join(line.replace(cite, moved[cite]) for number, line in enumerate(lines)
                                   for cite in [sorted(moved)[number % 3]]))
    faults = [fault for fault in (marked(command, fh.REMOTE) for command in fetches) if fault is not None]
    assert not faults, "\n".join(faults)
    assert objects[0]["commit"] == set(world.git(scopes.pub_remote, "rev-list", "HEAD").split()), \
        "the first fetch does not bring every commit of the fetched tip, or brings another"
    assert not objects[0]["blob"], f"the first fetch brought the contents of {len(objects[0]['blob'])} files"
    wanted = fh.versions(world, scopes.pub_remote, "docs/adr/@-1.md", "docs/adr/@-3.md", fh.CONFIGURATION)
    assert objects[-1]["blob"] == wanted, (f"contents fetched and not cited: {objects[-1]['blob'] - wanted}; "
                                           f"cited and not fetched: {wanted - objects[-1]['blob']}")
    kept.same("tessr fix")


@pytest.mark.parametrize("admits, disobeys", [("false", False), ("true", True)],
                         ids=["a remote that refuses partial fetches", "a git that starts lazy fetches"])
def test_the_same_rewrite_is_written_where_the_contents_come_with_the_first_fetch(world, admits, disobeys):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    scopes = cited(world, [MOVED])
    world.git(scopes.pub_remote, *PARTIAL, admits)
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    shim.acts(lists=True, disobeys=disobeys)
    fixed = world.tessr(scopes.priv, "fix")
    objects = shim.objects()
    assert objects, f"tessr fix fetched no history: {fixed.out}{fixed.err}"
    assert fh.versions(world, scopes.pub_remote, "docs/adr/@-1.md", fh.CONFIGURATION) <= objects[0]["blob"], \
        "the first fetch left contents to ask for"
    written(fixed, scopes, REWRITTEN)
    kept.same("tessr fix")


def test_a_history_of_200_more_versions_starts_no_more_git_processes(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    scopes = cited(world, [MOVED])
    world.git(scopes.pub_remote, *PARTIAL, "true")
    shim = fh.shimmed(world, scopes)
    reads_of(world, scopes, shim)  # the engine's first plan reads what the next ones hold
    read = reads_of(world, scopes, shim)
    every = len(shim.started())
    grown(world, scopes, 200)
    ok(world.tessr(scopes.priv, "system", "fetch"), "priv fetches the longer history")
    reads_of(world, scopes, shim)
    longer = reads_of(world, scopes, shim)
    assert (longer, len(shim.started())) <= (read, every), (
        f"with 200 more commits, {longer} git processes read the history, not {read}, and {len(shim.started())} ran in "
        f"all, not {every}")


def grown(world, scopes: Scopes, commits: int) -> None:
    """`commits` more on `pub`'s Default branch, each another version of `@-1` that holds `Second` at `@-1.3`."""
    lines, path = [], spelled(fh.ENGINE_FILE)
    for number in range(commits):
        text = spelled(fh.document(Section(3, "Second", SECOND.words), Section(9, "Last", f"Version {number}.")))
        data, said = text.encode("utf-8"), f"pub: version {number}"
        lines.append(f"commit refs/heads/main\ncommitter Test <test@example.invalid> {1800000000 + number} +0000\n"
                     f"data {len(said)}\n{said}\n" + ("from refs/heads/main^0\n" if number == 0 else "")
                     + f"M 100644 inline {path}\ndata {len(data)}\n{text}\n")
    run_bounded(["git", "fast-import", "--quiet"], cwd=scopes.pub_remote, env=world.env, input="".join(lines).encode(),
                capture_output=True, check=True)
    assert len(fh.versions(world, scopes.pub_remote, fh.ENGINE_FILE)) >= commits


# -- a read that fails ---------------------------------------------------------------------------------------------

def test_each_git_process_of_the_read_that_fails_leaves_the_rewrite_unproved(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    scopes = cited(world, [MOVED])
    world.git(scopes.pub_remote, *PARTIAL, "true")
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    for number in range(1, reads_of(world, scopes, shim) + 1):
        shim.acts(number, "fail", says="fatal: planted by the test")
        found = world.tessr(scopes.priv, "fix")
        assert shim.acted, f"process {number} of the read never started: {shim.history()}"
        when = f"tessr fix whose read lost process {number}, git {' '.join(shim.history()[number - 1])}"
        unproved(found, 1, when)
        assert fh.notes_of(scopes) == spelled(CITED), f"{when}: it wrote the file"
        kept.same(when)
        fh.nothing_runs(world, [shim], when)
    shim.acts()
    written(world.tessr(scopes.priv, "fix"), scopes, REWRITTEN, "tessr fix, once nothing fails")


@pytest.mark.slow
def test_each_git_process_of_the_read_that_hangs_ends_within_the_bound(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    """The bound is the product's own, 60 s, and no contract names a way to shorten it: every process hangs at once,
    each in the engine of a copy of `priv` of its own, so that the test waits it out once. Each hangs with a child that
    holds its pipes, which is to end with it.

    One copy more declares `pub` twice, as `pub` and as `twin`, cites both, and every git of its reads hangs: `tessr
    fix` reads both histories within one bound, and a second one, sent `LATER` s after it, waits for it within its
    own."""
    scopes = cited(world, [MOVED])
    world.git(scopes.pub_remote, *PARTIAL, "true")
    number = reads_of(world, scopes, fh.shimmed(world, scopes))
    ok(world.tessr(scopes.priv, "system", "engine", "stop"), "priv's engine stopped before it is copied")
    copies = [copied(world, scopes, str(at)) for at in range(1, number + 1)]
    for at, (_, shim, _) in enumerate(copies, start=1):
        shim.acts(at, "hang")
    twice, both, _ = copied(world, scopes, "twice")
    fh.configured(world, twice.priv, f'\n[scopes.twin]\nurl = "{scopes.pub_remote.as_posix()}"\n', "pub, as twin")
    ok(world.tessr(twice.priv, "system", "fetch", env=both.env), "both scopes fetched")
    write_lf(twice.priv / CITING, spelled(TWINS))
    stale = world.tessr(twice.priv, "check", "--json", env=both.env).json()["errors"]
    assert [error["code"] for error in stale] == ["E-CITE-STALE"] * 2, stale
    kept_twice = Kept(world, twice)
    both.acts(1, "hang", on=True)
    found: dict[int | str, tuple] = {}

    def run(at: int | str, copy: Scopes, shim: Shim, later: float = 0.0) -> None:
        time.sleep(later)
        started = time.monotonic()
        found[at] = world.tessr(copy.priv, "fix", env=shim.env), time.monotonic() - started

    threads = [threading.Thread(target=run, args=(at, copy, shim)) for at, (copy, shim, _) in enumerate(copies, 1)]
    threads += [threading.Thread(target=run, args=("both", twice, both)),
                threading.Thread(target=run, args=("second", twice, both, LATER))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(fh.READ_SECONDS + 3 * WAIT_SECONDS)
    for at, (copy, shim, kept) in enumerate(copies, start=1):
        assert at in found, f"tessr fix whose process {at} hangs gave no answer"
        answer, seconds = found[at]
        assert shim.acted, f"process {at} of the read never started: {shim.history()}"
        when = f"tessr fix whose read hung at process {at}, git {' '.join(shim.history()[at - 1])}"
        unproved(answer, 1, when)
        assert seconds < fh.READ_SECONDS, f"{when}: it answered after {seconds:.1f} s"
        assert fh.notes_of(copy) == spelled(CITED), f"{when}: it wrote the file"
        kept.same(when)
    for at, when in (("both", "tessr fix of two scopes"), ("second", "a second tessr fix beside it")):
        assert at in found, f"{when} gave no answer"
        answer, seconds = found[at]
        unproved(answer, 2, when)
        assert seconds < fh.READ_SECONDS, f"{when}: it answered after {seconds:.1f} s"
        for scope in ("pub", "twin"):
            assert f"{scope}'s history takes longer to read than fix waits (60 s)" in answer.err, answer.err
    first, *others = [told["time"] for told in both.started() if told["history"]]
    assert all(began - first > 50 for began in others), \
        f"two histories were read at once: processes started {[began - first for began in others]} s after the first"
    assert fh.notes_of(twice) == spelled(TWINS)
    kept_twice.same("two tessr fix of two scopes")
    fh.nothing_runs(world, [both, *(shim for _, shim, _ in copies)], "every run answered")


def copied(world, scopes: Scopes, name: str) -> tuple[Scopes, Shim, Kept]:
    """A copy of `priv`, its engine started through a shim of its own."""
    clone = world.root / f"priv-{name}"
    shutil.copytree(scopes.priv, clone, symlinks=True)
    world.clones.append(clone)
    copy, shim = Scopes(scopes.pub, clone, scopes.pub_remote, scopes.priv_remote), Shim(world, f"git-{name}")
    ok(world.tessr(clone, "status", env=shim.env), "the copy's engine started")
    return copy, shim, Kept(world, copy)


CHUNK = 4096
BIG = 1 << 20
SENT_SECONDS = 150.0
"""How long the throttled transfer takes, never silent: past the read's 60 s and the run's 70."""


@pytest.mark.slow
def test_a_remote_still_sending_after_sixty_seconds_proves_nothing_and_the_run_ends(world):
    # refs: AC-draft-17c682-2, AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    import random

    def big(world, pub: Path) -> None:
        (pub / "docs/big.bin").write_bytes(random.Random(BIG).randbytes(BIG))
        world.commit_all(pub, "pub: a big file")

    scopes = cited(world, [big, Step(files={"docs/big.bin": None}), MOVED])
    world.git(scopes.pub_remote, *PARTIAL, "false")
    bridged(world)
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    daemon = Daemon(scopes.pub_remote.parent, world.env)
    throttle = Throttle(daemon.port, CHUNK, SENT_SECONDS / (BIG / CHUNK))
    try:
        fh.redirected(world, scopes, daemon.url(scopes.pub_remote.name, throttle.port))
        started = time.monotonic()
        found = world.tessr(scopes.priv, "fix")
        seconds = time.monotonic() - started
        assert throttle.downs, f"tessr fix received nothing of pub's history: {found.out}{found.err}"
        unproved(found, 1)
        assert "pub's history takes longer to read than fix waits (60 s)" in found.err, found.err
        assert 60 <= seconds < fh.READ_SECONDS, f"it answered after {seconds:.1f} s; {throttle.silences()}"
        assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
        kept.same("tessr fix")
        fh.nothing_runs(world, [shim], "tessr fix", {daemon.proc.pid})
    finally:
        throttle.close()
        daemon.close()


@pytest.mark.parametrize("how, why", [
    ("gone", "pub's history cannot be read whole (fatal: "),
    ("asks for a credential",
     "pub's history cannot be read whole (fatal: could not read Username for 'http://127.0.0.1:"),
    ("a clone of depth 1", "pub's history cannot be read whole (its remote is a shallow clone)"),
    ("no longer gives the fetched commit", "pub's history cannot be read whole ("),
    ("rewritten", "pub's history was rewritten after "),
], ids=["gone", "asks for a credential", "a clone of depth 1", "no longer gives the fetched commit", "rewritten"])
def test_a_history_that_the_remote_does_not_give_whole_proves_nothing(world, how, why):
    # refs: AC-draft-17c682-2, AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    """`pub`'s remote is changed once `priv` has fetched it and judged its Citation. `rewritten` is the one that changes
    the store too: `priv` fetches a history that does not hold the tip it fetched before."""
    scopes = cited(world, [Step([SECOND, Section(5, "Fifth")]), MOVED])
    locked, prompts = None, world.root / "asked.txt"
    if how == "asks for a credential":
        asking = fh.command_shim(world.root / "asking", "ask", f"open({str(prompts)!r}, 'wb').close()\nprint('x')\n")
        world.env.update(GIT_ASKPASS=str(asking), SSH_ASKPASS=str(asking))
    if how == "rewritten":
        why += world.git(scopes.pub, "rev-parse", "HEAD")[:12]
        world.git(scopes.pub, "commit", "-q", "--amend", "-m", "pub: the same tree, another commit")
        fh.advanced(world, scopes, [], force=True)
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    try:
        if how == "gone":
            fh.redirected(world, scopes, (world.root / "nowhere.git").as_posix())
        elif how == "asks for a credential":
            locked = fh.Locked()
            fh.redirected(world, scopes, locked.url)
        elif how == "a clone of depth 1":
            fh.redirected(world, scopes, fh.shallow_remote(world, scopes).as_posix())
        elif how == "no longer gives the fetched commit":
            fh.redirected(world, scopes, fh.without_its_tip(world, scopes).as_posix())
        started = time.monotonic()
        found = world.tessr(scopes.priv, "fix")
        seconds = time.monotonic() - started
    finally:
        if locked is not None:
            locked.close()
    unproved(found, 1)
    assert why in found.err, found.err
    assert locked is None or (locked.asked and not any(locked.asked) and not prompts.exists()), \
        f"the server was asked with {locked.asked}, and the person was {'' if prompts.exists() else 'not '}prompted"
    assert seconds < fh.READ_SECONDS, f"it answered after {seconds:.1f} s"
    assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
    kept.same("tessr fix")
    fh.nothing_runs(world, [shim], "tessr fix")


@pytest.mark.parametrize("does", ["err", "halve", "clip"])
def test_each_git_process_of_the_read_that_exits_0_with_no_whole_answer_leaves_the_rewrite_unproved(world, does):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2, ADR-33.2.6.3
    """`err`: its words hold a line `error:` that names an object, as git's do of one it cannot read. `halve`, `clip`:
    half of its answer, or its end, is lost. A process that gives no such answer does its work, and that run proves the
    rewrite."""
    scopes = followed(world, [moved(SECOND)])
    world.git(scopes.pub_remote, *PARTIAL, "true")
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    says, acted = f"error: unable to read {world.git(scopes.pub, 'rev-parse', 'HEAD^{tree}')}", []
    for number in range(1, reads_of(world, scopes, shim) + 1):
        shim.acts(number, does, says=says)
        found = world.tessr(scopes.priv, "fix", "--plan")
        when = f"process {number} of the read, git {' '.join(shim.history()[number - 1])}"
        if shim.acted:
            acted.append(when)
            unproved(found, 1, when, planned=True)
            assert WHOLE in found.err, f"{when}: {found.err}"
        else:
            assert counted(1, 0, planned=True) in found.out.splitlines(), f"{when}: {found.out}{found.err}"
        kept.same(when)
    assert len(acted) > 1, f"the shim changed the answer of these alone: {acted}"


def test_a_remote_that_knows_no_filter_and_fails_is_answered_by_the_error_of_git_and_not_its_warning(world):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3
    """The remote has lost the contents of a file, which it is then asked for with the rest."""
    scopes = followed(world, [Step([SECOND, FOURTH]), moved(SECOND)])
    world.git(scopes.pub_remote, *PARTIAL, "false")
    fh.loses(world, scopes.pub_remote, world.git(scopes.pub, "rev-parse", spelled(f"HEAD~1:{fh.ENGINE_FILE}")))
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    why = found.err.partition(WHOLE)[2]
    assert why.startswith(("error: ", "fatal: ", "remote: ")), found.err


def test_a_ledger_whose_list_the_store_has_lost_proves_nothing(world):
    # refs: AC-draft-17c682-2, AC-draft-17c682-3, ADR-33.2.6.1
    """The list of an earlier commit of `pub`'s Ledger, which may name a path where the document stood."""
    scopes = followed(world, [moved(SECOND)])
    store = fh.git_dir(world, scopes.priv) / fh.STORE
    at = (f"--git-dir={store}",)
    ref = world.git(scopes.priv, *at, "for-each-ref", "--format=%(refname)", "refs/tessera/alloc/adr")
    lists = world.git(scopes.priv, *at, "log", "--format=%H", ref, "--", "entries").split()
    now, *before = [world.git(scopes.priv, *at, "rev-parse", f"{commit}:entries") for commit in lists]
    assert before and before[0] != now, f"one list alone in pub's Ledger: {lists}"
    fh.loses(world, store, before[0])
    kept = Kept(world, scopes)
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    assert WHOLE + "an object of it is missing)" in found.err, found.err
    assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
    kept.same("tessr fix")


def test_a_silent_remote_is_waited_for_as_long_as_a_first_answer_may_take(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2, ADR-33.2.3
    scopes = followed(world, [moved(SECOND)])
    bridged(world)
    shim, kept, silent = fh.shimmed(world, scopes), Kept(world, scopes), Silent()
    try:
        fh.redirected(world, scopes, silent.url())
        started = time.monotonic()
        found = world.tessr(scopes.priv, "fix")
        seconds = time.monotonic() - started
    finally:
        silent.close()
    assert silent.connections, f"tessr fix never reached the remote: {found.out}{found.err}"
    unproved(found, 1)
    assert WHOLE + "the remote did not answer within 5 s)" in found.err, found.err
    assert 5 <= seconds < 25, f"it answered after {seconds:.1f} s"
    kept.same("tessr fix")
    fh.nothing_runs(world, [shim], "tessr fix")


def test_no_fetch_of_a_history_can_prompt_or_start_git_s_maintenance(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2, ADR-29.2.4
    scopes = followed(world, [moved(SECOND)])
    world.git(scopes.pub_remote, *PARTIAL, "true")
    shim = fh.shimmed(world, scopes)
    reads_of(world, scopes, shim)
    fetches = [told for told in shim.started() if told["history"] and "fetch" in told["argv"]]
    assert len(fetches) > 1, fetches
    for told in fetches:
        assert told["prompts"] == ["0", "never"], f"GIT_TERMINAL_PROMPT, GCM_INTERACTIVE: {told}"
        assert "--no-auto-maintenance" in told["argv"], told


def test_a_history_that_cannot_be_written_proves_nothing_and_leaves_a_line_in_the_engine_log(world):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3
    """A file stands where the histories are read: a mode would not stop a test run as root."""
    scopes = followed(world, [moved(SECOND)])
    directory = fh.git_dir(world, scopes.priv)
    ok(world.tessr(scopes.priv, "status"), "priv's engine started")
    histories, log = directory / fh.HISTORIES, directory / "tessera/engine.log"
    if histories.exists():
        histories.rmdir()
    write_lf(histories, "A file.\n")
    before = log.read_text("utf-8")
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    assert WHOLE + "its read failed, as the engine log says)" in found.err, found.err
    assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
    added = log.read_text("utf-8").removeprefix(before).splitlines()
    assert any("history" in line and "pub" in line for line in added), f"the engine log says nothing of it: {added}"


def test_a_store_whose_previous_tip_is_damaged_proves_nothing(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2, ADR-33.2.3
    """`pub` rewrote its history, which only the previous tip that the store keeps can tell: its file is emptied, as a
    machine that lost its power may leave it."""
    scopes = followed(world, [moved(SECOND)])
    world.git(scopes.pub, "commit", "-q", "--amend", "-m", "pub: the same tree, another commit")
    fh.advanced(world, scopes, [], force=True)
    previous = fh.git_dir(world, scopes.priv) / fh.STORE / "refs/tessera/previous/tessera/tip"
    assert world.git(scopes.priv, f"--git-dir={fh.git_dir(world, scopes.priv) / fh.STORE}", "rev-parse",
                     "refs/tessera/previous/tessera/tip"), "the store keeps no previous tip"
    previous.parent.mkdir(parents=True, exist_ok=True)
    previous.write_bytes(b"")
    kept = Kept(world, scopes)
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    assert WHOLE in found.err, found.err
    assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
    kept.same("tessr fix")


# -- a history made to cost ----------------------------------------------------------------------------------------

def copies(count: int, folder: str, text: Callable[[int], str]) -> dict[str, str]:
    return {f"{folder}/{number}.md": text(number) for number in range(count)}


def another(version: int, places: int) -> Callable[[int], str]:
    """The text of each copy in one version: no two bodies alike, and the ten titles of a version stand in the next."""
    return lambda number: fh.document(Section(2, f"Title {number % 10}", f"Words {version * places + number}."))


GONE = "copies/a"


def replaced_by(count: int, *held: dict[str, str]) -> Callable:
    """The document replaced by `count` copies, then `held`, a commit each, then the document put back."""
    same = fh.document(SECOND)
    return fh.commits({fh.ENGINE_FILE: None, **copies(count, GONE, lambda _: same)}, *held,
                      {**dict.fromkeys((path for path, text in (held[-1] if held else {}).items() if text is not None)),
                       fh.ENGINE_FILE: same})


def beside(tree: fh.Tree) -> Callable:
    """The document replaced by `tree`, then put back: each of its files is one that an exact move may have made."""
    return fh.commits({fh.ENGINE_FILE: None, "many": tree}, {fh.ENGINE_FILE: fh.document(SECOND), "many": None})


COSTLY = {
    "8,000 copies, each moved": lambda: replaced_by(8000, {
        **dict.fromkeys(copies(8000, GONE, str)), **copies(8000, "copies/b", lambda _: fh.document(SECOND))}),
    "a folder list of 524,289 files": lambda: beside(fh.Tree(524_289, 1, 8)),
    "4,000 copies, each edited twice": lambda: replaced_by(
        4000, *(copies(4000, GONE, another(version, 4000)) for version in range(2))),
    "900 copies, each edited 60 times": lambda: replaced_by(
        900, *(copies(900, GONE, another(version, 900)) for version in range(60))),
}
"""What `pub`'s history holds before the move that `priv` would follow: a history that asks for more memory, or more
time, than its few bytes on the wire tell."""


@pytest.mark.slow
@pytest.mark.skipif(sys.platform != "linux", reason="the memory of an engine is read in /proc")
@pytest.mark.parametrize("name", COSTLY)
def test_a_history_made_to_cost_proves_nothing_within_the_bounds_of_memory_and_time(world, name):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    scopes = followed(world, [COSTLY[name](), moved(SECOND)])
    assert world.tessr(scopes.priv, "check").code == 1, "priv cites no moved section"
    kept = Kept(world, scopes)
    with fh.Memory(world, scopes.priv) as memory:
        started = time.monotonic()
        found = world.tessr(scopes.priv, "fix")
        seconds = time.monotonic() - started
    assert max(memory.engine, memory.git) < 500, (
        f"the engine held {memory.engine:.0f} MB, and {memory.git_said[:300]} {memory.git:.0f} MB, in {seconds:.1f} s: "
        f"exit {found.code}: {found.out}{found.err[:2000]}")
    unproved(found, 1)
    assert seconds < fh.READ_SECONDS, f"it answered after {seconds:.1f} s"
    assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
    kept.same("tessr fix")


def dotted(parts: int) -> Callable:
    """One commit whose configuration starts with a key of `parts` parts."""
    def act(world, pub: Path) -> None:
        now = (pub / fh.CONFIGURATION).read_text("utf-8")
        fh.commits({fh.CONFIGURATION: ".".join(["a"] * parts) + " = 1\n" + now}, {fh.CONFIGURATION: now})(world, pub)
    return act


def whole(world, pub: Path) -> None:
    """Every content comes with the first fetch, and `git` compares none on its way there."""
    for repo in (pub, world.root / "pub.git"):
        world.git(repo, "config", "pack.window", "0")
        world.git(repo, "config", "core.compression", "1")
        world.git(repo, "config", "receive.unpackLimit", "1")
    world.git(world.root / "pub.git", *PARTIAL, "false")


def along(places: Sequence[str]) -> Step:
    """`SECOND` moved, beside a `relink` line for each of `places`."""
    step = moved(SECOND)
    return step._replace(lines=[*(f"relink\t@-1\t{place}\n" for place in places), *step.lines])


COPIES = [f"docs/adr/x{number}.md" for number in range(16)]
MANY = "docs/adr/many"


def versions_of(count: int, commits: int) -> Callable:
    """`COPIES`, then `commits` commits, no two of which hold the same: each changes one of them to the other of two
    texts of the document, and `count` more in the folder `MANY`, all alike, to the other too."""
    texts = [fh.document(SECOND, Section(4, "Fourth", words)) for words in ("One.", "Another.")]

    def act(world, pub: Path) -> None:
        many = [Kind(fh.FOLDER, fh.Listed("100644", {f"{number:03}.md": text for number in range(count)})
                     .made(world, pub)) for text in texts]

        def change(number: int) -> dict[str, str | Kind]:
            at = (number & -number).bit_length() - 1
            return {COPIES[at]: texts[1 - (number >> at + 1 & 1)], MANY: many[number % 2]}

        fh.commits(dict.fromkeys(COPIES, texts[0]), *map(change, range(1, commits)),
                   dict.fromkeys([*COPIES, MANY]))(world, pub)
    return act


UNDER = "d/" * 10 + "x.md"
CHAINS = "4 chains of 6 files of 120 MB"
"""The one whose rewrite is written: git reads it within the bound, one chain at a time."""
SWOLLEN = {
    CHAINS: lambda: [whole, fh.commits({"big": fh.Chains(4, 5, 120 << 20)}, {"big": None}), moved(SECOND)],
    "a key of 22,000 parts in its configuration": lambda: [dotted(22_000), moved(SECOND)],
    "lists of 31 MB in each of ten folders": lambda: [
        whole, fh.commits(*({"d": fh.Deep(UNDER, 130_000, 215, fh.document(SECOND, Section(4, "Fourth", word)))}
                            for word in ("One.", "Another.")), {"d": None}), along([UNDER])],
    "12 titles of 7 MB, a character of 4 bytes in each": lambda: [
        fh.commits(*({fh.ENGINE_FILE: fh.document(SECOND, Section(9, f"\U0001F600{number}" + "a" * (7 << 20), "x"))}
                     for number in range(12)), {fh.ENGINE_FILE: fh.document(SECOND)}), moved(SECOND)],
    "106 paths, 91 of them changed in each of 65,000 commits": lambda: [
        versions_of(90, 65_000), along([*COPIES, *(f"{MANY}/{number:03}.md" for number in range(90))])],
}
"""Steps of a history whose size is within every limit that its commits, its folder lists and its files have, and which
a read that counts no more than those keeps in more memory than it may."""


@pytest.mark.slow
@pytest.mark.skipif(sys.platform != "linux", reason="the memory of an engine is read in /proc")
@pytest.mark.parametrize("name", SWOLLEN)
def test_a_history_that_swells_as_it_is_read_is_read_within_the_bound_of_memory_or_past_the_limits(world, name):
    # refs: AC-draft-17c682-2, AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    scopes = followed(world, SWOLLEN[name]())
    assert world.tessr(scopes.priv, "check").code == 1, "priv cites no moved section"
    with fh.Memory(world, scopes.priv) as memory:
        started = time.monotonic()
        found = world.tessr(scopes.priv, "fix")
        seconds = time.monotonic() - started
    said = f"in {seconds:.1f} s: exit {found.code}: {found.out}{found.err[:2000]}"
    assert memory.engine < 500, f"the engine held {memory.engine:.0f} MB, {said}"
    assert memory.git < 500, f"{memory.git_said[:300]} held {memory.git:.0f} MB, {said}"
    if name == CHAINS:
        written(found, scopes, REWRITTEN)
    else:
        unproved(found, 1)
        assert WHOLE + "it is past the limits of fix)" in found.err, said
        assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"


def titled(versions: int, length: int) -> Callable:
    """The document in `versions` commits, each with another section at the Address, titled in `length` characters."""
    return fh.commits(*({fh.ENGINE_FILE: fh.document(Section(2, f"{number} {'t' * length}", f"Words {number}."))}
                        for number in range(versions)), {fh.ENGINE_FILE: fh.document(SECOND)})


def configurations(count: int, tables: int) -> Callable:
    """`count` commits, each another configuration: beside what it declared, a Registry whose `document` is a list of
    `tables` empty tables."""
    def act(world, pub: Path) -> None:
        now = (pub / fh.CONFIGURATION).read_text("utf-8")
        fh.commits(*({fh.CONFIGURATION: f'{now}\n[registries.large{number}]\nprefix = "LARGE"\ndocument = ['
                      + "{}," * tables + "]\n"} for number in range(count)), {fh.CONFIGURATION: now})(world, pub)
    return act


def merges_of(parents: int, count: int) -> Callable:
    """`count` commits that keep the document, each a merge of the same `parents` commits, which have no parent and hold
    another version of it."""
    def act(world, pub: Path) -> None:
        text = spelled(fh.document(SECOND, Section(4, "Fourth")))
        stream = [f"blob\nmark :{parents + 1}\ndata {len(text.encode('utf-8'))}\n{text}\n"]
        who = "committer Test <test@example.invalid> {} +0000\ndata 0\n"
        stream += [f"reset refs/heads/roots\n\ncommit refs/heads/roots\nmark :{number}\n{who.format(number)}"
                   f"M 100644 :{parents + 1} {spelled(fh.ENGINE_FILE)}\n\n" for number in range(1, parents + 1)]
        every = "".join(f"merge :{number}\n" for number in range(1, parents + 1))
        stream += [f"commit refs/heads/drawn\n{who.format(parents)}" + ("" if number else "from refs/heads/main^0\n")
                   + every + "\n" for number in range(count)]
        run_bounded(["git", "fast-import", "--quiet"], cwd=pub, env=world.env, input="".join(stream).encode("utf-8"),
                    capture_output=True, check=True)
        world.git(pub, "reset", "-q", "--hard", "drawn")
    return act


def recorded(lists: int, rows: int) -> Callable:
    """`lists` commits of `pub`'s Ledger, each a list of `rows` more Entries that gives each another path; then the list
    that stood before."""
    def act(world, pub: Path) -> None:
        world.git(world.root / "pub.git", "config", "pack.window", "0")  # git compares lists of 7 MB for a minute
        now = world.ledger_file(world.root / "pub.git", ALLOC, "entries").rstrip("\n") + "\n"
        fh.lists(world, ALLOC, *(now + "".join(f"{number}\tactive\t{version}/{number}.md\t{'1' * 40}\n"
                                               for number in range(100, 100 + rows)) for version in range(lists)), now)
    return act


ONE_SECTION = "a folder of 1,048,576 files"
"""The one whose rewrite is written: it is read whole, in folder lists of 16 entries, and shows one section."""


def answered(world, scopes: Scopes, *argv: str) -> Result:
    """The answer of `tessr <argv>` in `priv`, which the harness does not read: it takes minutes over megabytes."""
    ran = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=scopes.priv, env=world.env, capture_output=True)
    return Result(ran.returncode, ran.stdout.decode("utf-8"), ran.stderr.decode("utf-8"))


LARGE = {
    ONE_SECTION: (lambda: beside(fh.Tree(16, 5, 220)), 1),
    "3,000 titles of 2,000 characters, cited 200 times": (lambda: titled(3000, 2000), 200),
    "20 configurations with a list of 700,000 tables": (lambda: configurations(20, 700_000), 1),
    "4,000 merges of 1,000 parents": (lambda: merges_of(1000, 4000), 1),
    "50 lists of 100,000 Entries in the Ledger": (lambda: recorded(50, 100_000), 1),
}
"""What the engine reads of a history before it knows that it proves the rewrite, or that it does not, and how many
times the moved section is cited."""


@pytest.mark.slow
@pytest.mark.skipif(sys.platform != "linux", reason="the memory of an engine is read in /proc")
@pytest.mark.parametrize("name", LARGE)
def test_a_large_history_is_read_within_the_bounds_of_memory_and_time_whatever_it_proves(world, name):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    made, times = LARGE[name]
    scopes = followed(world, [made(), moved(SECOND)])
    write_lf(scopes.priv / CITING, spelled(CITED * times))
    kept = Kept(world, scopes)
    with fh.Memory(world, scopes.priv) as memory:
        checked = answered(world, scopes, "check")
        started = time.monotonic()
        found = answered(world, scopes, "fix")
        seconds = time.monotonic() - started
    said = f"in {seconds:.1f} s: exit {found.code}: {found.out[:500]}{found.err[:2000]}"
    assert checked.code == 1, "priv cites no moved section"
    assert memory.engine < 500, f"the engine held {memory.engine:.0f} MB, {said}"
    assert memory.git < 500, f"{memory.git_said[:300]} held {memory.git:.0f} MB, {said}"
    assert seconds < fh.READ_SECONDS, f"it answered {said}"
    assert len(found.err) < 100_000, f"{len(found.err)} characters printed: {said}"
    if found.code == 0 or name == ONE_SECTION:
        assert times == 1, f"it wrote a rewrite that the history refutes: {said}"
        written(found, scopes, REWRITTEN)
    else:
        unproved(found, times)
        assert times > 1 or WHOLE in found.err, said
        assert fh.notes_of(scopes) == spelled(CITED * times), "it wrote the file"
    kept.same("tessr fix")


# -- what a history can make a command print ------------------------------------------------------------------------

LONG = Section(2, "First " + "t" * 200_000, "The words of the first.")
FOURTH = Section(4, "Fourth")
PRINTED = {
    "a title that moved": [Step([FOURTH]), Step([LONG, FOURTH]), moved(LONG, beside=[FOURTH])],
    "many titles": [titled(150, 2000), moved(SECOND)],
    "git's words": [moved(SECOND)],
}


@pytest.mark.parametrize("name", PRINTED)
def test_what_a_history_holds_makes_no_answer_longer_than_a_person_can_read(world, name):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3
    """The answers to 20 Citations, in text and in JSON, are each under 100,000 characters."""
    scopes = followed(world, PRINTED[name])
    write_lf(scopes.priv / CITING, spelled(CITED * 20))
    if name == "git's words":
        shim = fh.shimmed(world, scopes)
        shim.acts(1, "fail", says="fatal: " + "w" * 2_000_000, on=True)
    said = {argv: answered(world, scopes, *argv) for argv in (
        ("check",), ("check", "--json"), ("fix",), ("fix", "--json"))}
    lengths = {" ".join(argv): len(answer.out + answer.err) for argv, answer in said.items()}
    assert max(lengths.values()) < 100_000, f"characters printed: {lengths}"
    assert all(answer.code == 1 and "E-CITE-STALE" in answer.out + answer.err for answer in said.values()), said
    unproved(said["fix",], 20)
    assert fh.notes_of(scopes) == spelled(CITED * 20), "tessr fix wrote the file"


# -- what runs beside it, and an engine that dies ------------------------------------------------------------------

def fixing(world, scopes: Scopes, shim: Shim) -> subprocess.Popen:
    """`tessr fix` started, once the process of its read that `shim` stops has started."""
    running = subprocess.Popen([sys.executable, "-m", "tessr", "fix"], cwd=scopes.priv, env=world.env,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    world.doors.append(running)
    deadline = time.monotonic() + WAIT_SECONDS
    while not shim.acted and running.poll() is None and time.monotonic() < deadline:
        time.sleep(0.05)
    if not shim.acted:
        shim.release()
        out, err = running.communicate(timeout=2 * WAIT_SECONDS)
        raise AssertionError(f"tessr fix never came to that process of a read: {out.decode()}{err.decode()}")
    return running


def test_a_mint_sent_while_the_history_is_read_is_answered_before_the_read_ends(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    scopes = cited(world, [MOVED])
    shim = fh.shimmed(world, scopes)
    shim.acts(1, "hold")
    running = fixing(world, scopes, shim)
    minted = world.tessr(scopes.priv, "mint", "adr", "Beside", "--json")
    reading = running.poll() is None and not (shim.directory / "go").exists()
    shim.release()
    out, err = running.communicate(timeout=2 * WAIT_SECONDS)
    assert minted.code == 0 and reading, f"the mint waited for the read: exit {minted.code}: {minted.out}{minted.err}"
    assert running.returncode == 0 and fh.notes_of(scopes) == spelled(REWRITTEN), (out + err).decode()


def test_a_file_edited_while_the_history_is_read_keeps_the_edit_and_is_rewritten_as_it_stands(world):
    # refs: ADR-33.2.6.2
    scopes = cited(world, [MOVED])
    shim = fh.shimmed(world, scopes)
    shim.acts(1, "hold")
    running = fixing(world, scopes, shim)
    write_lf(scopes.priv / CITING, spelled("# Written meanwhile\n\nNow, see pub::@-1.2 here.\n"))
    shim.release()
    out, err = running.communicate(timeout=2 * WAIT_SECONDS)
    assert running.returncode == 0, (out + err).decode()
    assert fh.notes_of(scopes) == spelled("# Written meanwhile\n\nNow, see pub::@-1.3 here.\n"), (out + err).decode()


@pytest.mark.parametrize("fetched", [True, False], ids=["pub moves it again and priv fetches it", "priv cites another"])
def test_a_read_that_is_for_another_state_proves_nothing_and_the_next_fix_answers_by_the_new_one(world, fetched):
    # refs: AC-draft-17c682-2, AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    third = Section(3, "Third")
    scopes = followed(world, [Step([SECOND, third]),
                              Step([SECOND._replace(number=5), third._replace(number=6)], [goes(SECOND, 5), goes(third, 6)])])
    shim = fh.shimmed(world, scopes)
    shim.acts(1, "hold")
    running = fixing(world, scopes, shim)
    now, rewritten = (CITED, "See pub::@-1.7.\n") if fetched else ("See pub::@-1.3.\n", "See pub::@-1.6.\n")
    try:
        if fetched:
            again = SECOND._replace(number=5)
            fh.advanced(world, scopes, [Step([again._replace(number=7), third._replace(number=6)], [goes(again, 7)])])
        else:
            write_lf(scopes.priv / CITING, spelled(now))
        kept = Kept(world, scopes)
        assert running.poll() is None, "tessr fix ended before the change was made"
    finally:
        shim.release()
    out, err = (said.decode() for said in running.communicate(timeout=2 * WAIT_SECONDS))
    unproved(Result(running.returncode, out, err), 1, "tessr fix whose read was for another state")
    assert INTERRUPTED in err, err
    assert fh.notes_of(scopes) == spelled(now), "it wrote the file"
    kept.same("tessr fix")
    shim.acts()
    written(world.tessr(scopes.priv, "fix"), scopes, rewritten, "the next tessr fix")


@pytest.mark.parametrize("last", [False, True], ids=["the first process", "the last process"])
def test_an_engine_told_to_stop_during_the_read_ends_it_and_the_next_one_mints(world, last):
    # refs: AC-draft-17c682-2, AC-draft-17c682-3, ADR-33.2.6.2, ADR-33.2.6.3
    """The process held is the first of the read, or the last, neither of them a fetch."""
    scopes = followed(world, [moved(SECOND)])
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    at = reads_of(world, scopes, shim) if last else 1
    shim.acts(at, "hold")
    began = time.monotonic()
    running = fixing(world, scopes, shim)
    try:
        assert "fetch" not in shim.history()[at - 1], f"the process held is a fetch: {shim.history()[at - 1]}"
        asked = time.monotonic()
        stopped = world.tessr(scopes.priv, "system", "engine", "stop")
        seconds = time.monotonic() - asked
        assert stopped.code == 0 and seconds < 10, \
            f"exit {stopped.code} after {seconds:.1f} s: {stopped.out}{stopped.err}"
        out, err = (said.decode() for said in running.communicate(timeout=2 * WAIT_SECONDS))
        answered = time.monotonic() - began
        fh.nothing_runs(world, [shim], "tessr fix and the stop")
    finally:
        shim.release()
    unproved(Result(running.returncode, out, err), 1, "tessr fix whose engine was told to stop")
    assert INTERRUPTED in err and answered < fh.READ_SECONDS, f"after {answered:.1f} s: {err}"
    assert fh.notes_of(scopes) == spelled(CITED), "it wrote the file"
    kept.same("tessr fix whose engine was told to stop")
    ok(world.tessr(scopes.priv, "mint", "adr", "After"), "a mint after the stop")


def test_an_engine_killed_during_the_read_leaves_nothing_once_another_fix_has_answered(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    """The engine dies with the last process of its read hung, the history fetched. That process and its
    child, which no engine is left to end, are ended here."""
    scopes = cited(world, [MOVED])
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    shim.acts(reads_of(world, scopes, shim), "hang")
    running = fixing(world, scopes, shim)
    histories = fh.git_dir(world, scopes.priv) / fh.HISTORIES
    fh.kill(fh.engine_pid(world, scopes.priv))
    assert histories.exists() and any(histories.iterdir()), "the engine died and left no history: nothing to delete"
    running.communicate(timeout=2 * WAIT_SECONDS)
    for pid in shim.pids():
        if fh.alive(pid):
            fh.kill(pid)
    write_lf(scopes.priv / CITING, spelled(CITED))  # a command that asked a second engine may have written the rewrite
    shim.acts()
    written(world.tessr(scopes.priv, "fix"), scopes, REWRITTEN, "tessr fix after an engine was killed")
    assert shim.history(), "that run read no history"
    kept.same("tessr fix after an engine was killed")
    assert json.loads(world.tessr(scopes.priv, "check", "--json").out)["errors"] == []


def test_the_judgement_after_the_read_is_told_the_same_earlier_commit_as_the_first(world):
    # refs: AC-draft-17c682-2, ADR-33.2.6.2
    """`priv`'s branch cites `Alpha`, an item of its own `@-1`, beside `pub`'s section; its `main` then puts an item
    above, and the branch is rebased. Only a run told the branch's old tip says that `Alpha` moved."""
    scopes = followed(world, [moved(SECOND)])
    priv = scopes.priv
    (own,) = (priv / "docs/adr").glob(spelled("@-1*.md"))

    def committed(path: Path, text: str) -> str:
        write_lf(path, spelled(text))
        world.commit_all(priv, "priv: work")
        return world.git(priv, "rev-parse", "HEAD")

    committed(own, "# @-1 — Own\n\n- Alpha.\n- Beta.\n")
    world.git(priv, "switch", "-q", "-c", "topic")
    old = committed(priv / CITING, "Alpha is @-1.1, and see pub::@-1.2.\n")
    world.git(priv, "switch", "-q", "main")
    committed(own, "# @-1 — Own\n\n- New.\n- Alpha.\n- Beta.\n")
    world.git(priv, "push", "-q", "origin", "main")
    world.git(priv, "switch", "-q", "topic")
    world.git(priv, "rebase", "-q", "main")
    untold = world.tessr(priv, "fix", "--plan")
    assert counted(1, 0, planned=True) in untold.out.splitlines(), untold.out + untold.err
    written(world.tessr(priv, "fix", "--was", old), scopes, "Alpha is @-1.2, and see pub::@-1.3.\n")
