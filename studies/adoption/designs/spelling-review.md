# Spelling: the review of the knowledge

Read on 2026-12-23 at commit `6dce8187`: the design, its record `ADR-draft-f705a4-1`, its criteria `AC-draft-f705a4-2`
to `AC-draft-f705a4-8`. "Run" means run by me on two builds in throwaway repositories: `old`, this commit, and `wide`,
the same with only the grammar copies that section 6 lists widened. "Read" means read in the code or text, not run.

**Verdict: no redesign. The grammar is sound; the contract is not whole. Four points block the tester.**

## 1. The points

| # | Severity | The sentence | What it meets | What settles it |
|---|---|---|---|---|
| 1 | blocks | "One seam touches it: a floor" | **The clear's witness is a second seam.** ADR-13.2: a `counters` line that is not a prefix "makes the commit no witness", so every prefix's counter is lost, not the dashed one's alone. Run: `wide` cleared a repository at `ADR 3` and `MASTG-BEST 6`, `ADR-3` never landed. Reinstalled with `ADR` alone, `old` printed `ADR-3` at the next mint, `wide` printed `ADR-4`: **one number, two documents** | Say it in the first lines. Decide what a build that predates the dash meets: a witness it refuses, or lines it skips. A criterion beside AC-461 |
| 2 | blocks | "An older build of that schema refuses the value at its key and misreads nothing" | False by point 1: after a clear or a purge no configuration holds the value, and the refs remain | Correct the record. Say whether the schema is bumped for this |
| 3 | blocks | "Nothing changes for others"; "an id has one reading" | **A heading label.** Syntax `{PREFIX}-{label} `, shape `token`, Registry `ADR`, heading `ADR-API-Timeout limits`. Run: `old` reads prefix `ADR`, label `API-Timeout`; `wide` reads `ADR-API` and `Timeout`, and refuses the heading as another Entry's. No dash is declared there. ADR-4.2 lets the field match any prefix | Decide the order: the declared and former prefixes first, then any other. Add the heading to `AC-draft-f705a4-7` |
| 4 | blocks | "a file's name in the folder states it" | **Names in lower case.** `_STATED_PREFIX` reads them and uppercases them. Run: `old` states no prefix for `release-notes-1.md` and `api-design-12-x.md`; `wide` states `RELEASE-NOTES` and `API-DESIGN`, numbered, and a prefix is taken for good. In the thirty, 8 names have the shape, all dated or a year (ss14-docs 7, ms-terminal 1) | State that a prefix with a dash is read from a name in capitals alone, or the contrary; test it both ways |
| 5 | repair | "Copies found", section 6 | Nine readers and writers are not listed: section 2 | Take section 2 into the design |
| 6 | repair | "a copy of the grammar that was missed fails a test" | False for `check.py`, `kb/policy.py`, `ledger.py` (witness), `_FOREIGN_ID` and `prefix_problem`: no criterion touches them | One clause for each |
| 7 | repair | `AC-draft-f705a4-3`, prefix pairs | Two pairs are missing: section 3, rows 2 and 3 | Add them |
| 8 | repair | `AC-draft-f705a4-4`, the stray ref `MASTG-test` | It differs from `MASTG-TEST` by case alone. ADR-13.2 keeps such a name out of AC-130, since on a disk that folds case the two are one file: the clause fails on Windows and macOS | Another stray name, `MASTG-tst` |
| 9 | repair | "None in the grammar", sentences to change | Left false and not listed: ADR-2.2 (the table's "upper-case letters and digits", and "every configuration schema since the first admits"), AC-470 ("a prefix upper-case letters and digits"), ADR-8.2 on a lead ("at most one prefix matches", true only read whole), ADR-5.2 and UGD-16 (1 to 8 letters) | Add them. ADR-2.2's rule itself holds: a prefix still has no lower case |
| 10 | repair | `ML-DSA-44` "53 times in cosmos-sdk"; the record's "Why" | False. Counted: cosmos-sdk has `ML-DSA-65` 53 times and no 44. `ML-DSA-44` stands 18 times in slips, once in wstg | Correct both files. The danger stays, by record 65 |
| 11 | repair | the proofs of a prefix, "the drafts" | A name that states another numbering is withheld from its folder's adoption (ADR-5.2). `_FOREIGN_ID` holds no dash. Run: `TEST-0001.md` matches, `MASTG-TEST-0001.md` does not, so a folder adopts it under a new number. Widened, it would withhold `release-notes-1.md` from others | Decide it: widen for capitals alone, or state the limit |
| 12 | remark | `AC-draft-f705a4-2`, "`E-CITE-PADDED` or `E-CITE-WIDTH`" | The fixture decides it: four digits, a template of four, so `E-CITE-PADDED` (`other_width`) | Name the one code |
| 13 | remark | `AC-draft-f705a4-8` | It passes on a build that does nothing, and says so | Keep it as a guard, not as proof |
| 14 | remark | "the prompt" | The Prompt hint's shape takes lower case too. Whether `mastg-test-5` in a prompt is an unresolved span is not said | One sentence |
| 15 | remark | the need | Two projects of one organisation, and neither fits by this alone. The design says so itself | The owner's choice |

## 2. Every place that reads or writes a prefix

**Listed by the design, and confirmed:** the schema (2), `address.py` (3), `citations.py` (5), `forms.py`, `DRAFT_NAME`,
`drafts.py`, `declare.py` (4), `bounds.py`, `imported.py`, `hints.py`, `declared_form`, `as_declared`, `name_title`.

**Forgotten:**

| Place | What it does | With a dash |
|---|---|---|
| `registries/ledger.py`, `read_cleared` | reads the witness's counters | point 1 |
| `citations/resolution.py`, `_PADDED` | reads a padded argument; its prefix is `[^.\-]+` | Run, `wide`: `tessr brief MASTG-BEST-0005` is refused `E-BRIEF-TERM`, "not an address of a declared prefix"; `brief ADR-0001` answers. `AC-draft-f705a4-2` catches it |
| `kb/policy.py`, `Selection.of` | reads the Addresses of a view's `include` and `exclude` | Its pattern, run alone, does not match `MASTG-BEST-5`: a view cannot name one Entry |
| `citations/check.py`, `_of_prefixes` | says which findings a declaration carries (ADR-8.2) | Run alone: `MASTG-TEST-99` is counted as of `MASTG`. Read: a branch that declares `MASTG` with an exclusion silences findings of `MASTG-TEST` already there |
| `config/config.py`, `_FOREIGN_ID` | the id of another numbering in a name | point 11 |
| `config/declare.py`, `prefix_problem` | the refusal a user reads | "then up to 7 capital letters or digits" becomes false |
| `config/declare.py`, `suggested_prefix` | the prefix a refusal suggests | drops the dash, cuts to 8: `mastg-best` gives `MASTGBES`. Legal; say it stays |
| `config/declare.py`, `home`, `root_registry` | derive a key from the prefix | `mastg-best`, a valid key. Sound |
| `doors/manual.py`, `_HEADING` | the ids of Tessera's own manual | `[A-Z][A-Z0-9]*`. Not a user's; no change needed |

**Read whole already, by the last dash or by the list of prefixes:** `token_pattern`, `padded_pattern`, `other_width`,
`rows.py`, `names.py`, `template.py` (`prefix_alternatives`), `navigation.py`, `view.py`, `join.py`, `entries.py`,
`adoption.py` (`states_prefix`), `cli.py`, `id_number`, `_identity`.

**Refs.** `alloc/` and `reset/` are named by the key: no prefix. `floor/<PREFIX>` is named by it: `declare.PREFIX` reads
it, in one place, which also reads the witness. A Ledger's `prefixes` file is read with no grammar.

**Editors.** `editors/vscode` and `editors/claude-code/hooks` hold no prefix grammar: they take ranges from the server,
whose completion opens on `-` already. One test file, `citation-links.test.tsx`, holds `QA|QG`, its own fixture.

**Guides, besides section 7 of the design:** those of point 9.

## 3. Every pair a dash could make ambiguous

Run over 13 prefixes (`A`, `B`, `A1`, `B1`, `DRAFT`, `A-B`, `B-A`, `A-A`, `A1-B`, `A-B1`, `A-DRAFT`, `DRAFT-A`, `A-B2`)
and six tails (number, padded, Provisional, one segment, a segment that looks like an id, an id after a dash): no dashed
id reads as two prefixes. The ambiguity is in readers and in what surrounds an id:

| # | Pair | Example | Reading |
|---|---|---|---|
| 1 | declared `A`, declared `A-B` | `A-B-5` | one, by the token. Two, by `_of_prefixes` |
| 2 | Registry X, former `A`, now `C`; **another** Registry `A-B` | `A-B-5` | `as_declared`, its loop copied and run: `C-B-5`, an id of nobody. The draft's criterion tests X against its own new prefix alone |
| 3 | the same, a Provisional id | `A-B-draft-abcdef-1` | `C-B-draft-abcdef-1`: the same fault in `.tessera/moves` |
| 4 | Registry X, former `A`, now `A-B` | `A-B-5: Cookies` | `name_title` gives the whole title or `Cookies` by the order of the prefixes. Known to the design |
| 5 | prefix `A`, a label of shape `token` | `A-API-Timeout` | point 3. The one case that needs no dashed prefix |
| 6 | `E` without a separator, `E1-X` | `E1-X-5` | holds `E1`. Refused by the design's new sentence, rightly |
| 7 | `A-E` without a separator, `A-E5` | `A-E5-3` | holds `A-E5`. Refused by the old and the new sentence |
| 8 | `E` without a separator, `X-E1` or `A-E` | `X-E1-3` | one: no token starts after a dash |
| 9 | `A` with `{PREFIX}-{title}-{n}.md`, and `A-B` | file `A-B-5.md` | `A` numbers it 5 with the title `B`. S3 keeps the two folders apart, so a file in the wrong folder only |
| 10 | prefix and segment | `A-5.B-6` | one: a segment follows a dot, and the token is the whole |

## 4. Checked and found sound

- `RUL-203.5` as rewritten is needed and enough for the pairs of section 3; no ruling forbids a dash.
- The figures of `spelling_count.py`, run again: 1,696 with a space, mastg 3,725, wstg 465, stylecop 4,724: the same.
- Against the clones: mastg's seven series, 159 `MASTG-DEMO` documents in two number fields, wstg's thirteen series, 20
  tokens `[se1]` to `[se8]` in swift-evolution.
- `E-CONFIG-SCHEMA` is what a dash gets today. Dropping `#` and lower case contradicts nothing I read.
- No new key, question or required value.

Not checked: the Knowledge base from end to end (a trial of its export was refused by my session's permissions, so
`kb/policy.py` rests on its pattern run alone), the speed of `check`, the language server, and every `next:` of the
criteria except those met above.
