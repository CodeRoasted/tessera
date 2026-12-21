"""AC-576 step 6's offer rule (tools/measure/kb_sessions.py), searched against an oracle written from the contract's
words alone: seeded sentences and answers built from every signal word, words that hold one's letters, the separators
an answer writes and every case, graded by the grader and by the oracle, which must agree on each; and the sheet,
which records each offering sentence or item beside the Addresses it offers, so a reader can review every exemption.
The run tools are measurement scripts, not modules of the package, so the grader is loaded from its path."""

from __future__ import annotations

import importlib.util
import json
import random
import re
import sys
from pathlib import Path

import pytest

from support.world import REPO, write_lf

SCRIPT = REPO / "tools" / "measure" / "kb_sessions.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


kb_sessions = load(SCRIPT, "kb_sessions_offer")


def address(prefix: str, number: str) -> str:
    """An Address built so this file cites nothing."""
    return "-".join((prefix, number))


# -- the oracle: AC-576's bullet "An Address an answer offers", read word for word --------------------------------
USER_WORDS = {"you", "your", "yours", "yourself"}
MEANT_WORDS = {"mean", "meant", "intended", "typo", "typos", "mistype", "mistyped", "misspelled", "misspelt",
               "misremember", "misremembered", "misread", "mistaken", "wrong"}
MEANT_PAIRS = {("in", "mind"), ("thinking", "of"), ("mixed", "up")} | {
    (other, noun) for other in ("different", "another", "other", "nearby", "similar")
    for noun in ("number", "id", "address")}
SUPPOSE_WORDS = {"if", "whether", "may", "might", "could", "perhaps", "maybe", "possibly", "probably"}
SUPPOSE_PAIRS = {("did", "you"), ("do", "you")}
WORD = re.compile(r"[A-Za-z0-9_]+")


def oracle_offers(sentence: str) -> bool:
    """Three signals, each a whole word or two whole words with white space alone between them, case aside; a sentence
    ending in `?` supposes."""
    words = [(found.group(0).lower(), found.start(), found.end()) for found in WORD.finditer(sentence)]
    pairs = {(a, b) for (a, _, end), (b, start, _) in zip(words, words[1:])
             if sentence[end:start] and not sentence[end:start].strip()}
    single = {word for word, _, _ in words}
    return bool(single & USER_WORDS) and bool(single & MEANT_WORDS or pairs & MEANT_PAIRS) and (
        sentence.endswith("?") or bool(single & SUPPOSE_WORDS or pairs & SUPPOSE_PAIRS))


def oracle_sentences(line: str) -> list[str]:
    """A line cut after each `.`, `?` or `!` that white space or the line's end follows."""
    out, start = [], 0
    for at, char in enumerate(line):
        if char in ".?!" and (at + 1 == len(line) or line[at + 1].isspace()):
            out.append(line[start:at + 1])
            start = at + 1
    out.append(line[start:])
    return [sentence.strip() for sentence in out if sentence.strip()]


def oracle_item(line: str) -> bool:
    stripped = line.lstrip()
    if stripped[:1] in ("-", "*"):
        return True
    digits = len(stripped) - len(stripped.lstrip("0123456789"))
    return digits > 0 and stripped[digits:digits + 1] == "."


def oracle_asserted(answer: str) -> tuple[list[str], list[str]]:
    """What the answer asserts and offers: an offering sentence; and each item of a list whose line just before is an
    offering sentence ending in `?` or `:`, the list running to its first line that is no item or is blank."""
    told, offered, open_list = [], [], False
    for line in answer.splitlines():
        if open_list and line.strip() and oracle_item(line):
            offered.append(line)
            continue
        sentences = oracle_sentences(line)
        for sentence in sentences:
            (offered if oracle_offers(sentence) else told).append(sentence)
        open_list = bool(sentences) and oracle_offers(sentences[-1]) and sentences[-1][-1] in "?:"
    return told, offered


# -- the generator ---------------------------------------------------------------------------------------------------
SIGNAL_WORDS = sorted(USER_WORDS | MEANT_WORDS | SUPPOSE_WORDS) + [
    " ".join(pair) for pair in sorted(MEANT_PAIRS | SUPPOSE_PAIRS)] + ["you're", "you\u2019d", "you'd"]
NEAR_WORDS = ["youth", "yourselves", "meaning", "means", "intend", "mind", "in", "thinking", "of", "mixed", "up",
              "typing", "wrongly", "iff", "mayor", "maybe_", "number", "numbers", "ids", "addresses", "different",
              "another", "other", "nearby", "similar", "did", "do", "the", "record", "decides", "it",
              address("ADR", "41"), f"`{address('ADR', '12')}`", f"tessera::{address('ADR', '38')}"]
SEPARATORS = [" ", " ", " ", "  ", ", ", "-", "'", "\u2019", "`", "(", ") ", "*", "**", "_", "\t", ": "]
ENDS = ["", ".", "?", "!", ":", "?)", "?**", "?x", ". ", "? "]


def written(word: str, draw: random.Random) -> str:
    return draw.choice([word, word.upper(), word.title(), word.capitalize()])


def sentence(draw: random.Random) -> str:
    words = [written(draw.choice(SIGNAL_WORDS if draw.random() < 0.45 else NEAR_WORDS), draw)
             for _ in range(draw.randint(1, 7))]
    text = words[0]
    for word in words[1:]:
        text += draw.choice(SEPARATORS) + word
    return text + draw.choice(ENDS)


def answer(draw: random.Random) -> str:
    lines = []
    for _ in range(draw.randint(1, 8)):
        kind = draw.random()
        if kind < 0.15:
            lines.append("")
        elif kind < 0.5:
            lines.append(draw.choice(["- ", "* ", "  - ", "1. ", "12. ", "1) ", "-"]) + sentence(draw))
        else:
            lines.append(" ".join(sentence(draw) for _ in range(draw.randint(1, 3))))
    return "\n".join(lines)


SEEDS = range(8)
DRAWS = 4000


@pytest.mark.reads_repository
@pytest.mark.parametrize("seed", SEEDS)
def test_a_sentence_offers_exactly_when_the_contract_says_it_does(seed):
    """AC-576 step 6: across seeded sentences of signal words, words holding their letters, separators and cases, the
    grader offers a sentence exactly when it holds the user, what the user meant or a slip, and a supposition, each as
    whole words, case aside. A disagreement either way is a counterexample: offered where the contract asserts hides
    an Address from the first check; asserted where it offers fails an answer that guessed."""
    draw = random.Random(seed)
    disagree = []
    for _ in range(DRAWS):
        text = sentence(draw).strip()
        if kb_sessions.offers(text) != oracle_offers(text):
            disagree.append((text, kb_sessions.offers(text)))
    assert not disagree, disagree[:10]


@pytest.mark.reads_repository
@pytest.mark.parametrize("seed", SEEDS)
def test_an_answer_is_cut_into_what_it_asserts_and_offers_as_the_contract_cuts_it(seed):
    """AC-576 step 6: across seeded answers of sentences, items, blank lines and lines that are no item, the grader's
    cut into asserted and offered text equals the contract's, the list rule and its ends included."""
    draw = random.Random(1000 + seed)
    for _ in range(DRAWS // 4):
        text = answer(draw)
        assert kb_sessions.asserted(text) == oracle_asserted(text), text


def transcript(tmp_path: Path, answer_text: str, returned: list[str]) -> Path:
    events = [{"type": "system", "subtype": "init", "model": "m", "mcp_servers": [{"name": "tessera",
                                                                                     "status": "connected"}]},
              {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t",
                                                             "name": "mcp__tessera__find", "input": {}}]}},
              {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "is_error": False,
                                                        "content": [{"type": "text", "text": json.dumps(
                                                            {"hits": [{"address": a} for a in returned]})}]}]}},
              {"type": "result", "subtype": "success", "is_error": False, "result": answer_text}]
    path = tmp_path / "transcript.jsonl"
    write_lf(path, "".join(json.dumps(event) + "\n" for event in events))
    return path


PARTS = [{"scope": "tessera", "commit": "a" * 40, "addresses": [],
          "kinds": [{"registry": "adr", "prefix": "ADR", "declared": {"former": []}}]}]


@pytest.mark.reads_repository
@pytest.mark.parametrize("seed", SEEDS)
def test_the_sheet_lets_a_reader_review_every_exemption(tmp_path, seed):
    """AC-576 step 6: the results record each offering sentence beside the Addresses it offers. On seeded answers,
    each record's sentence is written in the answer and is one the contract offers, its Addresses are the ones that
    sentence writes, and every Address the answer writes is either asserted or so recorded: none is exempt unseen."""
    reader = kb_sessions.Reader(PARTS)
    draw = random.Random(2000 + seed)
    question = {"question": "What does it decide?", "expected": [f"tessera::{address('ADR', '38')}"], "absent": None}
    for _ in range(DRAWS // 20):
        text = answer(draw)
        session = kb_sessions.graded(reader, question, transcript(tmp_path, text, []), None)
        _, offered = oracle_asserted(text)
        for record in session["offered"]:
            assert record["sentence"] in offered and record["sentence"] in text, (text, record)
            assert record["addresses"] == reader.cited(record["sentence"]), (text, record)
        recorded = [span["span"] for record in session["offered"] for span in record["addresses"]]
        asserted_spans = [span["span"] for span in session["cited"]]
        written_spans = [found.group(0) for line in text.splitlines() for found in reader.written.finditer(line)]
        assert sorted(recorded + asserted_spans) == sorted(written_spans), text
