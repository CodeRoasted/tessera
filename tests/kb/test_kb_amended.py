"""ADR-30's second amendment of 2026-12-13, the exporter's side (AC-567 to -5): an export reads a commit
`check` passes and stamps its date, names its repository by a fingerprint, changes no byte for
what its view withholds, refuses a residue of it, and writes no key it does not know. On canned graphs that carry the
engine's new fields (tests/contract/repos.py computes them from the repository until the engine serves them)."""

from __future__ import annotations

import copy
import json
import os
import random
import re

import pytest

from support.kb import graph, public
from tessr.kb.container import FEATURES, KEYS

ALL = 'schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n'


def node(held: dict, address: str) -> dict:
    return next(item for item in held["nodes"] if item["address"] == address)


def inserted(held: dict, root: str, at: int, data: str) -> dict:
    """`held` with `data` written at byte `at` of `root`'s text, every position of that root at or after it moved."""
    size = len(data.encode("utf-8"))
    text = node(held, root)["text"].encode("utf-8")
    node(held, root)["text"] = (text[:at] + data.encode("utf-8") + text[at:]).decode("utf-8")

    def moved(pair: list[int]) -> list[int]:
        return [pair[0] + size if pair[0] >= at else pair[0], pair[1] + size if pair[1] >= at else pair[1]]

    for item in held["nodes"]:
        if item["address"] != root and item["parent"] is not None and item["address"].startswith(root + "."):
            item["within"] = moved(item["within"])
    for citation in held["citations"]:
        if citation["root"] == root:
            citation["within"] = moved(citation["within"])
            if citation.get("destination"):
                citation["destination"] = moved(citation["destination"])
    return held


# AC-567: a commit, its own date, and a tree check passes

@pytest.mark.parametrize("tree", ["worktree", "staged"])
def test_a_worktree_or_staged_graph_is_refused_and_plan_reads_it(exporter, tree):
    held = graph("view")
    held["coordinate"] = {"tree": tree}
    held["committed"] = None
    run = exporter.run(public("remove"), "public", "--tree", tree, answer=held)
    assert run.code == 1 and "error[E-KB-TREE]" in run.err and tree in run.err, run.err
    assert not run.file.exists()
    plan = exporter.run(public("remove"), "public", "--tree", tree, "--plan", answer=held)
    assert plan.code == 0 and "leaving the view: 7 citations" in plan.out, (plan.out, plan.err)
    assert not [path for path in os.listdir(exporter.directory) if path.endswith(".zip")]


def test_the_stamp_and_the_record_hold_the_commit_s_own_date_and_no_member_a_clock_s(exporter):
    held = graph("view")
    held["committed"] = "2026-03-01T04:30:00Z"
    run = exporter.run(public("remove"), "public", "--json", answer=held)
    assert run.code == 0 and run.json()["committed"] == "2026-03-01T04:30:00Z", run.out
    assert run.manifest()["stamp"]["committed"] == "2026-03-01T04:30:00Z"
    every = b"".join(run.members().values()).decode("utf-8")
    assert "2026-12-13" not in every and not re.search(r"\d\d:\d\d(:\d\d)?(\.\d+)?[+-]\d\d", every), every


def test_a_repository_with_no_fingerprint_is_refused(exporter):
    held = graph("view")
    held["identity"] = None
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 1 and "error[E-KB-IDENTITY]" in run.err and "next: tessr system identity\n" in run.err, run.err
    assert not run.file.exists()


# AC-568, as the Founder narrowed it on 2026-12-13 (no serving in stage 2): a fingerprint, no URL

def test_the_fingerprint_names_the_file_and_no_repository_unless_the_view_declares_one(exporter):
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    assert run.manifest()["stamp"]["identity"] == {"repository": None, "fingerprint": graph("view")["identity"]}
    declared = exporter.run(public("remove", repository='"https://example.org/acme/app"'), "public", out="two.kb.zip")
    assert declared.code == 0, declared.err
    assert declared.manifest()["stamp"]["identity"] == {"repository": "https://example.org/acme/app",
                                                        "fingerprint": graph("view")["identity"]}


@pytest.mark.parametrize("url", ["http://example.org/acme/app", "https://example.org", "https://example.org/",
                                 "https://token@example.org/acme/app", "https://example.org/acme/app?ref=main",
                                 "https://example.org/acme/app#readme", "git@example.org:acme/app.git", "42"])
def test_a_repository_that_is_no_https_url_with_a_host_and_a_path_alone_is_refused(exporter, url):
    value = url if url == "42" else f'"{url}"'
    run = exporter.run(public("remove", repository=value), "public")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and "view public: repository" in run.err, run.err
    assert not run.file.exists()


@pytest.mark.parametrize("key", ["url", "audience"])
def test_a_serving_key_is_no_view_key(exporter, key):
    run = exporter.run(public("remove") + f'{key} = "https://example.org/acme/app"\n', "public")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and f"no view key is named {key}" in run.err, run.err


# AC-569: what a view withholds changes no byte

def withheld_change(held: dict, change: str) -> None:
    """One change to what `public.toml` withholds, made in a graph."""
    adr_2, adr_3, term_2, adr_1 = (node(held, address) for address in ("ADR-2", "ADR-3", "WORD-2", "ADR-1"))
    if change == "adr-2 title":
        adr_2["title"] = "Hidden scheme of another length"
        for hop in [*adr_3["superseded_by"], *adr_3["resolve"]["superseded_by"]]:
            hop["title"] = adr_2["title"]
    elif change == "adr-2 text":
        adr_2["text"] += "One more secret line, of some length.\n"
    elif change == "adr-2 successor":
        adr_2["superseded_by"] = [{"address": "JOB-2", "state": "bound", "title": "Second task"}]
    elif change == "vault row and alias":
        term_2["text"] = "| Vault | Strongroom |\n"
        next(item for item in held["names"] if item["address"] == "WORD-2")["names"].append("Strongroom")
    elif change == "adr-3 reason":
        adr_3["resolve"]["reason"] = "a reason that names the plan"
    elif change == "outside citers":
        adr_1["outside_citers"] = 3
    else:
        raise AssertionError(change)


CHANGES = ("adr-2 title", "adr-2 text", "adr-2 successor", "vault row and alias", "adr-3 reason", "outside citers")
COORDINATES = ("commit", "configuration", "committed", "ledger_digest")


def outside_coordinates(run) -> dict[str, bytes]:
    """The file's members less the stamp's coordinates: out of the manifest's stamp, out of `README.md`, whose first
    table repeats the commit and its date, and so out of the manifest's digest of `README.md`."""
    members = run.members()
    manifest = json.loads(members["manifest.json"])
    readme = members["README.md"]
    for key in ("commit", "committed"):
        readme = readme.replace(manifest["stamp"][key].encode(), f"<{key}>".encode())
    manifest["stamp"] = {key: value for key, value in manifest["stamp"].items() if key not in COORDINATES}
    manifest["members"] = [member for member in manifest["members"] if member["name"] != "README.md"]
    return {**members, "manifest.json": json.dumps(manifest, sort_keys=True).encode(), "README.md": readme}


def test_non_interference_trees_that_change_withheld_things_alone_give_equal_files(exporter):
    seed = random.SystemRandom().randrange(2**32)
    chooser = random.Random(seed)
    base = graph("view")
    node(base, "ADR-1")["outside_citers"] = 2
    first = exporter.run(public("remove"), "public", answer=base)
    assert first.code == 0, first.err
    pairs = [[change] for change in CHANGES] + [chooser.sample(CHANGES, chooser.randrange(2, len(CHANGES) + 1))
                                                for _ in range(12)]
    for at, changes in enumerate(pairs):
        changed = copy.deepcopy(base)
        changed["coordinate"]["commit"] = f"{at:040x}"
        changed["configuration"] = f"{at:040x}"
        changed["committed"] = "2027-01-01T00:00:00Z"
        for change in changes:
            withheld_change(changed, change)
        second = exporter.run(public("remove"), "public", answer=changed, out=f"pair-{at}.kb.zip")
        assert second.code == 0, second.err
        assert outside_coordinates(second) == outside_coordinates(first), (f"seed {seed}", changes)


def test_copies_outside_the_text_are_cut_while_the_file_withholds_and_kept_when_it_does_not(exporter):
    planted = graph("view")
    node(planted, "ADR-1")["outside_citers"] = 2
    node(planted, "JOB-3")["resolve"]["error"]["suggestions"] = [{"address": "ADR-2", "title": "Secret plan"}]
    run = exporter.run(public("remove"), "public", answer=planted)
    nodes = {item["address"]: item for item in run.nodes()}
    assert "reason" not in nodes["ADR-3"]["resolve"], nodes["ADR-3"]
    assert nodes["ADR-1"]["outside_citers"] is None and "followed_from" not in nodes["ADR-1"]["resolve"], nodes
    for address in ("ADR-1", "ADR-1.1", "ADR-1.2"):
        assert (nodes[address]["resolve"]["lines"], nodes[address]["resolve"]["bytes"]) == (None, None), nodes[address]
    assert all(line["range"] is None for line in run.citations() if line["root"] == "ADR-1"), run.citations()
    assert (nodes["ADR-1"]["whole"], nodes["ADR-1.1"]["whole"], nodes["ADR-1.2"]["whole"]) == (False, False, True)
    run = exporter.run(ALL, "all", answer=planted)
    nodes = {item["address"]: item for item in run.nodes()}
    assert run.manifest()["stamp"]["view"]["withholds"] is False, run.manifest()["stamp"]
    assert nodes["ADR-1"]["outside_citers"] == 2 and "followed_from" in nodes["ADR-1"]["resolve"], nodes["ADR-1"]
    assert "suggestions" not in nodes["JOB-3"]["resolve"]["error"], nodes["JOB-3"]
    assert all(item["whole"] for item in run.nodes()), run.nodes()
    assert "outside_citers" in run.manifest()["requires"], run.manifest()


def test_each_registry_counts_its_roots_in_the_file(exporter):
    run = exporter.run(public("remove"), "public")
    roots = [item for item in run.nodes() if item["parent"] is None]
    for registry in run.manifest()["registries"]:
        assert sum(registry["counts"].values()) == len([item for item in roots
                                                        if item["registry"] == registry["registry"]]), registry


def test_a_title_whose_heading_holds_a_cut_is_the_served_heading_s(exporter):
    held = graph("view")
    text = node(held, "ADR-1")["text"].encode("utf-8")
    at = text.index(b"## 2. Inner") + len(b"## 2. Inner")
    inserted(held, "ADR-1", at, " [x](ADR-002-secret-plan.md)")
    start = at + 1
    held["citations"].append({**next(line for line in held["citations"] if line["kind"] == "link"),
                              "node": "ADR-1.2", "span": "[x](ADR-002-secret-plan.md)",
                              "within": [start, start + 27], "destination": [start + 4, start + 26],
                              "range": {"end": 35, "line": 10, "start": 12}})
    held["citations"].sort(key=lambda line: (line["root"], line["within"][0]))
    node(held, "ADR-1.2")["title"] = "Inner [x](ADR-002-secret-plan.md)"
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 0, run.err
    assert node({"nodes": run.nodes()}, "ADR-1.2")["title"] == "Inner x", run.nodes()
    assert b"ADR-002" not in b"".join(run.members().values()), run.members()


def heading_cut(held: dict, after: str) -> None:
    """A link to `ADR-2`'s file written in `ADR-1.2`'s heading, `after` written after it on the heading line, and its
    Citation listed in the graph, as the engine lists a link."""
    text = node(held, "ADR-1")["text"].encode("utf-8")
    at = text.index(b"## 2. Inner") + len(b"## 2. Inner")
    inserted(held, "ADR-1", at, " [x](ADR-002-secret-plan.md)" + after)
    start = at + 1
    held["citations"].append({**next(line for line in held["citations"] if line["kind"] == "link"),
                              "node": "ADR-1.2", "span": "[x](ADR-002-secret-plan.md)",
                              "within": [start, start + 27], "destination": [start + 4, start + 26],
                              "range": {"end": 35, "line": 10, "start": 12}})
    held["citations"].sort(key=lambda line: (line["root"], line["within"][0]))


def test_a_title_followed_by_an_anchor_on_its_heading_line_is_cut_as_its_own_words(exporter):
    """A Default form heading ends with its Anchor, `{#…}`, which is no part of its title: the title's own bytes are
    the ones served."""
    held = graph("view")
    heading_cut(held, " {#inner}")
    node(held, "ADR-1.2")["title"] = "Inner [x](ADR-002-secret-plan.md)"
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 0, run.err
    assert node({"nodes": run.nodes()}, "ADR-1.2")["title"] == "Inner x", run.nodes()
    assert b"## 2. Inner x {#inner}\n" in run.served("ADR-1"), run.served("ADR-1")
    assert b"ADR-002" not in b"".join(run.members().values()), run.members()


def test_a_title_a_cut_stands_in_whose_words_its_heading_line_does_not_hold_is_a_residue(exporter):
    """Such a title cannot be cut, so it would stand in the file as the graph gives it, the cut destination in it: the
    export refuses it as a residue, naming its place, and never writes it."""
    held = graph("view")
    heading_cut(held, "")
    node(held, "ADR-1.2")["title"] = "Inner, x of ADR-002-secret-plan.md"
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    line = node(held, "ADR-1.2")["line"]
    assert f"ADR-1  docs/adr/ADR-001-the-public-decision.md:{line}  Inner, x of ADR-002-secret-plan.md\n" in run.err, \
        run.err
    assert not run.file.exists()


@pytest.mark.parametrize("written", ["[notes](ADR-002-secret-plan.md#x)", '<a href="ADR-002-secret-plan.md">'])
def test_a_withheld_file_s_name_no_citation_covers_refuses_the_export_and_the_plan_lists_it(exporter, written):
    held = graph("view")
    root = node(held, "ADR-1")
    end = len(root["text"].encode("utf-8"))
    inserted(held, "ADR-1", end, f"See {written}.\nIt is no secret plan.\n")
    node(held, "ADR-1.2")["within"][1] = len(root["text"].encode("utf-8"))
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    assert "ADR-1  docs/adr/ADR-001-the-public-decision.md:13  ADR-002-secret-plan.md\n" in run.err, run.err
    assert not run.file.exists()
    plan = exporter.run(public("remove"), "public", "--plan", answer=held)
    assert "residue: 1 place where what the view withholds stands in shown text\n" in plan.out, plan.out


def test_a_file_that_holds_a_shown_entry_too_is_no_residue(exporter):
    held = graph("view")
    root = node(held, "ADR-1")
    inserted(held, "ADR-1", len(root["text"].encode("utf-8")), '<a href="tasks.md">the tasks</a>\n')
    node(held, "ADR-1.2")["within"][1] = len(root["text"].encode("utf-8"))
    run = exporter.run('schema = 1\n\n[views.v]\ninclude = ["adr", "JOB-1"]\nexclude = ["ADR-2"]\n'
                       'dangling = "remove"\n', "v", answer=held)
    assert run.code == 0 and b'<a href="tasks.md">' in run.served("ADR-1"), run.err


def test_the_words_of_a_withheld_title_written_in_a_sentence_export_and_stay(exporter):
    held = graph("view")
    root = node(held, "ADR-1")
    end = len(root["text"].encode("utf-8"))
    inserted(held, "ADR-1", end, "It is no secret plan.\n")
    node(held, "ADR-1.2")["within"][1] = len(root["text"].encode("utf-8"))
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 0 and b"It is no secret plan.\n" in run.served("ADR-1"), run.err


# AC-570: no key the exporter does not know

def test_a_key_the_exporter_does_not_know_is_written_nowhere(exporter):
    held = graph("view")
    held["secret_field"] = "PLANTED-123"
    node(held, "ADR-1")["secret_field"] = "PLANTED-123"
    node(held, "ADR-1")["resolve"]["secret_field"] = "PLANTED-123"
    held["citations"][0]["secret_field"] = "PLANTED-123"
    held["kinds"][0]["secret_field"] = "PLANTED-123"
    run = exporter.run(ALL, "all", answer=held)
    assert run.code == 0, run.err
    every = b"".join(run.members().values())
    assert b"secret_field" not in every and b"PLANTED-123" not in every


def declared(place: str, value: dict, where: str) -> list[str]:
    """Every key of `value` that `KEYS[place]` does not declare, and of each object it holds that KEYS places."""
    missing = [f"{where}.{key}" for key in value if key not in KEYS[place]]
    inner = {"stamp": {"view": "stamp.view", "identity": "stamp.identity"}, "node": {"resolve": "resolve"},
             "resolve": {"error": "resolve.error"}}.get(place, {})
    for key, sub in inner.items():
        if isinstance(value.get(key), dict):
            missing += declared(sub, value[key], f"{where}.{key}")
    if place == "stamp":
        for scope, item in value["scopes"].items():
            missing += declared("stamp.scope", item, f"{where}.scopes.{scope}")
    if place == "manifest":
        missing += declared("stamp", value["stamp"], "stamp")
        for item in value["registries"]:
            missing += declared("registry", item, "registries[]")
    return missing


@pytest.mark.parametrize(("policy", "view", "answer"), [
    (public("remove"), "public", "view"), (ALL, "all", "view"), (ALL, "all", "view-notes"),
    ('schema = 1\n\n[views.v]\ninclude = ["adr", "tasks", "lexicon"]\nopen = ["lib"]\n', "v", "scoped-dec1")])
def test_every_key_a_file_holds_is_declared_and_each_feature_it_uses_is_required(exporter, policy, view, answer):
    run = exporter.run(policy, view, answer=answer)
    assert run.code == 0, run.err
    manifest = run.manifest()
    missing = declared("manifest", manifest, "manifest")
    for line in run.nodes():
        missing += declared("node", line, f"node {line['address']}")
    for line in run.citations():
        missing += declared("citation", line, f"citation {line['span']}")
    assert not missing, missing
    used = {"withholds"} | {feature for place, lines in (("node", run.nodes()), ("citation", run.citations()))
                            for key, feature in KEYS[place].items() if feature
                            and any(line.get(key) is not None for line in lines)}
    assert manifest["requires"] == sorted(used) and set(used) <= set(FEATURES), (manifest["requires"], used)
