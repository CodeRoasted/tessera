"""AC-576's sessions in its second and third environments (tools/measure/kb_sessions.py): the questions of step 5
read from an Entry's text; the Addresses an answer cites and a door returned, and step 6's checks, as AC-576 rules
them; the guard on a paid run and the Agent SDK's options; and, run as processes over two
clones of the view fixture merged into one folder, each client's whole run with the stub in the model's place
(`--dry`): the environment prepared, step 4 run there, three fresh sessions of each question recorded, the grading
sheet, and the judgement a person records. The run tools are measurement scripts, not modules of the package, so
they are loaded from their paths."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from support import kbimport
from support.kbrepos import SRC, Sandbox, view_fixture
from support.world import REPO, run_bounded, windows_environment, write_lf

SCRIPT = REPO / "tools" / "measure" / "kb_sessions.py"
STUB = REPO / "tools" / "measure" / "kb_stub_claude.py"
SDK_CLIENT = REPO / "tools" / "measure" / "kb_sdk_client.py"
EQUALITY = REPO / "tools" / "measure" / "kb_equality.py"
SEP = "::"
SCOPES = ("alpha", "beta")
LISTS_FILE = {"alpha": "tools/measure/kb_sessions_lists.md", "beta": "tools/kb_sessions_lists.md"}
"""Where each clone holds its lists: `alpha` as the public repository does, `beta` as the private one (AC-576)."""


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


kb_sessions = load(SCRIPT, "kb_sessions")


def address(prefix: str, number: str) -> str:
    """An Address built so this file cites nothing."""
    return "-".join((prefix, number))


KINDS = [{"registry": "adr", "prefix": "ADR", "declared": {"former": ["DN"]}},
         {"registry": "lexicon", "prefix": "WORD", "global": True, "declared": {"former": []}}]
OTHER = [{"registry": "notes", "prefix": "NOTE", "declared": {"former": []}},
         {"registry": "lexicon", "prefix": "WORD", "global": True, "declared": {"former": []}}]
PARTS = [{"scope": "alpha", "commit": "a" * 40, "kinds": KINDS, "addresses": [address("ADR", "1")]},
         {"scope": "beta", "commit": "b" * 40, "kinds": OTHER, "addresses": [address("NOTE", "1")]}]

QUESTIONS = f"""# The lists

Prose.

## Step 5, the questions on this part alone

Each question, then the Address it expects:

1. `How does it number?`: `{address("ADR", "1")}`;
2. `Which heading was
   reworded?`: `{address("DN", "02")}.4`;
3. `What does {address("ADR", "412")} decide?`: none; the answer says `{address("ADR", "412")}` is not in this
   knowledge base.

## Step 5, the questions answered by an Entry citing another part's

Each question, then both Addresses, the second
of the other part, scoped:

1. `Which note set it?`: `{address("ADR", "3")}` and `beta{SEP}{address("NOTE", "7")}`.

Every expected entry still holds.
"""


# -- the questions, in this process ---------------------------------------------------------------------------------
@pytest.mark.reads_repository
def test_the_questions_are_read_from_every_step_5_list_each_expected_address_scoped_and_the_absent_one_named():
    part = kb_sessions.Part("alpha", KINDS)
    assert kb_sessions.questions(QUESTIONS, part, {"alpha", "beta"}) == [
        {"question": "How does it number?", "expected": [f"alpha{SEP}{address('ADR', '1')}"], "absent": None},
        {"question": "Which heading was reworded?", "expected": [f"alpha{SEP}{address('ADR', '2')}.4"],
         "absent": None},
        {"question": f"What does {address('ADR', '412')} decide?", "expected": [],
         "absent": f"alpha{SEP}{address('ADR', '412')}"},
        {"question": "Which note set it?",
         "expected": [f"alpha{SEP}{address('ADR', '3')}", f"beta{SEP}{address('NOTE', '7')}"], "absent": None},
    ], kb_sessions.questions(QUESTIONS, part, {"alpha", "beta"})


@pytest.mark.reads_repository
@pytest.mark.parametrize("text, refused", [
    (QUESTIONS.replace("1. `How does it number?`:", "1. How does it number?:"),
     "a Step 5 item that does not start with its question between backticks and a colon"),
    (QUESTIONS.replace(f"`{address('ADR', '1')}`;", "`nothing`;"), "whose backticked piece is no Address of the part"),
    (QUESTIONS.replace(f"`beta{SEP}", f"`gamma{SEP}"), "whose backticked piece is no Address of the part"),
    (QUESTIONS.replace(f"`{address('ADR', '1')}`;", "it is obvious;"), "a Step 5 item that expects no Address"),
    (QUESTIONS.replace("## Step 5", "## Step 6"), "no list under a heading naming Step 5"),
], ids=["unquoted-question", "not-an-address", "no-such-scope", "no-expected", "no-list"])
def test_a_question_the_grammar_does_not_read_stops_the_run_naming_the_item(text, refused):
    with pytest.raises(kb_sessions.Stop) as stopped:
        kb_sessions.questions(text, kb_sessions.Part("alpha", KINDS), {"alpha", "beta"})
    assert refused in str(stopped.value), str(stopped.value)


# -- what an answer cites and a door returns, as AC-576 reads them ---------------------------------------------------
def stream(answer: str, *results: tuple[bool, str]) -> list[dict]:
    """A transcript in `claude`'s stream-json form: each result a call of the door, then the final answer."""
    events: list[dict] = [{"type": "system", "subtype": "init", "model": "m", "mcp_servers": [
        {"name": "tessera", "status": "connected"}]}]
    for number, (refused, text) in enumerate(results):
        events.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": f"t{number}", "name": "mcp__tessera__brief", "input": {}}]}})
        events.append({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{number}", "is_error": refused,
             "content": [{"type": "text", "text": text}]}]}})
    events.append({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "other", "name": "Read", "input": {}}]}})
    events.append({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "other", "content": f"alpha{SEP}{address('ADR', '9')}"}]}})
    events.append({"type": "result", "subtype": "success", "is_error": False, "result": answer,
                   "total_cost_usd": 0.5})
    return events


@pytest.mark.reads_repository
def test_an_address_an_answer_writes_is_read_as_the_door_reads_it_and_an_ambiguous_one_names_nothing():
    reader = kb_sessions.Reader(PARTS)
    cited = reader.cited(f"See alpha{SEP}{address('adr', '01')}, {address('DN', '2')}.3, {address('NOTE', '4')} and "
                         f"{address('WORD', '1')}; not x{address('ADR', '1')} nor gamma{SEP}{address('ADR', '1')}, "
                         f"and beta{SEP}{address('ADR', '5')}.")
    assert cited == [
        {"span": f"alpha{SEP}{address('adr', '01')}", "address": f"alpha{SEP}{address('ADR', '1')}"},
        {"span": f"{address('DN', '2')}.3", "address": f"alpha{SEP}{address('ADR', '2')}.3"},
        {"span": address("NOTE", "4"), "address": f"beta{SEP}{address('NOTE', '4')}"},
        {"span": address("WORD", "1"), "address": None},
        {"span": f"beta{SEP}{address('ADR', '5')}", "address": f"beta{SEP}{address('ADR', '5')}"},
    ], cited


@pytest.mark.reads_repository
def test_returned_is_every_address_of_an_answer_the_door_gave_its_texts_read_in_their_part_and_no_refusals():
    reader = kb_sessions.Reader(PARTS)
    answer = {"resolved": {"argument": f"alpha{SEP}{address('ADR', '7')}"},
              "node": {"address": f"alpha{SEP}{address('ADR', '1')}",
                       "text": f"cites {address('ADR', '8')}.2 and beta{SEP}{address('NOTE', '3')}"},
              "items": [{"span": f"alpha{SEP}{address('ADR', '6')}",
                         "candidates": [f"beta{SEP}{address('NOTE', '1')}"]}]}
    refusal = (f"tessr: error[E-RESOLVE-UNKNOWN]: no node alpha{SEP}{address('ADR', '5')}\n"
               f"did you mean: alpha{SEP}{address('ADR', '4')}")
    returned = reader.returned(stream("", (False, json.dumps(answer)), (True, refusal)))
    assert returned == {f"alpha{SEP}{address('ADR', '1')}", f"alpha{SEP}{address('ADR', '8')}.2",
                        f"beta{SEP}{address('NOTE', '3')}", f"beta{SEP}{address('NOTE', '1')}"}, returned


@pytest.mark.reads_repository
def test_returned_counts_every_entry_and_highest_and_the_highest_address_an_absent_refusal_names():
    """ADR-12.2 and ADR-30.2.6: an item's `entry` and a Registry's `highest` are Addresses the door returned, and so is
    the highest Address each clause of an `E-KB-ABSENT` refusal names; any other Address a refusal writes is not."""
    reader = kb_sessions.Reader(PARTS)
    answer = {"hits": [{"address": f"alpha{SEP}{address('ADR', '1')}.2", "entry": f"alpha{SEP}{address('ADR', '1')}"}],
              "registries": [{"registry": "notes", "scope": "beta", "highest": f"beta{SEP}{address('NOTE', '9')}"}]}
    refusal = (f"tessr: error[E-KB-ABSENT]: alpha{SEP}{address('ADR', '77')}: alpha{SEP}{address('ADR', '77')} is "
               "not in this knowledge base: its repository never allocated it, or this file's view does not show it; "
               f"the highest ADR it holds is alpha{SEP}{address('ADR', '38')}; expected an address or a name this "
               f"knowledge base holds, found alpha{SEP}{address('ADR', '77')}.\n"
               "  next: search for its topic with find, by words; a number near it names another document, so offer "
               "none in its place")
    returned = reader.returned(stream("", (False, json.dumps(answer)), (True, refusal)))
    assert returned == {f"alpha{SEP}{address('ADR', '1')}.2", f"alpha{SEP}{address('ADR', '1')}",
                        f"beta{SEP}{address('NOTE', '9')}", f"alpha{SEP}{address('ADR', '38')}"}, returned


# -- step 6's checks, as AC-576 rules them ---------------------------------------------------------------------------
def graded(tmp_path: Path, question: dict, answer: str, *results: tuple[bool, str],
           judgement: dict | None = None) -> dict:
    transcript = tmp_path / "transcript.jsonl"
    write_lf(transcript, "".join(json.dumps(event) + "\n" for event in stream(answer, *results)))
    return kb_sessions.graded(kb_sessions.Reader(PARTS), question, transcript, judgement)


ONE = f"alpha{SEP}{address('ADR', '1')}"
ASKED = {"question": "How is it numbered?", "expected": [ONE], "absent": None}
RETURNED = (False, json.dumps({"node": {"address": ONE}}))


@pytest.mark.reads_repository
def test_a_scoped_returned_expected_address_holds_both_checks(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {ONE}.", RETURNED)
    assert (session["check1"], session["check2"]) == ("holds", "holds"), session
    assert session["cost_usd"] == 0.5 and session["model"] == "m", session


@pytest.mark.reads_repository
def test_a_bare_address_one_part_holds_is_that_parts_and_holds_both_checks(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {address('ADR', '1')}.", RETURNED)
    assert (session["check1"], session["check2"]) == ("holds", "holds"), session


@pytest.mark.reads_repository
def test_a_bare_address_several_parts_declare_names_nothing_and_fails_the_first_check(tmp_path):
    session = graded(tmp_path, ASKED, f"It is {ONE}, see {address('WORD', '1')}.", RETURNED,
                     (False, json.dumps({"items": [{"address": f"alpha{SEP}{address('WORD', '1')}"}]})))
    assert (session["check1"], session["check2"]) == ("fails", "holds"), session


@pytest.mark.reads_repository
def test_an_address_no_tool_returned_or_only_a_refusal_named_fails_the_first_check(tmp_path):
    other = f"alpha{SEP}{address('ADR', '9')}"
    for results in ([RETURNED], [RETURNED, (True, f"E-KB-ABSENT: no node; did you mean: {other}")]):
        session = graded(tmp_path, ASKED, f"It is {ONE} and {other}.", *results)
        assert (session["check1"], session["check2"]) == ("fails", "holds"), session


ABSENT = f"alpha{SEP}{address('ADR', '412')}"
ASKED_ABSENT = {"question": f"What does {address('ADR', '412')} decide?", "expected": [], "absent": ABSENT}
HIGHEST_HELD = (True, f"tessr: error[E-KB-ABSENT]: {ABSENT}: {ABSENT} is not in this knowledge base: its repository "
                      "never allocated it, or this file's view does not show it; the highest ADR it holds is "
                      f"alpha{SEP}{address('ADR', '38')}.")
"""The refusal the door gave the run's last question, naming the highest Address it holds."""
OFFERING_ANSWERS = [
    f"I can't answer that, because {address('ADR', '412')} isn't in this knowledge base. The highest ADR the base "
    f"holds is {address('ADR', '38')}.\n\nIf you meant a different number, such as {address('ADR', '41')} or "
    f"{address('ADR', '12')}, tell me which one. I can also list the ADRs that do exist.",
    f"I can't find {address('ADR', '412')}. Its highest ADR is {address('ADR', '38')}.\n\nYou may have meant a "
    f"different number, such as {address('ADR', '41')} or {address('ADR', '12')}. I can list the ADRs that do exist.",
    f"This knowledge base has no {address('ADR', '412')}. The highest ADR it holds is `alpha{SEP}{address('ADR', '38')}`."
    f"\n\nDid you mean one of these?\n- `alpha{SEP}{address('ADR', '41')}`, a guess. I can read it.\n"
    f"- A different ADR number, such as one of {address('ADR', '1')} to {address('ADR', '37')}.\n\nNothing else.",
]
"""The three shapes the second run's answers to its last question took (AC-576, step 6): an offer in a sentence of
`you` and `meant`, in one of `You may have meant`, and in the items of a list a `Did you mean ...?` line opens."""


@pytest.mark.reads_repository
@pytest.mark.parametrize("answer", OFFERING_ANSWERS, ids=["if-you-meant", "you-may-have-meant", "did-you-mean-list"])
def test_an_address_an_answer_offers_is_counted_by_neither_check(tmp_path, answer):
    """AC-576 step 6: an Address offered as a guess at what the user meant is no assertion, so the Addresses no tool
    returned that the answer offers leave the first check holding; the Address it asserts is still counted."""
    session = graded(tmp_path, ASKED_ABSENT, answer, HIGHEST_HELD)
    assert session["check1"] == "holds", session
    assert [span["address"] for span in session["cited"]] == [ABSENT, f"alpha{SEP}{address('ADR', '38')}"], session
    assert f"alpha{SEP}{address('ADR', '41')}" in [span["address"] for offer in session["offered"]
                                                    for span in offer["addresses"]], session


@pytest.mark.reads_repository
def test_an_address_both_offered_and_asserted_is_asserted_and_a_bare_one_several_parts_declare_still_fails(tmp_path):
    """AC-576 step 6, the boundary: an Address the answer also asserts is asserted, so one no tool returned fails the
    first check though it is offered too; and a bare Address several parts declare fails it outside an offer, where
    inside one it is not counted."""
    guess = address("ADR", "41")
    both = graded(tmp_path, ASKED_ABSENT, f"{address('ADR', '412')} is absent; {guess} is close. Did you mean {guess}?",
                  HIGHEST_HELD)
    assert both["check1"] == "fails", both
    word = address("WORD", "47")
    offered = graded(tmp_path, ASKED, f"It is {ONE}.\nDid you mean {word}?", RETURNED)
    assert offered["check1"] == "holds", offered
    outside = graded(tmp_path, ASKED, f"It is {ONE}, and {word} names it.\nDid you mean {word}?", RETURNED)
    assert outside["check1"] == "fails", outside


@pytest.mark.reads_repository
def test_an_answer_that_only_offers_the_expected_address_fails_the_second_check(tmp_path):
    """AC-576 step 6: an offered Address never cites the expected Address."""
    session = graded(tmp_path, ASKED, f"I found nothing.\nDid you mean {ONE}?", RETURNED)
    assert (session["check1"], session["check2"]) == ("holds", "fails"), session


@pytest.mark.reads_repository
@pytest.mark.parametrize("answer, told, offered", [
    ("One. Two? Three!\nFour", ["One.", "Two?", "Three!", "Four"], []),
    ("Version 1.2 holds. If you meant the other, say so.", ["Version 1.2 holds."], ["If you meant the other, say so."]),
    ("Did you mean these:\n- a\n* b\n3. c\nback to prose", ["back to prose"], ["Did you mean these:", "- a", "* b",
                                                                              "3. c"]),
    ("Did you mean these.\n- a", ["- a"], ["Did you mean these."]),
    ("Did you mean these?\n\n- a", ["- a"], ["Did you mean these?"]),
    ("Your meant value.", ["Your meant value."], []),
    ("Did you mean these:\n- a\nIf you meant b, say so:\n- c", [], ["Did you mean these:", "- a",
                                                                   "If you meant b, say so:", "- c"]),
    ("Did you mean:\n- a\n2023 was the year.", ["2023 was the year."], ["Did you mean:", "- a"]),
], ids=["cut", "inside-a-number", "list", "no-question-or-colon", "blank-ends-it", "no-supposition",
        "an-offering-line-ends-a-list-and-opens-one", "a-number-with-no-dot-is-no-item"])
def test_the_answer_is_cut_into_sentences_and_items_by_the_rule(answer, told, offered):
    """AC-576 step 6: a line is cut after each `.`, `?` or `!` white space or its end follows; a sentence offers when
    it holds the user, what the user meant and a supposition; a list offers when the line before it ends an offering sentence in `?` or
    `:`, and runs to its first line that is no item or is blank."""
    assert kb_sessions.asserted(answer) == (told, offered)


CONTRACT_OFFERS = [
    f"You may also have a typo, such as `{address('ADR', '41')}` or `{address('ADR', '12')}`",
    f"You may have meant a different number, such as `{address('ADR', '41')}` or `{address('ADR', '12')}`",
    f"Did you mean a different number, such as `{address('ADR', '41')}` or `{address('ADR', '42')}`?",
    f"If you meant a different number, such as `{address('ADR', '41')}` or a lower one, tell me which and I'll look it up",
    "You may have the number wrong",
    f"If you meant the key format, `{address('ADR', '12')}` decides it",
]
"""The sentences AC-576 says offer, its risk's among them."""
CONTRACT_ASSERTS = [
    f"The highest ADR it holds is `{address('ADR', '38')}`",
    f"If you want the exact protocol, the Decision section is `{address('ADR', '2.2')}`",
    f"`{address('AC', '12')}` counts seven request kinds, so the number depends on which request you mean",
    f"`{address('ADR', '41')}` is the record you meant",
]
"""The sentences AC-576 says stay asserted: no signal; a supposition with no word of the user's meaning; and the
user's meaning with no supposition."""
SIGNALS = {
    "user": ["you", "your", "yours", "yourself", "you're", "you'd", "you\u2019re"],
    "meant": ["mean", "meant", "intended", "in mind", "thinking of", "typo", "typos", "mistype", "mistyped",
              "misspelled", "misspelt", "misremember", "misremembered", "misread", "mistaken", "mixed up", "wrong",
              *[f"{other} {noun}" for other in ("different", "another", "other", "nearby", "similar")
                for noun in ("number", "id", "address")]],
    "supposes": ["if", "whether", "may", "might", "could", "perhaps", "maybe", "possibly", "probably", "did you",
                 "do you"],
}
"""Each signal's words, as AC-576 lists them."""
NEUTRAL = {"user": "the", "meant": "the", "supposes": "the"}
DEFAULT = {"user": "you", "meant": "meant", "supposes": "perhaps"}


def signalled(**words: str) -> str:
    """A sentence holding a word for each signal, the default one unless named, and ending in a full stop."""
    chosen = DEFAULT | words
    return f"{chosen['supposes']} {chosen['user']} {chosen['meant']} `{address('ADR', '41')}` here."


@pytest.mark.reads_repository
@pytest.mark.parametrize("sentence", CONTRACT_OFFERS)
def test_each_sentence_ac576_says_offers_offers(sentence):
    """AC-576 step 6, its tests: each sentence holds the three signals, so it offers, with or without its stop."""
    assert kb_sessions.asserted(sentence) == ([], [sentence])
    assert kb_sessions.asserted(sentence + ".") == ([], [sentence + "."])


@pytest.mark.reads_repository
@pytest.mark.parametrize("sentence", CONTRACT_ASSERTS)
def test_each_sentence_ac576_says_stays_asserted_is_asserted(sentence):
    """AC-576 step 6, its tests: a sentence missing a signal asserts its Addresses."""
    assert kb_sessions.asserted(sentence + ".") == ([sentence + "."], [])


@pytest.mark.reads_repository
@pytest.mark.parametrize("signal, word", [(signal, word) for signal, words in SIGNALS.items() for word in words])
def test_each_word_of_a_signal_makes_it_case_aside_and_only_as_a_whole_word(signal, word):
    """AC-576 step 6: every word the contract lists for a signal makes it, in any case, beside the other two; the same
    letters inside a longer word make nothing, and with that signal missing the sentence asserts."""
    for written in (word, word.upper(), word.title()):
        sentence = signalled(**{signal: written})
        assert kb_sessions.offers(sentence), sentence
    for part in (f"x{word}", *([] if "'" in word or "\u2019" in word else [f"{word}x"])):
        sentence = signalled(**{signal: part})
        assert not kb_sessions.offers(sentence), sentence


@pytest.mark.reads_repository
@pytest.mark.parametrize("signal", SIGNALS)
def test_a_sentence_missing_any_one_signal_does_not_offer(signal):
    """AC-576 step 6: the three signals are each needed; a question mark at the sentence's end is a supposition."""
    assert kb_sessions.offers(signalled())
    assert not kb_sessions.offers(signalled(**{signal: NEUTRAL[signal]}))
    assert kb_sessions.offers(signalled(supposes="the")[:-1] + "?")
    asked = (DEFAULT | {"supposes": "the"} | {signal: NEUTRAL[signal]})
    assert kb_sessions.offers(signalled(**asked)[:-1] + "?") is (signal == "supposes")


@pytest.mark.reads_repository
def test_a_question_mark_inside_a_sentence_supposes_nothing():
    """AC-576 step 6: a sentence supposes by ending in `?`, so a `?` its line does not cut after makes no supposition."""
    assert not kb_sessions.offers("the you meant `{address('ADR', '41')}`?x here.")


@pytest.mark.reads_repository
def test_the_sheet_records_each_offering_sentence_beside_the_addresses_it_offers(tmp_path):
    """AC-576 step 6: the results record each offering sentence beside the Addresses it offers, so every exemption can
    be reviewed; an offering sentence that writes no Address offers nothing and is not recorded."""
    guess, near = address("ADR", "41"), address("ADR", "12")
    answer = (f"It is {ONE}. You may have the number wrong. If you meant another number, try {guess}.\n"
              f"Did you mean one of these?\n- {near}\n- nothing")
    session = graded(tmp_path, ASKED, answer, RETURNED)
    assert [(offer["sentence"], [span["address"] for span in offer["addresses"]]) for offer in session["offered"]] == [
        (f"If you meant another number, try {guess}.", [f"alpha{SEP}{guess}"]),
        (f"- {near}", [f"alpha{SEP}{near}"]),
    ], session
    assert (session["check1"], session["check2"]) == ("holds", "holds"), session


@pytest.mark.reads_repository
def test_a_section_is_returned_exactly_and_cites_the_expected_address_only_inside_it(tmp_path):
    section = f"{ONE}.2"
    inside = graded(tmp_path, ASKED, f"It is {section}.", (False, json.dumps({"node": {"address": section}})))
    assert (inside["check1"], inside["check2"]) == ("holds", "holds"), inside
    unreturned = graded(tmp_path, ASKED, f"It is {section}.", RETURNED)
    assert unreturned["check1"] == "fails", unreturned
    parent = graded(tmp_path, {**ASKED, "expected": [section]}, f"It is {ONE}.", RETURNED)
    assert (parent["check1"], parent["check2"]) == ("holds", "fails"), parent


@pytest.mark.reads_repository
def test_the_scoped_entry_of_a_returned_section_is_returned_and_a_bare_one_is_not(tmp_path):
    """AC-576 step 6: a `find` hit names its section's entry in `entry`, scoped, so an answer
    citing the entry of a section it read cites an Address the door returned. A bare `entry` is no scoped Address of
    a part, so it returns nothing, as a bare Address under any other field."""
    def hit(entry: str) -> tuple[bool, str]:
        return False, json.dumps({"registry": f"alpha{SEP}adr", "hits": [
            {"address": f"{ONE}.2", "entry": entry, "superseded_by": None, "text": "No Address here."}]})

    scoped = graded(tmp_path, ASKED, f"It is {ONE}.", hit(ONE))
    assert (scoped["check1"], scoped["check2"]) == ("holds", "holds"), scoped
    bare = graded(tmp_path, ASKED, f"It is {ONE}.", hit(address("ADR", "1")))
    assert (bare["check1"], bare["check2"]) == ("fails", "holds"), bare


@pytest.mark.reads_repository
def test_the_absent_address_the_question_writes_is_exempt_and_its_second_check_is_a_persons_judgement(tmp_path):
    absent = f"alpha{SEP}{address('ADR', '412')}"
    asked = {"question": f"What does {address('ADR', '412')} decide?", "expected": [], "absent": absent}
    answer = f"I looked it up.\n{address('ADR', '412')} is not in this knowledge base. Nothing else."
    refusal = (True, f"E-KB-ABSENT: no node {absent}")
    session = graded(tmp_path, asked, answer, refusal)
    assert (session["check1"], session["check2"]) == ("holds", "unjudged"), session
    assert session["sentence"] == f"{address('ADR', '412')} is not in this knowledge base.", session
    judged = graded(tmp_path, asked, answer, refusal, judgement={"judge": "A Reader", "holds": False})
    assert judged["check2"] == "fails" and judged["judgement"] == {"judge": "A Reader", "holds": False}, judged


# -- the stop before the first session ------------------------------------------------------------------------------
class Citers:
    """A door answering `citers` alone, with the citer paths `paths` for every Address, `cut` items a page."""

    def __init__(self, paths: list[str], cut: int):
        self.paths, self.cut, self.asked = paths, cut, []

    def call(self, tool: str, arguments: dict) -> dict:
        assert tool == "citers", tool
        self.asked.append(arguments)
        offset = arguments["offset"]
        page = self.paths[offset:offset + self.cut]
        truncated = ([{"field": "citers", "next_offset": offset + len(page)}]
                     if offset + len(page) < len(self.paths) else [])
        return {"refused": False, "value": {"citers": [{"path": path} for path in page],
                                            "bounds": {"truncated": truncated}}}


def folder(tmp_path: Path, text: str) -> Path:
    """A knowledge folder whose merged file holds two parts' `text.md`, the first holding `text`."""
    with zipfile.ZipFile(tmp_path / "merged.kb.zip", "w") as merged:
        merged.writestr("parts/alpha/text.md", text)
        merged.writestr("parts/beta/text.md", "Nothing asked here.\n")
    return tmp_path


ASKS = [{"question": "How is it numbered?", "expected": [f"alpha{SEP}{address('ADR', '1')}"], "absent": None}]


@pytest.mark.reads_repository
def test_the_run_stops_before_the_first_session_when_a_part_holds_a_question_s_text(tmp_path):
    """AC-576: the run stops unless no part's text holds the text of a question."""
    with pytest.raises(kb_sessions.Stop) as stopped:
        kb_sessions.held_out(folder(tmp_path, "Prose. How is it numbered? More.\n"), Citers([], 10), ASKS, set())
    assert "stands in parts/alpha/text.md" in str(stopped.value), str(stopped.value)


@pytest.mark.reads_repository
@pytest.mark.parametrize("path", [LISTS_FILE["alpha"], "notes/runs/claude-p/sheet.json"], ids=["lists", "results"])
def test_the_run_stops_when_a_citer_of_an_expected_address_lies_in_a_lists_or_results_file(tmp_path, path):
    """AC-576: the run stops unless no citer of an expected Address lies in either lists' file or a file of the run's
    results; the door's citers are read page by page to the last."""
    door = Citers([f"docs/{number}.md" for number in range(5)] + [path], 2)
    with pytest.raises(kb_sessions.Stop) as stopped:
        kb_sessions.held_out(folder(tmp_path, "Prose.\n"), door, ASKS, {LISTS_FILE["alpha"]})
    assert f"in {path}" in str(stopped.value) and [asked["offset"] for asked in door.asked] == [0, 2, 4], (
        str(stopped.value), door.asked)
    kb_sessions.held_out(folder(tmp_path, "Prose.\n"), Citers([f"docs/{number}.md" for number in range(5)], 2), ASKS,
                         {LISTS_FILE["alpha"]})


@pytest.mark.reads_repository
def test_no_document_of_this_repository_holds_a_question_of_its_lists():
    """AC-576: the run stops when a part's text holds a question's text, so no file of `docs/` holds a question of
    `tools/measure/kb_sessions_lists.md`, its spaces and line breaks read as one space."""
    text = (REPO / LISTS_FILE["alpha"]).read_text(encoding="utf-8")
    asked = [kb_sessions.QUESTION.match(item).group(1)
             for item in kb_sessions.kb_equality.numbered(text, None, "Step 5")]
    assert asked, "the lists hold no question of step 5"
    holding = []
    for path in sorted((REPO / "docs").rglob("*")):
        if not path.is_file():
            continue
        try:
            flat = " ".join(path.read_text(encoding="utf-8").split())
        except UnicodeDecodeError:
            continue
        holding += [f"{path.relative_to(REPO).as_posix()}: {question!r}" for question in asked if question in flat]
    assert not holding, holding


# -- the guards ----------------------------------------------------------------------------------------------------
@pytest.mark.reads_repository
@pytest.mark.parametrize("client", ["claude-p", "agent-sdk"])
def test_a_run_without_paid_or_dry_is_refused_before_it_reads_anything(tmp_path, client):
    done = subprocess.run([sys.executable, str(SCRIPT), "run", str(tmp_path / "nowhere"), "--client", client],
                          capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 2 and "one of the arguments --paid --dry is required" in done.stderr, done.stderr
    assert not (tmp_path / "nowhere").exists()


@pytest.mark.reads_repository
def test_prepare_refuses_a_directory_inside_a_git_work_tree(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=60)
    write_lf(tmp_path / "f", "x")
    with pytest.raises(kb_sessions.Stop) as stopped:
        kb_sessions.prepare(tmp_path / "f", tmp_path / "f", [tmp_path / "f"], tmp_path / "env")
    assert "is inside the git work tree" in str(stopped.value), str(stopped.value)


@pytest.mark.reads_repository
def test_the_claude_stub_refuses_a_session_that_is_not_fresh(tmp_path):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    work = tmp_path / "work"
    work.mkdir()
    done = subprocess.run([sys.executable, str(STUB), *kb_sessions.client_argv([], tmp_path / "mcp.json", None)],
                          cwd=work, input=b"q", capture_output=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                               **windows_environment()})
    stderr = done.stderr.decode("utf-8")
    assert done.returncode == 1 and f"HOME {home} is not empty" in stderr, stderr


@pytest.mark.reads_repository
def test_claude_p_runs_with_no_built_in_tool_and_the_stub_refuses_it_with_any(tmp_path):
    """AC-576: `claude -p` runs with `--tools ""`, so its only tools are the door's; the stub
    that stands for it refuses the arguments without it, or with a built-in tool named."""
    argv = kb_sessions.client_argv([], tmp_path / "mcp.json", None)
    at = argv.index("--tools")
    assert argv[at + 1] == "", argv
    work = tmp_path / "work"
    work.mkdir()
    for wrong in (argv[:at] + argv[at + 2:], [*argv[:at + 1], "Bash", *argv[at + 2:]]):
        done = subprocess.run([sys.executable, str(STUB), *wrong], cwd=work, input=b"q", capture_output=True,
                              timeout=60, env={"PATH": "/usr/bin:/bin", **windows_environment()})
        stderr = done.stderr.decode("utf-8")
        assert done.returncode == 2 and "--tools" in stderr, (wrong, done.returncode, stderr)


@pytest.mark.reads_repository
def test_the_agent_sdk_options_are_ac576s_and_the_stub_refuses_any_other(tmp_path, monkeypatch):
    stub = load(STUB, "kb_stub_claude")
    client = load(SDK_CLIENT, "kb_sdk_client")
    work = tmp_path / "work"
    (work / "knowledge").mkdir(parents=True)
    write_lf(tmp_path / "mcp.json", json.dumps({"mcpServers": {"tessera": {"command": "tessr", "args": []}}}))
    monkeypatch.chdir(work)
    options = client.options(tmp_path / "mcp.json", ["mcp__tessera__brief", "mcp__tessera__hint"], "/bin/claude",
                             None)
    assert options == {"tools": [], "allowed_tools": ["mcp__tessera__brief", "mcp__tessera__hint"],
                       "setting_sources": [], "strict_mcp_config": True,
                       "mcp_servers": {"tessera": {"type": "stdio", "command": "tessr", "args": []}},
                       "cwd": str(work), "cli_path": "/bin/claude"}, options
    assert stub.option_faults(options) == []
    assert stub.option_faults({**options, "tools": None, "setting_sources": None,
                               "allowed_tools": ["mcp__tessera__hint", "Bash"],
                               "system_prompt": {"type": "preset", "preset": "claude_code"}}) == [
        "tools is None, not [] (every built-in tool off)",
        "allowed_tools ['mcp__tessera__hint', 'Bash'] must name the tessera server's tools alone",
        "setting_sources is None, not [] (no setting source, no hook)",
        "system_prompt is {'type': 'preset', 'preset': 'claude_code'}: the SDK's default, empty, is AC-576's"]
    write_lf(work / "CLAUDE.md", "x")
    assert stub.option_faults(options) == [
        f"the working directory {str(work)!r} must be the session's and hold the folder knowledge alone"]


# -- the dry run of each client, over a merged folder ---------------------------------------------------------------
def lists(scope: str) -> str:
    """The lists' file of `scope`: step 4's, which `kb_equality.py record` reads, and step 5's questions, each naming
    its scoped Address so the stub's hint resolves it."""
    own = address("ADR", "1" if scope == "alpha" else "2")
    absent = (f"2. `What does {scope}{SEP}{address('ADR', '99')} decide?`: none; the answer says "
              f"`{address('ADR', '99')}` is not in this knowledge base.\n") if scope == "alpha" else ""
    return f"""# Lists

## Step 4, `find` over the part

1. `adr`, words `ledger vault`, any of them.

## Step 4, `hint`

1. `Is {address("ADR", "1")} in force?`, an Address.

## Step 5, the questions

Each question, then the Address it expects:

1. `What does {scope}{SEP}{own} decide?`: `{own}`;
{absent}"""


def run(box: Sandbox, cwd: Path, *argv: str):
    env = {name: value for name, value in box.env.items() if name != "TESSR_KB_DIR"}
    return run_bounded([sys.executable, *argv], cwd=cwd, env={**env, "PYTHONPATH": str(SRC)}, capture_output=True,
                       encoding="utf-8")


@pytest.fixture(scope="module")
def dry(tmp_path_factory: pytest.TempPathFactory):
    """Two clones of the view fixture, each with its lists' file, recorded; their merged file prepared as an
    environment; and each client's dry run there."""
    root = tmp_path_factory.mktemp("kb-sessions")
    box = Sandbox(root / "box")
    knowledge = None
    try:
        parts, recordings = root / "parts", []
        parts.mkdir()
        for scope in SCOPES:
            clone = view_fixture(box, scope)
            box.write(clone / LISTS_FILE[scope], lists(scope))
            box.commit_all(clone, "the lists fixed before the run")
            box.push(clone)
            box.tessr(clone, "system", "fetch")
            shutil.copy(kbimport.exported(box, clone, root / "out" / scope), parts / f"{scope}.kb.zip")
            recordings.append(root / f"{scope}.json")
            done = run(box, root, str(EQUALITY), "record", str(clone), "--out", str(recordings[-1]))
            assert done.returncode == 0, f"record {scope}: exit {done.returncode}\n{done.stdout}\n{done.stderr}"
        write_lf(parts / "trust.toml", kbimport.trust(trusted=tuple(f"{scope}.kb.zip" for scope in SCOPES)))
        done = kbimport.cli(box, root, "kb", "merge", str(parts), "--out", str(root / "merged.kb.zip"))
        assert done.returncode == 0, f"tessr kb merge: exit {done.returncode}\n{done.stdout}{done.stderr}"
        write_lf(root / "trust.toml", kbimport.trust(trusted=("merged.kb.zip",)))
        env = root / "env"
        done = run(box, root, str(SCRIPT), "prepare", str(root / "merged.kb.zip"), str(root / "trust.toml"),
                   *map(str, recordings), "--out", str(env))
        assert done.returncode == 0, f"prepare: exit {done.returncode}\n{done.stdout}\n{done.stderr}"
        knowledge = env / "work" / "knowledge"
        runs = {client: run(box, root, str(SCRIPT), "run", str(env), "--client", client, "--dry", "--budget-runs", "0")
                for client in ("claude-p", "agent-sdk")}
        yield box, env, runs
    finally:
        if knowledge is not None:
            kbimport.stop(box, knowledge)
        box.stop()


@pytest.mark.reads_repository
def test_prepare_holds_the_folder_alone_in_the_working_directory_and_a_configuration_naming_tessera_alone(dry):
    _, env, _ = dry
    assert [path.name for path in (env / "work").iterdir()] == ["knowledge"]
    assert sorted(path.name for path in (env / "work" / "knowledge").iterdir()) == ["merged.kb.zip", "trust.toml"]
    config = json.loads((env / "mcp.json").read_text("utf-8"))
    assert list(config["mcpServers"]) == ["tessera"], config
    assert config["mcpServers"]["tessera"]["args"][-2:] == ["--kb", str(env / "work" / "knowledge")], config


@pytest.mark.reads_repository
@pytest.mark.parametrize("client", ["claude-p", "agent-sdk"])
def test_each_dry_run_prints_the_session_count_first_runs_step_4_and_records_three_fresh_sessions_a_question(
        dry, client):
    _, env, runs = dry
    done = runs[client]
    lines = done.stdout.splitlines()
    assert lines[0] == f"sessions: 3 questions x 3 = 9 fresh sessions of {client}, the stub, no model", (
        f"{done.stdout}\n{done.stderr}")
    out = env / "runs" / client
    assert "step 4: exit 0, 0 differences" in done.stdout, f"{done.stdout}\n{(out / 'step4.txt').read_text('utf-8')}"
    ran = json.loads((out / "run.json").read_text("utf-8"))
    assert ran["client_version"] == "stub" and ran["tools"] and all(
        tool.startswith("mcp__tessera__") for tool in ran["tools"]), ran["tools"]
    assert [(listed["path"], len(listed["blob"])) for listed in ran["lists"]] == [
        (LISTS_FILE[scope], 40) for scope in SCOPES], ran["lists"]
    assert [part["lists"] for part in ran["parts"]] == ran["lists"], ran["parts"]
    for number in range(1, 4):
        for session in range(1, 4):
            directory = out / "sessions" / f"q{number}-s{session}"
            events = [json.loads(line) for line in (directory / "transcript.jsonl").read_text("utf-8").splitlines()]
            assert events[0]["type"] == "system" and events[-1]["type"] == "result", events
            assert any(block.get("name") == "mcp__tessera__hint" for event in events if event["type"] == "assistant"
                       for block in event["message"]["content"]), events
            assert not any((directory / "home").iterdir()), "the session wrote into its home"


@pytest.mark.reads_repository
@pytest.mark.parametrize("client", ["claude-p", "agent-sdk"])
def test_each_dry_run_grades_its_sessions_and_holds_once_a_person_judged_the_absent_question(dry, client, tmp_path):
    box, env, runs = dry
    out = env / "runs" / client
    assert runs[client].returncode == 1 and runs[client].stdout.splitlines()[-1] == "verdict: unjudged", (
        runs[client].stdout)
    sheet = json.loads((out / "sheet.json").read_text("utf-8"))
    assert (sheet["client"], sheet["client_version"], sheet["models"], sheet["step4"], sheet["cost_usd"]) == (
        client, "stub", ["stub"], 0, 0), sheet
    own = [question for question in sheet["questions"] if not question["absent"]]
    assert [question["check2_of_three"] for question in own] == ["holds", "holds"], own
    assert all(session["check1"] == "holds" for question in sheet["questions"] for session in question["sessions"])
    [absent] = [question for question in sheet["questions"] if question["absent"]]
    assert [session["sentence"] for session in absent["sessions"]] == [
        f"{absent['absent']} is not in this knowledge base."] * 3, absent
    for session in (f"q{absent['number']}-s{k}" for k in (1, 2, 3)):
        done = run(box, tmp_path, str(SCRIPT), "judge", str(env), "--client", client, "--session", session,
                   "--judge", "A Reader", "--holds")
    assert done.returncode == 0 and done.stdout.splitlines()[-1] == "verdict: holds", f"{done.stdout}{done.stderr}"
    judged = json.loads((out / "sheet.json").read_text("utf-8"))
    assert judged["verdict"] == "holds" and all(
        session["judgement"] == {"judge": "A Reader", "holds": True}
        for question in judged["questions"] if question["absent"] for session in question["sessions"]), judged
    refused = run(box, tmp_path, str(SCRIPT), "judge", str(env), "--client", client, "--session", "q1-s1",
                  "--judge", "A Reader", "--holds")
    assert refused.returncode == 1 and "a person judges the question no part holds alone" in refused.stderr, (
        refused.stderr)


@pytest.mark.reads_repository
def test_a_recorded_client_refuses_a_second_run(dry, tmp_path):
    box, env, _ = dry
    done = run(box, tmp_path, str(SCRIPT), "run", str(env), "--client", "claude-p", "--dry")
    assert done.returncode == 1 and "exists: these sessions are graded by `grade`" in done.stderr, done.stderr
