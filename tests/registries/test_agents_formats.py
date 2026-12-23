"""The block for agents says that an id in backticks is a Citation in a `.rst` or `.adoc` file, where a Registry has
such a template and nowhere else."""

from __future__ import annotations

import pytest

from support.formats import ADOC, MD, RST, landed, peps
from support.view import ok

SENTENCE = "In a .rst or .adoc file, an id in backticks is a Citation."


@pytest.mark.parametrize("file_name, said", [(RST, 1), (ADOC, 1), (MD, 0)], ids=["rst", "adoc", "md"])
def test_the_block_says_it_where_a_registry_has_such_a_template_alone(world, file_name, said):
    # refs: AC-draft-198223-5
    path = "peps/" + file_name.replace("{n:04}", "0001").replace("{n}", "1")
    _, clone = landed(world, peps(file_name), {path: "Text.\n"})
    ok(world.tessr(clone, "setup", "agents"), "setup agents")
    block = " ".join((clone / "AGENTS.md").read_text("utf-8").split())
    assert block.count(SENTENCE) == said, block
