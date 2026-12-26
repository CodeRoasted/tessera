"""The declarations `tessr find` reads are those of a knowledge file too, whose maker is anybody and which no schema of the
configuration has read: a key, a prefix or a list of them is no word of a `next:` (ADR-26.2.24.14). The function is
asked in this process, with the rows a manifest lists."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from support.strangers import KINDS, WRITTEN, loose
from tessr.citations import find
from tessr.foundation.errors import TesseraError


def rows(key: str = "dec", prefix: str = "DEC", cites: str = "dec", state: str = "open") -> list[dict]:
    field = {"name": "by", "value": "address", "cites": [cites], "values": [], "required": False, "repeat": False}
    status = {"name": "Status", "value": "enum", "cites": [], "values": [state, "closed"], "required": False, "repeat": False}
    return [{"registry": key, "prefix": prefix, "title": "Decisions",
             "declared": {"rows": {}, "fields": [field, status], "states": [], "sections": [], "kind": "markdown"}}]


def refused(body: dict, declared: list[dict]) -> tuple[str, str]:
    with pytest.raises(TesseraError) as raised:
        find.parsed(body, declared, "", SimpleNamespace(holds_path=lambda path: False))
    finding = raised.value.diagnostics[0]
    return finding.code, finding.next


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
@pytest.mark.parametrize("place", ["key", "prefix"])
def test_no_word_of_the_registries_a_file_lists_is_a_word_of_a_next(place, text):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    code, step = refused({}, rows(**{place: text}))
    assert code == "E-FIND-REGISTRY" and not loose(step), step


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_what_a_field_of_a_file_cites_is_a_word_of_a_next(text):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    code, step = refused({"registry": "dec", "where": ["by cites nope"]}, rows(cites=text))
    assert code == "E-FIND-VALUE" and not loose(step), step


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_a_value_that_a_field_takes_is_a_word_of_a_next(text):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    code, step = refused({"registry": "dec", "where": ["Status = nope"]}, rows(state=text))
    assert code == "E-FIND-VALUE" and not loose(step), step


def test_the_words_of_honest_declarations_stay():
    # refs: ADR-36.2.1
    assert refused({}, rows()) == ("E-FIND-REGISTRY", "name one registry: dec (DEC)")
    assert refused({"registry": "dec", "where": ["by cites nope"]}, rows()) == (
        "E-FIND-VALUE", "write the value as an address of dec: DEC-<n>")
    assert refused({"registry": "dec", "where": ["Status = nope"]}, rows()) == ("E-FIND-VALUE", "write the value as one of open, closed")
