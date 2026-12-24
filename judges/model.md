# The model of number grants, at the contract of the ledger's trust

Branch `epic/numbers--trust-model`, folder `models/` (three modules, `run.py`, `README.md`). Contract read: `5bd4c23b`.
`5349298e`, its head at the end, changes only printed lines in the ADRs. TLC 1.7.4 only, sha256 936a2620...; 1.8.0 was not run.
All runs here: one worker, the machine loaded by others. Seconds are indicative. "Not run" and "no end" are not passes.

## 1. What the contract changed since ae6a6f1

ADR-2.2
- The mark is on the disk, with fsync, before the command that moved it answers. (Was an unstated assumption.)
- An absent ref prints no push any more. A person puts it back at a terminal (`setup converge`, `draft stop`); `--plan` in
  each clone shows what each saw, and the greatest number is the one to put back. No typed form.
- A reset of a deleted Ledger writes only with a `--floor` above every other witness.
- After a purge or a clear, the undoing push stays printed, with no question.
- A clone switched to Local mode fetches the remote's own head, and does not put its mark back.
- Starting: a shallow clone is refused before anybody is asked.
- Every grant, not only a first push, is compared with the Default branch on its read-back.
- Only the adoption of the greatest landed number, in the file that states it, passes the landed-number refusal. A refused
  number goes to the landed document by `relink --now`.
- New rule: a grant counts from the greatest of the Ledger's counter, the floor and the clear's counter; it passes over `reused`.
- New rule: a place holds one Entry (path, row key), compared at each attempt; retired and removed keep it, released does not.
- A `map` line is a draft's by the title or the place its number was given under, now or earlier. Two numbers for one id: a choice.
- A `map` line whose number landed in another document is no draft's.
ADR-13: the reset commit carries the maps of all it joins; a reset may stand below a floor.
ADR-34: a drafted adoption is read by its line, never as the Entry that holds its place; undo of a purge needs no question.
ADR-26: the relink is printed alone only for the recorded title in the clone that gave the number.
ADR-2.4: the limits are listed again, with a late word, a stale printed push, an older tessr, Local mode, shared ids, relinks.

## 2. Every run

| File | Expected | Ended in | Distinct states | Seconds |
|---|---|---|---:|---:|
| number-drafts/broken-earlier-states | a violation of OneNumber | a violation of OneNumber | 14686 | 13 |
| number-drafts/broken-earlier-states, its control | no error | no error | 75381 | 29 |
| number-drafts/broken-first-attempt | a violation of OnePlace | a violation of OnePlace | 6292 | 4 |
| number-drafts/broken-first-attempt, its control | no error | no error | 42576 | 13 |
| number-drafts/broken-id-alone | a violation of OneDocument | a violation of OneDocument | 2850 | 3 |
| number-drafts/broken-id-alone, its control | no error | no error | 75381 | 15 |
| number-drafts/broken-merged-past | a violation of OneDocument | a violation of OneDocument | 2850 | 4 |
| number-drafts/broken-merged-past, its control | no error | no error | 75381 | 19 |
| number-drafts/broken-moved-draft | a violation of OneDocument | a violation of OneDocument | 6225 | 5 |
| number-drafts/broken-moved-draft, its control | no error | no error | 42576 | 11 |
| number-drafts/broken-relink-alone | a violation of OneDocument | a violation of OneDocument | 3008 | 4 |
| number-drafts/broken-relink-alone, its control | no error | no error | 75381 | 13 |
| number-drafts/broken-retired-place | a violation of OnePlace | a violation of OnePlace | 16250 | 5 |
| number-drafts/broken-retired-place, its control | no error | no error | 195468 | 27 |
| number-drafts/broken-titles-not-places | a violation of OnePlace | a violation of OnePlace | 6774 | 5 |
| number-drafts/broken-titles-not-places, its control | no error | no error | 42576 | 10 |
| number-drafts/broken-two-numbers | a violation of RightCite | a violation of RightCite | 15151 | 5 |
| number-drafts/broken-two-numbers, its control | no error | no error | 75381 | 14 |
| number-drafts/pass-files | no error | no error | 157622 | 32 |
| number-drafts/pass-files-retitled | no error | no error | 968043 | 103 |
| number-drafts/pass-rows | no error | no error | 139307 | 26 |
| number-drafts/pass-rows-retitled | no error | no error | 586971 | 98 |
| number-drafts/pass-three-clones | no error | no error | 196361 | 38 |
| number-drafts/trace-branch-behind | a violation of OneNumber | a violation of OneNumber | 14683 | 6 |
| number-drafts/trace-cited-draft | a violation of RightCite | a violation of RightCite | 2849 | 4 |
| number-drafts/trace-one-path | a violation of OneDocument | a violation of OneDocument | 2455 | 4 |
| number-drafts/trace-one-place | a violation of OneDocument | a violation of OneDocument | 683 | 4 |
| number-drafts/trace-one-title | a violation of OneDocument | a violation of OneDocument | 3101 | 3 |
| number-drafts/trace-reach | a violation of NeverTwoLines | a violation of NeverTwoLines | 7179 | 4 |
| number-drafts/trace-reach-kept | a violation of NeverKept | a violation of NeverKept | 2682 | 4 |
| number-drafts/trace-relink-one-title | a violation of OneDocument | a violation of OneDocument | 2593 | 3 |
| number-drafts/trace-unread-title | a violation of OneDocument | a violation of OneDocument | 3157 | 3 |
| number-drafts/trace-wrong-relink | a violation of OneDocument | a violation of OneDocument | 2624 | 4 |
| number-grants/broken-back-not-compared | a violation of Landed | a violation of Landed | 507 | 4 |
| number-grants/broken-back-not-compared, its control | no error | no error | 2140 | 5 |
| number-grants/broken-first-behind-mark | a violation of Seen | a violation of Seen | 515 | 4 |
| number-grants/broken-first-behind-mark, its control | no error | no error | 14843 | 8 |
| number-grants/broken-force | a violation of Once | a violation of Once | 30 | 3 |
| number-grants/broken-force, its control | no error | no error | 97 | 3 |
| number-grants/broken-identity-only | a violation of TrueLoss | a violation of TrueLoss | 36 | 2 |
| number-grants/broken-identity-only, its control | no error | no error | 97 | 4 |
| number-grants/broken-landed-not-read | a violation of Landed | a violation of Landed | 514 | 3 |
| number-grants/broken-landed-not-read, its control | no error | no error | 2140 | 5 |
| number-grants/broken-landed-stops-no-start | a violation of Shown | a violation of Shown | 17680 | 8 |
| number-grants/broken-landed-stops-no-start, its control | no error | no error | 62326 | 14 |
| number-grants/broken-last-row | a violation of Told | a violation of Told | 798587 | 106 |
| number-grants/broken-last-row, its control | no error | no end in time **WRONG** | 983250 | 150 |
| number-grants/broken-late-request | a violation of Reported | a violation of Reported | 25 | 2 |
| number-grants/broken-late-request, its control | no error | no error | 952 | 3 |
| number-grants/broken-map-not-read | a violation of DraftOnce | a violation of DraftOnce | 71 | 2 |
| number-grants/broken-map-not-read, its control | no error | no error | 1635 | 4 |
| number-grants/broken-map-whatever-landed | a violation of Landed | a violation of Landed | 193 | 2 |
| number-grants/broken-map-whatever-landed, its control | no error | no error | 10936 | 6 |
| number-grants/broken-mark-lost | a violation of Seen | a violation of Seen | 2124 | 3 |
| number-grants/broken-mark-lost, its control | no error | no error | 94931 | 14 |
| number-grants/broken-mark-not-checked | a violation of Seen | a violation of Seen | 286 | 3 |
| number-grants/broken-mark-not-checked, its control | no error | no error | 14843 | 4 |
| number-grants/broken-new-ledger-floor | a violation of Told | a violation of Told | 6411 | 5 |
| number-grants/broken-new-ledger-floor, its control | no error | no error | 28724 | 8 |
| number-grants/pass-start | no error | no error | 25567 | 7 |
| number-grants/spare-fetch-compare | no error | no error | 60532 | 15 |
| number-grants/broken-no-nonce | a violation of Once | a violation of Once | 52 | 2 |
| number-grants/broken-no-nonce, its control | no error | no error | 97 | 2 |
| number-grants/broken-no-read-back | a violation of Reported | a violation of Reported | 12 | 2 |
| number-grants/broken-no-read-back, its control | no error | no error | 97 | 3 |
| number-grants/broken-no-word | a violation of Told | a violation of Told | 7084 | 4 |
| number-grants/broken-no-word, its control | no error | no error | 15993 | 6 |
| number-grants/broken-own-counter | a violation of Told | a violation of Told | 10149 | 5 |
| number-grants/broken-own-counter, its control | no error | no error | 28724 | 9 |
| number-grants/broken-plain-push | a violation of Told | a violation of Told | 3268 | 4 |
| number-grants/broken-plain-push, its control | no error | no error | 15993 | 7 |
| number-grants/broken-relink-takes | a violation of LandedRow | a violation of LandedRow | 2369 | 4 |
| number-grants/broken-relink-takes, its control | no error | no error | 17790 | 9 |
| number-grants/broken-reset-by-force | a violation of Once | a violation of Once | 948 | 4 |
| number-grants/broken-reset-by-force, its control | no error | no error | 5948 | 5 |
| number-grants/broken-reset-drops-maps | a violation of DraftOnce | a violation of DraftOnce | 1686 | 4 |
| number-grants/broken-reset-drops-maps, its control | no error | no error | 9626 | 6 |
| number-grants/broken-reset-forgets | a violation of Seen | a violation of Seen | 7713 | 8 |
| number-grants/broken-reset-forgets, its control | no error | no error | 96444 | 21 |
| number-grants/broken-reset-frees | a violation of Once | a violation of Once | 816 | 3 |
| number-grants/broken-reset-frees, its control | no error | no error | 5948 | 4 |
| number-grants/broken-reset-no-number | a violation of Told | a violation of Told | 67724 | 12 |
| number-grants/broken-reset-no-number, its control | no error | no error | 94880 | 17 |
| number-grants/pass-end | no error | no error | 144421 | 34 |
| number-grants/pass-floor-read | no error | no end in time **WRONG** | 414111 | 70 |
| number-grants/pass-hand | no error | no error | 199402 | 37 |
| number-grants/pass-joined-reset | no error | no error | 202788 | 34 |
| number-grants/pass-reset | no error | no error | 241357 | 33 |
| number-grants/pass-rewind | no error | no end in time **WRONG** | 813640 | 70 |
| number-grants/pass-shown | no error | no error | 62326 | 15 |
| number-grants/trace-draft-again | a violation of DraftTold | a violation of DraftTold | 2057 | 7 |
| number-grants/trace-floor-in-flight | a violation of Told | a violation of Told | 28331 | 15 |
| number-grants/trace-joined-reset | a violation of SeenWon | a violation of SeenWon | 36160 | 17 |
| number-grants/trace-kept | a violation of Kept | a violation of Kept | 33 | 3 |
| number-grants/trace-late-put-back | a violation of Told | a violation of Told | 32060 | 8 |
| number-grants/trace-late-reset | a violation of Told | a violation of Told | 32321 | 8 |
| number-grants/trace-late-start | a violation of Told | a violation of Told | 1549 | 6 |
| number-grants/trace-low-reset | a violation of Told | a violation of Told | 167396 | 25 |
| number-grants/trace-older-tessr | a violation of Told | a violation of Told | 12280 | 9 |
| number-grants/trace-reach | a violation of NeverTwoClones | a violation of NeverTwoClones | 74 | 3 |
| number-grants/trace-reach-relink | a violation of NeverRelinked | a violation of NeverRelinked | 347 | 5 |
| number-grants/trace-reach-undone | a violation of NeverPassedOver | a violation of NeverPassedOver | 1869 | 4 |
| number-grants/trace-rebuilt-marks | a violation of Seen | a violation of Seen | 388 | 4 |
| number-grants/trace-rewind | a violation of Told | a violation of Told | 433 | 3 |
| number-grants/trace-stale-put-back | a violation of Told | a violation of Told | 9996 | 9 |
| number-grants/trace-whole-copy | a violation of ToldAfterLanding | a violation of ToldAfterLanding | 853 | 4 |
| number-grants/trace-wrong-put-back | a violation of Told | a violation of Told | 9303 | 9 |
| number-grants/trace-wrong-start | a violation of Told | a violation of Told | 1112 | 5 |
| number-homes/broken-new-ledger-floor | a violation of Told | a violation of Told | 140 | 2 |
| number-homes/broken-new-ledger-floor, its control | no error | no error | 435 | 3 |
| number-homes/broken-no-word | a violation of Told | a violation of Told | 65 | 3 |
| number-homes/broken-no-word, its control | no error | no error | 95 | 2 |
| number-homes/broken-own-mark | a violation of Told | a violation of Told | 137 | 2 |
| number-homes/broken-own-mark, its control | no error | no error | 95 | 3 |
| number-homes/broken-replaced | a violation of Whole | a violation of Whole | 73 | 2 |
| number-homes/broken-replaced, its control | no error | no error | 198 | 3 |
| number-homes/pass-floor-published | no error | no error | 716 | 3 |
| number-homes/pass-fork | no error | no error | 33792 | 11 |
| number-homes/pass-local | no error | no error | 7895 | 6 |
| number-homes/trace-floor-stays | a violation of Told | a violation of Told | 94 | 3 |
| number-homes/trace-fork-word | a violation of Told | a violation of Told | 83 | 3 |
| number-homes/trace-local-clones | a violation of Told | a violation of Told | 42 | 3 |
| number-homes/trace-mirror | a violation of Told | a violation of Told | 70 | 2 |
| number-homes/trace-published-again | a violation of Told | a violation of Told | 116 | 2 |
| number-homes/trace-reach | a violation of NeverPublished | a violation of NeverPublished | 27 | 2 |
| number-homes/trace-switched | a violation of Told | a violation of Told | 104 | 3 |

Not run under the final model: `pass-mint`, `pass-three`, `pass-drafts`, `pass-reset-longer`, `pass-delete` of number-grants, and
any above marked "no end in time" (stopped at 70 s or 150 s with no violation found so far). `trace-floor-unread` ran in full on the
module two edits earlier (3,317,216 states, 560 s, violation of Told); the edits since touch starts and resets, which it does not use.

## 3. The other team's NumberEndings (49d3e49b), with the contract's counter rule put in a scratch copy

Eight gaps, 300 s each. Before: all eight broke. After the patch: `late` passes (35,021 states). `mark` found nothing in 3.46 M
states and did not end. `reset`, `clear`, `publish`, `branch`, `overtaken` and `forget` still break. `reset` and `clear` now break for
one reason, the one of trace-floor-in-flight: a mint built before the purge lands after the undo.

## 4. Traces with every rule kept that the contract does not state

1. Purge undone (`trace-floor-unread`, `trace-floor-in-flight`). c1 is given 1 and 2 and goes idle. c2 is given 3. The Ledger is
   purged (floor 3). c3, which saw up to 2, undoes the purge by the printed push. c1 pushes first on the head it holds, which is the
   remote's head again, and is given 3. It never read the floor. Tried repair: compare the number with the floor on the read-back.
2. Reset joins two histories (`trace-joined-reset`). A rewind; two mints land number 1, one on each history, neither read back yet.
   A reset joins both. Each mint finds its commit under the head and reports 1. Tried repair: compare with the joined grants (passes).
3. Published again (`trace-published-again`). c1 leaves Local mode and publishes. c2 mints. The remote's Ledger is deleted. c1 still
   holds its own ref, "waits", publishes it with no question, and the next mint repeats c2's number.
4. Floor not published (`trace-floor-stays`). In Local mode 1 is given and the Ledger purged. A remote is declared. The Registry starts
   there, with no floor, and gives 1. Tried repair: publish the floor (passes).
5. Reset with too low a `--floor` (`trace-low-reset`), and such a reset held up on the way (`trace-late-reset`).
6. Colliding ids: a Citation of a draft that is on another branch is rewritten to the other document's number (`trace-cited-draft`).
   A grant whose title no commit states is taken by the second document (`trace-unread-title`); no way to reach that state is known.

## 5. Two histories in one clone (the coordinator's second question)

Not modelled: it needs git's own fetch and a view apart from the mark. Inferred: "newest" has no meaning between two histories. Taking
the greater counter repeats no number of either, but drops the rows of the other. Taking the lower one repeats numbers. A reset that
joins both, with a floor, is the way that keeps both.

## 6. A rule no broken configuration needs

The refusal at the fetch when a number landed above the counter (`spare-fetch-compare`): with it dropped, the read-back still holds
Reported, Exact, Seen and Landed. It saves a push and a burned number.
