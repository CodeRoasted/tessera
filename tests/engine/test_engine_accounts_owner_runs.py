"""A line that repairs the user's clone is the user's to run, never root's (ADR-3.2.2, "Root repairs nothing in the clone of
another account"): pasted by root, it writes or deletes with root's rights where the user can put a link."""

from __future__ import annotations

import pytest

from support.accounts import ROOT, UNREACHABLE, Accounts, refused
from support.accountsecret import CONFIGURATION

DAMAGES = {
    "an instruction file is a link": ("ln -s docs/notes.md CLAUDE.md", ("setup", "agents"), UNREACHABLE),
    "the configuration is gone": (f"rm {CONFIGURATION}", ("check",), "E-CONFIG-SOURCE"),
    "a ref is broken": ("echo broken > .git/refs/remotes/origin/main", ("check",), "E-GIT"),
    "git's message is a folder": ("mkdir .git/SQUASH_MSG", ("system", "pre-commit"), UNREACHABLE),
    # an engine killed as it takes the stopped one's place leaves its file there (`Accounts.stop`)
    "a folder stands at engine.json": ("rm -f .git/tessera/engine.json && mkdir -p .git/tessera/engine.json", ("status",), UNREACHABLE),
    "the storage path is a link": ("mv docs/dec docs/real && ln -s real docs/dec", ("mint", "dec", "Next"), UNREACHABLE),
}


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


@pytest.mark.parametrize("damage", DAMAGES)
def test_root_is_told_to_have_the_owner_run_the_line_that_repairs_the_clone(two, damage):
    # refs: AC-663
    """The line itself is the one that root reads in a clone of its own, where it is root's to run."""
    broken, argv, code = DAMAGES[damage]

    def line(uid: int) -> str:
        clone = two.clone(uid)
        two.ok(uid, "sh", "-c", broken, cwd=clone)
        two.trusts_with_remote(clone)
        said = two.tessr(ROOT, clone, *argv)
        two.kill_engines()
        return refused(said, code=code).replace(str(clone), "<clone>")

    usual = line(ROOT)
    assert usual and not usual.startswith("have "), usual
    assert line(two.user) == f"have {two.user} run this: {usual}"
