"""Which run of a prompt's words names an Entry by its title, and how much of a prompt is read."""

from __future__ import annotations

from pathlib import Path

from support.world import EXAMPLE_REGISTRIES, local_repo_with

TITLES = {1: "Quota mirror cursor window", 2: "Harbor signal crane beside tidal lantern", 3: "Mirror and window",
          4: "Signal beside lantern", 5: "Tidal crane"}
"""DEC-1's tokens quota and cursor stand in no other document, and so does DEC-2's token harbor alone."""


def decisions(world) -> Path:
    return local_repo_with(world, {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — {title}\n\nA text.\n"
                                   for number, title in TITLES.items()}, EXAMPLE_REGISTRIES, name="titles")


def named(world, repo: Path, text: str) -> list[str]:
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=text.encode("utf-8"))
    assert result.code == 0, result.out + result.err
    return [item["address"] for item in result.json()["items"]]


def test_a_title_whose_rarest_words_stand_apart_in_the_prompt_is_not_named(world):
    # refs: AC-201
    repo = decisions(world)
    assert named(world, repo, "the quota mirror cursor") == ["DEC-1"]
    assert named(world, repo, "a quota mirror, while later the cursor window") == []


def test_a_run_of_two_of_six_title_words_names_nothing_and_one_of_three_names_the_entry(world):
    # refs: AC-201
    repo = decisions(world)
    assert named(world, repo, "a harbor signal at noon") == []
    assert named(world, repo, "a harbor signal crane at noon") == ["DEC-2"]


def test_an_address_after_the_first_32768_bytes_of_a_prompt_is_not_read(world):
    # refs: AC-204
    repo = decisions(world)
    address = " DEC-3"
    assert named(world, repo, "x" * (32768 - len(address)) + address) == ["DEC-3"]
    assert named(world, repo, "x" * 32768 + address) == []
