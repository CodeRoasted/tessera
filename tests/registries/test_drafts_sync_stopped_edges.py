"""What the run after a stopped `tessr sync`, or a stopped validation, must not do (ADR-2.2, *A sync or a validation
killed after a grant ends at its next run*): take a draft whose title was edited for another document where the file
name holds the title, and print a `next:` that commits a part of what the two runs wrote.

The clone is on the branch `work`, which it pushed, with two drafts of `adr` that cite and link to each other and a
`notes.md` that cites both; for a validation, it drafts. The file names of `adr` hold the title."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest

from support.drafts import ADR, FILES, MOVES, TITLED
from support.failingwrites import DELETE, EXIT, PUBLISH, FailingWrites, files
from support.leading import CITES, landing_place
from support.linked import outcome
from support.pairs import Pair, pairs
from support.world import write_lf

COMMANDS = {"sync": ("sync",), "stop": ("draft", "stop")}
each_command = pytest.mark.parametrize("command", COMMANDS)
FINAL = "docs/adr/001-cache-reads.md"


def drafted(command: str):
    def prepare(world, clone: Path) -> None:
        assert world.tessr(clone, "setup", "converge").code == 0
        world.git(clone, "checkout", "-q", "-b", "work")
        if command == "stop":
            assert world.tessr(clone, "draft", "start").code == 0
        minted = [world.tessr(clone, "mint", "adr", title, "--provisional", "--json").json()
                  for title in ("Cache reads", "Batch writes")]
        for own, other in (minted, minted[::-1]):
            with (clone / own["path"]).open("a", encoding="utf-8", newline="\n") as file:
                file.write(f"\nBeside {other['id']}, in [its file]({Path(other['path']).name}).\n")
        write_lf(clone / "notes.md", "# Notes\n" + "".join(f"\n{draft['id']}, in [its file]({draft['path']}).\n"
                                                           for draft in minted))
        world.commit_all(clone, "two drafts")
        world.git(clone, "push", "-q", "origin", "work")
    return prepare


@pytest.fixture
def stopped(world):
    """`stopped(command, at)`: a copy whose run was ended just before its deletion numbered `at`."""
    makers = {command: pairs(world, f"edges-{command}", TITLED, FILES, drafted(command)) for command in COMMANDS}

    def stop(command: str, at: int) -> Pair:
        control = makers[command]()
        control.faults.arm(control.clone, after_push=True)
        assert control.run(*COMMANDS[command]).code == 0
        deletions = [index for index, (step, path) in enumerate(control.faults.steps())
                     if step == DELETE and path in deleted(control)]
        control.end()
        site = makers[command]()
        site.faults.arm(site.clone, EXIT, at=deletions[at], after_push=True, lasting=False)
        assert site.run(*COMMANDS[command]).code != 0 and site.faults.fired()
        site.faults.disarm()
        return site
    return stop


def deleted(site: Pair) -> set[str]:
    """The tracked files the working tree lost, and the Moves file, which a run may write before it deletes it."""
    return {MOVES, *site.world.git(site.clone, "ls-files", "--deleted").splitlines()}


@each_command
def test_a_draft_whose_title_was_edited_after_a_stop_is_refused_and_both_files_keep_their_bytes(stopped, command):
    # refs: AC-630
    """The new title gives another final path, where no file stands: the number's document is still the final file the
    stopped run wrote, and the edited draft is not it."""
    site = stopped(command, 0)
    draft = next(path for path in sorted((site.clone / "docs/adr").glob("DEC-draft-*.md"))
                 if "Cache reads" in path.read_text("utf-8").splitlines()[0])
    write_lf(draft, draft.read_text("utf-8").replace("Cache reads", "Cache every read", 1))
    before, shared = files(site.clone), site.shared()
    assert FINAL in before, sorted(before)
    refused = site.run(*COMMANDS[command], "--json")
    assert files(site.clone) == before, sorted(files(site.clone))
    assert refused.code == 1 and refused.error()["code"] == "E-SYNC-CONFLICT", refused.out
    assert site.shared() == shared


@pytest.mark.parametrize("at", [1, -1], ids=["second-deletion", "last-deletion"])
@each_command
def test_the_next_line_of_the_run_that_finishes_commits_what_both_runs_wrote(stopped, command, at):
    # refs: AC-630
    site = stopped(command, at)
    again = site.run(*COMMANDS[command])
    assert again.code == 0, again.err
    told = re.search(r"next: (git add .*?) && (git commit -m \"[^\"]*\" -- [^;&\n]+)", again.out)
    assert told, again.out
    for step in told.groups():
        site.world.git(site.clone, *shlex.split(step)[1:])
    left = site.world.git(site.clone, "status", "--short", "--untracked-files=all")
    assert left == "", f"{told[1]}\nleaves out:\n{left}"
    checked = site.run("check", "--tree", "HEAD")
    assert checked.code == 0, checked.out + checked.err


def retitled(world, command: str) -> tuple[Path, Path]:
    """A clone and its one draft, which no commit holds, retitled beside the final file that a stopped run left."""
    clone, faults = world.clone(world.seeded_remote(TITLED, FILES), "clone"), FailingWrites(world)
    assert world.tessr(clone, "setup", "converge", env=faults.env).code == 0
    world.git(clone, "checkout", "-q", "-b", "work")
    if command == "stop":
        assert world.tessr(clone, "draft", "start").code == 0
    draft = clone / world.tessr(clone, "mint", "adr", "Cache reads", "--provisional", "--json").json()["path"]
    faults.arm(clone, "ENOSPC", DELETE, name=draft.name, after_push=True, lasting=False)
    assert world.tessr(clone, *COMMANDS[command]).code == 1 and faults.fired() and (clone / FINAL).is_file()
    faults.disarm()
    write_lf(draft, draft.read_text("utf-8").replace("Cache reads", "Cache every read", 1))
    return clone, draft


@each_command
def test_a_draft_no_commit_holds_whose_title_was_edited_beside_its_final_file_takes_no_second_number(world, command):
    # refs: AC-630
    """The draft was never committed, so no earlier state gives its first title back. The final file the stopped run left,
    which no commit holds either, still says whose number it is."""
    clone, _ = retitled(world, command)
    before, granted = files(clone), world.remote_refs(clone, "refs/tessera/fetched/")
    refused = world.tessr(clone, *COMMANDS[command], "--json")
    assert files(clone) == before, sorted(path for path in files(clone) if path.startswith("docs/adr/"))
    assert refused.code == 1 and refused.error()["code"] == "E-SYNC-CONFLICT", refused.out
    assert world.remote_refs(clone, "refs/tessera/fetched/") == granted, "a second number was given"


@pytest.mark.parametrize("way", ["title-given-back", "final-file-committed"])
@each_command
def test_each_way_out_of_a_retitled_draft_ends_as_its_refusal_says(world, command, way):
    # refs: AC-630
    clone, draft = retitled(world, command)
    remote, kept, named = world.root / "remote.git", files(clone)[FINAL], draft.relative_to(clone).as_posix()
    refused = world.tessr(clone, *COMMANDS[command], "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-SYNC-CONFLICT", refused.out
    told, granted = refused.error(), world.remote_refs(remote, ADR)
    again = "validate again: tessr draft stop --plan" if command == "stop" else "sync again: tessr sync"
    assert told["location"] == FINAL and told["next"] == (
        f"if {FINAL} is another document, commit it; if it is the same one, give {named} back the title expected above, "
        f"and change the title once it has its number; then {again}"), told
    if way == "title-given-back":
        title = re.search(r'titled "([^"]*)"$', told["expected"])[1]
        write_lf(draft, draft.read_text("utf-8").replace("Cache every read", title, 1))
    else:
        world.git(clone, "add", FINAL)
        world.git(clone, "commit", "-q", "-m", "another document")
    ended = world.tessr(clone, *COMMANDS[command])
    assert ended.code == 0 and not draft.exists(), ended.out + ended.err
    held = {path: text for path, text in files(clone).items() if path.startswith("docs/adr/")}
    if way == "title-given-back":
        assert held == {FINAL: kept} and world.remote_refs(remote, ADR) == granted, "a second number was given"
        write_lf(clone / FINAL, kept.decode("utf-8").replace("Cache reads", "Cache every read", 1))
    else:
        own = "docs/adr/002-cache-every-read.md"
        assert set(held) == {FINAL, own} and held[FINAL] == kept, sorted(held)
        assert held[own].startswith("# DEC-2 \u2014 Cache every read\n".encode()), held[own]
        assert world.git(remote, "show", f"{ADR}:counter") == "2"
    world.commit_all(clone, "the way out taken")
    checked = world.tessr(clone, "check")
    assert checked.code == 0, checked.out + checked.err


@each_command
def test_a_citing_file_that_cannot_be_written_keeps_its_draft_until_the_next_run(world, command):
    # refs: AC-630
    clone = landing_place(world)
    if command == "stop":
        assert clone.run("draft", "start").code == 0
    draft = clone.run("mint", "dec", "Third", "--provisional", "--json").json()
    write_lf(clone.path / CITES, f"# Prose\n\nSee {draft['id']}.\n")
    clone.commit()
    clone.run("system", "engine", "stop")
    faults = FailingWrites(world)
    world.env.update(faults.env)
    faults.arm(clone.path, "EACCES", PUBLISH, name=Path(CITES).name)
    refused = clone.run(*COMMANDS[command])
    assert (refused.code, faults.fired(), (clone.path / draft["path"]).is_file()) == (1, True, True), outcome(refused)
    assert f"{CITES} could not be written or deleted after the numbers of dec were granted" in refused.err
    faults.disarm()
    done = clone.run(*COMMANDS[command])
    assert (done.code, (clone.path / CITES).read_text("utf-8")) == (0, "# Prose\n\nSee DEC-3.\n"), outcome(done)
    assert not (clone.path / draft["path"]).exists()
