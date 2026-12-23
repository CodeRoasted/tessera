"""The first Ledger of a Registry of `.rst` files also reads the deleted files of the other suffixes: a number such a
file stated, and that no living candidate states, is recorded removed, and is never evidence that two documents shared
a number. Each case is a first Ledger on a history of its own."""

from __future__ import annotations

import pytest

from support.formats import HEAD, MD, counter, peps, rst, write
from support.view import ok


def first_ledger(world, file_name: str, *steps: tuple[dict[str, str], tuple[str, ...]]):
    """A clone of a remote whose history adds and deletes `steps`' files, one commit each, then declares `peps`."""
    remote = world.bare()
    seed = world.repo("seed")
    world.git(seed, "remote", "add", "origin", str(remote))
    for number, (added, deleted) in enumerate(steps):
        write(seed, added)
        for path in deleted:
            (seed / path).unlink()
        world.commit_all(seed, f"step {number}")
    world.write_config(seed, HEAD + peps(file_name))
    world.commit_all(seed, "declare peps")
    world.git(seed, "push", "-q", "origin", "main")
    clone = world.clone(remote, "clone")
    return clone, world.tessr(clone, "setup", "converge")


def minted(world, clone) -> str:
    return ok(world.tessr(clone, "mint", "peps", "New", "--json"), "mint").json()["id"]


@pytest.mark.parametrize("ending", [".txt", ".md", ".adoc", ".asciidoc", ".org", ".textile", ".html"])
def test_a_deleted_file_of_another_suffix_bars_its_number(world, ending):
    # refs: AC-draft-198223-2
    clone, converged = first_ledger(world, "pep-{n:04}.rst",
                                    ({"peps/pep-0008.rst": rst("Eight"), f"peps/pep-0012{ending}": "Twelve\n"}, ()),
                                    ({}, (f"peps/pep-0012{ending}",)))
    ok(converged, "converge")
    counts = ok(world.tessr(clone, "status", "peps", "--json"), "status").json()["kind"]["counts"]
    assert (counts["active"], counts["removed"]) == (1, 1), counts
    assert counter(world, clone, "peps") == 12
    assert minted(world, clone) == "PEP-13"


def test_a_document_converted_over_two_commits_is_adopted_at_its_number(world):
    # refs: AC-draft-198223-2
    clone, converged = first_ledger(world, "pep-{n:04}.rst", ({"peps/pep-0008.txt": "Eight, as text\n"}, ()),
                                    ({}, ("peps/pep-0008.txt",)), ({"peps/pep-0008.rst": rst("Eight")}, ()))
    assert converged.code == 0 and "E-HISTORY-NUMBER" not in converged.err, converged.out + converged.err
    assert ok(world.tessr(clone, "resolve", "PEP-8", "--json"), "resolve").json()["path"] == "peps/pep-0008.rst"


def test_a_built_copy_deleted_beside_its_living_document_is_no_reuse(world):
    # refs: AC-draft-198223-2
    clone, converged = first_ledger(world, "pep-{n:04}.rst",
                                    ({"peps/pep-0008.rst": rst("Eight"), "peps/pep-0008.html": "<p>Eight\n"}, ()),
                                    ({}, ("peps/pep-0008.html",)))
    assert converged.code == 0 and "E-HISTORY-NUMBER" not in converged.err, converged.out + converged.err
    counts = ok(world.tessr(clone, "status", "peps", "--json"), "status").json()["kind"]["counts"]
    assert (counts["active"], counts["removed"]) == (1, 0), counts


def test_a_number_reused_in_the_registrys_own_format_is_refused_as_in_markdown(world):
    # refs: AC-draft-198223-2
    _, converged = first_ledger(world, "pep-{n:04}.rst", ({"peps/pep-0008.rst": rst("First", "\nOne text.\n")}, ()),
                                ({}, ("peps/pep-0008.rst",)),
                                ({"peps/pep-0008.rst": rst("Second", "\nQuite another document.\n")}, ()))
    assert converged.code == 1 and "error[E-HISTORY-NUMBER]: PEP-8" in converged.err, converged.out + converged.err


def test_a_markdown_registry_reads_no_deleted_file_of_another_suffix(world):
    # refs: AC-draft-198223-2
    """Who does not use it keeps its answers: the number of a deleted `.rst` file is not barred in a `.md` Registry."""
    clone, converged = first_ledger(world, MD, ({"peps/pep-0008.md": "# Eight\n", "peps/pep-0012.rst": rst("T")}, ()),
                                    ({}, ("peps/pep-0012.rst",)))
    ok(converged, "converge")
    counts = ok(world.tessr(clone, "status", "peps", "--json"), "status").json()["kind"]["counts"]
    assert (counts["removed"], minted(world, clone)) == (0, "PEP-9"), counts
