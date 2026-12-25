"""AC-355 and AC-338's horizon line (ADR-5.2, ADR-6.2, RUL-158, RUL-159.4): the first adoption reads its folder's
history from the horizon down, never behind it, and a number that history gave two documents across a gap is refused
`E-HISTORY-NUMBER`, a document restored after a gap being the same one."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import utc_day
from tessr.foundation.gitio import Git

REGISTRIES = """\
schema = 15

[project]
name = "numbers"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{PREFIX}-{n}-{title}.md"
"""
FETCH = ("+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",
         "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")
X = "# NOTE-7 — A\n\nThe first document that held seven.\n\nSee [the guide](guide.md).\n"
Y = "# NOTE-7 — B\n\nAnother document, written later.\n"


class Fixture:
    """The remote, a seeding clone that wrote the commits, and the commits by the number the criterion gives them."""

    def __init__(self, remote: Path, seeded: Path, commits: dict[int, str]):
        self.remote, self.seeded, self.commits = remote, seeded, commits

    def clone(self, world, name: str = "clone") -> Path:
        clone = world.clone(self.remote, name)
        world.git(clone, "fetch", "-q", "origin", *FETCH)
        return clone


def numbers(world, steps: list[tuple[dict[str, str], tuple[str, ...]]], horizon: int | None = None) -> Fixture:
    """`dec` declared and converged, then one commit per step, `(written, deleted)`, numbered from 1, pushed; with
    `horizon`, one more commit declaring `[horizon] start` at that numbered commit, pushed alone."""
    remote = world.seeded_remote(REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    commits: dict[int, str] = {}
    for number, (written, deleted) in enumerate(steps, start=1):
        for rel, text in written.items():
            (seeded / rel).parent.mkdir(parents=True, exist_ok=True)
            (seeded / rel).write_bytes(text.encode("utf-8"))
        for rel in deleted:
            world.git(seeded, "rm", "-q", rel)
        commits[number] = world.commit_all(seeded, f"commit {number}")
    if horizon is not None:
        world.write_config(seeded, REGISTRIES + f'\n[horizon]\nstart = "{commits[horizon]}"\n')
        commits[0] = world.commit_all(seeded, f"Move the horizon to {commits[horizon][:12]}")
    world.git(seeded, "push", "-q", "origin", "main")
    return Fixture(remote, seeded, commits)


def declare(world, repo: Path, horizon: str | None = None) -> None:
    """Stage the declaration of `notes`, keeping the horizon the default branch declares."""
    start = f'\n[horizon]\nstart = "{horizon}"\n' if horizon is not None else ""
    world.write_config(repo, REGISTRIES + start + NOTES)
    world.git(repo, "add", "-A")


def refusal(world, repo: Path, commits: dict[int, str], since: str = "the root") -> list[str]:
    """`E-HISTORY-NUMBER` of AC-355's fixture, as convergence prints it, and its `next:`."""
    return [f"tessr: error[E-HISTORY-NUMBER]: NOTE-7: docs/notes/NOTE-7-a.md stated 7 until commit {commits[2][:12]} "
            f"of {utc_day(world, repo, commits[2])} deleted it, and docs/notes/NOTE-7-b.md, another document, states it "
            f"from commit {commits[3][:12]} of {utc_day(world, repo, commits[3])}; expected one document per number in "
            f"the history from {since}, found two.",
            f"  next: move the horizon past the deletion: tessr setup horizon {commits[2]}"]


def errors_of(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(("tessr: error", "  next:"))]


ANOTHER = [({"docs/notes/NOTE-7-a.md": X}, ()), ({}, ("docs/notes/NOTE-7-a.md",)), ({"docs/notes/NOTE-7-b.md": Y}, ())]


def test_ac355_a_declaration_over_two_documents_of_one_number_is_refused_at_the_staged_check(world):
    fixture = numbers(world, ANOTHER)
    clone = fixture.clone(world)
    declare(world, clone)
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 2, judged.out + judged.err
    errors = judged.json()["errors"]
    assert [error["code"] for error in errors] == ["E-CHECK-LEDGER"], errors
    assert "NOTE-7" in errors[0]["found"] and "E-HISTORY-NUMBER" in errors[0]["found"], errors[0]
    assert errors[0]["next"] == f"move the horizon past the deletion: tessr setup horizon {fixture.commits[2]}", \
        errors[0]


def test_ac355_convergence_refuses_two_documents_of_one_number_and_writes_no_ledger(world):
    fixture = numbers(world, ANOTHER)
    declare(world, fixture.seeded)
    world.git(fixture.seeded, "commit", "-q", "-m", "declare notes")
    world.git(fixture.seeded, "push", "-q", "origin", "main")
    clone = fixture.clone(world, "converging")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 1, converged.out + converged.err
    assert errors_of(converged.err) == refusal(world, clone, fixture.commits), converged.err
    assert "refs/tessera/alloc/notes" not in world.remote_refs(fixture.remote), world.remote_refs(fixture.remote)


def landed_and_converged(world, fixture: Fixture, horizon: str | None = None) -> tuple[Path, object]:
    declare(world, fixture.seeded, horizon)
    world.git(fixture.seeded, "commit", "-q", "-m", "declare notes")
    world.git(fixture.seeded, "push", "-q", "origin", "main")
    clone = fixture.clone(world, "converging")
    return clone, world.tessr(clone, "setup", "converge", "--json")


def entries(world, fixture: Fixture) -> list[list[str]]:
    text = world.git(fixture.remote, "cat-file", "-p", "refs/tessera/alloc/notes:entries")
    return [line.split("\t") for line in text.splitlines()]


@pytest.mark.parametrize("restored", [X, X.replace("\n", "\r\n"), X.replace("guide.md", "handbook.md")],
                         ids=["same-bytes", "crlf", "one-link-destination"])
def test_ac355_the_same_document_restored_after_a_gap_is_one_identity(world, restored):
    fixture = numbers(world, [({"docs/notes/NOTE-7-a.md": X}, ()), ({}, ("docs/notes/NOTE-7-a.md",)),
                              ({"docs/notes/NOTE-7-a.md": restored}, ())])
    _, converged = landed_and_converged(world, fixture)
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1], row[2]) for row in rows] == [("7", "active", "NOTE-7-a.md")], rows


def test_ac355_the_same_document_restored_then_deleted_again_is_recorded_removed(world):
    fixture = numbers(world, [({"docs/notes/NOTE-7-a.md": X}, ()), ({}, ("docs/notes/NOTE-7-a.md",)),
                              ({"docs/notes/NOTE-7-a.md": X}, ()), ({}, ("docs/notes/NOTE-7-a.md",))])
    _, converged = landed_and_converged(world, fixture)
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1], row[2]) for row in rows] == [("7", "removed", "NOTE-7-a.md")], rows
    op = world.git(fixture.remote, "cat-file", "-p", "refs/tessera/alloc/notes:op")
    assert f"remove 7 {fixture.commits[4]}" in op.splitlines(), op


def test_ac355_a_rename_with_no_gap_is_one_identity(world):
    edited = X.replace("The first document", "The renamed document")
    fixture = numbers(world, [({"docs/notes/NOTE-7-a.md": X}, ()),
                              ({"docs/notes/NOTE-7-c.md": edited}, ("docs/notes/NOTE-7-a.md",))])
    _, converged = landed_and_converged(world, fixture)
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1], row[2]) for row in rows] == [("7", "active", "NOTE-7-c.md")], rows


def test_ac355_two_documents_both_deleted_are_still_refused(world):
    fixture = numbers(world, [*ANOTHER, ({}, ("docs/notes/NOTE-7-b.md",))])
    _, converged = landed_and_converged(world, fixture)
    assert converged.code == 1, converged.out + converged.err
    assert converged.json()["error"]["code"] == "E-HISTORY-NUMBER", converged.out
    assert "refs/tessera/alloc/notes" not in world.remote_refs(fixture.remote), world.remote_refs(fixture.remote)


def test_ac355_a_horizon_at_the_deletion_sees_the_later_document_alone(world):
    fixture = numbers(world, ANOTHER, horizon=2)
    _, converged = landed_and_converged(world, fixture, fixture.commits[2])
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1], row[2]) for row in rows] == [("7", "active", "NOTE-7-b.md")], rows


AC338 = [({f"docs/notes/NOTE-{n}-n.md": f"# NOTE-{n} — Note {n}\n\nBody {n}.\n" for n in (1, 2, 13)}, ()),
         ({}, ("docs/notes/NOTE-13-n.md",)),
         ({"docs/notes/NOTE-108-n.md": "# NOTE-108 — Note 108\n\nBody 108.\n"}, ()),
         ({}, ("docs/notes/NOTE-108-n.md",)),
         ({"README.md": "Drained NOTE-13.\n"}, ())]


def test_ac338_the_read_never_looks_behind_the_horizon(world):
    fixture = numbers(world, AC338, horizon=3)
    clone = fixture.clone(world)
    declare(world, clone, fixture.commits[3])
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1, judged.out + judged.err
    payload = judged.json()
    assert [(error["code"], error["found"], error["location"]) for error in payload["errors"]] == [
        ("E-CITE-UNKNOWN", "NOTE-13", "README.md:1:9")], \
        f"the commit declares notes, so its projection decides NOTE-13, deleted behind the horizon (RUL-175): {payload}"


def test_ac338_the_read_reads_no_tree_behind_the_horizon(world, monkeypatch, tmp_path):
    from tessr.engine.service import Service
    from tessr.registries.converge import stated_history
    from tessr.registries.index import DerivedIndex

    fixture = numbers(world, AC338, horizon=3)
    clone, converged = landed_and_converged(world, fixture, fixture.commits[3])
    assert converged.code == 0, converged.out + converged.err
    registry = Service(clone).desired().registries["notes"]
    spawned: list[tuple[str, ...]] = []
    real = Git.popen

    def popen(self, args, *rest):
        spawned.append(tuple(args))
        return real(self, args, *rest)

    monkeypatch.setattr(Git, "popen", popen)
    start = fixture.commits[3]
    git = Git(clone)
    read = stated_history(git, DerivedIndex(tmp_path / "index", through=(git,)), registry,
                          world.git(clone, "rev-parse", "origin/main"), start)
    monkeypatch.undo()
    assert sorted(read["removed"]) == [108] and sorted(read["present"]) == [1, 2], read
    located = [args for args in spawned if "--show-object-format" in args]
    assert len(located) <= 1, located
    spawned = [args for args in spawned if args not in located]  # where the object store lies, asked once (ADR-29.2.5)
    verbs = [next(arg for arg in args if not arg.startswith("-")) for args in spawned]
    assert verbs == ["merge-base", "ls-tree", "log", "cat-file"], spawned
    assert f"^{start}" in next(args for args in spawned if "log" in args), spawned
    behind = {fixture.commits[1], fixture.commits[2]}
    assert not [args for args in spawned if any(commit in arg for arg in args for commit in behind)], spawned
    world.tessr(clone, "system", "engine", "stop")


def test_ac338_with_the_horizon_at_commit_3_only_note_108_is_recorded_removed(world):
    fixture = numbers(world, AC338[:4], horizon=3)
    _, converged = landed_and_converged(world, fixture, fixture.commits[3])
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1]) for row in rows] == [("1", "active"), ("2", "active"), ("108", "removed")], rows


def test_ac338_with_the_horizon_at_commit_5_no_number_is_recorded_removed(world):
    fixture = numbers(world, AC338, horizon=5)
    _, converged = landed_and_converged(world, fixture, fixture.commits[5])
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1]) for row in rows] == [("1", "active"), ("2", "active")], rows


def test_ac355_the_next_run_as_printed_then_landed_lets_the_declaration_converge(world):
    from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded

    fixture = numbers(world, ANOTHER)
    clone = fixture.clone(world)
    declare(world, clone)
    refused = world.tessr(clone, "check", "--tree", "staged", "--json").json()["errors"][0]
    world.git(clone, "reset", "-q", "--hard")
    shim = world.root / "printed-bin"
    command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    command = refused["next"].split(": ", 1)[1]
    assert command == f"tessr setup horizon {fixture.commits[2]}", refused
    moved = run_bounded([git_shell("sh"), "-c", command], cwd=clone, env=env, capture_output=True, encoding="utf-8")
    assert moved.returncode == 0, moved.stdout + moved.stderr
    landing = moved.stdout.splitlines()[-1][len("next: "):]
    landed = run_bounded([git_shell("sh"), "-c", landing], cwd=clone, env=env, capture_output=True, encoding="utf-8")
    assert landed.returncode == 0, landed.stdout + landed.stderr
    assert world.tessr(clone, "setup", "converge").code == 0
    declare(world, clone, fixture.commits[2])
    judged = world.tessr(clone, "check", "--tree", "staged")
    assert judged.code == 0, judged.out + judged.err
    world.git(clone, "commit", "-q", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    rows = entries(world, fixture)
    assert [(row[0], row[1], row[2]) for row in rows] == [("7", "active", "NOTE-7-b.md")], rows
