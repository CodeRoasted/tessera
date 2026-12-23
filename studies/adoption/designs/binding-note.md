# Note on `binding`, for the designer of the ledger contract

From the adoption study, 2026-12-23. `contract/ledger-trust-2` (5349298e) guards the moment when a number is given. This
note is about the other half: **what a tree reads at a recorded place**. There "bound: the recorded locator exists in the
tree, whatever its content" (`ADR-5.2`) still stands, and a second document takes a number in green. Nothing here is built.
The rule is in `ADR-draft-3516c1-1`, the reasons and counts in `binding.md`, the review in `binding-review.md`.

**What stays open under your contract** (read by the reviewer, not run): `defects.md` 1, both blocks, and 2; `defects-2.md` 1,
2, 3, 5 and 8, and 4, which `row-number` repairs. The defects have scripts to paste.

**The rule.** On a branch, the place holds the Entry's document when it has the bytes that the Default branch holds; or git
shows that it descends from the landed one; or it was added with the bytes or the title granted or landed, or with a line
`given<TAB><id>`, which each grant writes in the Moves file. A descended document with a new title is another one when it
keeps no line of its own from the landed text, or has the title that another number had. Otherwise `E-ENTRY-OTHER`, with a
way to a number of its own.

**Its rates**, over whole histories

| Question | Answer |
|---|---|
| Edits in place, with unchanged titles, that it stops | none, by construction |
| Documents added at a used place that it stops | 5 in 11,199 edits: 3 other documents, 1 emptied number, 1 same proposal rewritten |
| Honest retitles that it stops, as "nothing kept" | 4 of 173: none of 154 in five projects, 4 of 19 in this repository, whole rewrites |
| Another document put at a landed place, as a rebase leaves it, that it stops | 97.3 % of 35,580 pairs of files, 99.7 % of 14,780 pairs of heading rows |
| Renumberings in place that it stops, wstg with names that hold the number alone | 110 of 110 |
| Authors stopped after an amend or a squash, by title and bytes alone | ember 56 of 253, Kubernetes 33 of 657, Swift 5 of 192 |
| The same, with the line `given` committed | none, by construction; not tried by a person |

**What it cannot see**
- A **table row** replaced on a landed row by a rebase or a squash: one line, nothing to compare. It prints a notice.
- A replacement that keeps one line of the landed text, or its title.
- What landed past the hook and CI. The first author then learns it from a notice.
- A false word: `tessr relink <id> <its place>`.

**What it needs from your contract**

1. **The sentence** of `ADR-5.2` and `ADR-9`, "whatever its content", narrowed to "whatever an edit made of it".
2. **The line `given`**: a new kind in the Moves file, written by mint, adoption and validation, deleted by sync. It needs a
   schema bump, since an older build refuses the line. It would also serve your choice at a pending id: "in the clone that
   gave it" cannot be read in CI, and this line can. If you refuse the line, authors of the fifth row are stopped, or the
   refusal of an addition becomes a notice and `defects.md` 1 and `defects-2.md` 1 and 5 stay open.
3. **The bare `relink` for an unbound number**, which you keep: `defects.md` 2 obeys it and moves a number. Print your named
   choice there too when the file has the last title of another Entry.
4. **`E-CITE-PENDING` and `E-RESOLVE-PENDING`** end on "if this tree holds the document under another name: tessr relink …".
   The second author meets that line at each Citation. Leave it out where the tree holds an `E-ENTRY-OTHER` for the id.
5. **One limit reworded**: "git stops the second merge, where a person chooses which document stays". The wrong choice is
   green today, by `--ours` and by a rebase (both run).
6. **A clause in `RUL-13`** (`binding.md`, section 7), beside your rewording of `RUL-153`.

**What it takes from yours**: the place, under case folding and NFC; the `map` read by title, place and descent; `E-DRAFT-CONFLICT`
before any verdict here; the words of the choice. It drops its own refusal in `relink`, its `--force`, and its `title`
line in the Ledger. `tessr relink … --now` to a landed document needs no exception: what landed is bound.

**The first thing to try to break**: "nothing kept". It is exact and has no threshold, and it is still a comparison of two
texts. If `RUL-13` must exclude it, a rebase that keeps the wrong side stays green, with a notice at most.
