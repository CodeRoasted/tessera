"""AC-614 (ADR-8.2, ADR-26.2.24.7): a finding of a cap offers its shortening and the cap raised, in a tree of no bump
and while a schema bump waits to land, since the bump carries either repair.

`SPEC-1`, over every cap at the shape's baseline, grew after it: from 22 to 24 lines, its section `Limits` from 16 to 18,
and one more section. `SPEC-2` is new, and over its caps. The Default branch is at schema 14 by git alone, as another
build commits it: this one granted `SPEC-2` before that commit."""

from __future__ import annotations

import re
from dataclasses import dataclass

import pytest

from support.upgrade import CONFIG, MODES, SPEC, TOOL, Repository, at_schema, clean, printed, repository

BOTH = pytest.mark.parametrize("mode", MODES)
SPEC_2 = "docs/spec/SPEC-2.md"
OLD_SCHEMA = 14
HEAD = "# SPEC-1 — Spec\n\n## 1. Errors\n\nThe errors it raises.\n\n## 2. Limits\n\n"
OLD = HEAD + "".join(f"Limit {n:02} of it.\n" for n in range(14))
GROWN = HEAD + "".join(f"Limit {n:02} of it.\n" for n in range(16))
MORE = GROWN + "\n## 3. More\n\nOne.\n"
assert (len(OLD.splitlines()), len(GROWN.splitlines())) == (22, 24)
SECTION = OLD[OLD.index("## 2. Limits"):].rstrip("\n")
SHAPE = '\n[registries.spec.shape]\nenforce = "new"\n'
LIMITS = '\n[[registries.spec.shape.sections]]\ntitle = "Limits"\nrequired = false\n'
TABLE = "in [registries.spec.shape]"


def size(text: str) -> int:
    """The bytes a cap counts of `text` (AC-592): each line without its line ending, and one byte between two."""
    return len(text.rstrip("\n").encode())


@dataclass(frozen=True)
class Cap:
    """One cap: its declaration, SPEC-1 past it, its finding's code, the shortening it offers, and what follows that, empty
    for the cap whose line never names a key."""

    shape: str
    grown: str
    code: str
    shorten: str
    raised: str

    @property
    def both(self) -> list[tuple[str, str]]:
        return [(self.code, self.shorten + self.raised)]


CAPS = {
    "max_lines": Cap(SHAPE + "max_lines = 12\n", GROWN, "E-SHAPE-LINES", "shorten SPEC-1 back to 22 lines or fewer",
                     f", or raise max_lines {TABLE}"),
    "max_bytes": Cap(SHAPE + "max_bytes = 100\n", GROWN, "E-SHAPE-BYTES",
                     f"shorten SPEC-1 back to {size(OLD)} bytes or fewer", f", or raise max_bytes {TABLE}"),
    "max_sections": Cap(SHAPE + "max_sections = 1\n", MORE, "E-SHAPE-SECTIONS",
                        "shorten SPEC-1 back to 2 direct child sections or fewer", f", or raise max_sections {TABLE}"),
    "section-max_lines": Cap(SHAPE + LIMITS + "max_lines = 5\n", GROWN, "E-SHAPE-LINES",
                             "shorten Limits back to 16 lines or fewer", f", or raise its max_lines {TABLE}"),
    "section-max_bytes": Cap(SHAPE + LIMITS + "max_bytes = 50\n", GROWN, "E-SHAPE-BYTES",
                             f"shorten Limits back to {size(SECTION)} bytes or fewer",
                             f", or raise its max_bytes {TABLE}"),
    "section_max_bytes": Cap(SHAPE + "section_max_bytes = 50\n", GROWN, "E-SHAPE-BYTES",
                             'shorten "2. Limits" and the text under it to at most 50 bytes', ""),
}
EACH_CAP = pytest.mark.parametrize("cap", CAPS.values(), ids=CAPS)


def grown(world, mode: str, cap: Cap, schema: int = OLD_SCHEMA) -> Repository:
    """The Default branch at `schema`: SPEC-1 of 22 lines, then the shape, then SPEC-1 grown; `bump` checked out."""
    repo = repository(world, mode, TOOL)
    repo.commit({SPEC: OLD}, "SPEC-1 of 22 lines")
    repo.commit({CONFIG: repo.read(CONFIG) + cap.shape}, "the shape, on new entries")
    repo.commit({SPEC: cap.grown}, "SPEC-1 grows")
    if schema != TOOL:
        repo.commit({CONFIG: at_schema(repo.read(CONFIG), schema)}, f"the Default branch at schema {schema}")
    repo.git("switch", "-q", "-c", "bump")
    return repo


def nexts(payload: dict) -> list[tuple[str, str]]:
    """Each finding's code and `next:`: of the working tree, those a commit would refuse too."""
    return sorted((error["code"], error["next"]) for error in payload["errors"] + payload.get("unfinished", []))


@BOTH
@EACH_CAP
def test_while_the_bump_waits_a_cap_offers_its_two_ways_in_every_tree_and_shortened_the_bump_lands(world, mode, cap):
    # refs: AC-614
    repo = grown(world, mode, cap)
    both = cap.both
    repo.write({CONFIG: at_schema(repo.read(CONFIG), TOOL)})
    assert nexts(repo.check()) == both, "the bump in the working tree"
    repo.git("add", "-A")
    assert nexts(repo.check("--tree", "staged")) == both, "the bump staged"
    # `--changed` and the hook judge what the change touches: a finding the Default branch holds already is not theirs.
    repo.write({SPEC: cap.grown.replace("Limit 00 of it.", "Limit 00 of it, whole.")})
    assert nexts(repo.check("--changed")) == both, "the bump in the working tree, --changed"
    repo.git("add", "-A")
    assert nexts(repo.check("--tree", "staged", "--changed")) == both, "the bump staged, --changed"
    hooked = repo.hooked()
    assert hooked.returncode != 0 and [(code, said) for code, _, said in printed(hooked)] == both, hooked.stderr
    # Followed as printed: SPEC-1 back to its size, in the bump's own commit.
    repo.stage({SPEC: OLD})
    repo.passes_hook()
    clean(repo.check("--tree", "HEAD"), "the bump on its branch")
    repo.land("bump")
    clean(repo.check("--tree", "default"), "the bump landed")


@BOTH
@EACH_CAP
def test_a_bump_committed_with_the_grown_entry_offers_the_two_ways_before_and_after_it_lands(world, mode, cap):
    # refs: AC-614
    repo = grown(world, mode, cap)
    repo.stage_bump()
    repo.commit({}, "the one-line bump")
    both = cap.both
    assert nexts(repo.check("--tree", "HEAD")) == both, "the bump committed on a branch"
    assert nexts(repo.check()) == both, "the working tree of that branch"
    repo.land("bump")
    assert nexts(repo.check("--tree", "default")) == both, "the bump landed"
    assert nexts(repo.check()) == both, "the working tree once the bump has landed"


@BOTH
@EACH_CAP
def test_control_a_tree_of_no_bump_keeps_both_ways(world, mode, cap):
    # refs: AC-614
    repo = grown(world, mode, cap, TOOL)
    both = cap.both
    assert nexts(repo.check("--tree", "HEAD")) == both
    repo.stage({"src/y.py": "y = 1\n"})
    assert nexts(repo.check("--tree", "staged")) == both


@BOTH
@pytest.mark.parametrize("cap", [cap for cap in CAPS.values() if cap.raised], ids=[name for name, cap in CAPS.items() if cap.raised])
def test_the_bump_carries_the_cap_raised_as_its_line_says_and_lands(world, mode, cap):
    # refs: AC-614, AC-draft-2b4b1f-1
    repo = grown(world, mode, cap)
    bumped = at_schema(repo.read(CONFIG), TOOL)
    raised = re.sub(r"(max_\w+) = \d+", r"\1 = 900", bumped)
    assert raised != bumped
    repo.stage({CONFIG: raised})
    assert [part["key"] for part in repo.check("--tree", "staged")["configuration"]["loosens"]] == ["registries.spec.shape"]
    repo.passes_hook()
    clean(repo.check("--tree", "HEAD"), "the bump on its branch")
    repo.land("bump")
    clean(repo.check("--tree", "default"), "the bump landed")


NEW_CAP = SHAPE + "max_lines = 12\n"
NEW_BOTH = f"shorten SPEC-2, or raise max_lines {TABLE}"


@BOTH
def test_a_new_entry_over_its_cap_keeps_its_two_ways_while_the_bump_waits(world, mode):
    # refs: AC-614
    repo = repository(world, mode, TOOL)
    repo.commit({CONFIG: repo.read(CONFIG) + NEW_CAP}, "the shape, on new entries")
    minted = repo.tessr("mint", "spec", "Second")
    assert minted.code == 0 and (repo.path / SPEC_2).is_file(), minted.out + minted.err
    repo.commit({SPEC_2: OLD.replace("SPEC-1", "SPEC-2")}, "SPEC-2, over its cap")
    assert nexts(repo.check("--tree", "default")) == [("E-SHAPE-LINES", NEW_BOTH)], "a tree of no bump"
    repo.commit({CONFIG: at_schema(repo.read(CONFIG), OLD_SCHEMA)}, "the Default branch at schema 14")
    repo.git("switch", "-q", "-c", "bump")
    repo.stage_bump()
    assert nexts(repo.check("--tree", "staged")) == [("E-SHAPE-LINES", NEW_BOTH)]
    repo.commit({}, "the one-line bump")
    assert nexts(repo.check("--tree", "HEAD")) == [("E-SHAPE-LINES", NEW_BOTH)]
    repo.land("bump")
    assert nexts(repo.check("--tree", "default")) == [("E-SHAPE-LINES", NEW_BOTH)], "the bump landed"
