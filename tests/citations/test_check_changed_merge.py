"""The merge hook and the lists that accept the finding of a cited section (ADR-8.2, ADR-26.2.18, AC-74): it leaves the
identity of a cited section unjudged, so no entry is stale there for want of that verdict, while its file still cites
such a section. Each merge here is clean, and git runs the installed hooks."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import (IGNORE, ONE, OTHER, README, REC_1, REGISTRIES, committed, configure, ignoring, item, judged,
                            landed, listed_debt, placed)
from support.union import git_run, merge_head

MOVED = "# REC-1 — One\n\n## 1. Before\n\nPut first.\n\n## 2. First\n\nText.\n"
FINDINGS = {
    "E-CITE-STALE": ("REC-1.1", MOVED),
    "E-CITE-IDENTITY": ("REC-1.1", "# REC-1 — One\n\n## 1. Another\n\nWholly other words.\n"),
    "E-CITE-SECTION": ("REC-1.7", ONE + "\nOne line more.\n"),
}
"""Each finding of a cited section: the Address `README.md` cites, and the `REC-1` that `HEAD` holds since."""
KEYED = ('title = "Decisions"', 'title = "Decided"')
"""The key of the configuration the merged branch brings."""
STALE = {"item": "E-IGNORE-STALE", "debt": "E-DEBT-STALE"}


def accepting(accepted: str, code: str, lists: str = "") -> tuple[str, dict[str, str]]:
    """The configuration, `lists` its other keys of `[citations]`, and the files that accept the finding of `code`."""
    if accepted == "item":
        return REGISTRIES + (f"\n[citations]\n{lists}" if lists else ""), \
            {IGNORE: ignoring(item(code, README, FINDINGS[code][0]))}
    return REGISTRIES + listed_debt(README) + lists, {}


def merging(world, accepted: str, code: str, files: dict[str, str | None] | None = None, lists: str = "",
            brings_the_entry: bool = False) -> Path:
    """`topic`, one commit ahead of where `main` left it, about to merge `main`, whose one commit since brings a key of
    the configuration, `files` and `lists`. The finding of `code` landed on `main` before the fork, and what accepts it
    too, unless the merge `brings_the_entry`."""
    address, since = FINDINGS[code]
    repo = landed(world, {README: f"See {address}.\n"})
    committed(world, repo, {REC_1: since}, "REC-1 changes")
    assert placed(judged(world, repo)[1]) == [(code, README)]
    registries, accept = accepting(accepted, code)
    if not brings_the_entry:
        configure(world, repo, registries)
        committed(world, repo, accept, "the finding accepted")
        assert judged(world, repo, tree="HEAD") == (0, []), "the full check passes HEAD"
    world.git(repo, "checkout", "-q", "-b", "topic")
    committed(world, repo, {OTHER: "Any other file.\n"}, "the topic")
    world.git(repo, "checkout", "-q", "main")
    configure(world, repo, accepting(accepted, code, lists)[0].replace(*KEYED))
    committed(world, repo, {**(accept if brings_the_entry else {}), **(files or {})}, "a key, and more")
    world.git(repo, "checkout", "-q", "topic")
    hooked = world.tessr(repo, "setup", "hooks")
    assert hooked.code == 0, hooked.out + hooked.err
    return repo


def assert_completes(world, repo: Path, after: list[tuple[str, str]] = []) -> None:
    """`git merge` completes, and the full check of the merge commit gives `after`."""
    merged = git_run(repo, world.env, "merge", "-q", "--no-edit", "main")
    assert merged.returncode == 0 and not merge_head(world, repo), \
        f"the merge hook stops a clean merge:\n{merged.stdout}{merged.stderr}"
    assert len(world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3, "a merge commit"
    code, errors = judged(world, repo, tree="HEAD")
    assert (code, [error["code"] for error in errors]) == (1 if after else 0, after), errors


def assert_stopped(world, repo: Path, code: str) -> None:
    """`git merge` stops at the one finding `code`, which the full check of what is staged gives too."""
    merged = git_run(repo, world.env, "merge", "-q", "--no-edit", "main")
    printed = merged.stdout + merged.stderr
    assert merged.returncode != 0 and merge_head(world, repo), f"the merge completes:\n{printed}"
    assert printed.count("tessr: error[") == 1 and f"tessr: error[{code}]: " in printed, printed
    assert [error["code"] for error in judged(world, repo)[1]] == [code], "the full check of the staged tree"


@pytest.mark.parametrize("accepted", STALE)
@pytest.mark.parametrize("code", FINDINGS)
def test_ac74_a_clean_merge_that_brings_a_key_completes_over_an_accepted_finding_of_a_section(world, accepted, code):
    assert_completes(world, merging(world, accepted, code))


@pytest.mark.parametrize("accepted", STALE)
def test_ac74_a_clean_merge_that_brings_the_entry_itself_completes(world, accepted):
    assert_completes(world, merging(world, accepted, "E-CITE-STALE", brings_the_entry=True))


@pytest.mark.parametrize("accepted", STALE)
def test_ac74_a_merge_that_removes_the_one_citation_is_stopped_with_the_stale_entry(world, accepted):
    repo = merging(world, accepted, "E-CITE-STALE", {README: "Nothing cited.\n"})
    assert_stopped(world, repo, STALE[accepted])


@pytest.mark.parametrize("key", ["history", "exclude"])
@pytest.mark.parametrize("accepted", STALE)
def test_ac74_a_merge_that_brings_a_pattern_over_the_file_stops_for_an_item_and_not_for_debt(world, accepted, key):
    # refs: ADR-8.2
    """A file that `citations.exclude` or `citations.history` matches holds no Citation that an item could name; its entry of
    `citations.debt` counts nothing under the pattern, and is no fault."""
    repo = merging(world, accepted, "E-CITE-STALE", lists=f'{key} = ["{README}"]\n')
    if accepted == "item":
        assert_stopped(world, repo, STALE[accepted])
    else:
        assert_completes(world, repo)


@pytest.mark.parametrize("accepted", STALE)
def test_a_merge_that_clears_the_finding_of_a_citation_still_written_is_left_to_the_post_merge_hook(world, accepted):
    # refs: ADR-8.2, AC-74
    """The section is back where the Citation says: the merge hook cannot tell, and the full check says the entry is
    stale."""
    repo = merging(world, accepted, "E-CITE-STALE", {REC_1: ONE})
    assert_completes(world, repo, [STALE[accepted]])


@pytest.mark.parametrize("accepted", STALE)
def test_a_merge_after_which_the_file_cites_another_section_stops_for_an_item_and_not_for_debt(world, accepted):
    # refs: ADR-8.2, AC-74
    """An item names one Address; an entry of `citations.debt` names the file, and any cited section of it keeps it."""
    repo = merging(world, accepted, "E-CITE-STALE", {README: "See REC-1.2.\n"})
    if accepted == "item":
        assert_stopped(world, repo, STALE[accepted])
    else:
        assert_completes(world, repo, [STALE[accepted]])


def test_a_merge_that_removes_one_of_two_citations_an_item_counts_is_left_to_the_post_merge_hook(world):
    # refs: ADR-8.2, AC-74
    code = "E-CITE-STALE"
    repo = merging(world, "item", code)
    twice = {README: "See REC-1.1.\n\nAnd REC-1.1.\n", IGNORE: ignoring(item(code, README, "REC-1.1", 2))}
    world.git(repo, "checkout", "-q", "main")
    committed(world, repo, twice, "two Citations, both counted")
    world.git(repo, "checkout", "-q", "topic")
    world.git(repo, "reset", "-q", "--hard", "main")
    committed(world, repo, {OTHER: "Another file.\n"}, "the topic, over both")
    world.git(repo, "checkout", "-q", "main")
    configure(world, repo, REGISTRIES)
    committed(world, repo, {README: "See REC-1.1.\n"}, "one Citation goes")
    world.git(repo, "checkout", "-q", "topic")
    assert_completes(world, repo, ["E-IGNORE-STALE"])
