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
- a rebase, a squash or a cherry-pick breaks no number. It can move what a Citation means: see below.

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

- the one you cited before the rebase: run the first command, and commit the line it rewrites;
- the one the line names now: do nothing.

The hook says it once, and CI cannot say it: CI never sees the commits you had before. To ask again, run `tessr check
--was <commit>`, with the tip your branch had. `git reflog` lists it.

A `git merge --squash` is refused before its commit, with the same choice. If you meant what the line names now, `git
reset --soft HEAD && git commit` commits the staged files as your own writing. Every other check still runs.

A cherry-pick runs none of these hooks. Run `tessr check --was <commit>` after it, with the commit you picked.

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
command that fetches the Default branch and records it. `tessr check`, the commit hook and every command that writes
refuse until you run it.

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
