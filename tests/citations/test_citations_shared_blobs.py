"""The citation table writes one `citations` record per key (ADR-3.4): a record's key names the file's content, never
its path, so files of identical bytes share one record. Committed and unchanged, those files are read in one batch
after the index was asked for each; the first scanned writes the record, and every other one reads it."""

from __future__ import annotations

import shutil
from collections import Counter
from pathlib import Path

from support.check import TOKENS_REGISTRIES
from support.world import local_repo_with
from tessr.registries.index import DerivedIndex, canonical_json

COPY = "It follows DEC-1 and DEC-2.\n"
SHARED = {"notes/a.md": COPY, "notes/b.md": COPY, "notes/c.md": COPY, "src/one/__init__.py": "",
          "src/two/__init__.py": "", "src/three/__init__.py": ""}
"""Three Markdown files of one content, citing, and three empty files: two keys, six paths."""


def table(repo: Path, monkeypatch) -> tuple[str, Counter]:
    """The working tree's citation table from a cold index, and how many times each `citations` key was written."""
    from tessr.citations.citations import citation_table
    from tessr.engine.service import Service
    from tessr.registries.trees import WorktreeTree

    shutil.rmtree(repo / ".git/tessera/index", ignore_errors=True)
    writes: Counter = Counter()
    put = DerivedIndex.put

    def counted(self, kind, key, value, decoded=None):
        if kind == "citations":
            writes[canonical_json(key)] += 1
        put(self, kind, key, value, decoded)

    monkeypatch.setattr(DerivedIndex, "put", counted)
    service = Service(repo)
    state = service.desired()
    tree = WorktreeTree(service.git, "worktree", service.git.resolve("HEAD"))
    built = citation_table(service.git, tree, state, service.index, service._judge(state, service._view(state), tree))
    return "".join(f"{c.path}\t{c.line}\t{c.column}\t{c.address}\n" for c in built.citations), writes


def test_files_of_identical_bytes_are_scanned_once_and_each_keeps_its_citations(world, monkeypatch):
    repo = local_repo_with(world, SHARED, registries=TOKENS_REGISTRIES, name="shared")
    cited, writes = table(repo, monkeypatch)
    twice = {key: count for key, count in writes.items() if count > 1}
    assert not twice, f"one check wrote {len(twice)} citations record(s) more than once: {twice}"
    for path in ("notes/a.md", "notes/b.md", "notes/c.md"):
        assert cited.count(f"{path}\t") == 2, f"{path} lost its citations:\n{cited}"
