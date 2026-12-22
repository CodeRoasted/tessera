#!/usr/bin/env python3
"""The public cases of the oracle, `cases/<repository>.json`, and the benchmark's queries, `bench.json`: drawn with a
fixed seed from the text of each repository of `fixtures/`, beside queries and edits written by hand below.

    python3 tools/measure/judge/make_cases.py [--out DIR] [--seed N]

A case spells the hyphen of an id `§`, so that no line of a case file cites an Entry of the repository that holds it."""

from __future__ import annotations

import argparse
import collections
import json
import random
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Iterable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HYPHEN = "§"
ID = re.compile(r"\b([A-Z]{2,8})-(?=\d)")
WORD = re.compile(r"[A-Za-z][A-Za-z_]{2,}")
ADJACENT = 7
"""The sentences, and the addresses, of one row of the benchmark that asks several in a row."""


def coded(value: Any) -> Any:
    if isinstance(value, str):
        return ID.sub(rf"\1{HYPHEN}", value)
    if isinstance(value, (list, tuple)):
        return [coded(item) for item in value]
    if isinstance(value, dict):
        return {coded(name): coded(item) for name, item in value.items()}
    return value


class Corpus:
    """The Markdown text of a tree, its words by how many lines hold them, its sentences, ids and section addresses."""

    def __init__(self, texts: dict[str, str]):
        self.texts = texts
        held: collections.Counter[str] = collections.Counter()
        self.sentences: list[str] = []
        self.ids: dict[str, list[str]] = {}
        self.sections: list[tuple[int, str]] = []
        for path in sorted(texts):
            text = texts[path]
            for line in text.split("\n"):
                held.update(set(WORD.findall(line)))
            for found in re.findall(r"(?:^|(?<=\. ))[A-Z][^.|`#*\n\[\]§<>\"]{40,160}\.", text, re.M):
                if 8 <= len(found.split()) <= 25:
                    self.sentences.append(found)
            self._addresses(path, text)
        ranked = sorted(held, key=lambda word: (-held[word], word))
        self.common = ranked[:60]
        self.middle = [word for word in ranked if 8 <= held[word] <= 60]
        self.rare = [word for word in ranked if held[word] == 1]
        self.sections.sort(key=lambda item: (-item[0], item[1]))

    def _addresses(self, path: str, text: str) -> None:
        name = re.match(r".*/([A-Z]+)-(\d+)[^/]*\.md$", path)
        entry = f"{name[1]}-{int(name[2])}" if name else None
        if entry:
            self.ids.setdefault(name[1], []).append(entry)
        opened: list[tuple[int, str, int]] = []
        at = 0
        for line in text.split("\n") + ["# "]:
            heading = re.match(r"(#+) (.*)", line)
            if heading:
                depth, title = len(heading[1]), heading[2]
                while opened and opened[-1][0] >= depth:
                    _, address, start = opened.pop()
                    self.sections.append((at - start, address))
                row = re.match(r"([A-Z]+-\d+)\b", title)
                number = re.match(r"(\d+(?:\.\d+)*)\. ", title)
                anchor = re.search(r"\{#([\w-]+)\}$", title)
                if not name and row and depth == 2:
                    entry = row[1]
                    self.ids.setdefault(entry.split("-")[0], []).append(entry)
                elif entry and (number or anchor):
                    opened.append((depth, f"{entry}.{(number or anchor)[1]}", at))
            else:
                row = re.match(r"\| ([A-Z]+-\d+) \|", line)
                if row:
                    self.ids.setdefault(row[1].split("-")[0], []).append(row[1])
            at += len(line.encode()) + 1


def corpus(name: str, fixtures: Path = HERE / "fixtures") -> Corpus:
    spec = json.loads((fixtures / "fixtures.json").read_text("utf-8"))[name]
    with tempfile.TemporaryDirectory() as scratch:
        if "bundle" in spec:
            subprocess.run(["git", "clone", "-q", "-b", "main", str(fixtures / spec["bundle"]), scratch], check=True)
        else:
            archive = subprocess.run(["git", "-C", str(ROOT), "archive", spec["commit"]], capture_output=True,
                                     check=True).stdout
            subprocess.run(["tar", "-x", "-C", scratch], input=archive, check=True)
        folders = [Path(scratch, "docs"), Path(scratch, "src/tessr/manual")]
        return Corpus({str(path.relative_to(scratch)): path.read_text("utf-8", "replace")
                       for folder in folders for path in sorted(folder.rglob("*.md"))})


def find(*argv: str) -> dict[str, Any]:
    return {"q": ["find", *argv]}


def everywhere(*argv: str) -> dict[str, Any]:
    return find("--every-registry", *argv)


def brief(*argv: str) -> dict[str, Any]:
    return {"q": ["brief", *argv]}


def git(*argv: str) -> dict[str, Any]:
    return {"git": list(argv)}


def edit(kind: str, path: str, **rest: Any) -> dict[str, Any]:
    return {"edit": kind, "path": path, **rest}


def split(prefix: str, repo: str, steps: list[dict[str, Any]], size: int = 30) -> list[dict[str, Any]]:
    return [{"name": f"{prefix}-{index // size + 1}", "repo": repo, "steps": steps[index:index + size]}
            for index in range(0, len(steps), size)]


QUESTIONS = (
    "How does the engine decide that a cached answer is stale?", "why is a number never granted twice",
    "What happens when two people mint the same number at once?", "where does the Derived index live",
    "Can I rename a section without breaking the citations that name it?", "how do I stop the engine",
    "What does check do on a tree with an untracked file?", "Which command prints everything about an address?",
    "How long may the client wait for an engine that is starting?", "what is a provisional id and who validates it",
    "Which rows of a table are entries, and what is their key?", "How is a refused push of the ledger retried?")
ODD = (
    (""), ("a"), ("is"), ("a", "of"), ("the",), ("cache", "cache"), ("CACHE",), ("Cache", "cache"), ("cach",),
    ("derived index",), ("Derived  index",), ("derived", "index"), ("$GIT_DIR/tessera",), ("write-through",),
    ("e-check-ledger",), ("é",), ("—",), ("東京",), ("façade",), ("résumé naïve",), ("read_ahead",), ("v2.1",), ("*",),
    ("\\",), ("'",), ("|",), ("a|b",), ("ledger.",), ("(ledger)",), (" ledger ",), ("ledger\tentry",), ("ledger\nentry",),
    ("--", "--json"), ("x" * 300,), ("%s", "%d"), ("🙂",), ("0",), ("404",), ("the", "ledger", "the"))
"""Words a reader would not write, or a lookup would fold: empty, short, repeated, cased, cut, spaced, quoted."""
FORMS = (("--any",), ("--list",), ("--any", "--list"), ("--order", "address"), ("--order", "rank"),
         ("--max-results", "1"), ("--max-results", "100"), ("--max-results", "101"), ("--max-bytes", "500"),
         ("--max-bytes", "150000", "--max-results", "100"), ("--offset", "5"), ("--offset", "12"),
         ("--offset", "100000"), ("--plan",), ("--tree", "default"), ("--tree", "staged"), ("--tree", "HEAD"),
         ("--tree", "HEAD~1"), ("--tree", "no-such-revision"), ("--color", "always"))


def queries(draw: random.Random, held: Corpus, registries: tuple[str, ...], filters: Iterable[tuple[str, ...]],
            count: int) -> list[dict[str, Any]]:
    """The searches of one repository: words by how common they are, sentences, odd words, every option."""
    words = held.common + held.middle + held.rare
    steps = [everywhere(word) for stratum in (held.common, held.middle, held.rare)
             for word in draw.sample(stratum, min(count, len(stratum)))]
    steps += [everywhere(*draw.sample(words, size)) for size in (2, 3, 5, 10, 10, 10, 20)]
    steps += [everywhere("--any", *draw.sample(words, size)) for size in (2, 5, 10, 10)]
    for sentence in [*QUESTIONS[:count], *draw.sample(held.sentences, min(count, len(held.sentences)))]:
        steps += [everywhere(*sentence.split()), everywhere("--any", *sentence.split())]
    steps.append(everywhere(QUESTIONS[0]))
    steps += [everywhere(*(words if isinstance(words, tuple) else (words,))) for words in ODD]
    steps += [everywhere("zyxglow"), everywhere("zyxglow", "ledger"), everywhere("--any", "zyxglow", "ledger")]
    for form in FORMS:
        steps += [everywhere(*form, draw.choice(held.common)), find(registries[0], *form, draw.choice(held.middle))]
    for registry in registries:
        steps += [find(registry, draw.choice(held.common)), find(registry), find(registry, "--plan"),
                  find(registry, "--any", *draw.sample(held.middle, 4))]
    steps += [find("--plan"), find(), find("no-such-registry", "ledger"), everywhere("--regex", "led[a-z]+r"),
              everywhere("--regex", "^#"), everywhere("--regex", "("), everywhere("--regex", "(?i)ledger$"),
              everywhere("--regex", "[0-9]{4}-[0-9]{2}")]
    return steps + [find(*argv) for argv in filters]


def briefs(draw: random.Random, held: Corpus, names: Iterable[str], count: int) -> list[dict[str, Any]]:
    """The briefs of one repository: entries of every Registry, sections long and short, names, every option."""
    steps = []
    chosen = []
    for prefix in sorted(held.ids):
        ids = sorted(set(held.ids[prefix]))
        chosen += draw.sample(ids, min(count, len(ids)))
    sections = [address for _, address in held.sections]
    chosen += sections[:3] + draw.sample(sections, min(3 * count, len(sections)))
    steps += [brief(address) for address in chosen]
    steps += [brief("--short", address) for address in draw.sample(chosen, min(2 * count, len(chosen)))]
    for block in ("cites", "cited-by", "outside-policy"):
        steps += [brief("--list", block, address) for address in draw.sample(chosen, min(count, len(chosen)))]
    pick = chosen[0]
    steps += [brief("--list", "cited-by", "--offset", "3", pick), brief("--verbose", pick),
              brief("--tree", "default", pick), brief("--tree", "staged", pick), brief("--tree", "HEAD~1", pick),
              brief("--tree", "no-such-revision", pick), brief(pick.lower()), brief(f"{pick}.99"),
              brief(re.sub(r"-(\d)", r"-0\1", pick)), brief(re.sub(r"-\d+", "-99999", pick)), brief("XX-1"),
              brief("no such name"), brief(""), brief("E-CITE-UNKNOWN"), brief("docs")]
    return steps + [brief(name) for name in names] + [brief("--short", name) for name in names]


def edited(repo: str, tag: str, document: str, entry: str, row_file: str, row: str, citer: str, old: str,
           same: str, registry: str, remote: bool, key: str) -> list[dict[str, Any]]:
    """The edits of one repository. `document` is the file of `entry`, which `old` stands in and `same`, of its length,
    does not; `row_file` ends with the heading row `row`; `citer` is a file that no Registry holds; `key` is the Registry
    whose title a new configuration changes. After an edit the first query is one it changes."""
    new = "\n\nThe zyxglow valve opens once.\n"
    probe = [everywhere("zyxglow"), brief(entry)]
    calm = everywhere("ledger")
    long = [
        ("append", [calm, brief(entry), everywhere("zyxglow"), edit("append", document, text=new), *probe, calm,
                    edit("replace", document, old="zyxglow", new="vexhume"), everywhere("zyxglow"),
                    everywhere("vexhume"), brief(entry), git("checkout", "--", document), everywhere("vexhume"),
                    brief(entry), calm]),
        ("same-size", [everywhere(old), everywhere(same), brief(entry),
                       edit("replace", document, old=old, new=same, stat="kept"), everywhere(same), everywhere(old),
                       brief(entry), edit("swap", document, old=same, new=old, stat="kept"), brief(entry),
                       everywhere(same)]),
        ("row", [brief(row), calm, edit("append", row_file, text=new), everywhere("zyxglow"), brief(row),
                 edit("crlf", row_file), brief(row), everywhere("zyxglow"),
                 edit("write", row_file, text="# Nothing\n"), brief(row), calm, git("checkout", "--", row_file),
                 brief(row), calm]),
        ("gone", [brief(entry), edit("delete", document), brief(entry), calm, find(registry, "--plan"),
                  git("checkout", "--", document), brief(entry),
                  edit("move", document, to=document.replace(".md", "-moved.md")), brief(entry), everywhere(old),
                  git("add", "-A"), brief(entry), brief("--tree", "staged", entry), calm]),
        ("staged", [brief(entry), edit("append", document, text=new), git("add", document),
                    git("checkout", "HEAD", "--", document), *probe, edit("append", document, text=new),
                    git("add", document), git("restore", "--worktree", "--source=HEAD", document), *probe,
                    everywhere("--tree", "staged", "zyxglow"), everywhere("--tree", "default", "zyxglow"),
                    everywhere("--tree", "worktree", "zyxglow"), everywhere("--tree", "HEAD", "zyxglow"),
                    git("reset", "-q"), everywhere("--tree", "staged", "zyxglow"), *probe]),
        ("commit", [*probe, edit("append", document, text=new), *probe, git("commit", "-qam", "one"), *probe,
                    everywhere("--tree", "HEAD", "zyxglow"), everywhere("--tree", "HEAD~1", "zyxglow"),
                    everywhere("--tree", "default", "zyxglow"),
                    *([git("push", "-q", "origin", "HEAD:main"), everywhere("--tree", "default", "zyxglow"), *probe]
                      if remote else []),
                    git("commit", "-q", "--amend", "-m", "two"), *probe, git("reset", "-q", "--hard", "HEAD~1"),
                    *probe, everywhere("--tree", "HEAD", "zyxglow")]),
        ("branches", [git("checkout", "-q", "-b", "side"), edit("append", document, text=new),
                      git("commit", "-qam", "side"), *probe, git("checkout", "-q", "main"), *probe,
                      git("checkout", "-q", "side"), *probe, everywhere("--tree", "main", "zyxglow"),
                      git("checkout", "-q", "--detach", "main"), *probe, brief("--tree", "side", entry)]),
        ("restart", [*probe, {"engine": "stop"}, edit("append", document, text=new), *probe, {"engine": "stop"},
                     edit("replace", document, old="zyxglow", new="vexhume", stat="kept"), *probe,
                     everywhere("vexhume"), {"engine": "stop"}, git("checkout", "--", document),
                     everywhere("vexhume"), brief(entry), edit("delete", ".git/tessera/index"), calm, brief(entry)]),
        ("citers", [brief(entry), brief("--list", "cited-by", entry),
                    edit("append", citer, text=f"\nSee {entry} and {row}.\n"), brief(entry),
                    brief("--list", "cited-by", row), edit("write", "docs/loose.md", text=f"# Loose\n\n{entry}, zyxglow.\n"),
                    brief(entry), everywhere("zyxglow"), git("add", "docs/loose.md"), brief(entry),
                    brief("--short", entry), git("rm", "-qf", "docs/loose.md"), brief(entry),
                    git("checkout", "--", citer), brief("--list", "cited-by", entry)]),
        ("declared", [find("--plan"), brief(entry),
                      edit("replace", ".tessera/registries.toml", old=f'title = "{key}"', new='title = "Zyxglow papers"'),
                      find("--plan"), brief(entry), git("commit", "-qam", "title"), find("--plan"), brief(entry),
                      *([git("push", "-q", "origin", "HEAD:main"), find("--plan"), brief(entry), calm] if remote else []),
                      edit("append", ".tessera/registries.toml", text="\n[nonsense\n"), find("--plan"), brief(entry)]),
        ("bytes", [edit("write", document + ".tmp", hex="fffe00"), brief(entry), edit("delete", document + ".tmp"),
                   edit("crlf", document), brief(entry), everywhere(old), git("checkout", "--", document),
                   edit("link", document, to="/dev/null"), brief(entry), everywhere(old), edit("delete", document),
                   git("checkout", "--", document), edit("write", document, hex="23 20 ff fe 0a 0a 7a 79 78 67 6c 6f 77"),
                   *probe, edit("write", document, text=""), *probe]),
        ("trees", [git("worktree", "add", "-q", "-b", "second", "../second"),
                   edit("append", f"../second/{document}", text=new), {**everywhere("zyxglow"), "cwd": "../second"},
                   everywhere("zyxglow"), {**brief(entry), "cwd": "../second"}, brief(entry),
                   {**everywhere("ledger"), "cwd": "docs"}, edit("append", document, text="\nAnd vexhume.\n"),
                   {**everywhere("vexhume"), "cwd": "../second"}, everywhere("vexhume"),
                   {**brief(entry), "cwd": "docs"}]),
        ("many", [step for index in range(8) for step in
                  (edit("append", document if index % 2 else row_file, text=f"\nzyxglow{index} zyxglow.\n"),
                   everywhere("zyxglow") if index % 3 else brief(entry if index % 2 else row))]),
        ("together", [{"together": [["find", "--every-registry", "ledger"], ["brief", entry],
                                    ["find", "--every-registry", old], ["brief", row], ["find", "--plan"],
                                    ["find", "--every-registry", "ledger", "entry"]]},
                      edit("append", document, text=new),
                      {"together": [["find", "--every-registry", "zyxglow"], ["brief", entry],
                                    ["find", "--every-registry", "zyxglow", "--json"], ["brief", "--short", entry]]},
                      *probe]),
        ("door", [{"mcp": [["find", {"words": ["ledger"]}], ["brief", {"address": entry}], ["brief", {"address": row}],
                           ["find", {"words": QUESTIONS[1].split(), "any": True}]]},
                  edit("append", document, text=new),
                  {"mcp": [["find", {"words": ["zyxglow"]}], ["brief", {"address": entry}]]}]),
        ("ledger", [brief(entry), brief(row), git("update-ref", "-d",
                                                  f"refs/tessera/{'fetched/origin' if remote else 'alloc'}/{registry}"),
                    brief(entry), everywhere(old), find("--plan")]),
    ]
    return [{"name": f"{tag}-{name}", "repo": repo, "steps": steps} for name, steps in long]


def ranked(tag: str, repo: str, held: Corpus, count: int = 24) -> dict[str, Any]:
    """The order of a hundred hits, where a score off by the least unit shows: the deepest list `find` gives."""
    draw = random.Random(f"{tag} ranked")
    words = held.common + held.middle
    return {"name": f"{tag}-ranked", "repo": repo, "steps": [
        everywhere("--any", "--list", "--max-results", "100", "--offset", str(100 * (index % 3)),
                   *draw.sample(words, 2 + index % 9)) for index in range(count)]}


def knowledge(draw: random.Random, held: Corpus, repo: str, tag: str, file: str, registries: tuple[str, ...],
              filters: Iterable[tuple[str, ...]], names: Iterable[str], entry: str) -> list[dict[str, Any]]:
    steps = queries(draw, held, registries, filters, 5) + briefs(draw, held, names, 2)
    folder = ".tessera/kb"
    turned = [everywhere("ledger"), brief(entry), {"engine": "stop"}, everywhere("ledger"), brief(entry),
              edit("move", f"{folder}/{file}", to=f"{folder}/kept"), everywhere("ledger"), brief(entry),
              {"engine": "stop"}, everywhere("ledger"), brief(entry), edit("move", f"{folder}/kept", to=f"{folder}/{file}"),
              {"engine": "stop"}, brief(entry), {"mcp": [["find", {"words": ["ledger"]}], ["brief", {"address": entry}]]}]
    return split(f"{tag}-read", repo, steps) + [{"name": f"{tag}-folder", "repo": repo, "steps": turned}]


def bench(draw: random.Random, held: Corpus) -> dict[str, Any]:
    """The benchmark's queries by row, none twice. `one` is drawn from every stratum of commonness, `longest` is the
    longest section of the decision records and `long` the twenty after it; a row of `seven` or `several` is asked in
    a row. `change` names what the first answers are asked after: each document edited, with an entry that holds it."""
    words = held.common + held.middle + held.rare
    asked = [sentence.split() for sentence in [*QUESTIONS, *draw.sample(held.sentences, 53)]]
    entries = [entry for prefix in ("AC", "ADR", "RUL", "UG", "UC") for entry in sorted(set(held.ids.get(prefix, ())))]
    draw.shuffle(entries)
    records = [address for _, address in held.sections if address.startswith("ADR-")]
    forms = [("--any", *words[:3]), ("--list", held.common[3]), ("--max-results", "100", held.common[5]),
             ("--order", "address", held.common[7]), ("--offset", "12", held.common[9]), ("--regex", "led[a-z]+r"),
             ("--json", held.common[11]), ("--tree", "default", held.common[13]), ("--tree", "HEAD", held.common[15])]
    named = [("adr", "ledger"), ("AC", "budget"), ("rulings", "--where", "Date > 2026-12-01", "ledger"), ("adr",),
             ("adr", "--section", "Decision", "cache"), ("--plan",), ("user-guide", "--plan"),
             ("acceptance", "--where", "state = retired", "--list")]
    return {
        "repo": "tessera",
        "find": {"one": [[word] for word in draw.sample(held.common, 10) + draw.sample(held.middle, 10)
                         + draw.sample(held.rare, 10)],
                 "ten": [draw.sample(words, 10) for _ in range(20)],
                 "sentence": asked[:30],
                 "nothing": [[f"zyxglow{index}"] for index in range(10)],
                 "forms": [["--every-registry", *form] for form in forms] + [list(form) for form in named]},
        "find.seven": [asked[30 + index * ADJACENT:30 + (index + 1) * ADJACENT] for index in range(5)],
        "brief": {"short": [[entry] for entry in entries[:30]], "longest": [[records[0]]],
                  "long": [[address] for address in records[1:21]],
                  "forms": [["--short", records[0]], ["--short", entries[30]], ["--json", records[2]],
                            ["--list", "cited-by", "ADR-3"], ["--list", "cites", "ADR-26"], ["Derived index"],
                            ["Citation"], ["--tree", "default", entries[31]], ["--verbose", entries[32]],
                            ["--tree", "HEAD", records[4]]]},
        "brief.several": [[[entry] for entry in entries[40 + index * ADJACENT:40 + (index + 1) * ADJACENT]]
                          for index in range(5)],
        "change": [["docs/adr/ADR-003-one-engine-per-clone-thin-doors.md", "ADR-3"],
                   ["docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md", "ADR-26"],
                   ["docs/user-guide/004-brief.md", "UG-4"], ["docs/rulings.md", None],
                   ["docs/acceptance-criteria.md", None]],
        "wide": sorted(path for path in held.texts if path.startswith("docs/user-guide"))[:20]}


TESSERA = ("acceptance", "adr", "cases", "examples", "kb-guide", "rulings", "user-guide", "user-guide-depth", "lexicon")
TESSERA_FILTERS = (
    ("adr", "--n", "2..9", "cache", "ledger"), ("adr", "--section", "Decision", "cache"), ("adr", "--n", "3"),
    ("adr", "--title", "ledger"), ("adr", "--heading", "engine", "--depth", "1..2"), ("adr", "--kind", "item", "ledger"),
    ("rulings", "--where", "Date > 2026-12-01", "ledger"), ("rulings", "--where", "Date", "--list"),
    ("rulings", "--where", "!Date"), ("rulings", "--where", "Informs cites ADR-3"), ("rulings", "--where", "Nope = 1"),
    ("adr", "--where", "state = active"), ("acceptance", "--where", "state = retired", "--list"),
    ("adr", "--where", "superseded-by"), ("AC", "budget"), ("acceptance", "--n", "77..80,500..", "budget"),
    ("--n", "3", "ledger"), ("--every-registry", "--section", "Decision", "ledger"), ("adr", "--section", "Nope"))
TESSERA_NAMES = ("Derived index", "derived index", "RAG", "Retrieval-Augmented Generation", "Citation", "Ledger", "Tessera")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--seed", type=int, default=20261222)
    args = parser.parse_args()
    (args.out / "cases").mkdir(parents=True, exist_ok=True)
    draw = random.Random(args.seed)
    tessera, rows, decisions = corpus("tessera"), corpus("rows"), corpus("decisions")
    adr = "docs/adr/ADR-003-one-engine-per-clone-thin-doors.md"
    sets = {
        "tessera": split("tessera-find", "tessera", queries(draw, tessera, TESSERA, TESSERA_FILTERS, 8))
        + split("tessera-brief", "tessera", briefs(draw, tessera, TESSERA_NAMES, 5))
        + edited("tessera", "tessera", adr, "ADR-3", "docs/rulings.md", "RUL§214", "README.md", "engine", "enzine", "adr",
                 True, "Architecture decision records"),
        "rows": split("rows-find", "rows", queries(
            draw, rows, ("tasks", "assets", "risks", "specs", "lexicon"),
            (("tasks", "--where", "Owner = north", "--list"), ("tasks", "--where", "!Owner"), ("tasks", "--where", "Owner != south", "ledger"),
             ("tasks", "--where", "Owner = east"), ("assets", "--n", "5..9"), ("risks", "--title", "pump"),
             ("specs", "--kind", "item"), ("specs", "--depth", "2"), ("specs", "--section", "2.1"),
             ("tasks", "--heading", "Steps", "first")), 8))
        + split("rows-brief", "rows", briefs(draw, rows, (
            "Ledger", "the book", "register", "Heat pump", "pump", "Façade", "façade", "Shard", "partition", "RISK-1",
            "RISK-5", "TERM§1", "SPEC-1.D1", "SPEC-2.1.D2", "AS-7"), 6))
        + edited("rows", "rows", "docs/specs/SPEC-001-specification-1.md", "SPEC-1", "docs/tasks.md", "TK§40", "README.md",
                 "Scope", "Scape", "specs", True, "Specifications"),
        "decisions": split("decisions-find", "decisions", queries(
            draw, decisions, ("adr", "rulings", "glossary", "notes"),
            (("adr", "--where", "Status != superseded", "cache"), ("adr", "--where", "Status = done"), ("adr", "--n", "5", "--order", "address", "cache"),
             ("adr", "--where", "state = retired"), ("adr", "--where", "superseded-by"), ("rulings", "--where", "Date < 2026-02-15"),
             ("rulings", "--where", "Informs cites ADR-2"), ("notes", "needle"), ("notes", "--kind", "item"), ("adr", "--list", "cache"),
             ("adr", "--list", "--offset", "100", "cache")), 6))
        + split("decisions-brief", "decisions", briefs(draw, decisions, ("Ledger", "GLO-1"), 6))
        + edited("decisions", "decisions", "docs/adr/ADR§1.md", "ADR-1", "docs/rulings.md", "RULE§4", "src/cache.py", "Expiry",
                 "Expire", "adr", False, "Decisions"),
        "knowledge": knowledge(draw, tessera, "tessera-kb", "kb", "public.kb.zip", TESSERA, TESSERA_FILTERS[:12],
                               TESSERA_NAMES, "ADR-3"),
    }
    for name, tag, repo, held in (("tessera", "tessera", "tessera", tessera), ("rows", "rows", "rows", rows),
                                  ("decisions", "decisions", "decisions", decisions),
                                  ("knowledge", "kb", "tessera-kb", tessera)):
        sets[name].append(ranked(tag, repo, held))
    for name, sequences in sets.items():
        text = ",\n".join(json.dumps(coded(sequence), ensure_ascii=False) for sequence in sequences)
        (args.out / "cases" / f"{name}.json").write_text(f"[\n{text}\n]\n", "utf-8")
        print(f"{name}: {len(sequences)} sequences, {sum(len(item['steps']) for item in sequences)} steps")
    (args.out / "bench.json").write_text(json.dumps(coded(bench(draw, tessera)), ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
