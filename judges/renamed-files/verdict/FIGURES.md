# The figures of the verdict on heph/dated-places 43a9f115: refused for one defect (D1)

Copied by the lead from the judge's reply; `REPORT.md` holds the defects.

- Generated search: 192 histories (seeds from 7200000, 7300000, 7500000), 4,691 verdicts; landings: fast-forward 100, rebase 97, squash 88, cherry-pick 88, protected 82, merge 81. One failure, of the instrument itself, repaired. In process: 2.27 million lookups and 113,650 drawn Ledgers against the model, no difference.
- Faults: 27 planted, 25 run against the piece's tests, 22 caught. Not caught: the Ledger ordered by the shortest path; a missing Ledger commit passed over; the first of several equal texts taken (no effect seen). Not finished: `place-before-text`, `former-ignored`.
- Older tests, GitHub run 51407786276: 9,879 passed, 2 failed, both the tests' own fault.
- Cost, medians under a reserved machine, build then main 0e2b4969: this repository, `check` 4,608 and 4,750 ms, `--changed` 698 and 703, a commit 751 and 700 (within the spread); 1,000 old entries of which 300 edited, `check` 679 and 588 ms, a commit 406 and 408.
- Not drawn: Ledger resets, a Ledger begun again, subfolders, title templates, `enforce = "all"`; Windows, macOS. `again.sh` has not completed a run.
