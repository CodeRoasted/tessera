"""AC-248: `tessr setup detect --apply` writes the proposed document form and shape through the statement reader
(UGD-2). A line inside a multi-line string is never taken for a table header; the new tables go after the last
statement of the registry's own tables, or at the end of the file for a registry declared by dotted keys; a registry
declared as an inline table is refused `E-CONFIG-LAYOUT` at `registries.<key>` before anything is written, whichever of
its keys the proposal changes; a registry of dotted keys the default branch does not declare gets `check_links` as a
dotted key; no case is `E-ENGINE-INTERNAL`."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.world import allocator, local_project, local_repo_with, write_lf

HEAD = """\
schema = 15

[project]
name = "statements"
"""
RUL = """
[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "directory"
path = "docs/rul"
"""
ADR_STORAGE = '\n[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n'
LOCAL = allocator("")
"""The `[allocator]` table `local_repo_with` writes last."""
DOCUMENT = "# DEC-{n} — Decision {n}\n\n## 1 Context\n\n- D1. Why {n}.\n\n## 2 Decision\n\n- D2. What {n}.\n"
FILES = {**{f"docs/adr/DEC-{n}.md": DOCUMENT.format(n=n) for n in (1, 2, 3)}, "docs/rul/.keep": ""}
PROPOSED = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true

[[registries.adr.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "

[registries.adr.shape]
headings = "closed"

[[registries.adr.shape.sections]]
label = "1"
title = "Context"

[[registries.adr.shape.sections]]
label = "2"
title = "Decision"
"""


def title(second_line: str) -> str:
    """`adr`'s title as a multi-line basic string whose first line ends in a line-ending backslash: one line, read."""
    return f'title = """Architecture \\\n{second_line} decisions"""\n'


def registries_toml(repo: Path) -> str:
    return (repo / ".tessera/registries.toml").read_bytes().decode("utf-8")


def applied(world, registries: str, name: str) -> tuple[Path, str]:
    """A repository declaring `registries`, after `tessr setup detect adr --apply`, which must exit 0; and its
    registries.toml after the apply."""
    repo = local_repo_with(world, FILES, registries=registries, name=name)
    run = world.tessr(repo, "setup", "detect", "adr", "--shape", "--json")
    assert run.code == 0, f"detect --apply refused {name}:\n{run.out}\nregistries.toml:\n{registries}"
    return repo, registries_toml(repo)


def validates(world, repo: Path) -> None:
    run = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert run.code == 0, f"the written declaration does not validate:\n{run.out}\n{registries_toml(repo)}"


def test_ac248_a_title_line_that_reads_as_a_header_is_a_value_and_the_tables_go_after_adrs_own(world):
    own = (HEAD + '\n[registries.adr]\nprefix = "DEC"\n' + title("[registries.zzz]") + "counter_start = 1\n"
           + ADR_STORAGE)
    repo, written = applied(world, own + RUL, "title")
    assert written == local_project(own + PROPOSED + RUL) + LOCAL, (
        f"the tables are not written after adr's own tables and before [registries.rul], every other byte kept:\n"
        f"--- written\n{written}\n--- expected\n{local_project(own + PROPOSED + RUL) + LOCAL}")
    assert tomllib.loads(written)["registries"]["adr"]["title"] == "Architecture [registries.zzz] decisions"
    validates(world, repo)


def test_ac248_a_declared_document_form_is_replaced_and_a_title_naming_its_table_is_kept(world):
    own = (HEAD + '\n[registries.adr]\nprefix = "DEC"\n' + title("[registries.adr.document]") + "counter_start = 1\n"
           + ADR_STORAGE)
    declared = ('\n[registries.adr.document]\nkind = "markdown"\n\n[[registries.adr.document.labels]]\non = "heading"\n'
                'shape = "number"\nsyntax = "{label}. "\nrequired = true\n')
    repo, written = applied(world, own + declared + RUL, "declared")
    assert written == local_project(own + PROPOSED + RUL) + LOCAL, (
        f"the declared document table is not replaced, the title byte-unchanged:\n--- written\n{written}\n"
        f"--- expected\n{local_project(own + PROPOSED + RUL) + LOCAL}")
    validates(world, repo)


def test_ac248_a_registry_of_dotted_keys_gets_its_tables_at_the_end_of_the_file(world):
    dotted = (HEAD + '\n[registries]\nadr.prefix = "DEC"\nadr.' + title("[registries.zzz]") + "adr.counter_start = 1\n"
              + 'adr.storage.kind = "directory"\nadr.storage.path = "docs/adr"\n' + RUL)
    repo, written = applied(world, dotted, "dotted")
    assert written == local_project(dotted) + LOCAL + PROPOSED, (
        f"the tables are not written at the end of the file:\n--- written\n{written}\n"
        f"--- expected\n{local_project(dotted) + LOCAL + PROPOSED}")
    validates(world, repo)


INLINE = ('\n[registries]\nadr = { prefix = "DEC", title = "Decisions", counter_start = 1, '
          'storage = { kind = "directory", path = "docs/adr"%s } }\n')
SECTIONED = {f"docs/adr/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\n## Context\n\nWhy {n}.\n" for n in (1, 2)}
"""Two entries holding one unlabelled section: a shape is proposed, no Document form."""
INLINE_CASES = {
    "file_name": ({"docs/adr/0001-a.md": "# a\n", "docs/adr/0002-b.md": "# b\n"}, ""),
    "exclude": ({"docs/adr/DEC-1.md": "# DEC-1 — One\n", "docs/adr/DEC-2.md": "# DEC-2 — Two\n",
                 "docs/adr/README.md": "# Read me\n"}, ""),
    "document": (FILES, ""),
    "shape": (SECTIONED, ', file_name = "DEC-{n}.md"'),
}
"""Per key the proposal changes, an inline `adr` and the files that make detect propose that key alone (with the shape
for `document`); `check_links` is proposed for a declaration in flight, below."""
LAYOUT = ("E-CONFIG-LAYOUT", ".tessera/registries.toml#registries.adr", "a [registries.<key>] table or dotted keys")


def refused_inline(world, repo: Path) -> None:
    before = registries_toml(repo)
    run = world.tessr(repo, "setup", "detect", "adr", "--shape", "--json")
    error = run.error()
    assert (run.code, error["code"], error["location"], error["expected"]) == (1, *LAYOUT), \
        f"the inline adr is refused at registries.adr, whatever key changes:\n{run.out}"
    assert registries_toml(repo) == before, "a refused apply wrote the configuration"
    assert "E-ENGINE-INTERNAL" not in run.out


@pytest.mark.parametrize("key", sorted(INLINE_CASES))
def test_ac248_a_registry_declared_as_an_inline_table_is_refused_whichever_key_changes(world, key):
    files, storage = INLINE_CASES[key]
    repo = local_repo_with(world, {**files, "docs/rul/.keep": ""}, registries=HEAD + INLINE % storage + RUL,
                           name=f"inline-{key}")
    refused_inline(world, repo)


def test_declare_refuses_registries_written_as_one_inline_table(world):
    # refs: UGD-2.10
    repo = local_repo_with(world, {}, registries=HEAD.replace(
        "[project]", 'registries = { adr = { prefix = "DEC", title = "Decisions", counter_start = 1, '
        'storage = { kind = "directory", path = "docs/adr" } } }\n\n[project]'))
    (repo / "docs/rfc").mkdir(parents=True)
    write_lf(repo / "docs/rfc/RFC-1.md", "# RFC-1 — One\n")
    before = registries_toml(repo)
    refused = world.tessr(repo, "setup", "declare", "docs/rfc", "--key", "rfc", "--prefix", "RFC", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-CONFIG-LAYOUT"), refused.out
    assert registries_toml(repo) == before


DEAD_LINKED = "# DEC-1 — One\n\nSee [the draft](draft.md).\n"
"""A document whose link C5 would refuse, so `detect` writes `check_links = false` for its registry (ADR-26.2.21)."""


def test_ac248_an_inline_registry_in_flight_is_refused_its_check_links(world):
    repo = local_repo_with(world, {"docs/rul/.keep": ""}, registries=HEAD + RUL, name="inline-check-links")
    world.write_config(repo, HEAD + INLINE % ', file_name = "DEC-{n}.md"' + RUL, remote="")
    (repo / "docs/adr").mkdir()
    write_lf(repo / "docs/adr/DEC-1.md", DEAD_LINKED)
    refused_inline(world, repo)


def test_ac248_a_dotted_registry_in_flight_gets_check_links_as_a_dotted_key(world):
    dotted = (HEAD + '\n[registries]\nadr.prefix = "DEC"\nadr.title = "Decisions"\nadr.counter_start = 1\n'
              'adr.storage.kind = "directory"\nadr.storage.path = "docs/adr"\n' + RUL)
    repo = local_repo_with(world, {"docs/rul/.keep": ""}, registries=HEAD + RUL, name="dotted-check-links")
    world.write_config(repo, dotted, remote="")
    (repo / "docs/adr").mkdir()
    write_lf(repo / "docs/adr/DEC-1.md", DEAD_LINKED)
    run = world.tessr(repo, "setup", "detect", "adr", "--shape", "--json")
    assert run.code == 0, run.out
    expected = dotted.replace('adr.storage.path = "docs/adr"\n', 'adr.storage.path = "docs/adr"\nadr.check_links = false\n')
    assert registries_toml(repo) == local_project(expected) + LOCAL, \
        f"check_links is not written as a dotted key after adr's last one:\n{registries_toml(repo)}"
    validates(world, repo)


def test_ac248_move_on_an_inline_registry_is_refused_at_its_key(world):
    files = {f"docs/adr/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n" for n in (1, 2)}
    repo = local_repo_with(world, {**files, "docs/rul/.keep": ""}, registries=HEAD + INLINE % "" + RUL,
                           name="inline-move")
    before = (registries_toml(repo), world.git(repo, "status", "--porcelain"))
    run = world.tessr(repo, "registry", "move", "adr", "--template", "{n:04}-{title}.md", "--plan", "--json")
    error = run.error()
    assert (run.code, error["code"], error["location"]) == (1, *LAYOUT[:2]), run.out
    assert (registries_toml(repo), world.git(repo, "status", "--porcelain")) == before, "a refused move wrote"
