"""The first convergence of a Registry over a file whose name one system cannot create (ADR-4.2): refused, and no
Ledger adopts it."""

from __future__ import annotations

import os

import pytest

from support.landed import DEC, HEAD, landed_repo, ledger

NAMED = DEC.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}{title}.md"\n')


@pytest.mark.skipif(os.name == "nt", reason="Windows cannot create the files this test commits")
@pytest.mark.parametrize("names", [
    pytest.param(["DEC-1-a?b.md"], id="a character Windows refuses"),
    pytest.param(["DEC-1-one.md", "dec-1-ONE.md"], id="two names one folder folds together")])
def test_convergence_adopts_no_file_another_system_cannot_check_out(world, names):
    # refs: ADR-4.2
    registries = HEAD + NAMED.replace("{PREFIX}-{n}{title}", "{PREFIX}-{n}-{title}")
    repo = landed_repo(world, registries, {f"docs/dec/{name}": "# One\n" for name in names}, converged=False)
    refused = world.tessr(repo, "setup", "converge", "--json")
    assert refused.code == 1, f"a Ledger was made:\n{refused.out}"
    error = refused.error()
    codes = {item["code"] for item in (error if isinstance(error, list) else [error])}
    assert codes == {"E-FORM-PORTABLE"}, refused.out
    assert ledger(world, repo, "dec") is None
