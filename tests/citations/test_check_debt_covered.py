"""AC-392 and AC-391 (ADR-8.2, ADR-7.2): every entry that `citations.debt` can hold, under every pattern that can cover it, in
one tree. A covered entry is no fault and counts nothing, its file there or gone; one that no pattern covers is stale where
its file holds no debt, never where its file could not be read whole, and `status` then says that it does not know."""

from __future__ import annotations

from itertools import product

from tessr.config.config import SCHEMA_VERSION

COVERS = {"none": (), "excluded": ("exclude",), "history": ("history",), "both": ("exclude", "history")}
TEXTS = {"holding": "See NOTE-9.\n", "paid": "Nothing cited.\n", "gone": None, "folder": None,
         "binary": "See NOTE-9.\n\0\n", "deep": "> " * 40 + "See NOTE-9.\n",
         "conflict": "<<<<<<< ours\nSee NOTE-9.\n=======\nSee NOTE-8.\n>>>>>>> theirs\n",
         "deep-clean": "> " * 40 + "Nothing cited.\n", "conflict-clean": "<<<<<<< ours\nOne.\n=======\nTwo.\n>>>>>>> theirs\n"}
"""What an entry names: a file and its text, no file, or a folder. `check` cannot read the last five whole: it reads nothing
of a binary file, and what it finds in the others, if anything, is debt all the same."""
STALE = {"paid": "a file with no such finding", "gone": "no such file", "folder": "a folder"}
UNREAD = {"binary": "E-CHECK-BINARY", "deep": "E-CHECK-DEPTH", "conflict": "E-CHECK-CONFLICT",
          "deep-clean": "E-CHECK-DEPTH", "conflict-clean": "E-CHECK-CONFLICT"}
ENTRIES = {f"{cover}/{kind}" + ("" if kind == "folder" else ".md"): (cover, kind) for cover, kind in product(COVERS, TEXTS)}


def patterns(key: str) -> str:
    return ", ".join(f'"{cover}/**"' for cover, keys in COVERS.items() if key in keys)


REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "covered"

[citations]
exclude = [{patterns("exclude")}]
history = [{patterns("history")}]
debt = [{", ".join(f'"{path}"' for path in sorted(ENTRIES))}]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def test_ac392_an_entry_that_a_pattern_covers_is_no_fault_and_counts_nothing_whatever_it_names(world):
    # refs: AC-392, AC-391
    files = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n"}
    for path, (_, kind) in ENTRIES.items():
        if kind == "folder":
            files[f"{path}/page.md"] = "Nothing cited.\n"
        elif TEXTS[kind] is not None:
            files[path] = TEXTS[kind]
    clone = world.clone(world.seeded_remote(REGISTRIES, files), "covered")
    assert world.tessr(clone, "setup", "converge").code == 0

    judged = world.tessr(clone, "check", "--tree", "default", "--json").json()
    stale = {error["message"].split(" is listed in ")[0]: error["found"] for error in judged["errors"]
             if error["code"] == "E-DEBT-STALE"}
    assert stale == {path: STALE[kind] for path, (cover, kind) in ENTRIES.items() if cover == "none" and kind in STALE}
    unread = {error["location"].split(":")[0]: error["code"] for error in judged["errors"]
              if error["code"].startswith("E-CHECK-")}
    assert unread.items() >= {(f"none/{kind}.md", code) for kind, code in UNREAD.items()}, "each is refused, by its own code"
    assert {item["location"].split(":")[0] for item in judged["debt"]} == {
        "none/holding.md", "none/deep.md", "none/conflict.md"}, judged["debt"]

    debt = world.tessr(clone, "status", "--json").json()["debt"]
    counts = {f"none/{kind}": None if kind in UNREAD else 0 for kind in TEXTS} | {"none/holding": 1}
    assert {item["path"].removesuffix(".md"): item["findings"] for item in debt["by_file"]} == counts, "never 0 where not read"
    assert (debt["judged"], debt["findings"], debt["files"]) == (True, None, len(counts)), debt
    assert ("debt: 1 finding in 4 files, findings unknown in 5 files (tessr check --tree default says why)"
            in world.tessr(clone, "status").out.splitlines())

    fixed = world.tessr(clone, "fix")
    left = (clone / ".tessera/registries.toml").read_text("utf-8")
    gone = [path for path in ENTRIES if f'"{path}"' not in left]
    assert gone == ["none/paid.md"], f"`tessr fix` deletes the paid entry alone\n{fixed.out}{fixed.err}"
