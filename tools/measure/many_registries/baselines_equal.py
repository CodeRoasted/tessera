#!/usr/bin/env python3
"""Whether two builds give one baseline for every registry at every commit asked, in process: for each repository, at
the commits of the default branch's first parents that change the configuration, their first parents, and the tip, for
every key any version declares and one that none does. With `--time`, one line per repository gives each build's time to
find every baseline of the tip, first and again, and the bytes its memo holds after the first (`tracemalloc`).

    python3 baselines_equal.py <src before> <src after> <repository>... [--time]

Each build answers in a process of its own. Exits 1 when an answer differs."""

from __future__ import annotations

import json
import subprocess
import sys

ASK = r"""
import json, subprocess, sys, time, tomllib, tracemalloc
sys.path.insert(0, sys.argv[1])
from tessr.citations import rollout
from tessr.foundation import gitio
from pathlib import Path
repository, timed = Path(sys.argv[2]), sys.argv[3] == "time"
git = gitio.Git(repository)
def ask(*argv): return subprocess.run(["git", "-C", str(repository), *argv], capture_output=True, check=True).stdout.decode()
tip = ask("rev-parse", "origin/main").strip()
changed = ask("log", "--first-parent", "--format=%H", tip, "--", ".tessera/registries.toml").split()
keys, texts = {"absent"}, {}
for commit in changed:
    try: keys |= set(tomllib.loads(ask("show", commit + ":.tessera/registries.toml")).get("registries", {}))
    except tomllib.TOMLDecodeError: pass
def answers(commit): return gitio.serve(lambda: {key: rollout._baseline(git, commit, key) for key in sorted(keys)})
if timed:
    out = []
    tracemalloc.start(); answers(tip); held = tracemalloc.take_snapshot(); tracemalloc.stop()
    memo = getattr(rollout, "_baselines", None)
    def deep(value, seen):
        if id(value) in seen: return 0
        seen.add(id(value)); size = sys.getsizeof(value)
        if isinstance(value, dict): size += sum(deep(k, seen) + deep(v, seen) for k, v in value.items())
        elif isinstance(value, (tuple, set, frozenset, list)): size += sum(deep(v, seen) for v in value)
        elif hasattr(value, "__dict__"): size += deep(vars(value), seen)
        return size
    size = deep(memo, set()) if memo is not None else 0
    if memo is not None: memo.clear()
    for _ in range(2):
        start = time.perf_counter(); answers(tip); out.append(round(time.perf_counter() - start, 4))
    print(json.dumps({"first_s": out[0], "again_s": out[1], "memo_bytes": size}))
else:
    asked = [tip, *changed, *(p for c in changed for p in ask("rev-parse", c + "^@").split()[:1])]
    print(json.dumps({commit: answers(commit) for commit in dict.fromkeys(asked)}, sort_keys=True))
"""


def main() -> None:
    timed = "--time" in sys.argv
    before, after, *repositories = [word for word in sys.argv[1:] if word != "--time"]
    code = 0
    for repository in repositories:
        out = [subprocess.run([sys.executable, "-c", ASK, src, repository, "time" if timed else "ask"],
                              capture_output=True, check=True, text=True).stdout for src in (before, after)]
        if timed:
            print(repository, *(answer.strip() for answer in out))
            continue
        read = json.loads(out[0])
        asked = sum(len(answers) for answers in read.values())
        kinds = {"tree": 0, "itself": 0, "older": 0}
        for commit, answers in read.items():
            for found in answers.values():
                kinds["tree" if found == "tree" else "itself" if found == commit else "older"] += 1
        same = out[0] == out[1]
        code |= not same
        print("IDENTICAL" if same else "DIFFER", repository, f"{asked} answers at {len(read)} commits", kinds)
    sys.exit(code)


if __name__ == "__main__":
    main()
