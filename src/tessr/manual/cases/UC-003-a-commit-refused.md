# UC-3 — A commit refused

For whoever sees the commit hook, `tessr check` or the CI check say no.

## 1. My commit was refused. Where do I start?

Read the last line of each finding: `next:` says what to do, often as a command to run as printed. To see the findings again without committing, check what is staged.

```sh
tessr check --tree staged
```

See: [what red means](../../../../docs/user-guide/001-start-here.md), [judging what is staged](../examples/EX-016-tessr-check.md#3-judge-what-is-staged-as-the-commit-hook-does), [what check prints](../../../../docs/user-guide/007-a-commit-refused.md#1-reading-a-finding).

## 2. The finding says an id "is above this clone's view"

Your clone may be behind: someone may have taken that number since you last fetched. Run the whole `next:` line before you mint anything: it fetches, then checks again stating the fetch. When nobody took that number, a fetch alone is not enough: only `--fetched` tells the check that it was made.

```sh
tessr system fetch && tessr check --tree staged --fetched
```

See: [when a finding says your clone may be behind](../../../../docs/user-guide/001-start-here.md), [the fetch, then the check that states it](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [fetching the ledgers](../../../../docs/user-guide/017-the-ledger.md#1-where-numbers-live), [bringing the ledgers to this clone](../examples/EX-035-tessr-system-fetch.md).

## 3. The finding says an id "was never allocated"

Nobody ever took that number, so the id is wrong: most often a typo, or a document that was planned and never created. Its `did you mean:` lines name the ids one edit away, each with its title. Correct the id. A planned document is minted first, and then you cite the id the mint prints: a mint grants the next number, never the one you wrote.

See: [the one verdict each Citation gets](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [asking for a number never granted](../examples/EX-018-tessr-resolve.md#4-ask-for-a-number-never-granted-and-read-which-ones-exist), [what a mint writes and prints](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes).

## 4. `E-CITE-IDENTITY`: the section I cite has changed

The section is no longer the one your line was written against. You have three answers:

- it is the same section at the same Address, which an Anchor or a declared label keeps: record that with `tessr fix confirm`;
- its Address changed because it was reworded, moved or split: rewrite its citations with `tessr fix renumber`;
- your line means something else now: cite what it means.

See: [the verdict for each case](../../../../docs/user-guide-depth/008-citing-in-depth.md#3-identity-of-cited-sections), [confirming a renamed section](../examples/EX-022-tessr-fix-confirm.md), [rewriting citations of a moved section](../examples/EX-021-tessr-fix-renumber.md).

## 5. The finding says a file has no number

A file sits in a Registry's folder and the Ledger does not know it. When it is a document of yours, give it its number with `tessr adopt`. When it is no document, such as a template you copy new records from, list it in the Registry's `exclude`.

See: [what adopt numbers and what it refuses](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [when next: is an adoption](../../../../docs/user-guide/001-start-here.md), [which files a template numbers](../../../../docs/user-guide-depth/016-changing-a-registry-in-depth.md#1-file-names-templates-slugs-and-portable-names).

## 6. The finding is wrong: that text is no reference

You have three ways, from the narrowest:

- in markdown, write the id as code, between backticks: an id in code is an example;
- name that one finding in the ignore list, with a reason, when your Default branch already holds it;
- exclude the whole file, when Tessera should read none of it.

See: [ignoring a false positive by name](../../../../docs/user-guide/007-a-commit-refused.md#3-when-the-finding-is-wrong), [where citations are read](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation).

## 7. A merge was refused, not a commit

The same check runs when git makes a merge commit, and it judges what the merge would hold. Read its findings as for a commit. When one side cites a section that the other side changed, and git finds no conflict, git makes the merge before the finding appears. Undo or repair the merge before you push, as the finding's `next:` line says.

See: [the commit hook: what it runs](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks), [what red means](../../../../docs/user-guide/001-start-here.md).

## 8. The check passes on my machine and fails in CI

CI judges the merge of your pull request into the Default branch, with full history, after a fetch. Your clone judges your branch, with the ledgers it last fetched. Fetch, merge the Default branch into yours, and check again.

See: [which commit the Action judges](../../../../docs/user-guide/011-ci.md), [why it needs the full history](../../../../docs/user-guide/011-ci.md#1-adding-the-check).

## 9. I adopted an old repository, and there are hundreds of findings

You need not fix them first. Keep them as debt: `tessr init` offers it for each folder with findings. Debt is still judged and counted, and never blocks a commit. To read the rest, ask `tessr check` for one code or one folder at a time.

See: [folders with findings, and their four outcomes](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [history and debt](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation), [printing only the findings of one code](../examples/EX-016-tessr-check.md#4-print-only-the-findings-of-one-code), [what check prints](../../../../docs/user-guide/007-a-commit-refused.md#1-reading-a-finding).

## 10. Can tessr repair what it finds?

Partly. `tessr fix` writes every repair that has one answer, such as a Citation of a section that was renamed, and shows them first when you ask. What needs your judgement stays yours: a wrong id, a broken link, a section that changed meaning.

```sh
tessr fix --plan
```

See: [writing every repair a finding names](../examples/EX-020-tessr-fix.md), [what check prints](../../../../docs/user-guide/007-a-commit-refused.md#1-reading-a-finding).

## 11. The command exits 2, not 1

Nothing of yours is wrong: Tessera could not judge. Something is missing around it, such as the full history in a shallow clone, the remote, or the engine. The `next:` line names what to bring.

See: [what the exit code and the next: line tell you](../../../../docs/user-guide/007-a-commit-refused.md#1-reading-a-finding), [errors of check](../../../../docs/user-guide-depth/020-errors-by-code.md).

## 12. I do not understand an error code

Ask `tessr` what it means. It answers with no repository, for every code it can print and for every name its glossary declares.

```sh
tessr explain <CODE>
```

See: [explaining an error code](../examples/EX-019-tessr-explain.md#3-explain-an-error-code), [where each error code is explained](../../../../docs/user-guide/020-errors.md#3-the-families-and-where-each-is-at-work).

## 13. I changed the configuration, and tessr behaves as if I had not

The configuration that counts is the one on your Default branch, not the one in your working tree. Check your edit with `tessr setup validate --worktree`, then land it: it takes effect from there.

See: [which version counts: the Default branch](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises), [checking the working tree's configuration](../examples/EX-004-tessr-setup-validate.md#3-check-the-working-trees-configuration-before-committing-it), [the rule behind most surprises](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises).

## 14. I must commit right now. Can I skip the check?

No: Tessera has no switch that silences the check. git lets you skip any hook, and the finding then goes into your commit, where CI on the pull request or the next `tessr check` refuses it. To commit a document you are still writing, commit it on a branch, under a Provisional id: there the commit hook lets its citations pass with a notice.

See: [the commit hook: what it runs](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks), [which commit the Action judges](../../../../docs/user-guide/011-ci.md), [where to keep a document you are still writing](../../../../docs/user-guide/009-moving-replacing-ending.md#1-the-state-of-a-document).

## 15. The check shows findings in files I did not touch

There are three causes. Your change altered something those files depend on, such as a section they cite or the configuration: follow each `next:`. A merge brought a move, or a number your clone has not fetched: run `tessr fix`, or fetch. Or they were there before: the hook leaves those out, and a plain `tessr check` shows them all.

See: [judging only what a change can affect](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks), [the commit hook, after a pull](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks).

## 16. The refusal is in a file Tessera should not read at all

Tell it so in the configuration. A file of fixtures or generated text is excluded: it is not read. A changelog is declared history: it is read, and never refused. That change lands on your Default branch first, on its own, and the file after it.

See: [where citations are read, and where they are not](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation), [which configuration judges your tree](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges).

## 17. A document I cite was retired

That is not refused: your Citation still works, and every read of it says the document is retired and names the one that replaced it, when one did. To cite the new one, edit your line.

```sh
tessr resolve <id>
```

See: [retiring an Entry, and naming its successor](../../../../docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document), [the one verdict each Citation gets](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes).

## 18. The finding says the document I cite is pending

Its number exists, and its file is not in your tree: it was minted on a branch that has not reached you. Merge your Default branch, or the branch that holds the document, and fetch in case it landed since.

See: [the one verdict each Citation gets](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [the states of an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#1-the-state-of-a-document).

## 19. A relative link is refused

The file it names is not in your repository, or holds no such heading. Correct the path or the anchor, or add the file. For links into files that only your build writes, declare them in the configuration.

See: [what each arm checks, and links](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges).

## 20. My new document is refused for its shape

Its Registry requires sections or fields, and yours lacks one: the finding names it and where it goes. A document that `tessr mint` creates starts with all of them, to fill in.

See: [when check judges a shape, and what mint writes](../../../../docs/user-guide/014-entry-shapes.md), [errors of a shape](../../../../docs/user-guide-depth/020-errors-by-code.md).

## 21. The commit is refused because of a draft

A Provisional id cannot land on your Default branch. The commit hook lets a draft pass on another branch, with a notice, and refuses it on your Default branch; CI refuses it on a pull request. Give your drafts their final numbers, then commit: `tessr sync` renames each file and rewrites what cites it.

```sh
tessr sync --plan
```

See: [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md), [giving each draft its final number](../examples/EX-011-tessr-sync.md#4-give-each-draft-its-final-number).

## 22. I deleted a document's file by mistake

Put it back: the refusal's `next:` line gives the git command that restores it from your Default branch. Nothing was lost on Tessera's side, since the number still belongs to that document.

See: [the states of an Entry](../../../../docs/user-guide/009-moving-replacing-ending.md#1-the-state-of-a-document), [errors of an Entry](../../../../docs/user-guide-depth/020-errors-by-code.md).

## 23. The engine does not answer, or the code starts with `E-ENGINE-`

Read what the refusal names, then do what its `next:` line says. Where it names a file, an owner, a link or a remote, look at that: a new engine changes nothing there. Where it names none, your files are not at fault. If that code comes back, see whether the engine runs, and stop it: the next command starts a new one. After an answer lost during a write, read `tessr status` before you send the command again.

```sh
tessr system engine status
```

See: [the engine seen from outside](../../../../docs/user-guide/019-engine-and-command-line.md#1-the-engine), [seeing this clone's engine](../examples/EX-032-tessr-system-engine-status.md#2-see-this-clones-running-engine-its-pid-version-and-uptime), [stopping this clone's engine](../examples/EX-033-tessr-system-engine-stop.md#2-stop-this-clones-engine-the-next-command-that-needs-one-starts-it).

## 24. My commits are not checked at all

The hooks are missing from your clone: git never copies them. Install them. When a hook manager owns your hooks, the guide gives the line to add to it.

```sh
tessr setup hooks
```

See: [the commit hook, and a clone with no hook](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks), [installing the hooks in a new clone](../examples/EX-006-tessr-setup-hooks.md#2-install-the-hooks-that-check-every-commit-in-a-new-clone).

## 25. The commit hook is slow

The hook already judges only what your commit can affect. A clone pays once, at its first check, for reading your history: the guide names the git setting that makes that pass faster.

See: [git settings, history and speed](../../../../docs/user-guide/019-engine-and-command-line.md#2-the-cache), [judging only what a change can affect](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks).

## 26. I added a file to `citations.debt`, and the commit is still refused for it

Your commit changes the outcome lists beside other files, so your Default branch's lists still judge it. Commit `.tessera/registries.toml` alone and land it first, then commit the rest: the notice printed before the findings says how, where you stand. The same holds for `citations.exclude` and `citations.history`.

See: [a loosening lands first, alone](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#1101-a-loosening-lands-first-alone), [the changes judged by the tree's own configuration](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#112-the-changes-judged-by-the-trees-own-configuration).

## 27. A link to a file in a sibling repository is refused

A relative link that climbs above your repository's root, such as `../other-repo/notes.md`, names a file no clone of your repository holds, and no file you add here can be its target. Link to it by its URL: a URL is never judged.

See: [how a link is judged](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#131-how-a-link-is-judged).
