"""Counts what each spelling of an id would read in the pinned clones: a read-only prototype tokenizer.

    PYTHONPATH=src python3 studies/adoption/designs/spelling_count.py [--out <file.jsonl>] [<project> ...]

It reads git objects only and writes nothing but `--out`. The scope and the segment scan are the engine's own
(`citations._parsed`, `citations.scan_line`): every tracked text file at the pinned commit, a markdown file's code, HTML
blocks and link destinations left out. The head of each token is the prototype's:

    dash     PREFIX-n         as built, any padding
    space    PREFIX n         one U+0020, any padding (the form ruled for `cite_separator = "space"`)
    none     PREFIXn          exactly the declared digits (`id_width`), or no leading zero without one
    hash     PREFIX #n, PREFIX#n
    lower    the prefix not in upper case, with a dash, a space, `#`, ` #` or nothing

A prefix may hold a dash here; the boundaries are those of the one definition. Each token gets mechanical marks and no
verdict: `lands` (a document of the series states the number), `segment` (the token runs on, `SA1000.md`), `own` (the
document's own number), `url` (inside a URL), `slash` (right after `/`), `link` (inside the text of a markdown link)."""

from __future__ import annotations

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path

from tessr.citations.citations import BINARY_PROBE, _parsed, scan_line
from tessr.documents.markdown import split_lines

PROJECTS = Path(__file__).resolve().parents[1] / "projects.json"
BOUND = r"(?<![A-Za-z0-9_-])(?<!::)"
ANY = r"0*[1-9][0-9]*"
FORMS = ("dash", "space", "none", "hash", "lower")
TYPES = ("TEST", "TECH", "TOOL", "KNOW", "BEST", "DEMO", "APP")
WSTG = {"INFO": "05", "CONF": "06", "IDNT": "07", "ATHN": "08", "ATHZ": "09", "SESS": "10", "INJT": "11", "ERRH": "12",
        "CRYP": "13", "BUSL": "14", "CLNT": "15", "APIT": "16", "WASM": "17"}

# project: {prefix: (pattern of the series' file names, its group 1 the number; the width the project writes)}
SERIES: dict[str, dict[str, tuple[str, int]]] = {
    "cosmos-sdk": {"ADR": (r"docs/architecture/adr-(\d{3})-.*\.md", 3)},
    "ember-rfcs": {"RFC": (r"text/(\d{4})-.*\.md", 4)},
    "govuk-aws": {"ADR": (r"docs/architecture/decisions/(\d{4})-.*\.md", 4)},
    "jabref": {"ADR": (r"docs/decisions/(\d{4})-.*\.md", 4)},
    "jenkins-jep": {"JEP": (r"jep/(\d+)/README\.adoc", 0)},
    "k8s-keps": {"KEP": (r"keps/[^/]+(?:/[^/]+)?/(\d+)-[^/]+/README\.md", 0)},
    "moj-modplatform": {"ADR": (r"architecture-decision-record/(\d{4})-.*\.md", 4)},
    "peps": {"PEP": (r"peps/pep-(\d{4})\.rst", 0)},
    "rust-rfcs": {"RFC": (r"text/(\d{4})-.*\.md", 4)},
    "slips": {"SLIP": (r"slip-(\d{4})\.md", 4)},
    "swift-evolution": {"SE": (r"proposals/(\d{4})-.*\.md", 4), "ST": (r"proposals/testing/(\d{4})-.*\.md", 4)},
    "stylecop": {"SA": (r"documentation/SA(\d{4})\.md", 4), "SX": (r"documentation/SX(\d{4})\.md", 4)},
    "mastg": {f"MASTG-{kind}": (rf"(?!.*0x)(?:.*/)?MASTG-{kind}-(\d{{4}})\.md", 4) for kind in TYPES},
    "wstg": {f"WSTG-{kind}": (rf"document/{folder}-[^/]+/(?!00)(\d\d)-[^/]*\.md", 2) for kind, folder in WSTG.items()},
}


def git(clone: str, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", clone, *args], input=data, capture_output=True, check=True).stdout


def blobs(clone: str, commit: str):
    """(path, bytes) of every regular tracked file at `commit`."""
    entries = []
    for row in git(clone, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            if meta.split()[0] in (b"100644", b"100755"):
                entries.append((path.decode("utf-8", "surrogateescape"), meta.split()[2]))
    process = subprocess.Popen(["git", "-C", clone, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for path, oid in entries:
        process.stdin.write(oid + b"\n")
        process.stdin.flush()
        size = int(process.stdout.readline().split()[2])
        yield path, process.stdout.read(size + 1)[:size]
    process.stdin.close()
    process.wait()


def heads(prefixes: dict[str, tuple[str, int]]) -> dict[str, re.Pattern[str]]:
    names = sorted(prefixes, key=lambda p: (-len(p), p))
    upper = "|".join(map(re.escape, names))
    exact = "|".join(rf"{re.escape(p)}(?:{f'(?=[0-9]{{{w}}})' if w else ''}{f'(?:0*[1-9][0-9]*(?<=[0-9]{{{w}}}))' if w else '[1-9][0-9]*'})"
                     for p, w in ((p, prefixes[p][1]) for p in names))
    lower = "|".join(rf"(?!{re.escape(p)})(?i:{re.escape(p)})" for p in names)
    return {"dash": re.compile(rf"{BOUND}(?:{upper})-{ANY}"), "space": re.compile(rf"{BOUND}(?:{upper}) {ANY}"),
            "none": re.compile(rf"{BOUND}(?:{exact})"), "hash": re.compile(rf"{BOUND}(?:{upper}) ?#{ANY}"),
            "lower": re.compile(rf"{BOUND}(?:{lower})(?:-| #|#| )?{ANY}")}


def reads_width(token: str, prefix: str, width: int) -> bool:
    """Without a separator: the digits are those Tessera writes, the width or more with no leading zero."""
    digits = re.match(r"[0-9]+", token[len(prefix):]).group()
    return len(digits) == width or (len(digits) > width and digits[0] != "0")


def marks(line: str, start: int, end: int) -> dict[str, bool]:
    word = max(line.rfind(c, 0, start) for c in " \t<>()[]\"'`|") + 1
    opened = line.rfind("[", 0, start)
    closed = line.find("]", end)
    return {"url": "://" in line[word:start], "slash": line[start - 1:start] == "/",
            "link": opened >= 0 and "]" not in line[opened:start] and line[closed:closed + 2] in ("](", "][")}


def count(project: dict) -> list[dict]:
    series = SERIES[project["id"]]
    clone, commit = project["clone"], project["commit"]
    files = list(blobs(clone, commit))
    numbers: dict[str, set[int]] = {}
    own: dict[str, tuple[str, int]] = {}
    for prefix, (pattern, _) in series.items():
        numbers[prefix] = set()
        for path, _ in files:
            match = re.fullmatch(pattern, path)
            if match:
                numbers[prefix].add(int(match.group(1)))
                own[path] = (prefix, int(match.group(1)))
    patterns = heads(series)
    quick = re.compile("|".join(re.escape(p) for p in series).encode(), re.I)
    out = []
    for path, data in files:
        if b"\0" in data[:BINARY_PROBE] or not quick.search(data):
            continue
        code, spans = (_parsed(data)[:2] if path.endswith(".md") else (set(), {}))
        for source in split_lines(data):
            hidden = source.number in code
            for form, pattern in patterns.items():
                excluded = spans.get(source.number, [])
                for start, end, token in scan_line(source.text, pattern, []):
                    prefix = next(p for p in sorted(series, key=len, reverse=True) if token.upper().startswith(p))
                    if form == "none" and not reads_width(token, prefix, series[prefix][1]):
                        continue
                    number = int(re.search(r"[0-9]+", token[len(prefix):]).group())
                    out.append({"project": project["id"], "form": form, "path": path, "line": source.number,
                                "column": start + 1, "token": token, "prefix": prefix, "number": number,
                                "read": not hidden and not any(a < end and start < b for a, b in excluded),
                                "lands": number in numbers[prefix], "segment": "." in token,
                                "own": own.get(path) == (prefix, number), **marks(source.text, start, end),
                                "text": source.text[max(0, start - 70):end + 60]})
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("projects", nargs="*")
    parser.add_argument("--out")
    options = parser.parse_args()
    known = {p["id"]: p for p in json.loads(PROJECTS.read_text())}
    sink = open(options.out, "w", encoding="utf-8", errors="surrogateescape") if options.out else None
    print("| project | form | tokens | read | lands | no document | segment | own | url | link text | files |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for name in options.projects or SERIES:
        found = count(known[name])
        if sink:
            sink.writelines(json.dumps(item) + "\n" for item in found)
        for form in FORMS:
            of = [item for item in found if item["form"] == form]
            read = [item for item in of if item["read"]]
            tally = collections.Counter(key for item in read for key in ("lands", "segment", "own", "url", "link") if item[key])
            if of:
                print(f"| {name} | {form} | {len(of)} | {len(read)} | {tally['lands']} | {len(read) - tally['lands']} | "
                      f"{tally['segment']} | {tally['own']} | {tally['url']} | {tally['link']} | "
                      f"{len({item['path'] for item in read})} |")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
