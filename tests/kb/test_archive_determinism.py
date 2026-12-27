"""AC-326: equal inputs give a Knowledge base file of equal content identity, and of equal bytes on one deflate
implementation (ADR-30.2.3). The file is a function of the graph's bytes, the policy file's bytes, the view's name and
the exporter's version, which is the engine's: never of a directory, a locale, a hash seed or a clock."""

from __future__ import annotations

import json
import os
import sys
import zipfile
from pathlib import Path

from support.kb import FIXTURES, graph, public, sha256, unzipped
from support.world import REPO, run_bounded, write_lf
from tessr.foundation.wire import ledger_digest

GOLDEN = FIXTURES / "view-public-redact.manifest.json"
"""The manifest `public.toml` with `dangling = "redact"` writes from the view fixture's canned graph: equal under every
Python release the workflow runs the unit suite on, 3.12 to 3.14."""
CLOCKS = {"2026-12-13T10:00:00Z": 1_797_156_000, "2027-06-01T23:00:00Z": 1_811_890_800}
"""AC-567's two clocks, in seconds since the epoch."""
CLOCK = """\
import sys, time
SECONDS = {seconds}
time.time = lambda: float(SECONDS)
time.time_ns = lambda: SECONDS * 10**9
time.localtime = lambda seconds=None: time.gmtime(SECONDS)
import argparse, json
from tessr.kb.export import export
answer = json.loads(open(sys.argv[1], "rb").read())
args = argparse.Namespace(view="public", policy="views.toml", tree="default", out="public.kb.zip", plan=False,
                          json=False)
sys.exit(export(args, lambda tree: answer))
"""


def exported(directory: Path, policy: str, env: dict[str, str], clock: str) -> bytes:
    """The bytes the export of view `public` writes in a process of its own, from the view fixture's canned graph, run
    in `directory` with `env`, its clock reading `clock`, one of `CLOCKS`."""
    directory.mkdir()
    write_lf(directory / "views.toml", policy)
    program = CLOCK.format(seconds=CLOCKS[clock])
    done = run_bounded([sys.executable, "-c", program, str(FIXTURES / "view.graph.json")],
                          cwd=directory, capture_output=True, encoding="utf-8",
                          env={**os.environ, **env, "PYTHONPATH": str(REPO / "src")})
    assert done.returncode == 0, done.stderr
    return (directory / "public.kb.zip").read_bytes()


def test_ac326_ac567_two_directories_locales_hash_seeds_and_clocks_write_the_same_bytes(tmp_path):
    first = exported(tmp_path / "one", public("redact"), {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                                                          "PYTHONHASHSEED": "0", "TZ": "Pacific/Kiritimati"},
                     "2026-12-13T10:00:00Z")
    (tmp_path / "two").mkdir()
    second = exported(tmp_path / "two" / "deeper", public("redact"), {"LANG": "fr_FR.UTF-8", "LC_ALL": "fr_FR.UTF-8",
                                                                     "PYTHONHASHSEED": "1", "TZ": "America/Adak"},
                      "2027-06-01T23:00:00Z")
    assert first == second, (sha256(first), sha256(second))
    every = b"".join(unzipped(first).values())
    assert b"2026-12-13" not in every and b"2027-06-01" not in every, every


def test_ac326_the_manifest_is_the_same_bytes_under_every_python_release(exporter):
    run = exporter.run(public("redact"), "public")
    assert run.code == 0, run.err
    manifest = run.members()["manifest.json"]
    golden = json.loads(GOLDEN.read_bytes())
    assert json.loads(manifest)["stamp"]["exporter_version"] == golden["stamp"]["exporter_version"] == \
        graph("view")["engine_version"], "the canned graph's version moved: write the golden manifest again"
    assert manifest == GOLDEN.read_bytes(), (manifest.decode(), GOLDEN.read_text("utf-8"))


def test_ac326_the_members_are_stored_in_order_deflated_dated_1980_with_nothing_extra(exporter):
    run = exporter.run(public("redact"), "public")
    with zipfile.ZipFile(run.file) as archive:
        infos = archive.infolist()
        assert archive.comment == b""
    assert [info.filename for info in infos] == ["manifest.json", "README.md", "nodes.jsonl", "citations.jsonl",
                                                 "text.md"]
    for info in infos:
        assert info.compress_type == zipfile.ZIP_DEFLATED and info.date_time == (1980, 1, 1, 0, 0, 0), info
        assert info.extra == b"" and info.flag_bits & 0x08 == 0 and info.comment == b"", info
        assert info.create_system == 3 and info.external_attr >> 16 == 0o100644, info


def test_ac326_one_byte_of_a_root_s_text_changes_its_text_the_digests_and_no_line(exporter):
    before = exporter.run(public("redact"), "public")
    changed = graph("view")
    adr_1 = next(node for node in changed["nodes"] if node["address"] == "ADR-1")
    assert "in a sentence" in adr_1["text"]
    adr_1["text"] = adr_1["text"].replace("in a sentence", "in a sentencE")
    after = exporter.run(public("redact"), "public", answer=changed, out="after.kb.zip")
    old, new = before.members(), after.members()
    assert old["nodes.jsonl"] == new["nodes.jsonl"] and old["citations.jsonl"] == new["citations.jsonl"]
    assert old["text.md"] != new["text.md"] and before.served("ADR-1") != after.served("ADR-1")
    assert old["manifest.json"] != new["manifest.json"], "the content identity did not change"


PLACED = ("text_at", "line_at")
"""A root line's place in `text.md` (AC-579): where a root of an earlier file grows, every later root starts later, so
these two keys move with what stands before the root, never with the root itself, and the comparison sets them aside."""


def unplaced(line: bytes) -> bytes:
    return json.dumps({key: value for key, value in json.loads(line).items() if key not in PLACED},
                      sort_keys=True).encode()


def lines_of(run, member: str) -> list[bytes]:
    return [unplaced(line) for line in run.members()[member].splitlines()]


def described(run, files: set[str]) -> tuple[list[bytes], list[bytes]]:
    """The lines of `nodes.jsonl` and `citations.jsonl` that describe a node or a Citation of one of `files`, less
    their place in `text.md`."""
    paths = {node["address"]: node["path"] for node in graph("view")["nodes"]}
    nodes = [line for line in lines_of(run, "nodes.jsonl") if json.loads(line)["path"] in files]
    citations = [line for line in lines_of(run, "citations.jsonl") if paths[json.loads(line)["root"]] in files]
    return nodes, citations


def changed_lines(before, after) -> set[bytes]:
    return {line for member in ("nodes.jsonl", "citations.jsonl")
            for line in set(lines_of(after, member)) ^ set(lines_of(before, member))}


def test_ac326_a_line_added_to_a_file_changes_the_lines_of_that_file_alone(exporter):
    # refs: AC-326
    """The line added to `JOB-1` moves the source lines of `JOB-2`: only a view that withholds nothing states them."""
    adr_file = "docs/adr/ADR-001-the-public-decision.md"
    before = exporter.run(public("redact"), "public")
    after = exporter.run(public("redact"), "public", answer="view-adr-line", out="adr.kb.zip")
    changed = changed_lines(before, after)
    assert changed and changed <= {*described(before, {adr_file})[0], *described(before, {adr_file})[1],
                                   *described(after, {adr_file})[0], *described(after, {adr_file})[1]}, changed
    assert {json.loads(line)["address"] for line in changed if b'"address"' in line} >= {"ADR-1", "ADR-1.2"}, changed

    tasks = 'schema = 1\n\n[views.t]\ninclude = ["*"]\nhistory = true\n'
    before = exporter.run(tasks, "t", out="t.kb.zip")
    after = exporter.run(tasks, "t", answer="view-job-line", out="t-after.kb.zip")
    changed = changed_lines(before, after)
    files = {"docs/tasks.md"}
    assert changed and changed <= {*described(before, files)[0], *described(before, files)[1],
                                   *described(after, files)[0], *described(after, files)[1]}, changed
    assert {json.loads(line)["address"] for line in changed if b'"address"' in line} == {"JOB-1", "JOB-2"}, changed

    withholding = 'schema = 1\n\n[views.t]\ninclude = ["adr", "tasks", "lexicon"]\ndangling = "remove"\n'
    before = exporter.run(withholding, "t", out="w.kb.zip")
    after = exporter.run(withholding, "t", answer="view-job-line", out="w-after.kb.zip")
    assert before.manifest()["stamp"]["view"]["withholds"] is True, before.err
    changed = [json.loads(line) for line in changed_lines(before, after)]
    assert {line.get("address", line.get("root")) for line in changed} == {"JOB-1"}, changed


def test_ac326_the_view_s_name_is_in_the_identity_and_a_comment_of_the_policy_is_not(exporter):
    named = public("redact").replace("[views.public]", "[views.other]")
    base = exporter.run(public("redact"), "public")
    other = exporter.run(named, "other", out="other.kb.zip")
    assert other.manifest()["stamp"]["view"]["name"] == "other"
    assert other.members()["manifest.json"] != base.members()["manifest.json"]
    commented = exporter.run("# a comment that selects nothing\n" + public("redact"), "public", out="c.kb.zip")
    assert commented.file.read_bytes() == base.file.read_bytes()


def test_ac326_the_stamp_holds_its_sources_and_nothing_else(exporter):
    run = exporter.run(public("redact"), "public")
    source = graph("view")
    stamp = run.manifest()["stamp"]
    shown = {kind["registry"]: kind["ledger"] for kind in source["kinds"] if kind["registry"] in ("adr", "lexicon")}
    assert stamp == {"commit": source["coordinate"]["commit"], "committed": source["committed"],
                     "configuration": source["configuration"], "ledger_digest": ledger_digest(shown),
                     "tessera_version": source["engine_version"], "exporter_version": source["engine_version"],
                     "scope": source["scope"], "project": source["project"], "slugs": source["slugs"], "scopes": {},
                     "identity": {"repository": None, "fingerprint": source["identity"]},
                     "excluded_files": None,
                     "view": {"name": "public", "dangling": "redact", "history": False, "open": [],
                              "withholds": True}}, stamp


def test_ac569_the_ledger_digest_of_the_shown_registries_is_the_engine_s_and_the_graph_s_when_nothing_is_withheld(
        exporter):
    """ADR-30.2.3, amended on 2026-12-13: computed as the engine computes a Ledger digest, so over every Registry it
    equals the graph's own `ledger_digest`."""
    source = graph("view")
    assert ledger_digest({kind["registry"]: kind["ledger"] for kind in source["kinds"]}) == source["ledger_digest"]
    run = exporter.run('schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n', "all")
    assert run.code == 0 and run.manifest()["stamp"]["view"]["withholds"] is False, run.err
    assert run.manifest()["stamp"]["ledger_digest"] == source["ledger_digest"], run.manifest()["stamp"]


def test_a_mint_in_a_withheld_registry_changes_no_byte_of_the_file(exporter):
    minted = graph("view")
    tasks = next(kind for kind in minted["kinds"] if kind["registry"] == "tasks")
    tasks["ledger"] = "e" * 40
    minted["ledger_digest"] = ledger_digest({kind["registry"]: kind["ledger"] for kind in minted["kinds"]})
    first = exporter.run(public("redact"), "public")
    second = exporter.run(public("redact"), "public", answer=minted, out="minted.kb.zip")
    assert first.file.read_bytes() == second.file.read_bytes()


def test_ac326_the_scopes_a_kept_citation_names_are_in_the_stamp_and_their_tips_in_the_identity(exporter):
    policy = 'schema = 1\n\n[views.v]\ninclude = ["adr", "tasks", "lexicon"]\nopen = ["lib"]\n'
    run = exporter.run(policy, "v", answer="scoped-dec1")
    assert run.code == 0, run.err
    assert run.manifest()["stamp"]["scopes"] == graph("scoped-dec1")["scopes"], run.manifest()["stamp"]
    moved = graph("scoped-dec1")
    moved["scopes"]["lib"]["tip"] = "f" * 40
    other = exporter.run(policy, "v", answer=moved, out="moved.kb.zip")
    assert unzipped(other.file.read_bytes())["manifest.json"] != run.members()["manifest.json"]
