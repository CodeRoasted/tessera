"""AC-576 steps 1 and 2's pair check (tools/measure/kb_pair.py): each refusal of a pair's stamps and of a merge's
binding counts, read in this process, then the script run as a process over AC-571's merge fixture (support/kbmerge.py):
the citing file `app` with `lib` at the tip `app` fetched passes, every binding `verified`; with `lib-later`, a later
commit of `lib`, it is refused before any merge, which `tessr kb merge` alone would accept, `verified-identical`; a
folder whose trust file pins no key of `lib` is refused at the merge. A refused run leaves no merged file. The script is
a measurement script, not a module of the package, so it is loaded from its path."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from support.kbimport import cli
from support.kbmerge import APP_VIEW, MergeFixture, merge_fixture
from support.world import REPO, run_bounded

SCRIPT = REPO / "tools" / "measure" / "kb_pair.py"
FINGERPRINT = "f" * 40
CITED = {"scope": "public", "commit": "a" * 40, "exporter_version": "1.0.0",
         "identity": {"fingerprint": FINGERPRINT, "repository": None},
         "scopes": {}, "view": {"name": "public", "withholds": False}}
CITING = {"scope": "private", "commit": "b" * 40, "exporter_version": "1.0.0",
          "identity": {"fingerprint": "e" * 40, "repository": None},
          "scopes": {"public": {"identity": FINGERPRINT, "tip": "a" * 40, "committed": "2026-12-18T12:00:00Z",
                                "ledgers": "c" * 12}},
          "view": {"name": "internal", "withholds": False}}


def load_script():
    spec = importlib.util.spec_from_file_location("kb_pair", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kb_pair = load_script()


def changed(stamp: dict, path: tuple[str, ...], value) -> dict:
    made = copy.deepcopy(stamp)
    here = made
    for key in path[:-1]:
        here = here[key]
    here[path[-1]] = value
    return made


# -- the stamps and the counts, in this process ---------------------------------------------------------------------
@pytest.mark.reads_repository
def test_a_pair_whose_citing_file_fetched_the_cited_commit_by_one_release_withholding_nothing_passes():
    assert kb_pair.pair_refusal(CITED, CITING, "1.0.0") is None


@pytest.mark.reads_repository
@pytest.mark.parametrize(("cited", "citing", "said"), [
    (CITED, changed(CITING, ("scopes", "public", "tip"), "d" * 40),
     f"the citing file's fetch of public recorded {'d' * 40}, not the cited file's commit {'a' * 40}"),
    (CITED, changed(CITING, ("scopes",), {}),
     f"the citing file (private at {'b' * 40}) records no fetch of the cited repository, fingerprint {FINGERPRINT}"),
    (CITED, changed(CITING, ("scopes", "public", "identity"), "0" * 40),
     f"the citing file (private at {'b' * 40}) records no fetch of the cited repository, fingerprint {FINGERPRINT}"),
    (changed(CITED, ("exporter_version",), "0.9.0"), CITING, "the cited file was exported by tessr 0.9.0, not 1.0.0"),
    (CITED, changed(CITING, ("exporter_version",), "0.9.0"), "the citing file was exported by tessr 0.9.0, not 1.0.0"),
    (changed(CITED, ("view", "withholds"), True), CITING, "the cited file's view public withholds"),
    (CITED, changed(CITING, ("view", "withholds"), True), "the citing file's view internal withholds"),
], ids=["another tip", "no fetch", "another repository", "cited release", "citing release", "cited withholds",
        "citing withholds"])
def test_a_pair_is_refused_naming_why(cited, citing, said):
    assert kb_pair.pair_refusal(cited, citing, "1.0.0") == said


@pytest.mark.reads_repository
def test_bindings_pass_only_when_every_one_is_verified_and_their_number_is_the_citing_files():
    clean = {"absent": 0, "foreign-changed": 0, "unverified": 0, "verified": 3, "verified-identical": 0}
    assert kb_pair.bindings_refusal(clean, 3) is None
    for other in ("verified-identical", "foreign-changed", "absent", "unverified"):
        counts = {**clean, "verified": 2, other: 1}
        assert kb_pair.bindings_refusal(counts, 3) == (
            f"the merge bound {json.dumps(counts, sort_keys=True)}, where step 2 expects 3 verified and no other "
            "verdict"), other
    assert kb_pair.bindings_refusal(clean, 4) is not None


# -- the script, run as a process over the merge fixture ------------------------------------------------------------
CITING_FILE = "app-whole"
WHOLE_VIEW = APP_VIEW + 'history = true\ndangling = "allow"\n'
"""The merge fixture's `app` at its commit, exported from the clone that fetched `lib` once, under a view that
withholds nothing, as AC-576's private view: its own file, since the fixture's `app` view withholds."""


@pytest.fixture(scope="module")
def fx(tmp_path_factory: pytest.TempPathFactory):
    made = merge_fixture(tmp_path_factory.mktemp("pair"))
    try:
        made.export(made.app, CITING_FILE, WHOLE_VIEW, "app", "app", made.commits["app"])
        assert kb_pair.stamp(made.files[CITING_FILE])["view"]["withholds"] is False
        yield made
    finally:
        made.box.stop()


def release_of(fx: MergeFixture) -> str:
    return kb_pair.stamp(fx.files[CITING_FILE])["exporter_version"]


def paired(fx: MergeFixture, where: Path, cited: str, trust: str | None = None, release: str | None = None):
    folder = fx.folder(where / "kb", (cited, CITING_FILE), trust)
    out = where / "merged.kb.zip"
    done = run_bounded([sys.executable, str(SCRIPT), str(folder), "--cited", f"{cited}.kb.zip", "--citing",
                        f"{CITING_FILE}.kb.zip", "--release", release or release_of(fx), "--out", str(out)],
                       cwd=where, env=fx.box.env, capture_output=True, encoding="utf-8")
    return done, out


@pytest.mark.reads_repository
def test_the_citing_file_with_the_cited_tip_it_fetched_merges_every_binding_verified(fx, tmp_path):
    expected = kb_pair.expected_bindings(fx.files[CITING_FILE], "lib")
    assert expected > 0
    done, out = paired(fx, tmp_path, "lib")
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.splitlines()[-1].endswith(f", {expected} bindings verified"), done.stdout
    assert out.is_file()


@pytest.mark.reads_repository
def test_a_later_commit_of_the_cited_repository_is_refused_before_the_merge_that_would_accept_it(fx, tmp_path):
    done, out = paired(fx, tmp_path / "pair", "lib-later")
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-1] == (
        f"refused: the citing file's fetch of lib recorded {kb_pair.stamp(fx.files['lib'])['commit']}, not the cited "
        f"file's commit {kb_pair.stamp(fx.files['lib-later'])['commit']}"), done.stdout
    assert not out.exists()
    alone = tmp_path / "alone"
    alone.mkdir()
    merged = cli(fx.box, alone, "kb", "merge",
                 str(fx.folder(alone / "kb", ("lib-later", CITING_FILE))), "--out", str(alone / "merged.kb.zip"), "--json")
    assert merged.returncode == 0, merged.stderr
    counts = json.loads(merged.stdout)["bindings"]
    assert counts["verified"] == 0 and counts["verified-identical"] > 0, counts


@pytest.mark.reads_repository
def test_another_release_is_refused_before_the_merge(fx, tmp_path):
    done, out = paired(fx, tmp_path, "lib", release="0.0.0")
    assert done.returncode == 1 and done.stdout.splitlines()[-1] == (
        f"refused: the cited file was exported by tessr {release_of(fx)}, not 0.0.0"), done.stdout
    assert not out.exists()


@pytest.mark.reads_repository
def test_a_merge_that_refuses_is_refused_and_leaves_no_file(fx, tmp_path):
    only_app = f'schema = 1\n[teams.app]\nkey = "{fx.keys["app"].line}"\n'
    done, out = paired(fx, tmp_path, "lib", trust=only_app)
    assert done.returncode == 1, done.stdout + done.stderr
    last = done.stdout.splitlines()[-1]
    assert last.startswith("refused: tessr kb merge exited 1: ") and "E-KB-SIGNATURE" in last, done.stdout
    assert not out.exists()
