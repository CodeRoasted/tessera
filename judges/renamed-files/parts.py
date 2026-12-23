#!/usr/bin/env python3
"""The test files piece 2 touches, dealt into parts of about a minute over the lanes; one merged count; each failure run
again alone, and the same node on origin/main.

usage: parts.py <commit> [--all] [--tests <commit>] [--minutes 1] [-k expr]
  default    the files named for the piece (CORE); --all: every file of the directories it touches (DIRECTORIES)
  --tests    lay the test files a branch changed or added over the commit first, in a copy (tests of another branch)"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SLOT = "/home/user/lab/slot"
DIRECTORIES = ["tests/citations", "tests/registries", "tests/config", "tests/migrations", "tests/recovery"]
ALWAYS = ["tests/system/test_layout.py", "tests/system/test_criteria_coverage.py", "tests/measure/test_request_census.py",
          "tests/doors/test_cli_status.py", "tests/engine/test_service_status_view.py", "tests/engine/test_service_stores.py",
          "tests/engine/test_service_bump_in_flight.py"]
CORE = ["test_check_old_", "test_check_shape", "test_check_own_text", "test_check_rollout", "test_check_bump", "test_check_caps",
        "test_check_changed_scope", "test_check_former_prefix", "test_check_reads", "test_drafted", "test_drafts",
        "test_entries", "test_moves", "test_config_shape", "test_config_schema15", "test_detect_shapes", "test_detect_own_text",
        "test_adoption", "test_horizon", "test_identity_moves", "test_identity_baseline", "test_allocator_mint_caps"]
TIMES = HERE / "durations.json"


def build(commit: str) -> Path:
    return Path(subprocess.run([HERE / "build.sh", commit], check=True, capture_output=True, text=True).stdout.strip())


def overlaid(commit: str, tests: str) -> Path:
    """A copy of the build holding the test files the branch `tests` changed since it left origin/main."""
    source, theirs = build(commit), build(tests)
    out = HERE / "builds" / f"{source.name[:12]}+tests-{theirs.name[:12]}"
    if not out.exists():
        subprocess.run(["cp", "-r", source, out], check=True)
        base = subprocess.run(["git", "merge-base", "origin/main", theirs.name], cwd=theirs, check=True, capture_output=True,
                              text=True).stdout.strip()
        for line in subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM", base, theirs.name, "--", "tests"],
                                   cwd=theirs, check=True, capture_output=True, text=True).stdout.split():
            (out / line).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(theirs / line, out / line)
    return out


def run(tree: Path, args: list[str]) -> tuple[dict[str, tuple[str, float, str]], str]:
    """`pytest <args>` in one lane: node -> (outcome, seconds, message), and what it printed at its end."""
    with tempfile.NamedTemporaryFile(suffix=".xml") as out:
        p = subprocess.run([SLOT, "part", "python3", "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "-m", "not slow",
                            f"--junitxml={out.name}", "-o", "junit_family=xunit1", *args], cwd=tree, capture_output=True, text=True)
        text = Path(out.name).read_text()
    if not text:
        return {}, f"exit {p.returncode}\n{p.stdout[-1500:]}{p.stderr[-1500:]}"
    found = {}
    for case in ET.fromstring(text).iter("testcase"):
        bad = next((x for x in case if x.tag in ("failure", "error", "skipped")), None)
        found[f"{case.get('file')}::{case.get('name')}"] = (
            "passed" if bad is None else bad.tag, float(case.get("time") or 0), "" if bad is None else (bad.get("message") or "")[:300])
    return found, "" if p.returncode in (0, 1, 5) else f"exit {p.returncode}\n{p.stdout[-1500:]}"


def main() -> int:
    ask = argparse.ArgumentParser()
    ask.add_argument("commit")
    ask.add_argument("--all", action="store_true")
    ask.add_argument("--tests")
    ask.add_argument("--files", nargs="*", help="these test files in place of the piece's")
    ask.add_argument("--minutes", type=float, default=1)
    ask.add_argument("-k", default="")
    ask.add_argument("--no-compare", action="store_true")
    a = ask.parse_args()
    tree = overlaid(a.commit, a.tests) if a.tests else build(a.commit)
    files = a.files or sorted({str(p.relative_to(tree)) for d in DIRECTORIES for p in (tree / d).glob("test_*.py")
                               if a.all or any(p.name.startswith(c) for c in CORE)} | {f for f in ALWAYS if (tree / f).exists()})
    times = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    cost: dict[str, float] = {}
    for node, seconds in times.items():
        cost[node.split("::")[0]] = cost.get(node.split("::")[0], 0) + seconds
    limit, parts = a.minutes * 60, []
    units = []
    for f in files:
        if cost.get(f, 0) > limit:  # a long file, split by its nodes
            units += [([n], s) for n, s in times.items() if n.split("::")[0] == f]
        else:
            units.append(([f], cost.get(f, (tree / f).stat().st_size / 1500)))
    for args, seconds in sorted(units, key=lambda u: -u[1]):
        part = next((p for p in parts if p[1] + seconds + 1 <= limit), None)
        if part is None:
            parts.append(part := [[], 0.0])
        part[0] += args
        part[1] += seconds + 1
    print(f"{tree.name}: {len(files)} files in {len(parts)} parts", flush=True)
    more = ["-k", a.k] if a.k else []
    with ThreadPoolExecutor(4) as pool:
        ends = list(pool.map(lambda p: run(tree, [*more, *p[0]]), parts))
    merged = {n: r for found, _ in ends for n, r in found.items()}
    for (found, said), part in zip(ends, parts):
        if said:
            print(f"A PART GAVE NO WHOLE ANSWER ({part[0][:3]}…): {said}")
    counts = {k: sum(r[0] == k for r in merged.values()) for k in ("passed", "failure", "error", "skipped")}
    print(f"merged: {counts}; -m 'not slow' left the slow ones out: run them with `{SLOT} quiet`")
    if not a.tests:
        TIMES.write_text(json.dumps({**times, **{n: r[1] for n, r in merged.items()}}, indent=0))
    bad = [n for n, r in merged.items() if r[0] in ("failure", "error")]
    if bad and not a.no_compare:
        main_tree = overlaid("origin/main", a.tests) if a.tests else build("origin/main")
        here = [n for n in bad if (main_tree / n.split("::")[0]).exists()]
        with ThreadPoolExecutor(4) as pool:
            alone = list(pool.map(lambda n: run(tree, [n])[0].get(n), bad))
            base = dict(zip(here, pool.map(lambda n: run(main_tree, [n])[0].get(n), here)))
        for n, again in zip(bad, alone):
            theirs = base.get(n)
            print(f"FAILED {n}\n    alone: {again[0] if again else 'did not run'}; origin/main: "
                  f"{theirs[0] if theirs else 'has no such test'}\n    {merged[n][2]}")
    else:
        print("\n".join("FAILED " + n for n in bad))
    return 1 if bad or any(s for _, s in ends) else 0


if __name__ == "__main__":
    sys.exit(main())
