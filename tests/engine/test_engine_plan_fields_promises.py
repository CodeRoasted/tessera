"""AC-237: a body whose `plan` or `staged_if_policy` is not a boolean is refused at that field, naming the JSON type
sent, so a caller reads which field to mend without reading the message."""

from __future__ import annotations

import pytest

from support.names import names_fixture
from tessr.doors.client import Client


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="the refusal is located at the endpoint's path and its found is the value sent, or `no plan`, "
                          "where AC-237 says the field and the JSON type, or `missing`")
def test_a_body_whose_plan_is_no_boolean_is_refused_at_the_field_naming_the_type_sent(world):
    # refs: AC-237
    client = Client(names_fixture(world))
    told = {}
    for field, body in (("plan", {}), ("plan", {"plan": "false"}), ("staged_if_policy", {"plan": True,
                                                                                         "staged_if_policy": 1})):
        _, answer = client.request("POST", "/v1/adopt", {"paths": ["docs/dec/DEC-1.md"], **body})
        error = answer["error"]
        told[str(body)] = (error["code"], error["location"], error["found"])
    assert told == {"{}": ("E-CLI-USAGE", "plan", "missing"),
                    "{'plan': 'false'}": ("E-CLI-USAGE", "plan", "string"),
                    "{'plan': True, 'staged_if_policy': 1}": ("E-CLI-USAGE", "staged_if_policy", "number")}
