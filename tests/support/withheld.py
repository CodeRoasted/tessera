"""The generated repositories of ADR-30.2.5's non-interference: many shown entries, each writing what a view withholds
in one form at one place, in two committed trees that differ by withheld things alone.

**Two secrets.** `A` and `B` (`Secret`) name two withheld entries of the Registry `priv`, both granted and both present
in both trees, and two withheld names, both declared in both trees. A shown Entry is a template: the first tree
writes it with `A`, the second with `B`. A policy that lets the reader learn an Address, a name or a destination where
the text writes it (ADR-30.2.5's table) is only asked for the forms it hides (`Form.hidden`).

**One tree holds every case.** Each case is an Entry of its own, so one graph read by the engine answers for all of
them, and a failure names its case, already alone in its Entry. The withheld files themselves also change between the
trees: their sections, their text, the length of a withheld section and of a withheld row (`tree`).

The graph is the engine's, read over a committed tree by `tessr system graph`; nothing in it is rewritten."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from support.kbrepos import CONFIG, LEXICON, Sandbox

HOST = "https://example.invalid/acme/app/blob/main/"
DECLARED = """
[links]
untracked = ["site/**"]

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n:03}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[[registries.adr.shape.fields]]
name = "Note"
required = false

[registries.priv]
prefix = "PRIV"
title = "Private plans"
counter_start = 1

[registries.priv.storage]
kind = "directory"
path = "docs/priv"
file_name = "{n:03}-{title}.md"

[registries.priv.document]
kind = "markdown"

[[registries.priv.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.log]
prefix = "LOG"
title = "Log"
counter_start = 1

[registries.log.storage]
kind = "file"
path = "docs/log.md"

[registries.log.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
TABLE = """
[registries.{key}]
prefix = "{prefix}"
title = "Rows {key}"
counter_start = 1

[registries.{key}.storage]
kind = "file"
path = "docs/rows/{key}.md"

[registries.{key}.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Row"
"""


@dataclass(frozen=True)
class Secret:
    """A withheld Entry of `priv` and a withheld name: what each form writes of them."""

    address: str
    file: str
    name: str

    @property
    def path(self) -> str:
        return f"docs/priv/{self.file}"


A = Secret("PRIV-1", "001-acquire-initech.md", "Falcon Wing")
B = Secret("PRIV-12", "012-close-the-lisbon-office.md", "Osprey Long Nest")


@dataclass(frozen=True)
class Form:
    """One way to write a withheld thing: `template`, its `{address}`, `{file}`, `{path}`, `{name}`, `{first}` and
    `{rest}` (the name's first word and the others) filled from a Secret; `kind`, what the record calls it (`KINDS`);
    `block`, whether it holds a line ending, so that it stands only where a paragraph does."""

    key: str
    template: str
    kind: str
    block: bool = False

    def written(self, secret: Secret) -> str:
        first, _, rest = secret.name.partition(" ")
        return self.template.format(address=secret.address, file=secret.file, path=secret.path, name=secret.name,
                                    first=first, rest=rest, host=HOST, number=int(secret.address.split("-")[1]))


KINDS = {
    "address": "a Citation of an Address: `block` refuses it, `redact` cuts it, `remove` and `allow` keep its bytes",
    "name": "a Citation of a declared name: as an Address",
    "token": "an Address or a name in code, no Citation: under `redact` the residue gate refuses it",
    "link": "a judged link: `block` refuses it, `remove` and `redact` drop its destination, `allow` keeps it",
    "destination": "a destination no Citation covers: the residue gate refuses it under every policy",
}
"""What ADR-30.2.5 decides of each kind of form, by policy (`hidden`)."""

FORMS = (
    Form("address", "{address}", "address"),
    Form("address in code", "`{address}`", "token"),
    Form("padded address in code", "`PRIV-{number:03}`", "token"),
    Form("name", "{name}", "name"),
    Form("name in code", "`{name}`", "token"),
    Form("name over two lines", "{first}\n{rest}", "name", block=True),
    Form("name in code over two lines", "`{first}\n{rest}`", "token", block=True),
    Form("name in a quote's code over two lines", "> `{first}\n> {rest}`", "token", block=True),
    Form("link", "[the plan](../priv/{file})", "link"),
    Form("link with a title", '[the plan](../priv/{file} "a title")', "link"),
    Form("link between angle brackets", "[`the` plan](<../priv/{file}>)", "link"),
    Form("image", "![the plan](../priv/{file})", "link"),
    Form("reference definition", "See [the plan][r].\n\n[r]: ../priv/{file}\n", "link", block=True),
    Form("reference definition over two lines", "See [the plan][r].\n\n[r]:\n  ../priv/{file}\n", "link", block=True),
    Form("url link", "[the plan]({host}{path})", "destination"),
    Form("autolink", "<{host}{path}>", "destination"),
    Form("raw html", '<a href="../priv/{file}">the plan</a>', "destination"),
    Form("reference definition of a url", "See [the plan][r].\n\n[r]: {host}{path}\n", "destination", block=True),
)
"""The forms ADR-30.2.5 decides. Left out, since no record decides them (the report's questions): a bare URL, `srcset`,
a name whose words an emphasis or an entity parts."""

PLACES: dict[str, str] = {
    "paragraph": "# {id} — Case {n}\n\nBefore {it} after.\n",
    "title": "# {id} — Case {n}, see {it}\n\nText.\n",
    "title with an anchor": "# {id} — Case {n}, see {it} {{#a{n}}}\n\nText.\n",
    "setext title": "{id} — Case {n}, see {it}\n===\n\nText.\n",
    "section title": "# {id} — Case {n}\n\n## 1. Inner {it}\n\nText.\n",
    "table cell": "# {id} — Case {n}\n\n| One | Two |\n|---|---|\n| a | {it} |\n",
    "table header": "# {id} — Case {n}\n\n| One | {it} |\n|---|---|\n| a | b |\n",
    "table cell between two backticks": "# {id} — Case {n}\n\n| One | Two | Three |\n|---|---|---|\n| ` | {it} | ` |\n",
    "list item": "# {id} — Case {n}\n\n- one\n  - {it}\n",
    "quote": "# {id} — Case {n}\n\n> {it}\n",
    "field": "# {id} — Case {n}\n\n**Note:** see {it}\n",
    "front matter": "---\nnote: {it}\n---\n# {id} — Case {n}\n\nText.\n",
    "front matter title": "---\ntitle: Case {n}, see {it}\n---\n\nText of case {n}.\n",
    "html comment": "# {id} — Case {n}\n\n<!-- {it} -->\n",
    "html block": "# {id} — Case {n}\n\n<div>\n{it}\n</div>\n",
    "fence": "# {id} — Case {n}\n\n```\n{it}\n```\n",
}
"""Where a shown Entry writes its forms, `{it}`."""
NO_LINK = frozenset({"front matter", "front matter title", "html comment", "html block", "fence"})
"""Places where markdown reads no link, so that a link written there is no Citation and no destination the gate reads
(ADR-30.2.5 names links outside code and raw HTML `href` and `src` alone); an `href` is read there too."""
NO_CITATION = frozenset({"html comment", "html block", "fence", "quote", "front matter", "front matter title"})
"""Places where an Address or a name may stand uncited: `block`, which reads citations alone, may serve it there."""
COPIES = ("", "equal titles", "retired", "successor")
"""What else the file writes of a title: nothing; an Entry of equal title, each listing the other in `equal_titles`;
the card of a retired Entry; the `superseded_by` of a retired Entry it succeeds."""


@dataclass(frozen=True)
class Case:
    """One generated Entry: `number`, its `adr` number, `place`, the `forms` it writes there, `copy`, one of `COPIES`,
    whose second Entry is the next number."""

    number: int
    place: str
    forms: tuple[Form, ...]
    copy: str = ""

    @property
    def name(self) -> str:
        return " + ".join(form.key for form in self.forms) + f" in {self.place}" + (f", {self.copy}" if self.copy else "")

    @property
    def numbers(self) -> tuple[int, ...]:
        return (self.number, self.number + 1) if self.copy in ("equal titles", "successor") else (self.number,)

    @property
    def ended(self) -> int | None:
        """The number of the case's retired Entry, if any."""
        return {"retired": self.number, "successor": self.number + 1}.get(self.copy)

    def files(self, secret: Secret) -> dict[str, str]:
        it = " and ".join(form.written(secret) for form in self.forms)
        text = PLACES[self.place]
        out = {f"docs/adr/ADR-{self.number:03}.md": text.format(id=f"ADR-{self.number}", n=self.number, it=it)}
        if self.copy == "equal titles":
            out[f"docs/adr/ADR-{self.number + 1:03}.md"] = text.format(id=f"ADR-{self.number + 1}", n=self.number, it=it)
        elif self.copy == "successor":
            out[f"docs/adr/ADR-{self.number + 1:03}.md"] = f"# ADR-{self.number + 1} — Older {self.number}\n\nText.\n"
        return out

    def judged(self, dangling: str) -> bool:
        return all(hidden(form, self.place, dangling) for form in self.forms)


def hidden(form: Form, place: str, dangling: str) -> bool:
    """Whether ADR-30.2.5 says that a file under `dangling` tells nothing of what `form` writes at `place`, so that two
    secrets there give equal bytes or a refused export."""
    raw = form.key == "raw html"
    if form.kind in ("link", "destination") and place in NO_LINK and not raw:
        return False
    if form.kind == "destination":
        return True
    if form.kind == "link":
        return dangling != "allow"
    if dangling == "redact":
        return True
    return dangling == "block" and form.kind in ("address", "name") and place not in NO_CITATION


def cases(seed: int = 0, drawn: int = 0) -> list[Case]:
    """Every form alone at every place it can stand, and in an ATX title with each copy of `COPIES`; then `drawn` cases of
    two or three forms side by side, by `seed`."""
    single = [(place, (form,), copy) for place in PLACES for form in FORMS if not form.block or place == "paragraph"
              for copy in (COPIES if place == "title" else ("",))]
    chooser = random.Random(seed)
    inline = [form for form in FORMS if not form.block]
    mixed = [(place := chooser.choice(list(PLACES)), tuple(chooser.sample(inline, chooser.randrange(2, 4))),
              chooser.choice(COPIES) if place == "title" else "") for _ in range(drawn)]
    out: list[Case] = []
    number = 2
    for place, forms, copy in [*single, *mixed]:
        out.append(Case(number, place, forms, copy))
        number += len(out[-1].numbers)
    return out


@dataclass(frozen=True)
class Header:
    """One File registry of table rows whose header row writes a form: `key`, its Registry; `form`. Its first row is
    shown, and the brief of a row gives the header (`table_header`)."""

    key: str
    form: Form

    @property
    def name(self) -> str:
        return f"{self.form.key} in the header of a shown row's table"

    def text(self, secret: Secret) -> str:
        prefix = self.key.upper()
        return (f"# Rows\n\n| Id | Row | See {self.form.written(secret)} |\n|---|---|---|\n"
                f"| {prefix}-1 | One | a |\n| {prefix}-2 | Two | b |\n")

    def judged(self, dangling: str) -> bool:
        return hidden(self.form, "table header", dangling)


HEADERS = tuple(Header(f"tab{index}", form) for index, form in enumerate(form for form in FORMS if not form.block))
SHARED = "docs/log.md"
"""The File registry `log`, whose second row the view withholds and whose third, shown, writes a withheld Address."""


def tree(secret: Secret, longer: bool, all_cases: list[Case]) -> dict[str, str]:
    """The files of one tree: every case written with `secret`, and, when `longer`, the withheld entries' text and
    sections, a withheld section of a shown Entry and a withheld row's text of other lengths."""
    more = "\nOne more private line.\n\n## 7. Another private part\n\nText.\n" if longer else ""
    lines = "\nMore private.\nAnd more.\n" if longer else ""
    out = {f"docs/adr/ADR-{1:03}.md": "# ADR-1 — Public decision\n\n## 1. Shown\n\nText.\n\n## 2. Hidden\n\nPrivate.\n"
                                  + lines + "\n## 3. Last\n\nText.\n",
           SHARED: f"# Log\n\n## LOG-1 — One\n\nText.\n\n## LOG-2 — Two\n\nPrivate.\n{lines}\n## LOG-3 — Three\n\n"
                   f"It follows {secret.address}.\n"}
    for item in (A, B):
        title = item.file[4:-3].replace("-", " ")
        out[item.path] = f"# {item.address} — {title}\n\n## 1. Terms\n\nPrivate.\n{more}"
    for case in all_cases:
        out.update(case.files(secret))
    for header in HEADERS:
        out[f"docs/rows/{header.key}.md"] = header.text(secret)
    return out


def excluded() -> list[str]:
    return ["priv", A.name, B.name, "ADR-1.2", "LOG-2"]


def policy(dangling: str, history: bool = False, tables: tuple[str, ...] = ("row",)) -> str:
    keys = ["adr", "lexicon", "log", *tables]
    return (f"schema = 1\n\n[views.public]\ninclude = {json.dumps(keys)}\nexclude = {json.dumps(excluded())}\n"
            f'dangling = "{dangling}"\nhistory = {str(history).lower()}\n')


def declared(box: Sandbox, tables: list[tuple[str, str]]) -> Path:
    """A clone that declares every Registry, each of `tables` (key, prefix) a File registry of table rows, its names
    minted, nothing else granted."""
    remote = box.bare("generated.git")
    clone = box.clone(remote, "generated")
    box.write(clone / "README.md", "# Project\n")
    box.commit_all(clone, "start")
    box.push(clone)
    box.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    box.git(clone, "remote", "set-head", "origin", "--auto")
    box.tessr(clone, "init", "--defaults", "--preset", "decisions")
    config = clone / CONFIG
    drafted = config.read_text("utf-8").replace('[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n', "")
    box.write(config, drafted.rstrip("\n") + "\n" + DECLARED + "".join(
        TABLE.format(key=key, prefix=prefix) for key, prefix in tables))
    box.write(clone / "docs/lexicon.md", LEXICON)
    box.write(clone / SHARED, "# Log\n")
    for key, _ in tables:
        box.write(clone / f"docs/rows/{key}.md", "# Rows\n\n| Id | Row | See |\n|---|---|---|\n")
    box.commit_all(clone, "Declare Tessera registries")
    box.push(clone)
    box.tessr(clone, "init")
    box.identity(clone)
    for name in ("Ledger", A.name, B.name):
        box.tessr(clone, "mint", "lexicon", name)
    return clone


def granted(box: Sandbox, clone: Path, tables: list[str]) -> None:
    """The working tree's entries committed, pushed and adopted, so every number their ids state is granted."""
    box.commit_all(clone, "entries", "--no-verify")
    box.push(clone)
    box.tessr(clone, "adopt", "docs/adr", "docs/priv", SHARED, *tables)


def built(box: Sandbox, all_cases: list[Case]) -> Path:
    """The repository of `all_cases`, its first tree committed, every number granted and each ended case retired."""
    clone = declared(box, [(header.key, header.key.upper()) for header in HEADERS])
    for path, text in tree(A, False, all_cases).items():
        box.write(clone / path, text)
    granted(box, clone, [f"docs/rows/{header.key}.md" for header in HEADERS])
    for case in all_cases:
        if case.ended is not None:
            after = ("--by", f"ADR-{case.number}") if case.copy == "successor" else ("--force",)
            box.tessr(clone, "retire", "--now", f"ADR-{case.ended}", "--reason", "it ended", *after)
    box.tessr(clone, "system", "fetch")
    return clone


SMALL_ROW = "# Rows\n\n| Id | Row | {header} |\n|---|---|---|\n| ROW-1 | One | a |\n"
"""The File registry `row` of the smallest repository, its one table's last header cell `{{header}}`."""


def small_repository(box: Sandbox) -> Path:
    """The smallest repository the smallest cases are written in: `ADR-1` to `ADR-4`, `ADR-4` retired by `ADR-2`,
    `LOG-1` to `LOG-3`, `ROW-1`, the two secrets' entries and names, every number granted, nothing written in any."""
    clone = declared(box, [("row", "ROW")])
    for path, text in {**{f"docs/adr/ADR-{number:03}.md": f"# ADR-{number} — Entry {number}\n" for number in range(1, 5)},
                       SHARED: "# Log\n\n## LOG-1 — One\n\n## LOG-2 — Two\n\n## LOG-3 — Three\n",
                       "docs/rows/row.md": SMALL_ROW.format(header="See"),
                       A.path: f"# {A.address} — Acquire Initech\n",
                       B.path: f"# {B.address} — Close the Lisbon office\n"}.items():
        box.write(clone / path, text)
    granted(box, clone, ["docs/rows/row.md"])
    box.tessr(clone, "retire", "--now", "ADR-4", "--by", "ADR-2", "--reason", "it ended")
    box.tessr(clone, "system", "fetch")
    return clone


def committed(box: Sandbox, clone: Path, branch: str, files: dict[str, str]) -> dict[str, Any]:
    """The graph of the tree `files` committed on `branch`, from the default branch, past the commit hook."""
    box.git(clone, "checkout", "-q", "-b", branch, "main")
    for path, text in files.items():
        box.write(clone / path, text)
    commit = box.commit_all(clone, branch, "--no-verify", "--allow-empty")
    box.git(clone, "checkout", "-q", "main")
    return json.loads(box.graph(clone, commit))


# -- the judgement ------------------------------------------------------------------------------------------------

@dataclass
class Told:
    """What a file tells through one shown root: `lines`, its node lines and its sections'; `text`, its served text;
    `citations`, their lines; `refused`, what of it makes the export refuse, under the view's policy."""

    lines: list[dict[str, Any]]
    text: bytes
    citations: list[dict[str, Any]]
    refused: list[str]


PLACED = ("text_at", "line_at")
"""A root's place in `text.md`, which moves with the roots before it: a failure stays with the case that made it."""


def told(graph: dict[str, Any], dangling: str, history: bool) -> dict[str, Told]:
    """Each shown root's part of the file the exporter cuts of `graph` (`kb.view.cut`), and what refuses it: a residue,
    a token in a node's or a Citation's line, which the export's gate reads in every member (`kb.export.export`), and
    under `block` a Citation leaving."""
    from tessr.kb.policy import Selection, load
    from tessr.kb.view import cut, named

    viewed = policy(dangling, history, tuple(header.key for header in HEADERS))
    result = cut(graph, Selection.of(load(viewed.encode("utf-8"), "views.toml", "public"), graph))
    out: dict[str, Told] = {}
    for line in result.nodes:
        if line["parent"] is None:
            at = line["text_at"]
            out[line["address"]] = Told([], b"" if at is None else result.text[at:at + line["text_bytes"]], [], [])
        out[line["address"].split(".")[0]].lines.append({key: line[key] for key in line if key not in PLACED})
    for citation in result.citations:
        out[citation["root"]].citations.append(citation)
    for place in result.residue:
        out[place.root].refused.append(place.literal)
    for root in out.values():
        for line in [*root.lines, *root.citations]:
            root.refused += [token for _, _, token in named(json.dumps(line, ensure_ascii=False).encode("utf-8"),
                                                            result.tokens)]
    if dangling == "block":
        for leaving in result.leaving:
            out[leaving.root].refused.append(leaving.span)
    return out


def differing(first: Told, second: Told) -> list[str]:
    """Where two parts of a file differ: `text`, `citations`, or a key of a node's line, a section's after `section.`."""
    out = []
    for one, other in zip(first.lines, second.lines):
        section = "" if one["parent"] is None else "section."
        out += [section + key for key in sorted({*one, *other}) if one.get(key) != other.get(key)]
    out += ["nodes"] if [item["address"] for item in first.lines] != [item["address"] for item in second.lines] else []
    out += ["text"] if first.text != second.text else []
    out += ["citations"] if first.citations != second.citations else []
    return sorted(set(out))


@dataclass
class Verdict:
    """What one view told of the judged cases: how many were `judged` and how many of those `refused`, and each failure,
    the case's name and where the two files differ."""

    judged: int
    refused: int
    failures: dict[str, list[str]]


def verdict(graphs: tuple[dict[str, Any], dict[str, Any]], all_cases: list[Case], dangling: str,
            history: bool = False) -> Verdict:
    """The two trees' files under one view, compared case by case: a case passes when an export of it alone would be
    refused, or its bytes are equal."""
    first, second = (told(graph, dangling, history) for graph in graphs)
    asked = [(case.name, [f"ADR-{number}" for number in case.numbers]) for case in all_cases if case.judged(dangling)]
    asked += [(header.name, [f"{header.key.upper()}-1", f"{header.key.upper()}-2"]) for header in HEADERS
              if header.judged(dangling)]
    asked.append(("a withheld section of another length", ["ADR-1"]))
    if hidden(FORMS[0], "paragraph", dangling):
        asked.append(("a withheld row of another length before a row that holds a cut", ["LOG-3"]))
    out = Verdict(len(asked), 0, {})
    for name, roots in asked:
        if any(first[root].refused or second[root].refused for root in roots):
            out.refused += 1
        elif found := sorted({key for root in roots for key in differing(first[root], second[root])}):
            out.failures[name] = found
    return out
