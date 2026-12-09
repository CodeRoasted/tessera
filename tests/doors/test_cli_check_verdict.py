"""AC-298: `tessr check` prints its verdict as the first line of its standard output, with the count of findings and of
files (ADR-26.2.13, UG-7.1).

The verdict is the CLI's rendering of the judgement the engine answers, so it is proved here through real processes.
Every expected line is written out literally from the criterion, never computed by the rule it tests. The order of the
two streams is proved on one pseudo-terminal that both streams write to, in raw mode, so the bytes read are the bytes
written, in the order they were written; `--color=never` keeps that run's bytes to the clause it proves (AC-300 proves
the colour)."""

from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from support.check import located, offline
from support.world import COMMAND_SECONDS, WAIT_SECONDS, World, local_repo_with, run_bounded, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "verdict"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
ADR_1 = "docs/adr/first.md"
"""The one entry, adopted unnumbered: it becomes ADR-1."""
A_MD = "docs/a.md"
B_MD = "docs/b.md"
CLEAN = {ADR_1: "# First\n\nBody.\n", A_MD: "# A\n\nSee ADR-1.\n"}
ONE = {**CLEAN, A_MD: "# A\n\nSee ADR-9.\n"}
"""One unknown id, ADR-9, in `docs/a.md`: one finding in one file."""
THREE = {**CLEAN, A_MD: "# A\n\nSee ADR-9.\n\nAnd ADR-8.\n", B_MD: "# B\n\nSee ADR-7.\n"}
"""Three unknown ids, two in `docs/a.md` and one in `docs/b.md`: three findings in two files."""
IGNORED = """\
schema = 1

[[ignore]]
code = "E-CITE-UNKNOWN"
path = "docs/a.md"
address = "ADR-9"
count = 1
reason = "A quotation of a former numbering."
"""
JSON_KEYS = {"arms_run", "baseline_candidate", "configuration", "coordinate", "engine_version", "errors", "exit",
             "fetched", "ledgers", "directives"}
"""The keys of `check --json` on these fixtures before AC-298, as UGD-7.2.10 lists them, `directives` included, which
every run that judged citations carries (AC-524): the verdict adds none."""
VERDICT = re.compile(r"^(✓ 0 findings|(cannot judge: )?[0-9]+ findings?( in [0-9]+ files?)?)$")
"""Any verdict line AC-298 states."""


def repo_with(world: World, files: dict[str, str], name: str = "repo") -> Path:
    return local_repo_with(world, files, registries=REGISTRIES, name=name, adopt=("docs/adr",))


def first_line(text: str) -> str:
    return text.split("\n", 1)[0]


def merged(world: World, repo: Path, *argv: str) -> tuple[int, bytes]:
    """`tessr <argv>` with standard output and standard error one raw pseudo-terminal, as a person's terminal merges
    them: the bytes read, in the order the process wrote them."""
    import tty

    master, slave = os.openpty()
    tty.setraw(slave)
    read = bytearray()

    def drain() -> None:
        while True:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                return
            if not chunk:
                return
            read.extend(chunk)

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    proc = subprocess.Popen([sys.executable, "-m", "tessr", *argv], cwd=repo,
                            env={**world.env, "TERM": "xterm-256color"}, stdout=slave, stderr=slave,
                            stdin=subprocess.DEVNULL)
    os.close(slave)
    if repo not in world.clones:
        world.clones.append(repo)
    try:
        code = proc.wait(COMMAND_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise AssertionError(f"tessr {' '.join(argv)} had not exited {COMMAND_SECONDS} s after it started") from None
    reader.join(WAIT_SECONDS)
    assert not reader.is_alive(), f"the terminal was still open {WAIT_SECONDS:g} s after tessr exited"
    os.close(master)
    return code, bytes(read)


def test_ac298_a_clean_tree_prints_the_passing_verdict_then_the_stamp(world):
    repo = repo_with(world, CLEAN)
    checked = world.tessr(repo, "check")
    assert (checked.code, checked.err) == (0, ""), checked
    lines = checked.out.split("\n")
    assert lines[0] == "✓ 0 findings", f"the first line of check's standard output:\n{checked.out}"
    assert lines[1].startswith("stamp: "), f"the stamp follows the verdict:\n{checked.out}"


@pytest.mark.parametrize("files, verdict, findings", [
    pytest.param(ONE, "1 finding in 1 file", [("E-CITE-UNKNOWN", f"{A_MD}:3:5")], id="one-in-one"),
    pytest.param(THREE, "3 findings in 2 files", [("E-CITE-UNKNOWN", f"{A_MD}:3:5"), ("E-CITE-UNKNOWN", f"{A_MD}:5:5"),
                                                  ("E-CITE-UNKNOWN", f"{B_MD}:3:5")], id="three-in-two"),
])
def test_ac298_a_failing_tree_counts_its_findings_and_their_files(world, files, verdict, findings):
    repo = repo_with(world, files)
    checked = world.tessr(repo, "check")
    assert checked.code == 1 and located(checked) == findings, checked
    assert first_line(checked.out) == verdict, f"expected {verdict!r} first; standard output:\n{checked.out}"
    assert checked.out.split("\n").count(verdict) == 1, f"the verdict is printed once:\n{checked.out}"


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal")
def test_ac298_the_verdict_is_written_before_any_finding_on_a_terminal_that_merges_both_streams(world):
    repo = repo_with(world, THREE)
    code, printed = merged(world, repo, "check", "--color=never")
    text = printed.decode("utf-8")
    assert code == 1, text
    assert first_line(text) == "3 findings in 2 files", f"the first line the merged terminal shows:\n{text}"
    assert text.split("\n")[1].startswith("tessr: error[E-CITE-UNKNOWN]: "), text


def test_ac298_a_finding_located_at_a_ref_alone_cannot_judge_and_counts_no_file(world):
    remote = world.seeded_remote(REGISTRIES, CLEAN)
    seeded = world.clone(remote, "seeded")
    converged = world.tessr(seeded, "setup", "converge")
    assert converged.code == 0, converged
    fresh = world.clone(remote, "fresh")
    with offline(world, fresh):
        checked = world.tessr(fresh, "check", "--tree", "HEAD", "--fetched")
    assert checked.code == 2 and located(checked) == [("E-CHECK-LEDGER", "refs/tessera/alloc/adr")], checked
    assert first_line(checked.out) == "cannot judge: 1 finding", f"standard output:\n{checked.out}"


def test_ac298_a_shallow_clone_cannot_judge_and_counts_no_file(world):
    """`E-CHECK-SHALLOW` is located at `.git/shallow`, the clone's own state, no file of the judged tree."""
    remote = world.seeded_remote(REGISTRIES, CLEAN)
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    checked = world.tessr(shallow, "check", "--tree", "HEAD")
    assert checked.code == 2 and located(checked) == [("E-CHECK-SHALLOW", ".git/shallow")], checked
    assert first_line(checked.out) == "cannot judge: 1 finding", f"standard output:\n{checked.out}"


def test_ac298_a_finding_that_states_no_path_is_counted_by_its_location(world):
    """`E-CONVERGE-PREFIX` is located at a configuration key and states no path: it counts one file, by its location,
    so a finding whose producer gives no path is never left out of the count."""
    repo = repo_with(world, CLEAN)
    registries = repo / ".tessera/registries.toml"
    text = registries.read_text("utf-8")
    assert text.count("registries.adr") == 2, text
    write_lf(registries, text.replace("registries.adr", "registries.decisions"))
    world.git(repo, "add", ".tessera")
    checked = world.tessr(repo, "check", "--tree", "staged")
    assert checked.code == 1 and located(checked) == [("E-CONVERGE-PREFIX", "registries.decisions.prefix")], checked
    assert first_line(checked.out) == "1 finding in 1 file", f"standard output:\n{checked.out}"


def test_ac298_every_finding_ignored_passes_and_its_ignored_lines_follow_the_verdict(world):
    repo = repo_with(world, {**ONE, ".tessera/ignore.toml": IGNORED})
    checked = world.tessr(repo, "check")
    assert (checked.code, checked.err) == (0, ""), checked
    lines = checked.out.split("\n")
    assert lines[0] == "✓ 0 findings", checked.out
    assert lines[1].startswith("ignored[E-CITE-UNKNOWN]: docs/a.md:3:5: "), checked.out


@pytest.mark.parametrize("files", [pytest.param(CLEAN, id="clean"), pytest.param(THREE, id="failing")])
def test_ac298_json_carries_no_verdict(world, files):
    """`--json` is one canonical object whose keys are those it held before the criterion; nothing precedes it."""
    repo = repo_with(world, files)
    checked = world.tessr(repo, "check", "--json")
    assert checked.out.count("\n") == 1 and checked.out.startswith("{"), checked.out
    payload = checked.json()
    assert set(payload) == JSON_KEYS, sorted(set(payload) ^ JSON_KEYS)
    assert not any(VERDICT.match(line) for line in checked.out.split("\n")), checked.out


def test_ac298_fix_plan_prints_no_verdict(world):
    repo = repo_with(world, THREE)
    planned = world.tessr(repo, "fix", "--plan")
    assert planned.code == 1, planned
    assert not any(VERDICT.match(line) for line in planned.out.split("\n")), planned.out
    assert any(line.startswith("fix: ") for line in planned.out.split("\n")), planned.out


LAYOUTS = pytest.mark.parametrize("unbuffered", ["", "1"], ids=["buffered", "unbuffered"])
"""The two layouts Python opens standard output in: buffered, and, under `PYTHONUNBUFFERED` or `python -u`, the text
layer writing each print straight to the descriptor. A reader that leaves is met by a write in either, and a test of
the buffered one alone passed while `tessr status | true` printed a traceback under `PYTHONUNBUFFERED=1`, 12 runs of
12, which is how the guide's replay runs every command."""


def test_ac298_the_commit_hook_prints_the_verdict_first_on_a_refused_commit(world):
    """The hook prints check's whole output on standard output, standard error empty (UG-7.5), so it is run
    directly rather than through `World.tessr`, whose shape check wants a refusal on standard error."""
    repo = repo_with(world, CLEAN)
    write_lf(repo / A_MD, ONE[A_MD])
    world.git(repo, "add", A_MD)
    hooked = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=repo, env=world.env,
                         capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8")
    assert (hooked.returncode, hooked.stderr) == (1, ""), hooked
    assert first_line(hooked.stdout) == "1 finding in 1 file", f"the hook's output:\n{hooked.stdout}"
    assert hooked.stdout.split("\n")[1].startswith("tessr: error[E-CITE-UNKNOWN]: docs/a.md:3:5: "), hooked.stdout


@LAYOUTS
def test_ac298_a_reader_that_closes_standard_output_first_leaves_the_verdict_and_the_exit_whole(world, unbuffered):
    """The verdict is flushed before the findings, so a reader that closes standard output (`tessr check | head -1`)
    meets the write that follows: here the pipe's read end is closed before tessr starts, so the verdict's own write
    fails, deterministically. The findings still reach standard error, the exit is the judgement's, and no Python
    message about the broken pipe is printed."""
    repo = repo_with(world, ONE)
    read, write = os.pipe()
    os.close(read)
    try:
        proc = run_bounded([sys.executable, "-m", "tessr", "check"], cwd=repo,
                           env={**world.env, "PYTHONUNBUFFERED": unbuffered}, stdout=write,
                           stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    finally:
        os.close(write)
    err = proc.stderr.decode("utf-8")
    assert proc.returncode == 1, (proc.returncode, err)
    assert err.startswith("tessr: error[E-CITE-UNKNOWN]: docs/a.md:3:5: ") and "BrokenPipe" not in err \
        and "Exception" not in err, err


@LAYOUTS
def test_a_reader_that_closes_standard_output_before_the_last_flush_leaves_no_python_message(world, unbuffered):
    """`check | head -1` reads the verdict and closes the pipe; what `check` prints after it is flushed at the end of
    the run. `status`, whose whole output waits for that last flush, meets it deterministically with the pipe's read
    end closed before it starts: exit 0, standard error empty."""
    repo = repo_with(world, CLEAN)
    read, write = os.pipe()
    os.close(read)
    try:
        proc = run_bounded([sys.executable, "-m", "tessr", "status"], cwd=repo,
                           env={**world.env, "PYTHONUNBUFFERED": unbuffered}, stdout=write,
                           stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    finally:
        os.close(write)
    assert (proc.returncode, proc.stderr) == (0, b""), proc


@LAYOUTS
def test_a_reader_that_closes_standard_output_mid_print_leaves_no_python_message(world, unbuffered):
    """A print longer than standard output's buffer flushes inside the print itself, not at the run's end: with the
    pipe's read end closed before tessr starts, that write fails, deterministically, as `tessr init --plan | head -5`
    met it under load once `head` had left. The rest is dropped, the exit is the run's, and standard error holds no
    Python message: `system graph --json` of a repository whose one entry holds 400 lines, an answer past the
    buffer."""
    repo = repo_with(world, {**CLEAN, ADR_1: "# First\n\n" + "A line of the record's body.\n" * 400})
    whole = run_bounded([sys.executable, "-m", "tessr", "system", "graph", "--json"], cwd=repo, env=world.env,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    assert whole.returncode == 0 and len(whole.stdout) > io.DEFAULT_BUFFER_SIZE, \
        f"the premise: an answer longer than the buffer, {len(whole.stdout)} bytes"
    read, write = os.pipe()
    os.close(read)
    try:
        proc = run_bounded([sys.executable, "-m", "tessr", "system", "graph", "--json"], cwd=repo,
                           env={**world.env, "PYTHONUNBUFFERED": unbuffered}, stdout=write, stderr=subprocess.PIPE,
                           stdin=subprocess.DEVNULL)
    finally:
        os.close(write)
    assert (proc.returncode, proc.stderr) == (0, b""), proc


def test_ac298_the_verdict_is_first_when_both_streams_share_one_pipe(world):
    """`tessr check 2>&1 | less`: standard output a pipe is block-buffered, so the verdict reaches the shared pipe before
    the findings only because it is flushed before them."""
    repo = repo_with(world, THREE)
    proc = run_bounded([sys.executable, "-m", "tessr", "check"], cwd=repo, env=world.env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, encoding="utf-8")
    assert proc.returncode == 1, proc.stdout
    lines = proc.stdout.split("\n")
    assert lines[0] == "3 findings in 2 files" and lines[1].startswith("tessr: error[E-CITE-UNKNOWN]: "), proc.stdout


@LAYOUTS
def test_a_reader_that_closes_standard_error_leaves_the_exit_the_runs(world, unbuffered):
    """`tessr check 2>&1 | head -1`: the refusal's own write meets the closed pipe. Both streams' read end is closed
    before tessr starts, so it does deterministically, and the exit is the judgement's 1, never the 120 Python gives
    a run whose last flush failed, which a buffered standard error gave."""
    repo = repo_with(world, ONE)
    read, write = os.pipe()
    os.close(read)
    try:
        proc = run_bounded([sys.executable, "-m", "tessr", "check"], cwd=repo,
                           env={**world.env, "PYTHONUNBUFFERED": unbuffered}, stdout=write, stderr=write,
                           stdin=subprocess.DEVNULL)
    finally:
        os.close(write)
    assert proc.returncode == 1, proc


# -- no tick, and no exit 0, over a finding a commit refuses (ADR-26.2.13) --------------------------------------------

UNREGISTERED = "docs/adr/draft.md"
"""A file of the Registry's folder with no number and no row: an Unregistered candidate, Unfinished in the working
tree, refused in the staged tree."""
ADOPTING = REGISTRIES.replace('name = "verdict"\n', 'name = "verdict"\n\n[policy]\nadopt_on_commit = true\n')


def test_ac298_an_unfinished_finding_alone_exits_1_with_no_tick(world):
    repo = repo_with(world, CLEAN)
    write_lf(repo / UNREGISTERED, "# Draft\n")
    result = world.tessr(repo, "check")
    assert (result.code, first_line(result.out)) == (
        1, "1 unfinished finding in 1 file, which a commit refuses (1 untracked file checked)"), result.out + result.err
    assert "tessr: notice[unfinished]: E-ENTRY-UNREGISTERED: docs/adr/draft.md" in result.err, result.err
    payload = world.tessr(repo, "check", "--json").json()
    assert (payload["exit"], payload["errors"]) == (1, []), payload
    assert [item["code"] for item in payload["unfinished"]] == ["E-ENTRY-UNREGISTERED"], payload
    world.git(repo, "add", UNREGISTERED)
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert (staged.code, first_line(staged.out)) == (1, "1 finding in 1 file"), staged.out + staged.err


def test_ac298_unfinished_findings_in_tracked_files_are_counted_with_their_files(world):
    repo = repo_with(world, CLEAN)
    for path in (UNREGISTERED, "docs/adr/other.md"):
        write_lf(repo / path, "# Draft\n")
    world.git(repo, "add", "docs/adr")
    result = world.tessr(repo, "check")
    assert (result.code, first_line(result.out)) == (1, "2 unfinished findings in 2 files, which a commit refuses"), \
        result.out + result.err
    write_lf(repo / A_MD, "# A\n\nSee ADR-9.\n")
    beside = world.tessr(repo, "check")
    assert (beside.code, first_line(beside.out)) == (
        1, "1 finding in 1 file (2 unfinished findings, which a commit refuses)"), beside.out + beside.err
    for tree in ("staged", "default", "HEAD"):
        judged = world.tessr(repo, "check", "--tree", tree)
        assert "unfinished" not in first_line(judged.out) and "notice[adopt]" not in judged.out, (tree, judged.out)


def test_ac298_a_tick_is_printed_only_where_the_commit_passes(world):
    """Over a seeded sequence of 50 edits of the working tree, whenever `tessr check` exits 0 its first line starts
    `✓ 0 findings`, and `git add -A` then `git commit` of that tree passes the commit hook."""
    import random

    repo = repo_with(world, CLEAN)
    assert world.tessr(repo, "setup", "hooks").code == 0
    rng = random.Random(298)
    edits = [lambda at: write_lf(repo / f"docs/adr/draft-{at}.md", "# Draft\n"),
             lambda at: write_lf(repo / A_MD, f"# A\n\nSee ADR-{rng.choice([1, 9])}.\n"),
             lambda at: write_lf(repo / f"docs/note-{at}.md", "# Note\n\nSee ADR-1.\n"),
             lambda at: [path.unlink() for path in (repo / "docs/adr").glob("draft-*.md")]]
    passed = 0
    for at in range(50):
        rng.choice(edits)(at)
        result = world.tessr(repo, "check")
        assert (result.code == 0) == first_line(result.out).startswith("✓ 0 findings"), (at, result.out)
        if result.code == 0 and world.git(repo, "status", "--porcelain"):
            world.git(repo, "add", "-A")
            committed = run_bounded(["git", "commit", "-q", "-m", f"edit {at}"], cwd=repo, env=world.env,
                                    capture_output=True, encoding="utf-8")
            assert committed.returncode == 0, (at, committed.stdout + committed.stderr)
            passed += 1
    assert passed, "the sequence never reached a passing tree"


def test_ac298_a_candidate_the_commit_adopts_is_no_unfinished_finding(world):
    repo = local_repo_with(world, CLEAN, registries=ADOPTING, name="adopting", adopt=("docs/adr",))
    assert world.tessr(repo, "setup", "hooks").code == 0
    write_lf(repo / UNREGISTERED, "# Draft\n")
    result = world.tessr(repo, "check")
    assert (result.code, first_line(result.out)) == (0, "✓ 0 findings (1 untracked file checked)"), \
        result.out + result.err
    assert "tessr: notice[adopt]: the commit hook adopts 1 candidate of this tree (policy.adopt_on_commit)" in \
        result.out.splitlines(), result.out
    assert "notice[unfinished]" not in result.err, result.err
    assert world.tessr(repo, "check", "--json").json()["adopt"] == {"count": 1}
    world.git(repo, "add", "-A")
    committed = run_bounded(["git", "commit", "-m", "draft"], cwd=repo, env=world.env, capture_output=True,
                            encoding="utf-8")
    assert committed.returncode == 0 and "adopted" in committed.stdout + committed.stderr, \
        committed.stdout + committed.stderr
