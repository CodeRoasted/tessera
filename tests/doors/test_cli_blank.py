"""A blank gives nothing: an operand left as a printed line wrote it, `<title>`, is refused by every command that writes.

Three parts. `cli.is_blank`, the judge of one operand, is asked of every text up to a size. Every operand and valued
option of every command is taken from the parser itself, so a new command is refused so until the contract's list of
what only reads names it. One scene runs the whole command, where git, the disk and the engine are assumed.

The command lines of the second part run in this process, in a folder that is no repository: a refusal of the blank
there read nothing first, and a command that is not refused so ends at the missing repository."""

from __future__ import annotations

import argparse
import io
import itertools
import sys

import pytest

from support.names import names_fixture
from support.status import ok
from support.world import unhooked, write_lf
from tessr.doors import cli
from tessr.doors.client import Client

READS = {"check", "brief", "find", "status", "explain", "resolve", "setup validate", "kb verify", "kb text", "system"}
"""The commands that only read, by the contract; `system` with every command below it."""
BLANK = "<x>"
PAIR = "DEC-1.2=DEC-1.3"
SIZE = 7


def refusal(location: str, blank: str = BLANK) -> str:
    return (f'tessr: error[E-CLI-USAGE]: {location}: "{blank}" is a blank to fill in; expected your own words or value '
            f'in its place, found "{blank}".\n  next: write what "{blank}" stands for, then run it again\n')


def test_every_text_up_to_seven_characters_is_judged_a_blank_or_not():
    # refs: AC-draft-48361a-1
    """Every text over `<`, `>`, a space, a letter and a line break. The blanks are built, never judged again: one `<`,
    one character or more that is neither, one `>`, and white space around, of any kind."""
    def spaces(most: int) -> list[str]:
        return ["".join(kinds) for length in range(most + 1) for kinds in itertools.product(" \n", repeat=length)]

    blanks = {before + "<" + "".join(body) + ">" + after
              for length in range(1, SIZE - 1) for body in itertools.product(" a\n", repeat=length)
              for before in spaces(SIZE - 2 - length) for after in spaces(SIZE - 2 - length - len(before))}
    texts = ["".join(text) for length in range(SIZE + 1) for text in itertools.product("<> a\n", repeat=length)]
    wrong = [text for text in texts if cli.is_blank(text) is not (text in blanks)]
    assert wrong == [], f"{len(wrong)} of {len(texts)} texts misjudged: {wrong[:10]}"
    assert [kind for kind in "\t\r\v\f\u00a0\u2003" if not cli.is_blank(f"{kind}<a>{kind}")] == []


def filler(action: argparse.Action) -> list[str]:
    """What the operand `action` admits, as many words as it needs; an optional one none."""
    if action.nargs in ("?", "*"):
        return []
    return [action.choices[0] if action.choices else PAIR if action.completion == "pair" else "x"]


def lines() -> dict[str, list[tuple[str, ...]]]:
    """For each command, by its words, its command lines that hold one blank, after the command's own words: each
    operand, plain and after `--`, and each option that takes a value, apart from it and joined to it."""
    found: dict[str, list[tuple[str, ...]]] = {}
    pending = [cli._parser()]
    while pending:
        parser = pending.pop()
        pending += parser.commands.values()
        if parser.root is None or parser.commands and not parser.declared.acts:
            continue
        operands = cli._operands_of(parser)
        given = [word for operand in operands for word in filler(operand)]
        written = found[" ".join(parser.path)] = []
        for at, operand in enumerate(operands):
            before = [word for each in operands[:at] for word in filler(each) or ["x"]]
            after = [word for each in operands[at + 1:] for word in filler(each)]
            written += [(*before, BLANK, *after), ("--", *before, BLANK, *after)]
        for action in parser._actions:
            if action.option_strings and action.nargs != 0:
                option = cli._named(action)
                written += [(option, BLANK, *given), (f"{option}={BLANK}", *given)]
    found["fix"] += [(BLANK,), ("--plan", "docs/a.md", BLANK)]  # its paths, which the parser does not declare
    return found


LINES = lines()
READING = {command for command in LINES if command in READS or command.split()[0] == "system"}


@pytest.fixture
def said(tmp_path, monkeypatch):
    """What one command line answers in a folder that is no repository: its exit code, its two streams, each its own,
    since a hook's door replaces them."""
    monkeypatch.chdir(tmp_path)

    def run(*argv: str) -> tuple[int, str, str]:
        streams = {name: io.TextIOWrapper(io.BytesIO(), encoding="utf-8") for name in ("stdin", "stdout", "stderr")}
        with monkeypatch.context() as patched:
            for name, stream in streams.items():
                patched.setattr(sys, name, stream)
            code = cli.main(list(argv))
        for stream in streams.values():
            stream.flush()
        return code, *(streams[name].buffer.getvalue().decode("utf-8") for name in ("stdout", "stderr"))
    return run


def test_every_command_that_writes_refuses_a_blank_in_each_place_a_value_goes(said):
    # refs: AC-draft-48361a-1, AC-268
    """The same line with an option the command does not have is refused for that option, and a missing operand is
    named: those defects come first. With a second blank before it or after it, the first on the line is named."""
    written = [(command, line) for command in sorted(LINES.keys() - READING) for line in LINES[command]]
    wrong, hidden, second = {}, {}, {}
    for command, line in written:
        location = f"tessr {command}"
        answer = said(*command.split(), *line)
        if answer != (1, "", refusal(location)):
            wrong[" ".join((location, *line))] = answer[2].partition("\n")[0]
        code, out, err = said(*command.split(), "--frob", *line)
        first = f"tessr: error[E-CLI-USAGE]: {location}: --frob is no option of {location}; "
        if (code, out, err.startswith(first)) != (1, "", True):
            hidden[" ".join((location, "--frob", *line))] = err.partition("\n")[0]
        other = ("--color", "<y>")
        for first, both in ((BLANK, (*line, *other)), ("<y>", (*other, *line))):
            if "--" not in line and said(*command.split(), *both) != (1, "", refusal(location, first)):
                second[" ".join((location, *both))] = first
    missing = said("mint", BLANK)[2]
    assert wrong == {}, f"{len(wrong)} of {len(written)} command lines are not refused for their blank"
    assert hidden == {}, f"{len(hidden)} of {len(written)} hide the unknown option"
    assert second == {}, f"{len(second)} command lines of two blanks do not name the first"
    assert missing.startswith("tessr: error[E-CLI-USAGE]: tessr mint: an operand is missing; "), missing


def test_a_value_of_two_words_joined_to_its_option_hides_no_blank_after_it(said):
    # refs: AC-draft-48361a-1, AC-268
    """argparse reads `--title=My specs` as an operand where it does not know the option: it was blamed in place of the
    blank, or of the wrong choice, written after it."""
    wrong, judged = {}, 0
    for command in sorted(LINES.keys() - READING):
        parser = cli._parser()
        for word in command.split():
            parser = parser.commands[word]
        free = [cli._named(action) for action in parser._actions
                if action.option_strings and action.nargs != 0 and not action.choices and action.type is None]
        for line in LINES[command] if free else ():
            typed = (*command.split(), f"{free[0]}=two words", *line)
            answer, judged = said(*typed), judged + 1
            if answer != (1, "", refusal(f"tessr {command}")):
                wrong[" ".join(typed)] = answer[2].partition("\n")[0]
    assert wrong == {}, f"{len(wrong)} of {judged} command lines are not refused for their blank"
    _, _, err = said("retire", "DEC-1", "--reason=two words", "--color", "bad")
    assert "--reason" not in err and "argument --color: invalid choice: 'bad'" in err, err


def test_a_command_that_only_reads_takes_a_blank_as_any_text(said, monkeypatch):
    # refs: AC-draft-48361a-1
    """`system mcp` with no action would serve this process's own streams: that it is reached is its answer. `system
    complete` closes them, so the scene below runs it."""
    monkeypatch.setattr("tessr.doors.mcp.main", lambda client, kb: 0)
    assert READS <= READING | {"system"}, "the list of what only reads names no command of the parser"
    answers = {(command, *line): said(*command.split(), *line) for command in sorted(READING - {"system complete"})
               for line in LINES[command]}
    assert {line: answer for line, answer in answers.items() if "is a blank to fill in" in "".join(answer[1:])} == {}


def test_a_title_pasted_as_printed_gives_no_number_and_writes_no_file(world):
    # refs: AC-draft-48361a-1
    """No engine runs in the copy: one that started would leave its log. A title that only holds a blank takes a number;
    so does a blank from a client that is no command line; and a document so titled ends by its id."""
    repo = names_fixture(world)

    def files() -> dict[str, bytes]:
        return {str(path.relative_to(repo)): path.read_bytes() for path in repo.rglob("*") if path.is_file()}

    before = files()
    for options in ((), ("--plan",)):
        refused = world.tessr(repo, "mint", "dec", "<title>", *options)
        assert (refused.code, refused.out, refused.err) == (1, "", refusal("tessr mint", "<title>")), options
    as_json = world.tessr(repo, "mint", "dec", "<title>", "--json")
    assert (as_json.code, as_json.err, as_json.error()) == (1, "", {
        "code": "E-CLI-USAGE", "location": "tessr mint", "message": '"<title>" is a blank to fill in',
        "expected": "your own words or value in its place", "found": '"<title>"',
        "next": 'write what "<title>" stands for, then run it again'}), as_json.out
    assert files() == before

    titles = ["Use <T> in types", "<b>Bold</b>", "< 5 ms", "a <- b", "<>"]
    also = [word for title in titles[1:] for word in ("--also", title)]
    minted = ok(world.tessr(repo, "mint", "dec", titles[0], *also), "mint")
    paths = [line.split("\t")[1] for line in unhooked(minted.out).splitlines() if "\t" in line]
    heads = [(repo / path).read_text("utf-8").splitlines()[0] for path in paths]
    assert heads == [f"# DEC-{number} — {title}" for number, title in enumerate(titles, start=2)]

    status, body = Client(repo).request("POST", "/v1/mint", {"registry": "dec", "title": "<title>",
                                                             "provisional": False, "plan": False})
    assert (status, body.get("number")) == (200, 7), body
    write_lf(repo / "docs/dec/pod.md", "# <podName>\n\nA pod.\n")
    ok(world.tessr(repo, "adopt", "docs/dec/pod.md"), "adopt")
    ok(world.tessr(repo, "retire", "DEC-8", "--reason", "gone", "--now"), "retire")
    assert ok(world.tessr(repo, "system", "complete", "--", "mint", "dec", "<title>"), "system complete").err == ""
