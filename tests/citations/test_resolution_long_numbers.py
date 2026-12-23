"""`tessr brief` and `tessr resolve` of an id whose number is longer than Python converts, 4 300 digits: the answer of
any number no Ledger granted, never that the id does not parse or is no name."""

from __future__ import annotations

import pytest

from support.odd import digits_aside, odd_repo, one_error, said, whole


@pytest.mark.parametrize("command", ["brief", "resolve"])
@pytest.mark.parametrize("nines", [4_300, 4_301, 20_000], ids=lambda nines: f"{nines} digits")
def test_an_id_of_any_length_is_refused_as_never_allocated(world, command, nines):
    # refs: AC-draft-bd6c7f-1
    """The case of 4 300 digits is the control, and the answer the longer ones must give, digits aside."""
    repo = odd_repo(world)
    expected = world.tessr(repo, command, "DEC-" + "9" * 4_300, "--json")
    control = one_error(expected)
    assert (expected.code, control["code"], control["next"]) == (1, "E-RESOLVE-UNKNOWN", "correct the address")
    word = "DEC-" + "9" * nines
    refused = world.tessr(repo, command, word, "--json")
    error = one_error(refused)
    assert error["code"] == "E-RESOLVE-UNKNOWN", f"{error['code']}: {digits_aside(error['message'])}"
    assert (refused.code, digits_aside(refused.json())) == (1, digits_aside(expected.json()))
    assert error["location"] == word
    whole(error, nines)
    told = world.tessr(repo, command, word)
    assert (told.code, told.out, told.err.strip()) == (1, "", said(one_error(refused)))
