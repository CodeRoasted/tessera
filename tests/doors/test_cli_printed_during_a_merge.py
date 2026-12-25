"""What an act prints while its reader's own merge, or cherry-pick, waits for its commit: that commit first, then the
line of every other day. The merge commit holds no file of ours, and `setup clear` and `registry move`, which stage what
they write, write nothing there."""

from __future__ import annotations

import re

import pytest

from support.printed import ACTS, CONFIG, PARTLY, SPEC, TOKEN, Scene, commands, plain, printed
from support.view import ok
from support.world import write_lf

STAGING = ("clear", "move", "move-with-agents")
"""The acts that stage what they write."""
OTHERS = [name for name in ACTS if name not in STAGING]
UNDER_WAY = pytest.mark.parametrize("how", ["merge", "cherry-pick"])


def under_way(at: Scene, how: str) -> None:
    """A merge, or a cherry-pick whose conflict is resolved, that waits for its commit."""
    git, repo = at.world.git, at.repo
    git(repo, "switch", "-q", "-c", "other")
    write_lf(repo / PARTLY, "other\n")
    git(repo, "commit", "-q", "-a", "-m", "other")
    git(repo, "switch", "-q", at.branch)
    if how == "merge":
        git(repo, "merge", "-q", "--no-ff", "--no-commit", "other")
    else:
        write_lf(repo / PARTLY, "here\n")
        git(repo, "commit", "-q", "-a", "-m", "here")
        git(repo, "cherry-pick", "other", check=False)
        write_lf(repo / PARTLY, "both\n")
        git(repo, "add", PARTLY)
    head = "MERGE_HEAD" if how == "merge" else "CHERRY_PICK_HEAD"
    assert git(repo, "rev-parse", "--verify", head), "the premise: a commit waits"


def first(how: str, then: str = "") -> str:
    return f"finish the {how} first: git commit --no-edit; then{then}: "


def waiting(world, tmp_path, name: str, how: str, where: str) -> tuple[Scene, str]:
    """The act's clone with a commit under way, a `.env` beside it, and the commit it stands on."""
    at = Scene(world, tmp_path, ACTS[name].prepare(world), where, strangers=False)
    under_way(at, how)
    write_lf(at.repo / ".env", TOKEN)
    return at, world.git(at.repo, "rev-parse", "HEAD")


@UNDER_WAY
@pytest.mark.parametrize("where", ["", "docs"], ids=["top", "subfolder"])
@pytest.mark.parametrize("name", OTHERS)
def test_the_line_finishes_that_commit_first_and_then_runs_to_its_end(world, tmp_path, name, where, how):
    # refs: AC-39, AC-296, ADR-26.2.24.2
    at, since = waiting(world, tmp_path, name, how, where)
    done = at.tessr(*ACTS[name].argv(at))
    assert done.code == 0, at.story()
    lines = [text for text in done.out.splitlines() if "next: " in text]
    assert len(lines) == 1, lines
    line = printed(done)
    said = line.replace(f"cd {at.repo} && ", "")
    assert said.startswith(first(how)), line
    if name != "draft-stop":  # the index holds what the merge brought, so the commit names its own files
        same, own = re.fullmatch(r"(.+?) -- ([^;&]+?)(?= && |; |$)(.*)", said.removeprefix(first(how))).group(1, 2)
        assert plain(own.split(" ")) == plain(ACTS[name].files), line
        assert ACTS[name].reads(said.removeprefix(first(how)).replace(f"{same} -- {own}", same, 1)), line
    assert line.count(f"cd {at.repo} && ") == (len(commands(line)) if where else 0), line
    for command in commands(line):
        assert at.run(command).returncode == 0, at.story()
    assert [plain(paths) for paths in at.commits(since)] == [[PARTLY], plain(ACTS[name].files)], at.story()
    assert world.git(at.repo, "status", "--porcelain") == "?? .env", at.story()
    at.nothing_leaked()
    if at.branch == "main":
        assert world.git(at.repo, "rev-parse", "origin/main") == world.git(at.repo, "rev-parse", "HEAD"), at.story()


UNNUMBERED = "docs/specs/notes.md"


@UNDER_WAY
def test_a_declaration_with_an_unnumbered_document_lands_its_two_commits_after_that_one(world, tmp_path, how):
    # refs: AC-296, AC-318, ADR-26.2.24.2
    at, since = waiting(world, tmp_path, "declare", how, "")
    write_lf(at.repo / UNNUMBERED, "# Notes\n")
    line = printed(ok(at.tessr("setup", "declare", "docs/specs", "--prefix", "SPEC"), "declare"))
    both = f"{SPEC} {UNNUMBERED}"
    assert line.startswith(f'{first(how)}git add {both} && git commit -m "Add the documents" -- {both} && git push '), line
    [finishes, lands] = commands(line)
    assert at.run(finishes).returncode == 0, at.story()
    landed = at.run(lands)
    assert landed.returncode == 0, at.story()
    [then] = [text.removeprefix("next: ") for text in landed.stdout.splitlines() if text.startswith("next: ")]
    assert at.run(then).returncode == 0, at.story()
    assert at.commits(since) == [[PARTLY], sorted([SPEC, UNNUMBERED]), [CONFIG]], at.story()
    adopted = ok(world.tessr(at.repo, "status", "specs", "--json"), "status").json()["entries"]
    assert sorted(entry["path"] for entry in adopted) == sorted([SPEC, UNNUMBERED]), at.story()


@UNDER_WAY
def test_a_document_to_rename_is_renamed_after_that_commit(world, tmp_path, how):
    # refs: AC-39, AC-296, ADR-26.2.24.2
    at, since = waiting(world, tmp_path, "declare", how, "")
    (at.repo / SPEC).unlink()
    written = ["docs/specs/0001-wire.md", "docs/specs/0002-auth.md", f"docs/specs/SPEC-{4}-cache.md"]
    for path in written:
        write_lf(at.repo / path, "# A document\n")
    done = ok(at.tessr("setup", "declare", "docs/specs", "--prefix", "SPEC"), "declare")
    line, renames = printed(done), re.findall(r"^  rename: (.+)$", done.out, re.M)
    assert renames and line.startswith(f"{first(how)}run each rename: line above; then: git add "), done.out
    finishes, *rest = commands(line)
    for command in (finishes, *renames, *rest):
        assert at.run(command).returncode == 0, at.story()
    assert at.commits(since)[0] == [PARTLY], at.story()
    assert sorted(path for paths in at.commits(since)[1:] for path in paths) == \
        sorted([CONFIG, *written[:2], "docs/specs/0004-cache.md"]), at.story()


def everything(at: Scene) -> tuple:
    git, repo = at.world.git, at.repo
    held = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}
    hooks = {path.name: path.read_bytes() for path in sorted((repo / ".git/hooks").iterdir())}
    return held, hooks, git(repo, "ls-files", "-s"), git(repo, "status", "--porcelain"), git(repo, "rev-parse", "HEAD"), \
        git(repo, "ls-remote", "origin")


@UNDER_WAY
@pytest.mark.parametrize("where", ["", "docs"], ids=["top", "subfolder"])
@pytest.mark.parametrize("name", STAGING)
def test_an_act_that_stages_is_refused_writes_nothing_and_runs_once_that_commit_is_made(world, tmp_path, name, where, how):
    # refs: AC-296, AC-462, ADR-26.2.24.2
    at, since = waiting(world, tmp_path, name, how, where)
    argv = ACTS[name].argv(at)
    before = everything(at)
    refused = at.tessr(*argv)
    assert refused.code == 1 and "tessr: error[E-REWRITE-DIRTY]: " in refused.err, at.story()
    line = refused.err.splitlines()[-1].removeprefix("  next: ")
    assert line.replace(f"cd {at.repo} && ", "") == first(how, " run it again") + "tessr " + " ".join(argv), line
    assert everything(at) == before, "a refused act has written\n" + at.story()
    ran = [at.run(command) for command in commands(line)]
    assert len(ran) == 2 and all(done.returncode == 0 for done in ran), at.story()
    [then] = [text.removeprefix("next: ") for text in ran[-1].stdout.splitlines() if text.startswith("next: ")]
    assert at.run(then).returncode == 0, at.story()
    assert [plain(paths) for paths in at.commits(since)] == [[PARTLY], plain(ACTS[name].files)], at.story()
    at.nothing_leaked()


@UNDER_WAY
@pytest.mark.parametrize("name", STAGING)
def test_its_plan_is_printed_and_then_the_same_refusal(world, tmp_path, name, how):
    # refs: AC-296, AC-462, ADR-26.2.24.2, ADR-26.2.24.3
    at, _ = waiting(world, tmp_path, name, how, "")
    words = ACTS[name].argv(at)[:2] if name == "clear" else ACTS[name].argv(at)
    before = everything(at)
    planned = at.tessr(*words, "--plan")
    assert planned.code == 1 and CONFIG in planned.out, at.story()
    assert "tessr: error[E-REWRITE-DIRTY]: " in planned.err, at.story()
    assert planned.err.splitlines()[-1].startswith(f"  next: {first(how, ' run it again')}tessr {' '.join(words)}"), at.story()
    assert everything(at) == before, at.story()
