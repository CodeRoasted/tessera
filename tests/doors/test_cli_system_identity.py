"""`tessr system identity` (ADR-30.2.1): the repository's fingerprint, a commit with no parent holding one file of
random bytes at `refs/tessera/identity`, created once, create-only, and answered ever after in every clone; fetched
with the ledgers, into a shallow checkout as into a full clone; shared by no copy that does not carry the ref; kept by
a clear; created by a drafting tree too, since it is no drafted act (ADR-34.2.11.4)."""

from __future__ import annotations

import re
import shutil
import threading
from pathlib import Path

import pytest

from support.drafted import moves_lines
from support.scopes import initialised
from support.view import ok
from support.world import WAIT_SECONDS, command_shim, path_first, run_bounded, write_lf

REF = "refs/tessera/identity"
VIEW = "refs/tessera/fetched-identity/origin"
HEX_40 = re.compile(r"[0-9a-f]{40}\n")


def cloned(world, name: str = "one") -> tuple[Path, Path]:
    remote = world.bare("origin.git")
    return initialised(world, remote, name), remote


def remote_identity(world, clone: Path) -> str:
    """The commit `origin` holds at the fingerprint's ref, as `git ls-remote` lists it; empty when it holds none."""
    return world.git(clone, "ls-remote", "origin", REF).split("\t")[0]


def test_ac568_the_first_run_creates_one_parentless_commit_of_random_bytes_and_every_later_run_prints_it(world):
    clone, remote = cloned(world)
    assert remote_identity(world, clone) == "", "a new repository holds a fingerprint before any was made"
    first = ok(world.tessr(clone, "system", "identity"), "system identity")
    assert HEX_40.fullmatch(first.out), f"not one line of 40 hexadecimal digits: {first.out!r}"
    made = first.out.strip()
    assert remote_identity(world, clone) == made, "origin does not hold the fingerprint printed"
    commit = world.git(clone, "cat-file", "-p", made)
    assert "\nparent " not in f"\n{commit}", f"the fingerprint commit has a parent:\n{commit}"
    assert "author Tessera <tessera@invalid> 0 +0000" in commit, f"not the Ledger's own author line:\n{commit}"
    tree = world.git(clone, "ls-tree", made).splitlines()
    assert len(tree) == 1 and tree[0].endswith("\tidentity"), f"its tree is not one file: {tree}"
    assert re.fullmatch(r"[0-9a-f]{64}", world.git(clone, "cat-file", "-p", f"{made}:identity")), "not 64 hex digits"
    assert world.git(clone, "rev-parse", VIEW) == made, "the run left the clone's view without the fingerprint"
    before = world.remote_refs(remote, "refs/")
    again = ok(world.tessr(clone, "system", "identity", "--json"), "system identity again").json()
    assert (again["identity"], again["created"]) == (made, False), again
    other = world.clone(remote, "two")
    assert ok(world.tessr(other, "system", "identity"), "in a second clone").out == first.out
    assert world.remote_refs(remote, "refs/") == before, "a later run pushed something"


def test_ac568_two_clones_creating_at_once_print_one_fingerprint_and_origin_holds_one(world):
    one, remote = cloned(world)
    two = world.clone(remote, "two")
    printed: dict[str, str] = {}

    def run(clone: Path) -> None:
        printed[clone.name] = ok(world.tessr(clone, "system", "identity"), f"identity in {clone.name}").out

    racers = [threading.Thread(target=run, args=(clone,)) for clone in (one, two)]
    for racer in racers:
        racer.start()
    for racer in racers:
        racer.join(timeout=WAIT_SECONDS * 4)
        assert not racer.is_alive(), "a racing identity run did not end"
    assert set(printed) == {"one", "two"} and printed["one"] == printed["two"], printed
    assert remote_identity(world, one) == printed["one"].strip(), "origin holds another fingerprint than was printed"
    assert list(world.remote_refs(remote, REF)) == [REF], world.remote_refs(remote, "refs/tessera/")


def test_adr30_2_1_a_losing_creation_prints_the_one_the_remote_holds(world):
    """The race's losing side, made certain: the clone's view holds no fingerprint, and `origin` gains one between
    this run's read and its push only where the lease is what refuses, so the push is made to lose by a ref the
    remote already holds and the clone never fetched."""
    one, remote = cloned(world)
    two = world.clone(remote, "two")
    made = ok(world.tessr(two, "system", "identity"), "created by the other clone").out
    assert world.git(one, "for-each-ref", VIEW) == "", "the first clone already holds a view"
    assert ok(world.tessr(one, "system", "identity"), "the clone that did not create it").out == made
    assert world.git(one, "rev-parse", VIEW) == made.strip()


def fingerprint_commit(world, repo: Path, *parents: str) -> str:
    """A commit shaped as a fingerprint, made with git alone: a tree of one file `identity` of 64 hexadecimal digits
    and a newline; with `parents`, the arguments that give it a parent, which a fingerprint never has."""
    token = repo / "token"
    write_lf(token, "5a" * 32 + "\n")
    blob = world.git(repo, "hash-object", "-w", str(token))
    token.unlink()
    listed = run_bounded(["git", "mktree"], cwd=repo, env=world.env, capture_output=True,
                         input=f"100644 blob {blob}\tidentity\n".encode("ascii"))
    assert listed.returncode == 0, listed.stderr
    return world.git(repo, "commit-tree", listed.stdout.decode("ascii").strip(), *parents, "-m", "Tessera identity")


RACING_GIT = """import subprocess, sys
if "push" in sys.argv[1:] and any(word.endswith(":{ref}") for word in sys.argv[1:]):
    subprocess.run([{git!r}, "--git-dir", {remote!r}, "update-ref", {ref!r}, {winner!r}], check=True)
sys.exit(subprocess.run([{git!r}, *sys.argv[1:]]).returncode)
"""
"""A `git` that, as the fingerprint's push starts, first gives the remote a fingerprint, then runs the push."""


def test_adr30_2_1_a_creation_another_clone_beat_between_the_read_and_the_push_keeps_the_remotes(world):
    """The race, made certain: the engine's `git` gives the remote a fingerprint after this run's read found none and
    just before its push. The push is create-only, so it loses, and the run prints the remote's; a push that
    forced would replace it."""
    clone, remote = cloned(world)
    winner = fingerprint_commit(world, remote)
    real = shutil.which("git", path=world.env["PATH"])
    assert real is not None, "no git on PATH"
    shims = world.root / "racing-git"
    command_shim(shims, "git", RACING_GIT.format(git=real, remote=str(remote), ref=REF, winner=winner))
    ok(world.tessr(clone, "system", "engine", "stop"), "no engine holds the plain git")
    answer = ok(world.tessr(clone, "system", "identity", "--json",
                            env={"PATH": path_first(shims, world.env["PATH"])}), "the losing creation").json()
    assert world.remote_refs(remote, REF) == {REF: winner}, "the losing push moved the fingerprint the remote held"
    assert (answer["identity"], answer["created"]) == (winner, False), answer


def test_ac568_a_shallow_checkout_reads_the_fingerprint_a_full_clone_reads(world):
    clone, remote = cloned(world)
    made = ok(world.tessr(clone, "system", "identity"), "system identity").out.strip()
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    ok(world.tessr(shallow, "system", "fetch"), "fetch in the shallow checkout")
    assert world.git(shallow, "rev-parse", VIEW) == made, "the shallow checkout's fetch did not bring the fingerprint"
    full = world.clone(remote, "full")
    ok(world.tessr(full, "system", "fetch"), "fetch in a full clone")
    assert world.git(full, "rev-parse", VIEW) == made


def test_ac568_a_copy_that_carries_no_ref_of_tesseras_makes_a_fingerprint_of_its_own(world):
    """A repository made from the same files in a new history, as a template is used, and a copy pushed with its
    branches alone, as a host's fork that copies no ref under `refs/tessera/` is: each prints another fingerprint."""
    clone, remote = cloned(world)
    made = ok(world.tessr(clone, "system", "identity"), "system identity").out.strip()
    template = world.repo("template")
    for path in sorted(clone.rglob("*")):
        if path.is_file() and ".git" not in path.relative_to(clone).parts:
            (template / path.relative_to(clone)).parent.mkdir(parents=True, exist_ok=True)
            (template / path.relative_to(clone)).write_bytes(path.read_bytes())
    world.commit_all(template, "from the template")
    fingerprints = {made}
    for name, source in (("template", template), ("branches", clone)):
        copy = world.bare(f"{name}-copy.git")
        world.git(source, "push", "-q", str(copy), "main")
        world.git(copy, "symbolic-ref", "HEAD", "refs/heads/main")
        assert world.remote_refs(copy) == {}, f"the {name} copy carries a ref of Tessera's"
        copied = world.clone(copy, f"{name}-clone")
        own = ok(world.tessr(copied, "system", "identity"), f"identity in the {name} copy").out.strip()
        assert own not in fingerprints, f"the {name} copy shares a fingerprint: {own}"
        fingerprints.add(own)
    assert remote_identity(world, clone) == made, "a copy's fingerprint reached the repository copied"


def test_adr30_2_1_a_clone_pointed_at_a_copy_drops_the_view_of_the_repository_it_left(world):
    """Safe whichever way a host's fork goes: a clone whose `origin` is set to a copy holding no fingerprint must not
    go on answering the one of the repository it was cloned from."""
    clone, remote = cloned(world)
    made = ok(world.tessr(clone, "system", "identity"), "system identity").out.strip()
    copy = world.bare("fork.git")
    world.git(clone, "push", "-q", str(copy), "main", "refs/tessera/fetched/origin/*:refs/tessera/alloc/*")
    world.git(copy, "symbolic-ref", "HEAD", "refs/heads/main")
    other = world.clone(remote, "two")
    ok(world.tessr(other, "system", "fetch"), "the second clone's view of the repository")
    assert world.git(other, "rev-parse", VIEW) == made
    for moved in (clone, other):
        world.git(moved, "remote", "set-url", "origin", str(copy))
    ok(world.tessr(other, "system", "fetch"), "fetch from the copy")
    assert world.git(other, "for-each-ref", VIEW) == "", "a fetch left the view naming the repository the clone left"
    own = ok(world.tessr(clone, "system", "identity", "--json"), "identity at the copy").json()
    assert own["created"] is True and own["identity"] != made, own
    assert world.remote_refs(remote, REF) == {REF: made}, "the repository left lost or changed its fingerprint"


def test_adr30_2_1_a_copy_that_carries_the_ref_claims_the_same_fingerprint(world):
    """The other way a fork goes: every ref copied. It answers the fingerprint of the repository copied, creates
    none, and is told apart at a merge, never here."""
    clone, remote = cloned(world)
    made = ok(world.tessr(clone, "system", "identity"), "system identity").out.strip()
    mirror = world.root / "mirror.git"
    world.git(world.root, "clone", "-q", "--mirror", str(remote), str(mirror))
    copied = world.clone(mirror, "mirror-clone")
    answer = ok(world.tessr(copied, "system", "identity", "--json"), "identity in the mirror").json()
    assert (answer["identity"], answer["created"]) == (made, False), answer


def test_adr30_2_1_a_drafting_tree_creates_the_fingerprint_and_writes_no_ledger_and_no_line(world):
    """ADR-34.2.11.4: the fingerprint is no drafted act. A tree that drafts creates it, as any tree does, and its run
    writes no line of the Moves file and moves no Ledger ref; run again, or from another clone, it is answered."""
    clone, remote = cloned(world)
    world.git(clone, "switch", "-q", "-c", "work")
    ok(world.tessr(clone, "draft", "start"), "draft start")
    lines, ledgers = moves_lines(clone), ledger_refs(world, remote)
    made = ok(world.tessr(clone, "system", "identity"), "created while drafting").out
    held = remote_identity(world, clone)
    assert HEX_40.fullmatch(made) and held == made.strip(), (made, held)
    assert moves_lines(clone) == lines and ledger_refs(world, remote) == ledgers, (lines, moves_lines(clone))
    before = world.remote_refs(remote, "refs/")
    assert ok(world.tessr(clone, "system", "identity"), "read while drafting").out == made
    assert ok(world.tessr(world.clone(remote, "two"), "system", "identity"), "in a second clone").out == made
    assert world.remote_refs(remote, "refs/") == before, "a later run pushed something"


@pytest.mark.parametrize("checkout", ["main", "a branch"])
def test_ac568_under_the_policy_the_fingerprint_is_created_and_no_ledger_or_line_moves(world, checkout):
    """AC-568, amended on 2026-12-14: with `policy.draft = "all"` on the Default branch, `tessr system identity` prints
    a fingerprint, exits 0, and `origin` holds it; the Moves file is unchanged and no Ledger ref of `origin` moves; run
    again, it prints the same and pushes nothing."""
    clone, remote = cloned(world)
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").rstrip("\n") + '\n\n[policy]\ndraft = "all"\n')
    world.commit_all(clone, "draft every act")
    world.git(clone, "push", "-q", "origin", "main")
    if checkout == "a branch":
        world.git(clone, "switch", "-q", "-c", "work")
    lines, ledgers = moves_lines(clone), ledger_refs(world, remote)
    made = ok(world.tessr(clone, "system", "identity"), "created under the policy").out
    held = remote_identity(world, clone)
    assert HEX_40.fullmatch(made) and held == made.strip(), (made, held)
    assert moves_lines(clone) == lines and ledger_refs(world, remote) == ledgers, (lines, moves_lines(clone))
    before = world.remote_refs(remote, "refs/")
    assert ok(world.tessr(clone, "system", "identity"), "again").out == made
    assert world.remote_refs(remote, "refs/") == before, "a later run pushed something"


def ledger_refs(world, remote: Path) -> dict[str, str]:
    """Every ref of `remote` under `refs/tessera/` but the fingerprint's."""
    return {ref: value for ref, value in world.remote_refs(remote).items() if ref != REF}


def test_adr30_2_1_local_mode_keeps_the_fingerprint_in_the_clone(world):
    repo = world.repo("local")
    write_lf(repo / "README.md", "# Project\n")
    world.commit_all(repo, "start")
    ok(world.tessr(repo, "init", "--defaults", "--preset", "decisions"), "init's draft")
    world.commit_all(repo, "Declare Tessera registries")
    ok(world.tessr(repo, "init"), "init")
    first = ok(world.tessr(repo, "system", "identity", "--json"), "system identity").json()
    assert first["created"] is True and world.git(repo, "rev-parse", REF) == first["identity"], first
    again = ok(world.tessr(repo, "system", "identity", "--json"), "system identity again").json()
    assert again == {**first, "created": False}, again


@pytest.mark.parametrize("shape", ["another tree", "a parent"])
def test_adr30_2_1_a_ref_that_names_no_fingerprint_commit_is_refused_and_left_as_it_is(world, shape):
    """A commit of the repository's history, and a commit whose tree is a fingerprint's and that has a parent."""
    clone, remote = cloned(world)
    head = world.git(clone, "rev-parse", "HEAD")
    planted = head if shape == "another tree" else fingerprint_commit(world, clone, "-p", head)
    world.git(clone, "push", "-q", "origin", f"{planted}:{REF}")
    refused = world.tessr(clone, "system", "identity")
    assert refused.code != 0 and refused.out == "" and "names no fingerprint commit" in refused.err, refused
    assert world.remote_refs(remote, REF) == {REF: planted}, "the run moved a ref it did not write"
