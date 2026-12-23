"""A mint in a Registry whose numbers come from elsewhere (AC-draft-a47165-3): refused in every form before any fetch,
with nothing written, and the name to write the document under. The MCP door has no mint to refuse: it only reads
(UGD-6). Nothing here reads a clock or the network."""

from __future__ import annotations

import pytest

from support.check import offline
from support.given import (CONFIG, COUNTS, FROM, KEY, SECOND, SECOND_DOCUMENT, config, findings, given, ran, state, told)
from support.recording_git import recording, remote_commands

TITLE = "My awesome feature"
NEXT = "write it as text/<number>-my-awesome-feature.md, <number> being the one it was given, and commit it"
REFUSAL = ("tessr: error[E-MINT-GIVEN]: rfcs: a document of this registry takes its number from the pull request that "
           "adds the document, so tessr grants none; expected a document written under the number it was given, found a "
           f"mint.\n  next: {NEXT}\n")


def untouched(fixture, clone, *argv: str):
    """The answer of `tessr <argv>` in `clone`, once nothing of the clone or the remote was seen to move."""
    before = state(fixture.world, clone), fixture.shared()
    answer = fixture.tessr(clone, *argv)
    assert (state(fixture.world, clone), fixture.shared()) == before, f"{argv} wrote something: {told(answer)}"
    return answer


def test_ac_draft_a47165_3_a_mint_is_refused_and_names_the_file_to_write(world):
    fixture = given(world)
    answer = untouched(fixture, fixture.a, "mint", "rfcs", TITLE)
    assert (answer.code, answer.out, answer.err) == (1, "", REFUSAL), told(answer)


@pytest.mark.parametrize("option", ["--plan", "--provisional"])
def test_ac_draft_a47165_3_no_option_opens_a_mint(world, option):
    fixture = given(world)
    answer = untouched(fixture, fixture.a, "mint", "rfcs", TITLE, option)
    assert answer.code == 1 and [(item.code, item.next) for item in findings(answer)] == [("E-MINT-GIVEN", NEXT)], \
        told(answer)


def test_ac_draft_a47165_3_a_batch_names_one_path_for_each_title(world):
    fixture = given(world)
    answer = untouched(fixture, fixture.a, "mint", "rfcs", TITLE, "--also", "Another")
    found = findings(answer)
    assert answer.code == 1 and [item.code for item in found] == ["E-MINT-GIVEN"], told(answer)
    assert "text/<number>-my-awesome-feature.md" in found[0].next and "text/<number>-another.md" in found[0].next, \
        told(answer)


def test_ac_draft_a47165_3_a_tree_that_drafts_is_refused_the_same_way(world):
    fixture = given(world)
    world.git(fixture.a, "switch", "-q", "-c", "work")
    ran(fixture.tessr(fixture.a, "draft", "start"), "draft start")
    answer = untouched(fixture, fixture.a, "mint", "rfcs", TITLE)
    assert answer.code == 1 and [(item.code, item.next) for item in findings(answer)] == [("E-MINT-GIVEN", NEXT)], \
        told(answer)


def test_ac_draft_a47165_3_the_refusal_reads_nothing_from_the_remote(world):
    """The same bytes with the remote gone, and no git command asked the remote for anything."""
    fixture = given(world)
    fixture.refresh(fixture.a)
    env, log = recording(world)
    answer = world.tessr(fixture.a, "mint", "rfcs", TITLE, env=env)
    assert answer.err == REFUSAL, told(answer)
    assert remote_commands(log) == []
    with offline(world, fixture.a):
        assert world.tessr(fixture.a, "mint", "rfcs", TITLE) == answer


def test_ac_draft_a47165_3_a_draft_minted_before_the_key_landed_is_refused_with_the_rename(world):
    """The branch minted its draft while the Registry counted; the key landed since, and the validation grants none."""
    fixture = given(world, text=config(COUNTS))
    clone = fixture.a
    world.git(clone, "switch", "-q", "-c", "work")
    ran(fixture.tessr(clone, "mint", "rfcs", "Drafted one", "--provisional"), "a provisional mint, before the key")
    drafted = [path.name for path in (clone / "text").iterdir() if "draft" in path.name]
    assert len(drafted) == 1, drafted
    world.commit_all(clone, "a draft")
    fixture.land({CONFIG: config(KEY)}, message="the numbers come from elsewhere")
    fixture.refresh(clone)
    fixture.merging(clone, "main")
    answer = untouched(fixture, clone, "sync")
    found = [item for item in findings(answer) if item.code == "E-MINT-GIVEN"]
    assert answer.code == 1 and len(found) == 1 and f"text/{drafted[0]}" in found[0].message, told(answer)
    assert f"git mv text/{drafted[0]} text/<number>-" in found[0].next, told(answer)
    assert fixture.recorded() == []


def test_ac_draft_a47165_3_a_registry_that_counts_beside_it_still_mints(world):
    fixture = given(world, text=config(more=SECOND), documents=SECOND_DOCUMENT)
    ran(fixture.tessr(fixture.a, "mint", "dec", "Next"), "a mint in the counting Registry")
    assert sorted(fixture.rows("refs/tessera/alloc/dec")) == [1, 2]
    answer = fixture.tessr(fixture.a, "mint", "rfcs", TITLE)
    assert [item.code for item in findings(answer)] == ["E-MINT-GIVEN"], told(answer)


def test_ac_draft_a47165_3_the_agents_are_told_to_write_such_a_document_by_hand(world):
    fixture = given(world, text=config(more=SECOND), documents=SECOND_DOCUMENT)
    ran(fixture.tessr(fixture.a, "setup", "agents"), "setup agents")
    block = (fixture.a / "AGENTS.md").read_text("utf-8")
    rules = [line for line in block.splitlines() if line.startswith("- ")]
    assert [line for line in rules if "`rfcs`" in line and "by hand" in line and FROM in line], block
    unqualified = '- Create an entry with `tessr mint <registry> "<title>"`, never by hand.'
    assert unqualified not in rules, f"the instruction to mint still covers `rfcs`: {block}"
