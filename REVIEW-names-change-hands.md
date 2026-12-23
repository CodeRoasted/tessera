# Review of "A number stays with its document when names change hands"

For the author of `contract/dated-places-2`. Read at 84c2e292, 2026-12-23, by a reviewer of `epic/check` who wrote none of it. **Verdict: the approach is right (one line per Entry, read together); four points block it, five are major.** "Verified" means run on `heph/dated-places` 5dad3b1e, which is older than the text and shows today's behaviour. All else is inferred from the text and the code.

## Blocking

1. **AC-28, "A shift": "`check` finds nothing before `tessr sync` and after it" is false with a Citation of a section** (ADR-6.2). Verified on the same shape, a held name with a `relink` line, squashed: the branch passes, then `main` refuses the unedited document's `NOTE-1.2` `E-CITE-IDENTITY`, since the walk reads the file that stood at that path before; its `next:` asks for a false `fix confirm`. With the same section title in both documents it is expected to pass in silence. Add to ADR-5: "At a step where the Entry's path held another document, its history goes on at the path that held its own before the step, for the identity of its sections too (ADR-6.2)." Add to AC-28: "So does a Citation of a section of each, with no `confirm` line." Reword the rejected alternative that says the identity's reading does not change.
2. **A loop when `main` landed `other` → `third` and nobody ran `sync`.** ADR-6's document already stands at `third.md` on `main`, so it has not "moved to a path added or changed since": it gets no finding and stays bound to `other.md`, ADR-5's line never holds, and `check` prints it again. A shift landed as two commits does the same. Today's build offers `relink NOTE-1 third.md` there (verified). In place of "That document has moved to a path added or changed since, when it is": "That document has moved when the default branch's commit already holds it at another path than the recorded one, or when it is, at a path added or changed since,".
3. **A branch behind `main` still gives a second number.** After a recorded shift, `other.md` is edited on `main`. The bytes no longer match, and on the old branch `old.md` gets `next: tessr adopt docs/notes/old.md --plan` (verified). Add: "In a tree that lacks the default branch's commit, an unregistered file at a path the Ledger once recorded for an Entry gets that `git merge`, whatever its text."
4. **"Where no line can hold" is a closed list that misses cases.** With `other.md` deleted, or moved out of the folder, and `old.md` moved onto it, ADR-5 gets a relink that never holds: a loop. In place of "or when the document that left was also edited": "or when the document that left was also edited, deleted or moved out of the Registry's folder".

## Major

5. **An edit in an earlier commit hides an exchange**, though `HEAD` proves it. After "holds for it.", add: "In the staged and the working tree, the file `HEAD` holds for it counts as well." Narrow the limit to "in the same commit".
6. **An honest copy gets a harmful order.** `other.md` copied to `third.md`, then `other.md` edited: the only printed line moves the real page away and gives its number to the copy (RUL-13, AC-27). Make it a choice: "if docs/adr/third.md is ADR-6's document, moved: git mv docs/adr/other.md <a new name>; if it is a new document: tessr adopt docs/adr/third.md --plan". Except it from "no `next:` names … an adoption of".
7. **A cheap finding exists for an exchange landed or edited.** `check` already reads the first line of each bound file, where `tessr mint` writes the id. Add: "Two bound files whose first lines each write the other's id, or a ring of them, are an exchange in every tree, edited or not." The ring spares a document adopted with a foreign id in its title. For adopted files, two paths that hold each other's recorded blobs prove the same. Still open: no id in the title, and also edited.
8. **Undoing an unseen exchange makes it permanent**: putting the files back is itself an exchange, so the printed lines record the wrong numbers. Point 7 cures most. Add to the limit: "Undo such an exchange one move a landing, `tessr sync` between two."
9. **`git checkout <default branch> -- <paths>` loses unstaged edits** when the staged tree is judged. Print three `git mv` through a free name; for files moved without git, `mv`, since `git mv` moves the index's old bytes.

## Minor

10. "On a branch behind the default branch" also meets one behind by an unrelated commit. Write: "On a branch that lacks a shift or an exchange the default branch landed".
11. AC-28 prints `git merge main` and `git checkout main` over a fixture with a remote. Write `origin/main`, and `main` in Local mode.
12. "the `git mv` of the last file to its old name" is ambiguous for three files. Write: "the `git mv` of the file whose old name is free".
13. File registries are unsaid. Add: "A row's key is its identity (UGD-9.5): rows are outside this rule, and their lines are read one by one." The wrong offer between two renamed text keys remains: a limit.
14. Temporary registries: an Entry whose file is gone reads `removed`. Say which wins; the reviewer would keep the finding.
15. Equal bytes: when two Entries' files are gone and one copy is left, both get a relink to it, and the second is refused for ever. After "at that one path", add "and it is no other Entry's document too".
16. Say that a retired Entry is never `E-ENTRY-UNBOUND` under this rule.

**The count of git processes** holds only if the builder reads tree objects through the batch reader: `CommitTree._list` (`registries/trees.py:206`) starts one `ls-tree` per commit. Say so, or write "at most one `ls-tree` per new default commit".

**No clash found** with AC-29, the drafted criteria of ADR-21 or `contract/hook-one-verdict`. A shallow clone refuses the whole run, so it guesses nothing. **For dev7** the reviewer holds points 1, 2, 3, 4 and 6 to be needed.
