"""What an act prints while a git operation of its reader is under way: a merge, a cherry-pick, a revert, a squash merge,
a rebase, `git am`, a conflict. The line waits for the end of that operation, whose commit holds no file of ours; run too
soon, it takes no file of the operation; and an act that stages what it writes, `setup clear` and `registry move`, writes
nothing there. The reader ends his operation in every case."""

from __future__ import annotations

import re

import pytest

from support.operations import BROUGHT, OPERATIONS, SECOND, begin, end, resolve, under_way
from support.printed import (ACTS, CITING, CONFIG, DOCUMENT, PARTLY, SPEC, TOKEN, Scene, commands, index, plain, printed,
                             renumber, renumbered, tree)
from support.view import ok
from support.world import write_lf

STAGING = ("clear", "move", "move-with-agents")
"""The acts that stage what they write."""
OTHERS = [name for name in ACTS if name not in STAGING]
THEIRS = {PARTLY, BROUGHT, SECOND}
"""The files of the operations."""
EVERY_STATE = pytest.mark.parametrize("how", OPERATIONS)


def first(how: str, then: str = "") -> str:
    return f"finish the {OPERATIONS[how].word} first; then{then}: "


def everything(at: Scene) -> tuple:
    git = at.world.git
    return tree(at), index(at), git(at.repo, "rev-parse", "HEAD"), git(at.repo, "ls-remote", "origin"), under_way(at)


def waits_then_lands(world, tmp_path, name: str, how: str, where: str = "") -> None:
    at = Scene(world, tmp_path, ACTS[name].prepare(world), where, strangers=False)
    begin(at, how)
    write_lf(at.repo / ".env", TOKEN)
    done = at.tessr(*ACTS[name].argv(at))
    assert done.code == 0, at.story()
    assert len([text for text in done.out.splitlines() if "next: " in text]) == 1, at.story()
    line = printed(done)
    said = line.replace(f"cd {at.repo.as_posix()} && ", "")
    assert said.startswith(first(how)), line
    own = re.findall(r"git commit -m \"[^\"]+\" -- ([^;&]+?)(?= && |; |$)", said)
    assert len(own) == said.count("git commit ") == 1, f"a commit that does not name its files: {line}"
    assert plain(own[0].split(" ")) == plain(ACTS[name].files), line
    if name != "draft-stop" and OPERATIONS[how].word != "rebase":  # git leaves the branch while it rebases
        assert ACTS[name].reads(said.removeprefix(first(how))), line
    assert line.count(f"cd {at.repo.as_posix()} && ") == (len(commands(line)) if where else 0), line
    end(at, how)
    ended = world.git(at.repo, "rev-parse", "HEAD")
    assert not {path for paths in at.commits() for path in paths} & set(ACTS[name].files), \
        "the operation has taken a file of ours\n" + at.story()
    for command in commands(line):
        assert at.run(command).returncode == 0, at.story()
    assert [plain(paths) for paths in at.commits(ended)] == [plain(ACTS[name].files)], at.story()
    assert world.git(at.repo, "status", "--porcelain") == "?? .env", at.story()
    at.nothing_leaked()
    if "git push" in line:
        assert world.git(at.repo, "rev-parse", "origin/main") == world.git(at.repo, "rev-parse", "HEAD"), at.story()


@EVERY_STATE
def test_the_line_waits_for_the_end_of_the_operation_and_then_lands(world, tmp_path, how):
    # refs: AC-296, ADR-26.2.24.2
    waits_then_lands(world, tmp_path, "horizon", how)


@pytest.mark.parametrize("name, how, where", [
    (name, how, where) for name in OTHERS for how, where in (("merge", "docs"), ("revert", ""))
    if (name, how) != ("horizon", "revert")])
def test_each_act_that_commits_waits_for_it_too(world, tmp_path, name, how, where):
    # refs: AC-39, AC-296, ADR-26.2.24.2
    waits_then_lands(world, tmp_path, name, how, where)


@pytest.mark.parametrize("how", [how for how in OPERATIONS if how not in ("rebase-edit", "cherry-picks-between")])
def test_run_too_soon_the_line_takes_no_file_of_the_operation_which_its_reader_still_ends(world, tmp_path, how):
    # refs: AC-296, ADR-26.2.24.2
    git = world.git
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    begin(at, how)
    line = printed(ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon"))
    pending = set(git(at.repo, "diff", "--name-only", "HEAD").splitlines()) - {CONFIG}
    assert pending and pending <= THEIRS, "the premise: the operation has files that no commit holds"
    staged = git(at.repo, "ls-files", "-s", "--", *pending)
    files = {path: (at.repo / path).read_bytes() for path in pending if (at.repo / path).exists()}
    stood = git(at.repo, "rev-parse", "HEAD")
    for command in commands(line):
        at.run(command)
    taken = {path for paths in at.commits(stood) for path in paths}
    assert not taken & pending, f"the commit takes {taken & pending}\n{at.story()}"
    assert git(at.repo, "ls-files", "-s", "--", *pending) == staged, "the index has lost the operation\n" + at.story()
    assert {path: (at.repo / path).read_bytes() for path in files} == files, at.story()
    if OPERATIONS[how].open:
        resolve(at)
    if CONFIG in git(at.repo, "diff", "--cached", "--name-only").splitlines():  # git refused the commit after the `git add`
        git(at.repo, "restore", "--staged", "--", CONFIG)  # as `git status` says
    ended = at.run(OPERATIONS[how].ends)
    if ended.returncode != 0:  # git took our commit for the end of it, and kept each file
        ended = at.run('git commit -m "Ended by hand"')
    assert ended.returncode == 0 and under_way(at) == [], "its reader is locked in\n" + at.story()
    assert git(at.repo, "diff", "--name-only", "HEAD") in ("", CONFIG), at.story()


@EVERY_STATE
def test_what_stages_is_refused_there_and_a_line_with_no_commit_is_the_everyday_one(world, tmp_path, how):
    # refs: AC-296, AC-354, ADR-26.2.24.2
    at = renumbered(world, tmp_path)
    begin(at, how)
    before = everything(at)
    for name in ("move", "clear"):
        argv = ACTS[name].argv(at)
        refused = at.tessr(*argv)
        assert refused.code == 1 and "tessr: error[E-REWRITE-DIRTY]: " in refused.err, at.story()
        line = refused.err.splitlines()[-1].removeprefix("  next: ")
        assert line == first(how, " run it again") + "tessr " + " ".join(argv), line
        assert everything(at) == before, "a refused act has written\n" + at.story()
    renumber(at, DOCUMENT)
    line = printed(ok(at.tessr("sync"), "sync"))
    assert line == f"git add {CITING} {DOCUMENT}; commit that with your change to {DOCUMENT}", line
    write_lf(at.repo / CITING, (at.repo / CITING).read_text("utf-8").replace("DEC-1.3", "DEC-1.2"))
    line = printed(at.tessr("fix"))
    assert line == f"git add {CITING} {DOCUMENT}", line


@pytest.mark.parametrize("name, how, where", [("clear", "merge", "docs"), ("move-with-agents", "revert", ""),
                                              ("move", "squash", "docs")])
def test_an_act_refused_there_runs_once_the_operation_has_ended(world, tmp_path, name, how, where):
    # refs: AC-296, AC-354, ADR-26.2.24.2
    at = Scene(world, tmp_path, ACTS[name].prepare(world), where, strangers=False)
    begin(at, how)
    argv = ACTS[name].argv(at)
    refused = at.tessr(*argv)
    [again] = commands(refused.err.splitlines()[-1].removeprefix("  next: "))
    assert again == (f"cd {at.repo.as_posix()} && " if where else "") + "tessr " + " ".join(argv), at.story()
    end(at, how)
    ended = world.git(at.repo, "rev-parse", "HEAD")
    if name == "clear":  # its question needs a terminal, which a shell of a test is not
        at.at = at.repo
        ran = at.tessr(*argv)
        code, out = ran.code, ran.out
    else:
        ran = at.run(again)
        code, out = ran.returncode, ran.stdout
    assert code == 0, at.story()
    [then] = [text.removeprefix("next: ") for text in out.splitlines() if text.startswith("next: ")]
    assert at.run(then).returncode == 0, at.story()
    assert [plain(paths) for paths in at.commits(ended)] == [plain(ACTS[name].files)], at.story()


@pytest.mark.parametrize("name", ["clear", "move"])
def test_the_plan_of_an_act_refused_there_is_printed_first(world, tmp_path, name):
    # refs: AC-296, AC-354, ADR-26.2.24.2, ADR-26.2.24.3
    at = Scene(world, tmp_path, ACTS[name].prepare(world), strangers=False)
    begin(at, "cherry-picks")
    words = ACTS[name].argv(at)
    before = everything(at)
    planned = at.tessr(*words, "--plan")
    assert planned.code == 1 and CONFIG in planned.out, at.story()
    assert "tessr: error[E-REWRITE-DIRTY]: " in planned.err, at.story()
    assert planned.err.splitlines()[-1].startswith(
        f"  next: {first('cherry-picks', ' run it again')}tessr {' '.join(words)}"), at.story()
    assert everything(at) == before, at.story()


def test_a_horizon_landed_too_soon_in_a_merge_comes_out_of_it_and_lands_after_it(world, tmp_path):
    # refs: AC-296, ADR-8.2, ADR-26.2.24.2
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    begin(at, "merge")
    [command] = commands(printed(ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon")))
    assert at.run(command).returncode != 0, at.story()
    refused = at.run("git commit --no-edit")
    assert refused.returncode != 0 and "error[E-CHECK-START]" in refused.stdout + refused.stderr, at.story()
    [line] = [text.strip() for text in (refused.stdout + refused.stderr).splitlines() if text.strip().startswith("next: ")]
    assert line.startswith("next: if you staged a change of your own in this merge: take it out of the index, keep what the "
                           "merge brought, finish the merge, then commit that change alone; if the merge brought it all: "
                           "undo the merge, then "), line
    assert at.run(f"git restore --staged -- {CONFIG} && git commit --no-edit").returncode == 0, at.story()
    held = world.git(at.repo, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    assert {BROUGHT, SECOND} <= set(held) and under_way(at) == [], at.story()
    ended = world.git(at.repo, "rev-parse", "HEAD")
    assert at.run(command).returncode == 0 and at.commits(ended) == [[CONFIG]], at.story()


@pytest.mark.parametrize("how", ["cherry-picks", "revert"])
def test_a_horizon_staged_in_another_operation_is_told_to_leave_it_by_its_name(world, tmp_path, how):
    # refs: ADR-8.2, ADR-26.2.24.2
    """The change staged beside what the operation brought is refused, and the line, followed, lands the two apart."""
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    begin(at, how)
    ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon")
    world.git(at.repo, "add", "--", CONFIG)
    refused = at.tessr("check", "--tree", "staged")
    assert refused.code != 0 and "error[E-CHECK-START]" in refused.err, at.story()
    [line] = [text.strip() for text in refused.err.splitlines() if text.strip().startswith("next: ")]
    word = OPERATIONS[how].word
    assert line.startswith(f"next: if you staged a change of your own in this {word}: take it out of the index, keep what the "
                           f"{word} brought, finish the {word}, then commit that change alone; if the {word} brought it all: "
                           f"undo the {word}, then "), line
    world.git(at.repo, "restore", "--staged", "--", CONFIG)
    end(at, how)
    ended = world.git(at.repo, "rev-parse", "HEAD")
    assert at.run(f"git add {CONFIG} && git commit -m alone").returncode == 0 and at.commits(ended) == [[CONFIG]], at.story()


@pytest.mark.parametrize("way", ["the id written again", "git merge --quit"])
@pytest.mark.parametrize("conflict", ["standing", "resolved"])
@pytest.mark.parametrize("held", ["garbage\n", ""], ids=["garbage", "empty"])
def test_each_way_out_of_a_merge_whose_file_is_damaged_keeps_its_readers_work(world, tmp_path, held, conflict, way):
    # refs: ADR-26.2.24.2, ADR-29.2.5, AC-638
    """A conflict, a new file and an edit, all staged but the conflict that still stands. The id written again keeps the
    merge a merge; `--quit` leaves it, and takes nothing else."""
    at = renumbered(world, tmp_path)
    begin(at, "merge-conflict")
    merged = world.git(at.repo, "rev-parse", "MERGE_HEAD")
    write_lf(at.repo / CITING, "# Acme\n\nWe follow DEC-1.2, still, and DEC-3.2.\n")
    write_lf(at.repo / "new.txt", f"new {TOKEN}\n")
    write_lf(at.repo / "docs/half.md", f"# Half {TOKEN}\n")
    world.git(at.repo, "add", "--", CITING, "new.txt", "docs/half.md")
    if conflict == "resolved":
        resolve(at)
    git_dir, own = at.repo / ".git", world.git(at.repo, "rev-parse", "HEAD")
    before, listed = (tree(at), index(at)), world.git(at.repo, "status", "--porcelain")
    write_lf(git_dir / "MERGE_HEAD", held)
    refused = at.tessr("check", "--tree", "staged")
    assert refused.code == 2 and "error[E-GIT]" in refused.err, at.story()
    line = refused.err.splitlines()[-1].strip().removeprefix("next: ")
    assert line == (f"write in {(git_dir / 'MERGE_HEAD').as_posix()}, one on a line, the id of each commit that you were merging, which "
                    f"{(git_dir / 'MERGE_MSG').as_posix()} names; to read an id, where that branch has not moved since: git rev-parse "
                    "<the branch merged>; if you cannot find it, keep every file and let the next commit be no merge: git "
                    "merge --quit"), at.story()
    if way == "git merge --quit":
        assert at.run(way).returncode == 0 and not (git_dir / "MERGE_HEAD").exists(), at.story()
    else:
        assert "'other'" in (git_dir / "MERGE_MSG").read_text("utf-8"), "the branch to ask for is not named"
        found = at.run("git rev-parse other")
        assert found.stdout.strip() == merged, at.story()
        write_lf(git_dir / "MERGE_HEAD", found.stdout)
    assert (tree(at), index(at)) == before, "the way out has taken its reader's work\n" + at.story()
    assert world.git(at.repo, "status", "--porcelain") == listed, at.story()
    if conflict == "standing":
        resolve(at)
    assert "error[E-GIT]" not in at.tessr("check", "--tree", "staged").err, at.story()
    message = '-m "The work"' if way == "git merge --quit" else "--no-edit"
    assert at.run(f"git commit --no-verify {message}").returncode == 0, at.story()
    parents = world.git(at.repo, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    assert parents == ([own] if way == "git merge --quit" else [own, merged]), at.story()
    assert {"new.txt", "docs/half.md", CITING, PARTLY, BROUGHT} <= set(
        world.git(at.repo, "diff", "--name-only", own, "HEAD").splitlines()), at.story()
    assert world.git(at.repo, "show", "HEAD:new.txt") == f"new {TOKEN}", at.story()


UNNUMBERED = "docs/specs/notes.md"


@pytest.mark.parametrize("how", ["merge", "cherry-picks", "revert"])
def test_a_declaration_with_an_unnumbered_document_lands_its_two_commits_after_it(world, tmp_path, how):
    # refs: AC-296, AC-318, ADR-26.2.24.2
    at = Scene(world, tmp_path, ACTS["declare"].prepare(world), strangers=False)
    begin(at, how)
    write_lf(at.repo / UNNUMBERED, "# Notes\n")
    line = printed(ok(at.tessr("setup", "declare", "docs/specs", "--prefix", "SPEC"), "declare"))
    both = f"{SPEC} {UNNUMBERED}"
    assert line.startswith(f'{first(how)}git add {both} && git commit -m "Add the documents" -- {both} && git push '), line
    end(at, how)
    ended = world.git(at.repo, "rev-parse", "HEAD")
    [lands] = commands(line)
    landed = at.run(lands)
    assert landed.returncode == 0, at.story()
    [then] = [text.removeprefix("next: ") for text in landed.stdout.splitlines() if text.startswith("next: ")]
    assert at.run(then).returncode == 0, at.story()
    assert at.commits(ended) == [sorted([SPEC, UNNUMBERED]), [CONFIG]], at.story()
    adopted = ok(world.tessr(at.repo, "status", "specs", "--json"), "status").json()["entries"]
    assert sorted(entry["path"] for entry in adopted) == sorted([SPEC, UNNUMBERED]), at.story()


def test_a_declaration_with_an_unnumbered_document_waits_on_another_branch_too(world, tmp_path):
    # refs: AC-296, AC-318, ADR-26.2.24.2
    at = Scene(world, tmp_path, ACTS["declare"].prepare(world), strangers=False)
    world.git(at.repo, "switch", "-q", "-c", "topic")
    at.branch = "topic"
    begin(at, "merge")
    write_lf(at.repo / UNNUMBERED, "# Notes\n")
    line = printed(ok(at.tessr("setup", "declare", "docs/specs", "--prefix", "SPEC"), "declare"))
    both = f"{SPEC} {UNNUMBERED}"
    adds = f'git add {both} && git commit -m "Add the documents" -- {both}'
    assert line.startswith(f"{first('merge')}{adds}; then land that commit on main (merge or pull request), "), line
    end(at, "merge")
    ended = world.git(at.repo, "rev-parse", "HEAD")
    assert at.run(adds).returncode == 0 and at.commits(ended) == [sorted([SPEC, UNNUMBERED])], at.story()


def test_what_a_squash_merge_left_behind_waits_for_nothing_until_a_file_is_staged(world, tmp_path):
    # refs: AC-296, ADR-26.2.24.2
    """git keeps `SQUASH_MSG` once the changes are taken back: the line is the everyday one. The stated limit: a file
    staged later, for another reason, then reads as that squash merge, and no work is lost."""
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    begin(at, "squash")
    world.git(at.repo, "restore", "--staged", "--worktree", ".")
    assert under_way(at) == ["SQUASH_MSG"], "the premise: git has kept it"
    line = printed(ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon"))
    assert ACTS["horizon"].reads(line), line
    world.git(at.repo, "restore", CONFIG)
    write_lf(at.repo / "mine.txt", TOKEN)
    world.git(at.repo, "add", "mine.txt")
    line = printed(ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon"))
    assert line.startswith(first("squash")) and line.count(f" -- {CONFIG}") == 1, line
    assert at.run(commands(line)[0]).returncode == 0, at.story()
    assert at.commits()[-1] == [CONFIG] and (at.repo / "mine.txt").read_text("utf-8") == TOKEN, at.story()
    at.nothing_leaked()


@pytest.mark.parametrize("how", ["squash", "squash-kept"])
def test_a_squash_merge_ended_first_keeps_its_own_message(world, tmp_path, how):
    # refs: AC-296, AC-642, ADR-6.2, ADR-26.2.24.2
    """A commit of ours made before the squash's would have git delete the text that waits for it."""
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    begin(at, how)
    waiting = at.repo / ".git" / ("SQUASH_MSG" if how == "squash" else "MERGE_MSG")
    text = waiting.read_text("utf-8")
    line = printed(ok(at.tessr(*ACTS["horizon"].argv(at)), "horizon"))
    assert line.startswith(first(how)), line
    assert waiting.read_text("utf-8") == text, at.story()
    end(at, how)
    assert world.git(at.repo, "log", "-1", "--format=%B").strip() == text.strip(), at.story()
    [lands] = [command for command in commands(line) if "git commit" in command]
    assert at.run(lands).returncode == 0 and at.commits()[-1] == [CONFIG], at.story()


def test_the_operation_of_another_working_tree_holds_no_line_back(world, tmp_path):
    # refs: AC-296, ADR-26.2.24.2
    at = Scene(world, tmp_path, ACTS["horizon"].prepare(world), strangers=False)
    linked = world.root / "linked"
    world.git(at.repo, "worktree", "add", "-q", "-b", "aside", str(linked))
    world.clones.append(linked)
    begin(at, "merge")
    here = printed(ok(world.tessr(at.repo, *ACTS["horizon"].argv(at)), "horizon here"))
    there = printed(ok(world.tessr(linked, *ACTS["horizon"].argv(at)), "horizon in the linked working tree"))
    assert here.startswith(first("merge")) and "finish the" not in there, (here, there)
