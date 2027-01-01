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
given to something else. This record states that rule once. The other records apply it.

## 2. Decision

### 2.1. The three rules

- **A. Nothing behind the Horizon is judged, and the Horizon only moves forward.**
- **B. A tree is judged by the configuration that it holds. An older line means what it meant when it was written.**
- **C. A number, a prefix, a name or a file name never passes to something else while it is in use.**

What cannot be told is asked, and nothing is guessed (RUL-26). The rules for each thing that Tessera gives follow:

| What | Is in use | Who applies it |
|---|---|---|
| a number | for ever, once its Ledger gave it | ADR-2, ADR-13 |
| a prefix | for ever, once a Ledger guards it | ADR-1.2, section 2.2 |
| a name | while its Entry has it | ADR-23 |
| a file name | for ever, once an Entry has had it | ADR-5.2 |
| a title, which is what a section is cited for | while a line that cites it stands | ADR-6.2 |

### 2.2. A new prefix is a second name

- **A prefix has one Ledger.** ADR-1.2 says which prefixes a Ledger guards, and which it owns. Another Registry that
  declares a guarded one is refused `E-CONVERGE-PREFIX`, at its `prefix` key, its `next:` `if it is that registry:
  declare it again in [registries.<key>]; if not: choose another prefix`. Nor does a prefix pass from one Registry with
  numbers to another in one change, recorded or not: the change that gives it back is committed first. A slip costs
  nothing only while its Registry has given no number.
- **The names of a Registry** in a tree are the prefix that the tree declares for it and those that its Ledger owns.
  Each reads the same Address: an Address holds the key of its Registry, never a prefix. `DEC-1` and `LAW-1` are one
  Entry, `DEC-1.2` and `LAW-1.2` one section, and neither is a finding. This holds wherever an id is read: a Citation, a
  heading, a file name, a row, an argument, a prompt.
- **Tessera writes the prefix that the Default branch's commit declares**, the last one that the tree is compared with
  (section 2.3), once the Ledger has recorded it. So no command writes on a branch a prefix that its author can still
  take back, or one that the branch does not have yet, which the merge would ask about.
- **An id keeps the prefix that its author wrote.** `tessr fix`, `fix renumber`, `sync`, `registry migrate` and
  `registry move` change its number or its section, never its prefix. `tessr fix prefix DEC=LAW` alone changes it, when a
  person asks: each `DEC-<n>` of the working tree becomes `LAW-<n>`, in the files and with the plan of `tessr fix`. Both
  are names of one Registry, and the Ledger has recorded `LAW`. It writes nothing while the configuration is refused,
  and leaves an id that is refused as another Registry's (section 2.3).
- **Asked once.** A prefix can take in words that stood before it, as `ISO-1` in an old note. `check` asks where the
  tree, or a commit compared (section 2.3), gives a Registry a prefix that names nobody in another commit compared, and
  where a line of that commit which still stands holds an id of it, unless the tree reads it as another Registry's. It
  gives one `E-CONVERGE-PREFIX` at `registries.<key>.prefix`, with their count and the first five places. Its `next:`
  is `if they are no ids of registry dec: choose another prefix, or write each as code; if they are: tessr fix prefix
  ISO=DEC`. That command is the one that runs while this is asked. Convergence never asks it: it reads no line.
  - **What a prefix names in a commit** is told by the Ledger, which records prefixes in their order. The names of a
    Registry there are the prefix that the commit declares, the one of the Default branch's commit that it comes from, and
    those recorded before that one. Where neither declares the Registry, all that were recorded are. So a prefix taken
    since is a word there, and one that the Registry left long ago is not.
- **A Registry declared for the first time** asks nothing here: an id that no Ledger gave is `E-CITE-UNKNOWN` at its line.

### 2.3. What a change is compared with

A tree is compared with the commit that its branch left, the merge base, and with each of its parents, never with the
Default branch as it stands now, but for one fact named below.

- **A branch answers for its own change.** A branch that left before the Default branch added a prefix or a Registry,
  or removed one, is judged by its own configuration, and none of it is refused. Where no commit compared declares a
  Registry that the Default branch declares now, its ids are words on the branch. Where the Default branch does not
  declare it either, it is one that left (section 2.4). The merge holds both sides, and asks what is to ask.
- **A prefix that goes, or changes hands.** A commit compared declares a prefix for a Registry, and the tree reads it
  as nobody's, or as another Registry's. An id of it still means the first Registry's Entry where that commit holds it
  in the same file, and, if no table of the tree declares the prefix, where no commit compared holds it. It is refused
  `E-CITE-STALE`, with its rewrite. So `LAW-1`, written in a change that is then taken back, is told to be `DEC-1`.
  Where the prefix is another Registry's now, the `next:` names both readings, and `tessr fix` writes neither. Where
  the first Registry left, the id is `E-CITE-UNKNOWN`, as below.
- **A prefix that two branches took.** At a merge, the Default branch's Registry keeps it, and the other one is refused
  until it takes another. Its ids are then told as above, and those that the Default branch alone wrote stand.
- **A line whose Address changed** is judged by what the old Address meant in its own commit (ADR-6.2), read as in that
  commit: its configuration, and each prefix that the Ledger has. A Registry that has left since still names its page there.

### 2.4. A Registry that leaves

- **It leaves as before** (RUL-103): each of its entries ended, its table is taken out. Its Ledger stays, and keeps its
  prefixes and its numbers. The Horizon does not move.
- **An id left behind is refused**, `E-CITE-UNKNOWN`: `PLN-2 is an id of registry plan, which this configuration no
  longer declares`, its `next:` `take it out, write it as code, or declare [registries.plan] again`. Outcomes by path
  hold as for any finding (ADR-7.2): history is never refused, and Debt never blocks.
- **A later Registry on its prefix takes its key**, with any title, folder and form of the same kind (ADR-1.2). It
  counts above every number given, and the old ids answer as retired, never as new documents.

### 2.5. The Horizon and a question not answered

Behind the Horizon no line says what it was written for: it means what its Address holds at the Horizon. So a move is
refused `E-CHECK-START` while a Citation of a section is refused at the commit named, one accepted as Debt or in the
ignore list included. Each is listed, its `next:` the repair of its own finding, landed first. An accepted Citation of an
Entry, or of an id that no Ledger gave, stops nothing: it means the same on both sides.

### 2.6. What it does not cover

- **A word on a late branch that no question meets.** The branch wrote `ISO-1` as a word. Meanwhile the Default branch
  declared a Registry `ISO` and gave it the number 1, or gave a Registry the prefix `ISO` and took it back. The merge
  reads the word as that Entry, and nothing is asked.
- **Two repositories that both used `ADR`**, merged as they are. Git shows no difference between their lines. One of
  them first takes another prefix, runs `tessr fix prefix` and renames its files to it. It is then merged, its folder
  declared under a key of its own, and its files adopted with the numbers that they state.
- **A line accepted before it lands.** A line that `check` refuses, accepted as Debt in the change that writes it, or at
  a merge whose two sides mean two sections by it, means from there on what its Address holds.
- **A prefix changed twice before any command recorded it.** The one between is recorded by nobody, and is free.
- The silences that ADR-6.2 states on two sections with one title.

## 3. Why

- **Why a second name, and no rewrite.** The former rule refused each old id with its rewrite. One `tessr fix` then
  changed the prefix and, with a page changed in the same run, hid which section the line was for. It also made a
  branch red for a prefix changed elsewhere. With two names, a change of prefix changes no line.
- **Why the key inside the Address.** Code that compares two addresses cannot then see a prefix, so no rule has to say
  that two spellings are one.
- **Why refuse an id left behind.** Read as text, it is green, leads nowhere, and comes back to life with the next
  Registry of that prefix. It is refused at the one moment when its author can still say what it was for.
- **Why not compare with the Default branch.** Its tip moves while a branch is written. A branch would turn red for what
  another author landed, and its author can repair nothing there.
- **Why ask once.** Two hundred lines that say `ISO-9001` are one question: is it a good prefix?
- **What breaks if this is wrong.** Too lax, an id leads to another document and every check passes. Too strict, a branch
  is stopped for a change that is not its own. `models/core-rules` looks for both, over the rules taken together.

## 4. Consequences

- A tree can hold `DEC-1` and `LAW-1` for one Entry for as long as its authors want. An answer names the Entry in the
  prefix that the configuration declares, so what Tessera prints has one form.
- A repository that withdrew a Registry and left its ids as text turns red once, with each id named. `citations.debt`
  takes the files that are not worth the edit.
- A prefix typed by mistake costs nothing while its Registry has given no number. After that it stays guarded, and where a
  number was held under it, it stays a name of its Registry: `tessr fix prefix` takes it out of the text. A Registry declared on the wrong folder is ended as any other, and its key
  is declared again on the right one.
- A prefix that passed to another Registry after its Ledger was deleted, by a build that could delete one, stays that
  other Registry's: its Ledger records it, and it counts above the floor left behind (ADR-13.2).

## 5. Alternatives rejected

- **A Registry leaves only behind the Horizon.** Three landings instead of one, for the same guarantee.
- **The Ledger says from which commit on a prefix counts.** It answers the late word of section 2.6, and adds a date to
  each prefix, a history read for each line and a rule for rewritten commits.
- **Each old word asked about at its line.** The same question two hundred times, and an author who answers unread.
- **A notice for an id left behind.** A notice blocks nothing, and the next Registry of that prefix takes the id.

## 6. Acceptance criteria

- AC-282 — A changed prefix is a second name of its Registry, and a Registry's key is permanent
- AC-draft-bcc7b7-2 — A changed prefix takes in no older word unasked
- AC-draft-bcc7b7-3 — An id of a Registry that left is refused, and a branch answers for its own change alone
- AC-draft-bcc7b7-5 — The Horizon does not move past a refused citation of a section
- AC-draft-bcc7b7-6 — What a prefix names is one function, held on every small input, and the core rules are one model, run
