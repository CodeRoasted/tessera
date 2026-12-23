"""AC-draft-afeeb4-1 (ADR-1.2, ADR-8.2): the commit hook refuses the change that gives a Registry a refused prefix. The
refusal is located at a key of the configuration, in no file, and the hook judges the files a change touches."""

from __future__ import annotations

from support.landed import ran
from support.prefixes import prefix, prefixed


def test_the_hook_refuses_the_refused_change(world):
    # refs: AC-draft-afeeb4-1
    repo = prefixed(world, "See DEC-1.\n\nSee NOTE-1.\n")
    prefix(repo, "note", "MEMO")
    prefix(repo, "dec", "NOTE")
    ran(world.tessr(repo, "setup", "hooks"))
    world.git(repo, "add", "-A")
    hook = world.tessr(repo, "system", "pre-commit")
    assert hook.code == 1 and "error[E-CONVERGE-PREFIX]: registries.dec.prefix" in hook.err, hook.out + hook.err
    before = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "commit", "-q", "-m", "Refused", check=False)
    assert world.git(repo, "rev-parse", "HEAD") == before, "the hook let the refused change through"
