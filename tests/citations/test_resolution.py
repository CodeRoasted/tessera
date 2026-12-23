"""Supersession followed by every read (ADR-5.2): AC-211. `resolve`, `brief` and "did you
mean" follow the chain of successors the ledgers record, across registries, to the first hop that is not retired
with a successor; a retired entry with no successor reads as before (AC-29). A stale clone's unknown number names
the fetch and the read again, never `tessr mint` (AC-69, as amended by ADR-26.2.24.7)."""

from __future__ import annotations

import json

from support.check import NEXT_FETCH, offline, stale_clone
from support.paste import printed_nexts
from support.world import FORMS_REGISTRIES, local_repo_with

REGISTRIES = """\
schema = 15

[project]
name = "supersession"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "docs/note"
"""
FILES = {
    **{f"docs/dec/DEC-{number}.md": f"# DEC-{number} — Number {number}\n\nThe body of decision {number}.\n"
       for number in range(1, 13)},
    "docs/note/NOTE-1.md": "# NOTE-1 — A note\n\n## Why it holds\n\nThe reason.\n",
}


def superseded_repo(world):
    """DEC-4 superseded by DEC-9, DEC-9 superseded by DEC-12; DEC-6 retired with no successor; DEC-2 superseded by
    a section of another registry."""
    repo = local_repo_with(world, FILES, REGISTRIES, adopt=("docs/dec", "docs/note"))
    for argv in (("DEC-4", "--by", "DEC-9"), ("DEC-9", "--by", "DEC-12"), ("DEC-6", "--reason", "gone", "--force"),
                 ("DEC-2", "--by", "NOTE-1.why-it-holds")):
        result = world.tessr(repo, "retire", "--now", *argv)
        assert result.code == 0, (argv, result.out, result.err)
    return repo


def hop(address: str, title: str | None, state: str) -> dict:
    return {"address": address, "title": title, "state": state}


def test_ac211_resolve_lists_each_hop_of_the_chain(world):
    repo = superseded_repo(world)
    resolved = world.tessr(repo, "resolve", "DEC-4", "--json")
    assert resolved.code == 0, resolved.out
    assert resolved.json()["superseded_by"] == [hop("DEC-9", "Number 9", "retired"),
                                                hop("DEC-12", "Number 12", "bound")], resolved.out
    text = world.tessr(repo, "resolve", "DEC-4")
    assert text.out.splitlines()[0] == ('DEC-4\tretired\t(superseded by DEC-9 "Number 9", retired; '
                                        'superseded by DEC-12 "Number 12", bound)'), text.out
    across = world.tessr(repo, "resolve", "DEC-2", "--json").json()
    assert across["superseded_by"] == [hop("NOTE-1.why-it-holds", "Why it holds", "bound")], across
    assert world.tessr(repo, "resolve", "DEC-9", "--json").json()["superseded_by"] == [
        hop("DEC-12", "Number 12", "bound")]


def test_ac211_a_hop_that_does_not_resolve_ends_the_chain_with_its_state(world):
    repo = superseded_repo(world)
    (repo / "docs/dec/DEC-12.md").unlink()
    resolved = world.tessr(repo, "resolve", "DEC-4", "--json").json()
    assert resolved["superseded_by"] == [hop("DEC-9", "Number 9", "retired"), hop("DEC-12", None, "unbound")], resolved
    default = world.tessr(repo, "resolve", "DEC-4", "--tree", "default", "--json").json()
    assert default["superseded_by"][-1] == hop("DEC-12", "Number 12", "bound"), default
    (repo / "docs/dec/DEC-9.md").unlink()
    gone = world.tessr(repo, "resolve", "DEC-4", "--json").json()
    assert gone["superseded_by"] == [hop("DEC-9", None, "retired"), hop("DEC-12", None, "unbound")], gone


def test_ac211_brief_prints_the_chain_after_its_node_line(world):
    repo = superseded_repo(world)
    brief = world.tessr(repo, "brief", "DEC-4")
    assert brief.code == 0, brief.out + brief.err
    lines = brief.out.splitlines()
    node = next(index for index, line in enumerate(lines) if line.startswith("node: DEC-4 "))
    assert lines[node + 1:node + 4] == ['superseded by: DEC-9 "Number 9" · retired',
                                         'superseded by: DEC-12 "Number 12" · bound',
                                         "next: tessr brief DEC-12"], brief.out
    assert lines[node + 4:node + 7] == ["", "== text (retired) ==", "# DEC-4 — Number 4"] and \
        "The body of decision 4." in lines, f"a retired file still at its path prints its text, marked (ADR-10.2): {brief.out}"
    payload = world.tessr(repo, "brief", "DEC-4", "--json").json()
    assert payload["node"]["superseded_by"] == [hop("DEC-9", "Number 9", "retired"),
                                                hop("DEC-12", "Number 12", "bound")], payload["node"]
    assert (payload["node"]["text"], payload["node"]["text_from"]) == (
        (repo / "docs/dec/DEC-4.md").read_text("utf-8"), None), payload["node"]


def test_ac211_did_you_mean_names_a_retired_suggestions_successor(world):
    repo = superseded_repo(world)
    refused = world.tessr(repo, "resolve", "DEC-40")
    assert refused.code == 1
    under = " " * 16
    assert f'  did you mean: tessr resolve DEC-4\n{under}"Number 4" (retired; superseded by DEC-12)\n' in refused.err, \
        refused.err
    assert f'  did you mean: tessr resolve DEC-10\n{under}"Number 10"\n' in refused.err, refused.err
    body = json.loads(world.tessr(repo, "resolve", "DEC-40", "--json").out)["error"]
    four = next(item for item in body["suggestions"] if item["address"] == "DEC-4")
    assert (four["why"], four["superseded_by"][-1]["address"]) == ("distance 1; retired", "DEC-12"), four
    ten = next(item for item in body["suggestions"] if item["address"] == "DEC-10")
    assert "superseded_by" not in ten, ten


def test_ac211_a_retired_entry_with_no_successor_reads_as_before(world):
    repo = superseded_repo(world)
    resolved = world.tessr(repo, "resolve", "DEC-6", "--json").json()
    assert (resolved["state"], resolved["reason"], "superseded_by" in resolved) == ("retired", "gone", False), resolved
    assert world.tessr(repo, "resolve", "DEC-6").out.splitlines()[0] == "DEC-6\tretired\tgone"
    brief = world.tessr(repo, "brief", "DEC-6")
    assert "superseded by" not in brief.out and "next: tessr brief" not in brief.out, brief.out
    assert "superseded_by" not in world.tessr(repo, "brief", "DEC-6", "--json").json()["node"]
    refused = world.tessr(repo, "resolve", "DEC-60")
    assert f'  did you mean: tessr resolve DEC-6\n{" " * 16}"Number 6" (retired)\n' in refused.err, refused.err


def test_ac69_resolve_tells_a_stale_clone_to_fetch_never_to_mint(world):
    """AC-69 as amended (ADR-26.2.24.7): offline, the lazy fetch gives up and the answer is a stale clone's
    (ADR-26.2.8): `resolve` and `brief` of DEC-4, above the view, give the fetch and the same read again, `tessr system
    fetch && tessr <verb> DEC-4`; DEC-2, below the counter, `correct the address`; never `tessr mint`. Online, the lazy
    fetch brings DEC-4's grant, and the answer is the fetched ledger's."""
    stale, _ = stale_clone(world)
    with offline(world, stale):
        for verb in ("resolve", "brief"):
            expected = f"{NEXT_FETCH} && tessr {verb} DEC-4"
            above = world.tessr(stale, verb, "DEC-4", "--json")
            error = above.error()
            assert (above.code, error["code"], error["next"]) == (1, "E-RESOLVE-UNKNOWN", expected), \
                f"tessr {verb} DEC-4: actual {(above.code, error['code'], error['next'])!r}\nexpected next {expected!r}"
            text = world.tessr(stale, verb, "DEC-4")
            assert printed_nexts(text.err) == [expected], text.err
            below = world.tessr(stale, verb, "DEC-2", "--json").error()
            assert below["next"] == "correct the address", below
    fetched = world.tessr(stale, "resolve", "DEC-4", "--json")
    assert (fetched.code, fetched.error()["code"]) == (1, "E-RESOLVE-PENDING"), fetched.out


def test_ac69_a_ledger_never_fetched_is_fetched_first(world):
    """A clone that fetched the `dec` ledger and not the `spec` one holds no view of `spec`: `resolve` of an unknown SPEC
    number gives the fetch and the read again, never `tessr mint`; offline, so the lazy fetch gives up and the answer
    is the unfetched clone's (ADR-26.2.8)."""
    remote = world.seeded_remote(FORMS_REGISTRIES)
    assert world.tessr(world.clone(remote, "first"), "setup", "converge").code == 0
    partial = world.clone(remote, "partial")
    world.git(partial, "fetch", "-q", "origin", "+refs/tessera/alloc/dec:refs/tessera/fetched/origin/dec")
    with offline(world, partial):
        error = world.tessr(partial, "resolve", "SPEC-7", "--json").error()
    expected = f"{NEXT_FETCH} && tessr resolve SPEC-7"
    assert (error["code"], error["next"]) == ("E-RESOLVE-UNKNOWN", expected), \
        f"actual {(error['code'], error['next'])!r}\nexpected {('E-RESOLVE-UNKNOWN', expected)!r}"


def test_ac69_a_registry_of_one_id_expects_an_id_up_to_that_one(world):
    # refs: AC-69
    """The counter stands at the Registry's first number, DEC-1: DEC-9, above it, is refused with the one id there is,
    never as if the Registry had none."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — Only\n\nThe text.\n", "docs/plan.md": "See DEC-9.\n"},
                           adopt=("docs/dec",))
    judged = world.tessr(repo, "check", "--json")
    assert [(error["code"], error["found"], error["expected"]) for error in judged.json()["errors"]] == [
        ("E-CITE-UNKNOWN", "DEC-9", "an id up to DEC-1")], judged.out
