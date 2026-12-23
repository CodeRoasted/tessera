#!/usr/bin/env python3
"""A synthetic repository of many registries under `shape.enforce = "new"`, with a history, a local bare remote, its
Ledgers and the commit hook. Nothing outside `<target>` and `<target>-origin.git` is written.

    python3 generate.py <target> --registries 65 [--commits 300] [--config-steps 16] [--docs 4] [--seed 1] [--src <src>]

The git history is a function of the arguments alone. Its shape:
- the root commit declares the first registries; the others arrive over the first half of the configuration steps;
  each step is one commit of the default branch's first parents that changes `.tessera/registries.toml`;
- each registry takes one of six ways to `enforce = "new"` (`WAYS`), so every branch of `rollout.baseline` is taken;
- every tenth commit is a merge of a one-commit branch, the configuration steps among them; one commit holds a
  configuration that does not parse, repaired by the next one, before any shape is declared;
- each registry is a directory of `--docs` documents, the first half committed with the registry and holding no
  `Owner` field (the shape requires it), the rest written after the last configuration step, holding it;
- every other commit appends one sentence, holding one citation, to one or two documents.

Prints one JSON line."""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
from pathlib import Path

WAYS = ("adopted", "later", "later", "again", "caps", "redeclared")
"""adopted: declared under "new" in one commit (B is A_K). later: the shape set by a later step. caps: the same, with a
`max_bytes`. again: "new", then "all", then "new". redeclared: declared under "new", removed, declared again."""
ENV = {"GIT_AUTHOR_NAME": "Many", "GIT_AUTHOR_EMAIL": "many@example.invalid", "GIT_COMMITTER_NAME": "Many",
       "GIT_COMMITTER_EMAIL": "many@example.invalid", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
       "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"}
HEAD = """schema = 15

[project]
name = "many"

[allocator]
remote = "origin"
"""
WORDS = "cache queue retry schema auth index shard replay window budget tenant export ingest flag quota".split()


def prefix(k: int) -> str:
    return "R" + "".join(chr(65 + k // 26 ** p % 26) for p in (2, 1, 0))


def declaration(k: int, title: str, enforce: str | None, cap: bool) -> str:
    text = (f'\n[registries.r{k:03}]\nprefix = "{prefix(k)}"\ntitle = "{title}"\ncounter_start = 1\n\n'
            f'[registries.r{k:03}.storage]\nkind = "directory"\npath = "docs/r{k:03}"\n'
            'file_name = "{PREFIX}-{n}-{title}.md"\n')
    if enforce:
        text += (f'\n[registries.r{k:03}.shape]\nenforce = "{enforce}"\n' + ("max_bytes = 900\n" if cap else "")
                 + f'\n[[registries.r{k:03}.shape.fields]]\nname = "Owner"\n')
    return text


def configurations(count: int, steps: int) -> list[bytes]:
    """The configuration of each step, the root's first."""
    grow = max(1, steps // 2)
    out = []
    for step in range(steps):
        text = HEAD
        for k in range(count):
            way = WAYS[k % len(WAYS)]
            born = 0 if count < 6 else k * grow // count
            turned = born if way in ("adopted", "redeclared") else born + 2 + k % 3
            if step < born or way == "redeclared" and step == born + 2:
                continue
            enforce = None if step < turned else "all" if way == "again" and step == turned + 1 else "new"
            # A title that some steps edit keeps two steps from being equal.
            text += declaration(k, f"Registry {k}, edition {step}" if k == step % count else f"Registry {k}", enforce,
                                way == "caps")
        out.append(text.encode())
    return out


def build(target: Path, count: int, commits: int, steps: int, docs: int, seed: int) -> None:
    rng = random.Random(seed)
    stream: list[bytes] = []
    marks = [0]
    held: dict[str, str] = {}
    cited: list[str] = []

    def commit(parents: list[int], files: dict[str, bytes], message: str) -> int:
        marks[0] += 1
        mark = marks[0]
        stream.append((f"commit refs/heads/main\nmark :{mark}\ncommitter Many <many@example.invalid> "
                       f"{1700000000 + mark * 600} +0000\ndata {len(message)}\n{message}\n").encode())
        for word, parent in zip(("from", "merge"), parents):
            stream.append(f"{word} :{parent}\n".encode())
        for path, data in files.items():
            stream.append(f"M 100644 inline {path}\ndata {len(data)}\n".encode() + data + b"\n")
        return mark

    def document(k: int, n: int, owned: bool) -> dict[str, bytes]:
        path = f"docs/r{k:03}/{prefix(k)}-{n}-{rng.choice(WORDS)}-{rng.choice(WORDS)}.md"
        body = " ".join(rng.choice(WORDS) for _ in range(40))
        held[path] = (f"# {prefix(k)}-{n} — Entry {n}\n\n" + ("**Owner:** someone\n\n" if owned else "")
                      + f"## Context\n\n{body}.\n\n## Decision\n\n{body}.\n")
        cited.append(f"{prefix(k)}-{n}")
        return {path: held[path].encode()}

    def edit() -> dict[str, bytes]:
        out = {}
        for path in rng.sample(sorted(held), min(len(held), rng.randint(1, 2))):
            held[path] += f"\nThe {rng.choice(WORDS)} follows {rng.choice(cited)}.\n"
            out[path] = held[path].encode()
        return out

    versions = configurations(count, steps)
    old = max(1, docs // 2)
    grow = max(1, steps // 2)
    last = commits - max(2, commits // 5)
    at = {1 + step * (last - 1) // max(1, steps - 1): step for step in range(steps)}
    born = {k: 0 if count < 6 else k * grow // count for k in range(count)}
    young = [(k, n) for k in range(count) for n in range(old + 1, docs + 1)]
    tip = 0
    for index in range(1, commits + 1):
        files: dict[str, bytes] = {}
        if index in at:
            step = at[index]
            files[".tessera/registries.toml"] = versions[step]
            if step == 0:
                files[".gitignore"] = b""
            for k in (k for k in range(count) if born[k] == step):
                for n in range(1, old + 1):
                    files |= document(k, n, False)
        elif index == 3:
            files[".tessera/registries.toml"] = versions[0] + b"\n[broken\n"
        elif index == 4:
            files[".tessera/registries.toml"] = versions[0]
        elif index > last:
            share = -(-len(young) // (commits - index + 1))
            taken, young = young[:share], young[share:]
            for k, n in taken:
                files |= document(k, n, True)
        files = files or edit()
        if index % 10 == 0 or index in at and at[index] % 3 == 2:
            side = commit([tip], files, f"side {index}")
            tip = commit([tip, side], files, f"merge {index}")
        else:
            tip = commit([tip] if tip else [], files, f"commit {index}")
    stream.append(b"done\n")
    subprocess.run(["git", "init", "-q", "-b", "main", str(target)], check=True, env=ENV)
    subprocess.run(["git", "-C", str(target), "fast-import", "--quiet", "--done"], input=b"".join(stream), check=True,
                   env=ENV)
    subprocess.run(["git", "-C", str(target), "checkout", "-q", "main"], check=True, env=ENV)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    parser.add_argument("--registries", type=int, required=True)
    parser.add_argument("--commits", type=int, default=300)
    parser.add_argument("--config-steps", type=int, default=16)
    parser.add_argument("--docs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--src", type=Path, default=Path(__file__).resolve().parents[3] / "src")
    args = parser.parse_args()
    target = args.target.resolve()
    if target.exists():
        sys.exit(f"{target} exists")
    if args.commits < args.config_steps * 4 + 10 or args.config_steps < 8:
        sys.exit("at least 8 configuration steps, and commits >= 4 * steps + 10")
    target.parent.mkdir(parents=True, exist_ok=True)
    build(target, args.registries, args.commits, args.config_steps, args.docs, args.seed)
    origin = target.parent / f"{target.name}-origin.git"

    def git(*argv: str) -> str:
        return subprocess.run(["git", "-C", str(target), *argv], check=True, env=ENV, capture_output=True,
                              text=True).stdout.strip()

    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True, env=ENV)
    git("remote", "add", "origin", str(origin))
    git("push", "-q", "-u", "origin", "main")
    git("remote", "set-head", "origin", "--auto")
    env = {**ENV, "PYTHONPATH": str(args.src.resolve()), "HOME": str(target.parent)}
    keys = [word for k in range(args.registries) for word in ("--new-ledger", f"r{k:03}")]
    for argv in (["setup", "converge", *keys], ["setup", "hooks"], ["system", "engine", "stop"]):
        done = subprocess.run([sys.executable, "-m", "tessr", *argv], cwd=target, env=env, capture_output=True, text=True)
        if done.returncode != 0:
            sys.exit(f"tessr {argv[:2]}: exit {done.returncode}\n{done.stdout[-3000:]}{done.stderr[-3000:]}")
    size = len(git("show", "HEAD:.tessera/registries.toml"))
    print(json.dumps({"target": str(target), "registries": args.registries, "seed": args.seed,
                      "commits": int(git("rev-list", "--count", "HEAD")),
                      "first_parents": int(git("rev-list", "--first-parent", "--count", "HEAD")),
                      "configuration_commits": len(git("log", "--first-parent", "--format=%h", "--",
                                                       ".tessera/registries.toml").split()),
                      "configuration_bytes": size, "documents": len(git("ls-files", "docs").splitlines()),
                      "head": git("rev-parse", "HEAD")}))


if __name__ == "__main__":
    main()
