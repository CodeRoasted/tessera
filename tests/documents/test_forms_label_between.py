"""A label syntax holds no `{label}` between two identity fields."""

from __future__ import annotations

import pytest

from support.landed import REGISTRIES, landed


@pytest.mark.parametrize("syntax", ["{PREFIX}.{label}.{n}", "{n}.{label}.{PREFIX}"])
def test_a_label_between_two_identity_fields_is_refused(world, syntax):
    # refs: ADR-4.2, AC-339
    repo = landed(world)
    (repo / ".tessera/registries.toml").write_bytes(REGISTRIES.replace('"{label}. "', f'"{syntax}"').encode())
    done = world.tessr(repo, "setup", "validate", "--worktree")
    assert done.code == 1 and "E-CONFIG-SCHEMA" in done.err, done.out + done.err
