"""ADR-30.2.6 as amended on 2026-12-14: each `kinds` item of the graph names, in `declared.former`, its Registry's
former prefixes (ADR-1.2) in byte order, and the file carries them in `manifest.registries[].declared`, under a view
that withholds as under one that does not: a reader of the file rewrites a span in a former prefix as the clone does,
and never says that no Registry has the prefix. A field added: the format stays 3, and `requires` gains nothing."""

from __future__ import annotations

from support.kb import Exporter, graph, public

CANNED = ("view", "view-adr-line", "view-job-line", "view-hidden", "view-notes", "scoped", "scoped-unfetched",
          "scoped-dec1")


def test_every_canned_graph_names_each_registrys_former_prefixes():
    for name in CANNED:
        kinds = graph(name)["kinds"]
        missing = [kind["registry"] for kind in kinds if kind["declared"].get("former") != []]
        assert not missing, f"{name}: no former prefixes listed for {missing} (an empty list where none is recorded)"


def test_the_file_carries_each_shown_registrys_former_prefixes_and_requires_nothing_more(exporter: Exporter):
    answer = graph("view")
    for kind in answer["kinds"]:
        if kind["registry"] == "adr":
            kind["declared"]["former"] = ["DEC", "ADRS"]
    run = exporter.run(public("remove"), "public", answer=answer)
    assert run.code == 0, run.err
    manifest = run.manifest()
    held = {row["registry"]: row["declared"]["former"] for row in manifest["registries"]}
    assert held == {"adr": ["DEC", "ADRS"], "lexicon": []}, held
    assert manifest["format"] == 3 and manifest["requires"] == ["withholds"], manifest["requires"]
