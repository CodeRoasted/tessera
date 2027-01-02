"""A repository that an earlier build cleared of Tessera after its horizon moved, then installed again under an older start: no
Ledger records the newer one, and the history of its default branch alone does (ADR-6.2)."""

from __future__ import annotations

from pathlib import Path

from support import oldrecords
from support.view import ok
from support.world import local_repo_with, write_lf

CONFIG = ".tessera/registries.toml"


def reinstalled_at_an_older_start(world, lost: int = 0) -> tuple[Path, str, str]:
    """The repository, `DEC-1` its one record, its configuration staged again with the older start; that start, and the newer
    one. `lost` numbers more were given before the clear, and no file states them."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, adopt=("docs/dec",))
    for n in range(lost):
        (repo / ok(world.tessr(repo, "mint", "dec", f"Lost {n}", "--json"), "mint").json()["path"]).unlink()
    text = (repo / CONFIG).read_text("utf-8")
    older = world.git(repo, "rev-parse", "HEAD")
    write_lf(repo / "a.md", "One more line.\n")
    newer = world.commit_all(repo, "a later commit")
    ok(world.tessr(repo, "setup", "horizon", newer), "setup horizon")
    world.commit_all(repo, "the horizon moved")
    oldrecords.cleared(world, repo)
    assert world.git(repo, "for-each-ref", "--format=%(refname)", "refs/tessera/") == "refs/tessera/cleared"
    (repo / CONFIG).parent.mkdir(exist_ok=True)
    write_lf(repo / CONFIG, text + f'\n[horizon]\nstart = "{older}"\n')
    world.git(repo, "add", "-A")
    return repo, older, newer
