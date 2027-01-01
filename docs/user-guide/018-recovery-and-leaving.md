# UG-18 — Recovery and leaving: the red buttons

Three commands change many numbers at once, or cannot be undone. Tessera calls them red buttons: `tessr ledger reset`,
`tessr ledger restore --now` and `tessr setup clear`. An agent should run none of them unless
you ask.

For an ordinary mistake, a number minted by error or the wrong document retired, read UG-9 first.

In depth: UGD-18 (what a reset writes, its plan, its witnesses and its floor).

## 1. What every red button asks

- It runs only when you name it on the command line. No hook, no configuration key and no door runs it, and the MCP
  door refuses it to agents.
- `--plan` prints exactly what it would do and writes nothing. The plan ends with a digest.
- It applies once you type the Registry's key at the prompt, or pass `--confirm <registry> --digest <digest>` with
  the digest of the plan you read. For a clear, the key is the project's name.

When the plan changed since you read it, the apply is refused and nothing is written. So it is after any commit that
landed since the plan of a purge or a clear. Plan it again.

One landing is not seen: a configuration that reaches your remote while git pushes, your `pre-push` hook included, loses
its Ledger. After a purge or a clear, pull your Default branch. If it declares a Registry whose Ledger the command
printed as deleted, that Ledger is lost, even where `git ls-remote origin 'refs/tessera/*'` lists a new one. Run the
line the command printed for it, in a clone that holds the old Ledger (`tessr explain UC-6.31`). If another purge or
clear came after that line was printed, its counter can be too low, and a number would be given twice: after `--floor`,
write the counter that your remote keeps now, where it is higher. Read `released` in the plan first: where a new Ledger
started, or where the old Ledger stood below the counter, a document whose file states no number loses its number.

Once that terminal is closed, your remote still keeps the old head and the counter that the line holds:

- After a purge, `git fetch origin refs/tessera/floor/<PREFIX> && git show FETCH_HEAD:purged FETCH_HEAD:counter` prints
  a line per purge, the Registry then its old head, the last one the latest. The counter is the number alone at the end.
- After a clear, `git fetch origin refs/tessera/cleared && git show --format= FETCH_HEAD -- cleared` prints, on each
  line that begins with `+refs/`, a ref that the last clear deleted and its old head. `git show FETCH_HEAD:counters`
  then prints the counter of each prefix.

If you moved the Horizon since an earlier purge or clear, that counter can be one it freed, and the plan then releases
numbers in use. Do not apply it: ask whoever still has the printed line.

A purge, a clear and a reset first ask your remote which branch is its default. When your clone records another, as
after the team renamed its default branch, they refuse, and their `next:` corrects your clone. They
then judge by that branch as it stands on the remote. If the team makes another branch the default while one of them
runs, it is not seen.

## 2. Reset: an adoption gone wrong, or a Ledger with two histories

<!-- replay: not run: a synopsis; a red button the replay does not press -->

```
tessr ledger reset <registry> --plan
```

A reset is the answer in two cases: an adoption that numbered your documents wrongly, and a Ledger that lost its
history or holds two.

It starts the Registry's bindings over. Each number is either kept, bound to its document as before, or released: the
number stays taken for good and resolves to nothing, and its document is free to be adopted under a new one. It keeps
every number a file's path states and every retired number retired, and it never gives a number twice. The plan lists
each number kept and each Released number, and the citations of released ids on your Default branch.

A reset cannot be undone.

## 3. Deleting a Ledger by hand

No command deletes a Ledger. When you remove a Registry from the configuration (UG-16.5), its Ledger stays, and its
numbers, its key and its prefix stay taken. To start again at 1, declare another key with another prefix.

Only a person can delete a Ledger, with git: its `refs/tessera/alloc/<key>` and its `refs/tessera/reset/<key>/` refs, on
the remote. It costs this:

- each of its numbers can be given again, to another document, and each old Citation then leads there with no warning;
- each clone that saw the Ledger is refused `E-ALLOC-REGRESSION`, and any of them can put it back with one `y` to `tessr
  setup converge`. To end that, each person takes a fresh clone.

To erase a name that must not be public, that is not enough. The commits of the Ledger hold each title and each declared
name. They stay in every clone, in each fork, and on the host until its owner asks for their removal. The history of
your documents holds the name too, and you rewrite it apart.

An earlier build could delete a Ledger with a purge, and left a floor, `refs/tessera/floor/<PREFIX>`, which keeps its
numbers taken for ever. A document that states a number at or below the floor is refused `E-ADOPT-FLOOR`. While a clone
still holds the deleted Ledger, declare the Registry again, land it, and run what the `next:` of that refusal names. If
no clone holds it, give the document a new number.

## 4. Restore: returning a retired document or name

`tessr ledger restore <id>` is drafted like a retirement and recorded by `tessr sync` (UG-9). With `--now` it writes
the Ledger at once, and is a red button.

## 5. The Horizon

The Horizon is the commit of your Default branch behind which Tessera reads nothing. Absent, every read starts at your
first commit. Moving it forward is the one act that lets the numbers of a purged Registry be given again, after you
ended it whole. A Ledger that stands loses no number to it:

<!-- replay: not run: a synopsis; a red button the replay does not press -->

```
tessr setup horizon <commit> --plan
```

The plan prints what the move frees. Run it without `--plan`, then commit and land the configuration as its `next:`
says. Before the change lands, git undoes it. Once it has landed, the Horizon never moves back.

The move is refused `E-HORIZON-REMOVED` when it passes the removal of a document whose number nothing else records.
Its `next:` is `tessr setup converge`, which records the number in the Ledger. For a number above the Ledger's counter,
it prints the two ways of UG-17.5 instead.

When history gave one number to two documents, one deleted and another written later under the same number, the
first adoption refuses `E-HISTORY-NUMBER`, one finding per number, then a `history:` line that names the Horizon that
would clear them all and how many commits it leaves read. Moving the Horizon gives up the history of every number
behind it. To keep it, declare those numbers reused instead: `tessr setup declare <folder> --reused <id>` writes
`[registries.<key>.reused]`, each number with the commit that deleted its earlier document, and the read takes that
number from there on. `tessr setup declare` makes the read before it writes, and its `next:` names every `--reused`
the folder needs.

## 6. Leaving Tessera

<!-- replay: not run: a synopsis; a red button the replay does not press -->

```
tessr setup clear --plan
```

A clear removes what Tessera installed: the configuration, the files written for agents, the hooks, and every Ledger
on your remote. It changes no
document. It runs twice: the first run removes Tessera from your tree, and once that commit has landed, the second
deletes the ledgers.

Your files stay where they are, under the same names, as plain markdown. The ids in them stay as plain text, which
nothing checks any more.

What a clear leaves for you: lines you edited in the agents' files, each colleague's own hooks (they pull, then run
the clear in their clone), the Claude Code plugin where it was loaded, your CI workflow, and the program. On
your remote: a ref that records what it removed, and the ref of the repository's fingerprint, if `tessr system identity`
created it.

To change your mind, run the line the clear printed before its `next:`. Where git stops it, UGD-18.14 says how to go on.
If you come back later, a new setup rebuilds each Ledger from the files your Default branch ever held. Retirements,
successors and declared names are not rebuilt.

To take Tessera off your own clone only, remove your hooks (UG-7). Do not run a clear: it stages the removal of
Tessera for the whole team, and lists the team's ledgers as waiting. Once that commit has landed, a second run deletes
them.

## 7. What has no way back

- a reset, once applied;
- a purge or a clear, once no clone holds what it deleted;
- a move of the Horizon, once it has landed;
- a name given to the wrong Entry.

A name once given is never given to another holder, and a number neither, unless you move the Horizon past it (UG-18.5).

More: `tessr explain UC-6` (a mistake in the Ledger, thirty-one questions), `tessr explain UC-7` (leaving Tessera),
`tessr help ledger reset`, `tessr help setup clear`, `tessr help setup horizon`.
