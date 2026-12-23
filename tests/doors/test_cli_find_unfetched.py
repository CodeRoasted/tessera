"""AC-draft-48d3fb-1 (ADR-22.2.5.1, ADR-26.2.8): from the command line, `tessr find` in a clone that never fetched its
ledgers fetches them once, or is refused; it never answers that nothing matches."""

from __future__ import annotations

import json
import shlex

import pytest

from support.firstquestion import (NOTES, VIEW, in_shell, ledger_refs, mirrored, moved_away, seeded)
from support.steered import Remote
from support.world import write_lf

QUERY = ("find", "doc", "--title", "Notes")
ALLOC = "refs/tessera/alloc/doc"


def clone_of_it(world, remote=None, name="widget"):
    clone = world.clone(remote or seeded(world), name)
    return clone, Remote(world, clone)


def hits(answer: dict) -> list[str]:
    return [hit["address"] for hit in answer["hits"]]


def test_a_query_fetches_the_ledgers_once_then_gives_its_hit(world):
    clone, remote = clone_of_it(world)
    found = world.tessr(clone, *QUERY)
    assert found.code == 0 and "DOC-1" in found.out, found
    assert any(line.endswith(" (fetched by this run)") for line in found.out.splitlines()), found.out
    assert ledger_refs(world, clone)[VIEW + "doc"] == world.remote_refs(world.root / "remote.git")[ALLOC]
    assert remote.asked() == 1


@pytest.mark.parametrize("query", [QUERY, (*QUERY, "--json"), ("find", "--every-registry", "Notes"),
                                   ("find", "doc", "--plan")], ids=["text", "json", "every-registry", "plan"])
def test_a_query_that_cannot_fetch_is_refused_and_its_next_line_works_once_the_remote_answers(world, query):
    """Never an empty answer, nor a count of nought; a second query within 60 s asks the remote nothing."""
    clone, remote = clone_of_it(world)
    url = world.git(clone, "remote", "get-url", "origin")
    moved_away(world, clone)
    typed = f"tessr system fetch && tessr {shlex.join(query)}"
    said = []
    for _ in range(2):
        refused = world.tessr(clone, *query)
        assert refused.code == 2, refused
        said.append(refused.err or refused.out)
        assert remote.asked() == 1
    assert said[0] == said[1]
    if "--json" in query:
        error = world.tessr(clone, *query).error()
        error = error[0] if isinstance(error, list) else error
        assert (error["code"], error["location"], error["next"]) == ("E-CHECK-LEDGER", ALLOC, typed), error
        assert "hits" not in refused.json() and "total" not in refused.json(), refused.out
    else:
        lines = refused.err.splitlines()
        assert lines[0].startswith(f"tessr: error[E-CHECK-LEDGER]: {ALLOC}: "), refused.err
        assert lines[1:] == [f"  next: {typed}"], refused.err
        assert refused.out == "", refused.out
    world.git(clone, "remote", "set-url", "origin", url)
    ran = in_shell(world, clone, typed)
    assert ran.returncode == 0 and "doc" in ran.stdout, (ran.stdout, ran.stderr)
    if query[-1] != "--plan":
        assert "DOC-1" in ran.stdout, ran.stdout


@pytest.mark.parametrize("decided", [True, False], ids=["decided", "undecided"])
def test_on_a_remote_with_no_ledger_a_query_is_judged_as_resolve_is(world, decided):
    """An unnumbered file leaves the initialisation undecided."""
    files = NOTES if decided else {**NOTES, "docs/doc/draft.md": "# A draft\n\nNo number.\n"}
    bare = seeded(world)
    if not decided:
        seed = world.clone(bare, "seed-draft")
        for rel, text in files.items():
            write_lf(seed / rel, text)
        world.commit_all(seed, "an unnumbered file")
        world.git(seed, "push", "-q", "origin", "HEAD:main")
    mirror = mirrored(world, bare)
    asked, _ = clone_of_it(world, mirror, "resolving")
    resolved = world.tessr(asked, "resolve", "DOC-1", "--json")
    clone, remote = clone_of_it(world, mirror)
    found = world.tessr(clone, *QUERY, "--json")
    assert remote.asked() == 1
    assert (resolved.code == 0) is decided, resolved
    if decided:
        assert found.code == 0 and hits(found.json()) == ["DOC-1"], found
    else:
        one, two = (error[0] if isinstance(error, list) else error for error in (found.error(), resolved.error()))
        assert found.code == resolved.code
        assert {key: one[key] for key in ("code", "location", "message", "found")} == {
            key: two[key] for key in ("code", "location", "message", "found")}


def test_a_clone_that_fetched_its_ledgers_answers_with_no_fetch(world):
    clone, remote = clone_of_it(world)
    assert world.tessr(clone, "system", "fetch").code == 0
    moved_away(world, clone)
    asked = remote.asked()
    assert hits(world.tessr(clone, *QUERY, "--json").json()) == ["DOC-1"]
    none = world.tessr(clone, "find", "doc", "--title", "Absent", "--json")
    assert none.code == 0 and hits(none.json()) == [], none
    assert remote.asked() == asked


def test_the_listing_of_a_registry_still_names_the_fetch(world):
    clone, _ = clone_of_it(world)
    moved_away(world, clone)
    listed = world.tessr(clone, "status", "doc")
    assert "DOC-1" not in listed.out + listed.err, listed
    assert (listed.out + listed.err).rstrip("\n").endswith("next: tessr system fetch && tessr status doc"), listed
    assert json.loads(world.tessr(clone, "status", "doc", "--json").out), listed
