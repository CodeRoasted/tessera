"""The identity judge's locator set (the paths no exact move may land on, every live row locator of the
ledger) is built once per ledger and declaration in a judgement, never once per cited entry, and a `timelines`
record names it by a digest of fixed length, so a warm `check --tree default` does locator work in proportion to
the ledger and not to the ledger times the cited entries. The answers are unchanged: a relocation's former
declaration still reads its own locators."""

from __future__ import annotations

import json
from pathlib import Path

from support.world import SRC, index_root, local_repo_with, path_first, write_lf, write_sitecustomize

REGISTRIES = """\
schema = 15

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

COUNT_SHIM = '''import os

from tessr.config import config

_log = os.environ["TESSR_TEST_REPO_PATHS"]
_repo_path = config.Registry.repo_path
_calls = [0]


def _counted(self, locator):
    _calls[0] += 1
    return _repo_path(self, locator)


def _flush():
    with open(_log, "w", encoding="utf-8") as out:
        out.write(str(_calls[0]))


config.Registry.repo_path = _counted

from tessr.citations import check

_run = check.run


def _run_counted(*args, **kwargs):
    _calls[0] = 0
    try:
        return _run(*args, **kwargs)
    finally:
        _flush()


check.run = _run_counted
'''

SIZES = (5, 50)


def note(number: int, count: int, body: str = "Body") -> str:
    """Note `number` cites the next note's body by a section address."""
    cited = number % count + 1
    return (f"# NOTE-{number}\n\n## {body}\n\nThe body of note {number}.\n\n## Refs\n\n"
            f"See NOTE-{cited}.body for the next one.\n")


def notes_repo(world, count: int) -> Path:
    """`count` notes, each cited by a section address, committed and adopted, then a second commit putting note
    2's cited section under a heading, so one citation is stale and every cited entry has a timeline."""
    files = {f"docs/notes/NOTE-{number}.md": note(number, count) for number in range(1, count + 1)}
    repo = local_repo_with(world, files, registries=REGISTRIES, name=f"locators-{count}")
    write_lf(repo / "docs/notes/NOTE-2.md", note(2, count, "Main\n\n### Body"))
    world.commit_all(repo, "put a cited section under a heading")
    return repo


def warm_check(world, repo: Path, shim: Path, log: Path) -> tuple[int, str, int]:
    """A `check --tree default` by an engine whose index the previous one warmed: its exit code, its JSON answer,
    and the `Registry.repo_path` calls the request made."""
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_REPO_PATHS": str(log)}
    world.tessr(repo, "system", "engine", "stop")
    world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    log.unlink(missing_ok=True)
    result = world.tessr(repo, "check", "--tree", "default", "--json", env=env)
    world.tessr(repo, "system", "engine", "stop")
    assert log.exists(), f"{repo.name}: the shim recorded no request, so it did not run in the engine"
    return result.code, result.out, int(log.read_text("utf-8"))


def test_locator_set_once_per_ledger_and_declaration(world, tmp_path):
    shim = tmp_path / "count-shim"
    shim.mkdir()
    write_sitecustomize(shim, COUNT_SHIM)
    calls: dict[int, int] = {}
    widths: dict[int, list[int]] = {}
    for count in SIZES:
        repo = notes_repo(world, count)
        code, out, calls[count] = warm_check(world, repo, shim, tmp_path / f"repo-paths-{count}.log")
        stale = [(error["code"], error["location"].split(":")[0]) for error in json.loads(out)["errors"]]
        assert code == 1 and stale == [("E-CITE-STALE", "docs/notes/NOTE-1.md")], \
            f"{count} notes: expected exit 1 and one stale citation in NOTE-1, found exit {code}, {stale}\n{out}"
        records = sorted((index_root(repo) / "timelines").glob("*.json"))
        assert len(records) == count, f"{count} notes: expected {count} timelines records, found {len(records)}"
        widths[count] = sorted({len(json.dumps(json.loads(path.read_text("utf-8"))["key"]["locators"]))
                                for path in records})
    small, large = calls[SIZES[0]], calls[SIZES[1]]
    scale = SIZES[1] // SIZES[0]
    problems = [f"{count} notes: a timelines key names its locator set by a 64-hex digest (66 bytes as JSON), found "
                f"widths {found}" for count, found in widths.items() if found != [66]]
    if large > scale * small:
        problems.append(f"Registry.repo_path calls of a warm check --tree default: {small} at {SIZES[0]} cited notes, "
                        f"{large} at {SIZES[1]}; locator work linear in the ledger allows at most {scale * small} at "
                        f"{SIZES[1]} ({scale} x {small}), a set rebuilt per cited entry grows with the square")
    assert problems == [], "\n".join(problems)
