# UGD-17 — The Ledger: status, numbers and the commit format

In depth for UG-17: every line and column of `tessr status`, who may take a number, the rule that decides which number
an Entry gets, and the files and messages of a Ledger commit.

## 1. The view `tessr status` reads

Each Registry's Ledger is the ref `refs/tessera/alloc/<registry>` on the remote that `allocator.remote` names. A
`git clone` does not bring the ledgers, and a `git fetch` brings them only in a clone where `tessr setup hooks` ran.
Every `tessr` command that mints, converges or syncs fetches the ledgers into your clone's view,
`refs/tessera/fetched/<remote>/*`. One that gives a number fetches your Default branch in the same run.

`tessr check`, `tessr brief` and `tessr resolve` read that view. They fetch the ledgers once when they meet a number
above it (UGD-7.1). `tessr check --tree staged`, which the commit hook runs, does so only for a commit refused for nothing
else, so a commit that passes never reaches the network. `tessr status` uses the view as last fetched, and fetches only
when nothing shows that the ledgers were fetched (section 2).

## 2. The lines of `tessr status`, in order

Read this section when `tessr status` prints a line or a column that the example of UG-17.1 lacks, or when you parse
or test its text output.

1. `mode: remote (<remote>)`, or `mode: local` in Local mode (UG-17.4).
2. `configuration: <source>`. It is byte for byte the `configuration:` line of every command that prints one (UGD-7.1).
3. `drafting: off`, or, in a tree that drafts every act (UGD-3), `drafting: on (<branch>)`, with `, not committed`
   while the line `drafting` stands in your working tree alone, and `, the line deleted from the working tree and still
   committed` while it stands in `HEAD`'s alone; `(detached HEAD)` with no branch checked out, and `drafting: on (every
   branch, as policy.draft says)` under `policy.draft = "all"`. While on, the next line, indented two spaces, names the
   validation for its owner: `nothing here is shared before its owner validates the draft: tessr draft stop --plan, then
   tessr draft stop --digest <digest>`. `--json` gives `drafting`, `{"on", "by", "branch", "committed",
   "working_tree"}`, `by` `"line"`, `"policy"` or null.
4. `registries:`, then a header row, then one row per declared Registry in key order, each indented two spaces. The
   columns are `KEY`, `PREFIX`, `COUNTER`, `PATH` and `TITLE`:
   - `COUNTER` is the highest number the Ledger ever granted, as last fetched. From the command line, `status` and
     `status <registry>` fetch the ledgers once when nothing shows they were fetched: no declared Registry's Ledger
     in the clone, outside Local mode, as in a fresh clone. A Registry whose Ledger is gone though this clone read it
     before shows `-` (UG-17.5). Any other whose Ledger is absent where the ledgers were fetched (another Ledger present,
     Local mode, or that fetch) is read as its projection (UGD-7.1.19): its `COUNTER` is the projection's counter, and a line after the registries' rows, `  <key> absent, judged as its
     initialisation`, one per such Registry in key order, says that no Ledger holds it yet. `tessr status
     <registry>` then prints `counter <n> (absent, judged as its initialisation)` and lists the projection's numbers;
     `--json` gives that Registry the projection's `counter` and `"projected": true`. Where the projection does not
     decide everything, `COUNTER` reads `-`, `tessr status <registry>` prints `counter none (no ledger; its
     initialisation does not decide everything)` and no number, and `status` ends with the `next:` `check` gives that
     Ledger's `E-CHECK-LEDGER`, the first such Registry's in key order. When the fetch fails and nothing else shows the
     ledgers were fetched, each reads `unknown`, and `status` ends with `next: tessr system fetch && tessr status`
     (`tessr status <registry>` for a Registry asked); `tessr status <registry>` then prints `counter unknown (ledgers
     not fetched)` and no count and no number. `--json` gives `counter` null and `fetched` false. The exit code is 0
     in every case.
   - `PATH` is the Registry's storage, a file or a directory.
   - `TITLE` is the one `registries.<key>.title` declares (UGD-15).
5. `global registry:`, then the Global registry's row (UG-12), in the same columns, with no header of its own. Its
   path is its declaring files, joined by `, `. Its title is the one `global.title` declares. The line and its row are
   absent when no Global registry is declared.
6. One line per ref under `refs/tessera/alloc/` that no Registry declares, each with its `next:` when it has one
   (UGD-16.2).
7. `debt: <n> findings in <m> files (+<k> since adoption)`, whenever `citations.debt` lists a file (UGD-8.2). It counts
   the debt findings of your Default branch, and says how their count moved since each file became debt; where a
   commit cannot be judged, it says so in place of a number (section 4).
8. The notices, last (section 5).

### 2.1. The columns that appear only when needed

Three columns join after `COUNTER` only when one row needs them. Every row then fills them.

| Column | Shown when | What it holds |
|---|---|---|
| `PENDING` | a Registry has a draft, an Entry written before its number is granted, waiting for `tessr sync` (UGD-3) | the count of what `tessr sync` would grant: the provisional ids your working tree states that the Ledger has not mapped, and the `adopt` lines and drafted adoptions of the Moves file whose file or row your working tree holds and no row binds (UGD-3). It counts drafts, never entries in the state `pending` (UGD-9) |
| `EPOCH` | a Registry's epoch, its count of resets, is above 0, after a reset (UGD-18) | its epoch |
| `RESETS` | a Registry has reset refs, after a reset (UGD-18) | the epochs of its reset refs joined by `, `, or `-` for none |

With one Provisional id pending:

<!-- replay
cat > land.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
cd "$1" && git init -q -b main
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
SCRIPT
mkdir -p alice/.tessera alice/docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' '' '[registries.tasks]' 'prefix = "TK"' 'title = "Tasks"' 'counter_start = 1' '' '[registries.tasks.storage]' 'kind = "file"' 'path = "docs/tasks.md"' '' '[registries.tasks.rows]' 'on = "heading"' 'level = 2' 'syntax = "{id} — {title}"' > alice/.tessera/registries.toml
printf '# Tasks\n' > alice/docs/tasks.md
sh -e land.sh alice
cd alice
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
tessr mint tasks "Ship it" > /dev/null
git add . && git commit -q -m "Two decisions and a task" && git push -q origin main
tessr mint decisions "Queue jobs" --provisional > /dev/null
-->
<!-- replay: in alice -->

```
$ tessr status | sed -n 5,7p
  KEY        PREFIX  COUNTER  PENDING  PATH            TITLE
  decisions  DEC           2        1  docs/decisions  Decisions
  tasks      TK            1        0  docs/tasks.md   Tasks
```

## 3. The layout, exactly

- Columns are separated by two spaces and padded to the widest cell of the column. The header and both blocks count,
  so the Global registry's row aligns with the others.
- `COUNTER`, `PENDING` and `EPOCH` are right-aligned. The others are left-aligned.
- `TITLE` comes last and is never padded. A title is a display string (UGD-15), so no line ends in a space or holds a
  tab.
- Widths count code points.
- Every line ends in LF.

A script reads `tessr status --json` instead. Its rows carry the same facts, each row's `title` among them, and the
text layout never changes its bytes (UG-19.4). UG-5.4 says where colour applies.

## 4. The debt line, exactly

- The findings are the debt findings of the Default branch's commit C, judged with C's configuration and the Ledger
  view as last fetched.
- `+<k>` says how they moved since each file first became debt: `+0` when nothing moved, `-3` when they fell.
- A file's adoption is the oldest first-parent commit of the Default branch, at the Horizon or after it, whose
  configuration lists the file while its first parent's does not. An item removed and listed again keeps its first
  adoption. A debt file moved whole keeps its old path's adoption.
- A commit is counted only where `tessr check --tree <that commit>` would give a verdict, exit 0 or 1. A commit whose
  configuration does not validate, or whose judgement stops with exit 2 (`E-CHECK-LEDGER` among them), has no count,
  never 0.
- When C has no count, the line names the files listed and nothing else: `debt: <m> files listed, findings unknown
  (tessr check --tree default cannot judge the default branch's commit)`.
- A file's adoption can lie beyond this clone's history, behind a shallow boundary or a graft, or be a
  commit with no count. The parenthesis then gives no number, and names each cause with its count: `(since
  adoption: unknown for <n> files, beyond this clone's history)`, `(since adoption: unknown for <n> files, whose
  adoption commit cannot be judged)`, or, both present, `(since adoption: unknown for <n> files: <a> beyond this
  clone's history, <b> whose adoption commit cannot be judged)`.
- After a move to a new schema, the age of a debt older than the move is not known: its adoption commit is of the
  older schema, so it cannot be judged, and has no count.
- `--json` adds `debt`: `{"judged", "findings", "files", "since_adoption", "commit", "by_file"}`. `judged` is false
  when C has no count; `findings` and `since_adoption` are then null. `since_adoption` is also null when any file's
  adoption count is unknown. `commit` is C's 40 hex digits. `by_file` holds one `{"path", "findings", "adopted",
  "at_adoption", "unknown"}` per listed file in path order: `findings` null when C has no count, `adopted` null when
  beyond this clone's history, `at_adoption` null when unknown, and `unknown` null, `"history"` (beyond this clone's
  history) or `"unjudged"` (an adoption commit with no count).

In Local mode, after a commit that added two findings to the one debt file, `journal.md`:

<!-- replay
cd ..
mkdir -p notes/.tessera notes/docs/notes
cd notes
git init -q -b main
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "notes"' 'default_branch = "main"' '' '[allocator]' 'remote = ""' '' '[registries.notes]' 'prefix = "NOTE"' 'title = "Notes"' 'counter_start = 1' '' '[registries.notes.storage]' 'kind = "directory"' 'path = "docs/notes"' > .tessera/registries.toml
printf '# NOTE-1 — First\n' > docs/notes/NOTE-1.md
printf '# Journal\n\nSee NOTE-7 and NOTE-8.\n' > journal.md
git add . && git commit -q -m "Declare Tessera registries"
tessr setup converge > /dev/null
printf '\n[citations]\ndebt = ["journal.md"]\n' >> .tessera/registries.toml
git commit -q -a -m "Record the journal as debt"
printf '# Journal\n\nSee NOTE-7 and NOTE-8.\n\nAlso NOTE-9 and NOTE-12.\n' > journal.md
git commit -q -a -m "Extend the journal"
-->
<!-- replay: in notes -->

```
$ tessr status
mode: local
configuration: default branch at dbe3771f0ade
drafting: off
registries:
  KEY    PREFIX  COUNTER  PATH        TITLE
  notes  NOTE          1  docs/notes  Notes
debt: 4 findings in 1 file (+2 since adoption)
```

## 5. How a notice reads

A notice is advice `tessr status` gives on the Default branch's commit C, the one the configuration line names. There
are five kinds:

- an age notice (UG-13.4);
- a links notice (UGD-7.1);
- a shape notice (UGD-14);
- a view notice, which says your Ledger view is behind (`tessr explain UC-4.7`);
- an agents notice. It alone reads your working tree: it names the files `tessr setup agents` wrote that name another
  configuration than your working tree's (UG-6.1).

Their form:

- Every notice is two lines: its head, `notice[<kind>]: <subject>: <finding>`, and its `next:`, indented two spaces.
- The subject is the Entry's Address and title for an age notice, and the Registry key for the links, shape and view
  notices. The agents notice has the files as its subject, `notice[agents]: <file>, <file>… name another
  configuration`, and `next: tessr setup agents`.
- The head names neither the Registry's path nor commit C. The registries table gives the path, and the configuration
  line gives the commit, `default branch at <12 hex>`.
- A notice repeats on every `status` while its cause stands.
- Notices are the last lines of `status`, after the Registry lines. They are sorted by kind (`age`, then `agents`,
  then `links`, then `shape`, then `view`), then by Registry key, then by number.
- After them, when a line of your Default branch's `.tessera/moves`, as last fetched, waits for `tessr sync` to
  record it, as a retirement drafted, committed and landed does, one more: `notice[moves]: .tessera/moves holds <n>
  lines tessr sync has not recorded`, `1 line` for one, and `next: tessr sync --plan`. `tessr check` of your working
  tree and of the staged tree, and the commit hook, print it too, after `tessr: `. It reads no network and changes no
  exit; `--json` holds `"moves": {"count": <n>}`, absent with no such line. A line your branch holds before it lands
  makes none: the branch's `notice[draft]` says it (UGD-3).
- A notice is no diagnostic. It has no error code, and `status` exits 0 with or without notices.
- In `--json`, `notices` holds them. Every notice but the agents notice carries `commit`, which is C. Each notice
  that names a Registry (links, shape or view) carries its storage as `path`. The agents notice carries `files` and
  `next`.

## 6. Who may take a number

Whoever may push to the remote may take a number. A mint is a push of its Ledger, outside every branch. So is every
act that writes a Ledger: `tessr adopt`, `tessr sync` and an act with `--now`. Tessera has no setting that names who
may mint. Your git host's permissions decide. A push they refuse is `E-ALLOC-REMOTE`, or `E-ALLOC-REMOTE-RULESET` when
a push ruleset of the host refused it (`tessr explain E-ALLOC-REMOTE-RULESET`).

### 6.1. Without push rights, draft

`tessr mint --provisional` writes your document under a Provisional id and writes nothing on the remote. `tessr draft
start` drafts every act of your tree (UG-3, UGD-3). A draft needs no right to push, and
`tessr mint` drafts offline too. `tessr retire` reads the remote.

Push your branch wherever you may, and open a pull request. Its check refuses each Provisional id,
`E-CITE-PROVISIONAL`, until someone who may push checks the branch out and runs `tessr sync`, or `tessr draft stop`
on a branch drafted with `tessr draft start` (UG-3). Either grants each
number and rewrites each Provisional id. That person then commits what it rewrote and pushes it to the branch, because
`tessr sync` stages nothing.

### 6.2. In a fork

A fork copies no ref under refs/tessera/, so the ledgers stay on the repository you forked. Make that repository the
remote your configuration names, and push your branches to the fork: `git remote rename origin fork && git remote add
origin <the URL of the repository you forked>`, then `git push fork <branch>`.

## 7. A Registry with no Ledger: `E-ALLOC-ABSENT`

Tessera never starts a Registry's numbers without the word of whoever owns them. A missing Ledger may be one nobody
started, one that a fork or a copy did not take along, or one that was deleted. In the last two, a new Ledger gives
again the numbers that the lost one gave and no file holds. Nothing in your clone tells the three apart.

| What your clone finds | What the command does |
|---|---|
| it saw a head of that Ledger before | `tessr setup converge` and `tessr draft stop` ask at a terminal whether to put that head back; everywhere else, refuses `E-ALLOC-REGRESSION` (UG-17.5) |
| it is shallow, and lacks the history that would show whether the numbers are taken | refuses `E-RESOLVE-SHALLOW`; run its `next:`, `git fetch --unshallow`, then the command again |
| another of its remotes holds the Ledger, or your Default branch holds a number added after the Registry's declaration | refuses `E-ALLOC-ABSENT`; its `next:` brings the ledgers, and `tessr explain E-ALLOC-ABSENT` gives the other ways out |
| none of these | `tessr init` and `tessr setup converge` ask at a terminal, one question for every such Registry, and so does `tessr draft stop` for those it writes in; everywhere else, refuses `E-ALLOC-ABSENT` |

`tessr init` is never refused for a missing Ledger. With no terminal, on another answer than `y`, in a tree that drafts,
and in the second and third rows, it does the rest, prints the refusal as `notice[ledger]` and exits 0.

Only `y`, in either case, starts the numbers: `yes` does not.

When the greatest number that your Default branch ever stated is in no file any more, a line before the question says so:
`the next number of adr will be 401: docs/adr/0400-x.md stated 400 until commit <12 hex>`. Its `next:` is the way out of a
number written by mistake: land `[registries.adr.reused] 400 = "<40 hex>"` in `.tessera/registries.toml` before you
answer, and the numbers go on from the greatest one left. With no terminal, the refusal carries the same line.

Local mode asks too. You are asked once for each Registry: when you install Tessera, then when a new declaration lands.
Until the answer, `tessr mint`, `tessr sync` and `tessr adopt` are refused in that Registry, and work in the others.
`tessr mint --provisional`, `tessr draft start`, `tessr check` and the commit hook work.

In the third row, a number at or below the counter of a floor ref or of a clear's witness does not count. In a fork,
the Ledger that granted the number is the upstream's.

`tessr setup converge --new-ledger <registry>` gives the answer in the command line, and starts a Ledger in the third
row too. It is for whoever owns the numbers: an agent, a script or CI types it only when told to. It serves a fork that
numbers on its own, a first install whose numbers you wrote by hand before its first convergence, and a Ledger that no
clone holds any more. In the third row it prints `notice[ledger]`, since a number granted elsewhere may be granted
again. For a Registry that has its Ledger, it is refused `E-CLI-USAGE`. Under `policy.draft = "all"`, land
`"endings"` first, and `"all"` again after it (UGD-3.9.3).

## 8. Which number an Entry gets

Read this section when a number is not the one you expected.

- `tessr mint` returns the counter plus 1, and sets the counter to it. Where a purge's floor or a clear's witness
  records a greater counter for the prefix, it counts from that one. Where that record is found only once the number
  is given, the Ledger releases that number, and you get the next one. It passes over each number under
  `[registries.<key>.reused]`.
- Two Entries never share a path, nor a row's key: a mint whose title makes one the Ledger already holds, on any branch,
  is refused `E-MINT-EXISTS`. A row removed from a Temporary registry keeps its key: give a task that comes back another
  title.
- A numbered adoption is the adoption of a file whose name the template numbers, or of a row keyed by its id. It
  claims its own number when no row records it. The counter becomes the larger of the two.
- A number such a jump skips was never allocated. A later numbered adoption may claim it, and `tessr mint` never
  returns it.
- While your Default branch states a number above the counter, or a directory Registry's history holds one that was
  removed, no number at or below it is given: `E-ALLOC-LANDED` (UG-17.5). Only the adoption of the greatest one, in the
  file that landed, passes. For a removed one that was written by hand, land it under `[registries.<key>.reused]`, with
  the commit that removed it.
- A number that already has a row, whether active, retired or released, is refused with `E-ADOPT-NUMBER-TAKEN`.
- A removed number stays with its document, for ever. That document, brought back with the text it had, is adopted at its
  number, at any path. Any other text is refused `E-ADOPT-NUMBER-TAKEN`, and the `next:` offers two ways: make it a new
  record, or bring the old text back, adopt it, then edit it again. In a Temporary registry, a removed number is never
  given again, not to its own document either.
- The Ledger records a removed number, at or below its counter, with the next number that it gives, and
  `tessr setup converge` records it at once. The record holds the first document that had the number.
- A clone cut above the Horizon gives no number: `tessr mint`, `tessr adopt` and a validation are refused
  `E-RESOLVE-SHALLOW`. Run its `next:`, `git fetch --unshallow`. `tessr mint --provisional` works.
- An unnumbered adoption receives the counter plus 1, then the next. Within one invocation, each numbered file first
  claims the number its name states, in ascending order. Each unnumbered file then gets the counter's next number, in
  ascending order of path, compared as UTF-8 bytes. When any file is refused, every refusal is printed and none is
  adopted.
- A new Ledger's counter starts at the larger of `counter_start − 1` and the highest number adopted when it is
  created.

With a counter at 2:

<!-- replay
cd ..
mkdir -p jump/.tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "jump"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n:03}-{title}.md"' > jump/.tessera/registries.toml
sh -e land.sh jump
cd jump
tessr setup hooks > /dev/null
tessr mint decisions "Cache with Redis" > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
git add . && git commit -q -m "Two decisions" && git push -q origin main
printf '# Legacy\n' > docs/decisions/DEC-020-legacy.md
printf '# Older\n' > docs/decisions/DEC-010-older.md
printf '# Duplicate\n' > docs/decisions/DEC-002-dup.md
printf '# Notes\n' > docs/decisions/notes.md
-->
<!-- replay: in jump -->

```
$ tessr adopt docs/decisions/DEC-020-legacy.md
adopted DEC-20	docs/decisions/DEC-020-legacy.md
skipped DEC-3 to DEC-19: tessr mint never grants them; a file that states one is still adopted at it
$ tessr mint decisions "After the jump"
DEC-21	docs/decisions/DEC-021-after-the-jump.md
$ tessr adopt docs/decisions/DEC-010-older.md
adopted DEC-10	docs/decisions/DEC-010-older.md
$ tessr adopt docs/decisions/DEC-002-dup.md  # exits 1
tessr: error[E-ADOPT-NUMBER-TAKEN]: docs/decisions/DEC-002-dup.md: the number its name states already has a ledger row; expected a number without a row in registry decisions, found DEC-2 recorded at DEC-002-use-postgres.md (active).
  next: rename the file to another number, or adopt it without a number in its name
$ tessr adopt docs/decisions/notes.md
adopted DEC-22	docs/decisions/notes.md
```

## 9. What a Ledger commit holds

Read this section when you write a tool around the Ledger.

You can read a Ledger with git alone, for example `git show refs/tessera/fetched/origin/decisions:entries`. Every
commit holds the Registry's whole table, so its head answers every question.

### 9.1. Author, committer and date

Every commit has the author and committer `Tessera <tessera@invalid>` and the date `0 +0000`, with one exception
for the author. A commit that binds, retires or releases a name of the Global registry (UG-12) is attributed to you:
its author is git's author identity in the clone that wrote it, its date included. Its committer stays Tessera's.

### 9.2. The files of its tree

`registry` holds the Registry key. `counter` holds the highest number ever allocated.

`entries` holds one `<n>\t<state>\t<locator>\t<blob>` line per allocated number, sorted by number. It is present once
the Registry holds a row.

- The state is `active`, `retired`, `released` (after a reset (UGD-18), or a grant below a floor or a clear's counter
  (section 8)) or `removed` (a Temporary registry's finished Entry). The other states of an Entry, `bound`,
  `followed`, `relinked`, `pending` and `unbound`, are derived for each tree a command judges and are never stored
  (UGD-9).
- The Locator is relative to the storage path: a file's path below it, or `#<row key>` for a row. Moving a whole
  Registry leaves every Locator valid.
- The blob is the git blob id of the content at the last Ledger write for that row. For a File registry's row, the
  content is the row's bytes in its file. The id is the one `git hash-object --path` computes, filters applied. For a
  mint, it is the blob of the bytes written.
- The blob is an id computed from those bytes. The Ledger writes no object for it, and a clone holds that object only
  where the same bytes are committed as a file. It is a witness, never the binding.

`superseded` appears once a retired row names a successor. It holds one `<n>\t<address>` line per such row, sorted by
number. Every later commit carries it, a reset's included (UG-9.3).

`map` appears once a draft is synced. It holds one `draft\t<Provisional id>\t<final id>` line per synced draft, sorted
by UTF-8 bytes. Every later commit carries it. A section move is no grant, and lives in the tree's Moves file (UG-9.7).

`epoch` appears after a reset (UGD-18).

`prefixes` holds every prefix the Registry was declared under, one per line, in the order first seen. Every later
commit carries it. It guards the prefix of a Registry no longer declared (UGD-16.2), and a purge turns it into floor refs
(UG-18.3).

`names` is in the Global registry's Ledger once a name is bound (UG-12). It holds one
`<name>\t<n>\t<state>\t<successor>` line per name ever bound, sorted by the name's UTF-8 bytes. The state is `active`,
`retired` or `released`. The successor is empty when none is recorded. A name is bound to its number for ever.

`op` says what the commit did, one line per act, each name running to the end of its line. It is absent on an initial
commit that adopted nothing. Its lines:

- `mint <n> <title>`, one line per number a group grants;
- `adopt <n>…`, then one line `title <n> <title>` per number whose document has a title. Each run of blanks, control
  characters and line separators of the title is written as one space. A Ledger's creation writes no `title` line;
- `bind <n> <name>`, one line per name a declaration binds, after the `mint` or `adopt` line of the number it grants;
- `retire-name <n> <name>`, one line per name a retirement retires. It comes after `retire <n>` for a Global entry's
  retirement, and before the `bind` of a successor that `retire --name --by` binds (UG-12.4);
- `release-name <n> <name>`, a name's release, after the lines of the retirement that retires it in the same act
  (UG-12.4);
- `relink <n>`, `retire <n>[ <reason>]`, `supersede <n> <address>`, `record-move <n>…`, `confirm <address>…`, `remove
  <n>`, `prefix <P>`, `reset <k>` with `release <n>` lines, and `release <n>` alone, before the `mint` or `adopt` line
  that replaces that number.

`minter` holds `<clone-id> <nonce>`. It is absent on the initial commit.

`granted` holds one `<n>\t<YYYY-MM-DD>` line per row, sorted by number: the UTC day the row was granted. It is an
empty file while the Registry holds no row. `tessr status`'s age notice reads it (UG-13.4).

- A head is no Ledger head (`E-ALLOC-REGRESSION`, UG-17.5) when it holds rows and no `granted` file. The same holds
  for a `granted` file that leaves a row out, dates a number twice, or dates a number that is no row. The order of its
  lines changes nothing.
- A mint records the minting clone's day, read once per group commit, a retry included.
- The rows a Ledger's creation adopts record the committer day of the default-branch commit the adoption reads.
- An explicit `tessr adopt` records the adopting clone's day.
- `relink`, `retire`, `sync`, `fix confirm` and a reset carry each day unchanged. A reset that joins histories keeps
  the earliest day its parents record.

### 9.3. An example

After three mints, one retirement and three adoptions, `tessr status decisions` lists the Entry of each row the
`entries` file holds, the retired `DEC-22` included:

<!-- replay
rm docs/decisions/DEC-002-dup.md
git add . && git commit -q -m "Adopt three decisions" && git push -q origin main
tessr retire DEC-22 --reason "folded into DEC-21" --force --now > /dev/null
-->

```
$ tessr status decisions
decisions DEC "Decisions" · durable · directory docs/decisions · counter 22 · 5 active, 1 retired, 0 released, 0 removed · forms: id, default
DEC-1 "Cache with Redis" · bound · docs/decisions/DEC-001-cache-with-redis.md:1
DEC-2 "Use Postgres" · bound · docs/decisions/DEC-002-use-postgres.md:1
DEC-10 "Older" · bound · docs/decisions/DEC-010-older.md:1
DEC-20 "Legacy" · bound · docs/decisions/DEC-020-legacy.md:1
DEC-21 "After the jump" · bound · docs/decisions/DEC-021-after-the-jump.md:1
DEC-22 "Notes" · retired · docs/decisions/notes.md:1
stamp: worktree 6e6f39ec4478 · default branch 6e6f39ec4478 · ledgers 77c67787b086
```

## 10. Commit messages

| Act | Message |
|---|---|
| a Ledger's creation | `Initialise ledger <registry>` |
| a mint | `Mint <id>`, or `Mint <first> to <last>` for a group |
| an adoption | `Adopt <k> in <registry>`, `<k>` the count of entries it adopts |
| a relink, a retirement, a supersession | `Relink <id>`, `Retire <id>`, `Supersede <id>` |
| recorded moves | `Record moves in <registry>` |
| a name's binding | `Mint <id>` or `Adopt <id>`, a blank line, then one line per name it binds: `bind "<name>" to <id>: <k> citations in <m> files at <coordinate>`, with the counts its preview printed and the working tree's Coordinate stamp (UG-12.2) |
| a name's retirement | `Retire "<name>" of <id>`, with `, succeeded by "<successor>"` when `--by` is given, then a blank line, `retire "<name>": <k> citations in <m> files at <coordinate>`, and the `bind` line of a successor it binds |
| a Global entry's retirement | `Retire <id>`, a blank line, and one `retire "<name>": …` line per name it retires (UG-12.4) |

Take `tessr mint lexicon "Ledger"`, run while no file cites the name. It writes the message `Mint TERM-3`, a blank
line, then `bind "Ledger" to TERM-3: 0 citations in 0 files at worktree at <commit>, 0 paths differ`. That coordinate
is the one its preview read.

## 11. How `git fetch` and `git pull` bring the ledgers

`tessr setup hooks`, and so `tessr init`, adds four values to `remote.<R>.fetch` in your clone's own git configuration,
`<R>` the remote your configuration's `allocator.remote` names, after the values it already holds. They are refspecs
that `tessr system fetch` passes, in this order; it also passes one for `refs/tessera/identity*`, which these lines
leave out:

<!-- replay: shows git config --get-all remote.origin.fetch | grep refs/tessera -->

```
$ git config --get-all remote.origin.fetch | grep refs/tessera
+refs/tessera/alloc/*:refs/tessera/fetched/origin/*
+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*
+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*
+refs/tessera/cleared*:refs/tessera/fetched-cleared/origin*
```

It prints `wrote remote.origin.fetch: 4 lines, so git fetch and git pull bring the ledgers` after its hooks' lines, or
`unchanged remote.origin.fetch` when the four stand. Its `--json` holds `"fetch": {"remote", "wrote", "removed",
"kept"}`, the values written and removed in full. Every `git fetch`, `git fetch origin`, `git pull` and `git remote
update` then refreshes the view: the ledgers, the reset refs, the floors and the clears' witness together. `tessr
status` shows current counters, and the commit hook judges, offline, what your last pull brought. A fetch that names
its own refspec, as `git pull origin main` does, brings none of them.

- **When it writes none.** In Local mode; when `<R>` is no remote of your clone; and when `remote.<R>.fetch` holds no
  value, since a first value would stop `git fetch <R>` from fetching the remote's branches. It then prints `kept
  remote.origin.fetch: it holds no value, and a first one would stop git fetch from fetching origin's branches`.
- **The lines are Tessera's.** A `fetch` value whose destination starts with `refs/tessera/fetched/`,
  `refs/tessera/fetched-reset/`, `refs/tessera/fetched-floor/` or `refs/tessera/fetched-cleared/` is Tessera's. The
  next `tessr setup hooks` writes back one you removed, replaces one you edited, and removes those under another
  remote, as `git remote rename` leaves them: `removed remote.fork.fetch: 4 lines that fetched into another remote's
  ledger view`. To have none, remove them, `git config --unset-all remote.origin.fetch '^\+refs/tessera/'`, and run no
  `tessr setup hooks`. `tessr setup clear` removes them (UG-18.6).
- **`tessr system fetch` and `tessr sync` repair them too.** In a clone that holds one of these lines, each first
  leaves the clone holding the four lines of the remote it fetches and no other. It prints `wrote remote.origin.fetch:
  <n> lines, so git fetch and git pull bring the ledgers` or `removed remote.<name>.fetch: <n> lines that fetched into
  another remote's ledger view` before its `fetched from` line, and its `--json` then holds `"fetch"`, as `tessr setup
  hooks` answers it. `tessr system fetch --plan` prints the `would write` and `would remove` lines of that repair
  before the `git fetch` command it would run, `--end-of-options` written before the remote as the run writes it.
- **Your High-water mark**, in `.git/tessera/high-water.json`, is the newest Ledger head this clone read. No git command
  moves it. The next command that reads a head a `git fetch` brought, descending from the mark, moves the mark there
  before it answers, a plan, the MCP door and the language server excepted. No command reads a Ledger behind its
  mark: a view a fetch wrote back, an ancestor of the mark, is read at the mark. So a rewind a pull brings in leaves
  `tessr status` at the counter your clone last read, with `notice[ledger]`, and your next mint refuses it with
  `E-ALLOC-REGRESSION` (UG-17.5). A Ledger the pull removed, or replaced by another history, is refused with that code
  by every command that reads it. While a line of Tessera's stands under another remote, no mark moves.
- **Your clone does not give again a number that your own `git fetch` brought**, though no command read it and a later
  fetch replaced or pruned the Ledger head that records it. It passes over that number alone, exit 0, and
  `notice[ledger]` names it and the head when it does, with the greater numbers that the head records. If your remote's
  Ledger lost them all, its owner joins that head again with the reset that the `next:` prints. If some were taken back
  on purpose, join an earlier commit (UGD-18.9.2). If all were, you have nothing to do: a mistaken `9000` costs you no
  number before 9000.
  - Another clone, which does not hold that head, can give the number until yours has given a later one.
  - A draft that the head granted keeps its number when you validate it. A file that states the number of another
    document is refused `E-ADOPT-NUMBER-TAKEN` in your clone: rename it, or adopt it from a clone that never fetched
    that head.
  - A name of the Global registry that only that head bound can be bound again.
  - None of this holds while a line of Tessera's stands under another remote, nor in Local mode.
  - Tessera finds those heads in git's log of the view, `git reflog refs/tessera/fetched/origin/<registry>`, once it
    has searched every object of your clone. It makes that search, one for all your Ledgers, at the first grant, after
    a prune of a view, and every 30 days. On a new Ledger, its second grant searches again. It can take seconds in a
    large repository.
  - A head that git has thrown away is not found: by default, git expires such log entries after 30 days, and prunes an
    object that nothing names after two weeks. A shorter `gc.reflogExpireUnreachable` of yours hides a head sooner.
  - In a partial clone, a head whose files your clone lacks is asked of the remote until it answers. If the remote no
    longer has them, or no log names that head, its numbers can be given again.
  - In a shallow clone, the numbers of a lost head can be given again once every file that it shares with the Ledger
    has moved.
  - A number can be passed over that nobody has: after `tessr setup clear`, one that your own refused `tessr mint` was
    about to give; in a clone made from a local path, one that the repository it was made from holds and its Ledger
    does not.
- **They follow your git's pruning.** A Ledger deleted on the remote stays in the view after a pull, unless
  `remote.origin.prune` is true, which also prunes the remote's deleted branches. Until a command of Tessera's
  fetches, your reads answer at the newest head your clone saw. Every fetch of Tessera's prunes: the next one refuses
  `E-ALLOC-REGRESSION`, or lets the Ledger go where a purge or a clear deleted it.
