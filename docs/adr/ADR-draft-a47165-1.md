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
- **A document that landed and has no row is unrecorded.** The tip of the Default branch holds it as the one candidate
  that states its number, and it holds nothing yet. No rule reads the history: a verdict is a function of the Judged
  tree, the ledgers and the Default branch's commit, as before.
- **A number is free** when no row grants it and the tip holds no candidate that states it.

### 2.3. What `check` and the commit hook say

| The candidate, or the number `n` | The verdict |
|---|---|
| its number is free, and no other candidate of the tree states it | passes in every tree, with `notice[given]`; its citations in that tree resolve |
| it is unrecorded | on the Default branch's own commit, `E-ENTRY-UNRECORDED`, its `next:` `tessr sync`; in any other tree, `notice[given]` |
| `n` is unrecorded, this branch's history holds its document, and the tree has it no more at that path, or no more as a candidate | `E-ENTRY-UNRECORDED` in every tree: record it first |
| a row grants `n` to another document, or another document is unrecorded with it | `E-ENTRY-TAKEN` at the file, naming that document |
| `n` is free, or unrecorded twice at the tip, and two candidates of the tree state it | `E-ENTRY-TAKEN` at each |
| `n` landed after this branch was made, and the tree has no candidate for it | nothing; a Citation of it is refused `E-CITE-PENDING`, as for a row that has not reached the branch |
| it states 0, as `0000-my-feature.md` | in the working tree, and staged on a branch other than the Default branch: `notice[given]`, it waits for its number. Staged on the Default branch, and in every commit tree: `E-FORM-NAME`, its `next:` the rename to the number it was given |

- **The third row is what keeps a number from getting lost before its row.** A pull request that deletes, renames or
  replaces an unrecorded document is refused, and so is one that changes the path, the template, the exclusions or the
  key of its Registry so that it is no candidate. "This branch's history" is read as it is to tell a pending Entry from
  an unbound one.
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

### 2.4. Who records, and when

- **`tessr adopt --landed [--at <commit>] [--plan]`** fetches, then grants each unrecorded document of such registries its
  number, in one push. It reads the commit named, which the Default branch must contain, else that branch's tip. The row
  is an adoption's, with the path and the blob of the commit read. It also records the moves git proves there for those
  registries. It records no drafted act, no ending and nothing of another Registry (RUL-209), and writes no file. A number
  that two documents of that commit state is granted to neither, and the command exits 1.
- **`tessr sync` does the same at the tip**, beside what it does today. No other command records a landing: a mint in
  another Registry reads and writes what it did.
- **A job on each push to the Default branch** runs `tessr adopt --landed --at <the pushed commit>`, then the check. Its
  token may write the repository's contents. It runs no code of a pull request. Because each push records its own
  commit, the first of two quick landings gets the number, in whatever order the jobs run.
- **Without that job**, the Default branch's check is red after a landing until somebody who may push runs `tessr sync`.
  Pull requests are not red for it.
- **The check of a pull request stays read-only** and runs unchanged from a fork (ADR-14).
- **In Local mode**, `tessr sync` records from the clone's own Default branch.
- **A repository where every branch drafts** (`policy.draft = "all"`) records in its validations alone: `--landed` is
  refused `E-DRAFT-SHARED` there (RUL-186).

### 2.5. The other commands

- **`tessr mint`** is refused `E-MINT-GIVEN` in every form, `--plan` and `--provisional` included, before any fetch. Its
  `next:` is the name to write the file under. A mint that names several registries grants none. A document still under a
  Provisional id when the key lands is refused with that code by the validation, its `next:` the same rename.
- **`tessr adopt <path>`** of a document that has not landed writes nothing and exits 0: its number is granted once it
  lands. `policy.adopt_on_commit` passes over the Registry. A branch that drafts needs no line for such a document.
- **A Citation of a number that nothing here holds** is `E-CITE-UNKNOWN`. The message names no highest id, which means
  nothing here, and the `next:` gives both cases: its document has not landed, or the id is wrong.
- **Another repository that cites through a Scope** reads the Ledger, as today: an unrecorded document is no Entry to it.
- **A Registry with the key is no evidence of a lost Ledger** (ADR-2.2), since documents land there before any row. With
  no Ledger on the remote, the check judges by the Ledger its creation would write, and on the Default branch's own commit
  adds one `E-ENTRY-UNRECORDED` at the Registry. The first convergence, or the job, creates the Ledger from the Default
  branch. A fork's own check answers the same.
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
- **Red on the Default branch, a notice elsewhere.** Silent, a landing with no job would stay unrecorded for months. Red
  everywhere, one landing would stop every other author, for something none of them can repair.
- **A job of its own, beside the gate.** RUL-209 refused a writer that records endings at once, since their delay changes
  no verdict. Here the delay is the one time when a number is not protected.
- **What breaks if this is wrong**: a landed number that leaves the Default branch past the check before its row is
  written is free, and the next document takes it, with no finding.

## 4. Consequences

- **Every way a number can still name two documents:**
  1. **Before the recording only.** A landed document leaves the Default branch by a forced push, or by a change merged or
     pushed past its red check, and another document lands with its number. With the job, only a forced push that
     comes before the job, or a job that failed.
  2. **Before the recording only, and without the job.** Two documents land with one number, and the owner keeps the
     second. What cited the first in the meantime now cites the second.
  3. A document is replaced in place, under the same path. It is read as the same Entry, as in any Registry. Where a name
     is the number alone, git's own conflict is the guard between two branches.
  4. A person answers `tessr relink` for another document. The line is in the diff.
  5. The author of a refused document renames it and leaves a Citation of the old number that meant his own.
  6. The Horizon moves past a deleted document's history, which frees numbers by design (RUL-159).
- **A `tessr adopt` before the merge has neither of the first two**, and costs a red pull request and one act by a
  maintainer for each document.
- **A wrong number that is recorded is spent**: the document it belonged to needs another.
- **One job of the repository may write its contents.** The token is not narrower than that: it could push to a branch no
  rule protects.
- **RUL-13 changes**, since it has a file with no id refused at commit, and RUL-199 gains a sentence on the file that
  states 0. RUL-3 stands. **If RUL-13 stays as it is**, a free number is `E-ENTRY-UNREGISTERED` until a maintainer adopts
  the document before the merge, and the key, the refused mint and the `next:` lines are still worth building.
- **Not covered**: whether the number is truly that of the pull request; blocks of numbers by category; table rows;
  hexadecimal numbers; a Registry that both mints and takes given numbers.

## 5. Alternatives rejected

- **The landing holds the number, read from the Default branch's history.** An ordinary pull and push reverses the order
  of two landings; a changed folder or template hides one; another repository, which holds the tip alone, cannot read
  it.
- **The Ledger first, by a maintainer's `tessr adopt` on each pull request.** The strongest promise. It asks of a person,
  for each document, what a job does a minute later, and holds the contributor's pull request red until then.
- **A robot that reserves the number when the pull request opens.** It needs a credential that writes, in a job started by
  strangers' pull requests; it spends a row for each proposal that never lands.
- **Recording by every command that writes a Ledger.** A mint does not fetch the Default branch, so it would record from
  an old copy, or lose its fast push.
- **`tessr sync` in the job.** It also records the endings the Default branch drafts, which RUL-209 leaves to the next
  validation.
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
- AC-draft-a47165-15 — tessr adopt --landed records the given numbers of the commit it is told, and nothing else
- AC-draft-a47165-16 — A branch older than a landing is not refused for it, and a number that a rebase merge shows only between its commits is not taken
