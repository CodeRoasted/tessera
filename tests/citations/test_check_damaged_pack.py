"""The `next:` of `E-GIT` where a pack or its index is damaged, run as it is printed (AC-draft-5017b5-1): the history is
taken again from the remote, what was never pushed comes through, and a line that stops loses nothing."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
from pathlib import Path

import pytest

from support.damage import alone, fetches, is_whole, object_damaged, one_pack, rewritten
from support.hiding import hiding_fixture, partial_clone, whole_clone
from support.lacking import ASKS, CHECKS, ID, PATHS, PATH_IDS, ask, commands, egit, ended, forgotten, git_first, repaired
from support.world import REPO, World, run_bounded, write_lf, deletable

GUIDE = "docs/user-guide-depth/020-errors-by-code.md"
PAGE = f"{GUIDE}#5-a-damaged-pack"


def flipped(at: float, to: float | None = None):
    """Forty bytes changed at the part `at` of the file, or all to the part `to`, before the checksum that ends it."""
    def damage(path: Path) -> None:
        data = path.read_bytes()
        start = min(int(len(data) * at), len(data) - 104)
        end = start + 40 if to is None else min(int(len(data) * to), len(data) - 64)
        rewritten(path, data[:start] + bytes(byte ^ 0xFF for byte in data[start:end]) + data[end:])
    return damage


def cut(path: Path) -> None:
    rewritten(path, path.read_bytes()[:path.stat().st_size * 2 // 3])


def last_bytes(path: Path) -> None:
    data = path.read_bytes()
    rewritten(path, data[:-5] + bytes([data[-5] ^ 0xFF]) + data[-4:])


def deleted(path: Path) -> None:
    deletable(path).unlink()


def left_empty(path: Path) -> None:
    rewritten(path, b"")


PACK = {"near its start": flipped(0.05), "in its middle": flipped(0.5), "near its end": flipped(0.8, 1), "cut": cut,
        "its last bytes": last_bytes, "deleted": deleted}
INDEX = {"empty": left_empty, "in its middle": flipped(0.5), "near its end": flipped(1), "deleted": deleted}
DAMAGE = {**{f"the pack, {how}": (of, None) for how, of in PACK.items()},
          **{f"the index, {how}": (None, of) for how, of in INDEX.items()},
          "both": (flipped(0.5), left_empty)}


def damaged(pack: Path, how: str) -> None:
    of_pack, of_index = DAMAGE[how]
    if of_pack is not None:
        of_pack(pack)
    if of_index is not None:
        of_index(pack.with_suffix(".idx"))


def refusal(world: World, repo: Path, asks=CHECKS) -> dict:
    error = next((error for answer in ask(world, repo, asks).values() if (error := egit(answer))), None)
    assert error is not None, "nothing was refused"
    return error


def store(repo: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in (repo / ".git/objects").rglob("*") if path.is_file()}


def still(before: dict[Path, bytes], repo: Path) -> bool:
    """Whether each file of the store that was there `before` holds the same bytes; a line can add its own."""
    return {path: data for path, data in store(repo).items() if path in before} == before


def readable(line: str) -> None:
    """Every command of the line is one that a person can read. With no variable of git's set, none unsets one."""
    for command in commands(line):
        words = [re.sub(r"^(?:[A-Z_]+=\S+ )+", "", part).split(" ", 1)[0] for part in command.split(" && ")]
        assert set(words) <= {"git", "cd", "mkdir", "mv"}, command
    assert "unset" not in line, line


def mended(world: World, repo: Path, wanted: dict, lent: str | None = None, where: Path | None = None,
           shell: str = "sh", whole: bool = True, asks=CHECKS) -> list[str]:
    """One `next:`, run as it is printed, gives the wanted answers and a store that `git fsck` finds whole,
    save where it still reads a lender's damaged pack (not `whole`)."""
    config = (repo / ".git/config").read_bytes()
    line = refusal(world, where or repo, asks)["next"]
    if where is None:
        readable(line)
    ran = repaired(world, repo, line, lent, where=where, shell=shell)
    assert "maintenance" not in line, f"git's upkeep is left to this fetch, whose refs name all that came: {line}"
    assert ask(world, where or repo, asks) == wanted, ran
    if whole:
        is_whole(world, repo)
    assert (repo / ".git/config").read_bytes() == config, ran
    return ran


def lossy(world: World, depth: int | None = None, asks=CHECKS) -> tuple[Path, Path, dict, Path]:
    """The remote, a clone of one pack and a linked worktree, its answers, and the pack."""
    source = hiding_fixture(world)
    repo = whole_clone(world, source, "lossy", depth)
    world.git(repo, "worktree", "add", "-q", "-b", "beside", str(world.root / "linked"))
    wanted = ask(world, repo, asks)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    return source, repo, wanted, pack


@pytest.mark.parametrize("how", list(DAMAGE))
def test_the_next_line_repairs_a_clone_whose_only_pack_is_damaged(world, how):
    # refs: AC-draft-5017b5-1
    _, repo, wanted, pack = lossy(world)
    damaged(pack, how)
    ran = mended(world, repo, wanted)
    assert any("fetch" in command for command in ran) is (not how.startswith("the index")), ran


@pytest.mark.parametrize("how, told", [("both", True), ("the pack, in its middle", False)])
def test_the_line_says_that_no_list_of_what_a_pack_held_is_left_only_where_its_index_is_damaged_too(world, how, told):
    # refs: AC-draft-5017b5-1
    _, repo, _, pack = lossy(world, asks=CHECKS[:1])
    damaged(pack, how)
    line = refusal(world, repo, CHECKS[:1])["next"]
    assert (f"no list of what {pack.stem} held is left: to look in it, follow " in line) is told, line


@pytest.mark.parametrize("shape", ["a path", "a URL", "origin a relative path", "no remote", "no promisor", "shallow",
                                   "shared"])
def test_the_line_of_a_damaged_pack_holds_in_each_kind_of_clone(world, shape):
    # refs: AC-draft-5017b5-1
    """A shallow clone stays shallow, and the lender of a shared one does not change."""
    asks = ASKS if shape == "shallow" else CHECKS  # `check` refuses a shallow clone before it reads an object
    source, repo, wanted, pack = lossy(world, 2 if shape == "shallow" else None, asks)
    lent = {"a path": str(source), "a URL": source.as_uri(), "no remote": str(source)}.get(shape)
    if shape == "origin a relative path":
        world.git(repo, "remote", "set-url", "origin", os.path.relpath(source, repo))
    if shape == "no promisor":  # as `git config` leaves a clone that was partial
        world.git(repo, "config", "remote.origin.promisor", "false")
    if shape in ("a path", "a URL"):
        world.git(repo, "remote", "set-url", "origin", str(world.root / "nowhere"))
    if shape == "shared":
        lender, repo = repo, world.root / "shared"
        world.git(world.root, "clone", "-q", "--shared", str(lender), str(repo))
        world.git(repo, "remote", "set-url", "origin", source.as_uri())
        world.git(repo, "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*", "+refs/tessera/*:refs/tessera/*")
        world.clones.append(repo)
    if shape in ("shared", "no remote"):
        if shape == "no remote":
            world.git(repo, "remote", "remove", "origin")
        wanted = ask(world, repo, CHECKS)
        forgotten(world, repo)
    object_damaged(world, repo, pack, world.git(repo, "rev-parse", "HEAD" if shape == "shallow" else "HEAD:docs/bad.md"))
    lends = store(lender) if shape == "shared" else None
    cuts = (repo / ".git/shallow").read_bytes() if shape == "shallow" else None
    mended(world, repo, wanted, lent, whole=shape != "shared", asks=asks)
    if cuts is not None:
        assert (repo / ".git/shallow").read_bytes() == cuts
    if lends is not None:
        assert store(lender) == lends


def test_the_line_of_a_damaged_pack_holds_in_a_sha_256_clone(world, monkeypatch):
    # refs: AC-draft-5017b5-1
    """The remote is the same commits written again in the other format."""
    source, far = hiding_fixture(world), world.root / "far"
    world.git(world.root, "init", "-q", "--object-format=sha256", "-b", "main", str(far))
    exported = run_bounded(["git", "fast-export", "--signed-tags=strip", "main"], cwd=source, env=world.env,
                           capture_output=True, check=True).stdout
    run_bounded(["git", "fast-import", "--quiet"], cwd=far, env=world.env, input=exported, capture_output=True, check=True)
    world.git(far, "reset", "-q", "--hard", "main")
    repo = world.root / "lossy"
    world.git(world.root, "clone", "-q", far.as_uri(), str(repo))
    world.clones.append(repo)
    wanted = ask(world, repo, CHECKS)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    damaged(pack, "the pack, in its middle")
    mended(world, repo, wanted)


@pytest.mark.parametrize("names", PATHS, ids=PATH_IDS)
@pytest.mark.parametrize("shell", ["bash", "zsh", "fish"])
@pytest.mark.parametrize("where", ["the clone", "a linked worktree"])
def test_the_line_of_a_damaged_pack_runs_in_each_shell_from_each_worktree(world, where, shell, names):
    # refs: AC-draft-5017b5-1
    """A commit that was never pushed comes through, so the line reads the clone's own objects by their path."""
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")
    source = hiding_fixture(world)
    repo, tree = whole_clone(world, source, names[0]), world.root / names[1]
    world.git(repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", "never pushed")
    own = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "worktree", "add", "-q", "-b", "topic", str(tree))
    world.clones.append(tree)
    if where == "the clone":
        tree = repo
    pack = one_pack(world, repo)
    wanted = ask(world, tree, CHECKS)
    ended(world, tree)
    for index in (repo / ".git").rglob("tessera/index"):
        shutil.rmtree(index)
    object_damaged(world, repo, pack, world.git(source, "rev-parse", "HEAD:docs/bad.md"))
    mended(world, repo, wanted, where=tree, shell=shell)
    world.git(repo, "cat-file", "-e", own)


@pytest.mark.parametrize("what", ["the pack", "an object", "an object, beside a ref whose own is lost"])
@pytest.mark.parametrize("where", ["the clone", "a linked worktree"])
def test_a_line_run_below_the_top_reads_a_relative_origin(world, where, what):
    # refs: AC-draft-5017b5-1
    """The user stands in `docs/`, from which the path of `origin` leads nowhere: it counts from the top."""
    source = hiding_fixture(world)
    repo = tree = whole_clone(world, source, "lossy")
    if where == "a linked worktree":
        tree = world.root / "linked"
        world.git(repo, "worktree", "add", "-q", "-b", "topic", str(tree))
        world.clones.append(tree)
    world.git(repo, "remote", "set-url", "origin", os.path.relpath(source, repo))
    lost = world.git(repo, "rev-parse", "origin/main:docs/bad.md")
    packs = {lost: one_pack(world, repo)} if what == "the pack" else alone(world, repo, promised=False)
    if what.endswith("lost"):
        write_lf(repo / ".git/refs/heads/gone", "0123456789" * 4 + "\n")
    wanted = ask(world, tree, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    if what == "the pack":
        object_damaged(world, repo, packs[lost], lost)
    else:
        for path in packs[lost].parent.glob(f"{packs[lost].stem}.*"):
            deletable(path).unlink()
    ended(world, tree)
    for index in (repo / ".git").rglob("tessera/index"):
        shutil.rmtree(index)
    line = refusal(world, tree)["next"]
    assert ("no-refs" in line) is what.endswith("lost"), line
    below = tree / "docs"
    assert not (below / os.path.relpath(source, repo)).exists()
    repaired(world, repo, line, where=below)
    world.git(repo, "cat-file", "-e", lost)
    assert ask(world, tree, CHECKS) == wanted


def with_unpushed_commits(world: World) -> tuple[Path, dict, Path, list[str]]:
    """A clone of one pack with three commits that no remote holds, its answers, and the ids of their objects."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    for count in range(3):
        write_lf(repo / "docs/own.md", f"# Own\n\n{count} " + "of its own, never pushed.\n" * 40 + "\nBy SPEC-1.97.\n")
        world.git(repo, "add", "docs/own.md")
        world.git(repo, "commit", "-q", "--no-verify", "-m", f"own {count}")
    own = world.git(repo, "rev-list", "--objects", "origin/main..main").splitlines()
    wanted = ask(world, repo, CHECKS)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    return repo, wanted, pack, [line.split(" ")[0] for line in own]


@pytest.mark.parametrize("what", ["an object that origin holds", "the index"])
def test_commits_that_were_never_pushed_come_through(world, what):
    # refs: AC-draft-5017b5-1
    repo, wanted, pack, own = with_unpushed_commits(world)
    if what == "the index":
        damaged(pack, "the index, in its middle")
    else:
        lost = world.git(repo, "rev-parse", "origin/main:docs/bad.md")
        assert lost not in own, "origin holds it"
        object_damaged(world, repo, pack, lost)
    mended(world, repo, wanted)
    for oid in own:
        world.git(repo, "cat-file", "-e", oid)


@pytest.mark.parametrize("where", ["the clone", "a linked worktree"])
def test_the_other_commit_of_a_merge_in_progress_comes_through(world, where):
    # refs: AC-draft-5017b5-1
    """`MERGE_HEAD` alone names it. `git commit` then ends the merge."""
    repo = tree = whole_clone(world, hiding_fixture(world), "lossy")
    if where == "a linked worktree":
        tree = world.root / "linked"
        world.git(repo, "worktree", "add", "-q", "-b", "beside", str(tree))
        world.clones.append(tree)
    start = world.git(tree, "symbolic-ref", "--short", "HEAD")
    write_lf(tree / "docs/ours.md", "# Ours\n")
    world.git(tree, "add", "docs/ours.md")
    world.git(tree, "commit", "-q", "--no-verify", "-m", "ours")
    world.git(tree, "checkout", "-q", "--detach", "HEAD~1")
    write_lf(tree / "docs/theirs.md", "# Theirs\n")
    world.git(tree, "add", "docs/theirs.md")
    world.git(tree, "commit", "-q", "--no-verify", "-m", "theirs")
    other = world.git(tree, "rev-parse", "HEAD")
    world.git(tree, "checkout", "-q", start)
    world.git(tree, "merge", "-q", "--no-commit", "--no-ff", other)
    wanted = ask(world, tree, CHECKS)
    ended(world, tree)
    for index in (repo / ".git").rglob("tessera/index"):
        shutil.rmtree(index)
    pack = one_pack(world, repo)
    for log in [path for path in (repo / ".git").rglob("logs") if path.is_dir()]:
        shutil.rmtree(log)
    reached = world.git(repo, "rev-list", "--all", "--reflog", "HEAD").split()
    assert other not in reached and world.git(repo, "cat-file", "-t", other) == "commit"
    object_damaged(world, repo, pack, world.git(repo, "rev-parse", "origin/main:docs/bad.md"))
    line = refusal(world, tree)["next"]
    repaired(world, repo, line, where=tree)
    is_whole(world, repo)
    assert ask(world, tree, CHECKS) == wanted, line
    ours = world.git(tree, "rev-parse", "HEAD")
    world.git(tree, "commit", "-q", "--no-verify", "-m", "merged")
    assert world.git(tree, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:] == [ours, other]


@pytest.mark.parametrize("mute, lost", [("1", "HEAD:docs/bad.md"), ("1", "HEAD~2:docs/spec/SPEC-1.md"),
                                        ("cat-file", "HEAD~2:docs/spec/SPEC-1.md"), ("cat-file", "HEAD~2^{tree}")],
                         ids=["read by its id", "blamed", "blamed, and its id named", "a tree, and its id named"])
@pytest.mark.parametrize("clone", ["whole", "partial"])
def test_a_git_that_stops_without_a_word_at_a_damaged_pack_gets_the_same_line(world, clone, mute, lost):
    # refs: AC-draft-5017b5-1
    """As git 2.56.1 can crash on a damaged object: status 139, and nothing said."""
    source = hiding_fixture(world)
    repo = whole_clone(world, source, "lossy") if clone == "whole" else partial_clone(world, source, "lossy", "tree:0")
    wanted = ask(world, repo, CHECKS)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    object_damaged(world, repo, pack, world.git(repo, "rev-parse", lost))
    said = refusal(world, repo)["next"]
    forgotten(world, repo)
    trace = world.root / "trace.txt"
    env = git_first(world, KLEIO_MUTE=mute, GIT_TRACE=str(trace))
    errors = [error for answer in ask(world, repo, CHECKS, env).values() if (error := egit(answer))]
    assert Path(env["KLEIO_MARK"]).exists(), "no git that Tessera started stopped at the damaged pack"
    assert trace.exists() and fetches(trace) == 0, "a fetch, where no object is lacking"
    assert errors and {error["next"] for error in errors} == {said}, errors
    ended(world, repo)
    repaired(world, repo, said)
    assert ask(world, repo, CHECKS) == wanted


def blocks() -> list[str]:
    """The shell lines of the guide's section on a damaged pack, block by block."""
    section = (REPO / GUIDE).read_text("utf-8").split("\n## 5. ", 1)[1].split("\n## ", 1)[0]
    return [re.sub(r"^ {3}", "", block, flags=re.MULTILINE) for block in
            re.findall(r"^ {3}```sh\n(.*?)^ {3}```$", section, re.MULTILINE | re.DOTALL)]


def missing(world: World, repo: Path) -> set[tuple[str, str]]:
    """What `git fsck` says is missing, by the two forms that the guide gives."""
    done = run_bounded(["git", "fsck"], cwd=repo, env=world.env, capture_output=True)
    words = (done.stdout + done.stderr).decode("utf-8", "replace")
    return {(kind, oid) for kind, oid in re.findall(rf"missing (blob|tree|commit) ({ID})", words)} \
        | {("commit", oid) for oid in re.findall(rf"invalid sha1 pointer ({ID})", words)}


@pytest.mark.reads_repository
@pytest.mark.parametrize("lost", ["main~1", "main~1:docs/own.md"], ids=["a commit", "a blob"])
def test_an_object_that_nothing_else_holds_leaves_the_clone_as_it_was_and_the_guide_saves_the_rest(world, lost):
    # refs: AC-draft-5017b5-1
    """The guide's steps are run from its own blocks, each placeholder filled as its text says."""
    repo, _, pack, _ = with_unpushed_commits(world)
    oid = world.git(repo, "rev-parse", lost)
    object_damaged(world, repo, pack, oid)
    before, files = store(repo), {path: path.read_bytes() for path in (repo / "docs").rglob("*") if path.is_file()}
    line = refusal(world, repo)["next"]
    assert PAGE in line, line
    (command,) = commands(line)
    done = run_bounded(["sh", "-c", command], cwd=repo, env=world.env, capture_output=True)
    assert done.returncode != 0 and still(before, repo), done.stderr[-300:]
    assert oid in done.stderr.decode(), "git's words do not name the object"
    ended(world, repo)
    env = {**world.env, "GIT_EDITOR": "echo Again >"}

    def run(text: str) -> str:
        done = run_bounded(["sh", "-c", text.replace("<name>", pack.stem)], cwd=repo, env=env, capture_output=True)
        return done.stdout.decode("utf-8", "replace")

    def saved(name: str) -> str:
        """`name` saved, with the type that git gives after the same variable: "" for one that it cannot read."""
        kind = run(f"GIT_ALTERNATE_OBJECT_DIRECTORIES=.git/repair git cat-file -t {name}").strip()
        return run(one.replace("<type>", kind).replace("<id>", name)) if kind else ""

    aside, fetched, unpacked, one, unnamed, again = blocks()
    run(aside)
    if (repo / ".git/repair/objects/pack").exists():
        run(fetched)
    run(unpacked)
    while [oid for kind, oid in sorted(missing(world, repo))
           if run(one.replace("<type>", kind).replace("<id>", oid)).strip() == oid]:
        pass
    assert missing(world, repo), "nothing was lost: the steps after it are not followed"
    listed = [row.split()[0] for row in run(unnamed).splitlines()]
    left = [name for name in listed if name not in saved(name)]
    assert left == [oid], f"the pack held {left} that the store lacks, and git cannot read {oid} alone"
    assert [row.split()[0] for row in run(unnamed).splitlines()] == [oid]
    run(again)
    is_whole(world, repo)
    assert {path: path.read_bytes() for path in (repo / "docs").rglob("*") if path.is_file()} == files
    assert world.git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("how", ["deleted", "in its middle", "its names", "its offsets"])
def test_an_index_alone_is_written_again_with_no_remote_in_reach(world, how):
    # refs: AC-draft-5017b5-1
    """An index whose names are damaged hides objects, and git calls them missing; one whose offsets are damaged leads
    from an id to another object."""
    source, repo, wanted, pack = lossy(world)
    index = pack.with_suffix(".idx")
    count = int.from_bytes(index.read_bytes()[8 + 255 * 4:8 + 256 * 4], "big")
    names, offsets = 8 + 1024, 8 + 1024 + 24 * count
    if how == "its names":
        data = bytearray(index.read_bytes())
        for at in range(names + 1, names + 20 * count, 20):
            data[at] ^= 0xFF
        rewritten(index, bytes(data))
    elif how == "its offsets":
        data = index.read_bytes()
        rewritten(index, data[:offsets] + data[offsets + 4:offsets + 4 * count] + data[offsets:offsets + 4]
                  + data[offsets + 4 * count:])
    else:
        damaged(pack, f"the index, {how}")
    away = source.rename(world.root / "away")
    try:
        mended(world, repo, wanted)
    finally:
        away.rename(source)


@pytest.mark.parametrize("filtered", ["blob:none", "tree:0"])
def test_a_pack_that_the_remote_gave_a_partial_clone_is_moved_and_its_own_is_left_to_the_guide(world, filtered):
    # refs: AC-draft-5017b5-1
    repo = partial_clone(world, hiding_fixture(world), "partial", filtered)
    write_lf(repo / "docs/own.md", "# Own\n\nOf its own.\n")
    world.git(repo, "add", "docs/own.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "own")
    world.git(repo, "repack", "-q", "-d")
    wanted = ask(world, repo, CHECKS)
    packs = {pack: pack.with_suffix(".promisor").exists() for pack in (repo / ".git/objects/pack").glob("*.pack")}
    (own,) = [pack for pack, given in packs.items() if not given]
    holds = {pack: run_bounded(["git", "show-index"], cwd=repo, env=world.env, capture_output=True, check=True,
                               input=pack.with_suffix(".idx").read_bytes()).stdout.decode() for pack in packs}
    (given,) = [pack for pack, held in holds.items() if world.git(repo, "rev-parse", "origin/main") in held]
    assert packs[given]
    forgotten(world, repo)
    whole = own.read_bytes()
    object_damaged(world, repo, own, world.git(repo, "rev-parse", "HEAD"))
    line = refusal(world, repo)["next"]
    assert commands(line) == [] and line.startswith("follow ") and PAGE in line, line
    rewritten(own, whole)
    forgotten(world, repo)
    object_damaged(world, repo, given, world.git(repo, "rev-parse", "origin/main"))  # a pack cut is fetched again by git
    line = refusal(world, repo)["next"]
    readable(line)
    named = {path.name for path in given.parent.glob(f"{given.stem}.*") if path.suffix in (".pack", ".idx", ".promisor")}
    assert set(re.findall(rf"pack-{ID}\.[a-z]+", line)) >= named and own.stem not in line, line
    spoilt = given.read_bytes()
    ran = repaired(world, repo, line)
    assert ask(world, repo, CHECKS) == wanted, ran
    assert (repo / ".git/repair/pack" / given.name).read_bytes() == spoilt, ran
    assert own.exists() and not (given.exists() and given.read_bytes() == spoilt), ran  # git can fetch the same pack again


def steps(line: str) -> list[str]:
    (command,) = commands(line)
    return command.split(" && ")


@pytest.mark.parametrize("done", range(1, 7))
def test_the_line_of_a_damaged_pack_stopped_after_any_command_is_followed_by_one_that_repairs(world, done):
    # refs: AC-draft-5017b5-1
    """Between its two moves the store has no folder of packs, and the next line is the last move alone."""
    _, repo, wanted, pack = lossy(world)
    damaged(pack, "the pack, in its middle")
    parts = steps(refusal(world, repo)["next"])
    assert len(parts) == 7, parts
    before = store(repo)
    run_bounded(["sh", "-c", " && ".join(parts[:done])], cwd=repo, env=world.env, capture_output=True, check=True)
    if done < 6:
        assert still(before, repo), parts[:done]
    ran = mended(world, repo, wanted)
    if done == 6:
        assert len(ran) == 1 and "&&" not in ran[0] and ran[0].startswith("mv "), ran
    elif done > 1:
        assert ".git/repair-2" in ran[0], f"it runs over what the stopped line left: {ran}"


KILLED = """#!/bin/sh
case " $* " in *" {at} "*) ;; *) exec {git} "$@";; esac
{git} "$@" &
while kill -0 $! 2>/dev/null; do
    [ -n "$(find .git/repair .git/objects \\( -name 'tmp_*' -o -name '*.lock' -o -name '.tmp-*' \\) 2>/dev/null)" ] && break
done
kill -9 0
"""


@pytest.mark.skipif(os.name == "nt", reason="the line is a POSIX shell's")
@pytest.mark.parametrize("at", ["fetch", "pack-objects"])
def test_the_line_of_a_damaged_pack_killed_at_work_is_followed_by_one_that_repairs(world, at):
    # refs: AC-draft-5017b5-1
    """The line's processes are all killed as git writes its first file, or as it ends."""
    _, repo, wanted, pack = lossy(world)
    damaged(pack, "the pack, in its middle")
    line = refusal(world, repo)["next"]
    before = store(repo)
    folder = world.root / "killing"
    folder.mkdir()
    write_lf(folder / "git", KILLED.format(at=at, git=shutil.which("git", path=world.env["PATH"])))
    (folder / "git").chmod(0o755)
    running = subprocess.Popen(["sh", "-c", commands(line)[0]], cwd=repo, start_new_session=True,
                               env={**world.env, "PATH": f"{folder}{os.pathsep}{world.env['PATH']}"},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert running.wait(60) == -signal.SIGKILL, "the line was not killed"
    assert still(before, repo)
    mended(world, repo, wanted)


def test_with_its_remote_out_of_reach_the_line_of_a_damaged_pack_fails_and_changes_nothing(world):
    # refs: AC-draft-5017b5-1
    source, repo, wanted, pack = lossy(world)
    damaged(pack, "the pack, in its middle")
    line, before = refusal(world, repo)["next"], store(repo)
    away = source.rename(world.root / "away")
    try:
        done = run_bounded(["sh", "-c", commands(line)[0]], cwd=repo, env=world.env, capture_output=True)
    finally:
        away.rename(source)
    assert done.returncode != 0 and store(repo) == before, done.stderr[-300:]
    mended(world, repo, wanted)
