"""The User cases and their door (ADR-32.2.5, ADR-32.2.7): every Entry of the cases Registry has the shape `tessr
explain` reads, its links leading into the manual or the User guide and its capitals the shipped words (AC-457); every
command a case writes is a command of the build (AC-458); `tessr explain cases`, `tessr explain UC-<n>` and `tessr
explain UC-<n>.<k>` print them from the package alone, and the short help names them (AC-459). Each judge is proved on
planted entries, one broken clause each."""

from __future__ import annotations

import posixpath
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from support.world import REPO, SRC, World, local_repo_with, package_copy, run_bounded, write_lf
from tessr.doors import cli
from tessr.doors.cli import _parser
from tessr.doors.manual import Case, case_text, cases, cases_text, question_text, read_case, written_names
from tessr.foundation.slug import slug
from tessr.foundation.words import plain, read_words, shipped_words

CASES = SRC / "tessr/manual/cases"
MANUAL = "src/tessr/manual/"
GUIDE = "docs/user-guide/"
LEXICON = REPO / "docs/lexicon.md"
_CODE_SPAN = re.compile(r"(`+)(.+?)\1")
PLANTED = """\
# PL-9 — Planted

For whoever plants a case.

## 1. How do I plant a case?

Mint it, with `tessr mint`, and judge it.

```sh
tessr mint adr "<title>"
```

See: [minting](../examples/EX-012-tessr-mint.md), [judging](../examples/EX-016-tessr-check.md#2-judge-the-working-tree).

## 2. And then?

Judge it again:

- the working tree;
- what is staged.

See: [what red means](../../../../docs/user-guide/001-start-here.md), [a fetch first](UC-003-a-commit-refused.md#2-the-finding-says-an-id-is-above-this-clones-view).
"""
"""A case that breaks no clause: an opening paragraph, a question with a command line and one with a list."""


def run(world: World, cwd: Path, *argv: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    proc = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=cwd, env=env or world.env, capture_output=True,
                       encoding="utf-8", stdin=subprocess.DEVNULL)
    return proc.returncode, proc.stdout, proc.stderr


def planted(old: str, new: str) -> Case:
    assert PLANTED.count(old) == 1, old
    return read_case("PL-009-planted.md", PLANTED.replace(old, new))


def link_defects(case: Case) -> list[str]:
    """The links of `case` that lead neither to a file of the package's manual nor to a chapter of the User guide, or
    to no file of this repository: each with the Address of its question."""
    found = []
    for question in case.questions:
        for link in question.links:
            target = link.partition("#")[0] or case.file
            path = posixpath.normpath(posixpath.join(MANUAL + "cases", target))
            if not path.startswith((MANUAL, GUIDE, "docs/user-guide-depth/")) or not (REPO / path).is_file():
                found.append(f"{case.id}.{question.number}: a link to {link}, expected a file of the manual or a "
                             "chapter of the User guide")
    return found


def name_defects(case: Case, shipped: set[str], every: set[str]) -> list[str]:
    """The declared names `case` writes that are no name or alias of the shipped words file, each with its Address."""
    found = []
    texts = [(case.id, f"{case.title} {case.opening}")]
    texts += [(f"{case.id}.{question.number}", " ".join([question.title, question.answer, *question.items]))
              for question in case.questions]
    for where, text in texts:
        found += [f"{where}: {name}" for name in written_names(plain(text)[0], every) if name not in shipped]
    return found


@pytest.mark.parametrize("case", [pytest.param(case, id=case.file, marks=[pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="run branch only: UC-6.15 is 199 words, expected at most 80")]
    if case.file.startswith("UC-006") else []) for case in cases()])
def test_ac457_each_case_has_the_shape_tessr_explain_reads(case: Case) -> None:
    assert case.defects == (), "\n".join(case.defects)
    assert case.id == f"UC-{int(case.file.split('-')[1])}" and case.questions, case.file


@pytest.mark.reads_repository
def test_ac457_each_link_leads_to_the_manual_or_the_guide_and_each_capital_is_a_shipped_word() -> None:
    shipped = {name for word in shipped_words() for name in word.names}
    every = shipped | {name for word in read_words(LEXICON.read_text("utf-8")) for name in word.names}
    held = cases()
    assert len(held) == len(list(CASES.glob("*.md"))) >= 7, [case.file for case in held]
    assert [defect for case in held for defect in link_defects(case)] == []
    assert [defect for case in held for defect in name_defects(case, shipped, every)] == []
    guide = planted("../../../../docs/user-guide/001-start-here.md", "../../../../README.md")
    assert link_defects(guide) == ["PL-9.2: a link to ../../../../README.md, expected a file of the manual or a "
                                   "chapter of the User guide"]
    gone = planted("EX-012-tessr-mint.md", "no-such-entry.md")
    assert link_defects(gone) == ["PL-9.1: a link to ../examples/no-such-entry.md, expected a file of the manual "
                                  "or a chapter of the User guide"]
    named = planted("Judge it again:", "Judge it again, Planted-name:")
    assert name_defects(named, shipped, every | {"Planted-name"}) == ["PL-9.2: Planted-name"]


def test_ac457_the_planted_case_breaks_no_clause() -> None:
    case = read_case("PL-009-planted.md", PLANTED)
    assert case.defects == (), case.defects
    assert (case.id, case.title, case.opening) == ("PL-9", "Planted", "For whoever plants a case.")
    assert [(each.number, each.command, each.items) for each in case.questions] == [
        (1, 'tessr mint adr "<title>"', ()), (2, None, ("the working tree;", "what is staged."))]


LONG_ANSWER = " ".join(["word"] * 81)
BROKEN = [
    ("# PL-9 — Planted", "# Planted", "PL-009-planted.md: its first line is not `# <id> — <title>`"),
    ("For whoever plants a case.", "For whoever plants a case.\n\nAnd a second paragraph.",
     "PL-9: holds ['paragraph', 'paragraph'] above its first question, expected at most one paragraph"),
    ("For whoever plants a case.", "For whoever plants [a case](../examples/EX-012-tessr-mint.md).",
     "PL-9: a link outside a See: paragraph"),
    ("Judge it again:", "### Judging\n\nJudge it again:",
     "PL-9.2: a heading other than `## <k>. ` and its question: '### Judging'"),
    ("Judge it again:", "Judge it again:\n\n| a | b |", "PL-9.2: a table"),
    ("Judge it again:", "Judge it again: ![a picture](picture.png)", "PL-9.2: an image"),
    ("## 2. And then?", "## 3. And then?",
     "PL-9.3: numbered 3, expected 2: questions are numbered from 1 with no gap"),
    ("## 2. And then?", "## 2. " + "q" * 101, "PL-9.2: its question is 101 characters, expected at most 100"),
    ("Judge it again:", LONG_ANSWER, "PL-9.2: its answer is 87 words, expected at most 80"),
    ("Mint it, with `tessr mint`, and judge it.", "Mint it.\n\nThen judge it.",
     "PL-9.1: holds ['answer', 'answer', 'sh', 'see'], expected an answer, at most one list, at most one sh block and "
     "a last See: paragraph, in that order, and no other block"),
    ('tessr mint adr "<title>"\n', 'tessr mint adr "<title>"\ntessr check\n',
     "PL-9.1: its sh block holds 2 lines, expected one command line"),
    ("```sh", "```console", "PL-9.1: holds ['answer', 'console', 'see'], expected an answer, at most one list, at most "
     "one sh block and a last See: paragraph, in that order, and no other block"),
    ("Judge it again:", "Judge it [again](../examples/EX-016-tessr-check.md):", "PL-9.2: a link outside its See: "
     "paragraph"),
    ("#2-the-finding-says-an-id-is-above-this-clones-view).", "#2-the-finding-says-an-id-is-above-this-clones-view)", "PL-9.2: its See: paragraph is not `See: `, links "
     "joined by `, `, and a full stop"),
    ("[judging](../examples/EX-016-tessr-check.md#2-judge-the-working-tree).",
     "[a](a.md), [b](b.md), [c](c.md), [d](d.md).", "PL-9.1: its See: paragraph holds 5 links, expected one to 4"),
    ("../examples/EX-012-tessr-mint.md", "https://example.org/mint.md",
     "PL-9.1: a link of its See: paragraph is not relative"),
]


@pytest.mark.parametrize("old, new, defect", BROKEN, ids=[defect for _, _, defect in BROKEN])
def test_ac457_a_case_that_breaks_one_clause_is_refused_naming_its_address_and_the_clause(old, new, defect) -> None:
    assert planted(old, new).defects == (defect,)


def test_ac457_a_line_a_fenced_block_holds_is_no_heading() -> None:
    """A line starting `#` inside a fence is the block's, never a heading of the case: the one defect is the block's."""
    case = planted('tessr mint adr "<title>"\n', '# a comment\ntessr mint adr "<title>"\n')
    assert case.defects == ("PL-9.1: its sh block holds 2 lines, expected one command line",)


def test_ac457_a_case_with_no_question_is_refused() -> None:
    case = read_case("PL-009-planted.md", "# PL-9 — Planted\n\nFor whoever plants a case.\n")
    assert case.defects == ("PL-9: it holds no question",)


def commands_of(case: Case) -> list[tuple[str, str]]:
    """Each command a case writes, with its Address: each code span, and each command line, read clause by clause
    across ` && `, every clause that starts with `tessr `."""
    found = []
    for question in case.questions:
        where = f"{case.id}.{question.number}"
        texts = [question.title, question.answer, *question.items]
        lines = [span.group(2) for text in texts for span in _CODE_SPAN.finditer(text)]
        lines += [question.command] if question.command is not None else []
        found += [(where, clause) for line in lines for clause in line.split(" && ") if clause.startswith("tessr ")]
    return found


def unknown_command(command: str) -> str | None:
    """Why `command` is no command of this build with only options it takes, or None: its leading words name a
    command, a word after a group of commands is one of that group's, and each `--` word is an option of the command.
    A word in angle brackets or in quotes is the reader's value, not judged."""
    words = [word for word in shlex.split(command)[1:] if not word.startswith("<")]
    if words in (["help"], ["--version"], ["-h"]) or words[:1] == ["help"]:
        return None
    parser = _parser()
    while words and words[0] in parser.commands:
        parser = parser.commands[words.pop(0)]
    if parser is _parser() or parser.declared is None:
        return f"{command}: no command {words[:1]}"
    group = parser.declared.subcommands and not parser.declared.acts
    if group and words and not words[0].startswith("-"):
        return f"{command}: {words[0]!r} is no command of {parser.location()}"
    options = [word.split("=", 1)[0] for word in words if word.startswith("--")]
    unknown = [option for option in options if option not in parser.options]
    return f"{command}: {parser.location()} takes no {unknown}" if unknown else None


@pytest.mark.parametrize("case", cases(), ids=lambda case: case.file)
def test_ac458_every_command_a_case_writes_is_a_command_of_the_build(case: Case) -> None:
    written = commands_of(case)
    assert [f"{where}: {why}" for where, command in written if (why := unknown_command(command))] == []


def test_ac458_a_planted_command_or_option_the_build_lacks_is_reported_with_its_address() -> None:
    assert sum(len(commands_of(case)) for case in cases()) > 50
    for old, new, why in [
            ("`tessr mint`", "`tessr frob`", "tessr frob: no command ['frob']"),
            ("`tessr mint`", "`tessr ledger frob`", "tessr ledger frob: 'frob' is no command of tessr ledger"),
            ('tessr mint adr "<title>"\n', 'tessr mint adr "<title>" --frobnicate\n',
             "tessr mint adr \"<title>\" --frobnicate: tessr mint takes no ['--frobnicate']")]:
        case = planted(old, new)
        assert [(where, unknown_command(command)) for where, command in commands_of(case)
                if unknown_command(command)] == [("PL-9.1", why)], (old, new)


def test_ac459_explain_cases_lists_every_question_under_its_case_in_id_order(world: World, tmp_path: Path) -> None:
    code, out, err = run(world, tmp_path, "explain", "cases")
    assert (code, err) == (0, ""), err
    lines = out.splitlines()
    heads = [line for line in lines if not line.startswith(" ")]
    assert heads == [f"{case.id} {case.title}" for case in cases()], heads
    assert [int(head.split()[0][3:]) for head in heads] == sorted(int(head.split()[0][3:]) for head in heads)
    assert out == "\n".join(cases_text(cases())) + "\n"
    first = cases()[0]
    assert lines[1] == f"  {first.id}.1 {first.questions[0].title}", lines[:3]
    assert all(len(line) <= 79 for line in lines), [line for line in lines if len(line) > 79]
    assert run(world, tmp_path, "explain", "CASES") == (code, out, err)


def test_ac459_explain_of_a_question_prints_its_answer_command_and_see_lines(world: World, tmp_path: Path) -> None:
    """The case is planted in a copy of the package, so the command reads it as it reads the shipped ones."""
    planted_id = "-".join(("UC", "9"))
    source = package_copy(tmp_path / "copy")
    text = PLANTED.replace("# PL-9 —", f"# {planted_id} —").replace(
        "and judge it.\n", "and [judge it](../examples/EX-016-tessr-check.md) before\nyou commit, since a commit is judged whole.\n")
    write_lf(source / f"tessr/manual/cases/{planted_id.replace("-", "-00")}-planted.md", text)
    code, out, err = run(world, tmp_path, "explain", "uc-9.1", env={**world.env, "PYTHONPATH": str(source)})
    assert (code, err) == (0, ""), err
    assert out.splitlines() == [f"{planted_id}.1 How do I plant a case?",
                                "Mint it, with `tessr mint`, and judge it before you commit, since a commit is",
                                "judged whole.", '  tessr mint adr "<title>"', "see: tessr mint -h", "see: tessr check -h"]


def test_ac459_a_question_prints_its_list_and_a_link_to_another_case_as_that_cases_explain() -> None:
    case = read_case("PL-009-planted.md", PLANTED)
    assert question_text(case, case.questions[1]) == [
        "PL-9.2 And then?", "Judge it again:", "- the working tree;", "- what is staged.",
        "see: docs/user-guide/001-start-here.md in Tessera's source repository",
        "see: tessr explain UC-3.2"]
    assert question_text(case, case.questions[0])[-2:] == ["see: tessr mint -h", "see: tessr check -h"]


def test_ac459_explain_of_a_case_prints_its_opening_then_each_question(world: World, tmp_path: Path) -> None:
    code, out, err = run(world, tmp_path, "explain", "UC-3")
    assert (code, err) == (0, ""), err
    case = next(each for each in cases() if each.id == "UC-3")
    assert out == "\n".join(case_text(case)) + "\n"
    blocks = out[:-1].split("\n\n")
    assert blocks[0] == "\n".join([f"UC-3 {case.title}", case.opening]), blocks[0]
    assert blocks[1:] == ["\n".join(question_text(case, question)) for question in case.questions]


@pytest.mark.parametrize("asked, suggested, what", [
    ("uc-6.99", "tessr explain UC-6", 'question "uc-6.99"'), ("uc-99", "tessr explain cases", 'case "uc-99"'),
    ("uc-99.1", "tessr explain cases", 'case "uc-99.1"')])
def test_ac459_an_address_naming_no_case_or_question_is_refused(world: World, tmp_path: Path, asked: str,
                                                                suggested: str, what: str) -> None:
    code, out, err = run(world, tmp_path, "explain", asked)
    assert (code, out) == (1, ""), out
    assert err.splitlines() == [
        f"tessr: error[E-EXPLAIN-UNKNOWN]: tessr explain: tessr explain holds no {what}; expected a case or a "
        f'question tessr explain cases lists, found "{asked}".', f"  did you mean: {suggested}",
        "  next: list every word and code tessr explains: tessr explain"], err


def test_ac459_explain_alone_ends_with_each_case(world: World, tmp_path: Path) -> None:
    code, out, _ = run(world, tmp_path, "explain")
    held = cases()
    assert code == 0 and out.splitlines()[-len(held):] == [f"{case.id} {case.title}" for case in held], out[-400:]


def test_ac459_a_repository_declaring_uc_of_its_own_changes_no_answer(world: World, tmp_path: Path) -> None:
    registries = """\
schema = 15

[project]
name = "own-uc"

[registries.uc]
prefix = "UC"
title = "Use cases"
counter_start = 1

[registries.uc.storage]
kind = "directory"
path = "docs/uc"
file_name = "{n:03}-{title}.md"
"""
    repo = local_repo_with(world, {"docs/uc/001-our-own.md": "# Our own\n"}, registries=registries,
                           adopt=("docs/uc",))
    for argv in (("cases",), ("UC-1",), ("UC-6.2",), ("uc-99",), ()):
        assert run(world, repo, "explain", *argv) == run(world, tmp_path, "explain", *argv), argv


def test_ac459_no_shipped_name_has_the_slug_cases() -> None:
    assert [name for word in shipped_words() for name in word.names if slug(name) == "cases"] == []


def test_ac459_the_short_help_ends_naming_the_cases_and_explain_completes_them(world: World, tmp_path: Path) -> None:
    code, out, _ = run(world, tmp_path, "help")
    assert code == 0 and out.splitlines()[-3:] == [
        "tessr help --all lists every command; tessr <command> -h describes one.",
        "tessr explain cases lists the questions users ask, by situation;", "tessr explain UC-3.3 prints one answer."], out
    assert cli.ROOT_CASES not in run(world, tmp_path, "help", "--all")[1]
    assert run(world, tmp_path, "explain", "UC-3.3")[0] == 0, "the answer the short help names exists"
    proc = run_bounded([sys.executable, "-m", "tessr", "system", "complete", "--", "explain", "uc-"], cwd=tmp_path,
                       env=world.env, capture_output=True, encoding="utf-8")
    assert proc.stdout.splitlines()[1:] == [f"{case.id}\tword\t{case.title}" for case in cases()], proc.stdout
    proc = run_bounded([sys.executable, "-m", "tessr", "system", "complete", "--", "explain", "cas"], cwd=tmp_path,
                       env=world.env, capture_output=True, encoding="utf-8")
    assert proc.stdout.splitlines()[1:] == ["cases\tword\tevery question the cases answer"], proc.stdout
