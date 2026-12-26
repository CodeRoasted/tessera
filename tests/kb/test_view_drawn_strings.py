"""ADR-30.2.5's rule computed twice over drawn strings: the places the plan lists are the places support/residue.py finds,
over thousands of lines made of what the catalogue's repository (support/catalogue.py) withholds and shows, each written
apart, encoded, marked up, tied to another word or set beside a slash.

The catalogue states what the contract names; here the two computations meet the forms nobody listed. Three fixed seeds are
judged in every run beside one drawn, which a failure prints and `TESSERA_GATE_SEED` replays. The graph is the engine's,
each shown Entry's text then written over with drawn lines, whose citations are none: a line is read as it stands."""

from __future__ import annotations

import copy
import os
import random

import pytest

from support.catalogue import CATALOGUE, ENDED, ENTRIES, FORMER, GONE, MOVED, NAMES, SHOWN, WITHHELD, address, graph_of, policy
from support.once import once
from support.planned import planned
from support.residue import Viewed

POLICIES = ("block", "remove", "allow", "redact")
FIXED = (1, 2, 3)
LINES = 10
"""How many drawn lines each Entry holds."""
PATHS = (*ENTRIES, *GONE.values(), MOVED)
WORDS = (*NAMES, ENDED, "Acquire Initech", "See the plan", "Clôture d'usine", "Décision d'achat", "Hidden terms", "Node.js",
         "Wedgewood", "Public decision", "買収計画", "計画", "Secret deals", "Secret deals archive", "Registry far",
         "PRIV-1", "PRIV-001", "PRIV-11", f"{FORMER}-2", "FORGE-2", "ADR-1.2", "BARE-2", "HOME-2", "HOME-9", "SEC-3", "deals",
         "far", "near", "archive", "docs/deals", "cloture-d-usine", "clôture-dusine", "decision-d-achat", "hidden-terms",
         "falcon-wing", "acquire-initech", "nodejs", "node-js", "secret-deals", "security-audit.md",
         "security/audit", "2-hidden-terms", "3-décision-dachat",
         "phase-2", "phase-1", "7-phase-2", "Phase 2", "PRIV-1st", "ROW-1.PRIV-1st", "PRIV-2.PRIV-1a")
PARTS = ("-", "_", " ", "/", "\\", "#", "::", "  ", ".", ":", "—", "-1", "-02", "é", "x", "9", "の", "[withheld]", "|", ">")
APART = (" ", "  ", "*", "**", "<b>", "<br>", "</i> ", "\\n", "&#32;", "%20", "_", "-", "/", "\u200b", "&shy;", "](x) [", "`",
         "&nbsp;", "", ". ", ": ", " | ", "\n", "\n> ", "\n\n",
         "\n>\n> ")
BESIDE = ("", " ", "", " ", "-", "_", "/", "\\", "#", "lib::", "catalogue::", "CATALOGUE::", "::", "owner::", "#", "old-", "の", "(", "../", "x", "`", "/#", "[")


def spelled(chooser: random.Random, text: str) -> str:
    """`text` written another way, or as it is."""
    way = chooser.randrange(14)
    if way == 0:
        return text.upper()
    if way == 1:
        return text.lower()
    if way == 2:
        return text.rpartition("/")[2]
    if way == 3:
        return text.rpartition(".")[0] or text
    if way == 4:
        at = chooser.randrange(len(text))
        return text[:at] + chooser.choice((f"&#{ord(text[at])};", f"&#x{ord(text[at]):x};", "".join(
            f"%{byte:02X}" for byte in text[at].encode("utf-8")))) + text[at + 1:]
    if way in (5, 6, 7) and (gaps := [at for at, char in enumerate(text) if char in " -/_"]):
        at = chooser.choice(gaps)
        return text[:at] + chooser.choice(APART) + text[at + 1:]
    if way == 8:
        at = chooser.randrange(len(text) + 1)
        return text[:at] + chooser.choice(APART) + text[at:]
    if way in (10, 11):
        apart = chooser.choice(APART)
        return "".join(apart if char in " -/_" else char for char in text)
    if way == 9:
        return "/".join(text.split("/")[-2:])
    return text


def line(chooser: random.Random) -> str:
    out = [chooser.choice(BESIDE)]
    for _ in range(chooser.randrange(1, 4)):
        out += [spelled(chooser, chooser.choice(PATHS if chooser.random() < 0.5 else WORDS)),
                chooser.choice(PARTS if chooser.random() < 0.7 else BESIDE)]
    return "".join(out)


def drawn(graph: dict, seed: int) -> dict:
    """The graph with `LINES` drawn lines in place of each string's Entry."""
    chooser, out = random.Random(seed), copy.deepcopy(graph)
    entries = {address(written) for written in CATALOGUE if not written.card}
    out["citations"] = [one for one in out["citations"] if one["root"] not in entries]
    for node in out["nodes"]:
        if node["address"] in entries:
            title = node["text"].split("\n", 1)[0]
            node["text"] = "\n\n".join([title, *(line(chooser) for _ in range(LINES))]) + "\n"
    return out


@pytest.fixture(scope="module")
def graph(tmp_path_factory: pytest.TempPathFactory):
    return once(tmp_path_factory, "catalogue", graph_of)


@pytest.fixture(scope="module")
def own_seed(tmp_path_factory: pytest.TempPathFactory) -> int:
    """The run's drawn seed, the same in each of its workers."""
    return once(tmp_path_factory, "drawn-seed", lambda _: int(
        os.environ.get("TESSERA_GATE_SEED") or random.SystemRandom().randrange(2**32)))


@pytest.mark.parametrize("dangling", POLICIES)
@pytest.mark.parametrize("fixed", [*FIXED, None], ids=[*(f"seed {seed}" for seed in FIXED), "a drawn seed"])
def test_the_places_of_drawn_lines_are_those_a_second_computation_finds(exporter, graph, own_seed, fixed, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    seed = own_seed if fixed is None else fixed
    held = drawn(graph, seed)
    texts = {node["address"]: node["text"].split("\n") for node in held["nodes"] if node.get("text")}
    computed = {(root, place.line, place.literal) for place in Viewed(held, SHOWN, WITHHELD, dangling).places()
                for root in place.roots}
    plan = planned(exporter, policy(dangling), held)
    listed = [(place.root, place.line, place.literal) for place in plan.places]
    told = [f"{what}: {literal!r} in {texts[root][at - 1] if root and at else root!r}"
            for what, places in (("let out", computed - {*listed}), ("refused", {*listed} - computed))
            for root, at, literal in sorted(places, key=str)]
    assert len(computed) > 100 and not told, f"TESSERA_GATE_SEED={seed}: {len(told)} of {len(computed)}:\n" + "\n".join(told[:60])
    assert len(listed) == len(set(listed)), f"TESSERA_GATE_SEED={seed}: a withheld node is listed twice on a line"
