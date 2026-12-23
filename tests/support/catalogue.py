"""The strings ADR-30.2.5's residue gate is specified by, each with the policies that must refuse it, stated from the
contract and computed by nothing: one repository holds them all, each in a shown Entry of its own, beside the withheld
things they are about. A policy a string is not refused under must export it, as written.

The withheld side: `priv`, a folder of numbered files; `sec`, whose entries are folders; `bare`, whose files are their
Address; four registries of one file each; and names. The shown side: `adr`, a Registry whose file ends as a withheld
one does, and the longer name `Falcon Wing Team`."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from support.kbrepos import CONFIG, LEXICON, SEP, Sandbox

HOST = "https://example.invalid/acme/app/blob/main/"
EVERY = frozenset({"block", "remove", "allow", "redact"})
REDACT = frozenset({"redact"})
NONE: frozenset[str] = frozenset()

DIRECTORY = """
[registries.{key}]
prefix = "{prefix}"
title = "Registry {key}"
counter_start = 1
lifetime = "{lifetime}"

[registries.{key}.storage]
kind = "directory"
path = "docs/{key}"
file_name = "{file_name}"

[registries.{key}.document]
kind = "markdown"

[[registries.{key}.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
ADR = DIRECTORY[DIRECTORY.index("[registries.{key}.storage]"):].format(key="adr", file_name="{PREFIX}-{n:03}.md")
FILE = """
[registries.{key}]
prefix = "{prefix}"
title = "Registry {key}"
counter_start = 1

[registries.{key}.storage]
kind = "file"
path = "{path}"

[registries.{key}.rows]
on = "heading"
level = 2
syntax = "{{id}} — {{title}}"
"""
GLOBAL = """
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
FOLDERS = (("priv", "PRIV", "{n:03}-{title}.md"), ("sec", "SEC", "{PREFIX}-{n:03}-{title}/README.md"),
           ("bare", "BARE", "{PREFIX}-{n:03}.md"))
FILES = (("rul", "RULE", "docs/rulings.md"), ("deal", "DEAL", "docs/acquire-initech.md"), ("memo", "MEMO", "notes.md"),
         ("far", "FAR", "docs/far/ledger.md"), ("near", "NEAR", "docs/near/ledger.md"), ("shared", "SHARE", "docs/notes.md"))
SHOWN = ("adr", "near", "shared", "lexicon")
NAMES = ("Falcon Wing", "Falcon Wing Team", "Vault", "Entry")
ENDED = "Iron Strongroom"
"""An alias `Vault` had and has no more."""
WITHHELD = ("priv", "sec", "bare", "rul", "deal", "memo", "far", "Falcon Wing", "Vault", "Entry", "ADR-1.2", "ADR-1.3")


def one_file(prefix: str, title: str) -> str:
    return f"# Rows\n\n## {prefix}-1 — {title}\n\nText.\n"


ENTRIES = {
    f"docs/adr/ADR-{1:03}.md": "# ADR-1 — Public decision\n\n## 1. Shown part\n\nText.\n\n## 2. Hidden terms\n\nPrivate.\n"
                               "\n## 3. Décision d'achat\n\nPrivate.\n",
    "docs/priv/001-acquire-initech.md": "# PRIV-1 — Acquire Initech\n\nPrivate.\n",
    "docs/priv/002-see-the-plan.md": "# PRIV-2 — See [the plan](https://example.invalid/x)\n\nPrivate.\n",
    "docs/priv/003-wedgewood.md": "# PRIV-3 — Wedgewood\n\nPrivate.\n",
    "docs/priv/004-public-decision.md": "# PRIV-4 — Public decision\n\nPrivate.\n",
    "docs/priv/005-close-lisbon.md": "# PRIV-5 — Close Lisbon\n\nPrivate.\n",
    "docs/priv/006-sell-porto.md": "# PRIV-6 — Sell Porto\n\nPrivate.\n",
    "docs/priv/007-buy-vigo.md": "# PRIV-7 — Buy Vigo\n\nPrivate.\n",
    "docs/priv/008-cloture-d-usine.md": "# PRIV-8 — Clôture d'usine\n\nPrivate.\n",
    "docs/priv/009-lease\u202eseville.md": "# PRIV-9 — Lease\n\nPrivate.\n",
    "docs/priv/010-rent\u2028toledo.md": "# PRIV-10 — Rent\n\nPrivate.\n",
    "docs/sec/SEC-002-secret-plan/README.md": "# SEC-2 — Secret plan\n\nPrivate.\n",
    "docs/sec/SEC-003-acquisition/README.md": "# SEC-3 — Acquisition\n\nPrivate.\n",
    "docs/bare/BARE-002.md": "# BARE-2 — Tungsten\n\nPrivate.\n",
    "docs/rulings.md": one_file("RULE", "Gravel"),
    "docs/acquire-initech.md": one_file("DEAL", "Basalt"),
    "notes.md": one_file("MEMO", "Granite"),
    "docs/far/ledger.md": one_file("FAR", "Marble"),
    "docs/near/ledger.md": one_file("NEAR", "Slate"),
    "docs/notes.md": one_file("SHARE", "Chalk"),
}
GONE = {"PRIV-5": "docs/priv/005-close-lisbon.md", "PRIV-6": "docs/priv/006-sell-porto.md",
        "PRIV-7": "docs/priv/007-buy-vigo.md"}
"""The withheld entries the tree no longer holds where their Ledger row says: `PRIV-5` removed, `PRIV-6` retired and
removed, `PRIV-7` moved to `MOVED`."""
MOVED = "docs/priv/007-buy-coruna.md"


@dataclass(frozen=True)
class Written:
    """`text`, written in a shown Entry's body, and the policies that must `refuse` it."""

    text: str
    refuse: frozenset[str]
    why: str


def said(refuse: frozenset[str], why: str, *texts: str) -> list[Written]:
    return [Written(text, refuse, why) for text in texts]


FILE_NAME = "001-acquire-initech.md"
PATHS = said(
    EVERY, "a withheld file's path, however it is written",
    f"See {FILE_NAME} for it.", f"See `{FILE_NAME}`.", f"See ../priv/{FILE_NAME} there.",
    f"See {HOST}docs/priv/{FILE_NAME} there.", f"See <{HOST}docs/priv/{FILE_NAME}>.",
    f"See [it]({HOST}docs/priv/{FILE_NAME}).", "See 001%2Dacquire-initech.md.", "See 001&#45;acquire-initech.md.",
    "See 001%252Dacquire-initech.md.", "See 001&amp;#45;acquire-initech.md.", "See `docs\\priv\\001-acquire-initech.md`.",
    "See 001-Acquire-INITECH.MD.", "See 1-acquire-initech.md.", "See 001-acqu\u200bire-initech.md.",
    f'<img srcset="../priv/{FILE_NAME} 2x">', f'<div data-from="../priv/{FILE_NAME}">x</div>',
    f"<!-- {FILE_NAME} -->", f"```\ncat docs/priv/{FILE_NAME}\n```",
    "See 001-acquire-initech there.", "See https://example.invalid/001-acquire-initech/ there.",
    "See `001-acquire-initech.pdf`.", "See 001-acquire-**initech**.md.")
FOLDER_NAMES = said(
    EVERY, "the folder of a withheld README.md is its file's name",
    "See SEC-002-secret-plan there.", "See `SEC-002-secret-plan.zip`.", "See ../sec/SEC-002-secret-plan/ there.",
    f"See {HOST}docs/sec/SEC-002-secret-plan/README.md there.", "See SEC-002-secret-plan/README.md there.",
    "See SEC-003-acquisition in a sentence.")
ONE_FILE = said(
    EVERY, "a file of two words, with its extension, without it, or beside a slash",
    "See acquire-initech.md there.", "See acquire-initech there.", "See docs/acquire-initech there.",
    "See rulings.md there.", "See docs/rulings there.", "See `rulings/1`.", "See https://example.invalid/rulings/ there.",
    "See `BARE-002.md`.", "See docs/bare/BARE-002 there.",
    "See notes.md there.", "See far/ledger.md there.", "See docs/far/ledger.md there.",
    "See far/ledger there.", "See `far/ledger`.", "See https://example.invalid/far/ledger/ there.")
UNWRITABLE = said(
    EVERY, "a file's name that holds a mark, which is dropped, or a line separator, which is a blank of the path",
    "See 009-lease\u202eseville.md there.", "See 009-leaseseville.md there.", "See 009-leaseseville there.",
    "See 010-rent\u2028toledo.md there.", "See 010-rent toledo.md there.", "See 010-rent%E2%80%A8toledo.md there.")
RECORDED = said(
    EVERY, "the path a Ledger row records of an Entry removed, retired or moved, and the path it has now",
    "See 005-close-lisbon.md there.", "See 006-sell-porto.md there.", "See 007-buy-vigo.md there.",
    "See 007-buy-coruna.md there.")
ANCHORS = said(EVERY, "a withheld section's slug just after a #, Tessera's and GitHub's", "See `#hidden-terms` there.",
               "See https://example.invalid/page#hidden-terms there.", "See `#decision-d-achat` there.",
               "See `#décision-dachat` there.", "See https://example.invalid/page#d%C3%A9cision-dachat there.")
WORDS = said(
    REDACT, "a withheld Address, name or title, however its words are parted",
    "See `PRIV-1`.", "See `PRIV-001`.", "See `priv-1`.", "See `PRIV-<b>1</b>`.", "See PRIV&#45;1 there.",
    "See `Falcon Wing`.", "See Falcon *Wing* there.", "See Fal**con** Wing there.", "See Falcon <b>Wing</b> there.",
    "See Falcon<br>Wing there.", "See Falcon [Wing](https://example.invalid) there.",
    "See [Falcon](https://example.invalid) Wing there.", "See [Falcon][r] Wing there.\n\n[r]: https://example.invalid",
    "See Falcon&#32;Wing there.", '```mermaid\nA["Falcon\\nWing"]\n```', "See `Falcon\nWing`.", "> See `Falcon\n> Wing`.",
    "```\nFalcon\nWing\n```", "The `Vault` is a name of one word.",
    "The `Iron Strongroom` is what we called it.",
    "We Acquire Initech soon.", "See `Acquire Initech`.", "See `acquire-initech-old`.",
    "It says See the plan of it.", "It says `See [the plan](https://example.invalid/x)`.", "It is at `#see-the-plan`.",
    "The Close Lisbon matter is over.", "The Sell Porto matter is over.",
    "A Clôture d'usine was told.", "See `cloture-d-usine`.", "See `clôture-dusine`.", "It is at `#clôture-dusine`.",
    "See `falcon-wing-team`.")
"""`acquire-initech-old` holds the title's slug, which no `-` after it ends, and is no page of `docs/acquire-initech.md`,
which one does. `falcon-wing-team` is no name, since a name keeps its case, and holds the slug of `Falcon Wing`."""
TIED = said(REDACT, "a longer name a - or a _ makes, in which redact finds the title's slug",
            "See old-001-acquire-initech.md there.", "See draft_001-acquire-initech.md there.",
            "See 001-acquire-initech-old there.")
EXPORTS = [
    *said(NONE, "a README.md is every folder's", "See README.md there.", "See `README.md`."),
    *said(NONE, "a last name of one word, with no slash", "Our rulings live elsewhere."),
    *said(NONE, "a path's words parted by a blank, and no title in its case", "They acquire initech soon."),
    *said(NONE, "an Address a - or a _ ties to a word", "See `feature-PRIV-1`.", "See `fix_PRIV-1`."),
    *said(NONE, "a longer folder's name", "See OLD-SEC-003-acquisition/ there."),
    *said(NONE, "encoded text", "![x](data:text/plain;base64,RmFsY29uIFdpbmc=)"),
    *said(NONE, "the configuration file's path", "See `.tessera/registries.toml`."),
    *said(NONE, "a longer path that a shown file has", "See docs/notes.md there."),
    *said(NONE, "a last name that a shown file has too", "See ledger.md there.", "See near/ledger.md there.",
          "See near/ledger there.", "See pub/ledger there."),
    *said(NONE, "a page of one word whose folder no slash parts from it", "See far-ledger there.", "See `far_ledger`."),
    *said(REDACT, "an Address alone in code is a word, where the file is its Address", "See `BARE-002`."),
    *said(NONE, "a title of one word", "The Wedgewood matter is over."),
    *said(NONE, "a name in another case", "A falcon wing is a wing.", "The vault is shut."),
    *said(NONE, "a title that a shown node has too", "This is a Public decision of ours."),
    *said(NONE, "a longer name that is shown", "Ask the Falcon Wing Team of it.", "Ask `Falcon Wing Team` of it.",
          "Ask `Falcon-Wing-Team` of it."),
    *said(NONE, "another repository's Address", f"See `lib{SEP}PRIV-1`."),
    *said(NONE, "a longer number, a longer word", "See `PRIV-100`, `XPRIV-1` and `Vaults`."),
    *said(REDACT, "a slug of a withheld section that no # leads is its title's, a word", "See `hidden-terms`.",
          "See `décision-dachat`."),
]
CATALOGUE = (*PATHS, *FOLDER_NAMES, *ONE_FILE, *UNWRITABLE, *RECORDED, *ANCHORS, *WORDS, *TIED, *EXPORTS)
FIRST = 10
"""The `adr` number of the first string's Entry."""


def address(written: Written) -> str:
    return f"ADR-{FIRST + CATALOGUE.index(written)}"


def file(written: Written) -> str:
    return f"docs/adr/{address(written).replace('ADR-', 'ADR-0' if CATALOGUE.index(written) < 90 else 'ADR-')}.md"


def document(written: Written) -> str:
    return f"# {address(written)} — Case {FIRST + CATALOGUE.index(written)}\n\n{written.text}\n"


def policy(dangling: str, exclude: tuple[str, ...] = (), history: bool = False) -> str:
    return (f"schema = 1\n\n[views.public]\ninclude = {json.dumps(SHOWN)}\nexclude = "
            f'{json.dumps([*WITHHELD, *exclude])}\ndangling = "{dangling}"\nhistory = {str(history).lower()}\n')


def configured(clone: Path, box: Sandbox, declared: str, files: dict[str, str]) -> None:
    """`init`'s draft with `adr`'s storage declared here and `declared` after it, each of `files` written empty of entries."""
    config = clone / CONFIG
    storage = '[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n'
    drafted = config.read_text("utf-8")
    assert storage in drafted, drafted
    box.write(config, drafted.replace(storage, "").rstrip("\n") + "\n" + ADR + declared)
    for path, text in files.items():
        box.write(clone / path, text)


def started(box: Sandbox, name: str) -> Path:
    remote = box.bare(f"{name}.git")
    clone = box.clone(remote, name)
    box.write(clone / "README.md", "# Project\n")
    box.commit_all(clone, "start")
    box.push(clone)
    box.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    box.git(clone, "remote", "set-head", "origin", "--auto")
    box.tessr(clone, "init", "--defaults", "--preset", "decisions")
    return clone


def built(box: Sandbox, name: str = "catalogue") -> Path:
    """The repository of the whole catalogue, committed at its default branch, every number granted."""
    clone = started(box, name)
    declared = "".join(DIRECTORY.format(key=key, prefix=prefix, file_name=file_name,
                                        lifetime="temporary" if key == "priv" else "durable")
                       for key, prefix, file_name in FOLDERS)
    declared += "".join(FILE.format(key=key, prefix=prefix, path=path) for key, prefix, path in FILES) + GLOBAL
    configured(clone, box, declared, {**{path: "# Rows\n" for _, _, path in FILES}, "docs/lexicon.md": LEXICON})
    box.commit_all(clone, "Declare Tessera registries")
    box.push(clone)
    box.tessr(clone, "init")
    box.identity(clone)
    for declared_name in NAMES:
        box.tessr(clone, "mint", "lexicon", declared_name, *(("--alias", ENDED) if declared_name == "Vault" else ()))
    for path, text in {**ENTRIES, **{file(written): document(written) for written in CATALOGUE}}.items():
        box.write(clone / path, text)
    box.commit_all(clone, "entries", "--no-verify")
    box.push(clone)
    box.tessr(clone, "adopt", *(f"docs/{key}" for key in ("adr", "priv", "sec", "bare")), *(path for _, _, path in FILES))
    box.tessr(clone, "retire", "--now", "PRIV-6", "--force", "--reason", "it ended")
    for gone in ("PRIV-5", "PRIV-6"):
        box.git(clone, "rm", "-q", GONE[gone])
    box.git(clone, "mv", GONE["PRIV-7"], MOVED)
    rows = (clone / "docs/lexicon.md").read_text("utf-8")
    assert f"| {ENDED} |" in rows, rows
    box.write(clone / "docs/lexicon.md", rows.replace(f"| {ENDED} |", "|  |"))
    box.tessr(clone, "retire", "--now", "--name", ENDED)
    box.commit_all(clone, "two gone, one moved, a name ended", "--no-verify")
    box.push(clone)
    box.tessr(clone, "system", "fetch")
    return clone
