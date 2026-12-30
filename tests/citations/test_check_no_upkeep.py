"""No fetch that Tessera starts lets git maintain the clone (AC-638): a clone of more than 50 packs, which git would
gather after a fetch."""

from __future__ import annotations

from pathlib import Path

from support.damage import alone, fetches, spoilt_end
from support.hiding import BAD, partial_clone
from support.identity import SPEC_DOC
from support.lacking import CHECKS, ask, egit, forgotten
from support.view import ok
from support.world import FORMS_REGISTRIES, write_lf, deletable

PACKS = 56


def upkeep(trace: Path) -> list[str]:
    """The `git gc` and `git maintenance` that the traced commands started, git's own children included."""
    return [line for line in trace.read_text("utf-8", "replace").splitlines()
            if "built-in: git gc" in line or "built-in: git maintenance" in line]


def test_neither_a_request_nor_the_fetch_starts_git_s_upkeep(world):
    # refs: AC-638
    """In a partial clone, one of its packs damaged. A `git fetch` of the user's own there does start it."""
    files = {f"docs/more/{at}.md": f"# {at}\n" for at in range(PACKS)}
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/a.md": BAD, **files})
    repo = partial_clone(world, remote, "partial", "blob:none")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    packs = alone(world, repo)
    wanted = ask(world, repo, CHECKS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    forgotten(world, repo)
    world.git(repo, "config", "--unset", "gc.auto")
    lacking, spoilt = world.git(repo, "rev-parse", "HEAD:docs/a.md", "HEAD:docs/spec/SPEC-1.md").split()
    for path in packs[lacking].parent.glob(f"{packs[lacking].stem}.*"):
        deletable(path).unlink()
    trace = world.root / "trace.txt"
    world.env["GIT_TRACE"] = str(trace)

    def quiet(what: str, least: int) -> None:
        """At least `least` fetches since the last time, and no upkeep."""
        assert fetches(trace) >= least, f"{what} fetched nothing: nothing could start git's upkeep"
        assert upkeep(trace) == [], what
        deletable(trace).unlink()

    assert ask(world, repo, CHECKS) == wanted
    quiet("a request that fetches a lacking object", 1)
    spoilt_end(packs[spoilt])
    forgotten(world, repo)
    deletable(trace).unlink(missing_ok=True)
    assert any(egit(answer) for answer in ask(world, repo, CHECKS).values()), "the damaged pack was not read"
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    quiet("a refused request, then tessr system fetch", 1)

    assert len(list(packs[lacking].parent.glob("*.pack"))) > 50
    write_lf(world.root / "seed/docs/new.md", "# New\n")
    world.commit_all(world.root / "seed", "new")
    world.git(world.root / "seed", "push", "-q", "origin", "main")
    deletable(trace).unlink(missing_ok=True)
    world.git(repo, "fetch", "-q", "origin")
    assert upkeep(trace), "a plain fetch starts no upkeep here: the clone proves nothing"
