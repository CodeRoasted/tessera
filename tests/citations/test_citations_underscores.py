"""An id between underscores that markdown shows as emphasis is a Citation, and between any others it is none
(ADR-7.2): read by `tessr check` and `tessr brief`, on one small repository, each text beside its twin in asterisks.

Three proofs that no list of cases gives: over seeded texts whose emphasis is built, not parsed, the two spellings read
alike; over seeded soups of underscores, the ids read are those a reader sees once each paired underscore is a mark; and
a soup that holds no emphasis reads as the build before did (`tests/fixtures/underscores/no_emphasis.json`)."""

from __future__ import annotations

import json
import random
import re

from support.underscores import MARK, SCORE, STAR, judged, places, scored, write_both
from support.view import ok
from support.world import FIXTURES, FORMS_REGISTRIES, local_repo_with, strict_policy, write_lf
from tessr.citations.directives import IGNORE
from tessr.documents.markdown import plain_text_sources

GONE = "DEC-999"
"""An id no Ledger granted: `E-CITE-UNKNOWN` wherever it is read."""
REGISTRIES = strict_policy(FORMS_REGISTRIES, "spec")
"""`dec` under the cite policy `relaxed`, `spec`, whose sections are numbered, under `strict`."""
DOCUMENTS = {"docs/dec/DEC-1.md": "# DEC-1 — One\n\n## Context\n\nText.\n",
             "docs/dec/DEC-2.md": "# DEC-2 — Two\n\nText.\n",
             "docs/spec/SPEC-1.md": "# SPEC-1 — Spec\n\n## 1 Scope\n\nText.\n"}


def fixture(world):
    return local_repo_with(world, DOCUMENTS, REGISTRIES, adopt=("docs/dec", "docs/spec"))


def read(world, texts: dict[str, str]) -> dict[str, dict[str, list[tuple]]]:
    """What `check` finds in each text of `texts`, in both spellings."""
    repo = fixture(world)
    write_both(repo, texts)
    world.commit_all(repo, "each text in its two spellings")
    return judged(world.tessr(repo, "check", "--json").json()["errors"])


def spots(found: list[tuple]) -> list[tuple[int, int, str]]:
    return [(line, column, code) for line, column, code, *_ in found]


def cite_alike(world, texts: dict[str, str]) -> None:
    """Every `DEC-999` of each text is a Citation of an id nobody granted, at its first letter, in both spellings."""
    found = read(world, texts)
    expected = {name: [(*place, "E-CITE-UNKNOWN") for place in places(text, GONE)] for name, text in texts.items()}
    assert all(expected.values()), expected
    assert {name: spots(item) for name, item in found[STAR].items()} == expected
    assert {name: spots(item) for name, item in found[SCORE].items()} == expected
    assert found[SCORE] == found[STAR]


SHAPES = {
    "one": "~DEC-999~", "two": "~~DEC-999~~", "three": "~~~DEC-999~~~", "opening": "~DEC-999 is old~",
    "closing": "~see DEC-999~", "bold-closing": "~~see DEC-999~~", "between": "~see DEC-999 again~",
    "both-ends": "~DEC-999 and DEC-999~", "in-asterisks": "*~DEC-999~*", "round-asterisks": "~*DEC-999*~",
    "bold-asterisks": "**~DEC-999~**", "nested": "~see ~~DEC-999~~ now~", "in-brackets": "(~DEC-999~)",
    "in-quotes": "\"~DEC-999~\"", "comma": "~DEC-999~, then", "stop": "~DEC-999~.", "stop-inside": "~see DEC-999.~",
    "possessive": "~DEC-999~'s end", "dash-after": "~DEC-999~-based", "twice": "~DEC-999~ and ~DEC-999~",
    "after-accents": "é ~DEC-999~", "beside-a-span": "`x` ~DEC-999~ `y`", "strong-in-one": "~~~DEC-999~~ is old~",
    "a-mark-left-before": "~~DEC-999~", "a-mark-left-after": "~DEC-999~~",
}


def test_every_shape_of_emphasis_cites_as_asterisks_do(world):
    # refs: ADR-7.2, UGD-8.2, AC-draft-32c1f8-8
    cite_alike(world, {name: f"# A\n\nWords, {text}\n" for name, text in SHAPES.items()})


PLACES = {
    "paragraph": "# A\n\nWords ~DEC-999~ here.\n",
    "first-of-a-line": "# A\n\n~DEC-999~ here.\n",
    "heading": "# A\n\n## On ~DEC-999~\n\nText.\n",
    "closed-heading": "# A\n\n## ~DEC-999~ ##\n\nText.\n",
    "underlined-heading": "# A\n\nOn ~DEC-999~\n------\n\nText.\n",
    "header-cell": "# A\n\n| ~DEC-999~ | b |\n|---|---|\n| c | d |\n",
    "body-cell": "# A\n\n| a | b |\n|---|---|\n| c | ~see DEC-999~ |\n",
    "cell-after-a-pipe": "# A\n\n| a | b |\n|---|---|\n| c \\| c | ~DEC-999~ |\n",
    "list-item": "# A\n\n- ~DEC-999~ here\n- b\n",
    "numbered-item": "# A\n\n1. a\n2. ~DEC-999~\n",
    "item-in-an-item": "# A\n\n- a\n  - b ~DEC-999~\n",
    "second-paragraph-of-an-item": "# A\n\n- a\n\n  then ~DEC-999~\n",
    "quote": "# A\n\n> Said ~DEC-999~.\n",
    "item-in-a-quote": "# A\n\n> - Said ~DEC-999~.\n",
    "link-text": "# A\n\n[~DEC-999~](https://example.invalid/) and [see ~DEC-999~ now](https://example.invalid/).\n",
    "round-a-link": "# A\n\n~[DEC-999](https://example.invalid/)~\n",
    "reference-text": "# A\n\n[~DEC-999~][r]\n\n[r]: https://example.invalid/\n",
    "ends-on-the-next-line": "# A\n\nWords ~DEC-999\nis old~ now.\n",
    "began-on-the-line-before": "# A\n\nWords ~now see\nDEC-999~ here.\n",
    "over-three-lines": "# A\n\n~~DEC-999\nand\nDEC-999~~\n",
    "over-two-lines-of-a-quote": "# A\n\n> ~DEC-999\n> and DEC-999~\n",
    "over-two-lines-of-an-item": "# A\n\n- ~DEC-999\n  and DEC-999~\n",
    "over-a-lazy-line": "# A\n\n> ~DEC-999\nand DEC-999~\n",
    "over-two-lines-of-a-heading": "# A\n\n~DEC-999\nand DEC-999~\n======\n",
    "indented": "# A\n\n   ~DEC-999~\n",
    "after-front-matter": "---\ntitle: a\n---\n# A\n\n~DEC-999~\n",
}


def test_every_place_of_a_document_cites_as_with_asterisks(world):
    # refs: ADR-7.2, UGD-8.2, AC-draft-32c1f8-8
    cite_alike(world, PLACES)


def test_a_file_whose_lines_end_in_a_carriage_return_cites_as_with_asterisks(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = fixture(world)
    write_both(repo, {"a": ""})
    for folder, mark in ((STAR, b"*"), (SCORE, b"_")):
        (repo / "docs" / folder / "a.md").write_bytes(b"# A\r\n\r\n~DEC-999\r\nand DEC-999~\r\n".replace(b"~", mark))
    world.commit_all(repo, "carriage returns")
    found = judged(world.tessr(repo, "check", "--json").json()["errors"])
    assert spots(found[STAR]["a"]) == [(3, 2, "E-CITE-UNKNOWN"), (4, 5, "E-CITE-UNKNOWN")]
    assert found[SCORE] == found[STAR]


PAIRED_BY_NOBODY = {
    "inside-a-word": "my_DEC-999_file", "word-after": "_DEC-999_file", "word-before": "my_DEC-999_",
    "never-closed": "_DEC-999", "never-opened": "DEC-999_", "closed-in-the-next-paragraph": "_DEC-999\n\nend_",
    "escaped": "\\_DEC-999\\_", "escaped-opener": "\\_DEC-999_", "escaped-closer": "_DEC-999\\_",
    "spaced": "_ DEC-999_",
    "word-after-inside": "_DEC-999_file is old_", "word-before-inside": "_see my_DEC-999_",
    "two-ids-joined": "_DEC-1_DEC-999_", "digits-after": "_DEC-999_9_", "letters-before": "_xDEC-999_",
}


def test_an_underscore_that_marks_no_emphasis_is_a_letter_of_the_word(world):
    # refs: ADR-7.2, UGD-8.2, AC-draft-32c1f8-8
    found = read(world, {name: f"# A\n\nWords, {text}\n" for name, text in PAIRED_BY_NOBODY.items()})
    assert found[SCORE] == {}


UNREAD = {
    "span": "# A\n\n`_DEC-999_` and _`DEC-999`_\n",
    "fence": "# A\n\n```\n_DEC-999_\n```\n",
    "indented-code": "# A\n\n    _DEC-999_\n",
    "html-block": "# A\n\n<div>\n_DEC-999_\n</div>\n",
    "html-attribute": "# A\n\nA <b title=\"_DEC-999_\">word</b>.\n",
    "destination": "# A\n\n[a](https://example.invalid/_DEC-999_) and _[a](https://example.invalid/DEC-999)_\n",
    "definition": "# A\n\n[a][r]\n\n[r]: https://example.invalid/_DEC-999_\n",
    "front-matter": "---\nsee: _DEC-999_\n---\n# A\n",
}


def test_code_html_destinations_and_front_matter_cite_nothing(world):
    # refs: ADR-7.2, UGD-8.2, AC-draft-32c1f8-8
    assert read(world, UNREAD)[SCORE] == {}


def test_in_a_file_that_is_not_markdown_an_underscore_is_a_letter(world):
    # refs: ADR-7.2, UGD-8.2, AC-draft-32c1f8-8
    repo = fixture(world)
    for suffix in (".txt", ".py", ".yaml"):
        write_both(repo, {"a": "# ~DEC-999~ and ~~see DEC-999~~\n"}, suffix)
    world.commit_all(repo, "texts read whole")
    errors = world.tessr(repo, "check", "--json").json()["errors"]
    assert sorted(error["location"] for error in errors) == sorted(
        f"docs/star/a{suffix}:1:{column}" for suffix in (".txt", ".py", ".yaml") for column in (4, 23))


# -- each kind of id ---------------------------------------------------------------------------------------------------

KINDS = {
    "section": ("~DEC-1.9~", "E-CITE-SECTION"), "section-in-bold": ("~~see SPEC-1.9~~", "E-CITE-SECTION"),
    "file-name": ("~DEC-1.md~", "E-CITE-SECTION"),
    "padded-under-relaxed": ("~DEC-0999~", "E-CITE-UNKNOWN"),
    "padded-under-strict": ("~SPEC-001~", "E-CITE-WIDTH"),
    "padded-section-under-strict": ("~see SPEC-01.1~", "E-CITE-WIDTH"),
    "provisional": ("~DEC-draft-abc123-1~", "E-CITE-PROVISIONAL"),
    "scope": ("~lib" + "::DEC-1~", "E-CITE-SCOPE"), "scope-in-bold": ("~~see lib" + "::DEC-1~~", "E-CITE-SCOPE"),
}


def test_each_kind_of_id_is_refused_as_between_asterisks(world):
    # refs: ADR-7.2, UGD-8.2, AC-draft-32c1f8-8
    found = read(world, {name: f"# A\n\nWords, {text}\n" for name, (text, _) in KINDS.items()})
    assert {name: [code for _, _, code, *_ in item] for name, item in found[STAR].items()} == {
        name: [code] for name, (_, code) in KINDS.items()}
    assert found[SCORE] == found[STAR]


def test_a_directive_takes_out_an_id_between_underscores(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    """Read as no Citation, the id leaves the directive with nothing to take out, which is a finding."""
    found = read(world, {"a": f"# A\n\nWords ~DEC-999~ here. <!-- {IGNORE} an example -->\n"})
    assert found == {STAR: {}, SCORE: {}}


def test_an_id_that_resolves_is_no_finding_and_its_citer_is_listed(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    repo = fixture(world)
    write_both(repo, {"entry": "# A\n\n~DEC-1~\n\n~~see DEC-1.context~~\n\n~DEC-001 is old~\n",
                      "none": "# A\n\nmy~DEC-1~file, ~DEC-1~file and `~DEC-1~`\n"})
    world.commit_all(repo, "citers")
    assert ok(world.tessr(repo, "check", "--json"), "check").json()["errors"] == []
    brief = ok(world.tessr(repo, "brief", "DEC-1", "--json"), "brief").json()
    citers = {(item["path"], item["line"]) for group in brief["cited_by"] for item in group["citers"]}
    assert {line for path, line in citers if path == "docs/star/entry.md"} == {3, 5, 7}
    assert {line for path, line in citers if path == "docs/score/entry.md"} == {3, 5, 7}
    assert not [line for path, line in citers if path == "docs/score/none.md"]


# -- the property --------------------------------------------------------------------------------------------------------

IDS = ("DEC-999", "DEC-999.context", "SPEC-999", "DEC-1.9", "SPEC-007")
WORDS = ("old", "a_b", "x_1", "é", "(so)", "end.", "a-b", "DEC-1", "my_DEC-999_file")


def built(rng: random.Random, depth: int = 0, doubled: bool = False) -> str:
    """A run of words and ids, parts of it in emphasis: marks stand between a space and a word's first or last letter,
    where both spellings mark emphasis. A run inside another is of the other strength, so that no two marks merge."""
    out = []
    for _ in range(rng.randint(1, 4)):
        if depth < 2 and rng.random() < 0.5:
            strong = not doubled if depth else rng.random() < 0.5
            mark = MARK * (2 if strong else 1)
            # The first and the last word are plain: a run never opens or closes against another's mark.
            ends = [rng.choice(IDS + ("old", "é")) for _ in range(2)]
            out.append(f"{mark}{ends[0]} {built(rng, depth + 1, strong)} {ends[1]}{mark}")
        else:
            out.append(rng.choice(IDS + WORDS))
    return rng.choice((" ", "\n")).join(out)


def test_over_seeded_texts_the_two_spellings_of_one_emphasis_cite_alike(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    rng = random.Random(7)
    frames = ("# A\n\n{}\n", "# A\n\nWords {} end.\n", "# A\n\n> {}\n", "# A\n\n[{}](https://example.invalid/)\n")
    texts = {}
    for number in range(400):
        texts[f"t{number}"] = rng.choice(frames).format(built(rng))
    found = read(world, texts)
    assert len(found[STAR]) > 300
    differing = {name: (scored(text), found[STAR].get(name), found[SCORE].get(name)) for name, text in texts.items()
                 if found[STAR].get(name) != found[SCORE].get(name)}
    assert not differing, f"{len(differing)} differ, the first: {next(iter(differing.values()))}"


SOUP = ("_", "_", "__", "___", "*", " ", " ", ", ", "(", ")", ".", "-", "\\_", "a", "é", "DEC-999", "DEC-999", "DEC-1.9", "9")


def soup(rng: random.Random) -> str:
    """A run of `SOUP` whose every run of underscores is marks or letters, never both: which of a run the parser took
    is what `test_every_shape_of_emphasis_cites_as_asterisks_do` holds, by name."""
    while True:
        text = "Words " + "".join(rng.choice(SOUP) for _ in range(rng.randint(3, 14))) + " end"
        taken = set(marks(text))
        if all(len({at in taken for at in range(*run.span())}) == 1 for run in re.finditer("_+", text)):
            return text


def marks(text: str) -> list[int]:
    """The offsets of the underscores of `text` that the parser pairs: those that its plain text no longer holds."""
    kept = set(plain_text_sources(text, {})[1])
    return [at for at, char in enumerate(text) if char == "_" and at not in kept]


TOKEN = re.compile(r"(?<![A-Za-z0-9_-])DEC-[1-9][0-9]*+(?:\.[^\W_](?:[^\W_]|-)*+)*+(?![A-Za-z0-9_])")
"""The one token (ADR-7.2), taken whole or not at all."""


def seen(text: str) -> list[int]:
    """The columns where a reader sees an id that leads nowhere, once each mark of emphasis is no letter."""
    for at in marks(text):
        text = f"{text[:at]}*{text[at + 1:]}"
    return [found.start() + 1 for found in TOKEN.finditer(text)]


def test_over_seeded_soups_an_id_is_read_where_the_underscores_beside_it_are_marks_and_nowhere_else(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    rng = random.Random(11)
    lines = [soup(rng) for _ in range(1500)]
    repo = fixture(world)
    write_lf(repo / "docs/soup.md", "# A\n" + "".join(f"\n{line}\n" for line in lines))
    world.commit_all(repo, "soups")
    found: dict[int, list[int]] = {}
    for error in world.tessr(repo, "check", "--json").json()["errors"]:
        _, line, column = error["location"].rsplit(":", 2)
        found.setdefault((int(line) - 3) // 2, []).append(int(column))
    expected = {number: columns for number, line in enumerate(lines) if (columns := seen(line))}
    assert sum(bool(marks(line)) and number in expected for number, line in enumerate(lines)) > 40
    wrong = [(lines[number], expected.get(number, []), sorted(found.get(number, [])))
             for number in range(len(lines)) if expected.get(number, []) != sorted(found.get(number, []))]
    assert not wrong, f"{len(wrong)} of {len(lines)} differ, the first (text, expected, found): {wrong[:3]}"


BEFORE = FIXTURES / "underscores/no_emphasis.json"
"""Texts that hold underscores and no emphasis of them, each with the line, the column and the code of what main at
9fdc7dc7 found there."""


def test_a_text_with_no_emphasis_underscore_reads_as_before(world):
    # refs: ADR-7.2, AC-draft-32c1f8-8
    recorded = json.loads(BEFORE.read_text("utf-8"))
    assert len(recorded) >= 100 and sum(bool(found) for _, found in recorded) >= 40
    assert all("_" in text and not marks(text) for text, _ in recorded)
    repo = fixture(world)
    for number, (text, _) in enumerate(recorded):
        write_lf(repo / f"docs/t{number}.md", f"{text}\n")
    world.commit_all(repo, "recorded texts")
    found: dict[str, list[list]] = {}
    for error in world.tessr(repo, "check", "--json").json()["errors"]:
        path, line, column = error["location"].rsplit(":", 2)
        found.setdefault(path, []).append([int(line), int(column), error["code"]])
    assert [[text, sorted(found.get(f"docs/t{number}.md", []))] for number, (text, _) in enumerate(recorded)] == recorded
