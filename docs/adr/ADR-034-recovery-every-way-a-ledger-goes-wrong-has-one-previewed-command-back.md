# ADR-34 — Recovery: every way a Ledger goes wrong has one previewed command back

## 1. Context

- **The requirement** (RUL-180, before the first public release): no user is left with a Ledger he has made
  wrong and cannot repair.
- **What raised it.** A Global entry and two aliases were retired by mistake. Nothing returns them: `tessr ledger
  reset` refuses the Global registry's key, ADR-13.4 lists "no undo of `retire`" among its non-goals, and
  ADR-23.2.4 leaves "a proper verb that restores a term" outside its record.
- **What a survey of the build found.** Section 2.2 lists every way a user or an agent leaves a Ledger wrong, for
  a Registry of numbered documents and for the Global registry, with the way back the build of 2026-11-27 gave.
  In 13 of its 23 rows, one kind of Registry at least has no command back, a way back that only a `git push`
  nobody names gives, or an answer that is `E-ENGINE-INTERNAL`.
- **This record is built** (RUL-180): sections 2.3 to 2.8 on 2026-11-27 and 2026-11-28, section 2.9 on 2026-11-28
  and its amendments on 2026-12-02, and section 2.11 on 2026-12-02 and 2026-12-03. The replay of section 2.10's
  case alone is decided, not built. The criteria of section 6 are the build's exit.

## 2. Decision

### 2.1. The rule

- **Every state a command can leave has one command back**, and three properties hold for each row of section 2.2:
  - **it is seen**: `tessr status`, `tessr check`, `tessr sync --plan` or the refused command prints it, with a
    code;
  - **its `next:` names one command** that runs as printed, and that command prints a plan before it writes;
  - **no way back is a hand-made push with `--force`, or an edit of a file under `$GIT_DIR/tessera/`**.
- **A grant is never withdrawn, and an ending is returned.** A mint, an adoption and a binding give a number or a
  name to a holder: the number or the name stays taken for good, and a mistaken grant costs a gap. A retirement
  and a release end something: `tessr ledger restore` returns it to the same holder (section 2.3).
- **Nothing moves a number or a name to another holder.** No command of this record takes a target operand: a
  restore names what it restores, and reads its holder from the Ledger. ADR-2's invariant, a number never granted
  twice, and ADR-23.2.4's, a name never granted twice, are kept whole by every design below; section 4 names the
  one place where a reset of the Global registry voids a binding that two histories made twice.
- **What breaks if this is wrong.** A user who meets a state with no command back repairs it by hand, with a
  forced push of a ref under `refs/tessera/`, which is how a number is granted twice (ADR-13.1); or stops trusting
  a tool whose daily verbs are final at the first typing mistake.

### 2.2. The recovery matrix, as built on 2026-11-27

**How each cell was established.** R: replayed in a throwaway repository with its own bare remote, the code of
2026-11-27. G: read in a block of the User guide that the suite replays, not rerun. C: read in the code. I:
inferred from a record, not run.

| # | What went wrong | The way back as built, numbered Registry | The way back as built, Global registry | Complete | How known | Closed by |
|---|---|---|---|---|---|---|
| 1 | a mint by mistake | `tessr retire <id>`: the number stays spent, a gap | `tessr retire --name "<name>" --release`, or `tessr retire <id> --release`: the words are plain again, and the name is refused `E-NAME-TAKEN` for good | yes, a gap; a name bound to the wrong Entry is lost for the right one | R | section 4, a stated limit |
| 2 | an adoption by mistake | a file that states no number: `tessr ledger reset`, then `tessr adopt`; a file that states its number: the number is kept, `tessr retire <id>` | each name is bound for good; `tessr retire --name "<name>" --release`, one per name | yes, a gap | G, C, R | — |
| 3 | an Entry retired by mistake | none: rename the file, adopt it under a new number, `tessr retire <id> --by <new id>` | none: `retire`, `relink`, `adopt`, `mint` and `ledger reset` each refuse | no | R | 2.3 |
| 4 | a wrong successor | `tessr retire <id> --by <right>` corrects it; a successor recorded where none was meant is never removed | a name's successor is recorded once: `E-RETIRE-STATE`, `a retired name is never retired again, and gains no successor` | in part | R | 2.3 |
| 5 | a name retired by mistake | — | none; while a row still declares it, it resolves as a Tombstone | no | R | 2.3 |
| 6 | a name released by mistake | — | none: its row put back is `E-NAME-RELEASED`, a mint `E-NAME-TAKEN`, an adoption `E-ADOPT-KNOWN` | no | R | 2.3 |
| 7 | a relink by mistake | before it lands: delete its line of the Moves file. Once `tessr sync` recorded it: remove the wrong file in one commit, `tessr relink <id> <right file>`, land, `tessr sync` | a Global entry is bound by its names, and has no relink | yes | R | — |
| 8 | a sync by mistake | its grants are mints (row 1), its recorded relinks row 7, its rewrites of the tree are undone by git; the order of its grants is final | as a mint | yes, by design | I | 2.9 |
| 9 | a Ledger ref deleted on the remote | `E-ALLOC-REGRESSION`, whose `next:` is the plain push that puts the head back | the same refusal and push | yes | R, and I for the Global registry | — |
| 10 | a Ledger ref rewound, and another clone minted on it | `E-ALLOC-REGRESSION`, `next: tessr ledger reset <key> --plan`, which joins both histories and lists each number granted twice | none: the reset refuses the key, `E-MINT-REGISTRY` | numbered: yes | R | 2.4 |
| 11 | a Ledger ref holding a commit that is no Ledger commit | a head with rows and no `granted` file: `E-ALLOC-REGRESSION`, whose `next:` names no command, and `ledger reset --plan` refuses `E-RESET-INCLUDE`. A head whose `entries` file holds a line that is not four fields: `E-ENGINE-INTERNAL` from `mint`, `sync`, `ledger reset --plan`, and from `check` in a fresh clone | the same reader | no | R, C | 2.5 |
| 12 | two histories on one remote, after two clones ran Local mode | `E-ALLOC-PUBLISH`, then `tessr ledger reset --plan` | none, as row 10 | numbered: yes | G | 2.4 |
| 13 | a clone's Ledger view behind the remote | `notice[view]` in `tessr status`, `next: tessr system fetch` | the same | yes | G | — |
| 14 | a write interrupted | a mint whose file was never written: the Entry reads pending for good and `check` passes; `tessr retire <id>`, or `tessr relink`. A sync stopped between a grant and its rename: `E-SYNC-CONFLICT`, the numbers kept, `tessr sync` again. A reset's or a publish's push that landed in part: `E-ALLOC-REMOTE`, naming what landed and the next step. A clear stopped after its push: a second run plans the local part alone | the same | yes | R for the mint, G and I for the rest | — |
| 15 | a clone's own state that does not read | the file of the clone's High-water mark, when it is no JSON: `E-ENGINE-INTERNAL` at the next mint; deleting it by hand lets the mint pass, every mark lost. A Derived index deleted: rebuilt at the next read | the same | no | R | 2.7 |
| 16 | a file of the tree that does not read | the Moves file: `E-MOVES-LINE`, edit the line; the configuration: `E-CONFIG-SCHEMA`, repair it and land it | the same | yes | R, G | — |
| 17 | a Ledger ahead of the Default branch | a number minted on a branch that never landed reads pending: land it, or `tessr retire <id>` | a name bound on a branch that never landed reads pending | yes | R, and I for the Global registry | — |
| 18 | a Ledger behind the Default branch | a number written by hand above the counter: `notice[view]`, `tessr system fetch`, then `tessr adopt` claims it | a row written by hand: `E-NAME-UNREGISTERED`, `tessr adopt <file>#<name>` | yes | G | — |
| 19 | a wrong Horizon | before it lands: undo the change of the configuration. Once landed it never moves back (`E-CHECK-START`); for a declared Registry, `tessr ledger reset <key> --floor <n>` takes back the numbers it freed | once landed, none | in part, by design | G, and R for the floor | section 4, a stated limit |
| 20 | a purge by mistake | none by a command: the Registry declared again does not converge (`E-ADOPT-FLOOR`, then `E-CHECK-LEDGER`). The floor's `purged` line records the deleted head, and a plain `git push` of it, which nothing names, puts every row back while a clone holds the commit. `ledger reset --plan --include <head>` plans those rows, then says `nothing to do` | a purge of a declared Global registry is planned, not refused | no | R | 2.6 |
| 21 | Local mode against Remote mode | a remote unreachable: `E-ALLOC-REMOTE`, `--provisional`. A move of mode made by half: refused by the commit hook, naming the other half. Two local histories: row 12 | as row 12 | numbered: yes | G | 2.4 |
| 22 | a name's state that no command prints | — | `tessr status <key>` prints a retired Global entry with no name, and `tessr brief` of a retired alias prints its Entry as bound | no | R | 2.8 |

| 23 | a clear by mistake | none by a command. Its witness records each ref it deleted and that ref's head: before the clearing commit lands, `git reset --hard` and a plain `git push` of those heads, which nothing names, put every Ledger back while the clone holds the commits | the same, its names record included | no | R | 2.6 |

### 2.3. `tessr ledger restore`: an ending returned to the same holder

```
tessr ledger restore <id> [--plan]
tessr ledger restore --name "<name>" [--plan]
tessr ledger restore <id> --now --confirm <registry> --digest <digest>
tessr ledger restore --name "<name>" --now --confirm <registry> --digest <digest>
```

- **What it returns.**
  - `<id>`, a retired Entry of a Registry of numbered documents: the Entry is active again. Its row keeps its
    number, its locator and its grant day. The successor recorded for it is removed, since an active Entry has
    none.
  - `<id>`, a retired Global entry: the same, and each name that the Entry's retirement retired returns with it.
    Those names are the `retire-name` lines of the Ledger commit that retired the Entry. A name that an act of
    its own retired or released stays as it is.
  - `--name "<name>"`, a retired or a released name: the name is active again, bound to the Entry it was always
    bound to. When that Entry is retired, it returns with the name, in the same commit: an active name is never
    left on a retired Entry.
  - `<id>`, a retired Global entry whose retirement retired no name, as the one an epoch retires (section 2.4):
    refused `E-RESTORE-STATE`, its `next:` the restore of one of its names.
- **Drafted by default, and a red button with `--now`** (section 2.9). With no `--now`, the command prints
  its plan and writes a line of the Moves file, and no Ledger: the reviewed commit that lands the line confirms
  it, and `tessr sync` records it. With `--now` it writes the Ledger at once, and is a red button (ADR-13.2):
  explicit, previewed, and confirmed by the Registry's key typed with the plan's digest, `E-RESTORE-CONFIRM` and
  `E-RESTORE-MOVED` as a reset's codes. The engine refuses both forms to the MCP door, and no hook or policy
  runs either. The refusals, the plan and what a restore returns are the same in both forms.
- **The plan** writes nothing. It prints:
  - the Entry or the name, its state, and the state the restore gives;
  - the act it undoes: the Ledger commit, its day, and its signer when the commit records one;
  - the successor it removes, and each name it returns;
  - for a name, every span of the working tree that cites again, in the preview form of ADR-23.2.2: the
    difference of two name scans, with the name and without it. A span that a shorter name cited, and that the
    longer name takes back (rule N7), is listed with both entries;
  - what stands: citations that `tessr fix name` or a person rewrote to the successor are not rewritten back;
  - the configuration line and the digest.

  For a name released by mistake:

  ```
  $ tessr ledger restore --name "Horizon" --plan
  restore "Horizon" of TERM-3: released -> active
  undoes: Retire TERM-3 (4f8794eb4fda, 2026-11-27)
  returns with it: nothing
  "Horizon" makes 1 citation in 1 file
    README.md:3:61: The Horizon moves, see DEC-1 and DEC-2.
      was plain words
  digest 9d1c0e55a2b71f40
  configuration: worktree at 6f7ea5a130f5, 1 path differs
  next: tessr ledger restore --name "Horizon" --now --confirm lexicon --digest 9d1c0e55a2b71f40
  ```
- **The refusals**, in this order, each before anything is written:
  1. `<id>` beside `--name`, or neither: `E-CLI-USAGE`.
  2. `E-RESTORE-STATE`: the Entry or the name is active, `nothing to restore`; or the Ledger never recorded it;
     or the number is a Released number or a removed one. A reset gave a Released number's document up for
     adoption under another number, so restoring it could leave one document under two numbers.
  3. A numbered Entry whose document the Default branch's tree, just fetched, does not hold at the row's locator
     or at a path it followed from there: `E-RESTORE-UNBOUND`, its `next:` the commit that puts the file back at
     its recorded path. A retired Entry's file at that path is tied to the retired id (UG-9.3), so the commit
     lands as any other, and the restore follows it.
  4. A name, or a Global entry, that the working tree does not declare: `E-RESTORE-TREE`, located at `<registry
     key>#<name>`, its `next:` to put the declaring row back, then the command again. It is the mirror of
     `E-RETIRE-RELEASE` (ADR-23.2.4).
- **Which tree a restored name is read in, after `--now`.** A release takes effect by what a tree and the
  Default branch's tree declare (ADR-23.2.4). A restore made at once is its mirror; a drafted one is read from
  its line (section 2.9):
  - a tree that declares the name reads it active;
  - a tree that does not declare it, while the Default branch's tree does not either, reads it as before the
    restore: the names record keeps, in a fifth field, the state the name was restored from, `retired` or
    `released`, and its successor field stays as recorded;
  - a tree that does not declare it, while the Default branch's tree does, reads it as any active name it does
    not declare (ADR-23.2.2): pending when its history never declared the name, and refused `E-NAME-UNBOUND`
    when it did. Its `next:` names the merge of the Default branch, which declares the name, then `tessr retire
    --name` for a branch that means to remove it.

  So the act is made in the clone that puts the row back, after the row is written and before it is committed,
  as a release is made in the clone that removes it. A retired name whose row still stands is restored at once,
  with no commit. A restored Global entry is read the same way, by whether a tree declares one of the names it
  returns.
- **The one tree a restore reddens** is a tree whose history declared the name and that no longer declares it,
  while the Default branch's tree does: a branch that was removing the name while it is returned. It is the
  mirror of the one tree a release reddens, which declares the name while the Default branch's tree no longer
  does (ADR-23.2.4). The Default branch's own verdict never changes by a restore.
- **A retirement of a name whose restore never landed returns it to what it was restored from.** `tessr retire
  --name` reads the Default branch's tree, just fetched, as every act does. When that tree declares the name,
  the retirement is any retirement, and it empties the fifth field. When it does not, the restore is not in
  effect there: the name returns to the state the field holds, `retired` or `released`, the field is emptied,
  and the commit's `op` holds `retire-name <n> <name>`, then `release-name <n> <name>` when it returns to
  released. The retirement of the Entry does the same for each such name.
  - **What breaks otherwise.** A name is released and its removal lands, the prose keeping its words as plain
    words; a clone restores it and its row never lands; the name is retired again. Read as retired, it is refused
    `E-CITE-NAME-RETIRED` at each of those lines on the Default branch, by a Ledger act alone.
- **Prose written meanwhile.**
  - While the name was retired and its row stood, each Citation of it resolved, as a Tombstone. It resolves
    still, as an active name. No span changes.
  - While the name was retired and its row was gone, each new Citation of it was refused. Those the tree held
    were rewritten to its successor, a name of the same Entry, which stays active. Nothing is rewritten back.
  - While the name was released, its words were plain words. Every line that holds them cites again in a tree
    that declares the name. The plan lists each such span, and the signer signs their count, as for a first mint
    (ADR-23.2.9). A line that must stay plain words is reworded, quoted or put in a code span before the commit.
- **The record.** One Ledger commit, written as the commit of a retirement is, and signed when it changes the
  names record (ADR-23.2.4):
  - a numbered Entry: `op` line `restore <n>`, message `Restore <id>`;
  - a name: `restore-name <n> <name>`, message `Restore "<name>" of <id>`, a blank line, and `restore "<name>":
    <k> citations in <m> files at <coordinate>`;
  - a Global entry: `restore <n>`, one `restore-name <n> <name>` line per name it returns, in the names record's
    order, and one `restore "<name>": …` line each.

  A restore and a retirement may follow each other any number of times. Each is one commit, and the chain of the
  Ledger is the audit: who ended what, who returned it, on which day.
- **What a reset reads of it.** The rows rule reads each parent head's table (ADR-13.3): a restored row is active
  in the head that holds the restore. Across two histories that disagree, the retired row stays, as today. A
  restore made in a history that a rewind dropped is therefore lost at the reset that joins it, and is made
  again.
- **What it never does.** It binds no number and no name to another holder; it changes no successor of another
  Entry, so a chain that ran through the restored Entry now ends there; it rewrites no file.
- **What breaks if this is wrong.**
  - If a restore could name another holder, old citations would change meaning with no finding: the one defect
    Tessera exists to prevent.
  - If it took effect in a tree that does not declare the name, the Default branch would turn red at
    `E-NAME-UNBOUND` between the act and the landing, with no commit to blame, against ADR-23.2.4's rule that a
    Ledger act alone never turns a green tree red.
  - If the plan did not list the spans that cite again, a word used as a common word while its name was released
    would cite an Entry in silence.
  - What it costs: "retired" no longer means "for good". A reader who acted on a retirement, deleted a file or
    rewrote citations to the successor, is not undone by the restore, and the plan says so.

### 2.4. A reset reaches the Global registry, as a join by names

- **`tessr ledger reset <the Global registry's key>` is accepted**, with the same plan, digest, typed key,
  witnesses and floor as any reset. Under the rows rule alone it was refused, and rightly: a global row states no
  number (ADR-23.2.2), so that rule would release every Global entry, and two histories of a global ledger had no
  command back (rows 10, 12 and 21).
- **The names rule replaces the rows rule**, since a Global entry is bound by its names (ADR-23.2.2):
  1. **An Entry is its locator** across the joined histories: the Declaring file and the slug of the name it was
     minted under, which no rename moves (ADR-23.2.2). It is never released for stating no number. Its state is
     the most ended a head records: retired before active. Two histories that each minted one name in one file
     therefore hold one Entry, whatever number each gave it, and the plan lists it as `merged`.
  2. **Its number** is the lowest number that no other Entry holds in any head. When every number it holds is
     another Entry's too, it takes the next number above the floor, the entries in the byte order of their
     locators. A number two entries hold is released, as for any Registry. The plan lists each move as `<old id>
     -> <new id> "<primary name>"`. No prose changes meaning, since a name is cited by its name and never by its
     number (ADR-23.2.10).
  3. **A name one Entry holds in every history that binds it** is kept, in the most ended state a head records:
     released, then retired, then active; and an active name of an Entry the epoch holds retired is retired with
     it. Two histories that record two successors for it keep none: the plan lists both, and `tessr fix name
     "<old name>" "<new name>"` rewrites its citations. **What breaks otherwise**: one history retires an Entry,
     another binds a new name to it, and the epoch leaves that name active on a retired Entry, a state no history
     recorded.
  4. **A name two histories bound to two entries** was granted twice. When any head records it released, it
     stays released, plain words. Otherwise the epoch binds it to no Entry, with the `op` line `unbind-name <n>
     <name>` for each binding it voids. Its declaring row is then `E-NAME-UNREGISTERED`, and `tessr adopt
     <file>#<name>` binds it to the Entry of the row that declares it, a signed and previewed act (ADR-23.2.2).
  5. **A name a branch tip declares and no joined history binds** is listed by the plan as `declared, bound by no
     history`. It reads `E-NAME-UNREGISTERED` as any such name, and its row is adopted.
  6. **An active Entry the join leaves with no active name is retired** by the epoch, and listed `left with no
     name`. Two histories that each retired another name of one Entry leave it so, and so does rule 4. `tessr
     ledger restore --name` returns one of its names, and the Entry with it (section 2.3).

  **Nothing reads the order of the parents.** The epoch is a function of the set of heads, so two clones that
  join the same histories write the same rows.
- **The generation a joined Entry or name takes** (section 2.9), in a reset of any Registry:
  - where every joined history recorded the same acts on it, in the same order, and the epoch keeps its state,
    it keeps its generation, and every line written against it reads as before the reset;
  - otherwise the epoch states, for each generation, every act that a joined history recorded there, and one
    more generation, the join itself, which no line states. The acts are read from the histories the epoch
    joins, which stay reachable from it (ADR-13.3); the epoch records the count.

  So a line that any joined history recorded is inert in the epoch, never applied a second time and never a
  finding. A line drafted before the reset and not recorded is `E-DRAFT-CONFLICT` wherever the histories
  differed, and its drafter writes it again against the epoch. No line applies to a state its drafter did not
  read.
  - **What breaks otherwise.** With the generation and the acts of the longest history: a line that another
    history recorded is refused in the tree that holds it, the Default branch's included, or applies again; a
    line drafted against one history applies to the state another left; and two histories as long as each other
    give an epoch that depends on the order of the parents.
- **A successor that named a renumbered Entry** is rewritten in the epoch's own `superseded` file, by the history
  that recorded it. One recorded in another Ledger is listed by the plan, and reads a Released number until
  `tessr retire <id> --by <new id>` corrects it (UG-9.3).
- **What breaks if this is wrong.** Under the rows rule, the one recovery of a diverged global ledger unbinds
  every name of the project. Under a rule that reads the order of the parents, to number an Entry, to choose a
  successor or to keep one of two bindings of a name, the Entry a word cites depends on which clone ran the
  reset. Under a rule that takes the number for the Entry, one name minted by two clones becomes two entries, each
  left with no name.

### 2.5. A Ledger commit that does not read

- **One reader of a head decides what a Ledger commit is** (ADR-2.2). It refuses, as it refuses a head with rows
  and no `granted` file, a commit whose `entries` file holds a line that is not a number, one of the four states,
  a locator and a blob id, tab-separated, the last two empty in no row but a released one; and a commit any of whose
  files it reads does not parse. The refusal
  is `E-ALLOC-REGRESSION` at the ref, `not a Tessera ledger commit`, in every command that reads that Ledger, and
  no other Registry is refused for it. No command answers `E-ENGINE-INTERNAL` for the bytes of a ref.
- **Its `next:` is the reset's plan**, `tessr ledger reset <key> --plan`, in place of `restore … with git push`,
  which names no command and, on a head built above the good one, means a forced push.
- **A reset takes a head that is no Ledger commit as a parent it reads no row from.** The epoch is its child, so
  the push is a fast-forward and nothing is forced. Its rows are read from the nearest ancestors of that head
  that are Ledger commits of the Registry, beside the other parents; its floor also counts the `counter` such a
  head states, when that file is a number. The plan says so:

  ```
  parent e1fa5b63698d not a ledger commit (remote head): rows read from 7fcb58b056b3
  ```

  A head with no Ledger commit among its ancestors gives no row, and the other parents and the witnesses decide,
  `--unknown released` included (ADR-13.2). **Where none of them holds a commit of this Registry's Ledger**, no other
  parent, no reset ref and no mark of this clone, the reset is refused `E-RESET-INCLUDE`, plan and apply, unless
  `--floor` is given: a clone that never saw the lost Ledger knows neither its rows nor its counter. Its `next:` is `if
  a clone saw this ledger, run it there: tessr ledger reset notes --plan; if none did: tessr ledger reset notes --plan
  --floor <a number above the last one given>`. The message says what this clone can read of that number: the greatest
  one that the files of its branches state, and the counter that a floor or a clear's witness holds for the prefix. A
  number given and never landed shows in neither, nor does any number of the Global registry, whose rows state none: only
  a clone that saw the Ledger knows it, and its own plan prints it (`W2 high-water mark`). A floor too high costs a gap;
  one too low gives a number twice. With `--floor`, the epoch holds no row, and each document is adopted again, under
  the number it states, or a new one.
- **A head that is another Registry's Ledger is no Ledger commit of this one** (AC-draft-63bdd2-2). One push that names
  the wrong ref leaves it so. The refusal, its `next:` and the reset are those above. A clone that saw the Ledger of
  `notes` is refused in every Registry until the reset (ADR-2.2). The plan's line is the one
  above, unchanged, ending `no row: no ledger commit among its ancestors`: none of them is a Ledger commit of `notes`.
  Its `counter` counts the other Registry's numbers, so the floor leaves it out. No reader of a Ledger's history takes
  anything, a row, a counter, an epoch, an owned prefix (ADR-1.2) or a line of its `op`, from a commit whose `registry`
  file names another Registry, before the reset or after it, though the epoch descends from that commit. **What breaks
  if this is wrong:** the reset that the refusal names is refused `E-RESET-INCLUDE`. In a fresh clone, `tessr mint adr`
  is refused `E-CONVERGE-PREFIX`, its `next:` telling the user to rename the sound Registry `adr` and rewrite each of
  its ids. After the reset, `NOTE-1` shows the reason that `ADR-1` was retired for.
- **An undeclared ref that holds another Registry's Ledger** is refused by every command that converges,
  `E-ALLOC-REGRESSION` at that ref: `it holds the ledger of adr, and main declares no registry notes`. It is never
  `E-CONVERGE-REMOVED`, since its rows are not that Registry's, and no line names a retirement. A Registry that granted
  numbers may have lost its Ledger there, and with it the guard of its prefix (ADR-1.2), so nothing goes on in silence.
  The `next:` follows the Default branch's history. Where it once declared the key, `declare notes again and land it;
  then, in a clone that saw its ledger: tessr ledger reset notes --plan`. Where it never did, the ref is a stray copy,
  and it may be the only holder of some of `adr`'s grants. So the ref of `adr` is read in the same run:
  - the head is that of `adr`, or an ancestor of it: a pure copy, `delete that copy: git push
    --force-with-lease=<ref>:<head> <remote> :<ref>`, in Local mode `git update-ref -d <ref> <head>`;
  - the head descends from that of `adr`, which was rewound or never moved on: `put back what adr lacks: git push
    <remote> <head>:refs/tessera/alloc/adr`, a push without force. A reset would release each number of `adr` whose
    document states none;
  - otherwise, `adr` holds another history, or no ref: `join what it holds: tessr ledger reset adr --plan --include
    <head>`.
  After either of the last two, the head is an ancestor of that of `adr`, and the next run prints the deletion. A clone
  too shallow to tell one of these cases, or whether the key was ever declared, prints the first line, `declare notes
  again …`, and never the deletion.

  A fetch takes no mark from such a head, and `tessr ledger purge notes` is refused with the same lines.
- **Why it keeps never twice.** Every command refuses such a head, so no grant of Tessera descends from it
  without a Ledger commit above it, and a head that is a Ledger commit holds every row that its Registry's commits wrote
  (ADR-13.3). The commit stays reachable from the epoch, for whoever asks what it was.
- **What breaks if this is wrong.** A stray push to a Ledger ref stops its Registry, and the only way out is the
  forced push this tool tells its users never to make.

### 2.6. A purge undone while a clone holds its head

- **The purged head is recorded**: each `purged` line of a floor holds the Ledger head the purge deleted
  (ADR-13.2). While a clone holds that commit, the Ledger is put back whole: rows, retirements, successors,
  confirmations and epochs.
- **`tessr ledger reset <key> --plan --include <that head>` and `--floor <counter>`**, with the Registry declared again
  and no Ledger on the remote, prints the rows of that head and ends on the plain push that puts it back, `next: git
  push <remote> <head>:refs/tessera/alloc/<key>`, as it does for a Ledger ref deleted with nothing else changed
  (UG-17.5). Git refuses that push if a Ledger arrived there meanwhile. The floor stays: it holds the same counter.
- **Each line that names it is right as printed, and carries the recorded counter**: `--floor <counter>`, the
  recorded counter of ADR-13.2. The purge's plan, outside its digest, and its apply print `if this purge
  was a mistake: declare <key> again and land it; then, in a clone that holds this Ledger: git pull <remote> <branch> &&
  tessr ledger reset <key> --plan --include <deleted head> --floor <counter>`, without the pull in Local mode.
  `E-ADOPT-FLOOR` and `E-CHECK-LEDGER`, when the floor of the Registry's prefix records a head this clone holds, name
  the same reset first.
- **A clear prints that reset too**, in the plan of the run that deletes the ledgers, outside its digest, and in its
  apply, one line per Ledger, before the line `if this clear was a mistake`: `if <branch> declares adr again: git pull
  <remote> <branch> && tessr ledger reset adr --plan --include <head> --floor <counter>`, the counter being the
  recorded counter of ADR-13.2.
- **A clear is put back the same way.** Its witness, `refs/tessera/cleared`, lists each ref it deleted and that
  ref's head (ADR-13.2). The confirmed clear's last lines gain, before its `next:`, `if this clear was a mistake:
  git restore --staged --worktree . && git push <remote> <head>:<ref> …`, one plain push that names every deleted
  Ledger, reset ref and floor, which git refuses for a ref that arrived meanwhile. Each Ledger then holds the
  rows, the retirements and the names it held, and the witness stays.
  - *Amended* (built on 2026-11-28; AC-462): once a clear runs in two parts (ADR-13.2), each part names its own way
    back. After the tree part, nothing on the remote has moved: `if this clear was a mistake: git restore --staged
    --worktree . && tessr setup hooks`. After the ledger part, the configuration has left the Default branch, so the
    ledgers are pushed back before it lands again, else a convergence would create a Ledger where the push must
    put one back: `if this clear was a mistake: git push <remote> <head>:<ref> … && git revert --no-edit <K> && git
    push <remote> <branch>`, K the commit that removed the configuration.
  - **A Ledger that stands below its recorded counter is in no push of that line**, since a grant would then give a
    number twice. The line ends instead, once the configuration has landed, on ` && ` and that Ledger's reset, as above.
- **When no clone holds the commit**, the rows are gone, as ADR-13.4 states. The numbers stay taken behind the
  floor, and each document is adopted under a new number, or the Horizon moves past the purge (UG-18.5).
- **What breaks if this is wrong.** A team that purged the wrong Registry holds every byte of its Ledger, and is
  told to renumber every document.

### 2.7. A clone's own state that does not read

- **The Derived index** is a cache: deleted or unreadable, it is rebuilt at the next read, as built.
- **The file of the clone's High-water mark**, `high-water.json`, is not: it is the clone's protection against a
  rewound Ledger (ADR-2.2). A file that is no JSON object of marks is refused `E-ALLOC-MARK`, exit 1, by every
  command that writes, before any fetch:

  ```
  tessr: error[E-ALLOC-MARK]: .git/tessera/high-water.json: this clone's record of the ledger heads it saw does not read; expected one mark per registry, found a file that is no JSON object.
    next: rebuild it from this clone's ledger view: tessr system fetch --rebuild-marks
  ```
- **`tessr system fetch --rebuild-marks`** writes one mark per Ledger the clone's view holds, at the view's head,
  then fetches as `tessr system fetch` does: a remote head that is neither the view's head nor a descendant of it
  is refused `E-ALLOC-REGRESSION` as ever. It prints each mark it wrote, and one line of what was lost: `a head
  this clone saw after its last fetch is no longer protected`. While the file reads, the option is refused
  `E-CLI-USAGE`: a mark is never lowered on request.
- **What breaks if this is wrong.** A user deletes the file to get past the crash, and the clone accepts any head
  the remote then shows, a rewound one included, with no word that its protection is gone.

### 2.8. A name's state is printed

- `tessr status <the Global registry's key>` prints, under each Entry, one line per name of it that is not
  active: `  "<name>" · retired`, with `· succeeded by "<name>"` when one is recorded, `· released`, or `·
  restored from <state>` while the restore is not in effect in the working tree (section 2.3). A retired Global
  entry is printed with the primary name its Ledger row records. `--json` carries `names`, each `{"name",
  "state", "successor"}`.
- `tessr brief "<name>"` prints the name's own state on its `resolved:` line when it is not active.
- **What breaks if this is wrong.** The first step of every recovery is to read the state, and for a name no
  command shows it: the refusal of a second retirement is the only place a user learns that a name is retired.

### 2.9. Prevention: a draft is a fork of the Ledgers

- **Ruled** (RUL-180). A draft is a fork of the Ledgers: a user declares that he drafts; from then on every act
  reaches a fork of the Ledger; the other users keep the shared one; applying the draft merges the fork into the
  shared Ledger; a conflict is resolved by the user who holds the draft; an abandoned draft leaves nothing.
- **What a draft would have prevented.** The retirements of section 1 were written to the shared Ledger before
  the suite or a reviewer read their effect. In a draft, the branch's tree is judged with the retirements
  applied, the test that needs those rows fails on the branch, and the shared Ledger never learns of them.
- **The fork is stated in the branch's tree, in the Moves file, and is no ref.** A fork is the shared Ledger
  heads with the branch's acts applied over them. The acts are lines of `.tessera/moves`, where a branch already
  states six kinds of act as built: a draft, an adoption, a relink, a moved section, a confirmed section and the
  new id of a released document (ADR-2.2, ADR-6.2), and where `tessr replace` states a whole numbering
  (ADR-13.2). So the fork travels with the branch, is reviewed in its diff, merges by union as that file already
  does, and is rebased onto the shared Ledger at every read.
- **Which acts are drafted**, by what a mistake costs:
  - **An act that ends or rebinds what a citation means is drafted by default**: `tessr retire` of an Entry or
    of a name, a release, `tessr relink`, and `tessr ledger restore`. It writes its line and no Ledger. `--now`
    writes the Ledger at once, and writes no line. Such an act wins no race, and a mistaken one costs a meaning.
  - **An act with `--now` first records the lines the Default branch holds**, as `tessr sync` does, and so does
    every act that writes a Ledger: it is one more step of the convergence each of them already runs. **What
    breaks otherwise**: a name's release is a line on the Default branch, not recorded yet, and its prose keeps
    the words as plain words; another clone restores the name at once; the line no longer applies, the name reads
    retired on the Default branch, and each of those lines is refused there, by a Ledger act alone.
  - **`tessr relink --now` is refused `E-RELINK-BOUND` while the Default branch's tree binds the Entry** at its
    recorded locator, its `next:` the same command without `--now`. Recorded before the move lands, the new
    locator leaves the Default branch with a pending Entry and its file an Unregistered file. `--now` serves the
    Entry the Default branch holds pending, a number minted on a branch that never landed.
  - **A grant is immediate**: `tessr mint`, `tessr adopt`, and the binding of a name, the successor that a rename
    binds included. It must win its number or its name when it is made, a final id is what a writer cites the
    same minute, and a mistaken one costs a gap. `--provisional` drafts one grant, as built for a number, and now
    for a name too.
  - **Every act is drafted** in a tree whose Moves file holds the line `drafting`, which `tessr draft start`
    writes at its head, and in every tree of a repository whose Default branch sets `policy.draft = "all"`. The
    line is the branch's declaration and the policy the repository's; they mean the same. `policy.draft =
    "endings"` is the default and states the two rules above. `--now` writes the Ledger at once wherever the
    act would be drafted.
  - **A red button keeps its own confirmation.** `tessr ledger reset`, `tessr ledger purge` and `tessr setup
    clear` repair the shared Ledger itself: they are never drafted, they act on it from any tree, and they keep
    their plan, digest and typed key. `tessr ledger restore --now` is the red button of
    section 2.3. Drafted, a restore prints the same plan and writes its line; the reviewed commit that lands the
    line is its confirmation, as for a move of the Horizon (UG-18.5).

  | The act | Its draft |
  |---|---|
  | `tessr mint`, numbered | a draft file under a Provisional id, as `mint --provisional` writes it |
  | `tessr adopt` | `draft<TAB><Provisional id><TAB><path>`, or `<path>#<key>` for a row, the file's locator (below, "Adoptions") |
  | `tessr mint <global> "<name>"`, `tessr adopt <file>#<name>` | the declaring row, and `draft<TAB><Provisional id><TAB><path>#<key>`, the row's locator (below, "Names") |
  | `tessr relink` | its `relink` line, as built |
  | `tessr retire <id>` | `retire<TAB><id><TAB><generation>`, with the successor and the reason as further fields |
  | `tessr retire --name`, with `--by` or `--release` | `retire-name<TAB><name><TAB><generation>`, with the successor as a further field; `release-name<TAB><name><TAB><generation>` |
  | `tessr ledger restore` | `restore<TAB><id><TAB><generation>`, or `restore-name<TAB><name><TAB><generation>` |

- **A line names the generation it was written against.** The generation of an Entry, or of a name, is the count
  of the acts its Ledger recorded on it: its retirements, the corrections of its successor, its releases and its
  restores. The Ledger keeps it with the row. A command writes into its line the generation it read, the lines
  of its own tree applied.
  - A line **applies** while the Ledger's generation, the lines before it applied, is the line's.
  - Below the Ledger's generation, a line is **inert** when the act the Ledger recorded at that generation is the
    act the line states: it was recorded, or another clone made the same act. Two branches that draft one act
    write one line.
  - A line whose id, or whose successor's, is above this clone's Ledger view may name a number granted since the last
    fetch. It is a finding that starts the one fetch of ADR-26.2.8. Where the run made none, the message says that the
    id is above the view, and the `next:` is the fetch, then the check again: only after a fetch,
    under `--fetched`, which states one, or in Local mode, does it say that the number was never allocated (AC-456).
  - Any other line is **contradicted**, `E-DRAFT-CONFLICT` (below). Two lines of one generation, not below the
    Ledger's, that state two acts are `E-MOVES-CONFLICT`, and neither is read, even where the Ledger's state
    lets one of them be made and not the other: that says nothing of which one the drafter meant, so the drafter
    resolves, and neither reads as made meanwhile.
  - A relink names none: its witness is the recorded locator, absent from the tree, as built (UG-9.2).
  - **What breaks otherwise.** A branch drafts the retirement of a name, then its restore, and lands both lines.
    Sync records the retirement, then the restore. Read by their words alone, the retirement applies again to the
    name the restore returned: the next sync retires it a second time, and the Default branch reads it retired
    before any sync runs.

- **What `check` and the hook read.** The Judged tree's lines are applied over the shared Ledger heads, as a
  `relink` line is today (UG-9.1): an Entry a line retires reads retired in that tree, a name a line releases is
  plain words there, a name a line restores cites where its row stands, a drafted name cites. The verdict stays
  a function of the tree, the Ledger heads and the Default branch's commit, and the stamp does not change. On a
  branch the drafted acts are one `notice[draft]`, counted, and the hook passes. Where every act is drafted, the
  hook adopts nothing, whatever `policy.adopt_on_commit` says: an adoption is a grant in the shared Ledger, and
  such a tree makes none. It refuses an Unregistered file that no line names, as in any staged tree (below,
  "Adoptions"). Elsewhere the hook adopts as built.
- **A drafted restore needs no fifth field.** Its line stands in the tree that puts the row back, every tree
  that holds the line reads the name active, and sync records it once the Default branch declares the name. The
  reading of section 2.3 for a restore not yet in effect is `--now`'s alone.
- **Numbers.** A fork grants no final number, since another user may take it meanwhile: a drafted document
  holds a Provisional id until the apply gives it the next number of the shared Ledger (ADR-2.2). A conflict of
  numbers therefore cannot occur.
- **Names.** A drafted name is stated by its line, never by the absence of a binding. A Global registry row's
  locator is its file and its primary name's key, so a row drafted under a name and the row another clone bound
  under that name in that file share a locator: read by the locator alone, the drafter's row is the other Entry's,
  green, and once it lands first its meaning is the meaning of a number the other clone granted for its own row.
  So the drafting command writes `draft<TAB><Provisional id><TAB><path>#<key>`, the Provisional id allocated as
  for a number, and sync records the grant in the `map` of the Ledger, as for a number (ADR-2.2). The witness has
  two producers: the drafter's clone writes the id, and only the sync that granted it writes its `map` line.
  - The `map` grants the line's id: the row is that Entry's, and the line is inert, deleted by sync.
  - The `map` does not grant it, and no Ledger row binds a name the row declares: a drafted name, which cites.
  - The `map` does not grant it, and the Ledger binds a name the row declares, in any state: `E-DRAFT-CONFLICT`
    at the declaring row, which is never read as the other Entry's row; its `next:` to declare another name, in
    the row and in its line, or to delete both and cite the other Entry.
  - A declaring row that no line names and no Ledger row binds is an unregistered row, as built, in every tree.
  - **What it costs.** A third field of the `draft` line, and one reading of it. Rejected: the row's blob, which
    the Ledger keeps from its grant, since an edit of a row's meaning, routine and recorded nowhere, would read as
    a conflict; the tree's git history, since the verdict is a function of the tree and a staged tree has none.
- **Adoptions.** A drafted adoption is stated the same way, wherever it is drafted: under `policy.draft = "all"`,
  under the line `drafting`, and by `tessr adopt --provisional`. An adopted file keeps its name, so its locator is
  its path, and the file another clone adopted at that path, its own file on its own branch, shares it. Read by the
  path alone, as an `adopt` line or an Unregistered file with no line is read, the drafter's file is that Entry's,
  green: the drafter's Citations of the number then mean the drafter's document and the other clone's its own, two
  meanings of one number (ADR-2.2). So the drafting command writes `draft<TAB><Provisional id><TAB><path>`, or
  `<path>#<key>` for a row of a file Registry, and the line reads as a name's does:
  - The `map` grants the line's id: the file is that Entry's, and the line is inert, deleted by sync.
  - The `map` does not grant it, and no Ledger row records the locator: a drafted adoption, counted in the
    `notice[draft]`, whose Provisional id cites it in that tree as a draft file's does.
  - The `map` does not grant it, and a Ledger row records the locator, adopted, minted or relinked there by
    another act: `E-DRAFT-CONFLICT` at the file, which is never read as that Entry's; its `next:` to move the file
    and edit its line, so that sync grants it a number of its own, or, where that Entry is this very file, to
    delete the line.
  - An act with `--now` that grants a locator a `draft` line of its own tree names grants that line's
    Provisional id and writes its `map` line, for a name too: a teammate who adopts the drafter's file on the
    drafter's branch leaves the line inert, not in conflict.
  - An Unregistered file that no line names is an Unregistered file, as built, in every tree. No drafted adoption
    writes an `adopt` line; the `adopt` lines of a `tessr replace` numbering (ADR-13.2) keep their built reading,
    a red button's, made on its own plan.
  - **What it costs.** `tessr adopt --provisional` writes the new line in place of its `adopt` line, so AC-275 and
    UG-2.1 change with the build; and where every act is drafted, a file written by hand needs `tessr adopt`
    before its commit, as it does today wherever `policy.adopt_on_commit` is off.
- **Conflicts are findings in the drafter's tree**, `E-DRAFT-CONFLICT`, from the first check after the shared
  Ledger moves, never left for the apply to discover: a drafted name another clone bound meanwhile; a drafted
  adoption whose path another act recorded meanwhile; a line that ends an Entry another clone ended otherwise; a
  successor retired meanwhile. Two merged branches whose lines disagree are `E-MOVES-CONFLICT`, as built for two
  relinks. Each is located at its line, its row or its file, and the drafter edits the line.
- **The apply is `tessr sync`**, which already gives drafts their numbers (ADR-2.2), in two classes:
  - **grants**, a drafted number or name, are made on the branch before it lands, since the ids are rewritten in
    its files. The Default branch refuses a tree that holds one, as built;
  - **endings and relinks** change no file. Their lines land with the branch, and the first `tessr sync` that
    reads them on the Default branch records them in the Ledger, in the order of the lines, and deletes them, as
    it records a relink today. Until then every tree that holds the line already reads the act as made, so the
    tree and the Ledger never disagree in a verdict.

  `tessr sync --plan` lists every grant in order with the id it would get, every act it would record and every
  rewrite, and ends with a digest of the lines and the Ledger heads it read. `tessr sync --digest <digest>`
  applies that plan or refuses `E-SYNC-MOVED`; without it, sync applies the plan as it then is, as built. A
  recorded line is inert in every tree that still holds it, so a second sync writes nothing; sync deletes the
  inert lines of the working tree's Moves file, a change to commit like any other.
- **What a recorded act turns red, and what it never does.** A sync, or an act with `--now`, never changes the
  Default branch's verdict. It turns a working tree red in four cases, each the drafter's or the branch's to
  settle:
  - the tree holds a line the Ledger now contradicts;
  - the tree declares a name the act released, while the Default branch's tree does not (ADR-23.2.4);
  - the tree does not declare a name the act restored, while the Default branch's tree does (section 2.3);
  - the tree holds no file at the locator the act recorded: a branch behind a recorded relink, as built, or one
    that deleted the document of an Entry the act restored.
- **A revert after a draft has landed.** Until a sync records a line, the commit that removes it undoes the act:
  no Ledger ever held it. Once recorded, the act is the Ledger's, and removing the line changes nothing. The
  reverting commit then carries the opposite act: a `restore` line for a retirement or a release, which the gate
  asks for where the tree would be red, a row put back for a released name being `E-NAME-RELEASED`; a `retire`
  line for a restore. A numbered Entry whose retirement was recorded stays retired with nothing red, and `tessr
  status` says so.
- **An abandoned draft is a deleted branch.** The shared Ledger never saw it: no number spent, no name bound,
  nothing retired. Inside a branch, a drafted act is undone by deleting its line, and git restores the file.
- *Amended* (decided on 2026-12-01, built on 2026-12-02): **a branch leaves the mode by `tessr draft stop`, before it
  lands, and the line `drafting` never lands on the Default branch.** Nothing above said how the mode ends. A run in a
  throwaway repository on 2026-12-01 (a bare remote, a branch that started the mode, drafted a mint and an adoption,
  synced and merged into `main`) showed what the line did until then: the merge carried it to `main`; `main` then
  drafted every act, a `tessr mint` there writing a Provisional id that the commit hook on `main` refused
  `E-CITE-PROVISIONAL`, a `tessr retire` writing its line; `tessr sync` on `main` printed `nothing to sync` and kept
  the line; and every branch forked from `main` afterwards inherited the mode unasked. The only way out was a
  deletion by hand.
  - **The line is a branch's state, as a Provisional id is.** It is refused wherever a Provisional id is: in a staged
    tree on the Default branch or with `HEAD` detached, and in every commit tree, the merge a pull request's check
    judges and the Default branch's own tree included, `E-MOVES-DRAFTING` at `.tessera/moves:<its line>`, its `next:`
    section 2.11.6's. In the working tree it is an unfinished notice of that code; in a staged tree on another
    branch it passes, and the hook's `notice[draft]` says so: `branch cache drafts every act and holds 2 drafts`, or
    `branch cache drafts every act` while it holds none. The verdict stays a function of the tree, the Ledger heads
    and the Default branch's commit, as a Provisional id's is: the staged tree's branch is read as it already is for a
    draft (UG-1.2).
  - **`tessr draft start` is refused on the Default branch**, `E-MOVES-DRAFTING` at `tessr draft start`, exit 1,
    nothing written: `main is the default branch, whose tree never holds the line "drafting"; expected a branch other
    than main, found main.`, its `next:` `to draft on a branch of your own: git switch -c <branch> && tessr draft
    start`. With `HEAD` detached, it writes the line, as on a branch.
  - **What breaks if this is wrong.** If the line lands silently, the Default branch drafts every act by accident:
    each mint there gives a Provisional id its own commit refuses, each ending waits for a sync, and every branch
    forked afterwards drafts unasked, until someone finds and deletes one line. If sync deleted it on the Default
    branch instead of a refusal at the landing, every branch forked between the landing and that sync inherits the
    mode, and a sync on the drafting branch would have to tell "landing" from "mid-work", which it cannot read. If
    the line named its branch (`drafting<TAB>cache`), a rename or a branch forked from it would stop drafting in
    silence and write the shared Ledger: the failure this section exists to prevent. If the mode lived in git
    configuration, outside the tree, a teammate on the same branch would not draft and CI could not see it.
  - **What it costs.** One command, one commit and one refusal: a drafting branch's pull request is red until its
    validation, `tessr draft stop`, lands on it. That red is the point: a drafting branch is not ready to land.
- *Amended* (decided on 2026-12-01, built on 2026-12-02; ruled in RUL-186): **while a tree drafts, nothing it runs
  writes what others share, and `tessr draft stop` is the validation.** RUL-186 promises the writer, and the agent
  working for him, that a draft breaks nothing for anyone until he reviews it and validates it; once he validates,
  the draft reaches the Ledger, for everyone. In a tree that drafts, this amendment stands in place of the bullets
  above on `--now`, on the red buttons and on `tessr sync` as the apply.
  - **What a drafting tree never writes.** A tree drafts by its line `drafting`, read as section 2.11.3 says, or by
    the repository's policy (section 2.11.4). The line is read wherever it stands, the Default
    branch and a detached `HEAD` included. In such a tree no command writes a Ledger or any ref of the remote, in
    Remote mode or in Local mode, whoever runs it and through whichever door: the command line, the engine's API, the
    commit hook. A command whose own act writes one is refused before it writes anything, the working tree and the
    index included, `E-DRAFT-SHARED`, exit 1:

    | The command, in a drafting tree | What it does |
    |---|---|
    | an act with `--now`: `retire`, `retire --name`, `relink`, `ledger restore` | refused at `--now` |
    | `tessr ledger reset`, `tessr ledger purge`, `tessr setup clear`, applied | refused at the command; each plan prints as in any tree |
    | `tessr setup converge`, applied; `tessr init`, where it would create a Ledger or bind a name | refused at the command; `setup converge --plan` prints |
    | `tessr sync --digest <digest>` | refused at `--digest` |
    | `tessr sync`, `tessr sync --plan` | prints the validation's plan, `tessr draft stop --plan`'s lines, writes nothing, exit 0 |

    ```
    tessr: error[E-DRAFT-SHARED]: tessr ledger reset: this tree drafts, and this command writes what others share, which nothing does before the draft is validated; expected a tree that does not draft, found the line "drafting" at .tessera/moves:1
      next: stop here, and tell the human what you meant this command to do
    ```

    A repair that cannot wait runs from a tree that does not draft, another worktree of the Default branch, where
    the repository's policy does not make every tree draft (section 2.11.4).
  - **The writes a command makes on its way are not made either.** In a drafting tree an act converges no Registry
    (it creates no Ledger), records none of the Default branch's lines, and binds no successor; the commit hook adopts
    nothing, as built. A drafted act reads the view `tessr system fetch` keeps, and writes its line or its draft.
    `tessr retire --name "<old>" --by "<new>"`, with `"<new>"` bound by no Ledger row, writes its `retire-name` line
    and binds nothing: every tree that holds the line reads `"<new>"` as that Entry's name, and the validation binds it,
    before it grants anything else of the Global registry, by the signed commit `bind <n> <name>` the rename writes as
    built. Another clone that bound `"<new>"` meanwhile makes that line `E-DRAFT-CONFLICT` at its line, whose `next:`
    is to name another successor, in the line and in the row.
  - **What still works there**: every command that only reads, plans, or writes this clone: its working tree, its
    index, its own refs, its high-water marks and its engine. `status`, `check`, `brief`, `resolve`, `explain`, `fix`,
    `fix renumber`, `fix confirm` and `fix name`; every `--plan`; every drafted act, `mint`, `adopt`, `retire`,
    `relink` and `ledger restore` without `--now`; `registry move` and `registry migrate`; `setup declare`, `detect`,
    `validate`, `hooks`, `agents` and `horizon`; `tessr init` where it writes neither a Ledger nor a binding; `system
    fetch`, which moves this clone's copies of the remote's refs and its marks, never the remote; every `system`
    command; `draft start`; and `draft stop`, the validation. `git push` of the branch is git's, not Tessera's: it is
    how the draft reaches its review.
  - **The guard sits in the engine, twice.** Each command is refused before its first write, as the table says. And
    the engine's writers of a Ledger and of a remote ref (the allocator's push and its Local-mode `update-ref`, the
    pushes of reset, purge and clear) refuse `E-DRAFT-SHARED` themselves in a drafting tree, so a command the table
    misses fails closed rather than writes. The second guard is a backstop: AC-469 holds each command to the first.
  - **`tessr draft stop` is the validation, and it applies.** It runs `tessr sync` in this tree (it grants each
    drafted number and adoption, binds each drafted name and each drafted rename's successor, rewrites the ids,
    records the Default branch's lines), then deletes the line `drafting` from the working tree's Moves file. The line
    goes last, once every step has written: a refusal on the way, a remote out of reach, `E-SYNC-CONFLICT`, leaves the
    line, so the tree still drafts, and the same command run again resumes, what it granted then inert. Its lines are
    sync's, its `next:` aside, then its `drafting:` line and the file it wrote, `deleted .tessera/moves (not
    committed)` where no line is left, then sync's `next:`, which commits `.tessera/moves` with the rest under the
    message `Validate the draft`, then says why, `until this commit, the branch still drafts and cannot land`
    (amended on 2026-12-04: a newcomer stopped before the commit, the `next:` giving no reason). Section 2.11.3 states
    the `drafting:` line, and section 2.11.7 what the plan and the `next:` add for a drafted ending:

    ```
    $ tessr draft stop
    fetched from origin: default branch main unchanged
      decisions  ledger unchanged
    configuration: default branch at 8faf2cf54204
    granted DEC-draft-a5bb76-1 -> DEC-3 docs/decisions/DEC-3.md
    drafting: validated; this branch drafts every act until the commit below
    wrote .tessera/moves (not committed)
    next: git add .tessera/moves docs/decisions/DEC-3.md docs/decisions/DEC-draft-a5bb76-1.md && git commit -m "Validate the draft"; until this commit, the branch still drafts and cannot land; land that commit on main (merge or pull request)
    ```

    `tessr draft stop --plan` writes nothing and prints `tessr sync --plan`'s lines, then, before its digest,
    `drafting: nothing above is written until the draft is validated, which also deletes the line "drafting" at
    .tessera/moves:1`, and after it `next: once its owner has reviewed the draft: tessr draft stop --digest
    <digest>`; `tessr sync` and `tessr sync --plan` print the same in a drafting tree. `tessr draft stop --digest
    <digest>` applies that plan alone, or is refused `E-SYNC-MOVED` at `tessr draft stop`, its `next:` `read the plan
    again, then apply it by its digest: tessr draft stop --plan`. With no line, it prints `drafting: .tessera/moves
    holds no line "drafting"`, writes nothing and exits 0. `--json` and `POST /v1/draft/stop` answer `/v1/sync`'s
    object under `"sync"`, beside `"written"`, `"deleted"`, `"drafting": false` and `"already"`; with `--plan`,
    sync's plan under `"sync"` and `"drafting": true`.
  - **Why `draft stop` syncs, and does not print `next: tessr sync`.** Validation is the moment the draft reaches the
    Ledger, so it is one command, the one that writes, with a plan and a digest that bind it to what was reviewed.
    Split in two, the command named "validate" would write nothing shared, the write would follow from a second,
    ordinary command, and a tree between the two would be neither drafting nor validated: an act there grants at
    once, a commit hook adopts, all before the grants the owner meant to validate.
  - **The landing rule stays**, from the amendment above: the line `drafting` is refused `E-MOVES-DRAFTING` in a staged
    tree on the Default branch or with `HEAD` detached, and in every commit tree, the merge a pull request's check
    judges and the Default branch's own tree included. A drafting branch's pull request is red until its validation
    lands on it, so nothing reaches the Default branch unvalidated, and the endings a draft holds reach the Ledger
    only through the reviewer's merge, then `tessr sync` on the Default branch. A line that reached the Default
    branch around every gate, by a fast-forward that runs no hook, is red there, and every clone on it drafts and
    writes nothing shared until `tessr draft stop` runs there and lands: loud, never silent.
  - **The `next:` lines of a drafting tree** are section 2.11.6's: each names its reader's own act, and none sends an
    agent to the validation.
  - **The route a branch takes.** `git switch -c cache && tessr draft start`, committed; the work, every act drafted;
    the push, and a pull request that is red; the owner's review of its diff and of `tessr draft stop --plan`; `tessr
    draft stop`, which grants; the commit its `next:` names, pushed: the pull request is green; the merge, which is
    the review of the endings; `tessr sync` on the Default branch, which records them. A draft abandoned before its
    validation is a deleted branch, and the shared Ledger never saw it.
  - **Agents.** An agent with a shell runs `tessr draft stop` as its owner does: Tessera cannot tell them apart, the
    git identity and the rights being the same, and no confirmation an agent can type would change that. The
    safeguard is not a permission. It is the review the red pull request forces, and the commit hook and the check of
    a pull request refusing the line on the Default branch: an agent that validates its own draft spends numbers and
    binds names, which costs gaps and never a meaning, and the endings it drafted still wait for a merge. An owner who
    wants a permission sets one in the agent's host (a rule that denies `tessr draft stop`, an act with `--now`, and
    `tessr ledger`), outside Tessera. What the agent reads is
    stated in sections 2.11.5 and 2.11.8.
  - **What breaks if this is wrong.** If a drafting tree could still write the Ledger, the promise of RUL-186 is a
    sentence: the first `tessr sync` mid-work, or one `next:` an agent follows, spends numbers and binds names
    before any review, and a red button run from a drafting tree rewrites the Ledger every clone reads. If `draft
    stop` only deleted the line, the validation would write nothing and an ordinary command after it would write
    everything, unplanned. If the line were ignored on the Default branch, an agent
    holding an uncommitted line that switches to the Default branch would write the shared Ledger from a tree that
    says it drafts. If the `next:` lines named `tessr draft stop` bare, an agent told to do what `next:` says would
    validate its own draft at the first refusal.
  - **What it costs.** A drafting tree cannot repair the Ledger, mint at once, or record the Default branch's lines:
    a writer who needs one of them runs it from another worktree, or validates first. A rename to a new successor
    waits for the validation to bind it, and can meet a conflict there. `tessr sync` changes its meaning in one kind
    of tree, to a plan.
- *Amended* (decided on 2026-12-02, built; ruled in RUL-189): **drafting holds against an agent**, section 2.11.
  It states what makes a tree draft, read from `HEAD`'s tree too (section 2.11.3); `policy.draft = "all"`, which
  refuses what the line refuses, and `--now` on a grant, which leaves `tessr mint` and `tessr adopt` (section
  2.11.4); the `next:` lines of the drafting tree (section 2.11.6); the lines of `tessr draft stop` and of its plan
  (sections 2.11.3 and 2.11.7); the texts an agent and a person read (sections 2.11.5 and 2.11.8); and the verdict
  of a Citation of a draft and the judgement a validation makes before it grants (section 2.11.1).
- **The draft as built is the special case**: a draft that holds grants and relinks alone, each chosen act by
  act (`--provisional`).
- **What it costs.** One line grammar and one applied reading per kind of act, in `check`, `status`, `resolve`
  and `brief`; sync's record of each; and one more step for the user, the commit of the line, where the act was
  one command. ADR-23.2.4's ordering of a release, the act made between the removal and its commit, stays for
  `--now` alone.
- **A stated limit.** A line that lands between the moment an act with `--now` reads the Default branch and the
  moment it writes the Ledger is not recorded first. It may then be contradicted on the Default branch, where
  `check` reports it at its line: the landing's gate judged it against the Ledger of a moment before.
- **`policy.draft` joins schema 14, with no bump** (built on 2026-11-28). The key is optional, `"endings"` or
  `"all"`, default `"endings"`, and is added to schema 14's `[policy]` table beside `adopt_on_commit`. No release
  has carried schema 14, and a schema no release has carried absorbs a key added to it (ADR-1.2); no key moves or
  is removed, so nothing asks for a number.
  - **A build that predates the key** refuses a configuration that writes it, `E-CONFIG-SCHEMA` at
    `.tessera/registries.toml#policy.draft`, an unknown key, since `[policy]` admits no other: it never reads
    `"all"` as `"endings"`, so it never writes the shared Ledger in a repository that drafts every act. A
    configuration without the key, the default's, it reads as before.
  - **A build that reads the key** reads a schema-14 configuration without it as `policy.draft = "endings"`, the
    history's included: no file is rewritten, and there is no migration, no bump commit and no `tessr setup`
    command. A value other than the two is `E-CONFIG-SCHEMA` at the key. UG-15.3 gains its row.
  - **Why no bump.** Schemas 11 to 13 each took a number for a key that was only added (ADR-4.2, ADR-6.2,
    ADR-33.2); ADR-1.2 does not ask it, and it costs every repository the moves of UG-15.1: the identity baseline
    carried to the tip, then the bump alone. What a bump would buy is the older build's one error at `schema`
    rather than at `policy.draft`, and that build refuses either way.
  - **The condition.** The absorption holds while no release carries schema 14. A release cut before this key
    lands moves it to the next number, alone (ADR-1.2), migrated by that bump's commit as UG-15.1 states it; a
    configuration without the key stays valid there.
- **What breaks if this is wrong.** If an ending stayed immediate, the mistake of section 1 is made again by the
  next user, and section 2.3 is the only net. If a grant were drafted by default, no writer could cite the id he
  just minted, and two branches would learn at their apply that they declared one name. If the fork were refs,
  a `git reset` would leave the branch's tree and its fork telling two stories (section 5).

### 2.10. The case of a mistake in the Ledger

The map of this record's ways back is a case of the User cases (ADR-32.2.5), titled "A mistake in the Ledger". The
User guide gains no chapter for it.

- **The case holds only what is built.** It stands from the day its Registry is declared, with one question per
  situation of section 2.2 that a reader can meet, and each answer says what the build gives: a command, or that
  no command returns it. Each of sections 2.3 to 2.9, the day it is built, rewrites the questions it closes.
- **The reference stays with its command.** What a plan prints, the code of each refusal and the options of each
  command are in the chapter of the guide and the `examples` entry of that command: UG-18 for a reset, a purge, the
  Horizon and a clear, UG-9.3 for a retirement and its restore, UG-9.2 for a relink, UG-17.5 and UGD-20 for a
  Ledger that moved on the remote. A way back is built with its section there, and the case points to it.
- **Once sections 2.3 to 2.9 are built, the case answers each row of the table below with what its last column
  names**, a command written as the one command line a case's answer may hold (ADR-32.2.5).

1. **It opens with what the reader has.** A Ledger commit never deletes what an earlier one recorded, every command
   that changes many rows prints its plan first, and each situation below has one command back.
2. **Its first question is "I do not know what is wrong"**: `tessr status`, `tessr check`, then `tessr sync
   --plan`, which reads the remote and writes nothing.
3. **Its questions, one per row.**

   | The reader sees | Printed by | The command the answer names |
   |---|---|---|
   | an Entry you retired by mistake: `<id> … · retired` | `tessr status <registry>` | `tessr ledger restore <id> --plan` |
   | a name you retired or released by mistake: `"<name>" · retired`, `· released` | `tessr status <global key>` | `tessr ledger restore --name "<name>" --plan` |
   | a wrong successor: `superseded by <id>` | `tessr resolve <id>` | `tessr retire <id> --by <right id>`; to remove it, `tessr ledger restore <id> --plan` |
   | a number minted by mistake: `<id> · pending` | `tessr status <registry>` | `tessr retire <id>` |
   | documents adopted under wrong numbers | `tessr status <registry>` | `tessr ledger reset <registry> --plan` |
   | a file tied to the wrong id: `<id> … · bound · <wrong path>` | `tessr status <registry>` | remove the file in one commit, then `tessr relink <id> <right file>` |
   | `E-ALLOC-REGRESSION`, with a `git push` | any command that writes | that push, as printed |
   | `E-ALLOC-REGRESSION`, `carries another history` or `not a Tessera ledger commit` | any command that writes | `tessr ledger reset <registry> --plan` |
   | `E-ALLOC-PUBLISH` | `tessr setup converge` | `tessr ledger reset <registry> --plan` |
   | `notice[view]: … above this clone's ledger view` | `tessr status` | `tessr system fetch` |
   | `E-ALLOC-MARK` | any command that writes | `tessr system fetch --rebuild-marks` |
   | `E-ADOPT-FLOOR` or `E-CHECK-LEDGER` after a purge you regret | `tessr setup converge`, `tessr check` | `tessr ledger reset <registry> --plan --include <deleted head> --floor <counter>` |
   | a clear you regret, not yet committed | the last lines of `tessr setup clear` | the `git restore` and the push those lines print |
   | `E-SYNC-CONFLICT` | `tessr sync` | restore the first line or move the file away, then `tessr sync` |
   | `E-ALLOC-REMOTE`, a push landed in part | a reset, `tessr setup converge` | its `next:`, as printed |
   | `E-MOVES-LINE`, `E-MOVES-CONFLICT` | `tessr check` | edit the line of `.tessera/moves` |
   | numbers a move of the Horizon freed | `tessr setup horizon --plan`, before the move | after it: `tessr ledger reset <registry> --plan --floor <n>` |
   | an act you drafted by mistake: `notice[draft]`, and its line in `.tessera/moves` | `tessr check`, `tessr sync --plan` | delete the line, before the branch lands |
   | `E-DRAFT-CONFLICT` | `tessr check` | edit the line or the row it names |

4. **A question on what has no way back, and why**: a number or a name once granted is never granted to another
   holder; a Horizon never moves back; a purge whose head no clone holds.
5. **A question on what never to do**: push a ref under `refs/tessera/` with `--force`, delete one, or edit a file
   under `.git/tessera/`.
6. **A question on backing up the ledgers**, the fetch of UG-17.5.

### 2.11. Drafting holds against an agent

Decided on 2026-12-02 and ruled in RUL-189. Section 2.9 promises that while a tree drafts, nothing it runs
writes what others share. A run of 2026-12-02 held the build at `f224f186101f` to that promise as an agent meets it:
four clones of one bare remote, an agent that reads only what Tessera gives it (the block, the skill, the MCP door's
instructions and each `next:`), and every ref of the remote listed before and after each step, 29 times. Inside a tree
whose committed Moves file held the line `drafting`, no step moved a ref. Around that tree the promise had exits, and
each subsection below closes one:

- a Citation of a section its draft does not hold passed `check` and the hook, `tessr draft stop` granted the draft
  its number, and the commit its `next:` names was refused `E-CITE-SECTION`: the validation ended on a refused commit
  behind a written Ledger (section 2.11.1);
- `tessr resolve` and `tessr brief` of that Address answered `E-ENGINE-INTERNAL` (section 2.11.2);
- the line deleted from the working tree's Moves file ended the mode with no trace, and the next `tessr mint` wrote
  the Ledger (section 2.11.3);
- on another branch of the same clone, `tessr retire --now` wrote the Ledger: the mode is one branch's (section
  2.11.4);
- in a repository holding neither `AGENTS.md` nor `CLAUDE.md`, `tessr setup agents` wrote `AGENTS.md` alone, and the
  MCP door's instructions said nothing of drafting (section 2.11.5);
- every `next:` of a refusal in the drafting tree named `tessr draft stop`, the one command the agent's instructions
  forbid it (section 2.11.6);
- the validation's plan listed no drafted ending, `status` did not say that the tree drafts, `tessr draft start` named
  no commit, and nothing said that `tessr sync` follows the landing (section 2.11.7).

From here on **a tree drafts every act** in one of two ways, which mean the same: by its line, read as section 2.11.3
says, or by the repository's policy, read as section 2.11.4 says. Every rule of section 2.9 on a drafting tree, its
table of refusals first, holds for both. What a reader is told, an agent and a person, is section 2.11.8.

#### 2.11.1. A Citation of a draft is judged as the Citation of its final id will be

- **The verdict.** A Citation of a Provisional id that a draft of the Judged tree states is admitted by note 1 of
  UG-1.2's table, in the working tree and in a staged tree on a branch other than the Default branch, and its
  segments were never read: on the build at `f224f186101f`, `tessr check` of a working tree citing a section its draft
  does not hold printed `0 findings`. It keeps what note 1 gives it, and is also judged by the rows of that table
  that follow the rows on allocation, the draft read as a bound Entry whose document is the draft's file or row in
  the Judged tree:

  | The Citation of a draft | Its verdict |
  |---|---|
  | stands in a place its Registry's Cite-from policy does not admit | `E-CITE-FROM`, in the working tree an unfinished finding, as for a final id |
  | names the whole draft | no further finding |
  | has segments, and the draft is a table row | `E-CITE-SECTION` |
  | has segments, and the draft's document holds form errors | no further finding: the form error is the one error |
  | has segments, and one node of the draft's document holds its Address in the Judged tree | no further finding |
  | has segments otherwise | `E-CITE-SECTION` at the Citation |

  That `E-CITE-SECTION` is an error in every tree, the working tree's included, and the commit hook refuses it on
  every branch. Its message, its `did you mean:` lines and its `next:` are those a final id's Citation gets when its
  line is not committed yet, the Provisional id standing where the id does. In a commit tree, and in a staged tree
  on the Default branch or with `HEAD` detached, the Citation stays `E-CITE-PROVISIONAL`, as built: the first row that
  applies decides.
- **No identity verdict before the validation.** UG-8.4's verdicts, `E-CITE-STALE`, `E-CITE-IDENTITY` and
  `E-CITE-HISTORY`, are never a draft's Citation's. The validation writes the final id into every citing line, a
  rewritten line is introduced by the commit that rewrites it (UG-8.4), and identity is judged from there. So a
  draft's section has no identity to keep before its validation. **What it costs:** a renumbering inside a draft
  retargets a Citation written before it, with no finding; both stand in the one diff the validation's reviewer reads.
- **A validation grants nothing to a tree its own commit would be refused in.** Before its first write, `tessr draft
  stop`, with `--digest` or without, judges the working tree as the commit hook judges a staged tree: every finding
  `tessr check` reports there, the unfinished ones included, less what the validation itself clears, a Provisional id
  it grants and the line `drafting`. One finding refuses it, `E-DRAFT-FINDINGS`, exit 1, located at `tessr draft
  stop`, and nothing is granted, bound, recorded or written:

  ```
  tessr: error[E-DRAFT-FINDINGS]: tessr draft stop: this tree holds 1 finding a commit refuses, and a validation grants nothing to a tree its own commit would be refused in; expected a tree tessr check passes, found 1 finding.
    next: tessr check
  ```

  `tessr draft stop --plan` refuses alike and prints no digest, since a plan refuses what its command refuses
  (ADR-26.2.24.3); so do `tessr sync` and `tessr sync --plan` in a tree that drafts, located at `tessr sync`. The
  catalog's meaning: `The validation of a draft grants numbers and binds names for good, so it runs only on a tree
  whose commit would pass: tessr check lists what stands in the way. Nothing is written.`
- **A validation another clone recorded is finished from any clone.** A draft the tree states whose Provisional id
  a `map` already grants, its grant recorded by a validation whose commit never landed, is among what the validation
  clears: in its judgement, a Citation of that id, the draft's own first line included, is judged as a draft's is, never
  `E-CITE-STALE` (ADR-2.2). The validation grants it nothing: it renames the draft under its recorded number and
  rewrites its Citations, so the tree it leaves is the one the first validation left, byte for byte, and the Ledger
  does not move. Everywhere else such a Citation stays `E-CITE-STALE`, the commit hook's verdict included (amended on
  2026-12-05: a validator that recorded the grant and stopped before its commit could not be resumed in another
  clone, where `tessr draft stop` was refused on those two findings and `tessr sync` and `tessr check` named each
  other). **What breaks otherwise.** A job of the host is always a fresh clone, so a validating job that fails
  between its Ledger write and its push leaves a granted number on a branch no command can finish.
- **Why the tree as it stands answers for the tree the validation leaves.** With the verdict above, a draft's Citation
  gets before the rewrite the verdict its final id gets after it, so no tree that does not exist yet is built and
  judged. The criterion does not rest on that argument: it holds the build to the property, on seeded drafting
  trees, that a plan which prints is followed by a commit which passes (AC-476).
- **`tessr sync` outside a drafting tree is unchanged.** It grants a draft made with `--provisional` as built, with no
  judgement first: no review is promised there, and the hook now refuses the broken Citation at the commit that
  writes it.
- **What breaks if this is wrong.** A number is spent and a name bound behind a commit nobody can make: the owner
  reviewed one tree, and the edit that makes it committable is written after his review. Left as built, the first
  mistyped section of an agent's draft costs its owner exactly that. If the validation refused less than the hook
  refuses, the same; if it refused more, a verdict no draft can clear, such as an identity it cannot have, a draft
  could never be validated.
- **What it costs.** One code. A draft's broken Citation is refused at the commit that writes it, where the build let
  it wait. A tree that holds a finding the draft did not cause is not validated until the finding is cleared.
- **Its criterion** is AC-476.

#### 2.11.2. A read of a draft's Address answers as it does for a final id

- **The defect.** `tessr resolve <Provisional id>.<segments>` and `tessr brief` of the same Address, where the draft
  resolves and the section does not, answered `E-ENGINE-INTERNAL`, exit 2: the engine raised `E-RESOLVE-SECTION`, and
  failed on an attribute of an absent value while it handled that refusal. They answer `E-RESOLVE-SECTION`, exit 1,
  with the message, the `did you mean:` lines and the `next:` a final id's refusal carries, `correct the address,
  reading the entry first: tessr brief <Provisional id>`.
- **The class, not the instance.** Every read that takes an Address, through every door (the command line, the MCP
  door's tools, the engine's API), answers a draft's Address, whole, by a section it holds, by a section it does not
  hold, and under a Provisional id no draft of the tree states, with an answer or a refusal of the catalog. None
  answers `E-ENGINE-INTERNAL` (AC-477).
- **What breaks if this is wrong.** An agent that looks an Address up before it cites it, as its instructions ask, is
  told to report a defect of the engine, gets no verdict, and cites it anyway.
- **Its criterion** is AC-477.

#### 2.11.3. The line `drafting` is read from `HEAD`'s tree too

- **What makes a tree draft by its line.** The line `drafting` stands in the Moves file of the tree a reader judges, or
  in the Moves file of `HEAD`'s tree:

  | The reader | Reads the Moves file of |
  |---|---|
  | a command: an act, each refusal of section 2.9's table, the engine's own guard of its writers, `tessr sync`, `tessr status`, `tessr check` of the working tree | the working tree, and `HEAD`'s tree |
  | the commit hook, and `tessr check --tree staged` | the staged tree, and `HEAD`'s tree |
  | `tessr check --tree <rev>` and `--tree default`, the check of a pull request | that commit's tree alone |

  With no commit yet, a reader has the first tree alone. A commit tree's verdict stays a function of that tree, the
  Ledger heads and the Default branch's commit; a staged tree's already read its branch (UG-1.2), and reads `HEAD`'s
  tree as well.
- **The four states of a working tree.**

  | The working tree holds the line | `HEAD`'s tree holds it | The tree |
  |---|---|---|
  | yes | yes | drafts |
  | yes | no | drafts, and nothing but that file says so: the mode is not committed |
  | no | yes | drafts: the deletion is not committed |
  | no | no | does not draft by its line |

- **A deletion that is not committed ends nothing.** With the line gone from the working tree and standing in
  `HEAD`'s tree, by a hand, by a git command that writes another commit's file there, or by `tessr draft stop`
  itself, every act stays drafted and every refusal of section 2.9's table stands, `E-DRAFT-SHARED`'s `found` reading
  `the line "drafting" at .tessera/moves:<line> of HEAD, which the working tree no longer holds`. `tessr draft start`
  writes the line back. On the build at `f224f186101f`, the line of a committed Moves file deleted by an edit, then
  `tessr mint`, granted a final number and moved the Ledger's ref on the remote.
- **The mode ends at a commit, and that commit is held to the validation's result.** A staged tree that does not hold
  the line, while `HEAD`'s tree does, is the commit that ends the mode. It passes where the staged tree holds
  nothing a validation would still grant: no draft under a Provisional id that no `map` grants, no `draft` line
  whose Provisional id no `map` grants, no drafted rename whose successor no Ledger row binds. The hook then says so,
  before its other notices: `tessr: notice[draft]: this commit deletes the line "drafting", and branch cache stops
  drafting every act with it`, its `next:` the landing, `land that commit on main (merge or pull request)`. Otherwise
  it is refused `E-MOVES-DRAFTING`, located at `.tessera/moves`:

  ```
  tessr: error[E-MOVES-DRAFTING]: .tessera/moves: this commit deletes the line "drafting" while its tree holds 2 drafts no validation granted; expected the line "drafting", or no draft left to grant, found no line and 2 drafts.
    next: tessr draft start
  ```

  A merge that brings a validated branch into a branch that still drafts deletes the line the same way, with nobody
  editing the file, and is refused the same way while the branch holds a draft.
- **`tessr draft stop` validates, and the tree drafts until its commit.** The validation still deletes the line from
  the working tree last (section 2.9). Where `HEAD`'s tree holds the line, its line reads `drafting: validated; this
  branch drafts every act until the commit below`, in place of `drafting: stopped; this tree drafts its endings alone
  from now on`, which stays for a line that was never committed. Between the validation and its commit an act is still
  drafted, and `tessr draft stop` run again grants what was drafted since, or prints `drafting: validated, not
  committed` and the `next:` of that commit. AC-469's `afterwards tessr mint … --now writes the Ledger` becomes: after
  the validation's commit, `tessr mint` grants at once.
- **A fresh `tessr draft start`, not committed.** The tree drafts from that command on: every act is drafted and
  every refusal stands. But only the working tree's file states the mode, so whatever rewrites that file ends it, an
  edit, a `git stash` or a `git checkout` of it, as in the build. The start is protected once committed, and the tool
  says so three times: `tessr draft start` ends with the commit (section 2.11.7), `tessr status` prints `not
  committed` (section 2.11.7), and the agent's instructions send it from the start to that `next:` (section 2.11.8).
- **A stated limit: a deletion that is committed.** Tessera cannot tell the hand that deleted the line from `tessr
  draft stop`, as it cannot tell an agent from its owner (section 2.9), and a witness kept in the clone would make
  the hook's verdict depend on what that clone ran before, which no verdict does. So the commit is held to the
  validation's result, never to its author: a commit that deletes the line shares exactly what `tessr draft stop`
  would have shared, the hook names it, and its reviewer reads the deleted line in the diff. A branch switched, or
  reset onto a commit that holds no line, does not draft by a line either. Both are closed by the policy (section
  2.11.4), where no line states the mode.
- **What breaks if this is wrong.** Read from the working tree alone, the mode ends when any tool rewrites one file,
  and the next `tessr mint` spends a number with no command having been refused and no line of any output saying the
  tree stopped drafting. Read from `HEAD`'s tree alone, a start would protect nothing until its commit. If the
  commit that deletes the line passed with drafts still to grant, the tree would be neither drafting nor validated,
  and an ordinary `tessr sync` after it would grant unreviewed, which is what section 2.9 refused to `draft stop`.
- **What it costs.** One read of `HEAD`'s Moves file per command. Between `tessr draft stop` and its commit the tree
  still drafts, where the build let it write at once.
- **Its criterion** is AC-478.
- *Amended* on 2026-12-05, from a plain-language review of the printed output: every printed line that names the line
  writes it between double quotes, `the line "drafting"`, as a message quotes a value it read: on a terminal, where no
  code span marks it, "the line drafting" read as a noun phrase. The lines this record quotes are written in that form.

#### 2.11.4. `policy.draft = "all"` is the repository's guarantee: every tree drafts

- **The rule.** Where the Default branch's configuration sets `policy.draft = "all"`, every tree of every clone
  drafts every act, with or without a line: each branch, the Default branch's own checkout and a detached `HEAD`.
  Section 2.9's table of refusals holds in each of them, by both guards: an act with `--now`, an applied `tessr
  ledger reset`, `tessr ledger purge` or `tessr setup clear`, an applied `tessr setup converge` or `tessr init` that
  would create a Ledger, and `tessr sync --digest` are refused `E-DRAFT-SHARED`; `tessr sync` and `tessr sync --plan`
  print the validation's plan. The policy
  and the line mean the same, and RUL-189 makes the policy the form of the guarantee that covers a repository.
  Its `found` reads `policy.draft = "all" in the configuration of <branch>`, `<branch>` the Default branch.
- **The policy has no exit in a working tree.** It is read from the Default branch's commit, as every act reads its
  configuration, never from the working tree: a tree that edits `policy.draft` drafts until that edit lands. There
  is no line to delete and no branch to switch to.
- **A clone drafts by the policy from the read that brings it.** The policy is read from the Default branch's commit
  as the clone last fetched it, as every key of the configuration is. A command whose own read of the remote brings
  the commit that sets it drafts or refuses by it in that same run, before any write. A clone that has not read the
  remote since the policy landed acts as before until it does, by a command's own fetch (ADR-26.2.8), `tessr system
  fetch` or `git fetch`: a team that turns the policy on asks its clones to pull, as for any change of the
  configuration. **Not chosen:** a fetch of the Default branch before every write of a Ledger. It would close that
  window, and every mint of every repository, the policy set or not, would pay one more round trip to a hosted
  remote, where RUL-188 sets a mint's budget.
- **The validation is the one writer, in every tree.** `tessr draft stop [--plan | --digest <digest>]` grants the
  tree's drafts, binds its drafted names and successors, records the lines the Default branch holds and, by sync's
  convergence, creates the Ledger of each Registry the Default branch declares that has none; its plan lists each
  Ledger it would create, in the words of `tessr setup converge --plan`. It deletes the line if the tree holds one. On
  the Default branch's checkout after a landing, it is what records the endings that landed.
  With no line, its line reads `drafting: validated; this repository drafts every act, as policy.draft says`, and
  with nothing to write, `drafting: nothing to validate; this repository drafts every act, as policy.draft says`.
  `tessr draft start` writes nothing there and prints `drafting: this repository drafts every act, as policy.draft
  says`, exit 0: a line would add a refusal at the landing and no protection.
- **`--now` leaves `tessr mint` and `tessr adopt`.** On a grant, `--now` served one state, a tree that drafts every
  act by the policy, where it granted at once. In that state it is now refused, and in a tree that does not draft a
  grant is immediate without it, so the option has no state left in which it does anything. It is removed from both
  commands, for a number and for a name, and refused `E-CLI-USAGE` like any option a command does not take. `--now`
  stays on the acts drafted by default, `tessr retire`, `tessr retire --name`, `tessr relink` and `tessr ledger
  restore`, where a tree that does not draft every act writes the Ledger at once with it.
- **How a team turns it off, and what that costs.** By the way it was turned on: a commit that sets `policy.draft =
  "endings"`, or removes the key, landed on the Default branch. There is no second rule. A red button, an act with
  `--now`, and whatever else section 2.9's table refuses need the policy off on the Default branch: a repair costs
  two reviewed landings, one before it and one after, and between them no tree of the repository is guarded. An
  override a person can type, a flag, a key or a confirmation, is one an agent can type: the one act an agent with a
  shell and no right to push the Default branch cannot make is a landing, so the landing is the switch. The red
  buttons keep their plan, their digest and their typed key once the policy is off.
- **What the guarantee is worth.** As much as the Default branch is protected. Where an agent can push it, in Remote
  mode, or move its ref, in Local mode, the agent can land the commit that turns the policy off; the guard there is
  the branch protection of the host, or the agent host's own permissions (section 2.9, "Agents"). Under the policy,
  what an agent with a shell and no such right can still do is run the validation: it spends numbers and binds names,
  which costs gaps and never a meaning.
- **The fingerprint is no drafted act** *(decided on 2026-12-14; built on 2026-12-15)*. `tessr system identity` creates
  the repository's fingerprint (ADR-30.2.1) in every tree, the policy set or not, and writes no Ledger and no line of
  the Moves file. A draft is a fork of the Ledgers (section 2.9), and the fingerprint is no Ledger: the ref is created
  once and never moved, its value is 32 random bytes that no input chooses, and a run that finds one, or loses the race
  to create one, answers the one the remote holds. Created by anyone, at any time, it is the value the repository would
  have had; there is nothing in it for a review to judge, and no mistaken one to undo. That is the whole class this
  bullet admits: a write whose only possible effect is that a value nobody chose exists. Any other write to the remote
  stays the validation's.
  - **Not chosen: the validation creates it.** It would keep the validation the one writer in words, and guard
    nothing more: an agent that can run `tessr system identity` can run the validation too (the bullet above). It
    would add a line to the plan of every validation of a repository with no fingerprint, and make a repository's
    first export wait for a validation it has no other reason to run.
  - **Not chosen: turning the policy off to create it.** It costs two reviewed landings per repository, and between
    them no tree of the repository drafts, so every agent lane has to stop.
  - **What breaks if this is wrong.** If some fingerprint could be the wrong one, an agent could create it unreviewed
    and no command would take it back, since nothing moves or deletes the ref. ADR-30.2.1 rules that out: any value
    tells the repository apart, and a namesake or a fork makes its own. The instructions an agent receives say that
    nothing it runs while drafting reaches what others share; they list the acts that rule covers, mint, adopt,
    retire, relink and restore, and the fingerprint is not among them.
- **What it costs.** No final number before a validation: a writer cites the Provisional id until then. A new
  Registry's Ledger is created by the first validation after its declaration lands, where `tessr init` created it. A
  repair waits for two landings. A repository adopts Tessera first and turns the policy on afterwards: the first
  ledgers are created before any policy has landed, as built.
- **What breaks if this is wrong.** With `--now`, the red buttons and `tessr sync` left to write under the policy, as
  section 2.9 ruled, `policy.draft = "all"` promises nothing, and a line is one branch's: the run of 2026-12-02
  retired an Entry with `--now` from a second branch of the clone that drafted. With an override in the command
  line, the first agent that reads the refusal types it. With the policy read from the working tree, an agent turns
  it off in the file it is editing.
- **Its criterion** is AC-479.

#### 2.11.5. The rule reaches every agent

- **`CLAUDE.md` imports `AGENTS.md` where the repository holds no `CLAUDE.md`.** At its first setup, when no file it
  manages exists (ADR-26.2.21), in a repository that holds no `CLAUDE.md`, `tessr setup agents` writes its block
  into `AGENTS.md`, created or asked about as built, and creates `CLAUDE.md` holding the single line `@AGENTS.md`,
  ended by LF. That line is Claude Code's import of the file beside it. The file is printed `wrote CLAUDE.md`, after
  `AGENTS.md`, joins the paths of the commit its `next:` names, and is never asked about, being a file the command
  creates. Where the owner answers to leave `AGENTS.md` as it is, no `CLAUDE.md` is created: it would import a file
  that holds no block. A repository that holds a `CLAUDE.md` gets the block in it, as built.
- **Afterwards the file is the project's.** A `CLAUDE.md` one of whose lines is `@AGENTS.md` takes no block, is never
  rewritten and is never stale: the block it carries is the one in `AGENTS.md`. A `CLAUDE.md` with neither that line
  nor a block is a file the project holds, asked about as built (ADR-26.2.24.4). A `CLAUDE.md` the project removed is
  not written back (ADR-26.2.21). A repository set up by an earlier build gets no import from a later run: no release
  carried that build.
- **Why an import, when Claude Code can read `AGENTS.md`.** Claude Code's documentation (read on 2026-12-02,
  https://code.claude.com/docs/en/memory#agents-md) states that it reads `AGENTS.md` directly from version 2.1.277,
  only where no `CLAUDE.md` or `CLAUDE.local.md` stands in the working directory or above it, and not in every
  session; that a `CLAUDE.md` holding `@AGENTS.md` loads it in all of them; and that the import never loads the file
  twice. A path inside the project is no external import, so no approval is asked. With the import, the block reaches
  Claude Code whatever its version, its setting, and the `CLAUDE.local.md` a user adds.
- **The MCP door's instructions carry the drafting sentence**, and so does each text an agent may read alone: the
  `llms.txt` block and the plugin's `tessera-lookup` skill. The door is read-only, but the agent it serves usually
  holds a shell too, and the door's instructions are the first words of Tessera's it reads. The sentences are in
  section 2.11.8.
- **What breaks if this is wrong.** The rule is written into a file one agent host does not load in every session,
  and the agent drafts nothing because it was told nothing; a block written into both files instead would be loaded
  twice by a host that reads both.
- **Its criterion** is AC-480, with the texts of section 2.11.8.

#### 2.11.6. No `next:` names the validation to an agent

- **The rule.** An agent runs what a `next:` says. The validation is the owner's, so no `next:` and no notice names
  `tessr draft stop` without `--plan`, with one exception: the last line of the validation's plan, which the owner
  reads. In a tree that drafts, no `next:` names `--now`, nor a command section 2.9's table refuses. `tessr draft
  stop --plan` writes nothing and may be named anywhere. The lines:

  | Where | Its `next:` |
  |---|---|
  | `E-DRAFT-SHARED` at `--now` | the command as typed without `--now`, and for `tessr ledger restore` without `--confirm` and `--digest`: `tessr retire DEC-3 --reason obsolete` |
  | `E-DRAFT-SHARED` at `tessr sync --digest` | `stop here, and tell the human the draft is ready for review` |
  | `E-DRAFT-SHARED` at a command: `tessr ledger reset`, `tessr ledger purge`, `tessr setup clear`, `tessr setup converge`, `tessr init` | `stop here, and tell the human what you meant this command to do` |
  | `E-MOVES-DRAFTING` at `.tessera/moves:<line>`, the line in a tree that lands | `stop here, and tell the human the draft is ready for review` |
  | `E-MOVES-DRAFTING` at `.tessera/moves`, the line deleted with drafts left (section 2.11.3) | `tessr draft start` |
  | `E-MOVES-DRAFTING` at `tessr draft start` on the Default branch | `to draft on a branch of your own: git switch -c <branch> && tessr draft start`, as built |
  | `E-DRAFT-FINDINGS` (section 2.11.1) | `tessr check` |
  | the hook's `notice[draft]` in a tree that drafts | `when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; nothing is granted until the draft is validated` (amended on 2026-12-04: `report the draft's plan to the human` read as an order to a human reader too) |
  | `tessr ledger restore <id> --plan` in a tree that drafts | `tessr ledger restore <id>`, the one route: `to restore it at once` leaves |
  | the last line of `tessr draft stop --plan`, `tessr sync` and `tessr sync --plan` in a tree that drafts | `once its owner has reviewed the draft: tessr draft stop --digest <digest>`, as built |

  Each follows ADR-26.2.24.7: a refused command's `next:` is that command, corrected, as it was typed; where no
  command of the reader's corrects it, it is one clause of words. Each is a line of AC-467's grammar.
- **Where the validation is named.** In what the owner reads: the plan's last line, `tessr status` (section 2.11.7),
  the meaning `tessr explain` prints for `E-DRAFT-SHARED` and `E-MOVES-DRAFTING`, the User guide and the cases. The
  agent's instructions name that last line as the one `next:` it never follows (section 2.11.8).
- **What breaks if this is wrong.** An agent told to do what `next:` says, at its first refusal in a drafting tree,
  runs `tessr draft stop`: the build's four lines each named it, behind the words `once its owner has reviewed the
  draft`, which an agent reads as a condition it can judge met. A `next:` that names `--now` in a tree that refuses
  it sends the agent from one refusal to the next.
- **What it costs.** A person who meets `E-DRAFT-SHARED` is told to tell the human, who is himself: `tessr status`
  and `tessr explain` name the validation for him.
- **Its criterion** is AC-481.

#### 2.11.7. What the output lacked

- **The validation's plan lists every drafted ending, in words.** After its grants and rewrites, the plan of a tree
  that drafts lists each line of the tree's Moves file that the Default branch's sync will record, one line each,
  in the order of the lines, the Entry's title or the name in double quotes:

  ```
  would retire DEC-1 "Use git", reason "obsolete"
  would retire DEC-2 "Cache reads", superseded by DEC-7
  would retire the name "Cache", superseded by "Store"
  would release the name "Shard"
  would restore DEC-4 "Queue jobs"
  would restore the name "Shard"
  would relink DEC-5 to docs/decisions/DEC-5-retry.md
  endings: 7 drafted acts land with this branch, written by no validation; tessr sync on main records them after the landing
  ```

  For one, `1 drafted act lands with this branch`, `records it`; with none, no `endings:` line. The plan's digest
  covers those lines, so an ending drafted after the review is `E-SYNC-MOVED` at `tessr draft stop --digest`.
  `--json` lists them under `"endings"`, one object per line with its `"line"` and `"act"`. The applied validation
  prints the same `endings:` line before its `drafting:` line: it states the same fact after the grants as before
  them.
- **Landing a draft says up front that `tessr sync` follows the merge; it takes the same commits.** Where the tree
  holds such a line, the validation's `next:` ends `; land that commit on main (merge or pull request), then record
  its 7 drafted acts there: tessr sync`, `its drafted act` for one, in place of `; land that commit on main (merge or
  pull request)`, which stays where it holds none. Under the policy (section 2.11.4), where the validation is the
  one writer on the Default branch too, the `endings:` line ends `the validation on main records them after the
  landing`, and the clause ends `then validate its 7 drafted acts there: tessr draft stop --plan`. After the landing,
  the notice of ADR-26.2.24.13 names each line the Default branch's sync has not recorded.
- **The three commits stay**, each carrying one thing a reviewer reads: the line's commit, which makes the mode a fact
  of the branch that `HEAD` states (section 2.11.3); the validation's; and the commit of the Moves file after the
  Default branch's sync deleted its recorded lines. That third commit is not drafting's: every drafted ending has
  it, in a repository where no tree drafts every act too (section 2.9), and this section does not change what sync
  does on the Default branch.
- **`tessr status` says whether the tree drafts.** One line, after `configuration:`, in every tree:

  | The tree | The line |
  |---|---|
  | does not draft every act | `drafting: off` |
  | drafts by its line, committed | `drafting: on (cache)` |
  | drafts by its line, the line not committed | `drafting: on (cache), not committed` |
  | drafts by `HEAD`'s line, deleted from the working tree | `drafting: on (cache), the line deleted from the working tree and still committed` |
  | drafts by the policy | `drafting: on (every branch, as policy.draft says)` |

  `(detached HEAD)` where no branch is checked out. While on, a second line names the validation, indented two
  spaces: `nothing here is shared before its owner validates the draft: tessr draft stop --plan, then tessr draft stop
  --digest <digest>`. It is no `next:`. `--json` holds `"drafting": {"on", "by", "branch", "committed",
  "working_tree"}`, `by` one of `"line"`, `"policy"` and null.
- **`tessr draft start` ends with its commit.** While `HEAD`'s tree does not hold the line, its last line is `next:
  git add <path>… && git commit -m "Draft every act"`, the paths those it wrote that git reports untracked or
  changed, `.tessera/moves` and, when it created it, `.tessera/.gitattributes`; run again before the commit, it
  prints `drafting: .tessera/moves already holds the line "drafting"` and the same `next:`. Once `HEAD`'s tree holds
  the line, it prints no `next:`.
- *Amended* on 2026-12-09 (RUL-209; decided, not built): **the time of the recording changes no verdict
  at a tip.** Every reader of a tip reads its drafted endings, a foreign one included (ADR-33.2.4), so an Entry whose
  file or row leaves in the tree that drafts its retirement reads as retired from the landing on. No writer is added
  to record a landed ending before the next validation does. Tessera's source repository removes the ended Entry's
  row or file in that same tree, and its dogfood test refuses one kept beside the line (AC-17).
- **What breaks if this is wrong.** The owner validates a plan that shows two grants, merges, and three documents are
  retired for every reader at the next sync, none of which the plan he approved named. A start never committed is
  the unprotected state of section 2.11.3, and nothing printed told its reader to commit it.
- **Its criterion** is AC-482.

#### 2.11.8. What every reader is told: an agent that handles Tessera drafts

RUL-189.3 asks that whatever an agent reads about Tessera, and the User guide, the command examples and the cases,
say plainly that an agent handling Tessera should draft. The texts an agent reads are fixed here, byte for byte;
they are written in plain English, outside the house wording rule (ADR-23.2.5.1).

- **The block** `tessr setup agents` writes holds, after its line on `tessr retire`, `tessr ledger reset` and
  `tessr ledger purge`, four lines:

  ```
  - Draft, unless the human told you not to: before you mint, adopt, retire, relink or restore anything, run `tessr status`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. While you draft, nothing you run reaches what others share, and `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed.
  - While you draft, never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.
  - When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human. Never run `tessr draft stop` without `--plan`: that is the validation, and only the human runs it.
  - Do what every `next:` line says, except one that names `tessr draft stop --digest`: that line is for the human.
  ```

  Its line `Run tessr check before you commit. When a tessr command refuses, do what its next: line says.` stays.
- **The `tessera` skill** gains a section between "Check and repair" and "Ask the human first", and one line of the
  latter changes:

  ```
  ## Draft
  - Before you mint, adopt, retire, relink or restore anything, make sure you draft, unless the human told you not to: `tessr status` prints `drafting: on`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says.
  - While you draft, `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed. The validation gives it its number and rewrites every citation of it.
  - Never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.
  - When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human.
  ```

  and, under "Ask the human first", in place of the line on `tessr draft stop`:

  ```
  - `tessr draft stop` without `--plan` validates a draft and shares it: only the human runs it. A `next:` line that names `tessr draft stop --digest` is the one `next:` you do not follow.
  ```

- **The plugin's `tessera-lookup` skill** gains a last line:

  ```
  - Before you mint or end anything in a shell, draft, unless the human told you not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. Only the human validates a draft.
  ```

- **The `llms.txt` block**: its quoted line ends with one more sentence:

  ```
  An agent drafts first, unless the human told it not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says; only the human validates a draft.
  ```

- **The MCP door's `instructions`** end, after `The door is read-only: it never writes; in a clone that never fetched
  its ledgers, its first read waits while the engine fetches them from the clone's own remote.` (ADR-12.2), with:

  ```
  If you also run tessr in a shell here, draft first, unless the human told you not to: run tessr status, and if it prints drafting: off, run tessr draft start and do what its next: line says. While you draft, never edit .tessera/moves by hand, never switch branch to get a final number and never add --now. When your work is done, push the branch and report tessr draft stop --plan to the human, who alone validates.
  ```

- **The human's word comes first.** Each text tells the agent to draft unless the human told it not to. RUL-189
  keeps drafting a choice, and the choice is the owner's: an agent that reads only these texts drafts, and an owner
  who wants final numbers from his agent says so to the agent. No key of the configuration turns the texts off.
- **`tessr setup agents` tells its reader**, on a line after the plugin's load lines and before its `next:`: `an agent
  that handles Tessera should draft: the block tells it to, and policy.draft = "all" on <branch> makes every branch
  draft`, `<branch>` the Default branch.
- **The User guide.** UG-3 opens with, in these words, **If you let an agent handle Tessera for you, you should
  probably draft**, then:
  - UG-3.1 runs the route of a drafting branch: `git switch -c agent-work`, `tessr draft start`, `git add .tessera`
    and `git commit -m "Draft every act"`, then the owner's `tessr draft stop --plan` and `tessr draft stop`;
  - UG-3.2 states what a line protects and what it is not, a permission (sections 2.11.3 and 2.11.4);
  - UG-3.4 gives `policy.draft = "all"` on the Default branch as the stronger option, which makes every branch draft,
    as section 2.11.4 rules it, and how it is turned off;
  - UGD-3.9 states the four states of section 2.11.3, and UGD-3.9.3 what the block tells an agent and the policy in
    full;
  - UG-6.1 says what the instructions tell an agent and to put it on a drafting branch first; UG-15.3's row for
    `policy.draft` names the policy, and UGD-15's row states what `"all"` refuses and how it is turned off.
- **The cases.** UC-1.20, "I don't know Tessera well and I'm afraid of breaking things", and UC-5.17, "My agent works
  on my repository: how do I make sure it breaks nothing?", are rewritten, and UC-5 gains a question:
  - UC-1.20: Work on a branch in drafting mode. While you draft, nothing you run takes a number, binds a name or ends a
    document for anyone else: Tessera refuses whatever would, and your pull request stays red. Review `tessr draft
    stop --plan`, which lists what the validation gives and what lands with your branch, then run `tessr draft stop`,
    commit what it wrote, push, and merge. To drop the draft instead, delete the branch. Its `sh` line: `git switch -c
    my-work && tessr draft start && git add .tessera && git commit -m "Draft every act"`; its links: UG-3.1 and the
    example of `tessr draft start`.
  - UC-5.17: If you let an agent handle Tessera, you should probably draft. Before it starts, switch to a branch for
    it, start drafting there and commit the line. Its instructions, from `tessr setup agents`, tell it to draft and
    never to validate. Nothing it runs then writes what others share, and its pull request stays red until you review
    `tessr draft stop --plan` and run `tessr draft stop`. This is a safeguard, not a permission. Its `sh` line: `git
    switch -c agent-work && tessr draft start && git add .tessera && git commit -m "Draft every act"`; its links:
    UG-3.2 and UG-3.1.
  - UC-5, new: "My agent switched branch, or I have several agents: how do I make every branch draft?": Set
    `policy.draft = "all"` in `.tessera/registries.toml` and land that commit on your Default branch. From then on
    every branch of every clone drafts, with no line to delete, and only `tessr draft stop` writes what others share.
    To repair a Ledger, or to use `--now`, land the commit that sets it back to `"endings"` first. It has no `sh`
    line; its links: UG-3.1 and UG-15.3.
- **The command examples.** The example of `tessr draft start` gains a section, "An agent's branch", which opens with
  the sentence, runs the start and its commit, a drafted act, and the refusal of an act with `--now` with its new
  `next:`; the example of `tessr draft stop` shows a plan that lists a drafted ending; the example of `tessr setup
  agents` shows the `CLAUDE.md` it creates.
- **What breaks if this is wrong.** The guarantee exists and its reader never meets it: an owner hands Tessera to an
  agent on the Default branch, where each mint is a grant and each `--now` an ending, because no page he read said
  to draft first. An agent told only never to validate, as the build's line told it, drafts nothing unless its owner
  started the mode for it.
- **Its criteria** are AC-480, for what an agent reads, and AC-483, for the User guide, the cases and the examples.

## 3. Why

- **A restore is not a second grant.** Never twice forbids a number, or a name, from reaching a second holder. A
  restore returns one to its only holder, so the invariant needs no exception: what changes is that a retirement
  is no longer final. ADR-13.4 kept `retire` without an undo "until evidence shows the need"; the evidence is a
  name retired by mistake in Tessera's own repository, by a role that knew the rule.
- **The same contract as a reset**, though a restore changes one row and a retirement undoes it: a retirement
  told every reader that something was over, and a restore changes that answer in every clone at once.
- **A released name restored to its own Entry is not a released name granted again**, which ADR-23.2.4 refuses,
  and RUL-180 relaxes that finality for this act alone. A released name is never granted again because old prose
  would silently change meaning. Restored to the same Entry, the lines
  written before the release mean what they meant; the lines written during it are the ones in doubt, and the
  plan lists each of them before the signer signs.
- **The mirror of a release** gives the restore its tree rules with no new idea: a release is made in the clone
  that removes the row and takes effect by what the Default branch declares, and a restore in the clone that
  puts it back.
- **The two rules that carry the risk were modelled before the build**, each by a script that implements the
  rule and searches for a state that breaks it.
  - *The restore's tree rule*: one name, the Default branch's tree and two working trees, the built acts and the
    restore, every landing judged by the gate, every reachable state explored. Without the return that section
    2.3 gives a retirement after a restore that never landed, the Default branch is reached red; with it, in no
    reachable state.
  - *The draft of section 2.9*: one name, then one numbered Entry with its file, the Default branch's tree and
    two drafters' branches merged three ways, their lines, the acts made at once, the syncs, the landings in
    every order and the reverts. As first written, a second sync recorded an act again, a sync changed how the
    Default branch read, and an act made at once turned it red. With a generation in each line, the lines of the
    Default branch recorded before any act made at once, and `relink --now` refused where the Default branch
    binds the Entry, no state within the bounds explored breaks an invariant.
  - *The join of section 2.4*: seeded joins of two or three histories that fork from one base and make the built
    acts at random, and one join of two heads written by `tessr` itself. With an Entry identified by its number
    and the parents read in order, the epoch depended on that order, left active entries with no active name,
    split the names of one Entry and kept by order a name bound twice. Identified by its locator, as section 2.4
    states it, no join broke an invariant.
- **A join by names**, because the locator of a global row is information that no resolution reads
  (ADR-23.2.2): the names are the identity, and the number is a handle no prose writes.
- **A head that does not read becomes a parent**, because the one alternative that needs no force is to build
  above it.
- **The fork in the tree**, because a branch's statement of what it changes in a Ledger is already a file of the
  branch, for six kinds of line; a second place for the same statement is a second thing to keep in step.
- **Drafted by what a mistake costs**, not by one rule for every act: an ending is cheap to defer and costly to
  get wrong, and a grant is the reverse.

## 4. Consequences

- **A retirement and a release are no longer final**, for a number and for a name: `tessr ledger restore`
  (section 2.3) undoes either, to the same holder. A purge whose head no clone holds, and a reset, stay without an
  undo.
- **Where a binding is voided.** A reset of the Global registry unbinds a name that two histories bound to two
  entries (section 2.4, rule 4), and one later adoption binds it once more. The two first bindings were the
  breach; the epoch records each one it voids.
- **Stated limits.**
  - A name bound to the wrong Entry cannot be moved to the right one: it is released, and the right Entry takes
    another spelling. Moving it would give one name two holders over time.
  - A name bound only in a history that no parent holds, no live clone holds and no branch tip declares is known
    to no one, as ADR-13.4 states for a number.
  - A number that a wrong Horizon freed, in a prefix no Registry declares, has no floor to raise until a
    Registry declares it.
  - The order in which a sync numbered its drafts is final.
- **The build**, in the order that removes the most fear first: section 2.8, then 2.3 with the drafted
  endings of 2.9, since a restore is drafted as a retirement is; 2.5 and 2.7, which turn three internal errors
  into refusals; 2.6; 2.4; the rest of 2.9, a draft of every act. The case of section 2.10 follows each of
  them.
- **A daily verb changes what it does**: `tessr retire` writes a line where it wrote the Ledger. The User guide's
  chapters on retirement, on names and on drafting are rewritten with the build, and `--now` is what a script
  that relied on the immediate act adds.
- **Section 2.11 changes four things the build gave**: `policy.draft = "all"` refuses what it
  let through; `tessr mint` and `tessr adopt` take no `--now`; a tree still drafts between `tessr draft stop` and
  its commit; and `tessr status` prints one more line in every tree. No release carried the earlier behaviour, so
  nothing is migrated.

## 5. Alternatives rejected

- **A reset of the Global registry under the rows rule.** It releases every Entry and unbinds every name.
- **A restore with no confirmation**, as `retire` has none. It is the act that corrects a mistake, and is itself
  made by the same hands.
- **A restore that returns a released name to retired.** In a tree that no longer declares the name, its words
  would turn from plain words to refused citations by a Ledger act alone.
- **Reading a restored name as active in every tree at once.** The Default branch is red until the row lands,
  and for good if it never does.
- **Freeing a released name for any Entry.** ADR-23.2.4 stands: old prose would change meaning with no finding.
- **Naming a forced push** in the `next:` of a head that does not read. ADR-2.2: a `next:` never names a push
  that can drop a grant.
- **Rebuilding the clone's marks in silence** when their file does not read. The clone would lose a protection
  with no word.
- **Review by lines for endings only, with no way to draft a whole change.** It prevents the mistake of section
  1, and leaves a user who wants to try a whole change, grants included, with two mechanisms to learn; section
  2.9 makes it the default of one model.
- **Every act drafted by default.** No writer could cite the id he just minted, every citation of a new document
  would be rewritten at the apply, and a collision of names would show after both branches used the name. A
  repository that wants it sets `policy.draft = "all"`.
- **A fork kept as refs**, `refs/tessera/draft/<draft>/<registry>`, each a child chain of the shared head, so
  that every verb writes "a Ledger" unchanged. What it breaks:
  - a draft has two sources, the branch and the refs, which `git reset`, a rebase or a cherry-pick moves apart;
  - CI and every other clone must fetch the fork to judge the branch, so a contributor needs push rights on
    `refs/tessera/*` to draft, the case ADR-2.3 gives for committed drafts, and an abandoned draft's titles stay
    fetchable on the remote (ADR-2.4);
  - the fork goes stale, and its conflicts show only at the apply;
  - `check`'s verdict gains an input, the fork's heads, and the stamp with it;
  - a fork's counter cannot grant a final number in any case, so what a ref adds over lines is the endings,
    which lines state in full.
- **A contradicted line read as void once the Default branch holds it**, a notice in place of a finding. It
  hides the one state where the Default branch and the Ledger disagree, and in the model of section 3 it is what
  lets a retirement made at once turn the Default branch red.
- **A line with no generation**, an act stated by its words alone. A retirement and a restore of one name are
  then recorded in a loop (section 2.9).
- **A red button refused where every act is drafted.** Under `policy.draft = "all"` a diverged Ledger would have
  no command back.
- **`tessr draft drop`.** Deleting a branch, or a line, already drops a draft, and git restores the files.

## 6. Acceptance criteria

- AC-445 — tessr ledger restore returns a retired Entry to active, the same number on the same document, by a plan confirmed with its digest
- AC-446 — tessr ledger restore --name returns a retired or released name to its Entry, and its plan lists every span that cites again
- AC-447 — A restore is a recorded act a later reset reads, and it never binds a number or a name to another holder
- AC-448 — tessr ledger reset joins the histories of the Global registry by its names, and releases no Entry for stating no number
- AC-449 — A Ledger commit that does not parse is refused as no Ledger commit, never an internal error, and a reset takes it as a parent it reads no row from
- AC-draft-63bdd2-2 — A Ledger ref that holds another Registry's Ledger stops that Registry alone in a clone that never saw its Ledger, and its reset takes nothing of the other's
- AC-450 — A purged or cleared Ledger that a clone still holds is put back by a push a command names
- AC-451 — A High-water file that does not read is refused by name and rebuilt from the clone's view by one command
- AC-452 — Every situation of the user case of a mistake in the Ledger is printed by a command, and the command its answer names runs as printed
- AC-453 — An act that ends or rebinds what a citation means writes a line of the Moves file by default, read as made in every tree that holds it, and --now writes the Ledger at once
- AC-454 — tessr sync records the drafted acts of the Default branch once, in the order of their lines, and its plan ends with a digest that --digest applies or refuses
- AC-455 — policy.draft set to all, or the line drafting in a branch's Moves file, drafts every act: no number is spent, no name bound and no Ledger written until sync
- AC-456 — A drafted act the shared Ledger contradicts is a finding at its line in the drafter's tree
- AC-468 — The line drafting never lands: tessr draft stop ends a branch's mode, a tree that lands refuses the line, and the Default branch never drafts every act by it
- AC-469 — Nothing a drafting tree runs writes a Ledger or a ref of the remote: each command that would is refused E-DRAFT-SHARED, tessr sync prints the validation's plan, and tessr draft stop is the validation
- AC-476 — A Citation of a draft is judged as its final id's will be, and a validation grants nothing to a tree its own commit would be refused in
- AC-477 — A read of a draft's Address answers as it does for a final id, and never E-ENGINE-INTERNAL
- AC-478 — The line drafting is read from HEAD's tree too: a deletion that is not committed ends nothing, and the commit that deletes it passes only where no draft is left to grant
- AC-479 — policy.draft set to all makes every tree of the repository draft: what a drafting tree refuses is refused on every branch, tessr draft stop is the one writer, and only a landing turns it off
- AC-480 — tessr setup agents makes Claude Code load its block through an import, and every text an agent reads tells it to draft and never to validate
- AC-481 — No next: names the validation to an agent: a refusal of a tree that drafts names the same act drafted, or tells its reader to stop
- AC-482 — The validation's plan lists every drafted ending, its next: names the sync that follows the landing, tessr status says whether the tree drafts, and tessr draft start ends with its commit
- AC-483 — The User guide, the cases and the examples say that an agent handling Tessera should draft
