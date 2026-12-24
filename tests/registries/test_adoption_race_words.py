"""An adoption whose file another process records between its plan and its write says what the file now is."""

from __future__ import annotations

import pytest

from support.granting import mint_in
from support.world import FORMS_REGISTRIES, local_repo_with, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError
from tessr.registries.allocator import Allocator


def test_ac25_a_file_recorded_during_its_adoption_is_named_as_the_live_entry_it_is(world, monkeypatch):
    # refs: AC-25
    repo = local_repo_with(world, {}, FORMS_REGISTRIES)
    (repo / "docs/dec").mkdir(parents=True, exist_ok=True)
    write_lf(repo / "docs/dec/DEC-1.md", "# DEC-1\n")
    world.git(repo, "add", "docs/dec")
    write_refs, minted = Allocator._write_refs, []

    def in_the_window(self, writes):
        if not minted:
            minted.append("DEC-1")
            mint_in(Allocator(self.git, self.runtime, self.state), self.state.registries["dec"], ["Concurrent"])
        return write_refs(self, writes)

    monkeypatch.setattr(Allocator, "_write_refs", in_the_window)
    with pytest.raises(TesseraError) as refused:
        Service(repo).adopt(["docs/dec/DEC-1.md"], False)
    [diagnostic] = refused.value.diagnostics
    assert (diagnostic.code, diagnostic.next) == (
        "E-ADOPT-KNOWN", "nothing to adopt: the file is DEC-1 at its recorded path; if it is another document, rename it "
        "and adopt it there: git mv docs/dec/DEC-1.md <new name> && tessr adopt <new name> --plan"), diagnostic
