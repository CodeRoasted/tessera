"""A repository whose gate has four kinds of error to refuse, and what can hide each from a command that reads git: a
replace ref, `shallow`, `info/grafts`. Every one is written in a throwaway clone and taken away by the test.

The default branch holds: an Address no Entry owns and an Address whose section never was (`docs/bad.md`), each cited;
a Citation, on the first-parent chain and on a merged branch, of a section retitled since (`docs/plan.md`,
`docs/side.md`); and a name whose row was deleted (`docs/names.md`)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC, commit
from support.names import GLOBAL_REGISTRIES, NAMES_HEADER
from support.world import FORMS_REGISTRIES, World, local_repo_with, write_lf

BAD = "# Bad\n\nSee SPEC-77 and SPEC-1.99.\n"
NOTHING_CITED = "# Bad\n\nSee nothing.\n"
UNKNOWN = ("E-CITE-UNKNOWN", "docs/bad.md:3:5")
NO_SECTION = ("E-CITE-SECTION", "docs/bad.md:3:17")
RETITLED_SINCE = ("E-CITE-IDENTITY", "docs/plan.md:3:5")
RETITLED_SINCE_MERGED = ("E-CITE-IDENTITY", "docs/side.md:3:5")
NAME_GONE = ("E-NAME-UNBOUND", "docs/names.md")
REFUSED = (UNKNOWN, NO_SECTION, RETITLED_SINCE, RETITLED_SINCE_MERGED, NAME_GONE)
"""What `tessr check` refuses in the fixture, whatever any command saw before it."""


def _built(world: World, name: str) -> Path:
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/dec/DEC-3.md": DEC_DOC,
                                   "docs/names.md": NAMES_HEADER}, FORMS_REGISTRIES + GLOBAL_REGISTRIES, name=name)
    minted = world.tessr(repo, "mint", "global", "Ledger", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "a name")
    commit(world, repo, {"docs/plan.md": PLAN}, "a plan that cites sections")
    world.git(repo, "checkout", "-q", "-b", "side")
    commit(world, repo, {"docs/side.md": "# Side\n\nSee SPEC-1.4.1 on the side.\n"}, "a branch that cites one")
    world.git(repo, "checkout", "-q", "main")
    commit(world, repo, {"docs/main.md": "# Main\n"}, "main goes on")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the branch merged", "side")
    commit(world, repo, {"docs/spec/SPEC-1.md": RETITLED, "docs/names.md": NAMES_HEADER}, "a section retitled, a name gone")
    commit(world, repo, {"docs/bad.md": BAD}, "two bad citations")
    return repo


def hiding_fixture(world: World, name: str = "repo") -> Path:
    return world.from_template(name, "hiding-fixture", _built)


class Hidden(NamedTuple):
    """Something written in a clone that changes what git answers of its objects: `put`, then `taken` away."""

    put: Callable[[], None]
    taken: Callable[[], None]


def _blob(world: World, repo: Path, text: str) -> str:
    path = repo / ".git/a-blob"
    write_lf(path, text)
    try:
        return world.git(repo, "hash-object", "-w", str(path))
    finally:
        path.unlink()


def _replaced(world: World, repo: Path, old: str, new: str) -> Hidden:
    named = world.git(repo, "rev-parse", old)
    assert named != new, f"{old} is already {new}: the replace ref would hide nothing"

    def put() -> None:
        world.git(repo, "replace", named, new)
        assert named in world.git(repo, "replace", "-l").split(), f"no replace ref stands over {old}"

    def taken() -> None:
        world.git(repo, "replace", "-d", named)

    return Hidden(put, taken)


def _written(path: Path, text: str) -> Hidden:
    assert not path.exists(), path

    def put() -> None:
        path.parent.mkdir(exist_ok=True)
        write_lf(path, text)

    return Hidden(put, path.unlink)


def hidden(world: World, repo: Path, what: str) -> Hidden:
    """What hides an error of the fixture, by name:

    - `citing document`: the blob of `docs/bad.md` read as one that cites nothing;
    - `cited document`: the blob of SPEC-1 read as one that has every section cited;
    - `configuration`: the default branch's configuration read as one that numbers Specs with another prefix;
    - `tree`: the tip's tree read as one with no bad citation; `commit`: the tip read as a commit of that tree;
    - `parents`: the tip read as a root commit; `introduction`: the commit that wrote `docs/plan.md` read as one that
      holds the section as it is titled today;
    - `older names`: the version of `docs/names.md` that declared the name read as one that declares none;
    - `shallow` and `grafts`: the history cut at the tip."""

    def git(*args: str) -> str:
        return world.git(repo, *args)

    before = git("rev-parse", "HEAD~2^{tree}")
    if what == "citing document":
        return _replaced(world, repo, "HEAD:docs/bad.md", _blob(world, repo, NOTHING_CITED))
    if what == "cited document":
        return _replaced(world, repo, "HEAD:docs/spec/SPEC-1.md",
                         _blob(world, repo, SPEC_DOC + "\n## 99 There after all\n\nBody.\n"))
    if what == "configuration":
        text = (repo / ".tessera/registries.toml").read_text("utf-8")
        return _replaced(world, repo, "HEAD:.tessera/registries.toml",
                         _blob(world, repo, text.replace('prefix = "SPEC"', 'prefix = "SPEK"')))
    if what == "tree":
        return _replaced(world, repo, "HEAD^{tree}", before)
    if what == "commit":
        return _replaced(world, repo, "HEAD", git("commit-tree", before, "-p", "HEAD~1", "-m", "another tree"))
    if what == "parents":
        return _replaced(world, repo, "HEAD", git("commit-tree", "HEAD^{tree}", "-m", "no parent"))
    if what == "introduction":
        introduced = git("log", "--format=%H", "--diff-filter=A", "--", "docs/plan.md")
        return _replaced(world, repo, introduced,
                         git("commit-tree", "HEAD^{tree}", "-p", f"{introduced}~1", "-m", "another text"))
    if what == "older names":
        return _replaced(world, repo, "HEAD~2:docs/names.md", git("rev-parse", "HEAD:docs/names.md"))
    tip = git("rev-parse", "HEAD") + "\n"
    if what == "shallow":
        return _written(repo / ".git/shallow", tip)
    assert what == "grafts", what
    return _written(repo / ".git/info/grafts", tip)


def whole_clone(world: World, source: Path, name: str, depth: int | None = None) -> Path:
    """A clone of the local-mode `source` with its Ledgers, made by git's own commands: whole, or `depth` commits deep."""
    cut = [] if depth is None else ["--depth", str(depth)]
    path = world.root / name
    world.git(world.root, "clone", "-q", *cut, "--no-single-branch", source.as_uri(), str(path))
    world.git(path, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
    world.clones.append(path)
    assert (path / ".git/shallow").exists() is (depth is not None), f"a clone {depth} deep"
    return path


def partial_clone(world: World, source: Path, name: str, filtered: str) -> Path:
    world.git(source, "config", "uploadpack.allowFilter", "true")
    world.git(source, "config", "uploadpack.allowAnySHA1InWant", "true")
    path = world.root / name
    world.git(world.root, "clone", "-q", f"--filter={filtered}", "--no-single-branch", source.as_uri(), str(path))
    world.git(path, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
    world.clones.append(path)
    return path


def lacks_objects(world: World, repo: Path) -> bool:
    """Whether the history of `repo` names an object that it does not hold, asked with no fetch."""
    listed = world.git(repo, "rev-list", "--objects", "--missing=print", "--all")
    return any(line.startswith("?") for line in listed.splitlines())


REPLACED = ("citing document", "cited document", "configuration", "tree", "commit", "parents", "introduction",
            "older names")
"""What `hidden` hides by a replace ref."""
