"""No request fetches an object, and no git that Tessera starts maintains the clone (AC-638): a clone of more than 50
packs, which git would gather after a fetch."""

from __future__ import annotations

from pathlib import Path

from support.damage import alone, fetches, rewritten, spoilt_end
from support.hiding import partial_clone
from support.identity import SPEC_DOC
from support.lacking import CHECKS, ask, egit, forgotten, not_way_out
from support.view import ok
from support.world import FORMS_REGISTRIES, write_lf, deletable

PACKS = 56
REQUESTS = (*CHECKS, ("status",))


def upkeep(trace: Path) -> list[str]:
    """The `git gc` and `git maintenance` that the traced commands started, git's own children included."""
    return [line for line in trace.read_text("utf-8", "replace").splitlines()
            if "built-in: git gc" in line or "built-in: git maintenance" in line]


def test_no_request_fetches_an_object_or_starts_git_s_upkeep(world):
    # refs: AC-638, ADR-29.2.5
    """In a clone that was partial and was completed, one of its packs damaged: that of a document, then of the commit of
    `HEAD`, of its tree and of its `.tessera` tree, with no configuration file in the working tree, where the client asks the
    commit for it. A `git fetch` of the user's own there does start the upkeep."""
    files = {f"docs/more/{at}.md": f"# {at}\n" for at in range(PACKS)}
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/a.md": "# Notes\n\nSee SPEC-1.99.\n", **files})
    repo = partial_clone(world, remote, "partial", "blob:none")
    packs = alone(world, repo)
    ok(world.tessr(repo, "setup", "converge"), "converge")
    wanted = ask(world, repo, REQUESTS)
    assert not any(egit(answer) for answer in wanted.values()), wanted
    world.git(repo, "config", "--unset", "gc.auto")
    trace = world.root / "trace.txt"
    world.env["GIT_TRACE"] = str(trace)
    configuration = repo / ".tessera/registries.toml"
    text = configuration.read_bytes()
    for lost in ("HEAD:docs/spec/SPEC-1.md", "HEAD", "HEAD^{tree}", "HEAD:.tessera"):
        pack = packs[world.git(repo, "rev-parse", lost)]
        whole = pack.read_bytes()
        forgotten(world, repo)
        spoilt_end(pack)
        if "docs" not in lost:
            configuration.unlink()
        deletable(trace).unlink(missing_ok=True)
        found = ask(world, repo, REQUESTS if "docs" in lost else CHECKS)
        hook = world.tessr(repo, "system", "pre-commit")
        assert any(egit(answer) for answer in found.values()) and not_way_out(found) == [], (lost, found)
        assert all(egit(answer) or answer == wanted[argv] for argv, answer in found.items()), (lost, found)
        if "docs" not in lost:
            assert all(egit(answer) for answer in found.values()), (lost, found)
            assert hook.code == 2 and "error[E-GIT]" in hook.err, (lost, hook)
        assert (fetches(trace), upkeep(trace)) == (0, []), lost
        rewritten(pack, whole)
        configuration.write_bytes(text)
    spoilt_end(packs[world.git(repo, "rev-parse", "HEAD:docs/spec/SPEC-1.md")])
    deletable(trace).unlink()
    ok(world.tessr(repo, "system", "fetch"), "fetch")
    assert fetches(trace) >= 1 and upkeep(trace) == [], "tessr system fetch"

    assert len(list((repo / ".git/objects/pack").glob("*.pack"))) > 50
    write_lf(world.root / "seed/docs/new.md", "# New\n")
    world.commit_all(world.root / "seed", "new")
    world.git(world.root / "seed", "push", "-q", "origin", "main")
    deletable(trace).unlink(missing_ok=True)
    world.git(repo, "fetch", "-q", "origin")
    assert upkeep(trace), "a plain fetch starts no upkeep here: the clone proves nothing"
