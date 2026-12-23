"""The two keys that declare URLs, `links.urls` and `registries.<key>.urls` (AC-draft-4ba790-3): what each accepts, what
each refuses, and the reading of a URL that two templates match."""

from __future__ import annotations

import pytest

from support.urls import (NOTES, PLANS, PLAIN, WIRE, declared_repo, declaring, edited, errors, listed)
from support.world import configured, write_lf

CODES = """
[registries.codes]
prefix = "CODE"
title = "Codes"
counter_start = 1

[registries.codes.storage]
kind = "file"
path = "docs/codes.md"

[registries.codes.rows]
on = "heading"
level = 2
"""
BASE = 'schema = 15\n\n[project]\nname = "keys"\n' + NOTES + PLANS + CODES
PATHS, NUMBERS = "https://git.example/{path}", "https://docs.example/{n}"


def validated(world, text: str):
    repo = world.root / "keys"
    if not repo.exists():
        world.repo("keys")
        world.write_config(repo, BASE, remote="")
        world.commit_all(repo)
    write_lf(repo / ".tessera/registries.toml", configured(text, ""))
    return world.tessr(repo, "setup", "validate", "--worktree", "--json")


def accepted(world, text: str, what: str) -> None:
    result = validated(world, text)
    assert result.code == 0, f"{what} is refused: {result.out}"


def refused(result) -> list[dict]:
    assert "error" in result.json(), f"the value is accepted: {result.out}"
    error = result.json()["error"]
    return error if isinstance(error, list) else [error]


def one_refusal(world, text: str, code: str, keys: tuple[str, ...], values: tuple[str, ...]) -> dict:
    result = validated(world, text)
    found = refused(result)
    assert (result.code, [error["code"] for error in found]) == (1, [code]), result.out
    told = " ".join(str(found[0][part]) for part in ("location", "message", "expected", "found"))
    assert any(key in told for key in keys), f"the finding names none of {keys}: {found[0]}"
    assert any(value in told for value in values), f"the finding quotes none of {values}: {found[0]}"
    assert found[0]["next"] and "unknown key" not in found[0]["message"], found[0]
    return found[0]


SCHEMA, SEMANTIC = "E-CONFIG-SCHEMA", "E-CONFIG-SEMANTIC"
LINKS = {
    "no placeholder": "https://git.example/acme/", "text after the path": "https://git.example/{path}.html",
    "a query": "https://git.example/view?path=/{path}", "a fragment": "https://git.example/#{path}",
    "no scheme": "git.example/{path}", "http": "http://git.example/{path}", "no slash": "https://git.example{path}",
    "the path twice": "https://git.example/{path}/{path}", "a number": "https://git.example/{n}",
}
NOTED = {
    "no number": "https://docs.example/{title}", "nothing between": "https://docs.example/{n}{title}",
    "an unknown placeholder": "https://docs.example/{branch}/{n}", "in the host": "https://{n}.example/",
    "the number twice": "https://docs.example/{n}/{n}", "the title first": "https://docs.example/{title}/{n}",
    "the title twice": "https://docs.example/{n}-{title}-{title}", "a path": "https://docs.example/{path}",
}


@pytest.mark.parametrize("name", LINKS)
def test_a_wrong_template_of_a_path_is_refused(world, name):
    # refs: AC-draft-4ba790-3
    accepted(world, declaring(BASE, [PATHS]), "a right template")
    error = one_refusal(world, declaring(BASE, [LINKS[name]]), SCHEMA, ("links.urls",), (LINKS[name],))
    assert "urls" in error["next"], error
    accepted(world, declaring(BASE, [PATHS]), "the value corrected")


@pytest.mark.parametrize("name", NOTED)
def test_a_wrong_template_of_a_number_is_refused(world, name):
    # refs: AC-draft-4ba790-3
    accepted(world, declaring(BASE, notes=[NUMBERS]), "a right template")
    error = one_refusal(world, declaring(BASE, notes=[NOTED[name]]), SCHEMA, ("registries.notes.urls",), (NOTED[name],))
    assert "urls" in error["next"], error


def test_a_string_in_place_of_the_list_is_refused(world):
    # refs: AC-draft-4ba790-3
    accepted(world, declaring(BASE, [PATHS]), "a list")
    one_refusal(world, f'{BASE}\n[links]\nurls = "{PATHS}"\n', SCHEMA, ("links.urls",), (PATHS,))


def test_a_file_registry_declares_no_urls(world):
    # refs: AC-draft-4ba790-3
    accepted(world, declaring(BASE, notes=[NUMBERS]), "a Directory registry's")
    one_refusal(world, declaring(BASE, codes=[NUMBERS]), SEMANTIC, ("registries.codes.urls",), (NUMBERS,))
    accepted(world, BASE, "neither key")


@pytest.mark.parametrize("links, notes, plans", [
    (None, [NUMBERS], ["https://DOCS.example/{n}"]),
    ([PATHS], ["https://GIT.example/{n}"], None),
    ([PATHS, "https://GIT.example/{path}"], None, None)], ids=["two-registries", "a-path-and-a-number", "two-paths"])
def test_two_templates_that_one_url_cannot_tell_apart_are_refused(world, links, notes, plans):
    # refs: AC-draft-4ba790-3
    accepted(world, declaring(BASE, [PATHS], notes=[NUMBERS]), "templates that differ")
    given = {key: value for key, value in (("notes", notes), ("plans", plans)) if value is not None}
    written = tuple(value for values in (links, notes, plans) for value in values or ())
    one_refusal(world, declaring(BASE, links, **given), SEMANTIC,
                ("links.urls", "registries.notes.urls", "registries.plans.urls"), written)


def test_one_registry_may_hold_two_templates_of_one_beginning_and_a_list_may_be_empty(world):
    # refs: AC-draft-4ba790-3
    accepted(world, declaring(BASE, notes=[NUMBERS, NUMBERS + "-{title}"]), "two templates of one Registry")
    accepted(world, declaring(BASE, [], notes=[]), "two empty lists")
    accepted(world, BASE, "neither key")
    assert listed([]) == "[]"


def test_the_longest_template_that_matches_is_read(world):
    # refs: AC-draft-4ba790-3
    text = declaring(PLAIN, [PATHS], notes=["https://git.example/pull/{n}"])
    files = {WIRE: "# NOTE-1 — Wire\n", "README.md": "# Readme\n\n[a](https://git.example/pull/1)\n"}
    repo = declared_repo(world, files, text, name="longest", adopt=("docs/notes",))
    clean = world.tessr(repo, "check", "--json")
    assert (clean.code, errors(clean)) == (0, []), clean.out
    brief = world.tessr(repo, "brief", "NOTE-1").out
    assert "\n  README.md:3 · not in a numbered document · link\n" in brief, brief
    edited(repo, "README.md", files["README.md"] + "\n[b](https://git.example/pull/x)\n")
    dead = errors(world.tessr(repo, "check", "--json"))
    assert [(error["code"], error["found"], error["location"].split(":")[1]) for error in dead] == [
        ("E-LINK-TARGET", "pull/x", "5")], dead
