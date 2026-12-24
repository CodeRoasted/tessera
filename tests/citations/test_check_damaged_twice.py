"""What a repair kept stays kept, and git is asked to fetch nothing that lies in a damaged pack (AC-draft-5017b5-1)."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.lacking import CHECKS, ask, commands, egit, ended, forgotten, loose, repaired
from support.world import SRC, WAIT_SECONDS, World, run_bounded, write_lf


def refused(world: World, repo: Path, asks=CHECKS) -> dict:
    error = next((error for answer in ask(world, repo, asks).values() if (error := egit(answer))), None)
    assert error is not None, "nothing was refused"
    return error


def kept(repo: Path, pattern: str) -> dict[str, bytes]:
    return {path.relative_to(repo / ".git").as_posix(): path.read_bytes()
            for path in (repo / ".git").glob(pattern) if path.is_file()}


def changed(path: Path, turn: int) -> bytes:
    """The middle of the file changed, otherwise at each turn, so that the two damaged files differ."""
    data = path.read_bytes()
    middle = len(data) // 2
    spoilt = data[:middle] + bytes(byte ^ (0xFF - turn) for byte in data[middle:middle + 24]) + data[middle + 24:]
    path.unlink()
    path.write_bytes(spoilt)
    return spoilt


@pytest.mark.parametrize("what, first, second", [
    ("object", "*.aside", "*.aside-2"), ("multi-pack-index", "multi-pack-index.aside", "multi-pack-index.aside-2"),
    ("pack", "repair/pack/*.pack", "repair-2/pack/*.pack")])
def test_a_second_repair_keeps_what_the_first_one_kept(world, what, first, second):
    # refs: AC-draft-5017b5-1
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo, CHECKS)
    if what != "object":
        world.git(repo, "repack", "-q", "-a", "-d")
    spoilt = []
    for turn in range(2):
        forgotten(world, repo)
        if what == "object":
            path = loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD:docs/bad.md")]
            path.unlink()
            path.write_bytes(b"spoilt %d" % turn)
            spoilt.append(path.read_bytes())
        elif what == "multi-pack-index":
            world.git(repo, "multi-pack-index", "write")
            path = repo / ".git/objects/pack/multi-pack-index"
            data = path.read_bytes()
            path.unlink()
            path.write_bytes(data[:len(data) // 2] + bytes([turn]) * (len(data) - len(data) // 2))
            spoilt.append(path.read_bytes())
        else:
            (path,) = (repo / ".git/objects/pack").glob("*.pack")
            spoilt.append(changed(path, turn))
        repaired(world, repo, refused(world, repo)["next"])
        assert ask(world, repo, CHECKS) == wanted
    assert list(kept(repo, first).values()) == spoilt[:1], sorted(kept(repo, "*"))
    assert list(kept(repo, second).values()) == spoilt[1:], sorted(kept(repo, "*"))


def test_two_refs_written_alike_are_kept_apart(world):
    # refs: AC-draft-5017b5-1
    """`refs/heads/a/b` and `refs/heads/a-b`: each file under a name of its own, in the order they broke."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    tip = world.git(repo, "rev-parse", "HEAD")
    for turn, branch in enumerate(("a/b", "a-b")):
        world.git(repo, "checkout", "-q", "-b", branch)
        write_lf(repo / ".git/refs/heads" / branch, f"spoilt {turn}\n")
        line = refused(world, repo)["next"]
        assert tip in line, line
        repaired(world, repo, line)
        assert world.git(repo, "rev-parse", branch) == tip
    assert kept(repo, "refs-heads-a-b.aside*") == {"refs-heads-a-b.aside": b"spoilt 0\n",
                                                   "refs-heads-a-b.aside-2": b"spoilt 1\n"}


# -- no fetch for an object in a damaged pack ----------------------------------------------------------------------

def alone(world: World, repo: Path) -> dict[str, Path]:
    """Every object of the partial clone `repo`, each in a pack of its own that a promisor remote gave; the pack of each.
    So many packs would have git gather them after a fetch, in a `git gc` of its own that reads the damaged one."""
    world.git(repo, "config", "gc.auto", "0")
    oids = [line.split()[0].lstrip("?") for line in
            world.git(repo, "rev-list", "--objects", "--missing=print", "--all").splitlines()]
    aside = world.root / "alone"
    aside.mkdir()
    named = {}
    for oid in oids:
        world.git(repo, "cat-file", "-e", oid)
        done = run_bounded(["git", "pack-objects", "-q", str(aside / "pack")], cwd=repo, env=world.env,
                           input=f"{oid}\n".encode(), capture_output=True, check=True)
        named[oid] = f"pack-{done.stdout.decode().strip()}"
        (aside / f"{named[oid]}.promisor").write_bytes(b"")
    store = repo / ".git/objects/pack"
    for path in [*store.iterdir(), *(repo / ".git/objects").glob("??/*")]:
        path.unlink()
    for path in aside.iterdir():
        shutil.copyfile(path, store / path.name)
    return {oid: store / f"{name}.pack" for oid, name in named.items()}


def fetches(trace: Path) -> int:
    """How many `git fetch` the traced commands started, git's own children included."""
    return trace.read_text("utf-8", "replace").count("built-in: git fetch") if trace.exists() else 0


def asked(world: World, repo: Path, *argv: str) -> tuple[tuple[int, str], int]:
    """What `tessr` answers, and how many fetches it took. It is ended at the twentieth: git 2.34.1 fetches an object of a
    damaged pack without end."""
    trace = world.root / "trace.txt"
    env = {**world.env, "GIT_TRACE": str(trace), "PYTHONPATH": str(SRC)}
    running = subprocess.Popen([sys.executable, "-P", "-m", "tessr", *argv, "--json"], cwd=repo, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=os.name != "nt")
    by = time.monotonic() + WAIT_SECONDS
    try:
        while running.poll() is None and fetches(trace) < 20 and time.monotonic() < by:
            time.sleep(0.05)
        answered = running.poll()
    finally:
        if running.poll() is None:
            if os.name == "nt":
                running.kill()
            else:
                os.killpg(running.pid, signal.SIGKILL)
    out = running.communicate()[0].decode("utf-8", "replace")
    ended(world, repo)
    return (-1 if answered is None else answered, out), fetches(trace)


def spoilt_end(pack: Path) -> None:
    """The last bytes of the one object of `pack` changed."""
    data = pack.read_bytes()
    pack.unlink()
    pack.write_bytes(data[:-26] + bytes(byte ^ 0xFF for byte in data[-26:-22]) + data[-22:])


def of_three_versions(world: World) -> tuple[Path, dict, str, str, dict[str, Path]]:
    """A partial clone that holds all, its answers, the ids of the middle and the oldest version of a citing document,
    and the pack of each object. `check` blames the document through all three."""
    source = hiding_fixture(world)
    for turn in range(2):
        text = (source / "docs/bad.md").read_text("utf-8")
        write_lf(source / "docs/bad.md", f"{text}\nMore {turn}, by SPEC-1.\n")
        world.git(source, "commit", "-q", "--no-verify", "-am", f"more {turn}")
    repo = partial_clone(world, source, "partial", "blob:none")
    packs = alone(world, repo)
    middle, oldest = world.git(repo, "rev-parse", "HEAD~1:docs/bad.md", "HEAD~2:docs/bad.md").split()
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    return repo, wanted, middle, oldest, packs


def spoilt_start(pack: Path) -> None:
    """The type of the one object of `pack` made one that git does not know: git calls the object missing."""
    data = pack.read_bytes()
    pack.unlink()
    pack.write_bytes(data[:12] + bytes([data[12] & 0x8F]) + data[13:])


@pytest.mark.parametrize("spoil", [spoilt_start, spoilt_end])
@pytest.mark.parametrize("path", ["docs/bad.md", ".tessera/registries.toml"])
def test_no_fetch_is_started_for_a_document_of_the_default_branch_in_a_damaged_pack(world, path, spoil):
    # refs: AC-draft-5017b5-1
    """The object reader asks for it by its id, and git can only say that it is missing."""
    repo, _, _, _, packs = of_three_versions(world)
    wanted = ask(world, repo, CHECKS[2:])
    forgotten(world, repo)
    lost = world.git(repo, "rev-parse", f"HEAD:{path}")
    spoil(packs[lost])
    answer, fetched = asked(world, repo, *CHECKS[2])
    assert fetched == 0, f"{fetched} fetches: {answer}"
    error = egit(answer)
    assert error is not None and lost in error["found"], answer
    repaired(world, repo, error["next"])
    assert ask(world, repo, CHECKS[2:]) == wanted


@pytest.mark.parametrize("beside", ["alone", "beside one that the clone lacks"])
def test_no_fetch_is_started_for_an_object_in_a_damaged_pack(world, beside):
    # refs: AC-draft-5017b5-1
    """Git 2.34.1 begins such a fetch again without end. One lacking object is fetched, the damaged one never."""
    repo, wanted, middle, oldest, packs = of_three_versions(world)
    spoilt_end(packs[oldest])
    if beside != "alone":
        for path in packs[middle].parent.glob(f"{packs[middle].stem}.*"):
            path.unlink()
    answer, fetched = asked(world, repo, *CHECKS[0])
    assert fetched == (0 if beside == "alone" else 1), f"{fetched} fetches: {answer}"
    error = egit(answer)
    assert error is not None and oldest in error["found"], answer
    repaired(world, repo, error["next"])
    assert ask(world, repo, CHECKS) == wanted


def test_the_client_s_question_fetches_nothing_that_lies_in_a_damaged_pack(world):
    # refs: AC-draft-5017b5-1
    """The commit hook's: the working tree holds no configuration file, so the client asks the commit of `HEAD`."""
    repo = partial_clone(world, hiding_fixture(world), "partial", "tree:0")
    packs = alone(world, repo)
    lost = world.git(repo, "rev-parse", "HEAD:.tessera")
    ended(world, repo)
    (repo / ".tessera/registries.toml").unlink()
    spoilt_end(packs[lost])
    answer, fetched = asked(world, repo, *CHECKS[0])
    assert fetched == 0, f"{fetched} fetches: {answer}"
    error = egit(answer)
    assert error is not None and lost in error["found"] and commands(error["next"]), answer


# -- which remote, which line --------------------------------------------------------------------------------------

def test_the_object_is_asked_of_the_promisor_remote_before_origin(world):
    # refs: AC-draft-5017b5-1
    source = hiding_fixture(world)
    repo = partial_clone(world, source, "partial", "blob:none")
    asks = (("check", "--tree", "HEAD~2"),)
    wanted = ask(world, whole_clone(world, source, "healthy"), asks)
    world.git(repo, "remote", "rename", "origin", "hub")
    world.git(repo, "remote", "add", "origin", str(world.bare("empty.git")))
    source.rename(world.root / "away")
    line = refused(world, repo, asks)["next"]
    (world.root / "away").rename(source)
    assert " hub " in commands(line)[0], line
    repaired(world, repo, line)
    assert ask(world, repo, asks) == wanted


def test_a_lost_commit_that_a_branch_names_is_brought_by_a_line_that_succeeds(world):
    # refs: AC-draft-5017b5-1
    """`git fetch` into a clone whose ref names a lost commit exits 1, though the object has come."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    loose(world, repo / ".git")[world.git(repo, "rev-parse", "HEAD")].unlink()
    line = refused(world, repo)["next"]
    for command in commands(line):
        done = run_bounded(["sh", "-c", command], cwd=repo, env=world.env, capture_output=True)
        assert done.returncode == 0, f"{command}: {done.stderr!r}"
    assert ask(world, repo, CHECKS) == wanted


@pytest.mark.parametrize("clone", ["whole", "partial"])
def test_the_line_of_a_damaged_pack_first_moves_the_multi_pack_index_that_names_it(world, clone):
    # refs: AC-draft-5017b5-1
    source = hiding_fixture(world)
    repo = whole_clone(world, source, "lossy") if clone == "whole" else partial_clone(world, source, "lossy", "blob:none")
    wanted = ask(world, repo, CHECKS)
    world.git(repo, "multi-pack-index", "write")
    forgotten(world, repo)
    listing = repo / ".git/objects/pack/multi-pack-index"
    held = listing.read_bytes()
    commit = world.git(repo, "rev-parse", "HEAD")
    (pack,) = [path for path in listing.parent.glob("*.pack") if commit in run_bounded(
        ["git", "show-index"], cwd=repo, env=world.env, input=path.with_suffix(".idx").read_bytes(),
        capture_output=True, check=True).stdout.decode()]
    changed(pack, 0)
    ran = repaired(world, repo, refused(world, repo)["next"])
    assert (repo / ".git/multi-pack-index.aside").read_bytes() == held, ran
    assert ask(world, repo, CHECKS) == wanted, ran


def test_an_object_whose_pack_has_a_damaged_index_is_fetched_again(world):
    # refs: AC-draft-5017b5-1
    """Git names the index alone and does not find the object there, so its fetch ends: the answer is the wanted one, or
    the line of `next:` repairs the clone."""
    repo, wanted, _, oldest, packs = of_three_versions(world)
    index = packs[oldest].with_suffix(".idx")
    index.unlink()
    index.write_bytes(b"")
    answer, fetched = asked(world, repo, *CHECKS[0])
    assert 1 <= fetched < 20, f"{fetched} fetches: {answer}"
    if (error := egit(answer)) is not None:
        repaired(world, repo, error["next"])
    assert ask(world, repo, CHECKS) == wanted
