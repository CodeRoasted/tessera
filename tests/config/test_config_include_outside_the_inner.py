"""A path the outer Registry's `include` lists, in the folder of an inner Registry. A file the inner one leaves out, by its
`exclude`, by one of the four names that describe a folder, or by a template under `candidates = "named"`, is outside it
(UGD-15.6), so the outer one alone holds it (UG-15.4): the configuration validates, and the file is adopted by the outer
one. A file the inner one holds is refused."""

from __future__ import annotations

import pytest

from support.world import EXAMPLE_REGISTRIES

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
    (repo / "docs/adr" / file).write_text("# How we decide\n", encoding="utf-8", newline="\n")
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
