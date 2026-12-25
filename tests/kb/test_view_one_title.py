"""AC-569's copies of a title and of a place: a Citation cut from a heading is cut from every copy of the title, whatever
form writes the heading, and no line number of a source file stands in the file of a view that withholds anything."""

from __future__ import annotations

import shutil

import pytest

from support.kb import graph, public
from support.kbrepos import Sandbox
from support.planned import planned
from support.withheld import A, B, committed, policy, small_repository

LINK = f"[the plan](../priv/{A.file})"
ADR_2, ADR_3, ADR_4 = (f"docs/adr/ADR-{number:03}.md" for number in (2, 3, 4))
HEADINGS = {"a number sign": "# {id} — See {it}\n", "a line of equal signs": "{id} — See {it}\n===\n"}
FRONT_MATTER = "---\ntitle: See {it}\n---\n\nText.\n"
CUT = {"remove": "See the plan", "allow": "See the plan", "redact": "See [withheld]"}


@pytest.fixture(scope="module")
def small(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("titles")
    box = Sandbox(root / "sandbox")
    try:
        yield box, small_repository(box)
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


@pytest.fixture(scope="module")
def titled(small):
    """Per form of heading, the graph of a tree where `ADR-2`, which `ADR-4` was retired by, and `ADR-3` have one title
    that holds a link to a withheld file."""
    return {form: committed(*small, f"title-{at}", {
        ADR_2: heading.format(id="ADR-2", it=LINK), ADR_3: heading.format(id="ADR-3", it=LINK)})
        for at, (form, heading) in enumerate({**HEADINGS, "front matter": FRONT_MATTER}.items())}


@pytest.mark.parametrize("dangling", sorted(CUT))
@pytest.mark.parametrize("form", sorted(HEADINGS))
def test_a_link_in_a_heading_is_cut_alike_from_every_copy_of_the_title(exporter, titled, form, dangling):
    # refs: AC-draft-dce5e6-1, AC-569, ADR-30.2.5
    run = exporter.run(policy(dangling), "public", answer=titled[form])
    assert run.code == 0, run.err
    nodes = {node["address"]: node for node in run.nodes()}
    title = CUT[dangling]
    assert [nodes[address]["title"] for address in ("ADR-2", "ADR-3")] == [title, title]
    assert [item["title"] for item in nodes["ADR-3"]["equal_titles"]] == [title], nodes["ADR-3"]
    hops = [*nodes["ADR-4"]["superseded_by"], *nodes["ADR-4"]["resolve"]["superseded_by"]]
    assert [hop["title"] for hop in hops] == [title, title], nodes["ADR-4"]
    members = run.members()
    assert f"| ADR-2 | {title} |" in members["README.md"].decode("utf-8")
    assert f"<!-- tessera: ADR-2 · {title} · " in members["text.md"].decode("utf-8")


@pytest.mark.parametrize("dangling", ["block", *sorted(CUT)])
def test_a_link_to_a_withheld_file_in_a_front_matter_title_refuses_the_export_at_its_line(exporter, titled, dangling):
    # refs: AC-draft-dce5e6-1, AC-569, ADR-30.2.5
    """Front matter holds no link, so nothing is cut there and the path stands."""
    plan = planned(exporter, policy(dangling), titled["front matter"])
    assert {(place.root, place.path, place.line) for place in plan.places} >= {("ADR-2", ADR_2, 2), ("ADR-3", ADR_3, 2)}
    refused = exporter.run(policy(dangling), "public", answer=titled["front matter"])
    assert refused.code == 1 and "error[E-KB-RESIDUE]" in refused.err and not refused.file.exists(), refused.err


@pytest.fixture(scope="module")
def cards(small):
    """`ADR-4`, retired, titled with a link to `PRIV-1`; `ADR-2` cites `PRIV-1`, titled with a link to `PRIV-12`."""
    return committed(*small, "cards", {
        ADR_4: f"# ADR-4 — See {LINK}\n", ADR_2: f"# ADR-2 — Two\n\nIt follows {A.address}.\n",
        A.path: f"# {A.address} — Read [the other]({B.file})\n"})


def test_a_link_in_a_card_s_title_leaves_under_block_and_is_cut_under_the_others(exporter, cards):
    # refs: AC-569, ADR-30.2.5
    blocked = exporter.run(policy("block"), "public", answer=cards)
    assert blocked.code == 1 and "error[E-KB-DANGLING]" in blocked.err and f"    ADR-4  {ADR_4}:1  link" in blocked.err, \
        blocked.err
    for dangling, title in CUT.items():
        run = exporter.run(policy(dangling), "public", answer=cards)
        assert run.code == 0, run.err
        assert {node["address"]: node["title"] for node in run.nodes()}["ADR-4"] == title, dangling


def test_under_allow_a_card_s_title_loses_the_destination_of_a_link_to_another_withheld_file(exporter, cards):
    # refs: AC-569, AC-329
    run = exporter.run(policy("allow"), "public", answer=cards)
    assert run.code == 0, run.err
    assert {node["address"]: node["title"] for node in run.nodes()}[A.address] == "Read the other"
    assert not [name for name, data in run.members().items() if B.file.encode() in data]


def test_allow_keeps_an_address_and_a_name_whole_and_of_a_link_to_a_withheld_file_its_words_alone(exporter, small):
    # refs: AC-draft-dce5e6-1, AC-329, ADR-30.2.5
    """`PRIV-1` is named by a link alone, so it has no card; the link to the repository's `README.md`, no Entry's
    document, is unchanged."""
    held = committed(*small, "allowed", {
        ADR_2: f"# ADR-2 — Two\n\nSee {LINK} and [this](../../README.md), {B.address} and {A.name}.\n"})
    run = exporter.run(policy("allow"), "public", answer=held)
    assert run.code == 0, run.err
    text = run.served("ADR-2")
    assert text.endswith(f"\nSee the plan and [this](../../README.md), {B.address} and {A.name}.\n".encode()), text
    name = next(item["address"] for item in held["names"] if A.name in item["names"])
    lines = [(line["kind"], line["to"]) for line in run.citations() if line["root"] == "ADR-2"]
    assert lines == [("link", None), ("address", B.address), ("name", name)], lines
    cards = {node["address"] for node in run.nodes() if node["path"] is None and node["state"] == "bound"}
    assert cards == {B.address, name}, cards
    bare = committed(*small, "bare", {ADR_2: f"# ADR-2 — Two\n\nSee https://example.invalid/{A.path} there.\n"})
    refused = exporter.run(policy("allow"), "public", answer=bare, out="bare.kb.zip")
    assert refused.code == 1 and "error[E-KB-RESIDUE]" in refused.err and f"{ADR_2}:3" in refused.err, refused.err


ALL = 'schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n'


def coordinates(run) -> dict[str, list]:
    """Every place in a source file that the run's file states, by the key that holds it."""
    nodes = run.nodes()
    answers = [node["resolve"] for node in nodes if isinstance(node.get("resolve"), dict)]
    held = {"line": [node["line"] for node in nodes], "range": [item["range"] for item in run.citations()],
            "lines": [answer.get("lines") for answer in answers], "bytes": [answer.get("bytes") for answer in answers],
            "table_header": [node["table_header"].get("lines") for node in nodes if node.get("table_header")],
            "followed_from": [answer.get("followed_from") for answer in answers],
            "recorded_as": [answer.get("recorded_as") for answer in answers]}
    return {key: [value for value in values if value is not None] for key, values in held.items()}


@pytest.mark.parametrize("dangling", ["remove", "allow", "redact"])
def test_no_place_in_a_source_file_stands_in_the_file_of_a_view_that_withholds(exporter, dangling):
    # refs: AC-569, ADR-30.2.5
    run = exporter.run(public(dangling), "public", answer="view")
    assert run.code == 0 and run.manifest()["stamp"]["view"]["withholds"] is True, run.err
    assert not any(coordinates(run).values()), coordinates(run)


@pytest.mark.parametrize(("policy_text", "view", "stated"), [(public("remove"), "public", None), (ALL, "all", "docs/old.md")],
                         ids=["withholding", "whole"])
def test_the_locator_a_moved_row_was_recorded_at_stands_in_the_file_of_a_whole_view_alone(exporter, policy_text, view, stated):
    # refs: AC-569
    held = graph("view")
    next(node for node in held["nodes"] if node["address"] == "WORD-1")["resolve"]["recorded_as"] = "docs/old.md"
    run = exporter.run(policy_text, view, answer=held)
    assert run.code == 0, run.err
    assert next(node for node in run.nodes() if node["address"] == "WORD-1")["resolve"].get("recorded_as") == stated


def test_every_place_in_a_source_file_stands_in_the_file_of_a_view_that_withholds_nothing(exporter):
    # refs: AC-draft-dce5e6-1, AC-569
    run = exporter.run(ALL, "all", answer="view")
    assert run.code == 0 and run.manifest()["stamp"]["view"]["withholds"] is False, run.err
    meant, stated = graph("view"), coordinates(run)
    assert stated["line"] == [node["line"] for node in meant["nodes"] if node["line"] is not None] != []
    assert stated["range"] == [item["range"] for item in meant["citations"]] != []
    assert stated["lines"] and stated["bytes"] and stated["table_header"] and stated["followed_from"], stated


def test_the_table_header_and_the_declaration_state_no_line_and_a_name_s_path_is_a_shown_file(exporter):
    # refs: AC-569, ADR-30.2.3
    """The Global registry's two files, `Vault`'s the second: a view that withholds `Vault` names the first alone."""
    held = graph("view")
    declared = {"lines": [4, 6], "text": '[global.entry]\nname = "Ledger"\n'}
    next(item for item in held["names"] if item["address"] == "WORD-1")["declaration"] = declared
    next(node for node in held["nodes"] if node["address"] == "WORD-2").update(path="docs/more.md", recorded="docs/more.md")
    next(kind for kind in held["kinds"] if kind["registry"] == "lexicon")["path"] = "docs/lexicon.md, docs/more.md"
    seen = {}
    for name, view, text in (("public", "public", public("remove")), ("all", "all", ALL)):
        run = exporter.run(text, view, answer=held, out=f"{name}.kb.zip")
        assert run.code == 0, run.err
        nodes = {node["address"]: node for node in run.nodes()}
        paths = {item["registry"]: item["path"] for item in run.manifest()["registries"]}
        seen[name] = (nodes["WORD-1"]["declaration"], nodes["WORD-1"]["table_header"]["lines"],
                      paths["lexicon"])
    header = next(node for node in held["nodes"] if node["address"] == "WORD-1")["table_header"]["lines"]
    assert header and seen["all"] == (declared, header, "docs/lexicon.md, docs/more.md"), seen
    assert seen["public"] == ({**declared, "lines": None}, None, "docs/lexicon.md"), seen


def test_an_ended_name_stands_in_the_file_only_when_the_view_shows_history(exporter):
    # refs: AC-569, ADR-30.2.3
    held = graph("view")
    ended = {"name": "Old book", "restored_from": None, "state": "retired", "successor": None}
    next(item for item in held["names"] if item["address"] == "WORD-1")["ended"] = [ended]
    for more, meant in (({}, []), ({"history": "true"}, [ended])):
        run = exporter.run(public("remove", **more), "public", answer=held)
        assert run.code == 0, run.err
        assert next(node for node in run.nodes() if node["address"] == "WORD-1")["ended"] == meant, more
