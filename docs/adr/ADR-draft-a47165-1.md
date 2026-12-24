# ADR-draft-a47165-1 — A Registry may take its numbers from elsewhere: a document states its number, and the Ledger grants it that number once it lands

## 1. Context

- **Some projects do not choose their numbers.** A proposal takes the number of its pull request or its issue, a rule
  the next one of its category. The adoption trials of thirty public projects (December 2026) counted nine of them,
  and `tessr mint` gave a wrong number in all nine.
- **Their authors cannot push.** Most new documents come from forks. ADR-2 grants a number by a push to the Ledger,
  so each such pull request is refused until a maintainer runs `tessr adopt`. Of the 76 commits those trials saw
  refused, 36 only added a complete document at the right number, 12 of them in the nine projects.
- **Nobody has decided this record, and nothing of it is built.** It is the contract of a design piece. Its first form
  let a landing hold a number with no Ledger. A review found more ways for such a number to reach two documents, so
  here the Ledger alone holds one.

## 2. Decision

### 2.1. The key

- **`registries.<key>.numbers_from`** is an optional string of 1 to 120 characters on one line, which says where the
  numbers come from: `numbers_from = "the pull request that adds the document"`. Its presence is the declaration, and
  its text is what Tessera prints where a person needs the number. Tessera never asks that place anything.
- **Beside it**, the Registry is a directory one, declares `candidates = "named"`, and leaves `counter_start` out, since
  nothing counts. Any other form is refused `E-CONFIG-SEMANTIC`. A File registry cannot declare it.
- **`tessr setup declare <path> --prefix <PREFIX> --numbers-from "<text>"`** writes the key and what goes with it.
- **Without the key, nothing changes**: no question, no key, no output, no read.

### 2.2. The Ledger alone holds a number

- **A number has a holder once a Ledger row grants it**, and the holder keeps it for good, as in any Registry (ADR-2).
- **A number that landed and has no row is unrecorded**, and so is its document. It has no holder yet, and it is not free.
- **The landings are read since the last recording**, not at the tip alone. Each recording, the Ledger's creation
  included, writes in its commit's `op` the Default branch's commit it read, R, and every later commit of that Ledger
  carries it. From R to the tip, on first parents, each commit is compared with its first parent, both read under that
  commit's own configuration. A number that a commit brings under a candidate name, where that configuration declares the
  key, is unrecorded from there, whatever later deletes the file, excludes it, or changes the folder, the template, the
  key or the Registry.
  - **The first R.** Where the key is newer than the Ledger, no R stands yet. The first `tessr sync` after the key landed writes
    one, even with nothing to grant. Until then the Default branch's own check is red, one `E-ENTRY-UNRECORDED` at the
    Registry's key, its `next:` `tessr sync`, and the read starts at the oldest commit that ever declared the key. After it,
    a recording with nothing to grant writes nothing.
  - **The commit that declares the key lands all that it brings**: each candidate of its tree that no row binds, renamed by
    that same commit or not. Two of them at one number are contested. The same holds each time the key is put back.
  - **While the key is dropped, nothing lands**: a document added then is adopted as in any Registry that counts, and no
    move makes it due.
  - **A configuration this build cannot read** is replaced by the nearest one before it that it can, else by the first one
    after it. A schema bump lands alone, so that one says what the unreadable one said.
  - **An R that the tip does not descend from is set aside**, in every clone, whether it holds that commit or not. The read
    is then the one of a Ledger with no R: longer, with the same answer, since a number with a row is never due.
  - **Its document is followed** by the moves git proves, under a name that states the same number. Moved unchanged to a
    name with another number, before any row, it takes that number, and the first is free again. A file that comes back,
    before the recording, at the path it left is the same document. Renamed and edited in one commit, it is another one, and
    its number is contested.
  - **A recorded document moved to a name with another number** stays its Entry's file, `E-ENTRY-NAME`, and nothing is due for
    the new number until that Entry is retired.
  - **Contested**: two documents state it, in one of those commits or one after the other. The recording grants it to
    neither, and R stays before the first of them, as before every landing that a recording leaves unsettled. It is settled when all but one have moved to another number, or by
    `tessr adopt <path>`, a person's choice, of a document that the tip holds.
  - **A Registry that drops the key keeps what is due.** `tessr mint` there is refused `E-ENTRY-UNRECORDED` until each
    unrecorded number has its row.
  - **The history never chooses a holder.** It says that a number is due; the Ledger alone grants it.
- **What it costs.** One `git log --first-parent` of additions and deletions from R, limited to the storage path, for each
  stretch between two changes of the configuration, kept in the Derived index under the tip. With a recording
  now and then the stretch is a few commits. Only a Ledger whose commits name an R is read so: a Registry that never
  declared the key has none, and one that dropped it is read until what is due has its row. The verdict stays a function of the Judged tree, the ledgers and the Default branch's commit.
- **What it does not see**, all before the recording:
  - a landing that a forced push dropped;
  - a landing whose file was deleted, then hidden by a `git pull` and `git push` that made another line of commits the
    first-parent one;
  - a number that its document left by an unchanged move to another number;
  - before the first `tessr sync` after the key landed, a landing followed by a change that drops the key. With no R in the
    Ledger, nothing tells such a Registry from one that always counted, and a read of every configuration's history would
    fall on those who never use the key. Put back, the key shows the landing again.
- **A number is free** when no row grants it and it is not unrecorded.

### 2.3. What `check` and the commit hook say

| The candidate, or the number `n` | The verdict |
|---|---|
| its number is free, and no other candidate of the tree states it | passes in every tree, with `notice[given]`; its citations in that tree resolve |
| it is unrecorded | on the Default branch's own commit, `E-ENTRY-UNRECORDED`, its `next:` `tessr sync`; in any other tree, `notice[given]`, and its citations in that tree resolve |
| `n` is unrecorded and its document has left the Default branch, or is no candidate there any more | on the Default branch's own commit, `E-ENTRY-UNRECORDED` at its last path, naming the commit that brought it and the one that took it away; in another tree, nothing, unless it states `n` |
| `n` is unrecorded, this branch's history holds its document, and the tree has it no more at that path, or no more as a candidate | `E-ENTRY-UNRECORDED` in every tree: record it first |
| a row grants `n` to another document, or another document is unrecorded with it, gone or not | `E-ENTRY-TAKEN` at the file, naming that document |
| `n` is free or contested, and two candidates of the tree state it | `E-ENTRY-TAKEN` at each |
| `n` landed after this branch was made, and the tree has no candidate for it | nothing; a Citation of it is refused `E-CITE-PENDING`, as for a row that has not reached the branch |
| it stands at the recorded path of a retired Entry, brought there by a commit later than the recording of its row | on the Default branch's own commit, `E-ENTRY-TAKEN`, until the Entry is restored or the file renamed; in a tree that brings it, `notice[given]` |
| it states 0, as `0000-my-feature.md` | in the working tree, and staged on a branch other than the Default branch: `notice[given]`, it waits for its number. Staged on the Default branch, and in every commit tree: `E-FORM-NAME`, its `next:` the rename to the number it was given |

- **"The Default branch's own commit" is a commit tree**, `--tree default` or a commit that is that branch's tip. The working
  tree and the staged tree get the notice, on whatever branch they stand.
- **The branch's own configuration is read beside the Default branch's**, for these rows alone and only where one of the two
  declares the key. A file is a candidate for a finding of this table when either makes it one, and an unrecorded document
  is kept only while the branch's own does. So a branch that adds an `exclude` over such a document is refused, and one
  that lifts an `exclude` has its files judged. Everything else still takes effect once it lands, as today.
- **The fourth row keeps a number from getting lost before its row.** A pull request that deletes, renames or
  replaces an unrecorded document is refused, and so is one that changes the path, the template, the exclusions or the
  key of its Registry so that it is no candidate. "This branch's history" is read as it is to tell a pending Entry from
  an unbound one. A branch made before the landing is green, and so is a push that skips the check: the third row sees
  them once they are on the Default branch.
- **On a branch, the `next:` of `E-ENTRY-UNRECORDED` begins with what its author can do**: `wait until <the Default branch>
  records it, then merge that branch and run this check again; whoever may push there records it now: tessr sync`.
- **Where the tip binds a recorded Entry comes first.** For such a Registry, a tree that holds the document at the path
  where the Default branch's tip binds it, a move followed, binds it there, and never reads a new file at the old path as
  that Entry.
- **`notice[given]` names the commit of the Default branch it read.** A number above the Ledger's highest is no reason
  to fetch in such a Registry, so no fetch runs for it.
- **`E-ENTRY-TAKEN` shows what must not be left behind.** Its message lists each Citation of the id that the tree adds to
  what the Default branch holds, with its line. Its `next:` renames the file to the number it was given and corrects
  those lines where they mean this document; or, if that is the number it was given, says that it is spent and that
  another must be asked for.
- **A `next:` never gives a held number away.** Where the holder's file is gone from a tree whose history had it, and
  another file states the number, the `next:` asks which it is: `if it is <id>, renamed and edited: tessr relink …`, or
  the rename. It names any other Entry of the Registry that lost its file in the same tree. Everywhere else it names the
  rename alone, and `tessr relink` to a document of another history is refused.
- **A document that landed under a wrong number** is corrected in one pull request once it is recorded: `tessr retire
  <id> --force --reason "<text>"`, and the rename to a free number. The file is then the new number's document, not a
  moved Tombstone. The wrong number stays taken.
- **A recorded document that is reverted, then lands again.** The revert retires it (`tessr retire <id> --force`). **The
  recorded path decides**: a tree that brings a file back there gets `notice[given]`: `<id> is retired; if this is its
  document, once it has landed: tessr ledger restore <id>; if it is another, rename it to the number it was given`. The
  restore is refused before that landing (ADR-34.2.3). Landed, the Default branch's own check says the same as a finding,
  since a notice on a pull request is gone once it merges. R stays before that landing. A retired Entry whose file was never
  taken away is no finding, as today. A file that states a retired number at any other path is
  `E-ENTRY-TAKEN`, as for any held number: passed with a notice, another document would land with it. Its `next:` adds, `if it
  is <id>, put it back at <its recorded path>`.

### 2.4. Who records, and when

- **A maintainer runs `tessr sync` after the merge.** That is the one way a landed number gets its row. Whoever may push to the
  repository may run it, from any clone and any branch that does not draft. It fetches, then does what it does today, and
  grants each unrecorded document its number: one run takes every landing since the last recording, each read under its
  commit's own configuration.
- **The row is an adoption's**, with the path and the blob of the last commit that held the document. One that is gone gets
  its row too, and is then unbound, for a person to put back or retire.
- **What a finding sends to `tessr sync`, that command settles or names.** It never answers `nothing to sync` while the Default
  branch's check is red for a landing.
- **A person's choice is one choice.** `tessr adopt <path>` of a contested number that loses the race for the Ledger reads the
  row that won: granted to another document, it is refused `E-ENTRY-TAKEN`, exit 1, and says so.
- **A remote that refuses the push** gives `E-ALLOC-REMOTE`, exit 2, as today. In such a Registry its `next:` never names a mint,
  which is refused there: `run tessr sync again once <remote> accepts the push; the landed documents keep waiting, and no
  number is lost`.
- **A contested number is granted to neither.** The command does all the rest, names the documents and exits 1. With
  `--plan` it names them, writes nothing and exits 0.
- **Until then the Default branch's own check is red**, and it names each unrecorded document. Pull requests are not red for
  it. The recording is no commit, so it starts no check on the host: the maintainer starts the failed one again, or the
  next landing's check is green.
- **Nothing on the host writes a Ledger.** The check stays read-only and runs unchanged from a fork (ADR-14). No other
  command records a landing: a mint in another Registry reads and writes what it did.
- **In a tree that drafts, `tessr sync` prints the validation and records nothing.** Where every branch drafts
  (`policy.draft = "all"`), the validations record (RUL-186).
- **In Local mode**, `tessr sync` records from the clone's own Default branch.

### 2.5. The other commands

- **`tessr mint`** is refused `E-MINT-GIVEN` in every form, `--plan` and `--provisional` included, before any fetch. Its
  `next:` is the name to write the file under. A document still under a
  Provisional id when the key lands is refused with that code by the validation, its `next:` the same rename.
- **`tessr adopt <path>`** of a document that has not landed writes nothing and exits 0: its number is granted once it
  lands. `policy.adopt_on_commit` passes over the Registry. A branch that drafts needs no line for such a document.
- **A Citation of a number that nothing here holds** is `E-CITE-UNKNOWN`. The message names no highest id, which means
  nothing here, and the `next:` gives both cases: its document has not landed, or the id is wrong.
- **Another repository that cites through a Scope** reads the Ledger, as today: an unrecorded document is no Entry to it.
- **A Registry with the key is no evidence of a lost Ledger** (ADR-2.2), since documents land there before any row. With
  no Ledger on the remote, the check judges by the Ledger its creation would write, and on the Default branch's own commit
  adds one `E-ENTRY-UNRECORDED`, its location the Registry's key, as `E-MINT-GIVEN`'s is. The first convergence, `tessr sync`'s included, creates
  the Ledger from the Default branch. A fork's own check answers the same.
- **A Reset floor wins**: a number at or below it is refused, as for any adoption.
- **The block `tessr setup agents` writes** says that such documents are written by hand, under the number `numbers_from`
  names.

## 3. Why

- **The place that issues the number is already unique, or a person is.** A second allocator beside it can only
  disagree. What Tessera adds is what that place does not do: it holds one document to one number, for good.
- **One authority.** RUL-3 has a number allocated by a push to a ref outside every branch, and that stays true. When a
  landing itself held the number, a change of merge order, of folder or of template could change the holder.
- **The grant waits for the landing** because the author cannot make it and the reviewer has not decided. A row for each
  open pull request would let anyone who opens one spend a number.
- **Red on the Default branch, a notice elsewhere.** Silent, a landing would stay unrecorded for months. Red
  everywhere, one landing would stop every other author, for something none of them can repair.
- **A person records, not a job** (the owner, 2026-12-23: not now). What a job would save is a delay. What it costs is a
  standing right to write on the host (section 5). The check is red until the recording, so the delay is seen by whoever can
  end it, and by nobody else.
- **What breaks if this is wrong**: a landing that none of the commits since the last recording shows leaves its number
  free, and the next document takes it, with no finding.

## 4. Consequences

- **Every way a number can still name two documents:**
  1. **Before the recording only**, one of the four cases section 2.2 does not see, and another document lands with the
     number. The first three need a push that the check did not judge, or, for the unchanged move, a stacked pull request
     merged on an old green. The fourth can happen by green pull requests alone, and ends with the first `tessr sync`.
  2. **Before the recording only.** Two documents land with one number, and a person gives it to the second. What cited
     the first in the meantime now cites the second.
  3. A document is replaced in place, under the same path. It is read as the same Entry, as in any Registry. Where a name
     is the number alone, git's own conflict is the guard between two branches.
  4. A person answers `tessr relink` for another document. The line is in the diff.
  5. The author of a refused document renames it and leaves a Citation of the old number that meant his own.
  6. The Horizon moves past a deleted document's history, which frees numbers by design (RUL-159).
- **A `tessr adopt` before the merge has neither of the first two**, and costs a red pull request and one act by a
  maintainer for each document.
- **A wrong number that is recorded is spent**: the document it belonged to needs another.
- **The window is as long as a maintainer's forgetting.** After a day with no recording, every landing of that day is still
  known, and one `tessr sync` records them all. Meanwhile:
  - the maintainer sees the Default branch red, one finding for each document;
  - a contributor's pull request is judged as on any day: green at a free number, refused at one that landed that day, and
    refused if it deletes, renames or replaces one of that day's documents, until the recording;
  - a repository that cites one of them through a Scope is refused until the recording;
  - a fork that took that Default branch has the red check there too, if it runs one. `tessr sync` on the fork writes the
    fork's own Ledger, and changes nothing upstream;
  - what is not seen is what section 2.2 lists, and it lasts that day.
- **RUL-13 changes**, since it has a file with no id refused at commit, and RUL-199 gains a sentence on the file that
  states 0. RUL-3 stands. **If RUL-13 stays as it is**, a free number is `E-ENTRY-UNREGISTERED` until a maintainer adopts
  the document before the merge, and the key, the refused mint and the `next:` lines are still worth building.
- **Not covered**: whether the number is truly that of the pull request; blocks of numbers by category; table rows;
  hexadecimal numbers; a Registry that both mints and takes given numbers.

## 5. Alternatives rejected

- **The landing holds the number, read from the Default branch's history.** An ordinary pull and push reverses the order
  of two landings, and would change the holder; another repository, which holds the tip alone, cannot read it.
- **An unrecorded number read at the tip alone.** A push that deletes the document, or a change of configuration merged on
  an old green, leaves a green tip and a free number.
- **The Ledger first, by a maintainer's `tessr adopt` on each pull request.** The strongest promise. It asks for one act for each
  document, in a clone that holds the contributor's branch, and holds his pull request red until then.
- **A job that records at each push to the Default branch.** The owner set it aside for now. It would close the window in a
  minute, and grant a number to the first of two quick landings with nobody to ask. **Its risk:**
  - RUL-209.5 already rejects a workflow on that push as "a new privileged path that writes the Ledger with no review at
    that moment", and it is one;
  - its token may write the repository's contents, and is no narrower: it could push to a branch that no rule protects;
  - nobody has shown that a host lets a run's own token push under `refs/tessera/`. If not, it needs a secret;
  - a push made with such a token starts no job, and a run can fail, so a person still has to look;
  - it needs a command of its own, since `tessr sync` also records the endings that the Default branch drafts.
- **A robot that reserves the number when the pull request opens.** It needs a credential that writes, in a job started by
  strangers' pull requests; it spends a row for each proposal that never lands.
- **Recording by every command that writes a Ledger.** A mint does not fetch the Default branch, so it would record from
  an old copy, or lose its fast push.
- **`tessr mint --number <n>`.** It writes a file the author already has, and still needs the push.
- **Minting and taking given numbers in one Registry.** A mint grants 4034 while pull request 4034 is open.
- **Accepting any Citation of a number nobody holds here.** A mistyped id would pass, and later name a document its
  writer never saw.

## 6. Acceptance criteria

- AC-draft-a47165-2 — numbers_from declares that a Registry's numbers come from elsewhere, and the keys that contradict it are refused
- AC-draft-a47165-3 — A mint in a Registry whose numbers are given is refused in every form, and writes nothing
- AC-draft-a47165-4 — A document that states a free given number passes its pull request with no Tessera command run, and is unrecorded once it lands, not held
- AC-draft-a47165-5 — The recording of a landed number grants it for good, and is the same whichever clone makes it
- AC-draft-a47165-6 — Of two pull requests that state one given number, the second is refused once the first is recorded, whatever the order the history shows
- AC-draft-a47165-7 — An unrecorded number cannot leave its document through a change that is checked, and a number landed twice is granted to neither
- AC-draft-a47165-8 — In a Registry whose numbers are given, no next: gives a held number to another document without asking which document it is
- AC-draft-a47165-9 — A document waiting for its number passes on a branch and is refused in a commit tree
- AC-draft-a47165-10 — A Citation of a given number that no document here holds is refused, and says that the document may not have landed
- AC-draft-a47165-11 — A repository that cites a given number through a Scope reads the Ledger alone
- AC-draft-a47165-12 — A document that landed under a wrong given number is corrected in one pull request, and the wrong number stays taken
- AC-draft-a47165-13 — A Registry whose numbers are given needs no Ledger to be judged, and a fork grants nothing its upstream reads
- AC-draft-a47165-14 — A repository that declares no numbers_from sees no change and pays nothing
- AC-draft-a47165-15 — tessr sync records every landing since the last recording, however many days it waited, and pushes the Ledger alone
- AC-draft-a47165-16 — A branch older than a landing is not refused for it, and a number that a rebase merge shows only between its commits is not taken
- AC-draft-a47165-17 — A given number that landed and left the Default branch before its recording is seen from the commits since the last one, each under its own configuration
- AC-draft-a47165-18 — A recorded document reverted, then landed again, is led back to its own number
- AC-draft-a47165-19 — The commit that declares the key lands every document it brings, and the first tessr sync writes the recording point
- AC-draft-a47165-20 — What landed is read the same in every clone, after a forced push and after a change of schema
- AC-draft-a47165-21 — A recording leaves unsettled what it did not grant, and never grants a second number to a recorded document
