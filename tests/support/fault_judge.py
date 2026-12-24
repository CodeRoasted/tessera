"""One fault a test, planted in a copy of the product, and the tests on names that change hands run over it. On a
throwaway branch: a fault that no test catches is a failure here."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.name_faults import FAULTS as EVERY

ONLY = ['accepts-obstacle', 'adoptable-astray', 'before-homeless', 'before-newest-only', 'behind-unchanged', 'beside-retired', 'beside-stated-pending', 'beside-two-owners', 'deletions-resume', 'earlier-offers', 'elsewhere-shared-home', 'entry-conflict', 'flown-stays', 'fork-first-found', 'hands-source', 'held-same-text', 'holding-first', 'hook-documents', 'inherited-any', 'links-known', 'moved-beside', 'moved-offers', 'now-accepts', 'obstacle-drafted', 'obstacle-retired', 'offers-own', 'owner-retired-words', 'put-back-source', 'put-over-retired', 'relink-astray', 'relink-inherited', 'renamed-extra', 'renamed-point', 'renames-tracked', 'stated-offers', 'sync-misplaced', 'taken-bound-new', 'taken-deleted', 'taken-lines', 'taken-two-files', 'turns-by-hand', 'turns-claimed', 'waiting-drafted']
FAULTS = [each for each in EVERY if each[1] in ONLY]
REPO = Path(__file__).resolve().parents[2]


@pytest.mark.reads_repository
@pytest.mark.parametrize("file, name, old, new", [("", "control", "", ""), *FAULTS], ids=lambda value: value if re.fullmatch(r"[a-z-]+", value or "") else "x")
def test_fault(tmp_path, file, name, old, new):
    tree = tmp_path / "tree"
    shutil.copytree(REPO, tree, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"), symlinks=True)
    if file:
        path = tree / "src/tessr" / file
        text = path.read_text("utf-8")
        assert text.count(old) == 1
        path.write_text(text.replace(old, new), "utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
    kept = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST")}
    tests = tree / "tests/registries"
    shutil.copy(tests / "clauses_names.py", tests / "test_zz_clauses.py")
    shutil.copy(tree / "tests/support/compare_trees.py", tests / "test_zz_compare.py")
    kept["OUT"] = str(tmp_path / "out.json")
    said = []
    for args in (["tests/registries/test_zz_clauses.py", "-k", "merged or earlier or beside"], ["tests/registries/test_zz_compare.py"]):
        run = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "--tb=line", "-p", "no:cacheprovider", "--basetemp",
                              str(tmp_path / "bt"), *args], cwd=tree, env=kept, capture_output=True, text=True)
        said.append((run.stdout.strip().splitlines() or ["nothing"])[-1])
    first = json.loads((REPO / "tests/support/compare_trees.json").read_text("utf-8"))
    then = json.loads(Path(kept["OUT"]).read_text("utf-8")) if Path(kept["OUT"]).exists() else {}
    apart = [tree for tree in first if first[tree] != then.get(tree)]
    raise AssertionError(f"@@judge {name}: {len(apart)} of {len(first)} differ {apart[:6]} ;; {said}")
