"""AC-233: the check after an edit, `Service.check` as `tessr system lsp` asks it (`--tree worktree`, its findings restricted
to the open buffers and the changed paths, one editor buffer, ranges in UTF-16), asks git once per judged tree rather
than once per registry, folds each path once per tree,
and writes no object where git commits the bytes read as they are.

In process, on a clone with three registries (two directories, one file): every git process the check spawns is
recorded by an audit hook (its arguments and nothing else), the questions of every `Git.objects` call and every
`fold_key` call are recorded by wrappers, and the repository's object store is counted by `git count-objects -v`.
Nothing here reads a clock or asserts a duration: the medians are a measurement document's."""

from __future__ import annotations

import os
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.reads import windows_arguments
from tessr.config import template
from tessr.engine.service import Service
from tessr.foundation.gitio import SCRATCH_PREFIX, Git

REGISTRIES = """\
schema = 15

[project]
name = "edit"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.rec]
prefix = "REC"
title = "Records"
counter_start = 1

[registries.rec.storage]
kind = "directory"
path = "docs/rec"

[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""

DECISIONS = 8
FILES = {
    **{f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\n## Context {{#ctx}}\n\nText {n}.\n"
       for n in range(1, DECISIONS + 1)},
    "docs/rec/REC-1.md": "# REC-1 — Record\n\nCites DEC-1.ctx.\n",
    "docs/rulings.md": "# Rulings\n\n## RUL-9 — First ruling\n\nCites DEC-2.ctx.\n",
    "README.md": "# Readme\n\nSee DEC-1.ctx, REC-1 and RUL-9.\n",
    ".gitattributes": "* text=auto eol=lf\n",
}
EDITED = "docs/rec/REC-1.md"
BUFFER = "# REC-1 — Record\n\nCites DEC-1.ctx and DEC-3.ctx.\n"


class _Spawns:
    """The process's one audit hook (an audit hook cannot be removed): it records only while `argv` is a list."""

    def __init__(self) -> None:
        self.argv: list[tuple[str, ...]] | None = None

    def hook(self, event: str, args: tuple) -> None:
        if event == "subprocess.Popen" and self.argv is not None:
            argv = windows_arguments(args[1]) if isinstance(args[1], str) else args[1]  # Windows audits one string
            self.argv.append(tuple(os.fsdecode(arg) for arg in argv))


_SPAWNS = _Spawns()
sys.addaudithook(_SPAWNS.hook)


@contextmanager
def recorded() -> Iterator[dict[str, list]]:
    """While open: `git`, each git process's arguments after `-C <worktree>` and its global options; `objects`, the
    questions of each `Git.objects` call, by which every object is read; `folded`, each path `fold_key` folded."""
    found: dict[str, list] = {"git": [], "objects": [], "folded": []}
    objects, fold_key, within = Git.objects, template.fold_key, []

    def reading(self: Git, questions: list[str]):
        if within:  # outside a request, the call that serves one asks again inside it
            return objects(self, questions)
        found["objects"].append(list(questions))
        within.append(True)
        try:
            return objects(self, questions)
        finally:
            within.pop()

    def folding(path: str) -> str:
        found["folded"].append(path)
        return fold_key(path)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Git, "objects", reading)
        patch.setattr(template, "fold_key", folding)
        _SPAWNS.argv = []
        try:
            yield found
        finally:
            spawned, _SPAWNS.argv = _SPAWNS.argv, None
    for argv in spawned:
        if Path(argv[0]).stem.lower() == "git":
            rest = list(argv[3:] if argv[1:2] == ("-C",) else argv[1:])
            while rest and rest[0] in ("--no-replace-objects", "-c"):
                rest = rest[2:] if rest[0] == "-c" else rest[1:]
            found["git"].append(tuple(rest))


@pytest.fixture
def clone(world) -> Path:
    remote = world.seeded_remote(REGISTRIES, FILES)
    writer = world.clone(remote, "writer")
    adopted = world.tessr(writer, "adopt", "docs/dec", "docs/rec", "docs/rulings.md")
    assert adopted.code == 0, f"adopt refused the fixture: {adopted.out}{adopted.err}"
    reader = world.clone(remote, "reader")
    assert world.tessr(reader, "setup", "converge").code == 0
    assert world.tessr(reader, "system", "engine", "stop").code == 0
    return reader


def stored(world, clone: Path) -> tuple[int, int]:
    fields = dict(line.split(": ", 1) for line in world.git(clone, "count-objects", "-v").splitlines())
    return int(fields["count"]), int(fields["in-pack"])


@pytest.fixture
def own_tmp(monkeypatch, tmp_path) -> Path:
    """This process's temporary directory, the test's own: no other test's request writes there, so `scratch` sees what
    this test's checks leave and nothing else."""
    folder = tmp_path / "tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


def scratch() -> set[str]:
    """Every entry the object reads leave under their prefix in the temporary directory: a scratch object directory,
    and a reader's standard error file (ADR-29.2.1), which lives only while its read does."""
    return {item.name for item in Path(tempfile.gettempdir()).iterdir() if item.name.startswith(SCRATCH_PREFIX)}


def checked(service: Service, text: str) -> dict:
    outcome = service.check("worktree", True, None, {EDITED: text}, "utf-16")
    assert isinstance(outcome.get("errors"), list), f"the check answered no list of errors: {sorted(outcome)}"
    return outcome


def test_ac233_a_check_after_an_edit_lists_each_tree_once_and_reads_the_ledger_heads_once(clone):
    service = Service(clone)
    checked(service, BUFFER)
    with recorded() as found:
        outcome = checked(service, BUFFER + "\nAn edit.\n")
    listings = Counter(argv for argv in found["git"]
                       if argv[:2] in (("ls-tree", "-r"), ("ls-files", "-s"), ("ls-files", "-z"))
                       and "--" in argv and len(argv) > argv.index("--") + 1)
    by_tree = Counter(argv[:argv.index("--")] for argv in listings.elements())
    repeated = {tree: count for tree, count in by_tree.items() if count > 1}
    assert not repeated, (f"a judged tree was listed more than once in one check (each listing names its tree before "
                          f"`--`): {repeated}; every listing: {sorted(listings.elements())}; the check's findings: "
                          f"{[error['code'] for error in outcome['errors']]}")
    for argv in listings:
        assert {"docs/dec", "docs/rec", "docs/rulings.md"} <= {spec.removeprefix(":(literal)")
                                                              for spec in argv[argv.index("--") + 1:]}, (
            f"a listing of a judged tree did not name every registry's storage at once: {argv}")
    heads = [specs for specs in found["objects"] if any(spec.endswith(":counter") for spec in specs)]
    assert len(heads) == 1, f"the ledger heads were read by {len(heads)} batches, not one: {heads}"
    assert sum(spec.endswith(":counter") for spec in heads[0]) == 3, (
        f"the one batch of ledger heads did not read the three registries' heads: {heads[0]}")


def test_ac233_the_portability_check_folds_each_path_once_per_tree(clone):
    service = Service(clone)
    with recorded() as found:
        service.check("HEAD", False, None)
    counts = Counter(path for path in found["folded"] if path.startswith(("docs/dec/", "docs/rec/")))
    assert set(counts) == {f"docs/dec/DEC-{n}.md" for n in range(1, DECISIONS + 1)} | {"docs/rec/REC-1.md"}, (
        f"the paths folded are not the directory registries' files: {sorted(counts)}")
    folded_twice = {path: count for path, count in counts.items() if count > 1}
    assert not folded_twice, f"a check of one tree folded these paths more than once: {folded_twice}"


def test_ac233_a_buffer_git_commits_as_it_is_writes_no_object_in_the_repository(world, clone, own_tmp):
    service = Service(clone)
    checked(service, BUFFER)
    before, scratch_before = stored(world, clone), scratch()
    checked(service, BUFFER + "\nAn LF edit.\n")
    assert stored(world, clone) == before, "the repository's object store changed during a check"
    assert scratch() == scratch_before == set(), \
        f"a check of a buffer git commits as it is left or created a scratch entry: {scratch()}"


def test_ac233_a_buffer_git_converts_is_read_from_a_scratch_store_the_repository_never_gains(world, clone, own_tmp):
    service = Service(clone)
    checked(service, BUFFER)
    before, scratch_before = stored(world, clone), scratch()
    crlf = (BUFFER + "\nA CRLF edit.\n").replace("\n", "\r\n")
    with recorded() as found:
        converted = checked(service, crlf)
    writes = [argv for argv in found["git"] if argv[:1] == ("hash-object",) and "-w" in argv]
    assert writes, ("a buffer git converts (CRLF under `eol=lf`) and the store does not hold was not computed by git "
                    f"in a scratch store: {found['git']}")
    assert stored(world, clone) == before, "the repository's object store changed during a check"
    assert scratch() == scratch_before == set(), f"a scratch entry remains after the check: {scratch()}"
    lf = checked(Service(clone), BUFFER + "\nA CRLF edit.\n")
    assert converted["errors"] == lf["errors"], (
        f"a CRLF buffer under `eol=lf` was not judged as the LF bytes git commits: {converted['errors']} against "
        f"{lf['errors']}")
