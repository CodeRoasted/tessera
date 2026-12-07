"""AC-323: `tessr system graph --tree <commit> --json` answers a tree's Knowledge graph in one read (ADR-30.2.1):
every node with its text and sections, every Citation and link with its place and its scope, every name and move,
each field equal to the answer of the command that gives it, under one stamp, never fetching. The scoped fixture's
foreign Citations carry the verdicts `check` gives them, and the answer the coordinate of each scope they cite.

This repository reads its tests' text whole, so every foreign token is spelled with `SEP` for its `::`
(`foreign`)."""

from __future__ import annotations

import itertools
import json
import statistics
import time
import tomllib
from pathlib import Path
from typing import Any

import pytest

from support.scopes import configured, initialised
from support.world import run_bounded, write_lf
from tessr.doors.client import Client
from tessr.foundation.wire import DOOR_HEADER, CLIENT_HEADER, MCP_DOOR

CONFIG = ".tessera/registries.toml"
DECLARED = """
[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.tasks]
prefix = "TASK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[mcp]
clients = ["claude-code"]
"""
"""What the view fixture declares beside `init`'s draft of the decisions preset: `adr`'s file names and numbered
heading labels, the File registry `tasks`, the Global registry `lexicon` and the `[mcp]` table."""
ADR_1 = "docs/adr/ADR-001-public-decision.md"
ADR_1_MOVED = "docs/adr/ADR-001-the-public-decision.md"
ADR_2 = "docs/adr/ADR-002-secret-plan.md"
ADR_3 = "docs/adr/ADR-003-old-decision.md"
TASK_1, TASK_2, TASK_3 = (f"TASK-{number}" for number in (1, 2, 3))
"""The fixture's tasks, written apart so that this repository's own check reads no Citation of its own tasks."""
ADR_1_TEXT = f"""\
# ADR-1 — Public decision

## 1. Context

This decision answers ADR-2 in a sentence, and the Ledger keeps the Vault.
Read [the plan](ADR-002-secret-plan.md), then [plan][plan]; {TASK_2} carries it.

[plan]: ADR-002-secret-plan.md

## 2. Inner

The inner part cites ADR-2 again.
"""
ADR_2_TEXT = "# ADR-2 — Secret plan\n\n## 1. Context\n\nIt builds on ADR-1.\n"
LEXICON = "# Names\n\n| Name | Aliases |\n|---|---|\n"
STAMP = ("tree", "configuration", "ledger_digest", "fetched")
"""The fields of `tessr resolve --json` that stamp its answer rather than state it (ADR-30.2.1)."""
ENVELOPE = ("coordinate", "engine_version", "exit")
"""The fields every engine answer carries (UGD-21): the protocol's, never one read's."""


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    return result


def view_fixture(world, name: str = "view") -> tuple[Path, Path]:
    """AC-323's view fixture: the clone and its bare `origin`, the clone's working tree clean at the default branch's
    commit, its ledgers fetched."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    write_lf(seed / "README.md", "# Project\n")
    world.commit_all(seed, "start")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = world.clone(remote, name)
    ok(world.tessr(clone, "init", "--defaults", "--preset", "decisions"), "init's draft")
    config = clone / CONFIG
    drafted = config.read_text("utf-8").replace('[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n', "")
    write_lf(config, drafted.rstrip("\n") + "\n" + DECLARED)
    (clone / "docs").mkdir(exist_ok=True)
    write_lf(clone / "docs/lexicon.md", LEXICON)
    write_lf(clone / "docs/tasks.md", "# Tasks\n")
    world.git(clone, "add", "-A")
    world.git(clone, "commit", "-q", "-m", "Declare Tessera registries")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "init"), "init")
    for registry, title in (("adr", "Public decision"), ("adr", "Secret plan"), ("adr", "Old decision"),
                            ("tasks", "First task"), ("tasks", "Second task")):
        ok(world.tessr(clone, "mint", registry, title), f"mint {registry} {title!r}")
    ok(world.tessr(clone, "mint", "lexicon", "Ledger", "--alias", "Ledgers book"), "mint Ledger")
    ok(world.tessr(clone, "mint", "lexicon", "Vault"), "mint Vault")
    write_lf(clone / ADR_1, ADR_1_TEXT)
    write_lf(clone / ADR_2, ADR_2_TEXT)
    tasks = (clone / "docs/tasks.md").read_text("utf-8")
    write_lf(clone / "docs/tasks.md", tasks.replace(f"## {TASK_1} — First task\n", f"## {TASK_1} — First task\n\nIt carries "
                                                                                 "out ADR-1.\n"))
    world.commit_all(clone, "entries")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "retire", "--now", "ADR-3", "--by", "ADR-2", "--reason", "superseded by the plan"), "retire ADR-3")
    world.git(clone, "rm", "-q", ADR_3)
    world.git(clone, "commit", "-q", "-m", "ADR-3 retired")
    world.git(clone, "mv", ADR_1, ADR_1_MOVED)
    world.git(clone, "commit", "-q", "-m", "ADR-1 renamed")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "checkout", "-q", "-b", "side")
    ok(world.tessr(clone, "mint", "tasks", "Third task"), f"mint {TASK_3} on a branch")
    world.commit_all(clone, TASK_3)
    world.git(clone, "checkout", "-q", "main")
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    assert world.git(clone, "status", "--porcelain") == "", "the view fixture's working tree is not clean"
    assert world.git(clone, "rev-parse", "HEAD") == world.git(clone, "rev-parse", "origin/main")
    return clone, remote


def graph(world, clone: Path, commit: str) -> tuple[dict[str, Any], str]:
    result = ok(world.tessr(clone, "system", "graph", "--tree", commit, "--json"), "system graph")
    return json.loads(result.out), result.out


def answered(world, clone: Path, *argv: str) -> dict[str, Any]:
    """A read's `--json` answer, a refusal's included."""
    result = world.tessr(clone, *argv, "--json")
    assert result.out, f"{' '.join(argv)}: nothing on standard output\n{result.err}"
    return json.loads(result.out)


def resolved(answer: dict[str, Any]) -> dict[str, Any]:
    """`tessr resolve --json`'s answer as a graph node carries it: its error object, or its fields less the stamp."""
    if "error" in answer:
        return {"error": answer["error"]}
    return {key: value for key, value in answer.items() if key not in STAMP + ENVELOPE}


def served(text: str, within: list[int]) -> str:
    return text.encode("utf-8")[within[0]:within[1]].decode("utf-8")


@pytest.fixture
def fixture(world):
    clone, remote = view_fixture(world)
    return clone, remote, world.git(clone, "rev-parse", "HEAD")


def test_ac323_the_graph_holds_every_node_with_its_stamp_and_resolve(world, fixture):
    clone, _, commit = fixture
    answer, _ = graph(world, clone, commit)
    brief = answered(world, clone, "brief", "ADR-1", "--tree", commit)
    assert answer["format"] == 3 and answer["fetched"] is None, answer
    assert answer["coordinate"] == {"tree": "commit", "commit": commit} == brief["coordinate"], answer["coordinate"]
    for field in ("configuration", "ledger_digest", "engine_version"):
        assert answer[field] == brief[field], (field, answer[field], brief[field])
    assert answer["project"] and answer["slugs"], answer
    declared = tomllib.loads(world.git(clone, "show", f"{commit}:{CONFIG}"))["project"]["scope"]
    assert declared and answer["scope"] == declared and answer["scopes"] == {}, (declared, answer["scope"],
                                                                                   answer["scopes"])
    assert answer["citations"] and all((citation["scope"], citation["verdict"]) == (declared, None)
                                       for citation in answer["citations"]), answer["citations"]
    nodes = {node["address"]: node for node in answer["nodes"]}
    assert len(nodes) == len(answer["nodes"]), "a node is listed twice"
    kinds = {row["registry"] for row in answer["kinds"]}
    assert kinds == {"adr", "design-notes", "tasks", "lexicon"}, kinds
    roots = [node for node in answer["nodes"] if node["parent"] is None]
    for key in sorted(kinds, key=lambda key: key.encode("utf-8")):
        listed = answered(world, clone, "status", key, "--tree", commit)
        mine = [node for node in roots if node["registry"] == key]
        assert [(node["address"], node["title"], node["state"], node["path"], node["line"]) for node in mine] == \
            [(entry["address"], entry["title"], entry["state"], entry["path"], entry["line"])
             for entry in listed["entries"]], key
    assert [node["registry"] for node in roots] == sorted((node["registry"] for node in roots),
                                                          key=lambda key: key.encode("utf-8")), "roots out of order"
    for node in answer["nodes"]:
        assert node["resolve"] == resolved(answered(world, clone, "resolve", node["address"], "--tree", commit)), \
            node["address"]
    assert nodes["ADR-1"]["resolve"]["followed_from"] == ADR_1, nodes["ADR-1"]["resolve"]
    assert nodes["ADR-1"]["path"] == ADR_1_MOVED, nodes["ADR-1"]
    assert nodes["ADR-3"]["resolve"]["reason"] == "superseded by the plan", nodes["ADR-3"]["resolve"]
    assert [hop["address"] for hop in nodes["ADR-3"]["resolve"]["superseded_by"]] == ["ADR-2"], nodes["ADR-3"]
    assert nodes[TASK_3]["resolve"]["error"]["code"] == "E-RESOLVE-PENDING", nodes[TASK_3]
    assert not {"text", "equal_titles"} & set(nodes[TASK_3]), nodes[TASK_3]
    assert not [node["address"] for node in answer["nodes"] if "case_variants" in node], "a node holds case_variants"


def test_ac323_every_root_holds_its_brief_and_every_section_its_bytes(world, fixture):
    clone, _, commit = fixture
    answer, _ = graph(world, clone, commit)
    nodes = {node["address"]: node for node in answer["nodes"]}
    for node in answer["nodes"]:
        brief = answered(world, clone, "brief", node["address"], "--tree", commit)
        if "error" in brief:
            assert not {"text", "equal_titles"} & set(node), node
            continue
        assert node["equal_titles"] == brief["coverage"]["equal_titles"], node["address"]
        if node["parent"] is None:
            for field in ("text", "text_from", "removed_by", "table_header", "superseded_by"):
                assert node.get(field, "absent") == brief["node"].get(field, "absent"), (node["address"], field)
            continue
        assert node["kind"] == "section" and "text" not in node, node
        root = nodes[node["address"].split(".", 1)[0]]
        place = answered(world, clone, "resolve", node["address"], "--tree", commit)
        root_place = answered(world, clone, "resolve", root["address"], "--tree", commit)
        data = run_bounded(["git", "show", f"{commit}:{place['path']}"], cwd=clone, env=world.env,
                           capture_output=True, check=True).stdout
        start = place["bytes"][0] - root_place["bytes"][0]
        assert root["text"].encode("utf-8")[node["within"][0]:node["within"][1]] == \
            data[place["bytes"][0]:place["bytes"][1]], node["address"]
        assert node["within"][0] == start, node
    assert nodes["ADR-1.2"]["title"] == "Inner" and nodes["ADR-1.2"]["parent"] == "ADR-1", nodes["ADR-1.2"]


def test_ac323_citations_equal_the_briefs_cites_and_the_citers(world, fixture):
    clone, _, commit = fixture
    answer, _ = graph(world, clone, commit)
    nodes = {node["address"]: node for node in answer["nodes"]}
    for root in (node for node in answer["nodes"] if node["parent"] is None):
        brief = answered(world, clone, "brief", root["address"], "--tree", commit)
        if "error" in brief:
            continue
        mine = [citation for citation in answer["citations"] if citation["root"] == root["address"]]
        assert [citation["within"] for citation in mine] == sorted(citation["within"] for citation in mine)
        cited: list[str] = []
        sections = [node for node in answer["nodes"] if node["address"].startswith(root["address"] + ".")]
        for citation in mine:
            assert served(root["text"], citation["within"]) == citation["span"], citation
            holding = [node for node in sections
                       if node["within"][0] <= citation["within"][0] and citation["within"][1] <= node["within"][1]]
            deepest = min(holding, key=lambda node: node["within"][1] - node["within"][0], default=root)
            assert citation["node"] == deepest["address"], citation
            if citation["kind"] != "link" and citation["to"] not in cited:
                cited.append(citation["to"])
        assert cited == [item["address"] for item in brief["cites"]], root["address"]
    client = Client(clone)
    for address in nodes:
        _, citers = client.request("POST", "/v1/citers", {"address": address, "units": "utf-32"})
        expected = sorted((item["path"], json.dumps(item["range"], sort_keys=True))
                          for item in citers["citers"] if item["path"] in {node["path"] for node in nodes.values()})
        found = sorted((nodes[citation["root"]]["path"], json.dumps(citation["range"], sort_keys=True))
                       for citation in answer["citations"] if citation["to"]
                       and (citation["kind"] != "link" or citation["to"].split(".")[0] != citation["root"])
                       and (citation["to"] == address or citation["to"].startswith(address + ".")))
        assert found == expected, address
    links = [citation for citation in answer["citations"] if citation["kind"] == "link"]
    assert [(link["root"], link["span"], link["to"]) for link in links] == [
        ("ADR-1", "[the plan](ADR-002-secret-plan.md)", "ADR-2"),
        ("ADR-1", "[plan]: ADR-002-secret-plan.md", "ADR-2")], links
    text = nodes["ADR-1"]["text"]
    assert [served(text, link["destination"]) for link in links] == ["ADR-002-secret-plan.md"] * 2, links
    names = {entry["address"]: entry for entry in answer["names"]}
    by_name = {tuple(entry["names"]): entry["address"] for entry in names.values()}
    assert set(by_name) == {("Ledger", "Ledgers book"), ("Vault",)}, names


def test_ac323_offsets_count_the_served_text_past_an_invalid_byte(world, fixture):
    clone, _, _ = fixture
    data = (clone / ADR_1_MOVED).read_bytes()
    (clone / ADR_1_MOVED).write_bytes(data.replace(f"{TASK_2} carries".encode(), b"\xff" + f"{TASK_2} carries".encode()))
    world.git(clone, "commit", "-q", "--no-verify", "-am", "an invalid byte")
    commit = world.git(clone, "rev-parse", "HEAD")
    answer, _ = graph(world, clone, commit)
    root = next(node for node in answer["nodes"] if node["address"] == "ADR-1")
    brief = answered(world, clone, "brief", "ADR-1", "--tree", commit)
    assert root["text"] == brief["node"]["text"] and "\ufffd" + TASK_2 in root["text"], root["text"]
    mine = [citation for citation in answer["citations"] if citation["root"] == "ADR-1"]
    assert any(citation["span"] == TASK_2 for citation in mine), mine
    for citation in mine:
        assert served(root["text"], citation["within"]) == citation["span"], citation
        if "destination" in citation:
            assert served(root["text"], citation["destination"]) == "ADR-002-secret-plan.md", citation


def test_ac323_a_citation_check_refuses_carries_its_code(world, fixture):
    clone, _, _ = fixture
    text = (clone / ADR_2).read_text("utf-8")
    write_lf(clone / ADR_2, text + "\nIt also cites ADR-9 and [a lost file](lost-plan.md).\n")
    world.git(clone, "commit", "-q", "--no-verify", "-am", "a dangling citation and a dead link")
    commit = world.git(clone, "rev-parse", "HEAD")
    answer, _ = graph(world, clone, commit)
    refused = {error["location"]: error["code"] for error in answered(world, clone, "check", "--tree", commit)["errors"]}
    mine = {(citation["span"], citation["to"], citation["code"]) for citation in answer["citations"]
            if citation["root"] == "ADR-2"}
    assert mine == {("ADR-1", "ADR-1", None), ("ADR-9", None, refused[f"{ADR_2}:7:15"]),
                    ("[a lost file](lost-plan.md)", None, refused[f"{ADR_2}:7:25"])}, (mine, refused)
    assert refused[f"{ADR_2}:7:25"].startswith("E-LINK-") and not refused[f"{ADR_2}:7:15"].startswith("E-LINK-")


def test_ac323_the_same_tree_gives_the_same_bytes_and_the_read_writes_nothing(world, fixture):
    clone, remote, commit = fixture
    runtime = clone / ".git/tessera"
    before = (world.git(clone, "status", "--porcelain"), world.git(clone, "for-each-ref"), _runtime(runtime))
    _, first = graph(world, clone, commit)
    _, second = graph(world, clone, commit)
    assert first == second, "two reads of one tree differ"
    minter = world.clone(remote, "minter")
    ok(world.tessr(minter, "mint", "tasks", "Elsewhere"), "mint on origin")
    _, third = graph(world, clone, commit)
    assert third == first, "a mint on origin changed the graph of a clone that did not fetch"
    assert (world.git(clone, "status", "--porcelain"), world.git(clone, "for-each-ref"), _runtime(runtime)) == before


def _runtime(runtime: Path) -> dict[str, bytes]:
    """Every file under the clone's `$GIT_DIR/tessera/` but the engine's own: `engine.json`, its lock, its log and
    the Derived index."""
    own = ("engine.json", "engine.lock", "engine.log", "engine.log.lock", "index")
    return {path.relative_to(runtime).as_posix(): path.read_bytes() for path in sorted(runtime.rglob("*"))
            if path.is_file() and path.relative_to(runtime).parts[0] not in own}


def test_ac323_the_text_is_a_count_line_then_checks_stamp(world, fixture):
    clone, _, commit = fixture
    answer, _ = graph(world, clone, commit)
    printed = ok(world.tessr(clone, "system", "graph", "--tree", commit), "system graph").out.splitlines()
    checked = ok(world.tessr(clone, "check", "--tree", commit), "check").out.splitlines()
    assert printed[0] == (f"format 3: {len(answer['nodes'])} nodes, {len(answer['citations'])} citations, "
                          f"{len(answer['names'])} names"), printed
    stamp = [line for line in checked if line.startswith("stamp: ")]
    assert printed[1:] == stamp and len(stamp) == 1, (printed, checked)


def test_ac323_an_invalid_configuration_is_refused_with_checks_findings(world, fixture):
    clone, _, _ = fixture
    write_lf(clone / CONFIG, (clone / CONFIG).read_text("utf-8") + "\n[registries.adr\n")
    checked = world.tessr(clone, "check", "--tree", "worktree")
    refused = world.tessr(clone, "system", "graph", "--tree", "worktree")
    assert checked.code != 0 and refused.code == checked.code, (checked, refused)
    assert refused.out == "", refused.out
    assert refused.err == checked.err and "error[" in refused.err, (refused.err, checked.err)


def test_ac323_a_clone_without_its_ledgers_is_refused_with_checks_findings(world, fixture):
    clone, _, commit = fixture
    for ref in world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/").splitlines():
        world.git(clone, "update-ref", "-d", ref)
    refused = world.tessr(clone, "system", "graph", "--tree", commit, "--json")
    answer = json.loads(refused.out)
    assert "nodes" not in answer and "error" in answer, f"a clone without its ledgers answered a graph: {refused}"
    assert refused.code == answer["exit"] == 2, refused
    assert sorted(error["location"] for error in answer["error"]) == \
        [f"refs/tessera/alloc/{key}" for key in ("adr", "design-notes", "lexicon", "tasks")], answer
    assert {error["code"] for error in answer["error"]} == {"E-CHECK-LEDGER"}, answer


def test_ac323_the_mcp_door_is_refused_before_it_is_queued(world, fixture):
    clone, _, commit = fixture
    _, answer = Client(clone, {DOOR_HEADER: MCP_DOOR, CLIENT_HEADER: "claude-code"}).request(
        "POST", "/v1/graph", {"tree": commit})
    assert answer["error"]["code"] == "E-MCP-READONLY", answer


SEP = "::"
"""A foreign token's `::`, written apart (`foreign`)."""
LIB = "lib"
"""The scoped fixture's second repository's scope, the key of `[scopes.lib]`."""
LIB_DECLARED = """
[registries.dec]
prefix = "DEC"
title = "Shared decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[global]
key = "words"
prefix = "WORD"
title = "Words"
files = ["docs/words.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
"""The `lib` repository's registries beside `init`'s: the directory Registry `dec`, and a Global registry `words`
declaring `Corner stone`, which the names case cites."""
SHARED = "Corner stone"
"""The name `lib` declares, `WORD-1` there: of two words, so a Citation of it may cross a line ending."""


def foreign(scope: str, cited: str) -> str:
    """The foreign token `<scope>::<cited>`."""
    return f"{scope}{SEP}{cited}"


def lib_repository(world) -> Path:
    """The scoped fixture's second repository, of scope `lib`: a bare remote whose default branch holds the directory
    Registry `dec` with `DEC-1` "Shared rule", and the Global registry `words` binding `SHARED`, pushed. Its URL."""
    remote = world.bare(f"{LIB}.git")
    lib = initialised(world, remote, "lib-clone")
    write_lf(lib / "docs/words.md", "# Words\n\n| Name | Aliases |\n|---|---|\n")
    configured(world, lib, LIB_DECLARED, "lib declares dec and words")
    ok(world.tessr(lib, "setup", "converge"), "converge lib")
    minted = ok(world.tessr(lib, "mint", "dec", "Shared rule", "--json"), "mint DEC-1").json()
    assert minted["id"] == "DEC-1", minted
    ok(world.tessr(lib, "mint", "words", SHARED), f"mint {SHARED}")
    world.commit_all(lib, "lib: a shared rule and a shared word")
    world.git(lib, "push", "-q", "origin", "main")
    return remote


def scoped_fixture(world) -> Path:
    """AC-323's scoped fixture, before its fetch: the view fixture whose default branch declares `[scopes.lib]` at the
    `lib` repository's URL, then a commit, unpushed, in which `ADR-1` cites `lib`'s `DEC-1` and `DEC-9` in its
    section 1 and `ADR-2` cites `lib`'s `DEC-1` in a section 2 "Public decision", each written `lib`, `::`, the
    Address; and the second task titled "Secret plan", so that `ADR-2` and its section 2 have equal titles. `lib` is
    never fetched: the commit writes them past the commit hook, which would judge them. The clone, on that commit."""
    clone, _ = view_fixture(world, "scoped")
    lib = lib_repository(world)
    configured(world, clone, f'\n[scopes.{LIB}]\nurl = "{lib.as_posix()}"\n', "the view cites lib")
    adr_1 = (clone / ADR_1_MOVED).read_text("utf-8")
    write_lf(clone / ADR_1_MOVED, adr_1.replace(
        "the Ledger keeps the Vault.\n",
        f"the Ledger keeps the Vault.\nIt follows {foreign(LIB, 'DEC-1')}, not {foreign(LIB, 'DEC-9')}.\n"))
    write_lf(clone / ADR_2, ADR_2_TEXT + f"\n## 2. Public decision\n\nIt keeps {foreign(LIB, 'DEC-1')}.\n")
    tasks = (clone / "docs/tasks.md").read_text("utf-8")
    write_lf(clone / "docs/tasks.md", tasks.replace(f"## {TASK_2} — Second task\n", f"## {TASK_2} — Secret plan\n"))
    world.git(clone, "commit", "-q", "--no-verify", "-am", "the view cites lib's decisions")
    return clone


def located(answer: dict[str, Any], citation: dict[str, Any]) -> str:
    """A graph Citation's location as `check` writes one: its root's path, its line and its 1-based column."""
    path = next(node["path"] for node in answer["nodes"] if node["address"] == citation["root"])
    return f"{path}:{citation['range']['line']}:{citation['range']['start'] + 1}"


def scoped(answer: dict[str, Any], scope: str) -> list[tuple[str, str, str | None, str | None, str | None]]:
    """The answer's citations of `scope`: each one's location, span, verdict, `to` and code, in the answer's order."""
    return [(located(answer, citation), citation["span"], citation["verdict"], citation["to"], citation["code"])
            for citation in answer["citations"] if citation["scope"] == scope]


def test_ac323_a_foreign_citation_carries_its_scope_and_the_verdict_check_gives_it(world):
    clone = scoped_fixture(world)
    commit = world.git(clone, "rev-parse", "HEAD")
    own = tomllib.loads(world.git(clone, "show", f"{commit}:{CONFIG}"))["project"]["scope"]
    dec_1, dec_9 = foreign(LIB, "DEC-1"), foreign(LIB, "DEC-9")
    unfetched, _ = graph(world, clone, commit)
    assert unfetched["scopes"] == {LIB: {"tip": None, "ledgers": None}}, unfetched["scopes"]
    assert [item[1:] for item in scoped(unfetched, LIB)] == [
        (dec_1, "unverified", None, None), (dec_9, "unverified", None, None),
        (dec_1, "unverified", None, None)], scoped(unfetched, LIB)
    ok(world.tessr(clone, "system", "fetch"), "fetch lib")
    answer, _ = graph(world, clone, commit)
    checked = answered(world, clone, "check", "--tree", commit)
    held = checked["scopes"][LIB]
    assert held["tip"] and answer["scopes"] == {LIB: {"tip": held["tip"], "ledgers": held["ledgers"]}}, \
        (answer["scopes"], held)
    assert [(location, verdict) for location, _, verdict, _, _ in scoped(answer, LIB)] == \
        [(item["location"], item["verdict"]) for item in held["citations"]], (scoped(answer, LIB), held)
    assert [item[1:] for item in scoped(answer, LIB)] == [
        (dec_1, "verified", "DEC-1", None), (dec_9, "refused", None, "E-CITE-UNKNOWN"),
        (dec_1, "verified", "DEC-1", None)], scoped(answer, LIB)
    nodes = {node["address"]: node for node in answer["nodes"]}
    for citation in answer["citations"]:
        assert served(nodes[citation["root"]]["text"], citation["within"]) == citation["span"], citation
        if citation["scope"] == LIB:
            assert citation["outside_policy"] is False and citation["history"] is False, citation
        else:
            assert (citation["scope"], citation["verdict"]) == (own, None), citation
    assert [citation["node"] for citation in answer["citations"] if citation["scope"] == LIB] == \
        ["ADR-1.1", "ADR-1.1", "ADR-2.2"], answer["citations"]
    assert [citation["kind"] for citation in answer["citations"] if citation["scope"] == LIB] == ["address"] * 3
    for address, equal in (("ADR-2", [TASK_2]), ("ADR-2.2", ["ADR-1"]), (TASK_2, ["ADR-2"])):
        brief = answered(world, clone, "brief", address, "--tree", commit)
        assert [item["address"] for item in nodes[address]["equal_titles"]] == equal, nodes[address]
        assert nodes[address]["equal_titles"] == brief["coverage"]["equal_titles"], (address, brief["coverage"])
    assert "DEC-1" not in nodes and not [node for node in answer["nodes"] if node["registry"] == "dec"], nodes


def test_ac323_an_undeclared_scope_and_a_foreign_name(world):
    clone = scoped_fixture(world)
    ok(world.tessr(clone, "system", "fetch"), "fetch lib")
    adr_1 = (clone / ADR_1_MOVED).read_text("utf-8")
    unknown = "Nonesuch"
    crossing = foreign(LIB, SHARED.replace(" ", "\n"))
    write_lf(clone / ADR_1_MOVED, adr_1 + f"\nIt cites {foreign('nowhere', 'DEC-1')}, the {crossing} "
                                          f"and the {foreign(LIB, unknown)}.\n")
    world.git(clone, "commit", "-q", "--no-verify", "-am", "an undeclared scope and two foreign names")
    commit = world.git(clone, "rev-parse", "HEAD")
    answer, _ = graph(world, clone, commit)
    checked = answered(world, clone, "check", "--tree", commit)
    refused = {error["location"]: error["code"] for error in checked["errors"]}
    nowhere = scoped(answer, "nowhere")
    assert [item[1:] for item in nowhere] == [(foreign("nowhere", "DEC-1"), None, None, "E-CITE-SCOPE")], nowhere
    assert refused[nowhere[0][0]] == "E-CITE-SCOPE", (nowhere, refused)
    assert set(answer["scopes"]) == {LIB}, answer["scopes"]
    words = [item for item in scoped(answer, LIB) if "DEC" not in item[1]]
    assert [item[1:] for item in words] == [(crossing, "verified", "WORD-1", None),
                                            (foreign(LIB, unknown), "refused", None, "E-CITE-UNKNOWN")], words
    assert [(location, verdict) for location, _, verdict, _, _ in scoped(answer, LIB)] == \
        [(item["location"], item["verdict"]) for item in checked["scopes"][LIB]["citations"]], checked["scopes"]
    named = [citation for citation in answer["citations"] if citation["span"] in {words[0][1], words[1][1]}]
    assert [citation["kind"] for citation in named] == ["name", "name"], named
    line = named[0]["range"]["line"]
    assert named[0]["range"] == {"line": line, "start": len("It cites ") + len(foreign("nowhere", "DEC-1")) + len(", the "),
                                 "end_line": line + 1, "end": len(SHARED.split()[1])}, named[0]


def test_ac323_a_foreign_citation_in_history_holds_no_verdict(world):
    clone = scoped_fixture(world)
    ok(world.tessr(clone, "system", "fetch"), "fetch lib")
    lib_tip = answered(world, clone, "check", "--tree", world.git(clone, "rev-parse", "HEAD"))["scopes"][LIB]
    world.git(clone, "reset", "-q", "--hard", "origin/main")
    configured(world, clone, '\n[citations]\nhistory = ["docs/tasks.md"]\n', "the tasks are history")
    tasks = (clone / "docs/tasks.md").read_text("utf-8")
    write_lf(clone / "docs/tasks.md", tasks.replace("out ADR-1.\n", f"out ADR-1 under {foreign(LIB, 'DEC-1')}.\n"))
    world.git(clone, "commit", "-q", "--no-verify", "-am", "a task cites lib")
    commit = world.git(clone, "rev-parse", "HEAD")
    answer, _ = graph(world, clone, commit)
    checked = answered(world, clone, "check", "--tree", commit)
    assert "scopes" not in checked, checked.get("scopes")
    historic = [citation for citation in answer["citations"] if citation["scope"] == LIB]
    assert [(citation["root"], citation["span"], citation["verdict"], citation["to"], citation["code"],
             citation["history"]) for citation in historic] == [
        (TASK_1, foreign(LIB, "DEC-1"), None, None, None, True)], historic
    assert answer["scopes"] == {LIB: {"tip": lib_tip["tip"], "ledgers": lib_tip["ledgers"]}}, answer["scopes"]


NAMES = 70
FILES = 100
RUNS = 5
BOUND = 3
"""AC-323's bound: a warm graph takes at most this many times a warm check, each the median of `RUNS`."""


def declared_names(count: int) -> list[str]:
    """`count` names of one word each, none a word of another: `Barard`, `Basard`, …"""
    return ["".join(letters).capitalize() + "ard"
            for letters in itertools.product("bcdfgklmnp", "aeiou", "rst")][:count]


def cost_fixture(world) -> tuple[Path, str]:
    """A copy of the view fixture declaring 70 names over 100 files: 68 names more, and 100 Entries of `adr`, each
    writing six sentences of two names, one in another case, and two Citations; a line opened by a name in another
    case; and one link to the next; adopted, committed and pushed. The clone, and the default branch's commit."""
    clone, _ = view_fixture(world, "cost")
    names = declared_names(NAMES - 2)
    lexicon = clone / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8") + "".join(f"| {name} |  |\n" for name in names))
    every = ["Ledger", "Vault", *names]
    for number in range(4, 4 + FILES):
        body = f"# ADR-{number} — Topic {number}\n\n## 1. Context\n\n"
        for sentence in range(6):
            first, second = every[(number * 7 + sentence) % NAMES], every[(number * 3 + sentence * 5) % NAMES]
            body += (f"The {first} meets the {second.lower()} here, after ADR-{(number + sentence) % FILES + 4} and "
                     f"ADR-{number}.\n\n")
        body += f"{second.lower()} opens this line.\n\n"
        following = number % FILES + 4
        body += f"## 2. Decision\n\nSee [the next](ADR-{following:03}-topic-{following}.md).\n"
        write_lf(clone / f"docs/adr/ADR-{number:03}-topic-{number}.md", body)
    ok(world.tessr(clone, "adopt", *[f"docs/lexicon.md#{name}" for name in names]), "adopt the names")
    ok(world.tessr(clone, "adopt", "docs/adr"), "adopt the files")
    world.commit_all(clone, "names and files")
    world.git(clone, "push", "-q", "origin", "main")
    return clone, world.git(clone, "rev-parse", "HEAD")


def timed(world, clone: Path, argv: tuple[str, ...], runs: list[float]) -> None:
    started = time.monotonic()
    ok(world.tessr(clone, *argv), " ".join(argv))
    runs.append(time.monotonic() - started)


@pytest.mark.slow
def test_ac323_a_warm_graph_takes_at_most_3_times_a_warm_check(world):
    clone, commit = cost_fixture(world)
    graph_argv, check_argv = ("system", "graph", "--tree", commit, "--json"), ("check", "--tree", commit)
    answer = json.loads(ok(world.tessr(clone, *graph_argv), "graph").out)
    assert len(answer["names"]) == NAMES, len(answer["names"])
    assert sum(1 for node in answer["nodes"] if node["parent"] is None and node["registry"] == "adr") == FILES + 3
    ok(world.tessr(clone, *check_argv), "check")
    graphs: list[float] = []
    checks: list[float] = []
    for _ in range(RUNS):
        timed(world, clone, check_argv, checks)
        timed(world, clone, graph_argv, graphs)
    graph, check = statistics.median(graphs), statistics.median(checks)
    assert graph <= BOUND * check, (f"a warm tessr system graph took {graph * 1000:.0f} ms, more than {BOUND} times a warm tessr "
                                f"check's {check * 1000:.0f} ms (medians of {RUNS}): graph "
                                f"{[round(run * 1000) for run in graphs]} ms, check {[round(run * 1000) for run in checks]} ms, "
                                f"load {Path('/proc/loadavg').read_text('utf-8').split()[:3] if Path('/proc/loadavg').exists() else 'unread'}")
