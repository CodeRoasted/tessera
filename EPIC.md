Status: done

# Epic: Tessera adopts the projects that exist

## For the owner

**What a user gains, once you accept and build it.** Today a maintainer who presses Enter at each question of `tessr init` gets the
right result in 11 projects of 30. With the new first minute it is 17, and a project that has nothing to number is told so at once,
with one thing `tessr` can still do for it: refuse a dead link. Three projects numbered by pull request or issue become usable once
the address of a document cites it. The Kubernetes proposals and the OWASP mobile tests fit once one numbering may lie in several
folders: 681 documents of 683 instead of 139, and 1,005 instead of 75. The page to read is `studies/adoption/OWNER.md`: the needs in order,
their cost, the recommendation, and five choices that are yours.

**What lands now.** One repair, nested registries, is judged, green on GitHub and already your pull request 404. Nothing else here is
meant to land: the rest is evidence, contracts and prototypes.

**What was proved.** Thirty public projects tried, each finding sorted; 360 of them sorted again by a judge who had not seen the first
sorting, 319 alike. 21 reported defects of today's build tried again from nothing: 18 hold, two under
conditions, one is mostly refuted. Six prototypes run again on the real projects and judged by someone
who wrote none of them: three accepted with reserves, three refused, and each verdict written into its contract. The rule of the
first minute was tried on twelve projects chosen before it ran: it does as well there as on the thirty it was tuned on.

**What was not.** No maintainer was asked. No real fork, no hosted site, no idle machine. Two contracts were never built (`formats`,
`site-links`), nor the key of `row-number`. The contracts closed on paper tonight have new criteria without tests, and no reviewer has read
them since. That `given-number` makes three projects good is a simulation.

**The first open risk.** The product's own promise. On main, a user who follows only the commands that `tessr` prints can move a number from one
document to another with a green check (`studies/adoption/defects.md`, 1). `contract/number-names-document` is yours; until it
lands, do not build `several-folders` or `row-number`, which make that case easier to meet.

## Pieces of work

| Piece | State | Branch, commit |
|---|---|---|
| 0. Inventory: what is already ruled, built or postponed | done, `studies/adoption/inventory.md` | epic/adoption |
| 1. Harness, with a selftest that plants faults | done, `studies/adoption/harness/` | epic/adoption |
| 2. Thirty projects chosen, pinned to a commit | done, `studies/adoption/projects.md` | epic/adoption |
| 3. Thirty trials, `studies/adoption/trials/` | done, and judged | epic/adoption |
| 4. Needs, counted | done, `studies/adoption/needs.md` | epic/adoption |
| 5. Ten pieces, below | closed or handed off | epic/adoption--<piece> |
| 6. Contracts | on their branches; every design and verdict copied to `studies/adoption/designs/` | epic/adoption |
| 7. What the tool says when it does not fit | done, in `designs/first-minute.md` | epic/adoption |
| 8. The owner's page | done, `studies/adoption/OWNER.md` | epic/adoption |

### The ten design pieces (each on `epic/adoption--<piece>`, roles in `designs/role-*.md`)

| Piece | Design | Review | Tests | Prototype | Judge |
|---|---|---|---|---|---|
| `binding` (ninth, added) | the promise: descent, then evidence; stops 5 of 11,199 real edits, 4 rightly; evidence, not a contract | settled on paper | none, by the owner | none | closed: `contract/number-names-document` takes its evidence |
| `nested` (tenth, asked by the owner) | `defects-2.md` 7: `owning_registry` takes the innermost registry; from `main`, alone | | 31, 13 red | built (defe5f74); whole suite on GitHub, run 51465236985: green but for one missing `# refs:` line, since added (b5347a15) | **accepted with reserves** (`nested-judge.md`), the two that touch the piece repaired; `epic/adoption--ready-nested` e7b1a559 |
| `first-minute` | yes, choose or no, three bars, each printed | settled | 183, 154 red | built twice (4a535547): Enter right in 17 of 30, was 11; 7 of 12 unseen projects on the first run | **accepted with reserves** (37f45e60), after a refusal for three small changes; the reserves are in the contract (613599e5) |
| `given-number` | the Ledger alone holds; a maintainer runs `tessr sync` after the merge (owner, answer 3) | settled, two rounds | 122 | built (cf39c55e): over five projects refused commits fall from 14 to 2, for one `sync` a new document | **refused**: the core holds, no Ledger held a number twice; five cases lose a number before its recording. The contract is closed on paper (55a74b61, 20 criteria), the build handed off |
| `address-citation` | declared URL templates, a link edge | settled | 105, 103 red | built (b7439c66): rust-rfcs 35 to 563 places read of 1,344, ember-rfcs 25 to 271 of 607 | **accepted with reserves** (2ad37083): three projects become usable; its smaller rule for section 2.5 is in the contract (5aaf14b2) |
| `several-folders` | `**/` in the template; must wait for the binding repair | settled | 71, 67 red | built (77716016): k8s-keps 139 to 681 documents, mastg 75 to 1,005 | **accepted with reserves** (b1277e52): no number twice in 665 random acts; eight points before a release, written into the contract (ef4bbb46) |
| `row-number` | four repairs for all rows; then the key `rows.key = "number"`, resting on `given-number` | settled | 98, 82 red | repairs built (8be589d9): slips 1,503 of 1,505 rows, main 0; the key not started, by order | **refused** (d8021e34): handed off |
| `spelling` | the ruled forms are built, space first; the dash is left to the owner, its designer advises no | settled | 99, 98 red | built (4028140e): `RFC 1234` 14 to 622 read of 629; `SA1000` 0 to 4,676, with 1,070 false findings on file names | **refused** (8fe7b883): handed off |
| `formats` | number by name, text read whole; its designer doubts the worth | settled | 166 cases, 150 red | not started, by order: see Hand-offs | |
| `site-links` | `links.sites`, C1 to C11; not minted, see question 2 | settled | 101, 93 red | not started, by order: see Hand-offs | |

**Holdout.** `holdout.json`: twelve projects outside the thirty, with what `init` should tell each, written by an agent that
never read the rule and pushed before the rule ran on them. The builder of `first-minute` must not read it; its judge does.

A successor: read `designs/README.md`, then the files of a piece on its branch say where it stopped. Clones and trial
sources live in this session's container only: rebuild them from `projects.json` with `git clone --bare`, remote removed.

## Order of 2026-12-23, night

The Founder: start nothing new, finish what is open, the nearest to its end first, then stop. So: `nested` (the only piece that
lands in the product) goes to `epic/adoption--ready-nested`; the six prototypes under way are finished and judged; what was
never built is handed off below.

## Ready

- **`epic/adoption--ready-nested`** e7b1a559, pull request 404, on main be154a71. Run: 51474947656, the whole suite on GitHub, green, its ten jobs.
  Frozen: nothing more is pushed on it. Verdict:
  accepted with reserves; the false sentence and the missing test are repaired since. Not proved: question 5 above; `tessr adopt
  <inner folder>` skips a file that the outer registry includes there. Its draft criterion waits for the validation.

## Hand-offs

- **An `include` that takes a file an inner registry already numbers** (`nested-judge.md`, section 5). The configuration refuses it, by
  a rule beside S21. No red test exists as a test; the case to copy: registries at `docs` (`include = ["specs/2-s.md"]`) and `docs/specs`,
  both `{n}-{title}.md`; `tessr setup validate` accepts it today, and `tessr adopt docs` gives the file a second number, `check` green.
- **`given-number`**, `epic/adoption--given-number`, refused by its judge (`given-number-judge.md`). Next: a tester for his seven cases and
  the three surviving faults that break the promise, then a fresh builder on the contract as its designer closed it (55a74b61).
- **Accepted with reserves, and not built further**: `first-minute`, `address-citation`, `several-folders`. Each design ends with "For who
  lands it" (section 10 in `address-citation`): what the prototype still does otherwise, and the planted faults that no test catches.
- **`spelling`**, `epic/adoption--spelling` at 8fe7b883, refused by its judge (`spelling-judge.md`). To change: (1) `tessr fix` writes a
  joined id moved to another entry without its width or its registry's form, so nothing reads it and `check` is green; (2) an
  exported file writes `E-277` for an entry outside the view, against `AC-526`; (3) no rule says what a changed width does to old
  citations. Seven test faults are listed there. The space form meets (1) too: `ADR 7.ex` moved to
  a registry that reads the dash alone becomes `SE 1.ex`, which nothing reads.
- **`formats`**, `epic/adoption--formats` at 44b8ef6f. Contract settled (record, eight criteria), 166 test cases, 150 red. Next:
  a builder with `designs/role-builder.md`. Its designer advises against building more than the refusal of an unread format. It must take rules R1 and R2
  of `first-minute` (613599e5): a grant passes over a number that any file states, whatever its suffix.
- **`site-links`**, `epic/adoption--site-links` at f9ef70f9. Contract settled as text, C1 to C11, minted nowhere by the owner's
  answer 2; 101 tests, 20 older tests amended. Next: a builder; five tests need `init --links` of `first-minute`.
- **`row-number`, the four repairs**, `epic/adoption--row-number` at d8021e34, refused by its judge (`row-number-judge.md`). To change:
  (1) under `key = "text"`, a change of `rows.column` still swaps ids in green, as on main; (2) a deleted row whose id was split
  by markup is green, where main refuses it; (3) a row deleted in the commit that changes the key reads as pending. 8 of 14
  planted faults survive the tests: a tester comes before the builder. The contract is closed on
  paper since (0f29b14a, section 11 of the design). `AC-66` and `RUL-32` must change first.
- **`row-number`, the key `"number"`**, `epic/adoption--row-number`. Contract settled, tests red. It rests on `given-number`. Next: a
  builder, once `given-number` is accepted.

## Drafts

This branch drafts no act. Each contract's record and criteria are drafts on its own branch, under provisional ids. Those branches also
hold prototype code: do not validate one as it is. To accept a contract, take its record, criteria and design onto a branch from `main`.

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
Twelve defects are judged in that file: 9 hold, 2 under conditions, 1 is mostly refuted.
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

None here: the session has stopped, as ordered. Who goes on starts from Hand-offs, with `studies/adoption/designs/README.md` and the
`role-*.md` briefs. The clones of the thirty projects lived in this session alone: `projects.json` has each address and commit.
