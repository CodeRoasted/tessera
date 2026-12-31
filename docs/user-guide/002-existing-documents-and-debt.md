# UG-2 — Documents you already have, and their debt

You installed Tessera in a repository that already holds documents. Tessera takes them where they are: no file is
renamed or edited. You decide which folders are registries. The references that are already broken are kept as debt:
counted, never blocking.

In depth: UGD-2 (what detection proposes, every line it prints, and which existing files a new Ledger adopts).

## 1. Adopting what is there

`tessr init` proposes a Registry for each folder of documents it recognises. See the whole proposal first with `tessr
init --plan`, which asks nothing and writes nothing. Then run it at a terminal. Here the repository holds two decision
records, `docs/decisions/0001-use-postgres.md` and `docs/decisions/0002-cache-with-redis.md`, a `README.md` and a
`journal.md`:

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# Use Postgres\n\nStore jobs in Postgres.\n' > docs/decisions/0001-use-postgres.md
printf '# Cache with Redis\n\nCache what DEC-1 stores, and expire as DEC-9 says.\n' > docs/decisions/0002-cache-with-redis.md
printf '# acme\n\nStart with DEC-7, and read [the plan](docs/plan.md).\n' > README.md
printf '# Journal\n\nJanuary: DEC-8 drafted.\n' > journal.md
git add . && git commit -q -m "Documents"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
-->
<!-- replay: in acme -->
<!-- replay: at a terminal -->

```
$ tessr init
Project name [acme]
Scope [acme] (from origin's URL)
docs/decisions: 2 files. Declare it as a registry? [Y/n]
  key [decisions]
  prefix [DEC]
  title [Decisions]
debt: 4 findings in 3 files, kept as debt: counted, never blocking
  by code: E-CITE-UNKNOWN 3, E-LINK-TARGET 1
  by folder: root files 3, docs/decisions 1
  to pay it: tessr check --debt lists each finding with what to do
  to leave a folder out, or to keep it as history (read, never judged): add a pattern to citations.exclude or citations.history in .tessera/registries.toml
drafted .tessera/registries.toml
default branch: main
drafted decisions at docs/decisions: 2 files, {n:04}-{title}.md
  2 numbered, DEC-1 to DEC-2
wrote .git/hooks/pre-commit
wrote .git/hooks/pre-merge-commit
wrote .git/hooks/post-merge
wrote .git/hooks/post-rewrite
wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers
next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push origin main && tessr init
```

The draft takes the naming your files already follow, here `{n:04}-{title}.md`. Keep the proposed prefix to keep the
numbers your files state.

The draft departs from its defaults only on what your documents show, and it prints what it counted. When the prefix
it would take from the folder's name is not the one your documents write, it proposes theirs, on a line that names the
evidence:

<!-- replay: not run: a tree the reader holds, its counts their own -->

```
    prefix [RFC]: 34 links name a file of docs/decisions as RFC <n>, each its own number; 24 tokens RFC-<n> name 18 numbers the folder holds (the folder's name gives DEC)
```

The file names stating a prefix come first, then links whose text names the number of the file they target, then
tokens such as `RFC-0028` naming at least 3 numbers, all of the folder's. Evidence below that bar, or evidence that
contradicts itself, changes nothing: a `held:` line prints it, with the key that would declare it. A token written
with a space, as `RFC 29`, cites nothing, and a `held:` line counts those too.

Two more proposals rest on evidence. A single file such as `docs/roadmap.md`, with numbered sections that other files
link by their anchors, is drafted as a Registry of its own, holding that one document. And a `README.md` or `index.md`
in a declared folder is brought in when it has labelled sections and another file cites it: the draft lists it under
`include` (UG-15.4). With one of the two, a `held:` line names it and the line that brings it in.

When the names of a folder hold numbers that no template reads, `init` shows the first three and asks whether they are the
documents' own:

<!-- replay: not run: a question about a tree the reader holds -->

```
docs/adr: 3 files hold a number that {PREFIX}-{n}.md does not read: adr002-x.md as 2, adr003-y.md as 3, adr005-z.md as 5. Take each number from its name? The next document would be ADR-6. [y/N]
```

Answer `y` if a reader of your project would call the first one ADR 2. Enter takes nothing: a `names:` line says how to
take them later. Days such as `20240901-a.md` get the same question, since the next document would then be 20240902.

After its questions about folders, `init` judges your documents with the draft. The findings are your debt (section 2):
it asks nothing about them, and says how many there are, of which kind and in which folders. A file that it cannot read
whole gets a line of its own, `to mend:`. Mend it, commit it and run `tessr fix` before you commit the configuration.
The wrong references it then shows are debt like the others.

Run the `next:` line. Once the configuration is on your Default branch, the second `init` gives each file the number
its name states, and says how many:

<!-- replay
git add .tessera && git commit -q -m "Declare Tessera registries" && git push -q origin main
-->
<!-- replay: at a terminal -->

```
$ tessr init
unchanged .tessera/registries.toml
valid (default)
origin (../acme.git) holds no ledger of decisions. Start their numbers there? Answer no in a fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. [y/N] y
created ledger decisions refs/tessera/alloc/decisions
adopted 2 in decisions
unchanged .git/hooks/pre-commit
unchanged .git/hooks/pre-merge-commit
unchanged .git/hooks/post-merge
unchanged .git/hooks/post-rewrite
unchanged remote.origin.fetch
for coding agents: instructions, skills and the Claude Code plugin
next: tessr setup agents
```

The next `tessr mint` goes on from them:

```
$ tessr mint decisions "Queue jobs"
DEC-3	docs/decisions/0003-queue-jobs.md
```

For a folder `init` does not recognise, or files that follow a numbering of their own, declare the folder yourself:

<!-- replay: not run: a synopsis, whose folder and prefix are the reader's -->

```
tessr setup declare <folder> --prefix <PREFIX> --plan
```

Name one markdown file in place of the folder, and `setup declare` drafts a Registry holding that document alone.

It proposes the naming that fits your files and lists those with no number. Once the declaration is on your Default
branch, `tessr init` adopts the files whose names state a number and lists the others on a `not adopted:` line; `tessr
adopt <folder> --plan` shows the number each remaining file would get, and `tessr adopt <folder>` gives them. A file whose
name holds a number that the naming does not read is left aside, on a line of its own whose `next:` gives the ways out:
Tessera never gives such a document another number unless you name the file. An
adopted number is the document's for good, so read the plan. Where one declared folder lies inside another, `tessr
adopt` numbers each file in the innermost Registry that holds it (UG-15).

## 2. What debt is

An old repository cites documents that were never written and links files that are gone. Declaring a Registry makes
every one of those a finding, and a finding blocks a commit. You do not have to fix them first: `init` and `setup
declare` keep each file that holds one as debt, and ask nothing.

A file has one of four outcomes:

| Outcome | Citations read | Judged | Blocks a commit | Use it for |
|---|---|---|---|---|
| debt | yes | yes | no | documents you mean to correct later |
| history | yes | no | no | a changelog, a done log: old ids that must stay as written |
| excluded | no | no | no | fixtures, generated text |
| normal | yes | yes | yes | every other document |

Debt is held per file: the declaration writes each file holding a finding into `citations.debt` in
`.tessera/registries.toml`. While your Default branch holds no configuration, `setup declare` lists every such file, in its
folder or not, as `init` does.

To give a folder another outcome, edit that file: add a pattern such as `"docs/old/**"` to `citations.history` or
`citations.exclude`. The folder's files may stay in `citations.debt`, where they no longer count. To have a file block
again, delete its line there. Do it before you commit the draft, or later in a commit of its own on your Default branch.

## 3. Living with debt, and paying it down

Debt is still judged and counted. `tessr check` passes and says how much there is:

<!-- replay
git add . && git commit -q -m "DEC-3: Queue jobs" && git push -q origin main
-->

```
$ tessr check
✓ 0 findings
debt: 4 findings in 3 files, not counted in the verdict (tessr check --debt lists them)
stamp: worktree fd2cdd0af4e5 · default branch fd2cdd0af4e5 · ledgers 50fe5ffe435f
```

A commit that adds findings to a debt file passes and says so:

<!-- replay
printf '# Journal\n\nJanuary: DEC-8 drafted.\nFebruary: DEC-10 and DEC-11 drafted.\n' > journal.md
git add journal.md
-->
<!-- replay: shows git commit -q -m "Journal" 2>&1 | grep notice -->

```
$ git commit -q -m "Journal" 2>&1 | grep notice
tessr: notice[debt]: this commit adds 2 findings to the debt of journal.md (1 → 3)
```

Once the commit is on your Default branch, `tessr status` counts it too:

<!-- replay
git push -q origin main
-->
<!-- replay: shows tessr status | grep debt -->

```
$ tessr status | grep debt
debt: 6 findings in 3 files
```

To pay it down, list it. Begin with `E-CITE-IDENTITY` and `E-CITE-REMOVED`: these citations mislead a reader. Each debt
finding has the shape of an error, with its own `next:`:

<!-- replay: shows tessr check --debt 2>&1 | sed -n '/journal.md:3/,/next:/p' -->

```
$ tessr check --debt 2>&1 | sed -n '/journal.md:3/,/next:/p'
tessr: debt[E-CITE-UNKNOWN]: journal.md:3:10: DEC-8 is above this clone's view of the decisions ledger, last fetched at head c350bc9239aa; expected an id up to DEC-3, found DEC-8.
  did you mean: tessr brief DEC-3
                "Queue jobs"
  did you mean: tessr brief DEC-2
                "Cache with Redis"
  did you mean: tessr brief DEC-1
                "Use Postgres"
  next: tessr system fetch && tessr check --fetched --debt
```

`tessr fix <path>` writes the repairs that have exactly one answer in that file. A bare `tessr fix` never touches a
debt file.

When a file holds no finding any more, its item in `citations.debt` is refused `E-DEBT-STALE`, and `tessr fix` removes
it, as its `next:` says:

<!-- replay
printf '# Journal\n\nJanuary: a first decision drafted.\n' > journal.md
-->
<!-- replay: shows tessr check 2>&1 | grep -A1 E-DEBT-STALE -->

```
$ tessr check 2>&1 | grep -A1 E-DEBT-STALE
tessr: error[E-DEBT-STALE]: .tessera/registries.toml:24:3: journal.md is listed in citations.debt and holds no finding counted as debt; expected a file that holds debt, found a file with no such finding.
  next: tessr fix
```

The file is then judged like any other. `tessr fix` removes such an item before your configuration's first landing
too. Your commit then changes the configuration, so its hook judges every file, not only those you changed.

A declaration that leaves a debt file with no finding the gate judges drops its item in its own diff, and says so:
`dropped debt: <path> (no finding left)`, `would drop debt:` under `--plan`. That happens when a second `tessr setup
declare` writes `check_links = false` over a folder holding a file the first one listed. `tessr setup detect` drops such
an item the same way.

## 4. What debt does not cover

- A file in a Registry's folder that has no number. Debt covers a file's citations and links, never the file's own
  missing number: adopt it, or list it in the Registry's `exclude`.
- A new file. Debt is what your Default branch already holds, or what a declaration brings. A file you add later is
  fixed, recorded as history, or excluded.
- A draft's Provisional id (UG-3).

A large repository can be surveyed by an agent: the mapping skill that `tessr setup agents` writes has it propose each
Registry and print each plan. It never adopts and never commits.

More: `tessr explain UC-1` (installing over existing documents), `tessr explain UC-3.9`, `tessr help adopt`, `tessr
help setup declare`.
