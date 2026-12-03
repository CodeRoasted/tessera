"""A citation-token repository, a stale clone, the located errors of a check, and a `tessr` shim on PATH: the check,
resolution, temporary, MCP and reset tests share them."""

from __future__ import annotations

import os
import re
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from support.identity import DEC_DOC
from support.world import (FIXTURES, FORMS_REGISTRIES, TESSR_SHIM, command_shim, local_repo_with,
                           path_first)


SHAPE = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: (\S+?): .+; expected .+, found .+\.$")


FIXTURE = FIXTURES / "citations"


LEDGER_LINE = re.compile(r"  (\S+) (\S.*)")


@dataclass(frozen=True)
class Stamp:
    """The stamp block a human-readable check ends with (UG-7.1), read by its labels: the coordinate line and the
    configuration line whole, each ledger line's text after its key by key."""
    coordinate: str
    configuration: str | None
    ledgers: dict[str, str]
    fetched: str = ""
    """The clause of the `ledgers:` line (ADR-26.2.8): `fetched by this run`, `stated fetched (--fetched)`, or empty."""


LEDGERS_HEADS = {"ledgers:": "", "ledgers: fetched by this run": "fetched by this run",
                 "ledgers: stated fetched (--fetched)": "stated fetched (--fetched)"}
"""The `ledgers:` line that opens the heads, by the clause it states (ADR-26.2.8)."""


def stamp_block(output: str) -> Stamp:
    """`output`'s stamp block, its shape asserted: one `coordinate: ` line, at most one `configuration: ` line, then
    `ledgers:`, with its clause when it states one (`LEDGERS_HEADS`), and one line per ledger in key order, two spaces,
    `<key> <rest>`, or `ledgers: none read`, ending the output; every line of the block ends in LF and holds no
    trailing whitespace. `configuration` is None when the run stopped before choosing one, `ledgers` empty when no
    ledger was read."""
    assert output.endswith("\n"), f"the stamp's last line ends in LF: {output!r}"
    lines = output.splitlines()
    starts = [index for index, line in enumerate(lines) if line.startswith("coordinate: ")]
    assert len(starts) == 1, f"one coordinate line, found {len(starts)}:\n{output}"
    block = lines[starts[0]:]
    assert all(line == line.rstrip() for line in block), f"a stamp line holds trailing whitespace: {block!r}"
    coordinate, rest = block[0], block[1:]
    configuration = rest.pop(0) if rest and rest[0].startswith("configuration: ") else None
    assert rest, f"no ledgers line after the coordinate and the configuration:\n{output}"
    head, read = rest[0], rest[1:]
    if head == "ledgers: none read":
        assert not read, f"`ledgers: none read` ends the stamp, found after it: {read!r}"
        return Stamp(coordinate, configuration, {})
    assert head in LEDGERS_HEADS and read, \
        f"`ledgers:` then one line per ledger, or `ledgers: none read`, found: {rest!r}"
    matches = [LEDGER_LINE.fullmatch(line) for line in read]
    assert all(matches), f"a ledger line is two spaces, its key, one space and its head: {read!r}"
    keys = [match.group(1) for match in matches]
    assert keys == sorted(set(keys)), f"the ledger lines are in key order, one per key: {keys}"
    return Stamp(coordinate, configuration, {match.group(1): match.group(2) for match in matches}, LEDGERS_HEADS[head])


def located(result) -> list[tuple[str, str]]:
    """The (code, location) of every error a human-readable check printed, in order."""
    out = []
    for line in result.err.splitlines():
        match = SHAPE.match(line)
        if match is not None:
            out.append((match.group(1), match.group(2)))
    return out


TOKENS_REGISTRIES = """\
schema = 14

[project]
name = "tokens"

[registries.dec]
prefix = "DEC"
title = "Architecture decision records"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[citations]
exclude = ["excluded/**"]
"""


def token_repo(world) -> Path:
    files = {rel: (FIXTURE / "repo" / rel).read_text("utf-8")
             for rel in ("docs/dec/DEC-1.md", "docs/dec/DEC-11.md")}
    repo = local_repo_with(world, files, registries=TOKENS_REGISTRIES, name="tokens")
    for rel in ("docs/tokens.md", "tools/cite.py", "excluded/raw.md"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE / "repo" / rel, repo / rel)
    world.commit_all(repo, "citing files")
    return repo


def shim(tmp_path: Path) -> dict[str, str]:
    """`PATH` with a `tessr` command first that runs this checkout's package, as the commit hook calls it."""
    command_shim(tmp_path / "bin", "tessr", TESSR_SHIM)
    return {"PATH": path_first(tmp_path / "bin", os.environ["PATH"])}


NEXT_FETCH = "tessr system fetch"
"""The refresh every `next:` names (ADR-26.2.24.3, AC-288): `tessr system fetch`, which fetches and never grants; never
a bare `tessr sync`, which would grant a draft, nor `tessr sync --plan`, which moves no ref."""


@contextmanager
def offline(world, clone: Path) -> Iterator[None]:
    """`clone`'s `origin` pointed at a path that holds no repository while the block runs, then back: the lazy fetch of
    `check`, `brief` and `resolve` fails at once, and each answers as a run that never tried (ADR-26.2.8), the
    `next:` of a clone that may be stale. The clone's engine is stopped once `origin` is back: a failed lazy fetch
    pauses the next for 60 s in the engine's memory, and a run after the block meets the remote with that pause
    forgotten."""
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", str(world.root / "no-such-remote.git"))
    try:
        yield
    finally:
        world.git(clone, "remote", "set-url", "origin", url)
        stopped = world.tessr(clone, "system", "engine", "stop")
        assert stopped.code == 0, f"tessr system engine stop after the offline block:\n{stopped.out}{stopped.err}"


def stale_clone(world) -> tuple[Path, str]:
    """A remote-mode clone whose `dec` ledger was fetched when DEC-3 was the highest grant, after which another clone
    minted DEC-4; returns the stale clone and the 12-hex head its fetched `dec` ledger still names."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/dec/DEC-3.md": DEC_DOC})
    minter = world.clone(remote, "minter")
    adopted = world.tessr(minter, "adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    stale = world.clone(remote, "stale")
    converged = world.tessr(stale, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    seen = world.git(stale, "rev-parse", "refs/tessera/fetched/origin/dec")
    minted = world.tessr(minter, "mint", "dec", "Granted elsewhere", "--json")
    assert minted.code == 0 and minted.json()["id"] == "DEC-4", minted.out + minted.err
    assert world.remote_refs(remote)["refs/tessera/alloc/dec"] != seen, "the mint did not move the remote ledger"
    return stale, seen[:12]
