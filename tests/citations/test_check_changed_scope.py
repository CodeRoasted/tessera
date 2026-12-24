"""The scope of `check --changed` (ADR-8.2): AC-294. C6 reads, outlines and judges an Entry only when its
path is in the change set, and reads the grandfathered entries of `enforce = "new"` only when it judges one; a finding
is asked of the base by the path it was located at, carried beside its location text, never cut from that text; and a
tightening read from the tree is judged by the full check. In every case `--changed`'s errors are the full check's
errors less those `HEAD` gives at a path the change does not hold, and one that leaves a run unable to judge is never
left out (AC-74)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from support.world import local_repo_with, write_lf
from tessr.citations import check as checking
from tessr.citations import rollout
from tessr.engine.service import Service
from tessr.foundation.errors import NOWHERE, Diagnostic

REGISTRIES = """\
schema = 15

[project]
name = "scope"

[citations]
history = ["docs/history/**"]

[registries.adr]
prefix = "REC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

ADR_SHAPE = """
[registries.adr.shape]
{enforce}
[[registries.adr.shape.fields]]
name = "Owner"
"""

TASKS = """
[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.tasks.shape]

[[registries.tasks.shape.fields]]
name = "Owner"
"""

CONFIGURATION = REGISTRIES + ADR_SHAPE.format(enforce="") + TASKS
REC_1, REC_2, TASKS_FILE, README, HISTORY = ("docs/adr/REC-1.md", "docs/adr/REC-2.md", "docs/tasks.md", "README.md",
                                            "docs/history/old.md")
FILES = {
    REC_1: "# REC-1 — One\n\nFirst.\n",
    REC_2: "# REC-2 — Two\n\nSecond.\n",
    TASKS_FILE: "# Tasks\n\n## JOB-1 — One\n\nFirst task.\n\n## JOB-2 — Two\n\nSecond task.\n",
    README: "# Readme\n\nSee REC-1.\n",
    HISTORY: "# Old\n\nOnce cited REC-9, never allocated.\n",
}


def scope_repo(world, name: str, configuration: str = CONFIGURATION) -> Path:
    """The default branch declaring `adr` and `tasks` with a required `Owner` field, which REC-1, REC-2, JOB-1 and
    JOB-2 all lack, and a record file citing an id never allocated, all committed."""
    return local_repo_with(world, FILES, registries=configuration, name=name)


def edit(repo: Path, rel: str, text: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    write_lf(repo / rel, text)


def staged_paths(world, repo: Path) -> set[str]:
    return set(world.git(repo, "diff", "--cached", "--name-only", "-z").split("\0")) - {""}


def checked(world, repo: Path, *argv: str):
    result = world.tessr(repo, "check", "--tree", "staged", *argv, "--json")
    assert "errors" in result.json(), f"expected a check outcome, got {result.out}{result.err}"
    return result


def restricted(full: list[dict], paths: set[str]) -> list[dict]:
    """The full check's errors located in `paths`: a location that is one of them, or one of them followed by `:` or
    `#` (a path of the fixtures holds neither past its directory, but `a:b.md`, which is matched whole)."""
    return [error for error in full
            if any(error["location"] == path or error["location"].startswith((path + ":", path + "#"))
                   for path in paths)]


def assert_restricted(world, repo: Path) -> list[dict]:
    """`--changed`'s errors, asserted equal to the full check's errors located in a staged path, every other one being
    `HEAD`'s already in these fixtures, and its exit code asserted to follow them; returns them."""
    full = checked(world, repo).json()["errors"]
    changed = checked(world, repo, "--changed")
    paths = staged_paths(world, repo)
    expected = restricted(full, paths)
    assert changed.json()["errors"] == expected, \
        f"--changed is not the full check restricted to {sorted(paths)}:\n--changed: {changed.json()['errors']}\n" \
        f"full, restricted: {expected}\nfull: {full}"
    assert changed.code == (1 if expected else 0), changed.out
    return expected


def located(errors: list[dict]) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in errors]


@pytest.fixture
def judged(monkeypatch) -> dict[str, list]:
    """What C6 judged in this process: each entry id `judge_entry` was given, each outline C6 asked for, and each
    grandfathering read (`rollout.grandfathered_entries`, the baseline tree judged)."""
    seen: dict[str, list] = {"entries": [], "outlines": [], "grandfathered": []}
    judge_entry, outline, grandfathered = checking.judge_entry, checking.outline, rollout.grandfathered_entries

    def judging(shape, outlined, facts, shift):
        seen["entries"].append(facts.entry_id)
        return judge_entry(shape, outlined, facts, shift)

    def outlining(piece, form, row=False):
        seen["outlines"].append(piece)
        return outline(piece, form, row=row)

    def grandfathering(git, index, registry, head, base, judgement):
        seen["grandfathered"].append(registry.key)
        return grandfathered(git, index, registry, head, base, judgement)

    monkeypatch.setattr(checking, "judge_entry", judging)
    monkeypatch.setattr(checking, "outline", outlining)
    monkeypatch.setattr(rollout, "grandfathered_entries", grandfathering)
    return seen


def in_process(world, repo: Path) -> dict:
    """`check --tree staged --changed` judged in this process, the clone's engine stopped first."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    service = Service(repo)
    service.begin_operation()
    return service.check("staged", True, None)


def test_ac294_an_entry_edited_alone_is_the_only_entry_c6_judges(world, judged):
    repo = scope_repo(world, "alone")
    edit(repo, REC_2, FILES[REC_2] + "More.\n")
    world.git(repo, "add", "-A")
    expected = assert_restricted(world, repo)
    assert located(expected) == [("E-SHAPE-FIELD", f"{REC_2}:1:3")], expected
    outcome = in_process(world, repo)
    assert located(outcome["errors"]) == located(expected), outcome["errors"]
    assert judged["entries"] == ["REC-2"], \
        f"C6 judged {judged['entries']} for a commit that edits REC-2 alone: REC-1 and the rows of tasks were read"
    assert len(judged["outlines"]) == 1, f"C6 outlined {len(judged['outlines'])} pieces, one expected (REC-2's file)"


def test_ac294_a_row_edited_judges_every_row_of_its_file(world, judged):
    repo = scope_repo(world, "rows")
    edit(repo, TASKS_FILE, FILES[TASKS_FILE] + "A line more of the second task.\n")
    world.git(repo, "add", "-A")
    expected = assert_restricted(world, repo)
    assert located(expected) == [("E-SHAPE-FIELD", f"{TASKS_FILE}:3:4"), ("E-SHAPE-FIELD", f"{TASKS_FILE}:7:4")], \
        expected
    outcome = in_process(world, repo)
    assert located(outcome["errors"]) == located(expected), outcome["errors"]
    assert judged["entries"] == ["JOB-1", "JOB-2"], judged["entries"]


ENFORCE_NEW = REGISTRIES + ADR_SHAPE.format(enforce='enforce = "new"\n')


def grandfathered_repo(world, name: str) -> Path:
    """REC-1 and REC-2 written before `enforce = "new"` lands: both grandfathered."""
    repo = local_repo_with(world, {path: FILES[path] for path in (REC_1, REC_2, README)}, registries=REGISTRIES,
                           name=name)
    world.write_config(repo, ENFORCE_NEW, remote="")
    world.commit_all(repo, "B: the adr shape, on new entries")
    return repo


def test_ac294_a_grandfathered_entry_edited_is_reported_for_nothing(world, judged):
    repo = grandfathered_repo(world, "grandfathered")
    edit(repo, REC_1, FILES[REC_1] + "Edited after B.\n")
    world.git(repo, "add", "-A")
    assert assert_restricted(world, repo) == []
    outcome = in_process(world, repo)
    assert outcome["errors"] == [], outcome["errors"]
    assert judged["grandfathered"] == ["adr"], judged["grandfathered"]


def test_ac294_a_commit_outside_every_registry_reads_no_grandfathering_history(world, judged):
    repo = grandfathered_repo(world, "outside")
    edit(repo, README, FILES[README] + "And REC-2.\n")
    world.git(repo, "add", "-A")
    assert assert_restricted(world, repo) == []
    outcome = in_process(world, repo)
    assert outcome["errors"] == [], outcome["errors"]
    assert judged["grandfathered"] == [], \
        f"a commit editing README.md alone judged the baseline tree of {judged['grandfathered']}"
    assert judged["entries"] == [], judged["entries"]


LOOSE = REGISTRIES + """
[registries.adr.shape]

[[registries.adr.shape.fields]]
name = "Owner"
required = false

[[registries.adr.shape.fields]]
name = "Size"
required = false
"""
HELD = LOOSE.replace('name = "Owner"\nrequired = false\n', 'name = "Owner"\n') \
    .replace('\n[[registries.adr.shape.fields]]\nname = "Size"\nrequired = false\n', "")
NOTICE = ("tessr: notice[shape]: this change edits registries.adr.shape; read from the default branch until it lands, "
          "then it refuses REC-1, REC-2")


@pytest.mark.parametrize("touched", [None, REC_2, README], ids=["configuration-alone", "an-entry", "outside"])
def test_ac294_a_held_shapes_notice_lists_the_same_entries_whatever_the_commit_changes(world, touched):
    repo = local_repo_with(world, {path: FILES[path] for path in (REC_1, REC_2, README)}, registries=LOOSE,
                           name="held")
    world.git(repo, "checkout", "-q", "-b", "edit")
    world.write_config(repo, HELD, remote="")
    if touched is not None:
        edit(repo, touched, FILES[touched] + "Edited.\n")
    world.git(repo, "add", "-A")
    hooked = world.tessr(repo, "system", "pre-commit")
    notices = [line for line in hooked.out.splitlines() if "notice[shape]" in line]
    assert (hooked.code, notices) == (0, [NOTICE]), hooked.out + hooked.err


REQUIRED_STATUS = CONFIGURATION.replace('name = "Owner"\n\n[registries.tasks]',
                                        'name = "Owner"\n\n[[registries.adr.shape.fields]]\nname = "Status"\n\n'
                                        '[registries.tasks]')
TIGHTENINGS = [
    pytest.param(CONFIGURATION, REQUIRED_STATUS, "registries.adr.shape", id="a-required-field-added"),
    pytest.param(CONFIGURATION.replace('title = "Decisions"\n', 'title = "Decisions"\ncheck_links = false\n'),
                 CONFIGURATION, "registries.adr.check_links", id="check-links-false-removed"),
    pytest.param(CONFIGURATION, CONFIGURATION.replace('history = ["docs/history/**"]', "history = []"),
                 "citations.history", id="a-record-pattern-removed"),
]


@pytest.mark.parametrize("before,after,key", TIGHTENINGS)
def test_ac294_a_tightening_read_from_the_tree_is_judged_by_the_full_check(world, before, after, key):
    repo = scope_repo(world, "tightened", before)
    edit(repo, REC_1, FILES[REC_1] + "A [link](missing.md).\n")
    world.commit_all(repo, "a link that lands nowhere")

    def given(error: dict) -> tuple[str, str, str]:
        return error["code"], error["location"], error["message"]

    before_it = {given(error) for error in checked(world, repo).json()["errors"]}
    assert before_it, "HEAD gives findings of its own"
    world.write_config(repo, after, remote="")
    world.git(repo, "add", "-A")
    full = checked(world, repo)
    changed = checked(world, repo, "--changed")
    assert full.json()["configuration"]["tightened"] == [key], full.out
    expected = [error for error in full.json()["errors"] if given(error) not in before_it]
    assert (changed.code, changed.json()["errors"]) == (1, expected), \
        f"--changed under a tightening is not the full check less HEAD's findings:\n--changed: {changed.out}\n" \
        f"full: {full.out}"
    text = world.tessr(repo, "check", "--tree", "staged", "--changed", "--verbose")
    stamp = [line for line in text.out.splitlines() if line.startswith("configuration:")]
    assert len(stamp) == 1 and stamp[0].endswith(f"; tightened by the staged tree: {key}"), text.out
    gained = {"registries.adr.shape": ("E-SHAPE-FIELD", "Status"), "registries.adr.check_links": ("E-LINK-TARGET", ""),
              "citations.history": ("E-CITE-UNKNOWN", "")}[key]
    assert any(error["code"] == gained[0] and gained[1] in error["message"] + error["expected"]
               for error in changed.json()["errors"]), f"the tightening's own finding is missing: {changed.out}"


@pytest.mark.skipif(os.name == "nt", reason="a Windows file system has no file named with a colon: a:b.md writes the "
                                            "stream b.md of a file named a")
def test_ac294_a_file_named_with_a_colon_keeps_its_portability_finding(world):
    repo = scope_repo(world, "colon")
    edit(repo, "docs/adr/a:b.md", "# A colon\n\nBody.\n")
    world.git(repo, "add", "-A")
    expected = assert_restricted(world, repo)
    assert ("E-FORM-PORTABLE", "docs/adr/a:b.md") in located(expected), expected


def planted(location: str, path: str | None) -> Diagnostic:
    return Diagnostic("E-CONVERGE-PREFIX", location, "a planted finding", "nothing", "a finding", "none", path=path)


def test_ac294_a_finding_located_nowhere_is_kept_and_an_old_one_of_an_unchanged_file_is_not(world, monkeypatch):
    """Two findings planted among C2's, in the staged tree and in its base alike, the change editing README.md alone: one
    located in no file of the tree (`NOWHERE`), which is never old, is kept by `--changed`, and one in an unchanged file
    is not; the full check keeps both."""
    repo = scope_repo(world, "unstated")
    edit(repo, README, FILES[README] + "And REC-2.\n")
    world.git(repo, "add", "-A")
    findings = [planted("registries.adr.prefix", NOWHERE), planted(f"{REC_1}:2:1", REC_1)]
    monkeypatch.setattr(checking, "prefix_errors", lambda git, state, refs: list(findings))
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    service = Service(repo)
    service.begin_operation()
    changed = [(error["code"], error["location"]) for error in service.check("staged", True, None)["errors"]
               if error["message"] == "a planted finding"]
    full = [(error["code"], error["location"]) for error in service.check("staged", False, None)["errors"]
            if error["message"] == "a planted finding"]
    assert changed == [("E-CONVERGE-PREFIX", "registries.adr.prefix")], \
        f"--changed kept {changed}: the finding located nowhere must be kept, and HEAD's own left out"
    assert sorted(full) == sorted([("E-CONVERGE-PREFIX", f"{REC_1}:2:1"),
                                   ("E-CONVERGE-PREFIX", "registries.adr.prefix")]), full


def test_ac74_a_citation_whose_entry_state_history_withholds_keeps_that_finding_under_changed(world):
    """A clone holding a non-empty `info/grafts`, where `DEC-3`, minted and its file never committed, is pending, so its
    state needs history the grafts cut: a staged file citing `DEC-3` gets no verdict of its own, and `check --tree
    staged --changed`, the commit hook, exits 2 with the full check's `E-RESOLVE-SHALLOW` of `DEC-3`, located at its
    file, though that file is no changed path; a staged file that cites nothing is refused alike, since a run that could
    not judge everything never passes."""
    remote = world.seeded_remote()
    clone = world.clone(remote, "grafted")
    assert world.tessr(clone, "setup", "converge").code == 0
    for title in ("One", "Two", "Three"):
        assert world.tessr(clone, "mint", "dec", title).code == 0
    (clone / "docs/dec/DEC-3.md").unlink()
    world.commit_all(clone, "DEC-1 and DEC-2")
    world.git(clone, "push", "-q", "origin", "main")
    graft = clone / ".git/info/grafts"
    graft.parent.mkdir(exist_ok=True)
    write_lf(graft, world.git(clone, "rev-parse", "HEAD") + "\n")
    edit(clone, "notes.md", "See DEC-3.\n")
    world.git(clone, "add", "notes.md")
    full = checked(world, clone)
    withheld = [error for error in full.json()["errors"] if error["code"] == "E-RESOLVE-SHALLOW"]
    assert full.code == 2 and [error["location"] for error in withheld] == ["docs/dec/DEC-3.md"], full.out
    hook = checked(world, clone, "--changed")
    assert (hook.code, hook.json()["errors"]) == (2, withheld), hook.out
    edit(clone, "notes.md", "Nothing cited.\n")
    world.git(clone, "add", "notes.md")
    quiet = checked(world, clone, "--changed")
    assert (quiet.code, quiet.json()["errors"]) == (2, withheld), quiet.out
