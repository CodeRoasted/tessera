"""What the file carries from the graph so an import answers as its repository does (ADR-30.2.1, 2.3, 2.6): a Global
entry's names and its ended names on its node line, a root's fields with their ranges in the text served, each shown
Registry's `declared`, the registries whole (counter included, an empty Registry too) while the view withholds
nothing, and the count of the files the configuration excludes in the stamp."""

from __future__ import annotations

from support.kb import graph, public

EVERYTHING = 'schema = 1\n\n[views.v]\ninclude = ["*"]\ndangling = "remove"\nhistory = true\n'
LEXICON_ONLY = 'schema = 1\n\n[views.v]\ninclude = ["lexicon"]\ndangling = "remove"\n'


def test_adr30_2_3_a_global_entrys_line_holds_its_names_primary_first_and_its_ended_names(exporter):
    # refs: ADR-30.2.3
    """The view withholds the other registries, so the ended names stand under `history = true` alone."""
    answer = graph("view")
    ended = [{"name": "Tome", "state": "retired"}]
    next(item for item in answer["names"] if item["address"] == "WORD-1")["ended"] = ended
    run = exporter.run(LEXICON_ONLY + "history = true\n", "v", answer=answer)
    assert run.code == 0, run.err
    lines = {node["address"]: node for node in run.nodes()}
    assert lines["WORD-1"]["names"] == ["Ledger", "Ledgers book"] and lines["WORD-1"]["ended"] == ended, lines["WORD-1"]
    assert lines["WORD-2"]["names"] == ["Vault"] and lines["WORD-2"]["ended"] == [], lines["WORD-2"]


def test_no_other_nodes_line_holds_names(exporter):
    run = exporter.run(EVERYTHING, "v")
    assert run.code == 0, run.err
    holding = [node["address"] for node in run.nodes() if "names" in node or "ended" in node]
    assert holding == ["WORD-1", "WORD-2"], holding


def test_while_the_view_withholds_nothing_the_registries_are_the_graphs_kinds_whole(exporter):
    run = exporter.run(EVERYTHING, "v")
    assert run.code == 0, run.err
    manifest = run.manifest()
    assert manifest["stamp"]["view"]["withholds"] is False, manifest["stamp"]["view"]
    kinds = graph("view")["kinds"]
    assert manifest["registries"] == kinds, (manifest["registries"], kinds)
    empty = [kind["registry"] for kind in kinds if sum(kind["counts"].values()) == 0]
    assert empty, "the view fixture declares no empty Registry, so this proves nothing about one"
    assert all(isinstance(kind["counter"], int) for kind in manifest["registries"]), manifest["registries"]


DECIDES = {"name": "Decides", "required": False, "value": "text", "values": []}
"""A declared field, as the graph gives one, less the registries it cites."""


def test_adr30_2_3_a_view_that_withholds_keeps_no_counter_and_cuts_a_fields_registries_to_those_it_shows(exporter):
    answer = graph("view")
    kind = next(kind for kind in answer["kinds"] if kind["registry"] == "lexicon")
    kind["declared"] = {**kind["declared"], "fields": [{**DECIDES, "cites": ["adr", "lexicon", "tasks"]}]}
    run = exporter.run(LEXICON_ONLY, "v", answer=answer)
    assert run.code == 0, run.err
    registries = run.manifest()["registries"]
    assert [row["registry"] for row in registries] == ["lexicon"], registries
    assert registries[0]["counter"] is None, registries[0]
    assert registries[0]["declared"]["fields"] == [{**DECIDES, "cites": ["lexicon"]}], registries[0]["declared"]


def test_adr30_2_3_a_roots_fields_are_carried_with_their_ranges_and_only_the_containers_keys(exporter):
    answer = graph("view")
    root = next(node for node in answer["nodes"] if node["address"] == "ADR-2")
    root["fields"] = [{"node": "ADR-2", "name": "Status", "value": "accepted", "within": [3, 11], "fits": True,
                       "a_key_the_container_does_not_declare": 1}]
    run = exporter.run(EVERYTHING, "v", answer=answer)
    assert run.code == 0, run.err
    line = next(node for node in run.nodes() if node["address"] == "ADR-2")
    assert line["fields"] == [{"node": "ADR-2", "name": "Status", "value": "accepted", "within": [3, 11],
                               "fits": True}], line["fields"]


def test_adr30_2_3_the_stamp_holds_the_count_of_the_files_the_configuration_excludes(exporter):
    answer = graph("view")
    answer["excluded_files"] = 7
    run = exporter.run(EVERYTHING, "v", answer=answer)
    assert run.code == 0, run.err
    assert run.manifest()["stamp"]["excluded_files"] == 7, run.manifest()["stamp"]


def test_adr30_2_3_a_view_that_withholds_states_no_count_of_excluded_files_as_it_states_no_counter(exporter):
    answer = graph("view")
    answer["excluded_files"] = 7
    run = exporter.run(public("remove"), "public", answer=answer)
    assert run.code == 0, run.err
    stamp = run.manifest()["stamp"]
    assert stamp["view"]["withholds"] is True and stamp["excluded_files"] is None, stamp
