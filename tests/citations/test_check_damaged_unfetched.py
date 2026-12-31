"""Git is asked to fetch nothing that lies in a damaged pack (AC-638)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.damage import alone, asked, rewritten, spoilt_end, spoilt_start
from support.hiding import hiding_fixture, partial_clone
from support.lacking import CHECKS, ask, egit, ended, forgotten
from support.world import World, write_lf, deletable


def of_three_versions(world: World) -> tuple[Path, dict, str, str, dict[str, Path]]:
    """A partial clone that holds all, its answers, the ids of the middle and the oldest version of a citing document,
    and the pack of each object. `check` blames the document through all three."""
    source = hiding_fixture(world)
    for turn in range(2):
        text = (source / "docs/bad.md").read_text("utf-8")
        write_lf(source / "docs/bad.md", f"{text}\nMore {turn}, by SPEC-1.\n")
        world.git(source, "commit", "-q", "--no-verify", "-am", f"more {turn}")
    repo = partial_clone(world, source, "partial", "blob:none")
    packs = alone(world, repo)
    middle, oldest = world.git(repo, "rev-parse", "HEAD~1:docs/bad.md", "HEAD~2:docs/bad.md").split()
    wanted = ask(world, repo, CHECKS)
    forgotten(world, repo)
    return repo, wanted, middle, oldest, packs


@pytest.mark.parametrize("spoil", [spoilt_start, spoilt_end])
@pytest.mark.parametrize("path", ["docs/bad.md", ".tessera/registries.toml"])
def test_no_fetch_is_started_for_a_document_of_the_default_branch_in_a_damaged_pack(world, path, spoil):
    # refs: AC-638
    """The object reader asks for it by its id, and git can only say that it is missing."""
    repo, _, _, _, packs = of_three_versions(world)
    wanted = ask(world, repo, CHECKS[2:])
    forgotten(world, repo)
    lost = world.git(repo, "rev-parse", f"HEAD:{path}")
    whole = packs[lost].read_bytes()
    spoil(packs[lost])
    answer, fetched = asked(world, repo, *CHECKS[2])
    assert fetched == 0, f"{fetched} fetches: {answer}"
    error = egit(answer)
    assert error is not None and lost in error["found"], answer
    rewritten(packs[lost], whole)
    assert ask(world, repo, CHECKS[2:]) == wanted


@pytest.mark.parametrize("beside", ["alone", "beside one that the clone lacks"])
def test_no_fetch_is_started_for_an_object_in_a_damaged_pack(world, beside):
    # refs: AC-638
    """Git 2.34.1 begins such a fetch again without end. One lacking object is fetched, the damaged one never."""
    repo, wanted, middle, oldest, packs = of_three_versions(world)
    whole = packs[oldest].read_bytes()
    spoilt_end(packs[oldest])
    if beside != "alone":
        for path in packs[middle].parent.glob(f"{packs[middle].stem}.*"):
            deletable(path).unlink()
    answer, fetched = asked(world, repo, *CHECKS[0])
    assert fetched == (0 if beside == "alone" else 1), f"{fetched} fetches: {answer}"
    error = egit(answer)
    assert error is not None and oldest in error["found"], answer
    rewritten(packs[oldest], whole)
    assert ask(world, repo, CHECKS) == wanted


def test_the_client_s_question_fetches_nothing_that_lies_in_a_damaged_pack(world):
    # refs: AC-638
    """The commit hook's: the working tree holds no configuration file, so the client asks the commit of `HEAD`."""
    repo = partial_clone(world, hiding_fixture(world), "partial", "tree:0")
    packs = alone(world, repo)
    lost = world.git(repo, "rev-parse", "HEAD:.tessera")
    ended(world, repo)
    deletable(repo / ".tessera/registries.toml").unlink()
    spoilt_end(packs[lost])
    answer, fetched = asked(world, repo, *CHECKS[0])
    assert fetched == 0, f"{fetched} fetches: {answer}"
    error = egit(answer)
    assert error is not None and lost in error["found"], answer


def test_an_object_whose_pack_has_a_damaged_index_is_fetched_again(world):
    # refs: AC-638
    """Git names the index alone and does not find the object there, so its fetch ends: the answer is the wanted one, or
    `E-GIT`."""
    repo, wanted, _, oldest, packs = of_three_versions(world)
    index = packs[oldest].with_suffix(".idx")
    whole = index.read_bytes()
    rewritten(index, b"")
    answer, fetched = asked(world, repo, *CHECKS[0])
    assert 1 <= fetched < 20, f"{fetched} fetches: {answer}"
    assert answer == wanted[CHECKS[0]] or egit(answer), answer
    rewritten(index, whole)
    assert ask(world, repo, CHECKS) == wanted
