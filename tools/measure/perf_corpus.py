#!/usr/bin/env python3
"""The seeded corpus generator of the performance audit of 2026-10-28 (its `gen_corpus.py`), ported to
the package's public entry point: one registry of numbered Markdown decisions, a deep first-parent history built
with `git fast-import`, a local bare remote, and the ledger converged by `python -m tessr setup converge --new-ledger adr`.

    python3 tools/measure/perf_corpus.py <target dir> --docs 1000 --commits 1000 --seed 2 [--src <tessr/src>]
    python3 tools/measure/perf_corpus.py <target dir> --docs 5000 --commits 5000 --seed 1 [--src <tessr/src>]

`--src` is the package source the convergence runs (default: this repository's `src`). The git history is a
function of the arguments alone, so a seed gives the same commits as the audit's generator: the same head commit,
the same documents, the same citations (10 969 written at 1 000 documents, seed 2; 54 193 at 5 000, seed 1).

Shape (deterministic for a seed):
- registry `adr`, prefix `ADR`, directory `docs/adr`, template `{PREFIX}-{n}-{title}.md`, heading labels
  `## 1. Context`, `## 2. Decision`, `## 3. Consequences` (shape `number`, required), so a section address is
  `ADR-<n>.<k>`;
- commit 1 holds the configuration and the first tenth of the documents; every later commit adds one
  document (until the count is reached) and appends one sentence to 1 to 3 existing documents, chosen with a
  heavy head (rank weights 1/rank over a shuffled order), so some files carry hundreds of revisions;
- every citation names a document that exists at the commit that writes it, and a section citation names
  a section every document has, so `check` is green at every tip;
- about 10 citations per document body, 40 % of them with a section segment.

Prints a JSON summary: documents, citations (counted as tessr counts them: tokens outside code), commits,
and the share of citations with a section segment."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

WORDS = ("cache", "queue", "retry", "schema", "auth", "ledger", "index", "shard", "replay", "window", "budget",
         "tenant", "export", "ingest", "rollout", "flag", "quota", "mirror", "cursor", "lease", "epoch", "digest",
         "witness", "floor", "projection", "rooting", "seal", "frame", "channel", "packet")
REGISTRIES = """schema = 14

[project]
name = "perf-corpus"

[allocator]
remote = "origin"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}-{title}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
SECTIONS = ("Context", "Decision", "Consequences")
ENV = {"GIT_AUTHOR_NAME": "Corpus Author", "GIT_AUTHOR_EMAIL": "corpus@example.invalid",
       "GIT_COMMITTER_NAME": "Corpus Author", "GIT_COMMITTER_EMAIL": "corpus@example.invalid",
       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "LANG": "C.UTF-8",
       "PATH": os.environ["PATH"] if os.name == "nt" else "/usr/bin:/bin",
       **{name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "PATHEXT", "COMSPEC")
          if name in os.environ}}


class Corpus:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.titles: dict[int, str] = {}
        self.bodies: dict[int, list[str]] = {}
        self.order: list[int] = []
        self.citations = 0
        self.sectioned = 0

    def slug(self, number: int) -> str:
        words = [self.rng.choice(WORDS) for _ in range(3)]
        self.titles[number] = " ".join(word.capitalize() if index == 0 else word for index, word in enumerate(words))
        return "-".join(words)

    def path(self, number: int) -> str:
        return f"docs/adr/ADR-{number}-{self.slug_of[number]}.md"

    def cite(self, existing: int) -> str:
        target = self.rng.randint(1, existing)
        self.citations += 1
        if self.rng.random() < 0.4:
            self.sectioned += 1
            return f"ADR-{target}.{self.rng.randint(1, 3)}"
        return f"ADR-{target}"

    def sentence(self, existing: int, cites: int) -> str:
        words = " ".join(self.rng.choice(WORDS) for _ in range(self.rng.randint(6, 14)))
        refs = ", ".join(self.cite(existing) for _ in range(cites))
        return f"The {words} follows {refs}."

    def new_document(self, number: int, existing: int) -> list[str]:
        lines = [f"# ADR-{number} — {self.titles[number]}", ""]
        for index, section in enumerate(SECTIONS, start=1):
            lines += [f"## {index}. {section}", ""]
            for _ in range(self.rng.randint(1, 3)):
                lines.append(self.sentence(existing, self.rng.randint(0, 3)))
                lines.append("")
        return lines


def fast_import(target: Path, docs: int, commits: int, seed: int) -> Corpus:
    corpus = Corpus(seed)
    corpus.slug_of = {number: corpus.slug(number) for number in range(1, docs + 1)}
    first = max(1, docs // 10)
    stream: list[bytes] = []
    stamp = 1700000000

    def blob(path: str, text: str) -> bytes:
        data = text.encode("utf-8")
        return f"M 100644 inline {path}\ndata {len(data)}\n".encode("utf-8") + data + b"\n"

    def commit(message: str, index: int, blobs: list[bytes]) -> None:
        stream.append((f"commit refs/heads/main\nmark :{index}\n"
                       f"committer Corpus Author <corpus@example.invalid> {stamp + index * 60} +0000\n"
                       f"data {len(message.encode())}\n{message}\n").encode("utf-8"))
        stream.extend(blobs)

    blobs = [blob(".tessera/registries.toml", REGISTRIES), blob(".gitignore", "")]
    existing = 0
    for number in range(1, first + 1):
        existing = number
        corpus.bodies[number] = corpus.new_document(number, existing)
        blobs.append(blob(corpus.path(number), "\n".join(corpus.bodies[number]) + "\n"))
        corpus.order.append(number)
    commit(f"initial: configuration and {first} decisions", 1, blobs)
    remaining = docs - first
    ranked = list(range(1, docs + 1))
    random.Random(seed + 1).shuffle(ranked)
    weights = [1.0 / (rank + 1) for rank in range(docs)]
    for index in range(2, commits + 1):
        blobs = []
        left = commits - index + 1
        if remaining > 0 and (remaining >= left or corpus.rng.random() < remaining / left):
            number = existing + 1
            existing = number
            remaining -= 1
            corpus.bodies[number] = corpus.new_document(number, existing)
            blobs.append(blob(corpus.path(number), "\n".join(corpus.bodies[number]) + "\n"))
            corpus.order.append(number)
        population = [number for number in ranked if number <= existing]
        head_weights = [weights[rank] for rank, number in enumerate(ranked) if number <= existing]
        edited = set(corpus.rng.choices(population, weights=head_weights, k=corpus.rng.randint(1, 3)))
        for number in sorted(edited):
            body = corpus.bodies[number]
            body.append(corpus.sentence(existing, 1))
            body.append("")
            blobs.append(blob(corpus.path(number), "\n".join(body) + "\n"))
        commit(f"commit {index}: edit {len(edited)} decision(s)", index, blobs)
    stream.append(b"done\n")
    payload = b"".join(stream)
    subprocess.run(["git", "init", "-q", "-b", "main", str(target)], check=True, env=ENV)
    subprocess.run(["git", "-C", str(target), "fast-import", "--quiet", "--done"], input=payload, check=True, env=ENV)
    subprocess.run(["git", "-C", str(target), "checkout", "-q", "main"], check=True, env=ENV)
    return corpus


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    parser.add_argument("--docs", type=int, default=5000)
    parser.add_argument("--commits", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--src", type=Path, default=Path(__file__).resolve().parents[2] / "src")
    args = parser.parse_args()
    target = args.target.resolve()
    if target.exists():
        sys.exit(f"{target} exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    corpus = fast_import(target, args.docs, args.commits, args.seed)
    origin = target.parent / (target.name + "-origin.git")
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True, env=ENV)
    subprocess.run(["git", "-C", str(target), "remote", "add", "origin", str(origin)], check=True, env=ENV)
    subprocess.run(["git", "-C", str(target), "push", "-q", "-u", "origin", "main"], check=True, env=ENV)
    subprocess.run(["git", "-C", str(target), "remote", "set-head", "origin", "--auto"], check=True, env=ENV,
                   stdout=subprocess.DEVNULL)
    env = {**ENV, "PYTHONPATH": str(args.src.resolve()), "HOME": str(target.parent)}
    # The corpus commits its configuration, then documents numbered by hand, before any convergence: the first install
    # ADR-2.2 names, whose Ledger `--new-ledger` creates.
    converge = subprocess.run([sys.executable, "-m", "tessr", "setup", "converge", "--new-ledger", "adr", "--json"],
                              cwd=target, env=env, capture_output=True, text=True)
    subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=target, env=env, capture_output=True)
    if converge.returncode != 0:
        sys.exit(f"converge failed: {converge.stdout}{converge.stderr}")
    tracked = subprocess.run(["git", "-C", str(target), "ls-files"], capture_output=True, text=True, env=ENV).stdout
    count = subprocess.run(["git", "-C", str(target), "rev-list", "--count", "HEAD"], capture_output=True, text=True,
                           env=ENV).stdout.strip()
    tokens = 0
    for line in tracked.splitlines():
        if line.startswith("docs/adr/"):
            tokens += len(re.findall(r"(?<![\w-])ADR-\d+(?:\.\d+)?(?![\w-])", (target / line).read_text("utf-8")))
    print(json.dumps({"target": str(target), "origin": str(origin), "seed": args.seed, "documents": len(corpus.order),
                      "commits": int(count), "citation_tokens_including_declarations": tokens,
                      "citations_written": corpus.citations, "with_section_segment": corpus.sectioned,
                      "head": subprocess.run(["git", "-C", str(target), "rev-parse", "HEAD"], capture_output=True,
                                             text=True, env=ENV).stdout.strip()}, indent=1))


if __name__ == "__main__":
    main()
