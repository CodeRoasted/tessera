"""The validation of a branch's drafts, timed on a generated corpus the size of a real set of documents: it answers
within the engine's answer bound, past which the client stops waiting (`E-ENGINE-LOST`)."""

from __future__ import annotations

import importlib.util
import json
import re
import time

import pytest

from support.world import REPO

DOCUMENTS, COMMITS, SEED = 604, 1000, 1
DRAFTS = ("A first drafted decision", "A second drafted decision", "A third drafted decision")


def perf_corpus():
    spec = importlib.util.spec_from_file_location("perf_corpus", REPO / "tools" / "measure" / "perf_corpus.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.slow
@pytest.mark.runs_scripts
def test_the_validation_of_three_drafts_answers_within_the_engines_answer_bound(world):
    """Three decisions drafted on a branch of a corpus of 604 documents and 1000 commits, and pushed: `tessr draft stop`
    grants the three, and no other, before the answer bound the engine names in `engine.json` passes, timed
    from the command's start, the engine's own start included."""
    repo = world.root / "corpus"
    perf_corpus().fast_import(repo, DOCUMENTS, COMMITS, SEED)
    origin = world.bare("corpus-origin.git")
    world.git(repo, "remote", "add", "origin", str(origin))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.record_default(repo, origin)
    converged = world.tessr(repo, "setup", "converge", "--new-ledger", "adr", "--json")
    assert converged.code == 0, converged.out + converged.err
    world.git(repo, "switch", "-q", "-c", "lane")
    started = world.tessr(repo, "draft", "start")
    assert started.code == 0, started.out + started.err
    drafted = []
    for title in DRAFTS:
        minted = world.tessr(repo, "mint", "adr", title)
        assert minted.code == 0 and "(provisional)" in minted.out, (title, minted.code, minted.out, minted.err)
        drafted.append(minted.out.split("\t")[0])
    world.commit_all(repo, "Three drafted decisions")
    world.git(repo, "push", "-q", "-u", "origin", "lane")
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    began = time.monotonic()
    stopped = world.tessr(repo, "draft", "stop")
    elapsed = time.monotonic() - began
    bound = json.loads((repo / ".git/tessera/engine.json").read_text("utf-8"))["answer_seconds"]
    assert stopped.code == 0, f"exit {stopped.code} after {elapsed:.1f} s, bound {bound} s:\n{stopped.out}{stopped.err}"
    granted = re.findall(r"^granted (ADR-draft-[0-9a-f]+-[0-9]+) -> ADR-[1-9][0-9]*", stopped.out, re.MULTILINE)
    assert sorted(granted) == sorted(drafted), stopped.out
    print(f"validated in {elapsed:.1f} s, bound {bound} s")
    assert elapsed < bound, f"answered in {elapsed:.1f} s, past the engine's answer bound of {bound} s"
