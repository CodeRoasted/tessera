"""Several registries on one path, or whose `include` lists one file: each after the first is refused once, naming it,
so what the configuration is told grows as it does."""

from __future__ import annotations

import pytest

from support.world import Result, write_lf
from tessr.config.config import SCHEMA_VERSION

PATH = "docs/one"
SEMANTIC = "E-CONFIG-SEMANTIC"


def configuration(*storages: str) -> str:
    """One directory Registry for each of `storages`, the lines of its storage table, under keys in their order."""
    return f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "paths"\n' + "".join(
        f'\n[registries.r{at}]\nprefix = "R{at}X"\ntitle = "Registry {at}"\ncounter_start = 1\n\n'
        f'[registries.r{at}.storage]\nkind = "directory"\n{storage}' for at, storage in enumerate(storages, 1))


def validated(world, name: str, *storages: str) -> Result:
    repo = world.repo(name)
    write_lf(repo / "README.md", "# Paths\n")
    world.commit_all(repo, "a readme")
    world.write_config(repo, configuration(*storages), remote="")
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert refused.code == 1, refused.out + refused.err
    return refused


def errors(result: Result) -> list[tuple[str, str, str]]:
    found = result.error()
    return [(error["code"], error["location"].partition("#")[2], error["found"])
            for error in (found if isinstance(found, list) else [found])]


def including(count: int) -> list[str]:
    """`count` storages that list one file, `docs/plan.md`."""
    return [f'path = "docs"\ncandidates = "named"\nfile_name = "r{at}/{{n}}.md"\ninclude = ["plan.md"]\n'
            for at in range(1, count + 1)]


@pytest.mark.parametrize("count", [2, 3, 5])
def test_each_registry_after_the_first_on_one_path_is_refused_once_naming_the_first(world, count):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2, UGD-15.8
    found = errors(validated(world, "repo", *[f'path = "{PATH}"\n'] * count))
    assert [(code, place) for code, place, _ in found] == [
        (SEMANTIC, f"registries.r{at}.storage.path") for at in range(2, count + 1)], found
    assert all("registries.r1.storage.path" in said for _, _, said in found), found


def test_a_registry_inside_a_path_that_several_hold_is_refused_once_naming_the_first(world):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2, UGD-15.8
    found = errors(validated(world, "repo", *[f'path = "{PATH}"\n'] * 3, f'path = "{PATH}/inner"\n'))
    assert [place for _, place, _ in found] == [f"registries.r{at}.storage.path" for at in (2, 3, 4)], found
    assert all("registries.r1.storage.path" in said for _, _, said in found), found


def test_a_folder_around_that_of_an_earlier_registry_is_refused_at_its_own_key(world):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2, UGD-15.8
    found = errors(validated(world, "repo", f'path = "{PATH}/inner"\n', f'path = "{PATH}"\n'))
    assert [(code, place) for code, place, _ in found] == [(SEMANTIC, "registries.r2.storage.path")], found
    assert "contains registries.r1.storage.path" in found[0][2], found


def test_a_folder_that_leaves_an_earlier_registry_its_own_is_no_finding(world):
    # refs: ADR-draft-32c1f8-13.2.2, UGD-15.8
    repo = world.repo("repo")
    write_lf(repo / "README.md", "# Paths\n")
    world.commit_all(repo, "a readme")
    world.write_config(repo, configuration(
        'path = "docs/rulings"\n',
        'path = "."\ncandidates = "named"\nfile_name = "adr-{n:03}-{title}.md"\n'), remote="")
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, valid.err


@pytest.mark.parametrize("count", [2, 3, 5])
def test_each_registry_after_the_first_that_lists_one_file_is_refused_once_naming_the_first(world, count):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2, UGD-15.8
    found = [error for error in errors(validated(world, "repo", *including(count))) if ".include[" in error[1]]
    assert [(code, place) for code, place, _ in found] == [
        (SEMANTIC, f"registries.r{at}.storage.include[0]") for at in range(2, count + 1)], found
    assert all("registries.r1.storage.path" in said for _, _, said in found), found


@pytest.mark.parametrize("storages", [lambda count: [f'path = "{PATH}"\n'] * count, including],
                         ids=["one-path", "one-file-listed"])
def test_the_answer_on_four_times_the_registries_is_at_most_five_times_as_long(world, storages):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    few, many = (len(validated(world, f"of-{count}", *storages(count)).out) for count in (10, 40))
    assert many <= 5 * few, f"{few} bytes, then {many}"
