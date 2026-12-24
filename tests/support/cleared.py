"""A repository cleared of Tessera after its horizon moved, then installed again under an older start: the witness of
the clear, in Local mode the clone's own, alone still records the newer one (ADR-6.2)."""

from __future__ import annotations

from pathlib import Path

from support.view import ok
from support.world import local_repo_with, write_lf

CONFIG = ".tessera/registries.toml"


def reinstalled_at_an_older_start(world) -> tuple[Path, str, str]:
    """The repository, `DEC-1` its one record, its configuration committed again with the older start; the start that
    configuration names, and the newer one the clear recorded."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, adopt=("docs/dec",))
    text = (repo / CONFIG).read_text("utf-8")
    older = world.git(repo, "rev-parse", "HEAD")
    write_lf(repo / "a.md", "One more line.\n")
    newer = world.commit_all(repo, "a later commit")
    ok(world.tessr(repo, "setup", "horizon", newer), "setup horizon")
    world.commit_all(repo, "the horizon moved")
    for part, message in (("the tree's part", "cleared"), ("the Ledgers' part", None)):
        plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), f"clear --plan, {part}").json()
        ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), f"clear, {part}")
        if message is not None:
            world.commit_all(repo, message)
    assert world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/") == "refs/tessera/cleared"
    (repo / CONFIG).parent.mkdir(exist_ok=True)
    write_lf(repo / CONFIG, text + f'\n[horizon]\nstart = "{older}"\n')
    world.commit_all(repo, "installed again at the older start")
    return repo, older, newer
