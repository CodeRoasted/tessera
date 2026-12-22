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
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prompts import KINDS, LENGTHS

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
        self.titles: list[str] = []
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
                named = re.match(r"[A-Z]+-\d+ ?(?:—|:) ([^{`]{8,80})$", title)
                if named:
                    self.titles.append(named[1].strip())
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
        if not any(folder.is_dir() for folder in folders):
            folders = [Path(scratch)]
        held = Corpus({str(path.relative_to(scratch)): path.read_text("utf-8", "replace")
                       for folder in folders for path in sorted(folder.rglob("*.md"))})
    # A repository whose files do not show their ids to this reader says how many entries each prefix has.
    for prefix, count in spec.get("entries", {}).items():
        held.ids.setdefault(prefix, [f"{prefix}-{number}" for number in range(1, count + 1)])
    held.sections = held.sections or [(1, f"{entry}.1") for ids in held.ids.values() for entry in ids]
    held.sentences = held.sentences or [line for text in held.texts.values() for line in text.split("\n")
                                        if len(line) > 40 and line[0] not in "#|*"]
    return held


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


def hint(prompt: str) -> dict[str, Any]:
    return {"hint": prompt}


ODD_PROMPTS = (
    "", " ", "hello", "What is this repository about?", "Fix the bug in E-CHECK-LEDGER, please.", "🙂 東京 façade",
    "Look at `ledger` and at ```\nthe Derived index\n``` in the log.", "the the the the", "ISO-8601 and UTF-8 and SHA-256",
    "see\tthe\nledger\r\nnow", "\"quoted words\" and 'the Ledger'", "word " * 400, "HTTP-404 is no entry; neither is XX-12.",
    "Run tessr brief on it.\n\n1. first\n2. second", "ledger", "LEDGER", "\\ | * ( [ {")


def prompts(draw: random.Random, held: Corpus, names: Iterable[str], count: int) -> list[str]:
    """What a person writes to an agent: ids, sections, names, titles whole, cut and misspelled, and none of them."""
    ids = sorted({entry for each in held.ids.values() for entry in each})
    sections = [address for _, address in held.sections]
    out = []
    for _ in range(count):
        one, two = draw.sample(ids, 2)
        out += [f"Why does {one} say what it says, and does {two} agree?", f"Rewrite {draw.choice(sections)}.",
                f"compare {one.lower()} with {one.split('-')[0]} {one.split('-')[1]} and {two}, {one}",
                f"I read {re.sub('-', '-0', one)} and {one}99 yesterday"]
        if held.titles:
            title = draw.choice(held.titles)
            words = title.split()
            at = draw.randrange(len(title) - 1)
            out += [f"What was decided about {title}?", f"tell me about {' '.join(words[:max(2, len(words) // 2)])}",
                    f"where is {title[:at] + title[at + 1:]} written", f"{title.upper()}!"]
        if held.sentences:
            out.append(draw.choice(held.sentences))
        out.append(f"{' '.join(draw.sample(held.common, 4))} {one} {draw.choice(held.rare or held.common)}")
    out.append("Compare " + ", ".join(draw.sample(ids, min(9, len(ids)))) + ".")
    for name in names:
        out += [f"What is {name}?", f"does the {name.lower()} matter, or {name[:-1]}?", f"{name}s and {name}"]
    return [*out, *ODD_PROMPTS]


CRASHED = ("{id}.nowhere", "{padded}.nowhere", "{prefix}-0777", "{prefix}-022", "{prefix}-" + "9" * 4300,
           "{prefix}-0" + "9" * 4301, "UTF-" + "9" * 4301)
"""The spans of the baseline's three crash families, and beside them ones it answers: a crash is no expected answer, so
the oracle judges these once a build that answers them is the hint's reference."""


def long(kind: str, characters: int, seed: str, corpus_name: str, names: Iterable[str], **around: str) -> dict[str, Any]:
    """The recipe of a long message (`prompts.py`), between `lead` and `last`."""
    return {"kind": kind, "characters": characters, "seed": seed, "corpus": corpus_name, "names": list(names), **around}


def hinted(tag: str, repo: str, held: Corpus, names: Iterable[str], count: int, source: str, document: str | None = None,
           entry: str = "", row_file: str = "") -> list[dict[str, Any]]:
    """The hint's cases of one repository: short prompts, the six lengths in each kind, the longest again from a
    stopped engine, and, where the repository can be edited, answers across the edits a hint depends on."""
    draw = random.Random(f"{tag} hint")
    names = list(names)
    steps = [hint(prompt) for prompt in prompts(draw, held, names, count)]
    steps.append({"mcp": [["hint", {"text": step["hint"]}] for step in draw.sample(steps[:-len(ODD_PROMPTS)], 6)]})
    out = split(f"{tag}-hint", repo, steps, 25)
    for kind in KINDS:
        out.append({"name": f"{tag}-hint-long-{kind}", "repo": repo, "steps": [
            hint(long(kind, characters, "public", source, names)) for characters in LENGTHS]})
    ids = sorted({each for found in held.ids.values() for each in found})
    one, two = draw.sample(ids, 2)
    spans = [span.format(id=one, padded=one.replace("-", "-0"), prefix=one.split("-")[0]) for span in CRASHED]
    out.append({"name": f"{tag}-hint-edges", "repo": repo, "steps": [
        *(hint(times(letter, (32768 - len(f" {one}")) // len(letter.encode()), f" {one}")) for letter in ("x", "é", "x\n")),
        *(hint(f"what does {span} say about {two}?") for span in spans),
        # Several names in one message, long and short, in both orders: the one place where their rank shows.
        hint(f"the {', the '.join(names)} and {one}"), hint(f"{two}, the {', the '.join(reversed(names))}"),
        hint(f"the {names[-1]} before the {names[0]}")]})
    cold = []
    for characters in (100, 32_000, 300_000):
        cold += [{"engine": "stop"}, hint(long("typed", characters, "cold", source, names))]
    out.append({"name": f"{tag}-hint-cold", "repo": repo, "steps": cold})
    if document is None:
        return out
    name = names[0]
    ask = [hint(f"Is {entry} still true?"), hint("the zyxglow valve opens once"), hint(f"what is {name}")]
    title = f"# {entry} — The zyxglow valve opens once\n"
    row = f"\n## {entry.split('-')[0]}-9999 — The zyxglow valve opens once\n"
    short = [*ask, edit("write", document, text=title + "\nText.\n"), *ask, git("commit", "-qam", "title"), *ask,
             git("checkout", "-q", "-b", "side", "HEAD~1"), *ask, git("checkout", "-q", "main"), *ask,
             edit("replace", document, old="zyxglow", new="vexhume", stat="kept"), *ask,
             hint("the vexhume valve opens once"), {"engine": "stop"}, git("reset", "-q", "--hard", "HEAD~1"), *ask,
             edit("delete", document), *ask, git("checkout", "--", document), *ask, edit("append", row_file, text=row),
             *ask, edit("replace", ".tessera/registries.toml", old='title = "', new='title = "Zyxglow '), *ask]
    out.append({"name": f"{tag}-hint-edits", "repo": repo, "steps": short})
    far = [hint(long("typed", characters, "edited", source, names, last=f" The zyxglow valve opens once in {entry}."))
           for characters in (2_000, 32_000)]
    out.append({"name": f"{tag}-hint-long-edits", "repo": repo, "steps": [
        *far, edit("write", document, text=title + "\nText.\n"), *far,
        edit("replace", document, old="zyxglow", new="vexhume", stat="kept"), *far, git("commit", "-qam", "title"),
        edit("swap", document, old="vexhume", new="zyxglow"), *far, git("stash", "-q"), *far,
        git("reset", "-q", "--hard", "HEAD~1"), *far]})
    return out


def scripts(repo: str, documents: list[tuple[str, str]], folder: str, asked: Any) -> list[tuple[str, list[dict[str, Any]]]]:
    """Changes of a clone that a reader of part of it can miss, each a script that ends where it began. `documents` are
    files and their entries, `folder` the directory that holds them, `asked` the questions about a word and an entry.

    What the scripts do is taken from the design's own model of which changes its watch sees; here each is judged by the
    answers that follow it, whatever a build watches."""
    home = "../../../home"
    out: list[tuple[str, list[dict[str, Any]]]] = []

    def script(name: str, build: Any) -> None:
        number = len(out)
        path, entry = documents[number % len(documents)]
        word = f"zyx{chr(97 + number // 26)}{chr(97 + number % 26)}w"
        out.append((name, [*build(path, entry, word, f"\nThe {word} opens.\n", asked(word, entry)),
                           git("reset", "-q", "--hard"), git("clean", "-qfdx"), *asked(word, entry)]))

    script("same-times", lambda path, entry, word, line, ask: [
        edit("append", path, text=line.replace(word, "qqqqq")), *ask,
        edit("replace", path, old="qqqqq", new=word, stat="kept"), *ask])
    script("renamed-over", lambda path, entry, word, line, ask: [
        edit("append", path, text=line.replace(word, "qqqqq")), *ask, edit("swap", path, old="qqqqq", new=word), *ask])
    script("hard-link", lambda path, entry, word, line, ask: [
        edit("hardlink", path, to="../outside.md"), *ask, edit("append", "../outside.md", text=line), *ask,
        edit("delete", "../outside.md")])
    script("folder-moved-in", lambda path, entry, word, line, ask: [
        edit("write", "../loaded/deep/loose.md", text=f"# Loose\n\n{entry} {word}\n"), *ask,
        edit("move", "../loaded", to="docs/made"), *ask, edit("append", "docs/made/deep/loose.md", text=f"\n{entry}\n"), *ask,
        edit("move", "docs/made/deep", to="docs/shallow"), *ask])
    script("empty-folder-filled", lambda path, entry, word, line, ask: [
        edit("mkdir", "docs/empty/inner"), *ask, edit("write", "docs/empty/inner/a.md", text=f"{entry} {word}\n"), *ask])
    script("folder-gone", lambda path, entry, word, line, ask: [
        edit("move", folder, to=folder + "-away"), *ask, edit("move", folder + "-away", to=folder), *ask,
        edit("delete", folder), *ask, git("checkout", "--", folder), *ask])
    script("excluded-in-clone", lambda path, entry, word, line, ask: [
        edit("write", "docs/new.md", text=f"{entry} {word}\n"), *ask,
        edit("append", ".git/info/exclude", text="docs/new.md\n"), *ask,
        edit("write", ".git/info/exclude", text="\n"), *ask])
    script("ignored-in-tree", lambda path, entry, word, line, ask: [
        edit("write", "docs/new.md", text=f"{entry} {word}\n"), *ask, edit("write", ".gitignore", text="*.md\n"), *ask,
        edit("write", "docs/.gitignore", text="!new.md\n"), *ask, edit("delete", ".gitignore"), *ask])
    script("ignored-at-home", lambda path, entry, word, line, ask: [
        edit("write", "docs/new.md", text=f"{entry} {word}\n"), *ask,
        edit("write", f"{home}/.config/git/ignore", text="new.md\n"), *ask,
        edit("write", f"{home}/.config/git/ignore", text="\n"), *ask])
    script("included-configuration", lambda path, entry, word, line, ask: [
        edit("write", "docs/new.md", text=f"{entry} {word}\n"), edit("write", f"{home}/hidden", text="new.md\n"),
        git("config", "include.path", "../../../../home/more"), *ask,
        edit("write", f"{home}/more", text="[core]\n\texcludesFile = ~/hidden\n"), *ask, edit("delete", f"{home}/more"),
        *ask, git("config", "--unset", "include.path")])
    script("nested-clone", lambda path, entry, word, line, ask: [
        edit("write", "docs/nested/a.md", text=f"{entry} {word}\n"), *ask, git("init", "-q", "docs/nested"), *ask,
        edit("delete", "docs/nested"), *ask])
    script("linked-document", lambda path, entry, word, line, ask: [
        edit("write", "../target.md", text=f"# {entry} — Linked\n\n{word}\n"), edit("link", path, to="../../../target.md"),
        *ask, edit("append", "../target.md", text=f"\n{word} {word}\n"), *ask, git("checkout", "--", path), *ask])
    script("index-alone", lambda path, entry, word, line, ask: [
        edit("append", path, text=line), git("add", path), *ask, git("rm", "-q", "--cached", path), *ask,
        git("reset", "-q"), *ask])
    script("assumed-unchanged", lambda path, entry, word, line, ask: [
        *ask, git("update-index", "--assume-unchanged", path), edit("append", path, text=line), *ask,
        git("update-index", "--no-assume-unchanged", path), *ask])
    script("stashed", lambda path, entry, word, line, ask: [
        edit("append", path, text=line), edit("write", "docs/new.md", text=f"{entry} {word}\n"), *ask,
        git("stash", "-q", "-u"), *ask, git("stash", "pop", "-q"), *ask])
    script("replaced-commit", lambda path, entry, word, line, ask: [
        edit("append", path, text=line), git("commit", "-qam", word), *ask, git("replace", "HEAD", "HEAD~1"), *ask,
        git("replace", "-d", "HEAD"), *ask, git("reset", "-q", "--hard", "HEAD~1")])
    script("packed", lambda path, entry, word, line, ask: [
        git("branch", "deep/er"), git("pack-refs", "--all"), *ask, git("gc", "-q"), *ask,
        git("branch", "-D", "deep/er"), *ask])
    script("head-moved-alone", lambda path, entry, word, line, ask: [
        edit("append", path, text=line), git("commit", "-qam", word), *ask, git("update-ref", "HEAD", "HEAD~1"), *ask,
        git("symbolic-ref", "HEAD", "refs/heads/none"), *ask, git("symbolic-ref", "HEAD", "refs/heads/main")])
    script("attributes", lambda path, entry, word, line, ask: [
        edit("write", ".git/info/attributes", text="*.md eol=crlf\n"), *ask, edit("append", path, text=line), *ask,
        edit("write", ".git/info/attributes", text="\n"), *ask])
    script("file-for-folder", lambda path, entry, word, line, ask: [
        edit("delete", path), edit("write", path + "/inner.md", text=f"{entry} {word}\n"), *ask, edit("delete", path),
        edit("write", path, text=f"# {entry} — Back\n\n{word}\n"), *ask])
    script("no-permission", lambda path, entry, word, line, ask: [
        edit("append", path, text=line), edit("mode", path, mode=0), *ask, edit("mode", path, mode=0o644), *ask])
    return out


PIECES = ("para", "", "- item", "  held", "```", "~~~", "<div>", "<pre>", "<!--", "---", "===", "    code", "1. one",
          "> quote", "|---|", "[ref]: x", "# top", "## 7. More", "\\")
"""One line each, chosen because the lines after it can change their meaning with it."""


def cuts(tag: str, path: str, entry: str, asked: Any, count: int) -> list[dict[str, Any]]:
    """Edits of one line that change how the lines after it are read: a fence opened, a comment left open, an underline
    that makes a heading. The kinds of line are those the design's model of a narrow parse tries; a build that reads
    again only the piece edited answers these wrong."""
    draw = random.Random(f"{tag} cuts")
    steps: list[dict[str, Any]] = []
    for number in range(count):
        first, then = draw.sample(PIECES, 2)
        around = draw.choice(PIECES)
        word = f"zyxc{chr(97 + number // 26)}{chr(97 + number % 26)}"

        def text(piece: str) -> str:
            head = "" if number % 5 else piece + "\n"
            return (f"{head}# {entry} — Cut {word}\n\n{around}\n{piece}\n## 1. Part\n\n{word} {entry}\n\n"
                    f"### 1.1. Below\n\n- D1. {word}\n{piece}\n\n## 2. Rest\n\n{word} [ref]\n")
        steps += [edit("write", path, text=text(first)), *asked(word, entry)[:1],
                  edit("write", path, text=text(then)), *asked(word, entry), *asked(word, f"{entry}.1")[1:]]
    return steps


def churned(tag: str, repo: str, documents: list[tuple[str, str]], folder: str, cut_count: int,
            hints: bool) -> list[dict[str, Any]]:
    """`scripts` in two orders and `cuts`, asked of `find` and `brief`, or of the hint."""
    def asked(word: str, entry: str) -> list[dict[str, Any]]:
        if hints:
            return [hint(f"what of {entry} and the {word}?")]
        return [everywhere(word), brief(entry)]

    label = f"{tag}-hint" if hints else tag
    draw = random.Random(f"{label} churn")
    held = scripts(repo, documents, folder, asked)
    out = []
    for order in range(1 if hints else 2):
        draw.shuffle(held)
        for index in range(0, len(held), 7):
            out.append({"name": f"{label}-churn-{order + 1}-{index // 7 + 1}", "repo": repo,
                        "steps": [step for _, steps in held[index:index + 7] for step in steps]})
    path, entry = documents[0]
    return out + split(f"{label}-cuts", repo, cuts(label, path, entry, asked, cut_count), 40)


def times(text: str, count: int, then: str = "") -> dict[str, Any]:
    return {"text": text, "times": count, "then": then}


def raw(*argv: Any, given: Any = None, tty: bool = False) -> dict[str, Any]:
    return {"raw": list(argv), **({"given": given} if given is not None else {}), **({"tty": True} if tty else {})}


def event(prompt: Any) -> dict[str, str]:
    return {"hex": json.dumps({"session_id": "judge", "cwd": "/", "hook_event_name": "UserPromptSubmit",
                               "prompt": prompt}).encode().hex()}


def noise(draw: random.Random, words: list[str], size: int) -> bytes:
    """Bytes a compiled reader and Python can read differently: words, NUL, invalid and overlong UTF-8, combining marks,
    letters whose lower case has another length, and each line end."""
    pieces = [b"\0", b"\xff", b"\xc3", b"\xc0\xaf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x80\xa8", "é".encode(),
              "é".encode(), "İ".encode(), "ß".encode(), "K".encode(), "東".encode(), "🙂".encode(), b"\r", b"\n", b"\t",
              b"\x0b", b"\x85", b"\x7f", b"-", b"_", b"'", b'"', b"`", b".", b"\\"]
    out = b""
    while len(out) < size:
        out += draw.choice(words).encode() if draw.random() < 0.5 else draw.choice(pieces)
        out += b" " if draw.random() < 0.4 else b""
    return out[:size]


def fuzzed(tag: str, repo: str, held: Corpus, path: str, entry: str, count: int) -> list[dict[str, Any]]:
    """`find` and `brief` on the inputs where a compiled part and Python part ways: bytes that are no UTF-8, nothing,
    and very long words, in the command and in the documents, on a pipe and on a terminal."""
    draw = random.Random(f"{tag} native")
    words = held.common + held.middle + held.rare[:200] + [entry]
    steps: list[dict[str, Any]] = [
        raw("find", "--every-registry", ""), raw("brief", ""), raw("find", "--every-registry", "", ""),
        raw("find", "--every-registry", {"hex": "ff"}), raw("brief", {"hex": "41ff2d31"}), raw("find", {"hex": "ff"}, "a"),
        raw("find", "--every-registry", times("a", 100_000)), raw("brief", times("a", 100_000)), raw("brief", times("0", 5_000, entry)),
        raw("find", "--every-registry", *draw.choices(words, k=1_500)), raw("find", "--every-registry", "--any", *draw.choices(words, k=1_500)),
        raw("find", "--every-registry", words[0], tty=True), raw("brief", entry, tty=True), raw("brief", "--json", entry, tty=True),
        raw("brief", "no such name", tty=True), raw("find", "--color", "never", "--every-registry", words[1], tty=True),
        raw("find", "--color", "always", "--every-registry", words[1]), raw("brief", "--nonsense", entry), raw("find", "--help"),
        raw("brief", "--help", tty=True)]
    for number in range(count):
        size = draw.choice((1, 2, 3, 4, 8, 20, 60, 300))
        given = [{"hex": noise(draw, words, size).replace(b"\0", b"").decode("utf-8", "ignore").encode().hex() or "20"} for _ in range(draw.choice((1, 1, 2, 5)))]
        steps.append(raw("brief", *given[:1]) if number % 4 == 3 else
                     raw("find", "--every-registry", *(["--any"] if number % 2 else []), "--", *given))
    out = split(f"{tag}-native", repo, steps, 25)
    head = f"# {entry} — Bytes\n\n".encode()
    written = []
    for size in (0, 1, 50, 400, 3_999, 4_001, 70_000, 300_000):
        data = b"" if size == 0 else head + noise(draw, words, size) + b"\n\nzyxglow\n"
        written += [edit("write", path, hex=data.hex()) if size < 5_000 else
                    edit("write", path, text=f"# {entry} — Long\n\n" + "zyxglow", times=size // 7),
                    everywhere("zyxglow"), brief(entry), everywhere("--any", draw.choice(words), draw.choice(words)),
                    everywhere("--any", "é", "ß", "東京")]
    ends = []
    for size in (4_000, 33_000, 66_000, 300_000):
        ends += [edit("write", path, text=f"{words[0]} é ", times=size // len(f"{words[0]} é ".encode()), then=f"zyxlast\n\n{entry}\n"),
                 everywhere("zyxlast"), everywhere("--any", "zyxlast", words[0]),
                 raw("find", "--every-registry", "--any", *["zyxnone"] * (size // 80), "zyxlast")]
    return [*out, {"name": f"{tag}-native-documents", "repo": repo, "steps": written},
            {"name": f"{tag}-native-ends", "repo": repo, "steps": ends}]


def hint_fuzzed(tag: str, repo: str, held: Corpus, entry: str, count: int) -> list[dict[str, Any]]:
    """The hint on the same bytes: its text on standard input, and the hook's event broken in each way."""
    draw = random.Random(f"{tag} hint native")
    words = held.common + held.middle + held.titles + [entry, entry.lower()]
    plain_, hook = ("system", "hint", "--json", "-"), ("system", "hint", "--hook", "claude-code")
    steps = [raw(*plain_, given={"hex": ""}), raw(*plain_, given={"hex": "00"}), raw(*plain_, given={"hex": "ff"}),
             raw(*plain_, given={"hex": (f"{entry} \0 {entry}".encode() + b"\xc3").hex()}), raw("system", "hint", ""),
             raw("system", "hint", entry, tty=True), raw("system", "hint", {"hex": "ff"}),
             *(raw(*hook, given=given) for given in (
                 {"hex": ""}, {"hex": "ff"}, {"hex": b"{}".hex()}, {"hex": b"[]".hex()}, {"hex": b'{"prompt": 3}'.hex()},
                 {"hex": b'{"prompt": "\xff"}'.hex()}, {"hex": b'{"prompt": "a"'.hex()}, event(""), event(f"{entry}\0{entry}"),
                 event(f"\ud800 {entry}"), event(f"\ufeff{entry}"), {"hex": "efbbbf" + event(entry)["hex"]},
                 {"hex": json.dumps({"prompt": f"é {entry}"}, ensure_ascii=False).encode("utf-16").hex()}))]
    for _ in range(count):
        data = noise(draw, words, draw.choice((5, 40, 200, 1_000, 5_000)))
        text = data.decode("utf-8", draw.choice(("replace", "ignore")))
        steps += [hint(text), raw(*plain_, given={"hex": data.hex()})]
    ends = [hint(times(text, (size - 40) // len(text.encode()), f" {entry}")) for size in (4_096, 16_384, 32_768, 65_536, 300_000)
            for text in ("word ", "東京 ")]
    return [*split(f"{tag}-hint-native", repo, steps, 25), {"name": f"{tag}-hint-native-ends", "repo": repo, "steps": ends}]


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
    lead = random.Random("bench hint")
    asked_hints = [prompt for prompt in prompts(lead, held, TESSERA_NAMES, 6)[:-len(ODD_PROMPTS)] if len(prompt) < 400]
    lead.shuffle(asked_hints)
    by_length = {str(size): [[long(kind, size, f"bench {number}", "tessera", TESSERA_NAMES)] for kind, times in (
        ("typed", 3), ("none", 1), ("end", 1), ("pasted", 1), ("log", 1)) for number in range(times)] for size in LENGTHS}
    return {
        "hint": {"prompt": [[prompt] for prompt in asked_hints[:20]], "nothing": [["hello there"], ["fix the typo please"]],
                 **by_length},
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
ROWS_NAMES = ("Heat pump", "the book", "Façade", "Cold start", "Shard")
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
    specs = [(f"docs/specs/SPEC-{number:03}-specification-{number}.md", f"SPEC-{number}") for number in range(1, 7)]
    records = [(f"docs/adr/ADR-{number}.md", f"ADR-{number}") for number in range(1, 13)]
    sets |= {
        "churn-rows": churned("rows", "rows", specs, "docs/specs", 24, False),
        "churn-decisions": churned("decisions", "decisions", records, "docs/adr", 24, False),
        "native-rows": fuzzed("rows", "rows", rows, *specs[1], 60),
        "native-decisions": fuzzed("decisions", "decisions", decisions, *records[1], 60),
        "hint-tessera": hinted("tessera", "tessera", tessera, TESSERA_NAMES, 4, "tessera", adr, "ADR-3", "docs/rulings.md"),
        "hint-rows": hinted("rows", "rows", rows, ROWS_NAMES, 6, "rows", *specs[0], "docs/tasks.md"),
        "hint-decisions": hinted("decisions", "decisions", decisions, ("Ledger", "Cache"), 6, "decisions", *records[0],
                                 "docs/rulings.md"),
        "hint-knowledge": hinted("kb", "tessera-kb", tessera, TESSERA_NAMES, 3, "tessera"),
        "hint-churn-rows": churned("rows", "rows", specs, "docs/specs", 12, True),
        "hint-native-rows": hint_fuzzed("rows", "rows", rows, "SPEC-2", 40),
        "hint-native-decisions": hint_fuzzed("decisions", "decisions", decisions, "ADR-2", 40),
    }
    folder = [hint("Is ADR-3 still true, and what is the Ledger?")]
    sets["hint-knowledge"].append({"name": "kb-hint-folder", "repo": "tessera-kb", "steps": [
        *folder, edit("move", ".tessera/kb/public.kb.zip", to=".tessera/kb/kept"), *folder, {"engine": "stop"}, *folder,
        edit("move", ".tessera/kb/kept", to=".tessera/kb/public.kb.zip"), {"engine": "stop"}, *folder]})
    for name, sequences in sets.items():
        text = ",\n".join(json.dumps(coded(sequence), ensure_ascii=False) for sequence in sequences)
        (args.out / "cases" / f"{name}.json").write_text(f"[\n{text}\n]\n", "utf-8")
        print(f"{name}: {len(sequences)} sequences, {sum(len(item['steps']) for item in sequences)} steps")
    (args.out / "bench.json").write_text(json.dumps(coded(bench(draw, tessera)), ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
