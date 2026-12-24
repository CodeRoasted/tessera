"""An unedited text is never refused for `cited_from` (ADR-21.2, AC-180): where blame leaves a Citation refused, the
file that holds it, or its row of a File registry, passes when the baseline's tree held it whole, apart from line
endings and what is blank at its end.

P holds NOTE-1 and three texts that each cite it on one line: `docs/pages/a.md`, an Entry of `pages`; `docs/free.md`, in
no Registry; and JOB-1, a row of `docs/jobs.md` shorter than JOB-2 below it. B declares `enforce = "new"` and a
`cited_from` that admits none of them. Every act lands on `main`, and each request is asked of a `Service` built for it."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from support.world import REPO, SRC, local_repo_with, run_bounded
from tessr.engine.service import Service

REGISTRIES = """\
schema = 15

[project]
name = "unedited"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.pages]
prefix = "PAGE"
title = "Pages"
counter_start = 1

[registries.pages.storage]
kind = "directory"
path = "docs/pages"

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
"""
SHAPE = """
[registries.notes.shape]
enforce = "%s"
cited_from = ["notes"]
"""
PAGE, PAGE_HELD, FREE, HELD, COPY, LATER, JOBS = (
    "docs/pages/a.md", "docs/pages/held.md", "docs/free.md", "docs/held.md", "docs/copy.md", "docs/later.md",
    "docs/jobs.md")
PAGE_TEXT = "# Harbour\n\nThe porter leans on NOTE-1 at dusk.\n\nThe gate opens at high water.\n"
FREE_TEXT = "# Lanterns\n\nEvery lantern follows NOTE-1 in winter.\n\nOil is counted on Mondays.\n"
JOB_1 = "## JOB-1 — Sweep\n\nSweep the quay as NOTE-1 says.\n"
JOB_2 = ("## JOB-2 — Paint\n\nPaint the long rail in the dry month.\nTwo coats, a day between them.\n"
         "The brushes are kept in the loft.\nNobody walks there before noon.\n")
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — Keys\n\nOne key, one hand.\n", PAGE: PAGE_TEXT, FREE: FREE_TEXT,
         PAGE_HELD: "# Ferry\n\nThe ferry is out of service.\n", HELD: "# Ropes\n\nRopes are coiled by hand.\n",
         JOBS: f"# Jobs\n\n{JOB_1}\n{JOB_2}"}
WORDS = {"leans": "relies", "follows": "obeys", "Sweep the quay": "Brush the quay"}
"""One word of each citing line, and the word put in its place."""


def reworded(text: str) -> str:
    found = [word for word in WORDS if word in text]
    assert len(found) == 1 and text.count(found[0]) == 1, (found, text)
    out = text.replace(found[0], WORDS[found[0]])
    changed = [line for line, was in zip(out.split("\n"), text.split("\n")) if line != was]
    assert len(changed) == 1 and "NOTE-1" in changed[0], changed
    return out


FORMS = {"as-it-was": lambda text: text, "crlf": lambda text: text.replace("\n", "\r\n"),
         "two-blank-lines-more": lambda text: text + "\n\n"}


def _built(builder, name: str) -> Path:
    repo = local_repo_with(builder, FILES, registries=REGISTRIES, name="clone")
    service = Service(repo)
    service.begin_operation()
    service.adopt([PAGE], False)
    builder.git(repo, "commit", "-q", "--allow-empty", "-m", "P")
    builder.write_config(repo, REGISTRIES + SHAPE % "new", remote="")
    builder.commit_all(repo, "B: who may cite the notes, on new entries")
    builder.stop_all()
    root = builder.root / name
    shutil.move(repo, root)
    builder.clones.remove(repo)
    return root


class Clone:
    """The repository at B, on `main`."""

    def __init__(self, world, name: str = "unedited"):
        self.world = world
        self.repo: Path = world.from_template(name, "cite-from-unedited", _built)
        assert self.refused() == [] and self.counted() == 3, "at B each of the three is grandfathered"

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *args: str) -> str:
        return self.world.git(self.repo, *args)

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def write(self, path: str, text: str) -> None:
        (self.repo / path).write_bytes(text.encode("utf-8"))

    def land(self, path: str, text: str) -> None:
        self.write(path, text)
        self.commit(f"{path} written")

    def errors(self, tree: str = "default") -> list[dict]:
        return self.service.check(tree, False, None)["errors"]

    def refused(self) -> list[str]:
        """Where `check --tree default` gives `E-CITE-FROM`, by file."""
        errors = self.errors()
        assert not [error for error in errors if error["code"] == "E-ENTRY-UNBOUND"], errors
        return [error["location"].split(":")[0] for error in errors if error["code"] == "E-CITE-FROM"]

    def counted(self) -> int:
        """The Citations that the notice of `notes` in `tessr status` counts."""
        notice, = [notice for notice in self.service.status()["notices"] if notice["kind"] == "shape"]
        assert notice["registry"] == "notes", notice
        found = [finding for finding in notice["findings"] if finding["code"] == "E-CITE-FROM"]
        assert len(found) == notice["refused"]["citations"], notice
        return len(found)

    def enforced_on_all(self) -> None:
        self.world.write_config(self.repo, REGISTRIES + SHAPE % "all", remote="")
        self.commit("the shape, on every entry")


# -- The acts --------------------------------------------------------------------------------------------------------

def page_moved(how: str):
    """`docs/pages/a.md` moved on a branch to the name of a page that the branch deleted first, with the line that
    `tessr sync` writes, landed by `how`."""
    def act(clone: Clone, form) -> str:
        clone.git("checkout", "-q", "-b", "work")
        clone.git("rm", "-q", PAGE_HELD)
        clone.commit("held.md deleted")
        clone.git("mv", PAGE, PAGE_HELD)
        clone.commit("a.md moved to its name")
        if form(PAGE_TEXT) != PAGE_TEXT:
            clone.land(PAGE_HELD, form(PAGE_TEXT))
        clone.service.sync()
        moves = (clone.repo / ".tessera/moves").read_text("utf-8")
        assert moves == f"relink\tPAGE-1\t{PAGE_HELD}\n", moves
        clone.commit("what sync wrote")
        clone.git("checkout", "-q", "main")
        clone.land("docs/beside.md", "# Beside\n")
        if how == "rebase":
            clone.git("checkout", "-q", "work")
            clone.git("rebase", "-q", "main")
            clone.git("checkout", "-q", "main")
            clone.git("merge", "-q", "--ff-only", "work")
        elif how == "squash":
            clone.git("merge", "-q", "--squash", "work")
            clone.commit("work, squashed")
        else:
            clone.git("merge", "-q", "--no-ff", "--no-edit", "work")
        return PAGE_HELD

    act.__name__ = f"page-moved-{how}"
    return act


def put_back(clone: Clone, form) -> str:
    clone.git("rm", "-q", PAGE)
    clone.commit("a.md deleted")
    clone.land(PAGE, form(PAGE_TEXT))
    return PAGE


def row_moved(clone: Clone, form) -> str:
    clone.land(JOBS, f"# Jobs\n\n{JOB_2}\n{form(JOB_1)}")
    return JOBS


def free_onto_held(clone: Clone, form) -> str:
    clone.git("mv", "-f", FREE, HELD)
    clone.land(HELD, form(FREE_TEXT))
    return HELD


def copied(clone: Clone, form) -> str:
    clone.land(COPY, form(FREE_TEXT))
    return COPY


SQUASHED = page_moved("squash")
MOVES = [page_moved("merge"), SQUASHED, page_moved("rebase"), put_back, row_moved, free_onto_held, copied]
UNEDITED = [*((act, "as-it-was") for act in MOVES),
            *((act, form) for act in (SQUASHED, copied) for form in ("crlf", "two-blank-lines-more"))]


def named(value) -> str:
    return value if isinstance(value, str) else value.__name__


@pytest.mark.parametrize("act, form", UNEDITED, ids=named)
def test_a_text_the_baseline_held_is_not_refused_is_counted_and_is_refused_once_the_shape_holds_for_all(world, act, form):
    # refs: AC-180
    clone = Clone(world)
    path = act(clone, FORMS[form])
    assert clone.refused() == []
    count = 4 if act is copied else 3
    assert clone.counted() == count
    clone.enforced_on_all()
    found = clone.refused()
    assert len(found) == count and path in found, found


@pytest.mark.parametrize("act", [SQUASHED, put_back, row_moved, free_onto_held, copied], ids=named)
def test_with_one_word_changed_on_the_line_that_cites_it_is_refused(world, act):
    # refs: AC-180
    clone = Clone(world)
    path = act(clone, reworded)
    assert clone.refused() == [path]


def test_the_line_alone_copied_into_another_file_is_refused(world):
    # refs: AC-180
    clone = Clone(world)
    line, = [line for line in FREE_TEXT.split("\n") if "NOTE-1" in line]
    clone.land(HELD, FILES[HELD] + f"\n{line}\n")
    assert clone.refused() == [HELD]


def test_a_page_first_written_after_the_baseline_then_deleted_and_put_back_is_refused(world):
    # refs: AC-180
    clone = Clone(world)
    text = "# Tides\n\nThe tide table quotes NOTE-1 twice a year.\n"
    clone.land(LATER, text)
    assert clone.refused() == [LATER]
    clone.git("rm", "-q", LATER)
    clone.commit("later.md deleted")
    assert clone.refused() == []
    clone.land(LATER, text)
    assert clone.refused() == [LATER]


def test_a_row_copied_within_its_file_is_refused_as_a_row_of_the_same_id(world):
    # refs: AC-180
    clone = Clone(world)
    clone.land(JOBS, f"{FILES[JOBS]}\n{JOB_1}")
    found = [error for error in clone.errors() if error["code"] == "E-FORM-ROWS"]
    assert found and all(error["location"].startswith(f"{JOBS}:") for error in found), clone.errors()


# -- What it costs ---------------------------------------------------------------------------------------------------

BEFORE = {"check-staged-cold": 20, "check-staged-warm1": 20, "check-staged-warm": 20, "check-worktree-cold": 23,
          "check-worktree-warm1": 20, "check-worktree-warm": 20}
"""The git processes each pass of `check` started on the tree below in the build before the rule, 9f97e79c."""


@pytest.mark.reads_repository
def test_where_blame_leaves_no_citation_refused_check_starts_no_git_process_more(world):
    # refs: AC-180
    """`docs/free.md` is edited on a line that cites nothing, staged: its Citation is asked of blame, which spares it."""
    clone = Clone(world)
    clone.write(FREE, FREE_TEXT.replace("Mondays", "Fridays"))
    clone.git("add", "-A")
    assert "E-CITE-FROM" not in [error["code"] for error in clone.errors("staged")]
    out = world.root / "census"
    ran = run_bounded([sys.executable, str(REPO / "tools/measure/request_census.py"), str(clone.repo), "--src", str(SRC),
                       "--out", str(out), "--address", "NOTE-1"], cwd=world.root, env=world.env, capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8")
    found = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    counts = {key: sum(found[key]["by_subcommand"].values()) for key in BEFORE}
    assert {key: number for key, number in counts.items() if number > BEFORE[key]} == {}, counts
