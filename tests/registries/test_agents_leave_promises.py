"""What `tessr setup agents` does with a file its owner answered to leave as it is."""

from __future__ import annotations

from support.world import EXAMPLE_REGISTRIES


def test_an_llms_txt_answered_leave_keeps_every_byte_while_the_rest_of_the_setup_is_written(world):
    # refs: AC-112
    clone = world.clone(world.seeded_remote(EXAMPLE_REGISTRIES), "clone")
    kept = b"# Ours\n\nWritten by hand, with no marker.\n"
    (clone / "llms.txt").write_bytes(kept)
    written = world.tessr(clone, "setup", "agents", "--leave", "llms.txt")
    assert (written.code, (clone / "llms.txt").read_bytes()) == (0, kept), written.out + written.err
    assert "claude-code" in (clone / ".tessera/registries.toml").read_text("utf-8"), written.out
