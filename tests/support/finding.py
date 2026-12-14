"""The find fixture (AC-496): a local-mode repository of four registries, one of each way a Registry stores and
shapes its entries, every number taken by `tessr mint` and its text then written, all committed on `main`.

- `adr` (prefix `ADR`), a Directory registry whose headings bear numbered labels and whose shape is closed over two
  sections, `1 Context` and `2 Decision`, with one optional `enum` field, `Status`, of `proposed`, `accepted` and
  `superseded`. Its counter is 12 and it holds four documents: the first writes `accepted`; the second `superseded`,
  and is retired, its successor the third; the third writes no `Status`; the fourth writes `done`, which its shape
  does not declare. The numbers 5 to 12 have no document.
- `rulings` (prefix `RULE`), a File registry of heading rows, with a `date` field, `Date`, and an optional `text`
  field, `Informs`, that cites `adr` and `rulings`. Its first row's `Informs` cites a section of the second decision;
  its second row wraps its `Date` onto a second line and writes the second decision's id in a code span alone; its
  third row's `Date` ends in a full stop; its fourth row's `Date` is no date. The last two write no `Informs`.
- `glossary` (prefix `GLO`), a File registry of table rows, two of them.
- `notes` (prefix `NOTE`), a Directory registry that declares no shape and whose two documents have no title; the
  first holds a list of two items and one run of 80 lines, 6 080 characters, whose line 70 alone holds `needle`.
- `src/cache.py`, a file no Registry declares.

Built once per session and copied per test (`World.from_template`). Every id is built from its prefix, so that no
line of this file cites an Entry of the repository that holds it."""

from __future__ import annotations

from pathlib import Path

from support.world import World, write_lf

ADR, RULE, GLO, NOTE = "ADR", "RULE", "GLO", "NOTE"
KEYS = {"adr": ADR, "glossary": GLO, "notes": NOTE, "rulings": RULE}
"""The four registries, each key with its prefix, in the order of their keys."""

REGISTRIES = """\
schema = 14

[project]
name = "finding"

[registries.adr]
prefix = "ADR"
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
headings = "closed"

[[registries.adr.shape.sections]]
label = "1"
title = "Context"

[[registries.adr.shape.sections]]
label = "2"
title = "Decision"

[[registries.adr.shape.fields]]
name = "Status"
value = "enum"
values = ["proposed", "accepted", "superseded"]
required = false

[registries.rulings]
prefix = "RULE"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2

[[registries.rulings.shape.fields]]
name = "Date"
value = "date"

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

ADR_PATHS = {number: f"docs/adr/{ADR}-{number}.md" for number in range(1, 5)}
RULINGS, GLOSSARY = "docs/rulings.md", "docs/glossary.md"
NOTE_PATHS = {number: f"docs/notes/{NOTE}-{number}.md" for number in (1, 2)}
COUNTER = 12
"""The counter of `adr`: the numbers 5 to 12 are allocated and have no document."""
LONG_LINES, NEEDLE_LINE = 80, 70
"""The lines of the long run of the first note, and the one of them that holds `needle`."""


def long_run() -> str:
    """The long run of the first note: 80 lines of 75 bytes, 6 080 characters with their line ends. A passage holds
    at most 4 000 characters, so the run is two passages: its lines 1 to 52, then its lines 53 to 80, 2 127 bytes,
    over the 1 500 a hit shows."""
    return "".join(f"line {number:02} of the long run holds nothing but filler words, all the same"
                   + (" needle" if number == NEEDLE_LINE else "       ") + "\n" for number in range(1, LONG_LINES + 1))


def documents() -> dict[str, str]:
    """The text of every file of the fixture, by path."""
    return {
        ADR_PATHS[1]: (
            f"# {ADR}-1 — Cache reads\n\n**Status:** accepted\n\n"
            "## 1. Context\n\nReads are slow.\nA cache in front of the ledger answers them.\n\n"
            "## 2. Decision\n\nEvery read is answered from memory first.\n\n"
            "### 2.1. Expiry\n\nA cache entry expires after 30 seconds; the ledger is read again.\n"),
        ADR_PATHS[2]: (
            f"# {ADR}-2 — Key the cache by path\n\n**Status:** superseded\n\n"
            "## 1. Context\n\nA cache needs a key.\n\n"
            "## 2. Decision\n\nThe cache key is the path of the file read.\n"),
        ADR_PATHS[3]: (
            f"# {ADR}-3 — Key the cache by digest\n\n"
            f"## 1. Context\n\n{ADR}-2 keyed the cache by path, and a rename lost every entry.\n\n"
            "## 2. Decision\n\nThe cache key is the digest of the bytes read.\n"
            "The ledger records nothing of the cache.\n"),
        ADR_PATHS[4]: (
            f"# {ADR}-4 — Retry a refused push\n\n**Status:** done\n\n"
            "## 1. Context\n\nA push of the ledger can be refused.\n\n"
            "## 2. Decision\n\nA refused push is fetched and tried again.\n"),
        RULINGS: (
            "# Rulings\n\n"
            f"## {RULE}-1 — A read may be stale\n\n**Date:** 2026-01-10\n**Informs:** {ADR}-2.1\n\n"
            "A cache entry may be 30 seconds old.\n\n"
            f"## {RULE}-2 — A rename keeps the cache\n\n**Date:**\n2026-03-05\n"
            f"**Informs:** the key of `{ADR}-2` no longer, see {RULE}-1\n\n"
            "The cache survives a rename.\n\n"
            f"## {RULE}-3 — Days are UTC\n\n**Date:** 2026-02-01.\n\nA day is the UTC day of the push.\n\n"
            f"## {RULE}-4 — The ledger never forks\n\n**Date:** someday\n\nA push that would fork it is refused.\n"),
        GLOSSARY: (
            "# Glossary\n\n| Id | Term | Meaning |\n|---|---|---|\n"
            f"| {GLO}-1 | Cache | What answers a read before the ledger does. |\n"
            f"| {GLO}-2 | Ledger | The ordered record of the numbers a registry granted. |\n"),
        NOTE_PATHS[1]: "Thoughts on the cache, with no title.\n\n- the cache paper\n- the ledger paper\n\n" + long_run(),
        NOTE_PATHS[2]: "The ledger, once more.\n",
        "src/cache.py": "# The read cache.\nCACHE_SECONDS = 30\n",
    }


MINTS = (*(("adr", f"Decision {number}") for number in range(1, COUNTER + 1)),
         *(("rulings", f"Ruling {number}") for number in range(1, 5)),
         ("glossary", "Cache"), ("glossary", "Ledger"), ("notes", "One"), ("notes", "Two"))


def _built(world: World, name: str) -> Path:
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, remote="")
    (repo / "docs").mkdir()
    write_lf(repo / RULINGS, "# Rulings\n")
    write_lf(repo / GLOSSARY, "# Glossary\n\n| Id | Term | Meaning |\n|---|---|---|\n")
    world.commit_all(repo, "configuration")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    written = set()
    for key, title in MINTS:
        minted = world.tessr(repo, "mint", key, title, "--json")
        assert minted.code == 0, minted.out + minted.err
        written.add(minted.json()["path"])
    texts = documents()
    for path in sorted(written - set(texts)):
        (repo / path).unlink()
    for path, text in texts.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    world.commit_all(repo, "the documents")
    retired = world.tessr(repo, "retire", f"{ADR}-2", "--by", f"{ADR}-3", "--now", "--json")
    assert retired.code == 0, retired.out + retired.err
    return repo


def finding_repo(world: World, name: str = "finding") -> Path:
    """A copy of the fixture, at `world.root / name`."""
    return world.from_template(name, "finding", _built)


def find(world: World, repo: Path, *argv: str):
    """`tessr find <argv> --json`, its result."""
    return world.tessr(repo, "find", "--json", *argv)


def answer(world: World, repo: Path, *argv: str) -> dict:
    """The answer of `tessr find <argv> --json`, which exits 0."""
    result = find(world, repo, *argv)
    assert result.code == 0, f"tessr find {' '.join(argv)}: exit {result.code}: {result.out}{result.err}"
    return result.json()


def refusal(world: World, repo: Path, *argv: str) -> dict:
    """The one error of `tessr find <argv> --json`, which exits 1."""
    result = find(world, repo, *argv)
    assert result.code == 1 and "error" in result.json(), \
        f"tessr find {' '.join(argv)}: expected a refusal, exit {result.code}: {result.out}{result.err}"
    return result.json()["error"]


def addresses(payload: dict) -> list[str]:
    """The Address of each hit of an answer, in its order."""
    return [hit["address"] for hit in payload["hits"]]


# -- the fixture counted by hand: its parts and passages, read from its text with no line of the product ----------

def _split(lines: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """The passages of the numbered lines one part holds: each run of consecutive non-blank lines, a run over 4 000
    characters split at line ends; each as its first line, its last line and its text."""
    out: list[tuple[int, int, str]] = []
    run: list[tuple[int, str]] = []

    def close() -> None:
        if run:
            out.append((run[0][0], run[-1][0], "\n".join(text for _, text in run)))
            run.clear()

    for number, text in lines:
        if not text.strip() or (run and number != run[-1][0] + 1):
            close()
        if not text.strip():
            continue
        if run and sum(len(held) + 1 for _, held in run) + len(text) > 4000:
            close()
        run.append((number, text))
    close()
    return out


def fixture_parts(texts: dict[str, str] | None = None) -> dict[str, list[dict]]:
    """Every part of every Entry of the fixture, by Registry key, in Address order: its `entry` number, its `address`,
    its `kind`, its `depth`, its `path` and its `passages`, each `(first line, last line, text)`. Read from the
    fixture's text by rules written here: a heading opens a part of `adr`, a level-2 heading a row of `rulings`, a
    table line a row of `glossary`, and a list item a part of `notes`."""
    texts = documents() if texts is None else texts
    out: dict[str, list[dict]] = {key: [] for key in KEYS}

    def part(key: str, entry: int, address: str, kind: str, depth: int, path: str, lines: list[tuple[int, str]]):
        out[key].append({"entry": entry, "address": address, "kind": kind, "depth": depth, "path": path,
                         "passages": _split(lines)})

    for path in sorted((path for path in texts if path.startswith("docs/adr/")),
                       key=lambda path: int(path.rsplit("-", 1)[1][:-3])):
        number = int(path.rsplit("-", 1)[1][:-3])
        held: list[tuple[str, str, int, list[tuple[int, str]]]] = [(f"{ADR}-{number}", "entry", 0, [])]
        for at, line in enumerate(texts[path].splitlines(), 1):
            if line.startswith("##"):
                marks, label = line.split(" ")[0], line.split(" ")[1].rstrip(".")
                held.append((f"{ADR}-{number}.{label}", "heading", len(marks) - 1, []))
            held[-1][3].append((at, line))
        for address, kind, depth, lines in held:
            part("adr", number, address, kind, depth, path, lines)
    rows: list[tuple[int, list[tuple[int, str]]]] = []
    for at, line in enumerate(texts[RULINGS].splitlines(), 1):
        if line.startswith(f"## {RULE}-"):
            rows.append((int(line.split(" ")[1].split("-")[1]), []))
        if rows:
            rows[-1][1].append((at, line))
    for number, lines in rows:
        part("rulings", number, f"{RULE}-{number}", "entry", 0, RULINGS, lines)
    for at, line in enumerate(texts[GLOSSARY].splitlines(), 1):
        if line.startswith(f"| {GLO}-"):
            number = int(line.split("|")[1].strip().split("-")[1])
            part("glossary", number, f"{GLO}-{number}", "entry", 0, GLOSSARY, [(at, line)])
    for number, path in sorted(NOTE_PATHS.items()):
        lines = list(enumerate(texts[path].splitlines(), 1))
        items = [(at, line) for at, line in lines if line.startswith("- ")]
        part("notes", number, f"{NOTE}-{number}", "entry", 0, path, [pair for pair in lines if pair not in items])
        for position, pair in enumerate(items, 1):
            part("notes", number, f"{NOTE}-{number}.{position}", "item", 1, path, [pair])
    return out


def counts(parts: list[dict]) -> dict[str, int]:
    """The entries, parts and passages of `parts`, as a row of `stages` counts them."""
    return {"entries": len({part["entry"] for part in parts}), "parts": len(parts),
            "passages": sum(len(part["passages"]) for part in parts)}


def row_counts(row: dict) -> dict[str, int]:
    return {name: row[name] for name in ("entries", "parts", "passages")}


# -- the fixture grown, for the bounds (AC-504) -------------------------------------------------------------------

GROWN = {5: 20, 6: 18, 7: 18, 8: 18, 9: 18, 10: 18, 11: 18, 12: 13}
"""The passages that hold `cache` in each document the grown fixture adds to `adr`: 141, with the 9 the three first
documents hold, three each, 150."""


def grown_documents() -> dict[str, str]:
    """The fixture's text and eight more documents of `adr`, for its numbers 5 to 12. Each holds one passage a line
    of `GROWN`, under its section `2 Decision`. No document before the fifth holds `cache` in more than three
    passages, so the fifth is the first Entry of which the cap of three an Entry leaves a passage out."""
    texts = documents()
    for number, count in GROWN.items():
        passages = ["Cache it." if number == 5 else
                    f"Paragraph {index} of decision {number} routes one more read through the cache, never around."
                    for index in range(1, count + 1)]
        texts[f"docs/adr/{ADR}-{number}.md"] = (
            f"# {ADR}-{number} — Decision {number}\n\n## 1. Context\n\nMore reads.\n\n## 2. Decision\n\n"
            + "\n\n".join(passages) + "\n")
    return texts


def grown_repo(world: World) -> Path:
    """A copy of the fixture whose working tree holds the grown documents."""
    repo = finding_repo(world)
    for path, text in grown_documents().items():
        write_lf(repo / path, text)
    return repo


def paged(world: World, repo: Path, *argv: str) -> list[dict]:
    """Every hit of a query, read page after page with `--offset <next_offset>` until `next_offset` is `null`."""
    hits: list[dict] = []
    offset: int | None = 0
    while offset is not None:
        page = answer(world, repo, *argv, "--offset", str(offset))
        hits += page["hits"]
        records = [record for record in page["bounds"]["truncated"] if "cap" not in record]
        assert len(records) <= 1, records
        if records:
            assert set(records[0]) == {"field", "total", "offset", "returned", "next_offset"}, records[0]
            assert (records[0]["field"], records[0]["offset"], records[0]["returned"]) == \
                ("hits", offset, len(page["hits"])), records[0]
        offset = records[0]["next_offset"] if records else None
        assert offset is None or page["hits"], f"a page with a next page holds a hit: {page['bounds']}"
    return hits
