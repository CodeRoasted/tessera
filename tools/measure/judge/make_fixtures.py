#!/usr/bin/env python3
"""The judge's two small repositories, each written as one git bundle beside this file, in `fixtures/`. A Ledger commit
records a nonce, so a repository built again has other Ledger heads and other stamps: the bundles are committed, and
this script says only how they were made.

    python3 tools/measure/judge/make_fixtures.py [--out DIR]      (an interpreter that has pytest)

- `decisions`: the find fixture of the tests (`tests/support/finding.py`) with its grown documents committed: a
  local-mode repository of two Directory registries and two File registries, one Entry retired.
- `rows`: a repository with a remote whose entries are nearly all rows: a Global registry of names with aliases, a
  File registry of heading rows, one of table rows keyed by id whose file ends its lines in CR LF, one of table rows
  keyed by text, and one Directory registry whose items carry labels. Its words are drawn with a fixed seed; some
  hold accents, a code span, an escaped pipe or a byte that is no UTF-8."""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]

from support.finding import finding_repo, grown_documents
from support.world import World, write_lf

VOCABULARY = """cache queue retry schema ledger index shard replay window budget tenant export ingest rollout quota mirror
cursor lease epoch digest witness floor projection seal frame channel packet valve pump gauge turbine bearing coolant
résumé naïve Übergabe façade 東京 Ledger CACHE Retry-After read_ahead write-through x86 v2.1 a an of""".split()
CONFIGURATION = """\
schema = 15

[project]
name = "plant"

[allocator]
remote = "origin"

[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/glossary.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[registries.tasks]
prefix = "TK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.tasks.shape]
headings = "open"

[[registries.tasks.shape.fields]]
name = "Owner"
value = "enum"
values = ["north", "south"]
required = false

[registries.assets]
prefix = "AS"
title = "Assets"
counter_start = 1

[registries.assets.storage]
kind = "file"
path = "docs/assets.md"

[registries.assets.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Asset"

[registries.risks]
prefix = "RISK"
title = "Risks"
counter_start = 1

[registries.risks.storage]
kind = "file"
path = "docs/risks.md"

[registries.risks.rows]
on = "table"
column = "Risk"
key = "text"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.specs.document]
kind = "markdown"

[[registries.specs.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[[registries.specs.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
scope = "parent"

[mcp]
clients = ["claude-code"]
"""
NAMES = (("Ledger", ("the book", "register")), ("Heat pump", ("pump",)), ("Set point", ()), ("Cold start", ("cold",)),
         ("Façade", ()), ("Shard", ("partition",)))
RISKS = ("A pump runs dry", "The ledger forks", "A gauge reads high", "A window closes early", "The façade leaks")
TASKS, ASSETS, SPECS = 40, 24, 6


def tessr(world: World, clone: Path, *argv: str) -> None:
    ran = world.tessr(clone, *argv)
    if ran.code != 0:
        sys.exit(f"tessr {' '.join(argv)}: exit {ran.code}\n{ran.out}{ran.err}")


def sentence(draw: random.Random, low: int, high: int) -> str:
    return " ".join(draw.choice(VOCABULARY) for _ in range(draw.randint(low, high))) + "."


def tasks(draw: random.Random) -> str:
    out = ["# Tasks\n"]
    for n in range(1, TASKS + 1):
        out.append(f"## TK-{n} — Task {n} {draw.choice(VOCABULARY)}\n")
        if n % 3:
            out.append(f"**Owner:** {draw.choice(('north', 'south'))}\n")
        for _ in range(draw.randint(1, 4)):
            out.append(sentence(draw, 5, 60) + "\n")
        if n % 4 == 0:
            out.append(f"It waits for TK-{draw.randint(1, n)} and `code_{n}()`, see AS-{draw.randint(1, ASSETS)}"
                       f" and the Ledger.\n")
        if n % 5 == 0:
            out.append(f"### Steps\n\n- first {sentence(draw, 3, 9)}\n- then SPEC-{draw.randint(1, SPECS)}.1\n")
    return "\n".join(out)


def assets(draw: random.Random) -> bytes:
    rows = ["# Assets", "", "| Id | Asset | Note |", "|:---|---|---:|"]
    rows += [f"| AS-{n} | Asset {n} {draw.choice(VOCABULARY)} | {sentence(draw, 3, 25)} a \\| b |"
             for n in range(1, ASSETS + 1)]
    text = "\r\n".join(rows).encode() + b"\r\n"
    return text.replace(b"| Asset 7 ", b"| Asset 7 \xff\xfe ")


def spec(draw: random.Random, n: int) -> str:
    return (f"# SPEC-{n:03} — Specification {n}\n\n{sentence(draw, 4, 12)}\n\n## 1. Scope\n\n{sentence(draw, 20, 80)}\n\n"
            f"- D1. {sentence(draw, 5, 20)}\n- D2. see TK-{draw.randint(1, TASKS)} and Heat pump\n\n"
            f"## 2. Limits\n\n{sentence(draw, 20, 80)}\n\n### 2.1. Heat\n\n{sentence(draw, 5, 30)}\n")


def rows(world: World) -> Path:
    draw = random.Random(20261222)
    remote = world.bare("plant.git")
    seed = world.repo("plant")
    write = {"docs/glossary.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n",
             "docs/tasks.md": "# Tasks\n", "docs/assets.md": "# Assets\n\n| Id | Asset | Note |\n|:---|---|---:|\n",
             "docs/risks.md": "# Risks\n\n| Risk | Answer |\n|---|---|\n",
             "README.md": "The plant. It keeps TK-1 open; the Ledger is its book.\n"}
    world.write_config(seed, CONFIGURATION, remote=None)
    for path, text in write.items():
        (seed / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / path, text)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "-u", "origin", "main")
    world.record_default(seed, remote)
    tessr(world, seed, "setup", "converge")
    for name, aliases in NAMES:
        tessr(world, seed, "mint", "lexicon", name, *(word for alias in aliases for word in ("--alias", alias)))
    for key, titles in (("tasks", [f"Task {n}" for n in range(1, TASKS + 1)]),
                        ("assets", [f"Asset {n}" for n in range(1, ASSETS + 1)]), ("risks", RISKS),
                        ("specs", [f"Specification {n}" for n in range(1, SPECS + 1)])):
        for title in titles:
            tessr(world, seed, "mint", key, title)
    write_lf(seed / "docs/tasks.md", tasks(draw))
    (seed / "docs/assets.md").write_bytes(assets(draw))
    for path in sorted((seed / "docs/specs").glob("*.md")):
        write_lf(path, spec(draw, int(path.name.split("-")[1])))
    risk = (seed / "docs/risks.md").read_text("utf-8").split("\n")
    write_lf(seed / "docs/risks.md", "\n".join(
        line.rstrip(" |") + f" | {sentence(draw, 4, 15)} |" if line.startswith("| ") and "Risk" not in line else line
        for line in risk))
    world.commit_all(seed, "the text")
    world.git(seed, "push", "-q", "origin", "main")
    return remote


def decisions(world: World) -> Path:
    repo = finding_repo(world)
    for path, text in grown_documents().items():
        write_lf(repo / path, text)
    world.commit_all(repo, "the grown documents")
    return repo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=HERE / "fixtures")
    out = parser.parse_args().out.resolve()
    os.environ.update(GIT_AUTHOR_DATE="2026-12-01T00:00:00Z", GIT_COMMITTER_DATE="2026-12-01T00:00:00Z")
    for name, build in (("decisions", decisions), ("rows", rows)):
        with tempfile.TemporaryDirectory() as scratch:
            world = World(Path(scratch))
            try:
                built = build(world)
                subprocess.run(["git", "bundle", "create", "-q", str(out / f"{name}.bundle"), "--all"], cwd=built,
                               check=True)
            finally:
                world.stop_all()
        print(f"{name}: {(out / f'{name}.bundle').stat().st_size} bytes")


if __name__ == "__main__":
    main()
