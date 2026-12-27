"""Each refused argument of `tessr adopt` says once, at its own place, why it is refused and what to do about it: the
reason and the `next:` are true of that file, and follow the number that its name states."""

from __future__ import annotations

import pytest

from support.world import local_repo_with, write_lf

HEAD = """\
schema = 15

[project]
name = "words"
"""


def directory(key: str, prefix: str, more: str = "") -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n{more}')


NAMED = HEAD + directory("dec", "DEC", 'file_name = "{n:03}-{title}.md"\ncandidates = "named"\nexclude = ["old/**"]\n') \
    + directory("run", "RUN", 'file_name = "{n:03}.md"\ncandidates = "named"\n')
FILES = {"docs/dec/001-one.md": "# One\n", "docs/dec/old/002-two.md": "# Two\n", "docs/dec/figure.txt": "a figure\n",
         "docs/dec/README.md": "# Read me\n", "notes/a.md": "# A\n",
         "docs/dec/DEC-12-cache.md": "# Cache\n", "docs/dec/DEC-7-queue.md": "# Queue\n",
         "docs/dec/DEC-1-again.md": "# Again\n", "docs/dec/DEC-0-none.md": "# None\n",
         "docs/dec/DEC-018.md": "# No title\n", "docs/run/RUN-1.md": "# Run\n"}
DECLARED = "adopt a file of a declared registry, or declare the registry first"
KEYED = "declare the registry first, its key permanent and its prefix taken for good once its ledger exists: "


def refused(world, repo, *arguments: str) -> list[tuple[str, str, str]]:
    """Each refusal's place, its reason and its `next:`, all `E-ADOPT-OUTSIDE`."""
    result = world.tessr(repo, "adopt", *arguments, "--json")
    assert result.code == 1, result.out + result.err
    assert {error["code"] for error in result.error()} == {"E-ADOPT-OUTSIDE"}, result.out
    return [(error["location"], error["message"].removeprefix("the path is not a candidate document "), error["next"])
            for error in result.error()]


def test_ac25_each_argument_that_is_no_candidate_is_refused_once_with_its_own_reason(world):
    # refs: AC-25
    repo = local_repo_with(world, FILES, NAMED)
    folder = "(a directory outside every registry)"
    assert refused(world, repo, ".", ".tessera", "docs/dec/figure.txt", "docs/dec/old/002-two.md", "notes",
                   "notes/a.md") == [
        (".", folder, KEYED + "tessr setup declare . --key <key> --prefix <PREFIX>"),
        (".tessera", folder, DECLARED),
        ("docs/dec/figure.txt", "(not a markdown candidate)", DECLARED),
        ("docs/dec/old/002-two.md", "(excluded by registries.dec.storage.exclude)",
         "remove its pattern from registries.dec.storage.exclude, and land that change, to adopt it"),
        ("notes", folder, KEYED + "tessr setup declare notes --key notes --prefix NOTES"),
        ("notes/a.md", "(outside every registry)", DECLARED)]


def test_ac465_the_rename_of_an_unnamed_file_keeps_the_number_its_name_states_whatever_its_digits(world):
    # refs: AC-465
    """`DEC-12-cache.md` states 12, never 2; `RUN-1.md` states 1 and its template holds no title; `DEC-018.md` lacks the
    title its template asks for;
    `DEC-0-none.md` states no number, so no check asks for its rename."""
    repo = local_repo_with(world, FILES, NAMED)
    unnamed = "(registry {} holds only the files its template, {}, names)"
    dec, run = unnamed.format("dec", "{n:03}-{title}.md"), unnamed.format("run", "{n:03}.md")
    assert refused(world, repo, "docs/dec/DEC-018.md", "docs/dec/DEC-12-cache.md", "docs/run/RUN-1.md") == [
        ("docs/dec/DEC-018.md", dec, "rename it as {n:03}-{title}.md names a record, then adopt it there: git mv "
         "docs/dec/DEC-018.md <new path> && tessr adopt <new path> --plan"),
        ("docs/dec/DEC-12-cache.md", dec, "to adopt it as DEC-12, the number its name states: git mv "
         "docs/dec/DEC-12-cache.md docs/dec/012-cache.md && tessr adopt docs/dec/012-cache.md --plan"),
        ("docs/run/RUN-1.md", run, "to adopt it as RUN-1, the number its name states: git mv docs/run/RUN-1.md "
         "docs/run/001.md && tessr adopt docs/run/001.md --plan")]
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert sorted(error["location"] for error in judged if error["code"] == "E-FORM-NAME") == [
        "docs/dec/DEC-018.md", "docs/dec/DEC-1-again.md", "docs/dec/DEC-12-cache.md", "docs/dec/DEC-7-queue.md",
        "docs/run/RUN-1.md"], judged


ROWS = HEAD + """
[registries.rul]
prefix = "LAW"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rul.md"

[registries.rul.rows]
on = "heading"
level = 2
"""
RULINGS = "# Rulings\n\n## LAW-1 — First\n\nText.\n\n## Second\n\nText.\n"
KEEP = "change the row's id, or adopt it without one"


def row_refusals(world, repo, argument: str) -> list[tuple[str, str, str, str]]:
    result = world.tessr(repo, "adopt", argument, "--json")
    assert result.code == 1, result.out + result.err
    errors = result.error() if isinstance(result.error(), list) else [result.error()]
    return [(error["code"], error["location"], error["found"], error["next"]) for error in errors]


def test_ac25_a_refused_row_is_named_once_at_its_line_with_the_act_a_row_takes(world):
    # refs: AC-25
    repo = local_repo_with(world, {"docs/rul.md": RULINGS}, ROWS, adopt=("docs/rul.md",))
    assert row_refusals(world, repo, "docs/rul.md#LAW-1") == [
        ("E-ADOPT-KNOWN", "docs/rul.md#LAW-1", "LAW-1 (bound)", "nothing to adopt: the row is LAW-1; if it is another "
         "entry, change its key and adopt the row under its new key")]
    write_lf(repo / "docs/rul.md", RULINGS + "\n## LAW-2 — Third\n\nIt states the number of Second.\n")
    assert row_refusals(world, repo, "docs/rul.md") == [
        ("E-ADOPT-NUMBER-TAKEN", "docs/rul.md:11:4", "LAW-2 recorded at #second (active)", KEEP)]
    write_lf(repo / "docs/rul.md", RULINGS + "\n## Twin\n\n## Pair\n\n## Twin\n\n## Pair\n")
    twin, pair = "key twin at lines 11, 15", "key pair at lines 13, 17"
    act = "change the key of one of the rows (its heading or its key cell)"
    assert sorted(row_refusals(world, repo, "docs/rul.md")) == [
        ("E-ADOPT-DUPLICATE", f"docs/rul.md:{line}:4", found, act)
        for line, found in ((11, twin), (13, pair), (15, twin), (17, pair))]


@pytest.mark.parametrize("template, repeated", [
    ("{n:03}-{title}.md", "{n:03}-{title}.md"), ("{n:03} - {title}.md", '"{n:03} - {title}.md"'),
    ("{n:03}; {title}.md", None), ("{n:03}={title}.md", None), ("{n:03} \u2014 {title}.md", None),
], ids=["plain", "a-space", "semicolon", "equals", "dash"])
def test_a_template_stands_in_a_next_where_it_is_plain_and_else_above_it(world, template, repeated):
    # refs: ADR-26.2.24.14, AC-465
    """What stands between the fields of a template is a text as any other, with a letter or with none."""
    repo = local_repo_with(world, {"docs/dec/DEC-018.md": "# No title\n", "docs/dec/DEC-019.md": "# Nor here\n"},
                           HEAD + directory("dec", "DEC", f'file_name = "{template}"\ncandidates = "named"\n'))
    named = repeated if repeated is not None else "its registry's file_name"
    found = refused(world, repo, "docs/dec/DEC-018.md", "docs/dec/DEC-019.md")
    for _, reason, step in found:
        assert template in reason, reason
        assert step.startswith(f"rename it as {named} names a record, then adopt it there: git mv "), step
    assert len(found) == 2, found
