"""AC-327, the exporter's side: a Knowledge base file is read with unzip and a JSON parser alone, and the export's
record names its digest and its content identity. ADR-30's amendment of 2026-12-13 takes the separate reader out:
the engine serves an imported file, so `verify` and its refusals are no part of this package."""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

from kbexport import public
from kbtest import sha256, unzipped


@pytest.fixture
def written(exporter):
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    return run


@pytest.mark.skipif(shutil.which("unzip") is None, reason="no unzip on this machine")
def test_ac327_unzip_alone_prints_the_text_and_each_root_starts_at_the_sum_of_the_earlier(written, tmp_path):
    alone = tmp_path / "path"
    alone.mkdir()
    (alone / "unzip").symlink_to(shutil.which("unzip"))
    done = subprocess.run(["unzip", "-p", str(written.file), "text.md"], capture_output=True,
                          env={**os.environ, "PATH": str(alone)})
    assert done.returncode == 0 and shutil.which("git", path=str(alone)) is None, done.stderr
    assert done.stdout == written.members()["text.md"]
    start = 0
    for node in (node for node in written.nodes() if node["kind"] != "section"):
        assert done.stdout[start:start + node["text_bytes"]] == written.served(node["address"])
        start += node["text_bytes"]
    assert start == len(done.stdout)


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
                                   for name in ("nodes.jsonl", "citations.jsonl", "text.md")], manifest["members"]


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
