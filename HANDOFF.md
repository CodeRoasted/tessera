# Hand-off of piece 6b: a reset that releases numbers in use

Not to be landed: delete this file from the ready branch. 2026-12-23, 21:25 UTC.

**State.** Contract on this branch at `66b37595` (AC-draft-63bdd2-5, ADR-13.2, UGD-18): its one rule is accepted, three findings are left, below. Tests on
`epic/numbers--reset-tests` at `8bf3fd69`: `tests/recovery/test_reset_landings.py`, 35 cases, 26 red on the build of piece 6. No code. It stands on piece 6.

**The loss.** `tessr ledger reset` judges by the clone's last fetch and by the names that today's template numbers. Run with the real tessr: a clone that has not
fetched since the team changed a prefix and synced releases both live numbers, exit 0, for good; so does any clone after a new `file_name`, for files whose move
no sync recorded, for a document that has not landed yet, and for a registry kept in one file whose prefix changed.

**A question for the judge.** A reviewer's run released both numbers after a prefix change that no sync had recorded; the tests find `kept 2` there. Not explained.

**What the last review asks**, in its own words ("run": on the code of 66b37595; the rest by reading):

1. (run) A number given once is released as "granted twice" when only one of two joined histories recorded a relink, `tessr sync` having deleted the `relink` line.
   ADR-13.2, replace the bullet "Two histories are compared at those places…" with: "**Two histories are compared by the grant first.** Where a Ledger commit
   that both hold already records the number, it was given once. The row is read at whichever of the two places the commit read holds. Where it holds both or
   neither, the row is read at the place recorded by the history that changed the locator since that shared commit, and only where both changed it, to two
   places, is the number released. With no such commit, the two rows agree only where they are recorded at one place, or where an exact move leads from one to
   the other. A `relink` line proves nothing there, since it names an id and not a document." Criterion: "Where one history recorded a `relink` of `DEC-2` whose
   line `tessr sync` then deleted, and the other left it unrecorded, `DEC-2` is `kept` at its new place."
2. The walk back through declarations stops at the Horizon (ADR-6.2) and at a schema bump (ADR-1.2), and a number in use is released there.
   ADR-13.2, after "How a place is read": "The declarations read are those from the start in force on (ADR-6.2), the one at the start included, that this build
   reads (ADR-1.2). A name that only an older one numbered is released, and this is the limit of the rule: the plan gives it the reason `unnumbered by any
   declaration this reset reads`, wherever the walk met such an end, and its `step:` says how to keep the number: `to keep <id>, before the apply: rename the
   file to a name the configuration numbers, land it, then plan again`." The purpose sentence, after "(RUL-53)": ", or only a declaration that this build no
   longer reads numbered its name". UGD-18.2, end of the new paragraph: "Tessera cannot read a configuration from before your Horizon, or of an older schema.
   The plan says so beside each number it would release for that reason: rename the file first, and the number is kept." Criterion: "With the earlier
   `file_name` behind the Horizon, or in a configuration of another schema, `DEC-3` is listed with that reason and that `step:`. Once the file is renamed and
   landed, the plan prints `kept 3`."
3. "Whose template numbers it" can stop at the wrong declaration (`10-tips-3.md` given DEC-3 under `{title}-{n}.md`, read as 10 by `{n}-{title}.md`), and leaves
   out a change of storage kind. ADR-13.2: "by the declaration in the commit read, else by the newest earlier one of that history, of either storage kind, under
   which the place states that Entry's own number". The purpose sentence: "unless the document does not state that number".

**Next:** the designer applies these, the tester adds their cases, then a builder, then a judge.
