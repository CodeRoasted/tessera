# UG-1 — Start here

Tessera (`tessr`) keeps a set of numbered documents coherent: decision records, specifications, plans, a glossary.
Without it, two branches each create their own `DEC-7`, and a reference keeps pointing at a section that was renamed.

With it:

- every document, and every section in it, has an Address that no other branch can take;
- writing an id in a text, such as `DEC-4` in a sentence, is a Citation, and the commit hook refuses a commit whose
  Citation leads nowhere;
- from any Address you hop one step, to what it cites and to what cites it. Your editor follows a Citation on F12, and
  your agent asks `tessr brief` where it would otherwise grep.

Tessera needs no server and no account. It uses your own git remote, fetches from another repository only when you
declare that repository's Scope (UG-8.5), and sends nothing anywhere else. Your documents stay plain markdown files, and
stay so if you uninstall it.

## 1. Install

You need Python 3.12 or later and git 2.34.1 or later, on Linux, macOS or Windows. On Windows, your git must be Git
for Windows. Inside WSL, `tessr` runs as on Linux. To run it as root, you need a git that checks who owns a clone
(UG-19.1).

<!-- replay: not run: the reader installs tessr with it, from the network, before the replay's folder exists -->

```
uv tool install tessr
```

The newest build of `main`, ahead of the releases, is `uv tool install git+https://github.com/CodeRoasted/tessera`,
and moving from it to the releases is `uv tool install --reinstall tessr`.

Without `uv`, install it into a virtual environment: `python3 -m venv ~/.venvs/tessr`, then
`~/.venvs/tessr/bin/python -m pip install tessr`, and put `~/.venvs/tessr/bin` on your `PATH`. On Windows, the command is `python` and the folder is `Scripts`, in place of `python3` and `bin`.
`tessr --version` prints the version you have.

## 2. The first minutes

Your repository has a remote `origin` whose Default branch is `main` below, with at least one commit pushed to it.
A repository with no remote works too (UG-17.4). Here it holds a folder `docs/decisions` with only a `README.md` in it,
where your decision records will go.

1. Tell git which branch is the remote's default. A clone made with `git clone` already knows. In a repository made
   with `git init` and `git remote add`, run this once. Until you do, Tessera asks `origin` again after each
   fetch, and while `origin` does not answer, `tessr check`, `tessr status` and every command that takes a number or
   writes a Ledger refuse with `E-CONFIG-SOURCE`:

   <!-- replay
   git init -q --bare -b main acme.git
   mkdir acme && cd acme && git init -q -b main
   printf '# acme\n' > README.md
   mkdir -p docs/decisions && printf '# Decisions\n\nOne record per decision.\n' > docs/decisions/README.md
   git add . && git commit -q -m "First commit"
   git remote add origin ../acme.git && git push -q origin main
   -->
   <!-- replay: in acme -->

   ```
   $ git remote set-head origin --auto
   ```

2. Run `tessr init` at a terminal. It asks what to declare, each default in brackets, and Enter keeps it:

   <!-- replay: at a terminal -->

   ```
   $ tessr init
   Project name [acme]
   Scope [acme] (from origin's URL)
   docs/decisions: 0 files. Declare it as a registry? [Y/n]
     key [decisions]
     prefix [DEC]
     title [Decisions]
   drafted .tessera/registries.toml
   default branch: main
   drafted decisions at docs/decisions: 0 files, {PREFIX}-{n}.md
     1 excluded
   wrote .git/hooks/pre-commit
   wrote .git/hooks/pre-merge-commit
   wrote .git/hooks/post-merge
   wrote .git/hooks/post-rewrite
   wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers
   next: git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push origin main && tessr init
   ```

   A Registry is a numbered collection of documents, such as your decision records. `init` proposes one for each
   folder of documents it recognises, and says nothing of a folder of unnumbered files beside it; a `README.md` is never
   a document. In a repository with no such folder, it offers `docs/adr` instead. When your folders hold only prose it
   neither recognises nor finds numbered, it asks the same, with no as its default. When a folder holds files numbered
   with a prefix, such as `RFC-1.md`, it may ask whether to declare it, exclude it or judge it as it stands: answer
   `declare`, since Enter declares nothing. When your folders already hold documents, UG-2 covers that case.

   `init` drafts the configuration and writes the commit and merge hooks, which run `tessr check` on every commit and
   merge from now on. It also sets your clone's git so that `git fetch` and `git pull` bring the numbers along with
   your branches.

3. Do what the `next:` line says: commit the configuration and push it, then run `tessr init` again. It creates each
   Registry's folder and its Ledger, the record of every number the Registry grants. It first asks whether to start
   their numbers on `origin`:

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
   unchanged .git/hooks/pre-commit
   unchanged .git/hooks/pre-merge-commit
   unchanged .git/hooks/post-merge
   unchanged .git/hooks/post-rewrite
   unchanged remote.origin.fetch
   for coding agents: instructions, skills and the Claude Code plugin
   next: tessr setup agents
   ```

   Answer `y` when the repository's numbers are yours to start. In a fork or a copy, answer no: its numbers are given
   elsewhere, and a new Ledger would give them a second time (UG-17.1). After a Ledger was lost, answer `y` only once no
   clone holds it any more. You are asked once for each Registry, so again when you declare another one. Until you
   answer, `tessr init` still sets up everything else, in a teammate's clone or in CI, and says which Registry waits.

   When `main` is protected, the push is refused: land the file through a pull request, then run `git fetch` and
   `tessr init`.

4. Take a number. To mint is to take the next one, which no other clone, branch or agent can get:

   ```
   $ tessr mint decisions "Use PostgreSQL"
   DEC-1	docs/decisions/DEC-1.md
   ```

   Write the record in that file under a heading `## Decision`, then commit it:

   <!-- replay
   printf '# DEC-1 — Use PostgreSQL\n\n## Decision\n\nStore jobs in PostgreSQL.\n' > docs/decisions/DEC-1.md
   -->

   ```
   $ git add docs/decisions/DEC-1.md
   $ git commit -m "DEC-1: Use PostgreSQL"
   ```

5. Cite it. In any text file of the repository, write the id: `DEC-1` for the document, `DEC-1.decision` for its
   section headed "Decision". In a markdown file, an id written as code is an example and cites nothing. Mint a second
   record, and write in it a line that cites the first, and one that cites a record nobody took:

   ```
   $ tessr mint decisions "Cache reads"
   DEC-2	docs/decisions/DEC-2.md
   ```

   <!-- replay
   printf '\nReads go through a cache in front of the store DEC-1.decision chose,\nand expire as DEC-7 says.\n' >> docs/decisions/DEC-2.md
   -->
   <!-- replay: shows cat docs/decisions/DEC-2.md -->

   ```markdown
   $ cat docs/decisions/DEC-2.md
   # DEC-2 — Cache reads

   Reads go through a cache in front of the store DEC-1.decision chose,
   and expire as DEC-7 says.
   ```

6. Commit. The hook runs `tessr check` on what you stage. A Citation of a record that does not exist is refused, and
   the commit is not made:

   ```
   $ git add docs/decisions/DEC-2.md
   $ git commit -m "DEC-2: Cache reads"  # exits 1
   ```

   The hook prints what `tessr check --tree staged` prints:

   <!-- replay: shows tessr check --tree staged  # exits 1 -->

   ```
   $ tessr check --tree staged  # exits 1
   1 finding in 1 file
   tessr: error[E-CITE-UNKNOWN]: docs/decisions/DEC-2.md:4:15: DEC-7 was never allocated, though the ledgers were just fetched; expected an id up to DEC-2, found DEC-7.
     did you mean: tessr brief DEC-2
                   "Cache reads"
     did you mean: tessr brief DEC-1
                   "Use PostgreSQL"
     next: correct the id
   stamp: staged d50991f26dc7, 1 path differs (44fcd202d537) · default branch 7a282456ee27 · ledgers c3a8732fff28 (fetched by this run)
   ```

   The last line, `stamp:`, says what the check read: the tree it judged, the configuration and the numbers (`tessr
   explain stamp`). Another clone may have taken `DEC-7` since you last fetched. So before the hook refuses a commit
   only for numbers your clone has not seen, it fetches the numbers once and judges again. Here the fetch brought no
   `DEC-7`: nobody ever took that number, and the id is wrong. Correct it, stage, and commit again:

   <!-- replay
   printf '# DEC-2 — Cache reads\n\nReads go through a cache in front of the store DEC-1.decision chose,\nand expire after 30 seconds.\n' > docs/decisions/DEC-2.md
   -->

   ```
   $ git add docs/decisions/DEC-2.md
   $ git commit -m "DEC-2: Cache reads"
   $ git push origin main
   ```

7. Ask what a record holds, what it cites and what cites it: `tessr brief DEC-1` (UG-4).

## 3. When a command refuses

Every refusal has the same shape: `tessr: error[<CODE>]: <where>: <what is wrong>; expected <x>, found <y>.`, then a
`did you mean:` line for each near candidate, then a `next:` line that says what to do. Do what `next:` says before
anything else. `tessr explain <CODE>` prints what a code means.

The exit code says whose problem it is:

| Exit | Means |
|---|---|
| 0 | nothing is wrong |
| 1 | refused: your files, the configuration or the request has a defect |
| 2 | Tessera could not judge: git, the remote, the engine or the clone's history is missing or out of reach. No file of yours is wrong |

UG-7 says more about a refused commit.

## 4. The rule behind most surprises

Tessera gives numbers by the configuration of your Default branch, as your clone last fetched it. A Registry declared
only on your branch gives none yet. `tessr check` alone judges your files by the configuration beside them. Numbers live
in the Ledger, on your remote and outside every branch. `git fetch` and `git pull` bring them in a clone where `tessr
init` or `tessr setup hooks` ran; `tessr system fetch` brings them alone.

Most commands that write take `--plan`, which prints what the command would do and writes nothing.

## 5. The map

The chapters go from what every user needs to what few will read. Each one stands alone.

| Chapter | Read it when |
|---|---|
| UG-2 | your repository already holds documents, and adopting them shows findings you cannot fix today |
| UG-3 | you want an agent, or yourself, to work on a branch that shares nothing until you validate it |
| UG-4 | you want to know what a document says, what it cites and what cites it |
| UG-5 | you want citations to read as links in your editor |
| UG-6 | you hand the repository to a coding agent |
| UG-7 | a commit, a merge or a command is refused |
| UG-8 | you cite a section, or reword a heading that others cite |
| UG-9 | you move, replace or end a document |
| UG-10 | several people share the repository |
| UG-11 | you want every pull request checked |
| UG-12 | you want a glossary whose terms are checked |
| UG-13 | you want a task list whose entries end |
| UG-14 | every document of a Registry must hold the same sections |
| UG-15 | you edit `.tessera/registries.toml` by hand |
| UG-16 | you rename a Registry's files, move them, or change how sections are addressed |
| UG-17 | you need to know where numbers live, or work with no remote |
| UG-18 | a number was given wrongly, or you leave Tessera |
| UG-19 | the engine misbehaves, or you script `tessr` |
| UG-20 | you look up an error code |
| UG-21 | you write a client of the engine |

The manual ships with `tessr`, so it always matches the version you run:

- `tessr help` lists the commands, and `tessr help <command>` describes one and ends with examples;
- `tessr explain cases` lists the questions users ask, by situation, and `tessr explain UC-3.3` prints one answer;
- `tessr explain <word>` defines a word `tessr` prints, such as pending or stamp.

## 6. Upgrading and uninstalling

`tessr` has no command that upgrades it. Install the new commit over the one you have:

- with `uv`, `uv tool install git+https://github.com/CodeRoasted/tessera@<commit>`;
- with `pip`, in the virtual environment of section 1, `~/.venvs/tessr/bin/python -m pip install --force-reinstall
  git+https://github.com/CodeRoasted/tessera@<commit>`. Without `--force-reinstall`, `pip` keeps the build you have when
  both commits state the same version.

Then run `tessr setup agents` once per repository and commit what it changes, run `tessr setup hooks` in each clone, and
move your CI's pin to the same commit. Keep one version across a team: two versions rewrite each other's files.

When `tessr check` then refuses the configuration with `next: set schema = <n>`, compare `<n>` with the number in the
file:

- `<n>` is higher: follow UG-15.5. It is one line, in one commit.
- `<n>` is lower, or `tessr check` asks you to upgrade `tessr`: a colleague has already moved the configuration. Upgrade
  your `tessr`, and never lower the number.

A list of patterns, or a storage's `include`, longer than 128,000 characters, which an earlier `tessr` read, is refused
too (UGD-15.4), and a commit of your history that holds one counts as one that `tessr` cannot read.

To uninstall, remove the hooks from each clone first, because a hook that no longer finds `tessr` refuses every
commit: `cd "$(git rev-parse --git-path hooks)" && rm -f pre-commit pre-merge-commit post-merge post-rewrite`.
Remove the lines `init` added to
your clone's git, so that `git fetch` stops asking for the Ledger: `git config --unset-all remote.origin.fetch
'^\+refs/tessera/'`. Then `uv tool uninstall tessr`, or delete the virtual environment.
To remove Tessera from the repository itself, see UG-18.
