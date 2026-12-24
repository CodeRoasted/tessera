"""`tessr setup declare` in a working tree that holds more than the documents: a `.env`, a dump of a database, a file
staged for something else, a landed document whose edit is not finished. The `next:` is followed to its last by a reader
who runs each line as printed and thinks of nothing (`support.declaring.Reader`), on the default branch and
on another, landed by a merge and by a squash. Its commits hold the documents and the configuration alone; each other
file ends as it was; and no object the remote holds has a byte of them.

`TOKEN` is written in every file that nobody declared, and in the unfinished edit."""

from __future__ import annotations

import shlex
from itertools import islice, product
from pathlib import Path

import pytest

from support.check import shim
from support.declaring import CONFIG, DRAFTS, Reader, declared, project
from support.world import run_bounded, write_lf

TOKEN = "hunter2-5f3a9c"
LANDED = (b"Add the documents", b"Declare Tessera", b"Declare the global registry")
OLD = "docs/specs/old.md"
STRANGERS = ("docs/specs/.env", "docs/specs/README.md", "docs/specs/dump.sql", "docs/specs/log/run.txt", ".env", "dump.sql",
             "keys.txt")
LANDINGS = pytest.mark.parametrize("branch, squash", [("main", False), ("topic", False), ("topic", True)],
                                   ids=["on-main", "merged", "squashed"])


LEADING_DASH = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "`git add -specs/a.md` reads the name as options: the line names a document whose path starts with a dash as it is; "
    "the mark goes with the repair"))


def write(repo: Path, files: dict[str, str]) -> None:
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)


class Tree:
    """The repository on `branch`, `landed` on its default branch; each of `strangers` written, and the edit of each of
    `edited` begun."""

    def __init__(self, world, tmp_path: Path, branch: str, squash: bool, *, remote: bool = True, configured: bool = True,
                 landed: dict[str, str] | None = None, strangers: tuple[str, ...] = STRANGERS,
                 edited: tuple[str, ...] = ()):
        self.world, self.tmp_path = world, tmp_path
        self.repo = repo = project(world, tmp_path, remote, configured)
        if landed:
            write(repo, landed)
            world.commit_all(repo, "a document")
            if remote:
                world.git(repo, "push", "-q", "origin", "main")
        if branch != "main":
            world.git(repo, "switch", "-q", "-c", branch)
        self.base = world.git(repo, "rev-parse", "HEAD")
        write(repo, {path: f"# Mine\n\n{TOKEN}\n" for path in strangers})
        for path in edited:
            write_lf(repo / path, (repo / path).read_text("utf-8") + f"\nUnfinished {TOKEN}\n")
        self.kept = (*strangers, *edited)
        self.reader = Reader(world, tmp_path, repo, remote, squash)

    def stage(self, *paths: str) -> None:
        self.world.git(self.repo, "add", "--", *paths)

    def state(self) -> tuple[dict[str, bytes], str]:
        """What each file nobody declared holds, and what git says of it."""
        said = run_bounded(["git", "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *self.kept],
                           cwd=self.repo, env=self.world.env, capture_output=True, encoding="utf-8", check=True)
        return {path: (self.repo / path).read_bytes() for path in self.kept}, said.stdout

    def follow(self, line: str) -> None:
        """`line` to its last `next:`, each other file left as it was and none of them landed."""
        before = self.state()
        self.reader.follow(line)
        assert self.state() == before, self.told()
        held = Path(self.world.git(self.repo, "remote", "get-url", "origin")) if self.reader.remote else None
        if held is not None:
            objects = run_bounded(["git", "cat-file", "--batch-all-objects", "--batch"], cwd=held, env=self.world.env,
                                  capture_output=True, check=True).stdout
            assert any(said in objects for said in LANDED), "the premise: the route landed"
            assert TOKEN.encode() not in objects, "the remote holds what nobody declared\n" + self.told()
        assert self.world.git(self.repo, "log", "--all", "--format=%H", f"-S{TOKEN}") == "", self.told()

    def commits(self) -> list[list[str]]:
        """The paths of each commit the reader made, the landings of another branch aside."""
        world, repo = self.world, self.repo
        return [sorted(filter(None, run_bounded(["git", "show", "--no-renames", "--format=", "--name-only", "-z", commit], cwd=repo,
                                                env=world.env, capture_output=True, encoding="utf-8",
                                                check=True).stdout.split("\0")))
                for commit in world.git(repo, "rev-list", "--reverse", f"{self.base}..HEAD").split()]

    def numbered(self) -> int:
        """The rows of the one Ledger that the route started."""
        held = Path(self.world.git(self.repo, "remote", "get-url", "origin"))
        [ledger] = {ref for ref in self.world.remote_refs(held, "refs/tessera/alloc/")} - {"refs/tessera/alloc/adr"}
        return len(self.world.git(held, "cat-file", "-p", f"{ledger}:entries").splitlines())

    def checked(self) -> None:
        judged = self.world.tessr(self.repo, "check", "--tree", "default", env=shim(self.tmp_path))
        assert judged.code == 0, judged.out + judged.err + self.told()

    def told(self) -> str:
        return "\n".join(self.reader.told)


def operands(line: str, program: str) -> list[list[str]]:
    """The words after `program` in each command of `line`, as a shell reads them."""
    words = shlex.split(line.replace("; ", " ; "))
    found, at = [], []
    for word in [*words, "&&"]:
        if word in ("&&", ";"):
            if at[:2] == program.split():
                found.append(at[2:])
            at = []
        else:
            at.append(word)
    return found


def documents(count: int) -> dict[str, str]:
    """Documents whose names state no number, in byte order."""
    names = ("".join(letters) for letters in product("abcdefghijklmno", repeat=2))
    return {f"docs/specs/{name}.md": f"# {name.upper()}\n" for name in islice(names, count)}


@LANDINGS
@pytest.mark.parametrize("configured", [True, False], ids=["one-more", "the-first"])
def test_what_stands_beside_the_documents_is_neither_committed_nor_pushed(world, tmp_path, branch, squash, configured):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, squash, configured=configured, landed={OLD: "# Old\n\nIts text.\n"}, edited=(OLD,))
    write(tree.repo, DRAFTS)
    line = declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC")
    tree.follow(line)
    assert tree.commits() == [sorted(DRAFTS), [CONFIG]], tree.told()
    assert tree.numbered() == 3, tree.told()
    tree.checked()


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_in_local_mode_what_stands_beside_the_documents_is_not_committed(world, tmp_path, branch):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, False, remote=False, landed={OLD: "# Old\n\nIts text.\n"}, edited=(OLD,))
    write(tree.repo, DRAFTS)
    tree.follow(declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC"))
    assert tree.commits() == [sorted(DRAFTS), [CONFIG]], tree.told()


@LANDINGS
def test_numbered_documents_go_with_the_declaration_and_what_stands_beside_them_does_not(world, tmp_path, branch, squash):
    # refs: AC-299, AC-318, ADR-26.2.21
    tree = Tree(world, tmp_path, branch, squash)
    numbered = f"docs/specs/SPEC-{1}.md"
    write(tree.repo, {numbered: "# Wire format\n"})
    tree.follow(declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC"))
    assert tree.commits() == [[CONFIG, numbered]], tree.told()
    assert tree.numbered() == 1, tree.told()


@LANDINGS
@pytest.mark.parametrize("path", ["ROADMAP.md", "my roadmap.md", pytest.param("-roadmap.md", marks=LEADING_DASH)])
def test_one_document_at_the_root_takes_nothing_of_the_root_with_it(world, tmp_path, branch, squash, path):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, squash, strangers=(".env", "dump.sql", "draft.md", "notes/mine.md"),
                edited=("README.md",))
    write(tree.repo, {path: "# Roadmap\n"})
    given = ["--", path] if path.startswith("-") else [path]
    tree.follow(declared(world, tmp_path, tree.repo, "--prefix", "PLAN", *given))
    assert tree.commits() == [[path], [CONFIG]], tree.told()


STAGED = {"a-new-file": "keys.txt", "the-edit-of-a-landed-document": OLD, "a-file-of-the-folder": "docs/specs/dump.sql"}


@LANDINGS
@pytest.mark.parametrize("staged", STAGED)
def test_what_was_staged_for_something_else_stays_staged(world, tmp_path, branch, squash, staged):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, squash, landed={OLD: "# Old\n\nIts text.\n"}, edited=(OLD,))
    tree.stage(STAGED[staged])
    write(tree.repo, DRAFTS)
    line = declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC")
    added = operands(line, "git add")
    committed = [words[words.index("--") + 1:] if "--" in words else [] for words in operands(line, "git commit")]
    assert added and committed == added, line
    tree.follow(line)
    assert tree.commits() == [sorted(DRAFTS), [CONFIG]], tree.told()
    assert world.git(tree.repo, "diff", "--cached", "--name-only") == STAGED[staged], tree.told()


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_a_rename_is_committed_whole_beside_a_staged_file(world, tmp_path, branch):
    # refs: AC-318, ADR-26.2.19
    """The three files are committed and not landed: detection renames the third, and the reader runs that line first."""
    tree = Tree(world, tmp_path, branch, False)
    third = f"docs/specs/SPEC-{4}-retry.md"
    write(tree.repo, {"docs/specs/0001-wire.md": "# Wire\n", "docs/specs/0002-auth.md": "# Auth\n", third: "# Retry\n"})
    world.git(tree.repo, "add", "docs/specs/0001-wire.md", "docs/specs/0002-auth.md", third)
    world.git(tree.repo, "commit", "-q", "-m", "my documents")
    tree.base = world.git(tree.repo, "rev-parse", "HEAD")
    write(tree.repo, {"docs/specs/loose.md": "# Loose\n"})
    tree.stage("keys.txt")
    done = world.tessr(tree.repo, "setup", "declare", "docs/specs", "--prefix", "SPEC", env=shim(tmp_path))
    assert done.code == 0, done.out + done.err
    [rename] = [text.removeprefix("  rename: ") for text in done.out.splitlines() if text.startswith("  rename: ")]
    lead, line = "next: run each rename: line above; then: ", done.out.splitlines()[-1]
    assert line.startswith(lead), line
    assert tree.reader.sh(rename).returncode == 0
    tree.follow(line.removeprefix(lead))
    assert tree.commits() == [["docs/specs/0004-retry.md", third, "docs/specs/loose.md"], [CONFIG]], tree.told()
    assert world.git(tree.repo, "diff", "--cached", "--name-only") == "keys.txt", tree.told()
    tree.checked()


# -- how many documents ------------------------------------------------------------------------------------------------

PATTERN = "docs/specs/*.md"


@LANDINGS
@pytest.mark.parametrize("count", [10, 200])
def test_the_line_names_ten_documents_and_writes_two_hundred_as_a_pattern(world, tmp_path, branch, squash, count):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, squash, landed={OLD: "# Old\n\nIts text.\n"}, edited=(OLD,))
    brought = documents(count)
    write(tree.repo, brought)
    line = declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC")
    first = operands(line, "git add")[0]
    if count == 10:
        assert first == list(brought), line
    else:
        assert first[0] == PATTERN and sorted(first[1:]) == [f":(exclude){path}" for path in ("docs/specs/README.md", OLD)], line
        assert line.startswith(f'git add "{PATTERN}" ":(exclude)docs/specs/'), line
    tree.follow(line)
    assert tree.commits() == [sorted(brought), [CONFIG]], tree.told()
    assert tree.numbered() == count + 1, tree.told()


def test_two_hundred_documents_alone_in_their_folder_are_one_operand(world, tmp_path):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, "main", False, strangers=("docs/specs/.env", "keys.txt"))
    write(tree.repo, documents(200))
    line = declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC")
    assert line.startswith(f'git add "{PATTERN}" && git commit -m "Add the documents" && '), line
    tree.follow(line)
    assert tree.commits() == [sorted(documents(200)), [CONFIG]], tree.told()


@pytest.mark.parametrize("beside, pattern", [(0, True), (9, True), (10, False)])
def test_eleven_documents_are_a_pattern_where_that_takes_fewer_operands(world, tmp_path, beside, pattern):
    # refs: ADR-26.2.19
    """The files beside them are one `README.md` in each of `beside` folders below, which no Registry holds."""
    strangers = tuple(f"docs/specs/kind-{number}/README.md" for number in range(beside))
    tree = Tree(world, tmp_path, "main", False, strangers=(*strangers, "docs/specs/.env"))
    brought = documents(11)
    write(tree.repo, brought)
    line = declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC")
    first = operands(line, "git add")[0]
    assert sorted(first) == sorted([PATTERN, *(f":(exclude){path}" for path in strangers)] if pattern else brought), line
    tree.follow(line)
    assert tree.commits() == [sorted(brought), [CONFIG]], tree.told()


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_two_hundred_documents_beside_a_staged_file_leave_it_staged(world, tmp_path, branch):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, False)
    tree.stage("docs/specs/README.md", "keys.txt")
    write(tree.repo, documents(200))
    tree.follow(declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC"))
    assert tree.commits() == [sorted(documents(200)), [CONFIG]], tree.told()


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_many_numbered_documents_at_the_root_take_no_other_markdown_file(world, tmp_path, branch):
    # refs: AC-299, AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, False, strangers=(".env", "draft.md", "notes/mine.md"), edited=("README.md",))
    numbered = {f"SPEC-{number}.md": f"# Part {number}\n" for number in range(1, 13)}
    write(tree.repo, numbered)
    line = declared(world, tmp_path, tree.repo, ".", "--prefix", "SPEC")
    [added] = operands(line, "git add")
    assert added[:2] == [CONFIG, "*.md"], line
    assert sorted(added[2:]) == [f":(exclude){path}" for path in ("README.md", "draft.md", "notes/mine.md")], line
    tree.follow(line)
    assert tree.commits() == [sorted([CONFIG, *numbered])], tree.told()


# -- the names a shell reads otherwise ---------------------------------------------------------------------------------
# A `"` and a `*` are in none: a document's name holds neither, `E-FORM-PORTABLE`.

NAMES = ("a day.md", "it's.md", "-draft.md", "été.md", "cost $5 & more.md")
FOLDERS = [
    pytest.param("docs/specs", id="plain"),
    pytest.param("docs/my specs", id="a-space"),
    pytest.param("docs/l'été", id="a-quote-and-an-accent"),
    pytest.param("-specs", id="a-leading-dash", marks=LEADING_DASH),
]


@LANDINGS
@pytest.mark.parametrize("folder", FOLDERS)
def test_a_name_that_a_shell_reads_otherwise_is_still_one_operand(world, tmp_path, branch, squash, folder):
    # refs: AC-318, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, squash,
                strangers=(f"{folder}/.env", f"{folder}/README.md", ".env", "my keys.txt", "a", "draft.md"))
    brought = {f"{folder}/{name}": f"# {number}\n" for number, name in enumerate(NAMES)}
    write(tree.repo, brought)
    tree.stage("my keys.txt")
    given = ["--", folder] if folder.startswith("-") else [folder]
    tree.follow(declared(world, tmp_path, tree.repo, "--prefix", "SPEC", *given))
    assert tree.commits() == [sorted(brought), [CONFIG]], tree.told()
    assert tree.numbered() == len(brought), tree.told()


@pytest.mark.parametrize("branch", ["main", "topic"])
def test_a_document_whose_name_git_reads_as_a_pattern_brings_itself_alone(world, tmp_path, branch):
    # refs: ADR-26.2.19
    """`READM[E].md` is a name on every platform, and the pattern of `README.md`."""
    tree = Tree(world, tmp_path, branch, False)
    brought = {"docs/specs/READM[E].md": "# Letters\n", "docs/specs/plan.md": "# Plan\n"}
    write(tree.repo, brought)
    tree.follow(declared(world, tmp_path, tree.repo, "docs/specs", "--prefix", "SPEC"))
    assert tree.commits() == [sorted(brought), [CONFIG]], tree.told()


# -- the names file of the Global registry -----------------------------------------------------------------------------

WORDS = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n| Ledger | | A record. |\n| Berth | Quay | A place. |\n"
MERGED_BY_UNION = [".gitattributes"]
"""The commit the convergence's own `next:` asks for."""


def bound_to_two(tree: Tree) -> None:
    """The two names of `WORDS` are bound in the order of their rows, by a name and by an alias."""
    for asked, number in (("Ledger", 1), ("Quay", 2)):
        found = tree.world.tessr(tree.repo, "brief", asked, "--json", env=shim(tree.tmp_path))
        assert found.code == 0, found.out + found.err + tree.told()
        assert found.json()["node"]["address"] == f"TERM-{number}", found.out + tree.told()


@LANDINGS
@pytest.mark.parametrize("path", ["docs/lexicon.md", "docs/my names.md"])
def test_an_untracked_names_file_goes_with_its_declaration_and_its_names_are_bound(world, tmp_path, branch, squash, path):
    # refs: AC-318, AC-415, ADR-26.2.19
    tree = Tree(world, tmp_path, branch, squash, landed={OLD: "# Old\n\nIts text.\n"}, edited=(OLD,))
    write(tree.repo, {path: WORDS})
    line = declared(world, tmp_path, tree.repo, path, "--global")
    assert operands(line, "git add") == [[CONFIG, path]], line
    tree.follow(line)
    assert tree.commits() == [sorted([CONFIG, path]), MERGED_BY_UNION], tree.told()
    tree.checked()
    bound_to_two(tree)


@LANDINGS
def test_a_landed_names_file_whose_edit_is_not_finished_stays_out_of_the_declaration(world, tmp_path, branch, squash):
    # refs: AC-318, AC-415, ADR-26.2.19
    path = "docs/lexicon.md"
    tree = Tree(world, tmp_path, branch, squash, landed={path: WORDS}, edited=(path,))
    line = declared(world, tmp_path, tree.repo, path, "--global")
    assert operands(line, "git add") == [[CONFIG]], line
    tree.follow(line)
    assert tree.commits() == [[CONFIG], MERGED_BY_UNION], tree.told()
    bound_to_two(tree)
