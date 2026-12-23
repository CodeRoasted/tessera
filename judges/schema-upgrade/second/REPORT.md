# ACCEPTED: piece 1, the move to the next configuration schema, at 7c4bf796, on one condition

The condition: the whole suite on 7c4bf796 (GitHub run 51458344407) ends green. It was still running when I closed.
7c4bf796 is 56cc4db0 and one more test. I refused 87c3cab1 on the way: three defects, all repaired in 56cc4db0.

## Counterexamples at 87c3cab1, each closed at 56cc4db0

1. A silence. Once the bump had landed, `tessr setup horizon X`, X a commit of schema 14 that rewrote a cited section,
   passed the command and the hook, and the E-CITE-IDENTITY was gone for good. dev6 refuses it. ADR-6.2, "Verified when
   declared, by the gate". `repro/horizon_after_landing.py`: exit 1 at 87c3cab1, 0 at 56cc4db0.
2. A loop. A registry landed past its refusal, never converged, whose history gave a number to two documents: the bump
   asked for the horizon, the horizon for the bump. `p6/hist2.py`. Now `set registries.note.reused.1 = "<D>" in the
   commit of the schema bump`.
3. A loop that the first repair (0445798a) brought, with no bump: `p6/case2.py own15`. Closed by one rule in the gate
   and the command.

A dead end stays, for the notes: a registry's key renamed on the default branch past dev6's hook (`p6/hist2.py`, `pfx`).

## What the evidence covers

Between 87c3cab1 and 56cc4db0, src changes only in: the horizon's gate and command, the `next:` of a number given
twice, and where the citation's remedy is set. The rest of my evidence at 87c3cab1 stands on unchanged code.

| What | At | Result |
|---|---|---|
| The four reproductions of the first judge | both | pass |
| Ten journeys (`journeys.py`) | both | 9 pass; baseline-moves fails on `sync --plan` alone, the detour of AC-draft-1d70a7-1 |
| Comparison (`compare.py`), seeds 41000-41008 | 87c3cab1 | 90 comparisons, 720 findings of dev6; 8 seeds clean; 41003: see below |
| The same, seeds 52000-52003 | 56cc4db0 | 40 comparisons, 260 findings, 0 counterexamples |
| Never-converged registry: `nc.py` (11 cases), `floor.py`, `floorf.py` | 87c3cab1 | each ends on a green default |
| `nc.py` loose, foreign, fileloose, cite; `floor.py` | 56cc4db0 | the same |
| A number given twice: `p6/reused.py`, 7 histories | 56cc4db0 | each converges |
| Horizon beside the bump: `hz.py` first, forward, remove, back, a commit that does not exist | 87c3cab1 | none passes; removed and moved back: `tessr fix` leads out |
| `hz.py` first (Local), forward, remove (remote) | 56cc4db0 | the same, and the move after the landing is refused |
| Horizon after the landing: `p6/case2.py` clean, identity, baseline, own15; `p6/hpre.py` | 56cc4db0 | all end |
| Caps, `caps.py`: staged, HEAD, on a branch, merged, landed, both modes; a draft, `p6/dcap.py` | 87c3cab1; draft 56cc4db0 | the shortening alone until landed, then both ways |
| `ds.py`: draft stop, init, setup validate, five states, both modes, with and without a draft | 87c3cab1 | wait as asked, no ref or file changed; one point below |
| A default branch broken at schema 14, then upgraded: `brk.py` | 87c3cab1 | the bump with the repair passes |

Seed 41003 is the instrument's error, not a defect: its last edit, carried by the bump's commit, moves a registry's
folder, and `compare.py` does not know that a bump may not carry a relocation (E-CHECK-RELOCATE, ADR-8.2).

## The suite

Run 51449515977 on 87c3cab1: 2 failures, both read.
- test_ac17_dogfooding: numbers are granted by provisional id, so the draft placed last in the file took 610 after 613.
  A defect of the document's order; 56cc4db0 puts the four rows in the order granted.
- test_ac395 in test_check_undecided_wrapped.py: TypeError, a private function had a new argument; 56cc4db0 takes it back.
I ran neither again here. The run on 56cc4db0 (51457240881) was cancelled.

## Planted faults: `nf.py`, 28 in the new hunks, 27 answered, 21 caught

- On 56cc4db0, caught 12: horizon-no-key-base, lenient-15-alone, clear-15-alone, draft-stop-silent, reused-not-told,
  reused-first-alone, reused-later-deletion, ledger-uncited, start-unjudged-passes, setup-horizon-writes,
  start-before-config-refused, start-next-unproved.
- On 7c4bf796's tests over the same product, caught 1: start-any-stop-refused (own15's test).
- On 6220a149, where that code is the same, caught 8 more: cap-always-stripped, cap-section-kept, cap-bytes-kept,
  ledger-line-run, ledger-rows, horizon-ungated, validate-set-again, validate-always-land.
- Survived, 6: no test sees them. I followed the behaviour by hand where I say so.
  - horizon-own-start, horizon-no-fallback (56cc4db0): a branch that inherits an older start judged with its own, not
    the default branch's. By hand (`fork.py`): the build reads the default branch's.
  - cap-drafted-kept: a draft over its cap still offered the raise. By hand (`p6/dcap.py`): the shortening alone.
  - ledger-line-reach: `brief` and `resolve` still print the old line. By hand (`p6/rd.py`): the new one.
  - ledger-foreign: a foreign id's line. By hand (`nc.py foreign`): right, followed to its end.
  - draft-stop-unlocated (7c4bf796's tests): `draft stop` refused where no default branch is located. Not tried by hand.
- No answer: start-next-newest, stopped by the lane's limit.

## Cost, main be154a71 against the build, medians in seconds [min-max]

One ordinary lane, interleaved, 7 pairs, 56cc4db0, 2 003 commits, load 8 to 10 (`costf.py long15 7`):

| Command | main | build | build / main |
|---|---|---|---|
| check, engine cold | 1.31 [1.20-1.55] | 1.24 [1.16-1.53] | 0.95 |
| check, warm | 0.55 [0.43-0.77] | 0.49 [0.47-0.68] | 0.89 |
| check, one file edited | 1.11 [0.98-1.30] | 1.00 [0.89-1.34] | 0.90 |
| check --changed | 0.44 [0.35-1.09] | 0.34 [0.30-0.86] | 0.77 |
| commit through the hook | 0.55 [0.44-0.58] | 0.44 [0.36-0.54] | 0.80 |

The ranges overlap: read it as no slowdown, not as a gain. On a quiet machine 87c3cab1 gave the same on that repository
(5 pairs) and on a copy of Tessera of 1 448 commits (3 pairs): logs/cost.txt.

## For the release notes

- A default branch that dev6 itself refuses is repaired with dev6 before the upgrade. The known dead end is a registry's
  key renamed past the hook.
- While the bump waits, a notice or a finding may still name `sync`, `adopt`, `relink` or `ledger reset`: they wait too.
- After the upgrade, a horizon cannot be set at a commit of the older schema; the refusal names one that passes.
- A never-converged registry: its undecided documents leave the tree for the bump, one refusal each, then come back. A
  document that another file links needs that link taken out too.
- `tessr status` no longer knows the age of a debt older than the move.
- Older than the piece, the same in dev6: on a branch forked before the default branch's horizon, `check --tree HEAD`
  exits 2, E-ENGINE-INTERNAL; merge the default branch. After own15's move, `setup converge` is refused E-ALLOC-ABSENT;
  I ran dev6 on that history and it gives the same refusal, so it does not weigh.

## A small point, not weighed

On a branch that holds the line `drafting`, over a default branch newer than the tool, `tessr draft stop` says
E-DRAFT-FINDINGS, `next: tessr check`, where AC-draft-3b2d9d-2 asks for the upgrade at once. The same with a tree still
at 14. Not silent; I did not run that `tessr check` over the newer default branch.

## Not covered

- caps other than `max_lines`, by hand: dev6 knows no other, so an upgrade from it cannot meet them.
- The editor, which reads with the gate off: a bump that moves the horizon is refused by `check`, not shown there. Read.
- Windows, macOS, a hosted remote, the MCP door; the wide tests, left to GitHub; the foreign sections of main (#394 to
  #396), which I read only as part of the diff.
