"""The contract between the unit suite's inputs and the engine (ADR-30.2.2): every canned graph's content equals the live
answer of the repository it was made from (repos.py), so the unit suite's inputs cannot drift from `tessr`. And the
exporter run against the live `tessr` of those repositories: it refuses a graph that lacks the engine's amended fields
(ADR-30.2.1, second amendment of 2026-12-13), and relays every refusal of the graph read as `tessr` gives it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from kbtest import FIXTURES
from repos import Sandbox, content

SOURCE = Path(__file__).resolve().parents[2] / "src"
NAMES = sorted(path.name.removesuffix(".graph.json") for path in FIXTURES.glob("*.graph.json"))
POLICY = 'schema = 1\n\n[views.public]\ninclude = ["adr", "lexicon"]\nexclude = ["ADR-2", "Vault"]\n' \
         'dangling = "remove"\n'


def export(box: Sandbox, cwd: Path, *argv: str):
    """`tessr-kb <argv>` from this tree's source, in `cwd`, with the sandbox's environment, its `tessr` first on
    `PATH`."""
    program = "import sys\nfrom tessr_kb.cli import main\nsys.exit(main(sys.argv[1:]))\n"
    env = {**box.env, "PYTHONPATH": str(SOURCE)}
    return subprocess.run([sys.executable, "-c", program, *argv], cwd=cwd, env=env, capture_output=True,
                          encoding="utf-8", timeout=600)


@pytest.mark.parametrize("name", NAMES)
def test_each_canned_graph_holds_what_its_repository_answers(built, name):
    canned = (FIXTURES / f"{name}.graph.json").read_text("utf-8")
    assert name in built.graphs, f"repos.py builds no graph named {name}: {sorted(built.graphs)}"
    assert content(canned) == content(built.graphs[name]), (
        f"{name}.graph.json is not what tessr answers now: write it again, python3 tessr-kb/tests/contract/repos.py")


def test_every_graph_repos_py_builds_is_canned(built):
    assert sorted(built.graphs) == NAMES, (sorted(built.graphs), NAMES)


def test_an_export_against_a_tessr_whose_graph_lacks_the_amended_fields_is_refused_naming_the_first(built):
    """The engine fields ADR-30.2.1's second amendment of 2026-12-13 adds (`committed`, `verdict`, `identity`) are
    the engine slice's: until a live graph holds them, the export refuses it, writes nothing and leaves the working
    tree as it was. The slice that serves them replaces this test with the live export of the clone's commit, the
    same bytes twice."""
    box = built.view
    clone = box.root / "view"
    (clone.parent / "views.toml").write_bytes(POLICY.encode())
    commit = box.git(clone, "rev-parse", "origin/main")
    live = json.loads(box.tessr(clone, "system", "graph", "--tree", commit, "--json").stdout)
    lacking = [key for key in ("committed", "verdict", "identity") if key not in live]
    assert lacking, "the live graph serves the amended fields: export the clone's commit twice here instead"
    done = export(box, clone, "export", "public", "--policy", "../views.toml", "--tree", commit, "--out", "../one.kb.zip")
    assert done.returncode == 1 and "error[E-KB-GRAPH]" in done.stderr, done.stderr
    assert f"this tessr's graph answers no {lacking[0]}" in done.stderr, done.stderr
    assert not (clone.parent / "one.kb.zip").exists()
    assert box.git(clone, "status", "--porcelain") == "", "the export wrote into the working tree"


def test_an_export_in_a_clone_that_never_fetched_its_ledgers_is_refused_as_tessr_refuses_it(built):
    box = built.view
    clone = box.clone(box.root / "view.git", "unfetched")
    (clone.parent / "views.toml").write_bytes(POLICY.encode())
    graph = box.tessr(clone, "system", "graph", "--tree", "HEAD", check=False)
    done = export(box, clone, "export", "public", "--policy", "../views.toml", "--tree", "HEAD")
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
    done = export(box, above, "export", "public", "--tree", "HEAD")
    assert done.returncode == 1 and "E-ROOT-WRITE" in done.stderr, done.stderr
    assert sorted(os.listdir(above)) == ["clone", "views.toml"], os.listdir(above)


def test_an_export_in_a_shallow_clone_is_refused_e_check_shallow(built):
    box = built.view
    shallow = box.root / "shallow"
    box.git(box.root, "clone", "-q", "--depth", "1", f"file://{(box.root / 'view.git').as_posix()}", str(shallow))
    box.tessr(shallow, "system", "fetch")
    (box.root / "views.toml").write_bytes(POLICY.encode())
    done = export(box, shallow, "export", "public", "--policy", "../views.toml", "--tree", "HEAD")
    assert done.returncode == 2 and "error[E-CHECK-SHALLOW]" in done.stderr, done.stderr
    assert not (shallow / "public.kb.zip").exists()
