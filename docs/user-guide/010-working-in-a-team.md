# UG-10 — Working in a team

This chapter collects what changes when several people, or several agents, share a repository: branches, pull
requests, colleagues who join, and who sets the rules.

## 1. Joining a repository that uses Tessera

Install `tessr` (UG-1). Its commands work at once in your clone. Then install the hooks, which git never copies:

<!-- replay: not run: a command a colleague runs in a clone of their own, which the replay does not hold -->

```
tessr setup hooks
```

Until you do, your commits are not checked, and a command that writes, such as `tessr mint`, prints a
`notice[hook]` that says so. With Claude Code, also load the plugin the
repository holds (UG-6). Use the version of `tessr` your team uses: two versions rewrite each other's files.

## 2. Numbers do not live on branches

Two people who mint at the same moment, on two branches, get two different numbers. Numbers are taken on your remote,
where every clone meets. When another clone's mint wins the race, yours retries on top of it, and you see only the
next number.

It follows that:

- a number minted on a branch that was never merged stays taken. Other clones see it as pending, which breaks nothing.
  When the document will never come, retire the number (UG-9);
- `git pull` brings the numbers with your documents once `tessr setup hooks` has run in your clone. When `tessr
  status` says your view of the Ledger is behind, run `tessr system fetch`;
- a rebase, a squash or a cherry-pick breaks no number. It can move what a Citation means: see below. If you minted a
  number, changed its title, then squashed or amended it yourself, `check` asks you once whose document it is (UGD-9.1);
- a number typed by hand is taken from nobody. When a colleague's document has it, `check` refuses yours and tells you
  how to give it a number of its own, whichever of you lands first. Then change your citations of the first number.

Whoever may push to your remote may take a number. Tessera has no setting that names who may mint: you restrict it
with your git host's rules. Someone who cannot push writes a draft with `tessr mint --provisional` and pushes it on a
branch, and someone who can push runs `tessr sync` there (UG-3).

### 2.1. After a rebase, an amend or a squash

You cite the first item of a list, a colleague inserts an item above it, and you rebase. Your line is unchanged, and now
names the new item. The hook tells you once the rebase is made:

<!-- replay: not run: the output of a hook git runs at the end of a rebase -->

```
tessr: error[E-CITE-STALE]: notes.md:1:10: DEC-1.1 cites "Alpha.", which your rebase of 27c950ae529a moved unchanged to DEC-1.2; expected DEC-1.2, found DEC-1.1.
  next: if you meant "Alpha.": tessr fix --was 27c950ae529a; if you meant "New.": nothing to do
tessr: the rebase is made, and no later check repeats this: settle it before you push
```

Only you know which item you meant:

- the one you cited before the rebase: run the first command before any other `tessr fix`, and commit the lines it
  rewrites;
- the one the line names now: do nothing.

With several lines moved, the first command repairs them all. To repair some and leave others, write the expected
Address in those yourself.

The same message comes when the rebase drops a merge, or a commit, in which you had corrected the line: the old line is
back.

**The message is given once.** The next check reads your lines as they stand. To ask again, run `tessr check --was
<commit>` with the tip your branch had: `ORIG_HEAD` just after a rebase, and else a line of `git reflog`.

`git merge --squash` gives the same message as soon as the squash is staged, with the same choice. `tessr fix` repairs
every line named. The commit is refused until you choose. If you meant what the lines name now, do what the second
choice says: rename `.git/SQUASH_MSG` to `.git/MERGE_MSG`, which keeps them as written.

<!-- replay: not run: a command for a squash the hook refused -->

```
mv "$(git rev-parse --git-path SQUASH_MSG)" "$(git rev-parse --git-path MERGE_MSG)"
```

Then commit the squash: `git commit --no-edit` takes git's message and its co-authors, and `-m "<your message>"` in
place of `--no-edit` gives your own. Either commits everything that is staged. So first take out each file that is not
part of the squash, with `git restore --staged -- <file>`.

It keeps every line that you have not repaired, so repair the others first. The hook then says how many it kept, and
every other check still runs.

Choose before you run `git reset`, `git stash` or `git switch`, and before you commit a part of the squash. Git then
forgets the squash, and the rest is committed with no question.

After a `git reset`, the hook tells you the same when you commit your lines again beside an item you have just inserted.
It does not stop that commit. If the line names the wrong item now, write the Address that the message gives before you
change anything else: the next item inserted moves that Address too. After several resets, the hook compares each line
with the last commit you left that holds it.

No message reaches some of the ways to write a line again. The check is then green, and the line can have a wrong
meaning. The command asks the question, while your clone holds the old commits:

| What you did | What to run |
|---|---|
| the squash or rebase button of your git host | pull, then `tessr check --was <branch>`, with your own branch as it was |
| a cherry-pick, or `git am` | `tessr check --was <commit>`, with the last commit you took. A patch gives you no such commit when your clone never held it |
| a squash you reset, stashed, or moved to another branch, without its message | `tessr check --tree staged --was <branch>`, with the branch you squashed |
| a refused squash committed with `--no-verify` | `tessr check --was <branch>` |
| a rebase in a clone without the hook, or in a tool that hides what hooks print | `tessr check --was ORIG_HEAD` |
| `git reset main` once `main` has moved on, or a reset to any commit your branch did not hold | `tessr check --tree staged --was ORIG_HEAD`, before you commit your lines again |
| a commit made with `--no-verify` after a `git reset`, or by hand while a `git am` is stopped | `tessr check --was <commit>`, with the commit you left, a line of `git reflog` |
| a line the hook told you about, corrected in a commit that you then reset | `tessr check --was <commit>`, with the commit that the message named |

CI never sees the commits you had before. Requiring branches to be up to date before they merge brings the question to
your machine.

No command asks it for these:

- a revert that brings a line back: read the lines it adds, with `git show`;
- work you had not committed when you pulled, stashed or not. Commit it first, then run `git pull --rebase`: the hook
  then tells you;
- an amend of the first commit of a repository, and a history that `git filter-repo` wrote again;
- a line older than your branch, that a colleague changed and you put back while solving the conflict: it counts as
  yours, where a merge would refuse it. So does a line you moved to another file in the same work.

Rows alike, such as a list of bare ids, are not checked when you add or drop one of them in the same work. Nor is a line
that a rebase brings back, when your old commits cited one item on it, then another, or held it among another number of
such rows. When Tessera sees that an item they name has changed since your old commits, it says that these rows are not
checked, and the command shows both sides:

<!-- replay: not run: the output of a hook git runs at the end of a rebase -->

```
tessr: notice[rewrite]: notes.md: 3 lines alike are not checked: their number differs from 27c950ae529a's
  next: compare them by hand: git diff 27c950ae529a -- notes.md docs/dec/DEC-1.md
tessr: notice[anchor]: DEC-1.1 and 1 more are positions in lists, so an item inserted above moves them: an Anchor, written {#<name>} before the item's text, keeps its citations on it
```

It refuses nothing. Read the rows, and correct any that names the wrong item.

No message comes when you drop one row and add another in the same work: the rows are as many as before, and each
changed one counts as your writing. Read such a list yourself.

When `git rebase -i` puts a line before the commit that gives its item the number it cites, the line is right and
`tessr check` refuses it. The hook names it. Do not run `tessr fix` then: write the line with one more word, and commit
it.

To avoid the question, give a list item you cite an Anchor (UG-8.3): its Address then stays on it wherever the item
goes.

## 3. The Default branch decides

The configuration that judges your branch is the Default branch's, as your clone last fetched it. Your branch's own
counts only for the one change it brings.

So a new Registry exists once its declaration is on your Default branch. To change the configuration:

1. edit `.tessera/registries.toml` on a branch, and check it with `tessr setup validate --worktree`;
2. land it, through a pull request when the branch is protected;
3. fetch, and run `tessr setup converge`, which creates what the new configuration needs, and asks you before
   it starts the numbers of a new Registry.

When a change you made seems to have no effect, it has not landed yet.

A clone that holds no commit of the Default branch still reads: a single-branch checkout, as a hosted agent session
gets, a clone whose remote does not answer, or one whose record of the remote's HEAD names a branch it no longer
holds. `tessr brief`, `tessr resolve`, `tessr find`, `tessr status <registry>`, the MCP door, the prompt hint and
your editor answer from your checked-out tree, judged by its own configuration. Their stamp says so, and names the
command that fetches the Default branch and records it. `tessr check`, `tessr status` with no
registry, the commit hook and every command that takes a number or writes a Ledger refuse until you run it.

## 4. Pull requests

Check every pull request in CI (UG-11). CI judges the merge of your branch into the Default branch, with full history,
after a fetch. Your clone judges your branch, with the ledgers it last fetched. When the check passes on your machine
and fails in CI, fetch, merge the Default branch into yours, and check again.

No command lists what a pull request changes. A reviewer compares `tessr status <registry>` on the two sides and
reads the pull request's changes to `.tessera/moves`, where each drafted retirement or relink is one line.

For a branch whose effects must wait for a review, a contributor's or an agent's, use drafting (UG-3).

## 5. Sharing more than a branch

- Worktrees of one clone are safe. Each takes its numbers on the remote like a clone of its own, and the hooks are
  shared.
- Two branches that add rows to the same table file merge by themselves once the block `tessr setup converge` writes
  into `.gitattributes` is committed. A file whose rows are headings can still conflict: keep both rows.
- Another numbering tool, such as `adr new`, works beside Tessera through the adoption: the hook refuses its file
  until you run `tessr adopt`, which checks on the remote that nobody took the number.
- Several repositories can cite each other, each under its Scope (UG-8).
- After a rename of your Default branch, each clone fetches and runs `git remote set-head origin --auto`. A move to
  another git host must take the ledgers along, which an ordinary push of your branches leaves behind (UG-17).

Tessera works with any git host that accepts its refs beside your branches. Only the ready-made pull request check is
GitHub's.

More: `tessr explain UC-4` answers nineteen team questions one by one.
