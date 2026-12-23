Status: running

# Epic: the proof

**Goal.** Tessera's promises are held by tests that can fail and by models that were checked, so that the large changes of the next days cannot break one unseen. This epic writes tests, models and tools, never product code. A defect gets a red test, marked as an expected failure with its reason, and a line below.

**Branch:** `epic/proof`; pieces on `epic/proof--<piece>`. **Files owned:** new files under `tests/`, `models/`, `tools/mutation/`, `tools/measure/`.
**Base:** `origin/main` at `1c8aa0b`. **Started:** 2026-12-23 16:14 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 0. Which test reaches which line, whole suite | running since 16:16 UTC | none, in the container | |
| 1a. Map of the promises, AC-1 to AC-102 | running | `epic/proof--map-ac-1` | |
| 1b. AC-103 to AC-221 | running | `epic/proof--map-ac-2` | |
| 1c. AC-222 to AC-321 | running | `epic/proof--map-ac-3` | |
| 1d. AC-322 to AC-609, README, guides, cases | to start when a worker ends | | |
| 2. Mutation of every file: the tool, then the campaign | tool being built | `epic/proof--mutation-tool` | |
| 2b. Judging the survivors, by domain | waits for 2 | | |
| 3a. Generated search over clones, git and faults | running | `epic/proof--search-team` | |
| 3b. Generated search with the editor and agent doors open | to start | | |
| 4a. Model: numbers with reset, purge, clear | running | `epic/proof--model-numbers` | |
| 4b. Model: a draft validated by two people | running | `epic/proof--model-validation` | |
| 4c. Model: the kept answer, against today's engine | to start | | |
| 5. The suite itself: audit, then repairs | running | `epic/proof--suite-audit` | |
| 6. Judges for each piece | to start as pieces end | | |

## Decisions

- The session's own instructions name the branch `claude/tessera-proof-epic-ufdej2`; the owner's brief names `epic/proof`. The brief decides.
- One container of 4 cores holds everything. A machine-wide lock of 4 slots keeps the workers from loading it more, so that tests that read time stay readable.

- `tools/mutation/plant.py` plants a named fault and is the one form of evidence that a test can fail. Seen: red, survived, broken.
- The model of the numbers on `claude/tlaplus-number-grants-hl62wr` lands by itself; ours models what it leaves out.

## Defects found

None yet.

## Questions for the owner

None yet.

## Changes outside the files owned

`EPIC.md` alone.

## Next step

Read each worker's reply, give its result to a judge who did not write it, merge the piece into `epic/proof`, start the next one. The formats of the promise map are in the head of each `tools/measure/promises/*.jsonl` worker's brief, kept here: one JSON object per line with id, says, quote, harm, by, verdict (held, weak, nothing, criterion), fault, red, note.
