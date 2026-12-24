"""`tessr retire --plan` is a preview: it leaves the ledger, the clone's refs and the working tree as they were."""

from __future__ import annotations

from support.world import EXAMPLE_REGISTRIES


def test_the_plan_of_a_retirement_writes_no_ref_and_no_file(world):
    # refs: AC-210
    documents = {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — Number {number}\n" for number in (1, 2)}
    remote = world.seeded_remote(EXAMPLE_REGISTRIES, extra=documents)
    clone = world.clone(remote, "clone")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out

    def held() -> tuple[dict[str, str], dict[str, str], str]:
        return world.remote_refs(remote), world.remote_refs(clone), world.git(clone, "status", "--porcelain")

    before = held()
    for argv in (("--by", "DEC-2"), ("--reason", "obsolete", "--force")):
        planned = world.tessr(clone, "retire", "DEC-1", *argv, "--plan")
        assert planned.code == 0 and planned.out.startswith("would "), (argv, planned.out, planned.err)
        assert held() == before, f"retire {' '.join(argv)} --plan wrote"
