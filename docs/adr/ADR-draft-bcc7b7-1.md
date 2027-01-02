# ADR-draft-bcc7b7-1 — What Tessera gave keeps its meaning

## 1. Context

`DEC-1.2` in a plan is worth something while it leads to what its author read. Each of these changes moved it in
silence, and every check passed:

- a prefix was given to another Registry, and `MEMO-1` became a note;
- a Registry was withdrawn, and its ids became plain text;
- a prefix change and a section put above were fixed in one run, and the line kept the old number of the section;
- the Horizon moved past a Citation accepted as Debt, and its new title became what it means;
- a heading lost its label, and a new section of the same title took its citations.

Each had its own repair, and each repair its own corner case. They are one fault: something that Tessera had given was
given to something else, or changed. This record states that rule once. The other records apply it.

## 2. Decision

### 2.1. The three rules

- **A. Nothing behind the Horizon is judged, and the Horizon only moves forward.**
- **B. The files of a commit are judged by the configuration in that same commit, never by another branch's. A citation
  stands for what it named when it was written. If a later change makes it name something else, Tessera refuses it and
  asks.**
- **C. A number, a prefix, a name or a file name never passes to something else while it is in use.**

What cannot be told is asked, and nothing is guessed (RUL-26). The rules for each thing that Tessera gives follow:

| What | Is in use | Who applies it |
|---|---|---|
| a number | for ever, once its Ledger gave it | ADR-2, ADR-13 |
| a prefix | for ever, once its Registry gave a number | section 2.2 |
| what gives a row its key | for ever, once its Registry gave a number | section 2.2 |
| a name | while its Entry has it | ADR-23 |
| a file name | for ever, once an Entry has had it | ADR-5.2 |
| a title, which is what a section is cited for | while a line that cites it stands | ADR-6.2 |

### 2.2. A prefix and a Row form are fixed by the first number

- **Once a Registry has given a number, its prefix and its Row form never change. Before that, they are free.** The
  fixed prefix is the one that its Ledger records. A table that declares another is refused `E-CONVERGE-PREFIX` at its
  `prefix` key, the Global registry's too, by `check` and by convergence, its `next:` `write prefix = "DEC" under
  registries.dec`. That is the one finding: no id is judged while it stands.
- **For ids under another prefix**, the documents move to another Registry, by the steps of UG-16.4. They keep their
  numbers, and the author rewrites the citations.
- **A prefix has one Registry.** A Registry that has given no number is refused a prefix that another Ledger guards
  (ADR-1.2), its `next:` `if it is that registry: declare it again in [registries.<key>]; if not: choose another
  prefix`.
- **The Row form** is each key of `[registries.<key>.rows]` but `title_column`, which gives no row its key. Where a
  commit compared (section 2.3) holds a row that has a number, and declares another Row form, the tree is refused,
  `E-CONFIG-SEMANTIC` at `registries.<key>.rows`, its `next:` `put back the keys of [registries.<key>.rows]`. So a
  branch that left before a free change, and holds no such row, merges that change. For another key, the documents move
  to another Registry (UG-16.4). A change of storage kind is not one of Row form, and the rows of the Global registry
  are not concerned: there a name is its own key.
- **So an id has one spelling of its prefix.** No command rewrites a prefix, and no id is read under two.
- **A Registry declared for the first time** takes in no older word unseen: an id that no Ledger gave is
  `E-CITE-UNKNOWN` at its line.
- **A Ledger that records several prefixes** was written by a build that let a prefix change, or by a reset that joined
  two Ledgers. All of them are its Registry's: the table declares any one of them, and no other. So no rule asks which
  was the last, and a repository that was green needs nothing. Where that Ledger or the Moves file names an id or a
  place under one of them, it is read under the one declared. In the text, an id under another is left behind (section
  2.4).

### 2.3. What a change is compared with

A tree is compared with the commit that its branch left, the merge base, and with each of its parents, never with the
Default branch as it stands now, but for one fact named below. That holds for the configuration and for the meaning of
citations. Where documents stand, and their names, are still read on the Default branch (ADR-5.2).

- **A branch answers for its own change.** A branch that left before the Default branch added a Registry, or removed
  one, is judged by its own configuration, and none of it is refused. Where no commit compared declares a Registry that
  the Default branch declares now, its ids are words on the branch. Where the Default branch does not declare it either,
  it is one that left (section 2.4). The merge holds both sides, and judges them.
- **A fixed prefix is read in the Ledger**, so it binds a late branch too. A branch that declares an empty Registry
  under the prefix that it had before its first number is refused, and the `next:` gives the one line to write.
- **A line whose Address changed** is judged by what the old Address meant in its own commit (ADR-6.2), read by the
  configuration of that commit. A Registry that has left since still names its page there.

### 2.4. A Registry that leaves

- **It leaves as before** (RUL-103): each of its entries ended, its table is taken out. Its Ledger stays, and keeps its
  prefix and its numbers. The Horizon does not move.
- **An id left behind is refused**, `E-CITE-UNKNOWN`. An id is left behind where the tree declares its prefix for no
  Registry, and a commit compared declares it, or a Ledger that gave a number records it, unless the Default branch
  alone declares it now. Outcomes by path hold as for any finding (ADR-7.2): history is never refused, and Debt never
  blocks. It has one of two messages, by what the tree says of its Registry:

  | The tree | The message | Its `next:` |
  |---|---|---|
  | does not declare it | `PLN-2 is an id of registry plan, which this configuration no longer declares` | `take it out, write it as code, or declare [registries.plan] again` |
  | declares it under another prefix, an empty Registry's included | `RUN-9 is an id of registry run, whose prefix is GO` | `write GO-9, or write it as code` |
- **Where several Registries had the prefix**, the one named is the first by key among those whose Ledger gave a number,
  else among those that a commit compared declares.
- **Asked about by hand**, it has the same message. `tessr resolve` and `tessr brief` refuse it `E-RESOLVE-ADDRESS`,
  their `next:` `declare [registries.plan] again`, or the command with `GO-9` in place of `RUN-9`. The Prompt hint lists
  it `unresolved`, with that message (ADR-22.2).
- **A later Registry on its prefix takes its key**, with any title, folder and form of the same kind (ADR-1.2). It
  counts above every number given, and the old ids answer as retired, never as new documents.

### 2.5. The Horizon and a question not answered

Behind the Horizon no line says what it was written for: it means what its Address holds at the Horizon. So a move is
refused `E-CHECK-START` while a Citation of a section is refused at the commit named, one accepted as Debt or in the
ignore list included. Each is listed, its `next:` the repair of its own finding, landed first. An accepted Citation of
an Entry, or of an id that no Ledger gave, stops nothing: it means the same on both sides.

### 2.6. Two Registries never give numbers under one prefix

Decided on 2027-01-02, after a trial on GitHub the same day. Not built.

- **The push by which a Ledger that gave no number (ADR-1.2) gives one also moves `refs/tessera/prefix/<PREFIX>` to that
  commit**, only where the ref is still as the clone read it, absent included. The remote takes both or neither: the
  push is `--atomic`, as a reset's is (ADR-13.1). So of two such pushes under one prefix, the second is refused whole. A
  mint, an adoption, a publication and a reset do it alike. A step that writes several Ledgers and gives one its first
  number is pushed so as a whole, the one exception to ADR-2.2. In Local mode, one `git update-ref --stdin` transaction
  does it.
- **The ref is read by each fetch of the engine, and never told.** No command of a person names it. It says one thing:
  which commit gave the last first number under that prefix. Whether a prefix is guarded is still read in the Ledgers.
- **Two reads at different moments.** Where the ref names a commit that the Ledger of its `registry` file does not hold,
  as fetched, the command fetches again once. Where that still holds, the prefix is that other Registry's, and the push
  is not made: `E-CONVERGE-PREFIX`, its `next:` the one of a guarded prefix.
- **A push that lost by the ref is a race lost**: the command fetches and judges again, as for a Ledger that moved. It
  then finds the other Ledger, and refuses. No number was given, so none is released.
- **What landed is read in the refs, never in git's report.** For a push that it refuses, GitHub reports the Ledger as
  `[new reference]`, and that ref does not exist (ADR-13.3). The command reads both refs back:
  - the Ledger holds its commit, and the ref names it: the number is given;
  - neither landed, and the ref moved: a race lost, even where the Ledger stands where it was;
  - neither landed, and neither moved: the remote refused. Pushed once more (ADR-2.2), then told, `E-ALLOC-REMOTE`, with
    git's refusal of either ref;
  - one landed alone: `E-ALLOC-REMOTE`, as for a reset, and no id is told.
- **No other Ledger is judged again for the prefix after a push.** A prefix recorded with no number harms nobody, since
  an empty Ledger guards nothing.
- **A Ledger that already gave a number gets no ref.** Each later first number under that prefix comes after a fetch
  that shows that Ledger.
- **A reset** of a Ledger that gave a number leaves the ref. **A Scope** reads the Ledgers of another repository, and
  never this ref. **`tessr setup clear`** keeps it, as it keeps the Ledgers.
- **A remote that refuses the ref, or an atomic push**, refuses the whole push. No first number is given there, and its
  words are told, `E-ALLOC-REMOTE`. A Ledger that gave a number goes on.
- **A clone that never fetched the ref** reads the Ledgers, and its push is refused because the ref stands.
- **What it does not cover.** A clone of an earlier build moves no ref. A Ledger lost, then started again by the same
  Registry: nothing says what it had given (ADR-13).

`models/first-number` tries every order of these steps, for three clones that may be killed after any of them.

### 2.7. What it does not cover

- **A word on a late branch that became an id.** The branch wrote `ISO-1` as a word. Meanwhile the Default branch
  declared a Registry `ISO`, which gave the number 1. The merge reads the word as that Entry, and nothing is asked.
- **Two repositories that both used one prefix, merged as they are.** Git shows no difference between their lines. One
  of them first moves its documents to a Registry of another prefix (section 2.2).
- **A refused line accepted as Debt** in the change that writes it, or at a merge whose two sides mean two sections by
  it. It means from there on what its Address holds.
- **Two sections with one title**, as ADR-6.2 states.
- **A Row form changed by a commit that no check read**, with `--no-verify` and no CI. The Ledger does not say under
  which form it wrote a key, so the next commit is compared with the changed one, and two rows may have exchanged their
  ids.
- **A second Ledger under a prefix**, which a command of an earlier build, killed between its push and its release,
  left. It gives nothing and stops nothing while the Registry of that prefix is declared. Where that one is taken out,
  and the other declared under the prefix in its place, the second counts its own numbers, and gives some twice.
- **A line of bare ids reworded, or its list changed, after a `tessr fix`.** It reads as its author's new line.

## 3. Why

- **Why a prefix that never changes.** A changed prefix had two answers, and each needed rules of its own. With a
  rewrite of each old id, a late branch turned red, and a page changed in the same run hid which section a line was for.
  With two names for one Registry, old words became ids, and a prefix could be taken back or taken by two branches. None
  of these cases exists once the prefix is fixed.
- **Who pays.** The person who changes a prefix after a number was given. In the file names of 48 public
  repositories with numbered documents, over their whole history, no prefix had changed.
- **Why the Ledger, and not the commit compared.** One fact decides, the same on every branch, and no history is read.
- **Why any prefix that it records, and not the last.** The Ledger does not know the last: after `DEC`, `LAW` and `DEC`
  again, it records `DEC` and `LAW`. All of them are guarded, so going back to one gives no id another meaning. Each id
  under the other is refused, with the prefix to write.
- **Why a Row form that never changes.** Two rows whose two columns cross exchange their numbers, and every check
  passes: with words exchanged for ids, and with one column of words for another, where no history shows it. In 53
  public repositories no table of records had changed its column of ids.
- **Why a ref for the first number.** Two Ledgers are two refs, and no push of one sees the other. A second look after
  the push finds the race too late: a command killed before its release leaves two Ledgers under one prefix, and a third
  clone can be told a number of the one about to be released. One ref that both pushes move makes them meet.
- **What the trial showed.** In 60 rounds on GitHub, two first numbers at once under one prefix always left one Ledger,
  where the ref was new, where it moved to a commit that does not descend from the last, and with no order between the
  pushes. In the one round tried without `--atomic`, GitHub refused the whole push too. git's own server did not: it
  took the second Ledger. So the flag stays.
- **Why not the release alone, nor the other Ledger.** A lease on the other Ledger sees no Ledger that is new. Ledgers
  named by their prefix would do it with no ref more, and would move the numbers of every repository.
- **Why refuse an id left behind.** Read as text, it is green, leads nowhere, and comes back to life with the next
  Registry of that prefix. It is refused at the one moment when its author can still say what it was for.
- **Why not compare with the Default branch.** Its tip moves while a branch is written. A branch would turn red for what
  another author landed, and its author can repair nothing there.
- **What breaks if this is wrong.** Too lax, an id leads to another document and every check passes. Too strict, a
  branch is stopped for a change that is not its own. `models/core-rules` looks for both, over the rules taken together.

## 4. Consequences

- A prefix typed by mistake costs one line until its Registry has given a number. After that it stays, or its documents
  move to another Registry.
- A repository that withdrew a Registry and left its ids as text turns red once, with each id named. `citations.debt`
  takes the files that are not worth the edit.
- A prefix that an earlier build let change, that has landed, and that no command has recorded yet, is refused: the
  Ledger holds the one before. `tessr sync` by that earlier build, before the upgrade, records it.
- A File registry that gave a number keeps its heading level and separator, and the header of the column of its ids,
  even where no key would change.
- A Row form that an earlier build let change, landed and not yet recorded, leaves its rows unbound after the upgrade.
  `tessr sync` by that earlier build, before the upgrade, records it; after it, `tessr relink` binds each row.
- A prefix that passed to another Registry after its Ledger was deleted, by a build that could delete one, stays that
  other Registry's: its Ledger records it, and it counts above the floor left behind (ADR-13.2).

## 5. Alternatives rejected

- **A new prefix as a second name of its Registry.** It needs a question on older words, a command that rewrites ids,
  and a rule for each way in which two branches change one prefix.
- **A rewrite of each old id**, as builds before this record did. It is the third case of section 1.
- **A command that ends a whole Registry**, for the person who wants another prefix. Nobody has asked for it.
- **A Registry leaves only behind the Horizon.** Three landings instead of one, for the same guarantee.
- **A notice for an id left behind.** A notice blocks nothing, and the next Registry of that prefix takes the id.

## 6. Acceptance criteria

- AC-282 — Once a Registry has given a number its prefix and its Row form never change, and its key never does
- AC-draft-bcc7b7-3 — An id of a Registry that left is refused, and a branch answers for its own change alone
- AC-draft-bcc7b7-5 — The Horizon does not move past a refused citation of a section
- AC-draft-bcc7b7-6 — What a prefix names is one function, held on every small input, and the core rules are one model, run
