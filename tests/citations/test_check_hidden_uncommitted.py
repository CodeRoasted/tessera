"""Text not yet committed is judged alike whatever a replace ref makes git say of `HEAD`: after an edit, after a staged
rename, during a merge, and during a merge that left files unresolved. Judging it writes nothing in the clone's object
store and leaves nothing behind. Through the command line, on `support.hiding`'s fixture."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest

from support.hiding import NAME_GONE, NO_SECTION, RETITLED_SINCE, RETITLED_SINCE_MERGED, UNKNOWN, hiding_fixture
from support.identity import PLAN, RETITLED, SPEC_DOC, commit
from support.lacking import stored
from support.world import FORMS_REGISTRIES, World, removed, run_bounded, write_lf

ENTRY_GONE = ("E-ENTRY-UNBOUND", "docs/names.md")
SETTLED = {UNKNOWN, NO_SECTION, RETITLED_SINCE_MERGED, NAME_GONE, ENTRY_GONE}
"""What `tessr check` refuses in the fixture outside `docs/plan.md`, which the tests edit."""
LOOSE = re.compile(r"[0-9a-f]{2}/[0-9a-f]{38}$|\.pack$")
TREES = ("staged", "worktree")


def refused(world: World, repo: Path, tree: str, env: dict[str, str] | None = None) -> set[tuple[str, str]]:
    answer = world.tessr(repo, "check", "--tree", tree, "--json", env=env).json()
    assert "errors" in answer, f"check --tree {tree} gave no verdict: {answer}"
    return {(error["code"], error["location"]) for error in answer["errors"]}


def fresh(world: World, repo: Path) -> None:
    """The next command starts an engine that remembers nothing."""
    world.tessr(repo, "system", "engine", "stop")
    removed(repo / ".git/tessera/index")


def strays(world: World, repo: Path) -> list[str]:
    """The git objects under this world's temporary directory and the clone's git directory, its store aside."""
    objects = repo / ".git/objects"
    return [str(path) for root in (world.root / "tmp", repo / ".git") for path in root.rglob("*")
            if LOOSE.search(path.as_posix()) and not path.is_relative_to(objects)]


def edited(world: World, repo: Path) -> set[tuple[str, str]]:
    """The line whose Citation was refused written anew, so that it means today's section; another refused one added."""
    write_lf(repo / "docs/plan.md", PLAN.replace("See SPEC-1.4.1 for naming.", "Now SPEC-1.4.1 names it.")
             + "And SPEC-1.98 too.\n")
    return {("E-CITE-SECTION", "docs/plan.md:6:5")}


def renamed(world: World, repo: Path) -> set[tuple[str, str]]:
    world.git(repo, "mv", "docs/plan.md", "docs/scheme.md")
    return {("E-CITE-IDENTITY", "docs/scheme.md:3:5")}


def merging(world: World, repo: Path) -> set[tuple[str, str]]:
    """A branch that cited the section under its old title, merged and not yet committed."""
    world.git(repo, "checkout", "-q", "-b", "late", "HEAD~2")
    commit(world, repo, {"docs/late.md": "# Late\n\nSee SPEC-1.4.1 late.\n"}, "a late branch")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "late")
    assert (repo / ".git/MERGE_HEAD").exists()
    return {RETITLED_SINCE, ("E-CITE-IDENTITY", "docs/late.md:3:5")}


def shown_instead(world: World, repo: Path, what: str, tree: str) -> None:
    """A replace ref that makes git say `HEAD` already holds `tree`, over its commit or its tree; or that it has no
    parent (`history`)."""
    if what == "tree":
        old, new = world.git(repo, "rev-parse", "HEAD^{tree}"), tree
    else:
        old = world.git(repo, "rev-parse", "HEAD")
        kept = [] if what == "history" else ["-p", world.git(repo, "rev-parse", "HEAD~1")]
        new = world.git(repo, "commit-tree", tree, *kept, "-m", "another")
    world.git(repo, "replace", old, new)
    assert world.git(repo, "rev-parse", "HEAD^{tree}") == tree or world.git(repo, "diff", "--stat", "HEAD", tree) == ""


def text_of(world: World, repo: Path) -> str:
    """The tree a commit of every file as it stands would hold, made in an index of its own."""
    own = world.root / "own-index"
    own.write_bytes((repo / ".git/index").read_bytes())
    for command in (("add", "-A"), ("write-tree",)):
        done = run_bounded(["git", *command], cwd=repo, env={**world.env, "GIT_INDEX_FILE": str(own)},
                           capture_output=True, encoding="utf-8")
        assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.mark.parametrize("change, added", [
    pytest.param(edited, True, id="an edit, staged"), pytest.param(edited, False, id="an edit, not staged"),
    pytest.param(renamed, True, id="a staged rename"), pytest.param(merging, True, id="a merge")])
def test_a_replace_ref_over_head_changes_no_verdict_on_uncommitted_text(world, change: Callable, added: bool):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    wanted = SETTLED | change(world, repo)
    if added:
        world.git(repo, "add", "-A")
    env = {"TMPDIR": str(world.root / "tmp")}
    (world.root / "tmp").mkdir()
    trees = TREES if added else ("worktree",)
    for tree in trees:
        assert refused(world, repo, tree, env) == wanted, f"check --tree {tree}, nothing replaced"
    text = text_of(world, repo)
    for what in ("commit", "tree", "history"):
        fresh(world, repo)
        shown_instead(world, repo, what, text)
        before = stored(repo)
        for tree in trees:
            assert refused(world, repo, tree, env) == wanted, f"check --tree {tree}, the {what} of HEAD replaced"
            assert stored(repo) == before, f"check --tree {tree} wrote in the clone's object store"
            assert strays(world, repo) == [], f"check --tree {tree} left objects behind"
        world.git(repo, "replace", "-d", *world.git(repo, "replace", "-l").split())
        for tree in trees:
            assert refused(world, repo, tree, env) == wanted, f"check --tree {tree}, the replace ref gone"


@pytest.mark.parametrize("what", ["commit", "tree"])
def test_a_replace_ref_over_head_hides_no_changed_file_from_the_commit_hook(world, what):
    # refs: AC-draft-81b0f7-1
    """`tessr check --changed`, which the commit hook runs, judges the files that differ from `HEAD`: a replace ref that
    says `HEAD` holds the staged text already leaves them no less changed."""
    repo = hiding_fixture(world)
    new = edited(world, repo)
    world.git(repo, "add", "-A")

    def hook() -> tuple[int, set[tuple[str, str]]]:
        answer = world.tessr(repo, "check", "--tree", "staged", "--changed", "--json")
        return answer.code, {(error["code"], error["location"]) for error in answer.json()["errors"]}

    wanted = hook()
    assert wanted[0] == 1 and new <= wanted[1], wanted
    fresh(world, repo)
    shown_instead(world, repo, what, text_of(world, repo))
    assert hook() == wanted, f"with the {what} of HEAD replaced"


UNRESOLVED = {"docs/copy.md": "docs/plan.md", "docs/found.md": "docs/kept.md"}
"""Each new staged file, and the unresolved file whose text it holds: one both sides changed, one `HEAD` deleted."""


def stopped_merge(world: World, repo: Path) -> None:
    """A merge stopped on `docs/plan.md`, which both sides changed, and `docs/kept.md`, which the branch changed and
    `HEAD` deleted; a new file staged with the text of each. Every one cites the section retitled since."""
    world.git(repo, "checkout", "-q", "-b", "late", "HEAD~2")
    commit(world, repo, {"docs/kept.md": "# Kept\n\nSee SPEC-1.4.1 once.\n\nMore.\nAnd more.\n"}, "a file")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the file merged", "late")
    world.git(repo, "checkout", "-q", "late")
    commit(world, repo, {"docs/kept.md": "# Kept\n\nSee SPEC-1.4.1 once.\n\nMore.\nAnd even more.\n",
                         "docs/plan.md": PLAN.replace("# Plan", "# Late plan")}, "the branch changes both")
    world.git(repo, "checkout", "-q", "main")
    (repo / "docs/kept.md").unlink()
    commit(world, repo, {"docs/plan.md": PLAN.replace("# Plan", "# Main plan")}, "main changes one, deletes the other")
    world.git(repo, "merge", "-q", "--no-commit", "late", check=False)
    unresolved = {line.split("\t")[1] for line in world.git(repo, "ls-files", "-u").splitlines()}
    assert unresolved == set(UNRESOLVED.values()), unresolved
    write_lf(repo / "docs/copy.md", world.git(repo, "show", "HEAD:docs/plan.md") + "\n")
    write_lf(repo / "docs/found.md", world.git(repo, "show", "late:docs/kept.md") + "\n")
    world.git(repo, "add", *UNRESOLVED)


def committed_lines(world: World, repo: Path, path: str) -> set[str]:
    """The commits `git blame --contents` gives the lines of `path` in the clone, the zero id for none."""
    told = run_bounded(["git", "--no-replace-objects", "blame", "--porcelain", "--contents", path, "HEAD", "--", path],
                       cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert told.returncode == 0, told.stderr
    return set(re.findall(r"^([0-9a-f]{40}) \d+ \d+", told.stdout, re.MULTILINE))


@pytest.mark.parametrize("what", [None, "commit", "tree", "history"])
def test_a_new_file_beside_an_unresolved_one_of_the_same_text_is_new(world, what):
    # refs: AC-draft-81b0f7-1
    repo = hiding_fixture(world)
    stopped_merge(world, repo)
    for path in UNRESOLVED:
        assert committed_lines(world, repo, path) == {"0" * 40}, f"git gives {path} the lines of another file"
    env = {"TMPDIR": str(world.root / "tmp")}
    (world.root / "tmp").mkdir()
    if what is not None:
        shown_instead(world, repo, what, world.git(repo, "rev-parse", "HEAD~1^{tree}"))
    before = stored(repo)
    for tree in TREES:
        found = refused(world, repo, tree, env)
        assert not {item for item in found if item[1].split(":")[0] in UNRESOLVED}, f"check --tree {tree}: {found}"
        assert SETTLED <= found, f"check --tree {tree} passes {SETTLED - found}"
        assert stored(repo) == before, f"check --tree {tree} wrote in the clone's object store"
        assert strays(world, repo) == [], f"check --tree {tree} left objects behind"


def test_a_file_renamed_in_a_merge_keeps_the_commit_of_its_lines(world):
    # refs: AC-draft-81b0f7-1
    """The pair of the test above: once the unresolved files are gone, the new ones are those files, renamed."""
    repo = hiding_fixture(world)
    stopped_merge(world, repo)
    world.git(repo, "rm", "-q", "-f", *UNRESOLVED.values())
    for tree in TREES:
        assert refused(world, repo, tree) == SETTLED | {("E-CITE-IDENTITY", f"{path}:3:5") for path in UNRESOLVED}, tree


@pytest.mark.parametrize("one_name", [True, False], ids=["both unresolved", "as git merge leaves them"])
def test_an_unresolved_file_and_folder_of_one_name_stop_no_verdict(world, one_name):
    # refs: AC-draft-81b0f7-1
    """One side changed a file, the other made a folder of its name. `git merge` renames the file; its strategy `resolve`
    can leave both unresolved under the one name, an index whose first versions no tree can hold."""
    repo = hiding_fixture(world)
    commit(world, repo, {"docs/both": "a file\n"}, "a file")
    world.git(repo, "checkout", "-q", "-b", "late")
    (repo / "docs/both").unlink()
    commit(world, repo, {"docs/both/in.md": "# In\n"}, "a folder in its place")
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {"docs/both": "a file, changed\n"}, "the file changed")
    world.git(repo, "merge", "-q", "--no-commit", "late", check=False)
    unresolved = {("1", "docs/both~HEAD"), ("2", "docs/both~HEAD")}
    if one_name:
        unresolved = {("1", "docs/both"), ("2", "docs/both"), ("3", "docs/both/in.md")}
        world.git(repo, "rm", "-q", "--cached", "-f", "docs/both~HEAD", "docs/both/in.md")
        blobs = {"1": "main~1:docs/both", "2": "main:docs/both", "3": "late:docs/both/in.md"}
        listed = "".join(f"100644 {world.git(repo, 'rev-parse', blobs[stage])} {stage}\t{path}\n"
                         for stage, path in sorted(unresolved))
        done = run_bounded(["git", "update-index", "--index-info"], cwd=repo, env=world.env, capture_output=True,
                           input=listed.encode())
        assert done.returncode == 0, done.stderr
    entries = {(line.split()[2], line.split("\t")[1]) for line in world.git(repo, "ls-files", "-u").splitlines()}
    assert entries == unresolved, entries
    write_lf(repo / "docs/plan.md", PLAN.replace("See SPEC-1.4.1 for naming.", "Now SPEC-1.4.1 names it."))
    world.git(repo, "add", "docs/plan.md")
    for tree in TREES:
        assert refused(world, repo, tree) == SETTLED, tree


def test_a_repository_with_no_commit_yet_starts_no_blame(world):
    # refs: AC-draft-81b0f7-1
    repo = world.repo("unborn")
    world.write_config(repo, FORMS_REGISTRIES, remote="")
    (repo / "docs/spec").mkdir(parents=True)
    write_lf(repo / "docs/spec/SPEC-1.md", SPEC_DOC)
    write_lf(repo / "docs/plan.md", "# Plan\n\nSee SPEC-1.4.1.\n")
    world.git(repo, "add", "-A")
    trace = world.root / "trace"
    env = {"GIT_TRACE": str(trace), "TMPDIR": str(world.root / "tmp")}
    (world.root / "tmp").mkdir()
    before = stored(repo)
    for tree in TREES:
        assert refused(world, repo, tree, env) == set(), tree
    write_lf(repo / "docs/plan.md", "# Plan\n\nSee SPEC-1.4.1 and SPEC-1.98.\n")
    assert refused(world, repo, "worktree", env) == {("E-CITE-SECTION", "docs/plan.md:3:20")}
    asked = trace.read_text("utf-8")
    assert "git ls-files" in asked, "the trace holds no git command of the engine"
    assert " blame " not in asked, [line for line in asked.splitlines() if " blame " in line]
    assert stored(repo) == before and strays(world, repo) == []


def test_a_new_file_of_the_text_of_one_beside_a_folder_of_its_name_is_new(world):
    # refs: AC-draft-81b0f7-1
    """In a tree of git `docs/a.md` comes before the folder `docs/a`, whose name git reads as `a/`. In a tree out of that
    order, git reads `docs/a.md` as gone from its place, and takes a new file of its text for that file renamed: the new
    Citation would then have the older commit, before the section was retitled."""
    repo = hiding_fixture(world)
    world.git(repo, "reset", "-q", "--hard", "HEAD~2")
    commit(world, repo, {"docs/a.md": PLAN + "Of its own.\n", "docs/a/one.md": "# One\n"}, "a beside a.md")
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED}, "a section retitled")
    new = ("docs/0.md", "docs/z.md")
    for path in new:
        write_lf(repo / path, PLAN + "Of its own.\n")
    world.git(repo, "add", *new)
    for path in new:
        assert committed_lines(world, repo, path) == {"0" * 40}, f"git gives {path} the lines of another file"
    for tree in TREES:
        found = {location.split(":")[0] for code, location in refused(world, repo, tree) if code == "E-CITE-IDENTITY"}
        assert "docs/a.md" in found, f"check --tree {tree}: the fixture retitles nothing: {found}"
        assert not found & set(new), f"check --tree {tree}: {found}"
