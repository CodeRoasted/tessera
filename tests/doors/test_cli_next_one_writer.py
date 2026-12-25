"""One writer for each commit that `tessr` prints, `foundation/landing.py`, and one door for each `next:` line, the
client's painter: read from the package's source. A text that the reading cannot follow to its words is
a finding, never a silence. No undo names a folder or the whole tree. Then the painter's `cd`, on every `next:` text of the package."""

from __future__ import annotations

import ast
import re

import pytest

from support.paste import judge
from support.printed import commands
from tessr.doors import cli
from tessr.doors.client import Client

SOURCE = judge().SOURCE
WRITER = "foundation/landing.py"
RUNNER = "foundation/gitio.py"
"""The module that runs git, whose refusals name the git command that failed."""
COMMIT = re.compile(r"\bgit(?: -\S+| \{\})* (?:add|commit)\b(?!-)")
UNREAD = re.compile(r"\bgit (?:\{\}|$)")
"""A git command whose verb is filled at run time."""


def sources() -> dict[str, str]:
    return {path.relative_to(SOURCE).as_posix(): path.read_text("utf-8") for path in sorted(SOURCE.rglob("*.py"))}


def texts(source: str) -> list[tuple[int, str, str]]:
    """Every string of a module that is no docstring and that no `startswith` reads, with its line and the function that holds it: an f-string whole,
    `{}` for each value; a `+` of strings joined, `{}` for what is no string; the words of a list that starts with the
    word `git`, joined by spaces."""
    tree = ast.parse(source)
    inside: dict[int, str] = {}
    held = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    held.update(id(part) for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "startswith" for argument in node.args for part in ast.walk(argument))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inside.update({id(child): node.name for child in ast.walk(node)})

    def read(node: ast.AST) -> str | None:
        if isinstance(node, ast.JoinedStr):
            held.update(id(part) for part in ast.walk(node) if part is not node)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = read(node.left), read(node.right)
            if left is None and right is None:
                return None
            held.update((id(node.left), id(node.right)))
            return ("{}" if left is None else left) + ("{}" if right is None else right)
        if isinstance(node, (ast.List, ast.Tuple)) and node.elts and judge().literal(node.elts[0]) == "git":
            return " ".join(judge().literal(item) or "{}" for item in node.elts)
        return judge().literal(node)

    found = []
    for node in ast.walk(tree):  # a node comes before its parts, which `read` then holds
        if id(node) not in held and (text := read(node)) is not None:
            found.append((node.lineno, inside.get(id(node), ""), text))
    return found


def other_writers(modules: dict[str, str]) -> list[str]:
    """Each text that commits, or may, outside the one writer."""
    return [f"{name}:{line}: {'a commit' if COMMIT.search(text) else 'a git command with no verb'}: {text!r}"
            for name, source in modules.items() if name not in (WRITER, RUNNER)
            for line, _, text in texts(source) if COMMIT.search(text) or UNREAD.search(text)]


@pytest.mark.parametrize("planted, what", [
    ('NEXT = f"git add {path} && git commit -m x"', "a commit"),
    ('def say(path):\n    return "to keep it: git commit -m " + path', "a commit"),
    ('line = f"git -C {top} add {path}"', "a commit"),
    ('line = " ".join(["git", "commit", "-m", message])', "a commit"),
    ('line = "git " + verb + " " + path', "a git command with no verb"),
    ('line = f"git {verb} {path}"', "a git command with no verb"),
])
def test_the_reading_finds_a_commit_written_elsewhere_and_a_verb_it_cannot_read(planted, what):
    # refs: AC-39
    [found] = other_writers({"engine/planted.py": planted})
    assert found.split(": ")[1] == what, found
    assert other_writers({WRITER: planted}) == []


def test_the_reading_passes_what_commits_nothing():
    # refs: AC-39
    assert other_writers({"engine/planted.py": '"""Then git add x."""\nLINE = "git push origin main"\n'
                          'HOOK = "git commit-tree x"\nWORDS = "a git clone"\n'}) == []


def test_every_text_that_commits_is_written_by_the_one_writer():
    # refs: AC-39, ADR-26.2.24.2
    modules = sources()
    assert any(COMMIT.search(text) for _, _, text in texts(modules[WRITER])), "the premise: the writer writes one"
    found = other_writers(modules)
    assert found == [], f"{len(found)} written elsewhere:\n" + "\n".join(found)


def test_the_collector_reads_every_text_that_commits():
    # refs: AC-39
    """A `next:` that the collector does not reach is judged by nothing: each text of the writer that commits is one of
    the templates it reads."""
    reached = {template.text for template in judge().next_templates()}
    lost = [text for _, _, text in texts(sources()[WRITER]) if COMMIT.search(text)
            and not any(text in held or held in text for held in reached if COMMIT.search(held))]
    assert lost == [], lost


DOORS = {("doors/cli.py", "next"): "the client's painter",
         ("foundation/errors.py", "render"): "a refusal, whose line the painter writes again",
         ("foundation/errors.py", "rendered"): "a refusal, whose line the painter writes again",
         ("doors/mcp.py", "refused_start"): "another door, which writes from the top",
         ("foundation/wire.py", "hook_guard"): "the shell of a hook that finds no tessr"}


def other_doors(modules: dict[str, str]) -> list[str]:
    return [f"{name}:{line}: in {function}: {text[-60:]!r}" for name, source in modules.items()
            for line, function, text in texts(source)
            if re.search(r"next: (?:\{\}|$)", text) and (name, function) not in DOORS]


def test_the_painter_alone_writes_a_next_line():
    # refs: ADR-26.2.24.2
    assert other_doors({"doors/planted.py": 'def say(line):\n    print(f"next: {line}")'}) != []
    assert other_doors({"doors/planted.py": 'def say(line):\n    print("next: " + line)'}) != []
    found = other_doors(sources())
    assert found == [], "a next: line that no cd can open:\n" + "\n".join(found)


# -- the undos ----------------------------------------------------------------------------------------------------------

UNDOES = re.compile(r"\bgit (restore|checkout|reset|clean|stash|rm|read-tree|checkout-index)\b(?! could not\b)([^;&]*)")
FOLDER = re.compile(r"(?:^|\s)(?:\.{1,2}|:/|:\(top\)|\S*/|\.tessera|docs|\S*\*\S*)(?=\s|$)")


def undoing_the_whole(modules: dict[str, str]) -> list[str]:
    """Each command of the package's texts that puts back, or drops, more than the files it names."""
    found = []
    for name, source in modules.items():
        for line, _, text in texts(source):
            for verb, words in UNDOES.findall(text):
                _, dashes, paths = words.partition(" -- ")
                if verb == "reset" and re.fullmatch(r" --keep \S+", words):
                    continue
                if verb not in ("restore", "checkout") or not dashes or not paths.strip() or FOLDER.search(paths):
                    found.append(f"{name}:{line}: git {verb}{words}")
    return found


@pytest.mark.parametrize("planted", [
    "git restore --staged --worktree .", "git restore --staged --worktree -- .", "git checkout {ref} -- .tessera",
    "git checkout HEAD -- docs/", "git checkout .", "git checkout {ref}", "git reset --hard {ref}", "git restore -- '*.md' x",
    "git reset --merge ORIG_HEAD", "git stash", "git clean -fd", "git restore -- :/",
])
def test_the_search_finds_an_undo_that_takes_more_than_its_files(planted):
    # refs: ADR-26.2.24.2
    assert len(undoing_the_whole({"engine/planted.py": f'UNDO = f"to undo: {planted}; or keep it"'})) == 1


def test_the_search_passes_an_undo_that_names_its_files():
    # refs: ADR-26.2.24.2
    held = "git restore --staged --worktree -- {paths} && git checkout {ref} -- {path}; git reset --keep ORIG_HEAD"
    assert undoing_the_whole({"engine/planted.py": f'UNDO = f"{held}"'}) == []


def test_no_undo_of_the_package_names_a_folder_or_the_whole_tree():
    # refs: ADR-26.2.24.2
    modules = sources()
    assert sum(len(UNDOES.findall(text)) for source in modules.values() for _, _, text in texts(source)) >= 5, \
        "the premise: the undos are read"
    found = undoing_the_whole(modules)
    assert found == [], "\n".join(found)


# -- the opening of each command line -----------------------------------------------------------------------------------

@pytest.fixture
def paint(world, monkeypatch, capsys):
    """What the client prints below the top for each `next:` text that an answer holds: `tessr ledger reset`, whose
    answer holds a list of them."""
    remote = world.seeded_remote()
    repo = world.clone(remote, "clone")
    (repo / "docs").mkdir(exist_ok=True)

    def painted(lines: list[str], at: str = "docs") -> list[str]:
        answer = {"plan": False, "registry": "dec", "epoch": 1, "ledger": "0" * 40, "counter": 1, "refs": [],
                  "released": [], "configuration": {"source": "default", "branch": "main", "commit": "0" * 40,
                                                  "worktree_differs": []}, "next": lines, "exit": 0}
        monkeypatch.setattr(Client, "request", lambda self, *_, **__: (200, answer))
        monkeypatch.chdir(repo / at)
        code = cli.main(["ledger", "reset", "dec", "--confirm", "dec", "--digest", "0" * 64])
        printed = capsys.readouterr()
        assert code == 0, printed.err
        return [text.removeprefix("next: ") for text in printed.out.splitlines() if text.startswith("next: ")]

    return repo, painted


def opened(line: str, opening: str) -> str:
    """`line` with `opening` before the command line of each clause: at its start, or after its last `: `."""
    clauses = judge().clauses(line)
    for at, clause in enumerate(clauses):
        for command in commands(clause):
            assert clause.endswith(command), clause
            clauses[at] = clause[:len(clause) - len(command)] + opening + command
    return "; ".join(clauses)


def whole_lines() -> list[str]:
    """Every `next:` text of the package that is a line by itself, each value it formats one plain word."""
    module, found = judge(), set()
    for template in module.next_templates():
        text = template.text.split("\n", 1)[0].replace("{}", "x1")
        if text and text == text.strip() and text[0].isalnum() and module.line_defects(text) == []:
            found.add(text)
    return sorted(found)


def test_below_the_top_every_line_of_the_package_opens_each_command_with_the_top(paint):
    # refs: AC-39, ADR-26.2.24.2, ADR-26.2.24.7
    repo, painted = paint
    lines = whole_lines()
    assert len(lines) > 300 and sum(bool(commands(line)) for line in lines) > 150, "the premise: the texts are read"
    opening = f"cd {repo} && "
    shown = painted(lines)
    assert len(shown) == len(lines)
    wrong = [f"{line!r}\n  printed {got!r}" for line, got in zip(lines, shown) if got != opened(line, opening)]
    assert wrong == [], f"{len(wrong)} of {len(lines)}:\n" + "\n".join(wrong[:20])
    assert [defect for got in shown for defect in judge().line_defects(got)] == []


def test_at_the_top_every_line_of_the_package_is_printed_as_it_is(paint):
    # refs: ADR-26.2.24.2
    _, painted = paint
    lines = whole_lines()
    assert painted(lines, "") == lines


@pytest.mark.parametrize("line, expected", [
    ('tessr mint dec "Cache; tessr sync: tessr sync"', '@tessr mint dec "Cache; tessr sync: tessr sync"'),
    ('declare it first: tessr mint dec "A: tessr sync; git add x"',
     'declare it first: @tessr mint dec "A: tessr sync; git add x"'),
    ("tessr mint dec 'Cost $5; git add x: tessr sync'", "@tessr mint dec 'Cost $5; git add x: tessr sync'"),
    ("mend the ref's file; then run again: tessr sync", "mend the ref's file; then run again: @tessr sync"),
    ("land that commit on main (merge or pull request)", "land that commit on main (merge or pull request)"),
    ("tessr sync && git push origin main; then: tessr init", "@tessr sync && git push origin main; then: @tessr init"),
])
def test_a_title_that_reads_as_a_command_is_no_command(paint, line, expected):
    # refs: AC-39, ADR-26.2.24.2
    repo, painted = paint
    assert painted([line]) == [expected.replace("@", f"cd {repo} && ")]
