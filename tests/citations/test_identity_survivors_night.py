"""The attribution pool after a failure, and the lines and forms a merge brings."""

from __future__ import annotations

import threading
import time

import pytest

from support.world import SPEC_FORM, WAIT_SECONDS, local_repo_with, within, write_lf
from tessr.citations.identity import BlamePool

PLAIN = """\
schema = 15

[project]
name = "merges"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
"""
REGISTRIES = PLAIN + SPEC_FORM
CONFIG = ".tessera/registries.toml"
SPEC = "docs/spec/SPEC-1.md"
SPEC_DOC = "# SPEC-1 — Spec\n\n## 1 Intro\n\nThe intro.\n\n## 2 Errors\n\nThe errors it raises.\n"


def test_the_pool_serves_the_next_batch_after_one_failed_with_a_task_waiting():
    """One worker, three tasks: the first fails, the second holds the worker until the third is withdrawn. The batch
    leaves the line, so the worker lives and the next request is answered; a batch left there with nothing to run ends
    every worker that takes it, and no attribution is ever answered again."""
    pool = BlamePool()
    pool.size(1)
    submitted, tick = threading.Event(), threading.Event()

    def fails() -> None:
        assert submitted.wait(WAIT_SECONDS)
        raise ValueError("the first task failed")

    def holds() -> None:
        deadline = time.monotonic() + WAIT_SECONDS
        while first in pool._line and first.waiting:
            assert not tick.wait(0.001) and time.monotonic() < deadline, "the third task was never withdrawn"

    try:
        first = pool.submit([fails, holds, lambda: "never"])
        submitted.set()
        with pytest.raises(ValueError, match="the first task failed"):
            first.results()
        assert within(lambda: pool.run([lambda: "answered"]), "answer of the pool", 10) == ["answered"]
    finally:
        pool.end()


def test_three_lines_of_the_same_bytes_are_each_matched_to_one_of_the_baseline_s(world):
    # refs: AC-125
    """The baseline's `NOTES.md` holds the citing line twice, around two other lines; the merge keeps the branch's
    order, the two together, so git credits one of them to the branch's fork, before the readable history. The
    baseline holds two such lines and the merge two: each is the baseline's, and none is `E-CITE-HISTORY`."""
    line, others = "See SPEC-1.2 for the errors.\n", "One.\nTwo.\n"
    repo = local_repo_with(world, {SPEC: SPEC_DOC}, REGISTRIES, adopt=("docs/spec",))
    config = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, config.replace("schema = 15", "schema = 8", 1))
    write_lf(repo / "NOTES.md", line + line + others)
    world.commit_all(repo, "the notes, under a schema this build does not read")
    world.git(repo, "branch", "side")
    write_lf(repo / "NOTES.md", line + others + line)
    write_lf(repo / CONFIG, config)
    held = world.commit_all(repo, "the bump, and the notes in another order")
    write_lf(repo / CONFIG, config + f'\n[identity]\nbaseline = "{held}"\n')
    world.commit_all(repo, "declare the identity baseline")
    world.git(repo, "switch", "-q", "side")
    write_lf(repo / "other.md", "Other.\n")
    world.commit_all(repo, "a file of the side's own")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    world.git(repo, "checkout", "side", "--", "NOTES.md")
    write_lf(repo / "NOTES.md", (repo / "NOTES.md").read_text("utf-8") + "Merged.\n")
    world.commit_all(repo, "the merge, keeping the side's order")
    credited = world.git(repo, "blame", "-l", "-s", f"^{held}", "HEAD", "--", "NOTES.md").splitlines()
    assert sorted(row.startswith(f"^{held[:39]}") for row in credited[:2]) == [False, True], "\n".join(credited)
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert judged.json()["errors"] == [], judged.out


def test_a_merged_branch_that_declared_the_registry_and_its_form_itself_names_its_own_commit(world):
    # refs: AC-280
    """The branch forked before any Registry was declared, and declares `spec` with its form in one commit; `main`
    declares it in the default form. The merge takes the branch's form: the finding names the branch's commit, whose
    older history declares no such Registry."""
    repo = world.repo("repo")
    empty = REGISTRIES[:REGISTRIES.index("[registries.spec]")]
    world.write_config(repo, empty, remote="")
    world.commit_all(repo, "no Registry yet")
    world.git(repo, "branch", "side")
    world.write_config(repo, PLAIN, remote="")
    (repo / SPEC).parent.mkdir(parents=True)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / "NOTES.md", "See SPEC-1.2-errors.\n")
    world.commit_all(repo, "spec in the default form")
    for argv in (("setup", "converge", "--new-ledger", "spec"), ("adopt", "docs/spec")):
        done = world.tessr(repo, *argv)
        assert done.code == 0, done.out + done.err
    world.git(repo, "switch", "-q", "side")
    world.write_config(repo, REGISTRIES, remote="")
    form = world.commit_all(repo, "spec in the numbered form")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "side", check=False)
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "the merge, in the side's form")
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert "errors" in judged.json(), judged.out + judged.err
    [error] = judged.json()["errors"]
    assert error["code"] == "E-CITE-STALE" and f"the form declared by commit {form[:12]}" in error["message"], error


def test_a_branch_that_merged_the_adoption_keeps_judging_a_line_the_default_branch_had_deleted_before_it(world):
    """`NOTES.md` cites the spec before `spec` is declared; `main` deletes the line, then declares and adopts `spec`; a
    branch forked before all that merges `main` and keeps the line. The line is older than the adoption and the
    adopted tree does not hold it: the branch is judged, and the citation resolves."""
    repo = world.repo("repo")
    notes = PLAIN.replace("registries.spec", "registries.notes").replace("SPEC", "NOTE").replace("docs/spec", "docs/notes")
    world.write_config(repo, notes, remote="")
    world.commit_all(repo, "another Registry alone")
    (repo / SPEC).parent.mkdir(parents=True)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / "NOTES.md", "# Notes\n\nSee SPEC-1.2.\n")
    world.commit_all(repo, "the spec, cited")
    world.git(repo, "branch", "topic")
    write_lf(repo / "NOTES.md", "# Notes\n")
    world.commit_all(repo, "the citation deleted")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "spec declared")
    for argv in (("setup", "converge", "--new-ledger", "spec"), ("adopt", "docs/spec")):
        done = world.tessr(repo, *argv)
        assert done.code == 0, done.out + done.err
    world.git(repo, "switch", "-q", "topic")
    write_lf(repo / "topic.md", "Topic.\n")
    world.commit_all(repo, "the topic's own file")
    world.git(repo, "merge", "-q", "--no-edit", "--no-commit", "main")
    write_lf(repo / "NOTES.md", "# Notes\n\nSee SPEC-1.2.\n")
    world.commit_all(repo, "main merged, the citation kept")
    judged = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (judged.code, judged.json().get("errors")) == (0, []), judged.out + judged.err
