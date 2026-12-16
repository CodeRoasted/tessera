"""ADR-30's second amendment of 2026-12-13, the exporter's side (AC-567 to -5): an export reads a commit
`check` passes and stamps its date, names its repository by a fingerprint, changes no byte for
what its view withholds, refuses a residue of it, and writes no key it does not know. On the canned graphs the engine
answers for the fixture repositories (support/kbrepos.py)."""

from __future__ import annotations

import copy
import difflib
import html
import json
import os
import random
import re
import shutil

import pytest

from support.kb import graph, public
from support.kbrepos import WITHHELD_CHANGES, Sandbox, content, minted_graphs, withheld_base, withheld_tree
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
def test_ac567_a_worktree_or_staged_graph_is_refused_and_plan_reads_it(exporter, tree):
    held = graph("view")
    held["coordinate"] = {"tree": tree}
    held["committed"] = None
    run = exporter.run(public("remove"), "public", "--tree", tree, answer=held)
    assert run.code == 1 and "error[E-KB-TREE]" in run.err and tree in run.err, run.err
    assert not run.file.exists()
    plan = exporter.run(public("remove"), "public", "--tree", tree, "--plan", answer=held)
    assert plan.code == 0 and "leaving the view: 7 citations" in plan.out, (plan.out, plan.err)
    assert not [path for path in os.listdir(exporter.directory) if path.endswith(".zip")]


def test_ac567_the_stamp_and_the_record_hold_the_commit_s_own_date_and_no_member_a_clock_s(exporter):
    held = graph("view")
    held["committed"] = "2026-03-01T04:30:00Z"
    run = exporter.run(public("remove"), "public", "--json", answer=held)
    assert run.code == 0 and run.json()["committed"] == "2026-03-01T04:30:00Z", run.out
    assert run.manifest()["stamp"]["committed"] == "2026-03-01T04:30:00Z"
    every = b"".join(run.members().values()).decode("utf-8")
    assert "2026-12-13" not in every and not re.search(r"\d\d:\d\d(:\d\d)?(\.\d+)?[+-]\d\d", every), every


def test_ac568_a_repository_with_no_fingerprint_is_refused(exporter):
    held = graph("view")
    held["identity"] = None
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 1 and "error[E-KB-IDENTITY]" in run.err and "next: tessr system identity\n" in run.err, run.err
    assert not run.file.exists()


# AC-568, as the Founder narrowed it on 2026-12-13 (no serving in stage 2): a fingerprint, no URL

def test_ac568_the_fingerprint_names_the_file_and_no_repository_unless_the_view_declares_one(exporter):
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
def test_ac568_a_repository_that_is_no_https_url_with_a_host_and_a_path_alone_is_refused(exporter, url):
    value = url if url == "42" else f'"{url}"'
    run = exporter.run(public("remove", repository=value), "public")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and "view public: repository" in run.err, run.err
    assert not run.file.exists()


@pytest.mark.parametrize("key", ["url", "audience"])
def test_a_serving_key_is_no_view_key(exporter, key):
    run = exporter.run(public("remove") + f'{key} = "https://example.org/acme/app"\n', "public")
    assert run.code == 1 and "error[E-KB-POLICY]" in run.err and f"no view key is named {key}" in run.err, run.err


# AC-569: what a view withholds changes no byte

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


def differing(first, second) -> str:
    """Each member the two files hold apart, as a diff of its lines less the stamp's coordinates."""
    one, other = outside_coordinates(first), outside_coordinates(second)
    return "\n".join(line for name in sorted({*one, *other}) if one.get(name) != other.get(name)
                     for line in difflib.unified_diff(one.get(name, b"").decode().replace(", ", ",\n").splitlines(),
                                                      other.get(name, b"").decode().replace(", ", ",\n").splitlines(),
                                                      name, name, lineterm="", n=1))


@pytest.fixture(scope="module")
def withheld_pairs(tmp_path_factory: pytest.TempPathFactory):
    """AC-569's trees, each committed in a copy of the first tree's clone and its graph read by the engine: the first
    tree, then one tree for each withheld change alone and trees of changes drawn together, by a seed printed; and the
    first tree's graph before and after a mint in `tasks`, at one commit."""
    root = tmp_path_factory.mktemp("withheld")
    base = Sandbox(root / "base")
    seed = random.SystemRandom().randrange(2**32)
    chooser = random.Random(seed)
    print(f"AC-569 non-interference seed: {seed}")
    try:
        withheld_base(base)
        base.stop()
        drawn = [tuple(chooser.sample(WITHHELD_CHANGES, chooser.randrange(2, len(WITHHELD_CHANGES) + 1)))
                 for _ in range(3)]
        trees = [(), *((change,) for change in WITHHELD_CHANGES), *drawn]
        graphs = {changes: json.loads(withheld_tree(base, root / f"tree-{at}", changes))
                  for at, changes in enumerate(trees)}
        before, after = minted_graphs(base, root / "minted")
        yield seed, graphs, (json.loads(before), json.loads(after))
    finally:
        base.stop()
        shutil.rmtree(root, ignore_errors=True)


@pytest.mark.parametrize("dangling", ["redact", "remove"])
def test_ac569_non_interference_committed_trees_that_change_withheld_things_alone_give_equal_files(exporter,
                                                                                                     withheld_pairs,
                                                                                                     dangling):
    seed, graphs, _ = withheld_pairs
    first = exporter.run(public(dangling), "public", answer=graphs[()], out="first.kb.zip")
    assert first.code == 0, first.err
    for at, (changes, answer) in enumerate(graphs.items()):
        second = exporter.run(public(dangling), "public", answer=answer, out=f"pair-{at}.kb.zip")
        assert second.code == 0, (f"seed {seed}", changes, second.err)
        assert outside_coordinates(second) == outside_coordinates(first), (f"seed {seed}", changes,
                                                                           differing(first, second))


def test_ac569_each_withheld_change_reaches_the_graph_the_engine_reads(withheld_pairs):
    """No pair is vacuous: every change of AC-569 changes what its tree's graph holds."""
    seed, graphs, _ = withheld_pairs
    for changes, answer in graphs.items():
        if changes:
            assert content(json.dumps(answer)) != content(json.dumps(graphs[()])), (f"seed {seed}", changes)


def test_ac569_copies_outside_the_text_are_cut_while_the_file_withholds_and_kept_when_it_does_not(exporter,
                                                                                                    withheld_pairs):
    planted = copy.deepcopy(withheld_pairs[1][()])
    assert [(item["path"], item["line"]) for item in node(planted, "ADR-1")["outside_citers"]] == \
        [("NOTES.md", 3), ("NOTES.md", 4)], node(planted, "ADR-1")["outside_citers"]
    node(planted, "JOB-3")["resolve"]["error"]["suggestions"] = [{"address": "ADR-2", "title": "Secret plan"}]
    run = exporter.run(public("remove"), "public", answer=planted)
    nodes = {item["address"]: item for item in run.nodes()}
    assert "reason" not in nodes["ADR-3"]["resolve"], nodes["ADR-3"]
    assert nodes["ADR-1"]["outside_citers"] is None and "followed_from" not in nodes["ADR-1"]["resolve"], nodes
    for address in ("ADR-1", "ADR-1.1", "ADR-1.2"):
        assert (nodes[address]["resolve"]["lines"], nodes[address]["resolve"]["bytes"]) == (None, None), nodes[address]
    assert all(line["range"] is None for line in run.citations() if line["root"] == "ADR-1"), run.citations()
    assert None not in (nodes["WORD-1"]["resolve"]["lines"], nodes["WORD-1"]["resolve"]["bytes"]), nodes["WORD-1"]
    assert (nodes["ADR-1"]["whole"], nodes["ADR-1.1"]["whole"], nodes["ADR-1.2"]["whole"]) == (False, False, True)
    registries = run.manifest()["registries"]
    assert registries and [item["ledger"] for item in registries] == [None] * len(registries), registries
    run = exporter.run(ALL, "all", answer=planted)
    heads = {kind["registry"]: kind["ledger"] for kind in planted["kinds"]}
    assert all(heads.values()) and {item["registry"]: item["ledger"] for item in run.manifest()["registries"]} == \
        {item["registry"]: heads[item["registry"]] for item in run.manifest()["registries"]}, run.manifest()["registries"]
    nodes = {item["address"]: item for item in run.nodes()}
    assert run.manifest()["stamp"]["view"]["withholds"] is False, run.manifest()["stamp"]
    assert nodes["ADR-1"]["outside_citers"] == node(planted, "ADR-1")["outside_citers"] and \
        len(nodes["ADR-1"]["outside_citers"]) == 2 and "followed_from" in nodes["ADR-1"]["resolve"], nodes["ADR-1"]
    assert "suggestions" not in nodes["JOB-3"]["resolve"]["error"], nodes["JOB-3"]
    assert nodes["ADR-3"]["resolve"]["reason"] == "superseded by the plan", nodes["ADR-3"]
    assert all(item["whole"] for item in run.nodes()), run.nodes()
    assert "outside_citers" in run.manifest()["requires"], run.manifest()


def test_ac569_names_a_withheld_global_entry_s_citation_meets_dangling_and_the_word_stays(exporter, withheld_pairs):
    first = withheld_pairs[1][()]
    run = exporter.run(public("redact"), "public", answer=first)
    assert run.code == 0, run.err
    served = run.served("ADR-1")
    assert b"the Ledger keeps the [withheld]." in served and b"Its vault is a word." in served, served
    held = {name: [word for word in (b"Vault", b"WORD-2", b"| Vault |") if word in data]
            for name, data in run.members().items()}
    assert not any(held.values()), held
    run = exporter.run(public("remove"), "public", answer=first)
    assert run.code == 0 and b"the Ledger keeps the Vault." in run.served("ADR-1"), run.err
    assert not [line for line in run.citations() if line["to"] == "WORD-2"], run.citations()
    run = exporter.run(public("block"), "public", answer=first)
    assert run.code == 1 and "error[E-KB-DANGLING]" in run.err, run.err
    assert "lexicon (registry): 1 citation from 1 shown entry\n  WORD-2  1\n" in run.err, run.err
    assert "  ADR-1.1  docs/adr/ADR-001-the-public-decision.md:5  name Vault\n" in run.err, run.err
    run = exporter.run(public("allow"), "public", answer=first)
    assert run.code == 0 and [line["kind"] for line in run.citations() if line["to"] == "WORD-2"] == ["name"], \
        run.citations()
    assert [item["address"] for item in run.nodes() if item["address"] == "WORD-2"] == ["WORD-2"], run.nodes()


def test_ac569_whole_is_false_on_a_root_or_section_that_holds_a_cut_and_true_elsewhere(exporter, withheld_pairs):
    first = withheld_pairs[1][()]
    expected = {"remove": {"ADR-1": False, "ADR-1.2": True, "WORD-1": True},
                "redact": {"ADR-1": False, "ADR-1.2": False, "WORD-1": True}}
    for dangling, holds in expected.items():
        run = exporter.run(public(dangling), "public", answer=first, out=f"{dangling}.kb.zip")
        assert run.code == 0, run.err
        nodes = {item["address"]: item["whole"] for item in run.nodes()}
        assert {address: nodes[address] for address in holds} == holds, (dangling, nodes)
    run = exporter.run(ALL, "all", answer=first, out="all.kb.zip")
    assert run.code == 0 and all(item["whole"] for item in run.nodes()), run.nodes()


def test_ac569_a_mint_in_a_withheld_registry_changes_no_byte_of_the_file_at_the_same_commit(exporter, withheld_pairs):
    before, after = withheld_pairs[2]
    assert before["coordinate"]["commit"] == after["coordinate"]["commit"], (before["coordinate"], after["coordinate"])
    heads = {kind["registry"]: kind["ledger"] for kind in before["kinds"]}
    moved = {kind["registry"] for kind in after["kinds"] if kind["ledger"] != heads[kind["registry"]]}
    assert moved == {"tasks"} and before["ledger_digest"] != after["ledger_digest"], moved
    adr = 'schema = 1\n\n[views.v]\ninclude = ["adr"]\ndangling = "remove"\n'
    first = exporter.run(adr, "v", answer=before, out="before.kb.zip")
    second = exporter.run(adr, "v", answer=after, out="after.kb.zip")
    assert first.code == second.code == 0, (first.err, second.err)
    assert second.members() == first.members(), differing(first, second)


def test_ac569_each_registry_counts_its_roots_in_the_file(exporter):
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


@pytest.mark.parametrize("dangling", ["remove", "allow", "redact"])
@pytest.mark.parametrize("written", ["[notes](ADR-002-secret-plan.md#x)", '<a href="ADR-002-secret-plan.md">'])
def test_ac569_a_withheld_file_s_name_no_citation_covers_refuses_the_export_and_the_plan_lists_it(exporter, written,
                                                                                                  dangling):
    held = graph("view")
    root = node(held, "ADR-1")
    end = len(root["text"].encode("utf-8"))
    inserted(held, "ADR-1", end, f"See {written}.\nIt is no secret plan.\n")
    node(held, "ADR-1.2")["within"][1] = len(root["text"].encode("utf-8"))
    run = exporter.run(public(dangling), "public", answer=held)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    destination = written.split("(")[-1].rstrip(")") if written.startswith("[") else "ADR-002-secret-plan.md"
    assert f"ADR-1  docs/adr/ADR-001-the-public-decision.md:13  {destination}\n" in run.err, run.err
    # under redact, the number in the file name is also a token of the withheld Entry, a second place
    assert not run.file.exists()
    for policy in (dangling, "block"):
        plan = exporter.run(public(policy), "public", "--plan", answer=held)
        places = "2 places" if policy == "redact" else "1 place"
        assert f"residue: {places} where what the view withholds stands in shown text\n" in plan.out and \
            f"ADR-1  docs/adr/ADR-001-the-public-decision.md:13  {destination}\n" in plan.out, (policy, plan.out)


def test_a_file_that_holds_a_shown_entry_too_is_no_residue(exporter):
    held = graph("view")
    root = node(held, "ADR-1")
    inserted(held, "ADR-1", len(root["text"].encode("utf-8")), '<a href="../tasks.md">the tasks</a>\n')
    node(held, "ADR-1.2")["within"][1] = len(root["text"].encode("utf-8"))
    run = exporter.run('schema = 1\n\n[views.v]\ninclude = ["adr", "JOB-1"]\nexclude = ["ADR-2"]\n'
                       'dangling = "remove"\n', "v", answer=held)
    assert run.code == 0 and b'<a href="../tasks.md">' in run.served("ADR-1"), run.err


FOLDERS = {"docs/adr/ADR-001-the-public-decision.md": "docs/adr/ADR-1-public/README.md",
           "docs/adr/ADR-002-secret-plan.md": "docs/adr/ADR-2-secret/README.md"}


def per_entry(held: dict) -> dict:
    """AC-569's folder fixture: `held` with each `adr` Entry the `README.md` of a folder of its own, as a Registry
    storing an Entry per folder holds it, so every Entry's file has the one file name."""
    for item in held["nodes"]:
        item["path"] = FOLDERS.get(item.get("path"), item.get("path"))
    return held


def appended(held: dict, data: str) -> dict:
    """`held` with `data` written at the end of `ADR-1`, in its last section."""
    root = node(held, "ADR-1")
    inserted(held, "ADR-1", len(root["text"].encode("utf-8")), data)
    node(held, "ADR-1.2")["within"][1] = len(root["text"].encode("utf-8"))
    return held


@pytest.mark.parametrize("dangling", ["remove", "allow", "redact"])
def test_ac569_a_file_name_every_entry_shares_in_prose_and_a_link_to_a_shown_one_are_no_residue(exporter, dangling):
    """One Entry withheld of a Registry storing an Entry per folder: `README.md` written in prose and in code, a link to
    the shown Entry's own `README.md` and to the repository's name no withheld file, so the file is written and serves
    them as written."""
    written = ("The `README.md` of the repository says how to build it, and so does README.md; see "
               "[the README](../../../README.md), [this record](README.md) and <a href=\"./\">its folder</a>.\n")
    held = appended(per_entry(graph("view")), written)
    run = exporter.run(public(dangling), "public", answer=held)
    assert run.code == 0, run.err
    assert written.encode("utf-8") in run.served("ADR-1"), run.served("ADR-1")
    plan = exporter.run(public(dangling), "public", "--plan", answer=held)
    assert plan.code == 0 and "residue" not in plan.out, plan.out


@pytest.mark.parametrize("dangling", ["remove", "allow", "redact"])
@pytest.mark.parametrize("written", [
    "[x](../ADR-2-secret/)", "[x](../ADR-2-secret)", "[x](../ADR-2-secret/README.md#y)",
    "[x](https://example.org/o/r/blob/main/docs/adr/ADR-2-secret/README.md)",
    "[x](https://example.org/o/r/tree/main/docs/adr/ADR-2-secret/)",
    '<a href="../ADR-2-secret/">', "<img src='/docs/adr/ADR-2-secret/README.md'>", '<a href="../ADR-2-secret&#47;">',
    "<a\nhref=../ADR-2-secret>",
    "[x][ref]\n\n[ref]: ../ADR-2-secret/README.md\n"])
def test_ac569_a_link_to_a_withheld_entry_s_folder_or_its_readme_refuses_the_export(exporter, written, dangling):
    """A link no Citation covers that resolves to the withheld Entry's `README.md`, or to its folder, which a host
    shows as that file, refuses `E-KB-RESIDUE`, naming the shown Entry, its file and line, and the destination."""
    held = appended(per_entry(graph("view")), f"See {written}.\n")
    run = exporter.run(public(dangling), "public", answer=held)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    destination = re.search(r"\]\(([^)]*)\)|=[\"']([^\"']*)[\"']|\]: (\S+)|=([^\s>]+)", written)
    shown = next(group for group in destination.groups() if group is not None)
    line = 13 + written[:written.index(shown)].count("\n")
    shown = html.unescape(shown)
    assert f"ADR-1  docs/adr/ADR-1-public/README.md:{line}  {shown}\n" in run.err, run.err
    assert not run.file.exists()


@pytest.mark.parametrize("written", ["[x](../OLD-ADR-2-secret/)", "[x](../ADR-2-secret/notes.md)",
                                     "[x](../ADR-2-secret/README.md.bak)",
                                     "[x](https://example.org/o/r/blob/main/OLD-ADR-2-secret/README.md)",
                                     "[x](https://example.org/o/r/blob/main/mydocs/adr/ADR-2-secret/README.md)",
                                     "`[x](../ADR-2-secret/)`", "[x](a.md?src=../ADR-2-secret/)",
                                     '<img data-src="../ADR-2-secret/">', '<a xhref="../ADR-2-secret/">'])
def test_ac569_a_destination_that_resolves_elsewhere_or_is_no_destination_is_no_residue(exporter, written):
    """Only a destination that resolves to the withheld file or its folder is a residue: a longer folder name, another
    file of the folder, a URL whose path ends with the withheld path but not after a `/`, a link in a code span, which
    is no link, a query naming the path, and an attribute that is no `href` or `src` export."""
    held = appended(per_entry(graph("view")), f"See {written}.\n")
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 0, run.err


def test_ac569_the_words_of_a_withheld_title_written_in_a_sentence_export_and_stay(exporter):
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


def test_a_cut_title_its_heading_s_anchor_repeats_is_refused_as_a_residue_never_served_from_the_anchor(exporter):
    """`served_title` locates a cut title in its heading line by the title's last occurrence there. The only text after
    a title on its heading line is its Anchor, `{#…}`, so the title stands twice only when the Anchor repeats it, and
    a cut title holds the cut token: then the Anchor holds the token too, which no Citation cuts, and the residue gate
    refuses the export, naming the Anchor's place. The title is never served from the Anchor's bytes."""
    held = graph("view")
    root = node(held, "ADR-1")
    text = root["text"].encode("utf-8")
    at = text.index(b"## 2. Inner") + len(b"## 2. ")
    root["text"] = (text[:at] + b"ADR-2" + text[at + len(b"Inner"):]).decode("utf-8")
    inserted(held, "ADR-1", at + len(b"ADR-2"), " {#ADR-2}")
    node(held, "ADR-1.2")["title"] = "ADR-2"
    held["citations"].append({**next(line for line in held["citations"] if line["kind"] == "address"),
                              "node": "ADR-1.2", "within": [at, at + 5],
                              "range": {"end": 11, "line": 10, "start": 6}})
    held["citations"].sort(key=lambda line: (line["root"], line["within"][0]))
    run = exporter.run(public("redact"), "public", answer=held)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    assert "ADR-1  docs/adr/ADR-001-the-public-decision.md:10  ADR-2\n" in run.err, run.err
    assert not run.file.exists()
    kept = exporter.run(public("remove"), "public", answer=held)
    assert kept.code == 0 and node({"nodes": kept.nodes()}, "ADR-1.2")["title"] == "ADR-2", kept.err
