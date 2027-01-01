# UC-2 — The first number and the first Citation

For whoever writes their first numbered document, or their first reference to one.

## 1. How do I create a new numbered document?

Mint it: name the Registry and give a title. `tessr` takes the next number, writes the file with its title line, and prints the id and the path. No other clone or branch can get that number. You then write the document and commit it.

```sh
tessr mint <registry> "<title>"
```

See: [what mint writes and prints](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [numbering a new record](../examples/EX-012-tessr-mint.md#2-number-a-new-decision-record), [the first hour, step 5](../../../../docs/user-guide/001-start-here.md).

## 2. How do I refer to a document from another one?

Write its id in your text, such as `DEC-12`, in any file Tessera reads. That is a Citation: nothing else is needed. `tessr check` and the commit hook then refuse an id that leads nowhere.

See: [how an id written in text becomes a Citation](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation), [where citations are read](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation).

## 3. How do I point at one section, not the whole document?

Write the id, a dot, then the section: `DEC-12.decision` for the heading "Decision", or `DEC-12.2` where the Registry numbers its headings. `tessr resolve` shows you what an Address names before you write it.

```sh
tessr resolve <address>
```

See: [what an Address names, and how it is written](../../../../docs/user-guide/008-citing.md#2-pointing-at-a-section), [how headings and list items are addressed](../../../../docs/user-guide/008-citing.md#2-pointing-at-a-section), [printing the lines of one section](../examples/EX-018-tessr-resolve.md#3-print-the-lines-of-one-section).

## 4. How do I see what a document cites, and what cites it?

Ask for its brief. It prints the document's text, what it cites, and every place that cites it, one hop each way.

```sh
tessr brief <id>
```

See: [what each block of a brief holds](../../../../docs/user-guide/004-brief.md), [everything the repository declares about an Entry](../examples/EX-017-tessr-brief.md#2-print-everything-the-repository-declares-about-an-entry).

## 5. How do I list what exists?

`tessr status` lists your registries, each with its last number. With a Registry's key, it lists that Registry's documents, each with its state.

```sh
tessr status <registry>
```

See: [listing one Registry's entries](../examples/EX-010-tessr-status.md#3-list-one-registrys-entries), [the states of an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#1-the-state-of-a-document), [where numbers live, and what status shows](../../../../docs/user-guide/017-the-ledger.md#1-where-numbers-live).

## 6. I want a new kind of document

Declare a new Registry over its folder: create the folder when it is new, and give the prefix its ids take. The command writes the declaration and prints what to run next. The Registry exists once that change is on your Default branch: you can then mint in it.

```sh
tessr setup declare <folder> --prefix <PREFIX>
```

See: [declaring a Registry over a folder](../examples/EX-002-tessr-setup-declare.md#2-declare-a-registry-over-a-folder-of-notes-already-there), [what setup declare takes and what it writes](../../../../docs/user-guide/015-configuration.md#1-changing-it), [which version of the configuration counts](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises).

## 7. I am offline and need a number now

Take a provisional one. `tessr mint --provisional` gives your document a Provisional id, which you can write and cite. Once you can reach the remote, `tessr sync` turns it into the final number and rewrites each place that cites it.

See: [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md), [giving each draft its final number](../examples/EX-011-tessr-sync.md#4-give-each-draft-its-final-number).

## 8. Can I choose the number, or use an old one again?

A mint always gives the next number, and a number once given is never given again, even when its document is gone, unless your team moves the Horizon past it. You have two choices: where a new Registry starts counting, and a file you name yourself with a number nobody holds, which `tessr adopt` then claims.

See: [which number an Entry gets](../../../../docs/user-guide/017-the-ledger.md#2-which-number-a-document-gets), [adopting a file under the number its name states](../examples/EX-014-tessr-adopt.md#2-give-a-file-already-there-the-number-its-name-states-in-place), [the keys of the configuration](../../../../docs/user-guide/015-configuration.md#3-the-keys-you-set-most).

## 9. I created the file by hand, without `tessr mint`

Give it a number where it stands. `tessr adopt` numbers a file already there and changes nothing in it. Check first that it is not a document that already has its number under another name.

```sh
tessr adopt <path> --plan
```

See: [what adopt numbers and what it refuses](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [when next: is an adoption](../../../../docs/user-guide/001-start-here.md), [adopting a file in place](../examples/EX-014-tessr-adopt.md).

## 10. I want my files named differently

Each Registry declares how its files are named: with the title in the name or not, with the number padded or not. You set that template in the configuration.

See: [the prefix and the file-name template](../../../../docs/user-guide/016-changing-a-registry.md#1-how-files-are-named), [how to write a template](../../../../docs/user-guide/016-changing-a-registry.md#1-how-files-are-named).

## 11. I want a glossary whose terms are checked

Declare your glossary file as a Global registry, once, with `tessr setup declare <file> --global`, after a first Registry and outside its folder. Each name is then minted like a document, in that Registry. From then on, writing a declared name in its exact case cites it, `tessr brief "<name>"` prints what it means, and a name you retire is refused wherever it is still written.

See: [declared names: the Global registry](../../../../docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary), [seeing the Global registry a glossary file would declare](../examples/EX-002-tessr-setup-declare.md#3-see-the-global-registry-a-glossary-file-would-declare-writing-nothing).

## 12. What does a word that tessr prints mean?

Ask `tessr explain`. It defines each name its glossary declares, such as stamp, pending or bound, and lists them all when you give it no word.

```sh
tessr explain <word>
```

See: [explaining a word of tessr's output](../examples/EX-019-tessr-explain.md#2-explain-a-word-of-tessrs-output), [the parts, and the chapter of each](../../../../docs/user-guide/001-start-here.md#5-the-map).

## 13. I renamed or moved a document's file. Does it keep its number?

Yes, when the move is a commit of its own: Tessera follows it. A file moved and edited in one step is no longer recognised: tie it back to its number.

```sh
tessr relink <id> <path>
```

See: [which moves Tessera follows](../../../../docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file), [tying a moved and edited file back to its number](../examples/EX-015-tessr-relink.md#2-tie-a-file-moved-and-edited-in-one-step-back-to-its-number), [relink](../../../../docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file).

## 14. I reworded a heading that other documents cite

Their citations are refused, and Tessera asks what became of the section. Name its new Address: the citations are rewritten, and the move is recorded for every branch. Commit both with your heading. Where an Anchor or a declared label keeps the Address, record that the section is the same with `tessr fix confirm`.

```sh
tessr fix renumber <from>=<to>
```

See: [rewriting citations, and rewording a cited heading](../../../../docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved), [confirming a renamed section](../examples/EX-022-tessr-fix-confirm.md).

## 15. I want a section's Address to hold whatever its heading says

Give it an Anchor: an id of your choice, written in braces at the end of the heading. The section is then addressed by that id, wherever it moves and however you reword it.

See: [keeping an Address when its heading changes: anchors](../../../../docs/user-guide/008-citing.md#3-keeping-an-address-when-the-heading-changes).

## 16. I moved or renumbered the sections of a document that others cite

A heading moved under the same parent, its title unchanged, keeps its Address: there is nothing to do. For what did change place, `tessr fix` rewrites the citations it can, and `tessr fix renumber` takes the rest: you tell it where each section went, and it records the move for every branch.

See: [the verdict for each case](../../../../docs/user-guide-depth/008-citing-in-depth.md#3-identity-of-cited-sections), [rewriting each Citation of a section that moved](../examples/EX-021-tessr-fix-renumber.md#2-rewrite-each-citation-of-a-section-that-moved-and-record-the-move), [rewriting citations, and the Moves file](../../../../docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved).

## 17. I want to change a document's title

Edit the title line of the file, and keep its id. Tessera reads the title from there. The file keeps its name, and the slug of the old title in it, which nothing checks: rename it too if you wish, with `git mv` in a commit of its own, and correct the links to its old path.

See: [changing a title, and its stale slug](../../../../docs/user-guide-depth/016-changing-a-registry-in-depth.md#1-file-names-templates-slugs-and-portable-names), [which moves Tessera follows](../../../../docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file).

## 18. One document replaces another. How do I lead readers to the new one?

Retire the old one and name its successor, once the new one is on your Default branch. Every read of the old id then names the new one. Citations of the old id keep working, and are not rewritten: you edit the ones you want to move.

```sh
tessr retire <old id> --by <new id>
```

See: [ending an Entry, naming the Entry that replaces it](../examples/EX-013-tessr-retire.md#2-end-an-entry-naming-the-entry-that-replaces-it), [retiring an Entry, and naming its successor](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document).

## 19. I want to delete a document

Retire it and delete its file in one commit: the retirement is a line of `.tessera/moves`, committed beside the deletion, and `tessr sync` records it once your branch lands. Deleting the file alone is refused at commit: the number would point at nothing. Its number is never given to another document, unless the Horizon moves past it, and its citations read as retired. `tessr ledger restore` returns it, once its file is back. Look at what it would record first.

```sh
tessr retire <id> --force --plan
```

See: [retiring an Entry the Default branch binds](../examples/EX-013-tessr-retire.md#5-retire-an-entry-the-default-branch-binds-and-read-the-two-ways-to-end-it), [deleting a document](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document), [a drafted ending](../../../../docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch).

## 20. I minted a number I do not need

The number stays taken, which harms nothing. Retire it, and delete its file if it has one. The Registry keeps a gap there.

```sh
tessr retire <id> --reason "<why>"
```

See: [ending an Entry minted by mistake, before it lands](../examples/EX-013-tessr-retire.md#3-end-an-entry-minted-by-mistake-before-it-lands), [the first hour, to back out](../../../../docs/user-guide/001-start-here.md).

## 21. Can I cite a document from code, or from any file?

Yes. Tessera reads every text file your repository tracks: source code, configuration and plain text whole, and markdown outside its code. An id in a comment is a Citation like any other. You choose the files it must not read.

See: [where citations are read, and where they are not](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation).
