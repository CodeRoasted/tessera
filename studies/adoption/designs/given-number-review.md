# Review of `given-number`, against what the repository holds

Read at `7452e348`: the design, its draft record, criteria 2 to 14 (named by the last number of their draft ids).
**V**: I ran it, with the `tessr` of main (none of the design is built), in `trials/given-number/review/` of the
scratchpad. **I**: inferred from the text. *Holder* is the design's word for the document that has the number.

**Verdict.** Eight points block. None asks for another design: the landing can still give the number. But the first
lines name one way for a number to reach two documents, a forced push, and there are at least three more: B1, B2, B3.

## Every way one number could name two documents

| Way | What the contract says | Point |
|---|---|---|
| Two open pull requests, one number | stated; red at the second's next check | sound |
| The second merged on a stale green | stated; the id keeps the first | sound, but B5 |
| Forced push of the Default branch, unrecorded | stated as the only loss | R1: it is no short window |
| **A row landed, then deleted, unrecorded** | the number is free, by rule 3 | **B1**, not stated |
| **An ordinary `git pull` and `git push` by a maintainer** | nothing | **B2**, not stated |
| **The folder, the template, `exclude` or the key changes, unrecorded** | nothing | **B3**, not stated |
| **A new file at the path a moved document left** | the recorded row is the landing's path | **B4**, V |
| **The second document renamed, its own text still citing the old id** | the check passes | **B5** |
| A document replaced in place, same path or same row key | stated, as today | sound |
| The Horizon moves past a landing | frees the number, as RUL-159 rules | sound, unsaid |
| A pending row from before the key | criterion 8 | sound, but R7 |
| A fork's own Ledger | criterion 13 | sound, but B8 |

## The points that block

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| B1 | Record 2.2, rule 3: the holder is "the row of the Default branch's tip that states `n`" | The bullet below it: the holder keeps the number when gone, "whether or not the Ledger recorded it". A row landed, deleted, never recorded is at no tip: the next coin takes 1019, no force needed. Criterion 11 deletes only "after the recording" | Leave File registries out (M1), or read their history, or state the case in the first lines and test it |
| B2 | Record 2.2, rule 2, "the oldest first-parent commit"; section 3, "of two landings one is first, for every reader" | V, below: `x` lands; a maintainer who committed `other` locally pulls and pushes, a plain fast-forward. The first-parent order now shows `other` alone first: the holder changes. If `x` had landed and been deleted, no first-parent commit shows it: the number is free. rust-lang/rfcs did this in 9 merges that brought files of `text/`, the last in 2016, python/peps in 5, the last in 2018 | Decide it: for instance, neither file holds a number that the two parents of a merge give to two documents, and what a second parent landed counts as landed. Else state it as a third weakening. A criterion with this fixture in both forms |
| B3 | Record 2.2: "one path-limited `git log`"; criterion 7, last bullet, "above the highest one that ever landed" | ADR-5.2, *Limits*: a number stated only under another storage path or another naming is not found. After a `tessr registry move`, a new `file_name`, a new `exclude` or the key removed, an unrecorded number whose document left is free. No rule of the record gives criterion 7's last bullet | Such a change is refused while a landing is unrecorded, its `next:` `tessr sync`; one criterion for each of the four changes |
| B4 | Record 2.4: the row is "the number, the path and the blob of the landing" | ADR-5.2: an Entry is bound where its recorded locator exists, whatever the content. V, below: a moved document, a new file at its old path, and the new file is the Entry, the real one is told `tessr adopt`. Before the recording the holder is the moved one; after a recording that is not `tessr sync`'s, it is the other. Main does this today; here it fails criterion 5, "changes no verdict", which the design calls fatal | The row records the path at the tip, the moves followed; criterion 5 plays this branch before and after, with `sync` and with another writer |
| B5 | Criterion 6: "After the printed rename to `text/4034-other.md` lands, the check exits 0" | The second document's own text, and files that came with it, cite `RFC-4033` for itself. After the printed `git mv` those lines resolve to the first document, green (I). ADR-34.2.9 calls this "two meanings of one number", and it is defect 1 again, by a `next:` | `E-ENTRY-TAKEN` lists the Citations that came with the file, and its `next:` includes them; the criterion's file cites itself |
| B6 | Record 2.2 and 3: the delay of a recording "changes no verdict"; design: RUL-209, "no change" | V, below: a repository that cites a landed, unrecorded document through a Scope is refused `E-CITE-UNKNOWN`, `never allocated`. Its store holds the tip at depth 1 (ADR-33.2.3), so rule 2 cannot be read there | Say what a foreign judgement reads (for instance: exactly one file of the tip states the number), change ADR-33.2.4, add a criterion. RUL-209.2, the model, is not built |
| B7 | Criterion 12: `tessr retire RFC-4303 --reason "Its number is 4033"` | AC-305, V: refused `E-RETIRE-BOUND`, exit 1, on the branch too, since the Default branch binds it. The refusal offers `--by`, which needs a successor already landed (`E-RETIRE-BY`), or `--force` | Write `--force` in the record, the criterion and the message that leads there |
| B8 | Criterion 13, last bullet: `E-CHECK-LEDGER` "as AC-460 has it" | V, below: the project's own repository meets it. The configuration lands, a contributor's document lands before anybody runs `tessr init` again, and every check exits 2, `a ledger granted it on another remote`, `next:` re-point `origin` to the repository you forked. Here no Ledger ever grants, so the evidence of ADR-2.2 proves nothing | A Registry with the key gives no such evidence: its Ledger is created and the landing recorded; or the check judges with no Ledger. Then say what a fork's own check answers |

Each on a toy with a bare remote, `text/0001-one.md`, `tessr setup declare text --prefix RFC --candidates named`, landed:

```
B2  git log --first-parent, after: git commit (other); git pull; git push     782b5a9..f4b5b47  HEAD -> main
    f4b5b47 Merge branch 'main'   A text/4033-x.md
    514aa23 local other           A text/4033-other.md
    with x landed then deleted: no line for 4033, with --first-parent or without it
B4  tessr adopt text/4033-x.md, landed, then landed as git mv to 4033-y.md; a branch adds a new 4033-x.md
    tessr check --tree HEAD:  E-ENTRY-UNREGISTERED: text/4033-y.md   next: tessr adopt text/4033-y.md --plan
    tessr brief RFC-4033:     "Quite another document" · text/4033-x.md:1-3 · bound
B6  4033-x.md landed in pub, not adopted; in another repository: tessr system fetch; tessr check
    pub::RFC-4033 was never allocated in pub's registry text, in scope pub at d0b0ad57c0d4   exit 1
B8  4033-x.md landed after the configuration, before the second tessr init; tessr check --tree HEAD
    found E-ALLOC-ABSENT … the default branch added RFC-4033 at a0c30fa9771b after declaring the registry   exit 2
```

## To repair

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| R1 | "a landing nobody recorded yet" (first lines) | The chosen story has "nothing to run", and a tree that drafts records nothing (RUL-186). With no other Registry, no landing is ever recorded: the exception is the normal state | Say so in the first lines; the guide asks for a `tessr sync` now and then |
| R2 | "Every command that writes a Ledger first records the landings" | A mint fetches the ledgers, not the Default branch (ADR-26.2.8; `allocator.fetch`). A mint in `adr` would record from an old `main`, perhaps one since forced back, and lose its fast push (ADR-2.2, condition 5) | `tessr sync` alone records, or each writer fetches the branch first; count a mint beside such a Registry in criterion 14 |
| R3 | The table of 2.3 | No line for a branch older than the landing, with no file 4033: pending, or `E-ENTRY-UNBOUND` on every old branch? | A row, and a criterion |
| R4 | "The first landing" | A rebase merge lands each commit. A pull request that adds 4033 and renames it to 4034 is green as a merge, then takes 4033 and is `E-ENTRY-NAME` at 4034 on `main`. jenkins-jep renumbered inside one pull request | Say whether a landing is a commit or a push; a criterion with a rebase merge |
| R5 | `notice[given]`: "which no document holds" | A free number is above the Ledger view, so ADR-26.2.8's fetch may run at each check. It never brings the Default branch, so the sentence can be false | Say that no fetch runs for it; the notice names the commit of `main` it read |
| R6 | "followed since by the moves git proves" | A `relink` line that landed with an edited move is not named, and it comes before those moves (ADR-5.2) | Add it to rule 2 and criterion 5 |
| R7 | `next:` "rename it to the number it was given" | A dead end where the file has that number: 4303 spent by an error (criterion 12), or held by an old pending row (criterion 8). The author obeys, and nothing changes | Second choice in the line: the number is spent, ask for another |
| R8 | The key added to a Registry that counts | Drafts in flight, `RFC-draft-…`: granted, or refused? "Its validation grants it nothing" speaks of stated numbers | One sentence, one criterion |
| R9 | A document landed, reverted, landed again with an edit | RUL-159.4 calls it another document; ADR-5.2 binds it at its recorded path. The verdict may turn on the recording | Decide, and add it to criterion 5 |
| R10 | "Rulings to change" and "No change" | RUL-199.5 and AC-515 refuse the 0 that criterion 9 lets pass; the new RUL-13 speaks only of a name that "states a number", which `0000` does not. Absent from the list: ADR-5.2 (a pending Entry may be relinked; a retired Entry's moved file), ADR-9.2, ADR-33.2.4, AC-460, UGD-15 (`counter_start` is "Required"), UGD-20 (two new codes) | Complete it |
| R11 | "19 are in the projects this piece serves" | Need 2 counts nine projects by their trials' codes. swift-evolution (6) and mastg (1) are not among them, and the report of the first calls its numbers "its own". So 12 of 36 | Correct it, or say why a project that counts would declare the key: the design itself warns against that |
| R12 | "If a wrong number lands … jenkins-jep moved 401 to 234 the same day" | V: `git log --first-parent -- jep/401` is empty. It was corrected before the merge | Remove it; it is R4's example |
| R13 | Criterion 14 | It needs the build before, and two clones that the suite does not hold; all but its last bullet pass on a build that does nothing | A frozen transcript on the fixture; the two clones go to the judge |

## Remarks
- **M1. More than the count asks.** Rows serve slips alone, and wait for `row-number`. Leaving out criterion 11 and rule 3
  removes B1 and keeps eight of the nine projects.
- **M2.** Local mode is not mentioned: there `main` moves with no push. One sentence.
- **M3.** A purge writes a floor (ADR-13.2). In a Registry with blocks, free numbers stand below it. Say which wins.
- **M4.** Criterion 9's last bullet and criterion 13's last repeat AC-515 and AC-460. They are guards, not proofs.

## Checked and found sound
- The model: no grant before the landing removes the pending row behind defect 1. ADR-14 is kept: CI writes nothing.
- The refused mint, the `next:` with two choices, the refused Citation: each has an exact line and a fixture. AC-2 is
  named for the new notice.
- The three designs differ. Design 1 has none of B1 to B3, and the design says what stands if RUL-3 stays.
- No new question, no required key, no read for who does not use it, as written.
- Claims against the clones: rust-rfcs 2071, go-proposals 25530 and 55022, ms-terminal 2046 and ember-rfcs 46 are each two
  files, in history; slips' `GEEQ` and `ZENO` both state 1019; 5 files landed as `0000` in rust-rfcs since 2024. Against
  the reports: 247 of 290, 155 of 216, 47 places in k8s-keps. Not run again: `sim.py`, the times.
