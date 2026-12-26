"""The generated repositories of ADR-30.2.5's non-interference: many shown entries, each writing what a view withholds
in one form at one place, in two committed trees that differ by withheld things alone.

**Two secrets.** `A` and `B` (`Secret`) name two withheld entries of the Registry `priv`, both granted and both present
in both trees, and two withheld names, both declared in both trees. A shown Entry is a template: the first tree
writes it with `A`, the second with `B`. A policy that lets the reader learn an Address, a name or a title where the
text writes it (ADR-30.2.5's table) is only asked for the forms it hides (`hidden`); no policy lets a path out.

**One tree holds every case.** Each case is an Entry of its own, so one graph read by the engine answers for all of
them, and a failure names its case, already alone in its Entry. The policy judged excludes the cases an export of it
would refuse, as its plan lists them, and the file of the others is compared whole. The withheld files themselves also change between the
trees: their sections, their text, the length of a withheld section and of a withheld row (`tree`).

The graph is the engine's, read over a committed tree by `tessr system graph`; nothing in it is rewritten."""

from __future__ import annotations

import json
import os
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
    title: str

    @property
    def path(self) -> str:
        return f"docs/priv/{self.file}"


A = Secret("PRIV-1", "001-acquire-initech.md", "Falcon Wing", "Acquire Initech")
B = Secret("PRIV-12", "012-close-the-lisbon-office.md", "Osprey Long Nest", "Close the Lisbon Office")

EVERYWHERE = ""
PARAGRAPH = "paragraph"
FENCE = "fence"


@dataclass(frozen=True)
class Form:
    """One way to write a withheld thing: `template`, filled from a Secret (`written`); `kind`, what the record calls it
    (`KINDS`); `only`, the one place it can stand at, such as a paragraph for one that holds a line ending."""

    key: str
    template: str
    kind: str
    only: str = EVERYWHERE

    def written(self, secret: Secret) -> str:
        first, _, rest = secret.name.partition(" ")
        file, title = secret.file, secret.title.split(" ", 1)
        return self.template.format(
            address=secret.address, file=file, path=secret.path, name=secret.name, first=first, rest=rest, host=HOST,
            number=int(secret.address.split("-")[1]), low=secret.address.lower(), head=first[:3], tail=first[3:],
            stem=file.removesuffix(".md"), percent=file.replace("-", "%2D", 1), entity=file.replace("-", "&#45;", 1),
            twice=file.replace("-", "%252D", 1), unended=file.replace("-", "&#45", 1),
            prefix=secret.address.split("-")[0], spaced=secret.address.replace("-", "  ").lower(),
            name_slug=secret.name.lower().replace(" ", "-"), back=secret.path.replace("/", chr(92)), upper=file.upper(),
            title=secret.title, title_first=title[0], title_rest=title[1], slug=secret.title.lower().replace(" ", "-"))


KINDS = {
    "address": "a Citation of an Address: `block` refuses it, `redact` cuts it, `remove` and `allow` keep its bytes",
    "name": "a Citation of a declared name: as an Address",
    "word": "an Address, a name or a title that is no Citation: under `redact` the residue gate refuses it",
    "link": "a judged link: `block` refuses it, the three others drop its destination",
    "path": "a path no Citation covers: the residue gate refuses it under every policy",
}
"""What ADR-30.2.5 decides of each kind of form, by policy (`hidden`)."""

FORMS = (
    Form("address", "{address}", "address"),
    Form("address in code", "`{address}`", "word"),
    Form("padded address in code", "`PRIV-{number:03}`", "word"),
    Form("address in lower case", "`{low}`", "word"),
    Form("address parted by a tag", "PRIV-<b>{number}</b>", "word"),
    Form("name", "{name}", "name"),
    Form("name in code", "`{name}`", "word"),
    Form("name over two lines", "{first}\n{rest}", "name", PARAGRAPH),
    Form("name in code over two lines", "`{first}\n{rest}`", "word", PARAGRAPH),
    Form("name in a quote's code over two lines", "> `{first}\n> {rest}`", "word", PARAGRAPH),
    Form("name over two lines of a quote", "> {first}\n> *{rest}*", "word", PARAGRAPH),
    Form("name with a word in emphasis", "{first} *{rest}*", "word"),
    Form("name with a part in bold", "{head}**{tail}** {rest}", "word"),
    Form("name with a word in a tag", "{first} <b>{rest}</b>", "word"),
    Form("name parted by a line break tag", "{first}<br>{rest}", "word"),
    Form("name whose last words are a link", "{first} [{rest}](https://example.invalid/x)", "word"),
    Form("name whose first word is a link", "[{first}](https://example.invalid/x) {rest}", "word"),
    Form("name whose first word uses a reference", "[{first}][r] {rest}\n\n[r]: https://example.invalid/x\n", "word",
         PARAGRAPH),
    Form("name with a character reference", "{first}&#32;{rest}", "word"),
    Form("name in a diagram's label", 'A["{first}\\n{rest}"]', "word", FENCE),
    Form("title", "{title}", "word"),
    Form("title in code", "`{title}`", "word"),
    Form("title in emphasis", "{title_first} *{title_rest}*", "word"),
    Form("title's slug", "`x_{slug}_x`", "word"),
    Form("title's slug after a number sign", "`#{slug}`", "word"),
    Form("name's slug after a number sign", "`#{name_slug}`", "word"),
    Form("address with a blank", "`{spaced}`", "word"),
    Form("address with a number sign", "`{prefix} #{number}`", "word"),
    Form("address in one word", "`{prefix}{number}`", "word"),
    Form("address tied to a word", "`feature-{address}`", "word"),
    Form("address in a script with no case", "`{address}を参照`", "word"),
    Form("name in a script with no case", "`新しい{name}の`", "word"),
    Form("link", "[the plan](../priv/{file})", "link"),
    Form("link with a title", '[the plan](../priv/{file} "a title")', "link"),
    Form("link between angle brackets", "[`the` plan](<../priv/{file}>)", "link"),
    Form("image", "![the plan](../priv/{file})", "link"),
    Form("reference definition", "See [the plan][r].\n\n[r]: ../priv/{file}\n", "link", PARAGRAPH),
    Form("reference definition over two lines", "See [the plan][r].\n\n[r]:\n  ../priv/{file}\n", "link", PARAGRAPH),
    Form("url link", "[the plan]({host}{path})", "path"),
    Form("autolink", "<{host}{path}>", "path"),
    Form("bare url", "{host}{path}", "path"),
    Form("site url", "https://example.invalid/{stem}/", "path"),
    Form("raw html", '<a href="../priv/{file}">the plan</a>', "path"),
    Form("srcset", '<img srcset="../priv/{file} 2x">', "path"),
    Form("data attribute", '<i data-from="../priv/{file}">x</i>', "path"),
    Form("reference definition of a url", "See [the plan][r].\n\n[r]: {host}{path}\n", "path", PARAGRAPH),
    Form("file name", "{file}", "path"),
    Form("file name in code", "`{file}`", "path"),
    Form("file name without its extension", "{stem}", "path"),
    Form("file name with a percent-escape", "{percent}", "path"),
    Form("file name with a character reference", "{entity}", "path"),
    Form("file name encoded twice", "{twice}", "path"),
    Form("path between backslashes", "`{back}`", "path"),
    Form("file name in capitals", "{upper}", "path"),
    Form("file name with an unended character reference", "{unended}", "path"),
    Form("file name tied to a word before", "old-{file}", "path"),
    Form("file name tied to a word after", "{stem}_old", "path"),
    Form("file name in a script with no case", "詳細は{file}を参照", "path"),
)
"""The forms the residue gate is judged on."""
CARRIED = tuple(form for form in FORMS if form.key in (
    "address", "name", "name in code", "name with a word in emphasis", "title", "link", "url link", "bare url",
    "file name", "file name without its extension"))
"""The forms written where each case costs a command or a Registry: every kind, cited and uncited."""
ENDED = tuple(form for form in CARRIED if form.key in ("address", "name in code", "title", "link", "bare url", "file name"))
"""The forms written of an Entry that is retired by a command of its own, one of each kind."""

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
NO_CITATION = frozenset({"html comment", "html block", "fence", "quote", "front matter", "front matter title"})
"""Places where an Address or a name may stand uncited: `block`, which reads citations alone, may serve it there."""
COPIES = ("equal titles", "retired", "successor")
"""What else the file writes of a title: an Entry of equal title, each listing the other in `equal_titles`;
the card of a retired Entry; the `superseded_by` of a retired Entry it succeeds."""
HISTORIES = ("reason", "gone")
"""What `history = true` serves, written once for both trees, so that the second computation alone judges it: a retired
Entry's reason; the last text of a retired Entry whose file is gone."""


@dataclass(frozen=True)
class Case:
    """One generated Entry: `number`, its `adr` number, `place`, the `forms` it writes there, `copy`, none, or one of
    `COPIES`, whose second Entry is the next number, or of `HISTORIES`."""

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
        return {"retired": self.number, "successor": self.number + 1, "reason": self.number, "gone": self.number}.get(self.copy)

    def files(self, secret: Secret) -> dict[str, str]:
        it = " and ".join(form.written(secret) for form in self.forms)
        text = PLACES[self.place] if self.copy != "reason" else "# {id} — Case {n}\n\nText.\n"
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
    if form.kind in ("link", "path") or dangling == "redact":
        return True
    return dangling == "block" and form.kind in ("address", "name") and place not in NO_CITATION


def cases(seed: int = 0, drawn: int = 0) -> list[Case]:
    """Every form alone at every place it can stand, those of `CARRIED` in two titles that are equal and in a card's, those
    of `ENDED` in the title of a retired Entry's successor and in each history; then
    `drawn` cases of two or three forms side by side, by `seed`."""
    single = [(place, (form,), "") for place in PLACES for form in FORMS if form.only in (EVERYWHERE, place)]
    single += [("title", (form,), copy) for copy in COPIES for form in (ENDED if copy == "successor" else CARRIED)]
    single += [("paragraph", (form,), history) for history in HISTORIES for form in ENDED]
    chooser = random.Random(seed)
    inline = [form for form in FORMS if not form.only]
    mixed = [(chooser.choice(list(PLACES)), tuple(chooser.sample(inline, chooser.randrange(2, 4))), "")
             for _ in range(drawn)]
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
        """Under `block` too: no Citation is listed there, so the gate reads words (ADR-30.2.5)."""
        return hidden(self.form, "table header", dangling) or dangling == "block"


HEADERS = tuple(Header(f"tab{index}", form) for index, form in enumerate(CARRIED))
SHARED = "docs/log.md"
"""The File registry `log`, whose second row the view withholds and whose third, shown, writes a withheld Address."""


def tree(secret: Secret, longer: bool, all_cases: list[Case], gone: bool = True) -> dict[str, str]:
    """The files of one tree: every case written with `secret`, and, when `longer`, the withheld entries' text and
    sections, a withheld section of a shown Entry and a withheld row's text of other lengths; without the files of the cases that are `gone`."""
    more = "\nOne more private line.\n\n## 7. Another private part\n\nText.\n" if longer else ""
    lines = "\nMore private.\nAnd more.\n" if longer else ""
    out = {f"docs/adr/ADR-{1:03}.md": "# ADR-1 — Public decision\n\n## 1. Shown\n\nText.\n\n## 2. Hidden\n\nPrivate.\n"
                                  + lines + "\n## 3. Last\n\nText.\n",
           SHARED: f"# Log\n\n## LOG-1 — One\n\nText.\n\n## LOG-2 — Two\n\nPrivate.\n{lines}\n## LOG-3 — Three\n\n"
                   f"It follows {secret.address}.\n"}
    for item in (A, B):
        out[item.path] = f"# {item.address} — {item.title}\n\n## 1. Terms\n\nPrivate.\n{more}"
    for case in all_cases:
        if not (gone and case.copy == "gone"):
            out.update(case.files(secret))
    for header in HEADERS:
        out[f"docs/rows/{header.key}.md"] = header.text(secret)
    return out


def excluded() -> list[str]:
    return ["priv", A.name, B.name, "ADR-1.2", "LOG-2"]


def policy(dangling: str, history: bool = False, tables: tuple[str, ...] = ("row",), more: tuple[str, ...] = ()) -> str:
    keys = ["adr", "lexicon", "log", *tables]
    return (f"schema = 1\n\n[views.public]\ninclude = {json.dumps(keys)}\nexclude = {json.dumps([*excluded(), *more])}\n"
            f'dangling = "{dangling}"\nhistory = {str(history).lower()}\n')


def declared(box: Sandbox, tables: list[tuple[str, str]], name: str = "generated") -> Path:
    """A clone that declares every Registry, each of `tables` (key, prefix) a File registry of table rows, its names
    minted, nothing else granted."""
    remote = box.bare(f"{name}.git")
    clone = box.clone(remote, name)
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
    for minted in ("Ledger", A.name, B.name):
        box.tessr(clone, "mint", "lexicon", minted)
    return clone


def granted(box: Sandbox, clone: Path, tables: list[str]) -> None:
    """The working tree's entries committed, pushed and adopted, so every number their ids state is granted."""
    box.commit_all(clone, "entries", "--no-verify")
    box.push(clone)
    box.tessr(clone, "adopt", "docs/adr", "docs/priv", SHARED, *tables)


def built(box: Sandbox, all_cases: list[Case]) -> Path:
    """The repository of `all_cases`, its first tree committed, every number granted and each ended case retired."""
    clone = declared(box, [(header.key, header.key.upper()) for header in HEADERS])
    for path, text in tree(A, False, all_cases, gone=False).items():
        box.write(clone / path, text)
    granted(box, clone, [f"docs/rows/{header.key}.md" for header in HEADERS])
    for case in all_cases:
        if case.ended is not None:
            after = ("--by", f"ADR-{case.number}") if case.copy == "successor" else ("--force",)
            reason = case.forms[0].written(A) if case.copy == "reason" else "it ended"
            box.tessr(clone, "retire", "--now", f"ADR-{case.ended}", "--reason", reason, *after)
    for case in all_cases:
        if case.copy == "gone":
            box.git(clone, "rm", "-q", *case.files(A))
    box.commit_all(clone, "files gone", "--no-verify")
    box.push(clone)
    box.tessr(clone, "system", "fetch")
    return clone


SMALL_ROW = "# Rows\n\n| Id | Row | {header} |\n|---|---|---|\n| ROW-1 | One | a |\n"
"""The File registry `row` of the smallest repository, its one table's last header cell `{{header}}`."""


def small_repository(box: Sandbox, name: str = "generated") -> Path:
    """The smallest repository the smallest cases are written in: `ADR-1` to `ADR-4`, `ADR-4` retired by `ADR-2`,
    `LOG-1` to `LOG-3`, `ROW-1`, the two secrets' entries and names, every number granted, nothing written in any."""
    clone = declared(box, [("row", "ROW")], name)
    for path, text in {**{f"docs/adr/ADR-{number:03}.md": f"# ADR-{number} — Entry {number}\n" for number in range(1, 5)},
                       SHARED: "# Log\n\n## LOG-1 — One\n\n## LOG-2 — Two\n\n## LOG-3 — Three\n",
                       "docs/rows/row.md": SMALL_ROW.format(header="See"),
                       A.path: f"# {A.address} — {A.title}\n",
                       B.path: f"# {B.address} — {B.title}\n"}.items():
        box.write(clone / path, text)
    granted(box, clone, ["docs/rows/row.md"])
    box.tessr(clone, "retire", "--now", "ADR-4", "--by", "ADR-2", "--reason", "it ended")
    box.tessr(clone, "system", "fetch")
    return clone


# -- the smallest cases -------------------------------------------------------------------------------------------

POLICIES = ("block", "remove", "allow", "redact")
TWO, THREE, FOUR, ROWS, LOG = (f"docs/{name}.md" for name in ("adr/ADR-002", "adr/ADR-003", "adr/ADR-004",
                                                                 "rows/row", "log"))
LINK = "[the plan](../priv/{file})"


@dataclass(frozen=True)
class Small:
    """A smallest case: the `files` of the tree, each with the Secret's `{file}`, `{path}`, `{first}` and `{rest}`, and
    `{private}`, text the view withholds, of another length in each tree; the `policies` it must hold under."""

    name: str
    files: dict[str, str]
    policies: tuple[str, ...]

    def tree(self, secret: Secret) -> dict[str, str]:
        first, _, rest = secret.name.partition(" ")
        private = "Private." if secret is A else "Private.\nMore.\nAnd more."
        return {path: text.format(file=secret.file, path=secret.path, address=secret.address, first=first, rest=rest,
                                  private=private) for path, text in self.files.items()}


SMALLEST = (
    Small("a link in the title of an entry of equal title",
          {TWO: f"# ADR-2 — See {LINK}\n", THREE: f"# ADR-3 — See {LINK}\n"}, ("remove", "allow", "redact")),
    Small("a link in the title of a retired entry's card",
          {FOUR: f"# ADR-4 — See {LINK}\n"}, POLICIES),
    Small("a link in the title of a retired entry's successor",
          {TWO: f"# ADR-2 — See {LINK}\n"}, ("remove", "allow", "redact")),
    Small("a link in a setext title", {TWO: f"ADR-2 — See {LINK}\n===\n"}, ("remove", "allow", "redact")),
    Small("a link in the header of a shown row's table",
          {ROWS: SMALL_ROW.format(header=f"See {LINK}")}, POLICIES),
    Small("an autolink", {TWO: f"# ADR-2 — Two\n\n<{HOST}{{path}}>\n"}, POLICIES),
    Small("a url link in a table row between two backticks",
          {TWO: f"# ADR-2 — Two\n\n| a | b | c |\n|---|---|---|\n| ` | [x]({HOST}{{path}}) | ` |\n"}, POLICIES),
    Small("a name in a code span over two lines", {TWO: "# ADR-2 — Two\n\n`{first}\n{rest}`\n"}, ("redact",)),
    Small("the length of a withheld section before a shown one",
          {f"docs/adr/ADR-{1:03}.md": "# ADR-1 — One\n\n## 2. Hidden\n\n{private}\n\n## 3. Last\n"}, POLICIES),
    Small("the length of a withheld row before a shown row",
          {LOG: "# Log\n\n## LOG-1 — One\n\n## LOG-2 — Two\n\n{private}\n\n## LOG-3 — Three\n\nA plan.\n"}, POLICIES),
    Small("the length of a withheld row before a shown row that holds a cut",
          {LOG: "# Log\n\n## LOG-1 — One\n\n## LOG-2 — Two\n\n{private}\n\n## LOG-3 — Three\n\nSee {address}.\n"},
          ("redact",)),
)


def committed(box: Sandbox, clone: Path, branch: str, files: dict[str, str]) -> dict[str, Any]:
    """The graph of the tree `files` committed on `branch`, from the default branch, past the commit hook."""
    box.git(clone, "checkout", "-q", "-b", branch, "main")
    for path, text in files.items():
        box.write(clone / path, text)
    commit = box.commit_all(clone, branch, "--no-verify", "--allow-empty")
    box.git(clone, "checkout", "-q", "main")
    return json.loads(box.graph(clone, commit))


# -- the judgement ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Asked:
    """What one view is asked: a case, or a table's header, by `name`; its shown `roots`; whether the policy `judged` it,
    that is, says that the file tells nothing of it."""

    name: str
    roots: tuple[str, ...]
    judged: bool


def asked(all_cases: list[Case], dangling: str) -> list[Asked]:
    out = [Asked(case.name, tuple(f"ADR-{number}" for number in case.numbers),
                 case.judged(dangling) and case.copy not in HISTORIES) for case in all_cases]
    out += [Asked(header.name, (f"{header.key.upper()}-1", f"{header.key.upper()}-2"), header.judged(dangling))
            for header in HEADERS]
    return [*out, Asked("a withheld section of another length", ("ADR-1",), True),
            Asked("a withheld row of another length before a row that cites", ("LOG-3",), dangling in ("block", "redact"))]


def tables() -> tuple[str, ...]:
    return tuple(header.key for header in HEADERS)


DRAWN = 150
"""How many cases of forms drawn together a run adds to every form alone at every place."""


def drawn_repository(root) -> list[Any]:
    """The seed its drawn cases came from, and the graphs of its two trees."""
    seed = int(os.environ.get("TESSERA_GATE_SEED") or random.SystemRandom().randrange(2**32))
    all_cases = cases(seed, DRAWN)
    box = Sandbox(root / "sandbox")
    try:
        clone = built(box, all_cases)
        return [seed, committed(box, clone, "first", tree(A, False, all_cases)),
                committed(box, clone, "second", tree(B, True, all_cases))]
    finally:
        box.stop()
