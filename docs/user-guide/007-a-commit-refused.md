# UG-7 — The commit hook, and what red means

`tessr check` tells you what is broken in a tree of your repository: a file with no number, a Citation that leads
nowhere, a section a Citation no longer names, a link to a missing file. It reads and never writes. The commit hook
runs it on every commit and every merge, on exactly what the commit records. When a merge with no conflict breaks the
Citation of a section, git makes the merge, then the hook prints the finding and how to undo the merge.

In depth: UGD-7 (the arms and verdicts of `check`, every line it prints and the stamp, the hook and ignored findings).

## 1. Reading a finding

Here a new file, `docs/decisions/expiry.md`, is staged in the Registry `decisions` with no number:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
printf '# Expiry\n\nCached reads expire after 30 seconds.\n' > docs/decisions/expiry.md
git add docs/decisions/expiry.md
-->
<!-- replay: in acme -->

```
$ tessr check --tree staged  # exits 1
1 finding in 1 file
tessr: error[E-ENTRY-UNREGISTERED]: docs/decisions/expiry.md: the file is a candidate of registry decisions and no ledger row resolves to it; adopting it gives it a number for good; expected every candidate an entry, found an unregistered file.
  next: if it is a record of decisions: tessr adopt docs/decisions/expiry.md --plan; if it is not: add exclude = ["expiry.md"] under [registries.decisions.storage] in .tessera/registries.toml, in the same commit
stamp: staged ce39e0aa111c, 1 path differs (62fff2e6dbd7) · default branch ce39e0aa111c · ledgers 235a1137050f
```

A finding says where it is, what was expected and what was found. Its `next:` line says what to do, and is the line to
read first. The last line, the stamp, names the tree judged, the configuration that judged it, and the ledger heads
your clone last fetched.

How to read a `next:` line:

- a command alone: run it as printed, whole;
- words, then `: `, then a command: do what the words say, then run the command, which is what follows the last `: `.
  The words name each file to commit. Stage those files alone, never a whole folder, since a folder can hold work of
  someone else: `, leaving out docs/decisions/ideas.txt` names such a file, which must stay out of the commit;
- an `after:` line under it: what to do once the command has run, with what it gave you;
- words alone, such as `correct the id`: a step you make yourself;
- several clauses joined by `; `, each after `if …:` or `to …:`: a choice. Run the one whose condition holds, and only
  that one;
- a clause that opens with a place, such as `in CI, `: it applies only there;
- a `<…>` in a command, or `"<title>"`, is a value only you know: write it before you run the command.

Tessera prints no command of git that changes your files, your commits or your branches. It says those acts in words,
and you choose how to do them. The git commands that it prints read, fetch, or write a ref of Tessera's own: they put a
lost ledger back, or take a wrong copy of one away. Git refuses such a write if that ref moved since. A `did you
mean:` line names what you may have meant. Nothing was run for it.

To see the findings again without committing, run `tessr check --tree staged`. A plain `tessr check` judges your
working tree: every file git tracks, and every file of a Registry's folder. It does not read another new file before you
`git add` it. `tessr check --tree HEAD` judges a commit.

Your working tree is work in progress, so `tessr check` lets some findings stand there that a commit refuses, such as a
file with no number yet. It calls them unfinished, prints each as a `notice[unfinished]`, and exits 1 without a ✓:

<!-- replay: shows tessr check 2>&1 | head -2 -->

```
$ tessr check 2>&1 | head -2
1 unfinished finding in 1 file, which a commit refuses
tessr: notice[unfinished]: E-ENTRY-UNREGISTERED: docs/decisions/expiry.md: the file is a candidate of registry decisions and no ledger row resolves to it; adopting it gives it a number for good; expected every candidate an entry, found an unregistered file.
```

## 2. The findings you meet first

| The finding says | What it means | What to do |
|---|---|---|
| an id `is above this clone's view` | your clone may be behind: someone may have taken that number since your last fetch. The commit hook fetches once when the commit is refused for nothing else; offline, it cannot | run the whole `next:` line, `tessr system fetch && tessr check --tree staged --fetched`, before you mint anything |
| an id `was never allocated` | nobody ever took that number: a typo, or a document planned and never created | correct the id. For a planned document, mint first, then cite the id the mint prints |
| a file has no number (`E-ENTRY-UNREGISTERED`) | a file sits in a Registry's folder and the Ledger does not know it | a record: `tessr adopt <path> --plan`, then the adoption. Any other document, such as meeting notes: add its name to `exclude` in `[registries.<key>.storage]` of `.tessera/registries.toml`, in the same commit (UG-15.4) |
| `E-CITE-STALE` | a section you cite moved, and Tessera knows where | `tessr fix` (UG-8) |
| `E-CITE-IDENTITY` | a section you cite changed, and Tessera cannot prove where it went | `tessr fix renumber` or `tessr fix confirm` (UG-8) |
| the document you cite is pending | its number exists and its file is not in your tree | merge your Default branch, or the branch that holds it |
| a relative link is refused | the file or the heading it names does not exist | correct the path or the anchor |
| a draft | a Provisional id cannot land on your Default branch | `tessr sync`, or validate the drafting branch (UG-3) |

Before you run an adoption that a `next:` proposes, make sure the file is not a document that already has its number
under another name: `tessr status <registry>` lists every document with its state. An adopted number is given for
good.

`tessr fix --plan` shows every finding that has exactly one repair, and `tessr fix` writes them. What needs your
judgement stays yours.

## 3. When the finding is wrong

From the narrowest way to the widest:

1. In markdown, write the id as code, between backticks. An id in code is an example. Or take its line out with a
   directive that says why, `tessr:ignore <reason>`, in a comment on that line, in any file (UG-8.7). Both work in the
   commit that writes the line.
2. Name that one finding in the ignore list, `.tessera/ignore.toml`, with a reason:

   <!-- replay
   git rm -q --cached docs/decisions/expiry.md && rm docs/decisions/expiry.md
   mkdir -p docs/history
   printf '# 2019 notes\n\nThe old project tracked this as DEC-41.\n' > docs/history/2019-notes.md
   printf 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "docs/history/2019-notes.md"\naddress = "DEC-41"\ncount = 1\nreason = "A quotation of a former project'"'"'s numbering, kept verbatim."\n' > .tessera/ignore.toml
   git add docs/history && git commit -q --no-verify -m "2019 notes" && git push -q origin main
   git add .tessera/ignore.toml && git commit -q -m "Ignore a quoted id" && git push -q origin main
   -->
   <!-- replay: shows cat .tessera/ignore.toml -->

   ```toml
   $ cat .tessera/ignore.toml
   schema = 1

   [[ignore]]
   code = "E-CITE-UNKNOWN"
   path = "docs/history/2019-notes.md"
   address = "DEC-41"
   count = 1
   reason = "A quotation of a former project's numbering, kept verbatim."
   ```

   The item may stand in the commit that brings the finding, and your reviewer reads its reason on the pull request. An
   item names one finding, never a whole code, path or pattern, and `check` lists what it ignores:

   <!-- replay: shows tessr check 2>&1 | grep ignored -->

   ```
   $ tessr check 2>&1 | grep ignored
   ignored[E-CITE-UNKNOWN]: docs/history/2019-notes.md:3:33: DEC-41 is above this clone's view of the decisions ledger, last fetched at head aa571184d386; reason: A quotation of a former project's numbering, kept verbatim.
   ```

3. Exclude the whole file with `citations.exclude`, or declare it history with `citations.history` when it is a
   changelog whose old ids must stay (UG-2), in the same commit. `check` says what it stops judging.

No flag, environment variable or hook option silences the check. git lets you skip a hook, and the finding then goes
into your commit, where CI or the next `tessr check` refuses it.

## 4. Exit 2: nothing of yours is wrong

Exit 2 means Tessera could not judge. A shallow clone is the usual case:

<!-- replay
cd .. && git clone -q --depth 1 file://$PWD/acme.git shallow
-->
<!-- replay: in shallow -->
<!-- replay: shows tessr check 2>&1 | grep -A1 E-CHECK-SHALLOW -->

```
$ tessr check 2>&1 | grep -A1 E-CHECK-SHALLOW
tessr: error[E-CHECK-SHALLOW]: .git/shallow: this clone is shallow, so the identity of cited sections cannot be judged; expected full history, found a shallow clone.
  next: git fetch --unshallow; in CI, check out with fetch-depth 0
```

The fix is in your environment: fetch, unshallow, reach the remote. When the code starts with `E-ENGINE-`, see UG-19.

## 5. The hooks

`tessr init` installs four hooks, and `tessr setup hooks` installs them in a clone that lacks them. git never copies
hooks, so each new clone runs it once. Until then, a command that writes, and at a terminal a command that reads,
says so:

<!-- replay
cd .. && git clone -q acme.git other
-->
<!-- replay: in other -->

```
$ tessr mint decisions "Expire cached reads"
DEC-2	docs/decisions/DEC-2.md
tessr: notice[hook]: this clone has no pre-commit hook: its commits are not checked
  next: tessr setup hooks
```

The hooks judge each commit and each merge, and tell you what a rebase moved (UG-10.2).

When a hook manager such as husky or lefthook owns your pre-commit hook, `tessr setup hooks` leaves it alone and names
the one line to add to it.

The hook refuses what your commit breaks, in whatever file the finding is. A finding in a file you did not touch does
not stop your commit when it was there before. When the hook names such a file, look for the cause here:

- Your commit changed something the file depends on: a section it cites, a file it links to, a name it writes, the
  configuration, a line of `.tessera/moves` or an item of the ignore list.
- Your commit cleared a finding that an ignore item or a debt item accepted, or changed a list that held a stale item.
  Remove the item.
- Your commit removed an ignore item or a debt item whose finding still stands.
- A merge brought a move or a number your clone has not fetched.
- `check` could not judge everything. The `next:` line says what your clone lacks.

To remove the hooks from a clone: `cd "$(git rev-parse --git-path hooks)" && rm -f pre-commit pre-merge-commit post-merge post-rewrite`.
Your commits are then unchecked there, and CI still judges your pull requests (UG-11).

More: `tessr explain UC-3` answers twenty-seven refusals one by one. `tessr explain <CODE>`, `tessr help check`,
`tessr help fix`.
