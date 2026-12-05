"""AC-42 template grammar (unit level), AC-43 reversible template: the tabled outcomes, the round trip over
n in 1..100 000 and the AC-32 fixture's heading texts, and a seeded fuzz over generated templates; the name title a
proposed name renders (UG-16.2, AC-214)."""

from __future__ import annotations

import random

import pytest

from support.slugs import FIXTURE, fixture_heading_texts
from tessr.config.template import NOT_NUMBERED, NUMBERED, REFUSED, check, name_title, parse_template
from tessr.foundation.slug import POLICIES

TABLE_TEMPLATES = ["{PREFIX}-{n}.md", "{n:04}-{title}.md", "{n}-{title}/README.md"]

BROKEN = [
    ("T1", "{title}.md"), ("T1", "{n}-{n:02}.md"), ("T1", ""), ("T1", "{{n}}.md"),
    ("T2", "{title}-{n}-{title}.md"), ("T2", "{PREFIX}{PREFIX}-{n}.md"),
    ("T3", "{n}{title}.md"), ("T3", "{title}{n:03}.md"), ("T3", "{title}0{n}.md"), ("T3", "{title}12{n:02}.md"),
    ("T4", "{n}1.md"), ("T4", "{PREFIX}-{n:02}0-{title}.md"),
    ("T5", "/{n}.md"), ("T5", "a\\{n}.md"), ("T5", "docs//{n}.md"), ("T5", "../{n}.md"), ("T5", "./{n}.md"),
    ("T5", "{n}/./x.md"),
    ("T6", "{n}.txt"), ("T6", "{n}-{title}"), ("T6", "{n}.MD"),
    ("T7", "{date}-{n}.md"), ("T7", "{n:4}.md"), ("T7", "{n:00}.md"), ("T7", "{n:010}.md"), ("T7", "{n"),
    ("T7", "x}{n}.md"), ("T7", "{{n}.md"), ("T7", "{Title}-{n}.md"),
]


@pytest.mark.parametrize("rule,source", BROKEN, ids=[f"{rule}:{source}" for rule, source in BROKEN])
def test_ac42_each_rule_refuses(rule, source):
    broken = check(source)
    assert broken is not None, f"{source!r} validated; expected a {rule} refusal"
    assert broken.rule == rule, f"{source!r}: expected {rule}, found {broken.rule} ({broken.why})"


@pytest.mark.parametrize("source", TABLE_TEMPLATES + ["{{draft}}-{n}.md", "{PREFIX}{n}.md", "{n}{PREFIX}{title}.md",
                                                      "a.{n}/{title}.md", "{title}-{n:09}.md", "{n}-x}}.md",
                                                      "{title}-1{n}.md", "{title}{PREFIX}0{n}.md",
                                                      "{title}-0{n}.md", "{title}{PREFIX}{n}.md"])
def test_ac42_valid_templates(source):
    assert check(source) is None, f"{source!r} refused: {check(source)}"


TABLE = {
    "{PREFIX}-{n}.md": ({"DEC-12.md": 12}, ["notes.md", "DEC-x.md"], ["DEC-012.md", "DEC-0.md"], "DEC-4.md"),
    "{n:04}-{title}.md": ({"0003-use-postgres.md": 3, "12345-x.md": 12345}, ["README.md", "0003-.md"],
                          ["03-x.md", "0000-x.md"], "0004-use-postgres.md"),
    "{n}-{title}/README.md": ({"7-auth/README.md": 7}, ["7-auth/notes.md"], ["07-auth/README.md"],
                              "4-use-postgres/README.md"),
}


@pytest.mark.parametrize("source", TABLE)
def test_ac43_tabled_outcomes(source):
    numbered, not_numbered, refused, minted = TABLE[source]
    bound = parse_template(source).bind("DEC")
    for locator, number in numbered.items():
        outcome = bound.parse(locator)
        assert (outcome.kind, outcome.number) == (NUMBERED, number), f"{source} {locator}: {outcome}"
    for locator in not_numbered:
        assert bound.parse(locator).kind == NOT_NUMBERED, f"{source} {locator}: {bound.parse(locator)}"
    for locator in refused:
        assert bound.parse(locator).kind == REFUSED, f"{source} {locator}: {bound.parse(locator)}"
    assert bound.render(4, "Use Postgres") == minted


def test_fixture_heading_texts_are_read():
    titles = fixture_heading_texts()
    assert len(titles) >= 100, f"only {len(titles)} heading texts read from {FIXTURE / 'inputs'}"
    assert "Décision finale" in titles and "Straße" in titles, titles[:20]


@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize("source", TABLE_TEMPLATES)
def test_ac43_round_trip_over_fixture_titles(source, policy):
    """One table template under one slug policy per test, every fixture title and n in 1..100 000 each: pure
    computation in this process, with no clock and no other process, so it runs in the parallel half, where the load
    of other tests cannot change its verdict, its six parts spread over the workers."""
    bound = parse_template(source).bind("DEC")
    for title in fixture_heading_texts():
        render = bound.renderer(title, policy)
        for number in range(1, 100_001):
            locator = render(number)
            outcome = bound.parse(locator)
            assert outcome.kind == NUMBERED and outcome.number == number, (
                f"{source} policy={policy} title={title!r} n={number}: rendered {locator!r}, parsed {outcome}")


_LITERALS = ["-", "_", ".", "x", "DEC", "doc-", "a.b", "/", "0", "12", "~", "é", " ", "{{", "}}", "-0", "z9"]
_TITLES_ALPHABET = list("abcXYZ019-_ ./\\é́ßİı日⃝\u200b?#{}") + ["\U0001F680", "٣", "Ⅻ", "ﬁ"]


def _generated_template(rng: random.Random) -> str:
    number = rng.choice(["{n}", "{n:0%d}" % rng.randint(1, 9)])
    pieces = [number]
    for field in ("{title}", "{PREFIX}"):
        if rng.random() < 0.6:
            pieces.insert(rng.randint(0, len(pieces)), field)
    out = []
    for piece in pieces:
        if rng.random() < 0.7:
            out.append(rng.choice(_LITERALS))
        out.append(piece)
    out.append(rng.choice(["", "-", "/x", "/index"]) + ".md")
    return "".join(out)


def test_ac43_fuzz_round_trip_over_generated_templates():
    """Seeded: 4 000 generated templates; every valid one round-trips 40 random (n, title) pairs, under a
    random slug policy each, to a relative POSIX path."""
    rng = random.Random(20261025)
    valid = 0
    for _ in range(4000):
        source = _generated_template(rng)
        if check(source) is not None:
            continue
        valid += 1
        bound = parse_template(source).bind(rng.choice(["DEC", "X", "RM2"]))
        for _ in range(40):
            number = rng.choice([1, 2, 9, 10, 99, 100, rng.randint(1, 10**12)])
            title = "".join(rng.choice(_TITLES_ALPHABET) for _ in range(rng.randint(1, 30))).strip() or "t"
            policy = rng.choice(POLICIES)
            locator = bound.render(number, title, policy)
            outcome = bound.parse(locator)
            assert outcome.kind == NUMBERED and outcome.number == number, (
                f"template {source!r} prefix {bound.prefix} policy {policy} title {title!r} n={number}: "
                f"rendered {locator!r}, parsed {outcome}")
            components = locator.split("/")
            assert "\\" not in locator and all(part not in ("", ".", "..") for part in components), (
                f"{source!r} rendered {locator!r}, not a relative POSIX path")
    assert valid >= 1000, f"only {valid} of 4000 generated templates were valid; the generator is too narrow"


NAME_TITLES = [
    ("DEC-18: Export schema 18", 18, "Export schema 18"), ("DEC-18 — Export schema 18", 18, "Export schema 18"),
    ("DEC-018 Export schema 18", 18, "Export schema 18"), ("18. Export schema 18", 18, "Export schema 18"),
    ("DEC-18 – Export", 18, "Export"), ("DEC-18 - Export", 18, "Export"), ("DEC-18:\tExport", 18, "Export"),
    ("018: Export", 18, "Export"), ("DEC-18 —", 18, ""), ("DEC-18", 18, ""), ("18", 18, ""), ("DEC-18:", 18, ""),
    ("DEC-17: Export", 18, "DEC-17: Export"), ("DEC-18-export", 18, "DEC-18-export"),
    ("3 little pigs", 3, "3 little pigs"), ("DEC-180 Export", 18, "DEC-180 Export"),
    ("DEC-18Export", 18, "DEC-18Export"), ("Wire format", 6, "Wire format"), ("", 1, ""),
    ("dec-18: Export", 18, "dec-18: Export"),
]


@pytest.mark.parametrize("title,number,expected", NAME_TITLES, ids=[f"{t!r}@{n}" for t, n, _ in NAME_TITLES])
def test_ac214_name_title_drops_only_an_exact_id_lead(title, number, expected):
    assert name_title(title, ("DEC",), number) == expected, f"{title!r} for {number}: expected {expected!r}"


FORMER_LEADS = [
    ("CRIT-14 — Title", 14, "Title"), ("REQ-14 — Title", 14, "Title"), ("AC-14: Title", 14, "Title"),
    ("14. Title", 14, "Title"), ("CRIT-13 — Title", 14, "CRIT-13 — Title"), ("ADR-14 — Title", 14, "ADR-14 — Title"),
    ("CRIT-14", 14, ""),
]


@pytest.mark.parametrize("title,number,expected", FORMER_LEADS, ids=[f"{t!r}@{n}" for t, n, _ in FORMER_LEADS])
def test_adr8_a_row_title_drops_an_id_lead_in_any_prefix_the_registry_held(title, number, expected):
    """ADR-8.2's row title: the lead read in the declared prefix, the Desired state's or a former one, or as digits;
    a lead naming another number, or another registry's prefix, is kept whole."""
    assert name_title(title, ("REQ", "CRIT", "AC"), number) == expected, (
        f"{title!r} for {number} under REQ, CRIT, AC: expected {expected!r}")
