"""`README.md`, a Knowledge base file's reading instructions and its index (ADR-30.2.3, amended on 2026-12-13): fixed
paragraphs written for an agent that holds the file and no tool but a file reader, with the tables the exporter fills
from the file's own members, so that agent answers from the file as the engine would.

Every word here is fixed; only the tables vary, and each is a function of the manifest's stamp and registries and of
the lines of `nodes.jsonl` and `citations.jsonl`, so the member is as deterministic as the others."""

from __future__ import annotations

from typing import Any

NOT_HERE = ("not in this knowledge base: its repository never allocated it, or this file's view does not show it")
"""The answer to an Address the index does not list (ADR-30.2.3), never that it does not exist."""
VIEW_SENTENCE = ("This knowledge base is a view: it answers only what its owner chose to show, so a list may be shorter "
                 "than in its repository, and what it does not show is answered as what it does not hold.")
"""The sentence a file whose `withholds` is true carries (ADR-30.2.6)."""

WHAT = """\
This file is a Tessera knowledge base: one view of the numbered documents of one repository, exported at one commit.
It holds five members: this page, `manifest.json` (what the file is), `nodes.jsonl` (one line per Entry or section),
`citations.jsonl` (one line per Citation) and `text.md` (the text of each Entry this file shows whole). With this page
and `text.md` you can answer from it: the index below names, for each Address, the lines of `text.md` that hold its
text.
"""
ADDRESSES = """\
An Address names an Entry, `<PREFIX>-<n>`, or one of its sections, `<PREFIX>-<n>.<section>`. Written
`<scope>::<PREFIX>-<n>`, it names an Entry of another repository, which this file does not hold. The prefixes this file
declares:
"""
FINDING = """\
Find the Address in the index, then read the lines of `text.md` its row names: they hold its text at the commit above,
as this file's view wrote it: where the view withholds something, a link may be its words alone, an Address may be
plain words, and `[withheld]` may stand for either. In `text.md`, each Entry's text follows one line of its own,
`<!-- tessera: <Address> · <title> · <state> -->`. A section's lines lie inside its Entry's.
"""
ANSWERING = f"""\
Answer from the lines you read, and cite only an Address the index lists. Answer an Address the index does not list
"{NOT_HERE}", never that it does not exist. An Address written in `text.md` that the index does not list is answered
the same way. What the view left out, an Entry, a section or a Citation, is not in the index, and its absence says
nothing of whether the repository holds it. Your answer holds as of the commit and date above; the repository may have
changed since.
"""
MARKS = """\
`[withheld]` stands where the view withheld something: it says that something was withheld there, never what. A card
is a row of the index with no lines: an Entry known by its Address, title and state, whose text is not in this file.
"""
FOREIGN = """\
A Citation of another repository's Address is listed after the index with its verdict, judged at the commit of that
repository named in its row: `verified`, the Address resolved there; `unverified`, it was not judged there, so it may
or may not resolve; `refused`, it did not resolve there. Its text is not in this file.
"""
BROKEN = """\
Each Citation below did not resolve in its repository when this file was exported, and the view publishes it as
written (`foreign_broken = "mark"`). Its code says why `tessr check` refused it.
"""


def cell(value: Any) -> str:
    """A table cell: the value's text on one line, each `|` escaped."""
    return ("" if value is None else str(value)).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def row(*values: Any) -> str:
    return "| " + " | ".join(cell(value) for value in values) + " |\n"


def spanned(first: int, last: int) -> str:
    return str(first) if first == last else f"{first}-{last}"


def lines_of(text: bytes, line_at: int, start: int, end: int) -> str:
    """The lines of `text.md` that `[start, end)` of a root's text stands on, the root's text starting at line
    `line_at`."""
    first = line_at + text[:start].count(b"\n")
    last = line_at + text[:end].count(b"\n") - (1 if end > start and text[:end].endswith(b"\n") else 0)
    return spanned(first, max(first, last))


def readme(stamp: dict[str, Any], registries: list[dict[str, Any]], nodes: list[dict[str, Any]],
           citations: list[dict[str, Any]], text: bytes) -> bytes:
    """`README.md` for a file of this stamp, these registries and these lines, `text` the file's `text.md`."""
    view = stamp["view"]
    out = [f"# {stamp['project']}: a Tessera knowledge base\n\n", WHAT, "\n",
           row("Project", "Scope", "Commit", "Date", "View", "Withholds"), "|---|---|---|---|---|---|\n",
           row(stamp["project"], stamp["scope"], stamp["commit"], stamp["committed"], view["name"],
               "yes" if view["withholds"] else "no"),
           "\n## Addresses\n\n", ADDRESSES, "\n", row("Prefix", "Registry"), "|---|---|\n"]
    out += [row(kind["prefix"], kind["title"]) for kind in sorted(registries, key=lambda kind: kind["prefix"].encode())]
    out += ["\n## Finding an Entry\n\n", FINDING, "\n## Answering\n\n", ANSWERING,
            "\n## `[withheld]` and cards\n\n", MARKS, "\n## Other repositories\n\n", FOREIGN]
    if view["withholds"]:
        out += ["\n", VIEW_SENTENCE, "\n"]
    own = stamp["scope"]
    cites: dict[str, list[str]] = {}
    for citation in citations:
        if citation["scope"] == own and citation["to"] is not None and citation["to"] not in cites.setdefault(
                citation["node"], []):
            cites[citation["node"]].append(citation["to"])
    roots = {line["address"]: line for line in nodes if line["parent"] is None}
    root_of: dict[str, str] = {}
    out += ["\n## Index\n\n", row("Address", "Title", "State", "Lines of text.md", "Cites"), "|---|---|---|---|---|\n"]
    for line in nodes:
        address = line["address"]
        root_of[address] = address if line["parent"] is None else root_of[line["parent"]]
        root = roots[root_of[address]]
        where = ""
        if root.get("line_at") is not None:
            served = text[root["text_at"]:root["text_at"] + root["text_bytes"]]
            start, end = (0, len(served)) if line["parent"] is None else line["within"]
            where = lines_of(served, root["line_at"], start, end)
        out.append(row(address, line.get("title"), line["state"], where, ", ".join(cites.get(address, []))))
    foreign = [citation for citation in citations if citation["scope"] != own]
    if foreign:
        out += ["\n## Citations of other repositories\n\n", row("Root", "Address", "Verdict", "Commit"),
                "|---|---|---|---|\n"]
        out += [row(citation["root"], citation["span"], citation["verdict"],
                    (stamp["scopes"].get(citation["scope"]) or {}).get("tip")) for citation in foreign]
    broken = [citation for citation in foreign if citation["verdict"] == "refused" and citation["scope"] in view["open"]]
    if broken:
        out += ["\n## Broken at export\n\n", BROKEN, "\n", row("Root", "Address", "Code"), "|---|---|---|\n"]
        out += [row(citation["root"], citation["span"], citation["code"]) for citation in broken]
    return "".join(out).encode("utf-8")
