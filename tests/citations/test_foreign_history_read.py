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
from pathlib import Path

import pytest

from support import foreign_history as fh
from support.foreign_history import MOVED, SECOND, Kept, Section, Shim, Step, cited, counted, goes, unproved, written
from support.lsp import Session
from support.mcp import Mcp, declare_mcp
from support.recording_git import marked
from support.remotes import Daemon, Throttle, bridged
from support.scopes import CITING, Scopes, spelled
from support.view import ok
from support.world import WAIT_SECONDS, run_bounded, write_lf

CITED, REWRITTEN = "See pub::@-1.2.\n", "See pub::@-1.3.\n"
TWINS = "See pub::@-1.2 and twin::@-1.2.\n"
LATER = 3.0
"""How long after a `tessr fix` whose read hangs a second one is sent, in seconds."""
PARTIAL = ("config", "uploadpack.allowFilter")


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


# -- what runs beside it, and an engine that dies ------------------------------------------------------------------

def fixing(world, scopes: Scopes, shim: Shim) -> subprocess.Popen:
    """`tessr fix` started, once the process of its read that `shim` stops has started."""
    running = subprocess.Popen([sys.executable, "-m", "tessr", "fix"], cwd=scopes.priv, env=world.env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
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
