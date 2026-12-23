"""Whatever address-shaped span a prompt holds, the Prompt hint answers (AC-599, ADR-22), and what it says of the prompt's other
Addresses stays right.

The fixture declares `DEC-1`, with its sections `alpha` and `beta`, `DEC-2` to `DEC-12`, and the names `Ledger`
(`LEX-1`) and `Clone` (`LEX-2`), read under the cite policy `relaxed`, the default (ADR-7.2): a number written with
leading zeros reads as its Address. `DEC-2` stands in every prompt beside the span tried."""

from __future__ import annotations

import random
import re
from collections import Counter

import pytest

from support.hint import hook_answer, hook_printed
from support.hint_source import Entry, Work, answered, source, work
from support.mcp import Mcp, declare_mcp
from support.world import local_repo_with
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

REGISTRIES = """\
schema = 15

[project]
name = "spans"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[global]
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Names"

[global.rows]
on = "table"
column = "Term"
"""
FILES = {**{f"docs/dec/DEC-{number}.md": f"# DEC-{number} \u2014 Number {number}\n\nBody.\n"
            for number in range(2, 13)},
         "docs/dec/DEC-1.md": "# DEC-1 \u2014 One\n\n## Alpha\n\nBody.\n\n## Beta\n\nBody.\n",
         "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n"
                            "| Ledger | A history. |\n| Clone | A copy. |\n"}
OTHER = ("DEC-2", "address", None)
"""The item of the Address every prompt holds beside the span tried."""


def spans_repo(world):
    return local_repo_with(world, FILES, registries=REGISTRIES, adopt=("docs/dec",))


def prompt(span: str) -> str:
    return f"what does {span} say about DEC-2?"


def items(answer: dict) -> list[tuple[str, str, str | None]]:
    return [(item["address"], item["class"], item["why"]) for item in answer["items"]]


def unresolved(prefix: str, span: str) -> list[tuple[str, str]]:
    """A prefix is declared in its own case: `dec` is no more declared here than `UTF`."""
    return [] if prefix in ("UTF-", "dec-") else [(span, "unresolved")]


def suggested(world, repo, argument: str) -> list[str]:
    """What "did you mean" offers for `tessr brief <argument>`, which refuses it (AC-201)."""
    refused = world.tessr(repo, "brief", argument, "--json")
    assert refused.code == 1, f"tessr brief {argument}: exit {refused.code}\n{refused.out}{refused.err}"
    return [item["address"] for item in refused.error().get("suggestions", [])]


def shown(value: object) -> str | None:
    """A test's id for a span, cut: some are thousands of characters long."""
    return value.encode("unicode_escape").decode()[:24] if isinstance(value, str) else ""


@pytest.mark.parametrize(("span", "offered"), [
    ("DEC-1.nowhere", ["DEC-1.alpha", "DEC-1.beta"]),
    ("DEC-001.nowhere", ["DEC-1.alpha", "DEC-1.beta"]), ("DEC-01.alpa", ["DEC-1.alpha"]),
    ("DEC-01.\u00e9", ["DEC-1.alpha", "DEC-1.beta"]), ("DEC-01.\u0663", ["DEC-1.alpha", "DEC-1.beta"]),
    ("DEC-0001." + "x" * 60, ["DEC-1.alpha", "DEC-1.beta"]), ("LEX-01.x", [])], ids=shown)
def test_a_padded_span_of_a_section_that_is_not_there(world, span, offered):
    # refs: AC-201, AC-599
    """The first span is not padded, the control. The span names what "did you mean" gives for it, else
    itself, unresolved: never the end of the whole answer."""
    repo = spans_repo(world)
    assert suggested(world, repo, span) == offered
    named = items(Service(repo).hint(prompt(span), "worktree"))
    assert named[0] == OTHER, named
    assert [(address, kind) for address, kind, _ in named[1:]] == (
        [(address, "near") for address in offered] or [(span, "unresolved")]), named
    assert all(why == f'did you mean, for "{span}"' for _, kind, why in named if kind == "near"), named


@pytest.mark.parametrize(("span", "offered"), [
    ("DEC-22", ["DEC-12", "DEC-2"]), ("DEC-022", ["DEC-12", "DEC-2"]), ("DEC-022.alpha", ["DEC-12", "DEC-2"]),
    ("LEX-009", ["LEX-2", "LEX-1"]),
    ("DEC-0777", [])], ids=shown)
def test_a_padded_span_of_a_number_never_granted(world, span, offered):
    # refs: AC-201, AC-599
    """The first span is not padded, the control. `DEC-2`, when it is offered too, stays the item of
    its own Address: one item per Address, its first class."""
    repo = spans_repo(world)
    assert suggested(world, repo, span) == offered
    named = items(Service(repo).hint(prompt(span), "worktree"))
    assert named[0] == OTHER, named
    assert [(address, kind) for address, kind, _ in named[1:]] == (
        [(address, "near") for address in offered if address != "DEC-2"] or [(span, "unresolved")]), named


@pytest.mark.parametrize(("prefix", "digits"), [
    ("DEC-", 40), ("DEC-", 4_300), ("LEX-", 4_300), ("DEC-", 4_301), ("DEC-0", 4_301), ("UTF-", 4_301),
    ("dec-", 40), ("dec-", 4_301), ("dec-", 20_000)])
def test_ac599_a_span_whose_number_is_too_long_to_read(world, prefix, digits):
    """Python reads no number of more than 4 300 digits, and "did you mean" tries one digit more; 40 digits
    are the control. No Registry declares `UTF`, nor `DEC` written `dec`, so that span is another tool's and is not named
    (ADR-22.2)."""
    span = prefix + "9" * digits
    named = items(Service(spans_repo(world)).hint(prompt(span), "worktree"))
    assert [(address, kind) for address, kind, _ in named] == [("DEC-2", "address"), *unresolved(prefix, span)], [
        (address[:20], kind) for address, kind, _ in named]


def test_a_prefix_is_declared_in_its_own_case(world):
    # refs: AC-599
    """`dec-2` is offered `DEC-2`; `dec-0777` and a number too long to read, of a prefix no Registry declares as
    written, are named nowhere: by the engine, the command, the hook and the MCP door, and over an import."""
    repo = spans_repo(world)
    offered = [("DEC-2", "near", 'did you mean, for "dec-2"')]
    assert items(Service(repo).hint("what does dec-2 say?", "worktree")) == offered
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    imported = source([Entry("One"), Entry("Two")], [("Ledger",)])
    assert items(answered(imported, "what does dec-2 say?")) == offered
    for span in ("dec-0777", "dec-" + "9" * 20_000):
        printed = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt(span).encode("utf-8"))
        assert printed.code == 0, printed.err[:300]
        assert [items(answer) for answer in (printed.json(), session.data("hint", {"text": prompt(span)}),
                                             answered(imported, prompt(span)))] == [[OTHER]] * 3, span[:12]
        assert hook_answer(world, repo, prompt(span))["hookSpecificOutput"]["additionalContext"].splitlines()[1:] == [
            '- DEC-2 "Number 2"'], span[:12]
        assert hook_printed(world, repo, f"what does {span} say?") == "", span[:12]
    assert session.close() == 0


def test_ac600_a_longer_number_costs_no_more_than_a_longer_word(world):
    """No Entry's number is one edit from a number of 100 digits: "did you mean" spells no neighbour of it. Counted
    (`support.hint_source.work`), never timed: spelling them took 50 s at 4 299 digits. The characters patterns read are
    the clause of AC-600 that is not built: more than twice a word's."""
    service = Service(spans_repo(world))

    def added(letters: str, digit: str) -> Work:
        """The work 300 more characters add."""
        short, long = (work(lambda text: service.hint(text, "worktree"), prompt(letters + digit * size))
                       for size in (100, 400))
        return Work(*(after - before for before, after in zip(short, long)))

    service.hint(prompt("DEC-999"), "worktree")
    word, number = added("word", "s"), added("DEC-", "9")
    assert (word, number) == (added("word", "s"), added("DEC-", "9")), "the count depends on more than the prompt"
    assert number.steps <= 2 * word.steps and number.scans <= 2 * word.scans, (
        f"300 more letters cost {word}, and 300 more digits {number}")


@pytest.mark.parametrize("prefix", ["DEC-", "DEC-0", "NAME-", "UTF-", "dec-"])
def test_ac599_a_span_whose_number_is_too_long_to_read_over_an_import(prefix):
    span = prefix + "9" * 5_000
    named = items(answered(source([Entry("One"), Entry("Two")], [("Ledger",)]), prompt(span)))
    assert [(address, kind) for address, kind, _ in named] == [("DEC-2", "address"), *unresolved(prefix, span)]


LONG = [prefix + "9" * digits for digits in (4_300, 4_301, 20_000) for prefix in ("DEC-", "DEC-0")] + [
    "LEX-" + "9" * 4_300]


def test_ac599_a_number_too_long_to_read_is_unresolved_through_every_door(world):
    """The seven spans AC-599 lists, through `tessr system hint --json`, the MCP door and the hook: `DEC-2` keeps
    the item it has without the span. The hook's note is too short to write the span, and says that one is left out."""
    repo = spans_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    for span in LONG:
        printed = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt(span).encode("utf-8"))
        assert printed.code == 0, (span[:6], len(span), printed.err[:300])
        for answer in (printed.json(), session.data("hint", {"text": prompt(span)})):
            assert items(answer)[0] == OTHER and [(address, kind) for address, kind, _ in items(answer)[1:]] == [
                (span, "unresolved")], (span[:6], len(span))
        note = hook_answer(world, repo, prompt(span))["hookSpecificOutput"]["additionalContext"].splitlines()
        assert note[1:] == ['- DEC-2 "Number 2"', "- not resolved here: (+1 more)"], (span[:6], len(span), note)
    assert session.close() == 0


def test_ac202_ac599_the_hook_names_the_other_address_beside_a_padded_section(world):
    note = hook_answer(world, spans_repo(world), prompt("DEC-001.nowhere"))
    assert '- DEC-2 "Number 2"' in note["hookSpecificOutput"]["additionalContext"].splitlines(), note


def test_ac321_ac599_the_mcp_door_answers_beside_a_padded_section(world):
    repo = spans_repo(world)
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    assert ("DEC-2", "address", None) in items(session.data("hint", {"text": prompt("DEC-001.nowhere")}))
    assert session.close() == 0


@pytest.mark.parametrize("span", ["DEC-001.nowhere", "DEC-022", "DEC-0777", "LEX-01.x"])
def test_ac599_each_door_answers_the_same_beside_a_span_that_names_no_node(world, span):
    """The JSON and the MCP door give the items the engine gives; the hook's note writes `DEC-2` as it does with no
    span; and over an import, whose nodes are others, `DEC-2` keeps the item it has with no span."""
    repo = spans_repo(world)
    expected = items(Service(repo).hint(prompt(span), "worktree"))
    assert expected[0] == OTHER and len(expected) > 1, expected
    printed = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt(span).encode("utf-8"))
    assert (printed.code, items(printed.json())) == (0, expected), printed.err
    declare_mcp(world, repo)
    session = Mcp(world, repo)
    assert items(session.data("hint", {"text": prompt(span)})) == expected
    assert session.close() == 0
    without, beside = (hook_answer(world, repo, prompt(held))["hookSpecificOutput"]["additionalContext"].splitlines()[1]
                       for held in ("the plan", span))
    assert without == beside == '- DEC-2 "Number 2"'
    imported = source([Entry("One"), Entry("Two")], [("Ledger",)])
    assert items(answered(imported, prompt("the plan"))) == [OTHER]
    assert items(answered(imported, prompt(span)))[0] == OTHER


GENERATED = 150


def drawn_span(rng: random.Random) -> str:
    """Prefixes declared, Global, undeclared, in another case and of 1 to 9 characters; numbers held or not, with up to
    5 leading zeros; up to 3 sections, empty, long, of other scripts' letters and digits, or not of the grammar."""
    span = rng.choice(["DEC", "DEC", "LEX", "dec", "Dec", "DE", "A", "UTF", "ABCDEFGH", "ABCDEFGHI"])
    span += f"-{'0' * rng.choice([0, 1, 2, 5])}{rng.choice([0, 1, 2, 3, 9, 12, 13, 99, 10 ** 6])}"
    for _ in range(rng.choice([0, 1, 1, 2, 3])):
        span += "." + rng.choice(["alpha", "Alpha", "beta", "1", "01", "", "-", "--", "_", "a-b", "\u00e9",
                                  "\u0663", "\u00b2", "\u01c5", "\uac00", "z" * 300])
    return span


def test_ac599_every_generated_span_is_answered(world):
    """Each span bare, in code, in quotes, in a path or after a scope. Each prompt is answered, and `DEC-2`, which
    stands before the span, is its first item."""
    service, rng, failed = Service(spans_repo(world)), random.Random(22), {}
    for _ in range(GENERATED):
        written = rng.choice(["{}", "{}", "`{}`", '"{}"', "x/{}", "{}/x", "({}),", "a::{}", "spans::{}", "\n{}\n",
                              "{}-1"]).format(drawn_span(rng))
        try:
            named = items(service.hint(f"DEC-2, then {written}", "worktree"))
        except Exception as crash:  # what the engine turns into E-ENGINE-INTERNAL
            failed[written[:40]] = repr(crash)
        else:
            assert named[0] == OTHER, (written, named)
    assert not failed, f"{len(failed)} of {GENERATED} prompts got no hint, among them {dict(list(failed.items())[:5])}"


def test_ac599_every_generated_span_leaves_the_messages_own_item_as_it_was(world):
    """AC-599's message with each drawn span: `DEC-2` keeps its item, and only an Address the span itself names stands
    before it. A span of a declared prefix that names no node gives what "did you mean" offers for it, else itself."""
    service, rng, seen = Service(spans_repo(world)), random.Random(599), Counter()
    assert items(service.hint("what does say about DEC-2?", "worktree")) == [OTHER]
    for _ in range(4 * GENERATED):
        span = drawn_span(rng)
        answer = service.hint(prompt(span), "worktree")
        named = items(answer)
        assert OTHER in named and all(kind == "address" for _, kind, _ in named[:named.index(OTHER)]), (span, named)
        if not re.fullmatch(r"(DEC|LEX)-0*[1-9][0-9]*(\.[a-z0-9]+(-[a-z0-9]+)*)*", span):
            continue    # a number of zeros alone cites nothing, and a segment outside the grammar ends the span
        try:
            service.brief(span, "worktree")
        except TesseraError as refused:
            offered = [held["address"] for held in refused.diagnostics[0].suggestions if held["address"] != "DEC-2"]
            want = [(address, "near") for address in offered] or [(span, "unresolved")]
            shown = [(address, kind) for address, kind, _ in named if address != "DEC-2"]
            assert shown and shown == want[:len(shown)], (span, named)
            assert answer["not_shown"] == len(want) - len(shown), "the items past the note's bounds are counted"
            seen["near" if offered else "unresolved"] += 1
    assert min(seen["near"], seen["unresolved"]) >= 5, seen
