Status: running

# Epic: Tessera adopts the projects that exist

**Goal.** Find out, on thirty real public projects, why `tessr` fits decision records and little else; count the needs;
design and prototype what would change it. No product code lands: evidence, contracts ready to accept, owner's choices.
Last push due by 2026-12-25 06:30 UTC. Owned files: `studies/adoption/`, this file. Prototypes: `epic/adoption--<name>`.

## Pieces of work

| Piece | State | Branch, commit |
|---|---|---|
| 0. Inventory: what is already ruled, built or postponed | done, `studies/adoption/inventory.md` | epic/adoption |
| 1. Harness, with a selftest that plants faults | done, `studies/adoption/harness/` | epic/adoption |
| 2. Thirty projects chosen, pinned to a commit | done, `studies/adoption/projects.md` | epic/adoption |
| 3. Thirty trials, each in `studies/adoption/trials/<id>/` | done; 360 findings re-sorted blind by a judge, 319 agree, 36 of the 41 others are one letter-case rule | epic/adoption |
| 4. Needs, counted | done, `studies/adoption/needs.md` | epic/adoption |
| 5. Eight designs (`designs/README.md`), each with a contract, red tests, a prototype, a second trial, a judge | designers starting | epic/adoption--first-minute, --given-number, --address-citation, --several-folders, --row-number, --spelling, --formats, --site-links |
| 6. Contracts reviewed and gathered on this branch | waits for 5 | |
| 7. What the tool says when it does not fit | in piece `first-minute` | |
| 8. The owner's page | last | |

### The eight design pieces (each on `epic/adoption--<piece>`, roles in `designs/role-*.md`)

| Piece | Design | Review | Tests | Prototype | Judge |
|---|---|---|---|---|---|
| `binding` (ninth, added) | the promise: descent, then evidence; stops 5 of 11,199 real edits, 4 rightly; evidence, not a contract | settled on paper | none, by the owner | none | closed: `contract/number-names-document` takes its evidence |
| `nested` (tenth, asked by the owner) | `defects-2.md` 7: `owning_registry` takes the innermost registry; from `main`, alone | | 31, 13 red | built (defe5f74); whole suite on GitHub, run 51465236985: green but for one missing `# refs:` line, since added (b5347a15) | **accepted with reserves** (`nested-judge.md`), the two that touch the piece repaired; `epic/adoption--ready-nested` e7b1a559 |
| `first-minute` | yes, choose or no, three bars, each printed | settled | 143, 129 red | built (45963e75): Enter right in 17 of 30, was 11 | **refused** (b7a2ae56) for three small changes, one on the promise; holdout 7 of 12 right, the same share as the thirty; the last round is built (4a535547), its final judge is at work |
| `given-number` | the Ledger alone holds; a maintainer runs `tessr sync` after the merge (owner, answer 3) | settled, two rounds | 122 | built (cf39c55e): over five projects refused commits fall from 14 to 2, for one `sync` a new document | **refused**: the core holds, no Ledger held a number twice; five cases lose a number before its recording. The contract is closed on paper (55a74b61, 20 criteria), the build handed off |
| `address-citation` | declared URL templates, a link edge | settled | 105, 103 red | built (b7439c66): rust-rfcs 35 to 563 places read of 1,344, ember-rfcs 25 to 271 of 607 | **accepted with reserves** (2ad37083): three projects become usable; its smaller rule for section 2.5 is in the contract (5aaf14b2) |
| `several-folders` | `**/` in the template; must wait for the binding repair | settled | 71, 67 red | built (77716016): k8s-keps 139 to 681 documents, mastg 75 to 1,005 | **accepted with reserves** (b1277e52): no number twice in 665 random acts; eight points before a release, being written into the contract |
| `row-number` | four repairs for all rows; then the key `rows.key = "number"`, resting on `given-number` | settled | 98, 82 red | repairs built (8be589d9): slips 1,503 of 1,505 rows, main 0; the key not started, by order | **refused** (d8021e34): handed off |
| `spelling` | the ruled forms are built, space first; the dash is left to the owner, its designer advises no | settled | 99, 98 red | built (4028140e): `RFC 1234` 14 to 622 read of 629; `SA1000` 0 to 4,676, with 1,070 false findings on file names | **refused** (8fe7b883): handed off |
| `formats` | number by name, text read whole; its designer doubts the worth | settled | 166 cases, 150 red | not started, by order: see Hand-offs | |
| `site-links` | `links.sites`, C1 to C11; not minted, see question 2 | settled | 101, 94 red, being brought to the last text | not started, by order: see Hand-offs | |

**Holdout.** `holdout.json`: twelve projects outside the thirty, with what `init` should tell each, written by an agent that
never read the rule and pushed before the rule ran on them. The builder of `first-minute` must not read it; its judge does.

A successor: read `designs/README.md`, then the files of a piece on its branch say where it stopped. Clones and trial
sources live in this session's container only: rebuild them from `projects.json` with `git clone --bare`, remote removed.

## Order of 2026-12-23, night

The Founder: start nothing new, finish what is open, the nearest to its end first, then stop. So: `nested` (the only piece that
lands in the product) goes to `epic/adoption--ready-nested`; the six prototypes under way are finished and judged; what was
never built is handed off below.

## Ready

- **`epic/adoption--ready-nested`** e7b1a559, on main be154a71. Run: 51474947656, the whole suite on GitHub, green, its ten jobs.
  Frozen: nothing more is pushed on it. Verdict:
  accepted with reserves; the false sentence and the missing test are repaired since. Not proved: question 5 above; `tessr adopt
  <inner folder>` skips a file that the outer registry includes there. Its draft criterion waits for the validation.

## Hand-offs

- **An `include` that takes a file an inner registry already numbers** (`nested-judge.md`, section 5). The configuration refuses it, by
  a rule beside S21. No red test exists as a test; the case to copy: registries at `docs` (`include = ["specs/2-s.md"]`) and `docs/specs`,
  both `{n}-{title}.md`; `tessr setup validate` accepts it today, and `tessr adopt docs` gives the file a second number, `check` green.
- **`given-number`**, `epic/adoption--given-number`, refused by its judge (`given-number-judge.md`). Next: a tester for his seven cases and
  the three surviving faults that break the promise, then a fresh builder on the contract as its designer closes it tonight.
- **`spelling`**, `epic/adoption--spelling` at 8fe7b883, refused by its judge (`spelling-judge.md`). To change: (1) `tessr fix` writes a
  joined id moved to another entry without its width or its registry's form, so nothing reads it and `check` is green; (2) an
  exported file writes `E-277` for an entry outside the view, against `AC-526`; (3) no rule says what a changed width does to old
  citations. Seven test faults are listed there. The space form meets (1) too: `ADR 7.ex` moved to
  a registry that reads the dash alone becomes `SE 1.ex`, which nothing reads.
- **`formats`**, `epic/adoption--formats` at 44b8ef6f. Contract settled (record, eight criteria), 166 test cases, 150 red. Next:
  a builder with `designs/role-builder.md`. Its designer advises against building more than the refusal of an unread format.
- **`site-links`**, `epic/adoption--site-links` at f9ef70f9. Contract settled as text, C1 to C11, minted nowhere by the owner's
  answer 2; 101 tests, 20 older tests amended. Next: a builder; five tests need `init --links` of `first-minute`.
- **`row-number`, the four repairs**, `epic/adoption--row-number` at d8021e34, refused by its judge (`row-number-judge.md`). To change:
  (1) under `key = "text"`, a change of `rows.column` still swaps ids in green, as on main; (2) a deleted row whose id was split
  by markup is green, where main refuses it; (3) a row deleted in the commit that changes the key reads as pending. 8 of 14
  planted faults survive the tests: a tester comes before the builder. The contract is closed on
  paper since (0f29b14a, section 11 of the design). `AC-66` and `RUL-32` must change first.
- **`row-number`, the key `"number"`**, `epic/adoption--row-number`. Contract settled, tests red. It rests on `given-number`. Next: a
  builder, once `given-number` is accepted.

## Decisions taken

- Everything is measured with `tessr` built from main `1c8aa0b8` (build `3a7544fe983f`), so the thirty trials compare.
- The replay runs the command the hook runs, on each commit of the project, and records its verdict. No hook is bypassed.
- Evidence that quotes another project's `ADR-84` is refused by this repository's own check (`E-CITE-UNKNOWN`): JSON has
  no comment for `tessr:ignore`. `harness/jsonsafe.py` writes the dash as its JSON escape; the value is unchanged.
  Tables in Markdown write such ids in backticks. This is itself a finding on adoption: data files that quote ids.

## First: the promise breaks today, on main

Reproduced from nothing by a judge, then again by the lead (`studies/adoption/defects.md`, 1): two clones each add a
document that states number 3. `adopt` refuses the second. The hook then prints `next: tessr relink ADR-3 <second file>`.
Run it, land, `tessr sync`: the number names the second document for good, a citation of the first now reads the second,
and `tessr check` says `0 findings` throughout. `mint` and `adopt` are sound; the wrong advice is `remedy` in
`src/tessr/citations/check.py`. The same happens with no advice at all under the template `{PREFIX}-{n}.md`.
Twelve defects are judged in that file: 10 hold, 1 is conditional, 1 is mostly refuted.
Nine more are judged in `defects-2.md`, none refuted. By ordinary acts, with a green check: a table or heading row written by
hand takes a number granted to another branch's row; after a merge conflict a landed number changes row. One cause for six
of the nine: `judge` and `_judge_file` in `src/tessr/registries/entries.py` bind by path or key alone and never compare with
the blob the Ledger recorded at the grant. Also `tessr init --defaults` drafts a template for timestamped names, and the next
`tessr init` loses its engine after 90 s (`skipped_runs`).

## Questions for the owner

The owner's side answers in `git show origin/owner/answers:ANSWERS.md` (fetch `owner/answers`), read at each step.

1. Repair the promise breaks before adoption work? **Answered: yes, first.** A designer outside this epic replays our 21
   defects on the coming release (`contract/ledger-trust-2`, 5349298e). `binding` stays here as evidence and prototype; its
   contract waits for that designer's note.
   Their page is `studies/adoption/designs/binding-note.md`; the whole design is on `epic/adoption--binding`, 365d8af2.
   **For that designer (read, not run):** our reviewer compared 5349298e with the 21 defects, section 6 of
   `designs/binding-review.md` on `epic/adoption--binding`. It guards the grant and leaves what a tree reads at a recorded
   place. On paper still open: `defects.md` 1 and 2, `defects-2.md` 1, 2, 3, 4, 5, 7, 8. Closed: `defects.md` 8,
   `defects-2.md` 6 and 9, and 7 of `defects.md` in part. Also, a rebase or a squash merge hides a second document from any rule of descent.
   **Second answer (21:35):** `contract/number-names-document` is written for dev7 outside this epic, from our evidence; no
   second contract and no build of it here. Ours: `defects-2.md` 7 alone, on `epic/adoption--ready-nested` once judged; and
   `defects.md` 3 and 10, in `first-minute`.
2. The drafts of `site-links`, whose mint the session refused. **Answered: leave the text, minted nowhere.**
3. A job that records a landed number. **Answered: not now.** `given-number` is designed around a maintainer's `tessr sync`
   after the merge; the job is written as an alternative, with its risk.

4. **Nested registries: the innermost, with one exception?** A file that only the outer registry includes (`include`,
   `ADR-26.2.26.3`) lies in the inner folder and belongs to the outer today. "Innermost" alone would refuse it.
   Recommendation, and what is built: innermost, unless only an outer registry includes the path. **Answered: yes.**

5. **One file can take two numbers, with a green check, on main**: two nested registries where the inner template names a file
   that the outer one lists in `include` (`nested-judge.md`, section 5). The nested repair does not close it. Recommendation: the
   configuration refuses such an `include`, by a rule beside S21. **Answered: yes, not tonight:** see Hand-offs.

## Next step

Finish and judge the six prototypes and `nested`; write the owner's page; set `Status: done`.

Last look: 2026-12-24 02:01 UTC. One agent is left, the final judge of `first-minute`.
