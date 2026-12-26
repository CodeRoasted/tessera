# UG-3 — Drafts: let an agent work, and validate it yourself

A number once taken stays taken, a name once bound stays bound, and both happen on your remote the moment the command
runs. That is what makes ids safe across branches. It also means a mistake is shared at once.

Drafting removes that. On a branch that drafts, nothing anyone runs takes a number, binds a name or ends a document
for anyone else. Tessera refuses whatever would, and the pull request stays red until you review the branch and
validate it.

If you let an agent handle Tessera for you, you should probably draft. The same holds when you do not know Tessera
well yet and are afraid of breaking things.

In depth: UGD-3 (provisional ids, the Moves file, drafting every act, the validation, every case of a conflict).

## 1. The route of a drafting branch

Here the repository `acme` has a Registry `decisions`, with `DEC-1` and `DEC-2` on `main`.

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n\n## Decision\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Poll for jobs\n\nWorkers poll the jobs table.\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
-->
<!-- replay: in acme -->

1. Before the work starts, switch to a branch, start drafting there, and commit the line:

   ```
   $ git switch -c agent-work
   $ tessr draft start
   drafting: every act of this tree is drafted from now on
   wrote .tessera/moves (not committed)
   wrote .tessera/.gitattributes (not committed)
   next: git add .tessera/moves .tessera/.gitattributes && git commit -m "Draft every act" -- .tessera/moves .tessera/.gitattributes
   $ git add .tessera
   $ git commit -m "Draft every act"
   ```

   The line `drafting` now heads `.tessera/moves`. On your Default branch, `tessr draft start` is refused.

2. Work, or let the agent work. A mint writes its file under a Provisional id and spends no number:

   ```
   $ tessr mint decisions "Cache reads"
   DEC-draft-7f36d2-1	docs/decisions/DEC-draft-7f36d2-1.md	(provisional)
   ```

   An agent that writes several records at once gives each further title after `--also`: `tessr mint decisions
   "Cache reads" --also "Queue writes"` takes them in the order typed, all or none, and outside a draft grants their
   numbers in one Ledger commit.

   The Provisional id can be cited like any id. An adoption, a declared name and a retirement are drafted the same
   way, each as a line of `.tessera/moves`. While you draft, the plan of each act, `--plan`, ends with a `drafted:`
   line saying it is granted at `tessr draft stop`, never now:

   ```
   $ tessr retire DEC-2 --force --reason "Replaced by a queue"
   DEC-2	retired	Replaced by a queue
   drafted in .tessera/moves (not committed): retire	DEC-2	0		Replaced by a queue
   ```

   The commit hook lets the drafts through, and counts them in a notice:

   <!-- replay
   draft=$(basename docs/decisions/DEC-draft-*.md .md)
   printf '# %s — Cache reads\n\nReads go through a cache in front of the store DEC-1 chose.\n' "$draft" > "docs/decisions/$draft.md"
   printf '\nReads are cached as %s says.\n' "$draft" >> docs/decisions/DEC-1.md
   git add .
   -->
   <!-- replay: shows git commit -q -m "Cache reads" 2>&1 | grep -A1 notice -->

   ```
   $ git commit -q -m "Cache reads" 2>&1 | grep -A1 notice
   tessr: notice[draft]: branch agent-work drafts every act and holds 1 draft and 1 drafted act
     next: when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; nothing is granted until the draft is validated
   ```

3. Push the branch and open a pull request. Its check refuses the line `drafting` and each Provisional id, so the
   pull request stays red. That is the checkpoint: nothing merges before you have looked.

4. Review the branch: its diff, and the plan of the validation, which lists the number each draft would get, each
   Citation it would rewrite and each ending it would record, and writes nothing:

   ```
   $ tessr draft stop --plan
   read from origin (not fetched): default branch main unchanged
     decisions  ledger unchanged
   configuration: default branch at f89760048ae4
   would grant DEC-draft-7f36d2-1 -> DEC-3 docs/decisions/DEC-3.md
   would rewrite DEC-draft-7f36d2-1 -> DEC-3 docs/decisions/DEC-1.md:7:21
   would retire DEC-2 "Poll for jobs", reason "Replaced by a queue"
   endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it after the landing
   decisions: computed against ledger 6d045c4b0810e56953df1105ae821931e7c35b8e
   drafting: nothing above is written until the draft is validated, which also deletes the line "drafting" at .tessera/moves:1
   digest 1670feece421d804
   next: once its owner has reviewed the draft: tessr draft stop --digest 1670feece421d804
   ```

5. Validate. `tessr draft stop` gives the drafts their numbers, rewrites what cites them, and deletes the line
   `drafting`:

   ```
   $ tessr draft stop
   fetched from origin: default branch main unchanged
     decisions  ledger unchanged
   configuration: default branch at f89760048ae4
   granted DEC-draft-7f36d2-1 -> DEC-3 docs/decisions/DEC-3.md
     rewritten in docs/decisions/DEC-1.md
   endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it after the landing
   drafting: validated; this branch drafts every act until the commit below
   wrote .tessera/moves (not committed)
   next: git add .tessera/moves docs/decisions/DEC-1.md docs/decisions/DEC-3.md docs/decisions/DEC-draft-7f36d2-1.md && git commit -m "Validate the draft" -- .tessera/moves docs/decisions/DEC-1.md docs/decisions/DEC-3.md docs/decisions/DEC-draft-7f36d2-1.md; until this commit, the branch still drafts and cannot land; land that commit on main (merge or pull request), then record its drafted act there: tessr sync
   ```

   Run the `next:` line. If the validation is refused halfway, by a remote out of reach for instance, the line stays
   and the same command resumes.

   <!-- replay
   git add -A .tessera docs && git commit -q -m "Validate the draft"
   -->

6. Merge the branch, here as a squash. Then run `tessr sync` on your Default branch: it records the endings the branch
   drafted, here the retirement of `DEC-2`:

   <!-- replay
   git switch -q main && git merge -q --squash agent-work && git commit -q -m "Cache reads" && git push -q origin main
   -->

   ```
   $ tessr sync
   fetched from origin: default branch main unchanged
     decisions  ledger unchanged
   configuration: default branch at c1df2e462aed
   recorded retire	DEC-2	0		Replaced by a queue in decisions
   deleted drafted line retire	DEC-2	0		Replaced by a queue (recorded)
   next: git add .tessera/moves && git commit -m "Record what tessr sync wrote" -- .tessera/moves && git push origin main
   ```

To drop the work instead, delete the branch. Nothing was taken, so nothing is left behind.

## 2. What drafting guarantees, and what it does not

While a branch drafts, no command writes a Ledger of your remote, whoever runs it. A command that would is refused
before it writes anything:

<!-- replay
git switch -q -c second-work && tessr draft start > /dev/null
-->
<!-- replay: shows tessr retire DEC-1 --now --reason "Obsolete"  # exits 1 -->

```
$ tessr retire DEC-1 --now --reason "Obsolete"  # exits 1
tessr: error[E-DRAFT-SHARED]: --now: this tree drafts, and this command writes what others share, which nothing does before the draft is validated; expected a tree that does not draft, found the line "drafting" at .tessera/moves:1.
  next: tessr retire DEC-1 --reason Obsolete
```

Two commands of a drafting branch write to your remote: `tessr system identity`, which creates the ref of the
repository's fingerprint and takes no number, and `tessr draft stop`, which validates your drafts. The instructions
`tessr setup agents` writes tell an agent to keep drafting and never run it unless you ask.

This is a safeguard, and it is no permission system. An agent with a shell can run any command you can, `tessr draft
stop` included. What holds it back is your review, since its pull request stays red until a validation lands. To make
it a permission, deny `tessr draft stop` in your agent host's own permissions.

A repair that cannot wait runs from a tree that does not draft, such as another worktree of your Default branch.

## 3. Drafting one document, without the mode

You can draft a single document on any branch:

<!-- replay: not run: a synopsis, whose Registry and title are the reader's -->

```
tessr mint <registry> "<title>" --provisional
```

Use it when you are offline and `tessr mint` cannot reach the remote, when you rework many documents on a long branch
and do not want to spend numbers on ones you may drop, or when you cannot push to the remote and someone else will
give the number. `tessr sync --plan` shows the number each draft would get, and `tessr sync` gives them and rewrites
every place that cites them. A Provisional id cannot land on your Default branch: the check refuses it there, and CI
refuses it on a pull request.

## 4. Drafting for a whole team

`policy.draft = "all"` in the configuration on your Default branch makes every branch of every clone draft every act,
with no line to write and no branch to switch to. What a drafting branch refuses is refused there, and `tessr draft
stop` alone takes numbers. The policy is read from your Default branch, so it is turned off the way it was turned on:
by a commit that sets it back to `"endings"`, landed there. A repair that needs `--now` waits for that landing.

More: `tessr help draft start`, `tessr help draft stop`, `tessr help sync`, `tessr explain UC-5.17`, `tessr explain
UC-1.20`.
