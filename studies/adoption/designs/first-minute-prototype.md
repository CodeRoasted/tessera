# The prototype of `first-minute`

Built on `epic/adoption--first-minute` from `ADR-draft-77aa66-1` and `AC-draft-77aa66-2` to `AC-draft-77aa66-11`. **V**: a command showed it. **I**: inferred.
The machine ran at load 20 to 57 on 4 cores, so every second below is a bound, not a speed.

## Built
- **The answer** (`src/tessr/config/fit.py`, new, 406 lines): what the names show, the three bars, the four facts, the words. It reads no
  file: `service.py` gives it the titles and the links, and only where the names leave a yes possible.
- **The doors** of the record's table, `--links`, and `verdict` in JSON. The words of the earlier draft that nothing prints now are deleted.
- **`links.alone`**: valid with no Registry, judged by `check` and the hooks, ended by a declaration in one diff.
- **The text that names share** as a template, `E-ADOPT-NAME-NUMBER` beside the prefix, `E-DECLARE-FORMAT`.
- **History**: the question on a number given twice, the line on a deleted file, `notice[horizon]` at the first landing.

**Not built**: the guides, the manual, the README, ADR-5.2, ADR-8.2, ADR-26 and the mapping skill, which the design lists; the row of
`E-DECLARE-FORMAT` in UGD-20; a format other than `.md`; the MCP door.

## The tests
`../venv/bin/python -m pytest <the ten files> tests/system/test_criteria_coverage.py -p no:cacheprovider -q -n 2`: `190 passed in 698.72s`, the 143 among
them. No test was changed, none is left red. The ten marks
`Decided, not built` are gone. What the designer settled after the tests (the repeats, the root, the separators, the twelve counts, one list of endings)
was run by hand, and holds (V).

**Older files**, first round: 1 237 tests in 53 files, 78 red, each read. 73 are the contract's: `init` answers before its first question, and
no longer drafts an empty repository, a folder with no proof, or untitled records at the root (AC-19, AC-43, AC-299, AC-366, AC-367, AC-374, AC-394, AC-421,
AC-465, AC-539, AC-541). 2 were mine, repaired. 3 are the container's. Not run: engine, LSP, MCP, recovery, migration, most of `check`'s.

## `init` alone, on the thirty (V)
`S/fminit.sh <id>`: the harness's `prepare` and `init`. Before: `trials/<id>/result.json`. Seconds: Enter to every question, before → now.

| Project | Now | Enter leaves | Right before → now | Seconds |
|---|---|---|---|---|
| govuk-aws | yes | `ADR`, 38 adopted | yes → yes | 8 → 27 |
| jabref | yes | `ADR`, 86 adopted, `reused` 40; **the printed commit passes** | no → yes | 52 → 265 |
| moj-modplatform | yes | `ADR`, 45 adopted | no → yes | 8 → 48 |
| cosmos-sdk | yes | `ADR`, 59 adopted, 88 findings as debt | no → yes | 222 → 255 |
| swift-evolution | yes | `SE` 574 and `ST` 30 adopted, six numbers `reused` | no → yes | 8 → 217 |
| go-proposals | choose, range | nothing | no → no | 16 → 1 |
| slips | choose, range | nothing | yes → no | 68 → 1 |
| ember-rfcs, rust-rfcs, k8s-keps, mastg | choose | nothing | no → no | 3, 8, 5, 10 → 1, 2, 3, 3 |
| future-standards | **choose** | nothing | yes → yes | 2 → 2 |
| gesetze | no, name | nothing | no → yes | 144 → 3 |
| asvs, rgaa, ms-terminal | no, name | nothing | no → no | 21, 24, 4 → 2, 2, 1 |
| peps, jenkins-jep | no, format | nothing | no → no | 4, 2 → 3, 2 |
| multicodec, riscv-isa | no, few | nothing | no → yes | 34, 2 → 2, 2 |
| stylecop | no, repeat | nothing | no → no | 6 → 3 |
| wstg | no, repeat | nothing | no → no | 173 → 4 |
| who-immz | no, repeat | nothing | yes → yes | 7 → 2 |
| nist-oscal | no, name | nothing | yes → yes | 4 → 3 |
| rhel9-cis, comply-soc2, prom-runbooks, hugo-docs, ss14-docs, ruff | no, few | nothing | yes → yes | 2 to 26 → 2 to 12 |

- **The five yeses and their counts are the design's to the unit.** The second `init` of each ends with no finding that blocks. swift-evolution prints
  `SE-832, not SE-576`, and its Ledger then stands where that says (V: 256 numbers skipped).
- **One answer differs from the simulation.** future-standards is a **choose**, not a no: the shared text reads the three `…_for_8.md`, so 2 of 5 names, not
  half, cannot be read. Enter is right, but the words invite. It is the contract, applied.
- **11 noes open no document, not 13**: ss14-docs holds two files `wip.md`, a recognised name; future-standards holds a numbered folder.
- `right` follows `needs.md`: a project that holds nothing for `tessr` and gets nothing is right.

## Links alone, with a replay (V)
`S/fmlinks.sh <id>`: `tessr init --links`, its file landed, the window replayed.

| Project | Debt it writes | Commits refused, before → now | True before → now |
|---|---|---|---|
| rhel9-cis | 0 in 4 files | 1 → 1 of 11 | 1 → 1, the same (`724a09f`) |
| ss14-docs | 9 in 5 of 341 | 2 → 2 of 30 | 2 → 2, the same (`4b27f2d`, `78ca292`) |
| nist-oscal | 19 in 5 of 32 | 0 → 0 of 15 (one check over its time limit) | 0 → 0 |
| hugo-docs | 3207 in 735 of 1039 | 8 → **24** of 150 | 0 → 0 |

The findings over the whole tree are those of the trials: 0, 9, 19, 3207. In hugo-docs the trial had a hand-written `links.untracked` of 37 patterns;
`--links` writes none, and the 169 findings of the 24 are 120 site paths, 48 glossary links and one anchor of a definition term. The offer warns of `/`, and no more.

## The printed steps end with no wrong number (V)
`S/fmsteps.sh`. peps: `E-DECLARE-FORMAT`, 749 files. asvs `5.0/en`, prefix `V`: 17 files refused, each with its own number, none adopted. mastg
`techniques/android`, prefix `TECH`: 80 adopted, each at its own number, where it gave 100 to number 58. stylecop, prefix `SA`: 207 adopted, each at its own number, and 621 translations
refused, each naming the number that its name states.

## The cost for who does not use it (V)
- 1 128 lines added, 345 removed in `src`; one key, one option, one code, one code widened.
- `check`, build of main (`0e2b4969`) and prototype in turn, five warm runs each, medians: govuk-aws 2.08 s and 2.18 s, jabref 2.89 s and 2.85 s. The JSON
  is the same, byte for byte. The seven recorded answers of a repository with a Registry are the same (C8's test).
- `parse_template` keeps what it parsed: reading the names of k8s-keps fell from 3.0 s to 0.5 s.

## Guesses, where the contract is silent
1. **`--preset`** gives no answer: it names what to declare, so its recognised folders are asked as today.
2. **The answer `adr` asks and writes no scope.** The criterion wants the bytes of `setup declare docs/adr`, AC-318 gives those no scope, and section 2.5
   asks for one. The two criteria were followed, not the section.
3. **A choice with no numbered folder** (one document read in each) names the folder with the most, and says `1 numbered document (3 are needed, …)`, since
   nothing was opened.
4. **`nearest:` names a missing prefix**, as the design says for wstg. The record's sample for hugo-docs leaves it out.
5. **A title opens with its number** bare, after the prefix, or after the text of its name; after any prefix where the folder has none.
6. **A shared text** needs two names. **A date** has a year from 1900 to 2099.
7. **A declaration that ends `alone`** writes no `check_links = false`, since links were judged, and its `next:` ends with `tessr init`: no Ledger exists yet.
8. **With several remotes** the answer reads the one `init` proposes. **While a terminal answers**, what was read stands.
9. **An outer folder** with a numbering below it is drafted `candidates = "named"`, as `setup declare` does.

## Surprises
- **An unresolved conflict is no debt** (ADR-7.2), so a file that holds one when `links` is chosen stays refused at each change.
- **SE-519** is stated by two files, one a redirect to the other. Enter leaves both unnumbered, and five citations become debt.
- **Lost with the new answer**: the `held:` line on a document cited by section whose stem is unknown (AC-541), since nothing opens the tree, and the `git mv`
  lines of a root that holds two prefixes (AC-465). The contract speaks of neither. A known stem keeps its line under `--plan`.
- **621 refusals at once** took over 90 s on stylecop, one search of the folder for each. The names are now read once for all.
- With links alone, `tessr find` and `tessr brief` refuse with an empty list of prefixes. Nothing was done there.
- `setup declare` over a debt file says `0 → 2` for findings that were there before.

## Last round, after the judge (V)
**The 40 tests pass**, with the rest of the piece and the coverage test: the 25 red are green, no test was changed, no bar moved. One run of thirteen files: 284 passed, 32
failed: 30 of `test_cli_init_asks.py`, the same 30 as before this round, the contract's, and 2 wheels that want `pip`.

**Built**, the six rules of `first-minute-answers.md`: 524 lines added, 132 removed in `src`.
1. `adr` and `links` are offered only where no record stands and no folder of the root has the word. 2. A recognised folder of unnumbered pages is no yes.
3. A file's links to itself prove nothing; `links disagree on their prefix: …`; a link with another prefix no longer bars the prefix the names state.
4. Mint, plan, adoption, sync and validation pass over a number that an unread file states, and name it. 5. `.md` in the offer and the count.
6. The draft is built twice: the late questions come in one answer, and go back together. A pattern typed at a debt question is judged by a request that builds no draft.

**The thirty again** (`S/fminit.sh`, compared by `S/fminitcmp.py`): **no answer, folder, fact, debt file, commit or second `init` changed.** Three texts did:
- swift-evolution: `97 linked by it as SE`, was 574, and `3 linked by it as ST`, was 28. Each proposal links to itself under its number, and this no longer counts.
  **ST now stands on the bar**: with one link less, Enter leaves it. The nearest miss in the design (2 links against 28) is out of date.
- k8s-keps: `links disagree on their prefix: they give KEP to 3 folders`. stylecop: the same of `SA`, 4 folders. Both said that none gave it.

**The time** (`S/fmcpu.py`), processor seconds of the engine, Enter at each question, builds in turn, load 5 to 10 (main is told to declare in swift-evolution, and then refuses):

| Project | Main | Before | Now |
|---|---|---|---|
| swift-evolution | 28.6, 31.2 | 81.2, 75.7 | **49.2, 40.2** |
| cosmos-sdk | 16.2 | 48.8 | 16.9 |
| jabref | 34.7 | 22.6 | 13.2 |
| govuk-aws | 5.3, 5.5 | 3.6, 3.6 | 3.1, 3.0 |

The longest wait for one answer rose in swift-evolution, 25 to 36 s: that request now holds the draft and all its questions. A mint costs the same (medians 0.40 s and 0.40 s, 18 each).

**Older files again**: 1 290 tests in 63 files, 47 red. 46 are red on the prototype before this round too. The other is rule 2's: `test_ac464_init_states_the_other_numbering…` wants
Enter to draft a `docs/adr` that holds `notes.md` alone. Main was not run.
What the first line hides from the older debt tests was run in a copy that does not print it: all of `test_cli_init_debt.py` passes with the questions in one answer.

**Guesses.** A name that starts `adr` and a number, in any case and format, is a decision record. A prefix that links give, barred or not, withholds `adr`. A finding in a file no question
counted is printed with its own `next:` (run by hand). Numbers asked about in history that differ at the writing are asked again, never waived.
**Left.** A name such as `MASTG-TECH-0058.txt` is not passed over: the record names the template and the shapes, not the text beside the prefix. `adopt` prints both `skipped` and `passed over` for one number.
`setup declare` still builds its draft at each debt question. What was read at the first answer still stands while a terminal answers (guess 8). ADR-26.2.26.2 is not amended.
