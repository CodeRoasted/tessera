"""UG-15.3: a storage `exclude` pattern is a git wildmatch pattern relative to the storage path, matched with
WM_PATHNAME. The oracle is git itself: each pattern is matched by `tessr.config.wildmatch` and by `git ls-files` under
the `glob` pathspec magic (wildmatch with WM_PATHNAME, the whole path) over one tree, and the two match sets must be
equal. The tree is git's index alone, each path an entry of the empty blob and no file written, and git matches it
case-sensitively (`core.ignorecase` false), so `A.md` beside `a.md` is two paths on a filesystem that folds case too. Every path is a file at the tree's root or one directory deep, and no pattern can match a directory's name, so
git's leading-directory match of a pathspec never answers for wildmatch. Each pattern matches some path and misses
some, so an equality can never hold by both sides matching nothing.

Determinism: a fixed tree, fixed patterns, one git process per pattern, no clock."""

from __future__ import annotations

import os

import pytest

from tessr.config import wildmatch

PATHS = ("1.md", "7.md", "a.md", "b.md", "c.md", "d.md", "A.md", "Z.md", "-.md", "].md", "!.md", "^.md",
         "ax", "bx", "Bx", "1x", "-x", "]x", "zx", "q/y", "qay", "qby", "q-y")
"""The tree: names of one character before `.md`, two-character names, and `q/y` beside `q?y` names, so a bracket
expression offered `/` is judged."""

PATTERNS = (
    "[[:digit:]].md", "[[:alpha:]].md", "[[:upper:]]*", "[[:lower:][:digit:]]x", "[[:punct:]].md",
    "[[:alnum:]]x", "[[:xdigit:]].md",
    "[a-c].md", "[!a-c].md", "[^a-c].md", "[a-cA-Z]x", "[0-9a]*",
    "[]a].md", "[a-].md", "[\\]]x", "[a\\-z]x", "[a-\\c].md", "[\\!].md",
    "q[!a]y", "q[^b]y", "q[a-z/]y", "q[[:punct:]]y",
)


ESCAPED = frozenset(pattern for pattern in PATTERNS if "\\" in pattern)
"""The patterns that escape with a backslash: Git for Windows reads `\\` in a pathspec as a directory separator, so
there `git ls-files` cannot be their oracle."""


def git_matches(world, repo, pattern: str) -> set[str]:
    listed = world.git(repo, "-c", "core.ignorecase=false", "ls-files", "-z", "--", f":(glob){pattern}")
    return {path for path in listed.split("\0") if path}


@pytest.fixture
def tree(world):
    repo = world.repo("wildmatch")
    empty = world.git(repo, "hash-object", "-w", "--", os.devnull)
    world.git(repo, "update-index", "--add", *(argument for path in PATHS
                                                    for argument in ("--cacheinfo", f"100644,{empty},{path}")))
    return world, repo


@pytest.mark.parametrize("pattern", [pytest.param(pattern, marks=pytest.mark.skipif(
    os.name == "nt" and pattern in ESCAPED, reason="Git for Windows reads a backslash in a pathspec as a directory "
                                                   "separator, so its ls-files cannot judge a backslash escape"))
                                     for pattern in PATTERNS])
def test_ug2_5_a_bracket_expression_matches_as_git_wildmatch_does(tree, pattern):
    world, repo = tree
    expected = git_matches(world, repo, pattern)
    assert expected and expected != set(PATHS), f"{pattern!r} judges nothing: git matches {sorted(expected)}"
    assert wildmatch.check(pattern) is None, f"{pattern!r} refused: {wildmatch.check(pattern)}"
    found = {path for path in PATHS if wildmatch.matches(pattern, path)}
    assert found == expected, f"{pattern!r}: wildmatch {sorted(found)}, git {sorted(expected)}"


@pytest.mark.parametrize("pattern", ["[", "docs/[", "[!", "[^", "[a-", "[[:alpha:]", "[[:bogus:]]", "x\\"])
def test_ug2_5_an_unbalanced_or_unknown_bracket_is_refused_never_raised(pattern):
    """A pattern that ends inside a bracket expression, names a class POSIX has not, or ends in a backslash is a
    defect `check` names; it never raises, whatever character it ends on."""
    assert wildmatch.check(pattern) == "an unbalanced bracket expression or a trailing backslash", pattern
