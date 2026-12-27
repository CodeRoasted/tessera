"""Grant days read from git (UGD-17's `granted` record): a commit's committer day, and the days a reset derives for
the rows no parent dates (a number released as unknown).

A derived row's day is the UTC committer day of the earliest commit of the default branch's first-parent chain
whose tree holds its locator, or of the chain's tip when none does (a row whose locator never landed, or a released
number with no locator). The walk is one `git log --first-parent --diff-merges=first-parent --root --reverse --raw
--no-renames --no-abbrev -r -z` over the registry's storage path, as the move walk reads it: a path is held
from the first step that adds it, and a file registry's row from the first version of its file holding the row's
key. Every day is a function of the commits, never of the clock."""

from __future__ import annotations

from datetime import datetime, timezone

from ..config.config import Registry
from ..documents.rows import read_rows
from ..foundation import leftout
from ..foundation.gitio import Git
from .ledger import Row, committed_at, utc_day

_ZERO = frozenset({"0" * 40, "0" * 64})


def committer_instant(git: Git, commit: str) -> str:
    """`commit`'s committer date in UTC, to the second, `YYYY-MM-DDTHH:MM:SSZ` (ADR-30.2.1): the commit's own claim,
    whatever offset it was written with, read from the object alone, so no clock and no time zone of the reader's
    enters it."""
    seconds = committed_at(git.check("show", "-s", "--format=%ct", commit).text.strip())
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def committer_day(git: Git, commit: str) -> str:
    return utc_day(committed_at(git.check("show", "-s", "--format=%ct", commit).text.strip()))


def next_commit_day(git: Git) -> str:
    """The UTC calendar day the next commit's committer date will be, as git stamps it (`GIT_COMMITTER_DATE` when
    set): the grant day an absent ledger's projection reads when the default branch has no commit yet, the commit being
    made the first one (ADR-8.2)."""
    ident = git.check("var", "GIT_COMMITTER_IDENT").text.strip()
    return utc_day(committed_at(ident.rsplit(" ", 2)[1]))


def _versions(git: Git, tip: str, path: str) -> list[tuple[int, str, dict[str, str]]]:
    """Each first-parent step of `tip`'s history touching `path`, oldest first: (committer timestamp, every regular
    file the step adds or changes, with its new blob)."""
    out = git.check("log", "--first-parent", "--diff-merges=first-parent", "--root",
                    "--reverse", "--raw", "--no-renames", "--no-abbrev", "-r", "-z", "--format=%x01%ct %H", tip,
                    "--", path).stdout
    steps: list[tuple[int, dict[str, str]]] = []
    tokens = out.split(b"\0")
    index = 0
    while index < len(tokens):
        token = tokens[index].lstrip(b"\n")
        index += 1
        if token.startswith(b"\x01"):
            when, commit = token[1:].decode("ascii").split()
            steps.append((committed_at(when), commit, {}))
        elif token.startswith(b":") and steps:
            fields = token[1:].decode("ascii").split()
            name = tokens[index].decode("utf-8", "surrogateescape")
            index += 1
            new_mode, new_blob = fields[1], fields[3]
            if new_mode.startswith("100") and new_blob not in _ZERO:
                steps[-1][2][name] = new_blob
    return steps


def stamped_days(git: Git, registry: Registry, tip: str, rows: list[Row] | tuple[Row, ...]) -> dict[int, str]:
    """Each row's grant day derived from `tip`'s first-parent history: the UTC committer day of the earliest
    first-parent commit holding its locator, else `tip`'s (ADR-2.2), for a row a reset finds no parent dating."""
    wanted = {row.locator for row in rows if row.locator}
    first: dict[str, int] = {}
    steps = _versions(git, tip, registry.path)
    if registry.is_file:
        blobs = sorted({blob for _, _, changed in steps for name, blob in changed.items() if name == registry.path})
        data = git.read_paths(blobs) if blobs else {}
        for timestamp, commit, changed in steps:
            blob = changed.get(registry.path)
            if blob is None or data.get(blob) is None:
                continue
            with leftout.older(commit), leftout.reading(registry.path, data[blob]):
                table = read_rows(data[blob], registry.rows, registry.prefix, list(registry.peers), registry.slugs,
                                  registry.former)
                for row in [*table.rows, *table.duplicates]:
                    if row.locator in wanted:
                        first.setdefault(row.locator, timestamp)
    else:
        for timestamp, _, changed in steps:
            for name in changed:
                if registry.contains(name):
                    locator = registry.locator(name)
                    if locator in wanted:
                        first.setdefault(locator, timestamp)
    fallback = committer_day(git, tip)
    return {row.number: utc_day(first[row.locator]) if row.locator in first else fallback for row in rows}
