"""AC-393 (ADR-8.2): a change to the outcome lists alone is judged with its own lists, and a declaration carries the
outcomes of the findings it brings, never of findings already there. The declared Registry's findings cite numbers it
never granted (`SPEC-7`, `SPEC-8`): a declaration decides them, `E-CITE-UNKNOWN`, never `E-CHECK-LEDGER`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import shim
from support.world import run_bounded, write_lf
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


def commit(world, clone: Path, tmp_path: Path, message: str):
    return run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env={**world.env, **shim(tmp_path)},
                       capture_output=True, encoding="utf-8")


def test_ac393_a_debt_entry_added_alone_is_judged_with_its_own_list(world, tmp_path):
    clone = outcomes_clone(world, tmp_path, "debt-alone")
    assert world.tessr(clone, "check", "--tree", "default").code == 1
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    world.git(clone, "add", CONFIG)
    checked = world.tessr(clone, "check", "--tree", "staged")
    assert checked.code == 0, checked.out + checked.err
    assert "debt: 1 finding in 1 file, not counted in the verdict (tessr check --debt lists them)" in \
        checked.out.splitlines(), checked.out
    write_lf(clone / "clean.md", "Still nothing cited.\n")
    world.git(clone, "add", "clean.md")
    code, payload = staged(world, clone)
    assert code == 1 and ("E-CITE-UNKNOWN", "old.md") in located(payload["errors"]), payload["errors"]
    world.git(clone, "reset", "-q", "clean.md")
    passed = commit(world, clone, tmp_path, "old.md accepted as debt")
    assert passed.returncode == 0, passed.stdout + passed.stderr


@pytest.mark.parametrize("lists", ['[citations]\nhistory = ["old.md"]\n', '[citations]\nhistory = []\nexclude = ["old.md"]\n'],
                         ids=["history", "exclude"])
def test_ac393_a_pattern_added_alone_is_judged_with_its_own_list(world, tmp_path, lists):
    clone = outcomes_clone(world, tmp_path, "pattern-alone")
    listed(clone, lists)
    world.git(clone, "add", CONFIG)
    code, payload = staged(world, clone)
    assert (code, payload["errors"]) == (0, []), payload["errors"]
    write_lf(clone / "clean.md", "Still nothing cited.\n")
    world.git(clone, "add", "clean.md")
    assert staged(world, clone)[0] == 1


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
    assert "E-CHECK-DECLARE" not in {item["code"] for item in payload["errors"]}, payload["errors"]
    assert located(payload["debt"]) == [("E-CITE-UNKNOWN", "new.md"), ("E-CITE-UNKNOWN", "old.md")], payload["debt"]
    assert code == 1 and located(payload["errors"]) == [("E-CITE-UNKNOWN", "old.md"), ("E-CITE-UNKNOWN", "other.md")], \
        payload["errors"]
    world.git(clone, "reset", "-q", "--hard")
    code, payload = declaring(world, clone, 'debt = ["new.md", "old.md", "other.md"]\n')
    assert located(payload["errors"]) == [("E-CITE-UNKNOWN", "old.md"), ("E-CITE-UNKNOWN", "other.md")], \
        payload["errors"]


def test_ac393_a_debt_entry_beside_another_change_is_refused_for_the_finding_never_stale(world, tmp_path):
    """ADR-8.2 as amended on 2026-11-30: an entry whose file holds a finding debt takes is never stale, counted or not.
    Beside an edit of another file, or alone on a branch one commit ahead of the default branch, the change is no
    outcome-only change: the default branch's lists judge it, the entry counts nothing yet, and the full check refuses it
    for `old.md`'s finding alone."""
    clone = outcomes_clone(world, tmp_path, "debt-mixed")
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    write_lf(clone / "clean.md", "Still nothing cited.\n")
    world.git(clone, "add", "-A")
    code, payload = staged(world, clone)
    assert (code, located(payload["errors"])) == (1, [("E-CITE-UNKNOWN", "old.md")]), payload["errors"]
    world.git(clone, "reset", "-q", CONFIG)
    ahead = commit(world, clone, tmp_path, "clean.md edited, one commit ahead")
    assert ahead.returncode == 0, ahead.stdout + ahead.stderr
    world.git(clone, "add", CONFIG)
    code, payload = staged(world, clone)
    assert (code, located(payload["errors"])) == (1, [("E-CITE-UNKNOWN", "old.md")]), payload["errors"]


OUTCOME_NOTICE = ("tessr: notice[config]: this change edits citations.debt beside other files, so the default "
                  "branch's lists judge it until .tessera/registries.toml lands alone")
OUTCOME_NEXT = ("  next: commit .tessera/registries.toml alone and push it to origin main, then commit the other files "
                "and push it")


def mixed(world, tmp_path: Path, name: str, edited: str, text: str) -> Path:
    """A clone of the fixture, `old.md` added to `citations.debt` and `edited` written with
    `text`, both staged."""
    clone = outcomes_clone(world, tmp_path, name)
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    write_lf(clone / edited, text)
    world.git(clone, "add", "-A")
    return clone


def ran(world, tmp_path: Path, clone: Path, line: str) -> tuple[int, str]:
    """`line` run by a shell, its standard error merged into its output: the exit code and the output."""
    done = run_bounded(["sh", "-c", f"{line} 2>&1"], cwd=clone, env={**world.env, **shim(tmp_path)},
                       capture_output=True, encoding="utf-8")
    return done.returncode, done.stdout


def assert_the_notice_first(code: int, printed: str) -> None:
    """The run is refused, the outcome notice and its `next:` printed before `old.md`'s finding."""
    lines = printed.splitlines()
    assert code == 1 and lines[1:3] == [OUTCOME_NOTICE, OUTCOME_NEXT], printed
    assert lines[3].startswith("tessr: error[E-CITE-UNKNOWN]: old.md:"), printed


def test_ac393_a_debt_entry_beside_another_file_prints_the_outcome_notice_before_the_findings(world, tmp_path):
    """UGD-7.1.10.1: the full check, refusing a debt entry staged beside another file, prints one notice, before the
    findings, that the configuration lands alone first, with the landing as its `next:`; that `next:` followed, the
    configuration committed alone and pushed, then the other file, each commit passes the hook."""
    clone = mixed(world, tmp_path, "debt-notice", "clean.md", "Still nothing cited.\n")
    code, payload = staged(world, clone)
    assert (code, payload["outcome_held"]) == (1, {"lists": ["citations.debt"], "next": OUTCOME_NEXT.split(": ", 1)[1]}), \
        payload
    assert_the_notice_first(*ran(world, tmp_path, clone, "tessr check --tree staged"))
    alone = run_bounded(["git", "commit", "-q", "-m", "old.md accepted as debt", CONFIG], cwd=clone,
                        env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert alone.returncode == 0, alone.stdout + alone.stderr
    world.git(clone, "push", "-q", "origin", "main")
    rest = commit(world, clone, tmp_path, "clean.md edited")
    assert rest.returncode == 0, rest.stdout + rest.stderr


def test_ac393_the_hook_passes_a_debt_entry_beside_another_file_and_prints_nothing(world, tmp_path):
    """`HEAD` gives `old.md`'s finding already, in a file the commit does not change (AC-74)."""
    clone = mixed(world, tmp_path, "debt-passed", "clean.md", "Still nothing cited.\n")
    assert ran(world, tmp_path, clone, "git commit -q -m mixed") == (0, "")


def test_ac393_the_hook_passes_a_debt_entry_staged_alone_one_commit_ahead_and_prints_nothing(world, tmp_path):
    """The branch differs from the default branch by another commit, so the full check refuses the change for `old.md`'s
    finding, which `HEAD` gives already."""
    clone = outcomes_clone(world, tmp_path, "debt-ahead")
    world.git(clone, "checkout", "-q", "-b", "topic")
    write_lf(clone / "clean.md", "Still nothing cited.\n")
    world.git(clone, "add", "-A")
    assert ran(world, tmp_path, clone, "git commit -q -m ahead") == (0, "")
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    world.git(clone, "add", CONFIG)
    code, payload = staged(world, clone)
    assert (code, located(payload["errors"])) == (1, [("E-CITE-UNKNOWN", "old.md")]), payload["errors"]
    assert ran(world, tmp_path, clone, "git commit -q -m listed") == (0, "")


def test_ac393_the_hook_that_refuses_a_debt_entry_prints_the_outcome_notice_before_the_finding(world, tmp_path):
    """The entry beside an edit of `old.md` itself, which keeps its finding: the commit changes the file, so its finding
    is not left out."""
    clone = mixed(world, tmp_path, "debt-refused", "old.md", "See NOTE-9.\n\nOne line more.\n")
    assert_the_notice_first(*ran(world, tmp_path, clone, "git commit -q -m mixed"))


def test_ac393_an_outcome_only_change_and_a_clean_mixed_change_print_no_outcome_notice(world, tmp_path):
    """The outcome notice explains findings: an outcome-only change, judged with its own lists, holds none, and neither
    does a mixed change that refuses nothing."""
    clone = outcomes_clone(world, tmp_path, "debt-quiet")
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    world.git(clone, "add", CONFIG)
    code, payload = staged(world, clone)
    assert (code, "outcome_held" in payload) == (0, False), payload
    world.git(clone, "commit", "-q", "-m", "debt")
    world.git(clone, "push", "-q", "origin", "main")
    listed_too = (clone / CONFIG).read_text("utf-8").replace("history = []", 'history = ["clean.md"]')
    write_lf(clone / CONFIG, listed_too)
    write_lf(clone / "other.md", "Nothing.\n")
    world.git(clone, "add", "-A")
    checked = world.tessr(clone, "check", "--tree", "staged")
    assert checked.code == 0 and "notice[config]" not in checked.out, checked.out + checked.err


def test_ac393_a_debt_entry_removed_beside_another_file_is_a_tightening_and_prints_no_outcome_notice(world, tmp_path):
    """Removing a debt entry tightens: the tree's own list judges it at once, so the finding it uncovers is refused
    with no outcome notice, whatever else the commit changes."""
    registries = REGISTRIES.replace(LISTS, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    clone = outcomes_clone(world, tmp_path, "debt-tightened", registries)
    text = (clone / CONFIG).read_text("utf-8")
    assert text.count('debt = ["old.md"]\n') == 1, text
    write_lf(clone / CONFIG, text.replace('debt = ["old.md"]\n', ""))
    write_lf(clone / "clean.md", "Still nothing cited.\n")
    world.git(clone, "add", "-A")
    code, payload = staged(world, clone)
    assert (code, located(payload["errors"]), "outcome_held" in payload) == (
        1, [("E-CITE-UNKNOWN", "old.md")], False), payload


def test_ac393_a_declaration_passes_once_the_old_finding_is_debt_already(world, tmp_path):
    registries = REGISTRIES.replace(LISTS, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    clone = outcomes_clone(world, tmp_path, "landed", registries, {"other.md": "Nothing.\n"})
    text = (clone / CONFIG).read_text("utf-8")
    write_lf(clone / CONFIG, text.replace('debt = ["old.md"]\n', 'debt = ["new.md", "old.md"]\n') + SPECS)
    (clone / "docs/specs").mkdir(parents=True)
    write_lf(clone / "docs/specs/SPEC-1.md", "# SPEC-1 — One\n\nThe first spec.\n")
    write_lf(clone / "new.md", "See SPEC-7.\n")
    write_lf(clone / "old.md", "See NOTE-9.\nAnd SPEC-8.\n")
    world.git(clone, "add", "-A")
    code, payload = staged(world, clone)
    assert (code, payload["errors"]) == (0, []), payload["errors"]
    assert located(payload["debt"]) == [("E-CITE-UNKNOWN", "new.md"), ("E-CITE-UNKNOWN", "old.md"),
                                        ("E-CITE-UNKNOWN", "old.md")], payload["debt"]


def test_ac393_a_relocation_beside_a_debt_entry_is_refused_the_list_landing_first(world, tmp_path):
    clone = outcomes_clone(world, tmp_path, "relocated")
    moved = world.tessr(clone, "registry", "move", "notes", "--path", "docs/kept")
    assert moved.code == 0, moved.out + moved.err
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    world.git(clone, "add", "-A")
    code, payload = staged(world, clone)
    assert code == 1 and [item["code"] for item in payload["errors"]] == ["E-CHECK-RELOCATE"], payload["errors"]
    assert payload["errors"][0]["next"].startswith("commit the change to citations.debt alone"), payload["errors"][0]


def test_ac393_a_debt_entry_beside_another_configuration_change_is_judged_with_the_default_lists(world, tmp_path):
    clone = outcomes_clone(world, tmp_path, "debt-beside")
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    text = (clone / CONFIG).read_text("utf-8")
    write_lf(clone / CONFIG, text.replace('name = "outcomes"', 'name = "renamed"'))
    world.git(clone, "add", CONFIG)
    code, payload = staged(world, clone)
    assert code == 1 and ("E-CITE-UNKNOWN", "old.md") in located(payload["errors"]), payload["errors"]


def test_ac393_a_declaration_carries_a_dead_link_in_its_own_storage(world, tmp_path):
    clone = outcomes_clone(world, tmp_path, "linked", files={"other.md": "Nothing.\n"})
    (clone / "docs/specs").mkdir(parents=True)
    write_lf(clone / "docs/specs/SPEC-1.md", "# SPEC-1 — One\n\nSee [gone](gone.md).\n")
    write_lf(clone / "plain.md", "See [gone](gone.md).\n")
    listed(clone, '[citations]\nhistory = []\ndebt = ["docs/specs/SPEC-1.md", "plain.md"]\n', SPECS)
    world.git(clone, "add", "-A")
    code, payload = staged(world, clone)
    assert located(payload["debt"]) == [("E-LINK-TARGET", "docs/specs/SPEC-1.md")], payload["debt"]
    assert code == 1 and ("E-LINK-TARGET", "plain.md") in located(payload["errors"]), payload["errors"]


@pytest.mark.parametrize("key", ["history", "exclude"])
def test_ac393_a_declaration_carries_the_patterns_it_adds_for_its_own_findings_alone(world, tmp_path, key):
    """ADR-8.2 as amended: a declaration carries the entries it adds to all three outcome lists. A pattern added to
    `citations.history` or `citations.exclude` beside the declaration of `specs` takes `SPEC-7` in `kept/a.md`, a
    finding of `specs`, out of the verdict, while `NOTE-9` in the same file, a finding the default branch already
    judges with its own lists, stays an error."""
    clone = outcomes_clone(world, tmp_path, f"carried-{key}", files={"kept/a.md": "Nothing.\n"})
    (clone / "docs/specs").mkdir(parents=True)
    write_lf(clone / "docs/specs/SPEC-1.md", "# SPEC-1 — One\n\nThe first spec.\n")
    write_lf(clone / "kept/a.md", "See SPEC-7.\nAnd NOTE-9.\n")
    write_lf(clone / "old.md", "Nothing cited now.\n")
    listed(clone, f'[citations]\nhistory = []\n{key} = ["kept/**"]\n' if key == "exclude"
           else '[citations]\nhistory = ["kept/**"]\n', SPECS)
    world.git(clone, "add", "-A")
    code, payload = staged(world, clone)
    assert "E-CHECK-DECLARE" not in {item["code"] for item in payload["errors"]}, payload["errors"]
    assert code == 1 and located(payload["errors"]) == [("E-CITE-UNKNOWN", "kept/a.md")], payload["errors"]
    assert [item["found"] for item in payload["errors"]] == ["NOTE-9"], payload["errors"]
    history = payload.get("history")
    if key == "history":
        assert [(item["path"], item["address"]) for item in history] == [("kept/a.md", "SPEC-7")], history
    else:
        assert history is None, history


def test_ac141_an_outcome_only_change_names_the_lists_it_read(world, tmp_path):
    """AC-141 as amended: an outcome-only change is judged with the tree's own lists, so `check`'s and `brief`'s
    configuration lines carry `; outcome lists: <tree> (only the lists differ from the default branch)` and their
    `--json` `"outcome_lists"`; `resolve`, which reads no list, carries no such clause."""
    clone = outcomes_clone(world, tmp_path, "clause")
    clause = "; outcome lists: worktree (only the lists differ from the default branch)"
    for name, unchanged in (("check", world.tessr(clone, "check", "--verbose")),
                            ("brief", world.tessr(clone, "brief", "NOTE-1", "--verbose"))):
        assert "outcome lists:" not in unchanged.out, f"{name}: {unchanged.out}"
    listed(clone, '[citations]\nhistory = []\ndebt = ["old.md"]\n')
    checked = world.tessr(clone, "check", "--verbose")
    assert checked.code == 0, checked.out + checked.err
    line = next(text for text in checked.out.splitlines() if text.startswith("configuration: "))
    assert line.endswith(", and takes effect once it lands on origin/main" + clause), line
    assert world.tessr(clone, "check", "--json").json()["outcome_lists"] == "worktree"
    briefed = world.tessr(clone, "brief", "NOTE-1", "--verbose")
    line = next(text for text in briefed.out.splitlines() if text.startswith("configuration: "))
    assert line.endswith(clause), briefed.out
    assert world.tessr(clone, "brief", "NOTE-1", "--json").json()["outcome_lists"] == "worktree"
    resolved = world.tessr(clone, "resolve", "NOTE-1", "--verbose", "--json")
    assert "outcome_lists" not in resolved.json(), resolved.out
    assert "outcome lists:" not in world.tessr(clone, "resolve", "NOTE-1", "--verbose").out
    world.git(clone, "add", CONFIG)
    assert world.tessr(clone, "check", "--tree", "staged", "--json").json()["outcome_lists"] == "staged"
