# Hand-off: a ref that holds another registry's Ledger (item 2 of piece 6)

Not to be landed: delete this file from the ready branch. 2026-12-23, 22:35 UTC. The rest of piece 6 lands without it.

**State.** Code and tests are in this branch's history (e77e9ea2, c28a4f08, 3d80cb49, 953ba2a4; tests/recovery/test_reset_wrong_ref.py, test_reset_other_registry.py),
on top of the other items. The judge refused it; the contract was rewritten (3890dc16, 0ade07ca) and its review asks five changes, below. No code follows the new text.
The judge's report, red tests and his gaps in the tests: branch epic/numbers--audits-judge (test_reset_wrong_ref_fresh_clone.py, test_undeclared_wrong_ref.py; green: _history.py).

**The loss.** `adr`'s Ledger is pushed by mistake to the ref of `lexicon`. A clone that never saw the lost Ledger is told to reset it; the plan warns of nothing; the next
mint gives WORD-1 again. (Run at 953ba2a4. Before this work that reset was refused; the judge did not run that.) On main the printed reset is refused, and a fresh clone is told to rename the sound registry.
And (run) with an undeclared ref, `mint adr` is refused with a `next:` that retires live decisions, on the build and on main.

**What works:** in the clone that saw the Ledger, skipping the foreign commits loses no row and lowers no counter (two refs swapped, Local mode, retired rows).
**Not caught by any test:** `own_commits` filtering nothing; `own_chain` stopping at the foreign parent; a fetch marking a foreign head; a reset reading a foreign mark; a clear counting a foreign head.

**What the last review asks** (by reading, nothing run), its own words:
1. A reset ref is not enough to let a fresh clone reset: it records its own day. ADR-34.2.5: "no other parent, no reset ref and no mark of this clone" becomes "no other parent and no mark of this clone"; after "holds for the prefix": ", and the counter of the last reset ref, which says nothing of what was given after it". Criterion: "Where the clone holds a mark or an `--include`"; "With a reset ref at counter 3 and `NOTE-4` given since, a fresh clone is refused too."
2. Where `adr` has no ref, "join what it holds" can bring an old copy back as the Ledger. A fourth bullet: "`adr` has no ref: the copy may be older than what was lost, and nothing here shows it. The message names its last number, and the `next:` is `join what it holds, above every number that was given: tessr ledger reset adr --plan --include <head> --floor <a number above the last one given>`." Criterion: remove ", or no ref," from the "another history" clause; "With no ref of `adr`, the line also holds `--floor <a number above the last one given>`, and no output holds a push of `<head>`."
3. In a clone that saw the lost Ledger, the refusal for an undeclared key leads nowhere (its mark speaks first). After "is refused by every command that converges, `E-ALLOC-REGRESSION` at that ref": ", in a clone whose mark names that Registry's own Ledger too, in place of the mark's refusal". Criterion: "in a fresh clone, and in the one that minted `NOTE-1`, exits 1".
4. A shallow clone is told to declare a Registry that never existed. Instead: "is refused `E-RESOLVE-SHALLOW` at that ref, its `next:` `git fetch --unshallow`, and prints none of these lines". Criterion: "the command exits 2 with `E-RESOLVE-SHALLOW` at `refs/tessera/alloc/ghost` and `next: git fetch --unshallow`. Once that has run, it answers as a full clone."
5. The two-clause `next:` of `E-RESET-INCLUDE` needs its row in ADR-26.2.24.7 and its name in AC-39: "| `E-RESET-INCLUDE`, in a clone that never saw the Ledger | the plan in a clone that saw it, the plan with `--floor` | whether a clone still holds the Ledger is the team's knowledge, and a wrong answer gives a number twice |".
Not blocking: "A `--floor` below any number that the message names is refused `E-CLI-USAGE`."; "if clones saw this ledger, run it in the one that saw the greatest number".
