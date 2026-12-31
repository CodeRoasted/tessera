"""One writer for each commit that `tessr` prints, `foundation/landing.py`, and one door for each `next:` line, the
client's painter: read from the package's source. A text that the reading cannot follow to its words is
a finding, never a silence. Then the painter's `cd`, on every `next:` text of the package."""

from __future__ import annotations

import re

import pytest

from support.paste import judge
from support.printed import commands
from support.texts import constants, sources, texts
from tessr.doors import cli
from tessr.doors.client import Client

WRITER = "foundation/landing.py"
RUNNER = "foundation/gitio.py"
"""The module that runs git, whose refusals name the git command that failed."""
OPTIONS = r"(?: (?:\{\})*-[cC] \S+| (?:\{\})*-(?![cC] )\S+| (?:\{\})+(?=[a-z]))*"
"""The options before git's verb. A value filled at run time is options where the next word touches it, as in `git
{}fetch`: it ends with its own space. One that stands as a word can be the verb."""
COMMIT = re.compile(rf"\bgit{OPTIONS}(?: \{{\}})*(?: |(?<=\}}))(?:add|commit)\b(?!-)")
UNREAD = re.compile(rf"\bgit{OPTIONS} (?:(?:\{{\}})+(?![a-z{{-])|$)")
"""A git command whose verb is filled at run time."""


def other_writers(modules: dict[str, str]) -> list[str]:
    """Each text that commits, or may, outside the one writer."""
    known = constants(modules)
    return [f"{name}:{line}: {'a commit' if COMMIT.search(text) else 'a git command with no verb'}: {text!r}"
            for name, source in modules.items() if name not in (WRITER, RUNNER)
            for line, _, text in texts(source, known) if COMMIT.search(text) or UNREAD.search(text)]


@pytest.mark.parametrize("planted, what", [
    ('NEXT = f"git add {path} && git commit -m x"', "a commit"),
    ('def say(path):\n    return "to keep it: git commit -m " + path', "a commit"),
    ('line = f"git -C {top} add {path}"', "a commit"),
    ('line = " ".join(["git", "commit", "-m", message])', "a commit"),
    ('line = "git " + verb + " " + path', "a git command with no verb"),
    ('line = f"git {verb} {path}"', "a git command with no verb"),
    ('line = f"git {leads}commit -m {message}"', "a commit"),
    ('line = f"git {leads}-c core.bare=false add {path}"', "a commit"),
    ('PLAIN = "-c core.bare=false"\nline = f"git {leads}{PLAIN} commit -m {message}"', "a commit"),
    ('line = f"git init -q {top} && git --git-dir={top} commit -m x"', "a commit"),
    ('line = f"git {leads}{verb} {path}"', "a git command with no verb"),
    ('line = f"git {leads}-c core.bare=false {verb} {path}"', "a git command with no verb"),
    ('line = f"git -C {top} {verb}"', "a git command with no verb"),
])
def test_the_reading_finds_a_commit_written_elsewhere_and_a_verb_it_cannot_read(planted, what):
    # refs: AC-39
    [found] = other_writers({"engine/planted.py": planted})
    assert found.split(": ")[1] == what, found
    assert other_writers({WRITER: planted}) == []


def test_the_reading_passes_what_commits_nothing():
    # refs: AC-39
    assert other_writers({"foundation/planted.py": 'PLAIN = "-c core.bare=false"\nLINE = f"git {leads}fsck; then git '
                          '{leads}-c a.b={x} fetch -q {source} && git {leads}{PLAIN} pack-objects --all {to}"\n'}) == []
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
         ("registries/converge.py", "_unworded"): "a question at a terminal, whose line is an edit of a file and no command",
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


def by_itself(text: str) -> bool:
    """Whether `text` can be a whole line. A `cd` with nothing after it runs nothing: it is the start of a line that its
    writer joins, and that goes to the top by it."""
    return bool(text) and text == text.strip() and text[0].isalnum() and re.fullmatch(r"cd \S+", text) is None


@pytest.mark.parametrize("text, whole", [("cd x1", False), ("cd x1 && git push origin x1", True), ("git push origin x1", True)])
def test_a_cd_that_runs_nothing_is_the_start_of_a_line(text, whole):
    # refs: ADR-26.2.24.2
    assert by_itself(text) is whole


NEVER_PRINTED = {"confirm\tx1\tx1\tx1\tx1", "section\tx1\tx1\tx1\tx1x1", "x1\tx1\tx1\tx1", "x1\tx1\tx1\tx1x1", "x1\tx1\tx1x1",
                 "x1x1\x1b[0m"}
"""What the collector takes for a `next:` and no door prints as one, since it finds a function by its name alone: the rows of
the moves file, and the colours of the painter itself. The painter writes words in place of a character that no line can
show (ADR-26.2.24.14), so any other text that holds one is a defect of the package."""


def whole_lines() -> list[str]:
    """Every `next:` text of the package that is a line by itself, each value it formats one plain word."""
    module, found = judge(), set()
    for template in module.next_templates():
        text = template.text.split("\n", 1)[0].replace("{}", "x1")
        if by_itself(text) and module.line_defects(text) == []:
            found.add(text)
    assert NEVER_PRINTED <= found, "one that the collector no longer finds"
    return sorted(found - NEVER_PRINTED)


def test_below_the_top_every_line_of_the_package_opens_each_command_with_the_top(paint):
    # refs: AC-39, ADR-26.2.24.2, ADR-26.2.24.7
    repo, painted = paint
    lines = whole_lines()
    assert len(lines) > 300 and sum(bool(commands(line)) for line in lines) > 150, "the premise: the texts are read"
    opening = f"cd {repo.as_posix()} && "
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
    assert painted([line]) == [expected.replace("@", f"cd {repo.as_posix()} && ")]
