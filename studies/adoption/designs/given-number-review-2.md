# Second review of `given-number`: the Ledger just after the merge

Read at `b6af20e8`: the design, the answers, the draft record, criteria 2 to 16 (*C5* is `AC-draft-a47165-5`).
**V**: I ran it with the `tessr` of main, which has none of the design; scripts `round2.sh` and `round2b.sh`, in
`trials/given-number/review/` of the scratchpad. **I**: inferred from the text, or from what I know of GitHub.

**Verdict.** The new design is sound once a number is recorded. Three points block, each settled by sentences and
fixtures. All of the first two sit in the window: it is wider, and more silent, than the first lines say.

## The eight points of the first review

| Point | State | Why |
|---|---|---|
| B1 deleted before the recording | **half** | Refused on a branch (C7). Pushed straight to `main`, it is silent: N2 |
| B2 pull and push | settled | Record 2.2; C6, fourth bullet |
| B3 folder, template, `exclude`, key | **half** | Refused on a branch made after the landing (C7). A branch made before it passes: N1 |
| B4 a new file at the old path | settled | Record 2.3; C5, last bullet, before and after the recording |
| B5 the refused document citing itself | settled, as a stated limit | Record 2.3 and 4; C6, second and last bullets |
| B6 another repository | settled | Record 2.5; C11 |
| B7 `retire` of a wrong number | settled for `--force`; the criterion has a new error, N3 | Record 2.3; C12 |
| B8 a landing before the Ledger | settled | Record 2.5; C13 |

## The points that block

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| N1 | First lines, and record 4.1: a number is lost only if the document leaves `main` "past the check (a forced push, a red check ignored)" | A pull request that adds an `exclude`, or changes the template or the folder, is green. Then `4033-x.md` lands. Then the first is merged on its green. **V, below**: the file is still on `main`, it is no candidate, and `main` has 0 findings. By record 2.2 the tip has no candidate at 4033, so the number is free (I). No force, no red check. The job saves it only if it reads the configuration of the commit it is told, and the record never says which configuration `--at` reads | Say that `--at` reads that commit's configuration. Judge a pushed commit against its first parent, or state this as a third way in the first lines. A C7 bullet with a branch made **before** the landing, and a C15 bullet with the job of C1 run after the change of configuration |
| N2 | Record 2.3, row 3: "`E-ENTRY-UNRECORDED` in every tree"; answers, R1: "it is never silent"; record 4.1: "past its red check" | *Unrecorded* is defined by the tip. When the push that deletes the file is the tip, the tip states 4033 no more, so nothing is unrecorded and the push's own check is green. **V** for today's build, below; the record's definition gives the same (I). A maintainer without a hook who pushes `git rm` or a revert to `main` sees no red, before or after | The same choice as N1: compare with the first parent, or write "a direct push that deletes it is not seen". C7 needs the case `--tree default` after such a push, with the answer chosen |
| N3 | C12: "with the retirement but not the rename, [it exits 1] too" | ADR-5.2: at `retire`, "the file is not touched", and a retired Entry's file at its recorded path is no finding. **V**: exit 0, 0 findings. No sentence of the record changes that | Drop the clause, or add the rule to the record and say what it does to registries without the key |

```
N1  branch cfg, made before the landing, adds exclude = ["40*.md"]      ✓ 0 findings
    text/4033-x.md lands, unrecorded                                    E-ENTRY-UNREGISTERED
    cfg merged on its old green; the file is still on main              ✓ 0 findings   (tip 214bc7237bc1)
N2  text/4033-x.md landed, unrecorded; git rm, pushed to main           ✓ 0 findings   (tip f65d6552bf86)
N3  tessr retire RFC-4303 --force, no rename, committed                 ✓ 0 findings
R1  recorded, reverted with the retirement, tessr sync, landed again    ✓ 0 findings, and brief says: retired
```

## To repair

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| R1 | C5: "Recorded, then deleted, then landed again … it is `RFC-4033`, bound" | A revert of a recorded landing is red, `E-ENTRY-UNBOUND`; the way out its `next:` offers for a withdrawn document is `retire --force`. The proposal landed again under its only number then passes, and stays a Tombstone (V). `tessr ledger restore` is the way back, and nothing names it | One story, "a merge is reverted, then landed again"; a criterion; a message that names the restore |
| R2 | The job: `needs: record`; the record: "runs `tessr adopt --landed`, then the check" | `adopt --landed` exits 1 when two documents share a number, or when its push is refused. The check is then skipped, so the `E-ENTRY-TAKEN` of story 2 is never printed, and `main` is not judged at all while the job is broken (I) | The check runs whatever the recording answered; say so in the record |
| R3 | "With the job … the window is one job's run" | A push made with a run's own token starts no workflow (I), so a project whose robot merges that way has no job run. A cancelled or failed run also waits. The next landing's job does record what is left | Say "until the next job that succeeds"; advise a scheduled or manual start too |
| R4 | `E-ENTRY-UNRECORDED`, `next: tessr sync`, on a branch | A fork's contributor whose `origin` is the fork would write the fork's Ledger, and change nothing upstream (I). In a tree that drafts, `sync` records nothing and prints the validation (V for today's `sync`) | On a branch, first: "its recording is due; run the check again after it"; then who may run `sync`. State what `sync` does here in a tree that drafts |
| R5 | "`RUL-209` stands … and gives the reason, that their delay changes no verdict" | RUL-209.5 gives a second reason, and it fits this job word for word: a workflow on the push to the Default branch is "a new privileged path that writes the Ledger with no review at that moment" | Quote it to the owner beside the choice, and in the record's *Why*, with the answer |
| R6 | C5: after `file_name` or `exclude` changes "so that no file states 4033", a branch that adds `text/4033-other.md` is refused | That file is then no candidate either, and after `tessr registry move` the folder is another: nothing can refuse it | Say that the branch restores the key, and name the file under the new folder |
| R7 | Record 2.3, row 5: `n` free, two candidates of one tree | The merge queue that tests two pull requests as one group rests on this row, and no criterion plays it: C6 has the first landed, C7 has both landed, C9 has `0000` | One bullet: a branch that adds both files is refused at each |

## Checked and found sound
- **Two jobs that race, or one that runs twice**: C5 (both exit 0, one row) and C15 (either order of C1 and C2).
- **A job that races with a maintainer's `tessr sync`**: the same push to one ref, C5.
- **A squash or a rebase merge**: the job reads the pushed tree, never the commits inside; C16.
- **A protected Default branch**: the job pushes no branch; C15 plays a remote that refuses `refs/heads/`. That a run's own
  token may push `refs/tessera/` stays unproved, and the design says so first.
- **No job**: `main` is red until a `tessr sync`, pull requests are not; C4. Stated, with what it risks.
- **A batch of merges in one push**: different numbers are all recorded, one number stated twice is granted to neither; C7.
- **Who does not use it** pays nothing as written; C14 freezes a transcript and a trace.
- Not run again: `sim.py`, and the claims about the clones that the first review checked.
