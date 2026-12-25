"""A markdown text is read as it was before its readers were made linear: its citations, links, headings, anchors, parts
and rows, for texts drawn from the constructs that `test_citations_linear.py` measures and for the files of this
repository. And a pattern matches what it matched. The readings are compared by the digests that the earlier reader
gave (`support.readings`)."""

from __future__ import annotations

import hashlib

import pytest

from support.readings import GROUP, PATTERNS, RECORDED_AT, TEXTS, digest, group, matched, reading, recorded
from support.world import REPO, run_bounded

PREFIXES = ("AC", "ADR", "EX", "KBG", "RUL", "TERM", "UC", "UG", "UGD")
SLICES = 6


@pytest.mark.parametrize("part", range(SLICES))
def test_a_drawn_text_is_read_as_it_was(part):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    before = recorded()["texts"]
    assert len(before) == TEXTS // GROUP
    changed = [at * GROUP for at in range(part, len(before), SLICES) if group(at * GROUP) != before[at]]
    assert not changed, f"the {GROUP} texts from each of {changed} are read otherwise than at {RECORDED_AT}"


def test_a_drawn_pattern_matches_what_it_matched():
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    before = recorded()["patterns"]
    assert len(before) == PATTERNS // GROUP
    changed = [at * GROUP for at in range(len(before)) if matched(at * GROUP) != before[at]]
    assert not changed, f"the {GROUP} patterns from each of {changed} match otherwise than at {RECORDED_AT}"


@pytest.mark.reads_repository
def test_a_file_of_this_repository_is_read_as_it_was():
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    """Judged for each file that still holds the bytes it held when the digests were recorded."""
    before = recorded()["files"]
    listed = run_bounded(["git", "ls-files", "-z", "--", "*.md"], cwd=REPO, capture_output=True, check=True).stdout
    read, changed = 0, []
    for path in filter(None, listed.decode("utf-8").split("\0")):
        if not (REPO / path).is_file():
            continue
        data = (REPO / path).read_bytes()
        held = before.get(hashlib.sha256(data).hexdigest()[:10])
        if held is not None:
            read += 1
            if digest([reading(data, PREFIXES)]) != held:
                changed.append(path)
    assert read, f"no file holds the bytes it held at {RECORDED_AT}: record the digests again"
    assert not changed, f"read otherwise than at {RECORDED_AT}: {changed}"
