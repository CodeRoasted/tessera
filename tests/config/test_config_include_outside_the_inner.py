"""A path the outer Registry's `include` lists, in the folder of an inner Registry. A file the inner one leaves out, by its
`exclude`, by one of the four names that describe a folder, or by a template under `candidates = "named"`, is outside it
(UGD-15.6), so the outer one alone holds it (UG-15.4): the configuration validates, and the file is adopted by the outer
one. A file the inner one holds is refused."""

from __future__ import annotations

import pytest

from support.world import EXAMPLE_REGISTRIES, write_lf

HEAD = EXAMPLE_REGISTRIES.split("[project]")[0] + '[project]\nname = "outer"\n'


def folder(key: str, prefix: str, path: str, more: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key.title()}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "{path}"\n{more}')


def listing(file: str, inner: str) -> str:
    return (HEAD + folder("guide", "GUIDE", "docs", f'candidates = "named"\ninclude = ["adr/{file}"]\n')
            + folder("adr", "DEC", "docs/adr", inner))


LEFT_OUT = [
    pytest.param("overview.md", 'exclude = ["overview.md"]\n', id="excluded"),
    pytest.param("notes/plan.md", 'exclude = ["notes/**"]\n', id="excluded-by-a-pattern"),
    pytest.param("README.md", 'exclude = ["README.md"]\n', id="readme-excluded"),
    pytest.param("README.md", "", id="readme"),
    pytest.param("index.md", "", id="index"),
    pytest.param("7-auth/notes.md", 'candidates = "named"\nfile_name = "{n}-{title}/README.md"\n',
                 id="beside-a-named-file"),
    pytest.param("7-auth/log/notes.md", 'candidates = "named"\nfile_name = "{n}-{title}/README.md"\n',
                 id="below-a-named-file"),
]


@pytest.mark.parametrize("file, inner", LEFT_OUT)
def test_a_listed_file_that_the_inner_registry_leaves_out_is_adopted_by_the_outer_one(world, file, inner):
    # refs: UG-15.4, UGD-15.6, UGD-15.8, AC-541
    repo = world.repo("repo")
    world.write_config(repo, listing(file, inner), remote="")
    (repo / "docs/adr" / file).parent.mkdir(parents=True)
    write_lf(repo / "docs/adr" / file, "# How we decide\n")
    world.commit_all(repo)
    judged = world.tessr(repo, "setup", "validate", "--json")
    assert judged.code == 0, judged.out + judged.err
    assert world.tessr(repo, "setup", "converge").code == 0
    adopted = world.tessr(repo, "adopt", f"docs/adr/{file}")
    assert adopted.code == 0 and adopted.out.splitlines()[0] == f"adopted GUIDE-1\tdocs/adr/{file}", (
        adopted.out + adopted.err)
    assert world.tessr(repo, "check").code == 0


@pytest.mark.parametrize("file, inner", [
    pytest.param("overview.md", "", id="nothing-excluded"),
    pytest.param("overview.md", 'exclude = ["other.md"]\n', id="another-excluded"),
    pytest.param("7-auth/README.md", 'file_name = "{n}-{title}/README.md"\n', id="a-readme-the-template-numbers"),
])
def test_a_listed_file_that_the_inner_registry_holds_is_refused(world, file, inner):
    # refs: UGD-15.6, UGD-15.8, AC-541
    repo = world.repo("repo")
    world.write_config(repo, listing(file, inner), remote="")
    world.commit_all(repo)
    judged = world.tessr(repo, "setup", "validate", "--json")
    assert judged.code == 1 and "registries.guide.storage.include[0]" in judged.out, judged.out


RULES = ('\n[registries.rules]\nprefix = "RULE"\ntitle = "Rules"\ncounter_start = 1\n\n[registries.rules.storage]\n'
         'kind = "file"\npath = "docs/adr/overview.md"\n\n[registries.rules.rows]\non = "heading"\nlevel = 2\n')
NAMES = ('\n[global]\nkey = "lexicon"\nprefix = "WORD"\ntitle = "Names"\nfiles = ["docs/adr/overview.md"]\n\n[global.rows]\n'
         'on = "table"\ncolumn = "Name"\n')
ANOTHER = folder("top", "TOP", ".", 'candidates = "named"\ninclude = ["docs/adr/overview.md"]\n')


@pytest.mark.parametrize("more, listing_it", [
    pytest.param(RULES, {"guide"}, id="the-file-of-a-file-registry"),
    pytest.param(NAMES, {"guide"}, id="a-file-of-the-global-registry"),
    pytest.param(ANOTHER, {"guide", "top"}, id="listed-by-another-registry"),
])
def test_a_file_that_the_inner_registry_leaves_out_and_another_holds_is_refused(world, more, listing_it):
    # refs: UGD-15.8, AC-541
    """What `adr` leaves out, by its `exclude`, is no free file while a third Registry holds it."""
    repo = world.repo("repo")
    world.write_config(repo, listing("overview.md", 'exclude = ["overview.md"]\n') + more, remote="")
    world.commit_all(repo)
    judged = world.tessr(repo, "setup", "validate", "--json")
    found = judged.json().get("error", [])
    found = found if isinstance(found, list) else [found]
    assert judged.code == 1 and found, judged.out
    assert {item["code"] for item in found} == {"E-CONFIG-SEMANTIC"}, found
    places = {item["location"] for item in found}
    assert places & {f".tessera/registries.toml#registries.{key}.storage.include[0]" for key in listing_it}, found


def test_the_next_of_a_refused_path_takes_it_out_of_the_list_and_the_configuration_validates(world):
    # refs: UGD-15.8, AC-541
    repo = world.repo("repo")
    refused = listing("overview.md", 'exclude = ["overview.md"]\n').replace(
        'include = ["adr/overview.md"]', 'include = ["adr/overview.md", "adr/plan.md"]')
    world.write_config(repo, refused, remote="")
    world.commit_all(repo)
    [error] = [world.tessr(repo, "setup", "validate", "--json").json()["error"]]
    error = error[0] if isinstance(error, list) else error
    assert error["location"].endswith("registries.guide.storage.include[1]"), error
    assert all(word in error["next"] for word in ("remove", "include", "registries.guide.storage")), error
    world.write_config(repo, refused.replace(', "adr/plan.md"', ""), remote="")
    world.commit_all(repo, "the entry removed")
    judged = world.tessr(repo, "setup", "validate", "--json")
    assert judged.code == 0, judged.out + judged.err
