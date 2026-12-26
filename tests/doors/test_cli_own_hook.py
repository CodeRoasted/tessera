"""A project's own `post-merge` or `post-rewrite` hook that begins with Tessera's line (ADR-26.2.18, AC-320): its input is
the list git gives, its last command runs whatever was found, and Tessera says there what its own hook says. The line is
taken from what `tessr setup hooks` prints. A line that still ends such a hook is named. Then the command run with no
input, from git's own record alone (AC-641)."""

from __future__ import annotations

import os
import re
import shutil

import pytest

from support.managers import HUSKY_H, HUSKY_WRAPPER
from support.rewritten import (CITING, DEC_1, GATES, HOOKS, NOTES, SETTLE, SHIFTED, STAGED, STALE, UNHOOKED, Desk, anchor,
                               desk, either, forked, listing, moved, said)
from support.world import write_lf

THEIRS = ".git/theirs"
"""What the project's own command writes."""
KEEPS_ITS_INPUT = f"cat > {THEIRS}\necho the end >> {THEIRS}\n"
UNMOVED = listing("Alpha.", "Beta.", "Gamma.")


def own(here: Desk, hook: str, text: str, folder: str = ".git/hooks") -> None:
    write_lf(here.repo / folder / hook, text)
    (here.repo / folder / hook).chmod(0o755)


def setup_lines(here: Desk) -> list[str]:
    done = here.tessr("setup", "hooks")
    assert (done.code, done.err) == (0, ""), done.out + done.err
    return done.out.splitlines()


def given(here: Desk, hook: str) -> str:
    """The line `tessr setup hooks` gives for the project's own `hook`, which holds no line of Tessera's."""
    lines = setup_lines(here)
    at = next(at for at, line in enumerate(lines) if f"{hook}: a {hook} hook Tessera did not write" in line)
    return lines[at + 1].split(': "', 1)[1].removesuffix('"')


def theirs(here: Desk) -> str:
    assert (here.repo / THEIRS).is_file(), "the project's own command, below the line, did not run"
    return here.read(THEIRS)


def told(old: str, step: str = "rebase") -> list[str]:
    return [moved(step, old), either(old), anchor(), f"tessr: the {step} is made, and {SETTLE}"]


# -- the whole hook runs ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("operation", ["rebase", "amend"])
@pytest.mark.parametrize("strict", ["", "set -e\n"], ids=["plain", "set-e"])
@pytest.mark.parametrize("finds", [True, False], ids=["moved", "nothing-moved"])
def test_the_projects_hook_keeps_gits_list_and_runs_to_its_end(world, operation, strict, finds):
    # refs: AC-320, ADR-26.2.18
    after = SHIFTED if finds else UNMOVED
    here = desk(world)
    first = here.topic({"other.md": "Not cited.\n"})
    old = here.commit({NOTES: CITING})
    own(here, "post-rewrite", f"#!/bin/sh\n{KEEPS_ITS_INPUT}")
    own(here, "post-rewrite", f"#!/bin/sh\n{strict}{given(here, 'post-rewrite')}\n{KEEPS_ITS_INPUT}")
    if operation == "rebase":
        here.land({DEC_1: after})
        lines = here.said("rebase", "main")
        listed = [f"{first} {here.at('HEAD~1')}", f"{old} {here.at()}"]
    else:
        here.write({DEC_1: after})
        here.must("add", "-A")
        lines = here.said("commit", "--amend", "--no-verify", "--no-edit")
        listed = [f"{old} {here.at()}"]
    assert theirs(here).splitlines() == [*listed, "the end"], "the list git gives, byte for byte, and the last command"
    assert lines == (told(old, operation) if finds else [])


def test_a_post_merge_hook_of_the_projects_own_runs_to_its_end_at_a_finding(world):
    # refs: AC-320, ADR-26.2.18
    here, _ = forked(world)
    here.must("switch", "-q", "main")
    own(here, "post-merge", f"#!/bin/sh\necho merged > {THEIRS}\n")
    own(here, "post-merge", f"#!/bin/sh\nset -e\n{given(here, 'post-merge')}\necho merged > {THEIRS}\n")
    done = here.git("merge", "--no-ff", "--no-verify", "--no-edit", "topic")
    assert done.returncode == 0 and "error[E-CITE-STALE]: notes.md:1:10: " in done.stdout + done.stderr, done.stdout + done.stderr
    assert theirs(here) == "merged\n"


def test_a_squash_speaks_through_a_post_merge_hook_of_the_projects_own(world):
    # refs: AC-320, AC-642, ADR-26.2.18
    here, old = forked(world)
    here.must("switch", "-q", "main")
    own(here, "post-merge", f"#!/bin/sh\n{GATES['post-merge']}\necho $1 > {THEIRS}\n")
    assert here.said("merge", "--squash", "topic") == [moved("squash", old), either(None), anchor(), STAGED]
    assert theirs(here) == "1\n", "git's word for a squash"


@pytest.mark.parametrize("hook", ["post-merge", "post-rewrite"])
def test_with_no_tessr_on_the_path_the_rest_of_the_projects_hook_runs(world, hook):
    # refs: AC-320, ADR-26.2.18
    here, _ = forked(world)
    own(here, hook, f"#!/bin/sh\nset -e\n{KEEPS_ITS_INPUT}")
    own(here, hook, f"#!/bin/sh\nset -e\n{given(here, hook)}\necho ran > {THEIRS}\n")
    here.env["PATH"] = "/usr/bin:/bin"
    if hook == "post-merge":
        here.must("switch", "-q", "main")
        done = here.git("merge", "--no-ff", "--no-verify", "--no-edit", "topic")
    else:
        done = here.git("rebase", "main")
    assert done.returncode == 0 and theirs(here) == "ran\n"
    assert re.search("tessr: (command )?not found", done.stderr), done.stderr  # dash's words, or bash's, the `sh` of Windows and macOS


@pytest.mark.parametrize("finds", [True, False], ids=["moved", "nothing-moved"])
def test_under_husky_9_the_line_leaves_the_rest_of_its_script_the_list(world, finds):
    # refs: AC-320, ADR-26.2.18
    """Husky runs the script with `sh -e`."""
    here, old = forked(world, after=SHIFTED if finds else UNMOVED)
    wrappers = here.repo / ".husky/_"
    wrappers.mkdir(parents=True)
    write_lf(wrappers / "h", HUSKY_H)
    for hook in HOOKS:
        own(here, hook, HUSKY_WRAPPER, ".husky/_")
    here.must("config", "core.hooksPath", ".husky/_")
    line = given(here, "post-rewrite")
    write_lf(here.repo / ".husky/post-rewrite", f"{line}\n{KEEPS_ITS_INPUT}")
    assert here.said("rebase", "main") == (told(old) if finds else [])
    assert theirs(here).splitlines() == [f"{old} {here.at()}", "the end"]


# -- what setup says of the line ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("hook, line", [
    ("post-merge", "tessr system post-merge || true"),
    ("post-merge", "tessr system post-merge || exit $?"),
    ("post-rewrite", "tessr system post-rewrite $1 </dev/null || true"),
    ("post-rewrite", 'tessr system post-rewrite "$1" </dev/null || true'),
    ("post-rewrite", "tessr system post-rewrite $1 || exit $?"),
])
def test_a_line_that_does_no_harm_is_recognised_with_no_notice(world, hook, line):
    # refs: AC-320, ADR-26.2.18
    """`|| exit $?` does none where no command follows it: a comment is no command."""
    here = desk(world)
    below = "# the end\n" if "exit" in line else "echo ran\n"
    own(here, hook, f"#!/bin/sh\n# the team's\n{line}\n{below}")
    assert setup_lines(here)[:4] == [f"unchanged .git/hooks/{hook}" for hook in HOOKS]
    assert not any("notice[hook]" in line for line in setup_lines(here))
    answer = here.tessr("setup", "hooks", "--json").json()
    assert not {"foreign", "lost", "stops"} & set(answer), answer


@pytest.mark.parametrize("hook, line", [
    ("post-merge", "tessr system post-merge || exit $?"),
    ("post-rewrite", "tessr system post-rewrite $1 || exit $?"),
    ("post-rewrite", 'tessr system post-rewrite "$1" || exit $?'),
])
def test_a_line_that_ends_the_projects_hook_at_a_finding_is_named(world, hook, line):
    # refs: AC-320, ADR-26.2.18, UGD-7
    here = desk(world)
    script = f"#!/bin/sh\n# the team's\n{line}\necho merged\n"
    own(here, hook, script)
    lines = setup_lines(here)
    at = next((at for at, line in enumerate(lines) if "notice[hook]" in line), None)
    assert at is not None, f"nothing is said of a line that ends the hook: {lines}"
    assert lines[at:at + 2] == [
        f"tessr: notice[hook]: .git/hooks/{hook}:3: this line ends the hook at a finding, and the commands below it do not run",
        f'  next: write that line: "{GATES[hook]}"'] and sum("notice[hook]" in line for line in lines) == 1, lines
    answer = here.tessr("setup", "hooks", "--json").json()
    assert answer["stops"] == [{"path": f".git/hooks/{hook}", "line": 3, "runs": f"tessr system {hook}"}], answer
    assert "lost" not in answer, answer
    assert here.read(f".git/hooks/{hook}") == script, "it is the project's"


@pytest.mark.parametrize("hook", ["pre-commit", "pre-merge-commit"])
def test_in_a_hook_that_must_refuse_the_line_that_lets_it_go_on_is_no_gate(world, hook):
    # refs: AC-320, ADR-26.2.18
    here = desk(world)
    own(here, hook, f"#!/bin/sh\ntessr system {hook} || true\necho linted\n")
    lines = [line for line in setup_lines(here) if "notice[hook]" in line or line.startswith("  next: make it")]
    assert lines == [
        f"tessr: notice[hook]: .git/hooks/{hook}:2: this line runs tessr system {hook}, but only the hook's first command, in "
        "an exact form, is known to run with its verdict",
        f'  next: make it the first command of that hook, after its #! line: "tessr system {hook} || exit $?"']


@pytest.mark.parametrize("hook", ["post-merge", "post-rewrite"])
def test_a_line_below_another_command_is_named_with_the_line_that_does_no_harm(world, hook):
    # refs: AC-320, ADR-26.2.18, UGD-7
    here = desk(world)
    own(here, hook, f"#!/bin/sh\necho first\n{GATES[hook]}\n")
    lines = [line for line in setup_lines(here) if "notice[hook]" in line or line.startswith("  next: make it")]
    assert len(lines) == 2 and lines[0].startswith(f"tessr: notice[hook]: .git/hooks/{hook}:3: this line runs tessr system {hook}")
    assert lines[1] == f'  next: make it the first command of that hook, after its #! line: "{GATES[hook]}"'


def test_a_hook_that_asks_no_engine_writes_nothing_in_the_clones_folder_of_the_engine(world):
    # refs: ADR-29.2.5, ADR-26.2.18
    """The hook reads the commits by itself. The views that the engine left are gone first, so one written anew shows."""
    here = desk(world)
    old = here.topic({"plain.md": "Not cited.\n"}, {"other.md": "Not cited.\n"})
    folder, scratch = here.repo / ".git/tessera", here.world.root / "scratch"
    here.tessr("system", "engine", "stop")
    shutil.rmtree(folder / "view")
    scratch.mkdir()
    here.env["TMPDIR"] = here.env["TEMP"] = here.env["TMP"] = str(scratch)
    before = sorted(str(path) for path in folder.rglob("*"))
    here.write({"plain.md": "Still not cited.\n"})
    here.must("add", "-A")
    here.must("commit", "-q", "--no-verify", "--amend", "-m", "amended")
    assert here.at() != old
    assert sorted(str(path) for path in folder.rglob("*")) == before
    assert list(scratch.iterdir()) == [], "nor is anything left where the view stood"


# -- with no input ------------------------------------------------------------------------------------------------------------------

NO_INPUT = pytest.mark.parametrize("given", ["</dev/null", pytest.param("<&-", marks=pytest.mark.skipif(
    os.name == "nt", reason="a shell closes the standard input")), pytest.param("0>/dev/null", marks=pytest.mark.skipif(
        os.name == "nt", reason="a shell opens the standard input for writing alone"))], ids=["empty", "closed", "write-only"])


def _without_input(here: Desk, given: str = "</dev/null") -> None:
    own(here, "post-rewrite", f"#!/bin/sh\ntessr system post-rewrite $1 {given}\necho $? > .git/code\n")


@NO_INPUT
@pytest.mark.parametrize("backend", [(), ("--apply",)], ids=["merge", "apply"])
def test_a_rebase_that_stopped_is_judged_from_gits_own_record(world, backend, given):
    # refs: AC-641, ADR-26.2.18
    here = desk(world)
    here.land({"other.md": "One.\n"})
    old = here.topic({NOTES: CITING}, {"other.md": "One, of the branch.\n"})
    here.land({DEC_1: SHIFTED, "other.md": "One, of main.\n"})
    _without_input(here, given)
    assert here.said("rebase", *backend, "main", code=1) == []
    here.write({"other.md": "One, of both.\n"})
    here.must("add", "-A")
    here.env["GIT_EDITOR"] = "true"
    assert here.said("rebase", "--continue") == told(old)


@NO_INPUT
def test_a_rebase_and_an_amend_are_judged_from_gits_own_record(world, given):
    # refs: AC-641, ADR-26.2.18
    here, old = forked(world)
    _without_input(here, given)
    assert here.said("rebase", "main") == told(old)
    amended = here.at()
    here.write({DEC_1: listing("Newer.", "New.", "Alpha.", "Beta.")})
    here.must("add", "-A")
    assert here.said("commit", "--amend", "--no-verify", "--no-edit") == [
        moved("amend", amended, title="New."), either(amended, "New.", "Newer."), anchor(),
        f"tessr: the amend is made, and {SETTLE}"]


@NO_INPUT
def test_a_rebase_that_applied_patches_in_one_go_is_said_not_checked(world, given):
    # refs: AC-641, ADR-26.2.18
    here, _ = forked(world)
    _without_input(here, given)
    lines = here.said("rebase", "--apply", "main")
    assert here.read(".git/code") == "1\n"
    assert len(lines) == 2 and lines[0].startswith("tessr: error[E-CLI-USAGE]: ") and \
        "what the rebase or the amend moved is not checked" in lines[0] and lines[1] == "  next: tessr check --was ORIG_HEAD", lines
    assert here.verdict("--was", "ORIG_HEAD") == [STALE]


@NO_INPUT
def test_an_amend_that_git_kept_no_record_of_is_said_not_checked(world, given):
    # refs: ADR-26.2.18
    here = desk(world)
    here.must("config", "core.logAllRefUpdates", "false")
    (here.repo / ".git/logs/HEAD").unlink()
    here.topic({NOTES: CITING})
    _without_input(here, given)
    here.write({DEC_1: SHIFTED})
    here.must("add", "-A")
    lines = here.said("commit", "--amend", "--no-verify", "--no-edit")
    assert here.read(".git/code") == "1\n"
    assert len(lines) == 2 and lines[0].startswith("tessr: error[E-CLI-USAGE]: ") and \
        lines[1] == "  next: have the tool that runs this hook pass its standard input to the command", lines


def test_an_earlier_rebase_is_not_taken_for_the_one_that_ends_now(world):
    # refs: ADR-26.2.18
    """The record a rebase leaves is its own: a hook run with no input, no rebase in progress, names no old tip."""
    here, _ = forked(world)
    here.must(*UNHOOKED, "rebase", "-q", "main")
    done = here.sh("tessr system post-rewrite rebase </dev/null")
    lines = said(done.stdout + "\n" + done.stderr)
    assert done.returncode == 1 and lines[1:] == ["  next: tessr check --was ORIG_HEAD"], lines


def test_a_commit_that_is_no_amend_is_not_taken_for_one(world):
    # refs: ADR-26.2.18
    """The last two entries of the reflog are a commit and its parent."""
    here = desk(world)
    here.topic({NOTES: CITING}, {DEC_1: SHIFTED})
    done = here.sh("tessr system post-rewrite amend </dev/null")
    lines = said(done.stdout + "\n" + done.stderr)
    assert done.returncode == 1 and lines[0].startswith("tessr: error[E-CLI-USAGE]: ") and len(lines) == 2, lines
