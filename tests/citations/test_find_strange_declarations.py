"""The declarations `tessr find` reads are those of a knowledge file too, whose maker is anybody and which no schema of the
configuration has read: a key, a prefix or a list of them is no word of a `next:` (ADR-draft-32c1f8-13.2.10). The function is
asked in this process, with the rows a manifest lists."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from support.strangers import HOSTILE, loose
from tessr.citations import find
from tessr.foundation.errors import TesseraError

NAMES = ["words", "double", "single", "expansion", "escape", "typographic"]


def rows(key: str = "dec", prefix: str = "DEC", cites: str = "dec") -> list[dict]:
    field = {"name": "by", "value": "address", "cites": [cites], "values": [], "required": False, "repeat": False}
    return [{"registry": key, "prefix": prefix, "title": "Decisions",
             "declared": {"rows": {}, "fields": [field], "states": [], "sections": [], "kind": "markdown"}}]


def refused(body: dict, declared: list[dict]) -> tuple[str, str]:
    with pytest.raises(TesseraError) as raised:
        find.parsed(body, declared, "", SimpleNamespace(holds_path=lambda path: False))
    finding = raised.value.diagnostics[0]
    return finding.code, finding.next


@pytest.mark.parametrize("text", HOSTILE, ids=NAMES)
@pytest.mark.parametrize("place", ["key", "prefix"])
def test_no_word_of_the_registries_a_file_lists_is_a_word_of_a_next(place, text):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    code, step = refused({}, rows(**{place: text}))
    assert code == "E-FIND-REGISTRY" and not loose(step), step


@pytest.mark.parametrize("text", HOSTILE, ids=NAMES)
def test_no_word_of_what_a_field_of_a_file_cites_is_a_word_of_a_next(text):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.10
    code, step = refused({"registry": "dec", "where": ["by cites nope"]}, rows(cites=text))
    assert code == "E-FIND-VALUE" and not loose(step), step


def test_the_words_of_honest_declarations_stay():
    # refs: ADR-36.2.1
    assert refused({}, rows()) == ("E-FIND-REGISTRY", "name one registry: dec (DEC)")
    assert refused({"registry": "dec", "where": ["by cites nope"]}, rows()) == (
        "E-FIND-VALUE", "write the value as an address of dec: DEC-<n>")
