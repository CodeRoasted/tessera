"""The time a TOML file of Tessera takes to read and to judge: in proportion to its bytes, whatever fills it, for the
configuration and for the ignore list (`support.linear`)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from support.linear import FACTOR, JUDGED, ON_LINUX, REGISTRIES, Text, assert_linear, judged_in, numbered, repeated, used_here
from support.world import allocator, local_project
from tessr.citations import ignore
from tessr.config.config import REGISTRIES_FILE, format_context, validate_documents
from tessr.foundation.gitio import Git

IGNORE_FILE = ".tessera/ignore.toml"
COMMENT = "# "


TOML: dict[str, Text] = {
    "keys": numbered("k@ = 1\n"),
    "keys-of-32-parts": numbered("k@" + ".a" * 31 + " = 1\n"),
    "keys-of-one-table": numbered("a.b.k@ = 1\n"),
    "one-key-twice-and-more": repeated("a = 1\n"),
    "a-long-key": repeated("a", " = 1\n"),
    "a-long-quoted-key": repeated("a", '" = 1\n', '"'),
    "tables": numbered("[t@]\na = 1\n"),
    "tables-in-one-table": numbered("[a.b.t@]\n"),
    "arrays-of-tables": repeated("[[a]]\nb = 1\n"),
    "arrays-of-tables-in-the-last": repeated("[[a.b]]\nc = 1\n", start="[[a]]\n"),
    "inline-tables": numbered("k@ = { a = 1, b = 2 }\n"),
    "one-inline-table": numbered("k@ = 1, ", "a = { ", "z = 1 }\n"),
    "one-array": repeated("1, ", "]\n", "a = ["),
    "one-array-on-many-lines": repeated('  "a",\n', "]\n", "a = [\n"),
    "arrays": numbered("k@ = [1, 2, 3]\n"),
    "arrays-32-deep": numbered("k@ = " + "[" * 32 + "]" * 32 + "\n"),
    "an-array-never-closed": repeated("1, ", start="a = ["),
    "strings": numbered('k@ = "a b"\n'),
    "one-string": repeated("a", '"\n', 'a = "'),
    "a-string-of-escapes": repeated("\\n", '"\n', 'a = "'),
    "a-string-never-closed": repeated("a", start='a = "'),
    "a-string-of-many-lines": repeated("a\n", '"""\n', 'a = """\n'),
    "a-string-of-folded-lines": repeated("\\\n  ", '"""\n', 'a = """\n'),
    "a-literal-string": repeated("a", "'\n", "a = '"),
    "quotes-in-a-string-of-many-lines": repeated('""a', '"""\n', 'a = """\n'),
    "comments": repeated("# a\n"),
    "one-comment": repeated("a", "\n", "# "),
    "spaces": repeated(" ", "\n"),
    "empty-lines": repeated("\n"),
}
HEAD = local_project(REGISTRIES)
DECLARED: dict[str, Text] = {
    "registries": numbered('[registries.r@]\nprefix = "R@"\ntitle = "Title @"\ncounter_start = 1\n\n'
                           '[registries.r@.storage]\nkind = "directory"\npath = "docs/r@"\n\n'),
    "excluded-paths": numbered('"docs/a@/**", ', "\n[citations]\nexclude = [", "]\n"),
}
"""What a configuration of a large project holds, in full and valid."""
ITEMS = numbered('[[ignore]]\ncode = "E-LINK-DEAD"\npath = "docs/a@.md"\nreason = "a fixture"\n\n')


@pytest.fixture
def context(world):
    return format_context(Git(world.repo("context")))


def _bytes(text: Text) -> Callable[[int], bytes]:
    return lambda size: text(size).encode("utf-8")


@pytest.mark.parametrize("construct", [*TOML, *DECLARED])
def test_a_configuration_of_four_times_the_bytes_takes_about_four_times_as_long(context, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert_linear(used_here(lambda data: validate_documents({REGISTRIES_FILE: data}, context), HEAD + allocator(""), COMMENT),
                  _bytes({**TOML, **DECLARED}[construct]), judged=FACTOR * JUDGED if construct in DECLARED else 40_000)


@pytest.mark.parametrize("construct", [*TOML, "items"])
def test_an_ignore_list_of_four_times_the_bytes_takes_about_four_times_as_long(context, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert_linear(used_here(lambda data: ignore.read(data, context), mark=COMMENT), _bytes({**TOML, "items": ITEMS}[construct]),
                  judged=40_000)


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    with judged_in(tmp_path_factory.mktemp("config-linear")) as made:
        yield made


@ON_LINUX
@pytest.mark.parametrize("construct", ["keys", "tables", "one-array", "one-string", "comments", "keys-of-one-table"])
@pytest.mark.parametrize("path", [REGISTRIES_FILE, IGNORE_FILE], ids=["configuration", "ignore-list"])
def test_check_of_a_toml_file_of_four_times_the_bytes_takes_about_four_times_as_long(judged, path, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    head = HEAD + allocator("") if path == REGISTRIES_FILE else ""
    with judged.held(path):
        assert_linear(judged.reading(path, head, COMMENT), _bytes(TOML[construct]), judged=40_000)
