"""Each value that a `next:` of the source writes passes through a helper of `foundation/errors.py` (ADR-26.2.24.14,
AC-draft-f3c4e1-1), or is of a kind listed with its reason (`support.nextexempt`). The source is read, never run (`support.nextsources`), and its
reader is proven first on planted lines."""

from __future__ import annotations

import functools
import gc
import json
import re
import shlex
import textwrap
import time
from pathlib import Path

import pytest

from support.nextexempt import CLOSED, EXEMPTIONS
from support.nextsources import HELPERS, Leak, Sources
from support.strangers import MARK
from support.world import write_lf
from tessr.foundation import errors

ROOT = Path(__file__).resolve().parents[2]

@functools.cache
def read() -> tuple[Sources, int, dict[Leak, str], float]:
    began = time.process_time()
    collecting = gc.isenabled()
    gc.disable()  # a million nodes that all stay: a collection finds nothing, and there would be many
    try:
        sources = Sources(ROOT, EXEMPTIONS, CLOSED)
        count, leaks = sources.found()
    finally:
        if collecting:
            gc.enable()
    return sources, count, leaks, time.process_time() - began


# -- the reader, proven on planted lines ----------------------------------------------------------------------------------------------

ERRORS = '''
def operand(word: str) -> str:
    return word

def title_in_next(title: str, otherwise: str) -> str:
    return title

def in_next(text: str, otherwise: str, form=None) -> str:
    return text

def pattern_in_next(shown: str, literals: list, otherwise: str) -> str:
    return shown

class Blank(str):
    pass

def command(verb: str, operands: list, *options: str) -> str:
    return verb

def literal(text: str) -> str:
    return text

def another_in_next(text: str) -> str:
    return text

class Diagnostic:
    code: str
    location: str
    message: str
    expected: str
    found: str
    next: str

def fail(code, location, message, expected, found, next_action, path=None):
    return Diagnostic(code, location, message, expected, found, next_action)
'''
OPENING = "from .foundation.errors import Blank, Diagnostic, command, fail, in_next, literal, operand, pattern_in_next, title_in_next\n"
REFUSED = {
    "alone": ('def f(key: str):\n    return fail("E", "a", "b", "c", "d", f"remove {key} from it")\n', 3, "key"),
    "joined": ('def f(paths):\n    return fail("E", "a", "b", "c", "d", "read " + ", ".join(path for path in paths))\n', 3, "path"),
    "in-a-variable": ('def f(error):\n    said = f"if it is {error.title}"\n'
                      '    return Diagnostic("E", "a", "b", "c", "d", said)\n', 3, "error.title"),
    "in-another-function": ('def other(name: str) -> str:\n    return f"tessr brief {name}"\n\n'
                            'def f(names):\n    return {"next": other(names[0])}\n', 3, "name"),
    "by-a-writer-of-messages": ('def f(title: str):\n    return fail("E", "a", "b", "c", "d", f"if it means {literal(title)}")\n', 3,
                                "literal(title)"),
    "printed": ('def f(paint, last):\n    return paint.next(f"tessr brief {last.get(\'name\')}")\n', 3, "last.get('name')"),
    "returned": ('def way_next(path: str) -> str:\n    return f"look at {path}"\n', 3, "path"),
    "through-a-refusal-of-another-name": ('from .foundation.errors import fail as refused\n\ndef stop(what: str, next: str):\n'
                                          '    return refused("E", "a", "b", "c", what, next)\n\ndef f(key: str):\n'
                                          '    return stop("d", f"remove {key}")\n', 8, "key"),
    "through-a-method": ('class Reading:\n    def refuse(self, found: str, next: str):\n'
                         '        return fail("E", "a", "b", "c", found, next)\n\ndef f(reading, key: str):\n'
                         '    return reading.refuse("d", f"remove {key}")\n', 7, "key"),
    "in-a-pair-of-a-method": ('class Bringing:\n    def opening(self, key: str) -> tuple[str, bool]:\n'
                              '        return f"add {key}", True\n\ndef f(found, key: str):\n    said, whole = found.opening(key)\n'
                              '    return {"next": f"{said} now"}\n', 4, "key"),
    "after-a-closed-list": ('WORDS = ("a", "b")\n\ndef f(key: str):\n    if key in WORDS:\n        return {"next": f"move {key}"}\n'
                            '    return {"next": f"remove {key}"}\n', 7, "key"),
    "under-a-name-of-ours": ('def f(part):\n    return fail("E", "a", "b", "c", "d", f"remove {part}")\n', 3, "part"),
    "a-helper-that-gives-it-back": ('def f(name: str):\n    return {"next": f"remove {in_next(name, \'it\', str)}"}\n', 3,
                                    "in_next(name, 'it', str)"),
    "a-helper-with-a-form-of-the-place": ('def f(name: str):\n    return {"next": f"remove {in_next(name, \'it\', lambda x: x)}"}\n',
                                          3, "in_next(name, 'it', lambda x: x)"),
    "in-a-class-of-its-own": ('class Finding:\n    code: str\n    next: str\n    line: int = 1\n\n'
                              'def f(rule):\n    return Finding("E", f"add {rule.title}")\n', 8, "rule.title"),
    "in-a-line-that-is-printed": ('def f(path: str):\n    print(f"  next: {path}")\n', 3, "path"),
    "in-a-line-that-is-joined": ('def f(path: str):\n    return "tessr: odd\\n  next: " + path\n', 3, "path"),
    "in-a-line-after-words-of-ours": ('def f(title: str, count: int):\n    print(f"  next: if you meant {count} or {title}: go")\n', 3,
                                      "title"),
    "in-a-line-that-is-written": ('def f(stderr, title: str):\n    stderr.write("odd\\n  next: read " + title + "\\n")\n', 3, "title"),
    "as-the-other-words-of-a-helper": ('def f(name: str):\n    return {"next": f"remove {in_next(name, name)}"}\n', 3, "name"),
    "in-a-pattern-with-no-text": ('def f(name: str):\n    return {"next": f"write {pattern_in_next(name, [], \'it\')}"}\n', 3,
                                  "pattern_in_next(name, [], 'it')"),
    "in-a-blank-of-a-command": ('def f(name: str):\n    return {"next": command("tessr brief", [Blank(name)])}\n', 3, "name"),
    "in-the-instructions-of-a-door": ('ABOVE = "this door reads {clone}"\n\ndef instructions(clone: str) -> str:\n    said = ["Hello"]\n'
                                      '    said.append(ABOVE.format(clone=clone))\n    return " ".join(said)\n', 6, "clone"),
    "in-two-loops-of-one-name": ('def f(names):\n    said = [(name, 1) for name in names]\n'
                                 '    return {"next": "; or ".join(f"read {name}" for name, _ in said)}\n', 4, "name"),
    "in-a-template": ('WORDS = "remove {name}"\n\ndef f(name: str):\n    return {"next": WORDS.format(name=name)}\n', 5, "name"),
    "in-the-place-of-a-word": ('WORDS = "remove {path}"\n\ndef f(path: str):\n    return {"next": WORDS.replace("{path}", path)}\n', 5,
                               "path"),
    "in-a-form": ('def f(path: str):\n    return {"next": "remove %s" % path}\n', 3, "path"),
    "set-in-an-answer": ('def f(said, path: str):\n    said["next"] = f"remove {path}"\n', 3, "path"),
    "in-an-update": ('def f(said, path: str):\n    said.update(next=f"remove {path}")\n', 3, "path"),
    "by-another-function-of-that-module": ('from .foundation.errors import another_in_next\n\ndef f(path: str):\n'
                                           '    return {"next": f"remove {another_in_next(path)}"}\n', 5,
                                           "another_in_next(path)"),
    "given": ('def f(finding, folder):\n    return replace(finding, next=f"look at {folder}")\n', 3, "folder")}
PASSED = {
    "a-constant": 'def f():\n    return fail("E", "a", "b", "c", "d", "run tessr check")\n',
    "a-number": 'def f(lines: list):\n    return fail("E", "a", "b", "c", "d", f"repair all {len(lines)} lines")\n',
    "an-operand": 'def f(path: str):\n    return fail("E", "a", "b", "c", "d", f"tessr adopt {operand(path)} --plan")\n',
    "a-title": 'def f(title: str):\n    return {"next": f"if you meant {title_in_next(title, \'what it cited\')}: tessr fix"}\n',
    "joined": 'def f(paths):\n    return fail("E", "a", "b", "c", "d", "git add " + " ".join(map(operand, paths)))\n',
    "in-a-variable": 'def f(path: str):\n    said = operand(path)\n    return {"apply": f"git add {said}"}\n',
    "in-another-function": 'def other(name: str) -> str:\n    return f"tessr brief {name}"\n\n'
                           'def f(name):\n    return {"next": other(operand(name))}\n',
    "in-a-loop-of-ours": 'def f(rows):\n    out = []\n    for name in ("a", "b"):\n        out.append({"next": f"add {name}"})\n'
                         '    for name in rows:\n        out.append(name)\n    return out\n',
    "appended": 'def f(paths):\n    said = []\n    for path in paths:\n        said.append(operand(path))\n'
                '    return {"next": f"add {said[0]} and {said[-1]}"}\n',
    "in-the-line-before": 'def f(path: str):\n    print(f"  next: run tessr check\\n{path} is odd")\n',
    "in-a-message": 'def f(path: str):\n    return fail("E", path, f"{path} is odd", "c", f"{path}", "run tessr check")\n'}


def planted(tmp_path: Path, text: str) -> list[Leak]:
    package = tmp_path / "src/tessr"
    (package / "foundation").mkdir(parents=True)
    write_lf(package / "foundation/errors.py", ERRORS)
    write_lf(package / "planted.py", OPENING + textwrap.dedent(text))
    return sorted(leak for leak in Sources(tmp_path).found()[1] if leak.path.endswith("planted.py"))


@pytest.mark.parametrize("kind", REFUSED)
def test_the_reader_refuses_a_value_that_no_helper_wrote(tmp_path, kind):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    text, line, value = REFUSED[kind]
    assert [(leak.line, leak.value) for leak in planted(tmp_path, text)] == [(line, value)]


@pytest.mark.parametrize("kind", PASSED)
def test_the_reader_passes_what_a_helper_or_our_own_words_wrote(tmp_path, kind):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    assert planted(tmp_path, PASSED[kind]) == []


# -- the helpers ------------------------------------------------------------------------------------------------------------------------

WORDS = ["Alpha", "a-b_c.d/e", "9", "\u00e9t\u00e9", "\u30b5\u30fc\u30d0\u30fc"]
SEVERAL = [f"{MARK} {MARK}", f"{MARK},{MARK}", f"{MARK}. {MARK} {MARK}, {MARK}", f"{MARK}({MARK})", f"{MARK}'s", f"{MARK}&{MARK}",
           f"{MARK}:{MARK}", f"{MARK}?"]
"""Plain, and no single word."""
ODD = [f'{MARK}" {MARK}', f"{MARK}; {MARK}", f"$({MARK})", f"`{MARK}`", f"{MARK}: {MARK}", f"{MARK}:", f"\u201c{MARK}\u201d", f"{MARK} \u2014 {MARK}",
       f"{MARK}''{MARK}", f"{MARK}&&{MARK}", f"{MARK}*", f"\\{MARK}"]
UNSEEN = [f"{MARK}\x1b[2J", f"{MARK}\n{MARK}", f"\u202e{MARK}", f"{MARK}\u2028", f"{MARK}\u200b", f"{MARK}\udc9b"]
OTHERWISE = "what is named above"
BESIDE = {"in_next": lambda text: errors.in_next(text, OTHERWISE), "file_in_next": errors.file_in_next, "key_in_next": errors.key_in_next,
          "branch_in_next": errors.branch_in_next, "place_in_next": errors.place_in_next,
          "files_in_next": lambda text: errors.files_in_next([text]), "listed_in_next": lambda text: errors.listed_in_next([text], "value"),
          "pattern_in_next": lambda text: errors.pattern_in_next(text, [text], OTHERWISE)}
"""The helpers of the words: one word stands bare."""
QUOTED = {"name_in_next": errors.name_in_next, "title_in_next": lambda text: errors.title_in_next(text, OTHERWISE),
          "toml_in_next": lambda text: errors.toml_in_next(text, OTHERWISE)}
"""Those that always quote: a title, a declared name, a text of a TOML file."""
TYPED = {"operand": errors.operand, "quoted": errors.quoted, "file_operand": errors.file_operand,
         "command": lambda text: errors.command("tessr brief", [text], "--short"), "flagged": lambda text: errors.flagged("--path", text),
         "adoption": errors.adoption, "renaming": lambda text: errors.renaming(True, [text, "b"]), "declaration": errors.declaration}
"""Those of a command, whose shell reads the text back whole."""


def test_each_helper_that_the_reader_trusts_is_one_of_those_below():
    # refs: ADR-26.2.24.14
    assert sorted(HELPERS) == sorted([*BESIDE, *QUOTED, *TYPED, "label_in_next"])


@pytest.mark.parametrize("name", [*BESIDE, *QUOTED])
def test_a_helper_of_the_words_gives_one_word_bare_a_plain_text_quoted_and_no_other(name):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    write = {**BESIDE, **QUOTED}[name]
    assert [write(text) for text in WORDS] == [f'"{text}"' if name in QUOTED else text for text in WORDS]
    assert [write(text) for text in SEVERAL] == [f'"{text}"' for text in SEVERAL]
    said = {text: write(text) for text in (*ODD, *UNSEEN)}
    assert not [text for text, words in said.items() if MARK in words or not words.strip('"<>') or not words.isprintable()], said


def test_the_label_of_a_field_stands_between_its_own_marks_where_it_is_plain():
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    """Its author copies it, so no quote bounds it: the schema admits 32 letters, digits, spaces, `'` and `-`."""
    admitted = ["Done when", "Owner", "A", "It's A-1", "A" + "b" * 31]
    declared = json.loads((ROOT / "src/tessr/config/schema/tessera-config-15.json").read_text("utf-8"))
    pattern = next(held["name"]["pattern"] for held in objects(declared) if {"name", "value", "cites"} <= held.keys())
    refused = [text for text in (*ODD, *UNSEEN, "Owner:** now **", "A" * 33) if "''" not in text]  # two apostrophes: admitted, not plain
    assert all(re.search(pattern, text) for text in admitted) and not any(re.search(pattern, text) for text in refused)
    assert [errors.label_in_next(text) for text in admitted] == [f"**{text}:**" for text in admitted]
    assert {errors.label_in_next(text) for text in (*ODD, *UNSEEN, "Owner:** now **", "It''s")} == {"the field named above"}


def objects(held: object) -> list[dict]:
    inner = list(held.values()) if isinstance(held, dict) else held if isinstance(held, list) else []
    return [*([held] if isinstance(held, dict) else []), *(each for part in inner for each in objects(part))]


@pytest.mark.parametrize("name", TYPED)
def test_a_helper_of_a_command_gives_one_word_that_a_shell_reads_back(name):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    for text in (*WORDS, *SEVERAL, *ODD, *UNSEEN, f"-{MARK}", f"={MARK}", f"~{MARK}", f"#{MARK}"):
        read_back = [word.removeprefix("--path=").removeprefix("./") if text.startswith("-") else word
                     for word in shlex.split(TYPED[name](text))]
        assert read_back.count(text) == 1, (text, TYPED[name](text))


# -- the source -------------------------------------------------------------------------------------------------------------------------

@pytest.mark.runs_scripts
def test_each_value_of_a_next_in_the_source_passes_through_a_helper():
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    _, count, leaks, seconds = read()
    print(f"{count} places read in {seconds:.1f} s of processor time")
    assert count > 700, f"{count} places: the reader no longer finds where a next is built"
    assert not leaks, f"{len(leaks)} values that no helper of foundation/errors.py wrote:\n" + "\n".join(
        f"{leak}, for the next at {place}" for leak, place in sorted(leaks.items()))


@pytest.mark.runs_scripts
def test_no_exemption_is_left_that_nothing_needs():
    # refs: AC-draft-f3c4e1-1
    sources, *_ = read()
    unused = sorted((sources.exempt | sources.closed) - sources.used)
    assert not unused, unused
