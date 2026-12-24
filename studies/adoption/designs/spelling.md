# Spelling: ids as projects write them

Every figure is printed by `PYTHONPATH=src python3 studies/adoption/designs/spelling_count.py`, a read-only prototype
that takes its scope and its segment scan from the engine, or by the command named beside it. Run on 2026-12-23. A token
is "read" when it stands in the Citation scope: outside code, HTML blocks and link destinations. "Lands" means that a
document of the series has the number.

**The outcome.** The piece ends with the two ruled forms, the space first. A prototype of them was built and judged on
2026-12-24: **refused** (`spelling-judge.md`). Sections 7 and 8 close on paper what it left open; no code followed. The
dash is **not advised** and is the owner's option (section 5). `#` and lower case are dropped.

**The promise.** The ruled forms grant no number. **The dash weakens it, in one exact case.** A clear of an older build
runs while a Ledger or a floor of a dashed prefix still stands on the remote and no configuration is left. That build
writes `MASTG-BEST` into the witness's `counters`, then reads the witness as none. Installed again, it grants an `ADR-3`
that a colleague already holds: one number, two documents. The other two seams, the floor and a clear by a new build,
are closed by the contract. Designs B and "none" of section 3 have no such case.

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
- **The dash is two projects, not three.** asvs writes an edition, `v5.0.0-1.2.5`, which is no prefix. Both projects are
  OWASP's, and mastg has nearly all the unread citations.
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
1. **One definition of the prefix grammar**, with no change of behaviour. `spelling-answers.md` lists the copies. Worth
   doing for the ruled forms alone.
2. **The ruled change**, one change by `RUL-203.9` and `RUL-210.11`: the width and the function that writes an id, then
   the space, then no separator. The space is the widest, ten projects, and needs no writer, since Tessera never writes
   it. If the owner accepts the `RUL-210.11` line of section 7, it goes first and alone.
3. **The dash, if the owner takes it**: after a release that refuses an unreadable witness, with a schema bump, and with
   `several-folders`, without which mastg can declare one series of seven.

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

**C. The repository declares a head**, `id_head = "WSTG"`, and wstg's thirteen registries stay `INFO`, `CONF` and so on.
Ids are written `WSTG-INFO-02`.

| | Opens | Costs | Breaks | The promise |
|---|---|---|---|---|
| A | 3,288 citations of mastg and 330 of wstg; ids printed as written | one grammar in some 25 places, a second file in the witness, a refusal released before, a schema bump | nothing declared today | weakened in the case above |
| B | the same citations | one key, a second name for each prefix, a rule that keeps both unique | what is printed is not what is written | kept |
| C | the same | one key, and a second place to read an id from | a registry outside the head needs an exception | the same case as A, if floors and witness hold the whole id; else kept |
| none | nothing | nothing | mastg and wstg stay poor | kept |

## 4. `#` and lower case: dropped
**`#`.** 238 tokens: ember-rfcs 146, rust-rfcs 70, k8s-keps 21, govuk-aws 1. I read all of them: every one is true, and
46 name a number with no document. 196 stand in a link's text or label, whose target `address-citation` reads. What is
left is 42 tokens in three projects. A key would also have to be read beside the space, which the same projects write,
and `cite_separator` holds one value. `needs.md` makes ember-rfcs usable by addresses alone, and rust-rfcs by addresses
or by both spellings. If addresses are not built, this is worth opening again.

**Lower case.** Outside peps, 185 of 232 tokens are labels of reference links, `[RFC #0724][rfc-0724]`: the reader never
sees them, and the visible text beside them often holds the id already. Five or so stand in visible prose. The rest are
URLs, file names and code. In swift-evolution, `[se1]` to `[se8]` number the links of one page: **20 of its 34 tokens
would cite proposals 1 to 8, with no finding.** In peps the 1,507 are file names, anchors and variables.

## 5. The choice
**The ruled forms, and no dash.** Of the designs for the dash, A is still the best, and it is not worth its cost:

- **What it gives**: 3,618 citations, all in two projects of one organisation, 270 of them in generated files. Neither
  project becomes usable by it: mastg needs several folders too, and wstg renumbers, which the promise refuses.
- **What it costs**: some 25 places in the code, nine of which this design had missed; a second file in the witness,
  with a reading of its history; a refusal released one version earlier; a schema bump; and the tests of seven criteria.
- **What it risks**: the case at the top of this page. A schema bump does not close it, since after a clear there is no
  configuration left to refuse. No form of the witness that I found closes it, since the older build is the writer.
- **What saying no costs**: mastg and wstg stay poor. No other piece depends on it.

**The owner's option.** The contract is whole if he wants it: `ADR-draft-f705a4-1`, `AC-draft-f705a4-2` to
`AC-draft-f705a4-9`. It holds the witness's new form, and says to release the refusal first. If he says no, the drafts
are withdrawn but for `AC-draft-f705a4-8` and one sentence of `ADR-7.2`: "No Registry reads an id written with `#` or in
lower case."

**Worth building whatever he says**: today one malformed line in a clear's witness loses every prefix's counter in
silence (`ADR-13.2`, `AC-461`). A floor that cannot be read is refused; a witness should be.
**If this is wrong**, projects that write such ids are turned away: two of the thirty, chosen for their unusual ids.

## 6. What a prototype must prove
**For the ruled forms**, which is what the piece should build: `AC-526` to `AC-528` and `AC-544` to `AC-546`, then the
trials stylecop, cosmos-sdk, jabref, slips and rust-rfcs again, against the counts of section 2. For the dash, if taken:
`AC-draft-f705a4-9` first, since it holds the promise. Its other proofs, readings, places and doubts are at the end of
`spelling-answers.md`.

## 7. Rulings and sentences to change
Every line is a proposal: no ruling and no criterion is changed.

| Where | Old | New | If no |
|---|---|---|---|
| `RUL-203.4`, **needed** | "A rewriter that changes a token's prefix or its segments keeps the separator and the digits its writer chose." | The same, then: "A rewriter that names another Entry, by its number or its Registry, writes its id as Tessera writes it, in the form of the Registry that owns it." | `fix` turns `E0277.ex` into `E12.ex`, which nothing reads, and `check` is green |
| `RUL-203`, a new point, **needed** | none | The rule of 7.2 | a changed key unreads citations in silence |
| `RUL-203.2`, option | "A Citation's boundaries, its segments and its scope are unchanged" | The same, then: "but a token that is, whole, the file name the Registry's own template gives its number is that file's name, and cites nothing" | stylecop excludes five files, and 46 false findings are left |
| `RUL-210.11`, option | "Built with the width and the separator, in one change" | "Built before the width and the separator, or with them: it writes no id" | the space waits |
| `RUL-210.9`, option | "They print the count when they write it and when they hold it." | "They print the count when they write it. When they hold it they also print each token that names no Entry, with its file and line, and the line to add." | seven owners of ten get a count and no cause |
| `RUL-203.5`, with the dash alone | "no other declared prefix is that prefix followed by a digit" | "no other declared prefix begins with that prefix followed by a digit" | `E1-X` beside `E` reads two ways |

With `RUL-203.4` go the sentences that say the contrary: its title, `RUL-210.5`, `ADR-4.2` and `ADR-7.2` ("No rewriter
changes a separator"), and in `ADR-7.2` "`ADR 29` renumbered is `ADR 30`", which becomes `ADR-30`.

### 7.1. Lines for the criteria
- **`AC-526`**: "where the section `examples` moves from the Entry 277 to the Entry 1, `tessr fix renumber
  E0277.examples=E0001.examples`, and `tessr fix` on a branch that meets the move in the moves file, each write
  `E0001.examples`; `tessr brief E0001.examples` then lists that citer, and `tessr check` has no finding for it".
- **`AC-526`**: "a Knowledge base whose view shows another Registry alone, with `dangling = "allow"`, writes the id of
  this one as `E0277` in every line and in its `README.md`; so do `tessr kb export --plan` and `E-KB-DANGLING`".
- **`AC-544`**: "where the section `2` moves from the Entry 29 to the Entry 7, `tessr fix` writes `ADR-0007.2` for `ADR
  29.2`. Where it moves to the Entry 1 of a second Registry `SE`, of width 4, which reads the dash alone, it writes
  `SE-0001.2`. `tessr brief` of the new Address lists the citer, and `tessr check` has no finding for it".
- **`AC-516`**: "finds only text quoted from the document" becomes "from the document or from the prompt".

### 7.2. A changed key
**Rule.** Where the judged configuration changes `id_width`, `id_separator` or `cite_separator` of a Registry, `check`
counts the tokens of the judged tree that the Default branch's keys read as citations of it and the new keys do not. It
prints one notice for the Registry, with their number and the first of them. It is no finding: the exit code does not
change, since `RUL-203` lets an owner leave a spelling. With no such token, or no changed key, nothing is printed and
nothing is counted.
```
tessr: notice[spelling]: errors: id_width 4 to 5: 1 token would cite nothing once this lands, E0277 at docs/n.md:3:1
  next: write it as E00277, or keep id_width = 4
```
- **`AC-526`, a line**: "a branch that sets `id_width = 5` prints that notice from `tessr check` and from the commit
  hook, and exits as without it; rewritten to `E00277`, the document gives no notice". The same line for a branch that
  removes `id_separator`, and in `AC-527` for one that removes `cite_separator`.
- **S18's `next:`** first offers another prefix than `E1`. Removing `id_separator` comes second, with the count above.

### 7.3. For the owner: stylecop's file names
Under `{PREFIX}{n:04}.md`, `SA1000.md` is a file's name and cites nothing. **Advised, after the piece**: it serves one
project of the thirty.
- **It stops 1,035 of the 1,070 false findings.** 35 stay, 29 of them `SA1000.html`. Counted by the judge, not built.
- **It costs** a section labelled `md`, and a finding on the name of a file that is gone. `E0277.rs` is still refused,
  as `AC-526` asks. Nothing changes for a Registry written with a separator, or for a template that holds a title.
- **`AC-526`, a line**: "with the template `{PREFIX}{n:04}.md`, `E0277.md` in a text read whole cites nothing and is no
  finding, and `E0277.rs` is refused `E-CITE-SECTION`".

## 8. For who lands it
**Two faults of the code to repair first**: `Citation.replacement`, and the forms that `kb.export` takes from the
Registries shown alone. The code is at `4028140e`.

**Six planted faults that no test caught**, each a test to add:
1. **A withheld id written `E0277` or `ADR 7` stays in an export: it publishes what a view withholds.** This one first.
2. The record's key forgets the forms: after a key lands, old records answer for files not touched.
3. An exported file no longer says that it needs `spelled`, so an older build takes it.
4. A token that a message quotes is rewritten.
5. A draft counts a title's own id.
6. A table's row is minted bare. By hand, the sound code is right.

**Seven faults of the tests**, corrected in the judge's copy and not committed: three take a declaration for a citation
(`..._exactly_the_digits_...`, `..._own_id_in_its_title_...`, `..._tokens_with_one_space_...`);
`..._stylecop_s_codes_...` asks that `(SA1000-)` cite nothing; `test_ac544_every_answer_...` refuses a text quoted from
the document; two `..._brief_names_the_foreign_entry_...` ask for the Scope inside the Address. The other three of the
ten red: one is `AC-516`'s wording (7.1), two wait for `AC-525`.

**The cost of drafting**: `setup declare --plan` on rust-rfcs takes the engine 45 to 47 s of processor time, for 30 to
36 on main, three runs each. `init --plan` that declares nothing costs the same. A Scope declared with no key: a line
scan of 0.65 s becomes 1.1 to 1.4 over swift-evolution.

**Not reached**: a released number through the same rewriter, several exported files together, the editor's completion.

## 9. Left out
A dash inside a prefix, unless the owner takes it, and a folder adopted under another prefix than its names state, which
is `first-minute`'s (`defects.md`, 3).
