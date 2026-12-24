"""What of the baseline's tree a text is compared with, when blame leaves its Citation refused (ADR-21.2, AC-180): every
file it held, at any path and of any name, however many it held; each row where the baseline declared it; and the tree
of the cited Registry's own baseline, never one behind the Horizon.

P holds NOTE-1 and texts that each cite it on one line; B declares `enforce = "new"` and a `cited_from` that admits none
of them. A copy holds two blank lines more than its text, so no blob says that they are the same. Every act lands on
`main`, and each request is asked of a `Service` built for it."""

from __future__ import annotations

import hashlib
import shutil
from itertools import count
from pathlib import Path

import pytest

from support.world import local_repo_with
from tessr.citations.held import FILES_READ
from tessr.engine.service import Service

REGISTRIES = """\
schema = 15

[project]
name = "held"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.jobs]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/jobs.md"

[registries.jobs.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.items]
prefix = "ITEM"
title = "Items"
counter_start = 1

[registries.items.storage]
kind = "file"
path = "docs/items.md"

[registries.items.rows]
on = "table"
column = "ID"
key = "id"
title_column = "Title"
"""
SHAPE = """
[registries.notes.shape]
enforce = "new"
cited_from = ["notes"]
"""
FREE, GUIDE, PLAIN, JOBS, WORK, ITEMS = (
    "docs/free.md", "guide/lamps.md", "docs/tides.txt", "docs/jobs.md", "docs/work.md", "docs/items.md")
JOB_1 = "## JOB-1 — Sweep\n\nSweep the quay as NOTE-1 says.\n"
JOB_2 = ("## JOB-2 — Paint\n\nPaint the long rail in the dry month.\nTwo coats, a day between them.\n"
         "The brushes are kept in the loft.\nNobody walks there before noon.\n")
ITEM_1, ITEM_2, ITEM_3 = "| ITEM-1 | Rope, as NOTE-1 says |\n", "| ITEM-2 | Tar |\n", "| ITEM-3 | Two old oars |\n"
TABLE = "# Items\n\n| ID | Title |\n|---|---|\n"
NOTE = {"docs/notes/NOTE-1.md": "# NOTE-1 — Keys\n\nOne key, one hand.\n"}
FILES = {**NOTE, FREE: "# Lanterns\n\nEvery lantern follows NOTE-1 in winter.\n",
         GUIDE: "# Lamps\n\nA lamp is lit as NOTE-1 asks.\n", PLAIN: "The tide table quotes NOTE-1 twice a year.\n",
         JOBS: f"# Jobs\n\n{JOB_1}\n{JOB_2}", ITEMS: TABLE + ITEM_1 + ITEM_2 + ITEM_3}
LATER_TEXT = "# Ferry\n\nThe ferry leaves when NOTE-1 allows.\n"


def _built(builder, name: str) -> Path:
    repo = local_repo_with(builder, FILES, registries=REGISTRIES, name="clone")
    builder.write_config(repo, REGISTRIES + SHAPE, remote="")
    builder.commit_all(repo, "B: who may cite the notes, on new entries")
    builder.stop_all()
    root = builder.root / name
    shutil.move(repo, root)
    builder.clones.remove(repo)
    return root


class Clone:
    """A repository at B, on `main`."""

    def __init__(self, world, repo: Path | None = None):
        self.world = world
        self.repo = repo or world.from_template("held", "cite-from-held", _built)
        assert self.refused() == [], "at B every text is grandfathered"

    def commit(self, message: str) -> str:
        return self.world.commit_all(self.repo, message)

    def land(self, path: str, text: str) -> None:
        (self.repo / path).parent.mkdir(exist_ok=True)
        (self.repo / path).write_bytes(text.encode("utf-8"))
        self.commit(f"{path} written")

    def delete(self, path: str) -> None:
        self.world.git(self.repo, "rm", "-q", path)
        self.commit(f"{path} deleted")

    def declare(self, registries: str) -> None:
        self.world.write_config(self.repo, registries, remote="")
        self.commit("the configuration changed")

    def refused(self) -> list[str]:
        """Where `check --tree default` gives `E-CITE-FROM`, by file; it gives no other finding."""
        service = Service(self.repo)
        service.begin_operation()
        errors = service.check("default", False, None)["errors"]
        assert {error["code"] for error in errors} <= {"E-CITE-FROM"}, errors
        return [error["location"].split(":")[0] for error in errors]


# -- The files -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("path, copy", [(GUIDE, "guide/copy.md"), (PLAIN, "docs/copy.txt")],
                         ids=["outside-docs", "no-markdown"])
def test_a_copy_of_a_text_the_baseline_held_is_not_refused_wherever_it_stood_and_whatever_its_name(world, path, copy):
    # refs: AC-180
    clone = Clone(world)
    clone.land(copy, FILES[path] + "\n\n")
    assert clone.refused() == []
    clone.land(copy, FILES[path].replace("NOTE-1", "only NOTE-1") + "\n\n")
    assert clone.refused() == [copy]


def test_a_copy_is_not_refused_when_its_text_is_the_last_of_more_files_than_are_read_at_once(world):
    # refs: AC-180
    """The text's file stands last in B's tree by its path and by its blob id, behind `FILES_READ` others."""
    text = next(text for n in count() if hashlib.sha1(b"blob %d\0" % len(
        text := f"# Berth {n}\n\nBerth {n} is let as NOTE-1 says.\n") + text.encode()).hexdigest() > "fff")
    last = "zone/last.md"
    repo = local_repo_with(world, {**NOTE, JOBS: "# Jobs\n", ITEMS: TABLE, last: text,
                                   **{f"docs/berths/{n}.txt": f"{n}\n" for n in range(FILES_READ)}},
                           registries=REGISTRIES)
    held = [line.split() for line in world.git(repo, "ls-tree", "-r", "HEAD").splitlines()]
    assert len({blob for _, _, blob, _ in held}) > FILES_READ
    assert max(held, key=lambda line: line[2])[3] == max(line[3] for line in held) == last
    world.write_config(repo, REGISTRIES + SHAPE, remote="")
    world.commit_all(repo, "B: who may cite the notes, on new entries")
    clone = Clone(world, repo)
    clone.land("docs/copy.md", text + "\n\n")
    assert clone.refused() == []


# -- The rows --------------------------------------------------------------------------------------------------------

def test_a_row_of_a_table_moved_in_its_file_is_not_refused(world):
    # refs: AC-180
    clone = Clone(world)
    clone.land(ITEMS, TABLE + ITEM_2 + ITEM_3 + ITEM_1)
    assert clone.refused() == []
    clone.land(ITEMS, TABLE + ITEM_2 + ITEM_3 + ITEM_1.replace("says", "tells"))
    assert clone.refused() == [ITEMS]


def test_a_row_moved_in_its_file_is_not_refused_when_its_registry_has_another_file_than_at_the_baseline(world):
    # refs: AC-180
    clone = Clone(world)
    clone.world.git(clone.repo, "mv", JOBS, WORK)
    (clone.repo / WORK).write_bytes(f"# Jobs\n\n{JOB_2}\n{JOB_1}".encode("utf-8"))
    clone.declare(REGISTRIES.replace(JOBS, WORK) + SHAPE)
    assert clone.refused() == []
    clone.land(WORK, f"# Jobs\n\n{JOB_2}\n{JOB_1.replace('says', 'tells')}")
    assert clone.refused() == [WORK]


# -- The baseline ----------------------------------------------------------------------------------------------------

def test_a_copy_of_a_text_written_after_the_baseline_passes_once_the_baseline_has_moved_past_it(world):
    # refs: AC-180
    """The first baseline's texts were read, by the check that refuses the copy, before the second's are."""
    clone = Clone(world)
    clone.land("docs/later.md", LATER_TEXT)
    clone.land("docs/copy.md", LATER_TEXT + "\n\n")
    assert clone.refused() == ["docs/copy.md", "docs/later.md"]
    clone.delete("docs/copy.md")
    clone.declare(REGISTRIES)
    clone.declare(REGISTRIES + SHAPE)
    clone.land("docs/copy.md", LATER_TEXT + "\n\n")
    assert clone.refused() == []


def test_the_horizon_stands_for_a_baseline_behind_it(world):
    # refs: AC-180
    """At the Horizon `docs/later.md`, written after B, stands, and `docs/free.md`, which B held, is gone."""
    clone = Clone(world)
    clone.delete(FREE)
    clone.land("docs/later.md", LATER_TEXT)
    assert clone.refused() == ["docs/later.md"]
    start = clone.world.git(clone.repo, "rev-parse", "HEAD")
    clone.declare(REGISTRIES + SHAPE + f'\n[horizon]\nstart = "{start}"\n')
    clone.land("docs/copy.md", LATER_TEXT + "\n\n")
    assert clone.refused() == []
    clone.land(FREE, FILES[FREE])
    assert clone.refused() == [FREE]
