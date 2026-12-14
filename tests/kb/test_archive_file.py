"""AC-327, the exporter's side: a Knowledge base file is read with unzip and a JSON parser alone, and the export's
record names its digest and its content identity. ADR-30's amendment of 2026-12-13 takes the separate reader out:
the engine serves an imported file, so `verify` and its refusals are no part of this package."""

from __future__ import annotations

import json
import os
import shutil

import pytest

from support.kb import graph, public, sha256, unzipped
from support.world import run_bounded


@pytest.fixture
def written(exporter):
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    return run


@pytest.mark.skipif(shutil.which("unzip") is None, reason="no unzip on this machine")
def test_ac327_unzip_alone_prints_the_text_and_each_root_stands_after_its_header_at_its_text_at(written, tmp_path):
    alone = tmp_path / "path"
    alone.mkdir()
    (alone / "unzip").symlink_to(shutil.which("unzip"))
    done = run_bounded(["unzip", "-p", str(written.file), "text.md"], capture_output=True,
                          env={**os.environ, "PATH": str(alone)})
    assert done.returncode == 0 and shutil.which("git", path=str(alone)) is None, done.stderr
    assert done.stdout == written.members()["text.md"]
    end = 0
    for node in (node for node in written.nodes() if node["parent"] is None and node["text_at"] is not None):
        header = f"<!-- tessera: {node['address']} · {node['title']} · {node['state']} -->\n".encode()
        assert done.stdout[end:node["text_at"]] == header, (node["address"], done.stdout[end:node["text_at"]])
        assert node["line_at"] == done.stdout[:node["text_at"]].count(b"\n") + 1, node
        text = done.stdout[node["text_at"]:node["text_at"] + node["text_bytes"]]
        assert text == written.served(node["address"])
        end = node["text_at"] + node["text_bytes"] + (0 if text.endswith(b"\n") else 1)
    assert end == len(done.stdout), (end, len(done.stdout))


def test_ac327_every_json_line_is_canonical_and_the_manifest_names_every_member(written):
    members = written.members()
    for name in ("nodes.jsonl", "citations.jsonl"):
        for line in members[name].splitlines(keepends=True):
            value = json.loads(line)
            assert line == json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + \
                b"\n", line
    manifest = json.loads(members["manifest.json"])
    assert manifest["format"] == 3
    assert manifest["members"] == [{"name": name, "bytes": len(members[name]), "sha256": sha256(members[name])}
                                   for name in ("README.md", "nodes.jsonl", "citations.jsonl", "text.md")], manifest["members"]


def test_ac327_the_content_identity_is_the_manifest_s_digest_and_the_record_names_both(exporter):
    run = exporter.run(public("remove"), "public", "--json")
    data = run.file.read_bytes()
    record = run.json()
    assert (record["sha256"], record["identity"]) == (sha256(data), sha256(unzipped(data)["manifest.json"])), record


@pytest.mark.parametrize(("policy", "withholds"), [
    ('[views.v]\ninclude = ["*"]\nhistory = true\ndangling = "remove"\n', False),
    ('[views.v]\ninclude = ["*"]\nhistory = true\nexclude = ["ADR-1.2"]\ndangling = "remove"\n', True),
    ('[views.v]\ninclude = ["*"]\nhistory = true\nexclude = ["ADR-2"]\ndangling = "remove"\n', True),
    ('[views.v]\ninclude = ["*"]\ndangling = "remove"\n', True),
], ids=["everything", "a-section-cut", "an-entry-withheld-under-remove", "a-retired-text-under-history-unset"])
def test_ac327_withholds_is_false_only_when_the_file_holds_the_graph_whole(exporter, policy, withholds):
    run = exporter.run("schema = 1\n\n" + policy, "v")
    assert run.code == 0, run.err
    assert run.manifest()["stamp"]["view"]["withholds"] is withholds, run.manifest()["stamp"]


def test_a_root_whose_text_ends_with_no_line_ending_is_followed_by_one_so_the_next_header_starts_a_line(exporter):
    held = graph("view")
    adr_1 = next(node for node in held["nodes"] if node["address"] == "ADR-1")
    last = next(node for node in held["nodes"] if node["address"] == "ADR-1.2")
    assert adr_1["text"].endswith("\n") and last["within"][1] == len(adr_1["text"].encode("utf-8")), last
    adr_1["text"] = adr_1["text"][:-1]
    last["within"][1] -= 1
    run = exporter.run(public("remove"), "public", answer=held)
    assert run.code == 0, run.err
    text_md = run.members()["text.md"]
    node = next(node for node in run.nodes() if node["address"] == "ADR-1")
    end = node["text_at"] + node["text_bytes"]
    assert not run.served("ADR-1").endswith(b"\n") and text_md[end:end + 1] == b"\n", text_md[end - 20:end + 40]
    assert text_md[end + 1:].startswith(b"<!-- tessera: WORD-1 \xc2\xb7 "), text_md[end:end + 60]
