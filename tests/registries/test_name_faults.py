"""One fault a test, planted in a copy of the product, and the tests on names that change hands run over it. On a
throwaway branch: a fault that no test catches is a failure here."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.name_faults import FAULTS as EVERY

DONE = ['beside-remedy', 'fork-ignores-merge-head', 'inherited-earlier', 'inherited-next', 'misplaced-retired-too', 'next-of-first-always', 'offers-texts', 'relink-beside', 'restorable-moved', 'taken-two-files', 'turns-by-hand', 'turns-followed', 'unfollowed-beside']
FAULTS = [each for each in EVERY if each[1] not in DONE]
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
    files = [f"tests/registries/test_names_{each}.py" for each in ("unrecorded", "beside", "new_text", "sections", "unchanged_hands", "landed", "other_routes")]
    kept = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST")}
    out = ""
    for chosen in (files, ["tests/registries/test_names_every_tree.py"]):
        run = subprocess.run([sys.executable, "-B", "-m", "pytest", "-x", "-q", "--tb=line", "-p", "no:cacheprovider", "-m", "not slow",
                              "--basetemp", str(tmp_path / "bt"), *chosen], cwd=tree, env=kept, capture_output=True, text=True)
        last = [line for line in run.stdout.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line]
        out += " // ".join(last[-3:])[:600] + " ;; "
        if run.returncode:
            break
    caught = " failed" in out
    print(f"@@fault {name}: {'CAUGHT' if caught else 'SURVIVED'} {out}")
    raise AssertionError(f"@@fault {name}: {'CAUGHT' if caught else 'SURVIVED'} {out}")
