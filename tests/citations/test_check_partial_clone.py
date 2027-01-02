"""A partial clone, made with `git clone --filter`, is refused, and the one line that the refusal prints makes it whole
(RUL-62, ADR-29.2.5). Each line is run as it is printed."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.damage import alone, spoilt_end
from support.filtered import (IN_CI, VIEW_LINES, Traced, checked, clone_of_git, completed, completing, errors, lacking, moved_on,
                              old_git, refused, remote_of, team, unread, work_of, worked_in)
from support.installed import CONFIGURATION, edit, land, ok, run_line
from support.lacking import WAY_OUT, ended, stored
from support.world import World, run_bounded, write_lf

VERSION = tuple(int(part) for part in re.findall(r"\d+", run_bounded(["git", "--version"], capture_output=True, encoding="utf-8").stdout)[:2])
refetches = pytest.mark.skipif(VERSION < (2, 36), reason="this git has no --refetch: it is told to start again in a new clone")
TREES = ("default", "worktree", "staged", "HEAD")
SHAPES = {"every branch": (), "one branch": ("--single-branch",), "depth 1": ("--depth=1",)}
WANTED = {"E-CITE-UNKNOWN", "E-CITE-SECTION", "E-CITE-IDENTITY", "E-ENTRY-UNBOUND", "E-NAME-UNBOUND"}
"""What `check` finds on the default branch of `support.filtered`'s repository."""
RESTART = re.compile(r"start again in a new clone, with no filter: (?:https://\S+/)?docs/user-guide-depth/020-errors-by-code\.md"
                     r"#5-gits-store-is-damaged-start-again-in-a-new-clone(?: in Tessera's source repository)?")


def answers(world: World, repo: Path, old: str) -> dict[tuple[str, ...], tuple[int, str]]:
    """What a clone answers of the default branch's tip, and of the older commit `old`."""
    asked = (("check", "--tree", "default"), ("check", "--tree", old), ("brief", "DEC-1", "--tree", "default"),
             ("find", "adr", "rule", "--tree", "default"))
    found = {argv: world.tessr(repo, *argv, "--json") for argv in asked}
    return {argv: (result.code, result.out) for argv, result in found.items()}


def sound(world: World, remote: Path, repo: Path, old: str) -> None:
    """`repo` lacks nothing, and answers as a clone that was made with no filter."""
    assert lacking(world, repo) == set()
    wanted = answers(world, clone_of_git(world, remote, "whole"), old)
    assert WANTED <= {error["code"] for error in errors(checked(world, world.root / "whole"))}, wanted
    assert answers(world, repo, old) == wanted


@refetches
@pytest.mark.parametrize("shape", list(SHAPES))
@pytest.mark.parametrize("kept", ["blob:none", "tree:0", "blob:limit=1k"])
def test_a_partial_clone_is_refused_and_the_printed_line_makes_it_whole(world, kept, shape):
    # refs: AC-638, AC-114, RUL-62
    """`blob:limit=1k` leaves out pictures alone, which no command reads. The remote moved on since the clone was made, and
    the clone holds work that was never pushed."""
    remote, author = team(world)
    old = world.git(author, "rev-parse", "HEAD")
    repo = clone_of_git(world, remote, "partial", f"--filter={kept}", *SHAPES[shape])
    worked_in(world, repo)
    moved_on(world, author)
    before, traced = work_of(world, repo), Traced(world)

    def said() -> dict[str, str | None]:
        """The `next:` of each tree's refusal, and that of the commit hook."""
        hook = world.tessr(repo, "system", "pre-commit", env=traced.env)
        told = re.fullmatch(r".*error\[E-CHECK-SHALLOW\].*\n  next: (.*)", hook.err.strip(), re.S) if hook.code == 2 else None
        return {**{tree: refused(checked(world, repo, tree, traced.env)) for tree in TREES}, "hook": told and told[1]}

    if shape == "depth 1":
        shallow = said()
        assert set(shallow.values()) == {"git fetch --unshallow; in CI, check out with fetch-depth 0"}, shallow
        assert traced.fetches() == []
        completed(world, repo, shallow["default"])
        traced = Traced(world)
    assert lacking(world, repo), "the premise: the clone lacks an object"
    line = completing() + IN_CI
    found = said()
    assert set(found.values()) == {line}, found
    assert json.loads(checked(world, repo).out)["arms_run"] == [], "an arm was judged"
    assert traced.fetches() == [], "a git that fetches was started"
    assert lacking(world, repo), "the refusal brought what the clone lacked"
    completed(world, repo, line)
    assert work_of(world, repo) == before
    sound(world, remote, repo, old)
    assert checked(world, repo, "worktree").code == 1


@refetches
def test_a_line_that_stops_midway_leaves_the_refusal_and_is_run_again(world):
    # refs: AC-638, ADR-29.2.5
    remote, author = team(world)
    old = world.git(author, "rev-parse", "HEAD")
    repo = clone_of_git(world, remote, "partial", "--filter=tree:0", "--single-branch")
    moved_on(world, author)
    first = refused(checked(world, repo))
    assert first is not None, "the partial clone is judged"
    commands = first.partition(IN_CI)[0].split(" && ")
    assert len(commands) == 3, first
    for done in (1, 2):
        completed(world, repo, " && ".join(commands[:done]))
        assert refused(checked(world, repo)) == first, f"stopped after {done} of its commands"
    completed(world, repo, first)
    sound(world, remote, repo, old)


@refetches
@pytest.mark.parametrize("held", [0, 2], ids=["none of the lines", "two of the four"])
def test_where_git_does_not_fetch_the_ledgers_the_line_names_them(world, held):
    # refs: AC-638, ADR-29.2.5, ADR-2.2
    """Without them, both fetches would leave out what the clone's view of the Ledgers lacks."""
    remote, author = team(world)
    old = world.git(author, "rev-parse", "HEAD")
    repo = clone_of_git(world, remote, "partial", "--filter=tree:0", "--single-branch", lines=False)
    for one in VIEW_LINES[:held]:
        world.git(repo, "config", "--add", "remote.origin.fetch", one)
    moved_on(world, author)
    line = refused(checked(world, repo))
    assert line is not None, "the partial clone is judged"
    own = world.git(repo, "config", "--get-all", "remote.origin.fetch").splitlines()
    fetches = line.partition(" && git config ")[0].split(" && ")
    assert len(fetches) == 2 and fetches[0] == fetches[1], line
    named = re.findall(r' "([^"]+)"', fetches[0])
    assert completing("origin", *named) + IN_CI == line, line
    assert sorted(named) == sorted({*own, *VIEW_LINES}), line
    completed(world, repo, line)
    sound(world, remote, repo, old)


@refetches
def test_the_line_names_the_remote_as_it_is_called(world):
    # refs: AC-638, ADR-29.2.5
    remote, author = team(world)
    edit(author / CONFIGURATION, 'remote = "origin"', 'remote = "The.Team"')
    land(world, author, "The remote under another name")
    repo = world.root / "partial"
    world.git(world.root, "clone", "-q", "--origin", "The.Team", "--filter=tree:0", remote.as_uri(), str(repo))
    world.clones.append(repo)
    for one in VIEW_LINES:
        world.git(repo, "config", "--add", "remote.The.Team.fetch", one.replace("origin", "The.Team"))
    line = refused(checked(world, repo))
    assert line == completing("The.Team") + IN_CI
    completed(world, repo, line)
    assert lacking(world, repo) == set()
    assert checked(world, repo).code == 1
    assert ok(world, repo, "mint", "adr", "Of the clone", "--json").json()["id"] == "DEC-2"


@refetches
def test_the_line_works_from_a_linked_worktree(world):
    # refs: AC-638
    remote, author = team(world)
    old = world.git(author, "rev-parse", "HEAD")
    repo, linked = clone_of_git(world, remote, "partial", "--filter=tree:0"), world.root / "linked"
    world.git(repo, "worktree", "add", "-q", "-b", "beside", str(linked))
    world.clones.append(linked)
    (linked / "own.txt").write_text("its own\n")
    world.git(linked, "add", "own.txt")
    world.git(linked, "commit", "-q", "--no-verify", "-m", "of the worktree")
    moved_on(world, author)
    tip = world.git(linked, "rev-parse", "HEAD")
    for place in (repo, linked):
        assert refused(checked(world, place)) == completing() + IN_CI, place
    completed(world, linked, completing())
    assert (world.git(linked, "rev-parse", "HEAD"), world.git(linked, "status", "--porcelain")) == (tip, "")
    sound(world, remote, repo, old)
    assert {error["code"] for error in errors(checked(world, linked, "worktree"))} == WANTED


@refetches
@pytest.mark.parametrize("gone", [False, True], ids=["both there", "the second one gone"])
def test_of_two_remotes_with_a_filter_each_is_named_in_its_turn(world, gone):
    # refs: AC-638, UGD-7.2.11.1
    """Where the second is gone, its line stops and leaves the refusal; its filter taken away alone, as the guide says, the
    clone is judged, or what that remote alone held is `E-GIT`."""
    remote, author = team(world)
    old = world.git(author, "rev-parse", "HEAD")
    hub = world.root / "hub.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(hub))
    world.git(hub, "config", "uploadpack.allowFilter", "true")
    (author / "of-the-hub.txt").write_text("of the hub alone\n")
    world.git(author, "checkout", "-q", "--detach")
    world.git(author, "add", "of-the-hub.txt")
    world.git(author, "commit", "-q", "--no-verify", "-m", "of the hub")
    world.git(author, "push", "-q", "--no-verify", str(hub), "HEAD:refs/heads/hubs-own")
    repo = clone_of_git(world, remote, "partial", "--filter=tree:0")
    world.git(repo, "remote", "add", "hub", hub.as_uri())
    world.git(repo, "fetch", "-q", "--filter=tree:0", "hub")
    named = []
    for _ in range(2):
        line = refused(checked(world, repo))
        assert line is not None, f"judged with {2 - len(named)} filters"
        named.append(remote_of(line))
        if gone and named[-1] == "hub":
            hub.rename(world.root / "away.git")
            assert run_line(world, repo, line.partition(IN_CI)[0]).returncode != 0
            assert refused(checked(world, repo)) == line
            world.git(repo, "config", "--unset-all", "remote.hub.partialclonefilter")
        else:
            completed(world, repo, line)
    assert sorted(named) == ["hub", "origin"]
    answer = checked(world, repo)
    if gone:
        assert unread(answer) or {error["code"] for error in errors(answer)} == WANTED, answer
    else:
        sound(world, remote, repo, old)


@refetches
def test_a_tag_that_moved_on_the_remote_stops_the_line_until_it_is_renamed(world):
    # refs: ADR-29.2.5, UGD-7.2.11.1
    """Renamed by the two commands of the guide: the clone keeps its own tag under another name."""
    remote, author = team(world)
    old = world.git(author, "rev-parse", "HEAD")
    world.git(author, "push", "-q", "--no-verify", "origin", "HEAD~1:refs/tags/v1")
    repo = clone_of_git(world, remote, "partial", "--filter=blob:none")
    its = world.git(repo, "rev-parse", "v1")
    world.git(author, "push", "-q", "--no-verify", "--force", "origin", "HEAD:refs/tags/v1")
    line = refused(checked(world, repo))
    assert line is not None, "the partial clone is judged"
    stopped = run_line(world, repo, line.partition(IN_CI)[0])
    assert stopped.returncode != 0 and "would clobber existing tag" in stopped.stderr, stopped.stderr
    assert refused(checked(world, repo)) == line
    world.git(repo, "tag", "v1-of-mine", "v1")
    world.git(repo, "tag", "-d", "v1")
    completed(world, repo, line)
    assert (world.git(repo, "rev-parse", "v1-of-mine"), world.git(repo, "rev-parse", "v1")) == (its, old)
    sound(world, remote, repo, old)


def test_a_git_that_cannot_fetch_again_is_told_to_start_in_a_new_clone(world):
    # refs: AC-638, ADR-29.2.5
    remote, _ = team(world)
    repo, env = clone_of_git(world, remote, "partial", "--filter=blob:none"), old_git(world)
    line = refused(checked(world, repo, env=env))
    assert line is not None and RESTART.fullmatch(line), line
    minted = world.tessr(repo, "mint", "adr", "Of the clone", "--json", env=env)
    assert refused(minted) == line, minted.out + minted.err


READS = (("check", "--tree", "{old}"), ("brief", "DEC-1", "--tree", "{tree}"), ("brief", "DEC-1.1", "--tree", "{tree}"),
         ("resolve", "DEC-1.1", "--tree", "{tree}"), ("find", "adr", "rule", "--tree", "{tree}"), ("setup", "validate"),
         ("system", "hint", "what DEC-1 says of the cache"), ("system", "graph", "--tree", "{old}"), ("status", "adr"), ("status",))


@pytest.mark.parametrize("kept", ["blob:none", "tree:0"])
def test_a_command_that_reads_gives_the_whole_clone_s_answer_or_says_what_it_could_not_read(world, kept):
    # refs: AC-638, ADR-29.2.5
    """Of the default branch's tip, which git fetched and the clone never checked out, and of an older commit. `tessr`
    fetches no object; git can by itself inside `status`, which is asked last."""
    remote, author = team(world)
    repo = clone_of_git(world, remote, "partial", f"--filter={kept}")
    edit(author / "docs/adr/DEC-1.md", "The second.", "The second, edited since.")
    land(world, author, "An edit")
    world.git(repo, "fetch", "-q", "origin")
    whole, old = clone_of_git(world, remote, "whole"), world.git(author, "rev-parse", "HEAD~2")
    store, asked, lacked = stored(repo), [], 0
    line = completing() + IN_CI if VERSION >= (2, 36) else None
    for argv in READS:
        for tree in ("default", old) if "{tree}" in argv else ("default",):
            words = [word.format(tree=tree, old=old) for word in argv]
            found, wanted = (world.tessr(place, *words, "--json") for place in (repo, whole))
            assert wanted.code in (0, 1), wanted.out + wanted.err
            if argv[0] == "check":
                assert refused(found) == line or line is None and refused(found), found
                continue
            told = unread(found)
            if told is not None:
                lacked += 1
                if told != line and not (line is None and RESTART.fullmatch(told)):
                    asked.append(f"{' '.join(words)}: next: {told}")
            elif (found.code, found.out) != (wanted.code, wanted.out) and refused(found) is None:
                asked.append(f"{' '.join(words)}: exit {found.code}: {found.out[:300]}")
            if argv[0] != "status" and stored(repo) != store:
                asked.append(f"{' '.join(words)}: it fetched {len(stored(repo) - store)} files of objects")
                store = stored(repo)
    assert asked == [], "\n".join(asked)
    assert lacked, "no command met an object that the clone lacks: the case proves nothing"


def test_a_damaged_object_is_told_as_damaged_with_a_filter_or_not(world):
    # refs: AC-638, ADR-29.2.5
    """Another fetch repairs no damaged pack: its `next:` is never the line that completes the clone."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:none")
    packs = alone(world, repo)
    ended(world, repo)
    spoilt_end(packs[world.git(repo, "rev-parse", "origin/main:docs/adr/DEC-1.md")])
    world.git(repo, "config", "remote.origin.partialclonefilter", "blob:none")
    for filtered in (True, False):
        told = unread(world.tessr(repo, "brief", "DEC-1", "--tree", "default", "--json"))
        assert told is not None and WAY_OUT.fullmatch(told), (filtered, told)
        assert (refused(checked(world, repo)) is not None) is filtered
        world.git(repo, "config", "--unset-all", "remote.origin.partialclonefilter", check=False)


@refetches
def test_no_git_of_tessera_s_fetches_in_a_completed_clone_and_makes_it_partial_again(world):
    # refs: AC-638, ADR-29.2.5
    """The clone keeps its promisor remote, and each fetch that git starts there by itself sets a filter on it again. A
    commit taken back by `git reset --soft` lacks a text, and `check --was` asks git which of its documents was renamed
    with another text."""
    remote, _ = team(world)
    repo = clone_of_git(world, remote, "partial", "--filter=blob:none")
    completed(world, repo, completing())
    write_lf(repo / "docs/old.md", "# Notes\n\nSee DEC-1.2.\n\nThe end of them.\n")
    world.git(repo, "add", "docs/old.md")
    write_lf(repo / ".git/lost", "# Lost\n\nThe end of them, lost.\n")
    lost = world.git(repo, "hash-object", ".git/lost")
    world.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{lost},lost.txt")
    commit = world.git(repo, "commit-tree", "-p", "HEAD", "-m", "taken back", world.git(repo, "write-tree", "--missing-ok"))
    world.git(repo, "reset", "-q", "--soft", commit)
    world.git(repo, "reset", "-q", "--soft", "HEAD~1")
    world.git(repo, "rm", "-q", "--cached", "lost.txt", "docs/old.md")
    (repo / "docs/old.md").unlink()
    write_lf(repo / "docs/moved.md", "# Notes\n\nSee DEC-1.2.\n\nThe very end of them.\n")
    world.git(repo, "add", "docs/moved.md")
    world.git(repo, "config", "--unset-all", "remote.origin.partialclonefilter", check=False)
    before, traced = world.git(repo, "config", "--list", "--local"), Traced(world)
    world.tessr(repo, "check", "--tree", "staged", "--was", commit, "--fetched", env=traced.env)
    assert traced.fetches() == []
    assert world.git(repo, "config", "--list", "--local") == before, "the clone is partial again"


def test_the_explanation_of_the_code_says_a_partial_clone_too(world):
    # refs: UGD-20.2
    told = ok(world, world.repo("any"), "explain", "E-CHECK-SHALLOW").out
    assert "partial clone" in told and "shallow" in told, told
