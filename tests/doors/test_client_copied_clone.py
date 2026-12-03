"""A copied clone reaches only its own engine (ADR-3.2, UG-21.1; AC-241).

Clone A's engine runs; A is copied whole to B, its working tree, `engine.json`, key included, `clone-id` and remote
configuration with it, as `cp -r` copies them. A mint in B starts B's own engine, since B's lock is free: B's
`engine.json` names another port and key, no file of A's working tree changes, and B's `clone-id` holds another id than
A's, which is unchanged. With B's lock held by the test's own process, which is not an engine, B's client, handed A's
`engine.json`, sends A's engine requests that A's engine refuses: it proves another clone id and `$GIT_DIR`, so the
requests count as not sent and the mint fails `E-ENGINE-UNREACHABLE`, its `found` naming A's port, A's tree and the
remote's ledger unchanged. A clone moved with a rename within its file system keeps its clone id. An engine of the
build before the clone binding proves nothing a client of this build takes: the client fails at its start deadline
until that engine is stopped by hand."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from support.builds import earlier_build, engine_left_serving, engine_serving
from support.world import SYMLINKS, shortened_client_waits
from tessr.foundation.lock import open_lock, try_lock, unlock
from tessr.foundation.wire import build_digest

DEADLINE_SECONDS = 1.0
"""The start deadline of the mint held off by B's lock: the property holds whatever its length (AC-183 proves the real
one's)."""


def _clone_a(world) -> Path:
    """Clone A of a seeded remote, its engine running, with one Entry minted."""
    remote = world.seeded_remote()
    a = world.clone(remote, "a")
    minted = world.tessr(a, "mint", "dec", "First")
    assert minted.code == 0, minted.err
    return a


def _endpoint(clone: Path) -> dict:
    return json.loads((clone / ".git/tessera/engine.json").read_text("utf-8"))


def _clone_id(clone: Path) -> str:
    return (clone / ".git/tessera/clone-id").read_text("ascii").splitlines()[0]


def _tree(clone: Path) -> dict[str, bytes]:
    """Every file of the working tree, `.git` aside, with its bytes."""
    return {path.relative_to(clone).as_posix(): path.read_bytes() for path in sorted(clone.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(clone).parts}


def _copy(world, a: Path) -> Path:
    b = world.root / "b"
    shutil.copytree(a, b, symlinks=True)
    return b


def test_ac241_a_mint_in_a_copied_clone_starts_its_own_engine_and_writes_nothing_in_the_original(world):
    a = _clone_a(world)
    a_endpoint, a_id, a_tree = _endpoint(a), _clone_id(a), _tree(a)
    b = _copy(world, a)
    assert _endpoint(b) == a_endpoint and _clone_id(b) == a_id, "the copy carries A's engine.json and clone id"
    minted = world.tessr(b, "mint", "dec", "From the copy", "--json")
    assert minted.code == 0, minted.out + minted.err
    b_endpoint = _endpoint(b)
    assert (b_endpoint["port"], b_endpoint["key"]) != (a_endpoint["port"], a_endpoint["key"]), (
        f"B's engine.json still names A's engine: {b_endpoint}")
    assert _endpoint(a) == a_endpoint, "A's engine.json changed"
    assert _tree(a) == a_tree, f"the copy's mint wrote into A's working tree: {sorted(set(_tree(a)) - set(a_tree))}"
    assert (b / minted.json()["path"]).is_file(), f"the copy's mint wrote no file in B: {minted.out}"
    assert _clone_id(b) != a_id, f"B kept A's clone id {a_id}"
    assert _clone_id(a) == a_id, "A's clone id changed"


def test_ac241_a_copy_s_client_handed_the_original_s_engine_json_sends_it_no_body(world):
    a = _clone_a(world)
    a_endpoint, a_tree = _endpoint(a), _tree(a)
    ledger = world.remote_refs(world.root / "remote.git")
    b = _copy(world, a)
    lock = open_lock(b / ".git/tessera/engine.lock")
    try:
        assert try_lock(lock), "B's lock is free in a copy"
        try:
            minted = world.tessr(b, "mint", "dec", "Sent to the original", "--json",
                                 env=shortened_client_waits(world.root / "deadline", DEADLINE_SECONDS))
        finally:
            unlock(lock)
    finally:
        os.close(lock)
    error = json.loads(minted.out or "{}").get("error") or {}
    assert minted.code == 2 and error.get("code") == "E-ENGINE-UNREACHABLE", (
        f"the copy's mint exited {minted.code}: {minted.out}{minted.err}")
    assert f"from port {a_endpoint['port']} did not prove the engine's key" in error["found"], error
    assert _tree(a) == a_tree, f"A's engine served the copy's mint: {sorted(set(_tree(a)) - set(a_tree))}"
    assert world.remote_refs(world.root / "remote.git") == ledger, "the remote's ledger moved"
    assert _endpoint(a) == a_endpoint, "A's engine.json changed"


def test_a_clone_moved_within_its_file_system_keeps_its_clone_id(world):
    a = _clone_a(world)
    a_id = _clone_id(a)
    stopped = world.tessr(a, "system", "engine", "stop")
    assert stopped.code == 0, stopped.err
    moved = world.root / "moved"
    os.rename(a, moved)
    status = world.tessr(moved, "status")
    assert status.code == 0, status.err
    assert _clone_id(moved) == a_id, "the moved clone drew a new clone id"


def _earlier_engine(world, clone: Path) -> int:
    """The pid of an engine of the build before the clone binding (`support.builds.earlier_build`), started serving
    `clone` by that build's `tessr status`."""
    started = world.tessr(clone, "status", env=earlier_build(world))
    assert started.code == 0, started.err
    assert engine_serving(clone), "the earlier build's engine does not hold the clone's lock"
    return _endpoint(clone)["pid"]


def test_ac241_a_client_of_this_build_takes_no_answer_proven_in_the_earlier_form(world):
    """With the earlier build's engine serving the clone, a client of this build takes none of its answers: it fails
    `E-ENGINE-UNREACHABLE` at its start deadline, and serves its request once that engine is stopped by hand, `tessr
    engine stop` run with the build that started it (ADR-3.2, the upgrade before the first release)."""
    remote = world.seeded_remote()
    a = world.clone(remote, "a")
    old = _earlier_engine(world, a)
    refused = world.tessr(a, "status", "--json", env=shortened_client_waits(world.root / "deadline", DEADLINE_SECONDS))
    error = json.loads(refused.out or "{}").get("error") or {}
    assert refused.code == 2 and error.get("code") == "E-ENGINE-UNREACHABLE", refused.out + refused.err
    assert f"from port {_endpoint(a)['port']} did not prove the engine's key" in error["found"], error
    assert engine_left_serving(a, old), "the client of this build stopped the earlier engine"
    stopped = world.tessr(a, "system", "engine", "stop", env=earlier_build(world, reuse=True))
    assert stopped.code == 0, stopped.out + stopped.err
    served = world.tessr(a, "status", "--json")
    assert served.code == 0, served.out + served.err
    assert _endpoint(a)["build"] == build_digest(), _endpoint(a)


@SYMLINKS
def test_ac241_a_client_started_through_a_symbolic_link_reaches_the_clone_s_engine(world):
    a = _clone_a(world)
    pid = _endpoint(a)["pid"]
    link = world.root / "link"
    link.symlink_to(a, target_is_directory=True)
    status = world.tessr(link, "status", "--json")
    assert status.code == 0, status.out + status.err
    assert _endpoint(a)["pid"] == pid, "a client through the link started another engine"
