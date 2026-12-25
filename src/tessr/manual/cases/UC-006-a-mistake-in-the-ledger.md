# UC-6 — A mistake in the Ledger

For whoever took, ended or tied a number by mistake, or finds the numbers on the remote in a state they do not understand. A Ledger commit never deletes what an earlier one recorded, and every command that changes many rows prints its plan first.

## 1. I do not know what is wrong. Where do I start?

Three reads, in this order, none of which changes your files or a number: `tessr status` for your registries and their numbers, `tessr check` for everything broken in your files, and `tessr sync --plan`, which always reads the remote. The other two fetch only what your clone lacks. Each problem they print ends with a `next:` line.

```sh
tessr sync --plan
```

See: [listing the registries and their counters](../examples/EX-010-tessr-status.md#2-list-the-registries-and-their-counters), [judging the working tree](../examples/EX-016-tessr-check.md#2-judge-the-working-tree), [seeing what a sync would do](../examples/EX-011-tessr-sync.md#3-see-the-number-each-draft-would-get-writing-nothing), [what red means](../../../../docs/user-guide/001-start-here.md).

## 2. I minted a number by mistake

Retire it, and delete its file. The number stays spent: the Registry keeps a gap, which harms nothing. Once its file is on your Default branch, the retirement asks for `--force`. Each number is retired by its own command.

```sh
tessr retire <id> --reason "<why>"
```

See: [ending an Entry minted by mistake, before it lands](../examples/EX-013-tessr-retire.md#3-end-an-entry-minted-by-mistake-before-it-lands), [retiring an Entry the Default branch binds](../examples/EX-013-tessr-retire.md#5-retire-an-entry-the-default-branch-binds-and-read-the-two-ways-to-end-it), [retiring an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document).

## 3. I minted in the wrong Registry

No command moves a document to another Registry. Retire the wrong number, mint again in the right Registry, and move your text into the new file. The wrong number stays spent.

See: [retiring an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document), [ending an Entry minted by mistake](../examples/EX-013-tessr-retire.md#3-end-an-entry-minted-by-mistake-before-it-lands).

## 4. I retired the wrong document

While the retirement is a line of `.tessera/moves` that `tessr sync` has not recorded, delete the line. Once recorded, restore it: the same number returns to the same document, and its successor is removed. The restore writes its line, recorded once it lands; `--now` makes it a red button, applied with the Registry's key and the plan's digest. Its file must stand at its path on your Default branch, or the refusal names the commit that puts it back.

```sh
tessr ledger restore <id> --plan
```

See: [returning a retired Entry or name](../../../../docs/user-guide/009-moving-replacing-ending.md#6-undoing), [ending an Entry, naming the Entry that replaces it](../examples/EX-013-tessr-retire.md#2-end-an-entry-naming-the-entry-that-replaces-it), [a drafted ending](../../../../docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch).

## 5. I named the wrong successor

Name the right one, on the same retired document: the last successor recorded wins. To remove the successor, restore the document instead: an active document has none.

```sh
tessr retire <id> --by <right id>
```

See: [seeing what a retirement would record](../examples/EX-013-tessr-retire.md#4-see-what-a-retirement-would-record-writing-nothing), [retiring an Entry, and naming its successor](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document), [returning a retired Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#6-undoing).

## 6. I adopted documents, and they got the wrong numbers

An adopted number is never given back. You have two ways, and both give new numbers:

- document by document: retire it, rename its file, adopt it again;
- for the whole Registry: a reset, which is a red button. It releases the numbers of the files whose names state none, so that you adopt them again in the order you want.

```sh
tessr ledger reset <registry> --plan
```

See: [when to reset: a bad adoption](../../../../docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories), [what happens to your entries and citations](../../../../docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories), [seeing what a reset would do](../examples/EX-026-tessr-ledger-reset.md#2-see-what-a-reset-would-do-and-its-digest-writing-nothing).

## 7. I tied a file to the wrong id with `tessr relink`

Before your branch lands, delete the line that the relink wrote in `.tessera/moves`. Once `tessr sync` has recorded it, no command corrects it: you make the Entry lose its file and relink it to the right one, by hand.

See: [tying a moved and edited file back to its number](../../../../docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file), [relinking a file](../examples/EX-015-tessr-relink.md#2-tie-a-file-moved-and-edited-in-one-step-back-to-its-number).

## 8. I declared a name with a typo

Retire the misspelt name and name the right spelling as its successor: both then belong to the same Global entry. Correct the row, and let `tessr fix name` rewrite the lines that used the old spelling. The misspelt name stays taken for good.

```sh
tessr retire --name "<typo>" --by "<right name>"
```

See: [declared names: renaming, retiring and releasing a name](../../../../docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary), [rewriting each Citation of a retired name](../examples/EX-023-tessr-fix-name.md#2-rewrite-each-citation-of-a-retired-name-to-its-successor).

## 9. I retired or released a name by mistake, or gave it to the wrong Global entry

Restore it, to the Global entry it was always bound to. Write its row back first: the plan lists every line of your files that cites it again, and the row lands with your next commit. A name given to the wrong Global entry cannot move: the right one takes another spelling.

```sh
tessr ledger restore --name "<name>" --plan
```

See: [returning a retired Entry or name](../../../../docs/user-guide/009-moving-replacing-ending.md#6-undoing), [declared names: renaming, retiring and releasing a name](../../../../docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary).

## 10. A command refuses with `E-ALLOC-REGRESSION`

The Ledger on your remote was deleted, replaced or rewound. Ask its owner why. If it lost numbers, its owner does what the `next:` line says. If they took some back on purpose, run nothing, and take a fresh clone. In a fork or a copy, run the command for that case. If it was deleted, `tessr setup converge --plan` says what each clone saw, and its owner puts it back from the one that saw the latest number.

See: [when the Ledger on the remote moves backwards](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards), [recovering a Ledger that lost its history](../../../../docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories), [seeing what a reset would do](../examples/EX-026-tessr-ledger-reset.md#2-see-what-a-reset-would-do-and-its-digest-writing-nothing).

## 11. `E-ALLOC-PUBLISH`: two clones worked without a remote, and now both publish

Each clone holds a history of its own, and Tessera never merges two in silence. In the clone that is refused, ask for the plan of a reset: it joins both histories and lists each number that both gave.

```sh
tessr ledger reset <registry> --plan
```

See: [Local mode, and publishing to a remote later](../../../../docs/user-guide/017-the-ledger.md#4-working-with-no-remote), [resetting in Local mode, and publishing the reset](../../../../docs/user-guide-depth/018-reset.md).

## 12. What is a red button, and what does it ask of me?

Four commands are red buttons: a reset, a purge, a clear and `tessr ledger restore --now`. Each prints a plan first, which writes nothing, and applies only once you type the Registry's key, or the project's name, with the digest of the plan you read. A reset cannot be undone; a purge and a clear are put back only while a clone holds what they deleted.

See: [what every red button asks of you](../../../../docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks), [seeing what a reset would do, and its digest](../examples/EX-026-tessr-ledger-reset.md#2-see-what-a-reset-would-do-and-its-digest-writing-nothing).

## 13. When is a reset the right answer, and what does it keep?

In two cases: an adoption that numbered your documents wrongly, and a Ledger that lost its history or holds two. A reset keeps every retired number retired, and every number a file's name states. It never gives a number a second time; for the Global registry it joins the histories by their names.

See: [when to reset](../../../../docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories), [where the next number starts](../../../../docs/user-guide-depth/018-reset.md), [seeing what a reset would do](../examples/EX-026-tessr-ledger-reset.md#2-see-what-a-reset-would-do-and-its-digest-writing-nothing).

## 14. I purged the wrong Registry

Declare the Registry again and land it, then run the command of the line that begins `if this purge was a mistake`, in the clone that ran it or any clone that still holds the deleted head. Its plan lists every row and ends on what puts the Ledger back. Without such a clone, the rows are gone.

```sh
tessr ledger reset <registry> --plan --include <deleted head> --floor <recorded counter>
```

See: [a purge made by mistake: putting the Ledger back](../../../../docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare), [deleting the history of a Registry no longer declared](../../../../docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare), [backing up the ledgers, and putting one back](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards).

## 15. I cleared Tessera, and regret it

A clear runs twice, and each run prints a line that undoes it, beginning `if this clear was a mistake`. The first run deletes no Ledger: run the line it printed, of the form below. If git refuses it, you edited one of these files since, and nothing changed: take that edit out, keeping a copy, then run the line again. If it says `Directory not empty`, a folder stands where the clear deleted a file, and git stopped partway: move the folder aside, run the line with `--cached` in place of `--index`, then, before you edit anything, `git restore` each file of the line that `git status` still shows as deleted or modified and not staged. To undo the second, go to your Default branch, up to date and with nothing uncommitted, and run the line it printed, which puts the Ledgers back and reverts the clear there. If git stops it, nothing is lost: commit your changes, then run it again. If it stops on a conflict, resolve it, then run `git revert --continue` and push that branch instead. Without that line, a new setup rebuilds the numbers from your files, and forgets retirements, successors and names.

```sh
git update-index -q --refresh && git diff-tree -p --binary --no-ext-diff <tree> <commit> -- <each file the clear removed or edited> | git apply --index --whitespace=nowarn && tessr setup hooks
```

See: [clearing Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [backing up the ledgers, and putting one back](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards).

## 16. I moved the Horizon too far

Before the change lands on your Default branch, undo it in the configuration with git. Once it has landed, the Horizon never moves back. See what a move would free before you make it.

```sh
tessr setup horizon <commit> --plan
```

See: [moving the Horizon](../../../../docs/user-guide/018-recovery-and-leaving.md#5-the-horizon), [moving the Horizon to the last commit of the Default branch](../examples/EX-008-tessr-setup-horizon.md#2-move-the-horizon-to-the-last-commit-of-the-default-branch).

## 17. I removed a Registry from the configuration by mistake

Put its tables back, with git: nothing was lost, since the Ledger was not touched. Do not retire its entries to make the refusal go away: only `tessr ledger restore` returns a retired Entry.

See: [when you remove a Registry from the configuration](../../../../docs/user-guide/016-changing-a-registry.md#5-dropping-a-registry), [errors of convergence](../../../../docs/user-guide-depth/020-errors-by-code.md).

## 18. `tessr sync` gave my drafts numbers I did not want

A number once given stays given, and so does the order. Retire each number you do not want. Next time, read the plan first: it shows the number each draft would get, and you set the order before the sync.

```sh
tessr sync --plan
```

See: [drafting with provisional ids, and their order](../../../../docs/user-guide/003-drafts-and-agents.md), [seeing the number each draft would get](../examples/EX-011-tessr-sync.md#3-see-the-number-each-draft-would-get-writing-nothing).

## 19. Can I undo the last command?

No: `tessr` has no undo, and each act has its own way back, or none. A number taken by mistake is never given back: retire it. A restore returns a retirement or a release; a purge and a clear are put back while a clone holds what they deleted; a reset is final. Git undoes what a command wrote into your files, before you commit. Most commands that write take `--plan`, which prints what they would do and writes nothing.

See: [plan before you change many files](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises), [retiring an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document), [what every red button asks of you](../../../../docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks).

## 20. A command was interrupted halfway

Nothing is left half-given. A number whose file was never written reads as pending: write the file at its own path, or retire the number. A sync that stopped keeps the numbers it took for your drafts: run it again. A reset or a clear that stopped says what landed, and what to run next.

See: [two clones minting at once, and gaps](../../../../docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches), [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md), [resetting, and publishing the reset](../../../../docs/user-guide-depth/018-reset.md).

## 21. A file states a number the Ledger does not know

Someone numbered it by hand. Adopt the file: when nobody holds that number, the file claims it. Fetch first, in case another clone took it since.

```sh
tessr adopt <path> --plan
```

See: [when status says your Ledger view is behind](../../../../docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches), [adopting a file under the number its name states](../examples/EX-014-tessr-adopt.md#2-give-a-file-already-there-the-number-its-name-states-in-place).

## 22. Two documents have the same number

When two files only state the same number, one of them is the Ledger's, and the other has no number: rename it and adopt it. When two histories of the Ledger each gave the number, the plan of a reset lists it, and both documents are adopted again.

See: [what adopt numbers and what it refuses](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [when to reset](../../../../docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories), [edge cases of a reset](../../../../docs/user-guide-depth/018-reset.md).

## 23. Can I close the gaps, or number a Registry again from 1?

No: closing gaps is a non-goal. A number is never given twice, so a gap stays a gap, and a reset only moves forward. The one way to start a Registry's numbers again is to end it whole: retire its entries, remove it, purge it, and move the Horizon past it.

See: [gaps, and why none is closed](../../../../docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches), [restarting the numbers of a purged Registry](../../../../docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare), [moving the Horizon](../../../../docs/user-guide/018-recovery-and-leaving.md#5-the-horizon).

## 24. Can I repair the Ledger by hand?

No. Never push a ref under `refs/tessera/` with force, and never delete one: that is how a number gets given twice. The only push to make by hand is one a refusal prints. Your clone's own state may be deleted whole, never edited.

See: [when the Ledger on the remote moves backwards](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards), [what your clone keeps to itself](../../../../docs/user-guide-depth/015-configuration-keys.md).

## 25. My clone seems confused. Can I start its own state over?

Yes, and it touches nobody else. Fetch the ledgers, delete the clone's derived index, and stop its engine: the next command recomputes the index and starts a new engine.

```sh
tessr system fetch && tessr system index rebuild && tessr system engine stop
```

See: [bringing the ledgers to this clone](../examples/EX-035-tessr-system-fetch.md#2-bring-the-remotes-ledgers-and-default-branch-to-this-clone), [rebuilding the index](../examples/EX-034-tessr-system-index-rebuild.md#2-delete-the-derived-index-the-next-answers-compute-it-again), [stopping this clone's engine](../examples/EX-033-tessr-system-engine-stop.md#2-stop-this-clones-engine-the-next-command-that-needs-one-starts-it), [what your clone keeps to itself](../../../../docs/user-guide-depth/015-configuration-keys.md).

## 26. tessr prints `E-ENGINE-INTERNAL`

That is a defect of `tessr`, not a mistake of yours. Before you run the command again, read `tessr status` and `git status`: the message says whether something was written. Report it with the engine's log, whose path the engine status prints.

```sh
tessr system engine status
```

See: [how to read an error, and the general codes](../../../../docs/user-guide/020-errors.md#1-the-shape-of-an-error), [the engine seen from outside](../../../../docs/user-guide/019-engine-and-command-line.md#1-the-engine).

## 27. How do I keep a copy of the ledgers before a risky act?

Fetch them into a namespace of your own: they are ordinary git refs, and any clone can hold a copy. The guide gives the fetch, and the plain push that puts one back.

See: [backing up the ledgers](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards).

## 28. An agent retired, reset or purged something it should not have

The ways back are the same as for you: a retirement is restored, a purge is put back while a clone holds its head, and a landed reset has none. An agent's instructions tell it to ask you first, and the MCP door cannot write. Nothing else stops an agent that has a shell.

See: [what setup agents writes, and what an agent asks first](../../../../docs/user-guide/006-your-agent.md), [what the door protects, and what it does not](../../../../docs/user-guide/003-drafts-and-agents.md#2-what-drafting-guarantees-and-what-it-does-not), [what every red button asks of you](../../../../docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks).

## 29. What has no way back?

A restore returns a retirement or a release to the same holder. These five have no way back:

- a name given to the wrong Global entry;
- a reset, once applied;
- a purge or a clear, once no clone holds what it deleted;
- a Horizon, once it has landed;
- a name, once given: it is never given to another holder, and a number neither, unless you move the Horizon past it.

See: [returning a retired Entry or name](../../../../docs/user-guide/009-moving-replacing-ending.md#6-undoing), [declared names](../../../../docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary), [what every red button asks of you](../../../../docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks), [moving the Horizon](../../../../docs/user-guide/018-recovery-and-leaving.md#5-the-horizon).

## 30. A command that writes refuses with `E-ALLOC-MARK`

When the message names a number just given, that number is yours: fix the cause it names, then run `tessr system fetch`. Otherwise, your clone's record of the ledger heads it saw, its file of high-water marks, no longer reads. Rebuild it from the ledgers your clone holds: it says what protection is lost, then fetches. Never delete the file: the next fetch would accept a rewound Ledger with no word.

```sh
tessr system fetch --rebuild-marks
```

See: [when this clone's High-water file does not read](../../../../docs/user-guide/017-the-ledger.md#6-when-your-clone-seems-confused), [when the Ledger on the remote moves backwards](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards).

## 31. A purge or a clear deleted the Ledger of a Registry we still declare

The configuration landed while git pushed the deletion. The command printed one line for each Ledger it deleted, ending on the reset below: run it in a clone that holds the old Ledger, such as the one that ran the command. Then run the push its plan ends on, or read what the plan releases and apply it. With the terminal closed, your remote keeps both values. Take the counter from there, never from the old Ledger.

```sh
tessr ledger reset <registry> --plan --include <old head> --floor <recorded counter>
```

See: [what a purge or a clear asks first](../../../../docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks), [seeing what a reset would do](../examples/EX-026-tessr-ledger-reset.md#2-see-what-a-reset-would-do-and-its-digest-writing-nothing), [when the Ledger on the remote moves backwards](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards).
