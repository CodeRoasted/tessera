"""What a view withholds, searched for as plain text in the bytes it exports: an oracle that shares nothing with the four
steps of ADR-30.2.5, neither a word, a reading nor a shield. A withheld file's path and last name, and under `redact` a
title of two words or more, a name and an Address, each as the repository writes it, is a substring of the text or it is
not, first of the members as they are, then with their encodings and markup taken off and in any case.

What is found is either a limit the contract names, by the clause of support/catalogue.py that states it, or a leak. The
files are those of the generated repository and of the catalogue, and the merge of two that withhold."""

from __future__ import annotations

import html
import json
import re
from typing import Any
from urllib.parse import unquote

import pytest

from support import catalogue
from support.catalogue import CATALOGUE, address, graph_of
from support.kb import Run
from support.kbimport import cli, folder, trust
from support.kbrepos import Sandbox
from support.once import once
from support.planned import planned
from support.withheld import (A, B, DRAWN, POLICIES, TWO, asked, cases, committed, drawn_repository, policy, small_repository,
                              tables)

LIMITS = {
    "a longer shown path, parted as it is itself": "a longer shown path",
    "a page that is the project's name or a shown Registry's key": "the file says it of itself",
    "a Citation of an Address": "the marker, whose word is a withheld name",
    "a longer path that a shown file has": "a shown file's own name",
    "a last name that a shown file has too": "a shown file's own name",
    "a withheld file's name that a shown one equals but for what parts its words": "listed, and not refused",
    "a withheld file's name that a shown file has too": "a shown file's own name",
    "a file or a page of one word tied to a word": "a last name of one word, tied to a word",
    "a file every folder has": "every folder's file",
    "a name in another case": "a name in another case",
    "the slug of a name elsewhere": "a name's slug",
    "a longer name that is shown": "a longer shown name",
    "a longer number or a longer word": "a longer number or word",
    "a longer scope that ends as this repository's": "another repository's",
    "another repository's Address or name": "another repository's",
    "an Address with a letter joined to it": "listed, and not refused",
    "an Address with a letter joined to it, which is another's or in another case": "a letter joined to it",
    "a name that starts an Address": "an Address, read first",
    "a name the file says of itself": "the file says it of itself",
    "a path's words parted by a blank": "a title in another case",
    "a title that a shown node has too": "a shown node's title",
}
"""The clauses whose strings may show a withheld thing, and why the contract lets them."""


def sought(graph: dict[str, Any], withheld: set[str], redact: bool) -> set[str]:
    """The literal forms of each withheld Entry: its file's path and last name, unless a shown one stands
    in it too or every folder has it; under
    `redact`, its Address, its names and its title of two words or more."""
    out: set[str] = set()
    shown = {node["path"] for node in graph["nodes"] if node["address"] not in withheld}
    names = {item["address"]: [*item["names"], *(one["name"] for one in item["ended"])] for item in graph["names"]}
    for node in graph["nodes"]:
        if node["address"] not in withheld or node["parent"] is not None:
            continue
        for path in {node.get("path"), node.get("recorded")} - {None} - shown:
            out |= {path} | {path.rpartition("/")[2]} - {"README.md", "index.md", "decision.md"}
        if redact:
            title = node.get("title") or node.get("last_title") or ""
            out |= {node["address"], *names.get(node["address"], [])} | ({title} if " " in title else set())
    return out


def bare(text: str) -> str:
    """The text without its encodings and its markup, in one case, any blanks one."""
    for _ in range(4):
        text = unquote(html.unescape(text))
    text = re.sub(r"</?[A-Za-z][^<>]*>", "", re.sub(r"<br */?>|\\n", " ", text))
    text = re.sub(r"\]\([^()]*\)|\]\[[^\[\]]*\]", "", text)
    return re.sub(r"\s+(?:> ?)*", " ", re.sub("[*`~\\[\\]\u200b\u202e]", "", text)).replace("\\", "/").casefold()


def said(value: Any) -> str:
    if isinstance(value, dict):
        return "\n".join(map(said, value.values()))
    return "\n".join(map(said, value)) if isinstance(value, list) else value if isinstance(value, str) else ""


def by_root(run: Run) -> dict[str, str]:
    """What the file says of each Entry: its text, then every string of the lines of its nodes and citations."""
    out: dict[str, str] = {}
    text = run.members()["text.md"]
    for node in run.nodes():
        root = node["address"].partition(".")[0]
        served = text[node["text_at"]:node["text_at"] + node["text_bytes"]].decode("utf-8") if node.get("text_at") else ""
        out[root] = f"{out.get(root, '')}\n{served}\n{said(node)}"
    for citation in run.citations():
        out[citation["root"]] += "\n" + said(citation)
    return out


def found(told: str, forms: set[str]) -> list[str]:
    plain = bare(told)
    return sorted(form for form in forms if form in told or bare(form).strip() in plain)


def around(graph: dict[str, Any], run: Run) -> set[str]:
    """What the file does not show: no line of it names the node's path. A card `allow` adds has none."""
    return {node["address"] for node in graph["nodes"]} - {node["address"] for node in run.nodes() if node["path"]}


@pytest.mark.parametrize("history", [False, True], ids=["no history", "history"])
@pytest.mark.parametrize("dangling", POLICIES)
def test_no_file_of_the_generated_repository_holds_a_withheld_thing_as_plain_text(exporter, tmp_path_factory, dangling, history):
    # refs: AC-draft-dce5e6-1, AC-330, ADR-30.2.5
    """The first tree without history and the second with it: what the plan refuses is excluded, and no other, until nothing
    is; every form of every place that is exported is searched."""
    seed, *graphs = once(tmp_path_factory, "generated", drawn_repository)
    graph = graphs[history]
    named = {root: item for item in asked(cases(seed, DRAWN), dangling) for root in item.roots}
    left: set[str] = set()
    while refused := planned(exporter, policy(dangling, history, tables(), tuple(sorted(left))), graph).roots:
        assert None not in refused and not refused <= left, f"TESSERA_GATE_SEED={seed}: {refused}"
        left |= {root for one in refused for root in (named[one].roots if one in named else (one,))}
    run = exporter.run(policy(dangling, history, tables(), tuple(sorted(left))), "public", answer=graph)
    assert run.code == 0, (f"TESSERA_GATE_SEED={seed}", run.err[:2000])
    forms = sought(graph, around(graph, run) - set(named), dangling == "redact")
    assert {A.path, B.path} <= forms and len(run.nodes()) > 60, (len(run.nodes()), forms)
    leaks = [f"{named[root].name if root in named else root}: {hit}" for root, told in by_root(run).items()
             if (hit := found(told, forms))]
    assert not leaks, f"TESSERA_GATE_SEED={seed}, {dangling}: {len(leaks)}\n  " + "\n  ".join(leaks[:40])
    rest = {name: data.decode("utf-8") for name, data in run.members().items() if name in ("manifest.json", "README.md")}
    assert not [(name, hit) for name, told in rest.items() if (hit := found(told, forms))]


@pytest.mark.parametrize("dangling", POLICIES)
def test_what_a_file_of_the_catalogue_still_holds_is_a_limit_the_contract_names(exporter, tmp_path_factory, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.9
    graph = once(tmp_path_factory, "catalogue", graph_of)
    refused = {root for root in planned(exporter, catalogue.policy(dangling), graph).roots if root is not None}
    run = exporter.run(catalogue.policy(dangling, tuple(sorted(refused))), "public", answer=graph)
    assert run.code == 0, run.err[:2000]
    strings = {address(written): written for written in CATALOGUE}
    forms = sought(graph, around(graph, run) - set(strings), dangling == "redact")
    told = by_root(run)
    leaks = [f"{strings[root].text!r}, {strings[root].clause}: {hit}" for root in strings.keys() & told.keys()
             if (hit := found(told[root], forms)) and strings[root].clause not in LIMITS]
    assert len(strings.keys() & told.keys()) > 40 and not leaks, "\n" + "\n".join(sorted(leaks))


def test_the_merge_of_two_files_that_withhold_holds_what_neither_shows(tmp_path):
    # refs: AC-draft-dce5e6-1, ADR-30.2.9
    """Two repositories, each withholding under `redact`: the merged file is searched as each part is."""
    box = Sandbox(tmp_path / "sandbox")
    try:
        files = []
        for name in ("one", "two"):
            home = Sandbox(tmp_path / name)
            try:
                clone = small_repository(home, name)
                graph = committed(home, clone, "cites", {
                    TWO: f"# ADR-2 — Two\n\nIt follows {A.address}, {A.name} and [the plan](../priv/{A.file}).\n"})
                home.write(tmp_path / "views.toml", policy("redact"))
                file = tmp_path / f"{name}.kb.zip"
                home.tessr(clone, "kb", "export", "public", "--policy", str(tmp_path / "views.toml"), "--tree",
                           graph["coordinate"]["commit"], "--out", str(file))
                files.append(file)
            finally:
                home.stop()
        held = folder(tmp_path / "held" / "kb", files, trust(trusted=tuple(file.name for file in files)))
        merged = tmp_path / "merged.kb.zip"
        run = cli(box, held.parent, "kb", "merge", str(held), "--out", str(merged))
        assert run.returncode == 0, run.stderr
        told = "\n".join(said(json.loads(line)) if name.endswith(".jsonl") else data.decode("utf-8")
                         for name, data in Run(0, "", "", merged).members().items()
                         for line in (data.decode("utf-8").splitlines() if name.endswith(".jsonl") else [""]))
        forms = {form for one in (A, B) for form in (one.path, one.file, one.address, one.name, one.title)}
        assert "[withheld]" in told and "Entry 3" in told and not found(told, forms), found(told, forms)
    finally:
        box.stop()
