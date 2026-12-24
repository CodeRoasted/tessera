"""AC-255: the adoption of a declaring file is whole or nothing: a refusal at its last row leaves the rows above it,
each fine alone, unbound."""

from __future__ import annotations

from support.names import NAMES_HEADER, ledger_head, name_bindings, names_configuration
from support.world import write_lf

NAMES = "docs/names.md"


def test_a_declaring_file_refused_at_its_last_row_binds_no_name_of_the_rows_above_it(world):
    # refs: AC-255
    repo = world.repo("fresh")
    names_configuration(world, repo)
    (repo / "docs").mkdir()
    write_lf(repo / NAMES, NAMES_HEADER)
    world.commit_all(repo, "the declaring file's header")
    assert world.tessr(repo, "setup", "converge").code == 0
    write_lf(repo / NAMES, NAMES_HEADER + "| Gate |  |  |\n| Engine | Decisions |  |\n")
    world.commit_all(repo, "two rows by hand, the second naming a registry")
    head, bound = ledger_head(world, repo), name_bindings(world, repo)
    adopted = world.tessr(repo, "adopt", NAMES, "--json")
    assert adopted.code == 1 and adopted.error()["code"].startswith("E-NAME-"), adopted.out
    assert (ledger_head(world, repo), name_bindings(world, repo)) == (head, bound), "a refused adoption bound a name"
    alone = world.tessr(repo, "adopt", f"{NAMES}#Gate", "--json")
    assert alone.code == 0, f"the first row is one the adoption takes alone: {alone.out}"
