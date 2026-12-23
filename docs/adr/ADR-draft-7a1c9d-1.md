# ADR-draft-7a1c9d-1 — One numbering over several folders: a template opens with any folders, and a mint names one

## 1. Context

A project may keep one numbering in many folders: `keps/<group>/<n>-<title>/README.md`, where the group is one folder
or two. A Registry holds one folder and one file-name template (RUL-199, ADR-4.2), so it adopts one of those folders. A
Citation of a number another folder holds is then refused, and a number that two folders state is seen by nobody. Over
thirty public projects read in December 2026, this limit alone keeps out 1,316 documents of five projects, and makes
843 false findings in one of them. In another, two pull requests merged on one day gave one number to two documents, in
two folders.

RUL-199 leaves two questions to a design: how deep the folders go, and where `tessr mint` writes.

A second limit lies beside it. Two registries whose storage paths are equal, or one inside the other, are refused by
rule S3, though each may hold only the files its template names.

## 2. Decision

### 2.1. The template opens with `**/`

A file-name template may open with `**/`. It stands for the storage path itself, or for any folder below it, at any
depth. What follows is a template as ADR-4.2 states it: `**/{n}-{title}/README.md`.

- **One reading.** What follows `**/` names a fixed number of path components. The last components of a Locator are
  matched against it, and everything before them is the folder. A Locator has one match or none.
- **The folder is no part of an id.** `KEP-2053` is the Entry whatever folder holds its file. The Ledger records the
  Locator, folder included, as it records any other.
- **`**/` stands once, at the start.** Anywhere else it is refused, and so is `*` in any other form (rule T5).
- **No folder is left out in silence.** Every file under the storage path whose name the template names is a candidate.
  `exclude` is the one way to leave one out, and it is written in the configuration. A folder that appears later is
  read from its first commit, and no configuration changes. One limit stays from a template without the mark: a
  `README.md` or another of ADR-5.2's four names is a candidate only when the template numbers it. So
  `0752-e/README.md`, padded where the template is not, is no candidate, and `check` says nothing of it.
- **Both values of `candidates` keep their meaning.** Under `"named"` the other files below are not the Registry's.
- **An Entry's own directory** is the folder part of what the template names after the mark: `8-b/` for
  `sig-a/8-b/README.md`, and none for `sig-a/7.md` under `**/{n}.md`. The files that go with an Entry are read by it.
- **A path rendered for a file that exists keeps its folder**, in every proposal and every `next:`. A file from outside
  the storage path has no folder there, so its `next:` asks for one in words.
- **Off the template**, a file whose name states the Registry's prefix is refused in every folder. The name notice of
  ADR-5.2, for a name that only starts with a number, is not given under the mark: it would meet any page of any folder.
- **A file that the marked template numbers is an Entry to adopt, not another numbering.** A first grant is still refused
  `E-MINT-NUMBERING` while such files are unregistered (ADR-2.2). Its `next:` adopts them, and moves neither a file nor
  the Registry.

### 2.2. A mint names its folder

`tessr mint <registry> "<title>" --in <folder>` writes the new Entry in that folder, under the name that the rest of
the template gives. The folder is the storage path or any folder below it, read from the current directory as every
path argument is. Every title that `--also` adds goes to the same folder.

- **Without `--in`, a mint into such a Registry is refused, `E-MINT-FOLDER`,** before any number is taken. The refusal
  names the five folders that hold the most entries, each with its count. Nothing is guessed from them.
- **A folder the tree does not hold yet is accepted and said**: `new folder: keps/sig-example`. So is a folder inside
  an Entry's own directory, where some projects keep a second document.
- **Refused before any number is taken**, `E-MINT-FOLDER` too: a folder outside the storage path; a path that is a file
  or passes through a symbolic link; a component that is not a portable name; a component, at any depth, that equals one
  of the tree under full case folding and NFC and is not written as it is; a folder whose new file `exclude` leaves out.
- **`exclude` is tested on the number that would be granted.** A write that loses a race tests its next number again,
  and refuses with nothing granted when that one is left out.
- **On a Registry whose template does not open with `**/`**, `--in` is refused as before: `E-CLI-USAGE` where a
  Global registry is declared, `E-MINT-REGISTRY` where none is.

### 2.3. A draft stays where it stands

A draft of such a Registry is `<folder>/<Provisional id>.md`, in the folder `--in` names. It is read as a draft in any
folder below the storage path, so a person may move it. The act that grants its number writes the Entry in the folder
the draft stands in then.

- A draft in a folder that `exclude` leaves out is refused by that act, before any number is granted.
- A draft of one Registry is never a candidate of another, whatever the other's template names.
- A draft moved out of the storage path is no draft of the Registry, as today.

### 2.4. A move between folders

An Entry's file that moves to another folder of its Registry keeps its number, by the rules a move has already: an
exact move is followed, and a move with an edit in one commit is bound by `tessr relink`. A move is never followed to a
path that is a candidate of another Registry.

### 2.5. A number that two folders state

It is one number and two files, whatever the folders. At adoption the drafts exclude both and ask which one is the
record (ADR-26.2.21). Afterwards, a second file is refused by `tessr check` until it states a number of its own.

### 2.6. Two registries in one place

Rule S3 becomes: **no path can be a candidate of two registries.** It is decided from the configuration alone.

- Under `candidates = "all"`, a storage holds every `.md` path below it. Under `"named"`, it holds the paths its
  template can name, `{title}` standing for any text without `/`, compared under full case folding and NFC.
- Two storages that share no such path are accepted, equal or nested. Two that share one are refused, and the refusal
  shows a path both would hold: `both would hold documentation/SA1.md`.
- `exclude` is not read by the rule, so an edit of one Registry's `exclude` never makes another's declaration invalid.
- An `include` path that another Registry's storage holds is refused by the same rule. It is the one configuration that
  the earlier rule accepted and this one refuses: `check` reports such a file for both registries. Its owner removes the
  `include` line, or moves the file.
- **S8 and S14 ask the same question.** The file of a File registry, and a Declaring file, are paths that no directory
  Registry's storage may hold.
- **A Former prefix is not seen.** The Ledger alone knows it. A literal template that spells another Registry's Former
  prefix passes the rule, and `check` reports the file for both.

So `SA{n:04}.md` and `SX{n:04}.md` share a folder.

**Which Registry a path belongs to.** Every command and every finding asks it one way:

- a file belongs to the Registry of which it is an Entry's file, a draft or a candidate; the rule above leaves one;
- a file that none holds is answered by the Registry with the deepest storage path that contains it, and at equal depth
  by the first in key order;
- a folder given to `tessr adopt` stands for the candidates in it of every Registry, each Entry printed with its own id;
- a `draft` line of the Moves file belongs to the Registry whose prefix its Provisional id holds;
- **a file that one Registry holds gets no finding, no notice and no proposal from another**: neither the name notice nor
  the refusal of a name that states the other's prefix.

### 2.7. Widening a Registry: the declaration

`tessr registry move <key> --path <parent> --template "**/…"` moves no file below the old path when the new storage names
every Entry's file there with its own number.

- `storage.exclude` and `storage.include` gain the old path's place below the new one: `9-old/**` becomes
  `sig-node/9-old/**`.
- The `citations` lists and `links.untracked` stay as written, since the files they match did not move.
- Each Entry stays bound at its file, through the Registry's earlier declaration, and `tessr sync` records its new
  Locator, as for any relocation.

### 2.8. Widening a Registry: the numbers of the new places

The Ledger records the reach it was last read under: the storage path, the template, `candidates`, `exclude` and
`include`. A Ledger created under a marked template records it at its creation.

**Before a grant, an act whose Desired state declares another reach than the recorded one reads the new places.** The
same is done where the template opens with the mark and the Ledger records no reach. The acts are those that grant or
synchronise: `tessr mint`, `tessr adopt`, the commit hook's adoption and `tessr sync`.

- **What is read**: what a Ledger's creation reads (ADR-5.2), the Default branch's tree and its first-parent history down
  to the Horizon, under the new reach.
- **What is written**, in the Ledger commit of the act, before its own grant: each number that the history stated and no
  file states now, as removed; the counter, raised to the highest number stated by a file or by the history; the reach.
- **Files that are present are not adopted by it.** They stay unregistered, `check` refuses them, and each is adopted at
  the number its name states. A mint cannot take that number, since the counter stands above it.
- **A number the Ledger already holds is left alone.** A number that the new places gave to two documents over time is
  refused `E-HISTORY-NUMBER`, as at a creation, and `reused` declares it.
- **It is said**: `read: keps now reaches keps/**: 3 removed numbers recorded, counter 4 to 6`. `--plan` prints it, and
  `registry move --plan` prints it for the declaration it proposes, while an `exclude` can still be added.
- **It is read once for each change**, for every clone, since the Ledger holds the record.
- **A stated limit.** A mint reads the Desired state its clone has fetched. A clone that has not fetched the widening
  grants by the earlier reach, until an act of another clone has recorded the new one. The `next:` of `registry move`
  therefore ends with `tessr sync`, run as soon as the change has landed. A Registry that is marked when its Ledger is
  created has no such moment.

## 3. Why

- **The depth is any depth, because a list of depths leaves files unread.** A file nobody reads is a number that a
  mint can grant again. With a mark that takes every folder, the one way to hide a number is to write an `exclude`.
- **The template holds it, not a key.** A template already says which files are numbered. Every record kept from a read
  is keyed by the template's text, so a change of folders is a change of template, with no second key to forget. A build
  that does not know `**/` refuses it by T5, and never reads it another way.
- **A mint asks, because the tree does not know.** The most used folder is the right one for a fifth of the documents
  of the largest project read. A file in the wrong group is a wrong answer that looks right.
- **Rule S3 as an exact question** keeps one file in one Registry by proof, before any tree is read, but for a Former
  prefix.
- **The reach is read by the act that grants, not by a command of its own.** A step that a person must remember is a step
  that a mint can precede. The read belongs to the one moment when a number can go wrong.
- **The Ledger holds the reach**, because the read must be done once for a team, and a clone's own record would be missing
  in every other clone.

## 4. Consequences

- A number is looked for in every folder the template reaches, so more collisions are refused. No Ledger changes.
- Two branches can write one number in two folders with no conflict in git. `tessr check` refuses the second file once
  both are merged. Its `next:` may name `tessr relink` today, which would give the number to the other document.
  AC-draft-7a1c9d-15 states the repair, and the mark is not released before it passes.
- A change of `exclude` alone costs one history read at the next grant.
- A Ledger commit holds one more file. A build that does not know it ignores it, and cannot read the marked template.
- A storage path at the repository root is touched by every commit, so records kept by storage are renewed more often.
- The schema number stands: no build accepts `**/` today, and no key is added.
- The sentence of ADR-4.2 that states the limit, UGD-15.8's S3 and UGD-16.1's grammar change with the build. RUL-199
  is rewritten in place by its owner first. ADR-5.2 changes at three places: the reading of S3 by a template's first
  component, "two storages at one path stay refused", and the depth at which a name off the template is read.

## 5. Alternatives rejected

- **A list of folders in the storage table.** A new folder is unread until a change of configuration lands, and its
  numbers with it.
- **Several registries that share one Ledger and one prefix.** One table and one key for each folder, and the same
  silence for a new folder. A key would no longer name a Ledger.
- **A field that matches one folder.** It leaves out the documents that lie two folders down.
- **A default folder in the configuration.** It is right for the project that has one main folder, and hides the
  question from the others.
- **A second template in one Registry.** One project of the thirty needs it, for eight documents. Rule S3 as stated
  here would decide it, if it is wanted later.
- **A mint refused until a command has read the new places.** The same read and the same stale clone, and one more
  command to know.
- **The read left to `check`.** It would find the number after it was given twice.
- **A number field written twice in one template.** `**/MASTG-DEMO-{n:04}.md` reads the file whatever its folder is
  named.

## 6. Acceptance criteria

- AC-draft-7a1c9d-2 — A file-name template that opens with `**/` numbers a file at any depth, and the mark stands nowhere else
- AC-draft-7a1c9d-3 — One Registry adopts a numbering spread over folders of several depths, and its next number is above every folder's
- AC-draft-7a1c9d-4 — A number two folders state is never two entries, at adoption, by hand, or after two branches merge
- AC-draft-7a1c9d-5 — tessr mint --in names the folder of the new Entry, and a mint without it is refused before any number is taken
- AC-draft-7a1c9d-6 — A draft keeps the folder it stands in, wherever below the storage a person moves it
- AC-draft-7a1c9d-7 — An Entry moved to another folder of its Registry keeps its number, and never becomes another Registry's file
- AC-draft-7a1c9d-8 — Two registries may share a folder when no path can belong to both, and the refusal shows such a path
- AC-draft-7a1c9d-9 — registry move to a template that opens with `**/` moves no file the new storage already names
- AC-draft-7a1c9d-10 — A folder that appears later needs no change of configuration
- AC-draft-7a1c9d-11 — More folders start no more git processes, and a configuration without the mark answers as before
- AC-draft-7a1c9d-12 — When a Registry's reach grows, the numbers its new places state or removed are recorded before the next grant
- AC-draft-7a1c9d-13 — Two registries in one folder, or one inside the other, each adopt, mint, draft and report their own files alone
- AC-draft-7a1c9d-14 — A path proposed for a file that exists keeps the folder it stands in
- AC-draft-7a1c9d-15 — After two branches write one number in two folders, no next line gives the number to the second document
