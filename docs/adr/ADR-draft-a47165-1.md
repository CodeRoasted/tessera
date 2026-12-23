# ADR-draft-a47165-1 — A Registry may take its numbers from elsewhere: the first landing gives a number, and the Ledger records it

## 1. Context

- **Some projects do not choose their numbers.** A proposal takes the number of its pull request or its issue, a rule
  the next one of its category, a coin type the one its applicant asked for. The adoption trials of thirty public
  projects (December 2026) counted nine of them, and `tessr mint` gave a wrong number in all nine.
- **Their authors cannot push.** Most new documents come from forks. ADR-2 grants a number by a push to the Ledger,
  so each such pull request is refused until a maintainer runs `tessr adopt`. Of the 76 commits those trials saw
  refused, 36 only added a complete document at the right number.
- **This record is decided by nobody yet and nothing of it is built.** It is the contract of a design piece. Section 4
  names the two rulings it needs changed, and what stands without them.

## 2. Decision

### 2.1. The key

- **`registries.<key>.numbers_from`** is an optional string of 1 to 120 characters on one line, which says where the
  numbers come from: `numbers_from = "the pull request that adds the document"`. Its presence is the declaration, and
  its text is what Tessera prints where a person needs the number. Tessera never asks that place anything.
- **Beside it**, a directory Registry declares `candidates = "named"`, a File registry declares rows whose key is the
  id, and `counter_start` is left out, since nothing counts. Any other form is refused `E-CONFIG-SEMANTIC`.
- **`tessr setup declare <path> --prefix <PREFIX> --numbers-from "<text>"`** writes the key and what goes with it.
- **Without the key, nothing changes**: no question, no key, no output, no read.

### 2.2. Who holds a number

- **A number belongs to the first document that lands with it.** For a number `n` of such a Registry, its holder is,
  the first that applies:
  1. the Entry of the Ledger's row for `n`;
  2. in a directory Registry, the document of the oldest first-parent commit of the Default branch, from the Horizon
     on, whose tree holds exactly one candidate that states `n`, followed since by the moves git proves;
  3. in a File registry, the row of the Default branch's tip that states `n`;
  4. nobody: the number is free.
- **The holder keeps it when it is gone.** A document deleted after it landed is unbound, as any Entry is, whether or
  not the Ledger recorded it. Only `tessr retire` ends it, and nothing frees its number.
- **A verdict stays a function** of the Judged tree, the ledgers and the Default branch's commit, so the Coordinate
  stamp does not change. The history read is one path-limited `git log` of additions and deletions, kept in the
  Derived index under the commit it read. It starts at the Default branch's commit the last recording names, where
  that commit is still on the first-parent chain, else at the Horizon.

### 2.3. What `check` and the commit hook say of a candidate that states `n`

| The number | The verdict |
|---|---|
| held by this document | bound |
| free, and one candidate of the tree states it | passes in every tree; its citations in that tree resolve; `notice[given]` says that it holds the number once it lands |
| held by another document, in the tree or gone | `E-ENTRY-TAKEN` at the file, naming the holder and the commit where it landed |
| free, and two candidates state it | `E-ENTRY-TAKEN` at each |
| 0, as in `0000-my-feature.md` | in the working tree, and staged on a branch other than the Default branch: `notice[given]`, it waits for its number. Staged on the Default branch, and in every commit tree: `E-FORM-NAME`, whose `next:` is the rename to the number it was given |

- **A `next:` never gives a held number away.** Where the holder's file is gone and another file states its number,
  the `next:` asks which it is: `if it is <id>, renamed and edited: tessr relink <id> <path>; if it is another
  document, rename it to the number it was given: …`. Where the holder stands elsewhere in the tree, or was never in
  this branch's history, it names the rename alone. Where another Entry of the Registry lost its file in the same tree,
  the message names that Entry too.
- **A document that landed under a wrong number** is corrected in one pull request: it retires that Entry and renames
  the file to the right number, which must be free. The file is then the new number's document, not a moved Tombstone.
  The wrong number stays taken.

### 2.4. What the commands do

- **`tessr mint`** is refused `E-MINT-GIVEN` in every form, `--plan` and `--provisional` included, before any fetch. Its
  `next:` is the name to write the file under. A mint that names several registries grants none.
- **`tessr adopt`** writes nothing: the landing gives the number. It says so and exits 0 for a free number, and refuses
  a held one. `policy.adopt_on_commit` passes over the Registry. A branch that drafts needs no line for such a
  document, and its validation grants it nothing.
- **Every command that writes a Ledger first records the landings** it finds on the Default branch, as it records that
  branch's drafted acts (ADR-34.2.9); `tessr sync` does it alone. The row is an adoption's: the number, the path and the
  blob of the landing, the landing's day. The commit's `op` also names the Default branch's commit it read. The rows
  are a function of that commit, so two clones that race write the same ones. Nobody has to run it for the check to be
  right.
- **The CI Action stays read-only** (ADR-14): it reads the landings and writes none.
- **The block `tessr setup agents` writes** says of such a Registry that its documents are written by hand, under the
  number `numbers_from` names.

### 2.5. A Citation of a document that has not landed

- **It is refused `E-CITE-UNKNOWN`**, unless the tree that cites it holds it. The message says that no document here
  holds the number, and names no highest id, which means nothing here. Its `next:` gives both cases: its document has
  not landed, or the id is wrong.

## 3. Why

- **The place that issues the number is already unique, or a person is.** A second allocator beside it can only
  disagree. What Tessera adds is what that place does not do: it holds one document to one number, for good.
- **The Default branch is the one thing a merge must win.** git moves it by compare-and-swap, as it moves a Ledger, so
  of two landings one is first, for every reader. A contributor's pull request reaches it with no right of its own.
- **A landing is a fact of history, so nobody has to write it down for it to be true.** The recording is then a copy
  that outlives a rewrite of history, and its delay changes no verdict. RUL-209 reads an ending the same way.
- **No grant before the landing means no pending row**, and a pending row is what let the printed `relink` hand a
  number to a second document in the trials. A fork's Ledger likewise gives nothing that another repository reads.
- **A Citation of an open proposal is refused** because a number cited before its document exists means whichever
  document lands with it. An applicant or an editor can still give it to another one.
- **What breaks if this is wrong**: a number held by a landing nobody recorded is lost by a forced push of the Default
  branch, and the next document that states it takes it, with no finding.

## 4. Consequences

- **What is weaker than a mint, exactly.**
  - Two open pull requests may state one number, each green. The second is refused at its next check after the first
    lands. Merged without that check, it turns the Default branch red, and the id still names the first. A merge queue,
    or a rule that a branch be up to date, closes that window.
  - A forced push of the Default branch that drops a landing no Ledger recorded frees its number.
- **What is as weak as today.** Where a file's name is its number alone, or in a table, the path or the key is the whole
  identity: a document replaced in place by another is read as the same Entry. For two branches that add one path, git's
  own conflict is the guard.
- **A wrong number that lands is spent.** If the document it belonged to comes later, it needs another number.
- **RUL-3 and RUL-13 change** before section 2.2's second and third rules can stand: RUL-3 says every number is
  allocated by a push to a ref, and RUL-13 that a file with no id is refused at commit.
- **Without them, the rest stands**: the key, the refused mint, the file that waits for its number, the `next:` lines and
  the Citation's message. A free number is then `E-ENTRY-UNREGISTERED` until someone who may push runs `tessr adopt`,
  which adopts the number the name states, as built.
- **Not covered**: whether the number is truly that of the pull request; blocks of numbers by category; hexadecimal
  numbers; a Registry that both mints and takes given numbers.

## 5. Alternatives rejected

- **The Ledger first, by a maintainer's `tessr adopt` on each pull request.** The strongest promise with no new
  credential, and one act by a person with push rights for each document. It is what stands if the rulings do.
- **A robot that reserves the number when the pull request opens.** It sees two claims at the second opening. It needs a
  credential that writes, in a job started by strangers' pull requests, which ADR-14 rejects; it spends a row for each
  proposal that never lands; and anyone who opens a pull request takes a number.
- **`tessr mint --number <n>`.** It writes a file the author already has, in a form no such project uses, and still needs
  the push.
- **Minting and taking given numbers in one Registry.** A mint grants 4034 while pull request 4034 is open.
- **No Ledger for such a Registry.** Retirements and successors would have no record, and a rewrite of history would
  free every number.
- **Accepting any Citation of a number nobody holds here.** A mistyped id would pass, and later name a document its
  writer never saw.

## 6. Acceptance criteria

- AC-draft-a47165-2 — numbers_from declares that a Registry's numbers come from elsewhere, and the keys that contradict it are refused
- AC-draft-a47165-3 — A mint in a Registry whose numbers are given is refused in every form, and writes nothing
- AC-draft-a47165-4 — A document that states a free given number passes its pull request with no Tessera command run, and holds the number once it lands
- AC-draft-a47165-5 — Recording a landed number changes no verdict, and two clones record the same rows
- AC-draft-a47165-6 — Of two pull requests that state one given number, the first to land holds it, and the second is refused wherever it is judged next
- AC-draft-a47165-7 — A landed given number is never free again, its document deleted before any recording included, and a commit that lands it twice gives it to neither file
- AC-draft-a47165-8 — In a Registry whose numbers are given, no next: gives a held number to another document without asking which document it is
- AC-draft-a47165-9 — A document waiting for its number passes on a branch and is refused in a commit tree
- AC-draft-a47165-10 — A Citation of a given number that no document here holds is refused, and says that the document may not have landed
- AC-draft-a47165-11 — A row that states a given number is judged and held as a file is
- AC-draft-a47165-12 — A document that landed under a wrong given number is corrected in one pull request, and the wrong number stays taken
- AC-draft-a47165-13 — A fork gives no number of a Registry whose numbers are given
- AC-draft-a47165-14 — A repository that declares no numbers_from sees no change and pays nothing
