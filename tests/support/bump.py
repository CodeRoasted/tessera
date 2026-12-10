"""The schema bump in flight (AC-537, RUL-208): a bare remote whose Default branch's configuration is of the schema
before the one this tool reads, `SCHEMA_VERSION - 1` (N), and declares `[identity] baseline` at its tip, with two
directory registries, `dec` and `spec`, each holding one Entry adopted; its branch `bump` holds that configuration at
`SCHEMA_VERSION` (N + 1) and no other change. This tool reads N + 1 alone, as a build of the bump does."""

from __future__ import annotations

import re
from pathlib import Path

from support.identity import DEC_DOC, SPEC_DOC
from support.world import FORMS_REGISTRIES, local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

SCHEMA_LINE = re.compile(r"^schema = \d+$", re.MULTILINE)
REGISTRIES = ".tessera/registries.toml"
DOCUMENTS = {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC}
OLD, NEW = SCHEMA_VERSION - 1, SCHEMA_VERSION
"""The Default branch's schema, N, and the schema this tool reads, N + 1."""
TREE_CONFIGURATION = {"source": "tree", "tree": "worktree", "default_schema": OLD, "tool_schema": NEW}
"""The configuration a fetch answers while the working tree's configuration stands in (RUL-208, point 2)."""
TREE_LINE = f"configuration: worktree (default branch at schema {OLD}, this tool reads schema {NEW})"


def at_schema(repo: Path, number: int) -> None:
    path = repo / REGISTRIES
    write_lf(path, SCHEMA_LINE.sub(f"schema = {number}", path.read_text("utf-8"), count=1))


def appended(repo: Path, text: str) -> None:
    path = repo / REGISTRIES
    write_lf(path, path.read_text("utf-8") + text)


def scope_table(url: str) -> str:
    """`[scopes.pub]` at `url`, declared alike in both configurations."""
    return f'\n[scopes.pub]\nurl = "{url}"\n'


def in_flight(world, repo: Path, push: bool) -> None:
    """`repo`'s Default branch, `main`, checked out and converged at N + 1, moved to N, then its tip declared the
    identity baseline in a configuration-only commit of its own; the branch `bump` then holds N + 1 and no other change.
    With `push`, both branches pushed to `origin`."""
    at_schema(repo, OLD)
    world.commit_all(repo, f"the default branch at schema {OLD}")
    appended(repo, f'\n[identity]\nbaseline = "{world.git(repo, "rev-parse", "HEAD")}"\n')
    world.commit_all(repo, "the identity baseline at the default branch's tip")
    world.git(repo, "switch", "-q", "-c", "bump")
    at_schema(repo, NEW)
    world.commit_all(repo, "the schema bump")
    if push:
        world.git(repo, "push", "-q", "origin", "main", "bump")
    world.git(repo, "switch", "-q", "main")


def published(world, name: str, extra: str = "") -> tuple[Path, Path]:
    """A bare remote `<name>.git` whose `main` holds `FORMS_REGISTRIES` and `extra`, its ledgers converged and both
    Entries adopted at N + 1 from the developer clone `<name>-developer`, whose engine is stopped. Returns the remote and
    the developer clone."""
    remote = world.bare(f"{name}.git")
    developer = world.root / f"{name}-developer"
    world.git(world.root, "clone", "-q", remote.as_uri(), str(developer))
    world.git(developer, "switch", "-q", "-c", "main")
    world.write_config(developer, FORMS_REGISTRIES)
    appended(developer, extra)
    for rel, text in DOCUMENTS.items():
        (developer / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(developer / rel, text)
    world.commit_all(developer, "configuration and documents")
    world.git(developer, "push", "-q", "-u", "origin", "main")
    world.record_default(developer, remote)
    adopted = world.tessr(developer, "adopt", "docs/dec", "docs/spec")
    assert adopted.code == 0, f"adopt in {name}:\n{adopted.out}\n{adopted.err}"
    world.tessr(developer, "system", "engine", "stop")
    return remote, developer


def bump_remote(world, extra: str = "") -> tuple[Path, Path]:
    """The bump's bare remote, `extra` declared in both configurations: `published`, then `in_flight` pushed."""
    remote, developer = published(world, "bumped", extra)
    in_flight(world, developer, push=True)
    return remote, developer


def fresh_clone(world, remote: Path, name: str, branch: str = "bump") -> Path:
    """`git clone -b <branch>` of `remote` with `git remote set-head origin --auto` run, holding no ref under
    `refs/tessera/`."""
    path = world.root / name
    world.git(world.root, "clone", "-q", "-b", branch, remote.as_uri(), str(path))
    world.git(path, "remote", "set-head", "origin", "--auto")
    assert world.git(path, "for-each-ref", "refs/tessera/") == "", "a fresh clone holds no ref under refs/tessera/"
    return path


def local_bump(world, extra: str = "") -> Path:
    """The same repository in Local mode, `extra` declared in both configurations, `bump` checked out."""
    repo = local_repo_with(world, DOCUMENTS, FORMS_REGISTRIES + extra, name="local", adopt=("docs/dec", "docs/spec"))
    in_flight(world, repo, push=False)
    world.git(repo, "switch", "-q", "bump")
    return repo
