"""The page of Tessera's own documents that a line printed by a build names (ADR-32.2.6), for a door's `see:` line and for
a `next:` alike."""

from __future__ import annotations

from .. import product_version

PUBLISHED_REPOSITORY = "https://github.com/CodeRoasted/tessera"
"""The published repository's address (ADR-32.2.6): a release build's `see:` line names its page there, at the build's
version tag; any other build's names its path."""
SOURCE_REPOSITORY = "in Tessera's source repository"


def released(version: str) -> bool:
    """Whether `version` is a release: one with no local segment (`+…`), a development release `0.1.0.dev1` included,
    whose tag `v<version>` the release train writes at the one commit that states it (ADR-32.2.6)."""
    return "+" not in version


def page(path: str, repository: str = PUBLISHED_REPOSITORY, version: str | None = None) -> str:
    """What a `see:` line names for `path`, a file of Tessera's repository with its anchor (ADR-32.2.6): the page at the
    build's version tag for a release build of a published repository, else the path, true at the commit the build
    was made from."""
    version = product_version() if version is None else version
    if repository and released(version):
        return f"{repository}/blob/v{version}/{path}"
    return f"{path} {SOURCE_REPOSITORY}"
