"""Git's store is damaged: Tessera says what git cannot read and repairs nothing (ADR-29.2.5, AC-638), and the guide's way
to a new clone (UGD-20.5), run from its own text, leaves behind nothing that was never pushed."""

from __future__ import annotations

import ast
import os
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from support.damage import one_pack, rewritten
from support.filtered import RESTART, checked, lacking, refused
from support.hiding import hiding_fixture, whole_clone
from support.identity import SPEC_DOC
from support.lacking import ASKS, ask, egit, emptied, forgotten, git_files, git_first, loose, not_way_out, wrong
from support.view import ok
from support.world import FORMS_REGISTRIES, REPO, SRC, World, deletable, local_repo_with, run_bounded, write_lf

GUIDE = "docs/user-guide-depth/020-errors-by-code.md"


PAST = ("check", "--tree", "HEAD~2")
"""A whole commit that git finds by reading the ones after it: that it is none would be false where one of those is damaged."""


def fsck(world: World, repo: Path) -> tuple[int, str]:
    done = run_bounded(["git", "fsck"], cwd=repo, env=world.env, capture_output=True)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


# -- the refusal -----------------------------------------------------------------------------------------------------


def flipped(at: float) -> Callable[[bytes], bytes]:
    """Forty bytes changed at the part `at` of the file."""
    def damage(data: bytes) -> bytes:
        start = int(len(data) * at)
        return data[:start] + bytes(byte ^ 0xFF for byte in data[start:start + 40]) + data[start + 40:]
    return damage


def zeros(at: float) -> Callable[[bytes], bytes]:
    return lambda data: data[:int(len(data) * at)] + bytes(len(data) - int(len(data) * at))


def cut(data: bytes) -> bytes:
    return data[:len(data) * 2 // 3]


BLOB, COMMIT, BRANCH, LISTING = "HEAD:docs/bad.md", "HEAD~1", "refs/heads/main", "multi-pack-index"
OUTSIDE = b"ref: refs/heads/../../config\n"
DAMAGE: dict[str, tuple[str, Callable[[bytes], bytes] | None]] = {
    "a blob taken away": (BLOB, None), "a commit left empty": (COMMIT, lambda data: b""),
    "the pack, near its start": (".pack", flipped(0.05)), "the pack, in its middle": (".pack", flipped(0.5)),
    "the pack, near its end": (".pack", flipped(0.8)), "the pack, cut": (".pack", cut), "the pack, deleted": (".pack", None),
    "the index, empty": (".idx", lambda data: b""), "the index, in its middle": (".idx", flipped(0.5)),
    "the index, deleted": (".idx", None), "the listing of packs, from its middle": (LISTING, zeros(0.5)),
    "the listing of packs, whole": (LISTING, zeros(0)), "a branch, empty": (BRANCH, lambda data: b""),
    "a branch, a word": (BRANCH, lambda data: b"word\n"), "a branch, zeros": (BRANCH, lambda data: b"0" * 40 + b"\n"),
    "a branch, out of the refs": (BRANCH, lambda data: OUTSIDE), "HEAD, out of the refs": ("HEAD", lambda data: OUTSIDE),
    "a blob taken away, in SHA-256": (BLOB, None), "the pack, cut, in SHA-256": (".pack", cut)}
"""Each damage: what it is made in, a file or an object, and what that then holds, None where it is gone."""


def in_sha_256(world: World, source: Path) -> Path:
    """A clone of the commits of `source`, written again in the other format."""
    far, repo = world.root / "far", world.root / "lossy"
    world.git(world.root, "init", "-q", "--object-format=sha256", "-b", "main", str(far))
    exported = run_bounded(["git", "fast-export", "--signed-tags=strip", "main"], cwd=source, env=world.env,
                           capture_output=True, check=True).stdout
    run_bounded(["git", "fast-import", "--quiet"], cwd=far, env=world.env, input=exported, capture_output=True, check=True)
    world.git(world.root, "clone", "-q", far.as_uri(), str(repo))
    world.clones.append(repo)
    return repo


@pytest.mark.parametrize("how", list(DAMAGE))
def test_a_damaged_store_is_said_and_left_as_it_is(world, how):
    # refs: AC-638
    """What was not read is never taken for absent: each answer is the whole clone's, or the refusal. `git fsck`, which the
    refusal has the user run, then finds the damage."""
    what, damage, asks = *DAMAGE[how], (*ASKS, PAST)
    source = hiding_fixture(world)
    repo = in_sha_256(world, source) if how.endswith("SHA-256") else whole_clone(world, source, "lossy")
    wanted = ask(world, repo, asks)
    oid = ""
    if what in (BLOB, COMMIT):
        oid = world.git(repo, "rev-parse", what)
        path = loose(world, repo / ".git")[oid]
    elif what in (BRANCH, "HEAD"):
        path = repo / ".git" / what
    else:
        pack = one_pack(world, repo)
        world.git(repo, *(("multi-pack-index", "write") if what == LISTING else ("status",)))
        path = pack.parent / LISTING if what == LISTING else pack.with_suffix(what)
    forgotten(world, repo)
    deletable(path).unlink() if damage is None else rewritten(path, damage(path.read_bytes()))
    before = git_files(repo)
    found = ask(world, repo, asks)
    assert wrong(found, wanted, oid) == []
    assert what == LISTING or any(egit(answer) for answer in found.values()), f"nothing was refused: {found}"
    assert not_way_out(found) == []
    assert git_files(repo) == before, "a file of git's was changed, or is new"
    code, said = fsck(world, repo)
    assert code != 0, f"git fsck finds nothing, and the refusal sends the user to it: {said}"


def test_a_git_that_stops_without_a_word_at_a_damaged_pack_is_refused_too(world):
    # refs: AC-638
    """As git 2.56.1 can crash on a damaged object: status 139, and nothing said."""
    repo = whole_clone(world, hiding_fixture(world), "lossy")
    wanted = ask(world, repo)
    pack = one_pack(world, repo)
    forgotten(world, repo)
    rewritten(pack, flipped(0.5)(pack.read_bytes()))
    env = git_first(world, KLEIO_MUTE="1")
    found = ask(world, repo, env=env)
    assert Path(env["KLEIO_MARK"]).exists(), "no git that Tessera started stopped at the damaged pack"
    assert wrong(found, wanted) == [] and any(egit(answer) for answer in found.values()), found
    assert not_way_out(found) == []


@pytest.mark.reads_repository
def test_one_text_of_the_source_sends_a_user_to_git_fsck():
    # refs: AC-638
    """No refusal has a way out of its own: whatever failed in git's store, the line is the one above."""
    said = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        documented = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        said += [f"{path.relative_to(SRC)}:{node.lineno}: {node.value}" for node in ast.walk(tree)
                 if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in documented
                 and re.search(r"\bfsck\b", node.value)]
    assert len(said) == 1 and "see what git cannot read: git fsck; if it names none" in said[0], "\n".join(said)


# -- the guide's way to a new clone ------------------------------------------------------------------------------------


class Guide:
    """UGD-20.5 followed by a user: its shell blocks and the commands of its table, as they are written there, each
    placeholder filled as its text says."""

    def __init__(self, world: World, old: Path):
        self.world, self.old, self.new = world, old, world.root / "new"
        world.clones.append(self.new)
        self.section = (REPO / GUIDE).read_text("utf-8").split("\n## 5. ", 1)[1].split("\n## ", 1)[0]
        blocks = re.findall(r"^ {3}```sh\n(.*?)^ {3}```$", self.section, re.MULTILINE | re.DOTALL)
        self.clone, self.marks, self.refs, self.staged, self.ledgers = (
            re.sub("^ {3}", "", block, flags=re.MULTILINE) for block in blocks)

    def run(self, text: str, cwd: Path | None = None, **filled: str) -> str:
        """What the lines print, each `<name>` of `filled` put in: no placeholder is left."""
        for name, value in filled.items():
            text = text.replace(f"<{name}>", value)
        assert not re.search(r"<\w+>", text), text
        done = run_bounded(["sh", "-c", text], cwd=cwd or self.new, env=self.world.env, capture_output=True)
        return (done.stdout + done.stderr).decode("utf-8", "replace")

    def quoted(self, words: str) -> str:
        """The command of the section that starts with `words`."""
        prose = re.sub(r"^ {3}```.*?^ {3}```$", "", self.section, flags=re.MULTILINE | re.DOTALL)
        return next(text for text in re.findall(r"`([^`]+)`", prose) if text.startswith(words))

    def last(self, name: str) -> str:
        """The second id of the last line of the reflog of `name`."""
        return (self.old / ".git/logs" / name).read_text("utf-8").splitlines()[-1].split()[1]


def full_of_work(world: World, old: Path) -> dict[str, str]:
    """What the clone `old` alone holds, by what it is: a branch of two commits, a tag, a note, three stashes, a linked
    worktree and a detached `HEAD`, each with a commit of its own; and files that are not committed."""
    def committed(tree: Path, name: str, text: str) -> str:
        write_lf(tree / name, text)
        world.git(tree, "add", name)
        world.git(tree, "commit", "-q", "--no-verify", "-m", text.strip())
        return world.git(tree, "rev-parse", "HEAD")

    world.git(old, "checkout", "-q", "-b", "mine")
    held = {"the branch's first": committed(old, "mine.md", "One.\n"), "the branch": committed(old, "mine.md", "Two.\n")}
    world.git(old, "checkout", "-q", "main")
    for text in ("one", "two", "three"):
        write_lf(old / "base.md", f"Stash {text}.\n")
        world.git(old, "stash", "push", "-q")
        held[f"stash {text}"] = world.git(old, "rev-parse", "stash")
    linked = world.root / "linked"
    world.git(old, "worktree", "add", "-q", "--detach", str(linked))
    held["the worktree"] = committed(linked, "linked.md", "Linked.\n")
    write_lf(linked / "base.md", "Staged in the worktree.\n")
    world.git(linked, "add", "base.md")
    write_lf(linked / "linked.md", "Linked, edited.\n")
    world.git(old, "checkout", "-q", "--detach")
    held["the detached HEAD"] = committed(old, "detached.md", "Detached.\n")
    world.git(old, "tag", "-a", "-m", "a tag", "mark")
    world.git(old, "notes", "add", "-m", "a note", "main")
    held |= {"the tag": world.git(old, "rev-parse", "mark"), "the note": world.git(old, "rev-parse", "refs/notes/commits")}
    write_lf(old / "base.md", "Staged.\n")
    world.git(old, "add", "base.md")
    write_lf(old / "base.md", "Edited later.\n")
    write_lf(old / "untracked.md", "Untracked.\n")
    return held


PARTIAL = "nothing, in a partial clone"


def with_a_filter(world: World, remote: Path) -> Path:
    """A clone made with a filter, which lacks an older text. Its marks are off, so that it gives the numbers that an
    earlier `tessr` gave it."""
    world.git(remote, "config", "uploadpack.allowFilter", "true")
    author = world.clone(remote, "author")
    write_lf(author / "base.md", "Base, edited.\n")
    world.commit_all(author, "an edit")
    world.git(author, "push", "-q", "origin", "main")
    old = world.root / "old"
    world.git(world.root, "clone", "-q", "--filter=blob:none", remote.as_uri(), str(old))
    world.clones.append(old)
    for mark in ("promisor", "partialclonefilter"):
        world.git(old, "config", "--unset-all", f"remote.origin.{mark}")
    return old


@pytest.mark.reads_repository
@pytest.mark.skipif(os.name == "nt", reason="the guide's blocks are a POSIX shell's")
@pytest.mark.parametrize("damage", ["what was pushed", "the branch's file", "HEAD", "a file of an unpushed commit", PARTIAL])
def test_the_guide_s_way_to_a_new_clone_leaves_nothing_behind_and_gives_no_number_twice(world, damage):
    # refs: AC-638, UGD-20.5
    """A partial clone is damaged in nothing: its refusal leads to the same steps, which end in a whole one."""
    remote, ledger = world.seeded_remote(FORMS_REGISTRIES, {"docs/spec/SPEC-1.md": SPEC_DOC, "base.md": "Base.\n"}), "refs/tessera/alloc/spec"
    old = with_a_filter(world, remote) if damage == PARTIAL else world.clone(remote, "old")
    ok(world.tessr(old, "mint", "spec", "Two"), "mint")
    earlier = world.git(remote, "rev-parse", ledger)
    minted = ok(world.tessr(old, "mint", "spec", "Three", "--json"), "mint").json()
    whole = world.git(remote, "rev-parse", ledger)
    held = full_of_work(world, old)
    world.tessr(old, "system", "engine", "stop")
    if damage == PARTIAL:
        world.git(old, "config", "remote.origin.promisor", "true")
        assert lacking(world, old), "the premise: the clone lacks an object"
        assert RESTART.fullmatch(refused(checked(world, old)) or ""), "the partial clone is judged"
        world.tessr(old, "system", "engine", "stop")
    elif damage in ("the branch's file", "HEAD"):
        write_lf(old / ".git" / ("HEAD" if damage == "HEAD" else "refs/heads/mine"), "")
    else:
        lost = ("main", "main:docs/spec/SPEC-1.md") if damage == "what was pushed" else ("mine:mine.md",)
        files = loose(world, old / ".git")
        for oid in world.git(old, "rev-parse", *lost).split():
            emptied(files[oid])
    before = {path: path.read_bytes() for folder in (old, world.root / "linked") for path in folder.rglob("*")
              if path.is_file()}

    guide = Guide(world, old)
    guide.run(guide.clone, world.root, url=remote.as_uri())
    guide.run(guide.marks)
    first = guide.run(guide.refs)
    into = guide.quoted("git fetch ../old <id>:")
    if damage == "the branch's file":
        assert "ignoring broken ref refs/heads/mine" in first, first
        assert "refs/heads/mine: invalid sha1 pointer 0000" in fsck(world, old)[1], "the row of the table is another"
        guide.run(into, id=guide.last("refs/heads/mine"), branch="mine")
    elif damage == "HEAD":
        assert "not a git repository" in first, first
        write_lf(old / ".git/HEAD", guide.quoted("ref: ") + "\n")
        detached = guide.last("HEAD")
        guide.run(guide.refs)
        guide.run(f"git fetch ../old {detached}:refs/old/by-id/{detached}")
    elif damage == "a file of an unpushed commit":
        assert "not brought: refs/heads/mine" in first, first
        listed = guide.run(guide.quoted("git -C ../old log <branch>"), branch="mine")
        held["the branch"] = held["the branch's first"]
        assert held["the branch"] in listed, listed
        guide.run(into, id=held["the branch"], branch="mine")
    last = guide.run(guide.refs)
    assert damage == "a file of an unpushed commit" or "not brought" not in last, last
    guide.run(guide.staged)

    new = guide.new
    lacked = [what for what, oid in held.items() if run_bounded(
        ["git", "rev-list", "--objects", oid], cwd=new, env=world.env, capture_output=True).returncode != 0]
    assert lacked == [], f"left behind: {lacked}, {last}"
    assert world.git(new, "rev-parse", "refs/old/heads/mine") == held["the branch"]
    named = set(world.git(new, "for-each-ref", "--format=%(objectname)", "refs/old").split())
    assert {oid for what, oid in held.items() if what != "the branch's first"} <= named, "an id that no ref keeps"
    assert fsck(world, new)[0] == 0, fsck(world, new)[1]
    assert lacking(world, new) == set()
    staged = [(world.root / f"staged/{at}/base.md").read_text("utf-8") for at in (1, 2)]
    assert staged == ["Staged.\n", "Staged in the worktree.\n"]
    assert (world.root / "staged/1/docs/spec/SPEC-1.md").read_text("utf-8") == SPEC_DOC, "a staged file whose blob is damaged"
    gone = [str(path) for path, data in before.items() if not path.is_file() or path.read_bytes() != data]
    assert gone == ([str(old / ".git/HEAD")] if damage == "HEAD" else []), "the old folder is kept as it was"

    world.git(remote, "update-ref", ledger, earlier)
    behind = world.tessr(new, "mint", "spec", "Four", "--json")
    assert behind.code != 0 and behind.error()["code"] == "E-ALLOC-REGRESSION", behind
    assert world.git(remote, "rev-parse", ledger) == earlier
    world.git(remote, "update-ref", ledger, whole)
    given = ok(world.tessr(new, "mint", "spec", "Four", "--json"), "mint").json()
    assert (minted["id"], given["id"]) == ("SPEC-3", "SPEC-4")


@pytest.mark.reads_repository
@pytest.mark.skipif(os.name == "nt", reason="the guide's blocks are a POSIX shell's")
def test_with_no_remote_the_ledgers_move_to_the_new_clone_and_the_old_one_mints_no_more(world):
    # refs: AC-638
    old = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, name="old")
    ok(world.tessr(old, "mint", "spec", "Two"), "mint")
    world.commit_all(old, "two")
    world.tessr(old, "system", "engine", "stop")
    guide = Guide(world, old)
    guide.run(guide.quoted("git init new"), world.root)
    for block in (guide.marks, guide.refs, guide.quoted("git checkout -B "), guide.ledgers):
        guide.run(block, branch="main")
    given = ok(world.tessr(guide.new, "mint", "spec", "Three", "--json"), "mint").json()
    assert given["id"] == "SPEC-3"
    refused = world.tessr(old, "mint", "spec", "Three", "--json")
    assert refused.code != 0 and refused.error()["code"] == "E-ALLOC-ABSENT", refused
