"""What builds up to `0.1.0.dev7` left in place of a Ledger that they deleted (ADR-13.2, *What an earlier build left is
read for ever*): a floor for each prefix of a purged Ledger, the witness of a clear. No build writes them any more, so git
alone writes them here, byte for byte as dev7 did, in the repository whose refs count: the remote, or the clone in Local
mode."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from support.world import remove_tree, run_bounded

ALLOC, RESET, FLOOR, CLEARED = "refs/tessera/alloc/", "refs/tessera/reset/", "refs/tessera/floor/", "refs/tessera/cleared"
TAKEN = "refs/tessera/prefix/"
"""The ref of a first number, which no build that deleted a Ledger wrote: a store of theirs holds none for its prefixes."""
MARKS = ".git/tessera/high-water.json"
CONFIG = ".tessera/registries.toml"


def commit(world, store: Path, files: dict[str, str], message: str, parent: str | None = None) -> str:
    """A commit of `files`, the child of `parent`, by git's plumbing alone, by the author and at the date of every commit that
    Tessera writes under `refs/tessera/`."""
    def git(*args: str, given: str = "") -> str:
        return run_bounded(["git", *args], cwd=store, env=env, check=True, input=given.encode(),
                           capture_output=True).stdout.decode().strip()

    env = {**world.env, **{f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in
                           (("NAME", "Tessera"), ("EMAIL", "tessera@invalid"), ("DATE", "@0 +0000"))}}
    blobs = [f"100644 blob {git('hash-object', '-w', '--stdin', given=files[name])}\t{name}\n" for name in sorted(files)]
    return git("commit-tree", git("mktree", given="".join(blobs)), *(("-p", parent) if parent else ()), "-m", message)


def took_prefix(world, store: Path, name: str, prefix: str) -> str:
    """The Ledger `name` of `store` takes `prefix` after the numbers that it gave, as a build that let a prefix change wrote
    it: a line in `prefixes`, and `op`. Its new head."""
    recorded = world.ledger_file(store, name, "prefixes")
    return follow(world, store, name, {"prefixes": f"{recorded}{prefix}\n", "op": f"prefix {prefix}\n"}, f"Record prefix {prefix}")


def follow(world, store: Path, name: str, changed: dict[str, str], message: str) -> str:
    """The Ledger `name` of `store` with one commit more, the files of `changed` written over its own. Its new head."""
    head = world.git(store, "rev-parse", name)
    files = {path: world.ledger_file(store, head, path) for path in world.git(store, "ls-tree", "--name-only", head).split()}
    made = commit(world, store, {**files, **changed}, message, head)
    ref(world, store, name, made)
    return made


def ref(world, store: Path, name: str, value: str | None) -> None:
    """`name` of `store` at `value`, or gone for None."""
    world.git(store, "update-ref", *(("-d", name) if value is None else (name, value)))


def records(world, store: Path) -> dict[str, str]:
    """Every record that an earlier build left in `store`, by its ref."""
    return {name: oid for name, oid in world.remote_refs(store).items() if name.startswith((FLOOR, CLEARED))}


def floor(world, store: Path, prefix: str, counter: int, *purged: tuple[str, str, int, str]) -> str:
    """The floor of `prefix` at `counter`, the child of the one that stands: its `purged` lines, then these, each a key, the
    head deleted, its counter and the commit of the Default branch that the purge read."""
    name = FLOOR + prefix
    stood = world.remote_refs(store).get(name)
    before = world.ledger_file(store, stood, "purged") if stood else ""
    made = commit(world, store, {"prefix": f"{prefix}\n", "counter": f"{counter}\n", "purged": before + "".join(
        "\t".join(map(str, line)) + "\n" for line in purged)}, f"Floor {prefix} at {counter}", stood)
    ref(world, store, name, made)
    return made


def witness(world, store: Path, deleted: dict[str, str], counters: dict[str, int], read: str, start: str | None = None) -> str:
    """The witness of a clear that deleted each ref of `deleted` at its head and recorded `counters`, by prefix."""
    made = commit(world, store, {
        "cleared": "".join(f"{name}\t{head}\n" for name, head in sorted(deleted.items())),
        **({"start": f"{start}\n"} if start else {}),
        **({"counters": "".join(f"{prefix}\t{counter}\t{read}\n" for prefix, counter in sorted(counters.items()))}
           if counters else {})}, "Clear Tessera", world.remote_refs(store).get(CLEARED))
    ref(world, store, CLEARED, made)
    return made


@dataclass(frozen=True)
class Ended:
    """A Ledger that a purge deleted: its head, its counter, and the commit of the Default branch that the purge read."""

    head: str
    counter: int
    read: str


def purge(world, store: Path, key: str, counter: int | None = None) -> Ended:
    """`tessr ledger purge <key>` of dev7, as it left `store`: the Ledger and its reset refs deleted, and for each prefix it
    recorded a floor at its counter, or at `counter`, the one that the clone which purged had seen."""
    refs = world.remote_refs(store)
    head = refs[ALLOC + key]
    counted = max(int(world.ledger_file(store, head, "counter")), counter or 0)
    ended = Ended(head, counted, world.git(store, "rev-parse", "main"))
    prefixes = world.ledger_file(store, head, "prefixes").split()
    for prefix in prefixes:
        stood = refs.get(FLOOR + prefix)
        floor(world, store, prefix, max(counted, int(world.ledger_file(store, stood, "counter")) if stood else 0),
              (key, head, counted, ended.read))
    for name in refs:
        if name in (ALLOC + key, *(TAKEN + prefix for prefix in prefixes)) or name.startswith(f"{RESET}{key}/"):
            ref(world, store, name, None)
    return ended


def clear(world, store: Path, start: str | None = None, seen: dict[str, int] | None = None) -> dict[str, str]:
    """The second run of dev7's `tessr setup clear`, as it left `store`, whose Default branch declares nothing any more: every
    Ledger, reset ref and floor deleted, and the witness that lists them with the greatest counter of each prefix, those of
    `seen` among them, by key: what the clone that cleared had seen. What it deleted, by ref."""
    refs = {name: oid for name, oid in world.remote_refs(store).items() if name.startswith((ALLOC, RESET, FLOOR))}
    counters: dict[str, int] = {}
    for name, oid in refs.items():
        prefixes = [name.removeprefix(FLOOR)] if name.startswith(FLOOR) else world.ledger_file(store, oid, "prefixes").split()
        for prefix in prefixes:
            counters[prefix] = max(counters.get(prefix, 0), int(world.ledger_file(store, oid, "counter")),
                                   (seen or {}).get(name.removeprefix(ALLOC), 0))
    witness(world, store, refs, {prefix: counter for prefix, counter in counters.items() if counter}, world.git(store, "rev-parse", "main"), start)
    for name in world.remote_refs(store):
        if name in refs or name.startswith(TAKEN):
            ref(world, store, name, None)
    return refs


def marks(clone: Path) -> dict[str, dict]:
    """The High-water marks of `clone`, by key."""
    path = clone / MARKS
    return json.loads(path.read_text("utf-8")) if path.is_file() else {}


def mark(clone: Path, key: str, head: str, counter: int) -> dict[str, dict]:
    """The marks of `clone`, that of `key` set by hand at `head` and `counter`, as a clone that saw them would hold it."""
    held = {**marks(clone), key: {"ledger": head, "counter": counter}}
    (clone / MARKS).parent.mkdir(parents=True, exist_ok=True)
    (clone / MARKS).write_bytes(json.dumps(held).encode())
    return held


def unmarked(clone: Path, key: str) -> None:
    """`clone` as the one where dev7 purged `key`: it forgot its own mark."""
    if key in marks(clone):
        (clone / MARKS).write_bytes(json.dumps({name: held for name, held in marks(clone).items() if name != key}).encode())


def _store(world, clone: Path) -> Path | None:
    """The remote of `clone`, or None in Local mode, which its configuration or the lack of a remote says."""
    config = clone / CONFIG
    if config.is_file() and 'remote = ""' in config.read_text("utf-8") or not world.git(clone, "remote"):
        return None
    return world._place(clone, "origin")


def purged(world, clone: Path, key: str) -> Ended:
    """The whole of dev7's purge of `key`, run in `clone`, whose Default branch no longer declares it: it counted from what
    the clone had seen too, then forgot the clone's mark and brought its views level."""
    store = _store(world, clone)
    _brought(world, clone, store)
    ended = purge(world, store or clone, key, marks(clone).get(key, {}).get("counter"))
    unmarked(clone, key)
    _level(world, clone, store)
    return ended


def _brought(world, clone: Path, store: Path | None) -> None:
    """The heads that the command deleted are in the clone that ran it: it had read them."""
    if store is not None:
        world.git(clone, "fetch", "-q", "--no-tags", "--no-write-fetch-head", str(store), *(
            name for name in world.remote_refs(store) if name.startswith((ALLOC, RESET, FLOOR))))


def _level(world, clone: Path, store: Path | None) -> None:
    if store is not None:
        world.git(clone, "fetch", "-q", "--prune", "--no-tags", str(store), "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",
                  "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")


def cleared(world, clone: Path) -> dict[str, str]:
    """Both runs of dev7's clear in `clone`, the commit between them landed: the configuration leaves the Default branch, the
    shared refs give way to the witness, which records the configuration's Horizon, and the clone keeps nothing of Tessera.
    What it deleted, by ref."""
    store = _store(world, clone)
    held = world.git(clone, "log", "-1", "--format=%H", "--diff-filter=AM", "--", CONFIG)
    start = re.search(r'^start = "([0-9a-f]{40})"', world.git(clone, "show", f"{held}:{CONFIG}"), re.M)
    world.tessr(clone, "system", "engine", "stop")
    if (clone / CONFIG).is_file():
        remove_tree(clone / ".tessera")
        world.git(clone, "add", "-A")
        world.git(clone, "commit", "-q", "--no-verify", "-m", "Clear Tessera")
        if store is not None:
            world.git(clone, "push", "-q", "origin", "main")
    _brought(world, clone, store)
    gone = clear(world, store or clone, start and start[1], {key: held["counter"] for key, held in marks(clone).items()})
    if store is not None:
        for name in world.remote_refs(clone):
            ref(world, clone, name, None)
    remove_tree(clone / ".git/tessera")
    return gone
