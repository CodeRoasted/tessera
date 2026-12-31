"""AC-391 (ADR-26.2.25.6): `tessr status` counts the debt of the default branch, and says so where no check can judge its
commit."""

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


def history(world, name: str) -> tuple[Path, Path]:
    """A remote and its clone, whose `main` declares `notes` and lists `a.md` and `b.md`, each citing `NOTE-9`."""
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.git(clone, "push", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    landed(world, clone, "a.md and b.md are debt", debt=["a.md", "b.md"])
    return remote, clone


def status(world, clone: Path) -> tuple[str, dict]:
    text = world.tessr(clone, "status")
    assert text.code == 0, text.out + text.err
    return text.out, world.tessr(clone, "status", "--json").json()


def debt_line(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("debt:")]


def test_ac391_status_counts_the_debt_of_the_default_branch(world):
    remote, clone = history(world, "adoption")
    out, _ = status(world, clone)
    assert debt_line(out) == ["debt: 2 findings in 2 files"], out
    grown = landed(world, clone, "a.md grows", {"a.md": "See NOTE-9.\nAgain NOTE-9.\n"})
    out, payload = status(world, clone)
    assert out.splitlines()[-1] == "debt: 3 findings in 2 files", f"it stands last, the fixture holding no notice: {out}"
    assert payload["debt"] == {"judged": True, "findings": 3, "files": 2, "commit": grown, "by_file": [
        {"path": "a.md", "findings": 2}, {"path": "b.md", "findings": 1}]}, payload["debt"]
    remove_tree(index_root(clone))
    assert status(world, clone)[0] == out, "deleting the Derived index changes no byte"
    assert debt_line(status(world, shallow_clone(world, remote, "shallow", 2))[0]) == ["debt: 3 findings in 2 files"]
    config = (clone / CONFIG).read_text("utf-8")
    (clone / CONFIG).write_bytes(config.replace("history = []", 'history = ["b.md"]').encode("utf-8"))
    landed(world, clone, "b.md is history")
    out, payload = status(world, clone)
    assert debt_line(out) == ["debt: 2 findings in 1 file"], out
    assert payload["debt"]["by_file"] == [{"path": "a.md", "findings": 2}], payload["debt"]


def test_ac391_a_file_not_read_whole_is_unknown_in_the_count_and_never_0(world):
    # refs: AC-391
    """`b.md`, then alone in the list, in each state that no check reads whole, and its count again once it is mended."""
    _, clone = history(world, "unread")
    unknown = "findings unknown in 1 file (tessr check --tree default says why)"
    for text in ("See NOTE-9.\n\0\n", "<<<<<<< ours\nSee NOTE-9.\n=======\nTwo.\n>>>>>>> theirs\n", "> " * 40 + "One.\n"):
        landed(world, clone, "b.md cannot be read whole", {"b.md": text}, debt=["a.md", "b.md"])
        out, payload = status(world, clone)
        assert debt_line(out) == [f"debt: 1 finding in 1 file, {unknown}"], out
        assert {**payload["debt"], "commit": None} == {
            "judged": True, "findings": None, "files": 2, "commit": None,
            "by_file": [{"path": "a.md", "findings": 1}, {"path": "b.md", "findings": None}]}, payload["debt"]
        landed(world, clone, "b.md alone", {"a.md": "Nothing.\n"}, debt=["b.md"])
        assert debt_line(status(world, clone)[0]) == [f"debt: {unknown}"], text
        landed(world, clone, "b.md mended", {"a.md": "See NOTE-9.\n", "b.md": "See NOTE-9 and NOTE-8.\n"})
        assert debt_line(status(world, clone)[0]) == ["debt: 2 findings in 1 file"], text


def test_ac391_no_debt_list_prints_no_debt_line(world):
    remote = world.seeded_remote(REGISTRIES, FILES)
    clone = world.clone(remote, "undebted")
    assert world.tessr(clone, "setup", "converge", "--json").code == 0
    out, payload = status(world, clone)
    assert debt_line(out) == [] and "debt" not in payload, out


def shallow_clone(world, remote: Path, name: str, depth: int) -> Path:
    clone = world.root / name
    world.git(world.root, "clone", "-q", "--depth", str(depth), f"file://{remote}", str(clone))
    world.git(clone, "fetch", "-q", "origin", "refs/tessera/*:refs/tessera/*")
    return clone


def test_ac391_a_default_branch_commit_no_check_judges_lists_the_files_alone(world):
    _, clone = history(world, "unjudged")
    world.unseen(clone, "notes")
    with offline(world, clone):
        judged = world.tessr(clone, "check", "--tree", "default", "--json")
        out, payload = status(world, clone)
    codes = [error["code"] for error in judged.json()["errors"]]
    assert (judged.code, codes) == (2, ["E-CHECK-LEDGER"]), f"the premise: exit {judged.code}, {codes}"
    assert debt_line(out) == ["debt: 2 files listed, findings unknown (tessr check --tree default cannot judge the "
                              "default branch's commit)"], out
    assert {**payload["debt"], "commit": None} == {"judged": False, "findings": None, "files": 2, "commit": None, "by_file": [
        {"path": "a.md", "findings": None}, {"path": "b.md", "findings": None}]}, payload["debt"]
