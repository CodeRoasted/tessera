# Inventory: what is already settled about adopting existing projects

Read on main `1c8aa0b8`; run with `tessr` build `3a7544fe983f`, schema 15, on 2026-12-23. Throwaway repositories with
local bare remotes, not kept as evidence: `/tmp/claude-0/s/749649225957/scratchpad/trials/inventory/`.

**States.** *Built*: a test names the criterion, or I ran it (marked **ran**; outputs in section 12). *Decided, not
built*: the text says so, no test names the criterion, and where a key exists the build refuses it. *Limit*: ruled out,
for now or for good. *Open*: I found no ruling. "Open" rests on a search of the rulings, records, criteria and guide,
so it is inferred.

## 1. The promise

| Where | Exact words |
|---|---|
| `RUL-3` | "A number is allocated by pushing a ref on the team's own git remote, outside every branch, so two branches, clones or agents can never receive the same number; offline, an id is provisional and resolved against the remote later." |
| `ADR-2`, title | "One Ledger per Registry, a number never granted twice" |
| `ADR-2.2` | "**Never twice.** A number is granted by a Ledger commit `C` whose parent `P` holds the counter it counts from." |
| `ADR-2.4` | "**Non-goal:** reusing or renumbering a number, ever." |
| `README.md:3` | "A number is granted once, across every clone." |
| `UG-17.2` | "A mint always gives the next number. A number once given is never given again, even when its document is gone, and no command closes a gap. Only a move of the Horizon [...] numbers a Registry from 1 again" |
| `tessr mint --help` | "A number it grants is never granted again." |
| `RUL-159.4` | "A history read never gives one number two identities." |

The promise covers numbers granted by **one Ledger**. It says nothing of a number an outside tracker issues. Two known
cases escape it, both reproduced: a fork taken before any mint landed (section 8), and one row key minted in two clones
(section 6).

## 2. (a) Numbers issued elsewhere

| Question | Stated by | State | Key or command | What it does not cover |
|---|---|---|---|---|
| Adopt a file at the number its name states | `RUL-12`, `ADR-5.2`, `AC-22` | Built, **ran** | `tessr adopt <path>` | The counter jumps to the highest number adopted, so the next mint is that plus 1 |
| Adopt a lower, unheld number later (a hole) | `ADR-5.2` (skip lines), `UG-17.2` | Built, **ran** | same | |
| The hook does it at commit | `RUL-13`, `ADR-5.2` | Built, **ran** | `policy.adopt_on_commit = true`, read from the Default branch only | Needs push rights on the Ledger ref; adopts nothing in a drafting tree; writes a grant at commit, before review |
| Say which numbers a mint now skips | `ADR-5.2` | Built, **ran** | `skipped RFC-4 to RFC-122` | |
| Give a number at mint | none; `UG-17.2` "always gives the next" | **Open** | none (`--number` is no option) | |
| Declare that a Registry's numbers come from outside, so that `mint` is refused or asks | none | **Open** | none | Nothing stops `mint` from taking a number a tracker will issue |
| Cite a number whose document has not landed or never will | `ADR-5.2` pending; `E-CITE-PENDING`, `E-CITE-UNKNOWN` | Built as a refusal | debt, history, exclude, directive | No "issued elsewhere, not here yet" state |
| A number history gave to two documents | `RUL-199.1` to `.3`, `ADR-5.2`, `AC-512`, `AC-513` | Built (tests) | `registries.<key>.reused`, `setup declare --reused <id>` | One document at a time stays: reuse is of the past, not two living files; File registries refused |
| A file named after another numbering (`eip-1.md` in `ERCS`) | `ADR-5.2`, marked "to sign" | Built, **ran**; `AC-174` | withheld from a folder's adoption, taken by its own path | `ADR-5.2` names the risk for pull-request numbers as a reason, and offers no remedy for `mint` |

`ADR-5.2` is the one place that names the case: "in a repository whose numbers are also given outside Tessera, as the
proposals repository gives a proposal its pull request's number, the next number is one that numbering may give to
another document, and the id then names two documents." It decides nothing further.

## 3. (b) Citation forms

| Form | Stated by | State | Key or command | What it does not cover |
|---|---|---|---|---|
| `RFC-1`, `RFC-0001` | `RUL-182.2`, `ADR-7.2`, `AC-466` | Built, **ran** | `cite_policy = "relaxed"` (default) or `"strict"` | |
| Ids printed at a width, `SE-0296` | `RUL-199.7`, `ADR-4.2`, `AC-516` | Decided, not built | `id_width` (refused today, **ran**) | |
| No separator, `E0277` | `RUL-203`, `ADR-4.2`, `ADR-7.2`, `AC-526` to `AC-528` | Decided, not built | `id_separator = ""` (refused, **ran**) | Exact digits only; not beside `strict` |
| Either separator | `RUL-203.3`, `AC-527` | Decided, not built | `cite_separator = "either"` (refused, **ran**) | Never a default, never drafted |
| Space, `RFC 1234` | `RUL-210`, `AC-544` to `AC-546` | Decided, not built | `cite_separator = "space"` (refused, **ran**) | Read only, never written; one space, one line |
| Other separators (`_`, `#`) | `ADR-4.2`, alternatives | Limit | | |
| Dotted segments, `V-6.2.1` | `ADR-4.2`, `ADR-7.2`, `AC-47`, `AC-48` | Built, **ran**, with a declared label `syntax = "V{n}.{label} "` and headings `### V6.2.1` | `registries.<key>.document` | `V6.2.1` as a token is not read; a heading `### 6.2.2` under that rule has no Address and no finding; `setup declare` proposed `{label} ` instead |
| A range, `DEC-5 to DEC-13` | `UGD-8.2.1` | Limit | | Two citations, its ends; nothing between is cited |
| Relative link to an Entry's file | `RUL-200`, `AC-517` | Built, **ran** | listed with `· link` | An edge, never a Citation; `tessr find` does not walk it yet |
| Repair of a link to a moved file | `RUL-200.5`, `AC-518` | Decided, not built | `tessr fix` | |
| Absolute URL (`https://…/pull/901`) | `RUL-200` speaks of links to an Entry's document | **Open** as a citation form | none | **ran**: the bare URL gives nothing; the text of `[RFC-901](https://…)` is judged and refused |
| A file name and a section, `web.md §4` | `RUL-210.10`, `ADR-7.2` | Limit, "for good" | | |
| Role syntax (`` :pep:`8` ``), `rfcs/pull/N` | none | **Open** | none | |
| Inline directive | `RUL-202.1` to `.8`, `AC-523`, `AC-524` | Built, **ran** | `tessr:ignore <reason>`, `tessr:ignore-next-line <reason>` | The whole line leaves the scope, true citations with it; no block form |
| Scope not judged, `ietf::RFC-2119` | `RUL-202.9`, `ADR-33.2.3`, `AC-525` | Decided, not built | `[scopes.ietf] judged = false` (refused, **ran**) | Asks the writer to change the token |
| Foreign scope with a source | `RUL-171`, `ADR-33` | Built (tests) | `[scopes.<scope>] url` | The other repository must itself run Tessera |

Build order is ruled: the directive (done), then width and separators in **one change** (`RUL-203.9`, `RUL-210.11`).

## 4. (c) One numbering over several folders

| Question | Stated by | State | Key or command | What it does not cover |
|---|---|---|---|---|
| One Registry, one folder, one template | `RUL-199.6`, `ADR-4.2` | Limit, **stated as liftable**: "lifted when a design answers the depth and the mint" | none | |
| A template field that matches any folder | `ADR-4.2` "No template field that matches a folder is decided" | Limit, **ran**: `*/…` refused by T5, `{group}/…` by T7 | none | 649 of 686 folders of one measured project would fit; 37 are two deep, 7 are files, 1 number is in two folders |
| A **fixed** folder in the template | `ADR-4.2` grammar | Built, **ran**: `sig-a/{n}-{title}/README.md` | `storage.file_name` | One folder at a time; siblings are not candidates and `check` is silent on them |
| One prefix shared by two registries | `ADR-4.2`, rule S1 | Limit | | |
| Folder per entry, `{n}-{title}/README.md` | `RUL-110`, `ADR-4.2`, detect candidates 11 and 12 (`UGD-2.2.1`) | Built, **ran** | same | |
| A Registry inside another's folder | `RUL-199.4`, `RUL-182.1`, `AC-514` | Built (tests) | `candidates = "named"`, `setup declare --candidates named` | Two numberings, not one |
| Records at the repository root | `RUL-182.1`, `AC-465` | Built (tests) | `path = "."`, `candidates = "named"` | |
| Listing exact files | `ADR-26.2.26.3`, `AC-541` | Built (tests) | `storage.include` | Exact paths, no pattern |

**Ran, a hazard:** with one folder adopted and `keps/sig-b/3-three/README.md` beside it, `check` passes and `mint --plan`
offers `KEP-3`. The first-grant guard (`E-MINT-NUMBERING`, `AC-464`) reads only files whose names state the prefix, and
only before the first grant.

## 5. Unbuilt points of one ruling, and stale wording

| Text | What main shows |
|---|---|
| `RUL-199`, last line: the drafts and the refusal of point 5 (number 0) are "decided and not built" | Built: `ADR-4.2` says so (2026-12-07), and tests name `AC-515`. Point 7 (`id_width`) is truly unbuilt |
| `RUL-202`: "Every point is decided and not built" | Points 1 to 8 built; 9 and 10 not |
| `RUL-204`: "Every point is decided and not built" | Tests name `AC-529` to `AC-531` |
| `ADR-26.2.26.1` forbids leaving out a prefix "in silence" | **ran**: a corpus that cites only as `ADR 1` … `ADR 4` is offered `DEC`, with no `held:` line. `ADR-26.2.26.2` counts spaced tokens for an evidenced prefix only |
| `ADR-26.2.19`: `init` refuses a history given to two documents as `setup declare` does | Marked decided, not built |

## 6. (d) Rows, headings and requirements with their own number

| Question | Stated by | State | Key or command | What it does not cover |
|---|---|---|---|---|
| A file of rows is a Registry | `RUL-9`, `RUL-37`, `ADR-9.2`, `AC-62` | Built | `storage.kind = "file"`, `rows` mandatory | Heading rows and top-level table rows only |
| Heading rows | `AC-63` | Built | `rows.on = "heading"`, `level`, `syntax` with `{id}`, `{title}` | `{id}` is exactly `<PREFIX>-<n>`: `## V6.2 Passwords` becomes `V-1`, **ran** |
| Table rows keyed by id | `AC-64` | Built, **ran** | `rows.on = "table"`, `column`, `key = "id"`, `title_column` | The cell must read `COIN-60`. A bare `60` is unnumbered |
| Table rows keyed by text | `AC-65` | Built | `key = "text"` | The number is assigned in file order |
| A row whose bare number is its own | `RUL-32` keys unnumbered rows by slug, `ADR-9.2` | **Open** (no ruling refuses it) | none | **ran**: rows `0` and `60` become `COIN-8` and `COIN-9` |
| Multi-part own numbers in one file of rows | none | **Open** | | In a folder of chapters, a Document form does it (section 3) |
| List-item rows, detection of row forms | `RUL-47`, `ADR-9.2` | Postponed "until public repositories show whether they are needed" | none | This epic's trials are that evidence |
| Two rows with one key | `RUL-32`, `ADR-9.5`, `AC-66` | Built as a refusal, **ran**: blocks the adoption of **every** row, a good one named alone included | none | Listing the file as debt does not lift it (**ran**: `E-DEBT-STALE`) |
| One key minted in two clones | `ADR-9.2` says `check` refuses "a key kept twice" | **Contradicted in effect**, **ran**: identical lines merge into one row, so no key is kept twice, `CODE-2` and `CODE-3` both resolve to it, `✓ 0 findings` | none | "One id names one thing" has no check here |
| Placing a minted row | `ADR-9.2`, `AC-64` | Built: after the last body row | none | A sorted table |
| One file as document and as rows | none found that states both sides; rule S3 (storage overlap) applies | Reported refused by an earlier trial; I did not run it | | |

## 7. (e) Formats other than Markdown

| Question | Stated by | State |
|---|---|---|
| Markdown is the only document kind | `RUL-15` "for now, the only document kind [...] RST is a later form"; `ADR-4.2` "RST is a named later form" | Postponed. `document.kind` accepts `markdown` alone |
| A template ends in `.md` | rule T6 (`UGD-16.1`), `ADR-4.2` | Built, **ran**: `.rst` refused |
| `.adoc`, `.txt`, `.org`, `.yaml` as documents | none | **Open** |
| Citations **in** any tracked text file | `ADR-7.2` "Other text files are read whole" | Built, **ran** for `.yaml` and `.rst` |
| Saying that a folder holds documents of another format | none | **Open**, **ran**: 3 `.rst` files give `No folder of documents`; `setup declare` succeeds with no word; `mint --plan` then offers `PEP-1`, which `pep-0001.rst` states |

## 8. (f) Forks, no push right, no ledgers

| Question | Stated by | State | Key or command | What it does not cover |
|---|---|---|---|---|
| Who may take a number | `UGD-17.6`, `UG-10.2` | Built: whoever may push; no setting | git host's rules | |
| Work without push rights | `UGD-17.6.1`, `RUL-186`, `ADR-34.2.9` | Built, **ran** | `tessr mint --provisional`, `tessr draft start` | The pull request stays red until someone with push rights validates and pushes to the branch |
| A stated number, drafted | `ADR-34.2.9` | Built, **ran**: `draft stop --plan` prints `would grant … -> RFC-42` | `tessr adopt` while drafting | |
| `adopt_on_commit` without push rights | `ADR-5.4` (an unreachable remote blocks) | Built as a refusal, **ran**: `E-ALLOC-REMOTE`, the commit stops | draft first | |
| A pull request that adds a numbered file, not adopted | `RUL-13` | Built as a refusal, **ran**: `E-ENTRY-UNREGISTERED`, its `next:` `tessr adopt`, which an outsider cannot run | | No step at the merge adopts it |
| A fork has no ledgers | `ADR-2.2`, `AC-460` | Built, **ran**: `E-ALLOC-ABSENT` on mint, check and commit; the `next:` re-points `origin` upstream | `converge --new-ledger <key>` for a hard fork | |
| A fork taken before any number landed after the declaration | `ADR-2.2` "A stated limit" | Limit, **ran**: upstream `ADR-3`, fork `ADR-3`, both silent. The upstream's check catches it only if the paths differ | | This window is every project's first days |
| A fresh clone of the project itself | `RUL-99`, `RUL-109`, `UG-17.1` | Built | first `check` fetches; `tessr setup hooks` | |
| CI on a fork's pull request | `UG-11`, `UGD-11` | Stated: read-only token is enough; not run | | |

## 9. (g) The first ten minutes

| Question | Stated by | State | Notes |
|---|---|---|---|
| `init` writes files only, asks, decides nothing without a terminal | `RUL-111`, `RUL-164`, `RUL-165` | Built, **ran** | `--plan`, `--defaults`; written answers in the draft |
| Folders recognised by name | `ADR-26.2.21`, `AC-299` | Built | `acceptance`, `adr`, `decisions`, `design`, `design-notes`, `roadmap`, `rulings`, `wip` |
| A numbered folder of another name | `RUL-164.3`, `RUL-165.2` | Built, **ran** | Reported with its `setup declare` command, never declared; at a terminal the default answer is "judge it as it stands". `rfcs`, `peps`, `proposals` are such names |
| Nothing recognised | `RUL-156`, `ADR-26.2.21` | Built, **ran** | `E-INIT-EMPTY` |
| Proposals rest on counted evidence, the rest is `held:` | `ADR-26.2.26`, `AC-539` to `AC-543` | Built but for the space | Prefix from links and dashed tokens |
| Numbered folders below a parent, other formats, numbered table rows, two numbers in a name | none | **Open**, **ran** for the first two | Says "none numbered or recognised" or "No folder of documents" |
| Four outcomes: exclude, history, debt, normal | `RUL-168`, `RUL-169`, `RUL-184` | Built | Debt covers citations and links; **not** an unregistered file (`UG-2.4`) nor a form or row defect |
| Broken links in a declared folder | `ADR-26.2.21`, `AC-172` | Built | Drafts `check_links = false` for the whole Registry, while other files' links become debt file by file |
| Adoption ends "safe and true, not green" | `RUL-164.1` | Built (`AC-351`) | |
| A mapping skill for agents | `RUL-17`, `ADR-5.2`, `AC-38` | Built (skill `tessera-map`) | Proposes, never adopts |

## 10. (h) Duplicates, holes, renumbering, ranges

| Question | Stated by | State | Notes |
|---|---|---|---|
| Two living files, one number | `ADR-26.2.21`, `AC-347`, `AC-366` | Built, **ran** | The template stands, both files excluded, the owner names one: `--record <path>` or the terminal's question. The other gets **no** id |
| The same where duplicates are as many as the numbered files | same rule ("`<N>` is greater than `<D>`") | Built, **ran** | Falls back to `{PREFIX}-{n}.md`, numbers nothing, proposes renames |
| Duplicate rows in one file | section 6 | Refusal | No `--record` for rows |
| Two documents over time | `RUL-159.4`, `RUL-199.1` | Built | `reused` |
| Holes | `UG-17.2`, `ADR-5.2` | Built, **ran** | Never minted; claimable by a file that states them. Deleted numbers are recorded removed (`AC-338`) |
| Number 0 | `RUL-199.5`, `AC-515` | Limit; refusal and draft built | |
| Renumbering an entry | `ADR-2.4` | Limit, "ever" | `fix renumber` moves sections only. A past renumbering goes to `citations.exclude` (`RUL-156.3`) |
| A dated name | `ADR-4.2` | Built | A date is no number |

## 11. (i) The house form of a minted document

| Question | Stated by | State | Notes |
|---|---|---|---|
| File name follows the house template | `ADR-4.2`, `AC-44` | Built, **ran** | |
| First line | `AC-13`: byte-identical to `# <id> — <title>` | Built, **ran**: a set titled `# 1. Title` gets `# ADR-3 — My thing` | **No key** changes it, in any schema 15 table; whether it should is **open** |
| Body | `RUL-115`, `ADR-21.2` | Built (tests) | `registries.<key>.shape`: required fields `**Name:**` and required headings only. No free text, no front matter |
| A `template.md` already in the folder | `ADR-5.2` | Built | Never an entry, and never read as a template; using it is **open** |
| Front matter | `RUL-12` refuses it as an id; `ADR-4.2` reads one key, `title` | Built | `mint` writes none |
| Heading rows | `ADR-9.2`, `rows.syntax` | Built | The one place where a house title form is declarable, around `{id}` |
| What detection proposes | `ADR-21.2` | Built | Fields and sections every entry holds; it reads `**Name:**`, so `Date: 2020-01-01` is not seen (inferred from the rule) |

## 12. Commands behind "ran"

| Repository | Command | Decisive output |
|---|---|---|
| a | `git commit` with `0123-pr.md`, `adopt_on_commit` on | `adopted RFC-123`, `skipped RFC-4 to RFC-122: tessr mint never grants them; a file that states one is still adopted at it` |
| a | the same with `0002-second.md`; then `0123-other.md` | `adopted RFC-2`; `E-ADOPT-NUMBER-TAKEN` |
| a | `tessr mint rfcs "Next one"`; `… --number 7` | `RFC-124`; `E-CLI-USAGE` |
| a | `tessr check` over `RFC-0001`, `RFC 900`, `RFC900`, `RFC-900`, `[RFC-901](https://…)`, `ietf::RFC-2119` | findings for `RFC-900`, `RFC-901`, `ietf::RFC-2119` only |
| a | `tessr setup validate --worktree`, one key at a time | `unknown key` for `cite_separator`, `id_separator`, `id_width`, `judged` |
| c | `mint sig-a "New one" --plan` beside an unread `keps/sig-b/3-three` | `would mint KEP-3` |
| d, d2 | `adopt coins.md`; `adopt 'coins.md#h0'` beside a duplicate `60` | `COIN-8 coins.md#h0`, `COIN-9 coins.md#h60`; `E-ADOPT-DUPLICATE` |
| d5 | `mint codes 7` in two clones, merged | one row, two ids bound to `codes.md:4-4`, `✓ 0 findings` |
| e | `declare peps`, `init`, `mint peps "New" --plan` over `.rst` | `would mint PEP-1` |
| f | bare clone as a fork, before and after the first mint landed | `ADR-3` in both; then `E-ALLOC-ABSENT` |
| h3 | commit against a remote that refuses pushes; then drafted | `E-ALLOC-REMOTE`; `would grant … -> RFC-42` |
| v2 | `resolve V-6.2.1` under `V{n}.{label} ` | `ch/V6.md:5-5 … bound` |

Limits of this check: small fixtures; a refusing hook stood in for missing push rights; no hosted fork, no Action.

## 13. The three branches and the two reports

| Source | Landed? | How shown |
|---|---|---|
| `origin/contract/link-citation-first-day` | Yes, merged | Ancestor of `origin/main` (merge `2cc29e2c`) |
| `origin/fix/first-day` | Yes, by content | Its 76 added lines of 40 characters or more are all in main verbatim; two commits differ by id |
| `origin/contract/adoption-misfits` | Yes, then superseded | 264 of 291 such lines verbatim; the rest are "decided, not built" marks since built, and wordings rewritten. Nothing left to merge |

Reports: `878dgo` (five projects) and `nkkdzw` (guide read by a stranger). I reproduced the first one's D1, D2, table
rows, duplicate row, `.rst` and `# ADR-40 —` findings on this build. Not re-run: D3 to D9, the counts, the second report.
Two of its claims need a nuance: `V-6.2.1` **does** resolve when the headings carry `V6.2.1` and the form is declared;
and `--record` exists for duplicate files.

## 14. Rulings a design on (a) to (f) must respect

| Ruling | What it forbids |
|---|---|
| `RUL-3` | A number given without a push to the Ledger ref, or a final number given offline |
| `RUL-12` | Renaming or editing documents to adopt them; ids taken from front matter or symlinks |
| `RUL-13` | Inferring a state or matching by similarity; adopting at commit without the opt-in |
| `RUL-14` | Anything but an explicit command writing the Ledger |
| `RUL-15` | Treating another format as a document before that form is decided |
| `RUL-24` | Detecting a form at runtime |
| `RUL-32` | Two rows with one key; keying an unnumbered row by anything but its slug |
| `RUL-44` | Reading markdown code as a citation |
| `RUL-47` | List-item rows and row detection without evidence from public projects |
| `RUL-109`, `RUL-111` | A first Ledger built from anything but the Default branch's commit; `init` doing more than writing files |
| `RUL-139` | Amending a ruling by a later one: rewrite it in place |
| `RUL-159`, `RUL-199.3` | One number with two identities; a tolerant comparison of documents |
| `RUL-164`, `RUL-165` | Guessing a folder's intent; deciding for the owner without a terminal |
| `RUL-168`, `RUL-169` | Silent debt; debt that spreads to files created later |
| `RUL-171` | Judging another repository's documents; one Ledger above repositories |
| `RUL-182` | Padding as a second identity; strict reading by default |
| `RUL-186`, `RUL-189` | A drafting tree reaching the shared Ledger, or an agent validating |
| `RUL-199.5`, `.6` | Number 0; one numbering over several folders, until the limit is lifted with an answer for depth and mint |
| `RUL-200` | Judging or rewriting a link as a citation |
| `RUL-202` | A directive without a reason, or a block of them; an unjudged scope by omission |
| `RUL-203`, `RUL-210` | A form read undeclared; a rewriter that changes a separator; writing a space; a file name read as an address |
