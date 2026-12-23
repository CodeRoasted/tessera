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
  read from its first commit, and no configuration changes.
- **Both values of `candidates` keep their meaning.** Under `"named"` the other files below are not the Registry's.

### 2.2. A mint names its folder

`tessr mint <registry> "<title>" --in <folder>` writes the new Entry in that folder, under the name that the rest of
the template gives. The folder is the storage path or any folder below it, read from the current directory as every
path argument is. Every title that `--also` adds goes to the same folder.

- **Without `--in`, a mint into such a Registry is refused, `E-MINT-FOLDER`,** before any number is taken. The refusal
  names the five folders that hold the most entries, each with its count. Nothing is guessed from them.
- **A folder the tree does not hold yet is accepted and said**: `new folder: keps/sig-example`.
- **Refused before any number is taken**, `E-MINT-FOLDER` too: a folder outside the storage path; one whose new file
  `exclude` would leave out; one that differs from a folder of the tree by letter case alone.
- **On a Registry whose template does not open with `**/`**, `--in` stays `E-CLI-USAGE`: it has one folder.

### 2.3. A draft stays where it stands

A draft of such a Registry is `<folder>/<Provisional id>.md`, in the folder `--in` names. It is read as a draft in any
folder below the storage path, so a person may move it. The act that grants its number writes the Entry in the folder
the draft stands in then.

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
- An `include` path that another Registry's storage holds is refused by the same rule.

So `SA{n:04}.md` and `SX{n:04}.md` share a folder. Every configuration that the earlier rule accepted is accepted.

### 2.7. Widening a Registry

`tessr registry move <key> --path <parent> --template "**/…"` moves no file that the new storage already names with
its own number. It rewrites the declaration, and the landing rewrites the recorded locators.

## 3. Why

- **The depth is any depth, because a list of depths leaves files unread.** A file nobody reads is a number that a
  mint can grant again. With a mark that takes every folder, the one way to hide a number is to write an `exclude`.
- **The template holds it, not a key.** A template already says which files are numbered. Every record kept from a read
  is keyed by the template's text, so a change of folders is a change of template, with no second key to forget. A build
  that does not know `**/` refuses it by T5, and never reads it another way.
- **A mint asks, because the tree does not know.** The most used folder is the right one for a fifth of the documents
  of the largest project read. A file in the wrong group is a wrong answer that looks right.
- **Rule S3 as an exact question** keeps one file in one Registry by proof, before any tree is read.

## 4. Consequences

- A number is looked for in every folder the template reaches, so more collisions are refused. No Ledger changes.
- Two branches can write one number in two folders with no conflict in git. `tessr check` refuses the second file once
  both are merged. Its `next:` must name no `tessr relink` for a file that is another document: this record is built
  after that repair, or it gives the wrong advice more occasions.
- A storage path at the repository root is touched by every commit, so records kept by storage are renewed more often.
- The schema number stands: no build accepts `**/` today, and no key is added.
- The sentence of ADR-4.2 that states the limit, UGD-15.8's S3 and UGD-16.1's grammar change with the build. RUL-199
  is rewritten in place by its owner first.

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
