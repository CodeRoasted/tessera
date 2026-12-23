"""What `tessr init` opens before its answer (ADR-draft-77aa66-1.2.1): names alone where the tree holds no numbered
folder, no recognised one and no file named like one; every document otherwise. The audit follows every process of the
command and of its engine (`support.firstminute.Opened`), and is itself proved on a tree that must be read."""

from __future__ import annotations

import pytest

from support.firstminute import README, Opened, clone_of, integers, prose, shown, verdict
from support.world import write_lf

LETTERS = "abcdefghijklmnopqrstuvwxyzabcd"
PROSE = {**README, **{path: text for folder in ("guide", "howto", "reference", "about")
                      for path, text in prose(10, f"docs/{folder}").items()}}
"""The criterion's `prose`: a root README and forty documents in four folders, no digit in a name."""
UNREAD = {
    "prose": {},
    "hexadecimal": {f"docs/0x{n:02x}-V{n - 15}-{LETTERS[n - 16]}.md": "# A chapter\n" for n in range(16, 46)},
    "another-format": {f"peps/pep-{n}.txt": "A proposal\n" for n in range(1, 31)},
    "a-page-named-adr": {"a/adr/index.md": "# Dangerous goods\n"},
}
"""The trees whose names alone give the answer: `prose`, then `prose` with the files named."""
READ = {
    "two-numbers": {"docs/specs/0001-a.md": "# A\n", "docs/specs/0002-b.md": "# B\n"},
    "a-recognised-folder": {"docs/decisions/a.md": "# A\n"},
    "a-recognised-file": {"docs/roadmap.md": "# Roadmap\n"},
}


@pytest.mark.parametrize("tree", UNREAD)
def test_names_alone_decide_and_no_document_is_opened(world, tmp_path, tree):
    # refs: AC-draft-77aa66-2
    repo = clone_of(world, {**PROSE, **UNREAD[tree]})
    planned, read = Opened(world, repo, tmp_path).by("init", "--plan")
    assert planned.code == 0, shown(planned)
    assert read == set(), f"{len(read)} documents read, the first {sorted(read)[:3]}, where names decide"


def test_an_untracked_or_hidden_numbered_folder_opens_nothing(world, tmp_path):
    # refs: AC-draft-77aa66-2
    """Counterexample: a document is a tracked file, no part of its path starting with a dot, so two numbered files in
    `.github/` and two never added make no numbered folder."""
    repo = clone_of(world, {**PROSE, ".github/specs/0001-a.md": "# A\n", ".github/specs/0002-b.md": "# B\n"})
    for name in ("0001-a.md", "0002-b.md"):
        (repo / "scratch").mkdir(exist_ok=True)
        write_lf(repo / "scratch" / name, "# X\n")
    planned, read = Opened(world, repo, tmp_path).by("init", "--plan")
    assert planned.code == 0, shown(planned)
    assert read == set(), f"read {sorted(read)[:5]}"


@pytest.mark.parametrize("tree", READ)
def test_a_tree_that_may_hold_a_yes_is_read(world, tmp_path, tree):
    # refs: AC-draft-77aa66-2
    """The other side, which proves the audit: every document of the tree is read, for its title and its links, and the
    answer is still one of the three."""
    repo = clone_of(world, {**PROSE, **READ[tree]})
    planned, read = Opened(world, repo, tmp_path).by("init", "--plan")
    assert planned.code == 0, shown(planned)
    assert set(READ[tree]) <= read and len(read) > 40, f"read {len(read)}: {sorted(read)[:5]}"
    first = planned.out.split("\n", 1)[0]
    assert first.startswith(("tessr fits ", "tessr is not for ", "tessr can hold ")), shown(planned)


def test_a_roadmap_cited_by_section_is_a_yes(world):
    # refs: AC-draft-77aa66-2
    sections = "".join(f"## {n}. Step\n\nText.\n\n" for n in range(1, 41))
    links = " ".join(f"[{n}](roadmap.md#{n}-step)" for n in range(1, 41))
    repo = clone_of(world, {**PROSE, "docs/roadmap.md": "# Roadmap\n\n" + sections, "docs/plan.md": f"# Plan\n\n{links}\n"})
    said = verdict(world, repo)
    assert (said["answer"], said["fact"]) == ("yes", None), said
    assert "docs/roadmap.md" in said["lines"][0], said


def test_one_tree_gives_one_answer(world):
    # refs: AC-draft-77aa66-2
    repo = clone_of(world, PROSE)
    said = verdict(world, repo)
    assert (said["answer"], said["fact"]) == ("no", "few") and {0, 41} <= integers(said["counts"]), said
    world.git(world.root, "clone", "-q", str(world.root / "corpus.git"), str(world.root / "two/corpus"))
    runs = [world.tessr(where, "init", "--plan", "--json") for where in (repo, repo, world.root / "two/corpus")]
    assert runs[0].out == runs[1].out == runs[2].out, "\n---\n".join(run.out for run in runs)
