"""AC-draft-afeeb4-5 (ADR-6.2, ADR-2.2): `tessr sync`, `tessr fix name`, a validation, and the verbs that rewrite every
line or none, on a line that holds a refused Citation."""

from __future__ import annotations

import pytest

from support.landed import land, ran
from support.prefixes import (BOTH_REPLACED, MOVED_BESIDE, MOVES, NOTED, ONE, PLAN, REGISTRIES, SHIFTED, TWO, accepted,
                              at, commit, document, drafted, green, judged, read, settle, verdicts, waiting)
from support.world import write_lf

FIRST = f"{PLAN}:1:5"
ONLY_REPLACED = document("First", _1="One", _2="Fresh", _3="Three")
IDENTITY = "E-CITE-IDENTITY"
STALE = "E-CITE-STALE"
NAMES = "docs/names.md"
GLOBAL = f"""
[global]
files = ["{NAMES}"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
ANCHORED = """
[registries.note.document]
kind = "markdown"

[[registries.note.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""


def test_sync_leaves_a_line_that_waits(world):
    # refs: AC-draft-afeeb4-5
    line = "See DEC-1.3, and DEC-1.2.\n"
    repo = waiting(world, line)
    write_lf(repo / ONE, MOVED_BESIDE)
    assert ran(world.tessr(repo, "sync", "--plan", "--json")).json()["stale"] == []
    for _ in range(2):
        world.tessr(repo, "sync")
        assert read(repo) == line
        assert verdicts(world, repo) == [(STALE, FIRST, ()), (IDENTITY, f"{PLAN}:1:18", ())]


def test_fix_name_leaves_a_line_that_waits(world):
    # refs: AC-draft-afeeb4-5
    repo = waiting(world, "Of nothing.\n", registries=REGISTRIES + GLOBAL,
                   base={NAMES: "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"})
    ran(world.tessr(repo, "mint", "global", "Gate", "--alias", "Door"))
    land(world, repo, {PLAN: "See DEC-1.2 and the Door.\n\nThe Door too.\n"})
    ran(world.tessr(repo, "retire", "--now", "--name", "Door", "--by", "Gate"))
    write_lf(repo / NAMES, read(repo, NAMES).replace("Door", ""))
    write_lf(repo / ONE, ONLY_REPLACED)
    world.tessr(repo, "fix", "name")
    assert read(repo) == "See DEC-1.2 and the Door.\n\nThe Gate too.\n"
    assert (IDENTITY, FIRST, ()) in verdicts(world, repo)


def branched(world, link: bool):
    """A branch whose committed line cites section 2 and a draft of `note`, or links to the draft's file; section 2 then
    replaced. The repository, the draft and the line."""
    repo = waiting(world, "Of nothing.\n")
    world.git(repo, "switch", "-q", "-c", "work")
    draft = drafted(world, repo, "note", "Beside")
    line = f"See DEC-1.2 and {f'[it](docs/note/{draft}.md)' if link else draft}.\n"
    write_lf(repo / PLAN, line)
    commit(world, repo, "Cite the draft")
    write_lf(repo / ONE, ONLY_REPLACED)
    return repo, draft, line


def confirmed(repo) -> list[str]:
    held = read(repo, MOVES) if (repo / MOVES).is_file() else ""
    return [line for line in held.splitlines() if line.startswith("confirm\t")]


def test_a_granted_draft_waits(world):
    # refs: AC-draft-afeeb4-5, ADR-2.2
    repo, draft, line = branched(world, link=False)
    world.tessr(repo, "sync")
    assert (repo / "docs/note/NOTE-2.md").is_file() and not (repo / f"docs/note/{draft}.md").exists()
    assert (read(repo), confirmed(repo)) == (line, [])
    assert verdicts(world, repo) == [(IDENTITY, FIRST, ()), (STALE, f"{PLAN}:1:17", ())]
    assert at(world, repo, f"{PLAN}:1:17").next == settle(FIRST)
    ran(world.tessr(repo, "fix", "confirm", "DEC-1.2"))
    ran(world.tessr(repo, "fix"))
    assert read(repo) == "See DEC-1.2 and NOTE-2.\n"
    green(world, repo)


def test_a_link_to_a_granted_draft_waits(world):
    # refs: AC-draft-afeeb4-5, ADR-2.2
    repo, draft, line = branched(world, link=True)
    world.tessr(repo, "sync")
    assert (read(repo), confirmed(repo)) == (line, [])
    found = judged(world, repo)
    assert [(each.code, each.location) for each in found] == [(IDENTITY, FIRST), ("E-LINK-TARGET", f"{PLAN}:1:17")]
    assert "docs/note/NOTE-2.md" in found[1].next, found[1]


def test_a_validation_leaves_a_line_that_waits(world):
    # refs: AC-draft-afeeb4-5, ADR-34.2.11
    """A validation refuses a tree that holds a finding, so the line is held by an accepted one: `DEC-3` was minted in
    another clone, and nobody here can read its section."""
    repo = waiting(world, "Of nothing.\n")
    other = world.clone(world.root / "remote.git", "other")
    ran(world.tessr(other, "mint", "dec", "Third"))
    ran(world.tessr(repo, "system", "fetch"))
    land(world, repo, {PLAN: "See DEC-3.1.\n", ".tessera/ignore.toml": accepted("E-CITE-PENDING", "DEC-3.1")})
    world.git(repo, "switch", "-q", "-c", "work")
    ran(world.tessr(repo, "draft", "start"))
    draft = drafted(world, repo, "note", "Beside")
    line = f"See DEC-3.1 and {draft}.\n"
    write_lf(repo / PLAN, line)
    commit(world, repo, "Cite the draft")
    digest = ran(world.tessr(repo, "draft", "stop", "--plan", "--json")).json()["sync"]["digest"]
    world.tessr(repo, "draft", "stop", "--digest", digest)
    assert (repo / "docs/note/NOTE-2.md").is_file()
    assert (read(repo), confirmed(repo)) == (line, [])
    assert verdicts(world, repo) == [(STALE, f"{PLAN}:1:17", ())]


def test_sync_leaves_a_waiting_line_of_a_debt_file_and_rewrites_the_others(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    kept = REGISTRIES.replace("\n[registries.dec]", '\n[citations]\ndebt = ["old.md"]\n\n[registries.dec]', 1)
    repo = waiting(world, "Of nothing.\n", {"old.md": "See DEC-1.2 and DEC-2.1.\n\nSee DEC-2.1.\n"}, kept)
    write_lf(repo / ONE, ONLY_REPLACED)
    write_lf(repo / TWO, SHIFTED)
    world.tessr(repo, "sync")
    assert read(repo, "old.md") == "See DEC-1.2 and DEC-2.1.\n\nSee DEC-2.2.\n"


def refused(world, repo, *argv: str) -> None:
    """`tessr registry <argv>` refused at the Citation that holds the line, planned and applied, nothing written."""
    before = world.git(repo, "status", "--porcelain")
    for mode in (("--plan",), ()):
        result = world.tessr(repo, "registry", *argv, *mode, "--json")
        answer = result.json()
        error = answer.get("error") or answer.get("refusal")
        assert result.code == 1 and error, result.out
        error = error[0] if isinstance(error, list) else error
        assert (error["code"], error["location"], error["next"]) == ("E-MIGRATE-STATE", FIRST, settle(FIRST))
    assert world.git(repo, "status", "--porcelain") == before


MOVE = ("move", "note", "--path", "docs/memo")


def test_a_move_refuses_a_line_that_waits(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    line = "See DEC-1.2 and [the note](docs/note/NOTE-1.md).\n"
    repo = waiting(world, line)
    land(world, repo, {ONE: BOTH_REPLACED})
    refused(world, repo, *MOVE)
    assert read(repo) == line
    ran(world.tessr(repo, "fix", "renumber", "DEC-1.2=DEC-1.4"))
    land(world, repo)
    ran(world.tessr(repo, "registry", *MOVE))
    assert read(repo) == "See DEC-1.4 and [the note](docs/memo/NOTE-1.md).\n"


def migrating(world, plan: str):
    """`note` in the default form on `main`, its section cited in `plan`, section 2 of `DEC-1` replaced there; `note`'s
    anchored form declared in the working tree."""
    repo = waiting(world, plan, base={NOTED: "# A note\n\n## Options\n\nOf them.\n\n### Option A\n\nThe first.\n"})
    land(world, repo, {ONE: BOTH_REPLACED})
    write_lf(repo / ".tessera/registries.toml", read(repo, ".tessera/registries.toml") + ANCHORED)
    return repo


def test_a_migration_refuses_a_line_that_waits(world):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    line = "See DEC-1.2 and NOTE-1.options.option-a.\n"
    repo = migrating(world, line)
    refused(world, repo, "migrate", "note")
    assert read(repo) == line
    declared = read(repo, ".tessera/registries.toml")
    write_lf(repo / ".tessera/registries.toml", declared.replace(ANCHORED, ""))
    ran(world.tessr(repo, "fix", "renumber", "DEC-1.2=DEC-1.4"))
    land(world, repo)
    write_lf(repo / ".tessera/registries.toml", declared)
    ran(world.tessr(repo, "registry", "migrate", "note"))
    assert read(repo) == "See DEC-1.4 and NOTE-1.option-a.\n"


@pytest.mark.parametrize("verb", ["move", "migrate"])
def test_a_waiting_line_they_would_not_rewrite_stops_neither(world, verb):
    # refs: AC-draft-afeeb4-5, ADR-6.2
    """The control, and what a migration must keep: the Citation it rewrites is one its own form leaves unread."""
    if verb == "move":
        repo = waiting(world, "See DEC-1.2.\n\nSee [the note](docs/note/NOTE-1.md).\n")
        land(world, repo, {ONE: BOTH_REPLACED})
        ran(world.tessr(repo, "registry", *MOVE))
        assert read(repo) == "See DEC-1.2.\n\nSee [the note](docs/memo/NOTE-1.md).\n"
    else:
        repo = migrating(world, "See DEC-1.2.\n\nSee NOTE-1.options.option-a.\n")
        ran(world.tessr(repo, "registry", "migrate", "note"))
        assert read(repo) == "See DEC-1.2.\n\nSee NOTE-1.option-a.\n"
