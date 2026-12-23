"""What `tessr setup agents` does with a file its owner answered to leave as it is."""

from __future__ import annotations

from support.world import EXAMPLE_REGISTRIES


def test_setup_agents_leave_llms_txt_changes_no_byte_of_it_and_writes_the_other_files(world):
    # refs: AC-112
    clone = world.clone(world.seeded_remote(EXAMPLE_REGISTRIES), "clone")
    kept = b"# Ours\n\nWritten by hand, with no marker.\n"
    (clone / "llms.txt").write_bytes(kept)
    written = world.tessr(clone, "setup", "agents", "--leave", "llms.txt")
    assert (written.code, (clone / "llms.txt").read_bytes()) == (0, kept), written.out + written.err
    assert "tessera:begin" in (clone / "AGENTS.md").read_text("utf-8"), written.out
