# KBG-1 — Export a view

A Knowledge base file is one view of your repository's numbered documents, written at one commit into one file that
anyone can read without git, without Tessera's engine and without access to the repository. You decide what the view
shows in a view policy file; `tessr kb export` writes the file, or with `--plan` shows what it would write.

## 1. What the file holds

The file is a zip of five members, in this order:

- `manifest.json`: the stamp (the commit, its date, the configuration commit, a Digest of the Ledger heads, the
  repository's fingerprint, the view's name and policy), the registries the view shows, and each member's size and
  Digest;
- `README.md`: how to read the file, written for an agent that has never heard of Tessera, then an index of every
  node the view shows;
- `nodes.jsonl`: one line per Entry and section shown, with its Address, title, state and where its text stands;
- `citations.jsonl`: one line per Citation kept, with where it stands and what it names;
- `text.md`: the served text of every shown Entry, one after the other.

Beside the file, the export writes its `manifest.json` again, as `<name>.manifest.json`, for you to sign or publish
apart.

Two exports of the same commit with the same policy file give the same members, byte for byte, so the same content
identity on every machine. The zip's own bytes, and so the file's SHA-256, are the same where the deflate library is
the same: a Python built on zlib-ng may compress them differently. To check a file built elsewhere, compare its
content identity, which `tessr kb verify` prints. No member holds the time of the export.
While the view withholds nothing, each shown Entry also lists its citers outside every Entry's document, by path and
line; while it withholds anything, it lists none.

`tessr kb text <file>` prints the file as one Markdown text, its README and index first, for an agent that only takes
pasted text. It reads the file alone. Past 400 000 bytes it says so on standard error: read the members by the
README's index instead.

## 2. The view policy file

The policy file is TOML, `views.toml` at the repository's root unless `--policy` names another. It declares one table
per view:

```toml
schema = 1

[views.public]
include = ["adr", "lexicon"]
exclude = ["ADR-2", "Vault"]
dangling = "remove"
```

A view shows nothing it does not name. A Registry declared after the policy was written stays out of a view until a
line names it, so a new private Registry is never published by accident, unless the view includes `"*"`, which takes
in every Registry, a later one included.

- `include`: what the view shows. A Registry key shows every Entry of that Registry; `"*"` shows every Registry; an
  Address (`ADR-7`) shows that Entry; a declared name shows its Global entry. A section is never included alone:
  include its Entry and exclude what it withholds.
- `exclude`: what the view withholds among what `include` shows: a Registry key, an Address, an Address with a
  section (`ADR-7.2`), or a declared name. A Global entry is named by its name, never by its number.
- `dangling`: what happens to a Citation in shown text whose target the view withholds (section 4): `block`, the
  default, `remove`, `allow` or `redact`.
- `history`: `false`, the default, shows a retired or removed Entry as a card, with no text and no reason; `true`
  shows its text and its reason.
- `open`: the foreign scopes whose citations stay in the file as written (section 5). Each must be a Scope the
  configuration declares, and judges.
- `repository`: the `https://` URL the file names your repository by, with a host and a path. Without it, the file
  names it by its fingerprint alone, never by your clone's remote.
- `foreign_broken`: `block`, the default: a foreign Citation that `tessr check` refuses refuses the export
  (section 6.3); or `mark`: when `open` names its
  Scope, it stays as written, marked refused.

A key the exporter does not know, a value it does not take or of the wrong type, or a string that names nothing this
repository declares is refused `E-KB-POLICY` (section 6.1).

## 3. Plan first

```
tessr kb export public --plan
```

The plan lists, per Registry, the entries and sections the view shows, then every Citation that leaves the view,
grouped by the Registry or Scope of its target, each with the Entry, file and line that holds it, then the open
citations per Scope, and any residue (section 6.7). It reads any tree, the working tree and the staged one included,
and writes nothing. Run it before the first export of a view, and after you change its policy. `--json` prints the
same plan as one JSON object.

Before it writes the file of a view that withholds something, the export says what no policy hides (section 4.1). It
then names what it does not refuse and your text may still show, each with its count of lines: a withheld file whose
name a shown file's equals but for a `-` or a `_`, such as `audit_log.md` beside `audit-log.md`; and, under `redact`,
each withheld title, and each withheld Address that your text holds with a letter joined to it, such as `ADR-1a`. Where
it names one, at a terminal, it then asks `write the file? [y/N]`: on anything but `y` or `yes` it writes nothing and is
refused `E-KB-CONFIRM`. With no terminal it says the same on standard error and writes. With `--json` the record holds
it, in `notice` and `unrefused`, a list that is empty when nothing was seen, so a job can refuse by itself. Have a
person read once what a job that publishes prints and the file it writes.

The export itself reads a commit, `--tree default` unless you name another, under your clone's Ledgers as last
fetched, and writes `<view>.kb.zip` unless `--out` names another file. It prints what it wrote: the file and its
SHA-256, the commit, the view's policies and the counts of nodes, citations and bytes of text.

## 4. A Citation that leaves the view

A Citation leaves the view when its target is withheld: an Entry or section the view does not show, or a Global entry
it excludes. A shown Entry whose successor the view withholds has a Citation that leaves it too, and its successors
are listed up to the first withheld one. `dangling` decides what the file does with each:

- `block`: nothing is written. The export is refused `E-KB-DANGLING` and lists every such Citation.
- `remove`: an Address or a declared name stays as written, as plain words; a link keeps its text and loses its
  destination; a reference definition is cut with its line. No line of `citations.jsonl` names the target.
- `allow`: an Address or a declared name stays as written, and its target is shown as a card, with its title and state
  and no text. A link keeps its text and loses its destination, as under `remove`, and shows no card.
- `redact`: the Citation's bytes become `[withheld]`, a link's words included. A withheld Address, name or title that
  you also wrote elsewhere, in code or as plain words, refuses the export (section 6.7).

A withheld section is cut from its Entry's text, its heading included, and replaced by one `[withheld]` line, whatever
the policy.

### 4.1. Before you publish: what the file still tells

A published file cannot be called back, and no policy hides everything about what a view withholds. Whatever
`dangling` says, the file can still tell:

- **What you say in your own words.** The export never reads for meaning. If a shown Entry says "the company we are
  about to buy", those words are in the file.
- **What another team withholds.** The export knows what your view withholds, and nothing of theirs. If your text
  gives the path or the URL of a file in their repository, it stays as you wrote it, even when their own view withholds
  that file. When someone merges your file with theirs (KBG-2), the merged file holds what they refused to publish. Ask
  them before you publish such a link.
- **Whether a guess is right.** For each text you cite in a repository that `open` names, your file holds a Digest of
  the whole text, taken before that team's view cuts it. Someone who guesses the text, or a name the team replaced with
  `[withheld]`, can check the guess against the Digest. A short text is guessed in a few tries. Open a Scope only if
  that team accepts this.
- **That something is missing.** A gap between two numbers, each `[withheld]`, and a mark in the file that says that the
  view withholds something.
- **Which repository it comes from.** Its fingerprint and the commit are in every file, so two files of one repository
  can be matched.

What else the file tells depends on `dangling`:

- **Unless the policy is `redact`, a withheld title stays.** Wherever you wrote the title of a withheld Entry as words,
  it is in the file, and so are the words of a link to it.
- **Under `remove` and `allow`, an Address and a name you wrote stay too.** Under `allow`, each withheld Entry you cite
  by Address or by name also shows its title.
- **`redact` misses some words.** It finds a title only as you wrote it, or as a slug: not one of one word, with other
  capitals, with an ending, such as `Falcon Wings`, or with its accents dropped or its words joined, nor a part of one,
  such as `how we pay` of `Acquire Initech: how we pay`, nor a title the Entry had before. It does not find a number
  apart from its prefix, such as the 2 of `ADR-1 and 2` or of `ADR No. 2`, the prefix of a withheld Registry, or text
  inside an image or an encoded link. The plan names the titles it saw in one word or with other capitals, the part of a
  title before its first `:` when it holds two words or more, `Acquire Initech` here, and each Address it saw with a
  letter joined to it, such as `ADR-1a`, and on how many lines: read those lines yourself.
- **A path has forms that no policy finds**: one broken over two lines, and a last name that a shown file has too.
- **No policy stops someone who hides a word on purpose.** The export helps an author who forgot, and a look-alike
  letter is enough to pass it.

Read the whole file before you send it: unzip it and read its five members. `tessr kb text <file>` prints two of them,
the index and the text. Why an Entry was retired, the header of a row's table and what a declared name declares are in
`nodes.jsonl` alone, and what a Registry declares is in `manifest.json`.

The plan and the refusals name what the view withholds, so do not run an export in a job whose log is public.

## 5. Citations of other repositories

A Citation of another repository's Address (`lib::DEC-1`) has the verdict `tessr check` gives it: `verified`,
`unverified` when its Scope was never fetched, or `refused`.

When `open` names its Scope and its verdict is `verified` or `unverified`, it stays as written and keeps its line,
whatever `dangling` says; `README.md` lists it with its verdict and the commit of that repository it was judged at. A
Scope `open` names that the exported commit cites and that was never fetched is refused `E-KB-SCOPE`: run
`tessr system fetch`. Every other foreign Citation leaves the view and meets `dangling`: `open` is your consent that
the file name that repository.

A foreign Citation `tessr check` refuses makes the commit fail `check`, so the export is refused `E-KB-CHECK`, unless
the view sets `foreign_broken = "mark"`.

The file names the repository each such Citation was judged against by that repository's fingerprint, which `tessr
system fetch` reads from it. So, before you export, the cited repository must have its fingerprint (`tessr system
identity`, run once there) and this repository must have fetched it since. A file exported while the cited repository
had none names no fingerprint for its Scope: its citations of that Scope can never bind, and a merge beside that
repository's file is refused `E-KB-MERGE` (KBG-2.2). Create and fetch the fingerprint, then export again.

## 6. Refusals

Each refusal writes no file, exits 1, and ends with a `next:` line. They are tried in this order: the policy, then,
past `--plan`, the tree, `check`, the fingerprint, the open scopes, the citations leaving a `block` view, and the
residue.

### 6.1. `E-KB-POLICY`

The policy file cannot be read or is no TOML, the view named is not declared, or one of its keys is unknown, of the
wrong type or names nothing this repository declares. The message names the view and the key. Fix the line it names.
An Address is written unpadded, `ADR-3`, even where its entry's folder is named `ADR-003-…`: `ADR-003` is refused, its
`next:` naming `ADR-3`.

### 6.2. `E-KB-TREE`

An export without `--plan` of the working tree or the staged tree: a file names a commit. Commit first, or export
`--tree default`, `HEAD` or a commit.

### 6.3. `E-KB-CHECK`

`tessr check` refuses the commit exported, under the same Ledgers and fetched scopes. Run `tessr check --tree <commit>`
and fix what it lists.

### 6.4. `E-KB-IDENTITY`

The repository has no fingerprint, so its file could not name it. Run `tessr system identity` once, then export again.

### 6.5. `E-KB-SCOPE`

A Scope that `open` names and that the exported commit cites was never fetched, so its citations could never be
judged. Run `tessr system fetch`, or take the Scope out of `open`.

### 6.6. `E-KB-DANGLING`

Under `dangling = "block"`, citations leave the view. Each is listed, grouped as `--plan` groups them. Include their
targets, or choose `remove`.

### 6.7. `E-KB-RESIDUE`

Something the view withholds is still written where no Citation is cut. The export looks for words, wherever they stand:
in a sentence, a link, a URL, code, a comment, a table's header, a reason.

- **Under every policy, the path of a withheld file.** Its last name is enough, with its extension or without:
  `001-acquire-initech.md`, `001-acquire-initech`, `old-001-acquire-initech.md`. Of a file named `README.md` or
  `index.md`, it is the folder's name. A name that is one word, or a prefix and a number, counts only with a `/` beside
  it, or with its extension: `docs/rulings`, `rulings.md`, and not `old-rulings.md`.
- **Under `redact`, a withheld Address, name or title too**: an Address also as `adr 2`, `ADR #2`, `ADR2` or
  `feature-ADR-2`, a title when it holds two words or more, and the title, the key and the folder of a Registry you
  withhold whole. Under `block`, the same in a table's header, a reason or the text of a deleted document, where no
  Citation is listed.

Each place is listed with its Entry, its file and line or its field, and what was found, under what to do about it:

- a line of a file: rewrite it;
- the history, such as a retirement's reason: set `history = false`, or exclude the Entry;
- the name of a shown Entry or of its file: rename it, or exclude the Entry. With `011-ci.md` withheld and
  `011-ci-action.md` shown, the list says that `011-ci-action.md` holds `011-ci`, since the shown name tells the
  withheld one. Every such file is listed at once, so you can rename or exclude them all before you run it again;
- the configuration: rewrite the line and land it, or leave the Registry out of the view. A Registry's path is changed
  by `tessr registry move`, which moves its files too, and its key by no command. For the view's own name, `repository`
  or `open`, rewrite the view.

`next:` gives the first place's way out. Do it, run its command, and go on until the plan lists no place. The export
compares words and not their meaning, so it also refuses a line that only says where your rulings live: rewrite that
line too, or show the Registry. What it does not find is in section 4.1.

### 6.8. `E-KB-MEMBER` and `E-KB-FORMAT`

`tessr kb text` of a file that is not a Knowledge base file: unreadable, no zip, members out of order, or a format this
build does not read.
