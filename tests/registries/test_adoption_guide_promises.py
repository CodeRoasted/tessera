"""What the cases promise beside another numbering tool (UC-4.19): two branches that wrote one number by hand never
share it. `tessr adopt` reads the remote, so the second adoption is refused whatever its clone last fetched."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES, write_lf

TITLED = FORMS_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{n:04}-{title}.md"\n')
REF = "refs/tessera/alloc/dec"


def test_the_second_of_two_clones_adopting_one_hand_written_number_is_refused_and_takes_another(world):
    # refs: AC-25
    remote = world.seeded_remote(TITLED)
    first, second = world.clone(remote, "first"), world.clone(remote, "second")
    for clone in (first, second):
        assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(first / "docs/dec/0001-queue.md", "# Queue\n")
    write_lf(second / "docs/dec/0001-cache.md", "# Cache\n")
    assert world.tessr(first, "adopt", "docs/dec/0001-queue.md", "--json").code == 0
    held = world.remote_refs(remote)
    assert held[REF] != world.git(second, "rev-parse", "refs/tessera/fetched/origin/dec"), \
        "the second clone has seen the first one's adoption already"
    refused = world.tessr(second, "adopt", "docs/dec/0001-cache.md", "--json")
    errors = refused.error()
    codes = [error["code"] for error in (errors if isinstance(errors, list) else [errors])]
    assert (refused.code, codes) == (1, ["E-ADOPT-NUMBER-TAKEN"]), refused.out
    assert world.remote_refs(remote) == held, "the refused adoption wrote the Ledger"
    (second / "docs/dec/0001-cache.md").rename(second / "docs/dec/0002-cache.md")
    renamed = world.tessr(second, "adopt", "docs/dec/0002-cache.md")
    assert renamed.out.splitlines()[0] == "adopted DEC-2\tdocs/dec/0002-cache.md", renamed.out + renamed.err
