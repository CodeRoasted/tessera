Status: running

# Epic: the proof

**Goal.** Tessera's promises are held by tests that can fail and by models that were checked, so that the large changes of the next days cannot break one unseen. This epic writes tests, models and tools, never product code. A defect gets a red test, marked as an expected failure with its reason, and a line below.

**Branch:** `epic/proof`; pieces on `epic/proof--<piece>`. **Files owned:** new files under `tests/`, `models/`, `tools/mutation/`, `tools/measure/`.
**Base:** `origin/main` at `1c8aa0b`. **Started:** 2026-12-23 16:14 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 0. Which test reaches which line, whole suite | running | | |
| 1. Map of the promises | not started | | |
| 2. Mutation, file by file | not started | | |
| 3. Generated searches | not started | | |
| 4. Models: numbers, kept answer, validation by two people | not started | | |
| 5. The suite itself | not started | | |

## Decisions

- The session's own instructions name the branch `claude/tessera-proof-epic-ufdej2`; the owner's brief names `epic/proof`. The brief decides.
- One container of 4 cores holds everything. A machine-wide lock of 4 slots keeps the workers from loading it more, so that tests that read time stay readable.

## Defects found

None yet.

## Questions for the owner

None yet.

## Changes outside the files owned

`EPIC.md` alone.

## Next step

Finish piece 0, then start the pieces in parallel.
