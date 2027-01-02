"""The strings ADR-30.2.5's residue gate is specified by, each with the policies that must refuse it, stated from the
contract and computed by nothing: one repository holds them all, each in a shown Entry of its own, beside the withheld
things they are about. A policy a string is not refused under must export it, as written.

The withheld side: `priv`, a folder of numbered files; `sec`, `idx` and `dec`, whose entries are folders; `bare` and
`home`, whose files and folders are their Address; `full`, whose files start with one; `forge`, whose prefix was another; `deals`, a Registry of two words;
registries of one file each; and names. The shown side: `adr`, two registries whose file ends as a withheld one does, one
whose title holds a withheld Registry's, and longer names."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from support.kbrepos import CONFIG, LEXICON, SEP, Sandbox

HOST = "https://example.invalid/acme/app/blob/main/"
EVERY = frozenset({"block", "remove", "allow", "redact"})
REDACT = frozenset({"redact"})
BLOCK = frozenset({"block"})
NONE: frozenset[str] = frozenset()

DIRECTORY = """
[registries.{key}]
prefix = "{prefix}"
title = "{title}"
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
SHAPE = """
[[registries.adr.shape.sections]]
title = "Alternatives rejected"
required = false

[[registries.adr.shape.fields]]
name = "Status"
required = false
"""
ADR = DIRECTORY[DIRECTORY.index("[registries.{key}.storage]"):].format(key="adr", file_name="{PREFIX}-{n:03}.md") + SHAPE
FILE = """
[registries.{key}]
prefix = "{prefix}"
title = "{title}"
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
           ("idx", "IDX", "{PREFIX}-{n:03}-{title}/index.md"), ("dec", "DEC", "{n:03}-{title}/decision.md"),
           ("bare", "BARE", "{PREFIX}-{n:03}.md"), ("full", "FULL", "{PREFIX}-{n:03}-{title}.md"),
           ("home", "HOME", "{PREFIX}-{n:03}/README.md"),
           ("forge", "FORGE", "{n:03}-{title}.md"), ("deals", "DEAL", "{n:03}-{title}.md"),
           ("archive", "ARCH", "{n:03}-{title}.md"))
FILES = (("rul", "RULE", "docs/rulings.md"), ("firm", "FIRM", "docs/acquire-initech.md"), ("memo", "MEMO", "notes.md"),
         ("far", "FAR", "docs/far/ledger.md"), ("near", "NEAR", "docs/near/ledger.md"), ("shared", "SHARE", "docs/notes.md"),
         ("stat", "STAT", "docs/status.md"), ("own", "OWN", "docs/catalogue.md"), ("way", "WAY", "docs/roadmap.md"),
         ("scheme", "SCHEME", "docs/kept/plan.md"), ("roadmap", "ROAD", "docs/pub/2026.plan.md"),
         ("cjk", "CJK", "docs/計画.md"), ("day", "DAY", "docs/2026-12-23.md"),
         ("safe", "SAFE", "docs/security/audit.md"), ("told", "TOLD", "docs/guide/security-audit.md"),
         ("under", "UNDER", "docs/kept/trade_log.md"), ("hyphen", "HYPHEN", "docs/pub/trade-log.md"),
         ("both", "BOTH", "docs/kept/price_log.md"), ("dash", "DASH", "docs/pub/price-log.md"),
         ("same", "SAME", "docs/open/price_log.md"))
TITLES = {"deals": "Secret deals", "archive": "Secret deals archive"}
FORMER = "ANVIL"
"""The prefix `forge` had."""
SHOWN = ("adr", "near", "shared", "roadmap", "archive", "told", "hyphen", "dash", "same", "lexicon")
NAMES = ("Falcon Wing", "Falcon Wing Team", "Vault", "Entry", "Entry shape", "Address", "HOME", "withheld",
         "Architecture decision records", "catalogue", "Buy Vigo Fund", "Acquire Initech Board")
ENDED = "Iron Strongroom"
"""An alias `Vault` had and has no more."""
WITHHELD = (*(key for key, _, _ in (*FOLDERS, *FILES) if key not in SHOWN), "Falcon Wing", "Vault", "Entry", "Address",
            "HOME", "withheld", "Architecture decision records", "catalogue", "ADR-1.2", "ADR-1.3", "ADR-1.4", f"ADR-1.{7}")


def one_file(prefix: str, title: str) -> str:
    return f"# Rows\n\n## {prefix}-1 — {title}\n\nText.\n"


def entry(address: str, title: str) -> str:
    return f"# {address} — {title}\n\nPrivate.\n"


FORGED = "docs/forge/002-zinc-works.md"
"""The document that `forge` numbered under its former prefix."""
ENTRIES = {
    f"docs/adr/ADR-{1:03}.md": "# ADR-1 — Public decision\n\n## 1. Shown part\n\nText.\n\n## 2. Hidden terms\n\nPrivate.\n"
                               "\n## 3. Décision d'achat\n\nPrivate.\n\n## 4. Alternatives rejected\n\nPrivate.\n"
                               "\n## 5. Acquire initech\n\nText.\n"
                               "\n## 6. Phase\n\nText.\n\n## 7. Phase 2\n\nPrivate.\n",
    "docs/priv/001-acquire-initech.md": entry("PRIV-1", "Acquire Initech"),
    "docs/priv/002-see-the-plan.md": entry("PRIV-2", "See [the plan](https://example.invalid/x)"),
    "docs/priv/003-wedgewood.md": entry("PRIV-3", "Wedgewood"),
    "docs/priv/004-public-decision.md": entry("PRIV-4", "Public decision"),
    "docs/priv/005-close-lisbon.md": entry("PRIV-5", "Close Lisbon"),
    "docs/priv/006-sell-porto.md": entry("PRIV-6", "Sell Porto"),
    "docs/priv/007-buy-vigo.md": entry("PRIV-7", "Buy Vigo"),
    "docs/priv/008-cloture-d-usine.md": entry("PRIV-8", "Clôture d'usine"),
    "docs/priv/009-lease\u202eseville.md": entry("PRIV-9", "Lease"),
    "docs/priv/010-rent\u2028toledo.md": entry("PRIV-10", "Rent"),
    "docs/priv/011-node-js.md": entry("PRIV-11", "Node.js"),
    "docs/priv/012-one-more.md": entry("PRIV-12", "買収計画"),
    "docs/priv/013-close-malaga.md": entry("PRIV-13", "Close Malaga: how we pay"),
    "docs/priv/014-tin.md": entry("PRIV-14", "Tin: how we pay"),
    "docs/sec/SEC-002-secret-plan/README.md": entry("SEC-2", "Secret plan"),
    "docs/sec/SEC-003-acquisition/README.md": entry("SEC-3", "Acquisition"),
    "docs/idx/IDX-002-quiet-harbour/index.md": entry("IDX-2", "Harbour"),
    "docs/dec/002-silent-river/decision.md": entry("DEC-2", "River"),
    "docs/bare/BARE-002.md": entry("BARE-2", "Tungsten"),
    "docs/full/FULL-004-merger.md": entry("FULL-4", "Merger"),
    "docs/home/HOME-002/README.md": entry("HOME-2", "Copper"),
    FORGED: entry("FORGE-2", "Zinc"),
    "docs/deals/001-nickel-mine.md": entry("DEAL-1", "Nickel"),
    "docs/archive/001-old-coal.md": entry("ARCH-1", "Coal"),
    "docs/rulings.md": one_file("RULE", "Gravel") + "\n## RULE-2 — Shale\n\nText.\n",
    "docs/acquire-initech.md": one_file("FIRM", "Basalt"),
    "notes.md": one_file("MEMO", "Granite"),
    "docs/far/ledger.md": one_file("FAR", "Marble"),
    "docs/near/ledger.md": one_file("NEAR", "Slate"),
    "docs/notes.md": one_file("SHARE", "Chalk"),
    "docs/status.md": one_file("STAT", "Flint"),
    "docs/catalogue.md": one_file("OWN", "Quartz"),
    "docs/roadmap.md": one_file("WAY", "Gypsum"),
    "docs/kept/plan.md": one_file("SCHEME", "Onyx"),
    "docs/pub/2026.plan.md": one_file("ROAD", "Jade"),
    "docs/計画.md": one_file("CJK", "計画"),
    "docs/2026-12-23.md": one_file("DAY", "Opal"),
    "docs/security/audit.md": one_file("SAFE", "Topaz"),
    "docs/guide/security-audit.md": one_file("TOLD", "Pearl"),
    "docs/kept/trade_log.md": one_file("UNDER", "Agate"),
    "docs/pub/trade-log.md": one_file("HYPHEN", "Beryl"),
    "docs/kept/price_log.md": one_file("BOTH", "Garnet"),
    "docs/pub/price-log.md": one_file("DASH", "Zircon"),
    "docs/open/price_log.md": one_file("SAME", "Spinel"),
}
GONE = {"PRIV-5": "docs/priv/005-close-lisbon.md", "PRIV-6": "docs/priv/006-sell-porto.md",
        "PRIV-7": "docs/priv/007-buy-vigo.md"}
"""The withheld entries the tree no longer holds where their Ledger row says: `PRIV-5` removed, `PRIV-6` retired and
removed, `PRIV-7` moved to `MOVED`."""
MOVED = "docs/priv/007-buy-coruna.md"


@dataclass(frozen=True)
class Written:
    """`text`, written in a shown Entry's body, or in its title when it is a retired Entry's `card`; the policies that
    must `refuse` it; `redacted`, what `redact` serves in its place where it cuts a Citation; `clause`, what it says."""

    text: str
    refuse: frozenset[str]
    clause: str
    card: bool = False
    redacted: str | None = None

    def served(self, dangling: str) -> str:
        return self.redacted if dangling == "redact" and self.redacted is not None else self.text


def said(refuse: frozenset[str], clause: str, *texts: str, card: bool = False, redacted: str | None = None) -> list[Written]:
    return [Written(text, refuse, clause, card, redacted) for text in texts]


FILE_NAME = "001-acquire-initech.md"
CATALOGUE = (
    *said(EVERY, "a file's last name",
          f"See {FILE_NAME} for it.", f"See `{FILE_NAME}`.", f"See ../priv/{FILE_NAME} there.",
          f"<!-- {FILE_NAME} -->", f"```\ncat docs/priv/{FILE_NAME}\n```", "See 1-acquire-initech.md.",
          "See 001-Acquire-INITECH.MD.", "See FULL-004-merger.md there."),
    *said(EVERY, "a file in a url or an attribute",
          f"See {HOST}docs/priv/{FILE_NAME} there.", f"See <{HOST}docs/priv/{FILE_NAME}>.",
          f"See [it]({HOST}docs/priv/{FILE_NAME}).", f'<img srcset="../priv/{FILE_NAME} 2x">',
          f'<div data-from="../priv/{FILE_NAME}">x</div>'),
    *said(EVERY, "an encoded file",
          "See 001%2Dacquire-initech.md.", "See 001&#45;acquire-initech.md.", "See 001&#45acquire-initech.md.",
          "See 001&#x2D;acquire-initech.md.", "See 001%252Dacquire-initech.md.", "See 001&amp;#45;acquire-initech.md.",
          "See 001%FFacquire-initech.md."),
    *said(EVERY, "a file between backslashes", "See `docs\\priv\\001-acquire-initech.md`.", "See `docs\\rulings`.",
          "See `rulings\\1`."),
    *said(EVERY, "a file with markup in it", "See 001-acquire-**initech**.md.", "See 001-<b>acquire</b>-initech.md."),
    *said(EVERY, "a file with a format character in it", "See 001-acqu\u200bire-initech.md.",
          "See 009-lease\u202eseville.md there.", "See 009-leaseseville.md there.", "See 009-leaseseville there."),
    *said(EVERY, "a file whose name holds a blank", "See 010-rent\u2028toledo.md there.", "See 010-rent toledo.md there.",
          "See 010-rent%E2%80%A8toledo.md there."),
    *said(EVERY, "a page", "See 001-acquire-initech there.", "See https://example.invalid/001-acquire-initech/ there.",
          "See `001-acquire-initech.pdf`.", "See acquire-initech there.", "See docs/acquire-initech there."),
    *said(EVERY, "a telling name tied to a word", "See old-001-acquire-initech.md there.",
          "See draft_001-acquire-initech.md there.", "See 001-acquire-initech-old there.",
          "See OLD-SEC-003-acquisition/ there."),
    *said(EVERY, "the folder of a README.md", "See SEC-002-secret-plan there.", "See `SEC-002-secret-plan.zip`.",
          "See ../sec/SEC-002-secret-plan/ there.", f"See {HOST}docs/sec/SEC-002-secret-plan/README.md there.",
          "See docs/home/HOME-002/ there."),
    *said(EVERY, "the folder of an index.md", "See IDX-002-quiet-harbour there.", "See `IDX-002-quiet-harbour.zip`.",
          "See `IDX-002-quiet-harbour/index.md`."),
    *said(EVERY, "the folder a file_name gives", "See 002-silent-river there.", "See `002-silent-river.zip`.",
          "See `old-002-silent-river`."),
    *said(EVERY, "a path that starts with an Address", "See SEC-003-acquisition in a sentence.", "See FULL-004-merger there."),
    *said(EVERY, "a path that starts with an Address, in a card's title", "SEC-003-acquisition", card=True),
    *said(EVERY, "a file of one word with its extension", "See rulings.md there.", "See `BARE-002.md`.",
          "See plan.md there.", "See `計画.md`.", "See 2026-12-23.md there."),
    *said(EVERY, "a page of one word beside a slash", "See docs/rulings there.", "See `rulings/1`.",
          "See https://example.invalid/rulings/ there.", "See docs/bare/BARE-002 there.", "See docs/2026-12-23 there."),
    *said(NONE, "a page of one word alone", "Our rulings live elsewhere.", "We met on 2026-12-23 of it."),
    *said(NONE, "a file or a page of one word tied to a word", "See old-rulings.md there.", "See my_rulings.md there.",
          "See release-notes.md there.", "See docs/rulings-old there.", "See `rulings.md_old`."),
    *said(EVERY, "a tail that takes the folder in", "See far/ledger.md there.", "See docs/far/ledger.md there.",
          "See far/ledger there.", "See `far\\ledger`.", "See https://example.invalid/far/ledger/ there."),
    *said(NONE, "a last name that a shown file has too", "See ledger.md there.", "See near/ledger.md there.",
          "See near/ledger there.", "See pub/ledger there."),
    *said(NONE, "a page of one word whose folder no slash parts from it", "See far-ledger there.", "See `far_ledger`."),
    *said(EVERY, "a path no tail of which is its own", "See notes.md there."),
    *said(NONE, "a longer path that a shown file has", "See docs/notes.md there.", "See `docs\\notes.md` there.", "See 2026.plan.md there.",
          "See docs/pub/2026.plan.md there.", "See 2026.plan there."),
    *said(EVERY, "a path whose words a longer shown one parts otherwise", "See `docs/security/audit.md`, for now.",
          f"See {HOST}docs/security/audit.md there.", '<a href="../security/audit.md">x</a>', "See `security\\audit.md`."),
    *said(NONE, "a longer shown path, parted as it is itself", "See security-audit.md there.",
          "See docs/guide/security-audit.md there.", "See `docs\\guide\\security-audit.md`.", "See security-**audit**.md there."),
    *said(EVERY, "the path a Ledger row records, and the one it has now", "See 005-close-lisbon.md there.",
          "See 006-sell-porto.md there.", "See 007-buy-vigo.md there.", "See 007-buy-coruna.md there."),
    *said(NONE, "a file every folder has", "See README.md there.", "See `index.md`."),
    *said(NONE, "a path's words parted by a blank", "They acquire initech soon."),
    *said(NONE, "encoded text", "![x](data:text/plain;base64,RmFsY29uIFdpbmc=)"),
    *said(NONE, "the configuration file's path", "See `.tessera/registries.toml`."),
    *said(EVERY, "a page that a shown Registry's field is named as", "See docs/status there.", "See status.md there."),
    *said(NONE, "a page that is the project's name or a shown Registry's key", "See docs/catalogue there.",
          "See docs/roadmap there."),
    *said(EVERY, "a file whose page is the project's name or a shown Registry's key", "See catalogue.md there.",
          "See roadmap.md there."),
    *said(EVERY, "the anchor of a withheld section", "See `#hidden-terms` there.",
          "See https://example.invalid/page#hidden-terms there.", "See `#decision-d-achat` there.",
          "See `#décision-dachat` there.", "See https://example.invalid/page#d%C3%A9cision-dachat there.",
          "See `#hidden-terms-2` there.", "See `#décision-dachat-1` there."),
    *said(EVERY, "the anchor of a withheld section's numbered heading", "See `#2-hidden-terms` there.",
          "See https://example.invalid/page#2-hidden-terms there.", "See `#3-decision-d-achat` there.",
          "See `#3-décision-dachat` there.", "See `#2-hidden-terms-1` there."),
    *said(NONE, "an anchor that a shown heading has", "See `#acquire-initech` there.",
          "See https://example.invalid/page#acquire-initech there."),
    *said(NONE, "the whole anchor of a shown section's numbered heading", "See `#5-acquire-initech` there.",
          "See https://example.invalid/page#5-acquire-initech-1 there."),
    *said(EVERY, "a longer anchor or another than a shown heading has", "See `#5-acquire-initech-old` there.",
          "See `#6-acquire-initech` there."),
    *said(EVERY, "a withheld anchor that a shown one and a repeat's number spell", "See `#phase-2` there.",
          "See `#7-phase-2` there."),
    *said(NONE, "a shown anchor with a repeat's number", "See `#phase` there.", "See `#phase-1` there.",
          "See `#6-phase-1` there."),
    *said(REDACT, "the slug of a withheld section's title", "See `hidden-terms`.", "See `décision-dachat`.",
          "See `#hidden-terms-old` there."),
    *said(REDACT, "a withheld section's Address and title", "See `ADR-1.2`.", "See `adr 1.2`.", "The Hidden terms are told."),
    *said(REDACT, "an Address", "See `PRIV-1`.", "See `PRIV-001`.", "See `priv-1`.", "See `PRIV-<b>1</b>`.",
          "See PRIV&#45;1 there.", "See `BARE-002`.", "See `catalogue" + SEP + "PRIV-1`."),
    *said(REDACT, "an Address whatever parts it", "See `priv 1`.", "See `PRIV  1`.", "See `PRIV #1`.", "See `PRIV1`.",
          "See `priv001`."),
    *said(REDACT, "an Address tied to a word", "See `feature-PRIV-1`.", "See `fix_PRIV-1`."),
    *said(REDACT, "an Address in a former prefix", f"See `{FORMER}-2`.", f"See `{FORMER.lower()}-002`."),
    *said(BLOCK, "a Citation of an Address", "It says RULE-1 of it.", redacted="It says [withheld] of it."),
    *said(NONE, "an Address with a letter joined to it", "See `PRIV-1a`.", "It is PRIV-1st of them.", "See PRIV-001b there.",
          "See `aPRIV-1`.", "See `ROW-1.PRIV-1st` draft.", "See `HOME-9.PRIV-2Acquire`.", f"See `{FORMER}-2x`.", "See `ADR-1.2" + "a`."),
    *said(NONE, "an Address with a letter joined to it, which is another's or in another case", "See `priv-1a`.",
          f"See `lib{SEP}PRIV-1a`.", "See `PRIV 1a`.", "See `2PRIV-1`."),
    *said(NONE, "a withheld file's name that a shown one equals but for what parts its words", "See trade_log.md there.",
          "See `trade_log`.", "See TRADE_LOG.MD there.", "See trade-log.md there.", "See trade_log.md and trade_log there."),
    *said(NONE, "a withheld file's name that a shown file has too", "See price_log.md there.", "See price-log.md there."),
    *said(EVERY, "that withheld file with its folder", "See kept/trade_log.md there.", "See kept/price_log.md there."),
    *said(NONE, "the part of a title before its colon", "We Close Malaga soon.", "We close Malaga soon.", "See `Tin` there.",
          "It says how we pay."),
    *said(REDACT, "a title that holds a colon", "It says Close Malaga: how we pay."),
    *said(NONE, "a longer number or a longer word", "See `PRIV-100`, `XPRIV-1` and `Vaults`."),
    *said(NONE, "another repository's Address or name", f"See `lib{SEP}PRIV-1`.", f"See `lib{SEP}Falcon Wing`.",
          f"See `owner{SEP}PRIV-1`."),
    *said(REDACT, "a name", "See `Falcon Wing`.", "The `Vault` is a name of one word.", "It is `withheld`, we say.",
          "The `Iron Strongroom` is what we called it.", "The `Entry` is a name."),
    *said(REDACT, "a name with markup in it", "See Falcon *Wing* there.", "See Fal**con** Wing there.",
          "See Falcon <b>Wing</b> there.", "See Falcon<br>Wing there.", "See Falcon [Wing](https://example.invalid) there.",
          "See [Falcon](https://example.invalid) Wing there.",
          "See [Falcon][r] Wing there.\n\n[r]: https://example.invalid", "See Falcon&#32;Wing there.",
          "| Falcon | Wing |\n|---|---|\n| a | b |"),
    *said(REDACT, "a name over two lines", '```mermaid\nA["Falcon\\nWing"]\n```', "See `Falcon\nWing`.",
          "> See `Falcon\n> Wing`.", "```\nFalcon\nWing\n```"),
    *said(REDACT, "the slug of a name after a number sign", "See `#falcon-wing` there.", "See `#vault` there.",
          "See `#iron-strongroom` there.", "See `#falcon-wing-1` there."),
    *said(NONE, "the slug of a name elsewhere", "See `falcon-wing`.", "See `falcon-wing-team`."),
    *said(NONE, "a name in another case", "A falcon wing is a wing.", "The vault is shut."),
    *said(NONE, "a longer name that is shown", "Ask the Falcon Wing Team of it.", "Ask `Falcon Wing Team` of it.",
          "Ask the Falcon *Wing* Team of it.",
          "Ask the Falcon Wing\nTeam of it.", "> Ask the Falcon Wing\n> Team of it.", "The `Entry shape` holds.", "The `Buy Vigo Fund` holds."),
    *said(REDACT, "a longer name that is shown, parted otherwise", "`Falcon Wing`: Team lunch.", "Ask `Falcon-Wing-Team` of it.",
          "See `Falcon Wing | Team`.", "Ask `Falcon Wing/Team` of it.",
          "We will Acquire Initech. Board members agree.",
          "We Acquire Initech\n\nBoard members agree.", "> We Acquire Initech\n>\n> Board members agree.",
          "See Falcon *Wing*\n\nTeam of it.", "| Acquire Initech | Board |\n|---|---|\n| a | b |"),
    *said(REDACT, "a longer shown name shields no slug", "See `buy-vigo-fund`."),
    *said(NONE, "a name that starts an Address", "See `HOME-9`."),
    *said(REDACT, "a name that is a withheld prefix", "See `HOME` there."),
    *said(NONE, "a name the file says of itself", "The `Architecture decision records` hold.", "The `catalogue` holds."),
    *said(REDACT, "a title", "We Acquire Initech soon.", "See `Acquire Initech`.", "It says See the plan of it.",
          "It says `See [the plan](https://example.invalid/x)`.", "A Clôture d'usine was told.", "We run Node.js there."),
    *said(REDACT, "the last title of an Entry that is gone", "The Close Lisbon matter is over.",
          "The Sell Porto matter is over."),
    *said(REDACT, "both slugs of a title", "It is at `#see-the-plan`.", "See `see-the-plan`.", "See `cloture-d-usine`.",
          "See `clôture-dusine`.", "It is at `#clôture-dusine`.", "It is at `#cloture-d-usine-2`."),
    *said(NONE, "a title of one word", "The Wedgewood matter is over.", "We run nodejs there."),
    *said(REDACT, "the anchor of a title of one word", "It is at `#wedgewood`.", "It is at `#nodejs`."),
    *said(NONE, "a title that a shown node has too", "This is a Public decision of ours."),
    *said(NONE, "a section's title that a shown Registry declares", "The Alternatives rejected are listed.",
          "See `#alternatives-rejected` there."),
    *said(REDACT, "a Registry the view shows nothing of", "The Secret deals are many.", "See docs/deals/ there.",
          "See `deals/2026`.", "See `secret-deals`."),
    *said(NONE, "a withheld Registry's word, or a longer shown title", "Our deals are many.",
          "The Secret deals archive is open."),
    *said(EVERY, "a path in a script with no case", "詳細は001-acquire-initech.mdを参照"),
    *said(REDACT, "a word in a script with no case", "`PRIV-1を参照`", "`PRIV-1를`", "`新しいFalcon Wingの`", "弊社の買収計画書",
          "事業計画と言う"),
    *said(REDACT, "this repository's scope after a letter that is no ASCII one",
          f"`計画catalogue{SEP}PRIV-1`", f"`計画catalogue{SEP}ADR-1.2`", f"`のcatalogue{SEP}Falcon Wing`",
          f"`écatalogue{SEP}PRIV-1`"),
    *said(REDACT, "no scope, or this repository's in another case", f"See `{SEP}PRIV-1`.", f"See `CATALOGUE{SEP}PRIV-1`.",
          f"See `Catalogue{SEP}Falcon Wing`."),
    *said(NONE, "a longer scope that ends as this repository's", f"See `my-catalogue{SEP}PRIV-1`.",
          f"See `acme.catalogue{SEP}PRIV-1`.",
          f"See `my_catalogue{SEP}PRIV-1`.", f"See `mycatalogue{SEP}Falcon Wing`."),
    *said(NONE, "no slug of a title that gives none", "See `#section` there."),
)
FIRST = 10
"""The `adr` number of the first string's Entry."""
CLAUSES = tuple(dict.fromkeys(written.clause for written in CATALOGUE))


def number(written: Written) -> int:
    return FIRST + CATALOGUE.index(written)


def address(written: Written) -> str:
    return f"ADR-{number(written)}"


def file(written: Written) -> str:
    return f"docs/adr/ADR-{number(written):03}.md"


def document(written: Written, dangling: str = "remove") -> str:
    if written.card:
        return f"# {address(written)} — {written.text}\n"
    return f"# {address(written)} — Case {number(written)}\n\n{written.served(dangling)}\n"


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

    def declared(prefixes: dict[str, str]) -> str:
        return "".join(DIRECTORY.format(key=key, prefix=prefixes.get(key, prefix), file_name=file_name,
                                        title=TITLES.get(key, f"Registry {key}"),
                                        lifetime="temporary" if key == "priv" else "durable")
                       for key, prefix, file_name in FOLDERS) + "".join(
            FILE.format(key=key, prefix=prefix, path=path, title=f"Registry {key}") for key, prefix, path in FILES) + GLOBAL

    configured(clone, box, declared({"forge": FORMER}), {**{path: "# Rows\n" for _, _, path in FILES}, "docs/lexicon.md": LEXICON})
    box.commit_all(clone, "Declare Tessera registries")
    box.push(clone)
    box.tessr(clone, "init")
    box.identity(clone)
    box.write(clone / FORGED, ENTRIES[FORGED].replace("FORGE-2", f"{FORMER}-2"))
    box.tessr(clone, "adopt", FORGED)  # a Ledger that gave no number remembers no former prefix (ADR-1.2)
    config = clone / CONFIG
    box.write(config, config.read_text("utf-8").replace(f'prefix = "{FORMER}"', 'prefix = "FORGE"'))
    rows = "".join(f"| {name} | {ENDED if name == 'Vault' else ''} |\n" for name in NAMES)
    lexicon = (clone / "docs/lexicon.md").read_text("utf-8")
    for path, text in {**ENTRIES, **{file(written): document(written) for written in CATALOGUE},
                       "docs/lexicon.md": lexicon.rstrip("\n") + "\n" + rows}.items():
        box.write(clone / path, text)
    box.commit_all(clone, "entries", "--no-verify")
    box.push(clone)
    box.tessr(clone, "setup", "converge")
    box.tessr(clone, "adopt", *(f"docs/{key}" for key in ("adr", *(key for key, _, _ in FOLDERS))),
              *(path for _, _, path in FILES))
    box.tessr(clone, "adopt", "docs/lexicon.md")
    ended = [address(written) for written in CATALOGUE if written.card]
    for one in ("PRIV-6", *ended):
        box.tessr(clone, "retire", "--now", one, "--force", "--reason", "it ended")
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


def graph_of(root: Path) -> dict:
    """The catalogue's graph, its repository built in `root`: what every module of a run that reads it shares."""
    box = Sandbox(root / "sandbox")
    try:
        clone = built(box)
        return json.loads(box.graph(clone, box.git(clone, "rev-parse", "HEAD")))
    finally:
        box.stop()
