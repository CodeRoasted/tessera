"""The `next:` of a read refused in a foreign scope runs in that scope (ADR-33.2.9): the command it names, run as
printed, reads the scope the refusal is about, never this repository's own Entry of the same number."""

from __future__ import annotations

import shlex

import pytest

from support.scopes import PREFIX, names_fixture
from support.view import ok

READS = {"brief of a section the scope lacks": ("brief", f"pub::{PREFIX}-1.7"),
         "resolve of a section the scope lacks": ("resolve", f"pub::{PREFIX}-1.7"),
         "brief of a misspelt name": ("brief", "pub::Ledgr"),
         "brief of a retired name": ("brief", "pub::Old name")}


@pytest.mark.parametrize("read", READS.values(), ids=READS)
def test_the_next_of_a_scoped_read_reads_the_scope(world, read):
    # refs: AC-429, ADR-33.2.9, ADR-26.2.24.2
    priv = names_fixture(world).priv
    ok(world.tessr(priv, "system", "fetch"), "priv fetches pub")
    refused = world.tessr(priv, *read, "--json")
    assert refused.code == 1, refused.out
    line = refused.error()["next"]
    assert "tessr " in line, line
    command = shlex.split(line[line.rindex("tessr "):])[1:]
    assert any(word.startswith("pub::") for word in command), f"{' '.join(read)} → next: {line}"
    ran = world.tessr(priv, *command, "--json")
    assert ran.code == 0, ran.out
