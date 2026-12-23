"""AC-316: a line taken out of the union block by hand comes back byte for byte, the block's other lines unchanged: read
as bytes, since a text read turns a stray carriage return into a newline and hides it."""

from __future__ import annotations

from support.union import BLOCK, union_remote
from support.view import ok


def test_ac316_a_removed_line_comes_back_with_no_carriage_return_in_a_file_of_lf_lines(world):
    # refs: AC-316
    kept = "* text=auto eol=lf\n\n"
    remote, _ = union_remote(world, attributes=kept + BLOCK.replace("/docs/risks.md merge=union\n", ""))
    repo = world.clone(remote, "clone")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    assert (repo / ".gitattributes").read_bytes() == (kept + BLOCK).encode("utf-8")
