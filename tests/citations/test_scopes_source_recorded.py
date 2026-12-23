"""AC-draft-afeeb4-4 (ADR-33.2.3) over the stores a published release fetched (`support.scopesrecorded`): 0.1.0.dev6
records no URL, and an upgrade of `priv` changes no verdict while its history shows one URL. The commits of that history
before the bump state the release's schema, and are read all the same.

The recorded fixture lands with the schema upgrade (AC-draft-6e5bb0-1); until then this file is skipped."""

from __future__ import annotations

import re

import pytest

recorded = pytest.importorskip("support.scopesrecorded", reason="the recorded stores land with the schema upgrade")

OTHER = "https://other.invalid/pub.git"
"""A URL no commit of the recorded history gives, and nothing answers at."""
CONFIG = ".tessera/registries.toml"


@pytest.fixture
def scopes(world):
    return recorded.recorded_scopes(world)


def pointed(world, scopes, *urls: str) -> None:
    """`priv`'s table given each of `urls`, one commit each, on its Default branch."""
    clone = world.root / f"priv-pointed-{len(list(world.root.iterdir()))}"
    world.git(world.root, "clone", "-q", str(scopes.priv), str(clone))
    path = clone / CONFIG
    for url in urls:
        text, count = re.subn(r'(\[scopes\.pub\]\nurl = )"[^"]*"', rf'\1"{url}"', path.read_text("utf-8"))
        assert count == 1, text
        path.write_bytes(text.encode())
        recorded.landed(world, clone, f"pub is at {url}")


@pytest.mark.parametrize("store", [recorded.HELD, recorded.HELD_KEPT_OUT])
def test_control_an_upgrade_keeps_the_verdicts_of_the_release_s_store(world, scopes, store):
    # refs: AC-draft-afeeb4-4
    recorded.moved_to(world, scopes.priv, recorded.T)
    clone = recorded.cloned(world, scopes, "clone", store)
    assert recorded.checked(world, clone, "--fetched")[:3] == (1, recorded.FINDINGS, recorded.VERDICTS)


@pytest.mark.parametrize("bumped", ["after", "before"])
@pytest.mark.parametrize("store", [recorded.HELD, recorded.HELD_KEPT_OUT, recorded.EMPTY_KEPT_OUT])
def test_a_release_s_store_is_none_once_a_commit_gave_another_url(world, scopes, store, bumped):
    # refs: AC-draft-afeeb4-4
    """The change and its undoing landed under the release's schema, or after the bump; the tip the release kept out is
    then told by no command. The first check that may fetch ends it."""
    changes = [lambda: pointed(world, scopes, OTHER, recorded.URL),
               lambda: recorded.moved_to(world, scopes.priv, recorded.T)]
    for change in changes if bumped == "after" else reversed(changes):
        change()
    clone = recorded.cloned(world, scopes, "clone", store)
    code, findings, citations, pub = recorded.checked(world, clone, "--fetched")
    assert (code, findings, citations) == (0, [], recorded.UNVERIFIED), pub
    assert (pub["tip"], pub["unread"], pub["failed"]) == (None, None, None), pub
    assert recorded.checked(world, clone)[:3] == (1, recorded.FINDINGS, recorded.VERDICTS)
    assert recorded.checked(world, clone, "--fetched")[:3] == (1, recorded.FINDINGS, recorded.VERDICTS)
