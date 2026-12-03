"""ADR-29.2.1 for the attribution pool (`identity.BlamePool`): a task runs in the context of the thread that submits it,
so the object reads of a request's pool tasks go through that request's one reader, every git process counted by a
`git` first on PATH (`support.catfile`)."""

from __future__ import annotations

import os

import pytest

from support.catfile import GitLog, batches_of_this_process, commit_of, log_this_process
from tessr.citations import identity
from tessr.foundation import gitio
from tessr.foundation.gitio import Git

pytestmark = pytest.mark.skipif(os.name == "nt", reason="tessr starts git by CreateProcess, which runs no .cmd shim by "
                                "its bare name: the Windows run is a hand procedure")


@pytest.fixture
def logged(world, monkeypatch, tmp_path) -> GitLog:
    return log_this_process(world, monkeypatch, tmp_path)


def test_the_attribution_pool_reads_through_its_requests_reader(world, logged):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    identity.POOL.size(4)
    try:
        found = gitio.serve(lambda: identity.POOL.run([lambda: git.objects([f"{commit}:a"])[0][2]] * 8))
    finally:
        identity.POOL.end()
    assert found == [b"plain\n"] * 8
    readers = batches_of_this_process(logged)
    assert len(readers) == 1, f"{len(readers)} readers for one request's pool tasks"
