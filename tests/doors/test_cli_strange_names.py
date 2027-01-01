"""A file is judged under whatever name git gives it, and its name is one word of a command that Tessera prints, or no
word of it (ADR-6.2, ADR-26.2.24.14). Each name here is a byte string, as git holds it."""

from __future__ import annotations

import json
import os
import random
import re
import sys
import tomllib

import pytest

from support.rewritten import CITING, DEC_1, NOTES, ROWS, UNHOOKED, listing
from support.strangers import RENAME, SHELLS, Bench, escaped, findings, shown, unprinted, words_in

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="only Linux keeps a file's name as the bytes given")
BYTES = [bytes([code]) for code in range(1, 256) if code != ord("/")]
NAMES = [name for byte in BYTES for name in (byte + b"pq.md", b"r" + byte + b"s.md", b"tu" + byte + b".md")]
"""Each byte as the first of a name, between two letters of it, and just before its `.md`."""
RIGHT = "Alpha is DEC-1.2.\n"
STALE = re.compile(r"tessr: error\[E-CITE-STALE\]: (.*):(\d+:\d+): DEC-1\.\d cites ")


def held(name: bytes) -> str:
    """`name` as `--json` holds it once parsed."""
    return name.decode("utf-8", "surrogateescape")


def judged(bench: Bench, *argv: str) -> dict[str, list[tuple[str, str, str, str]]]:
    """The findings of `check <argv> --json` by file: place, code, expected and found."""
    answer = json.loads(bench.tessr("check", *argv, "--json"))
    assert "errors" in answer, answer
    out: dict[str, list[tuple[str, str, str, str]]] = {}
    for error in answer["errors"]:
        path, _, place = error["location"].partition(".md:")
        out.setdefault(path.removesuffix(".md") + ".md", []).append((place, error["code"], error["expected"], error["found"]))
    return out


def assert_as_the_plain_one(found: dict[str, list], count: int = 1) -> None:
    """Every name has the findings that `notes.md` has beside it."""
    plain = found.get(NOTES)
    assert plain is not None and len(plain) == count and {code for _, code, *_ in plain} == {"E-CITE-STALE"}, found
    others = {name: found.get(held(name)) for name in NAMES if found.get(held(name)) != plain}
    assert not others, f"{len(others)} of {len(NAMES)} files are judged otherwise: {list(others.items())[:5]!r}"


def everywhere(text: str) -> dict[str | bytes, str]:
    return {NOTES: text, **{name: text for name in NAMES}}


def with_a_merge(bench: Bench) -> str:
    """`topic` writes a row in each file, then a second, and merges a branch: O. `main` inserts the item."""
    bench.forked(notes=everywhere("- DEC-1.1\n"))
    bench.git("switch", "-q", "-C", "side")
    bench.commit({"side.md": "Not cited.\n"})
    bench.git("switch", "-q", "topic")
    bench.commit(everywhere(ROWS))
    bench.git(*UNHOOKED, "merge", "-q", "--no-ff", "--no-edit", "side")
    return bench.here.at()


def brought_back(bench: Bench) -> str:
    return bench.brought_back(everywhere(CITING), everywhere(RIGHT))


# -- judged as any other -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("history", ["one-commit", "a-merge"])
def test_a_squash_judges_a_citation_in_a_file_of_any_name(world, history):
    # refs: AC-647, AC-642, ADR-6.2
    bench = Bench(world)
    if history == "a-merge":
        with_a_merge(bench)
    else:
        bench.forked(notes=everywhere(CITING))
    bench.git("switch", "-q", "main")
    bench.git(*UNHOOKED, "merge", "-q", "--squash", "topic")
    assert_as_the_plain_one(judged(bench, "--tree", "staged"), 2 if history == "a-merge" else 1)


@pytest.mark.parametrize("history", ["one-commit", "a-merge", "brought-back"])
def test_after_a_rebase_a_check_told_the_old_work_judges_a_file_of_any_name(world, history):
    # refs: AC-647, AC-640, ADR-6.2
    bench = Bench(world)
    old = {"one-commit": lambda bench: bench.forked(notes=everywhere(CITING)), "a-merge": with_a_merge,
           "brought-back": brought_back}[history](bench)
    bench.git(*UNHOOKED, "rebase", "-q", "--force-rebase", "main")
    assert_as_the_plain_one(judged(bench, "--was", old), 2 if history == "a-merge" else 1)


@pytest.mark.parametrize("history", ["one-commit", "brought-back"])
def test_the_hook_of_a_rebase_tells_a_file_of_any_name(world, history):
    # refs: AC-647, AC-641, ADR-6.2
    """The names are read back from the lines printed, each written as its escape."""
    bench = Bench(world)
    if history == "brought-back":
        brought_back(bench)
    else:
        bench.forked(notes=everywhere(CITING))
    output = bench.git("rebase", "-q", "--force-rebase", "main")
    told = {match[1] for line in shown(output) if (match := STALE.match(line))}
    assert told == {NOTES, *(escaped(held(name)) for name in NAMES)}, \
        sorted({NOTES, *(escaped(held(name)) for name in NAMES)} ^ told)[:9]
    assert not unprinted(output)


@pytest.mark.parametrize("name", [b"\npq.md", b"r\x01s.md", b"tu\xff.md", b"-pq.md"], ids=["first", "inside", "last", "dash"])
def test_a_commit_goes_through_the_hook_with_a_file_of_any_name(world, name):
    # refs: AC-647, AC-642, ADR-6.2
    """A squash that moves nothing, of a branch that holds a merge; then a commit after a `git reset`, told and made."""
    bench = Bench(world)
    bench.forked(notes={name: "- DEC-2.reach\n"})
    bench.git("switch", "-q", "-C", "side")
    bench.commit({"side.md": "Not cited.\n"})
    bench.git("switch", "-q", "topic")
    bench.commit({name: "- DEC-2.reach\n- DEC-2\n"})
    bench.git(*UNHOOKED, "merge", "-q", "--no-ff", "--no-edit", "side")
    bench.git("switch", "-q", "main")
    bench.git(*UNHOOKED, "merge", "-q", "--squash", "topic")
    before = bench.here.at()
    assert shown(bench.git("commit", "--no-edit")) == [] and bench.here.at("HEAD~") == before
    bench.git("switch", "-q", "-c", "again")
    old = bench.commit({name: CITING})
    bench.git("reset", "-q", "--soft", "HEAD~")
    bench.write(DEC_1, listing("Newer.", "New.", "Alpha.", "Beta."))
    bench.git("add", "-A")
    lines = shown(bench.git("commit", "-m", "again"))
    assert lines[0].startswith(f'tessr: notice[rewrite]: {escaped(held(name))}:1:10: DEC-1.1 cited "New." in {old[:12]}, '), lines


# -- in what is printed ----------------------------------------------------------------------------------------------------------------

PRINTED = {"a\x1b[2J": "a\\x1b[2J", "a\nb": "a\\nb", "a\u2028b": "a\\u2028b", "a\u202eb": "a\\u202eb", "a\u00a0b": "a\u00a0b",
           "a\U0001f600b": "a\U0001f600b"}


def test_no_output_holds_a_character_of_a_name_that_is_not_printable_and_json_holds_the_name(world):
    # refs: AC-647, ADR-26.2.24.14
    bench = Bench(world)
    names = {**{f"{name}.md".encode("utf-8"): f"{written}.md" for name, written in PRINTED.items()}, b"a\x9bb.md": "a\\udc9bb.md"}
    bench.forked(notes={name: CITING for name in names})
    bench.git("switch", "-q", "main")
    for output in (bench.git("merge", "-q", "--squash", "topic"), bench.git("commit", "--no-edit", code=1),
                   bench.tessr("check", "--tree", "staged", code=1)):
        assert not unprinted(output), output
        assert {match[1] for line in shown(output) if (match := STALE.match(line))} == set(names.values())
    assert set(judged(bench, "--tree", "staged")) == {held(name) for name in names}


def rows_alike(bench: Bench, name: bytes) -> tuple[str, str, bytes]:
    """The squash of two rows in `name` with a third added: O, the notice of the lines alike, and its `next:`."""
    old = bench.squashed(notes={name: ROWS})
    bench.write(name, ROWS + "- DEC-1.1\n")
    bench.git("add", "-A")
    lines = shown(bench.tessr("check", "--tree", "staged", code=0))
    assert lines[0].startswith("tessr: notice[rewrite]: ") and "3 lines alike" in lines[0], lines
    return old, lines[0], os.fsencode(lines[1].removeprefix("  next: "))


@pytest.mark.parametrize("name, written", [(b"a\x1bb.md", "a\\x1bb.md"), (b"\nb.md", "\\nb.md"), (b"a\xffb.md", "a\\udcffb.md")],
                         ids=["escape", "line-feed", "no-utf-8"])
def test_a_name_that_no_command_holds_is_to_be_changed_first(world, name, written):
    # refs: AC-647, ADR-26.2.24.14
    _, notice, step = rows_alike(Bench(world), name)
    assert notice.startswith(f"tessr: notice[rewrite]: {written}: ") and step == RENAME.encode("ascii")


SIBLING = b"axc.md"
"""A file that a pattern among the names below matches, and that differs too."""


@pytest.mark.parametrize("name", [b"plain.md", b"two words.md", b"-O.md", b"--output=x.md", b":(top)b.md", b":!b.md", b"a*c.md",
                                  b"a?c.md", b"a[x]c.md", b"a\"b'c.md", b"a$(b)`c`.md", b"a;b&&c.md", b"#a.md", b"~a.md",
                                  b"a\\c.md", "a\u00a0b.md".encode("utf-8")],
                         ids=["plain", "space", "dash", "option", "magic", "exclusion", "star", "question", "class", "quotes",
                              "expansions", "operators", "hash", "tilde", "backslash", "no-break-space"])
def test_the_command_that_compares_the_lines_alike_compares_that_file_alone(world, tmp_path, name):
    # refs: AC-647, AC-640, ADR-26.2.24.14
    """Pasted at each shell of the machine, beside a file of the same folder that changed as well."""
    bench = Bench(world)
    bench.base = bench.commit({SIBLING: "One.\n"})
    old, _, step = rows_alike(bench, name)
    bench.write(SIBLING, "Two.\n")
    command = step.partition(b": ")[2]
    assert command.startswith(b"git diff " + old[:12].encode("ascii") + b" -- "), step
    if name == b"plain.md":
        assert command.endswith(b" -- plain.md " + DEC_1.encode("ascii")), "a name that needs no quote stands as before"
    wanted = bench.git("--literal-pathspecs", "diff", old[:12], "--", name, DEC_1)
    assert wanted.count(b"diff --git ") == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    for shell in SHELLS:
        done = bench.pasted(shell, command)
        assert (done.returncode, done.stdout, done.stderr) == (0, wanted, b""), (shell, step, done)
        assert len(words_in(shell, os.fsdecode(command), empty)) == 1, (shell, step)


# -- any name ---------------------------------------------------------------------------------------------------------------------------

PIECES = ['"', "'", "\\", "`", "$(", ")", "$HOME", ";", "&&", "||", "|", ">", "<", ": ", " ", "#", "~", "*", "?", "[a]", "!", "!!", "%s",
          "=", "--", "-", "touch owned", "tessr fix", "\x1b[2J", "\u009b", "\u2028", "\u00a0", "\u201d", "\uff1b", "é", "{a,b}"]
MARK = "Zqx"
"""What every random name holds, so that no word of it goes unseen."""


NUMBERED = 'to take each number from its name: candidates = "numbered" in [registries.dec.storage]; if it is no record: add exclude = ['
OF_ANOTHER = "; if it is a record of another number: "
"""What stands before the exclusion and between it and the command, for a name that holds a number which the template does
not read."""


ASKED, EXCLUDED = "if it is a record of dec: ", "; if it is not: add exclude = ["
"""What stands before the command and after it for a name that holds no number (ADR-26.2.24.7)."""


def test_a_random_name_is_one_word_of_the_command_that_takes_it_or_no_word_of_it(world, tmp_path):
    # refs: AC-647, ADR-26.2.24.14
    """Each is a document of the Registry's folder that is no Entry. `check` tells to adopt it, or that its name is one that
    another system refuses."""
    draw = random.Random("names of a stranger")
    names = {f"docs/dec/{MARK}{number}{''.join(draw.choices(PIECES, k=draw.randint(1, 5)))}{MARK}.md" for number in range(150)}
    bench = Bench(world)
    for name in names:
        bench.write(name, "Some text.\n")
    bench.git("add", "-A")
    output = bench.tessr("check", "--tree", "staged", code=1)
    assert not unprinted(output), unprinted(output)
    refused, adopted = ({line.partition("]: ")[2].partition(f"{MARK}.md: ")[0] + f"{MARK}.md": step.removeprefix("  next: ")
                         for line, step in findings(shown(output), code)} for code in ("E-FORM-PORTABLE", "E-ENTRY-UNREGISTERED"))
    unsaid = {escaped(name) for name in names} - {*refused, *adopted}
    assert not unsaid, f"{len(unsaid)} files of the folder get no finding: {sorted(unsaid)[:5]}"
    assert not any(MARK in step for step in refused.values()), refused
    taken = {name: step for name in names if (step := adopted.get(escaped(name))) is not None}
    wrong = {name: step for name, step in taken.items() if (step == RENAME) is not (escaped(name) != name)}
    commands = {name: step for name, step in taken.items() if escaped(name) == name}
    assert not wrong and len(commands) > 30 and len(taken) > len(commands), list(wrong.items())[:4]
    empty = tmp_path / "empty"
    empty.mkdir()
    for shell in SHELLS:
        for name, step in commands.items():
            if step.startswith(NUMBERED):
                other, _, route = step.removeprefix(NUMBERED).rpartition(OF_ANOTHER)
            else:
                route, _, other = step.removeprefix(ASKED).partition(EXCLUDED)
            assert words_in(shell, route, empty) == [["tessr", "adopt", name, "--plan"]], (shell, step)
            listed, _, rest = other.partition("] under ")
            [item] = tomllib.loads(f"exclude = [{listed}]")["exclude"]
            assert re.sub(r"\\(.)", r"\1", item) == name.removeprefix("docs/dec/"), (name, step)
            assert rest == "[registries.dec.storage] in .tessera/registries.toml, in the same commit", step


def test_a_document_whose_name_holds_a_line_feed_is_refused_as_any_other_that_no_system_shares(world):
    # refs: AC-647, ADR-6.2
    bench = Bench(world)
    names = [b"docs/dec/a\x01b.md", b"docs/dec/a\nb.md", b"docs/dec/\nb.md"]
    for name in names:
        bench.write(name, "Some text.\n")
    bench.git("add", "-A")
    found = judged(bench, "--tree", "staged")
    assert {name: [code for _, code, *_ in found.get(held(name), ())] for name in names} == \
        dict.fromkeys(names, ["E-FORM-PORTABLE"]), found
