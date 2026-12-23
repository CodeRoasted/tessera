# REFUSED: piece 1, the move to the next configuration schema, at f547cd20

f547cd20 has the same tree as 4ae50a67 (compared by tree id). Earlier evidence was taken at d2a1c153 and f14a5a71; between them and f547cd20, src/ differs only in the wording of `next:` lines. Verified means run here, unless marked.

The core holds: a dev6 user moves with the new build alone, one line, and keeps every verdict I could compare. It is refused for D, a printed route that loops on the ordinary path, and for B, C1 and C2, which break a clause.

## Counterexamples (each reproduced at f547cd20, exit 1 from its script in repro/)

**D, blocking. While the bump waits, a shape finding offers a route that loops.** `repro/shape_route.py`
- Steps: under dev6 an Entry of 27 lines; land `[registries.specs.shape] enforce = "new"`, `max_lines = 12`; let the Entry grow, which dev6 passes; upgrade, `schema = 15`, `git add -A; tessr check --tree staged`.
- Found: E-SHAPE-LINES, `next: shorten SPEC-1 back to 27 lines or fewer, or raise max_lines in [registries.specs.shape]`. Raising it: E-CHECK-BUMP, `next: commit the schema bump alone and push it to origin main, then ...`. The bump alone is the first refusal again, in the hook too.
- Expected: AC-draft-3b2d9d-1, "It fails if a step ... needs `--no-verify`", and its clause on a refused document names the shortening alone. No clause names this line word for word.
- Control: after the bump lands, raising max_lines passes.

**B. `tessr draft stop --plan` answers while the bump waits.** `repro/draft_stop_plan.py`
- Steps: dev6, `[policy] draft = "all"` landed, one draft on a branch; upgrade; `tessr draft stop --plan`, before or after the number is raised.
- Expected: RUL-208.4 and ADR-8.2, "A verb that writes or plans a write of a Ledger or a tracked file from the Desired state is refused `E-CONFIG-SCHEMA`".
- Found: exit 0, `drafting: .tessera/moves holds no line "drafting"`. dev6 plans the grant there.
- Same answer over a Default branch newer than the tool (p10.py), against ADR-8.2, "every command that reads the Desired state refuses".

**C1. The repair of a broken bump is refused.** `repro/repair_refused.py`
- Steps: dev6, `[citations] exclude = ["fix/**"]`, a bad citation in fix/a.md; the commit that lands the bump also holds an unknown key; remove the key; `tessr check --tree staged`, `git commit`.
- Expected: ADR-6.2, "In history ... it also reads a configuration of every released schema"; ADR-8.2 takes the lenient keys from the newest commit whose configuration validated.
- Found: E-CITE-SECTION in fix/a.md; with an id above the counter, `repair .tessera/registries.toml and land it` again, for ever.
- Controls: passes under dev6 alone, and when a clean bump landed first. Cause: `_lenient_from` in config.py validates history at this build's schema alone.
- Reach: needs a broken configuration landed past the hook.

**C2. `tessr setup clear` begun with dev6 is not finished by the build.** `repro/clear_across_upgrade.py`
- Steps: dev6, first run confirmed and landed; upgrade; `tessr setup clear --plan`.
- Expected: ADR-13.2, the configuration that commit removed makes the second run; ADR-6.2 as above.
- Found: `clear repro2 (no configuration)`. Left out in silence: `delete refs/tessera/alloc/spec ... on origin` and `create refs/tessera/cleared on origin`. Cause: `_cleared_by` in recovery/clear.py.

## Smaller points

- notice[moves] prints `next: tessr sync --plan` while the bump waits, and RUL-208.4 refuses it. So do `adopt --plan` (E-ENTRY-UNREGISTERED, E-NAME-UNREGISTERED), `relink` and `retire` (E-ENTRY-UNBOUND), `sync` (E-CITE-PROVISIONAL). A detour, not a loop: with seven red Default branches the one-line bump passed the hook (p13, p14, p15).
- UG-1.6 puts `tessr setup agents` before the schema bump. Done in that order it is refused until the bump lands; its `next:` leads out (p11).
- Over a Default branch at 16 and a tree at 14, `tessr setup detect` and `setup agents --plan` say `set schema = 15`. ADR-8.2: "never `set schema` beside it". The criterion does not list these two. With the tree at 15, `setup detect` exits 0.
- `tessr status` loses "+2 since adoption" after the bump: "unknown for 1 file, whose adoption commit cannot be judged". Allowed as I read ADR-26.2.25.6 with ADR-6.2, but it stays so, and no guide says it.
- Older than this piece, the same in dev6: `tessr brief pub::ADR-1.7` offers `tessr brief ADR-1`, without `pub::`; `tessr resolve pub::nothing` is located `pub::pub::nothing`.

## The three red tests of GitHub at d2a1c153

1. next: grammar: a real breach of ADR-26.2.24.7, fixed by the contract's own words. The sister line for an older Scope broke it too, unseen by the test. Both reworded; green at 4ae50a67.
2. CR byte: a gzip fixture under tests/, no defect of the build. Base64 now; green.
3. Three drafts: the log lists six grants, the branch's own three and the test's three. So the branch's explanation is right, and the test assumed a branch with no draft. Still red at 4ae50a67 with the same list. Pull requests: tests.yml skips the tests of a drafting head and runs no slow test on a pull request; once validated, no draft is left. Main's #395 rewrites the test for this case. Read, not run: I did not run it with the drafts taken out, nor the new test.

## What ran

| What | Result |
|---|---|
| Ten journeys, dev6 upgraded in place, f14a5a71 (`journeys.py`, 20 to 57 s each) | 7 pass: remote-directory, local-names, file-registries, debt-ignore, protected (CI clone of depth 1), two-clones, scopes. 3 fail: shapes (D), drafts-prefix (B), baseline-moves (`sync --plan`) |
| scopes, shapes, drafts-prefix again at 4ae50a67 | pass, D, B |
| Verdicts, seeds 7100 to 7111 at f14a5a71 and 9200 to 9202 at 4ae50a67 (`compare.py`) | 15 histories, 150 comparisons, 970 findings of dev6, 14 codes, 0 counterexamples. Only difference: E-SHAPE-LINES on old Entries over their size at the baseline (AC-593, ADR-21.2), the size checked by the script |
| That instrument against planted faults | catches ratchet-lost, labels-dropped, no-reader; misses wrong-folder (seeds 7101, 7111) and reader-drops-shape (seed 7100) |
| tests/citations, tests/config, tests/registries, with the rest of the suite: GitHub run 51417562603, 4ae50a67 | 9 911 parallel tests: none failed; slow: 23 passed, 1 failed (point 3). Not run here |
| The three new test files, clean, 748d3439 | 81, 47 and 44 passed; 121 s, 58 s, 93 s |
| 36 commands over a newer Default branch, both modes, three trees (`p10.py`) | as the criterion says, but for the points above |
| Guides | UG-1.6, UG-15.5, UGD-7.1.14, UGD-8.2.4.2 tried by p2, p9, p11, p16, p17 |

## Cost: medians in seconds [min-max], `slot quiet`, 23 December, load 1.2 to 1.9, main = 0e2b4969, build = 4ae50a67

| Repository | Command | main | build |
|---|---|---|---|
| Tessera, 1 448 commits, 4 runs | check, engine cold | 6.82 [4.46-7.10] | 6.28 [5.35-6.88] |
| | check, warm | 2.93 [2.85-3.37] | 2.78 [2.68-3.80] |
| | check, one file edited | 3.39 [3.10-4.02] | 3.43 [2.98-4.10] |
| | check --changed | 0.96 [0.80-3.81] | 0.95 [0.82-4.08] |
| | commit through the hook | 0.85 [0.77-1.11] | 0.81 [0.76-1.01] |
| Long, 2 003 commits all at 15, 120 Entries, 7 runs | check, engine cold | 0.97 [0.89-1.18] | 0.97 [0.85-1.12] |
| | check, warm | 0.42 [0.39-0.49] | 0.33 [0.32-0.48] |
| | check, one file edited | 0.80 [0.76-0.88] | 0.79 [0.69-0.86] |
| | check --changed | 0.34 [0.29-0.46] | 0.30 [0.26-0.47] |
| | commit through the hook | 0.38 [0.35-0.41] | 0.30 [0.28-0.35] |

No slowdown seen. First check on an empty index, one run: Tessera 24.23 and 24.06, Long 2.76 and 2.72. The same history at 14 with a bump last: build 0.97 cold, 0.34 warm; main refuses it with 667 findings, so those two do not compare. Raw: logs/cost.txt.

## Planted faults: 41 chosen, 33 run, 29 caught

Each caught one failed at least one test of the three new files (detect-reads-14: tests/config/test_detect_coverage.py). Runs stop at the first failure.
- Caught, from the list: no-reader, baseline-asked, wrong-folder, labels-dropped, history-passed-over, baseline-rides, unreleased-read, value-bare, hook-adopts, ratchet-lost, newer-told-to-lower, newer-told-to-land, lowered-as-bump, lowered-as-repair, two-instructions, two-routes, foreign-unread, scope-says-fetch, record-outlives.
- Caught, mine: history-registries-unread, readable-unread, own-tree-read-at-14, unreached-passes-unreleased, next-says-tip-short, outlived-not-in-check, read-notice-silent, foreign-validated-at-15, unread-json-no-next, detect-reads-14.
- SURVIVED held-unreadable-tip-served, all 172 tests: a tip in the store that this build cannot read, with no record beside it, is not told (ADR-33.2.3).
- SURVIVED equal-newer-says-tree, the 47 tests of test_config_schema_newer.py: with tree and Default branch both newer, `brief` names the tree's file. Only a docstring asks for the other.
- SURVIVED reader-drops-row-form and reader-drops-shape, all 172 tests: a reader of schema 14 that forgets the Row form of a File registry, or the Entry shapes. ADR-6.2 wants "the same configuration"; the criterion's test names a storage path and a label rule alone. I did not establish which verdict each would change.
- Not run: baseline-first, older-scope-says-upgrade, reader-drops-global, reader-drops-excluded, fetch-kept-names-unreadable, foreign-reader-no-mapping, newer-next-lower-number. outlived-not-in-reads ran once beside no clean control: not counted.

## Not covered

- 9 of the 12 second seeds; the judge's own run of the wide tests; the faults above.
- Shape caps other than max_lines: `headings`, sections, fields and max_entries beside a bump.
- Windows, macOS, a hosted remote, the MCP door and the editor during a bump.
- The merge with main 9d125bac. A fresh judge should run repro/ first, then the shapes, drafts-prefix and baseline-moves journeys.
