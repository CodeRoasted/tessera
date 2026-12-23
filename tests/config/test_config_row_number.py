"""`rows.key = "number"` beside `numbers_from`, and what contradicts them (AC-draft-4b6ca5-2): each fault made alone."""

from __future__ import annotations

import pytest

from support.rowrepo import findings, ran, registry, told
from support.stated import CONFIG_TEXT, FORM, FROM, SOUND, file
from support.world import configured, write_lf

KEYED = 'on = "table"\ncolumn = "Coin type"\nkey = "{}"\ntitle_column = "Coin name"'
FAULTS = {
    "no-title-column": registry(FORM.replace('\ntitle_column = "Coin name"', ""), FROM),
    "no-numbers-from": registry(FORM, ""),
    "a-counter-in-its-place": registry(FORM, "counter_start = 1"),
    "a-counter-beside-it": registry(FORM, f"{FROM}\ncounter_start = 1"),
    "numbers-from-under-id": registry(KEYED.format("id"), FROM),
    "numbers-from-under-text": registry('on = "table"\ncolumn = "Coin type"\nkey = "text"', FROM),
    "numbers-from-under-headings": registry('on = "heading"\nlevel = 2', FROM),
}


def validated(world, text: str):
    repo = world.repo("repo")
    (repo / ".tessera").mkdir()
    write_lf(repo / ".tessera/registries.toml", configured(text, ""))
    for path, body in file(*SOUND).items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, body)
    world.commit_all(repo, "configuration")
    return world.tessr(repo, "setup", "validate")


def test_the_fixture_validates(world):
    # refs: AC-draft-4b6ca5-2
    ran(validated(world, CONFIG_TEXT), "setup validate")


@pytest.mark.parametrize("fault", FAULTS)
def test_a_contradicting_declaration_is_refused(world, fault):
    # refs: AC-draft-4b6ca5-2
    answer = validated(world, FAULTS[fault])
    found = findings(answer.err)
    assert answer.code == 1 and [item.code for item in found] == ["E-CONFIG-SEMANTIC"], told(answer)
    assert found[0].at.startswith(".tessera/registries.toml#registries.coins"), found
    assert found[0].next, found
