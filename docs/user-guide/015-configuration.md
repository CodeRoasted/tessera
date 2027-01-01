# UG-15 — Configuration

You declare your registries in one file, `.tessera/registries.toml`, written by hand or drafted by `tessr init`, and
committed in your repository. Tessera reads it from your Default branch and refuses every defect, naming the file,
the key, what it expected and what it found.

In depth: UGD-15 (every key and rule); detection is UGD-2's.

## 1. Changing it

1. Edit the file on a branch.
2. Run `tessr setup validate --worktree` until it prints `valid (worktree)`:

   <!-- replay
   git init -q --bare -b main acme.git
   mkdir acme && cd acme && git init -q -b main
   mkdir -p docs/decisions
   printf '# DEC-1 — Use Postgres\n' > docs/decisions/DEC-1.md
   git add . && git commit -q -m "Decisions"
   git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
   tessr init --defaults > /dev/null
   git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
   tessr init > /dev/null
   printf '\n[registries.rulings]\nprefix = "DEC"\ntitle = "Rulings"\ncounter_start = 1\n\n[registries.rulings.storage]\nkind = "directory"\npath = "docs/rulings"\n' >> .tessera/registries.toml
   -->
   <!-- replay: in acme -->

   ```
   $ tessr setup validate --worktree  # exits 1
   tessr: error[E-CONFIG-SEMANTIC]: .tessera/registries.toml#registries.rulings.prefix: prefix already used by another registry; expected a prefix unique across registries, found "DEC", also the prefix of registries.decisions.
     next: choose a different prefix for one of the two registries
   ```

3. Commit it and land it on your Default branch, through a pull request when the branch is protected. Then run `git
   fetch`.
4. Run `tessr setup converge`. It creates what each new Registry needs, its folder and its Ledger, and never deletes
   anything. It asks you, at a terminal, before it starts a Registry's numbers (UG-1.2).

`check` judges your branch by your edit at once. Nothing is created from it until it lands.

`tessr setup declare <folder> --prefix <PREFIX>` writes a Registry's tables for you, and `tessr setup detect` proposes
the naming, the exclusions and the shape that fit the files already there. Each takes `--plan`.

## 2. A minimal file

<!-- replay: not run: a file the reader writes -->

```toml
schema = <schema>

[project]
name = "notes"

[allocator]
remote = "origin"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
file_name = "{PREFIX}-{n:03}-{title}.md"
```

## 3. The keys you set most

| Key | What it holds |
|---|---|
| `schema` | the configuration's schema, the number that `tessr init --plan` prints in a repository with no configuration |
| `project.name` | the project's name, lowercase |
| `project.scope` | the name another repository cites yours under (UG-8) |
| `project.default_branch` | in Local mode only, the branch whose configuration judges, since no remote names one (UG-17) |
| `allocator.remote` | the remote that holds the ledgers, or `""` to work with no remote (UG-17) |
| `registries.<key>` | one table per Registry. The key names its Ledger and is permanent |
| `registries.<key>.prefix` | the prefix of its ids, uppercase, unique |
| `registries.<key>.title` | a display title; changing it needs no Ledger act |
| `registries.<key>.counter_start` | where its numbers start |
| `registries.<key>.lifetime` | `"durable"`, the default, or `"temporary"` (UG-13) |
| `registries.<key>.storage.kind` | `"directory"`, one file per document, or `"file"`, one row per Entry (UG-12) |
| `registries.<key>.storage.path` | the folder or the file; `.` for the repository root |
| `registries.<key>.storage.file_name` | how files are named, default `"{PREFIX}-{n}.md"` (UG-16) |
| `registries.<key>.storage.candidates` | which files are documents: `"all"`, `"named"` or `"numbered"` (section 4) |
| `registries.<key>.storage.exclude` | documents of the folder that are no records of this Registry (section 4) |
| `registries.<key>.shape` | what each document must hold (UG-14) |
| `registries.<key>.document` | your own section labels as addresses (UG-16) |
| `registries.<key>.check_links` | `false` leaves the relative links of this Registry's files unjudged |
| `registries.<key>.reused` | the numbers history gave to two documents, each read from the commit that deleted its earlier document; `tessr setup declare --reused` writes it (UG-18) |
| `citations.exclude`, `citations.history`, `citations.debt` | files not read, files read and never judged, files judged and never blocking (UG-2) |
| `links.untracked` | patterns of link targets that only your build writes |
| `global` | the glossary of declared names (UG-12) |
| `scopes.<scope>.url` | another repository this one may cite (UG-8) |
| `policy.adopt_on_commit` | `true` makes the commit hook give a number to each staged file that has none and that `exclude` does not list, without asking |
| `policy.draft` | `"all"` makes every branch draft every act (UG-3) |
| `mcp` | the agent hosts admitted to the MCP door, and the bounds of its answers (UG-6) |
| `horizon.start` | the commit behind which Tessera reads nothing (UG-18) |

`policy` and `mcp` are read from your Default branch only: a branch cannot admit an agent host or turn on adoption
for itself.

An unknown key is refused everywhere. The full rule of each key is the JSON Schema that ships inside the `tessr`
package, `tessera-config-<schema>.json`, and each refusal names the key, what was expected and what was found.

## 4. Which files a Registry holds

A directory Registry's candidates are the `.md` files under its path, at any depth. A file named `README.md`,
`index.md`, `template.md` or `_template.md` is never one, unless `include` lists it. A candidate with no number is
refused in the change that adds it, until you adopt it or exclude it.

A folder may hold documents that are no records, such as meeting notes. List them in `exclude`, in the same commit as
the file:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"
exclude = ["meeting-notes.md", "notes/**"]
```

Each item is relative to the Registry's path: a file, or a folder and everything below it with `/**`. The document stays
where it is, takes no number, and its citations and links are still judged.

`include` in the storage table lists exact paths, relative to the Registry's path, that are candidates whatever their
name:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.roadmap.storage]
kind = "directory"
path = "docs"
candidates = "named"
include = ["roadmap.md"]
```

A Registry of one document is declared this way, and so is an `index.md` that is a document like its siblings. A path
`exclude` also covers is refused. A listed path the tree does not hold is no candidate and raises no finding.

When the Registry shares its folder with files that are not its own, set `candidates = "named"` in its storage table:
only the files the template names are then candidates. The repository root takes that setting alone. `tessr setup
declare <folder> --candidates named` writes it, and `setup declare` writes it by itself where a folder below holds a
numbering of its own, so a Registry inside another's folder is declared by two commands, in either order. A
file then belongs to the innermost Registry whose folder holds it, unless it is a candidate of an
outer one alone, which lists it in `include`.

When the records of a folder are numbered in names of several forms, set `candidates = "numbered"`: every file whose
name holds a number is then a candidate, under that number, and keeps its name. The template still names the new files.
`tessr setup declare <folder> --candidates numbered` writes it, and so does a `y` to the question that `init`, `setup
declare` and `setup detect` ask about such a folder. Each number is then the document's for good, so read the files the
question names.

## 5. When the schema changes

A `tessr` works with one schema, the number on the configuration's first line. After an upgrade that raises it, `tessr
check` refuses your configuration at that line, and its `next:` gives the new number. Moving to it is one commit, the
schema bump, made with the new `tessr` alone:

1. Change the line to the number the `next:` gives.
2. Run `tessr check`. The new `tessr` reads the history your former one wrote, so each Citation keeps the meaning it
   had, and one that lost it is named.
3. Commit, and land the commit on your Default branch. With a protected Default branch, commit it on a branch and open a
   pull request. When your CI pins a version of `tessr`, move the pin in the same commit.

<!-- replay: not run: the reader's repository holds the schema of an earlier tessr -->

```
$ tessr check  # exits 1
1 finding in 1 file
tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#schema: unsupported value; expected <schema>, found <n>.
  next: set schema = <schema>
$ git switch -c schema-bump
$ git commit -m "Move the configuration to schema <schema>" .tessera/registries.toml
$ git push -u origin schema-bump
```

You need no identity baseline (UGD-7.1), and one you declared stays as it is. Repair a finding on a document, such as an
Entry longer than the new schema allows, in the same commit. Any other change to the configuration lands after the bump.

When the `next:` gives a lower number than the file's, or asks you to upgrade `tessr`, your configuration is newer than
your `tessr`. Upgrade `tessr` (UG-1.6) and leave the number as it is: lowering it would change the file for your whole
team. The same holds when your Default branch is the newer one and your own branch is still older: upgrade first.

Until the bump lands on your Default branch, the new `tessr`:

- fetches as before, with `tessr system fetch` or the fetch `tessr check` makes, and reads your working tree's
  configuration in place of the Default branch's. The configuration line reads `worktree (default branch at schema
  <n>, this tool reads schema <m>)`;
- judges the bump with its own configuration (UGD-7.1);
- refuses every command that writes a Ledger or a tracked file, `E-CONFIG-SCHEMA` at the Default branch's `schema`
  key, after any fetch it makes: `tessr sync`, `tessr draft stop`, `tessr mint`, `tessr retire`, `tessr adopt`,
  `tessr setup converge` and the `tessr ledger` commands. Land the bump first.

More: `tessr help setup validate`, `tessr help setup declare`, `tessr help setup detect`, `tessr help setup
converge`, `tessr explain UC-3.13`.
