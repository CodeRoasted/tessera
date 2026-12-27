"""A file at the root of the repository whose name begins with `-`, in each command that a `next:` gives for it
(ADR-26.2.24.14): run as printed, the command takes the name as a name, never as an option, and does what the line
says. The finding is then gone."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from support.rewritten import REGISTRIES
from support.world import World, local_repo_with, run_bounded, write_lf

ROOTED = REGISTRIES.replace('path = "docs/dec"\n', 'path = "."\ncandidates = "named"\nfile_name = "{title}-{n}.md"\n') + """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.jobs]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "-tasks.md"

[registries.jobs.rows]
on = "heading"
level = 2

[global]
key = "names"
files = ["-names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
RECORD, NOTE, TASKS, NAMES = "-first-1.md", "docs/notes/one.md", "-tasks.md", "-names.md"
FILES = {RECORD: "# First\n\nThe first record.\n", NOTE: "# One\n\nThe first note.\n", TASKS: "# Tasks\n\n## Water\n\nOpen.\n",
         NAMES: "# Names\n\n| Name | Meaning |\n|---|---|\n| Vault | a thing |\n"}


def rooted(world: World) -> Path:
    """Each kind of Registry with one Entry, three of their files at the root, their names beginning with `-`; committed."""
    repo = local_repo_with(world, FILES, ROOTED)
    adopted = world.tessr(repo, "adopt", NOTE, "--", TASKS)  # the first Ledger holds the record that states its number
    assert adopted.code == 0, adopted.out + adopted.err
    world.commit_all(repo, "what the setup wrote")
    return repo


def edited(repo: Path, path: str, then: Callable[[str], str]) -> None:
    write_lf(repo / path, then((repo / path).read_text("utf-8")))


# -- what happened to a file, and the command that the finding gives -----------------------------------------------------------------------

def _a_new_record(world, repo):
    write_lf(repo / "-second-2.md", "# Second\n\nA record of its own.\n")


def _a_record_renamed_and_edited(world, repo):
    (repo / RECORD).rename(repo / "-other-1.md")
    write_lf(repo / "-other-1.md", "# Other\n\nEvery word of it is another.\n")


def _a_record_renamed_under_its_title(world, repo):
    """The line of the entry names the one file that has its title (ADR-26.2.24.7), which nothing else says is its document."""
    (repo / RECORD).rename(repo / "-other-1.md")
    write_lf(repo / "-other-1.md", "# First\n\nEvery word of it is another.\n")


def _a_record_gone(world, repo):
    (repo / RECORD).unlink()


def _a_record_off_the_template(world, repo):
    (repo / RECORD).rename(repo / "-first.md")


def _a_note_moved_to_the_root(world, repo):
    (repo / NOTE).rename(repo / "-one-7.md")


def _a_pending_record_renamed(world, repo):
    minted = world.tessr(repo, "mint", "dec", "Shard", "--json")
    assert minted.code == 0, minted.out
    (repo / minted.json()["path"]).unlink()
    write_lf(repo / "-other-2.md", "# Another title\n\nBody.\n")


def _a_new_row(world, repo):
    edited(repo, TASKS, lambda text: text + "\n## Sweep\n\nOpen.\n")


def _a_row_renamed(world, repo):
    edited(repo, TASKS, lambda text: text.replace("## Water\n", "## Water weekly\n"))


def _a_new_name(world, repo):
    edited(repo, NAMES, lambda text: text + "| Engine | a place |\n")


CASES = {
    "adopt-a-file": (_a_new_record, "E-ENTRY-UNREGISTERED", "tessr adopt"),
    "relink-a-file": (_a_record_renamed_and_edited, "E-ENTRY-UNREGISTERED", "tessr relink"),
    "relink-from-the-entry": (_a_record_renamed_under_its_title, "E-ENTRY-UNBOUND", "tessr relink"),
    "restore-a-file": (_a_record_gone, "E-ENTRY-UNBOUND", "git checkout"),
    "move-back-off-the-template": (_a_record_off_the_template, "E-ENTRY-NAME", "git mv"),
    "move-back-to-its-registry": (_a_note_moved_to_the_root, "E-ENTRY-UNREGISTERED", "git mv"),
    "relink-a-pending-file": (_a_pending_record_renamed, "E-ENTRY-UNREGISTERED", "tessr relink"),
    "adopt-a-row": (_a_new_row, "E-ENTRY-UNREGISTERED", "tessr adopt"),
    "relink-a-row": (_a_row_renamed, "E-ENTRY-UNREGISTERED", "tessr relink"),
    "adopt-the-other-row": (_a_row_renamed, "E-ENTRY-UNREGISTERED", "tessr adopt"),
    "adopt-a-name": (_a_new_name, "E-NAME-UNREGISTERED", "tessr adopt")}


def findings(world: World, repo: Path, code: str) -> dict[str, str]:
    """The `next:` of each finding `code` of the staged tree, by its place."""
    answer = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert "errors" in answer, answer
    return {error["location"]: error["next"] for error in answer["errors"] if error["code"] == code}


def commands(step: str, verb: str) -> list[str]:
    """The commands of the `next:` `step` that begin with `verb`, each to the end of its choice."""
    return [clause[clause.index(verb):] for clause in step.split("; ") if re.search(rf"(^|: ){verb} ", clause)]


@pytest.mark.skipif(os.name == "nt", reason="the line is run by a POSIX shell")
@pytest.mark.parametrize("case", CASES)
def test_the_command_that_names_a_file_of_the_root_takes_its_name_as_a_name(world, case):
    # refs: ADR-26.2.24.14, ADR-29.2.4, AC-draft-f3c4e1-1
    happened, code, verb = CASES[case]
    repo = rooted(world)
    assert findings(world, repo, code) == {}
    happened(world, repo)
    world.git(repo, "add", "-A")
    (place, step), = findings(world, repo, code).items()
    command, = commands(step, verb)
    assert re.search(r""" ["']?(:\(literal\))?-(?!-)""", command), f"{command!r} names no file of the root"

    def pasted(line: str) -> str:
        done = run_bounded(["sh", "-c", line], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
        assert done.returncode == 0, f"{line}: {done.returncode}\n{done.stdout}{done.stderr}"
        return done.stdout

    said = pasted(command)
    if "--plan" in command:
        assert place in findings(world, repo, code), "a plan writes nothing"
        apply = [line.removeprefix("next: ") for line in said.splitlines() if line.startswith("next: ")]
        assert len(apply) == 1 and apply[0].startswith("tessr adopt "), said
        pasted(apply[0])
    world.git(repo, "add", "-A")
    assert place not in findings(world, repo, code), f"{command!r} ended nothing"


@pytest.mark.skipif(os.name == "nt", reason="the line is run by a POSIX shell")
def test_the_rename_that_a_refused_adoption_offers_takes_the_name_as_a_name(world):
    # refs: ADR-26.2.24.14, ADR-29.2.4
    repo = rooted(world)
    refused = world.tessr(repo, "adopt", "--", RECORD)
    step = refused.err.split("next: ")[1].split("\n")[0]
    assert refused.code == 1 and "E-ADOPT-KNOWN" in refused.err and "<new name>" in step, refused.err
    move = step[step.index("git mv "):].split(" && ")[0].replace("<new name>", "renamed-3.md")
    done = run_bounded(["sh", "-c", move], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert done.returncode == 0 and (repo / "renamed-3.md").is_file(), f"{move}: {done.stderr}"
