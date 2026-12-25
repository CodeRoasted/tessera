"""What `tessr kb export <view> --plan --json` lists of a view, and what its refusal prints, read in one module: the
fields a place holds are named here and nowhere else in the tests.

A place of the plan's `residue` holds `root`, the shown root it stands in, None for the configuration's and the policy
file's; `path` and `line`, its file's, or `field`, the field, where it has no line, `path` then
None but for a shown file's own path, whose `field` is `path`; `literal`, the withheld thing as the
repository writes it; and `group`, which of the four ways out it is listed under (ADR-30.2.5)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from support.kb import Exporter

GROUPS = ("text", "history", "name", "configuration")
"""The four groups, in the order the plan lists them (ADR-30.2.5)."""
KEYS = ("root", "path", "line", "field", "literal", "group")
"""The keys of a place, all of them present in each."""


@dataclass(frozen=True)
class Listed:
    """One place as the plan lists it."""

    root: str | None
    path: str | None
    line: int | None
    field: str | None
    literal: str
    group: str


@dataclass(frozen=True)
class Plan:
    """A plan: its residue `places`; the shown roots whose text a Citation `leaving` the view stands in, under `block`;
    and `unrefused`, the withheld titles it names and does not refuse."""

    places: list[Listed]
    leaving: set[str]
    unrefused: list[dict[str, Any]]

    @property
    def roots(self) -> set[str | None]:
        """The roots that make the export refused."""
        return {place.root for place in self.places} | self.leaving


def listed(residue: list[dict[str, Any]]) -> list[Listed]:
    return [Listed(*map(place.get, KEYS)) for place in residue]


def read(answer: dict[str, Any], blocks: bool) -> Plan:
    """A plan's JSON; a leaving Citation is counted under `block` alone, the one policy it refuses."""
    citers = [citer["source"] for group in answer["groups"] for target in group["targets"] for citer in target["citers"]]
    return Plan(listed(answer["residue"]), {source.partition(".")[0] for source in citers} if blocks else set(),
                answer.get("unrefused", []))


def planned(exporter: Exporter, policy: str, graph: dict[str, Any], *argv: str) -> Plan:
    """The plan of the view `public` of `policy` over `graph`."""
    run = exporter.run(policy, "public", "--plan", "--json", *argv, answer=graph)
    assert run.code == 0, run.err
    return read(json.loads(run.out), 'dangling = "block"' in policy)
