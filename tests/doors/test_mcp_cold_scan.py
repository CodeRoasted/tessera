"""The session's cold scan (ADR-3.2): in a fresh clone that never fetched its ledgers, the MCP door's admission starts
the ledger fetch and, beside it, the cold Citation scan of the working tree, and answers without waiting for either. A
`brief` sent once both ended reads no file again: it writes no record. A `brief` sent at once joins them. Either answer,
and every `citations` and `scope` record, is byte for byte the one a clone gives whose scan the `brief` itself started,
its ledgers fetched before the session."""

from __future__ import annotations

import json
import time
from pathlib import Path

from support.brief import REPO_FILES, adopt, text
from support.mcp import Mcp
from support.world import WAIT_SECONDS, removed
from tessr.foundation import runtime
from tessr.registries.index import INDEX_DIR

NOTES = 60
RECORDS = ("citations", "scope")
SUBJECT = "LEX-3"


def notes() -> dict[str, str]:
    """`NOTES` notes, each citing by Address and by name."""
    return {f"notes/note-{number:02}.md": f"# Note {number}\n\nNote {number} follows DEC-1; the Ledger keeps it.\n"
            for number in range(NOTES)}


def remote(world) -> Path:
    """The brief fixture and `notes` on a remote's main branch, the MCP door declared, its ledgers adopted and pushed
    by a first clone whose engine is then stopped."""
    registries = text(".tessera/registries.toml").rstrip("\n") + '\n\n[mcp]\nclients = ["claude-code"]\n'
    bare = world.seeded_remote(registries, {**{rel: text(rel) for rel in REPO_FILES}, **notes()})
    first = world.clone(bare, "first")
    adopt(world, first, rows=False)
    assert world.remote_refs(bare) != {}, "the remote holds no ledger"
    assert world.tessr(first, "system", "engine", "stop").code == 0
    return bare


def records(clone: Path) -> dict[str, tuple[int, bytes]]:
    """Every `citations` and `scope` record of the clone's index, by kind and file name: its inode and its bytes (a read
    touches a record's time, never its inode), each read as the engine reads one (`runtime.read_bytes`): on Windows a
    record the engine is writing again refuses its reader for that moment, `PermissionError` (hosted windows-2025,
    2026-12-18)."""
    out = {}
    for kind in RECORDS:
        for path in sorted((clone / ".git/tessera" / INDEX_DIR).glob(f"*/{kind}/*.json")):
            out[f"{kind}/{path.name}"] = (path.stat().st_ino, runtime.read_bytes(path))
    return out


def contents(found: dict[str, tuple[int, bytes]]) -> dict[str, bytes]:
    return {name: data for name, (_, data) in found.items()}


def briefed(door: Mcp) -> str:
    return json.dumps(door.data("brief", {"address": SUBJECT}), sort_keys=True)


def test_ac589_the_admission_starts_the_cold_scan_beside_the_fetch_and_every_brief_reads_the_same_bytes(world):
    bare = remote(world)

    # The reference: a clone whose ledgers were fetched before its session, its index removed, scanned by the brief.
    fetched = world.clone(bare, "fetched-first")
    assert world.tessr(fetched, "setup", "converge").code == 0
    assert world.tessr(fetched, "system", "engine", "stop").code == 0
    removed(fetched / ".git/tessera" / INDEX_DIR)
    door = Mcp(world, fetched)
    expected = briefed(door)
    door.close()
    reference = contents(records(fetched))
    assert sum(name.startswith("citations/") for name in reference) >= NOTES, sorted(reference)[:5]

    # A fresh clone: admitted, nothing asked; its records arrive on their own.
    started = world.clone(bare, "started")
    door = Mcp(world, started)
    deadline = time.monotonic() + WAIT_SECONDS
    while contents(records(started)) != reference:
        assert time.monotonic() < deadline, (
            f"{WAIT_SECONDS:.0f} s after the admission, the session's cold scan wrote {len(records(started))} of the "
            f"{len(reference)} records the brief's own scan writes")
        time.sleep(0.05)
    before = records(started)
    assert briefed(door) == expected, "the brief after the session's scan differs from the brief's own scan"
    door.close()
    after = records(started)
    rewritten = sorted(name for name in before if after.get(name, (None,))[0] != before[name][0])
    assert after == before, (f"the brief after the session's scan wrote records again: {rewritten[:10]}, new "
                             f"{sorted(set(after) - set(before))[:10]}")

    # A fresh clone asked at once: the brief joins the scan and the fetch in flight.
    joined = world.clone(bare, "joined")
    door = Mcp(world, joined)
    assert briefed(door) == expected, "the brief sent at the admission differs from the brief's own scan"
    door.close()
    assert contents(records(joined)) == reference, "the records of a brief that joined the session's scan differ"
