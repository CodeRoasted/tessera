# UC-4 — Working in a team

For whoever shares a repository: branches, pull requests, colleagues who join, and the person who sets the rules.

## 1. Two of us mint at the same moment, on two branches. Can we get the same number?

No. Numbers are not taken on a branch: they are taken on your remote, where every clone and every branch meets. Two mints at once get two numbers, whatever their branches.

See: [two clones minting at once](../../../../docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches), [where numbers live](../../../../docs/user-guide/017-the-ledger.md#1-where-numbers-live).

## 2. I minted on a branch that was never merged

The number stays taken, and no document will ever get it again. Other clones see it as pending, which breaks nothing. When the document will never come, close the number by retiring it.

```sh
tessr retire <id> --reason "<why>"
```

See: [ending an Entry minted by mistake, before it lands](../examples/EX-013-tessr-retire.md#3-end-an-entry-minted-by-mistake-before-it-lands), [the states of an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#1-the-state-of-a-document), [two clones minting at once](../../../../docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches).

## 3. How do we check every pull request?

On GitHub, add Tessera's Action to a workflow: it judges the merge of each pull request. On another CI, run the same few commands yourself: the guide gives them. Neither needs a secret or a right to write.

See: [CI: the GitHub Action](../../../../docs/user-guide/011-ci.md), [what the Action does, step by step](../../../../docs/user-guide/011-ci.md#1-adding-the-check), [what it does not do, and another CI](../../../../docs/user-guide/011-ci.md#5-on-another-ci-system).

## 4. My branch declares a new Registry, and `tessr mint` refuses it

A Registry exists once its declaration is on your Default branch. Land the configuration first, by a merge or a pull request, then mint. Until then, check your edit with `tessr setup validate --worktree`.

See: [which version counts: the Default branch](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises), [checking the working tree's configuration](../examples/EX-004-tessr-setup-validate.md#3-check-the-working-trees-configuration-before-committing-it), [errors of mint](../../../../docs/user-guide-depth/020-errors-by-code.md).

## 5. Our Default branch is protected. In what order do we change the configuration?

Edit it on a branch, check it, and land it through a pull request. Then fetch and run `tessr setup converge`, which creates what the new configuration needs, and asks you before it starts a new Registry's numbers. Each `next:` line gives the pull request route when you are not on your Default branch.

See: [what converge creates, and when it runs](../../../../docs/user-guide/015-configuration.md#1-changing-it), [the first hour, step 4](../../../../docs/user-guide/001-start-here.md), [which commit the Action judges](../../../../docs/user-guide/011-ci.md).

## 6. Two branches added rows to the same file, and git reports a conflict

Files whose rows are table rows merge by themselves, once the block `tessr setup converge` writes into `.gitattributes` is committed. A file whose rows are headings can still conflict: keep both rows, and remove git's markers.

See: [what mint writes into the file](../../../../docs/user-guide/012-names-and-glossaries.md#2-declaring-a-name), [what converge creates](../../../../docs/user-guide/015-configuration.md#1-changing-it).

## 7. `tessr status` says my view of the Ledger is behind

Fetch the ledgers: `git pull` brings only your documents until you run `tessr setup hooks` in your clone. After that, it brings the numbers too. The notice ends with the command to run.

```sh
tessr system fetch
```

See: [when status says your Ledger view is behind](../../../../docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches), [bringing the ledgers to this clone](../examples/EX-035-tessr-system-fetch.md#2-bring-the-remotes-ledgers-and-default-branch-to-this-clone).

## 8. A contributor cannot push to our remote. Can they add a numbered document?

They cannot take a number, and they can write a draft. `tessr mint --provisional` gives their document a temporary id, which they push on their branch. Someone who may push to the remote then runs `tessr sync` on that branch, and the draft gets its number. The pull request's check stays red until then.

See: [the route without push rights](../../../../docs/user-guide/017-the-ledger.md#1-where-numbers-live), [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md), [seeing the number each draft would get](../examples/EX-011-tessr-sync.md#3-see-the-number-each-draft-would-get-writing-nothing), [giving each draft its final number](../examples/EX-011-tessr-sync.md#4-give-each-draft-its-final-number).

## 9. Who may take numbers? Can I restrict it?

Whoever may push to your remote may take a number: a mint is a push there, outside every branch. Tessera has no setting that names who may mint. You restrict it with your git host's own rules, and people who cannot push work with drafts.

See: [who may take a number](../../../../docs/user-guide/017-the-ledger.md#1-where-numbers-live), [errors of mint](../../../../docs/user-guide-depth/020-errors-by-code.md), [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md).

## 10. We rebase, squash and cherry-pick. Does that break numbers or citations?

It breaks no number: numbers do not live on branches. Citations and recorded moves travel with your files. Watch one case: a file moved and then edited on a branch that lands as one commit needs a relink, which `tessr sync` writes. A rebase, an amend or a squash can also leave your line on a neighbour of the item you cited. The hooks of `tessr setup hooks` tell you on the spot, with the command that corrects it. After a cherry-pick, or the squash button of your git host, nothing tells you: run `tessr check --was` with the commit or the branch the lines came from. After a revert, read the lines it brings back.

See: [after a rebase, an amend or a squash](../../../../docs/user-guide/010-working-in-a-team.md#21-after-a-rebase-an-amend-or-a-squash), [which moves Tessera follows](../../../../docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file), [tying a moved and edited file back to its number](../../../../docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file), [the commit hook](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks).

## 11. I am reworking many documents on a long branch

Work with drafts. Mint with `--provisional`, and nothing is taken on the remote: a draft you drop leaves no gap. Before the branch lands, see the numbers the drafts would get, then give them.

```sh
tessr sync --plan
```

See: [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md), [seeing the number each draft would get](../examples/EX-011-tessr-sync.md#3-see-the-number-each-draft-would-get-writing-nothing).

## 12. Which configuration judges my branch: mine, or the Default branch's?

The Default branch's, as your clone last fetched it. Your branch's own counts only for the one change it brings, such as a new Registry. A branch that falls behind several such changes is refused until you merge the Default branch into it.

See: [which configuration judges, in full](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges), [which version counts](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises), [the rule behind most surprises](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises).

## 13. Our Default branch was renamed, or the repository moved to another host

After a rename, each clone fetches and tells git the new default again. For a move to another host, the guide gives the copy that takes the ledgers along: an ordinary push of your branches leaves them behind.

```sh
git remote set-head origin --auto
```

See: [when the remote's Default branch is renamed](../../../../docs/user-guide/015-configuration.md#1-changing-it), [moving to another host](../../../../docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards).

## 14. Can I require every document of a Registry to hold the same sections?

Yes: declare an Entry shape for the Registry. `tessr check` then refuses a document that lacks a required section or field, and `tessr mint` writes new documents with them. Documents written before the shape can be left as they are.

See: [what a shape is, and where it is declared](../../../../docs/user-guide/014-entry-shapes.md#1-a-shape-that-fits-what-you-have), [a shape over existing entries](../../../../docs/user-guide/014-entry-shapes.md#3-requiring-more-than-old-documents-hold), [writing the shape the files already share](../examples/EX-003-tessr-setup-detect.md#2-write-into-the-configuration-the-entry-shape-the-files-already-share).

## 15. We want a task list whose entries end

Declare a Temporary registry. Its entries are meant to be closed: you delete the finished one, and its number is never used again. Lasting documents may not cite it.

See: [how a Temporary registry ends its entries](../../../../docs/user-guide/013-task-lists.md#2-closing-a-task), [declaring a task list](../../../../docs/user-guide/013-task-lists.md#1-declaring-a-task-list).

## 16. Can several repositories cite each other?

Yes. Each repository has a Scope, its name for the others. Declare the other repository under its Scope, and cite its documents with that name in front. Each repository keeps its own numbers, and judges its own citations.

See: [how an id written in text becomes a Citation](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation), [the keys of the configuration](../../../../docs/user-guide/015-configuration.md#3-the-keys-you-set-most).

## 17. A reviewer wants to see what a pull request changes: new ids, moved sections

No command lists it. Compare `tessr status <registry>` on the two sides, read the pull request's changes to `.tessera/moves`, and rely on the CI check for the verdict. A drafted retirement is a line of `.tessera/moves` in the pull request; one made with `--now` is not, and takes effect when it is typed.

See: [listing one Registry's entries](../examples/EX-010-tessr-status.md#3-list-one-registrys-entries), [the Moves file](../../../../docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved), [which commit the Action judges](../../../../docs/user-guide/011-ci.md).

## 18. Several of us, or several agents, work in worktrees of one clone

That is safe. Each worktree takes its numbers on the remote like a clone of its own, and its drafts never collide with another's. The hooks are shared.

See: [one Tessera engine per clone, and one per linked working tree](../../../../docs/user-guide/019-engine-and-command-line.md#1-the-engine), [what your clone keeps to itself](../../../../docs/user-guide-depth/015-configuration-keys.md).

## 19. We also number documents with another tool, such as `adr new` of `adr-tools`

It works beside Tessera through the adoption. The other tool writes its file with the next number it sees in the folder; the commit hook refuses that file until you adopt it, and the adoption checks on the remote that no other clone took the number. Two branches running the other tool can write the same number: the second adoption is refused, and that file is renamed. `tessr mint` gives numbers that never collide.

```sh
tessr adopt <path> --plan
```

See: [what adopt numbers and what it refuses](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [giving a file already there its number](../examples/EX-014-tessr-adopt.md#2-give-a-file-already-there-the-number-its-name-states-in-place).
