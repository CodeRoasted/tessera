"""`tessr registry move` rewrites the declarations through the configuration's one editor (UG-16.2, *How the declaration is
rewritten*): a registry's storage table in each of its three layouts, `citations.exclude` one element at a time, every
other byte kept; a layout the editor does not write is `E-CONFIG-LAYOUT`, from `move`, `detect --apply` and a
registries.toml flag alike, with nothing written."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import allocator, local_project, local_repo_with, write_lf

REGISTRIES = """\
schema = 14
{citations}
[project]
name = "declarations"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
"""
"""The configuration up to `dec`'s own keys: a storage layout follows it, then the `[allocator]` table."""
ARRAY = 'exclude = [\n  "drafts/**",  # not yet entries\n]\n'
FILES = {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "docs/dec/DEC-2.md": "# DEC-2 — Two\n"}
TEMPLATE = "{n:04}-{title}.md"
INLINE = "storage = { kind = \"directory\", path = 'docs/dec' }\n"
LOCAL = allocator("")

LAYOUTS = [
    pytest.param(INLINE,
                 'storage = { kind = "directory", path = "docs/decisions", file_name = "{n:04}-{title}.md" }\n',
                 id="inline table"),
    pytest.param("\n[registries.dec.storage]\nkind = \"directory\"\npath = 'docs/dec'  # where they live\n" + ARRAY,
                 '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/decisions"  # where they live\n' + ARRAY
                 + 'file_name = "{n:04}-{title}.md"\n',
                 id="its own table"),
    pytest.param("storage.kind = \"directory\"\nstorage.path = 'docs/dec'\n" + ARRAY.replace("exclude", "storage.exclude"),
                 'storage.kind = "directory"\nstorage.path = "docs/decisions"\n'
                 + ARRAY.replace("exclude", "storage.exclude") + 'storage.file_name = "{n:04}-{title}.md"\n',
                 id="dotted keys"),
]


def repo_with(world, storage: str, citations: str = "") -> Path:
    return local_repo_with(world, FILES, REGISTRIES.format(citations=citations) + storage, adopt=("docs/dec",))


def configuration_of(repo: Path) -> str:
    return (repo / ".tessera/registries.toml").read_text("utf-8")


@pytest.mark.parametrize(("declared", "expected"), LAYOUTS)
def test_move_rewrites_the_storage_entry_in_its_layout(world, declared, expected):
    repo = repo_with(world, declared)
    moved = world.tessr(repo, "registry", "move", "dec", "--path", "docs/decisions", "--template", TEMPLATE, "--json")
    assert moved.code == 0, f"move --path --template under this layout: exit {moved.code}\n{moved.out}{moved.err}"
    wanted = local_project(REGISTRIES.format(citations="") + expected) + LOCAL
    assert configuration_of(repo) == wanted, f"expected registries.toml:\n{wanted}\nwritten:\n{configuration_of(repo)}"
    assert sorted(path.name for path in (repo / "docs/decisions").iterdir()) == ["0001-one.md", "0002-two.md"]


EXCLUDES = [
    pytest.param("\n[citations]\nexclude = ['docs/dec/notes/*', \"else/**\"]\n",
                 '\n[citations]\nexclude = ["docs/decisions/notes/*", "else/**"]\n', id="a literal-string pattern"),
    pytest.param('\n[citations]\nexclude = [\n  "docs/dec/raw/**",  # "docs/dec/raw/**" is generated output\n'
                 '  "other/**",\n]\n',
                 '\n[citations]\nexclude = [\n  "docs/decisions/raw/**",  # "docs/dec/raw/**" is generated output\n'
                 '  "other/**",\n]\n', id="a multi-line list whose comment spells the pattern"),
    pytest.param('citations.exclude = ["docs/dec/raw/**"]\n', 'citations.exclude = ["docs/decisions/raw/**"]\n',
                 id="a dotted line"),
    pytest.param('citations = { exclude = ["docs/dec/raw/**", "other/**"] }\n',
                 'citations = { exclude = ["docs/decisions/raw/**", "other/**"] }\n', id="an inline table"),
]


@pytest.mark.parametrize(("declared", "expected"), EXCLUDES)
def test_move_path_rewrites_each_exclude_pattern_alone(world, declared, expected):
    repo = repo_with(world, INLINE, declared)
    moved = world.tessr(repo, "registry", "move", "dec", "--path", "docs/decisions", "--json")
    assert moved.code == 0, f"move --path: exit {moved.code}\n{moved.out}{moved.err}"
    wanted = local_project(REGISTRIES.format(citations=expected)
                           + 'storage = { kind = "directory", path = "docs/decisions" }\n') + LOCAL
    written = configuration_of(repo)
    assert written == wanted, f"expected registries.toml:\n{wanted}\nwritten:\n{written}"


DETECTED = [
    pytest.param('\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n' + ARRAY,
                 '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n' + ARRAY
                 + 'file_name = "{n:04}-{title}.md"\n', id="its own table"),
    pytest.param('storage.kind = "directory"\nstorage.path = "docs/dec"\n' + ARRAY.replace("exclude", "storage.exclude"),
                 'storage.kind = "directory"\nstorage.path = "docs/dec"\n'
                 + ARRAY.replace("exclude", "storage.exclude") + 'storage.file_name = "{n:04}-{title}.md"\n',
                 id="dotted keys"),
]


@pytest.mark.parametrize(("declared", "expected"), DETECTED)
def test_detect_apply_adds_file_name_after_a_multi_line_exclude(world, declared, expected):
    repo = local_repo_with(world, {"docs/dec/0001-a.md": "# a\n", "docs/dec/0002-b.md": "# b\n"},
                           REGISTRIES.format(citations="") + declared)
    applied = world.tessr(repo, "setup", "detect", "--json")
    assert applied.code == 0, f"detect --apply: exit {applied.code}\n{applied.out}{applied.err}"
    wanted = local_project(REGISTRIES.format(citations="") + expected) + LOCAL
    assert configuration_of(repo) == wanted, f"expected registries.toml:\n{wanted}\nwritten:\n{configuration_of(repo)}"


INLINE_REGISTRY = REGISTRIES.format(citations="").replace(
    '[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n',
    '[registries]\ndec = { prefix = "DEC", title = "Decisions", counter_start = 1, '
    'storage = { kind = "directory", path = "docs/dec" } }\n')


def test_a_layout_the_editor_does_not_write_is_refused_with_nothing_written(world):
    repo = local_repo_with(world, FILES, INLINE_REGISTRY, adopt=("docs/dec",))
    status = world.git(repo, "status", "--porcelain")
    for argv in (("registry", "move", "dec", "--path", "docs/decisions", "--json"),
                 ("registry", "move", "dec", "--template", TEMPLATE, "--json")):
        refused = world.tessr(repo, *argv)
        assert (refused.code, refused.error()["code"]) == (1, "E-CONFIG-LAYOUT"), (argv, refused.out)
        assert (refused.error()["location"], refused.error()["expected"]) == (
            ".tessera/registries.toml#registries.dec", "a [registries.<key>] table or dotted keys"), \
            f"move refuses an inline registry at its key, as detect does (UG-16.2, AC-248): {refused.out}"
        assert world.git(repo, "status", "--porcelain") == status, f"{argv} wrote"
    detected = local_repo_with(world, {"docs/dec/0001-a.md": "# a\n"}, INLINE_REGISTRY, name="detected")
    status = world.git(detected, "status", "--porcelain")
    refused = world.tessr(detected, "setup", "detect", "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
        1, "E-CONFIG-LAYOUT", ".tessera/registries.toml#registries.dec"), refused.out
    assert world.git(detected, "status", "--porcelain") == status, "detect --apply wrote"


def test_a_flag_on_a_registry_declared_in_dotted_keys_is_a_dotted_key_after_its_last_one(world):
    """`detect --apply` proposes `check_links = false` for a registry the default branch does not declare, a document of
    which holds a link C5 would refuse (UGD-2, ADR-26.2.21); a registry declared in dotted keys gets it as a dotted key
    after its last one (AC-248), its inline storage kept."""
    dotted = REGISTRIES.format(citations="").replace(
        '[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n',
        '[registries]\ndec.prefix = "DEC"\ndec.title = "Decisions"\ndec.counter_start = 1\n'
        'dec.storage = { kind = "directory", path = "docs/dec" }\n')
    repo = world.repo("flag")
    world.write_config(repo, dotted, remote="")
    (repo / "docs/dec").mkdir(parents=True)
    write_lf(repo / "docs/dec/DEC-1.md", "# DEC-1 — One\n\nSee [the draft](draft.md).\n")
    before = configuration_of(repo)
    applied = world.tessr(repo, "setup", "detect", "--json")
    assert applied.code == 0, applied.out
    storage = 'dec.storage = { kind = "directory", path = "docs/dec" }\n'
    expected = before.replace(storage, storage + "dec.check_links = false\n")
    assert configuration_of(repo) == expected, f"expected:\n{expected}\nwritten:\n{configuration_of(repo)}"
