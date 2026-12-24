# Second verdict on the renamed files, 0edddc3f

ACCEPTED. No unedited document was refused after a rename, and nobody gained room by moving a file. Whole suite: run 51461569414, success at this commit.

## R1. Same on main 0e2b4969 and 5dad3b1e, now smaller: a clone shallow at the Horizon refuses what the full clone passes
Clause: ADR-6.2, "a clone fetched to the start judges as a full one"; AC-352. Found by the generator (seed 9510010, kind cite-c), then by hand: hand7/s.py, logs/s.txt.
Steps: docs/a.md cites NOTE-1 at B; the next commit declares `enforce = "new"`, `cited_from = ["notes"]` and the horizon at B; edit another line of docs/a.md and land it; `git clone --shallow-exclude=<B's parent>`; `tessr check --tree default`: exit 1, E-CITE-FROM docs/a.md. The full clone: exit 0.
Cause: rollout.grandfathered_citations passes over a line blamed to a SHALLOW_MARK commit, though a boundary at or behind the baseline proves the line old. Before this build the shallow clone refused the unedited pages too.

## R2. A row of the Global registry (docs/lexicon.md) that cites NOTE-1, moved in its file: refused. hand7/c.py lexicon, logs/c-two.txt.
The contract says "a row in a File registry", so the build follows its words. The gap is the contract's.

## R3. An Entry whose recorded text lay in the excluded folder at B, brought back, then edited: old under candidates "all", new under "named" with the exclude. hand7/d.py, logs/d.txt. Unedited it passes in both. ADR-21.2 does not say which.

## Evidence
logs/again-0edddc3fcee8 (first judge's generator and hand scripts), logs/gen7-*.txt (extended generator, inst/mk7.py makes gen7.py), logs/c-*.txt, bkna69cyb output copied to logs/c-all.txt, logs/s.txt, logs/d.txt, logs/faults7-*.txt, logs/kill7*.txt, logs/cost7-*.txt, logs/every.txt.
Not counted: gen7-1-6 (cut by the lane's time limit before its record).

## Counts
First judge's generator, again.sh, seeds from 9100000: 15 histories, 349 verdicts, 0 failed. Extended generator, seeds from 9500000, 9510000, 9520000, 9530000, 9540000, 9550000, 9560000: 74 histories, 1,820 verdicts, 1 failed (R1). Citations blame left refused and the text rule then judged: 1,845, of which 605 spared.

## Faults: 17 run (inst/faults7.py), 7 caught by the two new test files
Caught: stood-reads-config, blobs-only, rows-skipped, row-any-in-file, path-held-is-enough, asked-before-blame, newest-tree-for-baseline.
Missed by the tests, seen by a hand script: every-docs-only, every-markdown-only, every-kept-for-any-commit, behind-the-horizon, row-title-line-left-out (table rows), row-of-today-storage, excluded-text-makes-old, excluded-place-makes-old (these two as a crash, exit 2).
Seen by nothing: every-one-batch (more than 256 files), stood-any-file (a file that is not .md). Not run: every-raw-bytes.

## Cost (machine shared, load about 11, one run each but for every_text, 5 runs)
every_text alone: 20,045 files with 42 binaries, 380 MB: 4.7 to 5.4 s, peak 395 MB. 253 files with 800 MB of binaries: 4.8 to 5.8 s, peak 838 MB.
check, cold, one real E-CITE-FROM: 44.2 s before the rule, 55.8 s after; 800 MB of binaries: 25.5 and 32.9 s, engine peak 915 and 1,660 MB. Warm, no difference seen.
