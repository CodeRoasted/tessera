"""One hostile text in every position of a configuration, a key, a value or a table's name: no word of it stands in a `next:`
outside a quoted operand (ADR-26.2.24.14). The validator is asked in this process, where a case costs a millisecond."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

import pytest

from support.strangers import HOSTILE, KINDS, MARK, ORDER, WRITTEN, is_plain, loose
from tessr.citations import ignore
from tessr.config.config import REGISTRIES_FILE, format_context, validate_documents
from tessr.foundation.gitio import Git

CONFIGURATION = """\
schema = 15

[project]
name = "acme"
default_branch = "main"

[allocator]
remote = ""

[policy]
adopt_on_commit = true

[identity]
baseline = "0123456789012345678901234567890123456789"

[citations]
exclude = ["old/**"]
history = ["CHANGELOG.md"]
debt = ["notes.md"]

[links]
untracked = ["build/**"]

[mcp]
clients = ["one"]

[scopes.aa]
url = "https://example.invalid/aa.git"

[global]
key = "names"
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n}-{title}.md"
exclude = ["docs/dec/draft-*.md"]

[registries.dec.reused]
3 = "0123456789012345678901234567890123456789"

[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.dec.shape]
enforce = "all"
section_max_bytes = 2000

[[registries.dec.shape.sections]]
title = "Why"

[[registries.dec.shape.fields]]
name = "Status"
value = "enum"
values = ["open", "closed"]

[registries.jobs]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.jobs.storage]
kind = "file"
path = "docs/tasks.md"

[registries.jobs.rows]
on = "heading"
level = 2
"""
IGNORED = """\
schema = 1

[[ignore]]
code = "E-CITE-UNKNOWN"
path = "notes.md"
address = "DEC-9"
count = 2
reason = "an example"
"""


def positions(text: str, hostile: str) -> Iterator[tuple[str, str]]:
    """`text` with `hostile` put in one position, for each: as a value, in a list, as a key, as each part of a table's name, as
    a key and as a table that no schema knows. With each, the position."""
    written, lines = json.dumps(hostile), text.split("\n")
    for at, line in enumerate(lines):
        def put(*new: str, at: int = at) -> str:
            return "\n".join([*lines[:at], *new, *lines[at + 1:]])

        if match := re.fullmatch(r"(\S+) = (.*)", line):
            yield f"{at + 1}: value", put(f"{match[1]} = {written}")
            yield f"{at + 1}: list", put(f"{match[1]} = [{written}]")
            yield f"{at + 1}: table", put(f"{match[1]} = {{ {written} = {written} }}")
            yield f"{at + 1}: key", put(f"{written} = {match[2]}")
            for kind, value in (("list", "[1]"), ("table", "{ a = 1 }"), ("number", "1"), ("text", '"a b"')):
                yield f"{at + 1}: key of another {kind}", put(line, f"{written} = {value}")
        elif match := re.fullmatch(r"(\[+)(.*?)(\]+)", line):
            yield f"{at + 1}: unknown key", put(line, f"{written} = 1")
            parts = match[2].split(".")
            for place in range(len(parts)):
                named = ".".join([*parts[:place], written, *parts[place + 1:]])
                yield f"{at + 1}: part {place}", put(f"{match[1]}{named}{match[3]}")
                whole = "\n".join(re.sub(rf"^(\[+{re.escape('.'.join(parts[:place]) + '.' if place else '')}){re.escape(parts[place])}"
                                         r"(?=[.\]])", lambda found: found[1] + written, each) for each in lines)
                yield f"{at + 1}: part {place}, everywhere", whole
    named = text.replace('key = "names"', f"key = {written}")
    yield "one key in two places", named.replace('value = "enum"\nvalues = ["open", "closed"]', f'value = "text"\ncites = [{written}]')
    yield "an unknown key at the top", f"{written} = 1\n{text}"
    yield "an unknown table", f"{text}\n[{written}]\na = 1\n"


@pytest.fixture
def context(world):
    return format_context(Git(world.repo("clone")))


def test_the_hostile_texts_are_none_of_them_plain_and_the_judge_sees_one_that_is_loose():
    # refs: AC-draft-f3c4e1-1
    assert not any(is_plain(text) for text in HOSTILE) and is_plain(ORDER)
    assert loose(f"write one of a, {ORDER}") and loose(f"write one of a, '{ORDER}'") and not loose(f'write one of a, "{ORDER}"')
    assert all(map(loose, (f"remove {MARK} from it", f'if you meant "{MARK}; {MARK}": tessr fix', f'tessr brief "{MARK}" {MARK}',
                           f'tessr brief "{MARK}\\" {MARK}"', f'tessr brief "$({MARK})"', f"set a = {json.dumps(HOSTILE[1])}")))
    assert not any(map(loose, ("tessr check", f'tessr brief "{MARK} {MARK}"', f"if so: tessr adopt 'a{MARK}$b' --plan; if not: stop",
                               f"git add 'x' '{MARK}`' && git commit",
                               f'tessr brief A-1 if so; or tessr brief "{MARK} {MARK}" if not')))


@pytest.mark.parametrize("hostile", WRITTEN, ids=KINDS)
def test_no_word_of_a_text_in_a_configuration_is_a_word_of_a_next(context, hostile):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    assert validate_documents({REGISTRIES_FILE: CONFIGURATION.encode("utf-8")}, context)[1] == [], "the configuration is one that is accepted"
    wrong, asked, held = [], 0, 0
    for place, text in positions(CONFIGURATION, hostile):
        try:
            _, found = validate_documents({REGISTRIES_FILE: text.encode("utf-8")}, context)
        except TypeError:  # the test below
            continue
        asked, held = asked + 1, held + len(found)
        wrong += [(place, each.location, each.next) for each in found if loose(each.next)]
    for place, text in positions(IGNORED, hostile):
        _, found = ignore.read(text.encode("utf-8"), context)
        asked, held = asked + 1, held + len(found)
        wrong += [(place, each.location, each.next) for each in found if loose(each.next)]
    assert asked > 300 and held > 300, (asked, held)
    assert not wrong, f"{len(wrong)} of {held}: " + "\n".join(map(repr, wrong[:12]))


def test_a_value_of_another_kind_in_any_position_is_a_defect_and_stops_no_reading(context):
    # refs: UGD-20.2
    """A list or a table in the place of a text or a number, as any pull request can write it."""
    stopped, unsaid = [], []
    for place, text in positions(CONFIGURATION, "one"):
        if not place.endswith((": list", ": table")):
            continue
        try:
            found = validate_documents({REGISTRIES_FILE: text.encode("utf-8")}, context)[1]
        except Exception as failure:  # whatever it is, `check` would answer nothing about the configuration
            stopped.append((CONFIGURATION.split("\n")[int(place.partition(":")[0]) - 1], place, repr(failure)))
        else:
            unsaid += [place] if not found and place.endswith(": table") else []
    assert not stopped, f"{len(stopped)}: {stopped}"
    assert not unsaid, unsaid
