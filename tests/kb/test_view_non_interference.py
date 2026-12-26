"""ADR-30.2.5's non-interference as a property, over generated repositories (support/withheld.py): what a view withholds
changes no byte of its file, or the export is refused, wherever a shown document writes it.

- The property: one generated repository holds a shown Entry for each form at each place, alone, the fixed list every run
  judges, then for forms drawn together by a seed each failure prints and `TESSERA_GATE_SEED` replays; two committed trees differ by withheld things alone; under each policy, with and
  without `history`, the plan refuses a case, or the two files that hold it are equal byte for byte.
- The rule computed twice: the places the plan refuses are those support/residue.py finds, over every string.
- The smallest cases the property failed on, each a whole export of a repository that holds it and nothing else of the
  kind, by `tessr kb export`'s own code.

What the engine answers over such a file is judged by test_view_answers.py."""

from __future__ import annotations

import json
import os
import random
from typing import Any

import pytest

from support.kbrepos import Sandbox
from support.once import once
from support.planned import planned
from support.residue import Viewed
from support.withheld import (A, B, HOST, POLICIES, SMALLEST, TWO, asked, built, cases, committed, excluded, policy,
                              small_repository, tables, tree)

DRAWN = 150
"""How many cases of forms drawn together a run adds to every form alone at every place."""


def drawn_repository(root) -> list[Any]:
    """The seed its drawn cases came from, and the graphs of its two trees."""
    seed = int(os.environ.get("TESSERA_GATE_SEED") or random.SystemRandom().randrange(2**32))
    all_cases = cases(seed, DRAWN)
    box = Sandbox(root / "sandbox")
    try:
        clone = built(box, all_cases)
        return [seed, committed(box, clone, "first", tree(A, False, all_cases)),
                committed(box, clone, "second", tree(B, True, all_cases))]
    finally:
        box.stop()


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory):
    """The seed of the generated repository's drawn cases, its cases, and its two trees' graphs."""
    seed, *graphs = once(tmp_path_factory, "generated", drawn_repository)
    all_cases = cases(seed, DRAWN)
    print(f"TESSERA_GATE_SEED={seed}, {len(all_cases)} cases")
    assert [graph["verdict"]["exit"] for graph in graphs] == [0, 0], [graph["verdict"] for graph in graphs]
    return seed, all_cases, graphs


PLACED = ("text_at", "line_at")


@pytest.mark.parametrize("history", [False, True], ids=["no history", "history"])
@pytest.mark.parametrize("dangling", POLICIES)
def test_what_a_view_withholds_changes_no_byte_of_its_file_wherever_a_shown_entry_writes_it(exporter, generated,
                                                                                             dangling, history):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5, AC-569
    """The cases that either tree's plan refuses are excluded from both; the two files of the others are equal. Each case
    is first compared less its place in `text.md`, which every longer text before it moves."""
    seed, all_cases, graphs = generated
    questions_asked = asked(all_cases, dangling)
    viewed = policy(dangling, history, tables())
    refused = set().union(*(planned(exporter, viewed, graph).roots for graph in graphs))
    judged = [item for item in questions_asked if item.judged]
    kept = [item for item in judged if not refused & set(item.roots)]
    assert 0 < len(kept) < len(judged), (f"TESSERA_GATE_SEED={seed}", len(kept), len(judged))
    left = tuple(root for item in questions_asked if item not in kept for root in item.roots)
    runs = [exporter.run(policy(dangling, history, tables(), left), "public", answer=graph, out=f"{at}.kb.zip")
            for at, graph in enumerate(graphs)]
    assert [run.code for run in runs] == [0, 0], (f"TESSERA_GATE_SEED={seed}", [run.err[:2000] for run in runs])
    first, second = ({node["address"]: ({key: node[key] for key in node if key not in PLACED},
                                        run.served(node["address"]) if node["text_at"] is not None else b"")
                      for node in run.nodes() if node["parent"] is None} for run in runs)
    told = [f"{item.name}: {[key for key in first[root][0] if first[root][0][key] != second[root][0].get(key)]}"
            for item in kept for root in item.roots if first[root] != second[root]]
    assert not told, (f"TESSERA_GATE_SEED={seed}, {dangling}: {len(told)} entries of the {len(kept)} exported cases tell the two trees apart "
                      f"({len(judged)} judged):\n  " + "\n  ".join(told))
    assert outside_coordinates(runs[0]) == outside_coordinates(runs[1]), f"TESSERA_GATE_SEED={seed}"


@pytest.mark.parametrize("history", [False, True], ids=["no history", "history"])
@pytest.mark.parametrize("dangling", POLICIES)
def test_the_places_the_export_refuses_are_the_places_a_second_computation_finds(exporter, generated, dangling,
                                                                                  history):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """Over every string of the generated repository: the root, the line or the field, and the thing as the repository
    writes it. Under `block`, a root whose Citation leaves the view is refused for it before the gate, so its places are
    left out of both sides."""
    seed, all_cases, graphs = generated
    names = {root: item.name for item in asked(all_cases, dangling) for root in item.roots}
    plan = planned(exporter, policy(dangling, history, tables()), graphs[0])
    computed = Viewed(graphs[0], ("adr", "lexicon", "log", *tables()), tuple(excluded()), dangling, history).places()
    meant = [place for place in computed if not place.roots & plan.leaving]
    listed = [place for place in plan.places if place.root not in plan.leaving]

    def one(place, other) -> bool:
        return other.root in place.roots and other.literal == place.literal and other.line == place.line and (
            place.where is None) == (other.field is None)

    def said(root, what) -> str:
        return f"{names.get(root, root)}: {what}"

    wrong = [said(min(map(str, place.roots)), f"{place.literal!r} at {place.where or place.line} let out")
             for place in meant if not any(one(place, other) for other in listed)]
    wrong += [said(other.root, f"refused, at {other}") for other in listed if not any(one(place, other) for place in meant)]
    assert meant and not wrong, f"TESSERA_GATE_SEED={seed}, {dangling}: {len(wrong)} of {len(meant)}:\n  " + "\n  ".join(sorted(wrong))
    assert len(listed) == len(meant), f"TESSERA_GATE_SEED={seed}: a withheld node is listed once a line"


# -- the smallest cases -------------------------------------------------------------------------------------------

LET_OUT = {"to a shown entry": f"<{HOST}docs/rows/row.md>", "of an email address": "`a` <b@example.invalid>"}
"""Autolinks that name nothing withheld."""


def small_graphs(root) -> dict[str, list[dict[str, Any]]]:
    """Over the smallest repository, each smallest case's two trees, by the case's name, and one tree of each autolink."""
    box = Sandbox(root / "sandbox")
    try:
        clone = small_repository(box)
        graphs = {case.name: [committed(box, clone, f"case-{at}-{secret.address}", case.tree(secret)) for secret in (A, B)]
                  for at, case in enumerate(SMALLEST)}
        return graphs | {name: [committed(box, clone, f"autolink-{at}", {TWO: f"# ADR-2 — Two\n\nSee {written}.\n"})]
                         for at, (name, written) in enumerate(LET_OUT.items())}
    finally:
        box.stop()


@pytest.fixture(scope="module")
def small(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[dict[str, Any]]]:
    return once(tmp_path_factory, "smallest", small_graphs)


COORDINATES = ("commit", "configuration", "committed", "ledger_digest")


def outside_coordinates(run) -> dict[str, Any]:
    """The file's members less the stamp's coordinates, which AC-569 sets apart: out of the manifest, and out of
    `README.md`, which repeats the commit."""
    members = {name: data.decode("utf-8") for name, data in run.members().items()}
    manifest = json.loads(members["manifest.json"])
    members["README.md"] = members["README.md"].replace(manifest["stamp"]["commit"], "<commit>")
    manifest["stamp"] = {key: value for key, value in manifest["stamp"].items() if key not in COORDINATES}
    manifest["members"] = [item for item in manifest["members"] if item["name"] != "README.md"]
    return {**{name: text.splitlines() for name, text in members.items()}, "manifest.json": manifest}


@pytest.mark.parametrize(("case", "dangling"), [(case, dangling) for case in SMALLEST for dangling in case.policies],
                         ids=lambda value: value if isinstance(value, str) else value.name)
def test_the_smallest_case_changes_no_byte_of_the_file_or_refuses_the_export(exporter, small, case, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5, AC-569
    graphs = small[case.name]
    assert [graph["verdict"]["exit"] for graph in graphs] == [0, 0], [graph["verdict"] for graph in graphs]
    runs = [exporter.run(policy(dangling), "public", answer=graph, out=f"{at}.kb.zip")
            for at, graph in enumerate(graphs)]
    if any(run.code for run in runs):
        assert all(run.code == 1 and ("error[E-KB-RESIDUE]" in run.err or "error[E-KB-DANGLING]" in run.err)
                   and not run.file.exists() for run in runs), [run.err for run in runs]
        return
    first, second = map(outside_coordinates, runs)
    told = [(name, one, other) for name in first if name != "manifest.json"
            for one, other in zip(first[name], second[name]) if one != other]
    assert first == second, "\n".join(f"{name}:\n  - {one}\n  + {other}" for name, one, other in told)


@pytest.mark.parametrize("name", LET_OUT)
def test_an_autolink_to_nothing_withheld_is_no_residue(exporter, small, name):
    # refs: ADR-30.2.5, AC-569
    """A withheld path is refused in code too (support/catalogue.py); an autolink that names none is let out."""
    run = exporter.run(policy("remove"), "public", answer=small[name][0])
    assert run.code == 0 and LET_OUT[name].encode("utf-8") in run.served("ADR-2"), run.err
