#!/usr/bin/env python3
"""Whether two tessr builds answer `check`, `brief`, `resolve` and `status` byte for byte alike on one clone, through the
CLI and the engine: for each build, `check --json`, `check` (text), `brief <address> --json`, `resolve <address>
--json` and `status --json` on the clone as it is, then, with `findings_fixture.py`'s `--lines` lines
appended, `check --json`, `check --changed --json` and `check` (text); the fixture is restored after each build. Each
output is written to `<out>/<build>-<case>` and its exit code recorded; then every case of the two builds is compared,
one line each: `IDENTICAL <case> <bytes> bytes sha256 <prefix>` or `DIFFER <case>`. It exits 1 when any case differs.

    python3 tools/measure/check_output_identity.py <clone> --before-src <tessr/src> --after-src <tessr/src> \
        --out <directory> [--lines 3000] [--address ADR-24.2]

The engine of the build that answers last is stopped at the end. A build's engine replaces the other's on its first
request (UG-21.1), so the two builds never share one."""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import findings_fixture

CLEAN = (("full.json", ("check", "--json")), ("full.txt", ("check",)))
READS = (("brief.json", ("brief", "{address}", "--json")), ("resolve.json", ("resolve", "{address}", "--json")),
         ("status.json", ("status", "--json")))
"""The reads besides `check` (ADR-29), each of the address `--address` names where it takes one."""
FIXTURE = (("findings.json", ("check", "--json")), ("findings-changed.json", ("check", "--changed", "--json")),
           ("findings.txt", ("check",)))


def tessr(clone: Path, src: Path, argv: tuple[str, ...]) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(src), "NO_COLOR": "1"}
    return subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=clone, env=env, capture_output=True)


def answer(clone: Path, src: Path, build: str, out: Path, cases: tuple[tuple[str, tuple[str, ...]], ...]) -> None:
    for case, argv in cases:
        result = tessr(clone, src, argv)
        (out / f"{build}-{case}").write_bytes(result.stdout + result.stderr)
        print(f"{build} {case}: exit {result.returncode}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clone", type=Path)
    parser.add_argument("--before-src", type=Path, required=True)
    parser.add_argument("--after-src", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--lines", type=int, default=3000)
    parser.add_argument("--address", default="ADR-24.2", help="the address brief and resolve ask")
    args = parser.parse_args()
    clean = CLEAN + tuple((case, tuple(word.format(address=args.address) for word in argv)) for case, argv in READS)
    clone = args.clone.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    builds = (("before", args.before_src.resolve()), ("after", args.after_src.resolve()))
    for build, src in builds:
        answer(clone, src, build, args.out, clean)
        findings_fixture.append(clone, args.lines)
        try:
            answer(clone, src, build, args.out, FIXTURE)
        finally:
            findings_fixture.restore(clone)
    tessr(clone, builds[-1][1], ("system", "engine", "stop"))
    differ = False
    for case, _ in clean + FIXTURE:
        before, after = ((args.out / f"{build}-{case}").read_bytes() for build, _ in builds)
        if before == after:
            print(f"IDENTICAL {case} {len(after)} bytes sha256 {hashlib.sha256(after).hexdigest()[:16]}")
        else:
            differ = True
            print(f"DIFFER {case}")
    sys.exit(1 if differ else 0)


if __name__ == "__main__":
    main()
