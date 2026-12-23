"""A repository that declares no URL gets the same bytes from every command (AC-draft-4ba790-7): the outputs of
`tests/fixtures/urls_undeclared/`, recorded by `tests/support/urls.py` with the build before the first change of `src/`
that reads either key. This test passes from the start: it guards, and a change of these files needs its reason."""

from __future__ import annotations

from support.urls import RECORDED, undeclared_outputs


def test_every_command_gives_the_recorded_bytes(world):
    # refs: AC-draft-4ba790-7
    found = undeclared_outputs(world)
    recorded = {path.stem: path.read_text("utf-8") for path in RECORDED.glob("*.txt")}
    assert sorted(found) == sorted(recorded)
    for name, text in found.items():
        assert text == recorded[name], f"{name} is not the output recorded with neither key read"
    assert all("urls" not in text for name, text in found.items() if name.endswith("-plan")), "no plan names a key"
