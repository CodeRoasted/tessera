"""The identity of a cited section across link destinations (UGD-8.3, ADR-6.2; AC-212): R1 and R2 compare titles with
every inline link's and image's destination masked, so a cited one-line slot whose only change is one destination
resolves under its address, its new text the citation's effective meaning; and citation identity reads a move
backwards under the walk's two forms (UG-9.2), so a citation introduced before a move that flips line endings or
rewrites a link destination is still judged at the steps after it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.identity import DEC_DOC, PLAN, SPEC_DOC, commit, fixture
from support.world import index_root

SLOT = "- D4. Ledger is per registry."
LINKED_SLOT = "- D4. Ledger is per registry, see [the decision](../dec/DEC-3.md)."
REPOINTED_SLOT = "- D4. Ledger is per registry, see [the decision](/docs/dec/DEC-3.md)."
CITING = "The slot SPEC-1.4.2.D4 holds."


def check(world, repo: Path, tree: str = "HEAD") -> tuple[int, list[tuple[str, str]]]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return result.code, [(error["code"], error["location"]) for error in result.json()["errors"]]


def lineage_titles(repo: Path, address: str) -> set[str]:
    root = index_root(repo) / "lineage"
    found = [json.loads(path.read_bytes()) for path in sorted(root.glob("*.json"))] if root.is_dir() else []
    return {record["value"]["title"] for record in found if record["key"]["address"] == address}


def test_ac212_a_one_line_slot_whose_link_destination_changes_resolves(world):
    repo = fixture(world)
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace(SLOT, LINKED_SLOT),
                         "docs/plan.md": PLAN.replace(CITING, "The slot SPEC-1.4.2.D4 holds, with its link.")},
           "the slot links the decision, and the plan cites it so")
    assert check(world, repo) == (0, [])
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace(SLOT, REPOINTED_SLOT)}, "the link is root-relative")
    assert check(world, repo) == (0, []), "a destination is not part of a title's identity"
    assert lineage_titles(repo, "SPEC-1.4.2.D4") == {REPOINTED_SLOT[len("- D4. "):]}, \
        "the rewritten title is the citation's effective meaning"


def test_ac212_a_slot_whose_link_text_changes_is_still_refused(world):
    repo = fixture(world)
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace(SLOT, LINKED_SLOT),
                         "docs/plan.md": PLAN.replace(CITING, "The slot SPEC-1.4.2.D4 holds, with its link.")},
           "the slot links the decision, and the plan cites it so")
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace(SLOT, LINKED_SLOT.replace("the decision", "a decision"))},
           "the link's text changes")
    code, found = check(world, repo)
    assert (code, [item[0] for item in found]) == (1, ["E-CITE-IDENTITY"]), found


def _crlf(text: str) -> bytes:
    return text.replace("\n", "\r\n").encode("utf-8")


LINKED_DEC = DEC_DOC.replace("Some context.", "Some context, see [the spec](../spec/SPEC-1.md).")
MOVES = {
    "line-ending-flip": (DEC_DOC, _crlf(DEC_DOC)),
    "link-rewrite": (LINKED_DEC, LINKED_DEC.replace("(../spec/SPEC-1.md)", "(/docs/spec/SPEC-1.md)").encode("utf-8")),
}


@pytest.mark.parametrize("name", sorted(MOVES))
def test_a_citation_introduced_before_a_move_under_either_form_is_judged(world, name):
    before, moved = MOVES[name]
    repo = fixture(world, name)
    if before != DEC_DOC:
        commit(world, repo, {"docs/dec/DEC-3.md": before}, "the decision links the spec")
    (repo / "docs/dec/DEC-3.md").unlink()
    (repo / "docs/dec/DEC-3-moved.md").write_bytes(moved)
    world.commit_all(repo, "move DEC-3 under one form")
    resolved = world.tessr(repo, "resolve", "DEC-3", "--tree", "HEAD", "--json").json()
    assert (resolved["state"], resolved["path"]) == ("followed", "docs/dec/DEC-3-moved.md"), resolved
    assert check(world, repo) == (0, [])
    edited = moved.replace(b"## Decision", b"## Verdict").replace(b"We decide this.", b"We decide otherwise.")
    (repo / "docs/dec/DEC-3-moved.md").write_bytes(edited)
    world.commit_all(repo, "retitle and rewrite the decision")
    code, found = check(world, repo)
    assert (code, found) == (1, [("E-CITE-IDENTITY", "docs/plan.md:5:6")]), \
        f"the citation of DEC-3.decision, introduced before the move, is judged after it: {found}"
