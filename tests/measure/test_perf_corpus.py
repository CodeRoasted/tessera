"""The ported corpus generator writes a history that is a function of its arguments alone: the same seed gives the same
head commit, a different seed another, and every citation at the tip names a document of the corpus and a section
every document has. The generator is a measurement script, not a module of the package, so it is loaded
from its path; only its `git fast-import` half runs here (the convergence is `python -m tessr setup converge`)."""

from __future__ import annotations

import importlib.util
import re
import sys

import pytest

from support.world import REPO, SRC, run_bounded

SCRIPT = REPO / "tools" / "measure" / "perf_corpus.py"
CITATION = re.compile(r"(?<![\w-])ADR-(\d+)(?:\.(\d+))?(?![\w-])")


def load_script():
    spec = importlib.util.spec_from_file_location("perf_corpus", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


perf_corpus = load_script()


def head(repo) -> str:
    return run_bounded(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, encoding="utf-8",
                       env=perf_corpus.ENV, check=True).stdout.strip()


@pytest.mark.reads_repository
def test_a_seed_gives_one_history(tmp_path):
    corpora = [perf_corpus.fast_import(tmp_path / name, 40, 60, seed) for name, seed in
               (("first", 2), ("again", 2), ("other", 3))]
    heads = [head(tmp_path / name) for name in ("first", "again", "other")]
    assert heads[0] == heads[1], f"seed 2 gave two heads {heads[:2]}"
    assert heads[0] != heads[2], f"seeds 2 and 3 gave the same head {heads[0]}"
    assert (corpora[0].citations, corpora[0].sectioned) == (corpora[1].citations, corpora[1].sectioned)
    count = run_bounded(["git", "-C", str(tmp_path / "first"), "rev-list", "--count", "HEAD"], capture_output=True,
                        encoding="utf-8", env=perf_corpus.ENV, check=True).stdout.strip()
    assert (count, len(corpora[0].order)) == ("60", 40), (count, len(corpora[0].order))


@pytest.mark.reads_repository
def test_every_citation_names_an_existing_document_and_section(tmp_path):
    corpus = perf_corpus.fast_import(tmp_path / "corpus", 30, 45, 1)
    numbers = {}
    for path in sorted((tmp_path / "corpus" / "docs" / "adr").iterdir()):
        numbers[int(path.name.split("-")[1])] = path.read_text("utf-8")
    assert sorted(numbers) == list(range(1, 31)), sorted(numbers)
    bad = []
    for number, text in numbers.items():
        for match in CITATION.finditer(text):
            target, section = int(match.group(1)), match.group(2)
            if target not in numbers or (section is not None and int(section) not in (1, 2, 3)):
                bad.append((number, match.group()))
    assert bad == [], f"citations naming no document or section: {bad[:10]}"
    assert corpus.citations > 0 and 0 < corpus.sectioned < corpus.citations, (corpus.citations, corpus.sectioned)


@pytest.mark.reads_repository
def test_the_script_converges_its_corpus_with_the_package(tmp_path):
    """The whole script, its convergence included, on a small corpus with this repository's package: the
    configuration it writes is one the package accepts (its schema the package's), and `check` is green at the tip."""
    target = tmp_path / "corpus"
    env = {**perf_corpus.ENV, "HOME": str(tmp_path), "PYTHONPATH": str(SRC)}
    made = run_bounded([sys.executable, str(SCRIPT), str(target), "--docs", "20", "--commits", "30", "--seed", "2",
                           "--src", str(SRC)], capture_output=True, encoding="utf-8", env=env)
    assert made.returncode == 0, f"perf_corpus.py exited {made.returncode}\n{made.stdout}{made.stderr}"
    check = run_bounded([sys.executable, "-m", "tessr", "check", "--tree", "default", "--json"], cwd=target,
                        capture_output=True, encoding="utf-8", env=env)
    run_bounded([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=target, capture_output=True, env=env)
    assert check.returncode == 0, f"check at the corpus's tip exited {check.returncode}\n{check.stdout}{check.stderr}"
