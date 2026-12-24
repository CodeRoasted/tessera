"""Plants faults, one at a time, in a private copy of the tree, and says whether the tests named for each go red.

usage: python3 tools/mutation/plant.py --copy DIR FAULTS.jsonl [--out RESULTS.jsonl] [--limit SECONDS] [--green]

DIR is a private copy: a detached worktree or a clone that nobody else uses. Each line of FAULTS.jsonl is an object:

    {"id": "AC-39 missing row", "file": "src/tessr/registries/adoption.py", "old": "if row is None:",
     "new": "if False:", "line": 448, "tests": ["tests/registries/test_adoption.py::test_x"]}

`old` is text of the file, and it must stand there once; when it stands more than once, `line`, the 1-based line its
first character is on, picks one. Several edits are one fault when `edits`, a list of {file, old, new, line}, stands in
their place. `id` is free text.

For each fault it writes one object: the fault's `id`, its `edits`, `tests`, `verdict`, `red` (the tests that failed)
and `line` (the first line of the first failure). The verdict is `red`, `survived`, `not green` (with --green: a test
fails before the fault is planted), `timeout`, or `broken`: pytest ran no test, or the fault does not apply, so the
fault proves nothing. A fault that stops `tessr` from being imported reddens every test, and proves nothing either: it
is `broken` too, and so is one that does not parse. The copy is restored after each fault, whatever happened.

The verdict is about the tests named, never about the suite: `survived` says that these tests let the fault through.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


class NotApplied(Exception):
    pass


def edited(text: str, edit: dict) -> str:
    """The file's text with one edit made, or a refusal when the place is not exactly one."""
    old, places, at = edit["old"], [], -1
    while (at := text.find(old, at + 1)) >= 0:
        places.append(at)
    if "line" in edit and len(places) > 1:
        places = [place for place in places if text.count("\n", 0, place) + 1 == edit["line"]]
    if len(places) != 1:
        raise NotApplied(f"{edit['file']}: the text stands at {len(places)} places, not one: {old[:80]!r}")
    return text[:places[0]] + edit["new"] + text[places[0] + len(old):]


def pytest_run(copy: Path, tests: list[str], limit: float) -> tuple[int | str, str]:
    """pytest's exit code, or `timeout`, and what it printed. The run's scratch and its process group end with it."""
    scratch = tempfile.mkdtemp(prefix="plant-")
    proc = subprocess.Popen([sys.executable, "-m", "pytest", "-q", "--tb=short", "-rfE", "-p", "no:cacheprovider",
                             f"--basetemp={scratch}/t", *tests], cwd=copy, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=limit)
        code: int | str = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, code = proc.communicate()[0], "timeout"
    finally:
        ended(scratch)
        shutil.rmtree(scratch, ignore_errors=True)
    return code, out.decode("utf-8", "replace")


def ended(scratch: str) -> None:
    """Kills what a stopped run left behind: every process whose environment or command line names its scratch."""
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit() and int(entry.name) != os.getpid():
            try:
                if scratch.encode() in (entry / "environ").read_bytes() + (entry / "cmdline").read_bytes():
                    os.kill(int(entry.name), signal.SIGKILL)
            except OSError:
                pass


def judged(copy: Path, fault: dict, limit: float, green: bool) -> dict:
    edits = fault.get("edits") or [{key: fault[key] for key in ("file", "old", "new", "line") if key in fault}]
    result = {"id": fault.get("id"), "edits": edits, "tests": fault["tests"], "verdict": "broken", "red": [], "line": ""}
    if green:
        code, out = pytest_run(copy, fault["tests"], limit)
        if code != 0:
            return result | {"verdict": "not green", "line": out.strip().splitlines()[-1] if out.strip() else ""}
    kept: dict[Path, tuple[bytes, os.stat_result]] = {}
    try:
        for edit in edits:
            path = copy / edit["file"]
            kept.setdefault(path, (path.read_bytes(), path.stat()))
            text = edited(path.read_text("utf-8"), edit)
            if path.suffix == ".py":
                ast.parse(text)
            path.write_text(text, "utf-8", newline="")
            stamp = int(time.time()) + 5
            os.utime(path, (stamp, stamp))
        started = subprocess.run([sys.executable, "-c", "import tessr.doors.cli, tessr.engine.service"], cwd=copy,
                                 env={**os.environ, "PYTHONPATH": str(copy / "src")}, capture_output=True, text=True)
        if started.returncode != 0:
            said = started.stderr.strip().splitlines() or [f"the import ends with exit code {started.returncode}"]
            return result | {"line": said[-1]}
        code, out = pytest_run(copy, fault["tests"], limit)
    except (NotApplied, SyntaxError) as refused:
        return result | {"line": str(refused)}
    finally:
        for path, (data, stat) in kept.items():
            path.write_bytes(data)
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    red = re.findall(r"^(?:FAILED|ERROR) (\S+)", out, re.M)
    first = next((line[2:].strip() for line in out.splitlines() if line.startswith("E ")), "")
    verdict = {0: "survived", 1: "red", "timeout": "timeout"}.get(code, "broken")
    return result | {"verdict": verdict, "red": red, "line": first or (out.strip().splitlines() or [""])[-1][:300]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("faults", type=Path)
    parser.add_argument("--copy", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--limit", type=float, default=300)
    parser.add_argument("--green", action="store_true", help="run the tests on the copy as it stands first")
    args = parser.parse_args()
    copy = args.copy.resolve()
    if copy == Path(__file__).resolve().parents[2]:
        parser.error("--copy is the tree this tool stands in: give it a private copy")
    survived = 0
    for line in args.faults.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        result = judged(copy, json.loads(line), args.limit, args.green)
        survived += result["verdict"] != "red"
        print(f"{result['verdict']:<9} {result['id']}: {result['line'][:160]}", flush=True)
        if args.out:
            with args.out.open("a", encoding="utf-8") as out:
                out.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
