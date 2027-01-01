"""AC-393 (ADR-8.2): a debt entry with no finding is stale, and a declaration carries the outcomes of the findings it
brings. The declared Registry's findings cite numbers it never granted (`SPEC-7`, `SPEC-8`): a declaration decides them, `E-CITE-UNKNOWN`, never `E-CHECK-LEDGER`."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "outcomes"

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
FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n\nThe first note.\n", "old.md": "See NOTE-9.\n",
         "clean.md": "Nothing cited.\n"}
CONFIG = ".tessera/registries.toml"
LISTS = "[citations]\nhistory = []\n"
SPECS = """
[registries.specs]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""


def outcomes_clone(world, tmp_path: Path, name: str, registries: str = REGISTRIES,
                   files: dict[str, str] | None = None) -> Path:
    remote = world.seeded_remote(registries, {**FILES, **(files or {})})
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    hooked = world.tessr(clone, "setup", "hooks", env=shim(tmp_path))
    assert hooked.code == 0, hooked.out + hooked.err
    return clone


def listed(clone: Path, lists: str, more: str = "") -> None:
    """The clone's configuration with its `[citations]` table replaced by `lists`, `more` appended."""
    text = (clone / CONFIG).read_text("utf-8")
    assert text.count(LISTS) == 1, text
    write_lf(clone / CONFIG, text.replace(LISTS, lists) + more)


def staged(world, clone: Path) -> tuple[int, dict]:
    checked = world.tessr(clone, "check", "--tree", "staged", "--json")
    return checked.code, checked.json()


def located(items: list[dict]) -> list[tuple[str, str]]:
    return sorted((item["code"], item["location"].rsplit(":", 2)[0]) for item in items)


def test_ac393_a_clean_file_added_alone_to_debt_is_stale(world, tmp_path):
    clone = outcomes_clone(world, tmp_path, "clean-alone")
    listed(clone, '[citations]\nhistory = []\ndebt = ["clean.md"]\n')
    world.git(clone, "add", CONFIG)
    code, payload = staged(world, clone)
    assert code == 1 and [item["code"] for item in payload["errors"]].count("E-DEBT-STALE") == 1, payload["errors"]
    assert [item["found"] for item in payload["errors"] if item["code"] == "E-DEBT-STALE"] == \
        ["a file with no such finding"], payload["errors"]


def declaring(world, clone: Path, debt: str) -> tuple[int, dict]:
    (clone / "docs/specs").mkdir(parents=True)
    write_lf(clone / "docs/specs/SPEC-1.md", "# SPEC-1 — One\n\nThe first spec.\n")
    write_lf(clone / "new.md", "See SPEC-7.\n")
    write_lf(clone / "old.md", "See NOTE-9.\nAnd SPEC-8.\n")
    write_lf(clone / "other.md", "See NOTE-8.\n")
    text = (clone / CONFIG).read_text("utf-8")
    at = text.index("[citations]\n")
    end = text.index("\n\n", at) + 1
    write_lf(clone / CONFIG, text[:at] + "[citations]\nhistory = []\n" + debt + text[end:] + SPECS)
    world.git(clone, "add", "-A")
    return staged(world, clone)


def test_ac393_a_declaration_carries_the_outcomes_of_the_findings_it_brings(world, tmp_path):
    clone = outcomes_clone(world, tmp_path, "declared", files={"other.md": "Nothing.\n"})
    code, payload = declaring(world, clone, 'debt = ["new.md", "old.md"]\n')
    owed = [("E-CITE-UNKNOWN", "new.md"), *[("E-CITE-UNKNOWN", "old.md")] * 2]
    assert located(payload["debt"]) == owed, payload["debt"]
    assert code == 1 and located(payload["errors"]) == [("E-CITE-UNKNOWN", "other.md")], payload["errors"]
    world.git(clone, "reset", "-q", "--hard")
    code, payload = declaring(world, clone, 'debt = ["new.md", "old.md", "other.md"]\n')
    assert (code, payload["errors"], located(payload["debt"])) == (0, [], [*owed, ("E-CITE-UNKNOWN", "other.md")]), payload
