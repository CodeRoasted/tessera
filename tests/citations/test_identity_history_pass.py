"""AC-196: every cited entry's timeline, a document's and a heading row's, is derived from one `git log
--first-parent` of its registry's storage path at the judged tip, recorded per storage path and tip; a new tip whose
recorded tip is on its first-parent chain reads only the range between the two, any other tip the whole log. The
answers are those of one log per entry, which the shim below reproduces as the oracle."""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path

from support.world import SRC, local_repo_with, path_first, remove_tree, write_lf, write_sitecustomize

REGISTRIES = """\
schema = 14

[project]
name = "notes"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""

STORAGE_PATHS = ("docs/notes", "docs/jobs.md")

GIT_SHIM = '''import json
import os

from tessr.foundation.lock import exclusive
from tessr.foundation.runtime import BINARY

from tessr.citations import identity
from tessr.foundation import gitio

_log = os.environ["TESSR_TEST_GIT_LOG"]
_timelines = os.environ["TESSR_TEST_TIMELINES"]
_run = gitio.Git.run


def _append(path, text):
    """One whole line appended, under the file's lock: O_APPEND alone interleaves writers on Windows."""
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY)
    try:
        with exclusive(fd):
            os.write(fd, text.encode("utf-8"))
    finally:
        os.close(fd)


def _logged(self, *args, input_bytes=None):
    _append(_log, json.dumps(list(args)) + "\\n")
    return _run(self, *args, input_bytes=input_bytes)


def _entry_log(git, tip, path):
    """One storage path's first-parent log at `tip`, read for one entry: the per-entry reading AC-196 replaces."""
    data = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root", "--raw", "--no-renames",
                     "--no-abbrev", "-r", "-z", "--format=%x01%H", tip, "--", path).stdout
    out = []
    tokens = data.split(b"\\0")
    index = 0
    while index < len(tokens):
        token = tokens[index].lstrip(b"\\n")
        index += 1
        if token.startswith(b"\\x01"):
            out.append((token[1:].decode("ascii").split()[0], {}))
        elif token.startswith(b":"):
            old_mode, new_mode, old_blob, new_blob, status = token[1:].decode("ascii").split()[:5]
            name = tokens[index].decode("utf-8", "surrogateescape")
            index += 1
            out[-1][1][name] = (status, old_mode, new_mode, old_blob, new_blob)
    return out


def _oracle_changes(self, tip, registry, path, blob, locators):
    changes = []
    current = (path, blob)
    for commit, records in _entry_log(self.git, tip, registry.path):
        before = identity.back_step(records, current[0], locators.paths, registry.is_candidate, self.forms)
        if before is False:
            continue
        changes.append(identity.Change(commit, before, current))
        if before is None:
            break
        current = before
    return changes


def _oracle_row_changes(self, tip, registry, document, content, row_key):
    file_blob, key = identity.split_row_id(document)
    changes = []
    current = identity.row_id(file_blob, key)
    number = registry.id_number(key)
    for commit, records in _entry_log(self.git, tip, registry.path):
        record = records.get(registry.path)
        if record is None:
            continue
        status, old_mode, _, old_blob, _ = record
        older = row_key(old_blob, registry, key, number) if status in ("M", "T") and old_mode in identity._REGULAR else None
        previous = identity.row_id(old_blob, older) if older is not None else None
        before_bytes = content(previous, registry) if previous is not None else None
        if before_bytes is not None and before_bytes == content(current, registry):
            current = previous
            continue
        before = (registry.path, previous) if before_bytes is not None else None
        changes.append(identity.Change(commit, before, (registry.path, current)))
        if before is None:
            break
        current = previous
    return changes


def _dumped(kind, method):
    def wrapper(self, tip, registry, *args):
        found = method(self, tip, registry, *args)
        subject = [args[0], args[1], sorted(args[2].paths)] if kind == "changes" else [args[0]]
        _append(_timelines, json.dumps([kind, tip, registry.path, subject, [[change.commit, change.before, change.after] for change in found]]) + "\\n")
        return found
    return wrapper


gitio.Git.run = _logged
oracle = os.environ.get("TESSR_TEST_LOG_PER_ENTRY") == "1"
identity.History.changes = _dumped("changes", _oracle_changes if oracle else identity.History.changes)
identity.History.row_changes = _dumped("row_changes", _oracle_row_changes if oracle else identity.History.row_changes)
'''

SIZES = (5, 50)


def note(number: int, count: int, body: str = "Body") -> str:
    """Note `number` cites the next note's body and the job of its own number's steps, both by a section address."""
    cited = number % count + 1
    return (f"# NOTE-{number}\n\n## {body}\n\nThe body of note {number}.\n\n## Refs\n\n"
            f"See NOTE-{cited}.body for the next one, and JOB-{number}.steps for its job.\n")


def jobs(count: int, renamed: int | None = None, edited: str = "") -> str:
    rows = []
    for number in range(1, count + 1):
        steps = "Plan" if number == renamed else "Steps"
        rows.append(f"## JOB-{number} — Job {number}\n\nJob {number}.{edited if number == 1 else ''}\n\n"
                    f"### {steps}\n\nThe steps of job {number}.\n")
    return "# Jobs\n\n" + "\n".join(rows)


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        write_lf(repo / rel, text)


def history_repo(world, count: int) -> Path:
    """`count` notes and job rows committed and adopted, then a second commit renaming note 2's cited section in
    place and job 2's, so two citations are stale and every timeline holds more than its first step."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, count) for number in range(1, count + 1)}
    files["docs/jobs.md"] = jobs(count)
    repo = local_repo_with(world, files, registries=REGISTRIES, name=f"history-{count}")
    write(repo, {"docs/notes/NOTE-2.md": note(2, count, "Main"), "docs/jobs.md": jobs(count, renamed=2)})
    world.commit_all(repo, "rename two cited sections in place")
    return repo


def counted(world, repo: Path, shim: Path, scratch: Path, oracle: bool, cold: bool) -> tuple[int, list[list[str]], str, list[str]]:
    """One `check --tree default` by a fresh engine (the index deleted first when `cold`): its exit code, every git
    invocation, its JSON answer, and every timeline it derived, sorted."""
    log, timelines = scratch / "git.log", scratch / "timelines.log"
    world.tessr(repo, "system", "engine", "stop")
    if cold:
        shutil.rmtree(repo / ".git/tessera/index", ignore_errors=True)
    log.unlink(missing_ok=True)
    timelines.unlink(missing_ok=True)
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log), "TESSR_TEST_TIMELINES": str(timelines),
           "TESSR_TEST_LOG_PER_ENTRY": "1" if oracle else "0"}
    result = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    calls = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    derived = sorted(timelines.read_text("utf-8").splitlines()) if timelines.exists() else []
    return result.code, calls, result.out, derived


def _without_options(call: list[str]) -> list[str]:
    return [arg for arg in call if arg != "--no-replace-objects"]


def storage_logs(calls: list[list[str]]) -> dict[str, list[str]]:
    """Per storage path, the revision argument of every timeline log of it (a first-parent log read newest first;
    the move walk's reads the same path oldest first, `--reverse`, and is UG-9.2's)."""
    out: dict[str, list[str]] = {path: [] for path in STORAGE_PATHS}
    for call in map(_without_options, calls):
        if call[:1] != ["log"] or "--reverse" in call or "--" not in call:
            continue
        separator = call.index("--")
        for path in call[separator + 1:]:
            if path in out:
                out[path].append(call[separator - 1])
    return out


def judged(world, repo: Path, shim: Path, scratch: Path, cold: bool, where: str) -> tuple[list[list[str]], str]:
    """The check's git invocations; its answer and every timeline it derived are asserted to be the oracle's, one
    log per entry, run on a copy of the repository with its index deleted so the repository's own index is kept."""
    code, calls, out, derived = counted(world, repo, shim, scratch, False, cold)
    assert derived, f"{where}: the shim recorded no timeline, so it did not run in the engine"
    stale = [error["code"] for error in json.loads(out)["errors"]]
    assert code == 1 and stale == ["E-CITE-STALE", "E-CITE-STALE"], f"{where}: exit {code}, errors {stale}\n{out}"
    oracle = scratch / "oracle"
    remove_tree(oracle)
    shutil.copytree(repo, oracle, symlinks=True)
    one_code, _, one_out, one_derived = counted(world, oracle, shim, scratch, True, True)
    world.tessr(oracle, "system", "engine", "stop")
    assert (one_code, one_out) == (code, out), \
        f"{where}: one history pass answered exit {code}\n{out}\none log per entry answered exit {one_code}\n{one_out}"
    differing = sorted(set(derived) ^ set(one_derived))
    assert differing == [], f"{where}: timelines of one history pass and of one log per entry differ:\n" + "\n".join(
        ("pass:   " if line in derived else "oracle: ") + line for line in differing)
    return calls, out


def head(world, repo: Path) -> str:
    return world.git(repo, "rev-parse", "HEAD")


def test_ac196_one_history_pass_per_storage_path_and_tip(world, tmp_path):
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    processes: dict[tuple[int, str], Counter] = {}
    for count in SIZES:
        scratch = tmp_path / f"scratch-{count}"
        scratch.mkdir()
        repo = history_repo(world, count)

        tip = head(world, repo)
        where = f"{count} entries per registry, index deleted, tip {tip[:12]}"
        calls, _ = judged(world, repo, shim, scratch, True, where)
        assert storage_logs(calls) == {path: [tip] for path in STORAGE_PATHS}, \
            f"{where}: expected one full log per storage path at the tip, found {storage_logs(calls)}"
        processes[(count, "cold")] = Counter(call[0] for call in map(_without_options, calls))

        old = tip
        write(repo, {"docs/notes/NOTE-3.md": note(3, count).replace("note 3.", "note 3, edited."),
                     "docs/jobs.md": jobs(count, renamed=2, edited=" Edited.")})
        world.commit_all(repo, "one more commit on the first-parent chain")
        tip = head(world, repo)
        where = f"{count} entries per registry, one commit after {old[:12]}, tip {tip[:12]}"
        calls, _ = judged(world, repo, shim, scratch, False, where)
        assert storage_logs(calls) == {path: [f"{old}..{tip}"] for path in STORAGE_PATHS}, \
            f"{where}: expected the one commit's range per storage path, found {storage_logs(calls)}"
        processes[(count, "range")] = Counter(call[0] for call in map(_without_options, calls))

        world.git(repo, "reset", "-q", "--hard", old)
        write(repo, {"docs/notes/NOTE-4.md": note(4, count).replace("note 4.", "note 4, rewritten.")})
        world.commit_all(repo, "a tip off the recorded tip's first-parent chain")
        rewritten = head(world, repo)
        where = f"{count} entries per registry, a rewrite of {tip[:12]}, tip {rewritten[:12]}"
        calls, _ = judged(world, repo, shim, scratch, False, where)
        assert storage_logs(calls) == {path: [rewritten] for path in STORAGE_PATHS}, \
            f"{where}: expected one full log per storage path after the rewrite, found {storage_logs(calls)}"
        processes[(count, "rewrite")] = Counter(call[0] for call in map(_without_options, calls))

    growing = [(case, subcommand, processes[(SIZES[0], case)][subcommand], processes[(SIZES[1], case)][subcommand])
               for case in ("cold", "range", "rewrite") for subcommand in ("log", "rev-list")
               if processes[(SIZES[0], case)][subcommand] != processes[(SIZES[1], case)][subcommand]]
    assert growing == [], "\n".join(
        f"{case}: {small} git {subcommand} processes at {SIZES[0]} entries per registry, {large} at {SIZES[1]}; "
        f"every subcommand at {SIZES[0]}: {dict(processes[(SIZES[0], case)])}; at {SIZES[1]}: "
        f"{dict(processes[(SIZES[1], case)])}" for case, subcommand, small, large in growing)
