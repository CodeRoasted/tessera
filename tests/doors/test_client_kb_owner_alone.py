"""Whose a knowledge folder that Tessera finds by itself is (ADR-draft-32c1f8-13.2.9), in the clauses that one account can
prove: its own folders, which are read, passed over or closed to it, and a user namespace, where the system no longer tells it
whose a folder is. Those that need other accounts are in test_client_kb_owner.py."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.kbfolders import FILE, OTHER, OURS, SWAP, TRUST, Files, ended, holding, refusal
from support.world import Result, run_bounded, write_sitecustomize

pytestmark = pytest.mark.skipif(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0,
                                reason="one account that is not root proves this, on Linux and macOS")

UNREACHABLE = "E-ENGINE-UNREACHABLE"


@pytest.fixture
def files(world, monkeypatch, capsys):
    yield Files(world.root / "exported", monkeypatch, capsys)
    ended(world)


@pytest.fixture
def above(world, files) -> Path:
    """A folder whose `.tessera/kb/` serves `OTHER`; what stands in a folder below it is judged first."""
    files.put(world.root / "t/.tessera/kb", OTHER)
    (world.root / "t/a").mkdir()
    return world.root / "t"


def prints(said: Result, word: str) -> bool:
    return said.code == 0 and word in said.out and not [other for other in (OURS, OTHER) if other != word
                                                        and other in said.out + said.err]


def in_a_folder(place: Path, files: Files) -> None:
    files.put(place / ".tessera/kb", OURS)


def by_a_link_to_the_folder(place: Path, files: Files) -> None:
    """Two links of the account's own, one after the other, outside any git working tree."""
    files.put(place / "far/kept", OURS)
    (place / ".tessera").mkdir()
    os.symlink(place / "far/kept", place / "far/again")
    os.symlink("../far/again", place / ".tessera/kb")


def by_a_link_to_what_holds_it(place: Path, files: Files) -> None:
    files.put(place / "far/kb", OURS)
    os.symlink("far", place / ".tessera")


@pytest.mark.parametrize("made", [in_a_folder, by_a_link_to_the_folder, by_a_link_to_what_holds_it])
def test_the_account_s_own_folder_is_read_and_nothing_above_it(world, files, above, made):
    # refs: AC-draft-bcb275-1
    made(above / "a", files)
    said = world.tessr(above / "a", "brief", "ADR-1")
    assert prints(said, OURS), said


def no_kb(place: Path) -> None:
    (place / ".tessera").mkdir()


def a_link_to_no_kb(place: Path) -> None:
    (place / "far").mkdir()
    os.symlink("far", place / ".tessera")


def a_link_to_nothing(place: Path) -> None:
    os.symlink("missing", place / ".tessera")


@pytest.mark.parametrize("made", [no_kb, a_link_to_no_kb, a_link_to_nothing])
def test_a_tessera_folder_that_leads_to_no_kb_is_passed_and_the_search_goes_up(world, above, made):
    # refs: AC-draft-bcb275-1
    made(above / "a")
    said = world.tessr(above / "a", "brief", "ADR-1")
    assert prints(said, OTHER), said


@pytest.mark.parametrize("what", ["a file", "a link to nothing", "a link to a file"])
def test_a_kb_that_is_no_folder_is_refused_and_nothing_above_is_read(world, above, what):
    # refs: AC-draft-bcb275-1
    kb = above / "a/.tessera/kb"
    kb.parent.mkdir()
    if what == "a file":
        kb.touch()
    else:
        os.symlink("missing" if what == "a link to nothing" else above / ".tessera/kb" / FILE, kb)
    said = world.tessr(above / "a", "brief", "ADR-1")
    assert (said.code, refusal(said.err or str(said))["code"], OTHER in str(said)) == (1, "E-CLI-USAGE", False), said
    assert not (world.root / "home/.cache").exists(), "an engine was started"


def test_a_closed_tessera_folder_is_refused_with_the_system_s_words_and_not_passed_over(world, above):
    # refs: AC-draft-bcb275-1
    closed = above / "a/.tessera"
    closed.mkdir(mode=0)
    try:
        said = world.tessr(above / "a", "brief", "ADR-1")
    finally:
        closed.chmod(0o755)
    parts = refusal(said.err or str(said))
    assert (said.code, said.out, parts["code"], parts["expected"]) == \
        (2, "", UNREACHABLE, "a path that this account may look at"), said
    assert str(closed) in parts["found"] and "Permission denied" in parts["found"], parts
    assert parts["next"] == f"run it outside {above / 'a'}, or have a person open it to this account", parts
    assert not (world.root / "home/.cache").exists(), "an engine was started"


def test_an_engine_does_not_answer_for_the_folder_that_took_the_place_of_its_own(world, files, above):
    # refs: AC-draft-bcb275-1
    kb = files.put(above / "a/.tessera/kb", OURS)
    first = world.tessr(above / "a", "brief", "ADR-1")
    assert prints(first, OURS), first
    kb.rename(kb.with_name("kb.was"))
    files.put(kb, OTHER)
    then = world.tessr(above / "a", "brief", "ADR-1")
    assert prints(then, OTHER), then
    again = world.tessr(above / "a", "brief", "ADR-1")
    assert prints(again, OTHER), again


def test_an_engine_answers_for_the_folder_that_it_opened_and_not_for_one_put_there_before_it_serves(world, files, above):
    # refs: AC-draft-bcb275-1
    kb = files.put(above / "a/.tessera/kb", OURS)
    files.put(kb.with_name("kb.next"), OTHER)
    write_sitecustomize(world.root / "engine-starts-shim", SWAP.format(at=str(kb), moment="engine.lock", where=(True,)))
    said = [world.tessr(above / "a", "brief", "ADR-1") for _ in range(2)]
    assert kb.with_name("kb.was").exists(), "the premise: the folders were swapped"
    assert prints(said[0], OTHER) and prints(said[1], OTHER), said


def overflow() -> int:
    """The number that the system gives for every account that a namespace leaves out."""
    return int(Path("/proc/sys/kernel/overflowuid").read_text("ascii"))


def mapped(world, cwd: Path, number: int, *argv: str, **env: str) -> Result:
    """`tessr <argv>` in a user namespace that maps this account alone, to `number`."""
    if sys.platform != "linux":
        pytest.skip("a user namespace is Linux's alone")
    inside = ["unshare", "--user", f"--map-user={number}", f"--map-group={number}"]
    try:
        tried = run_bounded([*inside, "true"], capture_output=True)
    except FileNotFoundError:
        pytest.skip("no unshare on this machine")
    if tried.returncode != 0:
        pytest.skip(f"this kernel gives an account no user namespace: {tried.stderr.decode().strip()}")
    done = subprocess.run([*inside, sys.executable, "-m", "tessr", *argv], cwd=cwd, env={**world.env, **env},
                          capture_output=True, timeout=300)
    return Result(done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8"))


def test_where_the_system_maps_the_account_alone_its_own_folder_is_read(world, files, above):
    # refs: AC-draft-bcb275-1
    files.put(above / "a/.tessera/kb", OURS)
    said = mapped(world, above / "a", os.geteuid(), "brief", "ADR-1")
    assert prints(said, OURS), said


def test_an_account_shown_as_the_number_of_those_left_out_owns_no_folder_but_is_served_one_it_names(world, files, above):
    # refs: AC-draft-bcb275-1
    kb = files.put(above / "a/.tessera/kb", OURS)
    said = mapped(world, above / "a", overflow(), "brief", "ADR-1")
    parts = refusal(said.err or str(said))
    assert (said.code, said.out, parts["code"], parts["location"]) == (2, "", UNREACHABLE, str(above / "a")), said
    assert not holding(world.root / "home", OURS), "an engine read the folder"
    cache = world.root / "cache"
    cache.mkdir()
    named = mapped(world, above / "a", overflow(), "brief", "ADR-1", TESSR_KB_DIR=str(kb), XDG_CACHE_HOME=str(cache))
    assert prints(named, OURS), named


def test_who_may_write_in_the_folder_is_not_asked(world, files, above):
    # refs: AC-draft-bcb275-1
    kb = files.put(above / "a/.tessera/kb", OURS)
    for path in (kb, kb / TRUST, kb / FILE, kb.parent, kb.parent.parent):
        path.chmod(0o777)
    said = world.tessr(above / "a", "brief", "ADR-1")
    assert prints(said, OURS), said
