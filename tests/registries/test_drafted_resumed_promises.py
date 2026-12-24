"""AC-469: a validation that the remote refuses after its first Registry's grants keeps the line `drafting`, and run
again it grants the rest, no number granted twice."""

from __future__ import annotations

from support.drafted import cache, moves_lines
from support.view import ok
from support.world import write_lf


def numbers(world, remote, key: str) -> list[str]:
    ref = f"refs/tessera/alloc/{key}"
    return [line.split("\t")[0] for line in world.ledger_file(remote, ref, "entries").splitlines()]


def test_a_validation_refused_after_its_first_registry_resumes_and_grants_no_number_twice(world):
    # refs: AC-469
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint, drafted")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint lexicon, drafted")
    world.commit_all(a, "Two drafts")
    decisions, lexicon = numbers(world, remote, "decisions"), numbers(world, remote, "lexicon")
    hook = remote / "hooks/update"
    write_lf(hook, '#!/bin/sh\n[ "$1" != refs/tessera/alloc/lexicon ]\n')
    hook.chmod(0o755)
    refused = world.tessr(a, "draft", "stop")
    assert refused.code != 0 and moves_lines(a)[0] == "drafting", refused.out + refused.err
    assert (len(numbers(world, remote, "decisions")), numbers(world, remote, "lexicon")) == (
        len(decisions) + 1, lexicon), "the first Registry's grant landed, and the second's did not"
    hook.unlink()
    ok(world.tessr(a, "draft", "stop"), "the validation, resumed")
    assert "drafting" not in moves_lines(a)
    assert (len(numbers(world, remote, "decisions")), len(numbers(world, remote, "lexicon"))) == (
        len(decisions) + 1, len(lexicon) + 1), "each draft is granted once"
    assert len(list((a / "docs/decisions").glob("*six*.md")) + list((a / "docs/decisions").glob("DEC-6.md"))) == 1
