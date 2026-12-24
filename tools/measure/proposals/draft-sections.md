# Proposal: a citation of a draft's section keeps its section

Reviewed on 2026-12-23: agrees but for changes, made here. The changed text was not built or run again.

A proposal. It is no entry of a registry, and nothing of it is built.
Everything marked *measured* was run on 2026-12-23 at main 9d125bac, or on a throwaway prototype of the rule in a
private copy of that tree. The prototype is kept as a patch, for evidence and not to be merged, on `epic/proof`:
`tools/measure/proposals/draft-sections-prototype.patch`. The rest is read in the code, or argued.

**Condition before any build:** the twin lines of section 1 are repaired first. They are defect 8 of `EPIC.md`, run again
by the lead on main; `epic/proof--twin-lines` is where their red tests are written. Until then this rule would make
`tessr fix` damage right citations of drafts too.

## 1. The problem

1. On a branch, `tessr mint specs "New" --provisional`; write `## 1. Errors` in the draft.
2. Write "Logging follows `<draft>.1`." in `notes.md`; commit.
3. Insert `## 1. Limits` before it, so that Errors becomes `## 2. Errors`; commit. The hook passes.
4. `tessr check`: 0 findings. `tessr fix`: 0 rewritten.
5. `tessr sync` (or `tessr draft stop`) writes `SPC-2.1`; commit; `tessr check --tree HEAD`: 0 findings.

The line meant Errors and now names Limits. With a final id, step 3 is refused `E-CITE-STALE` and `tessr fix` writes
`.2`. After step 5 nothing can find it: the validation rewrote the line, and a rewritten line means what it names
where it was rewritten (RUL-27).

What the build does today, *measured*, one throwaway repository each:

| Variant | Today | With the rule of section 3 |
|---|---|---|
| numbered label; list position in the Default form; a draft that is a heading row of a file | wrong section, green | refused at the commit, `fix` repairs it |
| inserted in the next commit; two commits later; not committed | wrong, green | refused at the commit, at `check`, at the validation |
| `--provisional` with `sync`; the line `drafting` with `draft stop` | wrong, green | refused at both |
| the insertion amended into the citing commit | wrong, green | refused at the amend |
| the branch rebased on main, the hook skipped | wrong, green | refused at `check` |
| two branches, one cites and one inserts, merged before the validation | wrong, green | refused by the next `check`, commit or validation, not by the merge |
| **two branches, the inserting one validated first, then merged** | `tessr fix` itself writes the wrong section, green | refused `E-CITE-IDENTITY`; `fix` leaves the line |
| **a cited section deleted from the draft** | the commit hook passes; `check` refuses it later, and says that the line "is not committed yet" | refused at the commit |
| **a drafted adoption `SPC-8`, its cited section moved and its text edited, both in one commit** | `draft stop --plan` and `draft stop` pass, the Ledger is written, the hook passes its commit, and `check --tree HEAD` is red | refused at the commit and at the plan |
| **a cited section renamed in place, its text kept, on the branch validated first, then merged** (run by the reviewer) | `tessr fix` writes the right section | the prototype refuses `E-CITE-IDENTITY`, wrongly; the rule as amended in section 3 follows the rename |
| cited and renumbered with no commit between | wrong, green | **the same** |
| both commits squashed before any check saw them apart | wrong, green | **the same** |
| the citing branch rebased, cherry-picked or squash-merged onto the inserted section | wrong, green | **the same** |

**One more, and it is of every id.** Two lines of one file differ only by the section they cite, "See `X.1` for it." and
"See `X.2` for it.", and a section is inserted before both. `tessr fix` writes `.2` and `.3`, which is right. The commit is
then refused: the new first line equals the old second line, so git's blame gives it that line's commit, where `.2` was
Limits. The refusal says `next: tessr fix`, and `fix` then writes `.3` in both lines: **a wrong section, written by
`fix`, on a line that was right.** *Measured* today with a final id, and with the prototype for a draft. The rule brings
this defect to drafts. It is repaired before this rule is built (section 7, point 1).

The rows in bold on the left are new facts. The third of them, the drafted adoption, breaks AC-476 as it stands: a plan that prints is not
followed by a tree that passes.

The last three rows are not of drafts. A final id behaves the same, *measured* for the first and for the rebase: a
line means what its Address holds in the commit that introduced it, and git holds no earlier commit there. UGD-8.3.2.2
states it for a squash merge, a cherry-pick and a rebase.

## 2. The ways to refuse it

### A. Judge a draft's citation as a final id's is, from the branch's own history

The draft is read as a bound entry whose file is the draft's. The judge that exists does the rest: blame gives the
commit of the citing line, the draft's file is followed from there, one step at a time.

- **Refuses** in the working tree, at the commit hook, at `draft stop` and its plan (`E-DRAFT-FINDINGS`), and at `sync`.
- **`next:`** `tessr fix` when the section is followed (`E-CITE-STALE`); else `if the section moved: tessr fix renumber
  --plan <draft>.1=<its new address>; if it is the same section renamed: tessr fix confirm --plan <draft>.1`.
- **Wrong when it passes?** Only where a final id's is: the last three rows of section 1, and two sections that swap
  under one title. **Wrong when it refuses?** Yes: the twin lines of section 1, where its `fix` is wrong too. And a
  section retitled and rewritten in one commit is refused though it is the same: the author answers once, with `fix
  confirm`.
- **Rebase**: the rebased commits are read; caught. **Squash**: caught only before it. **Shallow clone**: refused,
  exit 2 (`E-CHECK-SHALLOW`, or `E-RESOLVE-SHALLOW` from `sync`), never guessed. **Uncommitted line**: means what it names
  now. **Merge**: the line keeps the commit of its branch; caught after the merge.

### B. Judge only at the validation, in one step from the commit that introduced each citing line

For each citing line, compare the section in its introducing commit with the draft now. Nothing in between is read.

- **Refuses** at `draft stop`, its plan, and `sync` only. **`next:`** `tessr fix`, or the choice above.
- **Wrong when it passes?** As A. It also loses more: between the insertion and the validation nothing speaks, so a
  squash of a branch whose hook was silent hides everything. **Wrong when it refuses?** More often than A. A section
  whose text was edited in one commit and that moved in a later one is not followed in one step, and a draft's text is
  edited all the time.
- **Rebase, shallow clone, uncommitted line, merge**: as A. **Squash**: worse than A, since no commit was refused before.
- **Its refusal leads nowhere.** `E-DRAFT-FINDINGS` says `next: tessr check` (AC-476), and `check` would show nothing.

### C. Refuse a renumbering inside a cited draft unless `tessr fix renumber` ran

The hook compares the staged draft with `HEAD`'s: an Address that some file cites and whose title changed is refused
until the Moves file holds its line.

- **Refuses** at the hook only. **`next:`** `tessr fix renumber --plan <draft>.1=<its new address>`.
- **Wrong when it passes?** Yes: a commit made without the hook, a rebase, and a merge of a citing branch with a
  renumbering one, where neither side holds both. **Wrong when it refuses?** Yes: a citing line written after the
  renumbering, in the same commit, is right and is refused.
- **Rebase, squash**: git runs no hook on a picked commit; missed. **Shallow clone**: works. **Uncommitted line**: cannot
  tell it from an old one. **Merge**: missed.
- It needs a second rule beside the identity rule, and `fix renumber` today refuses where no citation is refused.

### D. Write down what each citation of a draft means when it is written

A line of the Moves file for each cited section of a draft: its Address, title and body.

- **Refuses** wherever the Moves file is read, with A's `next:`. **Wrong when it passes?** It alone survives a squash, a
  cherry-pick and a shallow clone. **Wrong when it refuses?** A line re-affirmed by hand keeps its old record.
- **Rebase, squash, shallow clone**: caught. **Uncommitted line**: only once some command wrote its record. **Merge**: the
  Moves file joins by union, and two branches can record two meanings for one Address.
- It changes the ground of the identity rule for drafts alone (RUL-26 reads git), and every citation then needs a
  command, which a citation never did.

## 3. The choice: A, with two additions

**A citation of a draft's section is judged as the citation of a final id is, in the working tree, in the staged tree
and before any grant.** Two additions close what A alone leaves open:

1. **`tessr sync` refuses too**, outside a drafting tree, before its first write, where a citation of a draft it would
   grant is stale or broken. `sync` judges nothing first today, and it is the command that destroys the evidence.
2. **The rewrite of a granted Provisional id keeps the section, not the number.** `<draft>.1` becomes `SPC-2.1` only where
   the section there is the one that `<draft>.1` held in the commit that introduced the line, followed as UGD-8.3 says, or
   has its title. Else it is `E-CITE-IDENTITY`, and `fix` and `sync` leave it. Without this, `fix` writes the wrong section
   after a merge. It holds for an id with one number: where the `map` holds two for it, `contract/ledger-trust-2` (at
   bfe94e83) already offers a choice and rewrites nothing.

The prototype compares titles alone in the second addition and follows nothing, so it refuses a section renamed in place
before the grant. Following it across the grant is not built, and its cost is not known. If it is too dear, the title test
stays, and that false refusal is stated as a cost and as a bullet of the criterion.

Why this one is the smallest:

- It adds no code of error, no file, no line grammar and no command. The proofs, the `next:` lines, the Moves lines and
  `fix`, `fix renumber` and `fix confirm` exist, and work on a draft's Address once the judge speaks (*measured*).
- It removes an exception. ADR-34.2.11.1 is titled "judged as the Citation of its final id will be".
- B is refused first because its `next:`, `tessr check`, would show nothing. Nor is it much smaller: it needs the same
  blame and the same comparison, and it speaks when the author is gone.
- C lets a wrong section pass at a rebase and at a merge.
- D alone would close the squash, for drafts alone, with a new record.

**What it does not promise.** It does not make a wrong section impossible. It gives a draft's citation the promise a
final id's has, and no more. Where every commit of the branch went through the hook, a squash is harmless: each
commit was right, so the last tree is right (*measured*: refused, fixed, squashed, validated, right section).

## 4. The cost

**Refusals a user meets that they do not meet today.** Each comes when a cited section of a draft moved, was retitled and
rewritten, or was deleted. On this repository's history, *measured* over the 2,490 commits since 2026-12-01 that this
clone holds (branches deleted before a squash merge are lost to it):

- 8 commits hold a citation of a draft's section, 10 Addresses in 2 drafts. **The rule would have refused none of the 8**:
  every cited Address keeps its title in all of them. So whether its refusals are right has no evidence here; it rests on
  the throwaway repositories of section 1.
- The chance was there: of 19 commits that edit one of 12 draft files, 6 change the title at an Address, and 2 of these
  slide sections down by an insertion. No file cited those drafts by a section.

**Two more refusals**: `tessr sync` in a clone too shallow to judge a draft's citation exits 2, where it granted; and a
citation of a granted draft's section may need `fix renumber`, where `fix` rewrote it.

**Right citations it refuses**, three kinds:

- a section retitled and rewritten in one commit: as for a final id, answered by `fix confirm`;
- the twin lines of section 1: repaired before any build;
- with the title test alone, a section renamed in place before the grant, cited from a branch merged after it. The rule as
  written follows it; the prototype does not.

**Code**: 132 lines added and 28 removed in three files of `src/` (the identity judge, `check`, the engine), as the
prototype stands, the following of a section across the grant not among them. A build adds the editor's and the brief's readers, which the prototype leaves broken for a draft's
section, and the tests.

**Git reads and seconds**, *measured* once, on a clone of this repository with one draft and 15 citations of its sections
in 5 records, the machine busy (load 12 to 20 on 4 cores), so the counts of git processes are surer than the seconds:

| Command | Today | With the rule |
|---|---|---|
| commit hook, the draft's text edited (median of 6) | 0.91 s, 63 git processes | 1.24 s, 75 |
| `tessr check`, index warm | 4.6 s, 49 | 3.4 s, 49 |
| `tessr draft stop --plan`, the first | 17.9 s, 846 | 22.1 s, 2,042 |
| `tessr draft stop --plan`, the next two | 6.4 and 9.6 s, 218 | 9.7 and 8.1 s, 244 |

So about 0.3 s and 12 processes at such a commit. The 1,196 more processes of the first plan were not explained; a build
must find them first. The prototype judges identity once more than it needs before a grant. A tree that cites no draft's
section was not measured; by the code it gains no blame.

**Tests** with the prototype: `test_identity.py`, `test_drafted.py`, `test_moves_union.py` and `test_brief.py` pass (133). Of
the 13 tests of AC-476, 12 pass, the 50 seeded trees among them, and one fails, the one that states the old rule:
`test_ac476_no_identity_verdict_before_the_validation_and_a_commit_tree_keeps_e_cite_provisional`. `test_drafts.py` and
`test_drafted_validation.py` were ended by the machine's limit of 12 minutes before their end, with no failure shown.

## 5. The sentences

### 5.1. ADR-34.2.11.1

**Row of the table, old:**

> | has segments, and one node of the draft's document holds its Address in the Judged tree | no further finding |
> | has segments otherwise | `E-CITE-SECTION` at the Citation |

**New:**

> | has segments otherwise | the verdict of a final id's Citation: UG-8.4's, the draft followed by its file or its row, else `E-CITE-SECTION` at the Citation |

**Old:**

> That `E-CITE-SECTION` is an error in every tree, the working tree's included, and the commit hook refuses it on
> every branch. Its message, its `did you mean:` lines and its `next:` are those a final id's Citation gets when its
> line is not committed yet, the Provisional id standing where the id does.

**New:**

> `E-CITE-SECTION`, `E-CITE-STALE`, `E-CITE-IDENTITY` and `E-CITE-HISTORY` are errors in every tree, the working tree's
> included, and the commit hook refuses each on every branch, where the citing file is unchanged and the draft's section changed too. Its message, its `did you mean:` lines
> and its `next:` are those a final id's Citation gets, the Provisional id standing where the id does.

**Old, the whole bullet:**

> - **No identity verdict before the validation.** UG-8.4's verdicts, `E-CITE-STALE`, `E-CITE-IDENTITY` and
>   `E-CITE-HISTORY`, are never a draft's Citation's. The validation writes the final id into every citing line, a
>   rewritten line is introduced by the commit that rewrites it (UG-8.4), and identity is judged from there. So a
>   draft's section has no identity to keep before its validation. **What it costs:** a renumbering inside a draft
>   retargets a Citation written before it, with no finding; both stand in the one diff the validation's reviewer reads.

**New:**

> - **A draft's section keeps its identity before the validation.** A Citation of a draft's section means the section
>   its Address held in the commit that introduced its line, as a final id's does (UG-8.4). The draft is followed from
>   that commit by its file or its row, and a drafted adoption cited by the number it states is judged the same. The
>   judgement comes before the validation because the validation ends it: it writes the final id into every citing line,
>   and a rewritten line is introduced by the commit that rewrites it. Its limits are a final id's: a section
>   renumbered in the commit that cites it, or a branch squashed, cherry-picked or rebased onto the renumbering, leaves
>   no commit to read. **What it costs:** a renumbering inside a cited draft is refused until `tessr fix` ran.
> - **The rewrite of a granted Provisional id keeps the section.** Where a `map` grants the id and the tree states the
>   draft no more, a Citation with segments is rewritten to the same segments of the final id only if the node there is
>   the section the Citation's Address held in the commit that introduced its line, followed as UGD-8.3 says, or has its
>   title. Otherwise it is `E-CITE-IDENTITY`, and neither `tessr fix` nor `tessr sync` rewrites it. An id the `map` gives
>   two numbers keeps ADR-2.2's choice.

**Old:**

> - **`tessr sync` outside a drafting tree is unchanged.** It grants a draft made with `--provisional` as built, with no
>   judgement first: no review is promised there, and the hook now refuses the broken Citation at the commit that
>   writes it.

**New:**

> - **`tessr sync` outside a drafting tree judges one thing first**: the Citations of the sections of the drafts it would
>   grant. One that is `E-CITE-STALE`, `E-CITE-IDENTITY` or `E-CITE-HISTORY`, or that a shallow clone cannot judge, refuses
>   the sync with that finding before its first write, since the rewrite would end what the finding rests on. Every
>   other finding of the tree leaves it as built: no review is promised there.

**Old, in "What breaks if this is wrong":**

> if it refused more, a verdict no draft can clear, such as an identity it cannot have, a draft could never be validated.

**New:**

> if it refused more, a verdict no draft can clear, a draft could never be validated.

**In "A validation another clone recorded is finished from any clone", old:**

> is judged as a draft's is, never `E-CITE-STALE` (ADR-2.2).

**New:**

> is judged as a draft's is, never `E-CITE-STALE` for its grant (ADR-2.2).

**In "Why the tree as it stands answers for the tree the validation leaves", old:**

> With the verdict above, a draft's Citation gets before the rewrite the verdict its final id gets after it, so no tree that
> does not exist yet is built and judged.

**New:**

> With the verdict above, a tree with no finding before the rewrite has none after it, so no tree that does not exist yet
> is built and judged.

The section "2.11" of the ADR keeps its other text. Its amendment is dated, as the record's own are.

### 5.2. ADR-2.2 and the guides

`contract/ledger-trust-2` (at bfe94e83) rewrites the sentence of ADR-2.2 and the paragraph of UGD-3.6 below. The old text
here is that contract's, not main's, and this change lands after it.

**ADR-2.2, old:**

> - A Citation of a Provisional id the `map` file holds is `E-CITE-STALE` in every tree that states no other draft of that
>   id, with the rewrite to its final id, or the choice above where it has two.

**New:**

> - A Citation of a Provisional id the `map` file holds is `E-CITE-STALE` in every tree that states no other draft of that
>   id, with the rewrite to its final id, or the choice above where it has two. A Citation of a section is rewritten to its
>   one final id only where the section there is the one the line named, and is `E-CITE-IDENTITY` otherwise (ADR-34.2.11.1).

**UGD-3.6, old:**

> Once a Provisional id is synced, every tree that still cites it gets `E-CITE-STALE`, with the rewrite to its final id. A
> draft file still named after it gets `E-CITE-STALE` too, with `next: tessr sync`, which renames it. Where two documents
> had that id, the finding names both numbers with their titles, and you choose: no command rewrites it.

**New:**

> A Citation of a draft's section means the section it named when its line was written, as any Citation does (UG-8.4).
> Insert a section before it, and `tessr check`, the commit hook, `tessr draft stop` and `tessr sync` refuse the Citation of
> the old Address. `tessr fix` rewrites it; when it cannot, the `next:` of `tessr check` names the command that says where
> the section went.
>
> Once a Provisional id is synced, every tree that still cites it gets `E-CITE-STALE`, with the rewrite to its final id. A
> Citation of a section is rewritten only while the final Address holds the section the line named; otherwise it is
> `E-CITE-IDENTITY`, and you name the section's new Address. A draft file still named after the id gets `E-CITE-STALE` too,
> with `next: tessr sync`, which renames it. Where two documents had that id, the finding names both numbers with their
> titles, and you choose: no command rewrites it.

**UGD-3.7** gains one row:

> | a Citation of a draft's section no longer names the section it named when its line was written, or nothing here can tell | `E-CITE-STALE`, `E-CITE-IDENTITY` or `E-CITE-HISTORY`; `E-RESOLVE-SHALLOW` in a shallow clone, exit 2 | nothing, in any Registry |

**UGD-7.1.5**, the verdict of the first row, old: "`E-CITE-STALE` in every tree, with the rewrite to its final id". New:
"`E-CITE-STALE` in every tree, with the rewrite to its final id; `E-CITE-IDENTITY` for a section, where the final Address
does not hold the section the line named (UGD-3.6)".

**UGD-8.3.2.3**, old: "The Entry's document at the introducing commit is located by following the Ledger Locator back
through the chain of exact moves (UGD-9)." New: the same sentence, then "A draft has no Locator: its document is located by
its file or its row."

**UGD-20**, the row of `E-CITE-IDENTITY`, old: "a cited node's lineage breaks and no confirmation or section move covers it
(UGD-8.3); location = the Citation". New: "a cited node's lineage breaks and no confirmation or section move covers it
(UGD-8.3); or the Citation names a section of a Provisional id already synced, and its final Address does not hold that
section (UGD-3.6); location = the Citation".

**UG-3.3**, old: "`tessr sync --plan` shows the number each draft would get, and `tessr sync` gives them and rewrites every
place that cites them." New: "`tessr sync --plan` shows the number each draft would get, and `tessr sync` gives them and
rewrites every place that cites them, or refuses when a cited section moved."

### 5.3. The criteria

Two new criteria, their numbers to be minted once the repair of the twin lines has landed. The first:

> **A Citation of a draft's section names the same section before and after the validation**
>
> On a branch other than the default branch, `D` is a draft of a Registry whose headings are labelled `{label}. `, its
> document holding `## 1. Errors`, and `notes.md`, committed with it, cites `D.1`:
>
> - with `## 1. Limits` inserted before it and the heading now `## 2. Errors`, its body unchanged, `tessr check` exits 1
>   with `E-CITE-STALE` at the Citation, expected `D.2`, found `D.1`, `next: tessr fix`; with that change staged and
>   `notes.md` unchanged, the commit hook refuses the commit with the same finding; `tessr fix` writes `D.2` and no other
>   byte of `notes.md`, and the commit then passes;
> - the same holds with the insertion made two commits after the Citation, with an edit of the section's text committed
>   between the two, with the insertion amended into the citing commit, for an item cited by its position in the Default
>   form, for a draft that is a heading row of a File registry, and for a drafted adoption cited by the number its file
>   name states;
> - with the heading moved and its body changed in one commit, the finding is `E-CITE-IDENTITY`, its `next:` naming `tessr
>   fix renumber --plan D.1=<its new address>` and `tessr fix confirm --plan D.1`; after `tessr fix renumber D.1=D.2`, `tessr
>   check` exits 0, and it exits 0 after the grant too;
> - with the section deleted from the draft and `notes.md` unchanged, the commit hook refuses the commit, `E-CITE-IDENTITY` at
>   the Citation, its `next:` naming `tessr fix renumber --plan D.1=<its new address>`;
> - with the insertion committed with `--no-verify`: in a drafting tree, `tessr draft stop --plan` and `tessr draft stop` are
>   refused `E-DRAFT-FINDINGS`; in a tree that drafts nothing else, `tessr sync` and `tessr sync --plan` are refused with the
>   finding, exit 1; in a clone fetched at depth 1, `tessr sync` exits 2 with `E-RESOLVE-SHALLOW`; in each case every ref of
>   the remote, the working tree and the index are byte-identical before and after;
> - a Citation of the whole draft, and one in a line not committed yet whose section exists, get no finding;
> - over a seeded set of 50 branches that cite, insert, delete, retitle, edit and merge sections of drafts, one act a
>   commit, no commit squashed: wherever the validation exits 0, each Citation it wrote names the node whose title and text
>   follow, by the acts drawn, from the node it named when its line was written;
> - the limits, which a final id shares: with the Citation and the insertion in one commit, with the two commits squashed
>   into one that nothing judged before, and with the citing commit cherry-picked or rebased onto the insertion, the Citation
>   means what its Address holds in the commit that then introduces its line, and gets no finding.

The second:

> **A Citation of a draft's section written on another branch names the same section after the merge and after the grant**
>
> `D` is as in the criterion above, committed with no Citation. Branch `b` inserts `## 1. Limits` before `## 1. Errors`, now
> `## 2. Errors`; branch `c`, forked before it, commits the Citation of `D.1` in `notes.md`:
>
> - with `c` merged into `b` before any grant, `tessr check` of the merge exits 1 with `E-CITE-STALE` at the Citation, expected
>   `D.2`, found `D.1`, `next: tessr fix`;
> - with `b` synced first, `D` granted `DEC-2`, then `c` merged, the Citation is `E-CITE-IDENTITY`, its `next:` naming `tessr fix
>   renumber --plan DEC-2.1=<its new address>`; `tessr fix` and `tessr sync` leave `notes.md` byte-identical; `tessr fix renumber
>   DEC-2.1=DEC-2.2` writes `DEC-2.2`;
> - with nothing inserted on `b` before the grant, the Citation is `E-CITE-STALE`, `next: tessr fix`, and `tessr fix` writes
>   `DEC-2.1`;
> - with `## 1. Errors` renamed in place `## 1. Failures` on `b`, its body unchanged, before the grant, the Citation is
>   `E-CITE-STALE`, `next: tessr fix`, and `tessr fix` writes `DEC-2.1`.

If following a section across the grant is too dear, the last bullet reads instead: "the Citation is `E-CITE-IDENTITY`, and
`tessr fix confirm DEC-2.1` clears it". Whether `fix confirm` does was not run.

Four criteria change with them. **AC-275**, "Before any grant, in every Registry", lists two refusals and gains a third,
before "Either makes sync exit 1", which becomes "Each makes sync exit 1": "a Citation of a section of a draft that is
`E-CITE-STALE`, `E-CITE-IDENTITY` or `E-CITE-HISTORY`, and, with exit 2, one that a shallow clone cannot judge,
`E-RESOLVE-SHALLOW`". **AC-276**, "rewrites each Citation of `DEC-draft-<a6>-1` with the exact-token rewriter to the final id
it grants, the segment kept", gains "where the section is the one the line named". **AC-277**, "a Citation of
`DEC-draft-<c6>-1` or of `DEC-draft-<c6>-1.2` is refused `E-CITE-STALE`", gains "where the section is the one the line named"
after the second id.

In **AC-476**, the third bullet:

**Old:** "no Citation of a draft is `E-CITE-STALE`, `E-CITE-IDENTITY` or `E-CITE-HISTORY`, a section of the draft retitled and
renumbered between two commits of `cache` included; in `tessr check --tree HEAD` each Citation of a draft stays
`E-CITE-PROVISIONAL`;"

**New:** "a Citation of a section of the draft is judged as one of `DEC-1`'s is, from the commit of `cache` that introduced
its line; in `tessr check --tree HEAD` each Citation of a draft stays `E-CITE-PROVISIONAL`;"

In AC-476, "in a tree that does not draft every act, `tessr sync` grants a draft made with `--provisional` whatever the
tree's findings, as before" gains ", but a Citation of a section of that draft that is `E-CITE-STALE`, `E-CITE-IDENTITY` or
`E-CITE-HISTORY`".

## 6. The rulings it touches

- RUL-26: "Only cited sections are judged. A Citation means the title its Address held at the commit that introduced
  the citing line (plain blame); exact proofs (renamed in place, moved) are followed; any other change of a cited section
  is refused with a named choice". It makes no exception for a draft. The rule extends it as it is written.
- RUL-27: "plain blame credits the commit that rewrote the citing line, so the Citation then means what its Address holds
  at that commit." It stays, and it is why the judgement must come before the validation rewrites the line.
- RUL-153, point 5: "It grants each Provisional id the working tree states the next number, renames its file, rewrites
  every Citation of it, and records the pair." and "It never changes what a granted id means." `sync` now refuses one case
  where it rewrote. The second sentence is about a granted id; the rule gives a draft's id the same care.
- RUL-153, point 7: "On such a branch the commit hook warns instead of refusing." It stays for the draft. It no longer
  covers a citation that lost its section.
- RUL-189, point 1: "a validation never leaves a refused commit behind a written Ledger". The drafted adoption of section 1
  breaks it today; the rule repairs it.

No ruling says that a draft's section has no identity. Only ADR-34.2.11.1 and AC-476 do. The owner's answer reopens them.

## 7. What is left open

1. **The twin lines of section 1.** `tessr fix` damages a right citation, for final ids today. **Its repair is a condition of
   this rule**, not a recommendation: the rule sends drafts through the same judge. It is defect 8 of `EPIC.md`, its red
   tests on `epic/proof--twin-lines`. One way to study: a line that `fix`
   just wrote, or whose text blame gives to a commit where another line held it, is the judged tree's own.
2. **The holes a final id shares**: cite and renumber in one commit, squash, cherry-pick, rebase onto the renumbering,
   squash merge. A rebase onto a renumbering is an everyday act, and it is green with the wrong section for a final id
   too. Recommendation: a question of its own for the owner, for every id, not for drafts alone.
3. **The merge itself is not refused.** The merge hook reads no history (ADR-26.2.18), so a clean merge passes and the next
   `check` refuses. As for a final id.
4. **After a merge with a validated branch, the merge hook still says** `E-CITE-STALE`, `next: tessr fix`; `fix` then leaves
   the line and `check` gives the real choice. True, but one step long. The merge hook could name `tessr check`.
5. **A drafted adoption moved and edited in one commit** is followed by no exact move. By the code its citations are then
   not judged, and pass if the Address exists. Not run. A final id is refused there, its entry unbound.
6. **How to follow a section across the grant** is not designed: the draft's file ends there and the entry's begins. The
   same title over another text passes, as it does for a final id (the judge's first test is the title). A line not
   committed yet is rewritten as today: no commit says what it named.
7. **A draft another clone validated, its commit not landed**: `tessr fix` runs twice, once for the section and once for the
   number (*measured*). It ends right.
8. Drafted names have no sections. Drafted endings are not touched.
9. **Not checked by the reviewer**: the costs, the counts on the history, the twin lines, the suite, and the clause of 50
   branches. The lead ran the twin lines again.
