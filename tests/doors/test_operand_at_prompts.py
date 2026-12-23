"""ADR-26.2.24.14: a value in a suggested command is one word to bash, to zsh and to fish, or the command is not written.

- The operand as the contract spells it, value by value.
- The operands typed at the prompt of each shell, a list and 400 drawn by a seed the failure prints: the program
  receives the value.
- `tessr status` over a ref that anyone who may push has named: its `next:`, pasted at each prompt, runs its own command
  alone; a name that no line can carry stands in no command."""

from __future__ import annotations

import random
import re
import sys
from pathlib import Path

import pytest

from support.paste import grammar_defects
from support.prompts import SHELLS, Prompt
from support.view import ok
from tessr.foundation.errors import operand

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="a pseudo-terminal, and names Windows files cannot have")

BACKSLASH = chr(92)
SPELLED = {
    "docs/a_b-1.md:3@x+y,z": "docs/a_b-1.md:3@x+y,z",
    "": '""', "a b": '"a b"', "it's": '"it\'s"', "=ls": '"=ls"', "%self": '"%self"', "~": '"~"', "x=~": '"x=~"',
    "a#b": '"a#b"', "^a^b": '"^a^b"', "a;b": '"a;b"', "{a,b}": '"{a,b}"', "é": '"é"',
    "$HOME": "'$HOME'", "!!": "'!!'", 'a"b': "'a\"b'", "`x`": "'`x`'",
    "it's $5": "'it'" + BACKSLASH + "''s $5'",
    "a" + BACKSLASH + "b": "'a'" + BACKSLASH * 2 + "'b'",
}
"""ADR-26.2.24.14's table, by hand: bare, between double quotes, or between single quotes with each `'` and backslash
written outside them. An empty run of quotes beside one is the same word, so the last two rows compare without them."""
LISTED = [*SPELLED, "it's!", "a" + BACKSLASH, BACKSLASH + "x" + BACKSLASH + "y", "'", BACKSLASH + "'", "a\u00a0b", "*",
          "R&D's \"$x\" !1", "a  b", "x;echo${IFS}INJECTED"]
READ = "ab1 _./:@+,-=%~#^!$`" + BACKSLASH + "\"'*?[]{}()<>|&;é\u00a0"


def bare(written: str) -> str:
    return written.replace("''", "")


@pytest.mark.parametrize("value", SPELLED)
def test_an_operand_is_written_as_the_table_says(value):
    # refs: ADR-26.2.24.14
    assert bare(operand(value)) == bare(SPELLED[value]) or SPELLED[value] == '""' == operand(value)


@pytest.fixture(params=SHELLS)
def prompt(request, tmp_path):
    opened = Prompt(request.param, tmp_path / "prompt")
    yield opened
    opened.close()


def test_a_value_typed_at_a_prompt_reaches_the_program_as_it_is(prompt):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14
    seed = random.SystemRandom().randrange(2**32)
    draw = random.Random(seed)
    values = LISTED + [draw.choice(READ.replace("-", "")) + "".join(draw.choices(READ, k=draw.randrange(0, 7)))
                       for _ in range(400)]
    wrong = []
    for at in range(0, len(values), 8):
        some = values[at:at + 8]
        if prompt.typed("git " + " ".join(map(operand, some))) != [["git", *some]]:
            wrong += [f"{value!r} written {operand(value)} is read as {read}" for value in some
                      if (read := prompt.typed(f"git {operand(value)}")) != [["git", value]]]
    assert not wrong, f"seed {seed}: {len(wrong)} of {len(values)}:\n  " + "\n  ".join(wrong)


@pytest.fixture
def pushed(world):
    """A function: a clone whose remote holds an empty Ledger under each name given, pushed by a stranger, fetched."""
    from test_cli_next_operands import CONFIG as DECLARED

    def built(*names: str) -> Path:
        remote = world.bare()
        clone = world.repo("clone")
        world.git(clone, "remote", "add", "origin", str(remote))
        world.write_config(clone, DECLARED, "origin")
        (clone / "docs/doc").mkdir(parents=True, exist_ok=True)
        world.commit_all(clone, "configuration")
        world.git(clone, "push", "-q", "origin", "HEAD:refs/heads/main")
        world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
        ok(world.tessr(clone, "setup", "converge"), "converge")
        [ledger] = [ref for ref in world.git(remote, "for-each-ref", "--format=%(refname)").splitlines()
                    if ref.startswith("refs/tessera/alloc/")][:1]
        for name in names:
            world.git(remote, "update-ref", f"refs/tessera/alloc/{name}", ledger)
        ok(world.tessr(clone, "system", "fetch"), "fetch")
        return clone

    return built


STRANGE = ("x;echo${IFS}INJECTED", "=ls", "it's", "a!b", "a#b", "$HOME", "é")


def undeclared(world, clone: Path) -> dict[str, str]:
    held = ok(world.tessr(clone, "status", "--json"), "status").json()["undeclared"]
    return {item["registry"]: item["next"] for item in held if item["next"] is not None}


def test_the_next_of_status_over_a_stranger_s_ref_runs_its_own_command_alone(world, pushed, prompt):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14, ADR-29.2.4
    """No purge is suggested, or the purge of that one name."""
    clone = pushed(*STRANGE)
    lines = undeclared(world, clone)
    assert set(lines) >= set(STRANGE), lines
    ran = {name: prompt.typed(re.sub(r"<[^<>]+>", "filled", lines[name])) for name in STRANGE}
    assert ran == {name: [["tessr", "ledger", "purge", name]] for name in STRANGE}, lines


@pytest.mark.parametrize("name", ["a\u202eb", "a\u200fb", "-rf"], ids=["U+202E", "U+200F", "a dash first"])
def test_a_ref_s_name_no_line_can_carry_stands_in_no_command(world, pushed, name):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14
    lines = undeclared(world, pushed(name))
    assert lines, "the ledger is listed with no way out"
    for line in lines.values():
        assert name not in line and "\n" not in line, line
        assert not line.startswith(("tessr", "git")) and re.search(r"<[^<>]+>", line), line
        assert not grammar_defects(line, None), line
