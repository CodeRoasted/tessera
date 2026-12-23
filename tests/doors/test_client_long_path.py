"""A clone at a long path of characters that are not ASCII: every command works there with no engine running, since the
first call starts one (ADR-3.4), and the head of the request it sends is one the engine reads (AC-245)."""

from __future__ import annotations

import os
import sys

import pytest

from support.landed import DEC, FILES, HEAD, engine_ended_by_its_pid

FOLDER = "\u6587" * 80


@pytest.mark.skipif(sys.platform != "linux", reason="a path this long is one Linux admits and other systems may not")
def test_a_command_is_served_in_a_clone_at_a_long_path(world):
    # refs: ADR-3.4, AC-245
    remote = world.seeded_remote(HEAD + DEC, FILES)
    name = "/".join([FOLDER] * 12)
    (world.root / name).mkdir(parents=True)
    clone = world.clone(remote, f"{name}/clone")
    length = len(os.fsencode(str(clone)))
    assert 2_900 < length < 4_000, f"a path of {length} bytes proves nothing here"
    with engine_ended_by_its_pid(clone):
        answered = world.tessr(clone, "setup", "validate")
    assert answered.code == 0, f"exit {answered.code} at a path of {length} bytes:\n{answered.err}"
