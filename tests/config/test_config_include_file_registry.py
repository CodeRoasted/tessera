"""What the configuration's rules say of a directory Registry whose `include` lists a file another Registry holds.

Each configuration declares two registries: `notes`, a directory Registry that takes the files its template names and
those its `include` lists, and a File registry of heading rows. One table is written before the other, and one key
sorts before the other, in both orders. The schema takes no pattern in `include`, so a listed path is the only way it
reaches a file. The same is asked of a Declaring file of the Global registry and of a file another
directory Registry holds."""

from __future__ import annotations

import pytest

from support.world import EXAMPLE_REGISTRIES

HEAD = EXAMPLE_REGISTRIES.split("[project]")[0] + '[project]\nname = "listed"\n'
SEMANTIC = "E-CONFIG-SEMANTIC"


def directory(path: str, include: tuple[str, ...], more: str = 'candidates = "named"\n') -> str:
    listed = f"include = [{', '.join(f'{item!r}' for item in include)}]\n".replace("'", '"') if include else ""
    return ('\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n[registries.notes.storage]\n'
            f'kind = "directory"\npath = "{path}"\n{more}{listed}')


def rows(path: str, key: str = "rulings") -> str:
    return (f'\n[registries.{key}]\nprefix = "RUL"\ntitle = "Rulings"\ncounter_start = 1\n\n[registries.{key}.storage]\n'
            f'kind = "file"\npath = "{path}"\n\n[registries.{key}.rows]\non = "heading"\nlevel = 2\n')


def committed(world, *tables: str):
    repo = world.repo("repo")
    world.write_config(repo, HEAD + "".join(tables), remote="")
    world.commit_all(repo)
    return repo


def findings(result) -> list[dict]:
    refused = result.json().get("error", [])
    return refused if isinstance(refused, list) else [refused]


def entry(index: int) -> str:
    return f".tessera/registries.toml#registries.notes.storage.include[{index}]"


def names(path: str) -> str:
    return (f'\n[global]\nkey = "lexicon"\nprefix = "WORD"\ntitle = "Names"\nfiles = ["docs/other.md", "{path}"]\n\n'
            '[global.rows]\non = "table"\ncolumn = "Name"\n')


LISTED = [
    pytest.param("docs", ("rulings.md",), "docs/rulings.md", id="beside the entries"),
    pytest.param("docs", ("log/rulings.md",), "docs/log/rulings.md", id="in a folder below"),
    pytest.param(".", ("docs/rulings.md",), "docs/rulings.md", id="from the repository root"),
    pytest.param("docs", ("roadmap.md", "rulings.md"), "docs/rulings.md", id="second of the list"),
    pytest.param("docs", ("Rulings.md",), "docs/rulings.md", id="in another case"),
    pytest.param("docs", ("rulings.md",), "Docs/rulings.md", id="its folder in another case"),
]


@pytest.mark.parametrize("order", ["directory-first", "file-first"])
@pytest.mark.parametrize("key", ["a-rulings", "rulings"])
@pytest.mark.parametrize("path, include, file", LISTED)
def test_a_listed_path_that_is_a_file_registrys_file_is_refused(world, path, include, file, key, order):
    # refs: AC-541, UGD-15.8
    """One defect, one refusal, whichever table is written first and whichever key sorts first."""
    tables = [directory(path, include), rows(file, key)]
    repo = committed(world, *(tables if order == "directory-first" else reversed(tables)))
    result = world.tessr(repo, "setup", "validate", "--json")
    found = findings(result)
    assert [item["code"] for item in found] == [SEMANTIC], f"exit {result.code}: {result.out}"
    assert result.code == 1 and found[0]["location"] == entry(len(include) - 1), found
    assert "include" in found[0]["next"], found


@pytest.mark.parametrize("path, include, file", [
    pytest.param("docs", ("names.md",), "docs/names.md", id="beside the entries"),
    pytest.param(".", ("roadmap.md", "docs/names.md"), "docs/names.md", id="from the repository root"),
    pytest.param("docs", ("Names.md",), "docs/names.md", id="in another case"),
])
def test_a_listed_path_that_is_a_file_of_the_global_registry_is_refused(world, path, include, file):
    # refs: AC-541, UGD-15.8
    result = world.tessr(committed(world, directory(path, include), names(file)), "setup", "validate", "--json")
    found = findings(result)
    assert [item["code"] for item in found] == [SEMANTIC], f"exit {result.code}: {result.out}"
    assert result.code == 1 and found[0]["location"] == entry(len(include) - 1), found
    assert "include" in found[0]["next"], found


def test_every_command_refuses_a_default_branch_that_lists_a_file_registrys_file(world):
    # refs: AC-541, UGD-15.8
    repo = committed(world, directory("docs", ("rulings.md",)), rows("docs/rulings.md"))
    judged = world.tessr(repo, "check", "--json")
    assert [item["code"] for item in judged.json()["errors"]] == [SEMANTIC] and judged.code == 1, judged.out
    refused = world.tessr(repo, "mint", "rulings", "A first rule", "--json")
    assert refused.code != 0 and [item["code"] for item in findings(refused)] == [SEMANTIC], refused.out


def another(path: str, more: str = "") -> str:
    """A second directory Registry, whose key sorts after the first's."""
    return directory(path, (), more).replace("registries.notes", "registries.specs").replace("NOTE", "SPEC")


@pytest.mark.parametrize("order", ["listing-first", "holding-first"])
@pytest.mark.parametrize("path, include, other", [
    pytest.param("docs", ("specs/SPEC-1.md",), another("docs/specs"), id="held by its folder"),
    pytest.param("docs", ("specs/plan.md",), another("docs/specs"), id="held by its folder whatever its name"),
    pytest.param("docs", ("a.md", "Specs/deep/SPEC-1.md"), another("docs/specs"), id="in another case, deeper"),
    pytest.param("docs", ("specs/SPEC-1.md",), another("docs/specs", 'candidates = "named"\n'),
                 id="held by its template"),
    pytest.param("docs", ("specs/plan.md",),
                 another("docs/specs", 'candidates = "named"\ninclude = ["plan.md"]\n'), id="held by its own include"),
])
def test_a_listed_path_that_another_directory_registry_holds_is_refused(world, path, include, other, order):
    # refs: AC-541, UGD-15.8
    """A file that both list is one defect or two, one at each entry: what is asked is that the entry of `notes`, or
    that of the other, is refused and nothing else is."""
    tables = [directory(path, include), other]
    repo = committed(world, *(tables if order == "listing-first" else reversed(tables)))
    result = world.tessr(repo, "setup", "validate", "--json")
    found = findings(result)
    places = {item["location"] for item in found}
    allowed = {entry(len(include) - 1)}
    if "include" in other:
        allowed.add(entry(0).replace("registries.notes", "registries.specs"))
    assert result.code == 1 and places and places <= allowed, f"exit {result.code}: {result.out}"
    assert {item["code"] for item in found} == {SEMANTIC} and all("include" in item["next"] for item in found), found


@pytest.mark.parametrize("tables", [
    pytest.param((directory("docs", ()), rows("docs/rulings.md")), id="nothing listed"),
    pytest.param((directory("docs", ("roadmap.md",)), rows("docs/rulings.md")), id="another file listed"),
    pytest.param((directory("docs", ("rulings.md",)), rows("docs/log/rulings.md")), id="the same name in another folder"),
    pytest.param((directory("docs", ("log/rulings.md",)), rows("docs/rulings.md")), id="the same name below"),
    pytest.param((directory("docs/notes", ("docs/rulings.md",)), rows("docs/rulings.md")),
                 id="the same text from another folder"),
    pytest.param((directory("docs", ("roadmap.md",)), names("docs/names.md")), id="another file than the names"),
    pytest.param((directory("docs", ("specs/plan.md",)), another("docs/specs", 'candidates = "named"\n')),
                 id="a file the other's template does not name"),
    pytest.param((directory("docs", ("plan.md",)),
                  another("docs/specs", 'candidates = "named"\ninclude = ["plan.md"]\n')),
                 id="the same name in the other's list"),
    pytest.param((directory("docs", ("rulings.md.md",)), rows("docs/rulings.md")), id="a longer name"),
])
def test_a_listed_path_that_is_another_file_validates(world, tables):
    # refs: AC-541, UGD-15.8
    result = world.tessr(committed(world, *tables), "setup", "validate", "--json")
    assert result.code == 0 and findings(result) == [], result.out


def test_a_file_that_the_folder_already_takes_is_still_refused(world):
    # refs: UGD-15.8
    """A directory Registry of every file of its folder, which lists nothing."""
    repo = committed(world, directory("docs", (), ""), rows("docs/rulings.md"))
    result = world.tessr(repo, "setup", "validate", "--json")
    found = findings(result)
    assert result.code == 1 and [item["code"] for item in found] == [SEMANTIC], result.out
