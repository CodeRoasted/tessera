"""A list of patterns or paths holds 128,000 characters in all its strings: one more, and it is refused at its key and
read no further. The `include` and the `exclude` of one storage, which are matched against one another, are counted
together. `citations.debt`, which names files one by one, has no limit."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from support.linear import seconds_of
from support.oddfiles import CONFIG, REGISTRIES, odd_repo, put
from support.world import configured
from tessr.config.config import REGISTRIES_FILE, format_context, validate_documents
from tessr.foundation.gitio import Git

MOST = 128_000
STORAGE = 'path = "docs/adr"\n'
OTHER = 'path = "docs/notes"\n'
KEYS: dict[str, Callable[[str], str]] = {
    "citations.exclude": lambda held: f"{REGISTRIES}\n[citations]\nexclude = {held}\n",
    "citations.history": lambda held: f"{REGISTRIES}\n[citations]\nhistory = {held}\n",
    "links.untracked": lambda held: f"{REGISTRIES}\n[links]\nuntracked = {held}\n",
    "global.files": lambda held: REGISTRIES.replace('files = ["docs/words.md"]', f"files = {held}"),
    "registries.adr.storage.exclude": lambda held: REGISTRIES.replace(STORAGE, f"{STORAGE}exclude = {held}\n"),
    "registries.adr.storage.include": lambda held: REGISTRIES.replace(STORAGE, f"{STORAGE}include = {held}\n"),
}
"""The configuration that holds a list at each key under the limit."""


def paths(characters: int, count: int | None = None, start: str = "f") -> str:
    """A TOML list of `count` paths, one for 40 characters by default, whose strings hold `characters` in all."""
    count = count or characters // 40
    each, more = divmod(characters, count)
    held = [f"{start}{number:05}{('a' * 99 + '/') * 30}"[:each + (number < more) - 4] + "a.md"
            for number in range(count)]
    assert sum(map(len, held)) == characters
    return json.dumps(held)


@pytest.fixture
def context(world):
    return format_context(Git(world.repo("lists")))


def found_in(context, registries: str) -> list[tuple[str, str, str]]:
    _, found = validate_documents({REGISTRIES_FILE: configured(registries, "").encode("utf-8")}, context)
    return [(each.code, each.location.partition("#")[2], f"{each.expected}, found {each.found}".replace(",", ""))
            for each in found]


def refused_once(found: list[tuple[str, str, str]], key: str, held: int) -> None:
    """One finding, at `key`, that names the limit and what the lists hold."""
    assert [(code, at) for code, at, _ in found] == [("E-CONFIG-SCHEMA", key)], str(found)[:900]
    assert str(MOST) in found[0][2] and str(held) in found[0][2], found


@pytest.mark.parametrize("key", KEYS)
def test_a_list_holds_128000_characters_and_no_more(context, key):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4, UGD-15.4
    count = 64 if key == "global.files" else None  # that list holds no more files
    assert found_in(context, KEYS[key](paths(MOST, count))) == []
    refused_once(found_in(context, KEYS[key](paths(MOST + 1, count))), key, MOST + 1)


def both(include: int, exclude: int) -> str:
    return REGISTRIES.replace(STORAGE, f"{STORAGE}include = {paths(include)}\nexclude = {paths(exclude, start='e')}\n")


@pytest.mark.parametrize("include, exclude, longer", [(70_001, 58_000, "include"), (58_000, 70_001, "exclude")],
                         ids=["the-include-longer", "the-exclude-longer"])
def test_the_two_lists_of_a_storage_are_counted_together_and_refused_once_at_the_longer(context, include, exclude,
                                                                                       longer):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4, UGD-15.4
    refused_once(found_in(context, both(include, exclude)), f"registries.adr.storage.{longer}", MOST + 1)
    assert found_in(context, both(1_000, MOST - 1_000)) == []


def test_the_lists_of_two_storages_are_not_added(context):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4, UGD-15.4
    text = REGISTRIES
    for storage in (STORAGE, OTHER):
        text = text.replace(storage, f"{storage}exclude = {paths(MOST)}\n")
    assert found_in(context, text) == []


def test_each_command_reads_a_list_as_long_as_the_longest_known_and_refuses_one_past_the_limit(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4, UGD-15.4
    repo = odd_repo(world)
    for held, code in ((paths(99_262, 2_589), 0), (paths(MOST + 1), 1)):
        put(world, repo, {CONFIG: configured(KEYS["citations.exclude"](held), "")})
        world.git(repo, "commit", "-q", "--no-verify", "-m", "a long list")
        for argv in (("check",), ("brief", "DEC-1"), ("status",)):
            answered = world.tessr(repo, *argv)
            assert answered.code == code, (argv, answered.err[:400])
            assert code == 0 or "error[E-CONFIG-SCHEMA]: " in answered.err and "#citations.exclude: " in answered.err, \
                (argv, answered.err[:400])


def test_a_debt_list_has_no_limit(world):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4
    """It names files one by one, as `tessr init` writes it: here 129, each with a finding that is its debt."""
    repo, held = odd_repo(world), paths(MOST + 1, 129)
    put(world, repo, {CONFIG: configured(f"{REGISTRIES}\n[citations]\ndebt = {held}\n", ""),
                      **dict.fromkeys(json.loads(held), "See DEC-999.\n")})
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a long debt list")
    judged = world.tessr(repo, "check")
    assert judged.code == 0, judged.err[:600]


def test_nothing_is_read_of_a_list_too_long(context):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.4, UGD-15.4
    """Its other defects are not told, and it takes no longer than the refusal of the same text at a key that no schema
    knows."""
    twice = paths(MOST)[:-1] + ', "", "f00000", "f00000", "../up"]'
    found = found_in(context, KEYS["citations.exclude"](twice))
    assert [(code, at) for code, at, _ in found] == [("E-CONFIG-SCHEMA", "citations.exclude")], str(found)[:900]
    long = both(MOST // 2, MOST // 2 + 1)
    unknown = long.replace("\ninclude = ", "\nodd = ").replace("\nexclude = ", "\nodder = ")
    assert [code for code, _, _ in found_in(context, unknown)] == ["E-CONFIG-SCHEMA"] * 2
    taken, ordinary = (min(seconds_of(lambda text=text: found_in(context, text)) for _ in range(3))
                       for text in (long, unknown))
    assert taken <= 3 * ordinary, f"{taken:.3f} s, and {ordinary:.3f} s for an ordinary refusal"
