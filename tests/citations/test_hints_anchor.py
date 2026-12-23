"""The title class's anchor (ADR-22.2.1, AC-201 as amended): a title run names its entry only when it holds every
token of the title's least use, a token's use being how many resolving entries' documents hold it, then how many
titles of the title table hold it. Two small fixtures, one English and one French, in which every document holds the
language's function words, so a run of them alone is exactly the false match the rule ends."""

from __future__ import annotations

from pathlib import Path

from support.hint import hook_answer
from support.world import local_repo_with
from tessr.foundation import notes

REGISTRIES = """\
schema = 15

[project]
name = "anchors"

[registries.dec]
prefix = "{prefix}"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
# Every English document holds "is the", "and the" and "of a".
ENGLISH_BODY = "This is the text of a decision, and the reader keeps it."
# Each entry: its title, then the words its body adds. The use each anchor gets, as (documents, titles):
# DEC-1 minting (2, 2) under ledger (3, 1): documents order first; DEC-2 check (1, 1); DEC-3 brief (1, 1);
# DEC-4 quota and cursor tie at (1, 1); DEC-5 crane (2, 1) under harbor (2, 2): titles break a tie on documents;
# DEC-9 barge (2, 2) under ferry and locks (3, 1): documents order first. No word of these is in more than half of the
# documents, so none is common.
ENGLISH = {
    1: ("Minting and the ledger", ""),
    2: ("Check is the gate", ""),
    3: ("Brief of a commit", ""),
    4: ("Quota mirror cursor window", ""),
    5: ("Harbor signal crane", ""),
    6: ("Harbor dues", "The ledger, the mirror and the signal."),
    7: ("Assorted remarks", "A ledger, a mirror, a signal, a crane, a gate and a commit."),
    8: ("Minting window", "A signal."),
    9: ("Barge ferry and locks", ""),
    10: ("Barge rates", "A ferry and locks."),
    11: ("Further remarks", "A ferry and locks."),
}
# Every French document holds "de la"; FR-1's anchor is "revue" (1, 1), under "file" (2, 1); FR-4's is "relecture"
# (1, 1), under "liste" (2, 2) and "hebdomadaire" (2, 1).
FRENCH_BODY = "Ceci est le texte de la décision, et le lecteur la garde."
FRENCH = {
    1: ("Revue de la file", ""),
    2: ("Notes diverses", "Une file d'attente hebdomadaire."),
    3: ("Liste des tâches", ""),
    4: ("Relecture de la liste hebdomadaire", ""),
}


def anchor_repo(world, entries: dict[int, tuple[str, str]], body: str, prefix: str) -> Path:
    files = {f"docs/dec/{prefix}-{number}.md": f"# {prefix}-{number} — {title}\n\n{body} {extra}\n"
             for number, (title, extra) in entries.items()}
    return local_repo_with(world, files, registries=REGISTRIES.format(prefix=prefix),
                           adopt=("docs/dec",))


def items(world, repo: Path, text: str) -> list[dict]:
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=text.encode("utf-8"))
    assert result.code == 0 and result.err == "", f"tessr system hint {text!r}: exit {result.code}\n{result.out}{result.err}"
    return result.json()["items"]


def named(world, repo: Path, text: str) -> list[tuple[str, str | None]]:
    return [(item["address"], item["why"]) for item in items(world, repo, text)]


def anchor(item: dict) -> list[tuple[str, int, int]]:
    """An item's anchor as (token, documents, titles), as listed: in the title's token order, each token once
    (ADR-22.2.1)."""
    return [(token["token"], token["documents"], token["titles"]) for token in item["anchor"]]


def test_a_run_holding_the_anchor_names_its_entry_with_a_second_word_that_is_not_common(world):
    # refs: AC-201
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    assert named(world, repo, "keep it and the rest") == [], '"and the" named DEC-1 "Minting and the ledger"'
    assert named(world, repo, "when minting and then") == [], "a run of the anchor and a common word named DEC-1"
    assert named(world, repo, "when barge ferry and then") == [("DEC-9", 'title words "barge ferry and"')], \
        "a run holding the anchor did not name DEC-9, or its documents count did not order first"


def test_two_anchor_tokens_that_tie_name_the_entry_only_on_a_run_holding_both(world):
    # refs: AC-201
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    assert named(world, repo, "a quota mirror view") == [], "a run holding quota without cursor named DEC-4"
    assert named(world, repo, "the mirror cursor window") == [], "a run holding cursor without quota named DEC-4"
    assert named(world, repo, "the quota mirror cursor") == [("DEC-4", 'title words "quota mirror cursor"')]


def test_the_titles_count_orders_tokens_the_documents_count_ties(world):
    # refs: AC-201
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    assert named(world, repo, "the harbor signal") == [], "a run without crane, the anchor, named DEC-5"
    assert named(world, repo, "a signal crane") == [("DEC-5", 'title words "signal crane"')], \
        "crane, in fewer titles than harbor, is not DEC-5's anchor alone"


def test_the_recorded_false_matches_on_is_the_and_and_the_name_nothing(world):
    """Recorded on 2026-11-01 against two titles the fixture holds as written, so the prompt is the recorded one."""
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    assert named(world, repo, "what is the plan and the next step") == [], \
        '"is the" named "Check is the gate", or "and the" named "Minting and the ledger"'


def test_the_recorded_false_match_on_of_a_names_nothing(world):
    """Recorded on 2026-11-01 against a title the fixture holds as written; the run of the whole title still names
    it."""
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    assert named(world, repo, "this is the end of a run") == [], \
        '"of a" named "Brief of a commit", or "is the" named "Check is the gate"'
    assert named(world, repo, "show me the brief of a commit") == [("DEC-3", 'title words "brief of a commit"')]


def test_a_french_run_names_its_entry_with_two_words_that_are_not_common(world):
    # refs: AC-201
    repo = anchor_repo(world, FRENCH, FRENCH_BODY, "FR")
    assert named(world, repo, "la suite de la semaine") == [], '"de la" named FR-1 "Revue de la file"'
    assert named(world, repo, "la revue de la semaine") == [], "the anchor and two common words named FR-1"
    assert named(world, repo, "la relecture de la liste") == [("FR-4", 'title words "relecture de la liste"')]


def test_the_json_item_lists_each_anchor_token_with_its_two_counts(world):
    # refs: AC-201
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    [barge] = items(world, repo, "when barge ferry and then")
    assert anchor(barge) == [("barge", 2, 2)], barge
    [quota] = items(world, repo, "the quota mirror cursor")
    assert anchor(quota) == [("quota", 1, 1), ("cursor", 1, 1)], quota
    [crane] = items(world, repo, "a signal crane")
    assert anchor(crane) == [("crane", 2, 1)], crane


def test_the_note_does_not_name_the_anchor(world):
    # refs: AC-201
    """AC-202's note is unchanged by the anchor: a title item's line is its address, title and matched span."""
    repo = anchor_repo(world, ENGLISH, ENGLISH_BODY, "DEC")
    printed = hook_answer(world, repo, "the quota mirror cursor")
    golden = notes.HEADER + '\n- DEC-4 "Quota mirror cursor window" (title words "quota mirror cursor")'
    assert printed["hookSpecificOutput"]["additionalContext"] == golden, printed
    assert printed["systemMessage"] == 'tessr: 1 relevant: DEC-4 "Quota mirror cursor window"', printed
    assert world.tessr(repo, "system", "hint", "the quota mirror cursor").out.rstrip("\n") == golden
