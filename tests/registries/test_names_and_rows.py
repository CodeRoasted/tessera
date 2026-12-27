"""Documents that change names, and rows alike that cite their sections (ADR-5.2, ADR-6.2): `tessr fix` writes each row at
the section it cited, and `check` asks nothing of a row that is right."""

from __future__ import annotations

import os
import shlex
import sys

import pytest

from support.exchanged import SECTIONED, Names, at, document, title_of
from support.world import write_lf
from tessr.foundation.errors import TesseraError

HOMES = {5: "old", 6: "other", 7: "last"}
PLAN = "docs/plan.md"
CITED = [(7, "Uses"), (5, "Limits"), (7, "Limits"), (5, "Uses"), (6, "Limits")]
"""The sections that the rows cite, in order: rows alike, but for the address."""
EXCHANGE = {"old": "last", "last": "old"}


class Rows:
    """A repository whose `docs/plan.md` cites sections by rows alike. What each row must say is written from here: where a
    section stands among those of its document."""

    def __init__(self, world):
        self.sections = {number: ["Rules", "Limits", "Uses"] for number in HOMES}
        self.homes, self.cited = dict(HOMES), list(CITED)
        self.names = Names(world, texts={name: self.text(number) for number, name in HOMES.items()}, registries=SECTIONED)
        self.git = self.names.git
        self.names.on_main(self.write, "the rows")
        self.git("checkout", "-q", "main")

    def text(self, number: int) -> str:
        return f"{document(number)}\n" + "\n".join(
            f"## {place}. {section} of {number}\n\n{section}, for {number} alone.\n"
            for place, section in enumerate(self.sections[number], 1))

    def right(self) -> str:
        return "# Plan\n\n" + "".join(f"- DEC-{number}.{self.sections[number].index(section) + 1}\n"
                                      for number, section in self.cited)

    def write(self) -> None:
        write_lf(self.names.repo / PLAN, self.right())
        self.git("add", "-A")

    def plan(self) -> str:
        return self.names.text(PLAN)

    def opens_with(self, number: int, section: str) -> None:
        """A new first section in the document of `number`, so each other one moves; then `tessr fix`."""
        self.sections[number].insert(0, section)
        self.names.write(self.homes[number], self.text(number))
        self.git("add", "-A")
        self.names.service.fix(False)
        self.git("add", "-A")

    def rename(self, renames: dict[str, str]) -> None:
        """The files take their new names, with the lines of their entries, in a commit."""
        held = {to: self.names.text(name) for name, to in renames.items()}
        self.names.holds({**dict.fromkeys(renames), **held})
        moved = [number for number, name in self.homes.items() if name in renames]
        self.homes.update({number: renames[self.homes[number]] for number in moved})
        self.names.untyped(*moved)
        for number in moved:
            if self.names.ends(number)[f"DEC-{number}"][0] != at(self.homes[number]):
                self.names.service.relink(f"DEC-{number}", at(self.homes[number]))
        self.names.commit("names changed")

    def recorded(self) -> None:
        self.names.service.sync()
        self.names.commit("what sync wrote")

    def found(self, tree: str = "HEAD") -> list[tuple[str, str]]:
        return [(error["code"], error["location"]) for error in self.names.errors(tree)]


def test_after_an_exchange_that_no_sync_recorded_fix_moves_the_rows_of_each_document(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """The Ledger still has each number at the name that the other document took."""
    rows = Rows(world)
    rows.rename({"old": "other", "other": "old"})
    for number in (5, 6):
        rows.opens_with(number, "Scope")
        assert (rows.plan(), rows.found("staged")) == (rows.right(), []), number
        rows.names.commit("a new first section")
        assert rows.found() == [], number


def test_an_exchange_recorded_after_a_merge_asks_nothing_of_the_rows_that_its_branch_repaired(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """A side branch moved sections and repaired its rows; `main` merged it, then two other documents exchanged names."""
    rows = Rows(world)
    rows.names.branch("side")
    rows.opens_with(6, "Scope")
    rows.names.commit("a new first section")
    rows.cited = [(6, "Uses"), *rows.cited, (5, "Limits")]
    rows.write()
    rows.names.commit("two rows more")
    rows.git("checkout", "-q", "main")
    rows.git("merge", "-q", "--no-ff", "-m", "side, merged", "side")
    rows.rename({"old": "other", "other": "old"})
    assert rows.found() == []
    rows.recorded()
    assert rows.found() == [], "nobody changed a row or a section"
    rows.names.service.fix(False)
    assert rows.plan() == rows.right()
    rows.opens_with(5, "Aim")
    assert (rows.plan(), rows.found("staged")) == (rows.right(), [])


@pytest.mark.parametrize("renames", [({"last": "third"}, {"third": "last"}), (EXCHANGE, EXCHANGE)], ids=["one-file", "exchange"])
def test_a_document_back_at_its_first_name_keeps_its_rows(world, renames):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """The Ledger records the name in between, and the document has left it since."""
    rows = Rows(world)
    there, back = renames
    rows.rename(there)
    rows.recorded()
    rows.rename(back)
    rows.opens_with(7, "Scope")
    assert (rows.plan(), rows.found("staged")) == (rows.right(), [])
    rows.names.commit("a new first section")
    assert rows.found() == []


@pytest.mark.skipif(sys.platform != "linux", reason="only Linux names a file by any bytes")
def test_a_change_of_names_to_a_name_that_is_no_utf_8_prints_no_line_that_is_refused(world):
    # refs: AC-28, ADR-4.2, ADR-5.2
    """No relink line can hold such a name: the author gives a portable one, then the lines answer as ever."""
    names = Names(world)
    odd = os.fsdecode(b"docs/adr/caf\xe9.md")
    cold, night = names.text("old"), names.text("other")
    (names.repo / at("old")).rename(names.repo / odd)
    (names.repo / at("other")).rename(names.repo / at("old"))
    names.git("add", "-A")
    printed = [error["next"] for error in names.errors()]
    assert any("portable name" in line for line in printed), printed
    for line in {line for line in printed if line.startswith("tessr relink ")}:
        _, _, entry, *path = shlex.split(line)
        try:
            names.service.relink(entry, *path)
        except TesseraError as refused:
            raise AssertionError(f"printed, then refused: {line!a}: {refused.diagnostics[0].code}") from None
    names.untyped(5, 6)
    (names.repo / odd).rename(names.repo / at("cafe"))
    names.git("add", "-A")
    for _ in range(2):
        for line in {error["next"] for error in names.errors()}:
            names.run(line)
    assert names.errors() == []
    assert names.ends(5, 6) == {"DEC-5": (at("cafe"), title_of(cold)), "DEC-6": (at("old"), title_of(night))}


# -- what the rule does not do -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("landing", [pytest.param("merge", marks=pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="a branch changed names, wrote rows, and changed names again: check is green "
    "there, and asks about those rows on main once a merge commit lands it")), "squash", "rebase"])
def test_rows_written_between_two_changes_of_names_land_with_nothing_to_confirm(world, landing):
    # refs: AC-28, ADR-5.2, ADR-6.2
    rows = Rows(world)
    rows.names.git("checkout", "-q", "-B", "work", "main")
    rows.rename(EXCHANGE)
    rows.cited = [(7, "Rules"), (5, "Rules"), *rows.cited]
    rows.write()
    rows.names.commit("two rows more")
    rows.rename(EXCHANGE)
    assert rows.found() == [], "the premise: the branch is green"
    rows.names.land(landing)
    assert rows.plan() == rows.right()
    assert rows.found("default") == []


def test_fix_on_a_branch_behind_an_exchange_moves_no_row_of_the_other_document(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    rows = Rows(world)
    rows.names.git("checkout", "-q", "-B", "work", "main")
    rows.names.on_main(lambda: rows.rename({"old": "other", "other": "old"}))
    behind = rows.git("rev-parse", "main~2")
    rows.git("checkout", "-q", "main")
    rows.recorded()
    rows.git("checkout", "-q", "-B", "behind", behind)
    rows.homes = dict(HOMES)
    assert rows.plan() == rows.right(), "the premise"
    rows.opens_with(5, "Scope")
    assert rows.plan().splitlines()[-1] == "- DEC-6.2", rows.plan()


def behind(rows: Rows) -> None:
    """`main` exchanged the files of DEC-5 and DEC-6 and recorded it; the branch at hand forked before."""
    rows.git("branch", "-q", "behind")
    rows.names.on_main(lambda: rows.rename({"old": "other", "other": "old"}))
    rows.git("checkout", "-q", "main")
    rows.recorded()
    rows.git("checkout", "-q", "behind")
    rows.homes = dict(HOMES)


def merged(rows: Rows) -> None:
    """`main` merged, git's conflicts settled by hand: each document, as this branch has it, at the name `main` gave it."""
    rows.names.world.git(rows.names.repo, "merge", "-q", "--no-commit", "--no-ff", "main", check=False)
    rows.homes.update({5: "other", 6: "old"})
    for number in (5, 6):
        rows.names.write(rows.homes[number], rows.text(number))
    rows.names.commit("main, merged")
    rows.names.service.fix(False)
    assert (rows.plan(), rows.found("worktree")) == (rows.right(), [])
    assert rows.names.ends(5, 6, tree="HEAD") == {
        "DEC-5": (at("other"), title_of(document(5))), "DEC-6": (at("old"), title_of(document(6)))}


def test_on_a_branch_behind_an_exchange_a_row_that_cites_a_new_section_waits_for_the_merge(world):
    # refs: AC-28, ADR-5.2, ADR-6.2
    """DEC-5 gets a fourth section. The Ledger has DEC-5 at the file that holds DEC-6's document here, which has three, so
    the right row was refused `E-CITE-SECTION`, and its author told to correct the address."""
    rows = Rows(world)
    behind(rows)
    rows.sections[5].append("Costs")
    rows.names.write("old", rows.text(5))
    rows.cited.append((5, "Costs"))
    rows.write()
    at_line = rows.plan().splitlines().index("- DEC-5.4") + 1
    for tree in ("staged", "HEAD"):
        found = rows.names.errors(tree)
        assert [error["code"] for error in found if error["location"].startswith(f"{PLAN}:{at_line}:")] == ["E-CITE-STALE"]
        assert {error["next"] for error in found} == {"git merge main"}, found
        rows.names.commit("a section and its row")
    assert rows.names.service.fix(False)["next"] == "git merge main"
    assert rows.plan() == rows.right()
    merged(rows)


def test_a_branch_that_edited_every_document_of_an_exchange_of_main_is_asked_for_the_merge_alone(world):
    # refs: AC-28, ADR-5.2
    """No file of the branch holds a text of the fork any more: the names are still as the fork had them, and it is
    `main` that changed them, so no relink is offered."""
    rows = Rows(world)
    behind(rows)
    for number in (5, 6):
        rows.sections[number].append("Costs")
        rows.names.write(rows.homes[number], rows.text(number))
    rows.names.commit("each document edited")
    found = rows.names.errors("HEAD")
    assert {error["code"] for error in found} >= {"E-ENTRY-UNBOUND"}, found
    assert {error["next"] for error in found} == {"git merge main"}, found
    assert rows.names.service.fix(False)["next"] == "git merge main"
    assert rows.plan() == rows.right()
    merged(rows)
