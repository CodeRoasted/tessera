Verdict: accepted with reserves

The three changes of the first judge are made and hold. Two reserves are to be built before this lands (R1, R2), each one condition and its test; three are for the
designer. Judged at `4a535547` on 2026-12-24 with my own build, load 0.1 to 3. Everything was run, unless it says **inferred**. "Main" is `0e2b4969`.

## The reserves
- **R1. Enter still leads to a used number, in silence, for `.markdown`.** `docs/adr` holds `0001-a.md`, `0002-b.md` and three files `0003-x.markdown` to `0005-x.markdown`.
  `init` says yes, Enter, landing, then `tessr mint adr New` prints `ADR-3	docs/adr/0003-new.md`, no `passed over`, and `check` is green. Section 2.1 calls `.markdown` a
  document; the list of section 2.7 and `UNHELD` leave it out. Change: add it to both. The same silence for `.RST` and `.MD` in capitals, `.mdx`, `.tex`, `.pdf`, outside the contract's list.
- **R2. A mint gives the number that `tessr` has just said a file states.** Beside `0001` to `0003`, `ADR-4-x.md`: `adopt` refuses it, `the name states ADR-4`, and the next line, `mint`,
  prints `ADR-4	docs/adr/0004-next.md`. The refusal's own `next:` then ends in `E-ADOPT-NUMBER-TAKEN`. Main does this for `ADR-4-x.md` and `adr-0004-x.md`; for `ADR 4 x.md` and
  `ADR_4.md` it is **new**: main adopted them at 4, the prototype refuses them and gives 4 away. The rule speaks of "a file of another format". Change: a grant also passes over what
  `E-ADOPT-NAME-NUMBER` would refuse. Not silent: the commit is refused until the file is settled, but the number is gone.
- **R3. "`init` never drafts an empty Registry of records beside records" is false** of a folder it does not recognise. `docs/adrs` with `0001` to `0003`: `adr` is offered, and typed it
  gives `ADR-1	docs/adr/ADR-1.md`, commit passed, `check` green. The same for `docs/arch/0001-….rst` and `.github/adr/0001-….md`, both titled `ADR-0001`. In five `.md` folders titled
  so (`architecture`, `docs/decision-log`, …) the first mint is refused, `E-MINT-NUMBERING`: that guard saves them. Either the sentence is narrowed, or `adr` is not offered beside a numbered folder.
- **R4. A file name that states the prefix is no proof.** The fixture of AC-465, said there to be a real repository: 17 records at the root, `adr-001-…` to `adr-017-…`. Main declares them by default. Now:
  `0 titled with their number, 0 linked by it (3 are needed): nothing shows that these numbers are the documents' own.` Four `docs/records/ADR-00n-….md` read the same. The names do show it.
  As decided, not a fault of the build, and Enter only writes nothing; but it is a false sentence and a yes lost.
- **R5. The `next:` still names no folder**, though the first line does (`<folder>`, `<PREFIX>`), and `not declared:`, which section 2.5 keeps, is not printed on a no or a choose.

## 1. The first verdict, point by point
| Point | State |
|---|---|
| `adr` beside `adr/` with 1, 21, 102 | **settled**: the word is that folder, the next mint is `ADR-103`. `links` the same. Beside `docs/decisions` the word is refused as no folder |
| A recognised folder of named pages | **settled**: `docs/design has a name tessr knows and holds 3 documents, none numbered …`, nothing written |
| Links of a file to itself | **settled**: tekton is a yes; where links disagree the line names the first (`features/0454-present-proof-v2/README.md:274`, aries) |
| `.rst` with one `notes.md` | **settled**: mints give 3 (over 1 and 2, named), 4 to 7, 9 (over 8, named), and `notes.md` is planned at 10 |
| Six surviving faults | five retried: four caught now, one still survives (below) |
| `.md` in the offer; drafts at each answer | **settled**: the count and the offer say `.md`; swift-evolution asks its late questions in one answer |
| `0 of 0` in an empty repository; a choose with no terminal that ends `it:;` and gives no reason; `next:` with no folder; the ready commands | **not settled**, left open by the designer |

**Searched for the promise**: 21 names beside three records, each with `init`, landing, `adopt`, two mints; 12 of them on main too; nine places for `adr`. Beside R1 to R3 these are silent and outside the
shapes that the contract names (main has no rule for any; four of the six run there): `4.rst`, `0004_x.rst`, `adr_4_x.adoc`, `old/0004-x.rst`, `0004/README.rst`, `0004-x/index.md`. The last two are one folder for each record.

## 2. The holdout again
| Project | Expected | Said | Enter leaves | Word | Enter |
|---|---|---|---|---|---|
| nats-adr, adr-tools, bitwarden-docs | yes: 55, 9, 45 | yes: 55, 9, 45 | all adopted, second `init` ends, no finding that blocks | right | right |
| rails-weblog, pandoc, mkdocs | no | no | nothing | right | right |
| aries-rfcs | choose, 2 folders | choose, 87 of 134 | nothing | right | right |
| k8s-hard-way, matrix-msc | no | choose | nothing | wrong | right |
| dotcom-rendering | choose, 2 folders | no, repeat | nothing | wrong | right |
| **mozilla-appservices** | yes, 11 | yes, 10, and one line on `docs/design` | 10 adopted, 0000 left out and named | right but for 0000 | right but for 0000 |
| **tekton-teps** | yes, `TEP`, 148 | yes, 148 | 148 adopted, 47 numbers skipped, 25 findings as debt, green | right | right |

- **The ten apart**: the same answer, folder and files as in his run; three texts moved (`.md`, and one prefix line in matrix and in aries). Word 7 of 10, Enter 10 of 10. **The two apart**: 2 of 2 if 0000 is forgiven, 1 of 2 if not.
- Counted as the 17 of 30 is (a choose is not right, a project numbered by pull request is not): 7 of the ten, 9 of twelve, 8 strictly.
- **The clean figure is still his first: 7 of 12, 58 %**, on the code before the changes. 9 of 12 is a repair shown, not a measure. Nor is 7 of 10 one: it leaves out two projects *because* they failed.
  A new figure needs projects that nobody here has read. The one such tree I had, R4's, goes wrong.

## 3. swift-evolution's second folder
- `ST` stands on three targets, 9, 14 and 15, from lines 13 and 14 of `0017-…` and 13 and 43 of `0018-…`. I took the brackets off one of them: `init` then fits `proposals` alone,
  asks `Declare another folder? … [none]`, and Enter leaves 30 proposals out. The line left is `not declared: proposals/testing … --prefix <PREFIX>`: it does not say `ST`.
- It is not only a fear: the folder dates from March 2025, and on the trees just before `0017` (October 2025) and before `0018` (January 2026) the same Enter leaves it out.
- **For its maintainer**: once declared, nothing: the bar is read at the first `init` alone. Before, whether his second series is seen depends on one sentence of one proposal, while 28 of its 30 documents say
  `Proposal: [ST-0014](0014-….md)`. That line is a document stating its own number, as a title does. Tekton's harm came from links to a **section** of the same file.
  Suggested, for the designer: ignore the `#…` links, and count a link to its own path under its own number as titled.

## 4. The planted faults
22, one at a time in a copy, against the tests of their criterion: **17 caught, 5 survive.** Of the last round and the bars, 18: 14 caught. Of his six survivors, five were planted again. Survivors:
- links that give `ADR` no longer withhold the word `adr` (`linked_adr`): the third condition of section 2.3 has no test;
- an answer about history kept though its numbers changed since (`_Answers.history`): the builder's claim "asked again, never waived" has no test;
- an unread file **not tracked by git** is not passed over (`_stored`, `--others`);
- the refusal before a grant judged at a number that will be passed over (`_existing_refusals`): the path looked at is another than the one written;
- a recognised folder whose files a declaration refuses still passing (`fit.passing`): his own, now nearly unreachable behind the rule of the pages.

## 5. The older tests
The 47 hold none of `test_cli_init_asks.py`: its 30 are another run, and I count the same 30. Sampled, by body and failure: eight there, three of AC-465, one each of AC-43, AC-366 (day one), AC-464.
- **Replaced, nothing lost**: in a copy that hides the first line and drops the folder whose question the contract removed, 28 of the 37 tests that do not concern a changed case pass, and the other nine stop at a question or a line that the contract changed. The transcripts print the refusals asserted: a key, a prefix, a title, a
  Ledger's or a floor's record. `Which one is the record?` still asks, refuses 9 and takes 1. Seven of the ten of AC-465 pass again when `setup declare .` drafts in place of `init`.
- **Lost**: (a) the ready command of a numbered folder, `next: tessr setup declare docs/dn --key dn --prefix DN` (three of AC-374; R5); (b) the `git mv` route of a root with two prefixes; (c) the root's records by default (R4).
- These tests must be rewritten, not deleted: as they stand, the red ones guard nothing of AC-465, whose adoption rules are still in force.

## 6. Who does not run `init`
Two trees declared and landed by main, govuk-aws and moj-modplatform, builds in turn, two rounds: `check`, `status`, `adopt --plan`, each also with `--json`, `setup detect` and `mint --plan`: **the same bytes, 32 of 32**.
Again on govuk-aws with a `notes.md` and a `meeting.txt` added: 16 of 16. `check` with its start: 333 to 397 ms and 333 to 337 on govuk-aws, 453 to 513 and 505 to 527 on moj-modplatform.

**Not reached**: a push race with unread files; links alone again; the thirty again; the time of a whole `init`; five older failures of `test_cli_init_debt.py` read only in the logs.
