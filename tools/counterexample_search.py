"""A counterexample search over `tessr`, on generated repositories: three properties, one generator, a printed seed.

    python3 tools/counterexample_search.py same-answer  --seed 1 --cases 200 --jobs 4
    python3 tools/counterexample_search.py same-verdict --seed 1 --cases 200 --jobs 4
    python3 tools/counterexample_search.py no-crash     --seed 1 --cases 200 --jobs 4
    python3 tools/counterexample_search.py replay <file.json> [--shrink]
    python3 tools/counterexample_search.py same-answer --plant hint|nodes      (the harness must then fail)
    python3 tools/counterexample_search.py same-verdict --plant verdict
    python3 tools/counterexample_search.py same-verdict --statements --configuration

- **same-answer**: an engine that has served earlier questions and seen edits answers as a fresh engine does on the
  same tree. The kept engine is one process for the whole case, its Derived index on the disk of the clone. A fresh
  engine is a process forked from a parent that never asked `tessr` anything, over an empty Derived index in a
  directory of its own. Both serve the request through `Engine.dispatch`, and the two answers are compared as
  canonical JSON. The engine's cost is no part of that JSON: it is a header.
- **same-verdict**: from a `HEAD` whose full check holds no finding, each finding of a full check after an edit comes
  from that edit; so where `check` refuses, `check --changed` refuses too (ADR-8.2, AC-74). And the errors of
  `--changed` are errors of the full check, and hold each of its errors located in a changed path.
- **no-crash**: over odd documents, `check`, `check --changed`, `brief`, `find`, `system hint` and `resolve`, run as the
  command line runs them, end within 10 s with no traceback and no `E-ENGINE-INTERNAL`.

A case is a list of steps that hold every byte they write, so a file of it replays without the generator:
`["write", path, text]`, `["rm", path]`, `["mv", from, to]`, `["git", argument, …]`, `["restart"]` (the kept engine
ended and started again over its index), `["mint", registry, title]` (by the kept engine), `["outside", registry,
title]` (by another clone, then fetched here), `["act", path, body]` (a command that writes, by the kept engine),
`["ask", method, path, body]`, `["judge", tree]`, `["cli", argument, …]`.
A text is written as UTF-8 with `surrogateescape`, no line end changed. A git step that git refuses changes nothing.

Everything lives in a temporary directory: a bare remote, two clones, a `HOME` of its own. Nothing here reads or
writes the repository that holds this file, but its `src/`."""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import multiprocessing
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import warnings
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
WAIT_SECONDS = 10.0
"""The longest a command may take in the no-crash property."""
STUCK_SECONDS = 120.0
"""What an engine's answer is waited for in the two other properties, before the case is reported as stuck."""

REGISTRIES = """\
schema = 15

[project]
name = "search"

[allocator]
remote = "origin"

[global]
key = "lexicon"
prefix = "LEXI"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[citations]
history = ["docs/history/**"]

[registries.adr]
prefix = "REC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.adr.shape]

[[registries.adr.shape.fields]]
name = "Status"
value = "enum"
values = ["proposed", "accepted"]
required = false

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "

[[registries.spec.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
scope = "parent"

[registries.rulings]
prefix = "JDG"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2

[[registries.rulings.shape.fields]]
name = "Informs"
cites = ["adr", "rulings"]
required = false

[registries.glossary]
prefix = "GLO"
title = "Glossary"
counter_start = 1

[registries.glossary.storage]
kind = "file"
path = "docs/glossary.md"

[registries.glossary.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Term"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
"""One Registry of each way of storing entries, the Global registry, and one path of history."""

LEXICON = "docs/lexicon.md"
MOVES, IGNORES = ".tessera/moves", ".tessera/ignore.toml"
NAMES = (("Ledger", ()), ("Cache", ("read cache",)), ("Node.js", ()), ("Derived index", ()), ("Engine", ()))
MINTS = (*(("adr", f"Decision {n}") for n in range(1, 7)), *(("spec", f"Spec {n}") for n in range(1, 4)),
         *(("rulings", f"Ruling {n}") for n in range(1, 5)), *(("glossary", f"Word {n}") for n in range(1, 4)),
         *(("notes", f"Note {n}") for n in range(1, 4)))
FREE = ("README.md", "docs/free.md", "docs/a b.md", "src/code.py", "docs/history/old.md")
"""The files no Registry holds: prose, a path with a space, code, history."""


# -- the sandbox ---------------------------------------------------------------------------------------------------

def sandbox(home: Path) -> None:
    """This process's environment as git and `tessr` read it: a `HOME` and a git configuration of its own."""
    home.mkdir(parents=True, exist_ok=True)
    config = home / ".gitconfig"
    config.write_text("[user]\n\tname = Search\n\temail = search@example.invalid\n[init]\n\tdefaultBranch = main\n"
                      "[protocol \"file\"]\n\tallow = always\n[advice]\n\tdetachedHead = false\n[gc]\n\tauto = 0\n")
    for name in list(os.environ):
        if name.startswith("GIT_") or name in ("XDG_CONFIG_HOME", "LOCALAPPDATA"):
            del os.environ[name]
    os.environ.update({"HOME": str(home), "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1",
                       "XDG_CACHE_HOME": str(home / ".cache"), "LANG": "C.UTF-8", "PYTHONUTF8": "1",
                       "TESSR_ENGINE_IDLE_SECONDS": "20", "PYTHONWARNINGS": "ignore", "PYTHONPATH": sys.path[0]})


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, timeout=60)
    if check and done.returncode:
        raise RuntimeError(f"git {args}: {done.stderr.decode('utf-8', 'replace')}")
    return done


def written(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8", "surrogateescape"))


def tessr(cwd: Path, *argv: str) -> dict[str, Any]:
    done = subprocess.run([sys.executable, "-m", "tessr", *argv, "--json"], cwd=cwd, capture_output=True)
    if done.returncode:
        raise RuntimeError(f"tessr {argv}: {done.stdout!r} {done.stderr!r}")
    return json.loads(done.stdout)


def template(root: Path) -> Path:
    """A bare remote, the clone under test (`here`) and another clone (`there`), under `root`: every number of `MINTS`
    and every name of `NAMES` granted by `tessr mint`, their documents committed and pushed, the check green."""
    root.mkdir(parents=True)
    remote, here = root / "remote.git", root / "here"
    from tessr.documents.anchors import markdown_anchors

    git(root, "init", "-q", "--bare", str(remote))
    git(root, "clone", "-q", str(remote), str(here))
    git(here, "checkout", "-q", "-b", "main")
    written(here / ".tessera/registries.toml", REGISTRIES)
    written(here / "docs/rulings.md", "# Rulings\n")
    written(here / "docs/glossary.md", "# Glossary\n\n| Id | Term | Meaning |\n|---|---|---|\n")
    written(here / LEXICON, "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n")
    git(here, "add", "-A")
    git(here, "commit", "-q", "-m", "configuration")
    git(here, "push", "-q", "-u", "origin", "main")
    git(here, "remote", "set-head", "origin", "main")
    tessr(here, "setup", "converge")
    for key, title in MINTS:
        tessr(here, "mint", key, title)
    for name, aliases in NAMES:
        tessr(here, "mint", "lexicon", name, *(word for alias in aliases for word in ("--alias", alias)))
    rng = random.Random(0)
    for path in sorted(here.glob("docs/adr/*.md")) + sorted(here.glob("docs/spec/*.md")):
        first = path.read_text().splitlines()[0]
        key = path.parent.name
        written(path, first + "\n\n" + sections(rng, key, clean=True))
    written(here / "README.md", "# Readme\n\nSee REC-1, SPEC-1 and JDG-1; the Ledger too.\n")
    written(here / "docs/free.md", "# Free\n\nIt cites REC-2, NOTE-1 and [the readme](../README.md).\n")
    written(here / "src/code.py", "".join(f"# line {n}\n" for n in range(1, 6)) + "# as REC-3.2 and SPEC-2.1 say\n")
    adr, notes, spec = (sorted((here / "docs" / key).glob("*.md")) for key in ("adr", "notes", "spec"))
    linked = [path.relative_to(here / "docs").as_posix() for path in (*adr[:4], notes[0], spec[0])]
    written(here / "docs/links.md", "# Links\n\n" + "".join(
        f"- [{number}]({path}) and [{number}]({path}#{markdown_anchors((here / 'docs' / path).read_bytes())[-1]})\n"
        for number, path in enumerate(linked)) + "- [code](../src/code.py#L4), [all](adr/), [rows](rulings.md),\n"
        f"  the Ledger, a Cache, JDG-1, JDG-3, GLO-1, {', '.join(f'REC-{n}.{label}' for n in range(1, 6) for label in (1, 2))},\n"
        "  SPEC-1.2, SPEC-3.1, NOTE-2.\n")
    git(here, "add", "-A")
    git(here, "commit", "-q", "-m", "documents")
    git(here, "push", "-q", "origin", "main")
    tessr(here, "retire", "REC-6", "--by", "REC-5", "--now")
    git(root, "clone", "-q", str(remote), str(root / "there"))
    for clone in (here, root / "there"):
        tessr(clone, "system", "fetch")
        subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=clone, capture_output=True)
        for name in ("index", "engine.json", "engine.lock"):
            left = clone / ".git/tessera" / name
            shutil.rmtree(left) if left.is_dir() else left.unlink(missing_ok=True)
    return root


def copied(source: Path, target: Path) -> Path:
    """`source`, a template, copied to `target`, its clones' remote the copy's own."""
    shutil.copytree(source, target, symlinks=True)
    for clone in ("here", "there"):
        git(target / clone, "remote", "set-url", "origin", str(target / "remote.git"))
        git(target / clone, "update-index", "-q", "--refresh", check=False)
    return target


# -- the generated text --------------------------------------------------------------------------------------------

WORDS = ("cache ledger engine index read write push refused entry number title rename stale key digest path fork "
         "anchor grant clone remote branch hook verdict section").split()
IDS = ([f"REC-{n}" for n in range(1, 9)] + [f"SPEC-{n}" for n in range(1, 5)] + [f"JDG-{n}" for n in range(1, 6)]
       + [f"GLO-{n}" for n in range(1, 5)] + [f"NOTE-{n}" for n in range(1, 5)] + [f"LEXI-{n}" for n in range(1, 7)])
CLEAN_IDS = [f"REC-{n}" for n in range(1, 6)] + [f"SPEC-{n}" for n in range(1, 4)] + ["JDG-1", "JDG-2", "NOTE-1"]
SPOKEN = ("the Ledger", "Cache", "the read cache", "Node.js", "Derived index", "Engine", "the ledger")


def sentence(rng: random.Random, clean: bool = False) -> str:
    words = [rng.choice(WORDS) for _ in range(rng.randint(3, 9))]
    for _ in range(rng.choice((0, 0, 1, 1, 2))):
        entry = rng.choice(CLEAN_IDS if clean else IDS)
        if entry.startswith(("REC", "SPEC")) and rng.random() < 0.5:
            entry += "." + rng.choice(("1", "2") if clean else ("1", "2", "2.1", "3", "9"))
        words.insert(rng.randrange(len(words) + 1), rng.choice((entry, entry, entry, f"({entry})", f"`{entry}`")))
    if rng.random() < 0.3:
        words.insert(rng.randrange(len(words) + 1), rng.choice(SPOKEN[:-1]))
    if rng.random() < 0.15 and not clean:
        words.append(rng.choice(("[l](../free.md)", "[l](../adr/REC-1.md)", "[l](../adr/REC-2.md#2-two)",
                                 "[l](../rulings.md#rul-1)", "[l](gone.md)", "[l](../../README.md)", "[l](<../a b.md>)",
                                 "<REC-1>", "[[REC-1]]", "https://x.test/REC-1")))
    return (" ".join(words)).capitalize().replace("Rec-", "REC-").replace("rec-", "REC-") + "."


def sections(rng: random.Random, key: str, clean: bool = False) -> str:
    """The body of an entry of `key`: its numbered headings, their text, for `spec` items too."""
    dot = "." if key == "adr" else ""
    parts = []
    if key == "adr" and rng.random() < 0.5:
        parts.append(f"**Status:** {rng.choice(('proposed', 'accepted') if clean else ('proposed', 'accepted', 'done'))}\n")
    labels = [("##", "1"), ("##", "2"), ("###", "2.1")] + ([("##", "3")] if rng.random() < 0.5 else [])
    if not clean and rng.random() < 0.2:
        rng.shuffle(labels)
    if not clean and rng.random() < 0.2:
        labels.pop(rng.randrange(len(labels)))
    for marks, label in labels:
        parts.append(f"{marks} {label}{dot} {rng.choice(WORDS).capitalize()} {rng.choice(WORDS)}\n")
        parts.append("".join(sentence(rng, clean) + "\n" for _ in range(rng.randint(1, 3))))
        if key == "spec" and rng.random() < 0.6:
            parts.append(f"- a. {sentence(rng, clean)}\n- b. {sentence(rng, clean)}\n")
    return "\n".join(parts)


def rows(rng: random.Random, path: str, clean: bool = False) -> str:
    """A whole file of rows: rulings, the glossary or the names, some numbers left out, some written twice."""
    if path == "docs/rulings.md":
        numbers = [n for n in range(1, 6) if rng.random() < 0.8]
        if rng.random() < 0.2:
            rng.shuffle(numbers)
        return "# Rulings\n" + "".join(
            f"\n## JDG-{n} — Ruling {rng.choice(WORDS)}\n\n"
            + (f"**Informs:** {rng.choice(("REC-1", "JDG-1") if clean else IDS)}\n\n" if rng.random() < 0.4 else "") + sentence(rng, clean) + "\n" for n in numbers)
    if path == "docs/glossary.md":
        return "# Glossary\n\n| Id | Term | Meaning |\n|---|---|---|\n" + "".join(
            f"| GLO-{n} | {rng.choice(WORDS)} | {sentence(rng, clean)} |\n" for n in range(1, 5) if rng.random() < 0.8)
    chosen = [(name, aliases) for name, aliases in NAMES if rng.random() < 0.85]
    return "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n" + "".join(
        f"| {name} | {', '.join(aliases) if rng.random() < 0.8 else ''} | {sentence(rng, clean)} |\n" for name, aliases in chosen)


def tracked(here: Path) -> list[str]:
    return sorted(path.relative_to(here).as_posix() for top in ("docs", "src") if (here / top).is_dir()
                  for path in (here / top).rglob("*") if path.is_file()) + ["README.md"] * (here / "README.md").is_file()


def read(here: Path, path: str) -> str:
    return (here / path).read_bytes().decode("utf-8", "surrogateescape")


def edit(rng: random.Random, here: Path, gits: bool = True, statements: bool = True,
         clean: bool = False) -> list[list[Any]]:
    """One edit of the clone `here`, drawn from the files it holds now, as steps; `statements`: the edits that take back
    what `.tessera/moves` or `.tessera/ignore.toml` says too; `clean`: text that holds no finding
    of its own, so that what the edit breaks is elsewhere."""
    if CONFIGURATION and rng.random() < 0.3:
        return reconfigured(rng, here)
    paths = tracked(here)
    documents = [path for path in paths if path.endswith(".md") and "/history/" not in path]
    entries = [path for path in paths if path.startswith(("docs/adr/", "docs/spec/", "docs/notes/"))]
    path = rng.choice(documents) if documents else "README.md"
    text = read(here, path) if (here / path).is_file() else ""
    lines = text.splitlines(keepends=True)
    headings = [at for at, line in enumerate(lines) if line.startswith("#")]
    kind = rng.choices(("line", "drop", "retitle", "relabel", "rows", "rewrite", "remove", "rename", "add", "free", "swap",
                        "configure", "same-size", "act", "copy", "code", "unstate", "git"),
                       (12, 6, 10, 10, 8, 8, 8, 8, 6, 8, 4, 3, 4, 20 if statements and clean else 8, 3, 4, (20 if clean else 5) if statements else 0, 26 if gits else 0))[0]
    if kind == "line":
        lines.insert(rng.randint(min(1, len(lines)), len(lines)), "\n" + sentence(rng, clean) + "\n")
    elif kind == "drop" and lines:
        lines.pop(rng.randrange(len(lines)))
    elif kind == "retitle" and headings:
        at = rng.choice(headings)
        lines[at] = lines[at].rstrip("\n") + " " + rng.choice(WORDS) + "\n" if rng.random() < 0.5 else re.sub(
            r"\w+\n$", rng.choice(WORDS) + "\n", lines[at])
    elif kind == "relabel" and headings:
        at = rng.choice(headings)
        lines[at] = re.sub(r"\d+(?=\.? )", str(rng.randint(1, 4)), lines[at], count=1)
    elif kind == "same-size" and text:
        at = rng.randrange(len(text))
        if text[at].isalnum() and text[at].isascii():
            lines = [text[:at] + rng.choice("123456789" if text[at].isdigit() else "abcdef") + text[at + 1:]]
    elif kind == "rows":
        path = rng.choice(("docs/rulings.md", "docs/glossary.md", LEXICON))
        lines = [rows(rng, path, clean)]
    elif kind == "rewrite" and entries:
        path = rng.choice(entries)
        first = (read(here, path).splitlines(keepends=True) or ["# Untitled\n"])[0]
        lines = [first.rstrip("\n") + "\n\n" + sections(rng, path.split("/")[1], clean)]
    elif kind == "swap" and len(entries) > 1:
        one, other = rng.sample(entries, 2)
        return [["write", one, read(here, other)], ["write", other, read(here, one)]]
    elif kind == "remove" and paths:
        return [["rm", rng.choice(paths)]]
    elif kind == "rename" and paths:
        old = rng.choice(entries or paths)
        new = rng.choice((old[:-3] + "-moved.md", "docs/" + Path(old).name, "docs/adr/REC-7.md", "docs/notes/loose.md",
                          "docs/adr/sub/" + Path(old).name, "docs/history/" + Path(old).name, "docs/spec/SPEC-002-x.md"))
        return [["mv", old, new]]
    elif kind == "add":
        path = rng.choice(("docs/adr/REC-7.md", "docs/adr/REC-9.md", "docs/adr/new-one.md", "docs/notes/NOTE-4.md",
                           "docs/spec/SPEC-004-new.md", "docs/adr/REC-1.md", "docs/adr/REC-2.md", "docs/notes/NOTE-1.md"))
        title = re.sub(r"\.md$", "", Path(path).name)
        lines = [f"# {title} — {rng.choice(WORDS)}\n\n{sections(rng, path.split('/')[1], clean)}"]
    elif kind == "free":
        path = rng.choice(FREE)
        lines = [f"# Free {rng.choice(WORDS)}\n\n" + "".join(sentence(rng, clean) + "\n" for _ in range(rng.randint(1, 4)))]
    elif kind == "act":
        return act(rng, here, entries, clean)
    elif kind == "copy" and entries:
        old = rng.choice(entries)
        if rng.random() < 0.3:
            old = rng.choice([path for path in paths if path != "README.md"])
            return [["write", old.replace(Path(old).name, rng.choice((Path(old).name.swapcase(), Path(old).name.capitalize()))),
                     read(here, old)]]
        path, lines = f"{Path(old).parent.as_posix()}/{rng.choice(('sub/', 'copy-', 'REC-1-'))}{Path(old).name}", [read(here, old)]
    elif kind == "code":
        path = rng.choice(("src/code.py", "src/code.py", ".gitignore", ".gitattributes"))
        lines = [{"src/code.py": "".join(f"# {sentence(rng, clean)}\n" for _ in range(rng.randint(0, 6))),
                  ".gitignore": rng.choice(("src/\n", "docs/free.md\n", "*.py\n", "docs/adr/\n")),
                  ".gitattributes": rng.choice(("*.md text eol=crlf\n", "*.md -text\n", "docs/free.md binary\n"))}[path]]
    elif kind == "unstate":
        held = [name for name in (MOVES, IGNORES) if (here / name).is_file()]
        if not held or rng.random() < 0.2:
            return [["write", IGNORES, "schema = 1\n" + "".join(
                f'\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "{rng.choice(documents or ["README.md"])}"\n'
                f'address = "REC-{rng.randint(7, 9)}"\nreason = "x"\n' for _ in range(rng.randint(0, 2)))]]
        path = rng.choice(held)
        lines = read(here, path).splitlines(keepends=True)
        if len(lines) < 2 or path == IGNORES or rng.random() < 0.3:
            return [["rm", path]]
        lines.pop(rng.randrange(len(lines)))
    elif kind == "configure":
        name = ".tessera/registries.toml"
        old, new = rng.choice((('title = "Decisions"', 'title = "Records"'),
                               ('history = ["docs/history/**"]', 'history = ["docs/history/**", "docs/free.md"]'),
                               ('history = ["docs/history/**"]', 'debt = ["docs/free.md"]\nhistory = ["docs/history/**"]'),
                               ('values = ["proposed", "accepted"]', 'values = ["proposed", "accepted", "done"]'),
                               ('syntax = "{label}. "\n\n[registries.adr.shape]',
                                'syntax = "{label}. "\nrequired = true\n\n[registries.adr.shape]')))
        source = read(here, name) if (here / name).is_file() else REGISTRIES
        return [["write", name, source.replace(old, new, 1) if old in source and new not in source else REGISTRIES]]
    elif kind == "git":
        return git_steps(rng, here, paths)
    return [["write", path, "".join(lines)]]


def reconfigured(rng: random.Random, here: Path) -> list[list[Any]]:
    """One key of the configuration changed, or the first configuration written back."""
    name = ".tessera/registries.toml"
    source = read(here, name) if (here / name).is_file() else REGISTRIES
    fits = [(old, new) for old, new in CONFIGURATIONS if old in source and new not in source]
    if not fits or source != REGISTRIES and rng.random() < 0.5:
        return [["write", name, REGISTRIES]]
    old, new = rng.choice(fits)
    return [["write", name, source.replace(old, new, 1)]]


def act(rng: random.Random, here: Path, entries: list[str], clean: bool = False) -> list[list[Any]]:
    """A command that writes, with the edit it answers: what it appends to the moves file or to a Ledger."""
    path = rng.choice(entries) if entries else "docs/adr/REC-1.md"
    entry = re.sub(r"-0*(?=\d)", "-", "-".join(Path(path).stem.split("-")[:2]))
    section = f"{entry}.{rng.choice(('1', '2', '2.1'))}"
    new = f"{Path(path).parent.as_posix()}/{rng.choice(WORDS)}.md"
    on_branch = [["git", "checkout", "-q", "-b", rng.choice(("one", "two", "three"))]] if rng.random() < 0.5 else []
    if rng.random() < 0.35 and (here / path).is_file():
        return [["mv", path, new], ["write", new, read(here, path)[:60] + "\n\n" + sections(rng, path.split("/")[1], clean)],
                ["act", "/v1/relink", {"id": entry, "path": new}]]
    return [*on_branch, rng.choice((
        ["act", "/v1/fix", {"plan": False, "paths": []}], ["act", "/v1/fix", {"plan": False, "paths": []}],
        ["act", "/v1/confirm", {"addresses": [section], "plan": False}],
        ["act", "/v1/renumber", {"plan": False, "pairs": [{"from": section, "to": f"{entry}.3"}]}],
        ["act", "/v1/adopt", {"paths": [path], "plan": False}], ["act", "/v1/adopt", {"paths": ["docs"], "plan": False}],
        ["act", "/v1/draft", {}], ["act", "/v1/draft", {}], ["act", "/v1/sync", {}],
        ["act", "/v1/retire", {"id": entry, "by": rng.choice(CLEAN_IDS), "plan": False, "now": rng.random() < 0.5}],
        ["act", "/v1/retire", {"name": rng.choice(("Ledger", "Cache", "Engine")), "by": "Node.js", "plan": False,
                               "now": rng.random() < 0.5}]))]


def git_steps(rng: random.Random, here: Path, paths: list[str]) -> list[list[Any]]:
    branch = rng.choice(("main", "one", "two"))
    commit = [["git", "add", "-A"], ["git", "commit", "-q", "-m", "step"]]
    path = rng.choice(paths) if paths else "README.md"
    return rng.choice((
        commit, commit, commit, [["git", "add", "-A"]], [["git", "add", "--", path]],
        [["git", "commit", "-q", "-m", "staged only"]], [["git", "checkout", "-q", "HEAD", "--", path]],
        [["git", "reset", "-q", "--hard"]], [["git", "reset", "-q", "--hard", "HEAD~1"]], [["git", "reset", "-q", "HEAD~1"]],
        [*commit, ["git", "checkout", "-q", "-B", "one"]], [*commit, ["git", "checkout", "-q", "-B", "two", "HEAD~1"]],
        [*commit, ["git", "checkout", "-q", branch]], [["git", "checkout", "-q", "-f", branch]],
        [*commit, ["git", "merge", "-q", "-X", "theirs", "-m", "merge", branch]], [["git", "revert", "--no-edit", "HEAD"]],
        [*commit, ["git", "push", "-q", "-f", "origin", "HEAD:main"]], [["git", "stash", "-q", "-u"]], [["git", "stash", "pop", "-q"]],
        [["git", "rm", "-q", "--cached", "--", path]], [["git", "commit", "-q", "--amend", "-m", "amended"]],
        [["restart"]], [["mint", rng.choice(("adr", "notes", "rulings", "spec")), f"Late {rng.choice(WORDS)}"]],
        [["outside", rng.choice(("adr", "notes", "glossary")), f"Outside {rng.choice(WORDS)}"]]))


def question(rng: random.Random, here: Path) -> list[Any]:
    """One question, as a step: its method, path and body as the command line sends them, without a lazy fetch."""
    tree = rng.choices(("worktree", "staged", "HEAD", "default", "main", "one"), (60, 14, 10, 8, 4, 4))[0]
    term = rng.choice(IDS)
    if term.startswith(("REC", "SPEC")) and rng.random() < 0.5:
        term += "." + rng.choice(("1", "2", "2.1", "3", "2.1.a", "1.b"))
    name = rng.choice(("Ledger", "Cache", "read cache", "Node.js", "Engine", "ledger", "Derived index", "nothing"))
    kind = rng.choices(("brief", "find", "hint", "resolve", "list", "cites", "citers", "check"), (34, 30, 22, 5, 3, 2, 2, 5))[0]
    if kind == "brief":
        body: dict[str, Any] = {"term": rng.choice((term, term, term, term, name, name)), "tree": tree}
        if rng.random() < 0.3:
            body["short"] = True
        elif rng.random() < 0.2:
            body["list"] = rng.choice(("cites", "cited_by", "outside_policy"))
        if rng.random() < 0.5:
            body["named"] = True
        return ["ask", "POST", "/v1/brief", body]
    if kind == "find":
        key = rng.choice(("adr", "adr", "spec", "rulings", "glossary", "notes", "lexicon"))
        some = rng.sample(WORDS, rng.randint(1, 2))
        body = rng.choice((
            {"words": some}, {"registry": key, "words": some, "any": True}, {"registry": key, "regex": rng.choice(WORDS)},
            {"registry": key, "title": rng.choice(("Decision", "Ruling", ".", "a"))}, {"registry": key, "plan": True},
            {"registry": key, "list": True}, {"registry": "adr", "section": ["2"]}, {"registry": key, "n": "1..3"},
            {"registry": "adr", "where": [rng.choice(("Status = accepted", "!Status", "state = active", "superseded-by"))]},
            {"registry": "rulings", "where": [f"Informs cites {rng.choice(IDS)}"]}, {"registry": "adr", "heading": rng.choice(WORDS)},
            {"registry": "spec", "kind": ["item"]}, {"plan": True}))
        return ["ask", "POST", "/v1/find", {"tree": tree, **body}]
    if kind == "hint":
        text = rng.choice((f"why {term} and {rng.choice(IDS)}", f"the {name} is {rng.choice(WORDS)}",
                           " ".join(rng.sample(WORDS, 4)), f"Decision {rng.randint(1, 6)} of the {rng.choice(WORDS)}",
                           sentence(rng)))
        return ["ask", "POST", "/v1/hint", {"text": text, "tree": "worktree"}]
    if kind == "resolve":
        return ["ask", "POST", "/v1/resolve", {"address": term, "tree": tree}]
    if kind == "list":
        return ["ask", "POST", "/v1/list", {"registry": rng.choice(("adr", "rulings", "lexicon")), "tree": tree}]
    if kind == "cites":
        return ["ask", "POST", "/v1/cites", {"address": term}]
    if kind == "citers":
        return ["ask", "POST", "/v1/citers", {"address": term}]
    return ["ask", "POST", "/v1/check", {"tree": tree, "changed": rng.random() < 0.5}]


# -- the engines ---------------------------------------------------------------------------------------------------

class Host:
    """An engine in a process of its own, forked from this one, which has asked `tessr` nothing: `Engine.dispatch` over
    a `Service` of `here`, its serial queue's worker running. Its scans run in that process and not in the scan pool,
    whose start would cost more than the question; the no-crash property runs the pool. `index`: a directory for its
    Derived index in place of the clone's."""

    def __init__(self, here: Path, index: Path | None = None):
        self.pipe, theirs = multiprocessing.Pipe()
        self.pid = os.fork()
        if self.pid == 0:
            self.pipe.close()
            try:
                _serve(here, index, theirs)
            finally:
                os._exit(0)
        theirs.close()

    def ask(self, method: str, path: str, body: dict[str, Any], seconds: float = STUCK_SECONDS) -> dict[str, Any]:
        self.pipe.send((method, path, body))
        if not self.pipe.poll(seconds):
            self.end()
            return {"harness": f"no answer within {seconds:g} s"}
        try:
            return self.pipe.recv()
        except EOFError:
            return {"harness": "the engine's process ended"}

    def end(self) -> None:
        if self.pid:
            with contextlib.suppress(ProcessLookupError):
                os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
            self.pipe.close()
            self.pid = 0


def _serve(here: Path, index: Path | None, pipe: Any) -> None:
    import threading

    from tessr.citations import scanpool
    from tessr.engine import engine as engines
    from tessr.engine import service as services
    from tessr.foundation.errors import TesseraError

    def derive(self: Any, task: Any, inputs: Any, jobs: list[Any], between: Any = None) -> Any:
        for name, job in jobs:
            if between is not None:
                between()
            yield name, task(inputs, [(name, job)])[0]

    scanpool.ScanPool.derive = derive

    if index is not None:
        real = services.DerivedIndex
        services.DerivedIndex = lambda runtime, *args, **kwargs: real(index, *args, **kwargs)
    os.chdir(here)
    service = services.Service(here)
    runtime = service.runtime
    engine = engines.Engine(service, "0" * 64, (runtime.clone_id(), runtime.git_dir), 3600.0)
    threading.Thread(target=engine.worker, daemon=True).start()

    def answered(method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        progress = engines.Progress(path.rsplit("/", 1)[-1])
        try:
            answer = engine.dispatch(method, path, body, progress, None, engine.build)
        except TesseraError as exc:
            answer = {"error": exc.to_json(), "exit": exc.exit_code, **exc.extra}
            if "E-ENGINE-INTERNAL" in json.dumps(answer["error"]):
                answer["internal"] = traceback.format_exc()
        except Exception:
            answer = {"internal": traceback.format_exc()}
        engine.submit(lambda: {}, engines.Progress.own("drain"))
        return json.loads(json.dumps(answer, default=str))

    while True:
        try:
            method, path, body = pipe.recv()
        except EOFError:
            return
        answer = answered(method, path, body)
        if path == "/v1/hint":
            # The background build may leave a first answer partial, which it says (ADR-22.2.1): asked again once it ended.
            until, built = time.monotonic() + 30, False
            while service._hint_building and time.monotonic() < until:
                built = True
                time.sleep(0.005)
            if built:
                answer = answered(method, path, body)
        pipe.send(answer)


# -- a case, played ------------------------------------------------------------------------------------------------

def without_stamp(answer: Any) -> Any:
    return {key: value for key, value in answer.items() if key != "coordinate"} if isinstance(answer, dict) else answer


def differing(kept: Any, fresh: Any, at: str = "") -> str:
    """The first place two answers differ, with both values."""
    if isinstance(kept, dict) and isinstance(fresh, dict):
        for key in sorted({*kept, *fresh}):
            if kept.get(key, "<absent>") != fresh.get(key, "<absent>"):
                return differing(kept.get(key, "<absent>"), fresh.get(key, "<absent>"), f"{at}.{key}")
    if isinstance(kept, list) and isinstance(fresh, list) and len(kept) == len(fresh):
        for position, (one, other) in enumerate(zip(kept, fresh)):
            if one != other:
                return differing(one, other, f"{at}[{position}]")
    return f"{at}: kept {json.dumps(kept)[:600]} / fresh {json.dumps(fresh)[:600]}"


class Player:
    """A copy of the template, the steps played on it, and what they found."""

    def __init__(self, source: Path, scratch: Path, prop: str):
        self.root = copied(source, Path(tempfile.mkdtemp(dir=scratch)) / "case")
        self.here, self.prop = self.root / "here", prop
        self.kept: Host | None = None
        self.asked = 0
        self.clock = 1_800_000_000
        self.base_clean = self.passes = True
        self.cleans: dict[bytes, bool] = {}
        self.refused = self.elsewhere = 0
        self.commanded = False

    def engine(self) -> Host:
        if self.kept is None:
            self.kept = Host(self.here)
        return self.kept

    def fresh(self, *questions: list[Any]) -> list[dict[str, Any]]:
        index = Path(tempfile.mkdtemp(dir=self.root))
        host = Host(self.here, index)
        try:
            return [host.ask(*question[1:]) for question in questions]
        finally:
            host.end()
            shutil.rmtree(index, ignore_errors=True)

    def close(self) -> None:
        if self.kept is not None:
            self.kept.end()
        if self.commanded:
            subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=self.here, capture_output=True)
        shutil.rmtree(self.root.parent, ignore_errors=True)

    def play(self, step: list[Any]) -> str | None:
        """`step` done; what it found, None for nothing."""
        kind, *rest = step
        if kind == "write":
            target = self.here / rest[0]
            with contextlib.suppress(OSError):
                written(target, rest[1])
        elif kind == "rm":
            with contextlib.suppress(OSError):
                (self.here / rest[0]).unlink()
        elif kind == "mv":
            with contextlib.suppress(OSError):
                (self.here / rest[1]).parent.mkdir(parents=True, exist_ok=True)
                os.replace(self.here / rest[0], self.here / rest[1])
        elif kind == "git":
            self.clock += 60
            os.environ["GIT_COMMITTER_DATE"] = os.environ["GIT_AUTHOR_DATE"] = f"{self.clock} +0000"
            try:
                git(self.here, *rest, check=False)
                for state, verb in (("MERGE_HEAD", "merge"), ("REVERT_HEAD", "revert")):
                    if (self.here / ".git" / state).exists():
                        git(self.here, verb, "--abort", check=False)
            finally:
                del os.environ["GIT_COMMITTER_DATE"], os.environ["GIT_AUTHOR_DATE"]
            if self.prop == "same-verdict" and git(self.here, "diff-index", "--cached", "--quiet", "HEAD", check=False).returncode == 0:
                self.clean("staged")
        elif kind == "restart":
            if self.kept is not None:
                self.kept.end()
                self.kept = None
        elif kind == "mint":
            self.engine().ask("POST", "/v1/mint", {"registry": rest[0], "title": rest[1], "plan": False})
        elif kind == "outside":
            other = Host(self.root / "there")
            other.ask("POST", "/v1/fetch", {"plan": False})
            other.ask("POST", "/v1/mint", {"registry": rest[0], "title": rest[1], "plan": False})
            other.end()
            git(self.here, "fetch", "-q", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*", check=False)
        elif kind == "act":
            answer = self.engine().ask("POST", *rest)
            if "internal" in answer or "harness" in answer:
                return f"kept engine, {rest[0]}: {answer.get('internal') or answer['harness']}"
        elif kind == "ask":
            return self.compare(step)
        elif kind == "judge":
            return self.judge(rest[0])
        elif kind == "cli":
            return self.command(rest)
        return None

    def compare(self, step: list[Any]) -> str | None:
        self.asked += 1
        kept, (fresh,) = self.engine().ask(*step[1:]), self.fresh(step)
        for name, answer in (("kept", kept), ("fresh", fresh)):
            if "internal" in answer or "harness" in answer:
                return f"{name} engine: {answer.get('internal') or answer['harness']}"
        if kept == fresh:
            return None
        return ("answers differ" if without_stamp(kept) != without_stamp(fresh) else "stamps differ") \
            + f" for {step[2]} {json.dumps(step[3])}: {differing(kept, fresh)}"

    def judge(self, tree: str) -> str | None:
        """The two verdicts of `tree`, the working tree or the staged one, against each other."""
        self.asked += 1
        self.base_clean = self.clean()
        listed = git(self.here, "diff-index", *(("--cached",) if tree == "staged" else ()), "--name-only", "--no-renames", "-z",
                     "HEAD").stdout
        if tree == "worktree":
            listed += git(self.here, "ls-files", "-z", "--others", "--exclude-standard").stdout
        paths = {raw.decode("utf-8", "surrogateescape") for raw in listed.split(b"\0") if raw}
        full, part = (self.engine().ask("POST", "/v1/check", {"tree": tree, "changed": only}) for only in (False, True))
        self.passes = full.get("exit") == 0
        self.refused += not self.passes
        for answer in (full, part):
            if "internal" in answer or "harness" in answer:
                return f"check --tree {tree}: {answer.get('internal') or answer['harness']}"
        if "errors" not in full or "errors" not in part:
            if ("errors" in full) != ("errors" in part):
                return f"check --tree {tree}: one run judged and the other refused: {full} / {part}"
            return None
        located = [any(error["location"] == path or error["location"].startswith((path + ":", path + "#")) for path in paths)
                   for error in full["errors"]]
        self.elsewhere += self.base_clean and bool(located) and not any(located)
        whole, some = ([json.dumps(error, sort_keys=True) for error in answer["errors"]] for answer in (full, part))
        extra = [error for error in some if error not in whole]
        if extra:
            return f"check --tree {tree} --changed reports what check does not: {extra[0]}"
        missing = [error for error, inside in zip(full["errors"], located) if inside
                   and json.dumps(error, sort_keys=True) not in some and error["code"] != "E-IGNORE-STALE"]
        if missing:
            return f"check --tree {tree} --changed leaves out a finding in a changed path: {json.dumps(missing[0])}"
        if self.base_clean and full["exit"] and not part["exit"] and any(
                error["code"] != "E-IGNORE-STALE" for error in full["errors"]):
            return (f"check --tree {tree} refuses (exit {full['exit']}) and --changed passes, HEAD being clean, "
                    f"changed {sorted(paths)}: {json.dumps(full['errors'][0])}")
        return None

    def clean(self, tree: str = "HEAD") -> bool:
        """Whether the full check of `HEAD` holds no finding, asked once per state of the refs: of its tree as the staged
        one, `tree`, when the index holds nothing else, since a commit's own check refuses the drafts a branch may hold."""
        refs = git(self.here, "show-ref", "--head").stdout + git(self.here, "symbolic-ref", "-q", "HEAD", check=False).stdout
        if refs not in self.cleans:
            answer = self.engine().ask("POST", "/v1/check", {"tree": tree, "changed": False})
            self.cleans[refs] = answer.get("exit") == 0 and not answer.get("errors")
        return self.cleans[refs]

    def command(self, argv: list[str]) -> str | None:
        """`tessr <argv>` run in a fork of this process, its standard streams captured."""
        self.asked, self.commanded = self.asked + 1, True
        out = self.root / "out"
        started = time.monotonic()
        pid = os.fork()
        if pid == 0:
            code = 97
            try:
                os.chdir(self.here)
                stream = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                os.dup2(stream, 1)
                os.dup2(stream, 2)
                os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
                sys.stdout = io.TextIOWrapper(io.FileIO(1, "w", closefd=False), "utf-8", write_through=True)
                sys.stderr = io.TextIOWrapper(io.FileIO(2, "w", closefd=False), "utf-8", write_through=True)
                sys.argv = ["tessr", *argv]
                from tessr.doors import cli
                try:
                    code = cli.main(argv)
                except SystemExit as exc:
                    code = exc.code if isinstance(exc.code, int) else 1
                except BaseException:
                    traceback.print_exc()
            finally:
                os._exit(code or 0)
        while time.monotonic() - started < 3 * WAIT_SECONDS:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                break
            time.sleep(0.004)
        else:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            return f"tessr {argv}: no end within {3 * WAIT_SECONDS:g} s"
        spent, said = time.monotonic() - started, out.read_bytes().decode("utf-8", "replace")
        code = os.waitstatus_to_exitcode(status)
        if "Traceback (most recent call last)" in said or "E-ENGINE-INTERNAL" in said or code not in (0, 1, 2, 3):
            return f"tessr {argv}: exit {code}: {said[-3000:]}"
        if spent > WAIT_SECONDS:
            return f"tessr {argv}: {spent:.1f} s"
        return None


def played(source: Path, scratch: Path, prop: str, steps: list[list[Any]]) -> tuple[int, str] | None:
    """`steps` played on a new copy: the position and the words of the first thing found."""
    player = Player(source, scratch, prop)
    try:
        for at, step in enumerate(steps):
            found = player.play(step)
            if found:
                return at, found
        return None
    finally:
        player.close()


def signature(found: str) -> str:
    """What two finds of one defect share: the words before the first `:`, the error codes, the last frame's line."""
    frames = re.findall(r"line (\d+), in (\w+)", found)
    codes = sorted(set(re.findall(r"\bE-[A-Z]+-[A-Z]+\b", found)))[:2]
    place = re.search(r"\}: (\.[\w.]+)", found)
    codes += [name for name in (MOVES, IGNORES, ".tessera/registries.toml") if f"'{name}'" in found]
    return "|".join([re.sub(r"[\[{].*", "", found.split(":", 1)[0]), re.sub(r"\d+", "", place[1]) if place else "", *codes,
                     *("/".join(frame) for frame in frames[-1:])])


def shrunk(source: Path, scratch: Path, prop: str, steps: list[list[Any]], found: str) -> tuple[list[list[Any]], str]:
    """The fewest steps, then the fewest lines of the texts written, that still find something of the same signature."""
    wanted = signature(found)

    def still(candidate: list[list[Any]]) -> str | None:
        got = played(source, scratch, prop, candidate)
        return got[1] if got is not None and signature(got[1]) == wanted else None

    def reduced(items: list[Any], build: Any) -> list[Any]:
        nonlocal found
        size = max(1, len(items) // 2)
        while True:
            at = 0
            while at < len(items):
                fewer = items[:at] + items[at + size:]
                got = still(build(fewer))
                if got:
                    items, found = fewer, got
                else:
                    at += size
            if size == 1:
                return items
            size //= 2

    steps = reduced(steps, lambda items: items)
    for position, step in enumerate(steps):
        if step[0] == "write":
            def build(lines: list[str], position: int = position, step: list[Any] = step) -> list[list[Any]]:
                return [*steps[:position], [*step[:2], "".join(lines)], *steps[position + 1:]]
            lines = reduced(step[2].splitlines(keepends=True), build)
            steps = build(lines)
    return steps, found


# -- the three searches --------------------------------------------------------------------------------------------

def same_answer(rng: random.Random, player: Player) -> tuple[list[list[Any]], str | None]:
    steps: list[list[Any]] = []
    # A few questions are asked again after each edit: what an engine keeps is keyed by a question it has met.
    standing = [question(rng, player.here) for _ in range(4)]
    for _ in range(rng.randint(5, 12)):
        batch = [step for _ in range(rng.choice((1, 1, 2, 3))) for step in [edit(rng, player.here)]]
        for step in [item for steps_of in batch for item in steps_of]:
            steps.append(step)
            player.play(step)
        for step in [*rng.sample(standing, 2), question(rng, player.here), question(rng, player.here)]:
            steps.append(step)
            found = player.play(step)
            if found:
                return steps, found
    return steps, None


def same_verdict(rng: random.Random, player: Player) -> tuple[list[list[Any]], str | None]:
    steps: list[list[Any]] = []
    for _ in range(rng.randint(10, 24)):
        batch, neat = [], rng.random() < 0.85
        for _ in range(rng.choice((1, 1, 1, 1, 2, 3))):
            for step in edit(rng, player.here, gits=rng.random() < 0.1, statements=STATEMENTS, clean=neat):
                batch.append(step)
                player.play(step)
        tree = "worktree"
        if rng.random() < 0.8:
            batch.append(["git", "add", "-A"])
            player.play(batch[-1])
            tree = "staged"
        steps += [*batch, ["judge", tree]]
        found = player.play(steps[-1])
        if found:
            return steps, found
        # A tree that is clean is committed and gone on from; another is, one time in ten.
        after = [["git", "add", "-A"], ["git", "commit", "-q", "-m", "clean"]] if player.passes or rng.random() < 0.1 else \
            [["git", "reset", "-q", "--hard"], ["git", "clean", "-fdq"]]
        for step in after:
            steps.append(step)
            player.play(step)
    return steps, None


ODD = ("\u200b", "\u200d", "\ufeff", "\u2028", "\u2029", "\x85", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x1f", "\x00", "\x07",
       "\x1b[31m", "\x7f", "\u00a0", "\u3000", "\u202e", "\u2066", "é", "e\u0301", "İ", "ı", "ß", "ſ", "ﬁ", "Ⅳ", "²", "٣", "𝟙",
       "😀", "👩\u200d👩\u200d👧", "\ud7ff", "\ufffd", "\ufffe", "\U0010ffff", "中文", "ـ", "\u061c", "\udc80", "\udcff", "—", "–", "‑")
INLINE = ("`", "``", "```", "*", "**", "_", "__", "~~", "[", "]", "(", ")", "](", "![", "<", ">", "<!--", "-->", "\\", "&amp;",
          "&#x41;", "&#0;", "|", "\t", "    ", "$", "$$", "[^1]", "[^1]: ", "[a]: b", "[a][b]", "{#id}", "{", "}", "%", "::", "#",
          "](<", "%20", "%ZZ", "%FF", "#%C3", "REC-1.", "REC-1.2.", "REC-0", "REC-01", "REC-1-2", "rec-1", "REC-1/2", "REC-1..3",
          "REC-1.2–3", "SPEC-1.2.a", "LEXI-1", "REC-draft-abcdef-1", "REC-draft-", "other::" + "REC-1", "**Status:**", "**Informs:**",
          "<br>", "<script>", "</table>", "---", "===", "http://", "mailto:a@b", "file:///etc", "//x", "?q=1", "[l](a b.md)")


def odd_line(rng: random.Random) -> str:
    pieces = [rng.choice((rng.choice(ODD), rng.choice(INLINE), rng.choice(WORDS), " ", rng.choice(IDS),
                          rng.choice(SPOKEN), sentence(rng))) for _ in range(rng.randint(0, 9))]
    return rng.choice(("", "", "", "# ", "## ", "### 2.1. ", "## 1. ", "## 2 ", "####### ", "- ", "- a. ", "1. ", "999999999999. ",
                       "> ", ">> - ", "| ", "|---|", "\t", "     ", "```", "~~~", "    ", "* * *", "=== ", "[x]: ", "- [ ] ", "::: ",
                       "## REC-1 — ", "## JDG-1 — ", "| GLO-1 | ", "| Ledger | ", "#", "# #", "**Status:** ", "<!-- ", "<div>")) \
        + "".join(pieces)


def odd_text(rng: random.Random, path: str) -> str:
    shape = rng.randrange(12)
    end = rng.choice(("\n", "\n", "\n", "\r\n", "\r", "\n\r", "\n\n"))
    if shape == 0:
        return rng.choice(("", "\n", "\r", "\r\n", " ", "\ufeff", "\x00", "#", "---\n---", "---\n", "\ufeff# \n", "+++\n+++\n"))
    first = {"adr": "# REC-1 — ", "spec": "# SPEC-1 — ", "notes": "# "}.get(path.split("/")[1] if "/" in path else "", "# ")
    if shape == 1:
        unit = rng.choice(("a", "word ", "REC-1 ", "é", "x-", "Ledger ", "REC-1.2, ", "[l](a.md) ", "| a ", "\u0301", "Cache "))
        return first + "Long" + end + end + unit * rng.choice((1000, 1000, 20000, 100000)) + end
    if shape == 2:
        opener = rng.choice(("> ", "- ", "  - ", "1. "))
        return first + "Deep" + end + end.join(rng.choice(("", " " * n)) + opener * n + "x" for n in range(1, rng.choice((8, 60)))) + end
    if shape == 3 and path in ("docs/rulings.md", "docs/glossary.md", LEXICON):
        return (rows(rng, path) + rows(rng, path)).replace("\n", end)
    if shape == 4 and path in ("docs/glossary.md", LEXICON):
        lines = rows(rng, path).split("\n")
        at = rng.randrange(len(lines))
        lines[at] = lines[at].replace(" ", rng.choice(ODD), 2) + rng.choice(("|", "", "\\|", "||||", "`|`"))
        return end.join(lines)
    if shape == 5:
        return "---" + end + odd_line(rng) + end + "title: x" + end + rng.choice(("---", "...", "")) + end + first + "Front" + end
    base = [first + odd_line(rng)] if rng.random() < 0.7 else []
    if rng.random() < 0.4:
        base += sections(rng, "spec" if "spec" in path else "adr").split("\n")
    for _ in range(rng.randint(1, 14)):
        base.insert(rng.randint(0, len(base)), odd_line(rng))
    return end.join(base) + rng.choice((end, ""))


def odd_word(rng: random.Random) -> str:
    """A command-line word: valid UTF-8, no NUL, never an option."""
    text = rng.choice((rng.choice(IDS), rng.choice(IDS) + "." + rng.choice(("1", "2.1", "a", "", "1..2", "²", "٣", "0", "-1")),
                       rng.choice(SPOKEN), "".join(rng.choice((*ODD, *INLINE, "a", " ")) for _ in range(rng.randint(1, 4))),
                       "docs/adr/REC-1.md", "./docs", "", " ", "REC-1" * 300))
    text = "".join(character for character in text if character != "\0" and not 0xD800 <= ord(character) < 0xE000)
    return "x" + text if text.startswith("-") else text


def no_crash(rng: random.Random, player: Player) -> tuple[list[list[Any]], str | None]:
    steps: list[list[Any]] = []
    paths = ["docs/rulings.md", "docs/glossary.md", LEXICON, "docs/free.md", "README.md", "docs/adr/new.md", "docs/history/old.md"]
    paths += [path for path in tracked(player.here) if path.startswith(("docs/adr", "docs/spec", "docs/notes"))]

    def do(step: list[Any]) -> str | None:
        steps.append(step)
        return player.play(step)

    for _ in range(3):
        for path in rng.sample(paths, rng.randint(1, 4)):
            do(["write", path, odd_text(rng, path)])
        if rng.random() < 0.1:
            name = rng.choice(("docs/adr/REC-7 \u202e.md", "docs/adr/é.md", "docs/adr/e\u0301.md", "docs/adr/A:b.md", "docs/adr/\n.md",
                               "docs/adr/%20.md", "docs/adr/REC-2/x.md", "docs/adr/#.md", "docs/adr/`|.md", "docs/adr/\x1b.md"))
            do(["write", name, odd_text(rng, name)])
        if rng.random() < 0.5:
            do(["git", "add", "-A"])
        elif rng.random() < 0.4:
            do(["git", "add", "-A"])
            do(["git", "commit", "-q", "-m", "odd"])
        entry, word = rng.choice(IDS), odd_word(rng)
        registry = rng.choice(("adr", "spec", "rulings", "glossary", "notes", "lexicon"))
        finds = rng.choice((["--every-registry", "--", word], [registry, "--list"], [registry, "--plan"], [registry, "--regex=" + word],
                            [registry, "--title=" + word], [registry, "--section=" + word], [registry, "--where=" + word],
                            [registry, "--heading=" + word], [registry, "--n=" + rng.choice(("1..", "..2", "0", "3..1", "٣", "²", ","))],
                            [registry, rng.choice(WORDS)], ["--every-registry", rng.choice(WORDS)]))
        said = ["--json"] if rng.random() < 0.25 else []
        for argv in (["check", *said], ["check", "--tree", "staged", "--changed", *said], ["brief", entry, *said],
                     ["brief", *said, "--", word], ["find", *said, *finds], ["system", "hint", *said, "--", rng.choice((word, sentence(rng) + word))],
                     ["resolve", *said, "--", rng.choice((entry, word))]):
            found = do(["cli", *argv])
            if found:
                return steps, found
    return steps, None


CONFIGURATION = False
"""Whether any key of the configuration is edited too (`--configuration`). Off, for the same reason (REPORT.md)."""
DECLARED = """
[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "docs/plans"
"""
CONFIGURATIONS = (
    ('prefix = "REC"', 'prefix = "DEC"'), ('prefix = "NOTE"', 'prefix = "NT"'), ('prefix = "GLO"', 'prefix = "WORD"'),
    ('prefix = "LEXI"', 'prefix = "NAME"'), ('path = "docs/adr"', 'path = "docs/records"'),
    ('path = "docs/rulings.md"', 'path = "docs/decided.md"'), ('path = "docs/notes"', 'path = "docs/notes"\nexclude = ["NOTE-2.md"]'),
    ('path = "docs/notes"', 'path = "docs/notes"\ncandidates = "named"'), ('title = "Notes"', 'title = "Notes"\nnames = ["Ledger"]'),
    ('title = "Notes"', 'title = "Notes"\ncheck_links = false'), ('title = "Decisions"', 'title = "Decisions"\ncite_policy = "strict"'),
    ('files = ["docs/lexicon.md"]', 'files = ["docs/lexicon.md", "docs/links.md"]'), ('aliases = "Aliases"\n', ""),
    ('column = "Name"', 'column = "Meaning"'), ('syntax = "{label}. "\n\n[registries.adr.shape]', 'syntax = "{label} "\n\n[registries.adr.shape]'),
    ('level = 2', 'level = 3'), ('key = "id"\n', ""), ('title_column = "Term"\n', ""), ('required = false', 'required = true'),
    ('values = ["proposed", "accepted"]', 'values = ["proposed"]'), ('cites = ["adr", "rulings"]', 'cites = ["spec"]'),
    ('history = ["docs/history/**"]', 'history = []'), ('history = ["docs/history/**"]', 'exclude = ["docs/free.md"]\nhistory = ["docs/history/**"]'),
    ('schema = 15', 'schema = 14'), ('[registries.notes]\n', DECLARED + '\n[registries.notes]\n'),
    (REGISTRIES[REGISTRIES.index("[registries.notes]"):], ""), (REGISTRIES[REGISTRIES.index("[global]"):REGISTRIES.index("[citations]")], ""))
"""The edits of `--configuration`: a text of the configuration and what replaces it."""
STATEMENTS = False
"""Whether the same-verdict search also takes back lines of `.tessera/moves` and items of `.tessera/ignore.toml`: off,
since each such case ends on a defect already reported (REPORT.md) and nothing past it is searched."""

SEARCHES = {"same-answer": same_answer, "same-verdict": same_verdict, "no-crash": no_crash}

PLANTS = {
    "hint": ("citations/hints.py", "def title_key(", "def title_key(graph):\n    return 'planted'\n\n\ndef _planted_title_key("),
    "nodes": ("registries/index.py", 'value = self.get("nodes", key)\n        if value is None and IN_FLIGHT',
              'key = {**key, "bytes": "planted"}\n        value = self.get("nodes", key)\n        if value is None and IN_FLIGHT'),
    "verdict": ("citations/check.py", "return changed is None or error.path is None or error.path in changed",
                "return changed is None"),
}
"""The faults the harness must catch, each a text replaced once in a copy of the package: `hint`, a title table kept
under a key that no longer names its tree, so a hint answers the titles of an earlier one; `nodes`, an address table
kept under a key that no longer names the document's bytes; `verdict`, `--changed` dropping every finding it scopes."""


def planted(name: str, root: Path) -> Path:
    """A copy of the package holding the fault `name`; the directory to import it from."""
    relative, old, new = PLANTS[name]
    shutil.copytree(REPO / "src/tessr", root / "src/tessr", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(REPO / "pyproject.toml", root / "pyproject.toml")
    path = root / "src/tessr" / relative
    text = path.read_text("utf-8")
    assert text.count(old) == 1, f"{name}: {old!r} is found {text.count(old)} times in {relative}"
    path.write_text(text.replace(old, new), "utf-8")
    return root / "src"


def one_case(prop: str, source: Path, scratch: Path, seed: str) -> dict[str, Any]:
    player = Player(source, scratch, prop)
    try:
        steps, found = SEARCHES[prop](random.Random(seed), player)
        return {"seed": seed, "asked": player.asked, "refused": player.refused, "elsewhere": player.elsewhere, "steps": steps if found else [], "count": len(steps), "found": found}
    except Exception:
        return {"seed": seed, "asked": player.asked, "steps": [], "count": 0, "harness": traceback.format_exc()}
    finally:
        player.close()


def imported() -> None:
    """The modules a case's processes run, imported before they are forked, so that none pays for it."""
    importlib.import_module("tessr.doors.cli")
    importlib.import_module("tessr.engine.engine")


def worker(prop: str, source: Path, scratch: Path, seeds: Any, results: Any, until: float) -> None:
    """Cases taken from `seeds` until it ends: each played in a process forked from this one, which imports `tessr` and
    asks it nothing, so no case and no engine inherits what another one read."""
    imported()
    while (seed := seeds.get()) is not None:
        if time.time() < until:
            results.put(one_case(prop, source, scratch, seed))
    results.put(None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("what", choices=(*SEARCHES, "replay"))
    parser.add_argument("file", nargs="?", type=Path, help="with replay: a case, as a search wrote it")
    parser.add_argument("--seed", type=int, default=1, help="the first of the seeds `<property>:<seed>:<case>`")
    parser.add_argument("--cases", type=int, default=100)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--minutes", type=float, default=60.0, help="no case is begun after this long")
    parser.add_argument("--out", type=Path, help="the directory the cases found are written to")
    parser.add_argument("--plant", choices=tuple(PLANTS), help="search a copy of the package that holds this fault")
    parser.add_argument("--statements", action="store_true", help="same-verdict: also take back lines of .tessera/moves "
                        "and items of .tessera/ignore.toml")
    parser.add_argument("--configuration", action="store_true", help="also edit every kind of key of the configuration")
    parser.add_argument("--shrink", action="store_true", help="shrink each case found, one per signature")
    args = parser.parse_args()
    warnings.simplefilter("ignore")
    global STATEMENTS, CONFIGURATION
    STATEMENTS, CONFIGURATION = args.statements, args.configuration
    began = time.time()
    scratch = Path(tempfile.mkdtemp(prefix="tessr-search-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None))
    sys.path.insert(0, str(planted(args.plant, scratch / "planted") if args.plant else REPO / "src"))
    sandbox(scratch / "home")
    try:
        source = template(scratch / "template")
        if args.what == "replay":
            case = json.loads(args.file.read_text("utf-8"))
            steps, prop = case["steps"], case["property"]
            imported()
            found = played(source, scratch, prop, steps)
            print(f"{args.file}: " + (f"step {found[0]}: {found[1]}" if found else "nothing found"))
            if found and args.shrink:
                steps, said = shrunk(source, scratch, prop, steps[:found[0] + 1], found[1])
                args.file.write_text(json.dumps({**case, "steps": steps, "found": said}, indent=1), "utf-8")
                print(json.dumps(steps, indent=1), said, sep="\n")
            return 1 if found else 0
        print(f"{args.what}: seeds {args.what}:{args.seed}:0 to {args.what}:{args.seed}:{args.cases - 1}, {args.jobs} jobs",
              flush=True)
        seeds, results = multiprocessing.Queue(), multiprocessing.Queue()
        for case in range(args.cases):
            seeds.put(f"{args.what}:{args.seed}:{case}")
        workers = [multiprocessing.Process(target=worker, args=(args.what, source, scratch, seeds, results,
                                                                began + args.minutes * 60)) for _ in range(args.jobs)]
        for process in workers:
            seeds.put(None)
            process.start()
        ran = asked = steps = left = failures = refused = elsewhere = 0
        signatures: dict[str, list[dict[str, Any]]] = {}
        while left < len(workers):
            result = results.get()
            if result is None:
                left += 1
                continue
            ran, asked, steps = ran + 1, asked + result["asked"], steps + result["count"]
            refused, elsewhere = refused + result.get("refused", 0), elsewhere + result.get("elsewhere", 0)
            if "harness" in result:
                failures += 1
                print(f"harness failure in {result['seed']}:\n{result['harness']}", flush=True)
            elif result["found"]:
                shared = signature(result["found"])
                signatures.setdefault(shared, []).append(result)
                if len(signatures[shared]) == 1:
                    print(f"FOUND {result['seed']} [{shared}]\n  {result['found'][:1500]}", flush=True)
        if signatures:
            imported()
        for position, (shared, cases) in enumerate(signatures.items()):
            case = min(cases, key=lambda item: len(item["steps"]))
            kept = {"property": args.what, "seed": case["seed"], "signature": shared, "seen": len(cases),
                    "steps": case["steps"], "found": case["found"]}
            if args.shrink:
                kept["steps"], kept["found"] = shrunk(source, scratch, args.what, case["steps"], case["found"])
                print(f"shrunk {shared} (seen {len(cases)} times): {json.dumps(kept['steps'], indent=1)}\n  {kept['found'][:1500]}",
                      flush=True)
            if args.out:
                args.out.mkdir(parents=True, exist_ok=True)
                (args.out / f"{args.what}-{args.seed}-{position}.json").write_text(json.dumps(kept, indent=1), "utf-8")
        print(f"{args.what}: seed {args.seed}: {ran} cases, {steps} steps, {asked} comparisons" + (f" ({refused} of trees the "
              f"full check refuses, {elsewhere} for findings in no changed path, HEAD being clean)" if args.what == "same-verdict" else "") + f", {len(signatures)} signatures "
              f"in {sum(map(len, signatures.values()))} cases, {failures} harness failures, {time.time() - began:.0f} s", flush=True)
        return 1 if signatures or failures else 0
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
