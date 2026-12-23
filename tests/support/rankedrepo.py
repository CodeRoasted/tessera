"""What the tests of the ranked `tessr find` ask it of, and the passages of each as the reference (`support.ranked`)
reads them: repositories generated from a seed over the find fixture's numbers, the tree of 64 passages of
AC-draft-5a42b7-2, any clone by its graph answer and its files, and a Knowledge base file by its own members.

The passages are read here from the texts, by the rule of ADR-36.2.2: a run of non-blank lines inside one part, split
at line ends over 4 000 characters. No answer of `find` is read to make them."""

from __future__ import annotations

import json
import os
import random
import shlex
import sys
from bisect import bisect_right
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Sequence

from support.finding import (ADR, GLO, GLOSSARY, KEYS, NOTE_PATHS, RULE, RULINGS, _split, documents,
                             finding_repo, fixture_parts)
from support.kb import unzipped
from support.ranked import Asked, Passage, Tree
from support.world import SRC, clone_under_test, fetch_origin_ledgers, run_bounded, write_lf

TEN_WORDS = "engine index record commit tree read request keeps build never"
SENTENCE = ("how long does the engine stay alive with no request before it stops and what starts it again")
"""The ten words and the sentence of 18 of AC-606, which the queries of AC-601 and AC-603 hold too
(AC-draft-5a42b7-5)."""


# -- passages read from texts ---------------------------------------------------------------------------------------

def fixture_tree(texts: dict[str, str] | None = None) -> Tree:
    """The passages of the find fixture, or of `texts` in its place, in the order `kinds` lists its registries."""
    parts = fixture_parts(texts)
    return Tree([Passage(key, part["entry"], part["address"], part["depth"], part["path"], first, last, text)
                 for key in KEYS for part in parts[key] for first, last, text in part["passages"]])


def _cut(key: str, number: int, path: str, lines: dict[int, str],
         nodes: list[tuple[str, int, int, int]]) -> list[Passage]:
    """The passages of one Entry whose `lines` are numbered as its file numbers them, each in the deepest of `nodes`
    that holds it: `nodes` are its own, the Entry first and each parent before its children, as an Address, a depth, a
    first and a last line."""
    owner = {}
    for place, (_, _, first, last) in enumerate(nodes):
        owner.update({line: place for line in range(first, last + 1)})
    out = []
    for place, (address, depth, _, _) in enumerate(nodes):
        held = [(line, text) for line, text in sorted(lines.items()) if owner.get(line) == place]
        out += [Passage(key, number, address, depth, path, first, last, text) for first, last, text in _split(held)]
    return out


def _depths(nodes: Sequence[dict[str, Any]]) -> dict[str, int]:
    depths: dict[str, int] = {}
    for node in nodes:
        depths[node["address"]] = 0 if node["parent"] is None else depths[node["parent"]] + 1
    return depths


def _number(address: str) -> int:
    return int(address.split(".")[0].rsplit("-", 1)[1])


def _entries(nodes: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The nodes of each Entry, by its Address, in the order of their bytes, a parent before its children."""
    out: dict[str, list[dict[str, Any]]] = {}
    for node in nodes:
        out.setdefault(node["address"].split(".")[0], []).append(node)
    for address, held in out.items():
        parents = {node["address"]: node["parent"] for node in held}

        def depth(node: dict[str, Any], parents: dict[str, str | None] = parents) -> int:
            above, count = node["parent"], 0
            while above is not None:
                above, count = parents[above], count + 1
            return count

        held.sort(key=lambda node: (node["within"][0] if "within" in node and node["parent"] is not None else -1,
                                    depth(node)))
        assert held[0]["address"] == address, held[0]
    return out


def graph_tree(graph: dict[str, Any], clone: Path) -> Tree:
    """The passages of the tree checked out in `clone`, whose nodes and their lines `graph`, the answer of `tessr system
    graph` at that commit, names: the text is read from the files."""
    files: dict[str, list[str]] = {}
    out: dict[str, list[tuple[int, list[Passage]]]] = {row["registry"]: [] for row in graph["kinds"]}
    for address, nodes in _entries(graph["nodes"]).items():
        root = nodes[0]
        extents = [node["resolve"].get("lines") for node in nodes]
        if extents[0] is None:
            continue  # the tree holds no text of it
        path = root["resolve"]["path"]
        if path not in files:
            files[path] = (clone / path).read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
        first, last = extents[0]
        depths = _depths(nodes)
        out[root["registry"]].append((_number(address), _cut(
            root["registry"], _number(address), path, {line: files[path][line - 1] for line in range(first, last + 1)},
            [(node["address"], depths[node["address"]], *extent) for node, extent in zip(nodes, extents)
             if extent is not None])))
    return Tree([passage for held in out.values() for _, passages in sorted(held, key=lambda item: item[0])
                 for passage in passages])


def file_tree(file: Path, keys: Sequence[str]) -> Tree:
    """The passages a Knowledge base file serves, read from its members: each shown Entry's text cut by the extents its
    nodes state inside it. `keys` are the registries the file shows, in the order `kinds` lists them. A line is numbered
    from the Entry's own first, since a text that was cut has no line in its source."""
    held = unzipped(file.read_bytes())
    text = held["text.md"]
    nodes = [json.loads(line) for line in held["nodes.jsonl"].splitlines() if line]
    out: dict[str, list[tuple[int, list[Passage]]]] = {key: [] for key in keys}
    for address, own in _entries(nodes).items():
        root = own[0]
        if root.get("declaration") is not None:
            served = root["declaration"]["text"].encode("utf-8")
        elif root.get("line") is None or root.get("text_at") is None:
            continue
        else:
            served = text[root["text_at"]:root["text_at"] + root["text_bytes"]]
        starts = [0, *(at + 1 for at, byte in enumerate(served) if byte == 0x0A)]
        lines = {number: line for number, line in enumerate(served.decode("utf-8").replace("\r\n", "\n").split("\n"), 1)}

        def line_of(at: int, starts: list[int] = starts) -> int:
            return bisect_right(starts, at)

        depths = _depths(own)
        extents = [(address, 0, 1, len(lines)), *(
            (node["address"], depths[node["address"]], line_of(node["within"][0]),
             line_of(max(node["within"][1] - 1, node["within"][0]))) for node in own[1:])]
        out[root["registry"]].append((_number(address), _cut(root["registry"], _number(address), root["path"], lines,
                                                            extents)))
    return Tree([passage for held in out.values() for _, passages in sorted(held, key=lambda item: item[0])
                 for passage in passages])


def run_in(clone: Path, *argv: str) -> str:
    """What `tessr <argv>` prints in a clone of this repository, which exits 0."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=clone, capture_output=True, encoding="utf-8",
                       env={**os.environ, "PYTHONPATH": str(SRC)})
    assert done.returncode == 0, f"tessr {shlex.join(argv)}: exit {done.returncode}: {done.stdout}{done.stderr}"
    return done.stdout


@contextmanager
def this_repository(path: Path, launcher: dict[str, str]) -> Iterator[tuple[Path, dict[str, Any]]]:
    """A clone of the commit under test at `path`, with the origin's ledgers, and its graph answer at that commit; its
    engine is stopped at the end. A test that uses it reads the repository."""
    try:
        clone_under_test(path)
        fetch_origin_ledgers(path, launcher)
        yield path, json.loads(run_in(path, "system", "graph", "--tree", "HEAD", "--json"))
    finally:
        if path.exists():
            run_in(path, "system", "engine", "stop")


# -- generated repositories -------------------------------------------------------------------------------------------

COMMON = ("the", "of", "a", "and", "is", "read", "reads", "it")
RARE = ("ledger", "Ledger", "cache", "Cache", "caches", "cached", "engine", "engine's", "idle-time", "(idle)",
        "sign", "signs", "Signing", "design", "d\u00e9sign", "re-sign", "max_sign", "maxSign", "\u2014sign",
        "\u2192sign", "\u4f7f\u7528sign", "\u00d7sign", "\u00f7sign", "\u058fsign", "\u0590sign", "\u1e00sign",
        "\u1fffsign", "\u2000sign", "e\u0301sign", "\u0431sign", "9sign", "10", "100", "210", "v10", "10.5", "-10",
        "\u00e9tat", "\u00c9tat", "\u00e9tats", "l'\u00e9tat", "l\u2019\u00e9tat", "etat", "r\u00e9tat",
        "\u7d22\u5f15", "\u91cd\u5efa\u7d22\u5f15", "C++", "docs/adr", "max_results", "can't", "alpha", "beta",
        "gamma", "delta", "alphabet")
"""The words the generated texts are made of: common ones, which most passages hold, and rare ones, near misses of each
other by the letter rule, the digit rule, the case rule and the rule of accents."""
ABSENT = ("zebra", "quagga", "xylem")


def generated(seed: int) -> dict[str, str]:
    """Every file of a repository over the find fixture's numbers, its passages drawn from `seed`: lines of 1 to 14
    words, passages of 1 to 9 lines, some drawn twice so that two passages tie."""
    rng = random.Random(f"ranked repository {seed}")
    passages: list[str] = []

    def passage() -> str:
        if passages and rng.random() < 0.15:
            return rng.choice(passages)
        # A line opens with a plain word, so that no line opens a heading, a list, a table or a fence.
        made = "\n".join(" ".join(["so", *(rng.choice(COMMON if rng.random() < 0.45 else RARE)
                                           for _ in range(rng.randint(1, 14)))])
                         for _ in range(rng.choice((1, 1, 1, 2, 2, 3, 9))))
        passages.append(made)
        return made

    def body(most: int) -> str:
        return "\n\n".join(passage() for _ in range(rng.randint(1, most)))

    texts = {path: text for path, text in documents().items() if path.startswith("src/")}
    for number in range(1, 13):
        texts[f"docs/adr/{ADR}-{number}.md"] = (
            f"# {ADR}-{number} \u2014 so {rng.choice(RARE)}\n\n## 1. Context\n\n{body(5)}\n\n## 2. Decision\n\n{body(7)}\n\n"
            f"### 2.1. More\n\n{body(3)}\n")
    texts[RULINGS] = "# Rulings\n\n" + "\n".join(
        f"## {RULE}-{number} \u2014 so {rng.choice(RARE)}\n\n**Date:** 2026-01-10\n\n{body(4)}\n" for number in range(1, 5))
    texts[GLOSSARY] = "# Glossary\n\n| Id | Term | Meaning |\n|---|---|---|\n" + "".join(
        f"| {GLO}-{number} | {rng.choice(RARE)} | {passage().split(chr(10))[0]} |\n" for number in (1, 2))
    for number in (1, 2):
        texts[NOTE_PATHS[number]] = f"{body(6)}\n"
    return texts


def written(world, texts: dict[str, str], name: str = "finding") -> Path:
    """The find fixture whose working tree holds `texts` in place of its own."""
    repo = finding_repo(world, name)
    for path, text in texts.items():
        write_lf(repo / path, text)
    return repo


def queries(seed: object, tree: Tree, count: int, most: int = 20) -> list[str]:
    """`count` texts to ask, of 1 to `most` words drawn from the texts of `tree`: some drawn beside one another as a
    phrase, some in another case, a few that no text holds. Each reads at least one word."""
    from support.ranked import words_read

    rng = random.Random(f"ranked queries {seed}")
    out = []
    while len(out) < count:
        said = []
        for _ in range(rng.choice([1, 2, 2, 3, 3, *range(1, most + 1)])):
            held = [word for word in rng.choice(tree.passages).text.replace('"', " ").split() if word.isprintable()]
            at = rng.randrange(len(held))
            drawn = rng.random()
            if drawn < 0.08:
                said.append(rng.choice(ABSENT))
            elif drawn < 0.18:
                said.append('"' + " ".join(held[at:at + 2]) + '"')
            else:
                said.append(rng.choice((str, str, str, str.upper))(held[at]) if held[at].isascii() else held[at])
        text = " ".join(said)
        if words_read(text):
            out.append(text)
    return out


# -- the tree of 64 passages -------------------------------------------------------------------------------------------

def _sized(words: str, size: int, filler: str) -> str:
    """`words` then `filler`, cut at `size` bytes."""
    text = (words + " " + f"{filler} " * size)[:size]
    text = text[:-1] + "." if text.endswith(" ") else text
    assert len(text) == size and text.startswith(words), text
    return text


SMALL_ALPHA_DELTA = _sized("alpha delta", 100, "xx")
SMALL_BETA_GAMMA_DELTA = _sized("beta gamma delta", 100, "xx")
SHORT_ALPHA_GAMMA_DELTA = _sized("alpha gamma delta", 20, "x")
LONG_ALPHA_BETA_DELTA = _sized("alpha beta delta", 120, "xx")
WEIGHED = (("beta delta", 29), ("gamma delta", 30), ("beta gamma delta", 1))
"""The passages that give the four words their weights, the count of each beside it: with the four above, 64."""


def sixty_four() -> dict[str, str]:
    """AC-draft-5a42b7-2's tree, over the find fixture's numbers: 64 passages, the headings and the table's rows among
    them, of which `alpha` stands in 3, `beta` in 32, `gamma` in 33 and `delta` in all 64; none holds the four."""
    padding = [text for text, count in WEIGHED for _ in range(count)]
    texts = {path: text for path, text in documents().items() if path.startswith("src/")}
    texts[f"docs/adr/{ADR}-1.md"] = f"# {ADR}-1 \u2014 {padding.pop()}\n\n{SMALL_ALPHA_DELTA}\n"
    texts[f"docs/adr/{ADR}-2.md"] = f"# {ADR}-2 \u2014 {padding.pop()}\n\n{SMALL_BETA_GAMMA_DELTA}\n"
    texts[f"docs/adr/{ADR}-3.md"] = f"# {ADR}-3 \u2014 {padding.pop()}\n\n{LONG_ALPHA_BETA_DELTA}\n"
    texts[f"docs/adr/{ADR}-4.md"] = f"# {ADR}-4 \u2014 {padding.pop()}\n\n{SHORT_ALPHA_GAMMA_DELTA}\n"
    texts[RULINGS] = "# Rulings\n\n" + "\n".join(
        f"## {RULE}-{number} \u2014 {padding.pop()}\n" for number in range(1, 5))
    texts[GLOSSARY] = "# Glossary\n\n| Id | Term | Meaning |\n|---|---|---|\n" + "".join(
        f"| {GLO}-{number} | Term | {padding.pop()} |\n" for number in (1, 2))
    texts[NOTE_PATHS[1]] = padding.pop() + "\n"
    texts[NOTE_PATHS[2]] = "\n\n".join(padding) + "\n"
    return texts


# -- the comparison ----------------------------------------------------------------------------------------------------

def places(hits: Iterable[dict[str, Any]]) -> list[tuple[str, int, int]]:
    """What an answer under `--list` says of its hits' places."""
    return [(hit["address"], hit["lines"][0], hit["lines"][1]) for hit in hits]


def first_difference(found: Sequence[Any], expected: Sequence[Any]) -> str:
    """Where two lists part, in words a failure can print."""
    for at, (one, two) in enumerate(zip(found, expected)):
        if one != two:
            return f"at place {at + 1} find answers {one}, the reference {two}"
    return f"find answers {len(found)} hits, the reference {len(expected)}"


def every_page(ask: Callable[[int], dict[str, Any]]) -> list[dict[str, Any]]:
    """Every hit of a query, `ask` given the offset of each page: each page read on by its `next_offset`."""
    hits: list[dict[str, Any]] = []
    offset: int | None = 0
    while offset is not None:
        page = ask(offset)
        hits += page["hits"]
        record = next((item for item in page["bounds"]["truncated"] if "cap" not in item), None)
        following = record["next_offset"] if record is not None else None
        assert following is None or following == offset + len(page["hits"]) > offset, record
        offset = following
    return hits


def disagreement(answer: dict[str, Any], hits: Sequence[dict[str, Any]], asked: Asked) -> str | None:
    """What of an answer to a query with words the reference does not give: its order, what each hit holds and lacks,
    the counts of its last row, its `partial`, and what the cap left out; None where they agree."""
    if places(hits) != asked.places:
        return first_difference(places(hits), asked.places)
    for hit, expected in zip(hits, asked.hits):
        if (tuple(hit["matched"]), tuple(hit.get("missing", ("no field missing",)))) != (expected.matched,
                                                                                        expected.missing):
            return f"{hit['address']}: matched {hit['matched']}, missing {hit.get('missing')}, not {expected}"
    row = answer["stages"][-1]
    counted = {"any_word": asked.any_word, "every_word": asked.every_word, "per_word": asked.per_word,
               "passages": asked.every_word if asked.every else asked.any_word}
    if {name: row.get(name) for name in counted} != counted:
        return f"the row of stage 4 is {row}, not {counted}"
    if answer.get("partial") != asked.partial:
        return f"partial is {answer.get('partial')}, not {asked.partial}"
    cap = next((item for item in answer["bounds"]["truncated"] if "cap" in item), None)
    if (cap["left_out"] if cap else 0) != len(asked.held_back):
        return f"the cap's record is {cap}, and it left out {len(asked.held_back)}"
    if cap is not None and (cap["next"] is None) != (asked.read_on is None):
        return f"the cap's next is {cap['next']!r}, and the first held back with every word is {asked.read_on}"
    return None
