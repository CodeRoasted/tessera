"""AC-391 (ADR-26.2.25.6): `tessr status` shows the debt and how it moved since each file first became debt, derived from
the default branch's first-parent history and never stored."""

from __future__ import annotations

from pathlib import Path

from support.world import index_root, remove_tree
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "adoption"

[citations]
history = []

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
LISTS = "[citations]\nhistory = []\n"
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n\nThe first note.\n", "a.md": "See NOTE-9.\n",
         "b.md": "See NOTE-9.\n"}
CONFIG = ".tessera/registries.toml"


def landed(world, clone: Path, message: str, files: dict[str, str | None] = (), debt: list[str] | None = None) -> str:
    """One commit on main, pushed: `files` written (None removes one), `citations.debt` set to `debt` when given."""
    for path, text in dict(files).items():
        if text is None:
            world.git(clone, "rm", "-q", path)
        else:
            (clone / path).write_bytes(text.encode("utf-8"))
    if debt is not None:
        config = (clone / CONFIG).read_text("utf-8")
        at = config.index(LISTS) + len(LISTS)
        end = config.index("\n[", at)
        listed = "debt = [\n" + "".join(f'  "{path}",\n' for path in debt) + "]\n" if debt else ""
        (clone / CONFIG).write_bytes((config[:at] + listed + config[end:]).encode("utf-8"))
    commit = world.commit_all(clone, message).strip()
    world.git(clone, "push", "-q", "origin", "main")
    return commit


def history(world, name: str) -> tuple[Path, Path, list[str]]:
    """AC-391's first-parent history: commit 1 declares `notes`, `a.md` and `b.md` each citing `NOTE-9`; commit 2 lists
    `a.md`; commit 3 adds `b.md`; commit 4 writes a second `NOTE-9` in `a.md` and turns `b.md`'s into `NOTE-8`."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.git(clone, "push", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    commits = [world.git(clone, "rev-parse", "HEAD").strip()]
    commits.append(landed(world, clone, "a.md is debt", debt=["a.md"]))
    commits.append(landed(world, clone, "b.md is debt", debt=["a.md", "b.md"]))
    return remote, clone, commits


def status(world, clone: Path) -> tuple[str, dict]:
    text = world.tessr(clone, "status")
    assert text.code == 0, text.out + text.err
    return text.out, world.tessr(clone, "status", "--json").json()


def debt_line(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("debt:")]


def test_ac391_status_counts_the_debt_since_each_file_first_became_debt(world):
    remote, clone, commits = history(world, "adoption")
    out, _ = status(world, clone)
    assert debt_line(out) == ["debt: 2 findings in 2 files (+0 since adoption)"], out
    commits.append(landed(world, clone, "a.md grows, b.md cites NOTE-8", {"a.md": "See NOTE-9.\nAgain NOTE-9.\n",
                                                                          "b.md": "See NOTE-8.\n"}))
    out, payload = status(world, clone)
    assert debt_line(out) == ["debt: 3 findings in 2 files (+1 since adoption)"], out
    assert out.splitlines()[-1] == debt_line(out)[0], f"the debt line stands last, the fixture holding no notice: {out}"
    assert payload["debt"] == {"findings": 3, "files": 2, "since_adoption": 1, "commit": commits[3], "by_file": [
        {"path": "a.md", "findings": 2, "adopted": commits[1], "at_adoption": 1},
        {"path": "b.md", "findings": 1, "adopted": commits[2], "at_adoption": 1}]}, payload["debt"]
    remove_tree(index_root(clone))
    assert status(world, clone)[0] == out, "deleting the Derived index changes no byte"
    landed(world, clone, "a.md unlisted", debt=["b.md"])
    landed(world, clone, "a.md listed again", debt=["a.md", "b.md"])
    _, payload = status(world, clone)
    assert payload["debt"]["by_file"][0] == {"path": "a.md", "findings": 2, "adopted": commits[1], "at_adoption": 1}
    landed(world, clone, "a.md paid", {"a.md": "Nothing cited.\n"})
    assert debt_line(status(world, clone)[0]) == ["debt: 1 finding in 2 files (-1 since adoption)"]


def test_ac391_a_debt_file_moved_whole_keeps_its_adoption(world):
    _, clone, commits = history(world, "moved")
    world.git(clone, "mv", "a.md", "c.md")
    landed(world, clone, "a.md moved whole", debt=["b.md", "c.md"])
    _, payload = status(world, clone)
    assert payload["debt"]["by_file"] == [
        {"path": "b.md", "findings": 1, "adopted": commits[2], "at_adoption": 1},
        {"path": "c.md", "findings": 1, "adopted": commits[1], "at_adoption": 1}], payload["debt"]


def test_ac391_beyond_a_shallow_boundary_the_adoption_is_unknown(world):
    remote, clone, _ = history(world, "deep")
    landed(world, clone, "a.md grows", {"a.md": "See NOTE-9.\nAgain NOTE-9.\n"})
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "2", f"file://{remote}", str(shallow))
    world.git(shallow, "fetch", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    out, payload = status(world, shallow)
    assert debt_line(out) == ["debt: 3 findings in 2 files (since adoption: unknown for 2 files, beyond this "
                              "clone's history)"], out
    assert payload["debt"]["since_adoption"] is None, payload["debt"]


def test_ac391_no_debt_list_prints_no_debt_line(world):
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, "undebted")
    assert world.tessr(clone, "setup", "converge", "--json").code == 0
    out, payload = status(world, clone)
    assert debt_line(out) == [] and "debt" not in payload, out


def test_ac391_a_debt_file_moved_and_edited_is_debt_anew(world):
    _, clone, commits = history(world, "edited")
    world.git(clone, "mv", "a.md", "c.md")
    moved = landed(world, clone, "a.md moved and edited", {"c.md": "See NOTE-9.\nAnd NOTE-7.\n"}, debt=["b.md", "c.md"])
    _, payload = status(world, clone)
    assert payload["debt"]["by_file"][1] == {"path": "c.md", "findings": 2, "adopted": moved, "at_adoption": 2}, \
        payload["debt"]
