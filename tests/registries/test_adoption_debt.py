"""AC-391 (ADR-26.2.25.6): `tessr status` shows the debt and how it moved since each file first became debt, derived from
the default branch's first-parent history and never stored."""

from __future__ import annotations

from pathlib import Path

from support.check import offline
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
    assert payload["debt"] == {"judged": True, "findings": 3, "files": 2, "since_adoption": 1, "commit": commits[3],
                               "by_file": [
        {"path": "a.md", "findings": 2, "adopted": commits[1], "at_adoption": 1, "unknown": None},
        {"path": "b.md", "findings": 1, "adopted": commits[2], "at_adoption": 1, "unknown": None}]}, payload["debt"]
    remove_tree(index_root(clone))
    assert status(world, clone)[0] == out, "deleting the Derived index changes no byte"
    landed(world, clone, "a.md unlisted", debt=["b.md"])
    landed(world, clone, "a.md listed again", debt=["a.md", "b.md"])
    _, payload = status(world, clone)
    assert payload["debt"]["by_file"][0] == {"path": "a.md", "findings": 2, "adopted": commits[1], "at_adoption": 1,
                                             "unknown": None}
    landed(world, clone, "a.md paid", {"a.md": "Nothing cited.\n"})
    assert debt_line(status(world, clone)[0]) == ["debt: 1 finding in 2 files (-1 since adoption)"]


def test_ac391_a_debt_file_moved_whole_keeps_its_adoption(world):
    _, clone, commits = history(world, "moved")
    world.git(clone, "mv", "a.md", "c.md")
    landed(world, clone, "a.md moved whole", debt=["b.md", "c.md"])
    _, payload = status(world, clone)
    assert payload["debt"]["by_file"] == [
        {"path": "b.md", "findings": 1, "adopted": commits[2], "at_adoption": 1, "unknown": None},
        {"path": "c.md", "findings": 1, "adopted": commits[1], "at_adoption": 1, "unknown": None}], payload["debt"]


def test_a_debt_file_listed_behind_the_horizon_is_counted_since_the_horizon(world):
    # refs: AC-391, ADR-26.2.25.6
    _, clone, commits = history(world, "behind")
    grown = landed(world, clone, "a.md grows", {"a.md": "See NOTE-9.\nAgain NOTE-9.\n"})
    moved = world.tessr(clone, "setup", "horizon", grown)
    assert moved.code == 0, moved.out + moved.err
    landed(world, clone, "the horizon moves")
    out, payload = status(world, clone)
    assert [(item["path"], item["adopted"], item["at_adoption"]) for item in payload["debt"]["by_file"]] == \
        [("a.md", grown, 2), ("b.md", grown, 1)], (commits, payload["debt"])
    assert debt_line(out) == ["debt: 3 findings in 2 files (+0 since adoption)"], out


def test_a_debt_file_moved_then_unlisted_and_listed_again_keeps_its_first_adoption(world):
    # refs: AC-391, ADR-26.2.25.6
    _, clone, commits = history(world, "relisted")
    world.git(clone, "mv", "a.md", "c.md")
    landed(world, clone, "a.md moved whole", debt=["b.md", "c.md"])
    landed(world, clone, "c.md paid and unlisted", {"c.md": "Nothing cited.\n"}, debt=["b.md"])
    landed(world, clone, "c.md listed again", {"c.md": "See NOTE-9.\nAgain NOTE-9.\n"}, debt=["b.md", "c.md"])
    out, payload = status(world, clone)
    assert payload["debt"]["by_file"][1] == {"path": "c.md", "findings": 2, "adopted": commits[1], "at_adoption": 1,
                                             "unknown": None}, payload["debt"]
    assert debt_line(out) == ["debt: 3 findings in 2 files (+1 since adoption)"], out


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
    assert [(item["adopted"], item["at_adoption"], item["unknown"]) for item in payload["debt"]["by_file"]] == \
        [(None, None, "history")] * 2, payload["debt"]["by_file"]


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
    assert payload["debt"]["by_file"][1] == {"path": "c.md", "findings": 2, "adopted": moved, "at_adoption": 2,
                                             "unknown": None}, \
        payload["debt"]


# -- AC-391 as amended on 2026-12-08: a commit no check can judge counts nothing, and status says so ----------------

REFUSED_KEY = "refused_by_the_schema = true\n"
"""A key the schema refuses under `[project]`, so that `tessr check --tree <commit>` stops at C1 and judges no
citation."""
PROJECT = '[project]\nname = "adoption"\n'


def refused_adoption(world, name: str) -> tuple[Path, Path, list[str]]:
    """A first-parent history: commit 1 lists `b.md`; commit 2 lists `a.md` and `b.md`, its configuration also holding
    `REFUSED_KEY`; commit 3 removes the key; commit 4 grows `a.md` to two `NOTE-9` and turns `b.md`'s into `NOTE-8`."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.git(clone, "push", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    commits = [world.git(clone, "rev-parse", "HEAD").strip()]
    commits.append(landed(world, clone, "b.md is debt", debt=["b.md"]))
    config = (clone / CONFIG).read_text("utf-8")
    (clone / CONFIG).write_bytes(config.replace(PROJECT, PROJECT + REFUSED_KEY).encode("utf-8"))
    commits.append(landed(world, clone, "a.md and b.md are debt, beside a refused key", debt=["a.md", "b.md"]))
    config = (clone / CONFIG).read_text("utf-8")
    (clone / CONFIG).write_bytes(config.replace(REFUSED_KEY, "").encode("utf-8"))
    commits.append(landed(world, clone, "the refused key removed"))
    commits.append(landed(world, clone, "a.md grows, b.md cites NOTE-8", {"a.md": "See NOTE-9.\nAgain NOTE-9.\n",
                                                                          "b.md": "See NOTE-8.\n"}))
    judged = world.tessr(clone, "check", "--tree", commits[2], "--json").json()
    assert (judged["arms_run"], [error["code"] for error in judged["errors"]]) == (["C1"], ["E-CONFIG-SCHEMA"]), \
        f"the premise: check judges no citation of commit 2, its configuration refused at C1:\n{judged}"
    return remote, clone, commits


def test_ac391_an_adoption_commit_no_check_judges_has_no_count(world):
    _, clone, commits = refused_adoption(world, "refused")
    out, payload = status(world, clone)
    assert debt_line(out) == ["debt: 3 findings in 2 files (since adoption: unknown for 1 file, whose adoption commit "
                              "cannot be judged)"], out
    debt = payload["debt"]
    assert (debt["judged"], debt["findings"], debt["since_adoption"]) == (True, 3, None), debt
    assert debt["by_file"] == [
        {"path": "a.md", "findings": 2, "adopted": commits[2], "at_adoption": None, "unknown": "unjudged"},
        {"path": "b.md", "findings": 1, "adopted": commits[1], "at_adoption": 1, "unknown": None}], debt["by_file"]


def shallow_clone(world, remote: Path, name: str, depth: int) -> Path:
    clone = world.root / name
    world.git(world.root, "clone", "-q", "--depth", str(depth), f"file://{remote}", str(clone))
    world.git(clone, "fetch", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    return clone


def test_ac391_beyond_a_shallow_boundary_and_unjudged_each_cause_is_named(world):
    remote, _, _ = refused_adoption(world, "refused-deep")
    out, payload = status(world, shallow_clone(world, remote, "depth-2", 2))
    assert debt_line(out) == ["debt: 3 findings in 2 files (since adoption: unknown for 2 files, beyond this clone's "
                              "history)"], out
    assert [item["unknown"] for item in payload["debt"]["by_file"]] == ["history", "history"], payload["debt"]
    out, payload = status(world, shallow_clone(world, remote, "depth-4", 4))
    assert debt_line(out) == ["debt: 3 findings in 2 files (since adoption: unknown for 2 files: 1 beyond this "
                              "clone's history, 1 whose adoption commit cannot be judged)"], out
    assert [item["unknown"] for item in payload["debt"]["by_file"]] == ["unjudged", "history"], payload["debt"]


def test_ac391_a_default_branch_commit_no_check_judges_lists_the_files_alone(world):
    _, clone, _ = history(world, "unjudged")
    world.git(clone, "update-ref", "-d", "refs/tessera/fetched/origin/notes")
    with offline(world, clone):
        judged = world.tessr(clone, "check", "--tree", "default", "--json")
        out, payload = status(world, clone)
    codes = [error["code"] for error in judged.json()["errors"]]
    assert (judged.code, codes) == (2, ["E-CHECK-LEDGER"]), f"the premise: exit {judged.code}, {codes}"
    assert debt_line(out) == ["debt: 2 files listed, findings unknown (tessr check --tree default cannot judge the "
                              "default branch's commit)"], out
    debt = payload["debt"]
    assert (debt["judged"], debt["findings"], debt["since_adoption"]) == (False, None, None), debt
    assert [item["findings"] for item in debt["by_file"]] == [None, None], debt["by_file"]
    assert not [line for line in out.splitlines() if "since adoption" in line or " findings in " in line], \
        f"no count of findings nothing judged, no signed count:\n{out}"
