"""What Tessera reads of git's text of a squash (ADR-6.2): how many separate
works it judges, the commits a clone lacks, a message that reads as a squash's, what stands at the file's name, and the
way through that the refusal prints, run to its end."""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys

import pytest

from support.rewritten import CITING, DEC_1, KEEP, NOTES, REGISTRIES, STALE, UNHOOKED, anchor, kept, listing, moved
from support.strangers import Bench, shown
from support.world import local_repo_with, on_its_path, WAIT_SECONDS, write_lf
from tessr.foundation.errors import operand

HEADER = "Squashed commit of the following:\n"
MOST = 32
"""The separate works of one squash that are judged."""
UNJUDGED = [f"tessr: notice[squash]: this squash takes {MOST + 1} separate works, more than {MOST}: neither the citations it "
            "moved nor the documents of its numbers are checked against them",
            "  next: ask for each branch that you squashed: tessr check --tree staged --was <branch>"]


def listed(*commits: str, message: str = "work") -> str:
    """The text git writes for a squash of `commits`."""
    return HEADER + "".join(f"\ncommit {commit}\nAuthor: Test <test@example.invalid>\nDate:   Thu Jan 1 00:00:00 2026 +0000\n\n"
                            f"    {message}\n" for commit in commits)


def verdict(bench: Bench, *argv: str) -> tuple[int, list[tuple[str, str, str, str]]]:
    """The exit code of `check` on the staged tree and its findings: code, place, expected and found."""
    answer = json.loads(bench.tessr("check", "--tree", "staged", *argv, "--json"))
    assert "errors" in answer, answer
    return answer["exit"], sorted((one["code"], one["location"], one["expected"], one["found"]) for one in answer["errors"])


# -- separate works ----------------------------------------------------------------------------------------------------------------------

def branches(bench: Bench, count: int) -> str:
    """`count` branches forked from one commit, `topic` among them, squashed together on `main`, no hook run: O of `topic`."""
    old = bench.forked()
    root = bench.here.at("topic~")
    names = ["topic"]
    for number in range(count - 1):
        bench.git("switch", "-q", "-C", f"b{number}", root)
        bench.commit({f"b{number}.md": "Not cited.\n"})
        names.append(f"b{number}")
    bench.git("switch", "-q", "main")
    bench.git(*UNHOOKED, "merge", "-q", "--squash", *names)
    return old


def test_a_squash_of_thirty_two_works_is_judged(world):
    # refs: AC-draft-f3c4e1-1, ADR-6.2
    bench = Bench(world)
    old = branches(bench, MOST)
    lines = shown(bench.git("commit", "--no-edit", code=1))
    assert lines[0] == moved("squash", old) and not any("separate works" in line for line in lines), lines


@pytest.mark.parametrize("file", ["SQUASH_MSG", "MERGE_MSG"])
def test_a_squash_of_more_works_is_told_not_judged_and_each_branch_can_be_asked_about(world, file):
    # refs: AC-draft-f3c4e1-1, ADR-6.2
    bench = Bench(world)
    old = branches(bench, MOST + 1)
    git_dir = bench.here.repo / ".git"
    if file == "MERGE_MSG":
        (git_dir / "SQUASH_MSG").rename(git_dir / "MERGE_MSG")
    assert verdict(bench) == (0, [])
    assert shown(bench.tessr("check", "--tree", "staged", code=0)) == UNJUDGED
    asked = shown(bench.tessr("check", "--tree", "staged", "--was", "topic", code=1))
    assert moved("rewrite", old) in asked, asked
    lines = shown(bench.git("commit", "--no-edit"))
    assert lines == UNJUDGED, lines


def test_the_hook_of_the_squash_itself_tells_that_more_works_are_not_judged(world):
    # refs: AC-draft-f3c4e1-1, ADR-6.2
    bench = Bench(world)
    branches(bench, MOST + 1)
    bench.git("reset", "-q", "--hard")
    lines = shown(bench.git("merge", "-q", "--squash", "topic", *(f"b{number}" for number in range(MOST))))
    assert lines == UNJUDGED, lines


def test_a_branch_is_asked_about_while_the_text_of_its_squash_stands(world):
    # refs: AC-642, AC-draft-f3c4e1-1
    bench = Bench(world)
    old = bench.squashed()
    assert (bench.here.repo / ".git/SQUASH_MSG").is_file()
    assert shown(bench.tessr("check", "--tree", "staged", "--was", "topic", code=1))[0] == moved("rewrite", old)


# -- commits that the clone lacks -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("count, more", [(5, ""), (7, " and 2 more")])
def test_of_the_commits_that_the_clone_lacks_five_are_named(world, count, more):
    # refs: AC-draft-f3c4e1-1, AC-642, ADR-6.2
    bench = Bench(world)
    lost = [f"{number}" * 40 for number in (7, 3, 9, 1, 5, 2, 8)[:count]]
    old = bench.squashed()
    text = bench.here.repo / ".git/SQUASH_MSG"
    write_lf(text, text.read_text("utf-8") + listed(*lost).removeprefix(HEADER))
    named, = [line for line in shown(bench.tessr("check", "--tree", "staged", code=1)) if "notice[squash]" in line]
    opened = "tessr: notice[squash]: this squash lists " + ", ".join(one[:12] for one in lost[:5]) + more
    assert named.startswith(opened) and "which this clone does not hold: what it moved in the citations of" in named, named
    assert not any(one[:12] in named for one in lost[5:]) and ("more" in named) is bool(more), named
    assert verdict(bench) == (1, [STALE]) and old


# -- a message that reads as a squash's ---------------------------------------------------------------------------------------------------------

def test_a_message_that_opens_as_a_squash_does_takes_no_finding_away(world):
    # refs: AC-draft-f3c4e1-1, AC-642, ADR-6.2
    """The tree holds a citation of nothing, and a line of an earlier commit whose section moves in what is staged; the
    message lists the commit that wrote that line, one that the clone lacks, or both."""
    bench = Bench(world)
    bench.git("switch", "-q", "-c", "work")
    wrote = bench.commit({NOTES: CITING})
    bench.write(DEC_1, listing("New.", "Alpha.", "Beta."))
    bench.write("other.md", "See DEC-9.\n")
    bench.git("add", "-A")
    message = bench.here.repo / ".git/MERGE_MSG"
    message.unlink(missing_ok=True)
    code, plain = verdict(bench)
    assert code == 1 and {code for code, *_ in plain} == {"E-CITE-STALE", "E-CITE-UNKNOWN"}, plain
    for commits in ((wrote,), ("f" * 40,), (wrote, "f" * 40), (wrote, bench.here.at("HEAD~"))):
        write_lf(message, listed(*commits))
        told, found = verdict(bench)
        assert told >= code and set(plain) <= set(found), (commits, found)


def test_a_squash_committed_and_picked_without_a_commit_takes_no_finding_away(world):
    # refs: AC-draft-f3c4e1-1, ADR-6.2
    """Git itself leaves the message of the commit picked, and nothing that says a cherry-pick goes on."""
    bench = Bench(world)
    bench.forked(notes={NOTES: CITING + "See DEC-9.\n"})
    bench.git("switch", "-q", "main")
    bench.git(*UNHOOKED, "merge", "-q", "--squash", "topic")
    bench.git("commit", "-q", "--no-verify", "--no-edit")
    picked = bench.here.at()
    bench.git("switch", "-q", "-c", "release", "HEAD~")
    bench.git("cherry-pick", "-n", picked)
    message = bench.here.repo / ".git/MERGE_MSG"
    text = message.read_text("utf-8")
    assert text.startswith(HEADER) and not (bench.here.repo / ".git/CHERRY_PICK_HEAD").exists()
    told, found = verdict(bench)
    message.unlink()
    code, plain = verdict(bench)
    assert told >= code == 1 and set(plain) <= set(found), (plain, found)


def test_a_line_whose_address_holds_nothing_stays_refused_beside_such_a_message(world):
    # refs: AC-draft-f3c4e1-1, AC-642, ADR-6.2
    """The message lists the work that wrote the line, which the clone holds, and `main` has dropped the item since."""
    bench = Bench(world)
    bench.git("switch", "-q", "-c", "topic")
    wrote = bench.commit({NOTES: "Beta is DEC-1.2.\n"})
    bench.git("switch", "-q", "main")
    bench.commit({DEC_1: listing("Beta.")})
    bench.write(NOTES, "Beta is DEC-1.2.\n")
    bench.git("add", "-A")
    message = bench.here.repo / ".git/MERGE_MSG"
    message.unlink(missing_ok=True)
    code, plain = verdict(bench)
    assert code == 1 and [place for _, place, *_ in plain] == ["notes.md:1:9"], plain
    write_lf(message, listed(wrote))
    told, found = verdict(bench)
    print(plain, found)
    assert told >= code and [place for _, place, *_ in found] == ["notes.md:1:9"], found


# -- what stands at the name -----------------------------------------------------------------------------------------------------------------------

def _linked(path, bench) -> None:
    aside = bench.here.repo.parent / "aside"
    write_lf(aside, path.read_text("utf-8"))
    path.unlink()
    path.symlink_to(aside)


def _dangling(path, _bench) -> None:
    path.unlink()
    path.symlink_to(path.parent / "nothing-stands-here")


def _to_a_pipe(path, bench) -> None:
    pipe = bench.here.repo.parent / "pipe"
    os.mkfifo(pipe)
    path.unlink()
    path.symlink_to(pipe)


def _folder(path, _bench) -> None:
    path.unlink()
    path.mkdir()


def _pipe(path, _bench) -> None:
    path.unlink()
    os.mkfifo(path)


STANDING = {"a-link": (_linked, "a symbolic link"), "a-link-to-nothing": (_dangling, "a symbolic link"),
            "a-link-to-a-pipe": (_to_a_pipe, "a symbolic link"), "a-folder": (_folder, "a folder"), "a-pipe": (_pipe, "a named pipe")}
AT_ONCE = 45
"""Seconds past which a command is taken to wait for what no one writes. The processor may be shared by many."""


def at_once(bench: Bench, argv: list[str], pipes: list) -> tuple[int, str]:
    """`argv` run, or the test failed once it has waited; each of `pipes` is then opened and closed, which frees a reader."""
    env = {**bench.here.world.env, "GIT_EDITOR": "false"}
    proc = subprocess.Popen(on_its_path(argv, env), cwd=bench.here.repo, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        out, _ = proc.communicate(timeout=AT_ONCE)
    except subprocess.TimeoutExpired:
        for pipe in pipes:
            with contextlib.suppress(OSError):  # no one reads this one
                os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))
        proc.kill()
        proc.communicate(timeout=WAIT_SECONDS)
        raise AssertionError(f"{argv} still waited {AT_ONCE} s after it started") from None
    return proc.returncode, out.decode("utf-8")


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root has a rule of its own")
@pytest.mark.parametrize("file", ["SQUASH_MSG", "MERGE_MSG"])
@pytest.mark.parametrize("what", [pytest.param(what, marks=pytest.mark.skipif(
    os.name == "nt" and what != "a-folder", reason="Windows has no pipe at a path, and asks a right of who makes a link")) for what in STANDING])
def test_what_is_no_ordinary_file_at_the_name_is_refused_at_once_and_not_read(world, file, what):
    # refs: AC-draft-f3c4e1-1, ADR-6.2, ADR-29.2.5
    bench = Bench(world)
    bench.squashed()
    git_dir = bench.here.repo / ".git"
    path = git_dir / file
    if file == "MERGE_MSG":
        (git_dir / "SQUASH_MSG").rename(path)
    placed, named = STANDING[what]
    placed(path, bench)
    pipes = [one for one in (path, bench.here.repo.parent / "pipe") if one.is_fifo()]
    before = bench.here.at()
    code, out = at_once(bench, ["tessr", "check", "--tree", "staged"], pipes)
    lines = [line for line in out.split("\n") if line.startswith(("tessr: error[", "  next: "))]
    assert code == 2 and len(lines) == 2 and lines[0].startswith("tessr: error[E-GIT]: ") and "E-CITE-STALE" not in out, out
    where = lines[0].removeprefix("tessr: error[E-GIT]: ").partition(": ")[0]
    assert where.endswith(file), out
    assert lines[0] == (f"tessr: error[E-GIT]: {where}: a file of the git directory cannot be read; expected its bytes, found "
                        f"{named}.")
    assert lines[1] == f"  next: make it a file that you can read: {operand(where)}"
    code, out = at_once(bench, ["git", "commit", "-m", "work"], pipes)
    assert code != 0 and "error[E-GIT]" in out and bench.here.at() == before, out


# -- the way through, to its end ---------------------------------------------------------------------------------------------------------------------

TITLED = {"plain": "New.", "quotes": 'Say "go" \\ now', "expansions": "$(tessr fix)`tessr fix`", "operators": "One; two && three",
          "escape": "A\x1b[1mb"}
NAMED = {"operators": "a;b.md", "space": "two words.md", "dash": "-O.md", "line-feed": "\nb.md"}


@pytest.mark.parametrize("title, name", [
    *(pytest.param(title, NOTES, id=f"title-{kind}") for kind, title in TITLED.items()),
    *(pytest.param("New.", name, id=f"name-{kind}", marks=pytest.mark.skipif(
        kind == "line-feed" and sys.platform != "linux", reason="a file name that holds a line feed is tried on Linux alone"))
      for kind, name in NAMED.items())])
def test_the_line_that_keeps_the_text_as_written_makes_the_commit_whatever_the_title_and_the_name(world, title, name):
    # refs: AC-draft-f3c4e1-1, AC-642, ADR-6.2
    bench = Bench(world)
    old = bench.squashed(new=title, notes={name: CITING})
    before = bench.here.at()
    steps = [line for line in shown(bench.git("commit", code=1)) if line.startswith("  next: ")]
    assert len(steps) == 1 and steps[0].endswith(": " + KEEP), steps
    for shell in ("sh", "bash") if os.name != "nt" else ("sh",):
        bench.git("reset", "-q", "--soft", before)
        bench.git(*UNHOOKED, "reset", "-q", "--hard", before)
        bench.git(*UNHOOKED, "merge", "-q", "--squash", "topic")
        command, words = steps[0][-len(KEEP):].split("; then ")
        assert words == "commit the squash", steps
        moved_away = bench.pasted(shell, command.encode("utf-8"))
        assert moved_away.returncode == 0, (shell, moved_away)
        done = bench.git("commit", "--no-edit")
        assert all(line in shown(done) for line in kept(old)), (shell, done)
        assert bench.git("show", f"HEAD:{name}") == CITING.encode("utf-8") and bench.here.at("HEAD~") == before


def test_the_anchor_and_the_words_of_a_plain_squash_stay(world):
    # refs: AC-642
    bench = Bench(world)
    old = bench.squashed()
    lines = shown(bench.git("commit", code=1))
    assert lines[0] == moved("squash", old) and lines[-1] == anchor(), lines


def test_an_ordinary_clone_with_neither_text_is_checked_and_commits(world):
    # refs: ADR-6.2, AC-642
    """What every clone is on every day, and on every system: nothing stands at either name."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 \u2014 First\n\n- Alpha.\n"}, REGISTRIES, adopt=("docs/dec",))
    assert world.tessr(repo, "setup", "hooks").code == 0
    assert not any((repo / ".git" / name).exists() for name in ("SQUASH_MSG", "MERGE_MSG"))
    write_lf(repo / "notes.md", "Alpha is DEC-1.1.\n")
    world.git(repo, "add", "notes.md")
    for argv in (("check",), ("check", "--tree", "staged")):
        told = world.tessr(repo, *argv)
        assert told.code == 0, told
    before = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "commit", "-q", "-m", "notes")
    assert world.git(repo, "rev-parse", "HEAD~") == before
