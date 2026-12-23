"""One document of a Registry that this account may not read (mode 0): `tessr brief` and `tessr find` answer, or refuse
with a code of the catalog, never `E-ENGINE-INTERNAL`, which is a defect of `tessr` (UG-19, ADR-3.2). Whether they
answer from the documents they can read or refuse, and with which code, is not decided, so no test here says it."""

from __future__ import annotations

import os

import pytest

from support.brief import brief_repo
from tessr.foundation.errors import CATALOG

CLOSED = "docs/dec/DEC-2.md"


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0,
                    reason="mode 0 stops neither root nor an account on Windows from reading a file")
@pytest.mark.parametrize("argv", [("brief", "DEC-1"), ("brief", "DEC-2"), ("find", "dec", "engine")],
                         ids=["brief of another entry", "brief of its entry", "find"])
def test_a_document_that_cannot_be_read_is_no_internal_error(world, argv):
    # refs: ADR-3.2, UG-19
    """The control is the same command on the same engine, before the file is closed and after it is opened again."""
    repo = brief_repo(world)
    document = repo / CLOSED
    mode = document.stat().st_mode & 0o777
    before = world.tessr(repo, *argv, "--json")
    assert before.code == 0, before.out + before.err
    document.chmod(0)
    try:
        closed = world.tessr(repo, *argv, "--json")
    finally:
        document.chmod(mode)
    after = world.tessr(repo, *argv, "--json")
    assert (after.code, after.out) == (0, before.out), after.out + after.err
    assert "E-ENGINE-INTERNAL" not in closed.out + closed.err, (closed.code, (closed.out + closed.err)[-400:])
    if closed.code != 0:
        error = closed.error()
        assert error["code"] in CATALOG and closed.code == CATALOG[error["code"]].exit, (closed.code, error)
