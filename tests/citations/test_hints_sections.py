"""ADR-22.2, class 3, a section's title, searched for counterexamples (tessera::AC-201): over imported parts drawn from a
seeded generator, the section items the hint gives are exactly those an oracle written from the contract alone gives,
and they come in the order the contract fixes. The oracle: a section's title of at least 3 tokens, whose set of tokens
no other node's title has, when the prompt holds every one of its n tokens, each as written or plural, in sequence, or
in any order within 2n consecutive tokens when the title has two words that are not common. The parts hold no text, so
no word is common here; whether a repeated word counts once or each time is left open by the contract, and both pass.

The vocabulary is small and its words share stems (`key`, `keys`, `policy`, `policies`, `box`, `boxes`), so plurals,
shared token sets and titles that repeat a token are drawn often. One worker, one seed: every draw is reproducible."""

from __future__ import annotations

import random
from typing import Any

from tessr.citations import hints
from tessr.engine.imported import Imported, Part
from tessr.foundation.slug import slug

SEED = 354
DRAWS = 400
WORDS = ["key", "keys", "policy", "policies", "box", "boxes", "vault", "rotate", "export", "sign", "the", "a",
         "without", "ledger", "ledgers", "hint", "door"]


def _plurals(token: str) -> set[str]:
    """ADR-22.2.2's plural forms, restated from the contract: `s`; for a token of at least 4 code points `es`, and
    `ies` for a final `y`."""
    forms = {token + "s"}
    if len(token) >= 4:
        forms.add(token + "es")
        if token.endswith("y"):
            forms.add(token[:-1] + "ies")
    return forms


def _root(address: str, title: str, **more: Any) -> dict[str, Any]:
    """A bound node of `dec` with no text, as an imported part's node line holds it."""
    return {"address": address, "parent": None, "registry": "dec", "state": "bound", "title": title, "kind": "root",
            "line": None, "path": None, "resolve": None, **more}


def _part(nodes: list[dict[str, Any]]) -> Part:
    """A part of one Registry `dec` holding `nodes`, under the slug policy `ascii`."""
    registry = {"registry": "dec", "prefix": "DEC", "title": "dec", "storage": "directory",
                "declared": {"cite_policy": "strict", "former": []}}
    manifest = {"registries": [registry],
                "stamp": {"scope": "app", "slugs": "ascii", "project": "app", "commit": "c" * 40,
                          "view": {"name": "v", "dangling": "allow", "history": True, "open": [], "withholds": True}}}
    return Part(manifest, nodes, [], b"", "identity")


def _title(rng: random.Random) -> str:
    return " ".join(rng.choice(WORDS) for _ in range(rng.randint(1, 5))).capitalize()


def _draw(rng: random.Random) -> tuple[Part, list[tuple[str, str]], list[tuple[str, str]]]:
    """Some sections take the token set of an earlier root's or section's title, reordered, so a shared set is often
    drawn."""
    nodes: list[dict[str, Any]] = []
    roots, sections = [], []
    for number in range(1, rng.randint(2, 5) + 1):
        address, title = f"DEC-{number}", _title(rng)
        roots.append((address, title))
        nodes.append(_root(address, title))
        for child in range(1, rng.randint(0, 4) + 1):
            section, heading = f"{address}.{child}", _title(rng)
            if rng.random() < 0.25:
                words = slug(rng.choice([*roots, *sections])[1]).split("-")
                rng.shuffle(words)
                heading = " ".join(words).capitalize()
            sections.append((section, heading))
            nodes.append(_root(section, heading, parent=address, kind="section"))
    return _part(nodes), roots, sections


def _expected(prompt: str, roots: list[tuple[str, str]], sections: list[tuple[str, str]], distinct: bool) -> set[str]:
    words = slug(prompt).split("-")
    shapes = [frozenset(slug(title).split("-")) for _, title in (*roots, *sections)]
    out = set()
    for address, title in sections:
        tokens = slug(title).split("-")
        if len(tokens) < 3 or shapes.count(frozenset(tokens)) != 1:
            continue
        forms = [{token} | _plurals(token) for token in tokens]
        for first in range(len(words)):
            stretch = words[first:first + 2 * len(tokens)]
            sequence = len(stretch) >= len(tokens) and all(word in form for word, form in zip(stretch, forms))
            if sequence or (len(set(tokens)) if distinct else len(tokens)) >= 2 and all(
                    form & set(stretch) for form in forms):
                out.add(address)
    return out


def _sections_of(found: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in found["items"] if (item["why"] or "").startswith("section title ")]


def test_adr22_2_section_items_equal_the_contracts_oracle_on_seeded_draws():
    rng = random.Random(SEED)
    checked = matched = 0
    for draw in range(DRAWS):
        held, roots, sections = _draw(rng)
        titles = [title for _, title in sections] or ["the hint"]
        source = rng.choice(titles)
        tokens = slug(source).split("-")
        rng.shuffle(tokens)
        tokens = [token + "s" if rng.random() < 0.3 else token for token in tokens]
        if rng.random() < 0.3 and tokens:
            tokens.pop(rng.randrange(len(tokens)))
        if rng.random() < 0.3:  # words no title holds, which put a title's own words apart
            at = rng.randrange(len(tokens) + 1)
            tokens[at:at] = ["about"] * rng.randint(1, 8)
        prompt = "how about " + " ".join(tokens) + " " + " ".join(rng.choice(WORDS) for _ in range(rng.randint(0, 3)))
        graph = Imported(held)
        found = hints.hint(graph, prompt, graph.titles)
        got = {item["address"] for item in _sections_of(found)}
        want = _expected(prompt, roots, sections, True)
        assert got in (want, _expected(prompt, roots, sections, False)), (draw, prompt, roots, sections, got, want)
        checked += 1
        matched += bool(want)
    assert checked == DRAWS and matched >= DRAWS // 5, (checked, matched)


def test_adr22_2_a_whole_title_comes_before_a_run_that_leaves_a_token_out_on_seeded_draws():
    """ADR-22.2, class 3: in the class, an item whose title the prompt holds whole comes before one matched by a run
    that leaves a token of its title out."""
    rng = random.Random(SEED + 1)
    pairs = 0
    for draw in range(DRAWS):
        held, roots, sections = _draw(rng)
        whole = slug(rng.choice([title for _, title in (*roots, *sections)])).split("-")
        part_of = slug(rng.choice([title for _, title in roots])).split("-")
        pieces = [" ".join(whole), " ".join(part_of[:-1] if len(part_of) > 2 else part_of)]
        rng.shuffle(pieces)
        prompt = " and ".join(pieces)
        graph = Imported(held)
        items = [item for item in hints.hint(graph, prompt, graph.titles)["items"] if item["class"] == "title"]
        titles = dict((*roots, *sections))
        whole = [item["address"] in dict(sections) or
                 slug(item["span"]) == slug(titles[item["address"]]) for item in items]
        assert whole == sorted(whole, reverse=True), (draw, prompt, [(i["address"], i["why"]) for i in items])
        pairs += len(set(whole)) == 2
    assert pairs >= DRAWS // 20, pairs
