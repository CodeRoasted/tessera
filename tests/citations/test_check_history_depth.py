"""ADR-3.2, row D: a full check of an unchanged tree, repeated on a warm Derived index, reads no history in proportion
to the default branch's depth. Each `git log` and `git rev-list` the repeated `check --tree default` runs is logged
with the number of lines it printed, on one repository at two depths: every such read prints as many lines at the
greater depth as at the smaller, and names a commit it stops at (`^<id>`, `<id>..<id>`) or no walk at all."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import SRC, local_repo_with, path_first, write_lf, write_sitecustomize

NOTES_REGISTRIES = """\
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
"""

GIT_SHIM = '''import json
import os

from tessr.foundation import gitio
from tessr.foundation.lock import exclusive
from tessr.foundation.runtime import BINARY

_log = os.environ["TESSR_TEST_GIT_LOG"]
_run = gitio.Git.run


def _logged(self, *args, input_bytes=None):
    """Every git process `Git.run` starts, logged with the number of lines it printed, one whole line under the
    file's lock."""
    result = _run(self, *args, input_bytes=input_bytes)
    line = json.dumps({"args": list(args), "lines": len(result.stdout.splitlines())}) + "\\n"
    fd = os.open(_log, os.O_WRONLY | os.O_APPEND | os.O_CREAT | BINARY)
    try:
        with exclusive(fd):
            os.write(fd, line.encode("utf-8"))
    finally:
        os.close(fd)
    return result


gitio.Git.run = _logged
'''

DEPTHS = (3, 40)
HISTORY = ("log", "rev-list")


def deep_repo(world, depth: int) -> Path:
    """Two notes citing each other's body, adopted on `main`, then `depth` commits that each change a file no
    Registry stores: the default branch's first-parent history grows by `depth` and nothing a check judges changes."""
    repo = local_repo_with(world, {
        "docs/notes/NOTE-1.md": "# NOTE-1\n\n## Body\n\nOne.\n\n## Refs\n\nSee NOTE-2.body.\n",
        "docs/notes/NOTE-2.md": "# NOTE-2\n\n## Body\n\nTwo.\n\n## Refs\n\nSee NOTE-1.body.\n"},
        registries=NOTES_REGISTRIES, name=f"deep-{depth}", adopt=("docs/notes",))
    for number in range(1, depth + 1):
        write_lf(repo / "build.txt", f"build {number}\n")
        world.commit_all(repo, f"build {number}")
    return repo


def history_reads(world, repo: Path, shim: Path, log: Path) -> list[dict]:
    """The `git log` and `git rev-list` processes of the second of two `check --tree default --json` one engine
    answers, each with its arguments (the subcommand first) and the lines it printed; both checks pass and answer
    alike."""
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_GIT_LOG": str(log)}
    world.tessr(repo, "system", "engine", "stop")
    first = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    log.unlink(missing_ok=True)
    again = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    assert first.code == 0 and again.code == 0, \
        f"{repo.name}: exit {first.code} then {again.code}\n{first.out}{first.err}\n{again.out}{again.err}"
    assert again.out == first.out, f"{repo.name}: the repeated answer differs:\n{first.out}\n{again.out}"
    calls = [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.exists() else []
    assert calls, f"{repo.name}: the shim logged no git process, so it did not run in the engine"
    for call in calls:
        call["args"] = [word for word in call["args"] if word != "--no-replace-objects"]
    return [call for call in calls if call["args"] and call["args"][0] in HISTORY]


def bounded(args: list[str]) -> bool:
    """Whether a history read names where its walk stops: a negative commit (`^<id>`) or a range (`<a>..<b>`)."""
    return any(word.startswith("^") or (".." in word and not word.startswith("-")) for word in args[1:])


def test_a_repeated_full_check_reads_no_history_in_proportion_to_the_depth(world, tmp_path):
    shim = tmp_path / "git-shim"
    shim.mkdir()
    write_sitecustomize(shim, GIT_SHIM)
    log = tmp_path / "git.log"
    reads = {depth: history_reads(world, deep_repo(world, depth), shim, log) for depth in DEPTHS}
    shown = "\n".join(f"  depth {depth}: " + ("; ".join(f"git {' '.join(call['args'])} -> {call['lines']} lines"
                                                         for call in calls) or "none")
                      for depth, calls in reads.items())
    printed = {depth: sorted(call["lines"] for call in calls) for depth, calls in reads.items()}
    assert printed[DEPTHS[0]] == printed[DEPTHS[1]], \
        f"a repeated check --tree default prints more history at depth {DEPTHS[1]} than at depth {DEPTHS[0]}: " \
        f"lines per read {printed}\n{shown}"
    unbounded = [call for calls in reads.values() for call in calls if not bounded(call["args"])]
    assert unbounded == [], \
        "a repeated check --tree default runs a history read that names no commit to stop at, so its walk is the " \
        "history's depth:\n" + "\n".join(f"  git {' '.join(call['args'])} -> {call['lines']} lines"
                                         for call in unbounded) + f"\nevery history read:\n{shown}"
