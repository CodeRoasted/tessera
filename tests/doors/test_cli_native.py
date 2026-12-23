"""The program that starts `tessr` on Linux x86-64 is a small native one, and nobody can tell but by the time it takes
(ADR-3.2.1.1, AC-605). It asks the running engine itself for `tessr find`, `tessr brief` and the prompt hook;
every other command, and every case it cannot serve, it hands to Python as it was given it.

Every expected byte here is Python's, `python -m tessr` of the same install over the same engine and the same tree.
What the two print is compared, never what the program does inside; that it served a question by itself is read from
no Python and no git having run for it (`support.native`). Where the contract means the two to differ, the expected
bytes are the ones it states.

The generated command lines are drawn from `SEED`, or from `TESSR_TEST_NATIVE_SEED`; `TESSR_TEST_NATIVE_LINES` draws
more of them. A failure prints the seed and the line."""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import signal
import subprocess
import time
import tty
from pathlib import Path
from typing import Any

import pytest

from support.native import (HOOK, LINUX_X86_64, OTHER_BUILD, SHORT_WAITS, UNHURRIED, Bench, Install, Ran, assert_alike,
                            by_itself, by_python, difference, install, native_wheel, other_source, shown)
from support.world import WAIT_SECONDS, run_bounded, write_lf

pytestmark = [LINUX_X86_64, pytest.mark.reads_repository]

SEED = int(os.environ.get("TESSR_TEST_NATIVE_SEED", "20261223"))
LINES = int(os.environ.get("TESSR_TEST_NATIVE_LINES", "40"))
"""How many command lines each generated test draws."""


@pytest.fixture(scope="module")
def installed(tmp_path_factory) -> Install:
    root = tmp_path_factory.mktemp("native")
    return install(native_wheel(root / "wheel"), root / "venv")


@pytest.fixture
def bench(world, installed) -> Bench:
    made = Bench(world, installed)
    write_lf(made.clone / "docs/dec/DEC-4.md", LONG_DOCUMENT)
    world.commit_all(made.clone, "a long document")
    made.warm()
    return made


LONG_DOCUMENT = ("# DEC-4 — Größe, 決定 and \U0001f4da\n\nRefines DEC-1. The engine keeps a `\"quoted\"` \\ backslash and a tab\there.\n\n"
                 + "".join(f"## Part {part}\n\n" + f"The ledger holds row {part} of the engine, naïve and bold. " * 40
                           + "\n\n" for part in range(60)))


def event(prompt: str, **more: Any) -> bytes:
    return json.dumps({"session_id": "s", "hook_event_name": "UserPromptSubmit", "cwd": "/", **more,
                       "prompt": prompt}).encode("utf-8")


# -- the three reads, served by the program itself ----------------------------------------------------------------

READS = {
    "one word": ("find", "dec", "engine"),
    "ten words of every registry": ("find", "--every-registry", "engine", "index", "record", "commit", "tree", "read",
                                    "request", "keeps", "build", "never"),
    "no hit": ("find", "dec", "zyzzyva"),
    "as JSON": ("find", "dec", "ledger", "--json"),
    "options after the words": ("find", "dec", "ledger", "--list", "--order", "address", "--max-results", "2"),
    "an answer longer than a pipe holds": ("brief", "DEC-4"),
    "a registry that is not declared": ("find", "nowhere", "ledger"),
    "a brief": ("brief", "DEC-1"),
    "a section's brief": ("brief", "DEC-2.d4"),
    "a name's brief": ("brief", "Ledger"),
    "a short brief": ("brief", "DEC-1", "--short"),
    "a brief as JSON": ("brief", "DEC-4", "--json"),
    "one list of a brief": ("brief", "DEC-1", "--list", "cited-by", "--offset", "0"),
    "an address that does not exist": ("brief", "DEC-99"),
}
"""The questions an engine answers whole, refusals included: the time of the whole command is asked of every query."""


@pytest.mark.parametrize("name", READS)
def test_a_read_is_served_by_the_program_itself_with_pythons_bytes(bench, name):
    # refs: AC-605
    ran = bench.both(*READS[name], where=name)
    assert "longer than a pipe" not in name or len(ran.out) > 65_536, len(ran.out)
    by_itself(ran, name)


@pytest.mark.parametrize("size", [56, 2_000, 32_000, 300_000])
def test_the_prompt_hook_is_served_by_the_program_itself_with_pythons_bytes(bench, size):
    # refs: AC-605
    prompt = ("what does DEC-1 say of the Ledger?\n" + LONG_DOCUMENT * 2)[:size]
    ran = bench.hooked(event(prompt), f"a prompt of {size}")
    assert ran.code == 0 and b"DEC-1" in ran.out, ran


def test_what_is_on_standard_input_is_left_there(bench):
    # refs: AC-605
    """`find` and `brief` read no standard input, so what follows them in a script finds it whole."""
    script = 'tessr brief DEC-1 --short > /dev/null && cat'
    ran = bench.run(["sh"], ["-c", script], stdin=b"the rest of the script's input\n")
    assert ran.said == (0, b"the rest of the script's input\n", b""), ran
    assert not ran.pythons, f"tessr brief, its standard input a pipe, started Python as {shown(ran.pythons[0]['argv'])}"


# -- generated command lines ---------------------------------------------------------------------------------------

WORDS = ("ledger", "engine", "the", "Engine", "one engine per clone", "Größe", "決定", "\U0001f4da", "naïve", "DEC-1",
         "D4", 'a "quoted" word', "back\\slash", "led", "zyzzyva", "rows.", "$HOME", "%s%n", "*")
REGISTRIES = ("dec", "DEC", "design-notes", "global")
FIND_OPTIONS = {"--n": ("1..3", "2", "3.."), "--title": ("ledger*", "*"), "--section": ("d4", "1"),
                "--heading": ("Context", "Part*"), "--depth": ("0", "1..2"), "--kind": ("entry", "heading", "item"),
                "--regex": ("led.er", "^The"), "--order": ("rank", "address"), "--tree": ("worktree", "HEAD", "default"),
                "--offset": ("0", "1"), "--max-results": ("1", "50"), "--max-bytes": ("300", "100000"),
                "--where": ("state = active", "nowhere = x"), "--color": ("never", "always"), "--any": (), "--plan": (),
                "--list": (), "--json": (), "--every-registry": ()}
BRIEF_OPTIONS = {"--short": (), "--json": (), "--verbose": (), "--tree": ("worktree", "HEAD", "default", "staged"),
                 "--color": ("never", "always")}
UNDRAWN = {"find": {"--help"}, "brief": {"--help", "--list", "--offset"}}
"""The options that no generated line draws whole: `READS` asks a list of a brief, and `ODD_WORDS` the help."""
TERMS = ("DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-2.d4", "LEX-3", "Ledger", "NOTE-1", "DEC-99", "Engine")
ODD_WORDS: tuple[str | bytes, ...] = (
    b"\xff\xfe", b"caf\xe9", "", " ", "-", "--", "---", "-x", "--no-such", "\n", "\x01\x1b[31m", "\u2028", "\ufeffdec", b"\xed\xa0\x80",
    "ledger " * 900, "é" * 20_000, "--title=", "--n=", "-1", "@file", "=", "DEC-", "dec\x7f", "\\u0000", "{}", "--help",
    "-h", "--color", "--color=always", "--color=never", "--color=sometimes", "--session", "--hook", "claude-code",
    "--hook=claude-code", "--verbose", "--short", "--json", "--json=1", "--offset", "0", "٣")


def test_every_option_of_the_reads_is_drawn(bench):
    """An option that `find` or `brief` gains is in no comparison until the tables above name it."""
    for verb, options in (("find", FIND_OPTIONS), ("brief", BRIEF_OPTIONS)):
        told = bench.both(verb, "--help").out.decode()
        assert set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", told)) == options.keys() | UNDRAWN[verb], verb


def ordered(draw: random.Random, options: dict[str, tuple[str, ...]], count: int, plain: bool) -> list[list[str]]:
    """`count` options, each with its value: as a user abbreviates or joins them when not `plain`."""
    pieces = []
    for name in draw.sample(sorted(options), min(count, len(options))):
        value = [draw.choice(options[name])] if options[name] else []
        if not plain and draw.random() < 0.4:
            name = name[:draw.randint(3, len(name))]
        pieces.append([f"{name}={value[0]}"] if value and draw.random() < 0.3 else [name, *value])
    return pieces


def command_line(draw: random.Random) -> tuple[bool, list[str | bytes]]:
    """A command line of the three reads, and whether it is `plain`: a question any user asks, its options written in
    full, which no rule lets the program hand over."""
    plain = draw.random() < 0.5
    verb = draw.choice(("find", "find", "find", "brief", "brief", "system hint"))
    pieces: list[list[Any]]
    if verb == "find":
        operands = [draw.choice(REGISTRIES), *draw.sample(WORDS, draw.randint(1, 4))]
        pieces = [operands, *ordered(draw, FIND_OPTIONS, draw.randint(0, 4), plain)]
    elif verb == "brief":
        pieces = [[draw.choice(TERMS)], *ordered(draw, BRIEF_OPTIONS, draw.randint(0, 2), plain)]
    else:
        plain, pieces = False, [[" ".join(draw.sample(WORDS, 3))]]
    if not plain:
        pieces += [[draw.choice(ODD_WORDS)] for _ in range(draw.randint(0, 3))]
    draw.shuffle(pieces)
    return plain, [*verb.split(), *(word for piece in pieces for word in piece)]


def test_generated_command_lines_give_pythons_bytes_and_the_plain_ones_start_no_python(bench):
    # refs: AC-605
    draw = random.Random(SEED)
    differ, handed, plain_lines = [], [], 0
    for _ in range(LINES):
        plain, argv = command_line(draw)
        python, native = bench.python(*argv, env=SHORT_WAITS), bench.native(*argv, env=SHORT_WAITS)
        differ += filter(None, [difference(native, python)])
        plain_lines += plain
        if plain and (native.pythons or native.gits):
            handed.append(shown(argv))
    assert not differ, f"seed {SEED}: {len(differ)} of {LINES} lines differ:\n" + "\n".join(differ[:5])
    assert plain_lines >= LINES // 5, f"seed {SEED} draws {plain_lines} plain lines"
    assert not handed, (f"seed {SEED}: {len(handed)} of {plain_lines} plain questions were not served by the program "
                        "itself:\n" + "\n".join(handed[:5]))


@pytest.mark.parametrize("words", [["x" * 131_071], ["y" * 100_000] * 12, ["word"] * 20_000, ["é" * 60_000]],
                         ids=["one word of 131071 bytes", "1.2 MB in all", "20000 words", "60000 characters of two bytes"])
def test_a_very_long_question_is_answered_as_python_answers_it(bench, words):
    # refs: AC-605
    """The system's own limits: 128 KiB for one argument, and some 2 MB for the whole line."""
    for argv in (["find", "dec", *words], ["brief", *words]):
        assert_alike(bench.native(*argv), bench.python(*argv), "a very long question")
    by_itself(bench.both("find", "dec", "ledger"), "a short question after it")


ODD_EVENTS: dict[str, bytes] = {
    "nothing": b"", "no JSON": b"what does DEC-1 say?", "a list": b'["DEC-1"]', "a string": b'"DEC-1"', "null": b"null",
    "no prompt": b'{"hook_event_name": "UserPromptSubmit"}', "a prompt that is a number": b'{"prompt": 1}',
    "a prompt that is null": b'{"prompt": null}', "two prompts": b'{"prompt": "DEC-1", "prompt": "DEC-2"}',
    "an escaped name": b'{"\\u0070rompt": "DEC-2"}', "text after it": b'{"prompt": "DEC-1"} DEC-2',
    "a prompt inside another object": b'{"a": {"prompt": "DEC-1"}, "prompt": "DEC-2"}',
    "cut short": b'{"prompt": "DEC-1', "a byte order mark": b'\xef\xbb\xbf{"prompt": "DEC-1"}',
    "UTF-16": '{"prompt": "DEC-1"}'.encode("utf-16"), "not UTF-8": b'{"prompt": "DEC-1 \xff\xfe"}',
    "a lone surrogate": b'{"prompt": "DEC-1 \\ud800"}', "NUL written": b'{"prompt": "DEC-1 \\u0000 DEC-2"}',
    "NUL itself": b'{"prompt": "DEC-1 \x00 DEC-2"}', "a line feed itself": b'{"prompt": "DEC-1\n"}',
    "NaN": b'{"a": NaN, "prompt": "DEC-1"}', "nested without end": b'{"a": ' + b"[" * 200_000,
    "nested deeply": b'{"a": ' + b"[" * 50_000 + b"]" * 50_000 + b', "prompt": "DEC-1"}',
}


def generated_event(draw: random.Random) -> bytes:
    pool = [*WORDS, *TERMS, "e\u0301", "\u200b", "\ud800", "\x00", "\u202e", "dec-1", "DEC-1.", "(DEC-2)", "\r\n", "`DEC-3`"]
    prompt = " ".join(draw.choice(pool) for _ in range(draw.choice((1, 5, 40, 2_000))))
    return json.dumps({"prompt": prompt, "n": draw.random()}, ensure_ascii=draw.random() < 0.7 or "\ud800" in prompt
                      ).encode("utf-8")


def test_generated_prompts_give_pythons_bytes_and_start_no_python(bench):
    # refs: AC-605
    draw = random.Random(SEED)
    events = {f"prompt {at}": generated_event(draw) for at in range(LINES // 4)}
    differ = []
    for name, stdin in {**ODD_EVENTS, **events}.items():
        python = bench.python(*HOOK, stdin=stdin, env=UNHURRIED)
        native = bench.native(*HOOK, stdin=stdin, env=UNHURRIED)
        told = difference(native, python)
        differ += [f"{name}: {stdin[:200]!r}\n{told}"] if told else []
        if name in events and native.pythons:
            told = difference(bench.hooked(stdin, name), python)
            differ += [told] if told else []
    assert not differ, f"seed {SEED}: {len(differ)} events differ:\n" + "\n".join(differ[:5])


# -- where the command is run --------------------------------------------------------------------------------------

def _worktree(bench: Bench) -> Path:
    linked = bench.world.root / "linked"
    bench.world.git(bench.clone, "worktree", "add", "-q", str(linked))
    write_lf(linked / "docs/dec/DEC-1.md", "# DEC-1 — One engine per clone\n\nThe linked worktree's own ledger text.\n")
    bench.world.clones.append(linked)
    return linked


def _through_a_link(bench: Bench) -> Path:
    link = bench.world.root / "link"
    link.symlink_to(bench.clone, target_is_directory=True)
    return link / "docs"


def _renamed(bench: Bench, name: bytes) -> Path:
    named = os.fsencode(bench.world.root) + b"/" + name
    bench.stopped()
    os.rename(bench.clone, named)
    bench.clone = Path(os.fsdecode(named))
    bench.world.clones.append(bench.clone)
    return bench.clone


def _git_directory_linked(bench: Bench) -> Path:
    moved = bench.world.root / "elsewhere.git"
    (bench.clone / ".git").rename(moved)
    (bench.clone / ".git").symlink_to(moved, target_is_directory=True)
    return bench.clone


SERVED_PLACES = {"the clone's root": lambda bench: bench.clone, "a folder of it": lambda bench: bench.clone / "docs/dec",
                 "a linked worktree": _worktree, "a clone reached through a link": _through_a_link,
                 "a path of odd characters": lambda bench: _renamed(bench, "a b%41+é\"\\決".encode()), "a git directory that is a link": _git_directory_linked}


@pytest.mark.parametrize("place", SERVED_PLACES)
def test_the_clone_of_a_folder_is_found_as_git_finds_it(bench, place):
    # refs: AC-605
    folder = SERVED_PLACES[place](bench)
    for argv in (("find", "dec", "ledger"), ("brief", "DEC-1", "--json")):
        bench.served(*argv, cwd=folder, where=place)
    bench.python("system", "engine", "stop", cwd=folder)


def _made(folder: Path) -> Path:
    folder.mkdir(parents=True)
    return folder


def _nested_repository(bench: Bench) -> Path:
    bench.world.git(_made(bench.clone / "nested"), "init", "-q")
    bench.world.clones.append(bench.clone / "nested")
    return bench.clone / "nested"


def _empty_git_folder(bench: Bench) -> Path:
    return _made(bench.clone / "docs/sub/.git").parent


def _bad_git_file(bench: Bench) -> Path:
    folder = _made(bench.clone / "docs/sub")
    write_lf(folder / ".git", "gitdir: /nowhere/at/all\n")
    return folder


def _worktree_elsewhere(bench: Bench) -> Path:
    other = _made(bench.world.root / "other")
    bench.world.git(bench.clone, "config", "core.worktree", str(other))
    return bench.clone


def _bare(bench: Bench) -> Path:
    bench.world.git(bench.clone, "config", "core.bare", "true")
    return bench.clone


def _no_configuration(bench: Bench) -> Path:
    bench.world.git(bench.clone, "rm", "-q", ".tessera/registries.toml")
    bench.world.git(bench.clone, "commit", "-q", "-m", "no configuration")
    return bench.clone


def _no_head(bench: Bench) -> Path:
    (bench.clone / ".git/HEAD").rename(bench.clone / ".git/away")
    return bench.clone


def _above(bench: Bench) -> Path:
    above = _made(bench.world.root / "above")
    bench.clone.rename(above / "clone")
    bench.clone = above / "clone"
    bench.world.clones.append(bench.clone)
    return above


HANDED_PLACES = {"inside the git directory": lambda bench: bench.clone / ".git",
                 "inside the git directory's refs": lambda bench: bench.clone / ".git/refs",
                 "a repository inside the clone": _nested_repository, "an empty .git folder": _empty_git_folder,
                 "a .git file that leads nowhere": _bad_git_file, "a working tree elsewhere": _worktree_elsewhere,
                 "a bare repository": _bare, "a clone whose configuration is gone": _no_configuration,
                 "a git directory without HEAD": _no_head, "a folder above the clone": _above,
                 "a folder that is no clone": lambda bench: _made(bench.world.root / "no-clone")}
"""Folders whose clone `.git` alone does not tell, each beside a serving engine. The question is what Python answers;
the program may serve it, or hand it over."""


@pytest.mark.parametrize("place", HANDED_PLACES)
def test_a_folder_that_git_reads_otherwise_is_read_as_python_reads_it(bench, place):
    # refs: AC-605
    at_home = bench.both("brief", "DEC-1", where="before the folder is made")
    folder = HANDED_PLACES[place](bench)
    for argv in (("find", "dec", "ledger"), ("brief", "DEC-1")):
        assert_alike(bench.native(*argv, cwd=folder), bench.python(*argv, cwd=folder), place)
    hint = {"stdin": event("DEC-1"), "env": UNHURRIED, "cwd": folder}
    assert_alike(bench.native(*HOOK, **hint), bench.python(*HOOK, **hint), place)
    if (away := bench.clone / ".git/away").exists():
        away.rename(bench.clone / ".git/HEAD")
    by_itself(at_home, f"the clone itself, before {place}")


def test_a_folder_that_is_deleted_under_the_command_is_read_as_python_reads_it(bench):
    # refs: AC-605
    gone = _made(bench.clone / "docs/gone")
    script = f'cd "{gone}" && rmdir "{gone}" && exec "$@"'
    said = []
    for command in ([bench.installed.program], [bench.installed.python, "-m", "tessr"]):
        gone.mkdir(exist_ok=True)
        said.append(bench.run(["sh"], ["-c", script, "sh", *map(str, command), "brief", "DEC-1"]))
    native, python = said
    assert (native.code, native.out, _untraced(native.err)) == (python.code, python.out, _untraced(python.err)), said
    bench.served("brief", "DEC-1", cwd=bench.clone / "docs", where="the folder above the deleted one")


# -- the environment -----------------------------------------------------------------------------------------------

def _other_clone(bench: Bench) -> str:
    other = bench.world.root / "other-clone"
    shutil.copytree(bench.clone, other, ignore=shutil.ignore_patterns("engine.*", "clone-id*"))
    write_lf(other / "docs/dec/DEC-1.md", "# DEC-1 — The other clone\n\nAnother text.\n")
    bench.world.clones.append(other)
    return str(other)


HARMLESS = {"GIT_EDITOR": "true", "GIT_SEQUENCE_EDITOR": "true", "GIT_PAGER": "cat", "GIT_ASKPASS": "/bin/false",
            "GIT_TERMINAL_PROMPT": "0", "GIT_SSH": "/bin/false", "GIT_SSH_COMMAND": "ssh -o BatchMode=yes",
            "GIT_AUTHOR_NAME": "An Agent", "GIT_AUTHOR_EMAIL": "agent@example.org",
            "GIT_AUTHOR_DATE": "2026-01-02T03:04:05Z", "GIT_COMMITTER_NAME": "An Agent",
            "GIT_COMMITTER_EMAIL": "agent@example.org", "GIT_COMMITTER_DATE": "2026-01-02T03:04:05Z",
            "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0", "TESSR_KB_DIR": "/nowhere"}
"""What an agent's shell sets, and changes no answer: the three reads are served with each, and with all."""
UNRELATED = {"GITHUB_ACTIONS": "true", "GIT": "x", "PYENV_ROOT": "/nowhere", "FORCE_COLOR": "1", "CLICOLOR_FORCE": "1",
             "HOME": None, "LANG": None, "LC_ALL": "C", "TESSR_ENGINE_IDLE_SECONDS": "bogus"}
"""Variables whose name starts with neither `GIT_` nor `PYTHON`, or that are not set, or that an engine reads at its
start alone."""


@pytest.mark.parametrize("env", [*({name: value} for name, value in {**HARMLESS, **UNRELATED}.items()), HARMLESS],
                         ids=lambda env: "+".join(env) if len(env) == 1 else "all of an agent's shell")
def test_the_reads_are_served_in_an_agents_shell(bench, env):
    # refs: AC-605
    for argv in (("find", "dec", "ledger"), ("brief", "DEC-1", "--json")):
        by_itself(bench.both(*argv, env=env, where=str(env)), str(env))
    bench.hooked(event("what does DEC-1 say?"), str(env), env={**UNHURRIED, **env})


HANDED_ENVIRONMENTS: dict[str, Any] = {
    "another repository by GIT_DIR": lambda bench: {"GIT_DIR": (other := _other_clone(bench)) + "/.git",
                                                    "GIT_WORK_TREE": other},
    "GIT_DIR that leads nowhere": lambda bench: {"GIT_DIR": "/nowhere"},
    "GIT_CEILING_DIRECTORIES": lambda bench: {"GIT_CEILING_DIRECTORIES": str(bench.clone)},
    "a working tree by git's configuration": lambda bench: {
        "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.worktree", "GIT_CONFIG_VALUE_0": "/"},
    "a clone git does not trust": lambda bench: {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"},
    "a variable of a git to come": lambda bench: {"GIT_NOT_YET_NAMED": "1"},
    "a harmless name with more after it": lambda bench: {"GIT_EDITOR_OF_ANOTHER": "1"},
    "a harmless name cut short": lambda bench: {"GIT_AUTHOR_": "1"},
    "an empty one": lambda bench: {"GIT_TRACE": ""},
    "a harmful one among the harmless": lambda bench: {**HARMLESS, "GIT_CEILING_DIRECTORIES": "/"},
    "PYTHONWARNINGS": lambda bench: {"PYTHONWARNINGS": "error"},
    "PYTHONOPTIMIZE": lambda bench: {"PYTHONOPTIMIZE": "2"},
    "PYTHONIOENCODING": lambda bench: {"PYTHONIOENCODING": "ascii:replace"},
    "a locale of no UTF-8": lambda bench: {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"},
    "a variable of a Python to come": lambda bench: {"PYTHONNOTYETNAMED": "1"},
}


@pytest.mark.parametrize("name", HANDED_ENVIRONMENTS)
def test_any_other_variable_of_git_or_python_hands_over_and_changes_what_it_changes_for_python(bench, name):
    # refs: AC-605
    env = {**SHORT_WAITS, **HANDED_ENVIRONMENTS[name](bench)}
    for argv in (("brief", "DEC-1"), ("find", "dec", "Größe", b"\xff"), ("find", "dec", "no such", "--order", "é")):
        python = bench.python(*argv, env=env)
        bench.warm()
        native = bench.native(*argv, env=env)
        assert_alike(native, python, name)
        by_python(native, name)
        bench.warm()
    by_itself(bench.both("brief", "DEC-1"), f"the same command without {name}")


def test_a_package_that_pythonpath_names_is_the_one_that_answers(bench, tmp_path):
    # refs: AC-605
    """`PYTHONPATH` puts another `tessr` in the installed one's place: that one's text is Python's answer."""
    env = {"PYTHONPATH": str(other_source(tmp_path / "source") / "src")}
    python = bench.python("brief", "DEC-1", env=env)
    assert OTHER_BUILD.encode() in python.out, f"the other package did not answer: {python}"
    bench.warm()
    assert_alike(bench.native("brief", "DEC-1", env=env), python, "PYTHONPATH naming another tessr")
    bench.served("brief", "DEC-1", where="the installed package, PYTHONPATH gone")


NO_GIT = {"no environment at all": {}, "a PATH that holds no git": {"PATH": "/nowhere"}, "an empty PATH": {"PATH": ""}}


@pytest.mark.parametrize("name", NO_GIT)
def test_with_no_git_the_program_answers_while_an_engine_serves(bench, name):
    # refs: AC-605
    """One of the differences that are meant: Python looks for a git at each command and refuses, and the program needs
    none. With no engine serving, both refuse, and no engine is left."""
    for argv in (("brief", "DEC-1"), ("find", "dec", "ledger", "--json")):
        expected = bench.python(*argv)
        refused = bench.python(*argv, only=True, env=NO_GIT[name])
        assert refused.code == 2 and b"E-GIT" in refused.out + refused.err, refused
        ran = bench.native(*argv, only=True, env=NO_GIT[name])
        assert_alike(ran, expected, f"{name}, an engine serving")
        by_itself(ran, f"{name}, an engine serving")
        other = bench.python("status", only=True, env=NO_GIT[name])
        assert_alike(bench.native("status", only=True, env=NO_GIT[name]), other, f"another command with {name}")
    bench.stopped()
    assert_alike(bench.native("brief", "DEC-1", only=True, env=NO_GIT[name]),
                 bench.python("brief", "DEC-1", only=True, env=NO_GIT[name]), f"{name}, no engine")
    assert not bench.serving(), "a command that found no git started an engine"


def test_an_environment_of_path_alone_is_enough(bench):
    # refs: AC-605
    env = {"PATH": "/usr/bin:/bin"}
    python, native = (run("brief", "DEC-1", only=True, env=env) for run in (bench.python, bench.native))
    assert_alike(native, python, "an environment of PATH alone")
    by_itself(native, "an environment of PATH alone")


@pytest.mark.parametrize("value, itself", [("0", False), ("search,hint", False), ("command", True),
                                           ("command,search,hint", True), ("hint,command", True)])
def test_tessr_native_says_which_parts_may_run_native(bench, value, itself):
    # refs: AC-605
    where, env = f"TESSR_NATIVE={value}", {"TESSR_NATIVE": value}
    ran = bench.both("find", "dec", "ledger", env=env, where=where)
    hint = bench.both(*HOOK, stdin=event("DEC-1"), env={**UNHURRIED, **env}, where=where)
    if itself:
        by_itself(ran, where)
        return
    by_python(ran, where)
    by_python(hint, where)
    bench.served("find", "dec", "ledger", where=f"without {where}")


# -- what the engine's status says of the command -------------------------------------------------------------------

def told_parts(ran: Ran) -> dict[str, str]:
    """The parts in Python that `tessr system engine status --json` names, each with its reason."""
    assert ran.code == 0, ran
    return json.loads(ran.out)["in_python"]


STATUS = ("system", "engine", "status")


def assert_line(text: Ran, parts: dict[str, str]) -> None:
    """The line `native`, after `kept`: the native parts in order, or `none`, then those in Python with each reason."""
    names = ("command", "search", "hint")
    native = ", ".join(name for name in names if name not in parts) or "none"
    in_python = ", ".join(f"{name} ({parts[name]})" for name in names if name in parts)
    lines = text.out.decode().splitlines()
    at = next(at for at, line in enumerate(lines) if line.startswith("  native"))
    assert lines[at] == f"  native    {native}" + (f"; in Python: {in_python}" if in_python else ""), text
    assert lines[at - 1].startswith("  kept"), lines


def test_the_engines_status_names_the_command_among_the_native_parts(bench):
    # refs: AC-605
    parts = told_parts(bench.native(*STATUS, "--json"))
    assert "command" not in parts, f"the command runs in Python: {parts['command']}"
    assert_line(bench.native(*STATUS), parts)


@pytest.mark.parametrize("value", ["0", "search,hint"])
def test_the_engines_status_says_that_tessr_native_keeps_the_command_in_python(bench, value):
    # refs: AC-605
    """The variable is the status command's own: the engine that answers it was started without it."""
    env = {"TESSR_NATIVE": value}
    parts = told_parts(bench.native(*STATUS, "--json", env=env))
    assert parts["command"] == f"TESSR_NATIVE={value}"
    assert_line(bench.native(*STATUS, env=env), parts)
    assert "command" not in told_parts(bench.native(*STATUS, "--json")), "the same engine, the variable gone"


def test_the_engines_status_says_that_python_dash_m_starts_no_program(bench):
    # refs: AC-605
    parts = told_parts(bench.python(*STATUS, "--json"))
    assert parts["command"] == "started by python -m tessr"
    assert_line(bench.python(*STATUS), parts)


def test_the_engines_status_names_the_package_that_serves(bench):
    # refs: AC-605
    """`package`, beside the parts: the directory of the engine's own package, absolute, links resolved."""
    told = json.loads(bench.native(*STATUS, "--json").out)
    assert told.get("package") == Path(os.path.realpath(bench.installed.package)).as_posix(), sorted(told)


def test_the_status_of_a_knowledge_folders_engine_names_the_parts_too(bench):
    # refs: AC-605
    """Outside a clone, a folder that `TESSR_KB_DIR` names is read by an engine of its own."""
    folder, elsewhere = _made(bench.world.root / "knowledge"), _made(bench.world.root / "elsewhere")
    options = {"cwd": elsewhere, "env": {"TESSR_KB_DIR": str(folder)}}
    try:
        bench.native("find", "--every-registry", "ledger", **options)
        parts = told_parts(bench.native(*STATUS, "--json", **options))
        assert "command" not in parts, parts
        assert_line(bench.native(*STATUS, **options), parts)
    finally:
        bench.native("system", "engine", "stop", **options)


# -- terminals and closed outputs ----------------------------------------------------------------------------------

def on_terminals(bench: Bench, command: list, argv: tuple[str, ...], terminals: tuple[str, ...],
                 env: dict[str, str]) -> tuple[int, dict[str, bytes]]:
    """`command` run with each stream of `terminals` a raw pseudo-terminal of its own, and what each stream received."""
    ends, given = {}, {}
    for name in terminals:
        master, slave = os.openpty()
        tty.setraw(slave)
        ends[name], given[name] = master, slave
    process = subprocess.Popen([*map(str, command), *argv], cwd=bench.clone, env={**bench.env, **env},
                               stdin=subprocess.DEVNULL, **{"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, **given})
    for slave in given.values():
        os.close(slave)
    piped = process.communicate(timeout=WAIT_SECONDS)
    told = {"stdout": piped[0] or b"", "stderr": piped[1] or b""}
    for name, master in ends.items():
        try:
            while chunk := os.read(master, 65536):
                told[name] += chunk
        except OSError:
            pass  # the terminal's last holder has gone
        os.close(master)
    return process.returncode, told


@pytest.mark.parametrize("env", [{}, {"NO_COLOR": "1"}, {"TERM": "dumb"}, {"NO_COLOR": ""}], ids=str)
@pytest.mark.parametrize("terminals", [("stdout", "stderr"), ("stdout",), ("stderr",)], ids="+".join)
def test_a_terminal_gets_the_bytes_that_python_writes_to_it(bench, terminals, env):
    # refs: AC-605
    env = {"TERM": "xterm-256color", **env}
    for argv in (("brief", "DEC-2"), ("find", "dec", "ledger", "--list"), ("brief", "DEC-99"),
                 ("brief", "DEC-2", "--color", "never"), ("brief", "DEC-2", "--json")):
        python = on_terminals(bench, [bench.installed.python, "-m", "tessr"], argv, terminals, env)
        native = on_terminals(bench, [bench.installed.program], argv, terminals, env)
        assert native == python, f"tessr {shown(argv)} on {terminals} with {env}"
    by_itself(bench.both("brief", "DEC-2", env=env), f"the same command on pipes with {env}")


CLOSED = {"standard output": ">&-", "standard error": "2>&-", "standard input": "<&-", "both outputs": ">&- 2>&-",
          "every stream": "<&- >&- 2>&-", "a full disk": ">/dev/full", "a full disk for errors": "2>/dev/full",
          "a file opened to read": "1</dev/null"}


@pytest.mark.parametrize("name", CLOSED)
def test_a_stream_that_is_closed_or_cannot_be_written_ends_the_command_as_python(bench, name):
    # refs: AC-605
    """A descriptor that opens in a closed stream's place would take the answer: the engine's file, or its socket."""
    for argv in (["find", "dec", "ledger"], ["brief", "DEC-99"]):
        said = [bench.run(["sh"], ["-c", f'exec "$@" {CLOSED[name]}', "sh", *command, *argv]) for command in (
            [str(bench.installed.program)], [str(bench.installed.python), "-m", "tessr"])]
        ours, theirs = said
        assert (ours.code, ours.out) == (theirs.code, theirs.out), f"{name} closed: {ours} for {theirs}"
        assert _untraced(ours.err) == _untraced(theirs.err), f"{name} closed: {ours.err!r} for {theirs.err!r}"
    by_itself(bench.both("find", "dec", "ledger"), f"the same command with {name} open")


def _untraced(err: bytes) -> list[bytes]:
    """`err` without the frames of a traceback, which name the file that started Python."""
    return [line for line in err.splitlines() if not line.startswith(b" ")]


@pytest.mark.parametrize("argv", [READS["an answer longer than a pipe holds"], READS["one word"]], ids=["long", "short"])
def test_a_reader_that_leaves_ends_the_command_as_python(bench, argv):
    # refs: AC-605
    """`tessr find … | head -1`: the reader leaves with the answer unread; the exit is the run's, and nothing is said."""
    said = []
    for command in ([bench.installed.program], [bench.installed.python, "-m", "tessr"]):
        read, write = os.pipe()
        os.close(read)
        said.append(bench.run(command, argv, stdout=write))
        os.close(write)
    assert said[0].said == said[1].said == (0, b"", b""), said
    by_itself(said[0], "a command whose reader left")


# -- the hand-over to Python ---------------------------------------------------------------------------------------

def handed(ran: Ran, where: str) -> dict[str, Any]:
    """The one Python that the program became."""
    assert len(ran.pythons) == 1, f"{where}: {len(ran.pythons)} Pythons ran for one command: {ran}"
    return ran.pythons[0]


ARGUMENTS: dict[str, tuple[str | bytes, ...]] = {
    "plain": ("status",), "none": (), "empty words": ("status", "", ""), "not UTF-8": ("status", b"\xff\xfe\x80"),
    "line feeds and escapes": ("status", "a\nb\r\x1b[1m"), "two dashes": ("status", "--", "--json"),
    "one of 131071 bytes": ("status", "x" * 131_071), "1.2 MB in all": ("status", *["y" * 100_000] * 12),
    "4000 words": ("status", *["z"] * 4_000), "an option before the command": ("--json", "find", "dec")}


@pytest.mark.parametrize("name", ARGUMENTS)
def test_the_hand_over_keeps_the_command_line(bench, name):
    # refs: AC-605
    argv = ARGUMENTS[name]
    native = bench.both(*argv, where=name, env=SHORT_WAITS)
    given = [os.fsdecode(word) for word in argv]
    received = handed(native, name)["argv"]
    assert received[len(received) - len(given):] == given, f"{name}: Python received {shown(received)}"
    by_itself(bench.both("find", "dec", "ledger"), "a read after the hand-over")


def test_the_hand_over_keeps_the_environment_the_folder_the_files_and_the_mask(bench):
    # refs: AC-605
    """Python is given what the program was: each variable with its bytes, the folder by the path it was entered by,
    each open descriptor and no other, and the file mode mask."""
    folder = _through_a_link(bench)
    env = {"ODD": os.fsdecode(b"\xff\xfe\n"), "EMPTY": "", "PWD": str(folder), "LONG": "v" * 100_000}
    kept = os.open(bench.clone / "README.md", os.O_RDONLY)
    try:
        options = {"cwd": folder, "env": env, "pass_fds": (kept,), "umask": 0o027}
        python = handed(bench.python("status", **options), "Python itself")
        native = handed(bench.native("status", **options), "the program")
    finally:
        os.close(kept)
    for what in ("env", "cwd", "umask"):
        assert native[what] == python[what], f"the hand-over changes {what}"
    assert set(native["fds"]) == set(python["fds"]), f"open in Python: {native['fds']}, and not {python['fds']}"
    assert native["fds"][str(kept)] == str(bench.clone / "README.md"), native["fds"]
    by_itself(bench.both("find", "dec", "ledger"), "a read after the hand-over")


@pytest.mark.parametrize("given", ["--ignore-signal=INT,HUP,USR1", "--block-signal=TERM,USR2",
                                   "--default-signal=INT,TERM"])
def test_the_hand_over_keeps_the_signals(bench, given):
    # refs: AC-605
    before = ("env", given)
    python = handed(bench.python("status", before=before), "Python itself")
    native = handed(bench.native("status", before=before), "the program")
    assert native["signals"] == python["signals"], given
    by_itself(bench.both("find", "dec", "ledger", before=before), f"a read under {given}")


@pytest.mark.parametrize("sent", [signal.SIGTERM, signal.SIGHUP, signal.SIGKILL], ids=lambda sent: sent.name)
def test_a_signal_ends_the_command_that_was_handed_over_and_leaves_nothing_running(bench, sent):
    # refs: AC-605
    """A door that waits for its client, `tessr system mcp`, is Python's. A signal to the command is its own end: no
    Python outlives it, whatever the signal."""
    outlived: list[bool] = []

    def end(process: subprocess.Popen) -> None:
        deadline = time.monotonic() + WAIT_SECONDS
        while not (records := [record for record in bench.records() if process.pid in record["chain"]]):
            assert time.monotonic() < deadline, "no Python ran for tessr system mcp"
            time.sleep(0.01)
        process.send_signal(sent)
        process.wait(WAIT_SECONDS)
        python = records[0]["chain"][0]
        outlived.append(python != process.pid and os.path.exists(f"/proc/{python}"))
        if outlived[0]:  # it holds the command's outputs, which the run waits for
            os.kill(python, signal.SIGKILL)

    # Its standard input stays open: the door has no other reason to end.
    read, write = os.pipe()
    try:
        ran = bench.native("system", "mcp", started=end, stdin=read, before=("env", "--default-signal"))
        assert ran.code == -sent, ran
        assert outlived == [False], f"a Python outlived the command that {sent.name} ended"
    finally:
        os.close(read)
        os.close(write)
    by_itself(bench.both("find", "dec", "ledger"), "a read after the signal")


def test_a_file_of_the_folder_is_never_run_in_place_of_a_module(bench):
    # refs: AC-605
    """`python -m` looks for modules in the current folder first, so a clone that holds a `json.py` would have it run by
    each command handed over: the program's folder is not on Python's path, as an installed command's never was."""
    for name in ("json.py", "argparse.py", "re.py", "tessr.py"):
        write_lf(bench.clone / name, "import os\nos.write(1, b'RUN FROM THE FOLDER')\nraise SystemExit(9)\n")
    ran = bench.native("status")
    assert ran.code == 0 and b"RUN FROM THE FOLDER" not in ran.out, ran
    by_itself(bench.native("find", "dec", "ledger"), "a read in a folder that holds a json.py")


def _commands(bench: Bench) -> list[list[str]]:
    """Every command that `tessr help --all` lists, by its words."""
    listed = bench.python("help", "--all")
    probe = ("from tessr.doors.cli import _parser\n"
             "pending = [_parser()]\n"
             "while pending:\n"
             "    parser = pending.pop()\n"
             "    pending += parser.commands.values()\n"
             "    print(parser.location())\n")
    named = run_bounded([str(bench.installed.python), "-c", probe], cwd=bench.world.root, env=bench.env,
                        capture_output=True, encoding="utf-8", check=True)
    commands = [line.split()[1:] for line in named.stdout.splitlines()]
    assert len(commands) > 40 and listed.code == 0, commands
    return [words for words in commands if words]


def test_every_other_command_is_pythons(bench):
    # refs: AC-605
    """Each command's help, and each command refused an option it does not have: neither acts, and both are read by
    Python alone."""
    differ = []
    for words in _commands(bench):
        for last in ("--help", "--no-such-option"):
            argv = [*words, last]
            differ += filter(None, [difference(bench.native(*argv), bench.python(*argv))])
    for argv in ([], ["help"], ["help", "--all"], ["--version"], ["-h"], ["frob"], ["fnd", "x"], ["Find", "x"], ["status", "--json"],
                 ["check"], ["resolve", "DEC-1"], ["system", "hint", "-"], [*HOOK, "--session"], [*HOOK, "x"],
                 ["system", "hint", "--hook", "other"], ["mint", "dec", "A title", "--plan"], ["explain", "cases"]):
        differ += filter(None, [difference(bench.native(*argv, stdin=b"DEC-1\n"), bench.python(*argv, stdin=b"DEC-1\n"))])
    assert not differ, f"{len(differ)} commands differ:\n" + "\n".join(differ[:5])
    by_itself(bench.both("find", "dec", "ledger"), "a read after every other command")


def test_a_command_that_writes_does_it_once(bench):
    # refs: AC-605
    """`tessr mint`, handed over, writes one Entry and prints the number it took."""
    for number in (3, 4):
        minted = bench.native("mint", "design-notes", f"Handed over {number}")
        assert minted.code == 0 and minted.out.startswith(b"NOTE-%d\t" % number), minted
    ran = bench.both("find", "design-notes", "Handed", "over", "--list")
    assert b"NOTE-3" in ran.out and b"NOTE-4" in ran.out, ran
    by_itself(ran, "a read of what was minted")


# -- how the program is reached ------------------------------------------------------------------------------------

@pytest.mark.parametrize("how", ["a link in another folder", "a relative path", "another name", "an empty name"])
def test_the_program_finds_its_python_however_it_is_started(bench, how):
    # refs: AC-605
    """`uv tool install` puts a link on the `PATH`; a shell, a hook or `exec` gives any first word."""
    at: list[Any] = [bench.installed.program]
    options: dict[str, Any] = {}
    if how == "a link in another folder":
        link = _made(bench.world.root / "user-bin") / "tessr"
        link.symlink_to(bench.installed.program)
        at = [link]
    elif how == "a relative path":
        at = [os.path.relpath(bench.installed.program, bench.clone)]
    else:
        options = {"executable": str(bench.installed.program)}
        at = ["frob" if how == "another name" else ""]
    for argv in (("status",), ("find", "dec", "ledger")):
        ran = bench.run(at, argv, **options)
        assert_alike(ran, bench.python(*argv), how)
    by_itself(ran, how)


# -- the answers of Python that change with it ----------------------------------------------------------------------

BOTH = {"tessr": Bench.native, "python -m tessr": Bench.python}


def _no_engine_asked(bench: Bench) -> Path:
    """No engine serves, and the log that a start would open is gone."""
    bench.stopped()
    log = bench.runtime / "engine.log"
    log.unlink()
    return log


NOT_UTF8 = {"a word": ("find", "dec", b"caf\xe9"), "a registry": ("find", b"\xff", "ledger"),
            "an option's value": ("find", "dec", "ledger", "--title", b"\xfe*"), "an address": ("brief", b"DEC-\x80"),
            "an option": ("brief", "DEC-1", b"--sh\xc3")}


@pytest.mark.parametrize("name", NOT_UTF8)
@pytest.mark.parametrize("command", BOTH)
def test_a_word_that_is_not_utf8_is_refused_at_once_and_no_engine_is_asked(bench, command, name):
    # refs: AC-605
    log = _no_engine_asked(bench)
    ran = BOTH[command](bench, *NOT_UTF8[name])
    (word,) = [word for word in NOT_UTF8[name] if isinstance(word, bytes)]
    assert (ran.code, ran.out) == (2, b""), ran
    assert ran.err.startswith(b"tessr: error[E-CLI-USAGE]: "), ran
    assert word.decode("utf-8", "backslashreplace").encode() in ran.err.partition(b"found ")[2].splitlines()[0], ran
    assert not log.exists() and not bench.serving(), "an engine was started for a word that is not UTF-8"


@pytest.mark.parametrize("command", BOTH)
def test_a_clone_whose_path_is_not_utf8_answers_as_any_other(bench, command):
    # refs: AC-605
    run = BOTH[command]
    commands = [("brief", "DEC-1"), ("brief", "DEC-1", "--json"), ("find", "dec", "ledger"), ("resolve", "DEC-1"),
                ("check",), ("status",), ("find", "dec", "ledger", "--color", "sometimes")]
    before = [run(bench, *argv) for argv in commands]
    hint = run(bench, *HOOK, stdin=event("what does DEC-1 say?"), env=UNHURRIED)
    assert before[0].code == 0 and b"DEC-1" in hint.out, (before[0], hint)
    clone = _renamed(bench, b"caf\xe9")
    for argv, expected in zip(commands, before):
        assert_alike(run(bench, *argv), expected, "a clone whose path is not UTF-8")
    assert_alike(run(bench, *HOOK, stdin=event("what does DEC-1 say?"), env=UNHURRIED), hint, "its hook")
    status = run(bench, *STATUS)
    assert status.out.startswith(b"engine running for " + os.fsencode(clone) + b"\n"), status
    minted = run(bench, "mint", "design-notes", "In a clone of another name")
    assert minted.code == 0 and minted.out.startswith(b"NOTE-"), minted
    if command == "tessr":
        bench.served("brief", "DEC-1", where="a clone whose path is not UTF-8")
