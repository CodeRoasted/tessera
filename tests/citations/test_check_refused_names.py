"""The Entries of a repository whose Global registry the convergence refuses."""

from __future__ import annotations

from support.names import GLOBAL_REGISTRIES, NAMES, NAMES_HEADER, NAMES_REGISTRIES
from support.world import local_repo_with, write_lf


def test_an_address_is_read_beside_a_names_declaration_the_convergence_would_refuse(world):
    """The default branch declares a Global registry with a name the grammar refuses, so its Ledger is not created yet:
    the Entries of the other Registries are still read."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, NAMES_REGISTRIES,
                           adopt=("docs/dec",))
    config = repo / ".tessera/registries.toml"
    text = (config.read_text("utf-8") + GLOBAL_REGISTRIES).replace('names = ["Decisions"]', 'names = ["Decisions (old)"]')
    write_lf(config, text)
    write_lf(repo / NAMES, NAMES_HEADER)
    world.commit_all(repo, "declare the names")
    read = world.tessr(repo, "brief", "DEC-1")
    assert read.code == 0 and "node: DEC-1" in read.out, read.out + read.err
