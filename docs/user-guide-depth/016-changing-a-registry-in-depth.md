# UGD-16 — Changing a Registry: file names, removal and migrations

In depth for UG-16, in two parts: file-name templates, slugs and portable names (section 1); and removing a
Registry, with the three migrations of `tessr registry migrate` (section 2).

## 1. File names: templates, slugs and portable names

This part holds the grammar of a file-name template and its rules T1 to T7, how a file's name is read back to a
number, the name `tessr mint` writes, how a title becomes a slug, and which names every operating system can create.

### 1.1. The grammar of a template, and its rules T1 to T7

<!-- replay: not run: the grammar of a template, which no command prints -->

```
template := part+
part     := literal | field
literal  := one or more characters other than "{" and "}"; "{{" is a literal "{", "}}" a literal "}"
field    := "{n}" | "{n:0" W "}" | "{title}" | "{PREFIX}"          W := one digit 1-9
```

So `{{x}}-{n}.md` names the file of number 1 `{x}-1.md`.

A template follows seven rules:

- T1. It has exactly one number field, `{n}` or `{n:0W}`.
- T2. It has at most one `{title}` and at most one `{PREFIX}`.
- T3. The number field and `{title}` are never side by side: a literal of at least one character stands between them.
  When `{title}` comes before the number, what stands between them is not ASCII digits alone. A `{PREFIX}` there
  counts as the prefix it stands for, which always begins with a letter. So `{n}-{title}.md` and `{title}-0{n}.md` are
  accepted, and `{n}{title}.md` and `{title}0{n}.md` are refused.
- T4. The literal right after the number field does not begin with a digit. So `{n}-v2-{title}.md` is accepted, and
  `{n}2-{title}.md` is refused.
- T5. It is a relative POSIX path, whatever the fields hold. It has no leading `/`, no `\`, and no empty, `.` or `..`
  component. Rendered for each number from 1 to 9 with the title `x`, it is a portable path (section 1.6). So `LPT{n}.md`
  and `{n}-{title}?.md` are refused.
- T6. It ends with `.md`: only markdown is read.
- T7. It holds no other brace: no unknown field such as `{date}`, no unbalanced `{`.

A template that breaks a rule is refused with `E-CONFIG-SCHEMA` at `registries.<key>.storage.file_name`. The message
names the rule:

<!-- replay
cat > land.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
cd "$1" && git init -q -b main
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
SCRIPT
mkdir -p acme/.tessera acme/docs/decisions
cd acme
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "dec-{n:03}-{title}.md"' 'candidates = "named"' > .tessera/registries.toml
printf '# DEC-1 — Use Postgres\n' > docs/decisions/dec-001-use-postgres.md
cd ..
sh -e land.sh acme
cd acme
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{n}{title}.md"' 'candidates = "named"' > .tessera/registries.toml
-->
<!-- replay: in acme -->

```
$ tessr setup validate --worktree  # exits 1
tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#registries.decisions.storage.file_name: not an acceptable file-name template (T3: the number field and {title} are adjacent, so nothing says where the digits end); expected a template with one number field ({n} or {n:0W}), at most one {title} and one {PREFIX}, a relative POSIX path ending in .md (rules T1-T7), found "{n}{title}.md".
  next: write the template like "{n:04}-{title}.md", or remove file_name for "{PREFIX}-{n}.md"
```

### 1.2. Which files a template numbers

Tessera reads a file's name in five steps. Whether a file is numbered depends only on its own Locator and the
declaration, never on which other files exist.

#### 1.2.1. Step 1: the prefix

`{PREFIX}` stands for the Registry's prefix, or one of its former prefixes (UG-16.4). After `decisions` switches from
`DEC` to `DR`, `DEC-7.md` states 7 as `DR-7.md` does.

#### 1.2.2. Step 2: the match

The Locator is matched whole against the template, case-sensitively. The number field matches one or more ASCII
digits. `{title}` matches one or more characters other than `/`, as many as it can. With T1 to T4, a Locator has one
match or none, so no file name is ambiguous.

#### 1.2.3. Step 3: no match

With no match, the template does not number the file.

Under `candidates = "all"` (UGD-15) the file is still a candidate of the Registry, and your working tree may hold it
while you draft. The commit hook and `tessr check --tree staged` refuse it with `E-ENTRY-UNREGISTERED` until you adopt
it under a new number (UG-2.1), or exclude it with `storage.exclude`.

A name may still hold a number: under `erc-{n}.md`, `eip-1.md` holds 1 and `RFC_7231-notes.md` holds 7231. Nothing says
whether it is the document's, so Tessera never takes it away in silence. Such a file is adopted only by its own path:

- `tessr adopt <folder>` and the commit hook's adoption leave it aside and write no row for it. One line names the
  first three such files of a folder: `withheld 2 files of ERCS whose names hold a number that erc-{n}.md does not read:
  ERCS/RFC_7231-notes.md holds 7231, ERCS/eip-1.md holds 1`. `--json` lists each under `withheld` as `{"registry",
  "path", "holds", "folder", "template", "next"}`.
- The `next:` under that line gives the three ways out: `to take each number from its name: candidates = "numbered" in
  [registries.ercs.storage]; if it is no record: add exclude = ["RFC_7231-notes.md"] under
  [registries.ercs.storage] in .tessera/registries.toml; if it is a record of another number: tessr adopt
  ERCS/RFC_7231-notes.md --plan`. It is about the first file alone.
- `tessr adopt ERCS/eip-1.md --plan` gives it the next number: `would adopt ERC-723<TAB>ERCS/eip-1.md<TAB>(not
  numbered: the name holds 1)`. It keeps that number when `candidates = "numbered"` is declared later, and the number in
  its name is then given to no document.
- The message of `E-ENTRY-UNREGISTERED` at the file ends `; its name holds 1`, with the same `next:`. `tessr init` names
  such files on one `not adopted:` line, and the coverage of `tessr setup detect` and `tessr setup declare` names three
  of them, as `ERCS/eip-1.md (holds 1)`, on its `not numbered` line.

The rule reads the name alone, so `part-2.md` and `utf-8.md` hold a number too, and a record named so is adopted by its
path, never by its folder's.

Under `candidates = "named"` the file is no candidate. Two kinds of name still get a message:

- A name that states the prefix with a number, such as `DEC-018-cache.md` or `dec_018.md` beside
  `dec-{n:03}-{title}.md`, is refused `E-FORM-NAME`. Its `next:` is the rename to the template's name for that number.
  The record is then never left out while the next mint gives its number away.
- A name that states no prefix and starts with a number, then a separator and a title, is no finding.
  `0019-use-redis.md` is such a name, the way adr-tools numbers a record. `tessr check`, the commit hook and
  `tessr status` print a notice,
  since such a file may be a page that only starts with a number:

  <!-- replay
  git checkout -q .tessera
  printf '# Use Redis\n' > docs/decisions/0019-use-redis.md
  git add docs
  -->

  ```
  $ tessr check
  ✓ 0 findings
  tessr: notice[name]: docs/decisions/0019-use-redis.md starts with a number but dec-{n:03}-{title}.md does not name it
    next: if it is a record of decisions: rename it to docs/decisions/dec-019-use-redis.md, then: tessr adopt docs/decisions/dec-019-use-redis.md --plan; if it is not: add exclude = ["0019-use-redis.md"] under [registries.decisions.storage] in .tessera/registries.toml
  stamp: worktree fb1fe9f74efe, 1 path differs (34a2db9b7edd) · default branch fb1fe9f74efe · ledgers a94386881e9d
  ```

The notice is printed in two cases: when that rename may take the number, as for the refusal above, and when the
number is held. A
held number's notice names its holder, `<id> is <path>`, or `<id> is <state>` when the tree holds no file for it. Its
`next:` renames the file to a path you choose:

<!-- replay
git rm -q -f docs/decisions/0019-use-redis.md
printf '# Intro\n' > docs/decisions/01-intro.md
git add docs
-->

```
$ tessr check
✓ 0 findings
tessr: notice[name]: docs/decisions/01-intro.md starts with a number but dec-{n:03}-{title}.md does not name it, and DEC-1 is docs/decisions/dec-001-use-postgres.md, so adopting it takes another number
  next: if it is a record of decisions: rename it to <new path>, as dec-{n:03}-{title}.md names a record, then: tessr adopt <new path> --plan; if it is not: add exclude = ["01-intro.md"] under [registries.decisions.storage] in .tessera/registries.toml
stamp: worktree fb1fe9f74efe, 1 path differs (6ba8fad06674) · default branch fb1fe9f74efe · ledgers a94386881e9d
```

A page that is no record, such as `01-intro.md` here, stops the notice once `storage.exclude` names it. A year,
`2024-notes.md`, gets none. `tessr adopt docs/decisions/0019-use-redis.md` is refused
`E-ADOPT-OUTSIDE` with the same rename.

#### 1.2.4. Step 4: a match

With a match whose digits are d, the file is numbered `int(d)`, provided that number is at least 1 and the template
renders it as d exactly. Otherwise the file is refused with `E-FORM-NAME`: its name states a number the template does
not write that way, such as `DEC-012.md` under `{PREFIX}-{n}.md`, `03-x.md` under `{n:04}-{title}.md`, and
`0000-x.md`.

A date lead is never a number. A date lead is four digits from 1900 to 2099 where the number field would read them,
then `-` and two digits from 01 to 12, optionally followed by `-` and two digits from 01 to 31, as in
`2026-08-18-v1.md` or `2026-01-standup.md` under `{n}-{title}.md`. Such a name states no number. The file is
unnumbered, as in step 3, and `tessr adopt` gives it the next number, printing `(not numbered: a date)` in its plan. A
bare year, as in `2024-roadmap.md`, is no date lead: it reads as 2024.

#### 1.2.5. Step 5: the title

The text that `{title}` matches is never compared with anything. Retitling an Entry never moves its file and never
makes `tessr check` fail.

#### 1.2.6. Before and after registration

A file's name proposes its number only until the file is registered. Until `tessr adopt` registers it, a numbered
file is refused with `E-ENTRY-UNREGISTERED`, as an unnumbered one is.

Once the file is registered, the Ledger binds the Entry to its file. A `git mv` to another name inside the storage
path is followed (UGD-9). A name that states another number is refused with `E-ENTRY-NAME`. Under `candidates =
"named"`, so is a name the template does not name, and its `next:` is the move back.

Under `policy.adopt_on_commit = true` (UGD-15), the commit hook adopts each staged Unregistered file: a numbered file
claims its number, and an unnumbered one takes the next.

### 1.3. The name `tessr mint` gives a new file

- `{n}` writes the number in decimal, with no leading zero.
- `{n:0W}` pads it with zeros to at least W digits. A wider number keeps every digit: `{n:04}` writes 12,345 as
  `12345`, which reads back as 12,345.
- `{title}` writes the slug of the title (section 1.4), once, at mint. A slug longer than 60 characters, counted in
  Unicode code points, is cut to its leading words that fit in 60, a word being what stands between two `-`; a first
  word longer than 60 is cut to its first 60, and a cut that leaves digits alone takes an `h` in front, within the 60.
  The heading keeps the whole title, and no Address changes.
- `{PREFIX}` writes the prefix.

`tessr mint` creates any missing directory inside the storage path.

Before any number is allocated, it refuses two things:

- with `E-MINT-TITLE`, a title that is not 1 to 200 characters on one line, with no whitespace at either end; one that
  would give a path component longer than 255 bytes; and one that would give a Locator that is not portable (section
  1.6). The title "Con" under `{n}/{title}.md` would give `1/con.md`;
- with `E-MINT-EXISTS`, a new Locator that equals a tracked path under full case folding and NFC, and a file, tracked
  or not, that already sits at the path of the number the mint expects.

Three refusals come after the number is allocated. The number then stays owned, and is never reused, unless the Horizon
moves past it (UG-17.2):

- the title passes for the Registry's first number, `counter_start`, but a longer number pushes a path component past
  255 bytes: `E-MINT-TITLE`. No file holds the Entry, and `tessr retire` closes it (UG-9.4);
- another clone took the number the mint expected, and a file sits at the path of the number it won: `E-MINT-EXISTS`.
  That file is the Entry's document, bound, so there is nothing to close;
- the Entry's file, or its row, cannot be written, on a full disk for instance: `E-MINT-WRITE`. The Entry reads pending
  until you write by hand the line or the row that the message expects. Do not mint again: a second `tessr mint` takes
  another number, or is refused where the name or the row's key is already held.

An id never carries padding: only `DEC-1` is an Address.

A file minted with `--provisional` is named after its Provisional id, whatever the template. `tessr sync` renames it
to the template's rendering once its number is granted (UGD-3).

This table shows what four templates number, refuse and mint, with the prefix `DEC`.

| Template | Numbered | Not numbered | `E-FORM-NAME` | Mint #4, "Use Postgres" |
|---|---|---|---|---|
| `{PREFIX}-{n}.md` (the default) | `DEC-12.md` is 12 | `notes.md`, `DEC-x.md` | `DEC-012.md`, `DEC-0.md` | `DEC-4.md` |
| `{n:04}-{title}.md` | `0003-use-postgres.md` is 3; `12345-x.md` is 12,345 | `notes.md`, `0003-.md` | `03-x.md`, `0000-x.md` | `0004-use-postgres.md` |
| `{n}-{title}/README.md` | `7-auth/README.md` is 7 | `7-auth/notes.md` | `07-auth/README.md` | `4-use-postgres/README.md` |
| `{PREFIX}-{n:03}-{title}.md` | `DEC-001-x.md` is 1; `DEC-1000-x.md` is 1,000 | `notes.md` | `DEC-1-x.md`, `DEC-01-x.md` | `DEC-004-use-postgres.md` |

A file in the "Not numbered" column is unregistered (section 1.2.3). A `README.md` beside them is no candidate at all
(UGD-15).

### 1.4. How a title becomes a slug

One key, `project.slugs`, sets how slugs are made for the whole project, never per Registry. Its default is
`"ascii"`.

Under `"ascii"`, Tessera makes a slug in five steps:

1. the title is put in Unicode NFKD;
2. every combining mark (Mn) is dropped;
3. full case folding is applied;
4. each run of characters outside `[a-z0-9]` becomes one `-`, trimmed at both ends;
5. an empty slug becomes `section`, and an all-digit slug takes an `h` in front.

`"unicode"` is for a project written without Latin letters. It takes seven steps:

1. the title is put in NFKD;
2. each combining mark is dropped whose base is an ASCII letter, the base being the nearest character before the mark
   that is not a mark;
3. full case folding is applied;
4. such marks are dropped again;
5. the result is put in NFC;
6. the kept characters are letters, marks and numbers, and each run of other characters becomes one `-`, trimmed at
   both ends;
7. an empty slug becomes `section`, and a slug of digits alone takes an `h` in front.

A `"unicode"` slug is then in NFC, and is its own slug.

| Title | `"ascii"` | `"unicode"` |
|---|---|---|
| `Use → Postgres, 中文 Ünïcödé!` | `use-postgres-unicode` | `use-postgres-中文-unicode` |
| `Straße` | `strasse` | `strasse` |
| `Кэш и очередь` | `section` | `кэш-и-очередь` |
| `2024` | `h2024` | `h2024` |

Choose `project.slugs` before you write. The key also makes the addresses of sections (UGD-8.1). Switching it changes
the Address of each heading whose slug differs between the two policies. The heading `## Кэш и очередь` of `DEC-1` is
`DEC-1.section` under `"ascii"` and `DEC-1.кэш-и-очередь` under `"unicode"`. Once the switch is on your Default branch,
`tessr check` refuses each Citation of the old Address with `E-CITE-STALE`, and `tessr fix` rewrites it. Files already
minted keep their names.

Tessera carries the Unicode 15.0 tables and uses them whatever version your Python ships, so two machines always
compute the same slug.

### 1.5. Changing a title

An Entry's title is its title line, as `# DEC-1 — Use Postgres`. Edit it there, and keep the id. `tessr status` and
`tessr brief` print the new title at once, and every Citation of the Entry stays valid. The file keeps its name, and
the slug `{title}` wrote at mint now names the old title. Nothing compares the two (section 1.2.5), so `tessr check`
passes on a stale slug.

- To rename the file after the new title, `git mv` it to the template's rendering of its number and the new title, in
  a commit of its own. Tessera follows the move, and `tessr resolve` prints `followed` (UGD-9). Correct each relative
  link to the old path in that commit: until then, the check refuses it `E-LINK-TARGET` (UGD-7.1).
- A branch that edits the file and renames it, in two commits, lands as a move and an edit in one step once it is
  merged or squashed. Run `tessr sync` on the branch before it lands: it writes the relink line that keeps the move
  followed (UGD-9).
- A row of a File registry keyed by its id stays bound when you reword its title (UGD-12). Under `key = "text"`, the
  key cell is both the row's title and its key: UGD-9 says when such a row stays bound.

### 1.6. Portable names: what every OS can create

Every name Tessera admits works on Linux, macOS and Windows alike, whatever OS checks it. A path is portable when none
of its `/`-separated components:

- holds `<`, `>`, `:`, `"`, `|`, `?`, `*`, a backslash, a control character (U+0000 to U+001F), or a byte that is no
  UTF-8;
- ends with `.` or a space;
- has a stem equal, ASCII case ignored, to a Windows device name.

A component's stem is its text before its first `.`, trailing spaces removed. The device names are `CON`, `PRN`,
`AUX`, `NUL`, `COM0` to `COM9`, `LPT0` to `LPT9`, `COM¹`, `COM²`, `COM³`, `LPT¹`, `LPT²`, `LPT³`, `CONIN$` and
`CONOUT$`. So `con.md`, `Nul/README.md` and `aux.notes.md` are not portable, and `console.md` and `4-con.md` are.

Two paths that Tessera compares must also never collide, which means they are never equal under full case folding and
NFC. Adoption
compares candidates the same way (`E-ADOPT-CASE`).

| What | Refused as |
|---|---|
| a storage path | `E-CONFIG-SCHEMA` at its key; two storage paths that collide, `E-CONFIG-SEMANTIC` under rule S3 (UGD-15) |
| the target of `tessr relink` | `E-RELINK-TARGET`, when its name holds a byte that is no UTF-8 |
| a folder or a file given to `tessr setup declare`, its path holding a byte that is no UTF-8 | `E-DECLARE-PATH`, before anything is written |
| a template | `E-CONFIG-SCHEMA`, naming T5 (section 1.1) |
| a minted Locator | `E-MINT-TITLE` when not portable, `E-MINT-EXISTS` when it collides with a tracked path, before any number is allocated (section 1.3) |
| a candidate or a bound Entry | `E-FORM-PORTABLE`, by `tessr check`, `tessr adopt`, and `tessr setup converge` when it creates a Ledger over files already there |

A heading's slug is no file name, so the rule leaves it alone: a heading `## Con` keeps its Address `con` (UGD-8.1). A
path's total length is not checked. It is your OS's limit, such as 260 characters on Windows without long-path
support.

## 2. Removing a Registry, and the three migrations

This part holds what happens to a Ledger when you stop declaring its Registry, the rules of keys, prefixes and
former prefixes, and exactly what each of the three migrations of `tessr registry migrate` writes.

### 2.1. What convergence does with a Ledger you no longer declare

Convergence never removes a folder, a file or a ref. When you remove a Registry's tables from the configuration, its
Ledger stays on your remote, at `refs/tessera/alloc/<key>`. What happens next depends on what that Ledger holds:

| The Ledger | What convergence does | What `tessr status` prints |
|---|---|---|
| holds an active row: an Entry minted or adopted, and not retired | refuses with `E-CONVERGE-REMOVED`, and so does every command that converges (UGD-15) | `undeclared ledger refs/tessera/alloc/decisions at counter 3` |
| holds rows, and every one is retired, released or removed: the Registry is no longer declared | accepts it, and leaves it untouched | `ledger refs/tessera/alloc/decisions at counter 2, no longer declared (prefixes DEC)` |
| owns no number | leaves it untouched; its prefix stays taken until you purge it | `undeclared ledger refs/tessera/alloc/design-notes at counter 0`, then `next: tessr ledger purge design-notes` |
| names another key than its ref's: a copy of that key's Ledger | leaves it untouched, and goes on | `undeclared ref refs/tessera/alloc/dec-bak: it holds the ledger of dec` |
| is no Ledger at all | leaves it untouched | `undeclared ref refs/tessera/alloc/junk: not a Tessera ledger, left untouched` |

A copy can stand under the key of a declared Registry too. The line then starts with `ref`, and that Registry alone
waits. Where the Ledger does not contain the copy, the line ends `at counter 4, which refs/tessera/alloc/dec does not
contain`. Keep such a copy until you know whose numbers it holds. `tessr mint` passes over the numbers of the copies
that its clone has fetched: one pushed since is not seen, which matters only where the Ledger was set back by hand. Two
more acts wait for a copy: the start of a missing Ledger that it names, and the taking of a prefix that it records.

`tessr ledger purge dec-bak --plan` deletes nothing, and prints the way out. Where nothing would be lost, that is `git
push --force-with-lease=<ref>:<commit> origin :<ref>`, which git refuses if the ref moved since. No command brings a
deleted ref back. Another repository's Ledger under its own key is no copy: under a key that you do not declare, it
stops every command that converges while it holds an active row, until `tessr ledger purge` ends it (UG-18.3).

The refusal of an active row is located at the Ledger's ref. Its `found` lists the active ids, and its `next:` names the
first of them. Here a mint in `wip` stops on `decisions`, which the configuration no longer declares:

<!-- replay
cd ..
mkdir -p rm/.tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "rm"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' '' '[registries.wip]' 'prefix = "WIP"' 'title = "Work in progress"' 'counter_start = 1' '' '[registries.wip.storage]' 'kind = "directory"' 'path = "docs/wip"' > rm-declared.toml
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "rm"' '' '[allocator]' 'remote = "origin"' '' '[registries.wip]' 'prefix = "WIP"' 'title = "Work in progress"' 'counter_start = 1' '' '[registries.wip.storage]' 'kind = "directory"' 'path = "docs/wip"' > rm-removed.toml
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "rm"' '' '[allocator]' 'remote = "origin"' '' '[registries.wip]' 'prefix = "WIP"' 'title = "Work in progress"' 'counter_start = 1' '' '[registries.wip.storage]' 'kind = "directory"' 'path = "docs/wip"' '' '[registries.records]' 'prefix = "DEC"' 'title = "Records"' 'counter_start = 1' '' '[registries.records.storage]' 'kind = "directory"' 'path = "docs/records"' > rm-records.toml
cp rm-declared.toml rm/.tessera/registries.toml
sh -e land.sh rm
cd rm
tessr mint decisions "Use Postgres" > /dev/null 2>&1
tessr mint decisions "Cache reads" > /dev/null 2>&1
tessr mint decisions "Queue jobs" > /dev/null 2>&1
git add docs && git commit -q -m "Three decisions" && git push -q origin main
cp ../rm-removed.toml .tessera/registries.toml
git commit -q -a -m "Stop declaring decisions" && git push -q origin main
-->
<!-- replay: in rm -->

```
$ tessr mint wip "Plan"  # exits 1
tessr: error[E-CONVERGE-REMOVED]: refs/tessera/alloc/decisions: while converging registry decisions (not among your arguments): an undeclared registry still holds an active row; expected [registries.decisions] declared, or every row retired, found DEC-1, DEC-2, DEC-3 active.
  next: restore [registries.decisions] in .tessera/registries.toml, which keeps DEC-1; to remove decisions instead, first end each active Entry on a branch that still declares it: tessr retire DEC-1 --force; land that branch, then record it: tessr sync; once it is recorded, remove [registries.decisions]
```

`tessr ledger purge <key>` removes a Ledger that owns no number, with no floor ref left behind (UG-18.3).

A Ledger that owns a number, and whose head records no prefix, is refused with `E-CONVERGE-REMOVED` too, since its
prefix could not be guarded. Restore the declaration, converge once so that the `record-prefix` action records the
prefix, then remove the declaration again.

### 2.2. How to stop declaring a Registry

End each of the Registry's active entries (UG-9.4) before the removal of its tables lands. With a Global registry,
also end the Registry's own Entry there (UGD-12). Two orders pass:

- Retire each with `--now`, which records it in its Ledger at once. Then remove the tables, in the same commit or a
  later one.
- Or retire each drafted, on a branch that still declares the Registry. Land that branch, record its lines with `tessr
  sync`, then remove the tables, as the `next:` of section 2.1 says.

A retirement drafted in the commit that removes the tables is refused: `E-MOVES-LINE` at each of its lines, and
`E-CONVERGE-REMOVED` at the configuration. The tree no longer declares the Ledger that would record it (UGD-3).

`tessr retire` takes one id, so a short loop over `tessr status` retires every Entry not yet retired, one Ledger
commit each:

<!-- replay
cp ../rm-declared.toml .tessera/registries.toml
git commit -q -a -m "Declare decisions again" && git push -q origin main
tessr retire DEC-3 --reason "superseded" --force --now > /dev/null
-->

```
$ tessr status decisions | grep -v ' · retired · ' | grep -o '^DEC-[0-9]*' | xargs -I {} tessr retire {} --reason "registry no longer declared" --force --now
DEC-1	retired	registry no longer declared
DEC-2	retired	registry no longer declared
```

`--force` withdraws an Entry whose file your Default branch still holds. Without it, `tessr retire` refuses
`E-RETIRE-BOUND` and asks for a successor (UG-9.3). Once the configuration without `decisions` lands, `tessr setup
converge` prints `converged: no action`.

### 2.3. What a Registry no longer declared keeps

Its numbers stay granted. Declare the same key again, and the Ledger resumes. The next mint is above its counter, and
its retired ids resolve as retired again. Declaring a key under which a Ledger already stands resumes that Ledger,
whoever pushed it, with no question.

Its ids stop being citations. Its prefix is no longer declared, so `DEC-1` in your files is plain text that `tessr
check` does not judge. Write such ids as code before you remove the declaration. That is a search and replace across
your whole repository, since any file may cite them.

Its prefix stays taken. Declaring it under another key, or switching another Registry to it, is refused by convergence
and by every command that converges:

<!-- replay
cp ../rm-removed.toml .tessera/registries.toml
git commit -q -a -m "Stop declaring decisions" && git push -q origin main
tessr setup converge > /dev/null
cp ../rm-records.toml .tessera/registries.toml
git commit -q -a -m "Declare records" && git push -q origin main
-->

```
$ tessr setup converge  # exits 1
tessr: error[E-CONVERGE-PREFIX]: registries.records.prefix: the prefix DEC is recorded by the registry decisions, no longer declared, whose ledger refs/tessera/alloc/decisions granted its ids; expected a prefix no other ledger records, found prefix = "DEC" under registries.records.
  next: if it is that registry: declare it again in [registries.decisions]; if nothing cites that ledger's ids: tessr ledger purge decisions --plan; if something does: choose another prefix
```

The same guard covers every prefix another Ledger records. That includes the Global registry's prefix and the former
prefixes of a declared Registry. It also covers a Ledger that owns no number: the refusal then ends `granted no number`.
A
Registry may switch back to one of its own former prefixes. To free the prefix of a Registry no longer declared, or of
an undeclared Ledger that owns no number, purge that Ledger (UG-18.3).

### 2.4. One prefix, one owner

A Ledger owns a prefix when it granted a number under it, minted or adopted while that prefix was its declared one.

Where two ledgers record one prefix, only an owner counts. A Ledger that records the prefix without owning it is inert
for that prefix: its Registry is never refused for it, nor told to purge it. A Registry may keep, or take again, a
prefix its own
Ledger records unless another Ledger owns it.

Where two ledgers own one prefix, the Registry that declares it is refused, and the refusal names both. Each id written
in it is
refused `E-CITE-STALE` with one rewrite per owner for you to choose, and `tessr fix --plan` plans none:

<!-- replay
cd ..
mkdir -p old/.tessera two/.tessera
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "old"' '' '[allocator]' 'remote = "origin"' '' '[registries.idle]' 'prefix = "IDL"' 'title = "Idle"' 'counter_start = 1' '' '[registries.idle.storage]' 'kind = "directory"' 'path = "docs/idle"' > old/.tessera/registries.toml
sh -e land.sh old
cd old
tessr mint idle "One" > /dev/null 2>&1
tessr mint idle "Two" > /dev/null 2>&1
tessr retire IDL-1 --reason "gone" --force --now > /dev/null
tessr retire IDL-2 --reason "gone" --force --now > /dev/null
cd ..
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "two"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "IDL"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' > two/.tessera/registries.toml
sh -e land.sh two
cd two
tessr mint decisions "One" > /dev/null 2>&1
git -C ../old.git push -q ../two.git refs/tessera/alloc/idle
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "two"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "IDL"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' '' '[registries.idle]' 'prefix = "IDX"' 'title = "Idle"' 'counter_start = 1' '' '[registries.idle.storage]' 'kind = "directory"' 'path = "docs/idle"' > .tessera/registries.toml
git add . && git commit -q -m "Declare idle" && git push -q origin main
-->
<!-- replay: in two -->

```
$ tessr setup converge  # exits 1
tessr: error[E-CONVERGE-PREFIX]: registries.decisions.prefix: the prefix IDL names numbers granted by two ledgers, refs/tessera/alloc/decisions and refs/tessera/alloc/idle; expected a prefix one ledger granted numbers under, found prefix = "IDL" under registries.decisions.
  next: declare decisions under another prefix, then rewrite each IDL token to the id it means
```

### 2.5. A key is permanent

The key names the Ledger, `refs/tessera/alloc/<key>`, that granted every number of the Registry. No command renames a
Ledger. Suppose you rename `[registries.decisions]` to `[registries.records]` under the prefix `DEC`, or under any
prefix the `decisions` Ledger records. `tessr check` refuses the rename before it asks for any Ledger, and convergence
refuses it once landed:

<!-- replay: in acme -->
<!-- replay
git rm -q -f docs/decisions/01-intro.md
sed 's/registries[.]decisions/registries.records/' .tessera/registries.toml > registries.toml
mv registries.toml .tessera/registries.toml
git add .tessera
-->

```
$ tessr check --tree staged  # exits 1
1 finding in 1 file
tessr: error[E-CONVERGE-PREFIX]: registries.records.prefix: a registry's key is permanent: decisions names the ledger refs/tessera/alloc/decisions that granted its numbers; expected a prefix no other ledger records, found prefix = "DEC" under registries.records.
  next: keep [registries.decisions], and change its prefix, title, storage or forms under that key
not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (the configuration cannot be read, or a ledger is absent)
stamp: staged fb1fe9f74efe, 1 path differs (263bcff46f53) · ledgers none read
```

A key also keeps its kind. `[global]` cannot take the key of a Registry that granted a number, nor `[registries.<key>]`
the key of a Global registry that bound a name, even once all of it is retired: `E-CONVERGE-REMOVED`. Give the new table
another key, and another prefix where that Ledger records the one you chose. Otherwise, a retired decision would read as
a name.

### 2.6. Changing a prefix, and former prefixes

To change a Registry's prefix, change `prefix` under its key, in a commit of its own that also rewrites the old ids
(UG-16.4). The Ledger records every prefix the Registry was declared under, in its `prefixes` record (UGD-17).

A Former prefix of a Registry is a prefix that its Ledger records and that the Registry, still declared, no longer
declares. There is one exception: a prefix that another Ledger records too, and that the Registry's own Ledger does
not own, is no Former prefix. `decisions` switched from `DEC` to `DR` has
the Former prefix `DEC`:

- Where Tessera numbers, a Former prefix reads as the declared one. `docs/decisions/DEC-1.md` stays the file of
  `DR-1`, and `DEC-7.md` states the number 7. A File registry's row keyed by its id stays bound the same way (UGD-12).
  A mint writes the new prefix, `docs/decisions/DR-2.md`.
- Where you wrote an id, a Former prefix is refused with its one rewrite. Each `DEC-1` in prose, an Entry's own id in
  its title included, is refused `E-CITE-STALE`, with `DR-1` as its `expected`, and `tessr fix` writes it (UGD-8.2).
  `tessr resolve
  DEC-1` and `tessr brief DEC-1` are refused with the command on `DR-1`. A Former prefix is never plain text, so a
  `DEC-1` merged from an older branch is refused the same way.
- Convergence records the new prefix once the change lands, and a switch back to `DEC` reads `DR` as the former
  prefix.

The Global registry's `global.prefix` changes the same way.

### 2.7. The three migrations

| Pair | From | To | What it writes | Addresses |
|---|---|---|---|---|
| 1 | the Default form | a declared form whose heading rule has `shape = "token"` and `required = true` | a label on every non-root heading that has none | a top-level section keeps its Address, unless its slug begins with a digit (section 2.8); a nested one changes; the citations of each changed Address are rewritten |
| 2 | a declared form | the same form but for each rule's `syntax` and `at` | every label, rewritten in place (`{#d4}` becomes `d4.`) | unchanged; no Citation is rewritten |
| 3 | a directory Registry whose template numbers every Entry | the same Registry as a File registry of heading rows | the one file, and the deletion of every Entry file | unchanged; no Citation is rewritten |

Pairs 1 and 2 are form changes and pair 3 is a relocation. Each is judged by its own configuration (UGD-7.1). Pair 3 has
no
inverse: `tessr registry migrate` writes no file back into a directory Registry. Its way back is a revert.

### 2.8. Pair 1: an anchor on every heading

- Each heading without a label gets one, in the rule's syntax. The label is the heading's own slug when that slug is
  unique among the Entry's headings. Otherwise it is its slug path joined by `-` (`options-option-a`), with the
  Default form's duplicate suffix if still taken (UGD-8.1).
- A slug that begins with a digit is prefixed `s` (`s2-options-considered`), since a token begins with a letter.
- A label longer than 32 characters refuses the plan, `E-MIGRATE-FORM`, naming the heading.
- A cited list position with no item label under the target form is an orphan, `E-MIGRATE-ORPHAN`.
- The output reads cleanly under the Default form too, so a plan run again before the configuration lands comes
  back empty and is not refused.

### 2.9. Pair 3: a directory Registry into one file

The source is a directory Registry in which every Entry's file name states its number (`{PREFIX}-{n}.md` or another
numbering template), and every Entry binds. An adopted unnumbered file is an Entry whose file name states no number.
It refuses the plan, `E-MIGRATE-STATE`, which names it.

The target is the working tree's declaration of the same Registry, with `storage.kind = "file"`, `path` the target
file, and `rows = { on = "heading", level = 2, syntax = "{id} — {title}" }`, or another syntax with `{id}` first, at
level 2.

The file holds a root title heading, the Registry's `title`, then one row per Entry in id order. Each row is the
Entry's document with its root heading in the row syntax (`# SPEC-14 — Title` becomes `## SPEC-14 — Title`) and every
inner heading one level down.

A row states its Entry's id in the Registry's prefix. Its title is the root heading's text less an id lead for the
Entry's own number, written in that prefix, in a Former prefix of the Registry, or as digits alone: after a prefix
change from `SPEC` to `REQ`, `# SPEC-14: Title` becomes `## REQ-14 — Title`. A lead naming another number stays in the
title.

While the working tree declares the Registry under another prefix than the default branch, uncommitted or on a branch
not yet landed, the migration refuses, `E-MIGRATE-STATE` at the prefix, and writes nothing. Land the prefix change
alone first, then plan again. A row is read in the Registry's Document form with its heading as its root (UGD-12), so
its section paths, slugs and anchors are unchanged: `SPEC-14.a` still resolves.

A heading already at level 6 cannot move down. It refuses the plan with `E-MIGRATE-FORM`, and its `next:` reads `write
that heading
at level 5 or above and commit it, then plan again; to list each citation its new address breaks: tessr check`.

The entries then bind by the numbers their rows state, with no Ledger write. Each reads `other-kind` until `tessr
sync` (UGD-9). The commit is a relocation, judged by its own configuration (UGD-7.1).

### 2.10. Try it: merge a directory Registry into one file

A Registry `specs`, declared with `file_name = "{PREFIX}-{n}.md"` under `docs/specs`, holds `SPEC-1.md`, which has a
section `## Steps`, and `SPEC-2.md`. `README.md` cites `SPEC-1.steps`.

1. In `.tessera/registries.toml`, make the Registry a File registry with heading rows (UG-12.5):

   <!-- replay: not run: an excerpt of the configuration the reader edits; the steps below make the same edit -->

   ```toml
   [registries.specs.storage]
   kind = "file"
   path = "docs/specifications.md"

   [registries.specs.rows]
   on = "heading"
   level = 2
   syntax = "{id} — {title}"
   ```

2. Run `tessr registry migrate specs --plan`. It shows the new file and the deletion of the Entry files, and writes
   nothing:

   <!-- replay
   cd ..
   mkdir -p specs/.tessera specs/docs/specs
   printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "specs"' '' '[allocator]' 'remote = "origin"' '' '[registries.specs]' 'prefix = "SPEC"' 'title = "Specifications"' 'counter_start = 1' '' '[registries.specs.storage]' 'kind = "directory"' 'path = "docs/specs"' 'file_name = "{PREFIX}-{n}.md"' > specs/.tessera/registries.toml
   printf '# SPEC-1 — Mint is atomic\n\nTwo clones never get one number.\n\n## Steps\n\n1. Mint in two clones at once.\n' > specs/docs/specs/SPEC-1.md
   printf '# SPEC-2 — Check is fast\n\nUnder a second.\n' > specs/docs/specs/SPEC-2.md
   printf '# Specs\n\nSee SPEC-1.steps.\n' > specs/README.md
   sh -e land.sh specs
   cd specs
   printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "specs"' '' '[allocator]' 'remote = "origin"' '' '[registries.specs]' 'prefix = "SPEC"' 'title = "Specifications"' 'counter_start = 1' '' '[registries.specs.storage]' 'kind = "file"' 'path = "docs/specifications.md"' '' '[registries.specs.rows]' 'on = "heading"' 'level = 2' 'syntax = "{id} — {title}"' > .tessera/registries.toml
   -->
   <!-- replay: in specs -->

   ```
   $ tessr registry migrate specs --plan
   --- a/docs/specifications.md
   +++ b/docs/specifications.md
   @@ -0,0 +1,13 @@
   +# Specifications
   +
   +## SPEC-1 — Mint is atomic
   +
   +Two clones never get one number.
   +
   +### Steps
   +
   +1. Mint in two clones at once.
   +
   +## SPEC-2 — Check is fast
   +
   +Under a second.
   --- a/docs/specs/SPEC-1.md
   +++ b/docs/specs/SPEC-1.md
   @@ -1,7 +0,0 @@
   -# SPEC-1 — Mint is atomic
   -
   -Two clones never get one number.
   -
   -## Steps
   -
   -1. Mint in two clones at once.
   --- a/docs/specs/SPEC-2.md
   +++ b/docs/specs/SPEC-2.md
   @@ -1,3 +0,0 @@
   -# SPEC-2 — Check is fast
   -
   -Under a second.
   configuration: default branch at cdc05905a247, target working tree; your working tree's .tessera/registries.toml differs, and takes effect once it lands on origin/main
   ```

   No Address changes: `SPEC-1.steps` resolves as before.
3. Run `tessr registry migrate specs`, stage the configuration, the new file and the deletions, and run `tessr check
   --tree staged`. The configuration part of its stamp reads `staged (relocates specs)`. Commit, and land it.
4. Until you run `tessr sync`, each Entry reads `other-kind`, recorded at its old file:

   <!-- replay
   tessr registry migrate specs > /dev/null 2>&1
   git add -A && git commit -q -m "Merge the specs into one file" && git push -q origin main
   -->

   ```
   $ tessr resolve SPEC-1.steps
   SPEC-1.steps	docs/specifications.md:7-9	bytes 82-124	other-kind	(recorded as SPEC-1.md, until tessr sync)
   stamp: default branch 82fa376ab404 · ledgers 98ca7e2eac06
   ```

   Run `tessr sync` once the commit is on your Default branch. It records each Entry at its row, and `tessr resolve`
   then answers `bound`. `tessr mint specs "<title>"` then adds a row at the end of the file. If you forget `tessr
   sync`, a shallow clone, such as GitHub Actions' default checkout, cannot follow the relocation: it refuses
   `E-RESOLVE-SHALLOW`, as after a move (`tessr help registry move`).
5. To back out after it lands, revert the commit, `-m 1` for a merge commit. The revert is a relocation too, and
   passes, as long as every Entry has its file back. An Entry minted after the merge is a row of the file the revert
   deletes: write it as its own file, `docs/specs/SPEC-3.md`, in the revert's commit.
