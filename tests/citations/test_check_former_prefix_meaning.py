"""A prefix change keeps what every Citation means, whichever rewriter follows the `next:` lines printed."""

from __future__ import annotations

import pytest

from support.landed import FIRST, REGISTRIES, configure, directory, document, errors, landed, unhooked, write

REWRITERS = pytest.mark.parametrize("rewriter", ["fix", "sync"])


@REWRITERS
def test_a_refused_prefix_change_never_sends_a_citation_into_another_registry(world, rewriter):
    # refs: ADR-1.3, AC-282
    """`dec` takes the prefix `note` gives up in the same edit, which is refused `E-CONVERGE-PREFIX`; its `next:`,
    another prefix, is followed. The Citation of `dec`'s first Entry still cites it."""
    repo = landed(world, {"docs/note/NOTE-1.md": "# A note\n", "plan.md": "See DEC-1.\n"},
                  REGISTRIES + directory("note", "NOTE", "docs/note"))
    configure(repo, 'prefix = "NOTE"', 'prefix = "MEMO"')
    configure(repo, 'prefix = "DEC"', 'prefix = "NOTE"')
    assert ("E-CONVERGE-PREFIX", "registries.dec.prefix") in errors(world, repo)
    world.tessr(repo, rewriter)
    configure(repo, 'prefix = "NOTE"', 'prefix = "LAW"')
    world.tessr(repo, "fix")
    assert (repo / "plan.md").read_text("utf-8") == "See LAW-1.\n"


def late_branch(world, sections: tuple[tuple[str, str], ...]):
    """A branch cites the section `Two` as 1.2; `main` then restructures the document to `sections` and, in a second
    commit, changes the prefix; the branch takes `main` in."""
    repo = landed(world)
    world.git(repo, "switch", "-q", "-c", "late")
    write(repo, {"plan.md": "See DEC-1.2 here.\n"})
    unhooked(world, repo, "Cite section 2")
    world.git(repo, "switch", "-q", "main")
    write(repo, {FIRST: document(*sections)})
    unhooked(world, repo, "Restructure", push=True)
    configure(repo, 'prefix = "DEC"', 'prefix = "LAW"')
    unhooked(world, repo, "Change the prefix", push=True)
    assert world.tessr(repo, "setup", "converge").code == 0
    world.git(repo, "switch", "-q", "late")
    world.git(repo, "merge", "-q", "--no-verify", "-m", "Take main in", "main")
    return repo


@REWRITERS
def test_a_prefix_change_does_not_hide_that_the_cited_section_was_replaced(world, rewriter):
    # refs: ADR-8.2, ADR-6.2
    repo = late_branch(world, (("One", "Text one."), ("Fresh", "Another body.")))
    world.tessr(repo, rewriter)
    assert "E-CITE-IDENTITY" in [code for code, _ in errors(world, repo)], (repo / "plan.md").read_text("utf-8")


@REWRITERS
def test_a_prefix_change_does_not_hide_that_the_cited_section_moved(world, rewriter):
    # refs: AC-276, ADR-6.2
    """The section moved with its bytes unchanged, so its new Address is proven."""
    repo = late_branch(world, (("One", "Text one."), ("Fresh", "Another body."), ("Two", "Text two.")))
    world.tessr(repo, rewriter)
    world.tessr(repo, rewriter)
    assert (repo / "plan.md").read_text("utf-8") == "See LAW-1.3 here.\n"
