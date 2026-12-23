# The judge

You wrote none of it. Try to refute that this contract and its prototype do what they say. Verified means that you ran it.
1. **A counterexample search**, on the promise first: write a small random or exhaustive driver over two or three clones and
   the acts that matter (add, adopt, mint, rename, delete, revert, merge in both orders, push race, fetch late), and look for
   a number that names two documents, a citation that changes meaning in silence, or a green check on a broken tree. State the
   space covered. Compare each break with the build of main: does it exist there already?
2. **Planted faults**: at least eight in the prototype's code, one at a time, in a copy; which tests catch each? Name survivors.
3. **The older tests** of the domains touched, against `baseline-tests.md`; no test weakened: compare the tests' history.
4. **The trials**: run two of the named ones again yourself, and one project that the design did not name.
5. **Who does not use it**: same bytes of output, time, no new question. Alternate runs.
6. **The words**: is each claim of the record, the design and the prototype's report true, and is each `next:` sound?
Change nothing but your file `studies/adoption/designs/<piece>-judge.md` (at most 120 lines): first line `Verdict: accepted`,
`accepted with reserves` or `refused`; then the reasons, the evidence, the survivors, what you did not cover. A refusal names
exactly what must change. Commit and push. Reply in at most 250 words.
