"""AC-424 (ADR-33.2.2, ADR-7.2): an id written after the repository's own scope is a local Citation, and gets the
finding the bare id gets, located at the id; `tessr fix` and `tessr sync` rewrite the id and keep the scope."""

from __future__ import annotations

import pytest

from support.landed import DEC, HEAD, findings, land, landed_repo, ran, write

OWN = "landed" + "::"
"""Joined here, so that no line of this file is itself a Citation of a foreign scope."""
RELAXED = HEAD + 'scope = "landed"\n' + DEC.replace(
    'path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n:03}-{title}.md"\n')
STRICT = RELAXED.replace("[registries.dec]\n", '[registries.dec]\ncite_policy = "strict"\n')
FILES = {"docs/dec/DEC-001-one.md": "# One\n\n## 1. First\n\nText one.\n\n## 2. Second\n\nText two.\n"}
CITING = "plan.md"


@pytest.mark.parametrize("token, code", [("DEC-001", "E-CITE-PADDED"), ("DEC-0001.2", "E-CITE-WIDTH"),
                                         ("DEC-draft-3f9a1c-1", "E-CITE-PROVISIONAL")])
def test_an_id_after_the_repositorys_own_scope_gets_the_bare_ids_finding_at_the_id(world, token, code):
    # refs: AC-424, ADR-33.2.2, ADR-7.2
    repo = landed_repo(world, STRICT, FILES)
    write(repo, {CITING: f"See {token}.\n\nSee {OWN}{token}.\n"})
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(judged) == [(code, f"{CITING}:1:5"), (code, f"{CITING}:3:{5 + len(OWN)}")], judged.out


@pytest.mark.parametrize("token", ["DEC-001", "DEC-0001.2"])
def test_a_padded_id_after_the_own_scope_cites_its_entry_under_the_default_policy(world, token):
    # refs: AC-424, ADR-33.2.2, ADR-7.2
    repo = landed_repo(world, RELAXED, FILES)
    land(world, repo, {CITING: f"See {OWN}{token}.\n"})
    judged = world.tessr(repo, "check", "--json")
    assert findings(judged) == [], judged.out
    brief = ran(world.tessr(repo, "brief", "DEC-1", "--json"))
    assert CITING in brief.out, f"{OWN}{token} is no citer of DEC-1:\n{brief.out}"


def test_fix_rewrites_a_padded_id_after_the_own_scope_and_keeps_the_scope(world):
    # refs: AC-424, AC-289
    repo = landed_repo(world, STRICT, FILES)
    land(world, repo, {CITING: f"See {OWN}DEC-001 and DEC-001.\n"})
    ran(world.tessr(repo, "fix"))
    assert (repo / CITING).read_text("utf-8") == f"See {OWN}DEC-1 and DEC-1.\n"


def test_sync_rewrites_a_granted_draft_after_the_own_scope_and_keeps_the_scope(world):
    # refs: AC-424, ADR-2.2
    repo = landed_repo(world, RELAXED, FILES)
    draft = ran(world.tessr(repo, "mint", "dec", "Two", "--provisional", "--json")).json()["id"]
    assert draft.startswith("DEC-draft-"), draft
    land(world, repo, {CITING: f"See {OWN}{draft} and {draft}.\n"})
    ran(world.tessr(repo, "sync"))
    assert (repo / CITING).read_text("utf-8") == f"See {OWN}DEC-2 and DEC-2.\n"


ADDRESS = "http://e.com/"
READ_AS_A_CITATION = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="an id after the own scope is read as a Citation in a web address, after any `/`, where the bare id is not")


@pytest.mark.parametrize("command, scope", [
    ("check", ""), pytest.param("check", OWN, marks=READ_AS_A_CITATION),
    ("fix", ""), pytest.param("fix", OWN, marks=READ_AS_A_CITATION),
    ("sync", ""), ("sync", OWN)], ids=["check-bare", "check-own", "fix-bare", "fix-own", "sync-bare", "sync-own"])
def test_a_web_address_that_ends_in_an_id_gets_no_finding_and_is_not_rewritten_with_the_own_scope_or_without(
        world, command, scope):
    # refs: AC-424, ADR-33.2.2
    """The document's last line is a Citation in prose: `check` gives its finding and `fix` rewrites it, in every case;
    `sync` rewrites no padded id. The mark is strict: once the web address is left alone, the test fails until the mark
    is removed."""
    repo = landed_repo(world, STRICT, FILES)
    line = f"Read {ADDRESS}{scope}DEC-001 first.\n\n"
    land(world, repo, {CITING: f"{line}See {OWN}DEC-001.\n"})
    if command == "check":
        judged = world.tessr(repo, "check", "--json")
        assert findings(judged) == [("E-CITE-PADDED", f"{CITING}:3:{5 + len(OWN)}")], judged.out
    else:
        ran(world.tessr(repo, command))
        cited = "DEC-1" if command == "fix" else "DEC-001"
        assert (repo / CITING).read_text("utf-8") == f"{line}See {OWN}{cited}.\n"
