# ADR-23 — Names: the Global registry, where writing a declared name cites it

## 1. Context

- **Before this record, a term was cited only by its Address.** A Lexicon row had an Address, such as `TERM-50`,
  and prose that wrote the row's term was an **undeclared mention** (UG-4): `brief` listed it in its coverage,
  `check` never judged it, and it was never an edge (`RUL-45`, since retired).
- **The direction (2026-11-06).** A **Global registry** holds entries that are **names**. Writing a declared name in
  prose, in its case and as a whole word, is a Citation of that Entry: a checked edge with no markup. **Declaring is
  an act**: the declarer signs for the name. A Registry's name is one of the entries. The Lexicon stops being a
  Registry and becomes one of the **declaring files**. One Entry may carry **aliases** ("AC, Acceptance Criteria"),
  which is how acronyms enter. A rewrite verb, `tessr fix name`, keeps a rename from leaving hundreds of refused
  lines. Every acronym of a company is a candidate: writing it is enough to cite it. The six questions this record's
  design left open are decided below: renaming retires the name only (section 2.4); this repository keeps the prefix
  `TERM` (section 2.5); a retired name returns to plain words only by an explicit release (section 2.4); names are
  declared in their capitalised form, with a house wording rule to match (section 2.5.1); quotations are outside the
  name scope (section 2.1); and no pass threshold gates the matcher (section 2.9).
- **A release lands in one commit (2026-11-08).** Decommissioning twelve words of this repository's Lexicon that
  are plain English showed that a release refused while the default branch declares the name takes two landings
  and a rewrite of every capitalised use between them. So retiring and releasing a word land in the same
  commit, the one that removes its row, whose own check reads the word as plain words. Section 2.4 states when a
  release takes effect so that this commit lands green and the default branch stays green before it lands, and
  `tessr retire <address> --release` decommissions an Entry with all its names in one act.
- **The wording cases (2026-11-08 and 2026-11-09).** Rewriting the prose to the house wording rule, batch by batch,
  raised cases its first statement does not settle: where a name takes its capital, where it stays lowercase, how a
  name is written whole, a name next to another name, and what is a mention or never recased. Each case is decided,
  and section 2.5.1 states the whole rule set in one place, grouped by kind, so that every agent that writes this
  repository's prose inherits it.
- **This addition is decided with no measurement as its condition.** A term mention was no edge before this
  record. Writing a declared name is one from now on, by decision, and no result of a measurement gates it
  (section 2.9).
- **What ADR-10 predicted.** "Count exact-word mentions as citers now" was rejected because "the term brief would fill
  with false edges from ordinary words". A measurement of 2026-11-06 prices that objection. It read Tessera's
  documents as of 2026-11-05 with Tessera's own word-character and code-exclusion functions, and one rater labelled
  200 seeded matches by hand.
  - **Measured precision.** Exact case plus a whole word, before any rule of this record, gave 91.5 % on Tessera
    (95 % CI 86.8 to 94.6).
  - **Where the false matches come from.** Mostly a few homonym names, mechanical text (paths, test ids, captured
    output in `.txt`) and names inside longer names. Sentence starts and possessives were not the problem.
  - **The levers.** This design answers each class with one lever: **case** (matching is case-sensitive, because
    case folding matches spellings no writer chose); **longest match first**, which removes the overlap class; **a
    narrow scope**, markdown prose only, paths excluded; and **a signed declaration that previews what it signs**,
    aimed at the homonyms, which no positional rule reaches.
- **Numbers marked rough** come from throwaway scripts using Python's `\w` and a regular-expression mask for markdown
  code, over the 88 tracked markdown files outside `citations.exclude`. They give orders of magnitude only.

## 2. Decision

### 2.1. The model

- **A Global entry** is a numbered Entry of the project's one **Global registry**. It holds one or more **names**,
  the first its **primary name** and the rest its **aliases**, and a **meaning**: its row's other cells, or a
  Registry's description (section 2.6).
- **Its Address** is an id of the Global registry, `<PREFIX>-<n>`, which a command takes and no text cites. A
  Global entry is a table row, so it has no Address inside it (UGD-12), and a name never carries segments. Its
  prefix is lexed as every declared prefix is, and writing `<PREFIX>-<n>` outside markdown code is refused
  `E-CITE-NAME-NUMBER` (section 2.10), and the MCP door's `kinds` lists the Global registry after the registries, as
  `tessr status` lists it, marked `"global": true` and serving the id form alone.
- **A name Citation** is a match of a declared name under the rules of section 2.3. It cites the whole Entry's
  Address.
- **It enters the one Citation table.** ADR-7 and UGD-8.2 keep a single table read by every consumer. The name
  Citation is a second **kind** of row in it, `kind = "name"` beside `kind = "address"`, carrying the Address it
  resolves to and the matched span. `fix`, `fix renumber`, `registry migrate` and `sync` rewrite `address` rows only; `fix
  name` rewrites `name` rows only (section 2.4).
- **The name scope** is narrower than the Address scope (UG-8.1), on purpose:
  - **In scope**: markdown files in the Citation scope, outside markdown code, link destinations, front matter and
    block quotes. Headings, table cells and link text are in scope.
  - **The files a name scan reads are the Citation scope's** (UG-8.1): a commit's files, the index's, or, in the
    working tree, the files the index holds, each read as git would commit it from the disk, its unmerged paths and
    the untracked candidates of the declared Registries (ADR-26.2.17). Any other file git does not track is read by
    no name scan, and `check --propose` reads the one path it names (UG-14.4) and no untracked file. There is one
    name scan, so `check`, `brief`, the language server, every preview (section 2.2), the plans of `retire` (section
    2.4) and `fix name` read the same files. **What breaks if the name scan read other files than the Address scan**:
    one file would hold name citations and no address citations, two scopes in the one Citation table; read beyond
    the candidates, a count would include scratch files no commit holds.
  - **Not in scope: files read whole** (source code, YAML, plain text, captured tool output in `.txt`). Count on
    2026-11-06 (`git grep -w`): `Ledger` occurs 125 times in tracked `.py` files against 39 in `.md`, and `Registry` 223
    against 19. In code these are identifiers of another namespace, not a writer using the
    project's vocabulary. An Address token in a test is a deliberate trace (ADR-7.4); a class named `Ledger` is not.
    In the measurement's sample of Tessera's documents, 11 of the 17 false matches were in `.txt` captured test output.
  - **Not in scope: paths in prose** (rule N4, section 2.3).
  - **Not in scope: quotations.** A block quote is another speaker's words, and that speaker signed
    for no vocabulary; it is also **the escape**: a writer who means the word, not the Entry, quotes it. `fix name`
    never rewrites a quotation, such as the words a ruling quotes. Inline, the escape is a code span, already
    outside every Citation. Text between double quotes inside a paragraph stays in scope: pairing quote marks has no
    exact rule (an unpaired `"` would silently unscope the rest of a paragraph), and a code span already gives an
    exact one.
  - **History** (`citations.history`) holds name citations as it holds addresses: listed, resolved, never a finding,
    never rewritten (ADR-7.2).
- **How a span is shown.** A name Citation's span is the text as written, a line ending and the spaces around it
  included when it crosses one (N6). JSON carries it so (`--json`, the MCP door's `span`), since an edit needs the
  exact text and JSON escapes a line ending. Every text rendering, an error message or `brief`'s `by name "<span>"`,
  shows each run of spaces, tabs and line endings in it as one space, which gives the declared name it matched, since
  N6 is the only place a span differs from its name. No escaping is needed: the name grammar admits no `"` and no
  `\`. **What breaks without the rule**: a split name puts a raw line break into the one-line diagnostic format,
  and a reader of that line can no longer tell where the finding ends.
- **A declaration is not a Citation** (UGD-8.2, extended). The name and aliases cells of the row that declares a
  Global entry, and a Registry's `title` and `names` in `registries.toml`, declare. Every other occurrence of a name
  inside the row, in its meaning, stays a Citation, as an Entry's own id elsewhere in the Entry does.

**What each consumer does with a name Citation:**

| Consumer | Behaviour |
|---|---|
| `check` | judges every name Citation, one verdict each (section 2.4); C2 and C3 judge the declarations (section 2.2). A field's Address type (`cites`, UG-14.2) judges address citations only: a name written in a field's value is never refused for where it stands, since the Global registry declares no Cite-from policy (section 2.2), so a prose value that names a term is never refused for it. The Address type may list the Global registry's key beside Registry keys, since `<PREFIX>-<n>` is an Address of it: a type that could not list it would refuse every Global entry's Address in a typed field, while the same Entry's name passes there |
| `brief <term>` | resolves in this order: an Address; then a declared name, exactly; then a global name by slug (UG-4.1); otherwise `E-BRIEF-TERM`. *Cited by* lists name citers beside address citers, each marked `by name "<span>"`. A Global entry's coverage lists its **case variants**: lines holding a span whose slug equals a name's slug in another case ("ledger" for "Ledger"), which are words, not citations |
| LSP | hover, definition (to the declaring row's line), references and semantic tokens treat a name Citation as they treat an address Citation. A name split across a line ending (N6) has one range, from its first code point to its last, and one semantic token per line it covers, each with the same modifiers, since a token holds one line unless the client declares multi-line tokens. A declared name no Ledger row binds cites nothing, so it gets no token and no reference. A retired name the Judged tree still declares opens at its row and carries no modifier; one it no longer declares has no location and carries `deprecated`, as a retired Entry whose row is gone does. No name Citation carries `refused`: the language server judges the working tree, as `check --tree worktree` does, and the one refusal of a name Citation, `E-CITE-NAME-RETIRED`, is a staged tree's and a commit's, judged in the working tree as drafting, as a Provisional id is (UG-5.1). Judging names by the staged rule would give a token no diagnostic stands at, two rules in one door, and a red word in the middle of every rename being drafted. `rename` on a name is refused `E-LSP-RENAME`, with `next:` naming `tessr retire --name` then `tessr fix name`: a rename is a Ledger act, and the LSP door writes nothing |
| MCP door | serves `brief`, `cites` and `citers` with the same name rows; no new tool. Every `citers` item, one occurrence, carries `kind`, `"address"` or `"name"`, and a name item carries `span`, as `brief`'s citers do: its `address` is the Entry it cites, which the text at its `range` does not hold, so an item without them would tell an agent that edits by Address to look for a token that is not there. Its `range` is the LSP door's. A `cites` item is one cited Entry, deduplicated by Address as `brief`'s cites are, and carries no `kind`: how the node writes the Entry is a property of each occurrence, which `citers` of that Entry serves |
| Prompt hint (UG-6.3) | the *name* class matches every name and alias as case-folded slug tokens, contiguous, not under N5: a prompt is not a document, a typed prompt is often lowercase, and a hint item is a pointer, never an edge. It takes N7 and N4 from section 2.3: the longest name first, scanning from the left, and no match next to a path character. A shorter name inside a longer one and a path were 9 of the 10 false pointers on the typed prompts measured for RUL-152, and N4 also keeps a tool's file path, such as a background task's `…/tasks/<id>.output`, from naming the Tasks registry. No name declares its own case for prompts (RUL-152). The project's own Entry, a Global entry one of whose names has the slug of `project.name`, is never an item unless its Address is written (ADR-22.2). A name's plural matches, and a prose word the repository never writes, one edit from a name, is a near item; neither is ever a Citation (ADR-22.2.2) |

### 2.2. Declaration

- **Configuration** (schema 9). The Global registry is declared once, by the `[global]` table of
  `.tessera/registries.toml`, the one configuration file (ADR-1): what it is, and where its entries are written, its
  one or more **declaring files**:

  ```toml
  # .tessera/registries.toml
  [global]
  key = "lexicon"            # the ledger key; this repository keeps its lexicon's ledger (section 2.5)
  prefix = "TERM"            # this repository's prefix (ruled); a table that omits it gets "GLOBAL"
  title = "Names"
  files = ["docs/lexicon.md"]  # the declaring files; mint writes into the first

  [global.rows]
  on = "table"
  column = "Name"            # the primary name
  aliases = "Aliases"        # optional column: names separated by ", "
  ```

  - **Defaults.** A `[global]` table that omits them gets `key = "global"`, `prefix = "GLOBAL"` and `title =
    "Names"`; `files` and `rows` are required. A project has no Global registry until it declares the table:
    declaring a Registry is an act, and `tessr init` writes none.
  - **Why `files` is a key of `[global]`, not a `storage` table.** A declaring file is to the Global registry what
    a File registry's path is to that Registry, but the Global registry has several and no kind, so its table holds
    the list itself. Where they are stays one key apart from what the Registry is, as a Registry's `storage` table
    does (ADR-1), so moving a declaring file edits that key alone.
  - **Moving a declaring file** needs no relocation verb: `files` is a list, so a move is three commits, each judged
    by the Desired state and green: add the new path, move the rows, drop the old path.
  - **No Cite-from policy.** `[global]` holds no `shape` table: a name cites from every place, as a
    durable Registry's citations do under the default policy (UG-14.4). A name is vocabulary, and a project that
    declares its words for every writer has no place to forbid them; a writer who means the word and not the Entry
    writes it in a code span or a quotation (section 2.1). **What breaks if this is wrong**: a project that needs its
    names refused somewhere cannot say so. It is added then as a later schema's key, with the hook's rule for a
    changed declaring row (section 2.8) already built for retired names; until a use states the need, it is a rule
    no one asked for, whose rollout could not grandfather (section 5).
  - Each declaring file is markdown with row tables as UG-12.1 defines them, whose header holds the `Name` column.
  - **Declaring the Global registry is a declaration in ADR-8.2's sense.** A tree whose configuration differs from the
    Desired state only by the `[global]` table it adds, and by registries it adds, edits or removes (section 2.6), is
    judged by C2 to C4 with its own configuration. The Global registry is then judged as its initialisation: its
    Ledger's creation, which binds every Registry the tree declares and every declaring row its declaring files hold
    that the tree accepts (section 2.6). So a declaring row in that tree resolves, and
    only a row the tree refuses keeps its own finding. Any other configuration change alongside is refused
    `E-CHECK-DECLARE`, and a schema bump that changes the `[global]` table is refused `E-CHECK-BUMP` (ADR-8.2). Every
    other change to `[global]` is judged by the Desired state, as every configuration change is (UGD-7.1). **What
    breaks without this rule**: the commit that adds `[global]` with written rows is judged by a configuration that
    has no Global registry, so it passes, and the default branch is red with `E-NAME-UNREGISTERED` from the merge
    until someone adopts the rows. That is the false green the declaration rule exists to remove.
  - **The schema.** `[global]` arrived with schema 8, and schema 9 makes it one table, in the one configuration
    file (ADR-1). The keys of this record still to build, `names` and `description` (section 2.6), join schema 9 in
    the slice that builds them, with registries as entries. A key that validates and does nothing is never
    accepted. Schema 9 stays the number while no release has carried it, because every reader refuses an unknown
    key, so an older schema-9 tool refuses a later key and never misreads it (ADR-1). Once a release has carried
    schema 9, a key added after it bumps the schema to 10: the user's installed tool must then say which schema it
    reads, rather than refuse a key whose cause it cannot name.
  - **Registries are entries from the first release that carries the Global registry.** No release carries schema
    9 before section 2.6 is built. **What breaks otherwise**: a later release that makes registries entries changes
    the verdict of an unchanged tree, every Registry's title `E-NAME-UNREGISTERED` on the upgrade. Carried by schema
    10, as the rule above requires, it is worse: its bump commit cannot land green, because the new tool refuses every
    side effect while the Desired state is of the schema it replaces (UG-15.3, UG-15.1), the old tool knows no
    Registry's name, and so no act can bind the titles before the bump lands.
- **The form of a declaration** is one table row: `| Ledger | | A registry's allocation record: … |`, or
  `| Acceptance criteria | AC, Acceptance Criteria | … |`. The name cell holds the primary name, the aliases cell the
  aliases, and every other cell is the meaning.
- **The name grammar** applies to every name, primary or alias:
  - NFC, 2 to 64 code points;
  - the first and last code points are word characters (`slug.word_character`), so a boundary is defined at both
    ends;
  - inside: word characters, the characters `-` `.` `'` `/` `+` `&`, and single spaces, each space standing between
    two word characters;
  - the name does not parse as an Address of a declared prefix, a Provisional id, or a zero-padded lookalike.

  A name that breaks the grammar is refused `E-NAME-SHAPE` (C2, and at bind time). So "C++" and ".NET" cannot be
  names, a stated limit, and neither can a headword written as alternatives ("id / address") or with a parenthetical
  ("Name (abbreviation)"). Such shapes match nothing as written: the measurement found 3 of Tessera's 67 candidate names
  with no match at all. Such a row declares its forms as aliases instead.
- **A declaration lists the forms it signs for, and nothing else matches.** Matching is exact (rule N5), so an alias
  is the one way a second spelling becomes an edge, one deliberate form at a time. Folding would recover every case
  variant at once, and with them spellings no writer chose. Which forms a project declares is its own choice; this
  repository's is section 2.5's.
- **Declaring is an act in the Ledger.** It is not an edit of the tree.
  - `tessr mint <global> "<name>" [--alias <name>]… [--in <file>]` allocates the next number and binds each name to
    it in the global ledger, in one Ledger commit whose author is the signer. It then writes the row into the file
    `--in` names, the first of `files` when it is absent.
  - **Before any number is allocated**, `mint` refuses, in this order: a name breaking the grammar
    (`E-NAME-SHAPE`) or given twice (`E-NAME-DUPLICATE`); a name colliding with a name the Ledger binds, in any
    state (`E-NAME-TAKEN`); a name the working tree would refuse once declared (`E-NAME-DUPLICATE`: another row's
    name, a Registry's title, a local term). The Ledger comes first because it is the authority, and the tree check
    catches what no Ledger row holds yet: a row written by hand and not bound, whose `next:` is `adopt`, and, until
    registries are entries (section 2.6), a Registry's title.
  - **A refusal of a name an act would bind is located at that name**, `<registry key>#<name>` as given, whether
    the act is `mint`, `adopt` or `retire --name --by` (section 2.4), and its message names what the name collides
    with and where: the other row's path and line, the Registry's key, or the local term's file. A refusal of a row
    as a whole (`adopt`'s, below) is located at the row. **Why**: the name is what the signer gave and what he
    changes, and `E-NAME-TAKEN` collides with a Ledger row, which has no line, so one location serves every refusal
    of one name. The colliding row is evidence, and `check` reports a tree's own defects at their rows. **What
    breaks if it is located at the colliding row**: the refusals of one name would follow two location rules, and a
    reader or a tool that opens a refusal's location would land on a row the act never touched, where `check`
    reports another finding for another defect.
  - **`--provisional` is refused** on the Global registry (`E-CLI-USAGE`). A provisional number defers the
    compare-and-swap to `sync`, after the writer has used the name, and the collision this Ledger exists to catch
    at declaration time (B1) would then surface after the fact. *Replaced* by ADR-34.2.9: it drafts the name, its
    declaring row and a `draft` line, and `tessr sync` binds it.
  - **`tessr adopt <file>#<name>`** binds a row written by hand. `<name>` is any one of the row's names, bound or
    not, and names the row: in a tree that check accepts, one name is in one row. The act binds every name of that
    row that no Ledger row binds, to the Entry the row's other names are bound to, or to the next number when none
    is, in one Ledger commit per row, previewed and signed as a mint is. So an alias added to an existing row is
    bound by naming the row by its old name (`#Gate` binds the new `Gates`) or by the alias itself. The row is the
    unit, not the name, because a row is one Entry: binding one of its new names and leaving another unbound would
    leave the row `E-NAME-UNREGISTERED`, and the preview lists every name it binds.
  - **`tessr adopt <declaring file>` adopts every row of it that holds an unbound name** (from a usage audit of UG-14.1): the acts `tessr adopt <file>#<name>` would make for each such row, in file order, one
    Ledger commit per row, previewed together. Every refusal any row would draw is found before the first commit, and
    then nothing is written, so a file is adopted whole or not at all. A file whose rows are all bound is
    `E-ADOPT-KNOWN`. The whole-file form was read as a candidate document of a Registry's storage, which a declaring
    file is not, and refused `E-ADOPT-OUTSIDE` `outside every registry`, while `check` named the per-row form. **What breaks if this is wrong:**
    refused, a glossary of fifty rows is fifty commands, each named by `check`, and the refusal says the Global
    registry's own declaring file is outside every Registry; accepted, one command binds every name of the file for
    ever, which its preview, the same as fifty `--plan` previews, shows before the first commit.
  - **`adopt` binds only a row the tree would accept once bound.** A binding is permanent (section 2.4), so it is
    never taken from a declaration the tree refuses. Beside the refusals `mint` makes for the names it binds, it
    refuses a row holding a released name (`E-NAME-RELEASED`), whether or not the release is in effect in the
    working tree (section 2.4), since a binding outlives the window in which it is not; a row holding names the
    Ledger binds to two entries; and a row holding a name of an Entry that another row also declares
    (`E-NAME-DUPLICATE` both). These conditions
    are read from the rows, never from which row the tree's check would report, since that check reports the
    second row in path and line order, which may be the other one. **What breaks without it**: a row added by hand
    beside an Entry's row, holding one of that Entry's names and a new one, binds the new name to that Entry for
    ever, and the tree that made the binding is then refused.
  - **One row declares one Entry.** A row holding names the Ledger binds to two entries is refused
    `E-NAME-DUPLICATE` at that row: it is the converse of "one Entry has one row", and binding through it could not
    say which Entry its new names join.
  - The Ledger keeps a **names** record: one row per name ever bound, `<name>`, `<n>`, `<state>`, `<successor>`. Its
    states are `active`, `retired` and `released` (section 2.4).
- **The declarer sees what he signs.** The false matches that remain after the rules of section 2.3 are **per name,
  not per position**: `engine` (VS Code's engine) and `entry` (an ignore-list entry). The act that controls a homonym is
  the declaration, so the declaration shows its consequences. This is the precision control of the design (section 2.9).
  - **The preview.** `tessr mint <global> "<name>" --plan` and `tessr adopt <file>#<name> --plan` print, for each
    name to bind, every Citation it would make in the working tree, in `brief`'s coverage form: the count, the files,
    and at most 50 lines, `--json` listing every one. The lines touching a hyphen compound, and those at a sentence
    start or in a heading, are listed first, because a homonym sits there when it sits anywhere. Nothing is written.
  - **The preview is the name scan.** It is the scan `check` runs (section 2.8) over the working tree, with the
    names to bind added to the tree's name set: one function, never a second matcher. So it counts the citations in
    history (`citations.history`) too, since history holds name citations, listed and resolved (section 2.1).
    **What breaks if it is a second path**: the count a declarer signs and the edges `check` then holds can differ,
    and the signature states a number nobody can reproduce.
  - **One reading of the working tree for every name act.** `mint` of a name, `adopt` of a row or of a Registry,
    `retire --name`, the retirement of a Global entry holding active names and a release (section 2.4) each read the
    working tree once, under the configuration `check --tree worktree` selects (UGD-7.1): its refusals, the row it
    adopts, its preview and the counts its Ledger commit records come from that reading, and a plan names that
    configuration: the line `check --tree worktree` stamps, or, for `adopt .tessera/registries.toml`, the default
    branch's line naming what it reads as the working tree declares it (section 2.6). An unreadable configuration
    refuses the act with C1's errors. The Ledger and its numbers stay the Desired state's. The two configurations differ
    only while the working tree carries a bump, a relocation or a declaration, and the commit the act
    prepares is judged by the working tree's then. **What breaks if a name act read the Desired state's configuration**:
    its preview describes a check the commit never runs. A row "Journal" adopted beside a declaration that titles a
    Registry "Journal" is previewed as free and bound, while the commit's check refuses it `E-NAME-DUPLICATE`, and the
    count signed is not the count `check` then finds. **The cost**: while the working tree's `.tessera/` is unreadable,
    every name act is refused until it reads again.
  - **The record.** Without `--plan`, the same counts are printed and recorded in the binding's Ledger commit
    message, for example `bind "Engine" to TERM-10: 17 citations in 11 files at <coordinate>`. The signature then
    states what was signed, and a later reader can tell a deliberate homonym from an unseen one.
  - **The per-name opt-out** is not a matcher flag. A word too ambiguous to sign for stays a row of a File registry
    keyed by text (below), cited by its Address only, never an edge. The other choice is to declare only its unambiguous form ("Medium severity",
    not "Medium").
- **Collision.** Two names **collide** when their slugs are equal under the pinned slug and case-folding functions.
  Names of one Entry may collide with each other ("Acceptance criteria" and "Acceptance Criteria" are aliases); names
  of two entries may not. A collision is checked at three points:
  - **Bind time.** `mint`, `adopt` and `retire --name --by` (section 2.4) are refused `E-NAME-TAKEN`, naming the
    holder's Entry and the name's state, retired and released names included. A Ledger is a compare-and-swap, so two
    branches declaring "Engine" collide when the second binds, never after a merge. That is B1's property for names.
    **What the refusal tells the writer.** Beside the holder's Entry and the name's state, it says whether the
    default branch declares the name: whether the tree of the Desired state's commit, which every act already reads
    and stamps, holds a declaring row or a Registry with a name colliding with it. Its `next:` follows from the two:
    for a retired or released name, `declare another name: a retired or released name is never granted again`; for
    an active name the default branch declares, `cite <id> by its name, or declare another name`; for an active name
    it does not declare, bound on a branch that has not landed, `declare another name; for the same meaning, drop this
    declaration and cite <id> once the default branch declares it`. **Why the default branch, not the trees the
    writer holds**: a clone holds no defined set of trees (its branches, its remote-tracking refs, its other
    worktrees, a stash), and reading them would make a refusal depend on refs nothing stamps; and the act's own
    working tree declares the name, as the registry `diary` declares "Journal" in the clone that binds second, so
    "no tree he holds declares it" is false exactly where it is needed. The default branch is one commit, already
    read. **What breaks if it is wrong**: without the statement, the writer who lost a race to a branch not landed is
    told to cite an Entry that nothing he can read declares, `brief` answering pending; read from the writer's refs,
    two clones refused against one Ledger head print two different refusals.
  - **After a bind-time refusal**, the tree of the refused branch does not catch the collision, and the design
    accepts it. The refusal fetched the Ledger, so a row that branch wrote by hand holding the taken name then reads
    as the holder Entry's row, bound, and its tree is green: an Entry is bound by its names (below). No tree can tell
    the row a binding act wrote from a row written by hand with the same name: both are bytes; the act's blob is a
    witness that the meaning cell legitimately changes afterwards; and which clone bound the name is no property of
    the tree, so reading it would make a verdict depend on the clone that checks it. The two rows meet where the two
    branches meet: the branch that lands second has merged the default branch's latest commit, the condition every
    commit's verdict already carries (section 2.5), and its merged tree is refused `E-NAME-DUPLICATE` by its hook and
    its gate before it lands. So the default branch is never red. **Why that is acceptable**: the writer is told at
    the act, since `E-NAME-TAKEN` names the holder's Entry and its state and says whether the default branch
    declares the name, its `next:` to declare another name (above); the binding, the thing
    signed, never moves; and the one case that reaches the default branch, the binding branch never landing, leaves
    the hand-written row as the Entry's row there, the first meaning that branch ever holds for the Entry, reviewed
    in that commit's diff as every meaning cell is. The same holds for a Registry's title (section 2.6).
  - **In the tree.** Two rows, in any declaring files, holding colliding names of two entries, or names of one Entry,
    are refused `E-NAME-DUPLICATE` (C2, at the second row in path, then line order). A name declared twice is a
    global constant defined twice, and one Entry has one row.
  - **Against registries.** A Registry's name is refused the same way when it collides with a declared name.

  **Why case-folded collision, with case-sensitive matching.** "ubCode" and "UbCode" as two entries would each be
  matchable, but no reader could tell them apart.
- **No ignore list reaches a declaration.** The ignore list (UG-7.3) refuses every `E-NAME-*` code. Each judges a
  declaration, which is a signed act or a row its owner wrote, never a heuristic that can be wrong about it. And the
  matcher depends on them: an ignored `E-NAME-DUPLICATE` would give two entries one name, which rule N7's "ties
  cannot occur" excludes, and an ignored `E-NAME-UNREGISTERED` would let a name no one signed for make edges. A
  declaration is corrected in its row or by a Ledger act.
- **Nor does it reach a retired name's Citation.** `E-CITE-NAME-RETIRED` is refused `E-IGNORE-CODE` too. The text
  already holds the exact, local escape: a code span or a block quote says the word is not the Entry (section 2.1),
  and a released name is plain words everywhere (below). **What breaks otherwise**: an ignore entry would keep a
  withdrawn name making an edge to its Entry, the rot section 2.4's verdict exists to refuse, and would hide an
  incomplete rename behind a reviewed exception rather than in the line that writes it.
- **A Global entry is bound by its names, not by a key.** A name is bound to one Entry for ever (section 2.4), so a
  row that declares any name of an Entry, active or retired, is that Entry's row. In a Judged tree T, an Entry is
  **bound** where one row declares one of its names; **pending** where no version of a declaring file in T's history
  declared one (minted on another branch, not landed); **unbound** otherwise, an Entry to which no name is bound
  included (section 2.5), red as any unbound Entry (UG-9.1). The
  Ledger row's locator is kept as information, as a released row's is, and no resolution reads it. So a rename of the
  primary name moves no locator, and a branch that still declares the old name keeps the Entry bound.
- **A name's own states in T** follow the Entry rules (UG-2.1):
  - A name in a declaring row that no Ledger row binds is `E-NAME-UNREGISTERED` (C3): refused in `staged` and in a
    commit, allowed in `worktree` (drafting).
  - A name the Ledger binds `active` that T does not declare is **pending** when no version of a declaring file in
    T's history declared it, and `E-NAME-UNBOUND` (C2) otherwise. The act that removes a name is `retire --name`,
    never a deletion. Both states are read by the one pass over the declaring files' history that decides an Entry's
    pending state. When T declares no name of the Entry at all, the Entry is unbound too, `E-ENTRY-UNBOUND`, and
    each of these findings' `next:` names the Entry's retirement, `tessr retire <id>`, beside restoring its
    declaration: `retire --name` of an Entry's last active name is refused (section 2.4), so a `next:` naming it
    alone would lead to a refusal. A Registry's Entry whose key the judged configuration keeps is the exception, a
    retitle (section 2.6).
  - A declaring row that holds a `released` name the default branch's tree no longer declares is
    `E-NAME-RELEASED` (C2): that name is plain words now (section 2.4). Where the release is in effect, a released
    name binds the row to no Entry: a row's Entry is read from its active and retired names alone. So such a row
    whose one name is released is refused `E-NAME-RELEASED` and nothing else, never `E-NAME-DUPLICATE` beside its
    Entry's own row, and for its Entry's state it counts as no row. **What breaks otherwise**: a released name,
    returned to the language, would still tie a row to its old Entry, so writing the word in a hand-made row would
    raise a duplicate against an Entry it no longer names, or keep that Entry bound through a word nobody declares
    for it. A row holding a released name that the default branch's tree still declares is no finding: the release
    is not in effect in that tree yet, and the name is read there as a retired name the tree still declares
    (section 2.4, "When a release takes effect").
- **T's history is every commit reachable from T**, never its first-parent chain alone. The one history pass reads,
  for each declaring file, every version that a commit reachable from T holds, so the other side of a merge counts as
  much as its first parent. For a staged or working tree, the commits are those reachable from `HEAD` and, during a
  merge, from each `MERGE_HEAD`, so a tree judged during a merge gets the verdict of the merge commit it becomes
  (AC-243); the staged versions of the declaring files count too. The pass decides an Entry's and a name's pending
  state (above) and the retired names the matcher holds (section 2.4). A reading that follows one parent of a merge
  whose file equals that parent's, `git log`'s default history simplification, misses exactly the side this rule
  exists for.
  - **Why every ancestor.** A merge brings the history of all its parents. A branch made before "Gate" was minted
    that merges a default branch which minted, used, retired and then stopped declaring "Gate" never held "Gate" on
    its own first-parent chain, so a first-parent reading would leave `the Gate opens.` plain text there while the
    default branch refuses the same line. And this repository lands a branch by merging the default branch into it
    and pushing that merge as the default branch: the default branch's first-parent chain then runs through the
    branch, and its own commits since the fork leave that chain. Read on first parents, every name the default
    branch declared and retired in that window would leave its set at the landing, so a word it refused the day
    before would be plain text again with no Ledger act, and its verdict would depend on the order of a merge's
    parents.
  - **Why it composes.** What the pass yields is a set union: the names at a commit are its own versions' names
    joined with its parents', in any order, and the set only grows from a commit to its descendants. A first-parent
    reading is neither.
  - **What it costs.** On 2026-11-07, 879 commits were reachable and 635 of them first-parent. `git log` over
    `docs/lexicon.md` finds the same 12 versions either way, and over `.tessera/registries.toml` the same 30; over
    `docs/acceptance-criteria.md`, 151 against 136. Each walk took at most 0.01 s either way (three runs each,
    8 CPUs, one-minute load 7.3, the timer's resolution 0.01 s). A version only a side branch held costs one more blob
    read and parse. That the pass stays within the hook's fixed part (section 2.8) is inferred from these walks, not
    measured.
  - **What it changes for an active name.** A name the default branch declared and then dropped with no Ledger act
    is `E-NAME-UNBOUND` on a branch that merges it, as it is on the default branch, where a first-parent reading made
    it pending. A commit reaches that state only past its hook, and a branch that merges it then inherits the defect
    instead of hiding it.
- **The local-term alternative** is a File registry of table rows keyed by text (UG-12.1), whose rows are addressed by
  number and whose words in prose cite nothing. It is for a team's vocabulary that is not worth signing for, or whose
  words are too common to match safely. Moving such a row to the Global registry is a mint: a new number, the row
  retired `--by` the Global entry.

### 2.3. Matching

The rules, per markdown file in the name scope, with the regions section 2.1 leaves out removed, applied in this
order:

- **N1. Address tokens first.** The Address lexer of UG-8.1 runs first and claims the span of every token it
  recognises: every Citation, every zero-padded lookalike (reported or exempt, E1, E2), every Provisional id
  `<PREFIX>-draft-…`. No name match is taken inside a claimed span, so `AC-12` is one address Citation and never also
  a Citation of the name "AC".
- **N2. Whole word.** A name matches only where the code point before it and the code point after it are not word
  characters (`slug.word_character`: `_`, or a letter, mark or number of the pinned Unicode 15.0 table, never the
  interpreter's `\w`). An underscore that markdown reads as an emphasis mark is no word character there, as for an
  Address (ADR-7.2): `_Ledger_` and `__see the Ledger__` cite "Ledger", as `*Ledger*` does, and `my_Ledger_file`,
  `_Ledger_file` and a lone `_Ledger` cite nothing (AC-draft-32c1f8-10).
  - **Every reader of names follows it**: `brief` and its case variants, the counts of a mint, the editor, and `tessr
    fix name`, which rewrites the name and leaves the underscores. The Prompt hint already finds the name there.
  - **A name that holds such an underscore itself still matches.** `__init__`, declared so, is cited by `__init__` in
    prose, though markdown shows it bold: the marks end a word and are still characters of the text.
- **N3. Address-shaped residue.** A name match directly followed by `-` and an ASCII digit is no name Citation, even
  when N1 claimed no token there (`AC-0`, an undeclared prefix's `XY-3`). An Address never continues a word with
  `-<digit>`, so such a span is a mistyped Address, and calling it a name would hide the mistake.
- **N4. Paths.** A name match is no name Citation when the code point just before or just after it is `/` or `\`, or
  when it is followed by `.` and a word character. So `tests/engine/test_x.py`, `tools/ledger.py` and `compose.cpp`,
  written in prose outside code, cite nothing, while "Ledger." at the end of a sentence still matches, and so does a
  name holding a dot, such as "Node.js", since the rule reads only the code points outside the match. It is the
  analogue of the E1 exemption for addresses (UG-8.1, a path component), and reads no list of extensions. **The
  cost**: a prose "Engine/Door" is no Citation. The measurement counted 176 matches touching `/`, `\` or an extension in Tessera
  on 2026-11-06, not all of them false; in Tessera's sample, 10 of the 17 false
  matches were paths, file names or test ids.
- **N5. Case.** Code points are compared exactly, with no case folding and no normalisation. "ubCode" is an edge; "ubcode" and "Ubcode" are case variants, listed in `brief`'s coverage and never edges,
  unless the declaration lists them as aliases. A document in NFD does not match an NFC name, a stated limit; names
  are NFC by grammar.
- **N6. Spaces in multi-word names.** Each single space in a declared name matches one or more spaces or tabs, or
  one line ending with the spaces and tabs around it, inside one paragraph or table cell, never across a blank line
  or a block boundary. "Acceptance" ending one line and "criteria" opening the next is one Citation, located at its
  first code point. Markup inside a name breaks it: `**Acceptance** criteria` is no match, `**Acceptance
  criteria**` is one.
- **N7. Overlap: longest match first, scanning from the left.** At each position the scan takes the longest name
  that matches there, then resumes after it, so no match overlaps another. The measurement gave the class this removes: a
  name inside a longer declared name was false in every sampled case (`registry` inside "file registry", `entry`
  inside "entry shape", a product's name inside its versioned name), 166 such matches corpus-wide in Tessera.
  "Knowledge base" against "Knowledge graph" is decided by the text. Ties cannot occur: two names of equal length at
  one position are equal strings, and equal strings collide (section 2.2).
- **N8. Possessives and hyphens.** `'` (U+0027), `’` (U+2019), `-` and `.` are not word characters, so a name
  followed by them still ends a word: "ubCode's", "ubCode’s", "ubCode-based" and "Ledger." all match (N4 aside). No
  possessive rule is needed: the measurement's 49 sampled possessives all meant the Entry. A hyphen compound matches, and that
  is a homonym risk the declaration owns, not the matcher: Tessera's `per-clone` is a true use, and a compound
  can as well name something else. A plural does not match, because "Ledgers"
  continues the word; an alias declares it if it is wanted.

**Why the Address wins.** "AC" and `AC-12` do collide under whole-word matching: `slug.word_character` is false for
`-`, so "AC" inside `AC-12` is a whole word. The fix is precedence, not the definition of a word.

- **Not `-` as a word character for names.** That would cure "AC" in `AC-12`, but break "ubCode-based" and every
  hyphenated name ("Sphinx-Needs", "adr-tools") at its boundary.
- **Not `'` as a word character.** It must stay a boundary, so that "ubCode's" matches.
- **The Address first.** An Address is the older, stricter contract: a name that won would turn every `AC-12` into a
  registry Citation plus a dangling `-12`.

### 2.4. Identity, renaming and release

- **A name is never granted twice.** This is ADR-2's invariant moved to names. A name bound once to an Entry is bound
  to that Entry in the Ledger for ever, in every state, released included.
- **A name Citation's identity is that binding.** It is not "what the line meant when it was introduced" (UG-8.4):
  that question has one answer for every line, because the binding never moves. So **a name Citation needs no
  identity judge and no blame**. Its verdict is a lookup in the names record, which is what makes names affordable
  (section 2.8).
- **Verdicts.** These rows join UG-1.2's table, one verdict per Citation:

  | Condition | Verdict |
  |---|---|
  | the name is `active`, declared in the Judged tree | resolves |
  | the name is `retired` and the Judged tree still declares it | resolves: a tombstone the tree still holds declares (RUL-69) |
  | the name is `retired` and the Judged tree no longer declares it | `staged` or commit: `E-CITE-NAME-RETIRED`, naming the successor when one is recorded, `next: tessr fix name --plan`; `worktree`: resolves (drafting) |
  | the Judged tree declares the name and no Ledger row binds it | no Citation: the match takes its span (N7) and cites no Entry; the one finding is its declaring row's `E-NAME-UNREGISTERED` (section 2.2), and `brief` of the name answers `E-ENTRY-UNREGISTERED` |
  | the name is `released`, and the Judged tree and the default branch's tree both declare it | resolves: the release is not in effect in that tree yet, and the name reads as a retired name the tree still declares (below) |
  | the name is `released`, the Judged tree declares it and the default branch's tree does not | no Citation: plain words, or the next shorter name at that position (N7); the one finding is its declaring row's `E-NAME-RELEASED` (section 2.2) |
  | the name is `released` and the Judged tree does not declare it | no Citation: plain words, or the next shorter name at that position (N7) |

  **The default branch's tree** is the tree of the Desired state's commit, which every `check` already reads and
  stamps on its configuration line (`configuration: default branch at <commit>`, ADR-1); it declares a name when a
  row of the Desired state's declaring files, or a Registry of the Desired state, holds it exactly.

  **The names the matcher holds for a tree T** are the names T's declaring files declare in a form the grammar
  admits, bound or not, the names of T's registries (section 2.6), and the Ledger's retired names that T does not
  declare but that a version of a declaring file in T's history declared, read by the one history pass that decides
  pending (section 2.2). A name declared on another, unmerged branch, a retired name T's history never
  declared, and a released name, are plain text in T, save a released name that T and the default branch's tree
  both declare, a release not yet in effect in T (below), which T holds as a retired name it declares.
  - **Why a retired name is matched only where T's history declared it.** A tree whose history never held the
    name never used it as vocabulary: a branch made before the name was minted, or any older commit, writes those
    words as plain words, as it writes an active name minted elsewhere (pending, section 2.2). **What breaks
    otherwise**: retiring a name, a Ledger act, turns red every such tree whose prose happens to hold the words,
    `check --tree <old commit>` changes its verdict whenever the Ledger retires a name, and a branch is refused for
    a word it wrote before anyone declared it. Once the branch merges a commit whose history declared the name, the
    name is in its set, and writing it is refused as on the default branch.
  - **Why a name no Ledger row binds is matched and cites nothing.** It cites nothing because no one signed for it:
    an edge from it is what refusing `E-NAME-UNREGISTERED` to the ignore list exists to prevent (section 2.2). It is
    matched because otherwise a shorter declared name inside it would cite, and its binding would then remove those
    citations, which its preview never lists: the preview lists what the binding adds, and with the unbound name
    already matched the binding adds exactly those and removes none. Its prose matches give no finding of their
    own: the defect is the row, refused once at the row in a staged tree and a commit, and drafting in the working
    tree.
- **A Ledger act never turns a green tree red, a release aside, and only in a tree that declares the released name
  while the default branch's tree no longer does.** Retiring a name refuses its citations only in a tree that has
  stopped declaring it, and whose history declared it (above). The commit that removes the old name from its row
  carries the `fix name` that fixes the prose; a branch that still declares the old name stays green until it merges
  the rename. This is where names differ from addresses on purpose: a Citation of a retired Address resolves
  (UG-1.2), because an Address points at a historical document, while a written name is vocabulary in present use,
  and writing one the project withdrew is the rot this check exists to refuse, once the tree that withdrew it is the
  one judged.
- **Renaming retires the name, never the Entry.** The Entry and its number survive, and every address
  Citation of it is unchanged. `tessr retire <address> [--by <address>]` (UG-9.3) keeps its meaning: it retires the
  Entry with all its names, and it is the act for a **change of meaning**.
  - `tessr retire --name "<name>" [--by "<name>" | --release] [--plan]` retires one name.
  - `--by` names the successor, an active name, or a name no Ledger row binds, which is then bound to the retired
    name's Entry in the same Ledger commit (a rename is one act). The successor is recorded once, by the act that
    retires the name, and never changed (ADR-5.2); a name already retired never gains one later, since
    `fix name "<old>" "<new>"` rewrites its citations without one.
  - An Entry always keeps one active name: retiring its last active name with no `--by` of the same Entry is refused
    `E-RETIRE-NAME`, `next:` retire the Entry.
  - **The refusals**, in this order, each before anything is written:
    1. `--by` equal to `<name>`, or `--by` beside `--release`: `E-CLI-USAGE`. A name never succeeds itself, and a
       release names no successor: a released span is never rewritten, so a successor bound in the same act could
       never receive the old prose (`fix name` rewrites a retired name, never a released one). A rename whose old
       name is then released is two acts, `retire --name "<name>" --by "<new name>"`, then, once the working tree
       declares only the new name, `retire --name "<name>" --release`, both before the one commit that lands
       them.
    2. `<name>` that no Ledger row binds, compared exactly: `E-RETIRE-STATE`, naming the bound name whose slug
       equals its own when there is one; `<name>` retired, without `--release` or with `--by`, or `<name>`
       released: `E-RETIRE-STATE`, naming its state and its successor. A retired name never gains a successor, and
       a released one has no state left to change.
    3. The Entry left with no active name, read on the Ledger alone: `<name>` is its one active name, and `--by` is
       absent or names neither another active name of the Entry nor a name no Ledger row binds: `E-RETIRE-NAME`.
       So `retire --name "Registry" --by "Ledger"`, "Ledger" being another Entry's, is `E-RETIRE-NAME` before it
       could be `E-NAME-TAKEN`.
    4. A `--by` the act would bind, refused as `mint` refuses the name it binds, by the same codes, in the same
       order and at the same location, `<registry key>#<new name>` (section 2.2): `E-NAME-SHAPE`; `E-NAME-TAKEN`,
       colliding with any name the Ledger binds other than an active name of the same Entry, so a retired or
       released name of the same Entry is never granted again; `E-NAME-DUPLICATE`, colliding in the working tree
       with another row's name, a Registry's title or a local term. Binding the successor is a mint of that name
       onto an existing number, and it is guarded as one.
    5. `--release` while the working tree declares `<name>`: `E-RETIRE-RELEASE` (below), located at
       `<registry key>#<name>` and naming the declaring row's path and line. It comes last: the refusals above say
       whether the act can be done at all, this one whether the tree it is done for is ready.
  - **The preview.** `--plan` prints, in the preview form of section 2.2 and from the same scan, the retired name's
    citations in the working tree, every line a tree that stops declaring it refuses, and, when `--by` binds a new
    name, that name's citations, as `mint --plan` prints them; a `--by` that is already an active name of the Entry
    lists none, since nothing about its citations changes. The scan holds both names in its name set, whether or not
    the working tree still declares them. It writes nothing. Without `--plan`, the same preview is printed before the
    act.
  - **The record.** Every Ledger commit that changes the names record is a signed act, its author the signer
    (UGD-17's exception for a binding): a mint, an adoption, `retire --name` with or without `--by`, the retirement
    of a Global entry, and a release. Its `op` lines are `<verb> <n> <name>`, the name running to the end of the
    line, so no reader of `retire <n> <reason>` lines, which carry a number, ever meets a name:
    - `retire --name`: `retire-name <n> <name>`, then `bind <n> <new name>` when `--by` binds one. Its message is
      `Retire "<name>" of <id>`, or `Retire "<name>" of <id>, succeeded by "<successor>"`; a blank line;
      `retire "<name>": <k> citations in <m> files at <coordinate>`; and, for a bound successor,
      `bind "<new name>" to <id>: <k> citations in <m> files at <coordinate>`: the counts the preview printed. The
      successor stands in the names record's `<successor>` field.
    - The retirement of a Global entry (below): `retire <n>[ <reason>]`, one `retire-name <n> <name>` line per
      active name in the names record's order, then `supersede <n> <address>` when `--by` is given. Its message is
      `Retire <id>`, a blank line, and one `retire "<name>": …` line per name.
    - A release: `release-name <n> <name>`, its message `Release "<name>" of <id>`, a blank line, and
      `release "<name>": <k> citations in <m> files at <coordinate>`. A release in the act that retires the name
      (`--release` on an active name) is one Ledger commit: `retire-name <n> <name>`, then
      `release-name <n> <name>`; its message is the retirement's, with the `release "<name>": …` line appended.
    - The retirement of a Global entry with `--release` (below): the retirement's lines, then one
      `release-name <n> <name>` line per name it releases, in the names record's order; its message is the
      retirement's, with one `release "<name>": …` line per released name appended. On an Entry already retired,
      the `release-name` lines alone, its message `Release <id>`, a blank line, and the `release` lines; no commit
      holds `supersede` and `release-name` lines without the retirement's, since a first successor and a release of
      an Entry already retired are two acts (below).
  - **A Global entry retired by its Address.** `tessr retire <PREFIX>-<n> [--by <address>] [--reason <text>]
    [--release [--plan]]` retires the Entry and every active name of it, in one signed Ledger commit. `--by` is part
    of the contract, as UG-9.3 states it for every Entry: the successor, an Address of any declared Registry, the
    Global registry's included, is recorded in the global ledger's `superseded` file, and every read that meets the
    retired Entry follows the chain (`resolve`, `brief`, a suggestion, the Prompt hint), a global hop titled by its
    primary name as the Judged tree declares it, or with no title when the tree declares none of its names. It is how
    two entries that mean one thing become one (section 2.7). A name retired with its Entry has no name successor: its
    `E-CITE-NAME-RETIRED` names the Entry's chain, and its `next:` is `tessr fix name "<name>" "<new name>" --plan`,
    `<new name>` the primary name of the chain's last hop when that hop is an active Global entry, and otherwise to
    rewrite or quote the line. **What breaks if it is refused**: the one act this record gives for merging two entries
    of one meaning, and for moving a local term to the Global registry by a successor, would exist only for registries
    that are not the global one, and a reader meeting a retired Global entry could not be told where its meaning
    went.
  - **An Entry decommissioned in one act: `tessr retire <PREFIX>-<n> --release`.** The same signed Ledger commit also
    releases every name the Ledger binds to the Entry and has not released: the active names it retires and the
    names retired before. On an Entry already retired it releases those names alone, as `--by` records a first
    successor on an Entry already retired (UG-9.3); with no name left to release it is refused `E-RETIRE-STATE`.
    On an Entry already retired, `--by` beside `--release` is refused `E-CLI-USAGE` before anything is written,
    after the refusals of the arguments' shape and before every refusal that reads a successor or a name: a first
    successor (`Supersede <id>`) and the release of the names (`Release <id>`) are two acts, two Ledger commits, in
    either order, the state between them one the Ledger already admits (a retired Entry with a successor and names
    not released, or with its names released and no successor). On an active Entry `--by` beside `--release` is one
    act, since the retirement records its successor in its own commit. **What breaks if it were accepted**: the
    Ledger would hold for ever a commit of a third shape, `supersede` and `release-name` lines with no retirement,
    under a message neither `Supersede <id>` nor `Release <id>` describes, which every reader of the record must then
    read, to spare one commit on a path that is taken once per Entry at most. **What the refusal costs**: that
    second commit; and it can be relaxed later without changing any record, while an accepted form withdrawn later
    would leave commits of a shape no act produces any more.
    It is guarded as the release of each of those names: after the retirement's own refusals, `E-RETIRE-RELEASE`
    while the working tree declares any of them, naming the first in the names record's order and its row (below).
    `--plan` beside `--release` prints one release plan per name, in the names record's order, and
    writes nothing; without it, the same plans are printed before the act. The plans come from two name scans of
    the working tree, with all those names and without all of them, so a span of one never falls back onto another
    released by the same act. `--release` beside an id of another Registry is `E-CLI-USAGE`: a release returns names
    to the language, and a number is released only by the red button (UG-18). **What breaks without it**: an Entry
    with one active name cannot start with `retire --name` (`E-RETIRE-NAME`, above), so decommissioning it takes
    the Entry's retirement, then one release per name, `k + 1` signed Ledger commits for `k` names; and each
    release's plan, computed with the others' names still matched, lists as a Citation of another of them a span
    that, once they are all released, is plain words.
  - **What breaks if this is wrong**: a name could be swapped under a fixed number while the meaning drifts, with no
    act marking the drift. The guard is that a change of meaning has its own act, `retire <address>`, and a rename
    of a name leaves the meaning cell where a reviewer reads it.
- **A retired name returns to plain words only by an explicit release.** `--release`, on a name being
  retired or already retired, records its state `released` in one Ledger commit. **The release lands in the commit
  that removes the name**: the act is done in the clone that removes every declaring row of the name, after the
  removal is written and before it is committed, and that commit's own check reads the name as released.
  - With `--plan`, it lists every Citation of the name in the working tree and what each becomes, and writes
    nothing. A released name leaves the name set, so where it matched, rule N7 takes the next shorter name at that
    position: a Citation becomes plain words, or a Citation of that shorter name, listed with the Entry it cites
    and its verdict in a staged tree. The plan is the difference of two name scans of the working tree, with the
    name and without it: one function, never a second matcher (section 2.2). When a successor is recorded, the
    plan's `next:` names `tessr fix name --plan` first, since a released span is no longer matched and no longer
    rewritten.
  - **Which tree the act reads: the working tree.** The release is refused `E-RETIRE-RELEASE` while the working tree
    declares the name: a row of a declaring file holding it, or a Registry holding it among its names, under the
    configuration `check --tree worktree` selects (UGD-7.1), as `adopt .tessera/registries.toml` reads it (section
    2.6) and as a declaration is read "as the working tree declares it". The plan is computed from
    that tree under that same configuration, and the commit is cut from it: the guard, the plan, a decommission's
    previews of the names it retires, and each line's verdict in a staged tree are one reading of one tree, the
    configuration line the plan prints is the one `check --tree worktree` stamps, and only the names record is read
    from the Desired state's Ledger, which is one Ledger whatever configuration reads the tree. The two
    configurations differ only while the working tree carries a bump, a relocation or a declaration
    (UGD-7.1), and the removing commit's own check selects the working tree's then, as `check --tree staged` does for
    the tree the commit is cut from. **What breaks if the plan read the Desired state's configuration**: the plan
    describes a check that commit never runs. A Registry's name (section 2.6) is removed only by editing its
    Registry's `names`, a declaration: the guard would read the edit and the plan the configuration it replaces, so a
    span the commit's check gives to a shorter name the same declaration adds to a Registry is printed as plain
    words, the silent fallback section 2.9 forbids; a line of a record a relocation moves is printed with a
    verdict the commit's check never gives. A release, unlike a confirmation (UGD-7.1), records no fact a
    configuration reads: the name's state is the same under every configuration, so the release follows the
    selection rather than being refused while the working tree carries one, and the message's counts are those of
    the stamped tree, which holds that configuration. **What breaks if it read the default branch's tree** (as first
    specified): a word is decommissioned in two landings, the removal first, whose own check refuses
    `E-CITE-NAME-RETIRED` at every line that still writes the word (for twelve words of this repository, about a
    hundred lines, most of them sentence starts, Entry titles among them), then the release, then the prose put back:
    the rewrite the release exists to spare is forced on its way. **What breaks if it read the staged tree**: one act
    would read two trees, since the successor's and the plan's scans read the working tree, and a removal written but
    not yet staged would be refused for nothing; the index would guarantee nothing more, since the next rule keeps
    every tree that still declares the name as it was. **What breaks if it read no tree**: a clone that removes
    nothing could record a release, its plan describing a tree nobody is building, and no commit would be bound to it.
  - **When a release takes effect: in a tree that does not declare the name, or that declares it where the default
    branch's tree no longer does.** The Ledger records the release at once; each tree reads it by what it and the
    default branch's tree declare (the verdicts above):
    - a tree that does not declare the name: the release is in effect; the name is plain words, matched by nothing,
      and N7 takes the next shorter name where it matched;
    - a tree that declares it while the default branch's tree declares it too: the release is not in effect there
      yet, and the name reads as a retired name the tree still declares: matched, its citations resolve (RUL-69),
      its row no finding. That is the default branch itself between the act and the landing of the commit that
      removes the name, and every branch made from it meanwhile;
    - a tree that declares it while the default branch's tree does not: the release is in effect; the row is refused
      `E-NAME-RELEASED` (section 2.2), its `next:` to merge the default branch, which removes it, and its prose falls
      back as the plan shows.

    So a tree's verdict is a function of the tree, the Ledger and the default branch's commit, each stamped on the
    output: two runs that print the same stamps print the same verdict. **What breaks if a release were in effect in
    every tree at once** (the first specification's reading, with only the act's guard moved off the default branch,
    the act refused unless the removal is staged): between the act and the landing, `check --tree main` and the CI
    gate are red at the row, `E-NAME-RELEASED`, whose `next:`, "merge the default branch", cannot be satisfied, and
    every branch made from it is red with it; a commit that never lands leaves the default branch red for ever, with
    no act to undo it. No guard on the act prevents that: a Ledger act and a commit are never one atomic step, so the
    window exists, and the reading must make it harmless.
  - **The commit that removes the name.** Decommissioning a word is: remove its declaring rows in the working tree;
    `tessr retire --name "<name>" --release`, or `tessr retire <PREFIX>-<n> --release` for an Entry and every name
    of it (above); commit; land. That commit's staged check, by the hook or by `tessr check --tree staged`, judges a
    tree that does not declare the name against a Ledger that records it released: the name is plain words, no
    finding and no Citation, and every line that writes it stays byte-unchanged, a sentence start, a heading and an
    Entry's title included. `--changed` changes nothing, since a changed declaring file rescans every in-scope file
    (section 2.8). Committed before the act, the same removal is refused at each such line `E-CITE-NAME-RETIRED`
    when the name is retired, and at its row `E-NAME-UNBOUND` when it is active; the act, then the commit, is the
    order. **What breaks if the removing commit read the name as retired**: `E-CITE-NAME-RETIRED` at every line,
    and the release could never reach the one commit it is for.
  - **If that commit never lands.** The default branch still declares the name, so nothing is red there or on any
    branch made from it: the name reads as before the release, a retired name a tree declares. The Ledger keeps it
    `released`, never bound again (`E-NAME-TAKEN`), and only `tessr ledger restore --name` withdraws a release
    (below); short of it, any later commit that removes the declaring rows completes it, with no further act. The
    default branch is never half-released: it either declares the name, read as before, or does not, read as
    released.
  - **Which trees a release changes, and the longest-match fallback.** A tree that declares the name while the
    default branch's tree does: none (above). A tree that does not declare it: where its history declared the
    name, its spans were refused `E-CITE-NAME-RETIRED` before the release (in a staged tree and a commit, never
    ignored, section 2.2) and become plain words or, by N7, a Citation of the next shorter name; in history they
    were listed, never a finding (section 2.1), and are listed as the shorter name's. The tree that matters is the
    removing commit, the one tree `check` then accepts that holds the released name's spans in prose: each falls
    back there, judged by that commit's own check after the release. A fallback onto a name that tree refuses (a
    shorter name retired and no longer declared) refuses that commit, never a landed tree; a fallback onto a name
    that resolves is a new Citation of another Entry, which the plan listed with its Entry and verdict before the
    signer signed (section 2.9). A tree that declares the name while the default branch's tree does not is the one
    tree a release reddens: at a row it holds and the default branch no longer does. **What breaks if this is
    wrong**: were the plan to say "plain words" where a shorter name takes the span, the signer would release a word
    whose prose silently starts citing another Entry, the per-name control of section 2.9 bypassed; and were a
    fallback able to reach a landed tree no check judged after the release, a release would turn a green tree red at
    a line no commit changed. Under this reading every fallback outside history happens in a tree that stops
    declaring the name, by a commit whose own check reads the release.
  - **The stated limit: the default branch is judged against itself.** A row declaring a released name, put back on
    the default branch by a commit no gate judged (a hook skipped and the CI gate bypassed), reads there as a
    release not in effect: its prose cites the retired Entry again, a resolving tombstone, and `check --tree main`
    reports nothing. Every gated path refuses it first: the hook and the CI gate judge the candidate against a
    default branch that no longer declares the name, `E-NAME-RELEASED`. Closing it inside `check` would take a
    Ledger record of the default branch's commit the release read, and a walk of the default branch's history from
    its tip to that commit for every check of a tree that declares the name: rejected (section 5).
  - A released name is matched by nothing where the release is in effect, and is never bound again
    (`E-NAME-TAKEN`, naming its state): the release returns the word to the language, not to the pool, so old prose
    never silently changes meaning. Granting it again would reach every older line that wrote it, by intent or by
    accident, and no rule could tell the two apart.
  - **Nothing frees a released name for another Entry, and only a restore returns a retired or a released name to
    active.** The Registry's red button, `tessr ledger reset` (UG-18), joins the histories of the Global
    registry by their names (ADR-34.2.4), and gives no name to another Entry.
  - **A name's retirement or release is undone only by `tessr ledger restore --name "<name>"`** (ADR-34.2.3), the
    proper verb RUL-180 named to allow a retired or released name again. It is a red button: its plan lists every
    line of the working tree that cites again, and it applies only with the plan's digest and the Global
    registry's key typed. It returns the name to the Entry it was always bound to, never to another, so the rule
    above holds for every other Entry, by one Ledger commit, signed, that records it.
    `tessr ledger restore <PREFIX>-<n>` returns a retired Global entry with each name its retirement retired.
  - Without a release, a retired name stays withdrawn: after "Engine" is renamed, writing a capitalised "Engine" is
    refused in a tree that no longer declares it.
- **`tessr fix name`** is the analogue of `tessr fix renumber` (UG-8.4):

  ```
  tessr fix name [--plan]
  tessr fix name "<old name>" "<new name>" [--plan]
  ```

  - **Without names**, it rewrites every Citation of a retired name the working tree does not declare (the
    citations a staged tree would refuse `E-CITE-NAME-RETIRED`) to its recorded successor.
  - **With names**, it rewrites every such Citation of `<old name>` to `<new name>`, which must be active.
  - **Exactly the matched span** is replaced; text around it is kept, so "Knowledge base's" becomes "Knowledge
    Base's". A span that held a line ending (N6) is written on one line.
  - **`--plan`** prints a unified diff (3 lines of context, files in path order) and writes nothing. Without it, the
    command writes exactly that diff.
  - **It never** commits, stages, touches a Ledger, or rewrites a record, a block quote, markdown code, a file read
    whole or an address Citation. Address citations of a retired Entry resolve to its tombstone (UG-1.2), and
    `fix` and `fix renumber` own them.
  - It is refused `E-READDRESS-SOURCE` when `<old name>` has no Citation to rewrite, and `E-READDRESS-TARGET` when
    `<new name>` is not active.
  - **`fix name` is the one writer of name rewrites; `tessr fix` writes none.** `tessr fix` judges the working tree
    alone (UG-8.4), where a retired name the tree no longer declares resolves (drafting), so
    `E-CITE-NAME-RETIRED` never stands there to be rewritten; in a staged tree or a commit, where it stands, its
    `next:` names `tessr fix name --plan`. And a `tessr fix` rewrite is one line, while a name's span may hold a
    line ending (N6). **What breaks if `tessr fix` wrote it too**: a second writer of the same rewrite, which
    would have to agree with `fix name` byte for byte on every span, on a tree where the finding it rewrites is
    never given.
- **What is never followed.** A plural, a case variant or an inflection of a retired name is plain text after the
  rename, and nothing refuses it. The matcher matches declared names only, retired ones included.

### 2.5. This repository: migration, prefix and wording

- **The prefix stays `TERM`.** The Global registry takes over `refs/tessera/alloc/lexicon` under its
  key `lexicon`. Every number kept its row at the conversion: `TERM-1` to `TERM-59` stayed allocated, `TERM-33` retired as it
  is. The words decommissioned on 2026-11-08 (section 1) left with their rows, their numbers retired; `tessr status
  lexicon` lists every retired number. Every
  existing `TERM-n` Citation is byte-unchanged: 247 tokens in 17 tracked files on 2026-11-07 (rough, `git grep`,
  markdown code and files read whole included). New projects default to `GLOBAL` (section 2.2).
- **The conversion, made once.** This repository's Lexicon became its Global registry in one commit that kept the
  Lexicon's key, prefix, Ledger and file, each row's names bound to the number its key already held, and each Registry
  given the next number in key order. The tool that made it, and every reader of a Lexicon, leave the build with
  `project.lexicon` (ADR-1.2, item 8): a project declares names through the Global registry alone, and a text-keyed
  File registry stays a File registry, its rows addressed by number. `TERM-33` stays retired with no row.
- **This repository declares the capitalised form only.** "Ledger" is declared, not "Ledger, ledger":
  "ledger" is a common word, and an alias for it would make every ordinary use an edge. The same holds for every
  name of the Lexicon: its primary name takes a capital first letter. A name its owner spells otherwise keeps the
  owner's spelling (ubCode, adr-tools, lychee), since that spelling is the name.

#### 2.5.1. The house wording rule

- **The rule.** In this repository's prose, a declared name is written with a capital first letter
  where it means the Tessera concept ("the Ledger records every number"), and the common word stays lowercase ("a
  ledger of costs"). The rule holds for every declared name, not for "Ledger" alone. A declared name
  written in its case is a Citation of its Entry (section 2.1), so each capital the rule writes is an edge, and each
  case below says which edge a form makes. This section states all of the
  cases, grouped by kind: an agent that writes or recases this repository's prose reads them here.
- **Its scope: Tessera's own documentation of itself.** Text that Tessera ships into other repositories stays plain
  English, and the rule never recases it:
  - the block `tessr setup agents` writes into a repository's `AGENTS.md` and `CLAUDE.md`, this repository's
    `AGENTS.md` included;
  - the plugin's skills, in `.claude/plugins/tessera/skills/`;
  - the skills in `.claude/skills/`, `tessera` and `tessera-map`, under MIT-0;
  - the editor READMEs, `editors/*/README.md`, which are marketplace pages.

  In another repository these names are not declared, so a capital there cites nothing and only reads as odd
  English: `Create an Entry with…`.
- **Where a name takes its capital.**
  - **A possessive**: "the Ledger's head", "the Entry's number". The possessive still means the concept.
  - **A compound that names a part or a property of the concept**: "the Ledger state", "the Tasks Ledger", "the
    Entry file", "the Registry name", "the Citation scope", "the Address scan". A word that is no declared name, on
    either side, does not stop the capital: "Ledger files", "a name Citation", "a history Citer". Nor does an
    adjective that only describes: "a local Knowledge base", "a local Lexicon row". A loose use stays lowercase: in
    "injecting registry text", the text comes from the registries and is no part of the concept.
  - **The Lexicon meaning its file**: "the Lexicon is 7 783 bytes". A Lexicon is kept in one file, so that file,
    `docs/lexicon.md` here, is the concept.
  - **Each declared name in a list of concepts**: "(Ledger, Desired state, coordinate…)" takes the capital on every
    name the list holds, and only on those.
  - **A sentence start, whatever the writer meant.** A capital there cites, so the name it cites must be one the
    sentence means. Where it is, the capital stays: "**Entry shapes, cite-from and links**". Where it is not, the
    sentence is reworded so that it no longer starts with that name: UG-8.2's `Rulings for the default form` became
    "The default form's edge cases".
- **Where a name stays lowercase.**
  - **A plural**: "entries", "ledgers", "entry shapes". A plural is no declared name, so a capital on it would cite
    nothing and only look like a Citation.
  - **A phrase that reads as a term but is not declared**, as a whole: "the global ledger", "a temporary entry". A
    capital on its last word would cite the shorter name for a thing no row declares. Outside the phrase, the same
    thing is the concept: "the Entry's number", after "a temporary entry". A phrase that the guide uses as a term is
    declared instead, as Global entry is (decided on 2026-11-30).
  - **Another tool's thing.** The capital means Tessera's concept. A word that names another product's equivalent
    stays lowercase, and so does a criterion applied across several tools:
    "Otherdoc has no ledger or counter", "Every other tool creates an entry offline". Tessera's own side of the same
    comparison keeps the capital: "a Provisional id merged", "an Address never rots". Writing `Ledger` for another
    tool's would attribute Tessera's concept to another tool, a claim a comparison must never make.
  - **An ordinary sense of the word.** The ones met so far: an item of the ignore list ("a stale ignore entry"),
    which the User guide and the manual call an item, as they call one of an outcome list, so that "entry" there has
    the one sense Entry declares; a TOML, JSON, manifest or table entry; git's "entry point", and an item of its list
    of commits to skip; a socket address; grammar rules ("rulings A1–A17"); the tasks of a thread pool or of a
    protocol; a package registry.
  - **A list of document kinds**, as a whole: "decision records, acceptance criteria, other rulings and
    baselines", and "the user guide" inside such a list. A list that capitalised one kind would cite it and not
    the others. Standing alone and meaning that Registry, "the User guide" takes its capital.
  - **A Registry's key used as a label**: "lexicon 30, measurements 4, rulings 0" in a table of counters. A key is
    written as declared, and a capital on it would cite the Registry's title instead.
- **A name is written whole.**
  - **The longest declared name wins**: "the Global registry", never `the global Registry`. A phrase
    declared whole is written in its declared case, and the shorter name inside it is not recased on its own. A
    declared name that ends in "registry" is written so: "a File registry `notes`", "a Temporary registry `tasks`".
  - **Emphasis covers the whole name**: "A **Temporary registry** holds entries", never
    `A **temporary** registry`. Emphasis that splits a name hides it from the matcher, and the line cites nothing.
  - **A hyphenated form stays lowercase**: "per-registry", "row-form", "single-entry", "user-guide". It is a
    modifier built from the word, not the concept named. Without the hyphen, the name takes its capital where it
    means the concept: "one Ledger per Registry".
- **Names next to names.**
  - **The head noun after a specific Registry's title or key stays lowercase.** When prose names one Registry, by
    its title, by its key, or by its key in a code span, the word "registry" next to it stays lowercase, before the
    key or after it: "the Tasks registry", "the acceptance registry", "the `audit` registry", "a directory registry
    `adr`", "under registry `reg`". The title keeps its own capital where it is a declared name, since a Registry's
    title is its primary name (section 2.6) and already cites the Registry meant; a capital head noun would add a
    second Citation, of the general concept. A key is no name, so "the acceptance registry" cites nothing, and the
    reader still knows which one is meant. The same holds where the name before it says which kind of Registry is
    meant: "a Lexicon registry". With no title or key beside it, the word keeps its capital: "a directory
    Registry". A Ledger is a part of a Registry, not a second name for it, so "the Tasks Ledger" keeps its capital.
  - **A declared name that modifies another declared name stays lowercase**, and the head keeps its capital: "an
    address Citation", a Citation of the address kind, never `an Address Citation`; "a registry Address", an Address
    of the registry kind. The plural is lowercase throughout: "address citations", "registry addresses". The thing
    meant is the head, and the modifier only says which kind; a capital on it would cite a second concept for that
    one thing. Three cases are not this one:
    - In "the Registry name", the head is no declared name, and the thing meant is a property of the Registry, so
      the name keeps its capital (the compound case above).
    - In "the Tasks Ledger", the title names one Registry, not a kind, so both keep their capitals.
    - Where the head is "registry" itself, the head-noun case above decides: "a Lexicon registry".
- **What is never recased, and what is a mention.**
  - **Never recased**: block quotes, which are another speaker's words and outside the name scope (section 2.1);
    code spans; link destinations; front matter; the Name and Aliases cells of a declaring row, which
    declare rather than cite (section 2.1); and a generated file, which a script must reproduce byte for byte, so
    its text is output and every word in it a mention, such as a scored `results.md` that opens with
    "Generated by `harness/score.py` from `raw/`; do not edit by hand". A generated file's wording changes only through the script
    that writes it. Headings are recased in a batch of their own, after every prose batch, and never during one.
  - **A mention of a spelling stays as written.** A sentence about the word itself, such as
    `"Ledger", not "Ledger, ledger"`, keeps each spelling as its writer typed it: recasing it would make the
    sentence false.
  - **A tool's own message, quoted in prose** between quotes or in italics, is the tool's words, and stays as the
    tool prints it.
  - **A quoted label stays as written**: the Prompt hint's class labels ("address, name, title, near"), and a
    measurement record's class label "means the entry", while that record's own prose about the concept takes the
    capital ("mean the Entry").
  - **A defined label keeps one spelling.** A criterion's or a label's defined name is written as it is defined,
    wherever it is written: "time to first entry", the name of a criterion a measurement applies to everything it
    measures, stays lowercase in every document, never `time to first Entry`. A second spelling would make
    one name two.
  - **The guide's own prose is recased, even where it describes generated text.** Its paraphrase of the block that
    `tessr setup agents` writes reads "an Entry file, or the Registry file", and its tables that describe each error
    code are its prose, not the message the tool prints. The block itself is shipped text and stays lowercase (the
    scope above), so the guide and the block differ in case by design: our documentation against their files.
- **A person applies the rule, never a tool.** A tool cannot tell the concept from the word, so a person judges every
  occurrence. The rewrite is its own piece of work and no part of the migration: the migration rewrites no prose, and
  a form not declared stays a word, listed by `brief` as a case variant. The rewrite goes batch by batch, and each
  batch is proved before it lands:
  - **Case only**: each file it touches, lowercased, is identical before and after;
  - **Every capital resolves**: `tessr check --tree staged` exits 0;
  - **The Founder reviews** its borderline cases, in both directions (a capital that could stay lowercase, a
    lowercase that could take the capital), and a random sample of 20 of its changes drawn with a stated seed, so
    that anyone can draw the same 20.
- **The cost before the rewrite, and what the rewrite changed, measured.** On 2026-11-06, in the 87 tracked markdown
  files outside that tree's `citations.exclude`, counting whole words outside markdown code and link destinations:
  "ledger" was written 730 times and "Ledger" 4; over the 42 terms whose headword was then lowercase and no
  product's name, the forms as written 8 487 times and the capitalised forms 156, a longer form counted once and
  never again as the shorter one inside it. The 91.5 % precision of section 1 was measured on the lowercase forms as
  written, so the capitalised forms' precision is not measured. Before the rewrite, the Global registry's count of
  name edges on this repository was therefore no measure of the design. The rewrite landed batch by batch on
  2026-11-08 and 2026-11-09; on 2026-11-09, `brief` lists 969 citers of Ledger and 951 of
  Entry.

### 2.6. Registries as entries

- **The Registry's names are the ones its `names` lists, and no other**. A Registry's `title` is a display string, as the Global registry's is. `names` declares the Registry's
  names, the first its primary name (`names = ["Acceptance criteria", "AC"]` on `acceptance`); a title is a name only
  when `names` lists it. A Registry whose `names` is absent or empty is no Entry of the Global registry: nothing
  binds it, and no word of the prose cites it. A key `description` is its meaning, and `brief` prints it as the
  node's text, located at its line in `.tessera/registries.toml`.
  - **Why**: a name cites its Entry wherever the prose writes it exactly, and a Registry's title is chosen to
    display, not to cite: "Tasks", "Decisions", "Risks" are the common words UG-12.3 warns against, written at every
    sentence start and in every `## Tasks` heading. Declaring `[global]` then turned every one of them into an edge
    the user never wrote. One explicit list makes every name a declaration someone made.
  - **What breaks if this is wrong.** Titles as names by default: declaring a Global registry silently creates
    edges in every heading and sentence that starts with a Registry's title, `brief` and agents read the Registry's
    meaning into them, and undoing it costs a retirement and a rewrite. A warning at creation instead: it ranks
    words, so it needs a notion of a common word, which depends on the language of the prose; and a title the user
    ignores the warning on is still bound for ever. Names only by `names`: a project that wants its titles as names
    writes them once, one line per Registry.
- **The Global registry's own title is not a name.** It is declared by `[global]`, not under `[registries]`, and
  stays a display string.
- **A title is printed as declared, never escaped.** A Registry's `title` and `names`, the Global registry's `title`
  and a shape section's `title` are display strings (UG-15.3): no control character, no line or paragraph separator,
  and no space separator or U+FEFF at either end. **Why**: `tessr status` and `brief` print a title as
  declared, so a tab or an edge space would misalign a column or end a line in a space, and an escape character would
  reach the reader's terminal as a command; escaping it on output instead would print a title other than the one
  declared.
- **The prefix is not a name** unless `names` lists it. When it does, N1 keeps `AC-12` an Address.
- **A title the configuration no longer lists is refused, with its way out.** In a repository whose global ledger
  binds a Registry's title, a configuration that does not list that title in `names` stops declaring a bound name:
  `E-NAME-UNBOUND`, located at the `title` line, its `next:` `list it in names to keep it (names = ["<title>"]), or
  retire it: tessr retire --name "<title>" --plan`. Listing it keeps the binding and its number, with no Ledger
  act. This repository's configuration lists each of its eight Registry titles in `names` (`TERM-60` to `TERM-67`), in
  the commit that ships the rule, so no binding and no verdict changes; whether to retire any of them is a later,
  separate decision.
- **A Registry's table is its Entry's declaration**, as a declaring row is a row's. Its `names` declare
  (section 2.1), and `E-NAME-SHAPE`, `E-NAME-DUPLICATE` and `E-NAME-UNREGISTERED` are located at the line of
  `.tessera/registries.toml` holding the name. A tree's registries are those of the configuration that judges it
  (UGD-7.1): its own during a declaration, the Desired state's otherwise. The Entry is bound,
  pending or unbound by section 2.2's rule, the one history pass reading every version of
  `.tessera/registries.toml` in T's history (section 2.2) for the `names` of its `[registries.<key>]`
  tables, and for a version's `title` only when the Global registry's Ledger binds that exact title to that
  Registry's Entry, as a title bound before this rule is, whatever the version's schema (a version that does not parse as TOML declares nothing; a shape's section `title` names no Registry).
  The Ledger row's locator is `.tessera/registries.toml#<key>`, kept as information as every global locator is
  (section 2.2), and its blob is the `names` line's. `resolve` and `list` locate the Entry at its `names` line, the
  primary name's line when the array spans several.
  The table is the Entry's node, so for `--changed` a Registry
  added, or its title or `names` changed, is a declaring row changed (section 2.8).
- **A `names` change is a rename** (section 2.4), judged, as a Registry's removal is, by its own configuration, with
  its Ledger act before it lands (below). A title change is a free edit of a display string.
- **A Registry's names are bound by a Ledger act before the configuration that declares them lands**, so that its
  commit is green before it lands, as after. Which act depends on one fact: whether the Desired state declares a
  Global registry, whose Ledger the act can write.
- **Where the Desired state declares the Global registry: `tessr adopt .tessera/registries.toml#<name> [--plan]`.**
  Its `--plan` names every Registry that has a title and no `names`, as a display string that binds nothing, so
  the user who wants a title as a name sees where to write it, and nothing is bound that no one listed.
  - `<name>`, any one of a Registry's names, bound or not, names the Registry, as `#<name>` names a declaring row;
    `.tessera/registries.toml` alone names every Registry. The act reads the registries of the configuration
    `tessr check --tree worktree` selects (UGD-7.1): during a declaration, the working tree's, named on its line
    (`configuration: default branch at <commit>, <key>… as the working tree declares it`, each key the declaration
    declares or edits), as `registry move` names the declaration it moves; otherwise the Desired state's. So the count its preview signs is the count `check` then finds in that
    commit (section 2.2).
  - It binds every name of the Registry that no Ledger row binds, to the Entry the Registry's other names are bound
    to; else, for a Registry the Desired state declares under the same key, to the Entry the Desired state's
    declaration of that Registry is bound to; else to the next number of the Global registry. The whole-file form
    takes the registries in key order. It writes one Ledger commit, signed and previewed as a row's adoption is
    (section 2.2): op `adopt <n>…` for the numbers it grants, then one `bind <n> <name>` line per name, and the
    preview's counts in its message. **Why a kept key keeps its Entry**: a Registry is its key, the key its own
    Ledger is named by (UGD-17), so a Registry the Desired state declares under that key is the same Registry
    whatever its names now say, and one Registry is one Entry, as one row is. **What breaks otherwise**: a Registry
    whose one name is its title, retitled, has no other name bound, so the act grants it a new number; the new
    title is then bound for ever to an Entry that is not the Registry's, the Registry's own Entry can only be
    retired, and every address Citation of it reads a retired Entry.
  - It refuses what a row's adoption refuses, by the same codes (`E-NAME-SHAPE`, `E-NAME-TAKEN`,
    `E-NAME-DUPLICATE`, `E-NAME-RELEASED`), and writes nothing; `E-ADOPT-MISSING` when the configuration it reads
    declares no Registry holding `<name>`; `E-ADOPT-KNOWN` when every name of the Registry is bound. The whole-file
    form writes no Ledger commit when no name is unbound. The commit hook never runs it: a binding is signed and
    previewed, for a Registry as for a row (UG-7.5 adopts only what `E-ENTRY-UNREGISTERED` reports).
  - **The declaring commit**, judged by its own configuration (UGD-7.1), then finds every name of the new Registry
    bound and declared: it resolves. Before the act, each unbound name is `E-NAME-UNREGISTERED` in a staged tree and
    a commit, at its line, its `next:` this act; the working tree drafts.
  - **The default branch does not change.** The act grants a number of the Global registry, which the Desired state
    declares, and creates no Ledger. The Entry is pending on the default branch, since no version of
    `.tessera/registries.toml` on its history declared the name, and pending is not red (UG-9.1). The new Registry's
    own Ledger is still created by convergence after the declaration lands. So UGD-7.1's rule holds, read for what
    it protects: nothing is allocated in a Registry the default branch does not declare, and no Ledger is created
    before its declaration lands.
  - **The collision is caught when the second branch binds.** Two branches declaring registries named "Journal":
    the second `adopt` is refused `E-NAME-TAKEN`, a compare-and-swap on the global ledger, never a red at the merge
    or a refusal at a convergence (B1).
  - **A declaration that never lands** leaves its Entry pending on the default branch, as an abandoned mint does,
    and its names bound (section 2.4). A later Registry or row holding one of them joins that Entry, and `adopt`
    binds nothing new.
  - **A Global registry whose Ledger is not started**: `adopt` is refused until it is (ADR-2.2), so the creation below
    binds the Desired state's registries before this act binds the new one. Until a clone writes that creation, a
    declaring tree is judged against its projection on that tree (UG-7.1), which binds the new Registry too; a creation
    written from the default branch before the declaration lands does not, and the next check after a fetch reports
    `E-NAME-UNREGISTERED`, its `next:` this act. That is the window UG-7.1 already accepts for an absent Ledger, whose
    projection can read green once where the Ledger, once written, disagrees.
- **Where the declaring commit declares the Global registry itself: its Ledger's creation binds every Registry.**
  The Desired state has no Global registry, so no Ledger exists to bind on before the commit lands, and none may be
  created before its declaration lands (UG-2.1, ADR-8.3).
  - **The creation.** The first Ledger commit of the Global registry binds every Registry the default branch's commit
    declares with a non-empty `names`, in key order, each to the next number from the counter (the prefix's floor,
    else 0): its `names` as written, in order. A Registry with no `names` gets no number. It is a function of that
    commit, as a directory Registry's first Ledger is of the files that commit holds (UG-2.1): its author is Tessera's
    fixed identity, its op `adopt <n>…` then one `bind <n> <name>` line per name, its message one `bind` line per name
    with the citations the name scan finds in that commit, `at <commit>`. Two clones creating it build the same
    object.
  - **It binds the declaring rows that commit holds** (RUL-174.2, RUL-178.1). After the registries, the
    creation binds every row the declaring files hold at that commit, in the order of `files`, then of the rows in
    each file, each row's names to the next number, as `tessr adopt <file>` would bind them one row after another:
    one `bind` line per name, the citations each makes counted `at <commit>`. A row the tree refuses, a name the
    grammar refuses or one colliding with another row's, a Registry's title or a local term, is not bound: it keeps
    its own finding, never `E-NAME-UNREGISTERED`, and is bound by `tessr adopt <file>#<name>` once corrected, while
    every other row is bound. A name's number is an internal handle (RUL-174.2), so numbering the rows in file
    order decides nothing a person reads; and adopting a project whose glossary already exists is the case this
    serves: its rows are the vocabulary the project already uses, and binding none would leave the adopted default
    branch red with one `E-NAME-UNREGISTERED` per row until fifty acts. Only the creation does this: a row added to a
    declaring file once the Global registry's Ledger exists is bound by an act, `mint` or `adopt`, as before, and so
    is every row of a declaring file added to `files` later.
  - **The window before the creation**. Until a clone writes the creation, a tree is judged
    against its projection on that tree, so a row a branch adds reads as bound there. If the branch lands after a
    convergence wrote the creation from an earlier default-branch commit, its rows are `E-NAME-UNREGISTERED` on the
    default branch until `tessr adopt <file>#<name>`, as a numbered file a branch adds is unregistered once its
    Registry's first adoption ran without it. Accepted, and narrowed: the window runs from the declaration's landing
    to the first convergence, which the `next:` lines of `tessr init` and `tessr setup declare` run at once; CI
    fetches the ledgers first and judges the branch against the written creation before it lands; and a command-line
    `check` whose verdict reads a row as bound only through the projection, a row the default branch's commit does not
    hold, fetches the ledgers once, as for a finding that names the refresh (UG-1.2), and judges again. The commit
    hook does not fetch for it, since a commit that passes never fetches (ADR-26.2.8), and adds no notice: it cannot
    know whether the creation exists, and a notice on every commit that adds a row in that window would be noise once it
    closes.
  - **Without a Ledger, a name's number is a count of the rows** (AC-draft-636865-1). It is the Ledger's only where
    nobody added, moved or removed a row, and nothing in the clone tells.
    - *Remote mode*: the absent Ledger is one that a fetch could bring (ADR-22.2.5). A read that needs a name's number
      fetches first, and offline it is refused `E-CHECK-LEDGER`. `tessr brief` of an Entry whose `--json` holds the
      number of a name it cites fetches too, and offline answers.
    - *A fetch answered without it, Local mode, or a declaration that has not landed* (ADR-1.2), a colleague's branch
      for instance: the read answers from the rows. Every answer that holds such a count lists the Registry in `--json`
      and through the MCP door under `missing`, `{"registry": "words", "landed": null, "commit": null}`, or under
      `missing_ledgers` in a hint, where `missing` names classes; an `unfetched` hint holds no count. An agent reads the
      JSON and not the notice, so **each object there that itself holds such a number adds `"uncertain"`**, the list of
      those numbers, `["WORD-1"]`, present only then. A command whose text prints such a number, and a `find --n` of
      that Registry that finds nothing, print on standard error, once:

      ```
      tessr: notice[ledger]: words: this clone holds no ledger of words: its numbers here only count the rows
        next: tessr explain E-ALLOC-ABSENT
      ```

      The `next:` is `tessr system fetch` where a fetch could bring the Ledger, and `if the declaration has landed:
      tessr system fetch; if not, land it` where the Default branch does not declare it. A text that prints no number
      prints no notice (RUL-174.2), save that of `brief`, `--short` too, when it is asked by a number; `find`,
      `resolve`, `tessr status <key>` and `adopt --plan` go on printing it. `tessr status <key>` lists none there, and
      reads `counter none (no ledger: its numbers here only count the rows)`. `brief`, `resolve`, `cites` and `citers`
      of a number that no row reaches are refused `E-CHECK-LEDGER`, never as one that was never allocated.
    - *Nothing else names a name for a number, nor a number for a name*, while the numbers are only counted: no finding,
      suggestion, link or completion, in any tree, by `check`, the hook, the hint or the editor. `E-CITE-NAME-NUMBER`
      then expects `the words you mean`, its `next:` `write the words you mean: a name is never cited by a number`, as
      for a number never granted. A hover of the number shows `**WORD-1**`, then `this clone holds no ledger of words,
      so it cannot say which name this number is`; its definition and its references are empty, and a prompt that writes
      it gets no item.
    - *Each refusal of the Global registry names both ways out*, the export's, the graph's and that of `check` included,
      and so does the CI warning (ADR-14.2). Where other registries lack their Ledger too, their refusals stay as they
      are and come first. Its `next:` is `with a network: tessr system fetch; if a fetch finds no ledger, whoever owns
      these numbers: tessr setup converge`, where the fetch of a read is followed by `&& ` and that read (ADR-22.2.5).
      For a declaration that has not landed, it begins `if the declaration has landed: tessr system fetch; if not, land
      it; `. In Local mode it is `if another clone holds the ledger, work there; if none does, whoever owns these
      numbers: tessr setup converge`. In a tree that drafts, which refuses that command (ADR-2.2), each ends `whoever
      owns these numbers validates the draft: tessr draft stop --plan` in its place. The CI warning reads a commit, and
      cannot know.
    - *A Ledger that does not hold a name of the file*, as one older than the file: nothing is fetched and no number is
      given, but a read asked for that name says so. A `find` that leaves out its row, which its words or its patterns
      match, and a `find --n` that finds nothing while such a row stands; `tessr status <key>` and the door's `list`,
      which leave it out. Their JSON holds `"unregistered"`, `{"registry": "words", "names": ["Reed"], "next": <the next
      below>}`, the primary names in the order of the rows, 20 at most and no more than the door's bound holds, then
      `"more"`, how many are left, present only then. Their text prints:

      ```
      tessr: notice[ledger]: words: this clone's ledger of words holds no number for "Reed", which docs/lexicon.md declares
        next: fetch the ledgers: tessr system fetch; if this notice stays: tessr adopt docs/lexicon.md --plan
      ```

      Several names read `"Reed", "Quill"`, three at most, then ` and <n> more`, with no comma before it. `brief` of the
      name is refused `E-ENTRY-UNREGISTERED`, `next: fetch the ledgers: tessr system fetch; if it is still refused:
      tessr adopt docs/lexicon.md#Reed --plan`. In Local mode each `next:` is the adoption alone. Looking for these rows
      never refuses a query: past `find`'s budget, `names` is `[]` and the notice reads `this clone's ledger of words
      does not hold every name that docs/lexicon.md declares, and this answer may leave one out`. A row that a `draft`
      line names is a draft, and is not told. The hint, `kinds` and the brief of an Entry that writes the name say
      nothing: none was asked for it.
    - *`tessr check`* fetches once where the Default branch declares the Global registry and its Ledger is absent
      (ADR-26.2.8): the files alone do not show a bound name that lost its row. Where that fetch fails, it judges, exits
      as its findings say, and prints `tessr: notice[ledger]: words: this clone holds no ledger of words: this answer
      reads the files alone, where a retired name reads as bound`, then `  next: tessr system fetch`. Once a fetch
      answered without the Ledger, and in Local mode, `--json` alone says it, under `missing`. A declaration that has
      not landed is not listed, so CI does not warn on the pull request that brings a glossary. A staged tree, judged by
      hand or in a hook, fetches as before (ADR-26.2.8) and prints no such notice; its `--json` holds `missing`. An
      object of `projected` holds `uncertain` as any other, on a branch too.
    - *`tessr system graph` and `tessr kb export`* are refused `E-CHECK-LEDGER` wherever they would only count, a view
      that shows no name included: a file outlives its notice.
    - *In a clone with no ref of the Default branch*, the tree's `[global]` counts as landed, so a read fetches.
    - **What breaks if this is wrong.** After a plain `git pull`, `tessr find` gives a name the number of another, exit
      0, with nothing said. **What it costs**: a project that declared names and never converged loses these reads
      offline, and its export and its graph everywhere, until its owner runs `tessr setup converge`. There each new
      engine fetches once, each `check`, `brief` or `resolve` of a name in a shell too, and the hint names no name
      before an engine's fetch. Whoever holds the Ledger pays nothing.
    - **Rejected**: telling from the history whether the names moved. A `git pull` that merges, once pushed, hides the
      declaration behind the second parent, and a clone that pulled before the numbers were started sees nothing move.
  - **The declaring commit signs these bindings** (ruled, RUL-146; for the rows, RUL-178.1). The creation's
    author is Tessera's fixed identity. The person who signs is the author of the commit that declared the registries,
    reviewed and judged by its own configuration (ADR-8.2), and the creation binds exactly what that commit declares,
    its counts recorded `at <commit>`: committing the declaration is the act. **Why**: declaring is an act the
    declarer signs, and a Ledger's first commit is a function of the default branch's commit, built byte for
    byte alike on every clone (UGD-17, UG-2.1). The declaring commit is the one act that is both made by a person and
    fixed before any clone converges, so it satisfies both rules; the creation's other possible signers each break one
    (section 5). **The cost**: these are the only bindings for which no Ledger commit names a person, and the preview
    (`adopt --plan`, below) is offered, never forced. The rows the creation binds take the same exception, on the same
    ground: committing the declaration, with the rows it holds, is the act (RUL-146), and the preview below lists
    them.
  - **The declaring commit** is judged with the Global registry as its initialisation (UG-7.1): the projection of
    that creation on the Judged tree, so its registries' names resolve and it is green before it lands. After it
    lands, the default branch is judged against the projection of its own commit until a convergence writes the
    Ledger, which is that projection byte for byte.
  - **The preview.** `tessr adopt .tessera/registries.toml --plan`, in that working tree, lists each binding the
    creation will make, marked `(at ledger creation)`, with every Citation each name makes, and writes nothing; `tessr
    adopt <declaring file> --plan` lists that file's rows the same way, and `tessr init --plan` and `tessr setup
    converge --plan` list every name the creation binds with its count of citations.
    Without `--plan` it is refused `E-MINT-REGISTRY` (the default branch declares no Global registry), its `next:` to
    land the declaration, after which the creation binds them.
  - **A Registry the creation cannot bind.** A title or name the grammar refuses, or one colliding with another
    Registry's, makes convergence refuse to create the Ledger, naming it (`E-NAME-SHAPE`, `E-NAME-DUPLICATE`), as a
    number stated twice does (`E-CONVERGE-DUPLICATE`). The projection then fails its condition, and `check` reports
    `E-CHECK-LEDGER`, exit 2, whose `found` names that refusal (UG-7.1). Such a Registry is retitled first, in an
    ordinary commit judged by the Desired state, which has no Global registry to judge the title by.
- **What breaks if this is wrong.**
  - **Names bound by `tessr setup converge` after the declaration lands**, as this record first said. The declaring
    commit holds names no Ledger row binds, so it is refused `E-NAME-UNREGISTERED` and can never land green. Forced
    through, the default branch is red from the merge to the next convergence, and a convergence that finds the
    title already bound by another branch's mint is refused `E-NAME-TAKEN`, and with it every side effect of the
    project (UG-15.1), until a configuration commit renames the Registry.
  - **A creation that binds no Registry.** No project holding a Registry could add the Global registry green: every
    Registry's title is `E-NAME-UNREGISTERED` in the declaring commit, and no act can bind it before a Ledger
    exists. Every project that has a Registry is such a project.
- **Editing or removing a Registry is judged by its own configuration, its Ledger act before it lands.** UGD-7.1
  judges every other configuration change by the configuration it replaces, which still declares the old names, so
  such a commit would pass whatever it does to them. So the declaration rule (ADR-8.2) widens. A tree whose
  configuration differs from the Desired state only by registries it adds, registries it removes (each its
  `[registries.<key>]` table, its `storage` table included), and the `title`, `names` and `description` of
  registries it keeps, and by the `[global]` table when the Desired state has none, is judged by C2 to C4 with its own
  configuration, in every project. Its stamp's configuration line names each part present,
  `configuration: <tree> (declares <key>…; edits <key>…; removes <key>…)`, and `--json`'s `configuration` gains
  `"edits"` and `"removes"` beside `"declares"`. Any other change alongside is refused `E-CHECK-DECLARE`, as before.
  **The parts compose**: a commit that adds `log` and retitles `dec` is one declaration, its stamp
  `(declares log; edits dec)`, and every act before it lands reads that one configuration, `adopt` for `log`'s names
  as `retire --name --by` for `dec`'s title. **Why**: each part's names are judged against the same Ledger whether
  the commit holds one part or three, so judging them together judges nothing less, and a limit would refuse a
  commit no defect is found in. **What breaks if a declaration had to be one part**: a title change would be a
  declaration alone and "another change" beside a new Registry, a verdict that depends on what else the commit
  holds; refused `E-CHECK-DECLARE`, the commit is split for no defect; judged by the configuration it replaces, its
  retitle passes unjudged, the defect this widening exists to remove.
  Where the Global registry is declared, each part has its act, before the commit lands, on a Ledger the Desired state
  declares:
  - **A title changed**: `tessr retire --name "<old>" --by "<new>"` (section 2.4), which binds the new title to the
    Registry's Entry and retires the old one. The default branch, still declaring the old title, reads it as a
    retired name it declares, which resolves, and the new one as pending. The commit, judged by its own
    configuration, finds the new title bound, and every prose Citation of the old one `E-CITE-NAME-RETIRED`, so it
    carries the `fix name` that rewrites them (section 2.4). Without the act, it is refused `E-NAME-UNREGISTERED`
    for the new title, `E-NAME-UNBOUND` for the old, and `E-ENTRY-UNBOUND` for the Entry when no other name of the
    Registry declares it, each `next:` naming this act, `tessr retire --name "<old>" --by "<new>" --plan`: `check`
    reads both titles from the two configurations' tables under the Registry's key. **What breaks otherwise**: the
    `next:` of an unregistered name is `adopt`, which binds the new title and records no successor, so `fix name`
    has nothing to rewrite the old title's citations to.
  - **An alias added to `names`**: `tessr adopt .tessera/registries.toml#<alias>`, which reads the commit's
    configuration and binds the alias to the Entry the Registry's other names are bound to, granting no number; the
    default branch reads the alias as pending. Without it, the commit is refused `E-NAME-UNREGISTERED`.
  - **An alias removed from `names`**: `tessr retire --name "<alias>"`; the commit rewrites or quotes the alias's
    citations. Without it, the commit is refused `E-NAME-UNBOUND`, since a name is removed by a Ledger act, never by
    deleting it (section 2.2).
  - **A description changed**: no act. It is the Entry's meaning, edited as a row's meaning cell is.
  - **A Registry removed**: `tessr retire <address>` of its Global entry, which retires the Entry with all its names
    (section 2.4), beside the retirement of every active Entry of the Registry itself, which a withdrawal already
    requires (UG-16.5). Judged by its own configuration, the commit no longer declares the Registry's prefix, so its
    ids are plain text, as they are once it lands (UG-16.5); its retired Global entry needs no declaration; and every
    prose Citation of its names is `E-CITE-NAME-RETIRED`, which the commit rewrites or quotes, unless the Entry is
    retired with `--release` (`tessr retire <address> --release`, run once the working tree no longer declares the
    Registry), whose names the commit then reads as plain words, its prose untouched. Without the retirement, it is
    refused `E-NAME-UNBOUND` for each active name and `E-ENTRY-UNBOUND` for the Entry, as a declaring row removed is,
    each `next:` naming `tessr retire <address>` of the Entry: it retires every name at once, where `retire --name` of
    the Entry's last active name is refused (section 2.4). In every project, `check` refuses, in C2, which judges
    every Ledger row's state, a tree that removes a Registry whose Ledger, as last fetched, still holds an active row:
    `E-CONVERGE-REMOVED` at `.tessera/registries.toml`, naming the row, as convergence would refuse it after the
    landing. A Registry declared again under its key resumes its Ledger (UG-16.5) but not its names: its retired title
    is never granted again (section 2.4), so it is declared under another title. A title retired without a release is
    returned to plain words later by `tessr retire --name "<title>" --release`, refused while the working tree
    declares it.
  - **What breaks if these commits are judged by the configuration they replace.** A retitle passes its hook and its
    gate, and the default branch is red after the merge: with `E-NAME-UNREGISTERED` for the new title, or, when the
    old title was retired first, with `E-CITE-NAME-RETIRED` at every line the commit did not rewrite, since nothing
    judged the commit against its new title. An added alias has no act that can run before the landing at all,
    since `adopt` would read a configuration that does not hold it. A removal passes while its Global entry is
    active, and the default branch is red with `E-NAME-UNBOUND`; and while its Ledger holds an active row, the next
    convergence is refused `E-CONVERGE-REMOVED`, and with it every side effect of the project (UG-15.1).

### 2.7. What it is not

- **Not stemming or lemmatisation.** "Ledgers" is not "Ledger"; aliases are the only variants.
- **Not case folding** for matching. Folding is used only for collision, and for `brief` and hint lookup.
- **Not fuzzy matching or edit distance.** "Did you mean" (UG-4.1) stays a suggestion, never a Citation.
- **Not a model.** No embedding, no NER, no classifier: an edge is a declared name's exact occurrence. The edges are
  a deterministic function of the tree, the Ledger heads and the configuration. The scan is keyed by content, and
  the word characters come from the pinned Unicode 15.0 table.
- **Not markup.** No `:term:` and no `[[…]]`: the text is not edited to cite. A link around a name changes nothing;
  its text still matches.
- **Not synonyms by meaning.** Two entries meaning one thing are two entries until one is retired `--by` the other.
- **Not in code.** Neither source code nor markdown code is read for names.

### 2.8. Cost

- **The name scan never parses markdown.** The Address scan already parses every markdown blob in the Citation
  scope, once, to find its code and its link destinations. That one parse also yields the name scope, and the name
  scan reads it from the Derived index. A scan that parsed the blob a second time spent 48.6 to 48.8 % of its time in
  that parse and missed both budgets of section 4.3 (measured 2026-11-06).
  - **The scope record.** Whenever a markdown blob is parsed, the parse writes the blob's **scope record** to the
    Derived index, under the build's directory (ADR-6.2). Its key is the blob, nothing else, because its value is a
    function of the blob's bytes alone. It holds:
    - the runs of lines outside the name scope: code blocks, HTML blocks and block quotes;
    - per line, the character ranges outside it: code spans and link destinations, the ranges the Address scan
      already leaves out;
    - the runs of lines that one paragraph or one heading holds, whose line endings N6 crosses (a table cell never
      spans a line);
    - per line, the underscores that are emphasis marks (N2);
    - the first body line, after the front matter.
  - **The claimed spans** of N1 come from the Address scan's record of the same blob and prefixes: its citations, its
    reported zero-padded lookalikes, and its exempt ones (E1, E2). The Address record holds the exempt lookalikes
    for this, beside the reported ones. The name scan never runs the Address lexer.
  - **Whoever parses writes it.** The Address scan writes the scope record each time it parses a markdown blob. A
    name scan that finds no scope record parses the blob once and writes it. That happens when the scope's form
    version changed or the record was lost. No request parses a blob twice. A blob whose scope is recorded is never
    parsed for names.
  - **A record of its own, not fields of the Address record.** The Address record is keyed by the prefixes and the
    slug policy, and the scope depends on neither. Every check reads the Address record, and only a names miss reads
    the scope. Stored inside the Address records, the scope would make them 3.4 times larger on this repository
    (102 723 bytes of canonical JSON growing by 243 205, rough, on 2026-11-06). It would also tie the name scope's form
    to the Address scan's version, so a change to either would invalidate both.
- **The names record** holds one markdown blob's name citations. Its key is the blob, the prefixes and the name
  set's digest, under the build's directory (ADR-6.2).
  The prefixes are in it because N1's claims depend on them, and a prefix is no name unless `names` lists it, so
  the digest does not carry them. A declaration change misses the names records alone, never an Address or scope
  record. One scan keyed by the name set for both kinds would re-parse and re-lex every file on each declaration
  change.
- **Matching.** One pass per file, over its in-scope text. The scope's out-of-scope lines read as empty, and only its
  paragraph and heading line endings can be crossed (N6). The names are compiled into one pattern, a **prefix tree**:
  each name's code points, with a space standing for N6's gap. At each node, the longer continuation is tried
  first, and N2, N3 and N4 are read at the match's two ends, so a match is N7's longest name. The code point before
  a match is read once per match the search finds, never as a lookbehind tried at every position of the text: it
  refuses every name at that position alike, so the next match the search finds after it is the one a lookbehind
  would have found. A match that overlaps a
  claimed span (N1) or an excluded range is refused as N2 to N4 refuse one. The next shorter name at that position is
  then tried, and it can only be one of the names that are prefixes of the refused match. The work at a position is
  bounded by the longest name that starts there, never by the number of names. The pattern is compiled by Python's
  standard `re` module, once per name set.
  - **Why a prefix tree.** A flat alternation of the names tries every name that shares a first code point, at each
    position, so its cost grows with the name set. On `docs/acceptance-criteria.md` (269 220 bytes) on 2026-11-06, the
    pattern's pass took 18.4 ms with this repository's 76 names, 144.2 ms with 500 synthetic names added and
    443.3 ms with 2 000. The prefix tree took 9.3, 11.9 and 12.1 ms. (Rough: a throwaway script in one process, best
    of 9, one-minute load 1.45.)
  - **Rough cost, with the scope given.** The throwaway matcher read the scope as the record holds it and covered the
    split into lines, the pass and the drops. Over that same file it took 17.1 ms, against 63.5 ms for that measured
    prototype's matcher on the same scope. Over the 91 in-scope markdown files (2 029 074 bytes) it took 0.112 s, or
    18.2 MB/s. Both are best of 9, in one process, on 2026-11-06, CPython 3.12.3, 8 CPUs available, one-minute load 1.19 to
    1.45. The two matchers' citations differ in three ways, and in no other: 31 matches across a line ending, which the
    prototype does not follow; 50 matches of names that hold a non-word character, such as "cite-from policy", which its
    word-run lookup cannot reach; and 8 shorter matches that a longer match across a line ending replaces (N7).
- **Judging.** One dictionary lookup per name Citation, and **no blame** (section 2.4). Blame dominates the commit
  hook's cold cost (UG-19.2); names add none.
- **Per commit (the hook, `--changed`).** `--changed` gives the full check's errors less the old ones
  (ADR-8.2), so it judges each Citation of a node the change edits. A Global entry's node is its declaring row, so for
  names the rule reads:
  - **No declaring row changed.** A name Citation's verdict depends on its name's state in the Ledger, on whether
    the Judged tree declares the name, and on where the Citation stands. A commit that changes no declaring row
    changes none of these outside the files it changes, so the hook matches names in the markdown files it judges
    whole, the changed ones and those that ADR-8.2 adds to them, and reads no other file's names record. Their scope
    records come from the Address scan's parse of the same blobs in the same request.
  - **A declaring row changed.** A row added, removed or edited changes its Global entry's node, as an edited section
    is a changed node of its Registry. The hook then judges, beside the changed files' name citations, every Citation of
    that Entry in any file, by name and by Address. It reads every in-scope markdown file's names record: a hit
    when the name set is unchanged (a meaning edited), the declaration change's rescan below when it changed.
    The citations of that Entry suffice, and the other files' citations of other entries need no judging: a row's
    edit moves another Entry's Citation only through rule N7, when a longer name of the edited Entry leaves the
    name set. Between two trees `check` accepts, a bound name leaves it only as an active name the tree stops
    declaring, which is refused `E-NAME-UNBOUND` at the row, in the changed file; a release removes one too, but
    that is a Ledger act, not a change of the tree. A retired name stays in the name set (section 2.4), so the
    rename this case exists for keeps its spans.
  - **What breaks without the second case.** The commit that completes a rename removes the retired name from its
    row and carries the `fix name` that fixes the prose (section 2.4). If that `fix name` missed one unchanged
    file, the full check refuses `E-CITE-NAME-RETIRED` there and the hook does not: the commit passes the hook and
    the default branch is red at the merge.
  - **The cost.** The hook pays a fixed part (the Global registry judged in the tree, and its name set) and a part
    linear in the bytes of in-scope markdown the commit changes. Several files changed in one commit pay the fixed
    part once. A commit that changes a declaring row also reads every file's names record, and pays the rescan
    when its name set changed.
  - **Why the budget is per changed byte.** In the 300 non-merge commits ending on 2026-11-06, 244 changed
    in-scope markdown. The bytes they changed had a median of 31 269, a 75th percentile of 244 479, a 90th of
    368 772 and a maximum of 1 122 422 (rough).
  - **No single file decides the cost.** The file changed most often is this repository's file of tasks (21 435 bytes, in 152 of
    the 200 first-parent commits ending on 2026-11-06). The largest is `docs/acceptance-criteria.md` (269 220 bytes, in 60
    of them).
  - **What a flat ceiling would cost.** It would hold either for a file chosen small enough, which hides the
    commits that cost most, or for every commit, which a scan linear in the bytes cannot promise. So the budget of
    section 4.3 is a fixed part plus a part per changed byte. It is judged on the median-size file and on the
    largest file.
  - **The expected cost** is inferred, not measured end to end. Take the prototype's hook series (2026-11-06): its fixed part is about 13.4 ms, and the engine's cost per byte is 1.23 times the in-process scan's.
    Apply both to the matcher above: about 13.4 ms plus 0.08 ms per 1 000 changed bytes. That is about 14 ms for a 7
    215-byte file and about 35 ms for a 269 220-byte one, before the changed file's scope record is written. The scan as
    built measured 14.5 ms and 38.3 ms on 2026-11-06, each within the budget of section 4.3.
- **A declaration change** misses every names record and scans every in-scope markdown file once. It reads their
  bytes in one batch and their scopes from the scope records, and parses nothing. Inferred from the rough cost above
  and the prototype's read time of 0.017 s, this repository's rescan runs at about 15 MB/s. That figure leaves out the
  records' reads and writes; the built rescan measured 9.61 MB/s on this repository on 2026-11-06.
- **`brief` and the doors.** *Cited by* grows: on 2026-11-09, `tessr brief --short Tessera` lists 415
  citers. Citers are deduplicated per citing node, and the MCP door's bounds (UG-6.4) cap the answer and state what
  they cut. `--short` counts.
- **What breaks if the cost is wrong.** A hook that grows with the name set, or that re-parses what the Address scan
  parsed, taxes every commit that touches a large document. On this repository, that is most of the commits that
  change a criterion or the User guide. A rescan that misses its rate turns a declaration, the act this record wants
  cheap, into a wait proportional to the corpus: at the prototype's 1.9 MB/s, a 190 MB corpus waits 100 s. The gate of
  section 4.3 measured both before the scan landed, on 2026-11-06: within budget.

### 2.9. No pass threshold: the declaration is the control

- **No threshold gates the matcher.** Declaring a global name is an act of the user, and the preview
  (section 2.2) shows him every Citation it makes before he signs; whether a name is worth its homonyms is his call,
  per name. The mechanism, exact names under rules N1 to N8, is decided.
- **What the measurement did.** The measurement of section 1 is descriptive. It shaped the case rule (N5), the overlap rule
  (N7), the path rule (N4), the scope and the preview:
  - **taken from it**: exact case, no folding; longest match first; no `.txt` or other file read whole; no path
    components; the declaration preview, aimed at the per-name homonyms that carry most of what remains;
  - **found not to be a problem**: sentence starts (0 false of 15 in Tessera's sample); possessives (0 false of 49);
    Address adjacency (no declared name was a prefix in Tessera);
  - **not shown**: precision under this record's rules (most of Tessera's sampled false matches fall in classes the
    rules exclude, so a precision under them is not a number until a run computes it); per-name precision (not
    estimable at n = 200); rater agreement (one rater).
- **A descriptive evaluation on a second corpus follows the build**: a report, not a gate. No result withdraws the
  edge rule, and a result that shows a rule defect leads to a redesign decided as any design change is. Because nothing
  is gated on it, re-using a corpus already read is no breach of the rule that a gate runs on fresh data, which governs
  gates.

### 2.10. A name is cited by its name, never by its number

*Built on 2026-11-19 (RUL-172.2; AC-432, AC-433).* A declared name is its own identity (RUL-172.1), and its number
lives in its Ledger alone, so a new Ledger numbers every name again (RUL-172.4): a document that writes a name's number
cites, after a clear or on a fresh repository, another name, and passes. Writing one is therefore a finding.

- **The finding.** Every Citation of the Global registry's prefix, or of one of its former prefixes, outside markdown
  code is refused `E-CITE-NAME-NUMBER`, exit 1, in every Judged tree, the working tree included, located at the
  whole token, segments included. It takes the place of every other verdict such a token had (`E-CITE-UNKNOWN`,
  `E-CITE-STALE` for a former prefix, a retired Entry's pass). Its message: `<token> is a number of the Global
  registry <key>; a name is cited by writing it, never by its number`; `expected` the name, `found` the token.
- **Its `next:` names the name:**
  - for a number the Ledger binds to an active Entry: `write the name <primary name> in its place`;
  - for a retired Entry whose Ledger names a successor: `write the name <successor's primary name> in its place`;
  - for a retired Entry with none, a released one, a number never granted, or one that this clone only counts (section
    2.6): `write the words you mean: a name is never cited by a number`.
- **`tessr fix` writes none of them.** A name in place of a number is a sentence's change, which a person or an
  agent makes (`see TERM-35` becomes `see Ledger`, and `(TERM-32)` is dropped where the name already stands beside
  it); a rewrite `fix` made would read wrongly as often as not.
- **Markdown code cites nothing**, as for every Citation (UG-8.1): a document that shows a number on purpose, an
  output quoted, an example, writes it in a code span or a code block, and no finding arises. A file other than
  markdown is read whole (UG-8.1), so a number in a comment is a finding as in prose.
- **History cites without a verdict** (RUL-168, RUL-169.7, ADR-7.2): a number written in a file `citations.history`
  lists is listed under `history` with its code and is never a finding, and in a debt file it is counted as debt,
  never blocking. A past kept where no list names it, such as this repository's rulings, writes a past number in a
  code span.
- **What reads a number.** A name's number is an internal handle (RUL-174.2, ruling RUL-172.3): its Ledger keeps
  it, JSON answers keep the `address` field of a Global entry, and a command takes it as its argument, as a program
  passes back what an answer gave it. No text a person reads shows it, and no file a person writes needs it:
  - the Prompt hint's note and notice give a Global entry's item as its primary name in double quotes, with no
    Address: `"Ledger" (name "ledger")`; its note's header says `read one with tessr brief <address or name>`;
  - `tessr brief` of a Global entry prints the primary name where a node line prints an Address, and its `cites`
    and `cited by` blocks name a Global entry by its primary name; a refusal's `did you mean:` suggests a Global
    entry as `tessr brief <primary name>`;
  - the language server offers no completion after the Global registry's prefix, and its hover card on a name
    Citation heads the card with the name;
  - a successor a reader is sent to is named by its primary name: the chain `resolve` and `brief` print for a retired
    Global entry, `(superseded by "Ledger", bound)`, the brief's `next: tessr brief Ledger`, and the successor that
    `E-CITE-NAME-RETIRED` names beside its `next: tessr fix name …`;
  - what reports the Ledger's state names the name too (decided, not built: RUL-174.2): `tessr status` of the Global
    registry, the located answer of `resolve`, the lines of `mint` and `retire`, and a finding that locates a Global
    entry, such as `E-ENTRY-UNBOUND`, write its primary name in double quotes where they wrote its Address; the
    Ledger's own commits keep the number, a record only the Ledger reads;
  - a view policy of the floor-2 export selects a Global entry by its name, and refuses its number (ADR-30.2.4).
- **A field's `cites` never lists the Global registry's key** (UG-14.1): `cites` judges addresses alone, and a name is
  cited by writing it, so the key would admit nothing but a number, which is refused anyway. A configuration listing
  it is refused `E-CONFIG-SCHEMA` at that `cites` key, its `next:` to remove it.
- **No Cite-from policy, as before** (section 2.2): a name cites from every place, and its number from none, a
  declaring row's meaning cell included.
- **No ignore entry.** `E-CITE-NAME-NUMBER` cannot be listed in `.tessera/ignore.toml` (`E-IGNORE-CODE`), as
  `E-CITE-NAME-RETIRED` cannot: the ignore list holds false positives by name (ADR-11), and a token of the Global
  registry's own prefix is never one. A number meant as text goes in a code span, and a file that writes another
  numbering under that prefix goes in `citations.exclude`.
- **On this repository, on 2026-11-18**, 37 Address citations of global entries stand outside markdown code: 10 in
  ADR-23, 8 in ADR-22, 5 in the rulings, 1 each in ADR-1, the acceptance criteria and `src/tessr/citations/brief.py`,
  and 11 in the private half's measurements and baseline. The build rewrites each, or writes it in a code span where
  it records the past, before the finding lands.
- **What breaks if this is wrong.** Without the finding, a number written today names another name after the next new
  Ledger, and every check passes; with an automatic rewrite, prose is changed where no one decided it.

## 3. Why

- **Edges without markup.** It is ADR-10.5's adoption argument ("markers reduce adoption") applied to terms: a team's
  jargon is already written, and declaring it once turns its prose into checked edges.
- **Case-sensitive matching keeps precision where folding loses it.** Folding matches every case variant, spellings no
  writer chose among them. Exact case also lets a writer choose, with one keystroke, whether a word is the term:
  the legal *defined term* convention ("the Agreement" against "an agreement"), made checkable. That is why the house
  wording rule capitalises the term and leaves the word alone, and why the common lowercase form is not declared.
- **The declaration is the precision lever, not the matcher.** After overlaps and mechanical text, the remaining
  false matches belong to a few names. A positional rule would cut true matches everywhere to remove them; the preview
  puts each homonym in front of the one person who decides whether to sign for it. So a threshold on the matcher
  would measure the wrong control.
- **A Ledger for names** gives names what numbers have: two branches cannot sign one name for two meanings (B1); a
  retired or released name is never re-granted, so old prose never silently changes meaning (ADR-2); identity needs
  no blame, which keeps the cost to a scan.
- **Renaming retires the name, not the Entry**, because a rename that retired the Entry would turn every address
  Citation of it into a Citation of a tombstone and split one unchanged meaning's history across two numbers.
- **A release is explicit** because a withdrawn name otherwise stays withdrawn for ever, and returning it to plain
  words drops edges: the plan lists them, and the person who signs sees them.
- **Quotations are out** because a quote is someone else's words, and because a writer needs one way to write the
  word and not the Entry.
- **The Address wins** because it is the older, stricter contract, and both alternatives break something (section
  2.3).
- **Refusing a retired name only where the tree stopped declaring it** keeps the invariant that a Ledger act alone
  never reddens a tree. The rename and its `fix name` land in one commit.
- **Markdown prose only**, because identifiers in source code outnumber the prose uses of the same words. An Address
  in code is a deliberate trace; a capitalised word in code is a type name.

## 4. Consequences

### 4.1. What changes

- **The rule in force on term edges** is this record's, stated where each record speaks of it: ADR-10.2 (a declared
  name is an edge, any other mention is not), ADR-10.4 (a term's citers are what its declaration signs for) and ADR-22.2
  (the Prompt hint's name class).
- **Extended, not contradicted**: ADR-1 (one configuration file: the declaring files are `[global]`'s `files`), ADR-2
  (a name is never granted twice), ADR-7 (one table, two kinds; the name scope), ADR-8.2 (adding the Global registry
  is a declaration, landed alone and judged by its own configuration).
- **The User guide** is written as built: UG-15.1 (schema 9, the `[global]` table, `names`,
  `description`), UG-15.1 and UG-2.1 (the Global registry's creation binds the registries), UG-2.1 (name states,
  `retire --name`), UG-12.1 (the Global registry, its declaration and its preview), UG-12.1 (the glossary, which the
  migration turns into a declaring file), UG-8.1, UGD-7.1 (the declaration of the Global registry and of a Registry
  beside it), UG-7.1 (the projection of that creation), UG-1.2 (codes and verdicts), UG-7.5 (a
  declaring row is a node), UG-7.3 (no `E-NAME-*` code is ignored), UG-4.1 to UGD-4, UG-5.1, UG-16.2 (the registries'
  `adopt`, `fix name`), UG-14.2 (an Address type may list the Global
  registry's key), UG-6.3.
- **New codes:** `E-NAME-SHAPE`, `E-NAME-DUPLICATE`, `E-NAME-UNBOUND`, `E-NAME-RELEASED` (C2);
  `E-NAME-UNREGISTERED` (C3); `E-CITE-NAME-RETIRED` (C4); `E-NAME-TAKEN` (bind time);
  `E-RETIRE-NAME`, `E-RETIRE-RELEASE`, `E-READDRESS-SOURCE` and `E-READDRESS-TARGET`.
- **A Registry title becomes an identity.** Retitling is a rename with a `fix name`. Declaring a Registry where the
  Global registry is declared takes a signed `adopt` before the declaration lands; editing a Registry's names takes
  `retire --name` or `adopt` before it lands, and removing one, the retirement of its Global entry (section 2.6).
- **UGD-7.1's declaration covers a Registry edited or removed**, in every project: such a commit is judged by its
  own configuration, and `check` reports `E-CONVERGE-REMOVED` before a removal lands, not convergence after it.
- **Every ADR's "Acceptance criteria" heading becomes a Citation** of the acceptance registry's Entry: on
  2026-11-06, 35 in 35 in-scope markdown files (rough), nearly all shape-required section headings. It is true and adds
  one edge per document. The measurement's heading stratum held 0 false of 3 in Tessera. Headings
  stay in scope.
- **A homonym name costs its declarer, not the matcher.** A declared `Where` would take every sentence-initial "Where".
  The preview shows that before the binding.
- **A quotation gives no edge**, a GitHub callout written as a block quote (`> [!NOTE]`) included.
- **Our prose is rewritten by hand** to the house wording rule (section 2.5.1), as its own piece of work.

### 4.2. Stated limits

- No plural, inflection or translation.
- No name ending in a non-word character ("C++").
- No match across markup inside a name.
- No match of an NFD spelling.
- No name in source code, in markdown code or in a block quote.
- No re-grant of a retired or released name: a reset joins the Global registry by its names (ADR-34.2.4).
  `tessr ledger restore` returns such a name to its own Entry (ADR-34.2.3); no name is ever granted to
  another Entry.
- No refusal, inside `check` of the default branch's own tree, of a released name that a commit no gate judged put
  back on it: the hook and the CI gate refuse it before it lands (section 2.4).

### 4.3. The gates

- **The name scan's cost, measured before it lands** (measure first), against a budget fixed here, on an
  idle desk, each run recorded with the desk, its load and the coordinate:
  - **the hook**: the pre-commit hook's `check --tree staged --changed` on this repository, one in-scope markdown
    file changed and no declaration changed. The name scan adds at most **20 ms plus 0.1 ms per 1 000 bytes of the
    changed file**. That is 20.7 ms for a 7 215-byte file and 46.9 ms for a 269 220-byte one. It is judged twice: on
    the in-scope markdown file nearest the median size, and on the largest one. Each added cost is the difference of
    two medians of 40 runs, run in blocks of 20, ordered without, with, with, without. The fixed part and the part
    per byte are section 2.8's.
  - **the rescan**: a declaration change on this repository and on the largest public repository the adoption work
    pins. The rescan of every in-scope markdown file runs at 2 MB of markdown per second or faster.

  A miss redesigns the scan before it lands, by removing work. The scan is `check`'s, so native code is open to it
  only on the evidence thresholds of ADR-3.2 (RUL-119).
- **The descriptive evaluation on a second corpus** (section 2.9), after the build: a report, not a gate.
- **The tests of the converged contract**: the criteria below.

## 5. Alternatives rejected

- **Markup to cite a term** (`:term:`, `[[Ledger]]`). This record's aim is no markup, and ADR-10.5 rejected markers
  for adoption's sake.
- **Case-insensitive matching.** It matches spellings no writer chose, and it erases the writer's choice.
- **A per-name flag making a name's match ignore case** (ruled, RUL-146). It declares forms no one wrote: the folding
  this record rejects globally returns one name at a time. The rules that compare exact forms today, N7's "ties cannot
  occur" and the grammar's Address test, would have to be judged under folding too; collision alone folds already. And
  the preview could no longer list each spelling the signer signs for. Aliases already give the capability one
  deliberate spelling at a time ("ubCode" with the alias "ubcode"), and the Prompt hint already folds case, safely,
  since a hint item is a pointer, never an edge. **What breaks if this is wrong**: a name with dozens of real case
  variants needs a long alias list. The question reopens only on evidence from the descriptive evaluation (section 2.9).
- **Declaring the lowercase prose form too** ("Ledger, ledger"). It keeps today's graph without a rewrite, but makes
  every ordinary use of a common word an edge (in the measurement's sample, `engine` gave 6 false matches and `entry` 3), and it
  gives up the one-keystroke choice between the term and the word. The capitalised form and a
  rewrite were chosen instead.
- **A rename that retires the Entry.** Every address Citation would point at a tombstone, and one meaning's history
  would split across two numbers.
- **A retired name withdrawn for ever, with no release.** A capitalised word could never be written again after a
  rename.
- **Re-granting a released name.** Old prose would silently change meaning, and every name Citation would need the
  identity judge and a blame.
- **Inline double quotes as an escape.** Quote pairing has no exact rule; a code span is the exact inline escape.
- **A pass threshold on the matcher's precision.** It would gate the matcher, while the control is the declaration;
  and the measurement that shaped the rules cannot also be the test they pass.
- **A positional rule against homonyms** (no match at a sentence start or in a heading). It would cut true matches
  everywhere (15 of 15 sampled sentence starts were true in Tessera), and remove a homonym only where it happens to
  sit.
- **Name citations in `.txt` and other files read whole.** Captured output and test ids gave 11 of Tessera's 17
  sampled false matches, and identifiers outnumber prose uses of the same words.
- **A name wins over an Address, or `-` becomes a word character.** The first turns `AC-12` into a registry Citation
  plus residue; the second breaks "ubCode-based" and hyphenated names.
- **Uniqueness checked in the tree alone, with no Ledger.** Two branches declare "Engine" for two meanings, both are
  green, and the merge picks one or reds. This is B1's failure, transposed.
- **A Global entry keyed by its primary name's text.** A rename of the primary name would move its locator, and
  every branch still declaring the old name would see the Entry pending.
- **A retired name refused in every tree as soon as the Ledger records it.** One Ledger act would redden the default
  branch and every branch at once, before any `fix name` could land.
- **A retired name matched in every tree that does not declare it, whatever its history.** A retirement would turn
  red every older commit and every branch made before the mint whose prose holds the words (section 2.4).
- **T's history read on its first-parent chain.** A branch that merges a default branch which retired a name keeps
  writing it as plain text, and every landing made by pushing a branch's merge drops from the default branch's set
  the names it retired since that branch forked (section 2.2).
- **A refusal of a name to bind located at the row it collides with.** The refusals of one name would follow two
  location rules, since `E-NAME-TAKEN` collides with a Ledger row that has no line, and opening the location would
  land on a row the act never touched (section 2.2).
- **A release refused while any tree could fall back onto a retired name.** No act can see every branch, and the only
  trees whose prose spans of the released name fall back are those that stop declaring it, each judged by its own
  check after the release, its fallbacks listed by the plan with their verdicts (section 2.4).
- **A release refused while the default branch's tree declares the name** (as first specified). It keeps the default
  branch out of the release's reach, but decommissioning a word takes two landings, and the first, the removal, is
  refused `E-CITE-NAME-RETIRED` at every line that writes the word, so the prose is rewritten to be put back
  (section 2.4).
- **A release in effect in every tree at once, the act refused unless the removal is staged.** The Ledger act and the
  commit are two steps, never one: between them the default branch and every branch made from it are red at the row,
  with a `next:` no one can follow, and for ever if the commit never lands.
- **A released name inert in every tree, its declaring rows no finding.** A re-declaration would never be refused, a
  stale row would read as a declaration that does nothing, and the default branch's own prose would fall back the
  moment the Ledger records the release, before any commit's check judged the fallback.
- **The release's effect read from the default branch's history**: the release records the default branch's commit
  it read, and a tree that declares the name is refused once any commit of the default branch since then stopped
  declaring it. It would close the stated limit (section 4.2), at a new Ledger field and a walk of the default
  branch's history for every check of a tree that declares a released name, to guard a path the hook and the CI
  gate already refuse.
- **A finding on the commit that adds a released name, judged against its parent.** It is a verdict on a change, not
  on a tree: it stands in one commit and is gone from the next, so a check of a branch's tip misses it.
- **A rename and a release in one act** (`--release` beside `--by`). A released span is never rewritten, so the
  successor could never receive the old prose; and with the working tree already declaring only the successor, the
  row holding it is the Entry's own row only by a rule of its own, since it holds no name bound to the Entry. Two
  acts before the one commit do the same (section 2.4).
- **Stemming or plural rules.** They depend on the language and are a model in all but name.
- **A name scan that parses each file itself.** It spends about half its time on a parse the Address scan has
  already made, and it misses both cost budgets (section 2.8).
- **The name scope stored in the Address record.** It would triple the record that every check reads, and tie the
  two scans' versions together (section 2.8).
- **A flat alternation of the names.** Its cost grows with the name set, and a company's acronyms are many (section
  2.8).
- **A `storage` table for the Global registry**, holding its declaring files. It would add a level around one list
  with no kind and no single path, while `files` in `[global]` already keeps where apart from what (section 2.2).
- **Adding `[global]` judged by the Desired state.** The commit passes without its names being judged, and the
  default branch turns red at the merge (section 2.2).
- **`adopt` naming the one new name it binds.** A row with two new names would need two acts and would sit
  unregistered between them; naming the row binds what the row declares, and the preview lists each name.
- **A Cite-from policy on the Global registry** (`[global.shape]` with `cited_from`). No use names a place where a
  declared word must not be written. And it could not grandfather: `enforce = "new"` attributes a line by blame,
  which a name Citation never pays (section 2.4), so adding the policy to a used Registry would refuse every
  existing Citation it excludes at once, on the default branch after the merge, since a policy change is judged by
  the configuration it replaces (UGD-7.1).
- **Accepting `names` and `description` before registries are entries.** A key that validates and does nothing
  tells its writer something happened when nothing did.
- **A flat ceiling on the hook, judged on one file.** Judged on a median-size file, it hides the commits that change
  a large document. Judged on every commit, it is a promise no scan linear in the bytes keeps (section 2.8).
- **A Registry's names bound by `tessr setup converge` once its declaration lands.** The declaring commit can never land
  green, and a convergence that finds a title taken blocks every side effect of the project (section 2.6).
- **A Registry's title a name only once an act binds it, plain words until then.** No commit is red for it, but a
  Registry can stay no Entry for ever, against the rule that a Registry's name is one of the entries (section 2.6),
  and its edges appear on an unchanged tree whenever someone acts.
- **The global ledger's creation signed by the first clone to converge.** The creation's author would be the
  converging clone's identity, with the same bindings. Two clones would build different objects, `check`'s
  projection could no longer name the commit convergence will write (UG-7.1), and the signer would be whoever
  converged first, often a CI job or an agent, not the person who decided (section 2.6).
- **The global ledger's creation binding no Registry, a signed `adopt` binding them after the landing.** Every
  binding would name its signer, but the default branch is red with one `E-NAME-UNREGISTERED` per Registry from the
  merge until the act, the false green ADR-8.2's declaration rule removes, and every branch that merges it in that
  window is refused too (section 2.6).
- **The Global registry's Ledger created before its declaration lands, so that a signed act binds the
  registries.** A branch would create a Ledger for a configuration that may never land (ADR-8.3), and the first
  Ledger would no longer be a function of the default branch's commit that two clones build byte for byte (UG-2.1).
- **A Registry's retitle, alias or removal judged by the configuration it replaces.** It passes, and the default
  branch is red after the merge, or, for a removal with an active row, every side effect is refused at the next
  convergence (section 2.6).
- **A tree-side catch of a name a hand-written row takes from another branch's binding.** It would have to tell the
  row the act wrote from a row written by hand, which no tree can, or read which clone bound the name, which makes a
  verdict depend on the clone that checks it. The two rows are refused `E-NAME-DUPLICATE` where the branches meet,
  before the second lands (section 2.2).
- **A new Registry's names projected onto the next free numbers of an existing global ledger, bound at
  convergence.** The number depends on the head at convergence, which concurrent mints move, and a name taken in
  between is found by a convergence, which then blocks every side effect, never by a compare-and-swap that refuses
  one act.

## 6. Acceptance criteria

- AC-252 — A declared name written in markdown prose cites its Entry: a whole word, in its declared case, the longest name first
- AC-253 — A declared name cites nothing inside an Address token, before a dash and a digit, in a path, in code, in a quotation or in a file read whole
- AC-254 — A name is declared by a Ledger act, and its shape, its uniqueness and its states are judged
- AC-255 — A declaration shows every Citation it would make before it binds, and its Ledger commit records the count
- AC-256 — A rename retires the name, never the Entry, and a retired name is refused only where the tree no longer declares it
- AC-257 — A retired name becomes plain words only by an explicit release, landed with the commit that removes it, and a name is never granted twice
- AC-258 — fix name rewrites exactly the refused name spans, and nothing else
- AC-259 — A Registry is an Entry of the Global registry under the names its configuration lists, and its title is no name
- AC-261 — brief, the language server, the MCP door and the Prompt hint serve name citations
- AC-432 — A name's number written outside markdown code is refused, and its next line names the name
- AC-433 — What a person reads names a declared name by the name, never by its number
- AC-438 — The Global registry's first Ledger binds every declaring row the declaring commit holds, after its registries, and a row the tree refuses keeps its own finding
- AC-draft-636865-1 — A name's number is read from the Ledger, fetched first; where there is none, the read says that it counts rows
