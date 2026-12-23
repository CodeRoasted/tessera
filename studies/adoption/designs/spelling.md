# Spelling: ids as projects write them

Every figure is printed by `PYTHONPATH=src python3 studies/adoption/designs/spelling_count.py`, a read-only prototype
that takes its scope and its segment scan from the engine, or by the command named beside it. Run on 2026-12-23. A
token is "read" when it stands in the Citation scope: outside code, HTML blocks and link destinations. "Lands" means
that a document of the series has the number.

**The outcome.** The piece ends with the two ruled forms, the space first. The dash is designed, reviewed, and **not
advised**: section 5 says why, and leaves it to the owner. `#` and lower case are dropped.

**The promise.** The ruled forms do not touch it. **The dash weakens it, in one exact case.** A clear of an older build
runs while a Ledger or a floor of a dashed prefix still stands on the remote and no configuration is left. That build
writes `MASTG-BEST` into the witness's `counters`, then reads the witness as none. Installed again, it grants an
`ADR-3` that a colleague already holds: one number, two documents. The other two seams, the floor and a clear by a new
build, are closed by the contract. Designs B and "none" of section 3 have no such case.

## 1. The need, counted again

| Form | `needs.md` | Found here | State |
|---|---|---|---|
| Space, `RFC 1` | 10 projects, 1,449 unread | 1,696 read, 256 of them a document naming itself | ruled, not built |
| No separator, `SA1000` | 5 projects, 18,007 | stylecop 4,724 read, 3,385 of them citations; three others 21 | ruled, not built |
| `#` | 5 projects, 449, lower case included | 238 read, 4 projects | open: **dropped** |
| Lower case, `rfc-1` | with `#` | 232 read in 7 projects, and 1,507 in peps | open: **dropped** |
| Dash in the prefix | 3 projects, 3,477 | mastg 3,725 and wstg 465 read; asvs has none | open: **designed, not advised** |

Three corrections to the need:
- **stylecop's 13,832 are mostly no citations.** The trial's pattern lets letters follow the code. At least 6,551
  matches are resource keys and class names, `SA1000Title`, `SA1000CodeFix`. The ruled form rightly reads none of them.
- **The dash is two projects, not three.** asvs writes an edition, `v5.0.0-1.2.5`, which is no prefix. Both projects
  are OWASP's, and mastg has nearly all the unread citations.
- **ruff gains nothing.** 41 codes are read in its Markdown and 15,901 stand in code there. The 17,411 read elsewhere
  are snapshots, test files and source.

## 2. The ruled forms against the evidence
### The space (`RUL-210`): the form holds, its draft rule hardly ever proposes it

| Project | Read | Lands | No document | False |
|---|---|---|---|---|
| cosmos-sdk | 207 | 206 | 1 | 1: IBC's record 001 |
| ember-rfcs | 31 | 26 | 5 | 0 |
| govuk-aws, moj-modplatform | 3, 2 | 3, 2 | 0 | 0 |
| jabref | 26 | 26 | 0 | 0 |
| jenkins-jep | 5 | 4 | 1 | 1: Java's JEP 290 |
| k8s-keps | 60 | 53 | 7 | 2: examples of a number |
| peps | 696 | 688 | 8 | 7: placeholders 9876 and 9000 |
| rust-rfcs | 622 | 499 | 123 | 6: the IETF's 2119, 3339 and 3986, Ember's 364 |
| slips | 44 | 43 | 1 | 1: placeholder 9999 |
| **All** | **1,696** | **1,550** | **146** | **18** |

- **18 false of 1,696, and none is silent**: each names no document, so `check` refuses it. The other 128 without a
  document are right and refused too: proposals that never landed. That is `given-number`'s and `address-citation`'s.
- **How it was read.** By hand: every token that lands nowhere; every token outside a link in the other projects, and
  some 80 of rust-rfcs that land outside brackets; 60 of peps' 504 that are not its own. rust-rfcs' tokens in brackets
  that land were searched for words of another body, and not read one by one.
- **A silent one is near.** rust-rfcs numbers by pull request and has passed 4,000. If its request 3986 lands, "the RFC
  3986 compliant URL" cites it with no finding. `RUL-210` accepts this; a Scope that is not judged is the remedy.
- **The bar of `RUL-210.9` proposes the key in one project of the ten, jabref.** govuk-aws and moj-modplatform name two
  numbers. In each of the other seven at least one token names no Entry: in cosmos-sdk one token of a test holds back
  206 right ones, and in slips one placeholder holds back 43. peps would be held even if its format were read.

### No separator (`RUL-203`): the form holds, for one project

- stylecop: 4,724 read. 3,385 cite another document, 251 name their own, 3 are test data (`SA9999`, refused).
- **1,085 more are file names, `SA1000.md`, each a false `E-CITE-SECTION`.** They stand in 12 files: 840 in four
  `toc.yml`, 198 in one `.slnx`, 27 in one test script, 20 in C#. The first five files hold no other token, so
  `citations.exclude` loses nothing there. The 47 others need a directive or an exclusion. The exact digits hold: no
  other false reading was found in 60 tokens read by hand, and every token that lands nowhere was read.
- rust-rfcs 8, peps 10, k8s-keps 3 would need `"either"`, which no draft proposes. Rightly: they are not worth a key.

### The width (`RUL-199.7`)
It holds: ruff's 61 prefixes, stylecop, mastg (4) and wstg (2) each write one width for a prefix. A prefix with a dash
needs it to be printed as its project writes it.

### The order to build
1. **One definition of the prefix grammar**, with no change of behaviour. Section 6 lists them. Worth doing for the
   ruled forms alone.
2. **The ruled change**, one change by `RUL-203.9` and `RUL-210.11`: the width and the function that writes an id, then
   the space, then no separator. The space is the widest, ten projects, and needs no writer, since Tessera never writes
   it. If the owner accepts the second sentence of section 7, it goes first and alone.
3. **The dash, if the owner takes it**: after a release that refuses an unreadable witness, with a schema bump, and
   with `several-folders`, without which mastg can declare one series of seven.

## 3. The dash: three designs

The project is mastg, whose documents are `best-practices/MASTG-BEST-0005.md` and are cited `@MASTG-BEST-0005`.

**A. The prefix may hold a dash.**
```toml
[registries.best-practices]
prefix = "MASTG-BEST"          # storage.file_name = "{PREFIX}-{n:04}.md"
```
`tessr mint best-practices "Rotate Signing Keys"` prints `MASTG-BEST-76`, and `MASTG-BEST-0076` once `id_width = 4` is
built. "See `@MASTG-BEST-0999`", which passes today, is refused `E-CITE-UNKNOWN`.

**B. The prefix stays `BEST`, and a second key says how it is cited**, `cite_prefix = "MASTG-BEST"`. The citations are
read, and `mint`, `brief` and every refusal say `BEST-76`. The site's macro does not know that id.

**C. The repository declares a head**, `id_head = "WSTG"`, and wstg's thirteen registries stay `INFO`, `CONF` and so
on. Ids are written `WSTG-INFO-02`.

| | Opens | Costs | Breaks | The promise |
|---|---|---|---|---|
| A | 3,288 citations of mastg and 330 of wstg; ids printed as written | one grammar in some 25 places, a second file in the witness, a refusal released before, a schema bump | nothing declared today | weakened in the case above |
| B | the same citations | one key, a second name for each prefix, a rule that keeps both unique | what is printed is not what is written | kept |
| C | the same | one key, and a second place to read an id from | a registry outside the head needs an exception | the same case as A, if floors and witness hold the whole id; else kept |
| none | nothing | nothing | mastg and wstg stay poor | kept |

**True and false readings of A**, with the 7 and 13 prefixes of the two projects:

| | Read | Its own id | Cites | Lands | File name | Doubtful |
|---|---|---|---|---|---|---|
| mastg | 3,725 | 437 | 3,288 | all | 0 | 73 are paths to a demonstration's folder: they do name it |
| wstg | 465 | 135 | 330, of which 270 in generated checklists | all | 0 | 10 are examples in the site's scripts: right ids, cited by nobody |

No false reading was found. By hand, on seeded samples: mastg, 45 of its 152 tokens outside Markdown, 25 of its 73
paths and 115 in Markdown; wstg, all 60 that are neither a file's own id nor in a checklist. Not read, rightly: the
placeholder `MASTG-BEST-0x01`, `WSTG-v42-INFO-02` (7), and the series of other repositories, `MASWE-0035` and
`MASVS-CODE-4`, which take a declared Scope.

**What else has the shape.** A search of the thirty for capitals, a dash, capitals, a dash and a number finds only
algorithms, licences and report numbers elsewhere: `ML-DSA-65` 53 times in cosmos-sdk, `ML-DSA-44` 18 times in slips,
`CC-BY-4`, `HMAC-SHA-256`. None is read unless its prefix is declared. The drafts are the danger: cosmos-sdk has a
record 65.

**Conflicts with what exists.** None among ids. Parts begin with a letter and numbers with a digit, so an id splits in
one way, whatever other prefixes are declared; `draft` is lower case, so a Provisional id is safe; a segment comes
after a dot. One stands beside ids: a heading `ADR-API-Timeout` under `{PREFIX}-{label} ` would read the prefix
`ADR-API`; the record settles it by reading declared prefixes first. The others are in the code, which was written for
"none holds `-`" (`name_title`'s own words):

```
Registry('MASTG-TEST', former=('MASTG',)).declared_form('MASTG-TEST-5')  ->  MASTG-TEST-TEST-5
LINK_TOKEN.search('Mass Assignment (WSTG-INJT-16)')                      ->  INJT-16
```

## 4. `#` and lower case: dropped

**`#`.** 238 tokens: ember-rfcs 146, rust-rfcs 70, k8s-keps 21, govuk-aws 1. I read all of them: every one is true, and
46 name a number with no document. 196 stand in a link's text or label, whose target `address-citation` reads. What is
left is 42 tokens in three projects. A key would also have to be read beside the space, which the same projects write,
and `cite_separator` holds one value. `needs.md` makes ember-rfcs usable by addresses alone, and rust-rfcs by addresses
or by both spellings. If addresses are not built, this is worth opening again.

**Lower case.** Outside peps, 185 of 232 tokens are labels of reference links, `[RFC #0724][rfc-0724]`: the reader
never sees them, and the visible text beside them often holds the id already. Five or so stand in visible prose. The
rest are URLs, file names and code. In swift-evolution, `[se1]` to `[se8]` number the links of one page: **20 of its 34
tokens would cite proposals 1 to 8, with no finding.** In peps the 1,507 are file names, anchors and variables.

## 5. The choice

**The ruled forms, and no dash.** Of the designs for the dash, A is still the best, and it is not worth its cost:

- **What it gives**: 3,618 citations, all in two projects of one organisation, 270 of them in generated files. Neither
  project becomes usable by it: mastg needs several folders too, and wstg renumbers, which the promise refuses.
- **What it costs**: the places of section 6, nine of which this design had missed; a second file in the witness, with
  a reading of its history; a refusal released one version earlier; a schema bump; and nine criteria's worth of tests.
- **What it risks**: the case at the top of this page. A schema bump does not close it, since after a clear there is no
  configuration left to refuse. No form of the witness that I found closes it, since the older build is the writer.
- **What saying no costs**: mastg and wstg stay poor. No other piece depends on it.

**The owner's option.** The contract is whole if he wants it: `ADR-draft-f705a4-1`, `AC-draft-f705a4-2` to
`AC-draft-f705a4-9`. It holds the witness's new form, and says to release the refusal first. If he says no, the drafts
are withdrawn but for `AC-draft-f705a4-8` and one sentence of `ADR-7.2`: "No Registry reads an id written with `#` or
in lower case."

**Worth building whatever he says**: today one malformed line in a clear's witness loses every prefix's counter in
silence (`ADR-13.2`, `AC-461`). A floor that cannot be read is refused; a witness should be.

**If this is wrong**, projects that write such ids are turned away: two of the thirty, chosen for their unusual ids.

## 6. What a prototype must prove

**For the ruled forms**, which is what the piece should build: `AC-526` to `AC-528` and `AC-544` to `AC-546`, then the
trials stylecop, cosmos-sdk, jabref, slips and rust-rfcs again, against the counts of section 2.

**For the dash, if taken**:
- **The promise first**: `AC-draft-f705a4-9`, with two builds, then `AC-draft-f705a4-4`.
- **Nothing changes for others** (`AC-draft-f705a4-7`): the same bytes from both builds, and no slower `check`.
- **Every place that reads or writes a prefix.** A star marks those the review found.

| Kind | Places |
|---|---|
| A copy of the grammar | the schema (2); `address.py` (3); `citations.py`: `_HEAD`, `FOREIGN`, `ANY_ID`, `_READ_ANY`, `_LEADING_ZEROS`; `forms.py`; `config.py`: `DRAFT_NAME`, `_FOREIGN_ID`\*; `drafts.py`; `declare.py`: `_STATED_PREFIX`, `_TITLE_LEAD`, `PREFIX`, `LINK_TOKEN`; `bounds.py`; `imported.py` (2); `hints.py`; `resolution.py`: `_PADDED`\*; `kb/policy.py`: `Selection.of`\* |
| Cuts at the first dash, or tests a beginning | `hints.py`: `_read`, `unnamed`, `_former`; `imported.py`: `_policy`, `rewrite`; `config.py`: `declared_form`, `as_declared`; `template.py`: `name_title`; `check.py`: `_of_prefixes`\* |
| The promise | `ledger.py`: `read_floors`, `read_cleared`\*, `build_cleared` |
| Words a user reads | `declare.py`: `prefix_problem`\*, whose sentence changes; `suggested_prefix`\*, which stays: it still suggests one part |
| Sound as they are | `declare.py`: `home`\*, `root_registry`\*; `manual.py`: `_HEADING`\*; those the review lists as read whole |

## 7. Rulings and sentences to change

**Needed for A: no ruling forbids it.** One sentence of a ruling must be widened if both are built. The design stands
without the other two; they come from the check of the ruled forms.

| Where | Old | New | If no |
|---|---|---|---|
| `RUL-203.5` | "no other declared prefix is that prefix followed by a digit" | "no other declared prefix begins with that prefix followed by a digit" | `E1-X` beside a separatorless `E` reads two ways |
| `RUL-210.11` | "Built with the width and the separator, in one change" | "Built before the width and the separator, or with them: it writes no id" | the space waits for the larger change |
| `RUL-210.9` | "They print the count when they write it and when they hold it." | "They print the count when they write it. When they hold it they also print each token that names no Entry, with its file and line, and the line to add." | seven owners of ten are told a count and not its cause |

Sentences of records and guides that change with A:
- `ADR-4.2`, S18 as the ruling's, and the order in which a heading's prefix field reads; `ADR-13.2`, "at most seven
  upper-case letters or digits, the one shape a Registry can declare", the witness's `counters` and "makes the commit
  no witness"; `AC-461`, "is read as no witness"; `ADR-2.2`, "upper-case letters and digits" twice, and "every
  configuration schema since the first admits"; `AC-470`, "a prefix upper-case letters and digits"; `ADR-8.2`, on the
  findings a declaration carries; `ADR-5.2` and `UGD-16`, "1 to 8 ASCII letters and digits"; `ADR-33.2.2`, "`PREFIX`
  any `[A-Z][A-Z0-9]{0,7}`"; `ADR-26.2.26.2`, the proofs of a prefix.
- `UGD-15.3`, the pattern of `registries.<key>.prefix` and of `global.prefix`; `UG-8.1`, one example of such an id.

## 8. Left out, and doubts

- Two dashes or more, parts longer than eight (`MASVS-RESILIENCE-1`), an edition inside an id: nobody's own series
  here.
- `MASTG-DEMO-0149/MASTG-DEMO-0149.md`, two number fields: 159 documents of mastg, whatever the prefix.
- A folder adopted under another prefix than its names state is `first-minute`'s (`defects.md`, 3).
- **Not verified: the exported Knowledge base.** Neither the export of a view that names such an id, nor an older build
  that serves such a file. The reviewer's trial was refused by the session's permission check, and nobody ran it in
  another way. What is known is that the pattern of `kb/policy.py`, run alone, does not match `MASTG-BEST-5`.
- **Doubt: `id_width` first.** Without it, mastg would be told `MASTG-BEST-76`, which its site's macro does not find
  (inferred from the report, not run).
