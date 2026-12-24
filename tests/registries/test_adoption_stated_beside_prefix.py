"""No adoption gives a file a number other than the one its name states beside the Registry's prefix
(ADR-draft-77aa66-1.2.7, ADR-5.2): the folder's adoption, the path's, the plan's, a draft's and the commit hook's, each
refused `E-ADOPT-NAME-NUMBER` before any write. The rule reads the name alone, so each case is run beside the folder's
other files and with none."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.firstminute import CONFIG, clone_of, pasted, shown
from support.world import World, write_lf

CODE = "E-ADOPT-NAME-NUMBER"
MASTG = ("MASTG-TECH-0058.md", "MASTG-TECH-0100.md", "MASTG-TECH-0101.md")


def declared(prefix: str, extra: str = "", policy: str = "") -> str:
    return (f'schema = 15\n\n[project]\nname = "corpus"\n\n[allocator]\nremote = "origin"\n\n[registries.tech]\n'
            f'prefix = "{prefix}"\ntitle = "Techniques"\ncounter_start = 1\n\n[registries.tech.storage]\n'
            f'kind = "directory"\npath = "t"\n{extra}{policy}')


def converged(world: World, names: tuple[str, ...], prefix: str = "TECH", extra: str = "", policy: str = "",
              name: str = "corpus") -> Path:
    """A clone whose `main` declares `tech` at `t` over `names`, its Ledger created and holding no Entry."""
    files = {f"t/{file}": "# On a technique\n\nText.\n" for file in names}
    repo = clone_of(world, {**files, "README.md": "# The project\n",
                            CONFIG: declared(prefix, extra, policy)}, name)
    done = world.tessr(repo, "setup", "converge")
    assert done.code == 0, shown(done)
    return repo


def refs(world: World, repo: Path) -> str:
    return world.git(repo, "ls-remote", "origin")


def adopted(world: World, repo: Path, *argv: str) -> list[tuple[str, str]]:
    done = world.tessr(repo, "adopt", *argv, "--json")
    assert done.code == 0, shown(done)
    return [(row["id"], row["path"]) for report in done.json()["registries"] for row in report["adopted"]]


@pytest.mark.parametrize("argv", [("t",), ("t", "--plan"), ("t/MASTG-TECH-0058.md",),
                                  ("t/MASTG-TECH-0058.md", "--plan")])
def test_a_name_that_states_a_number_beside_the_prefix_is_refused_by_folder_and_by_path(world, argv):
    # refs: AC-draft-77aa66-9
    repo = converged(world, (*MASTG, "overview.md"))
    before = refs(world, repo)
    refused = world.tessr(repo, "adopt", *argv)
    assert refused.code == 1 and refs(world, repo) == before, shown(refused)
    at = [line for line in refused.err.splitlines() if f"error[{CODE}]: t/MASTG-TECH-0058.md:" in line]
    assert len(at) == 1 and "58" in at[0].partition("0058.md:")[2] and "MASTG-TECH-{n:04}.md" in at[0], shown(refused)


def test_the_file_that_states_nothing_is_adopted_and_the_declared_text_gives_the_right_number(world):
    # refs: AC-draft-77aa66-9
    repo = converged(world, (*MASTG, "overview.md"))
    assert adopted(world, repo, "t/overview.md") == [(f"TECH-{1}", "t/overview.md")]
    configuration = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, configuration.replace('path = "t"\n', 'path = "t"\nfile_name = "MASTG-TECH-{n:04}.md"\n'))
    world.commit_all(repo, "the text the names share")
    world.git(repo, "push", "-q", "origin", "main")
    assert adopted(world, repo, "t/MASTG-TECH-0058.md") == [(f"TECH-{58}", "t/MASTG-TECH-0058.md")]


STATED = [("V", "0x15-V6-Authentication.md", 6), ("SA", "SA1000.md", 1000), ("TECH", "MASTG-TECH-0058.md", 58),
          ("V", "V6.md", 6), ("TECH", "notes-TECH-7-old.md", 7),
          ("V", "V_6.md", 6), ("V", "V 6.md", 6), ("V", "a_V6_b.md", 6)]
SILENT = [("V", "v2-plan.md"), ("ADR", "notes-on-adr-3.md"), ("TECH", "BIOTECH-9-lab.md"), ("TECH", "TECHNIQUE.md"),
          ("V", "IPV6-notes.md"), ("SA", "USA1000.md"), ("V", "a.V6.md"), ("V", "V6.1.md"), ("V", "V--6.md"), ("TECH", "TECH-73a.md")]
"""A name that states a number beside the prefix; and one that states none: in another case, the prefix no word of
its own, a separator that is none of `-`, `_` and a space, or a number that a letter goes on."""


@pytest.mark.parametrize("beside", [(), ("overview.md", "another.md")], ids=["alone", "beside others"])
@pytest.mark.parametrize(("prefix", "file", "number"), STATED)
def test_the_name_alone_decides_a_refusal(world, prefix, file, number, beside):
    # refs: AC-draft-77aa66-9
    repo = converged(world, (file, *beside), prefix)
    refused = world.tessr(repo, "adopt", f"t/{file}", "--json")
    errors = refused.error()
    error = errors[0] if isinstance(errors, list) else errors
    assert (refused.code, error["code"], error["location"], error["found"]) == (1, CODE, f"t/{file}", str(number)), \
        shown(refused)
    if file.startswith("0x15"):
        assert "git mv " in error["next"] and "registries.tech.storage.exclude" in error["next"] \
            and "file_name" not in error["next"], error["next"]


@pytest.mark.parametrize(("prefix", "file"), SILENT)
def test_the_name_alone_decides_an_adoption(world, prefix, file):
    # refs: AC-draft-77aa66-9
    """Green before the build, and to stay so: what a hasty reading of `beside the prefix` would refuse."""
    repo = converged(world, (file,), prefix)
    assert adopted(world, repo, f"t/{file}") == [(f"{prefix}-{1}", f"t/{file}")]


def test_an_id_of_another_numbering_keeps_its_rule(world):
    # refs: AC-draft-77aa66-9
    """Green before the build, and to stay so: a third file of one lead changes nothing for the first two."""
    repo = converged(world, ("eip-1.md", "eip-2.md", "eip-3.md", "notes.md"))
    done = world.tessr(repo, "adopt", "t", "--json")
    assert done.code == 0 and [row["path"] for row in done.json()["withheld"]] == [f"t/eip-{n}.md" for n in (1, 2, 3)], \
        shown(done)
    assert adopted(world, repo, "t/eip-3.md") == [(f"TECH-{2}", "t/eip-3.md")]


def test_a_draft_refuses_it_too(world):
    # refs: AC-draft-77aa66-9
    repo = converged(world, (*MASTG, "overview.md"))
    world.git(repo, "switch", "-q", "-c", "work")
    started = world.tessr(repo, "draft", "start")
    assert started.code == 0, shown(started)
    for target in ("t", "t/MASTG-TECH-0058.md"):
        refused = world.tessr(repo, "adopt", target)
        assert refused.code == 1 and f"error[{CODE}]: t/MASTG-TECH-0058.md:" in refused.err, shown(refused)
    moves = repo / ".tessera/moves"
    assert not moves.exists() or "MASTG" not in moves.read_text("utf-8")


def test_the_commit_hooks_adoption_grants_it_nothing(world):
    # refs: AC-draft-77aa66-9
    repo = converged(world, ("overview.md",), policy="\n[policy]\nadopt_on_commit = true\n")
    done = world.tessr(repo, "setup", "hooks")
    assert done.code == 0, shown(done)
    before = refs(world, repo)
    write_lf(repo / "t/MASTG-TECH-0058.md", "# On a technique\n")
    world.git(repo, "add", "-A")
    ran = pasted(world, repo, 'git commit -qm "a technique"', code=1)
    assert f"{CODE}]: t/MASTG-TECH-0058.md:" in ran.stdout + ran.stderr, f"{ran.stdout}{ran.stderr}"
    assert refs(world, repo) == before, "the hook granted a number"
