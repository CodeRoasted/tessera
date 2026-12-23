"""AC-339 (ADR-4.2): a label syntax holds no `{label}` between two identity fields, on a heading rule or an item rule."""

from __future__ import annotations

import pytest

from support.landed import DEC, HEAD, config, landed_repo
from support.world import write_lf

ITEM = '\n[[registries.dec.document.labels]]\non = "item"\nshape = "code"\nsyntax = "{label} — "\n'
RULES = {"heading": (0, '"{label}. "'), "item": (1, '"{label} — "')}


@pytest.mark.parametrize("syntax", ["{PREFIX}.{label}.{n}", "{n}.{label}.{PREFIX}"])
@pytest.mark.parametrize("on", RULES)
def test_a_label_between_two_identity_fields_is_refused(world, on, syntax):
    # refs: AC-339, ADR-4.2
    repo = landed_repo(world, HEAD + DEC + ITEM)
    valid = config(repo).read_text("utf-8")
    index, written = RULES[on]
    assert valid.count(written) == 1, valid
    done = world.tessr(repo, "setup", "validate", "--worktree")
    assert done.code == 0, f"the control, both rules valid:\n{done.out}{done.err}"
    write_lf(config(repo), valid.replace(written, f'"{syntax}"'))
    done = world.tessr(repo, "setup", "validate", "--worktree")
    assert done.code == 1, done.out + done.err
    refused = [line for line in done.err.splitlines() if line.startswith("tessr: error[")]
    assert len(refused) == 1 and refused[0].startswith("tessr: error[E-CONFIG-SCHEMA]: "), done.err
    assert f"registries.dec.document.labels[{index}].syntax" in refused[0], refused[0]
    assert ": not an acceptable label syntax; " in refused[0], refused[0]
