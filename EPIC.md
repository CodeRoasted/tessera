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
| 1d. README, user guide, cases | running | `epic/proof--map-guide` | |
| 1e. AC-322 to AC-609, guide in depth, knowledge base guide | to start when a worker ends | | |
| 2. Mutation of every file: the tool, then the campaign | tool being built | `epic/proof--mutation-tool` | |
| 2b. Judging the survivors, by domain | waits for 2 | | |
| 3a. Generated search over clones, git and faults | running | `epic/proof--search-team` | |
| 3b. Generated search with the editor and agent doors open | to start | | |
| 4a. Model: numbers with reset, purge, clear | running | `epic/proof--model-numbers` | |
| 4b. Model: a draft validated by two people | running | `epic/proof--model-validation` | |
| 4c. Model: the kept answer, against today's engine, and the engine that ends or is replaced | running | `epic/proof--model-kept` | |
| 5. The suite itself: audit, then repairs | running | `epic/proof--suite-audit` | |
| 6. Judges for each piece | to start as pieces end | | |

## Decisions

- The session's own instructions name the branch `claude/tessera-proof-epic-ufdej2`; the owner's brief names `epic/proof`. The brief decides.
- One container of 4 cores holds everything. A machine-wide lock (`/opt/proof/slot`: 5 short lanes of at most 12 minutes, 2 long lanes) keeps the workers from loading it more, so that tests that read time stay readable.

- `tools/mutation/plant.py` plants a named fault and is the one form of evidence that a test can fail. Seen: red, survived, broken.
- The model of the numbers on `claude/tlaplus-number-grants-hl62wr` lands by itself; ours models what it leaves out.

## Defects found

Worst for a user first. "Run" means that the real `tessr` did it in a throwaway repository; "read" means seen in the code only.

1. **DATA LOSS. On a nearly full disk, `tessr fix` cuts a document short and exits 0.** (found 2026-12-23 by `search-team`)
   - Steps: a clone on a file system with 8 to 36 KB free; a `notes.md` of 37,914 bytes with one stale citation; `tessr fix`.
   - Expected: a refusal, and the file untouched. Found (run, 8 of 8 sizes of free space, by the worker): "wrote notes.md", "1 rewritten, 0 left", exit 0, and the file holds only as many bytes as were free. The rest is gone, uncommitted edits included.
   - Cause (read, by the worker and by the lead): `src/tessr/foundation/runtime.py:140`, `write_atomic` ignores the count that `os.write` returns. A short write raises nothing, and the rename puts the cut file over the whole one. `src/tessr/doors/doorlog.py:155` does it right, in a loop.
   - Same pattern, not tried: `runtime.py:185` (Windows only), `src/tessr/engine/service.py:991` (new entry files). Inferred: every command that rewrites a file through `write_atomic` does the same (`sync`, `draft stop`, `fix renumber`, `registry move`).
   - Test: being written, a strict expected failure. **Recommendation: repair this first, it is a few lines.**

## Questions for the owner

None yet.

## Changes outside the files owned

`EPIC.md` alone.

## Next step

Read each worker's reply, give its result to a judge who did not write it, merge the piece into `epic/proof`, start the next one. The formats of the promise map are in the head of each `tools/measure/promises/*.jsonl` worker's brief, kept here: one JSON object per line with id, says, quote, harm, by, verdict (held, weak, nothing, criterion), fault, red, note.
