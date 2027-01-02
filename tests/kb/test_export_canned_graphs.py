"""The contract between the exporter's unit tests' inputs and the engine (ADR-30.2.2): every canned graph's content
equals the live answer of the repository it was made from (support/kbrepos.py), so the unit tests' inputs cannot
drift from `tessr`. And `tessr kb export` run against those repositories: the same file twice from one commit, and
each refusal of the graph read as `tessr` gives it."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from support.filtered import RESTART
from support.kb import FIXTURES, sha256, unzipped
from support.kbrepos import Sandbox, content, stored

NAMES = sorted(path.name.removesuffix(".graph.json") for path in FIXTURES.glob("*.graph.json"))
POLICY = 'schema = 1\n\n[views.public]\ninclude = ["adr", "lexicon"]\nexclude = ["ADR-2", "Vault"]\n' \
         'dangling = "remove"\n'


def export(box: Sandbox, cwd: Path, *argv: str):
    """`tessr kb export <argv>` run by the `tessr` this interpreter installs, in `cwd`, with the sandbox's
    environment."""
    return box.tessr(cwd, "kb", "export", *argv, check=False)


@pytest.mark.parametrize("name", NAMES)
def test_each_canned_graph_holds_what_its_repository_answers(built, name):
    canned = (FIXTURES / f"{name}.graph.json").read_text("utf-8")
    assert name in built.graphs, f"repos.py builds no graph named {name}: {sorted(built.graphs)}"
    assert content(canned) == content(built.graphs[name]), (
        f"{name}.graph.json is not what tessr answers now: write it again, python3 tests/support/kbrepos.py")


@pytest.mark.parametrize("name", NAMES)
def test_each_canned_graph_is_the_bytes_a_build_of_its_repository_writes_again(built, name):
    """A build of the fixture repositories in this session writes every canned graph byte for byte (`stored`): the
    sandbox pins what would differ, so writing the graphs again changes no byte while `tessr` answers the same."""
    canned = (FIXTURES / f"{name}.graph.json").read_bytes()
    written = stored(built.graphs[name]).encode("utf-8")
    differing = sorted(key for key in json.loads(canned).keys() | json.loads(written).keys()
                       if json.loads(canned).get(key) != json.loads(written).get(key))
    assert written == canned, (f"{name}.graph.json is not the bytes a build writes again; the fields that differ: "
                               f"{differing}")


def test_every_graph_repos_py_builds_is_canned(built):
    assert sorted(built.graphs) == NAMES, (sorted(built.graphs), NAMES)


def test_the_live_export_of_a_commit_writes_the_same_file_twice_and_its_manifest_beside_it(built):
    box = built.view
    clone = box.root / "view"
    (clone.parent / "views.toml").write_bytes(POLICY.encode())
    commit = box.git(clone, "rev-parse", "origin/main")
    first = export(box, clone, "public", "--policy", "../views.toml", "--tree", commit, "--out", "../one.kb.zip",
                   "--json")
    second = export(box, clone, "public", "--policy", "../views.toml", "--tree", commit, "--out", "../two.kb.zip")
    assert first.returncode == 0 and second.returncode == 0, (first.stderr, second.stderr)
    one, two = (clone.parent / "one.kb.zip").read_bytes(), (clone.parent / "two.kb.zip").read_bytes()
    assert one == two, "two exports of one commit wrote two files"
    record = json.loads(first.stdout)
    assert record["sha256"] == sha256(one) and record["commit"] == commit, record
    assert (clone.parent / "one.kb.manifest.json").read_bytes() == unzipped(one)["manifest.json"]
    assert record["identity"] == sha256(unzipped(one)["manifest.json"]), record
    assert box.git(clone, "status", "--porcelain") == "", "the export wrote into the working tree"


def test_an_export_in_a_clone_that_never_fetched_its_ledgers_is_refused_as_tessr_refuses_it(built):
    box = built.view
    clone = box.clone(box.root / "view.git", "unfetched")
    (clone.parent / "views.toml").write_bytes(POLICY.encode())
    graph = box.tessr(clone, "system", "graph", "--tree", "HEAD", check=False)
    done = export(box, clone, "public", "--policy", "../views.toml", "--tree", "HEAD")
    assert done.returncode == graph.returncode != 0, (done.returncode, graph.returncode, done.stderr)
    assert "E-CHECK-LEDGER" in done.stderr and "next: tessr system fetch" in done.stderr, done.stderr
    assert not (clone / "public.kb.zip").exists()


def test_an_export_from_a_folder_above_the_clone_is_refused_e_root_write(built):
    box = built.view
    above = box.root / "above"
    above.mkdir()
    clone = box.clone(box.root / "view.git", "above/clone")
    box.tessr(clone, "system", "fetch")
    (above / "views.toml").write_bytes(POLICY.encode())
    done = export(box, above, "public", "--tree", "HEAD")
    assert done.returncode == 1 and "E-ROOT-WRITE" in done.stderr, done.stderr
    assert sorted(os.listdir(above)) == ["clone", "views.toml"], os.listdir(above)


def test_an_export_in_a_partial_clone_is_refused_e_check_shallow(built):
    # refs: AC-567, RUL-62
    box = built.view
    box.git(box.root / "view.git", "config", "uploadpack.allowFilter", "true")
    partial = box.root / "partial"
    box.git(box.root, "clone", "-q", "--filter=blob:none", f"file://{(box.root / 'view.git').as_posix()}", str(partial))
    box.tessr(partial, "system", "fetch")
    (box.root / "views.toml").write_bytes(POLICY.encode())
    done = export(box, partial, "public", "--policy", "../views.toml", "--tree", "HEAD")
    assert done.returncode == 2 and "error[E-CHECK-SHALLOW]" in done.stderr, done.stderr
    assert re.search(rf"^  next: {RESTART.pattern}$", done.stderr, re.M), done.stderr
    assert not (partial / "public.kb.zip").exists()


def test_ac567_an_export_in_a_shallow_clone_is_refused_e_check_shallow(built):
    box = built.view
    shallow = box.root / "shallow"
    box.git(box.root, "clone", "-q", "--depth", "1", f"file://{(box.root / 'view.git').as_posix()}", str(shallow))
    box.tessr(shallow, "system", "fetch")
    (box.root / "views.toml").write_bytes(POLICY.encode())
    done = export(box, shallow, "public", "--policy", "../views.toml", "--tree", "HEAD")
    assert done.returncode == 2 and "error[E-CHECK-SHALLOW]" in done.stderr, done.stderr
    assert not (shallow / "public.kb.zip").exists()
