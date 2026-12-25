"""AC-595, its first clause: a configuration that declares no cap prints, for `tessr check --json` in four trees and
for `tessr status --json`, the same bytes as the build before the byte caps, the build's stamp aside. The build
before's bytes were recorded from main at 183b865, before the caps were built (`support.nocaps.RECORDED`)."""

from __future__ import annotations

import pytest

from support.nocaps import NOTICED, canonical, nocaps_repo, recorded, without_titles

REQUESTS = {
    "check-worktree": ("check", "--tree", "worktree", "--json"),
    "check-staged": ("check", "--tree", "staged", "--json"),
    "check-staged-changed": ("check", "--tree", "staged", "--changed", "--json"),
    "check-default": ("check", "--tree", "default", "--json"),
    "status": ("status", "--json"),
}


def test_ac595_with_no_cap_declared_check_and_status_print_the_bytes_of_the_build_before(world):
    repo = nocaps_repo(world)
    differ = {}
    for name, argv in REQUESTS.items():
        result = world.tessr(repo, *argv)
        told = NOTICED if name.startswith("check-") and name != "check-default" else []
        printed = canonical(f"exit {result.code}\n{without_titles(result.out, told)}", world.root)
        if printed != recorded(f"{name}.txt"):
            differ[name] = printed
    assert differ == {}, "\n\n".join(f"tessr {' '.join(REQUESTS[name])} printed, against the build before's:\n{text}\n"
                                     f"!=\n{recorded(name + '.txt')}" for name, text in differ.items())


@pytest.mark.parametrize("name", sorted(REQUESTS))
def test_ac595_the_recorded_bytes_name_the_fixtures_findings(name):
    """The record is the fixture's judgement, never an empty or refused one: each check names NOTE-41 and JOB-3, and
    the committed default branch JOB-3 alone, and status the grandfathered notes."""
    text = recorded(f"{name}.txt")
    assert '"errors":[' in text or name == "status", text
    if name == "status":
        assert '"kind":"shape"' in text and '"registry":"notes"' in text, text
    elif name == "check-default":
        assert "docs/tasks.md:15:4" in text and "NOTE-41" not in text, text
    else:
        assert "docs/notes/NOTE-41.md" in text and "docs/tasks.md:15:4" in text, text
