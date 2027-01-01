# ADR-8 — check is the only tree gate

## 1. Context

A repository's documentation stays honest only if one gate judges it, everywhere the same way: at
commit time, in the editor, in CI. Two gates (a configuration check and a tree check) would let a
hook and CI run different ones. And a gate that judges a tree must say which configuration it judges
with, including on the commits that change the configuration itself.

## 2. Decision

- **`tessr check` is the only tree gate** (RUL-38, RUL-43); `setup validate` judges configuration only.
  `check [--tree default|worktree|staged|<rev>] [--changed] [--was <commit>] [--json]` runs its arms in order:
  - **C1 configuration**: the Judged tree's own `.tessera/`;
  - **C2 entries**: every Ledger row's state, every file name, every form rule;
  - **C3 unregistered**: every candidate no row resolves to, refused or told in `staged` and in a commit (below),
    allowed in the working tree (drafting);
  - **C4 citations**: every Citation of the scope, exactly one verdict each, and every unresolved git conflict of a
    markdown file of the scope, but one shown whole in a code block (`E-CHECK-CONFLICT`, in every tree, ADR-26.2.18),
    and every markdown file of the scope nested too deep to be read whole (`E-CHECK-DEPTH`, ADR-40.2.1) or
    holding a NUL byte (`E-CHECK-BINARY`, ADR-40.2.8);
  - **C5 links** (RUL-113): every relative markdown link and its `#anchor`,
    below;
  - **C6 shapes** (RUL-115): every Entry of a
    Registry declaring an Entry shape, its sections, fields and caps (ADR-21), refused in `staged` and in a
    commit, allowed in the working tree, read with the configuration C2–C4 use.
  Every arm runs and every defect is reported, unless the configuration is unreadable: a defect of `registries.toml`,
  whatever its key, stops the run after C1, since no other configuration judges the tree. A defect of the ignore list
  stops no arm, and the list then ignores nothing. **What breaks if this is wrong:** with one prefix given to two
  Registries, a run that goes on prints `next: tessr fix`, which rewrites each Citation of one into the other's.
- **The working tree and the staged tree agree on the same bytes, and the working tree says what it allows**
  (built on 2026-11-16). For one tree content, configuration and Ledger view, `--tree worktree` and `--tree staged`
  compute the same findings: the working tree differs only by the drafting allowances (C3, C6, `E-CITE-FROM`,
  `E-CITE-PROVISIONAL` and `E-CITE-NAME-RETIRED`) and by the untracked candidates it judges (ADR-26.2.17). It
  never drops an allowed finding in silence: it prints each one on standard error as `tessr: notice[unfinished]:
  <the finding's message>`, its `next:` below it. With no other finding, its verdict is `<d> unfinished findings in
  <m> files, which a commit refuses`, with no tick and exit 1 (ADR-26.2.13), so `✓ 0 findings` means a commit of
  those bytes passes. `--json` lists them under `unfinished`, each as its finding. **What breaks if this is wrong:** a
  new ruling citing a task read `✓ 0 findings` in the working tree, then the commit hook refused it with `E-CITE-FROM`
  twice and `E-SHAPE-FIELD` once on identical bytes: an agent that checks before staging learns of its defects only from
  the hook.
- **One verdict per Citation**, the first that applies: provisional (refused in `staged` and in a
  commit); never allocated, `E-CITE-UNKNOWN`; retired, resolves; released, `E-CITE-RELEASED`;
  pending, `E-CITE-PENDING` (RUL-46: a reader of this tree cannot follow it); unbound, no Citation
  verdict (the Entry's own error covers it); from a place the Registry's Cite-from policy does not admit,
  `E-CITE-FROM` (refused in `staged` and in a commit, ADR-21); segments into a table row, `E-CITE-SECTION`; segments
  into a document holding form errors, no Citation verdict; segments that resolved where the line
  was introduced, the identity judge's verdict; otherwise `E-CITE-SECTION`.
  - **A rewrite survives the verdict it is not** (built on 2026-11-17). A Citation whose shown verdict is
    `E-CITE-FROM`, refused or an unfinished notice, may also have the identity judge's one certain rewrite
    (`E-CITE-STALE`): `tessr fix` applies that rewrite, while `E-CITE-FROM` stays the Citation's one verdict. The
    rewrite changes only the Address, never where the Citation stands, so it cannot settle or worsen the policy
    finding; withheld, a citation outside its policy would rot unseen until the policy question was settled. The
    language server offers no rewrite: it has no code action, a capability out of this decision's scope.
  - **An ignore entry accepts one verdict, not the Citation** (built on 2026-11-17). An `E-CITE-FROM` that an ignore entry
    accepts is no finding, and the Citation is then judged by the verdicts after it in the order above: a stale one is
    `E-CITE-STALE`, shown, with `next: tessr fix`. `tessr fix` rewrites the Citation and never the ignore list; the entry
    that named the old token then matches nothing and is `E-IGNORE-STALE`, and the rewritten Citation's own
    `E-CITE-FROM` is reported, each with its `next:`, so accepting the new token is a person's act, as accepting the
    first one was (ADR-11). Not chosen: leaving an ignored Citation unrewritten, which hides its rot for good.
- **A directive that takes nothing out, or states no reason, is a finding, and every directive is counted** (*amended* on
  2026-12-09, RUL-202; built on 2026-12-09).
  - **`E-IGNORE-UNUSED`**, exit 1, by C4: a directive of ADR-7.2 whose line holds nothing a directive takes out,
    read as if no other directive named that line, and a `tessr:ignore-next-line` on the last line of its file. A
    token in a code span, an Entry's own id, a token of an undeclared prefix and a token of a scope that is not
    judged (ADR-33.2.3) are nothing it takes out, and neither is a token written in a directive's own reason, of
    either form (ADR-7.2). It is located at the directive,
    `<file>:<line>:<column>`, and its `next:` is `remove the directive and its reason`.
  - **`E-IGNORE-REASON`**, exit 1, by C4: a directive whose reason is empty (ADR-7.2), and that is not unused: an
    unused one has the one verdict `E-IGNORE-UNUSED`, since a reason would not keep it. It is located at the
    directive, and its `next:` is `write the reason after the directive, on its line`.
  - **Both are judged wherever their file is judged**, on the full check and under `--changed`, which also judges every
    file's directives when the change edits a declaring row (`--changed`, below): each verdict needs the line, the
    configuration and the declared names. Never in a history file. In a debt file each is an error, as
    `E-CITE-PROVISIONAL` and `E-CHECK-CONFLICT` are (ADR-7.2). No item of the ignore
    list accepts either (ADR-11.2). `tessr fix` plans no rewrite for either: the marks around a directive are a comment of the
    file's language, which Tessera does not read.
  - **The count.** When the files a run reads hold a directive, `check` prints one line in every mode, beside
    the history line: `directives: <n> lines unread in <f> files, <t> tokens on them (tessr check --json lists
    them)`, each count written as the history line writes its own. `--json` carries `directives`, one item per
    directive in path and line order: its `path`, `line` and `column`, its `form`, `"line"` or `"next-line"`, the
    line it names, `target`, its `reason` as written, empty for none, and `unread`, each thing it takes out with its `kind`, `"citation"`, `"name"` or
    `"link"`, its `column` and its text as `written`. An unused directive's `unread` is empty. Where several
    directives take out one line, the first alone lists it, and each later one names the first in `same_as`, so the
    answer grows as the file does (AC-652). A tree with no
    directive prints no such line. `<t>` counts what the named lines would cite were they read, each once, by its
    path, kind, line and column: a foreign name is one name, written as its span, and a declared name inside that span
    is no second one, since a read line cites none there (RUL-206).
  - **What breaks if this is wrong.** Uncounted, the directives of a tree are seen one change at a time and never
    together: its graph thins while every run prints `✓`. With the unused one passing, see ADR-7.2.
- **Exit 0, 1 or 2, never a warning.** 2 means cannot judge: git missing, a shallow repository
  (`E-CHECK-SHALLOW` before judging, for every tree, RUL-62), a grafts boundary under a cited line,
  or an absent Ledger (`E-CHECK-LEDGER`). `check` reads the ledgers as last fetched, and
  fetches them only where ADR-26.2.8 says. Output is sorted and byte-identical on two machines and after deleting the
  Derived index, and it ends with its **stamp**, one line, `stamp: <tree> · <configuration> · ledgers <digest>`: the
  coordinate, the configuration that judged and the digest of the Ledger heads read (ADR-26.2.20). Under `--verbose` the
  stamp is a block, one fact per line: the coordinate, the configuration that judged (the line every verb prints,
  below), then `ledgers:` and each Ledger head read, one line per Registry in key order. `--json` carries the same facts
  as fields, in a shape the text layout never changes.
- **Which configuration: the one that the tree holds** (RUL-77). Every arm judges a tree with that tree's own
  `.tessera/registries.toml`, whatever the tree changes in it. The configuration that judges is a function of the tree
  and of nothing else. So a branch gets the verdict that the Default branch gives once it lands, but for a Registry
  just declared, which waits for its first Ledger (`E-CHECK-LEDGER`), and for a file with no number that the branch
  adds, refused there and told once landed (below). One commit may hold any change of the configuration
  beside any other, with the documents they govern, but for a change of the Horizon, which lands alone since it frees
  numbers (ADR-6.2). The ignore list is the tree's own too (ADR-11.2).
  - **What guards the numbers is still read from the Default branch**, in this closed list:
    - *Where the Ledgers and the Default branch are*, `allocator.remote` and `project.default_branch`: read as the mode
      that the tree leaves reads them (the change of mode, below).
    - *What a fetch may contact*, `scopes.<scope>.url`: no command fetches an address that only a branch declares. A
      Citation of such a scope is unverified (ADR-33.2.9), and the notice below names the scope.
    - *What a number is*: a Registry's key is permanent, a prefix that another Ledger records is refused
      `E-CONVERGE-PREFIX`, and a Registry whose Ledger holds an active row is not taken away (section 2.6 of ADR-23).
    - *How far back history is read*, `horizon.start`, `identity.baseline` and the `identity.vouched` that waives the
      check of a first baseline: verified before the tree is judged with them (ADR-6.2).
    - *Every act*: `mint`, `adopt`, `sync`, `retire` and convergence read the Desired state alone (ADR-1.2), its
      storage, first numbers, `reused` and `policy` among it.
  - **What the tree changes** is read against the commit where it left the Default branch: the merge base of the two,
    so a branch that is behind changes nothing. For the merge commit that CI judges, that commit is the Default
    branch's. Where the configuration there is refused, the last one before it that validated stands for it, and where
    there is none, the same registries with each key at its default. The stamp names each change (ADR-26.2.20), and it
    refuses none.
  - **What breaks if this is wrong.** Judged by two configurations at once, each kind of change needs a rule of its own
    to say which key is read where, what may stand beside it, and in which order a refused commit is split. A branch
    could then pass and turn the Default branch red at the merge, wherever one of those rules missed a case.
- **What a change stops judging is told, never refused** (AC-draft-2b4b1f-1). `check` and the commit hook print one
  notice, on standard output after the verdict (ADR-26.2.13), on every tree but the Default branch's: `tessr:
  notice[config]: this change stops judging: citations.exclude += drafts/** (3 files); registries.adr.check_links =
  false (12 files)`. It has no `next:` and changes no exit code. `--json` carries it as `configuration.loosens`, each
  part with its key, its value, its files, the place where it is written and `judged_before`.
  - **`judged_before` says that the branch left judged it**: a file that stood in the commit where the branch left the
    Default branch, and that the configuration there judged, is judged less by this part. A file is known by its path,
    at the one that it had where its storage moves, and a file moved byte for byte is the one that stood (ADR-5.2). An
    accepted finding and a directive bear on the file that holds them. A part that names no file, such as a prefix,
    bears on every file: it is true. So a note excluded in the change that adds it is told, and has it false.
  - **The promise**: where `check` prints no such notice, every file that the configuration before the change judges is
    judged by the new one as much, by every arm, and so is every path where no file stands yet. Where a Registry
    *lives* is no part of it: the stamp says `relocates <key>`. Nor are the keys that say how far back history is
    read: each has its own gate (above).
  - **A key is told unless it is known to judge no less.** Every key of the schema has one class:
    - *silent*, since no verdict reads it: `project.name`, `policy.*`, `mcp.*`, the titles, the descriptions and
      `max_age`. The arms are given a value of the configuration that does not hold these keys. No type checker runs
      here, so nothing refuses an arm that is given the whole configuration: the tests change each silent key and
      compare that value, then the findings of one tree. A key that the value holds is told when it changes, unless a
      class below says less;
    - *judged elsewhere*, and silent here: the first and the fourth items of the list above, and `schema` (the bump,
      below);
    - *told when an item is added*: `citations.exclude`, `citations.history`, `citations.debt`, `links.untracked` and a
      Registry's `storage.exclude`. An item that moves to a list which judges more is silent: from `exclude` to
      `history`, or from either to `debt`;
    - *told when an item is removed*: `names`, `global.files` and `storage.include`;
    - *told in one direction*: `check_links` set to `false`, `cite_policy` from `"strict"` to `"relaxed"`,
      `candidates = "named"`;
    - *told when it changes at all*: a prefix, a Document form, a Row form, `id_width`, `id_separator`,
      `cite_separator`, `project.slugs`, `lifetime`, `reused`, `counter_start`, `project.scope`, a scope's table,
      `global.key`, since the names are then read in another Ledger, a
      Registry or `[global]` taken away;
    - *a shape*: silent when it only tightens (below), else told;
    - *the rest of `storage`* is told by its files: those of the tree that were judged, at the path they had, and are
      judged less.
  - **An accepted finding is a part too**: each item that the change adds to the ignore list, or whose count it raises,
    `ignore += E-CITE-UNKNOWN of DEC-41 in docs/old.md, reason: A quotation` (ADR-11.2). So is each directive that the
    change writes (ADR-7.2): `tessr:ignore += docs/old.md:12, reason: A fixture`. Directives are counted by the text of
    the lines they take out, over the whole tree: a file that moves with its own is silent, and a second copy is told.
  - **It is exact on files, never on patterns alone.** A pattern that a relocation only rewrote is silent while it takes
    out the files that it took out before. A new pattern that matches no file is told all the same, `(0 files)`: a later
    change could else add the file in silence. A Registry whose links are not judged, and whose named candidates grow, is
    told for the same reason.
  - **A shape only tightens** when each key of it, its default written out, is equal or changed so:
    - `enforce`: `"new"` raised to `"all"`; `headings`: `"open"` made `"closed"`;
    - `max_lines`, `max_bytes`, `section_max_bytes`, `max_sections`, `max_entries`, and each section's `max_lines` and
      `max_bytes`: added or lowered;
    - `cited_from`: made a subset, or, for a durable Registry, added where none was;
    - `sections`: each one, known by its `title` and `label`, still there in the same order, its `required` kept or
      raised. One is added only where `headings` was `"open"`: under `"closed"` it admits a heading that was refused;
    - `fields`: each one, known by its `name`, still there with the same `value`, its `required` kept or raised, its
      `values` and `cites` equal or a subset, or `cites` added where none was. One may be added.
  - **The reviewer reads it on the pull request**, from the Action (ADR-14.2).
  - **What breaks if this is wrong.** An agent that is refused could exclude the file in the same commit, and nobody
    would be told that the judge was changed. A refusal instead would cost two landings for each such change, and stop
    nobody who has the right to write.
- **A candidate with no number is refused where the change adds it, and told everywhere else** (RUL-38,
  AC-draft-2b4b1f-3), until it is adopted or excluded. Refused, it is `E-ENTRY-UNREGISTERED`, in a staged tree and in a
  commit. Told, it changes no exit code: `tessr: notice[unregistered]: 2 files of dec have no number: docs/a.md,
  docs/b.md`. Both lines ask whether it is a record, and say how to exclude it (ADR-26.2.24.7).
  - **The change adds it** where the commit at which the branch left the Default branch lacks the file, and the
    configuration there already makes its path a candidate of that Registry. Where there is no such commit, or no
    configuration there that this build can read, one of an older schema read as below, the file is told. Paths alone
    are compared, never texts (RUL-13): a file renamed is added. A row is known by its key. The Default branch is its
    own such commit, and refuses none.
  - **An excluded file is no candidate**, from the commit that excludes it, in the hook, on the branch and once landed:
    the tree's own configuration says which files are candidates, and the earlier one only whether one is refused. Its
    Citations and its links are judged as any file's.
  - **Only a file with no claim on a number is told.** One that states a number an Entry holds, that takes an Entry's
    place, or whose name the template refuses, keeps its finding. So does a Citation of a number that it states. A name that holds a number the declaration does
    not read is no such claim, and its line is the choice of AC-672.
  - The commit hook's adoption, where the policy is on, takes the candidates that the commit adds or changes, and no
    other: a number is for good. A file that the same commit excludes is no candidate, and gets none.
  - **What breaks if this is wrong.** A file landed past the hook and CI is told at each run, and never refused again. A
    rule that read what landed before could not give one verdict to a merge, a squash and a rebase.
- **An Entry keeps its document when its storage moves** (AC-draft-2b4b1f-4). The Ledger records its place below the
  storage path, so `DEC-1`, recorded as `a.md` under `docs/dec`, reads as `docs/a.md` once the path is `docs`. The rule
  on places says whose document stands there (ADR-5.2).
- **The schema bump** (RUL-77). While a bump is in flight the Desired state is of an older schema than this tool's. The
  tree is judged with its own configuration, as every tree is, and the Desired state's is read as plain TOML, since this
  tool cannot load it. The stamp says so. The notice above compares the two after the bump's own renames, and where it
  cannot tell what a storage held, it names the storage. Two things are refused beside a bump, `E-CHECK-BUMP`:
  a change to `[allocator]`, `[project]` or `[scopes]`, which say what a fetch reads (RUL-208), and a change to the
  identity baseline, or a history that it does not reach (ADR-6.2). A changed horizon is `E-CHECK-START` (ADR-6.2).
  - **A bump from a released schema may carry documents** (AC-614; decided, not built). ADR-6.2 defines a
    released schema and reads its history, so a document changed beside the bump is judged as in any commit: a section
    it rewrites is `E-CITE-IDENTITY`, a file with no number `E-ENTRY-UNREGISTERED`. The bump itself is one line,
    `schema`. The documents may ride for one reason: a rule the new schema tightens can refuse an Entry the old one
    passed, and the new build can commit its repair neither before the bump, where it judges no tree, nor after a bump
    it refuses. Tessera's own bump carries no document (RUL-213).
  - **The number only rises** (AC-615; decided, not built). A build that meets a schema newer than its own,
    in the Judged tree or on the Default branch, is the one out of date: its `next:` asks for a newer `tessr` and leaves
    the file as it is. On a newer Default branch no bump is in flight and nothing is to repair, so every command that
    reads the Desired state refuses, after any fetch it makes, whatever schema the tree states. A tree older than the
    build gets that one finding too, never `set schema` beside it: the bump comes after the upgrade, to the number the
    Default branch holds. **What breaks without it:** a colleague's older build says `set schema = <old>`, then passes
    the commit that does so wherever an identity baseline is declared, and every up-to-date clone is refused until the
    number is raised again.
  - *Amended* on 2026-12-09 (RUL-208): **what the other verbs read while a bump is
    in flight.**
    - **The fetch.** `tessr system fetch`, the lazy fetch and the fetch `tessr sync` starts locate the remote and
      the Default branch from the working tree's pointers, read as plain TOML, and fetch the Default branch, the
      ledgers, the reset refs and the floors, and check each Ledger head against its High-water mark, before any
      configuration is validated.
    - **After the fetch.** When the Desired state is still of an older schema, the working tree's own configuration
      stands for it, if this tool validates it. The fetch reads its foreign scopes and its configuration line from
      it, the line in this item's form with `worktree` as the tree. When this tool validates neither configuration,
      what the fetch brought stays fetched, no Scope is fetched and no store is deleted, and the verb exits 1 with
      `E-CONFIG-SCHEMA`.
    - **Every writer waits for the landing.** A verb that writes or plans a write of a Ledger or a tracked file from
      the Desired state is refused `E-CONFIG-SCHEMA` at its `schema` key, after any fetch it starts.
    - **The refusal names the bump, never a repair.** It names both schemas and one route: `the default branch is at
      schema <n> and this tool reads schema <m>: land the schema bump alone, judged by its own configuration: tessr
      check --tree staged`. It offers no tool of the older schema: on the bump's branch, that tool refuses the tree and
      asks for the old number back.
    - **A verb that waits never answers as if there were nothing to do** (AC-614; decided, not built). A
      verb that needs `policy.draft`, or any other key of a Desired state this tool does not judge with, is refused
      like the rest, the staged adoption of the commit hook aside, which writes nothing and says nothing (RUL-208):
      read as its default, the key turns a waiting draft into `holds no line "drafting"`, exit 0. A command that reads
      the Default branch's file alone, as `tessr init` and `tessr setup validate` do, says to land the bump, never to
      set the number that the working tree already holds.
    - **No line offers a route the bump has closed.** Until the bump lands, a verb that waits is
      refused. The `next:` of a finding or a notice is written for that state,
      whichever door prints it.
      - **A closed route says when it opens** (AC-611; decided, not built): `once the schema bump
        has landed: tessr sync --plan`. This one is a detour and no loop. A finding already on the Default branch does
        not stop the commit hook from passing the bump, but for an `E-SHAPE-*`, repaired beside the bump, a stale entry
        of a list, removed beside it, and an absent Ledger, whose line is below (`--changed` says why none of them is
        old). A new one leaves with its document, for a commit after the landing. The full check of CI still refuses
        it: there, the bump's commit takes the document out, and a commit after the landing puts it back and adopts it.
      - **A document that a Registry's first Ledger would not adopt leaves the tree first** (AC-614;
        decided, not built). Where the Registry landed and never converged, that document stops every check at
        `E-CHECK-LEDGER`, the commit hook's of the bump included, and `tessr setup converge` waits for the bump: a
        loop. The `next:` takes the document out of the tree, lands the bump, then puts it back and adopts it.
      - **A number its history gave twice is declared reused in the bump's commit** (AC-614; decided, not
        built). The other way out, a move of the horizon, waits for the bump. The read that needs
        `registries.<key>.reused` verifies its commit (ADR-5.2, RUL-199).
      - **The state ends when the bump reaches the Default branch**, by a merge, a squash or a rebase alike: the line
        is then the one of any tree. A merge commit that has not landed is still judged with the bump waiting.
    - **What breaks if this is wrong.** Every bump's pull request fails at the shipped Action's `tessr system
      fetch`, in every repository, as it does at schema 14. If a writer read the tree, a mint on a bump's branch
      would write the shared Ledger under a configuration that may never land.
    - Its criterion is AC-537.
- **The relocation** (RUL-92, RUL-104) changes where a Registry's files live: its storage path, its kind, its file-name
  template or its `candidates`. The tree is judged with its own configuration, the stamp naming the registries it
  relocates.
  - **`tessr registry move <registry> [--path <path>] [--template <template>] [--plan]` makes such a commit**: the exact
    moves that keep every id, the storage rewrite, the rewrite of each pattern of `citations.exclude` and
    `citations.history` by the same prefix, and the rewrite of every markdown link destination whose target it moves, to
    the target's new path in the link's own form (RUL-125: a destination is an exact path). A moving Entry's own links
    are rewritten too, its move still proven (ADR-5.2). A history file, a file outside the Citation scope and every other
    mention of an old path are listed, never rewritten. An untracked candidate stays where it is and is listed.
  - **A locator of the other storage kind binds by the number it states**, with no Ledger write. That number is read
    through the former declaration, which only the first-parent history holds. A clone whose history does not reach it,
    shallow or holding `info/grafts`, cannot judge that Entry: `E-RESOLVE-SHALLOW` (exit 2), never `unbound`. Once the
    relocation is on the Default branch, `tessr sync` from a full clone records each new locator, and every clone then
    binds the Entry from the Ledger alone. **What breaks if this is wrong:** read `unbound`, every Entry of a relocated
    Registry in a CI checkout of depth 1 is red until `sync` runs, and the `next:` relinks an Entry that is bound.
- **A migration writes ids in the prefix the tree declares.**
  - **Each row states its Entry's id in the prefix the working tree declares.** That declaration is the
    configuration that judges the tree holding the file, so a prefix change may stand in the same commit.
  - **A row's title is its document's name title** (UG-16.2): the root title heading's text less an id lead for the
    Entry's own number. The lead is read in the prefix the working tree declares, in the Desired state's, in each
    former prefix of the Registry (ADR-1.2), or as digits alone. A prefix is followed by `-` in a lead, so at most one
    prefix matches. In a Registry whose former prefix is `CRIT`, `# CRIT-14 — Title` becomes `## REQ-14 — Title`. A
    lead naming another number is kept whole, and an empty name title refuses the plan, `E-MIGRATE-FORM`, as before.
  - **What breaks if this is wrong.** Rows written in the Desired state's prefix, while the tree declares another,
    state a prefix the tree's configuration does not read: a landed prefix no Ledger records yet binds nothing, so
    every Entry is `E-ENTRY-UNBOUND`. A title kept whole carries the old id into every row, as `## REQ-14 — CRIT-14 —
    Title`. That `CRIT-14` is a former prefix token `check` refuses as written, and the rewrite `tessr fix` makes
    leaves the id twice in every row's title for good.
- **A Registry that holds no Entry is redeclared, not relocated.** Its Ledger holds no row, or it has none, so a
  relocation has no Entry to keep. The stamp says `redeclares <key>`. Its Ledger, when it has one, is read as it stands,
  so the files of its new storage are candidates for `tessr adopt`, but for a Ledger that has granted no number (below).
  `tessr registry move` of such a Registry writes `check_links = false` when the new folder holds a markdown file, as
  `tessr setup declare` does (ADR-26.2.19), and removes the old storage folder when it holds no file.
  - **Its move leaves the old folder's files where they are.** A Registry with no entry has
    nothing to migrate, so `registry move` never refuses it `E-MIGRATE-STATE` for the files its old folder holds:
    it moves none of them, lists each as `stays: <path> (no entry: adopt it where its registry is, or move it
    yourself)`, and removes the old folder only when it holds no file.
  - **A Registry whose Ledger has granted no number is judged as its initialisation.** A Ledger has granted no
    number when no epoch of it records a row and its counter is `counter_start − 1`. A tree that redeclares such a Registry, of a File or a directory storage, the Global
    registry aside, is judged against the Registry's projection, as an absent Ledger is (below): every candidate of
    its new storage that its template numbers, adopted at its stated number. The projection is used only when it
    decides everything, on the conditions an absent Ledger's states; otherwise the Ledger is read as it stands.
    - **After the landing.** The first convergence of the landed change, by `tessr setup converge` or the first
      side effect, writes the projection as the Ledger's next commit, adopting from the landed commit, as it writes
      an absent Ledger's first commit (ADR-5.2). It is a grant like any other, by compare-and-swap (ADR-2.2). When the
      Ledger has granted a number since this clone fetched, the projection no longer applies: the Ledger is read as
      it stands, and each candidate is judged as any unregistered candidate is, its `next:` `tessr adopt <path> --plan`,
      which refuses `E-ADOPT-NUMBER-TAKEN` for a number another clone took. While the change is in flight, a mint
      in the clone that holds it is refused `E-MINT-NUMBERING`, since the new storage's files are another numbering
      of the prefix outside the Desired state's storage. The identity of a cited section is judged as ADR-6.2 says
      of a projection: the adoption commit is the landed one.
    - **What breaks if this is wrong.** A projection read while another clone grants a number gives the commit a
      positive verdict its landing does not keep: the Default branch reds until `tessr adopt` runs, and CI's fetched
      check is what refuses it first. No number is ever granted twice: the projection writes nothing, and the
      adoption that follows the landing is a compare-and-swap that refuses a number taken.

- **The declaration** adds a Registry, removes one, or changes the title, the names, the description or the prefix of one
  that the tree keeps. The stamp names each. **The prefix case**: the Ledger already records the old prefix, so in the
  tree that changes it the old prefix is a former prefix (ADR-1.2), and the commit carries the rewrite of every old
  token. A new prefix that another Ledger records is refused `E-CONVERGE-PREFIX`, as convergence would refuse it once
  landed, and the Ledger records the new prefix only when convergence runs on the landed change. A new Registry has no
  Ledger yet, so it is judged as its initialisation (below).
- **The form change** gives a Registry that the tree keeps another Document form or Row form. The stamp names the
  registries it reforms. Its documents may change in the same commit, and they must: it carries the citation corrections
  that the new form requires. It changes what an Address means, and every Citation is still judged, under the form that
  the tree declares.
  - Each commit of a cited section's history is read in the form it declares, and the step that changes the form
    follows a node to its Address under the new form only where the step proves it (ADR-6.2): its heading line and
    body unchanged, or changed by its label alone, or a `section` line of the moves file covering it, as `tessr
    registry migrate` and `tessr fix renumber` write. A Citation of an Address the form moves along a proven node is
    `E-CITE-STALE`, with its exact rewrite, in the commit that makes the change and on every branch that merges it,
    and `tessr fix` and `sync` apply that rewrite. A node the step does not prove, a heading
    whose text the change also edits, breaks there: its Citation is `E-CITE-IDENTITY` with the named choice.
  - **A heading that differs only by its label is proven** (a product change). The label span is the one each side's
    own form reads, so the comparison is exact bytes, never similarity, and a hand-written form change gets the
    exact rewrites a migration gets. **What breaks if this is wrong:** proven only through lines, a form change
    written by hand, the only route for a pair `tessr registry migrate` does not support, makes every cited section of every
    Entry it labels `E-CITE-IDENTITY`, one `tessr fix renumber` per section, though no text but the label changed.
  - `tessr registry migrate` makes such a commit: the configuration, the rewritten documents and the rewritten citations,
    and a `section` line in the moves file for each node whose heading it rewrites, which the form step cannot
    follow by itself, a node whose Address the change keeps included
    (`section ADR-1.D4 Decision ADR-1.D4 Decision <body>`). While the node keeps its title, the line changes no verdict:
    a Citation whose Address holds the title it held when it was written resolves before any lineage is read. It decides
    the verdict once a later commit retitles the node: with it, the lineage crosses the form step and judges that later
    commit, so a section retitled and rewritten in one step is `E-CITE-IDENTITY`; without it, the step is unproven, and
    the commits before it are read in the form after it, which may hold no node at that Address, so the Citation is left
    to the node that holds it now and resolves, whatever section that is. **What breaks if this is wrong:** a migration
    that wrote no line for a kept Address would let a section swapped into that Address later resolve unproven. A form
    no migration supports is changed by hand in the same kind of commit, its citations
    corrected from the `E-CITE-STALE` findings.
  - Ledger locators are not touched. A row the new Row form keys differently binds by the number it states, as a
    locator of the other storage kind does, when an earlier Row form of the same storage gave that row its recorded
    key, and `sync` records its new locator once landed; any other row, one that states no number among them, is
    unbound until it is relinked.
  - A commit that relocates a Registry and changes its Document form is read as a form change in history too: its step is
    a form step (ADR-6.2), and its Citations get the verdicts that the same change gives in two commits.
  - Under `--changed`, as in the commit hook, the full check judges a form change (`--changed`, below): the Citations a
    form moves sit in files the commit need not touch.
  - **A form step the follower cannot prove breaks there**, as any step does: its Citation is `E-CITE-IDENTITY` with
    the named choice unless a confirmation or a section move covers it. No older reading is kept for steps an
    earlier `migrate` made without `section` lines (ADR-1.2, nothing kept for compatibility before the first
    release; this repository holds none since its readable boundary).
  - A heading row a Row form re-keys is followed when its heading line and body are unchanged and it binds by the
    number it states, and its sections follow it by the same rule; a re-keying that rewrites the heading line is
    followed only through the `section` lines `registry migrate` writes or `tessr fix renumber` records.
- **A candidate above the view keeps its verdict.** A candidate stating a number above its Registry's Ledger as
  last fetched is still `E-ENTRY-UNREGISTERED`, its `next:` the fetch, never a pass:
  - passing it would be silent, since `check` gives no warning, so a hand-written number would cross the commit
    hook and only an installed CI gate would stop it;
  - the Citation of the same number in the same clone stays refused `E-CITE-UNKNOWN`: one cause would get two
    verdicts;
  - exit 2 would call a wrong id an environment failure in CI, where the view is fresh;
  - a pass for a number the default branch's commit holds would add that commit as a fourth input to the verdict,
    beside the tree, the Ledger heads and the configuration.

  Keeping the verdict costs one fetch, named by the finding itself.
- **Every verb names the configuration it used**, in one line: the Default branch's commit for a verb that reads the
  Desired state, with the working tree's `.tessera/` files that differ from it; the Judged tree's own for `check`,
  `resolve` and `brief` wherever it differs from the configuration before the change, a change that only tightens
  included; both for `registry migrate` and `registry move`; and the working tree for `setup detect`, which proposes
  declarations against it. For `check` it is the second part of the stamp's line, in short (ADR-26.2.20), and under
  `--verbose` the stamp's second line. A run stopped before it had a configuration, in a shallow clone or on an
  unreadable one, names the arms it did not run.
- **One configuration selection.** `resolve`, `brief`, `fix`, `fix renumber` and the language server choose the
  configuration as `check` does, so an editor's hover never contradicts its diagnostics and a rewriter
  rewrites exactly what `check` reports. `fix renumber` and `fix confirm` write their lines into the
  tree's moves file, judged with the tree that holds them, so both judge as `check` does in every case. While the
  working tree's `.tessera/` is unreadable (every keystroke of an edit to it), the language server
  answers with the default branch's configuration and says so; when the working tree cannot name
  the default branch, it locates it from `HEAD`'s committed `.tessera/`, and if that copy is
  unreadable too it refuses. The CLI's `resolve` and `brief` refuse with the C1 errors instead.
- **Links land** (C5, RUL-113). In every markdown file of the Citation scope (not
  excluded, not history), outside markdown code, every inline link, image and reference definition (a line opening
  `[^` is a GitHub footnote definition, no reference definition: a link in it is an inline link) whose
  destination has no URI scheme and does not start with `//` is judged in every tree: the destination,
  percent-decoded and resolved against the file's directory (against the repository root when it starts
  with `/`), must be a tracked path of the Judged tree or a directory holding one, else `E-LINK-TARGET` (a target a
  `.gitignore` of the Judged tree excludes says so, below);
  its fragment, on a markdown target (the file itself for a bare `#x`), must be one of that file's
  anchors, its headings' anchors by GitHub's rule (lower case, every character that is not a letter,
  mark, number, space, `-` or `_` of the pinned Unicode 15.0 table dropped, spaces to `-`, a repeated
  anchor suffixed `-1`, `-2` in document order) or an HTML `id` or `name`, else `E-LINK-ANCHOR`; on any
  other text file, `#L<n>` and `#L<n>-L<m>` must name existing lines, and any other fragment is not
  judged. A link is a Citation of a path, so it is judged as citations are: always, in every tree.
  - **A percent-escape is a byte of the path** (AC-643): `a%FFb.txt` names the file whose
    name holds the byte 0xFF.
  - **A target git ignores says so** (built on 2026-11-18; RUL-166.1). When the resolved path, existing or not, is
    matched by a `.gitignore` file of the Judged tree, the finding is still `E-LINK-TARGET`, its message `the link to
    <destination> resolves to <path>, which the tree's .gitignore excludes, so no clone holds it`, its `next:` `if every
    clone holds it beside the repository, list its pattern in links.untracked; else link a tracked file, or track it:
    git add -f <path>`. Only the Judged tree's own `.gitignore` files are read, never a clone's `info/exclude` or global
    excludes, so the message is a function of the tree the stamp names. **What breaks if this is wrong:** 73 of
    a private repository's 114 dead links point into ignored sibling checkouts, and each was told to correct a path that is
    right.
  - *Amended* on 2026-12-06 (RUL-200; decided, not built): **a link left dead by a move git proves has one
    rewrite.** When the resolved path is the path a Ledger row records for an Entry, and the Judged tree holds that
    Entry at another path, followed as `resolve` follows it (ADR-5.2), the finding is still `E-LINK-TARGET`. Its
    message is `the link to <destination> resolves to <path>, the recorded path of <id>, which git shows moved to
    <new path>`, and its `next:` is `tessr fix`.
    - `tessr fix` plans one rewrite for it: the destination's path replaced by the Entry's present path, in the
      link's own form, its fragment and its title kept, as `tessr registry move` writes a destination (RUL-125).
    - In a debt file the rewrite is planned as every rewrite there is, only when a path names the file (ADR-7.2). A
      link in a history file, or in a file whose links are not judged, is no finding and has no rewrite.
    - A dead link to any other path keeps the message and the `next:` above: no proof names the file it meant.
    - The fragment is kept as written. Where the moved file no longer holds it, the rewritten link is
      `E-LINK-ANCHOR`, as it would be had the file not moved.
    - **What breaks if this is wrong.** On a fixture of 2026-12-06, a document links an Entry's file and that file is
      renamed with `git mv`, as a template that holds `{title}` asks at each retitle. `check` refuses the link with
      `correct the link's path, or add the file it names`, and `tessr fix --plan` answers `0 planned, 1 not planned`,
      while `resolve` answers the new path from the same proof. Every Citation of that Entry follows the move, and
      every link to it is repaired by hand. A rewrite offered for a path git does not prove moved would guess which
      file the writer meant.
- **A link to a built file** (from a review of UG-7.1). `links.untracked`
  lists git wildmatch patterns of repository paths that a build writes and git does not track (`site/**`,
  `coverage/**`, `dist/*.pdf`). A link whose resolved destination matches one, and is no tracked path of the
  Judged tree nor a directory holding one, is not judged, neither its target nor its fragment; a destination that
  matches and is tracked is judged as every link is. So a broad pattern cannot hide a broken link to a document
  the repository holds. `--json` lists each link left unjudged so under `untracked_links`, and a line printed
  before the stamp, after `history:`, counts them (UG-7.1). A pattern added is told as what a change stops judging
  (above).
  - **Why not an ignorable C5 code.** A site or a report is a class of targets, not one false positive: an ignore
    entry names one finding by path, address and count, so a generated site would need one entry per link, each
    stale at the next regeneration.
  - **What breaks if this is wrong.** With no such key, a link to a built file is red for good, and the only
    escape, `check_links = false`, leaves every link of a whole Registry unjudged and helps no file outside one.
    Judging a matching path even when untracked would keep it red; skipping a matching path even when tracked would
    let one pattern hide real broken links.
- **A Registry may leave its own links unjudged, visibly.** A Registry
  declaring `check_links = false` (schema 7) has the links written in its files (every file under a
  directory Registry's storage path, a File registry's one file) left out of C5; a link from any other file
  into its files is still judged, target and anchor. `tessr init` and `tessr setup detect` write `check_links = false` for every Registry they discover over
  existing documents (a drafted Registry whose folder already holds a markdown file); a Registry drafted
  over an empty folder is judged from its first link. The judging is off only where it is declared, and
  `tessr status` names every such Registry in a notice (ADR-1.2), with the count of its links C5 would
  refuse at the default branch's commit: an override is a debt the state verb shows, never a silence.
- **A proposed write is judged before it lands** (RUL-115). `check --propose
  <path>` reads the bytes a write would give `<path>` from standard input and judges the working tree with
  them in place, as `check --tree staged --changed` would once they were staged, writing nothing; an
  unregistered candidate the hook's adoption policy would adopt is not refused. It is the language
  server's overlay with the commit's policy, so a tool about to write a file (the agent plugin's
  write-time gate, ADR-21) asks the one gate, never a rule set of its own.
- **`--changed`** gives the full check's verdict on what a change causes, and no other. The editor, the agent hook and
  the commit hook run it.
  - **The rule.** `--changed` refuses every finding that the full check of the Judged tree gives, less the old ones. A
    finding is **old** when the check of the base gives it too, in a file that the change does not hold. The base is the
    commit the change is measured against (**The base**, below).
    - **One finding is known by what it is about**, never by its words. Its message, the expected and the found value
      and the `next:` are not compared.
      - **What is written at a place**: its file, line and column. An unchanged file's lines do not move. A Citation, a
        link or a directive refused in both trees is one finding, whatever its codes: each has one verdict, and an edit
        elsewhere turns `E-CITE-STALE` into `E-CITE-IDENTITY`. Anything else also has its code: a name in its row, a
        candidate, a line of the Moves file, an item of a list.
      - **A name or a file that only had to wait for its number.** Refused as a duplicate (`E-NAME-DUPLICATE`) or as a
        name that is not portable (`E-FORM-PORTABLE`), it is still one finding once the other row or file goes and
        leaves it unregistered, if the change does not touch the Moves file and the file was no Entry's in the base. The
        first refusal hid the second. The other way round is new: a row added elsewhere makes a duplicate of a name that
        was only unregistered. And a line of the Moves file taken back, or an Entry's file put back where it was, can be
        what leaves the name or the file unregistered.
      - **An Entry that no file holds**, `E-ENTRY-UNBOUND`: its Registry and its number, at the path its Ledger row
        records.
      - **A rule of an Entry shape**: the Entry's place, the code, and the key of the shape that the Entry breaks. Two
        missing fields of one Entry stand at one line.
      - **The number of entries of a Registry**, `E-SHAPE-COUNT`: the Registry. It is no finding of the file where it is
        located, so it can be old where the change holds that file.
      - **A finding that counts is old only while its count is no worse**: a Registry over its `max_entries` holds no
        more entries than in the base, and a stale ignore item matches no fewer findings.
      - **What breaks if this is wrong.** Known by its words, an old finding refuses a commit that only moved a line
        above the other row, renamed a file, or edited a `.gitignore`. Known by its code alone, a second missing field
        hides behind the first.
    - **What a list accepts, the base does not give.** So a finding that comes in the place of an accepted one is new.
      The base is judged with the lists that judge the Judged tree, and with each entry that judged the base and that
      the change takes out of its file, an item at the higher count when the change lowers it.
      **What breaks if this is wrong:** an owner lands a list alone, as its notice says, in a commit not yet pushed, and
      their next commit, of any other file, is refused for a finding it did not cause. With the Judged tree's lists
      alone, a commit that removes a debt entry while its finding stands passes the hook.
    - **Never old:**
      - a finding that states no file of the tree, such as one of a ref or of `info/grafts`, one that exits 2, and any
        finding of a run that stops before its last arm. Otherwise a commit that nothing judged passes in silence;
      - an `E-IGNORE-STALE` or an `E-DEBT-STALE`, when the change touches `.tessera/registries.toml` or
        `.tessera/ignore.toml`. An entry added to one list makes one of the other stale, and the lists that judge the
        base would give that finding there too. The entry is removed in the same commit;
      - in a schema bump, a finding of a rule that the new schema brings or changes. A change is a bump here when the
        base's schema is older than the Judged tree's. The build that raises the schema names the codes: for schema 15,
        `E-SHAPE-*` (ADR-1.2). A bump that crosses several schemas takes the codes of each. This build's rules give the
        finding in the base too, where the base's own schema passed it.
    - **In the merge hook, no entry is stale for want of a verdict.** That hook does not judge the identity of a cited
      section (ADR-26.2.18), so it cannot say that such a finding is gone. There an ignore item for `E-CITE-SECTION`,
      `E-CITE-STALE`, `E-CITE-IDENTITY`, `E-CITE-DROPPED` or `E-CITE-HISTORY` is not stale while its file still cites
      its Address and that identity is left unjudged, nor is an entry of `citations.debt` while its file cites any such
      section. A file that `citations.exclude` or `citations.history` matches holds no such Citation. The `post-merge`
      hook judges both.
      **What breaks if this is wrong:** a clean merge that brings a key of the configuration is stopped. Its `next:`
      removes an entry that is needed: the merge then passes, and the full check refuses the finding.
    - **How the base is judged**: by this build's rules, on the Judged tree's branch, against the same Default branch
      and Ledger view, with the configuration that judges the base's own tree, but for the lists. The reader of an older
      released schema maps it first (ADR-6.2).
    - **Where no check can judge the base, nothing is old**, and the full check decides alone, over every file. So it is
      when the base's configuration is refused, when its check stops before C2, as at a Ledger whose initialisation does
      not decide it, or when no release carried its schema, which only Tessera's source repository meets.
    - **A changed file is judged whole**, so a finding it already held refuses the commit that edits it.
    - **The editor's diagnostics** stay the findings located in the open buffers and the changed paths
      (ADR-25.2.6.1).
  - **What is judged.** The whole tree, as the full check judges it, when the change touches a file under `.tessera/`,
    whatever it changes there, and when no check can judge the base. In any other change, C1 to C3, the Moves file's
    lines and each Registry's count over the whole tree, then C4 to C6 over:
    - **three kinds of files, whole**: the changed ones; each that an ignore item or an entry of `citations.debt` names;
      and each that is an Entry's or a Draft's in one of the two trees and not the same one's in the other, as when a
      second file that stated the same number goes;
    - **each file of the scope that a reader fails on**, touched or not: it is always reported
      (ADR-40.2.5);
    - **in every other file**, each Citation of a node the change adds, removes or edits: an Entry's, a Draft's under
      its Provisional id or under the number that its file or its row states (ADR-34.2.11.1), or a Global entry's
      declaring row (ADR-23.2.8); each link whose target is a changed path or a
      directory holding one; and each directive, when the change edits a declaring row.
    - **Why it is enough.** In such a file no list accepts anything. A Citation or a link that the base refuses there is
      old, whatever refuses it next. One that the base passes reads the node or the path it names and what its own file
      is, and nothing else that a commit outside `.tessera/` changes.
      **What breaks if this is wrong:** an item accepts an `E-CITE-STALE`, and a commit rewrites the section it moved
      to. The Citation is now `E-CITE-IDENTITY`, which the item does not name, though no node the Citation names has
      changed. Judged from the names alone, the file is not read, and the default branch turns red.
  - **What it costs.** Each file that a list names is judged at each commit. For the verdict, the base is judged only
    when the full check would refuse a finding outside the changed files, and at the files of those findings alone, with
    the file that each stale entry names; its configuration is read at each commit. The notice of debt that grows reads
    the base for its own files (below). Measured on 2026-12-24 with a prototype, warm, in a 4-core Linux container, a
    commit of one file through the hook: 0.25 s in a repository of 50 entries, 0.39 s with 800, 0.65 s in this one, as
    before the rule; 0.65 s where 500 files are listed as debt, against 0.27 s; a change under `.tessera/` in this one
    5.5 s.
    - **The full check at every commit is refused for its cost**: 0.29 s for 50 entries, 0.86 s for 300, 2.3 s for 800
      and 4.4 s here, for `check --tree staged` alone, against 0.18 s, 0.25 s, 0.32 s and 0.47 s with `--changed`.
  - **What breaks if this is wrong.** Refused by its location alone, one old finding blocks every commit that touches
    the configuration or the Moves file. Dropped by its location alone, a finding the commit causes elsewhere passes the
    hook, and the default branch turns red at the merge: a renamed document deleted later, a line of the Moves file
    taken back, an ignore item left behind by the commit that adds the file a link missed.
  - **C6 reads only the entries it may report** (built on 2026-11-14). Under `--changed`, C6 reads, outlines and
    judges an Entry only when its file is judged whole, and reads the grandfathered entries of `enforce = "new"`
    (UG-14.3) only when it judges one.
    Every C6 finding is located at its Entry's path, and depends only on that Entry's bytes, its Registry's shape
    and form, the grant day its Ledger row records and the configuration's registries; never on another Entry. So
    selecting entries by path before judging gives exactly the findings that filtering by location after judging
    gives: for a directory Registry, each Entry's file; for a File registry, whose rows share its one file, all its
    rows or none.
  - **A finding's path is carried, never parsed back from its location** (built on 2026-11-14). That path is the one the
    finding was located at, held beside the location text, never cut from the text at its first `:` or `#`: a path may
    hold either. Cut from the text, `docs/adr/a:b.md` reads as `docs/adr/a`, and the commit hook drops that file's
    `E-FORM-PORTABLE`, the very finding that refuses the colon, while the full check reports it. The editor's ranges
    read the same path (AC-224): a finding read back from the wire, which carries none, and one located at no path are
    the only ones located by their text.
- **The fix.** `tessr fix` judges the working tree and writes the rewrite of every finding whose
  `next:` names exactly one rewrite
  (a stale Citation's proven Address, a zero-padded lookalike with no segment's unpadded Address); every
  finding whose `next:` offers a choice is left, and counted. A `granted` field whose value is empty or
  another day, on an Entry whose Ledger row records its grant day, has exactly one rewrite, and is written: the field
  line becomes `**<Name>:** <day>`, as `mint` and `sync` write it (UG-14); a value continued onto later lines has no
  one-line rewrite, and is left. The working tree allows the shape findings (drafting), so `tessr fix` runs the
  shape arm on the working tree as a staged tree is judged, for the fix alone: its findings are rewritten or left,
  and never change `check`'s findings or exit code. Otherwise the one rewrite that is certain would be written only
  once it no longer could be, on a tree `tessr fix` never judges. Its scope is each finding's own `next:`,
  so it cannot guess a meaning the user did not choose. `tessr fix --plan` prints the same rewrites as a unified
  diff, which `git apply` applies to files that are UTF-8, and writes nothing; `check` only judges, and writes nothing.
- **`--was <commit>` tells `check` what the work was before git rewrote it** (AC-640). The rewritten commits
  are then judged as ADR-6.2 says, and a verdict that reads no commit of the branch is the one `check` gives without it.
  - **Which commands.** `tessr check`, `tessr fix` and `tessr fix renumber` take it, each with its `--plan` where it has
    one, so the repair a finding names reads what the finding read. `tessr fix confirm` does not: a section renamed
    under an unchanged Address leaves the line right, so nothing is to confirm. It is given once: a second one is
    refused `E-CLI-USAGE`, since two old tips are two questions.
  - **What it takes.** Any name git resolves to a commit. A commit the clone does not hold, or one that shares no
    history with `HEAD`, is refused `E-CLI-USAGE`, its `next:` `find it in the branch's reflog: git reflog`. An ancestor
    of the Judged tree names nothing rewritten, and the verdict is the plain one. With `--changed` or `--propose` it is
    refused `E-CLI-USAGE`: each compares two trees that `--was` would read differently.
  - **What the answer says.** The stamp ends its tree part with `, was <sha12>`, so a green answer shows which question
    it answers.
- **The commit hook**: `tessr setup hooks` writes a fixed three-line `pre-commit` script that runs `tessr system
  pre-commit`, which adopts the staged unregistered candidates if the Desired state's `policy.adopt_on_commit` is
  true (read as absent while a schema bump is in flight, UG-7.5), then runs
  `check --tree staged --changed`, whose output it prints only when it does not exit 0. A passing
  commit prints nothing, and the adoption step prints only when the policy is set; `check`'s own output is one shape wherever it runs. A foreign hook is never overwritten
  (built on 2026-11-24: kept, with a notice unless it runs the gate, ADR-26.2.18; until then `E-HOOKS-EXISTS`).
- **Debt in the gate** (RUL-168, RUL-169). ADR-7.2 defines the four outcomes, exclude, history, debt and
  normal, and the debt finding. The gate reads them so:
  - **A debt finding is never an error.** It changes no exit code, in every tree and under `--changed`, and it is no
    unfinished notice, since no commit refuses it: an unfinished finding in a debt file whose code debt takes is debt in
    every tree. The ignore list applies first: a finding an applying entry accepts is ignored, not debt.
  - **The lists are the tree's own**, as every key is (above). A commit may add a debt entry beside anything else, and
    the notice names it. An entry counts every finding of its file, whichever Registry it is of.
  - **A stale debt entry is a finding**, **`E-DEBT-STALE`**, exit 1: an entry of the Judged tree's `citations.debt`
    naming a file that holds no debt finding. It is located at the entry's string in `.tessera/registries.toml`
    (`:<line>:<col>`), judged on the full check and under `--changed` alike (above). Its message is `<path> is listed in
    citations.debt and holds no finding counted as debt; expected a file that holds debt, found <reason>.`, `<reason>`
    one of `a file with no such finding`, `no such file` and `a folder`. Its `next:` is `tessr fix`, which deletes the
    entry; for a folder, the line below; for no such file, `remove "<path>" from citations.debt in .tessera/registries.toml; if the file moved, write its new path
    in place of the old one in the commit that moves it`. It is never ignorable. **What breaks if this is wrong:** a
    paid file stays listed, and the next regression in it never blocks, new debt in a file that holds none, which
    RUL-168.2 refuses.
    - **No entry is stale while a pattern covers its path**, the file there or gone: one that `citations.exclude` or
      `citations.history` matches, read from the tree's own configuration as the entry is (AC-392).
      The pattern wins (ADR-7.2). So a person who keeps a folder as history after an adoption adds one line and commits.
      The day the pattern goes, the notice of growth tells the findings that come back (below).
      *Refused, as it was*, the line that an adoption prints led to a commit that the hook stops, one more command away
      from passing.
    - **No entry is stale for a file that was not read whole**: `E-CHECK-DEPTH`, `E-CHECK-CONFLICT`, or one that
      ADR-40.2.5 and ADR-40.2.8 name. Nor is an ignore item for those two sections' files.
    - **An entry is stale when its file holds no finding debt takes, counted or not.**
    - *Amended* (built on 2026-11-30): **an entry naming a folder** is `E-DEBT-STALE` with `found a folder.`, since
      debt is held per file (RUL-169.1) and a file added later is not debt until a configuration change says so. Its
      `next:` is `replace "<folder>" in citations.debt in .tessera/registries.toml with the path of each of its files
      that holds a finding: "<path>", "<path>"`, the files under the folder, at any depth, holding a finding debt
      takes and no entry lists yet, in byte order, each a TOML string; with none, it removes the entry. Under
      `--changed`, a change set holding the configuration judges every file under the folder, as it judges the file
      an entry names, so the commit hook prints the line the full check prints.
    - *Amended* (decided on 2026-12-01, built on 2026-12-02; AC-392): **a paid entry stays refused, and `tessr fix` removes it.**
      On a first day, debt entries written while drafting were `E-DEBT-STALE` as soon as a change of template gave
      their citations an Entry to resolve to: the owner had paid debt and was refused, one hand edit per entry. The
      refusal stays. An entry left listed over a file that holds no finding makes the next finding in that file debt,
      new debt in a file that holds none, which RUL-168.2 refuses; a notice would keep the entry for as long as nobody
      reads notices. What changes is who removes it. For `found a file with no such finding`, the
      removal is a rewrite the engine has proven, and it only tightens: the `next:` becomes `tessr fix`, and `tessr fix` deletes the entry's string from
      `citations.debt`. It is the one write `fix` makes to the configuration (ADR-26.2.25.7): `fix --plan` prints it in
      its diff, and `fixed:` counts it. `found no such file` keeps its line, a choice between a removal and a new path,
      and `found a folder` keeps its own: listing a folder's files accepts debt, which no `next:` and no rewriter does.
      And `tessr setup detect` drops, in the diff that changes a template, each entry that change pays, as `tessr
      registry move` rewrites each entry it moves. **What breaks if this is wrong:** as a notice, a paid file stays
      listed and its next regression never blocks; refused with one hand edit each, the commit that pays debt down is
      the one Tessera makes hardest; with `fix` listing a folder's files, a rewriter accepts debt in place of its
      owner.
    - *Amended* (built on 2026-12-07; AC-392, AC-395): **a declaration drops the entries it pays, and
      `tessr fix` removes a paid entry before the first landing too.** A Registry nested in another's folder, as
      `proposals/testing` in `proposals` on swiftlang/swift-evolution, is declared by a second `setup declare`. Before
      the first landing, the first declaration lists as debt every file of the tree that holds a finding (ADR-26.2.25.2),
      those with dead links in the other folder included; the second writes `check_links = false` over that folder, as its
      one writer does (ADR-26.2.21), so those files hold no finding left, and the commit the second declaration's
      `next:` names is refused `E-DEBT-STALE`: 1 entry with `proposals` declared first, 19 with `proposals/testing`
      first, 1 with `proposals/testing` declared after `proposals` had landed. Before the landing, the `next:` of each,
      `tessr fix`, wrote nothing (`fixed: 0 rewritten, 1 left`): its judgement stopped at C1, `E-CONFIG-SOURCE`, where
      `check` judged the tree by its own first configuration. After the landing it removed the entry.
      - **`setup declare` drops each entry its declaration pays**, as `setup detect` does, under the same rule
        (ADR-26.2.21: a `next:` of the route names a command that passes). In the diff that declares, `--plan`
        included, it drops each `citations.debt` entry that the check its declaration would give (ADR-26.2.25.2) finds
        `a file with no such finding`, the reason `tessr fix` removes. It prints `dropped debt: <path> (no finding left)`, `would drop debt:` under `--plan`, one line per entry in the list's
        order, in `setup detect`'s form; `--json`
        lists the paths as `"debt_dropped"`, as `detect` does. An entry found `no such file` or `a folder` is kept:
        each is a choice. The two declarations then write the same `citations.debt` in either
        order.
      - **`tessr fix` judges as `check --tree worktree` does, the first configuration included** (*The commit that adds
        the first configuration*, below). Its write is to the working tree, never to a Ledger, so it is no side effect
        that waits for the landing, and every `next: tessr fix` a check prints before the landing does what it says.
      - **What breaks if this is wrong.** Without the drop, the `next:` a declaration prints is a commit the gate
        refuses, and the owner learns of it from the hook, one refusal per entry. Without
        the first-day judgement, the line that refusal prints, `tessr fix`, writes nothing, and the one way out is a
        hand edit per entry, the act the amendment above removed. The drop never hides debt: its predicate is the
        gate's own, so a file whose entry it dropped and that later gains a finding has that finding refused, never
        new debt in a file that holds none, which RUL-168.2 refuses.
  - **A debt file that moves takes its entry along**, in the commit that moves it. `registry move` and `registry migrate` rewrite every debt entry naming a file they
    rename, in the write that renames it, as they rewrite the `exclude` and `history` patterns. `tessr setup detect`
    carries an entry over the same way (decided and built on 2026-11-29): where the working tree no longer holds a
    path `citations.debt` lists and holds that path's blob at `HEAD`, unchanged, at a new path, as `git mv` leaves
    it, the configuration detect writes lists the new path in the old one's place, and prints `carried debt: <old> ->
    <new>`. A move that also edits is not carried. `E-DEBT-STALE` of such an entry names it: `next: <old>
    moved whole to <new>, which keeps its debt: tessr setup detect`. In the same write, applying ADR-26.2.21's rule
    that `detect` writes no change the gate refuses, `detect` drops each `citations.debt` entry its proposed
    configuration leaves holding no finding, the file present, and prints `dropped debt: <path> (no finding left)`:
    a debt whose citations resolve once the records they cite are adopted is no debt. A file gone is not dropped: it is
    carried over its move, or stays refused.
  - **The base** of a Judged tree is the commit `--changed` measures it against: `HEAD` for the working tree and the
    staged tree, the first parent for `<rev>` and for `--tree default`; there is none on an unborn branch or for a
    root commit. The stamp already names it, so the notice below adds no input to the answer.
  - **Debt that grows is said, never refused.** With a base, for each debt file, `check` judges the file in the Judged
    tree and in the base, each by the configuration that it holds, with one Ledger view. So a file grows with its text,
    and also when a pattern of `citations.exclude` or `citations.history` that covered it goes. A file that none of the
    base's three lists named is left out: the change lists it. Where the base's configuration cannot be read, as in a
    schema bump or a repair, the Judged tree's judges both. A file that `check` cannot read whole is never counted: the
    Judged tree's is refused, and the base's told, `<path> could not be read whole before this change, so what it adds
    to the debt is unknown`. The findings a file adds are the multiset difference of their identities (ADR-7.2), the
    Judged tree's less the base's, each counted as often as it occurs; a path the base does not hold counts none there,
    a file moved whole the old path's. Where a file adds at least one, `check` prints on standard error, after the
    findings and the unfinished notices, one line per file in path order. Standard error, because the notice speaks of
    findings and goes where they go, as `notice[unfinished]` does; every notice about no finding goes to standard output
    (UG-19.4):

    ```
    tessr: notice[debt]: this commit adds 2 findings to the debt of technical_docs/journal.md (14 → 16)
    ```

    `this commit` names the staged tree, `the working tree` the working tree, `commit <sha12>` a revision; the counts
    are the file's totals at the base and in the Judged tree; a count of 1 takes the singular, `adds 1 finding`. A
    commit that pays one finding and adds another prints `adds 1 finding … (14 → 14)`. A file whose debt only falls
    prints nothing. The notice changes no exit code, and the commit hook prints it on a passing commit. Under `--changed` the files read are those holding a debt finding the run judges or a path the
    change set holds; a file whose debt grew holds a new finding in that set, so the lines are the full check's.
    **Its cost** is two restricted runs, each over those files alone, the Judged tree's and the base's, on a commit
    where one of them holds debt, and none on a commit where none does: a debt file whose text did not change can
    still grow, when a section it cites is renamed elsewhere, so the base is read for every file the change set
    reaches, never only for those whose blob changed.
    **On a pull request the Action tells the reviewer** (decided, not built; AC-389): one `::warning` at the first
    finding added, `adds 2 findings to the debt of <path> (14 → 16)`, and the red check that nobody requires, the job
    that ADR-14.2 describes, named `adds 2 findings to the debt: <path>`. A file that the change itself
    lists is told there too, with what the change stops judging.
    **What breaks if this is wrong:** a notice that compared totals would let a commit trade a paid finding for a
    new one in silence; one that read a stored count would need state beside the list; one that refused would be the
    gate RUL-168 declines for debt.
- **An absent Ledger is judged as its initialisation** (RUL-99's reading, generalised). A declared Registry whose Ledger
  ref is absent, in a clone that shows the ledgers were fetched (another declared Registry's Ledger is present, or the
  allocator runs in Local mode), is judged against its **projection**: the initial Ledger commit convergence would write
  for it on a working tree equal to the Judged tree, computed by the same function (every candidate the template
  numbers, or every numbered row, adopted at its stated number with the Judged tree's blob; the counter the greatest of
  `counter_start − 1`, the prefix's floor and the highest adopted number; the prefix recorded). For the Global registry,
  it binds each declaring row but those that a `draft` line names, which are drafted as beside a Ledger. The projection
  is used only when it decides everything the Judged tree gives that Ledger: convergence would write it without refusal
  (no number found twice, none at or below a floor, no prefix another Ledger records, no name the template refuses), every
  candidate in the Registry's storage is one of its rows, is one with no number (above) or is named by a
  `draft` line of the tree's Moves file (ADR-34.2.9), and every Citation of the Registry's prefix, provisional ones aside, names one of its numbers, a number
  its history removed included (ADR-5.2; built on 2026-11-16), whose Citation is then judged removed. Every verdict it
  gives on that Registry is then a positive one (an adopted Entry is bound, a Citation of it resolves, its sections are
  judged as usual), and the Registry's Ledger line names the projection's counter and adopted ids. Otherwise the run
  exits 2, `E-CHECK-LEDGER`, naming what the projection does not decide. An empty storage with no Citation of the prefix
  projects the empty Ledger, which is RUL-99's case. `resolve`, `brief` and the language server read the same
  projection, so a hover never contradicts a diagnostic.
  - **A declaration decides the numbers it never granted** (RUL-175). For a Registry
    the Judged tree declares and the Desired state does not, a Citation of its prefix that names no number of the
    projection, provisional ones aside, is decided: `E-CITE-UNKNOWN`, exit 1, a finding the outcome lists classify as
    any other. No Ledger of such a key can have granted a number since this clone's fetch: `mint`, `adopt`, `sync`
    and convergence read the Desired state alone (ADR-1), which does not declare it, and a Ledger an earlier
    declaration of the key left is in the view and read as it stands, so no projection is made for it. RUL-99's
    reason, a stale clone's exit-1 verdict whose fix is wrong, holds for a Registry the Desired state declares,
    which keeps exit 2; and the precondition that the clone shows the ledgers were fetched stays, since without a
    fetch neither that Ledger nor a floor of the prefix is known. **What breaks without it:** a declaration over
    a folder whose prose cites an id never granted, the case debt exists for (RUL-168), exits 2 before any debt is
    judged, so neither `tessr init` nor `tessr setup declare` can ask about it, nor the hook accept it as debt.
  - **A mark is never projected over** (AC-628). Where this clone saw a head of the
    Registry, an absent Ledger is no Ledger before its first convergence, whether or not the view holds another one: the
    read is refused `E-ALLOC-REGRESSION` (ADR-2.2). Projected, a retired Entry reads as bound, since no file says that
    it was retired. RUL-99 and RUL-109 judge an absent Ledger once the ledgers were fetched; this is the one case they
    leave out.
  - **A run's own fetch shows the ledgers were fetched.** The precondition also holds for a Ledger that the run's own
    fetch of the ledgers (ADR-26.2.8) found absent on the remote, the fetch of a validation and of its plan included. In
    a repository of one Registry no other Ledger can show a fetch, and a refusal whose `next:` is the fetch would lead
    back to itself. That fetch brings the floors too, so the prefix's floor is known.
    - **`--fetched` shows it where Tessera has fetched in this clone**, so a repository's first Registry is judged in CI
      too. Each fetch of the ledgers that succeeds leaves the clone's High-water file, `{}` where the remote holds none,
      and `check --fetched` reads that the file is there. Without the file, no command ever looked for the ledgers: the
      statement is not taken, the run exits 2 with `next: tessr system fetch`, and its stamp does not say `stated
      fetched`. The language server and the MCP door state nothing: they read what the clone's last fetch answered
      (ADR-22.2.5).
    - **What that lets pass.** After the fetch, what a run from the command line lets pass: a tree judged from the files
      alone, where a sole Ledger was deleted. In a clone kept between jobs, also a `--fetched` that is false, when the
      first Ledger started since the last fetch.
    - **The `next:`** of `E-CHECK-LEDGER` is `tessr system fetch` only where no fetch ran, or the fetch failed. Else it
      is that of the item the projection does not decide, and in a tree that drafts it names no `tessr setup converge`,
      refused there: a candidate's is `tessr adopt <file> --plan`, and a Citation's is to cite a number that the
      initialisation adopts.
    - **`resolve` and `brief` judge an absent Ledger as `check` does**, for the Registry of the Address asked alone.
      Where the projection does not decide everything, they give `check`'s finding for that Ledger, its `found` and its
      `next:`. Where no fetch shows, they give `E-CHECK-LEDGER` with `next: tessr system fetch && tessr resolve <the
      Address as typed>` (`brief` for `brief`), whose second command makes its own. `E-RESOLVE-UNKNOWN` stays the answer
      for a number that the Ledger, or its projection, does not hold. `tessr status` reads its counter by the same rule
      (ADR-26.2.4).
    - **A Citation in a file that `citations.debt` lists never leaves the projection undecided.** Convergence writes
      nothing from a Citation, so the projection is made without it, and the Citation is then judged against the
      projection as debt (RUL-168): `E-CITE-UNKNOWN` under `--debt` for a number it does not adopt, never blocking. A
      candidate stays among the conditions even when `citations.debt` lists it, since convergence writes candidates.
    - **What breaks if this is wrong.** Without the first rule, every check of such a repository exits 2 until its
      Ledger starts, and its validation is refused by a gate that `tessr check` does not show. With `--fetched` taken on
      its word alone, a CI job that skips the fetch judges green against ledgers it never looked for. With a debt
      Citation kept in, a repository adopted with debt can read no id until its Ledger starts.

- **No finding is hidden behind another** (built on 2026-11-18; RUL-167.3). Every arm still reports every defect, and
  where one finding changes what another can know, the second is reported with that cause in its message, never
  dropped:
  - *A Citation of a section of an Entry whose form is refused.* An Entry refused `E-FORM-LABEL`, `E-FORM-ANCHOR` or
    `E-FORM-ROWS` keeps the nodes its form still reads, every heading its form labels once and well. A Citation of an
    Address none of them holds is `E-CITE-SECTION`, as for any Entry, its message ending `; the entry's form is refused
    at <location> (<code>), and a heading its repair labels may hold it`, its `next:` `repair the form at <location>,
    then check again: tessr check; if no heading is meant to hold <segment>, correct the address`, the command ending
    its clause (AC-39). A Citation of an Address the refused form gives two nodes is `E-CITE-SECTION` with the same
    clause, `two of its headings hold <segment>`, its `next:` `repair the form at <location>, then check again: tessr
    check`. A Citation of an Address one readable node holds is judged as usual, the identity of its section included
    (ADR-6): that node is the Address's node in the judged tree. `resolve` and `brief` of a section of such an Entry
    refuse with the form's own finding, as before: a read answers a node's bytes, which a refused form does not fix,
    where a verdict needs only the node's title and body. **What breaks if this is wrong:** on the newcomer's clone an
    `E-FORM-LABEL` hid every `E-CITE-SECTION` of the Entry it located: the repair of the label surfaced citations of
    sections that never existed, one commit later. A section left unjudged for its identity while the form is refused
    would surface its `E-CITE-IDENTITY` the same way.
  - *A file that holds a merge conflict.* The marker lines of a conflict (ADR-26.2.18's definition) are read as blank
    lines by every markdown reader of the tree, so `=======` after a line of text is never a setext underline and a
    marker line never ends a row, a section or a paragraph. Each side's lines are read as written, so a defect of
    either side is reported, and the conflict is reported once, `E-CHECK-CONFLICT`. **What breaks if this is wrong:**
    in a File registry of heading rows, a conflict gave `E-FORM-ROWS` beside `E-CHECK-CONFLICT`, a level-1 heading
    read from git's own marker, and its `next:` told the user to make git's text a row heading.
- **A commit that repairs a refused Desired state** (RUL-167.2, RUL-167.10). When validation refuses the Default branch's
  configuration, as last fetched, or its bytes are not TOML, a tree whose own configuration validates is judged by it, as
  every tree is. `check` prints one notice, `tessr: notice[config]: the default branch's configuration is refused (<code>
  at <key>), and this tree repairs it: land it`, its `next:` the landing of ADR-26.2.19's table. Bytes that are not TOML
  state no key: the notice gives `<line>:<column>`.
  - **What the repair stops judging** is read against the newest commit of the Default branch's first-parent history, from
    its tip down to the horizon, whose configuration validated. With none, every item of a list is told. The hook reads
    `policy.adopt_on_commit` from that commit too.
  - **A tree whose own configuration is refused too** is refused at its own file and key, its `next:` about that file. The
    Default branch's refusal is located `<default ref>:.tessera/registries.toml#<key>`, so a `next:` never tells the user
    to repair a key that the working tree holds right. `check --tree default` and `setup validate` keep their own location
    (AC-1, AC-119).
  - **Every act still refuses** until the repair lands, its `next:` `repair .tessera/registries.toml and land it: the
    commit hook judges a repair by its own configuration`.
  - **A schema newer than this tool's** is no refusal to repair (the schema bump, above).
- **A fetch reads the configuration that judges the tree** (AC-381, AC-382) while the Desired state cannot be read, as
  during a schema bump (RUL-208). It holds for the lazy fetch (ADR-26.2.8) and for `tessr system fetch`. In a repair, the
  remote is the one that the working tree names. In a change of mode, the remote and the scopes are those of the mode it
  leaves, so leaving Local mode fetches nothing. A lazy fetch that can read no configuration is a fetch that failed: the
  run answers its first judgement. **What breaks if this is wrong:** a repair that cites one id above the clone's view is
  told that the Default branch's configuration is broken, the very thing it repairs, and the pull request of every repair
  fails at the shipped Action's `tessr system fetch`.
- **The commit that adds the first configuration is judged by its own configuration** (built on 2026-11-18 for a
  default branch with no commit yet; built on 2026-11-24 for a default branch with history; ADR-1.2, "a draft
  carries structure"). When the default branch, as last fetched, holds no `.tessera/registries.toml`, `check
  --tree staged`, `check --tree worktree`, the commit hook and (built on 2026-12-07; AC-392) the
  judgement `tessr fix` plans from judge a tree whose configuration validates by that
  configuration, each Registry it declares as its initialisation, its start judged against the start a
  reinstall's draft takes (ADR-6.2; built on 2026-11-24: so a configuration merged after a clear with an older start
  is refused `E-CHECK-START`, the witness fetched or not), and print `tessr: notice[config]: the default
  branch holds no configuration, and this tree declares the first one: land it`, then the landing `next:`, the row
  of ADR-26.2.3's table the commit being made leaves (`git push origin main && tessr init` on `main` with a
  remote). With no commit yet, the absent Ledger is projected with the day of the commit being made, and the
  commit is judged as if the default branch held every file of the judged tree. A
  remote that the clone records no ref of at all, a hosted repository cloned empty, is a default branch with no
  commit yet in the same sense, the branch `HEAD` names (ADR-26.2.3), whether or not `HEAD` has commits of its own,
  none of them on the remote, once the remote, asked, answers that it holds no branch (ADR-26.2.3; built on
  2026-11-24, the question on 2026-11-25; AC-421). A candidate
  that its initialisation does not adopt, an unnumbered document of a drafted folder, is told (above), and
  `tessr adopt` gives it the next number after the landing (UG-2.1). The hook's adoption, a side effect, does nothing
  until the configuration lands, with a remote as on a branch with no commit yet. Every side effect but a provisional
  mint still refuses until the configuration lands, its `next:` that table's row for where the user stands, and the
  editor's reads answer as AC-222 states. **What breaks if this is wrong:** with the hook installed before the first
  commit, as `tessr init`'s draft installs it (ADR-26.2.3), that commit was refused `E-CONFIG-SOURCE`, and its `next:`,
  land the configuration, named the commit the hook had just refused: a loop whose one way out, `--no-verify`, skips the
  gate.
- **A commit that holds no configuration, while none has landed, gives the hook nothing to judge** (built on 2026-11-24;
  AC-421). Before its adoption, the commit hook exits 0 and prints nothing when the staged tree holds no
  `.tessera/registries.toml` while the default branch, as last fetched, holds none or has no commit yet: located as
  every command locates it while the working tree holds a configuration, else read from the branches the clone's
  remote `HEAD` records name.
  - *Amended* (built on 2026-11-24; AC-421): **the hook asks the default branch, and nothing else, whether a
    configuration has landed.** When the staged tree holds no `.tessera/registries.toml`, the hook locates the
    default branch, and passes with nothing printed only when it finds it and that branch holds no configuration,
    or has no commit yet. Otherwise it judges the commit, and every refusal it gives names a `next:` that gets the
    user out: none leaves `--no-verify` as the only exit. Another branch of the clone, a draft in review or a pushed
    setup branch, is no evidence either way.
    - **Located with a configuration**, in the working tree, else in `HEAD`'s committed tree: as every command
      locates it, the branch `allocator.remote`'s `HEAD` record names, or `project.default_branch` in Local mode.
      An empty remote, which the clone records no ref of, is a default branch with no commit yet (ADR-26.2.3);
      built on 2026-11-25: the hook, like every command, asks a remote it holds no ref of, and reads it as empty only
      when the remote answers that it holds no branch; one that holds branches, or does not answer, is not found,
      and the commit is judged, with ADR-26.2.3's `next:`. Built on 2026-11-25: a remote that does not answer, which
      the branch `HEAD` names records as its upstream as `git clone` writes it, is read by the hook alone as empty,
      as when cloned, with ADR-26.2.3's notice on every commit.
    - **Located with no configuration**, in a clone with a remote: every remote of the clone must have a `HEAD`
      record naming a branch the clone holds, or be a remote the clone holds no ref of and
      that answers it holds no branch, and the hook passes only when none of those branches holds a
      configuration; the clone does not say which remote Tessera reads, so it reads each.
    - **Located with no configuration**, in a clone with no remote, in Local mode: the default branch is a local
      branch, named by `project.default_branch` in a configuration only. The hook reads the branches named by the
      configurations at the tips of the local branches, and passes only when none of them holds one; with no
      configuration at any local tip, none names a default branch and none can hold one, so nothing has landed.
    - **Not found**: a remote with no `HEAD` record, or a record naming a branch the clone does not hold, as a
      single-branch, a shallow or a tag-only clone leaves it. The hook judges, refusing `E-CONFIG-SOURCE` at
      `refs/remotes/<remote>/HEAD`, `the clone records no default branch for remote <remote>, so the hook cannot
      tell whether Tessera has landed`, its `next:` `git fetch <remote> && git remote set-head <remote> --auto`,
      or, when the remote's fetch refspecs do not cover `refs/heads/*`, `git remote set-branches --add <remote> '*'
      && git fetch <remote> && git remote set-head <remote> --auto`. The same `next:` replaces the stale view's
      wherever that refspec gap is the cause (UG-1.4).
    - **Found, and holding a configuration**, a commit whose staged tree holds none is judged: a commit removing
      the configuration is refused as before; a commit on a branch that never held one, forked before the landing,
      is refused `E-CONFIG-SOURCE`, `next: git merge <remote>/<branch>`, `git merge <branch>` in Local mode, which
      brings the configuration onto the branch.

    **A stale record is trusted.** A `HEAD` record naming a branch the clone holds is the default branch for every
    command, so the hook reads it as they do: if it names a branch that holds no configuration while another holds
    one, the hook passes, `tessr status` reads no configuration, and `git remote set-head <remote> --auto` repairs
    both. Detecting it offline needs evidence from other branches, which is what over-refused. **What breaks if this
    is wrong:** read from every branch tip, the pass was refused, with `next: run tessr init, or restore the file`,
    which works in none of them, for unrelated work while the draft's push waits, while a setup branch is in review
    in Local mode, and in a teammate's clone that fetched the setup branch; and a single-branch, shallow or tag-only
    clone of a branch forked before the landing, whose tips hold no configuration, passed silently.

  Once a configuration has landed, every commit is judged as before: one that removes the configuration, and one on a
  branch forked before the landing, whose `HEAD` and index hold none. `check --tree staged` keeps its refusal of such
  a tree, with ADR-26.2.3's `next:`: the user who runs `check` asks what Tessera says of the tree, and it says there is
  no configuration to judge by, while git runs the hook on every commit, the user's unrelated work included. **What
  breaks if this is wrong:** with the hooks installed by the draft (ADR-26.2.3), every unrelated commit of a clone
  whose draft is not committed yet, or was deleted, is refused `E-CONFIG-SOURCE` until a configuration lands, and the
  one way out, `--no-verify`, skips the gate on the commit that adds the configuration too.
- **The move from Local mode to a remote, and back, is one commit** (RUL-167.2). It changes `allocator.remote` and
  `project.default_branch`, as UG-17.4 says, beside any other change. The tree's own configuration judges it. Its Default
  branch and its Ledgers are read where the mode it leaves reads them: at `refs/heads/<default_branch>` when it leaves
  Local mode, at the remote's HEAD when it leaves a remote.
  - **It is refused unless the two modes name one branch**, `E-CONFIG-SOURCE`: leaving Local mode, the clone records
    `refs/remotes/<remote>/HEAD`, and it names `project.default_branch`; entering it, `project.default_branch` names the
    branch that the remote's HEAD names. Either key changed alone is refused at its key, `E-CONFIG-SCHEMA`, with a `next:`
    that makes both changes in one commit.
  - Convergence publishes the ledgers once it lands (UG-17.4). The `next:` of `E-CONFIG-SOURCE` for a working tree that
    locates the Desired state otherwise than the Default branch starts with `if you are moving to remote origin`, and
    gives the way back last.
- **The working tree is judged from `HEAD` to its bytes, as `git commit -a` records them** (built on 2026-11-18;
  RUL-167.2). An Entry's binding in the working tree is proven by the one step from `HEAD`'s tree to the working tree's
  bytes, the untracked candidates added (ADR-26.2.17): a move the index holds, then an edit the index does not, is no
  two steps, since no commit lies between them. Such an Entry is `E-ENTRY-UNBOUND` in the working tree as in the
  commit `git commit -a` would make, and the `next:` of either, where the index holds the exact move, names the order
  that passes: `the index holds its exact move: commit it alone first: git commit -m "Move ADR-1", then commit the
  edit; or bind it: tessr relink ADR-1 docs/adr/ADR-1-one.md`. The staged tree is judged as today, and passes. **What
  breaks if this is wrong:** the working tree read `✓ 0 findings` and `git commit -a` of the same bytes was refused
  `E-ENTRY-UNBOUND` and `E-ENTRY-UNREGISTERED`, against the rule that the working tree's clean verdict means a commit
  of those bytes passes (above).
- *Amended* (decided and built on 2026-12-01): **the findings the
  working tree allows and a commit refuses are named "unfinished".** "Drafting" named two things: these findings, and
  the mode `tessr draft start` declares (ADR-34.2.9), so a drafting branch printed `notice[drafting]` lines unrelated
  to its mode. The draft family keeps the mode, the Provisional ids, the `draft` lines and `notice[draft]`; the
  findings take the name "Unfinished", declared in `src/tessr/manual/words.md` beside "Drafting", whose meaning is now
  the draft family's. "Drafting" is not retired: its seven citations outside its row already meant the draft family,
  and a retirement would have offered `tessr fix name` to rewrite each to the wrong name. The printed lines, each as it
  was and as it is:

  | Where | Before | Now |
  |---|---|---|
  | each finding the working tree allows, on standard error | `tessr: notice[drafting]: E-CITE-FROM: <message>` | `tessr: notice[unfinished]: E-CITE-FROM: <message>` |
  | the verdict's clause | `✓ 0 findings (3 drafting findings a commit refuses)`, `(1 drafting finding a commit refuses)` | `✓ 0 findings (3 unfinished findings a commit refuses)`, `(1 unfinished finding a commit refuses)` |
  | the clause beside the untracked count | `(3 drafting findings a commit refuses; 1 untracked file judged)` | `(3 unfinished findings a commit refuses; 1 untracked file judged)` |
  | `check --json`, `fix --json`, the engine's `/v1/check` and the MCP door's `check` | the list `"drafting"` | the list `"unfinished"`; `/v1/draft`'s `"drafting": true` and `setup`'s `"drafting"` keep their key, the mode's |
  | `tessr explain unfinished` | none | the row of "Unfinished" |
  | `tessr explain drafting` | the findings | the row of "Drafting", the draft family |

  The code's names follow the printed ones (the outcome's list, the notice's renderer, the set of codes the working
  tree allows), so no identifier keeps the old sense. AC-350 and the criteria that quote these lines take them from
  the build. No ledger act is made beyond the binding of "Unfinished": no schema, no migration. **What breaks if this
  is wrong:** a reader of a drafting branch reads `notice[drafting]` as news about the mode he started, and `tessr
  explain drafting` defines a word he did not mean; with the two senses split, each printed word has one row.

## 3. Why

- One gate means users learn one verb and the hook and CI cannot drift apart.
- A commit hook that prints on every pass is read 27 times in 27 commits and then never (measured
  on 2026-10-28): silence on a pass is what makes its output, on a red, read.
- An absent Ledger's first commit is already determined: convergence builds it byte-deterministically
  from the Registry key, the prefix, the counter and the adopted rows, so `check` can compute the commit
  convergence will write without writing anything. Reading every absent Ledger as empty was rejected
  under RUL-99 because a stale clone would get exit-1 verdicts whose fixes are wrong (rewrite a true
  Citation, adopt a file already adopted); the projection keeps that reason, because every verdict it
  gives is positive and anything it does not decide is exit 2.
- Three surprises measured by the first usage audit had this one cause, a plan or a verdict computed
  against the default branch's configuration while the user's working tree held another, and the
  output said nothing (an `adopt --plan` that assigned the wrong numbers, a `detect` against a template
  not yet landed, a `citations.exclude` change judged by the old list). One line removes the surprise
  without weakening the rule.
- One configuration judges a tree, so its verdict is the one that the Default branch gives once it lands. A schema bump, a
  relocation and a form change cannot be judged by what they replace: the documentation refactor's exact moves gave 7
  `E-ENTRY-UNBOUND` and 72 Citation errors under the old configuration, and 1 105 `E-CITE-PENDING` when the new one
  landed first.
- A loosening is told because a refusal stops nobody who may write in the repository, and each one cost two landings.
  What a team needs is that no such change passes unseen, and the pull request shows it. A team that wants a second
  person for each one gives `.tessera/` an owner in its forge.
- Without the Ledger every Citation would read as unknown; a gate that cannot judge must say so, not
  pass.
- **`tessr registry move`:**
  - *A move is refused whole when one Entry lacks a title* (`E-MOVE-TITLE`), never with that Entry withheld: a move
    is one relocation, and an Entry left at its old name would leave the Registry in two conventions under a
    `file_name` that only the others follow. `setup detect`, whose lines are independent proposals, withholds that one file.
  - *The name title reads separators other projects write* (`:`, `–`, `-`, `.`), since it is a file-name proposal the
    plan shows before anything moves; `brief`'s title, a read, strips only the lead `tessr mint` writes.
  - *A pattern list is rewritten one element at a time*: an exclude list is often written one pattern per line with a
    comment saying why, and rewriting the whole value would put it on one line and drop those comments. A `path` or
    `file_name` is one string, its own smallest value, so both edits follow one rule: the smallest value the move
    changes is rewritten as a basic string, in place.
  - *A history pattern is rewritten rather than refused*: a move that left it naming the old path would turn every
    moved file of history back into an ordinary file with no word said, or leave a declaration that matches nothing; refusing
    would make the one verb that relocates a Registry fail on a declaration it can rewrite exactly.
  - *A pattern that would match less is listed, not refused*: matching less is the safe direction, more of the tree
    judged, never less, and the listing says it before anything moves. It is not rewritten to a renamed file's new
    name, since a pattern is rewritten by one rule, its prefix, a function of the pattern and the two paths alone. The
    user fixes that case by editing one string (AC-247).
  - *A pattern that would match more is refused*: no command of Tessera loosens the judging by itself. A person who wants
    it edits the pattern in the same commit, and `check` tells it.
- **The verbose stamp has one fact per line**: each is found by its label, the configuration's is the one that every
  verb prints, and two stamps compared line by line show the one Ledger that moved. No consumer parses the text: the
  Action, the doors and the measurement tools read `--json`.

## 4. Consequences

- **A branch can loosen its own judge, in the open.** One commit may exclude a file and break it: the notice names the
  pattern and the file, and the reviewer decides.
- **A configuration that cannot be read hides the other findings of the run**, since no other judges the tree: one round
  more.
- **Pending citations block cross-branch work**: citing an Entry minted on another branch refuses the
  commit until that branch lands.
- **The hook is bypassable**; CI runs the same `check` where it cannot be skipped.
- **A declaration no longer reds the default branch**: an empty Registry is judged as its initialisation with nothing
  adopted, and a declaration over numbered files as its initialisation adopting them; its Ledger is written once a
  person gives the word (ADR-2.2). Stated limits: in a door that never fetches, a repository's first declaration exits 2
  until its Ledger is started, no other Ledger showing the fetch; the projection of the default branch's commit is
  exactly the first Ledger commit convergence writes, since that adoption reads the same commit (ADR-5); a clone whose
  last fetch predates the convergence that created the Ledger can read green where the real Ledger disagrees, until the
  next fetch (the limit RUL-99 accepted; ADR-26.2.8); a clone that fetched the ledgers without the floors projects
  without them, and convergence, which fetches the floors itself, then refuses `E-ADOPT-FLOOR`, so no number is granted
  twice and only that run's verdict was wrong.
- **Non-goals**: no fuzzy matching anywhere; no refusal log or analytics of caught defects.

## 5. Alternatives rejected

- **`validate --tree` beside `check`.** Two verbs that judge a tree.
- **Accept pending citations on feature branches**, refusing them only on the default branch. The
  hook would need to know its branch, and the default branch could still receive them by merge.
- **Judge a branch's leniency by the Default branch, and its structure by the tree.** No branch loosens its own judge,
  but each kind of change needs its own rule, its own place among the others and its own refusal, and a commit is split for
  an order rather than for a fault.
- **Refuse a loosening beside anything else.** The same two landings, with one rule. An agent that means to hide a
  finding makes two commits instead of one.
- **Judge with the previous schema during a bump.** A compatibility path for every key, kept correct forever. Reading
  a released schema in history (ADR-6.2) and at a foreign tip (ADR-33.2.3) is not this path: it asks where the sections
  of that commit stand, and judges none of its documents, but for the base of `--changed` (section 2), which this
  build's rules judge. No document is judged by an old rule.
- **A bump that declares its own identity baseline.** One commit, but no build checks it: the new one cannot read the
  history the declaration vouches for. A section rewritten on the Default branch by a commit no check judged is then
  taken as what every older Citation meant, and the finding the old build gave is gone for good.
- **A new build that accepts a commit declaring the baseline alone, at the old schema.** The same blind declaration,
  in two landings.
- **An identity baseline written by `tessr init`.** It reaches a bump only until the first commit that edits a
  document, and no repository set up before it gains one.
- **A command that writes the bump.** It would write one line, `schema`, and its commit would meet the same judgement:
  it repairs nothing that the reader does not, and needs it all the same.
- **`converge --desired <rev>`**, converging against a commit not yet on the default branch. It writes a
  shared Ledger for a declaration nobody has merged; if that commit never lands, an undeclared Ledger
  holding active rows refuses every side effect on every clone (`E-CONVERGE-REMOVED`), the hazard reading
  the Desired state from the default branch exists to prevent. A converge run from a throwaway clone whose
  default branch is the unpushed commit is the same act by hand, and is not a supported route.
- **A pre-push hook that converges before the declaring push.** The same write before landing; hooks are
  bypassable; and once branch protection is on, the default branch moves only by a pull request's merge,
  which no client hook sees. Pushing the default branch and the new Ledger in one atomic push fails on
  that last point too.
- **A warning-level state for a declared, adoptable Registry with no Ledger yet.** Tessera has no warnings
  (ADR-1); the projection is that state made a verdict.
- **Two verbs, one for the path and one for the template.** Two plans, two refusal sets and two
  commit shapes for one act: renaming where a Registry's files live.
- **A template change by hand: the configuration first, then exact `git mv`, then `sync`.** It keeps
  every id (the moves are followed), and it is how the measurement and baseline documents were renamed
  on 2026-10-27, but it takes two commits and two pushes, and between them the files carry names the
  declaration no longer renders.

- **Links left to a link checker** (lychee, markdownlint's anchor rule). A relative link is a Citation of
  a path, and `registry move`, which already lists path mentions, needs the gate that sees the one it breaks;
  external URLs stay out, since judging the network is not deterministic.
- **Links as an opt-in arm.** A dead relative link is rot like a dangling id, and a gate that sees it only
  when asked teaches that it is not one; `citations.exclude` and records remain the scope's remedies. The
  per-registry override is the narrow form of the same need: a documentation set adopted with
  years of dead links would red its first commit, so the registries discovered over it start unjudged,
  declared in the configuration and named by `status`, and every other file stays judged.
- **An override with no notice.** A key that silences an arm, read nowhere else, is the warning ADR-1
  refuses, moved into the configuration: nothing would ever show the debt it hides.
- **The one-line stamp kept for a consumer that splits it.** There is none to keep it for (above); a script
  reads `--json`, whose fields name each part, and a text form held fixed for scripts would be the second
  output shape this record refuses for the hook.
- **Ledger heads aligned in a column.** Padding each key to the longest declared one makes every Ledger line
  depend on the other registries: declaring one with a longer key would rewrite every line of every stamp. One
  space keeps each line a function of its own Registry.
- **`check --quiet` for the hook.** A second output shape of the one gate; the hook's silence is the
  hook's own, and `tessr check --tree staged` by hand shows what a passing commit was judged on.
- **A fix plan for every finding class.** A `.md` link target has three repairs and an identity break two;
  a plan picking one would rewrite a meaning the user did not choose. A plan per finding, from its own
  `next:`, is exact by construction.

## 6. Acceptance criteria

- AC-69 — Dangling refused
- AC-70 — One verdict per Citation
- AC-71 — One run, every arm
- AC-72 — `check` never writes
- AC-73 — Determinism
- AC-74 — `--changed` is the full verdict, restricted
- AC-75 — The hook judges what the commit records
- AC-76 — No Ledger, no verdict
- AC-draft-2b4b1f-1 — What a change stops judging is told in one notice, exact on files, and a silent change judges no less
- AC-draft-2b4b1f-3 — A file with no number is refused where the change adds it, and told everywhere else
- AC-draft-2b4b1f-4 — A new storage path moves an Entry's place, and never gives its number to another document
- AC-119 — Judging a schema bump
- AC-537 — The fetch during a schema bump in flight
- AC-615 — A build older than the configuration's schema names its own upgrade, and never asks for nor accepts a lower number
- AC-611 — While a schema bump waits to land, no line of a finding or a notice offers a route the bump has closed
- AC-125 — Relocating a Registry's storage
- AC-126 — A directory Registry becomes a File registry
- AC-131 — Moving a Registry's files
- AC-134 — An absent Ledger is judged as its initialisation
- AC-135 — A declaring commit is judged by its own configuration
- AC-141 — Every verb names the configuration it read
- AC-167 — Relative markdown links land
- AC-168 — Anchors land
- AC-170 — renumber and confirm judge with check's configuration
- AC-171 — A Registry's links may be left unjudged
- AC-173 — The links notice of tessr status
- AC-178 — move leaves untracked candidates
- AC-294 — check --changed judges an entry's shape only when its path changed, with the full check's findings, and a change of the configuration as a full check
- AC-343 — One commit holds any change of the configuration, and a line that waits for a landing says what landing is
- AC-345 — A Registry that holds no Entry is redeclared in one commit, and adopt waits for the landing
- AC-350 — The working tree and the staged tree give the same findings on the same bytes, and the working tree prints each unfinished finding it allows
- AC-370 — A dead link whose target the tree's .gitignore excludes says so, and its next line names links.untracked or tracking the file
- AC-378 — An entry whose form is refused hides no citation of its sections: each one no readable node holds is E-CITE-SECTION, naming the form's refusal
- AC-379 — The marker lines of a merge conflict are read as blank lines, so a conflict gives E-CHECK-CONFLICT and no finding made of git's markers
- AC-381 — A commit that repairs a configuration the default branch holds broken passes the hook when its own configuration validates
- AC-382 — Moving from Local mode to a remote, and back, is one commit that passes the commit hook in the order the guide gives
- AC-383 — The working tree judges an entry moved in the index and edited in the working tree as git commit -a records it, and names the order that passes
- AC-247 — A relocation's patterns are judged at each file's old name, and a pattern a renamed file leaves is listed
- AC-280 — a form change lands in one commit with the citation corrections it requires, judged by the form it declares
- AC-389 — A commit that adds findings to a debt file passes and says so, counting the findings it adds by identity against its base, never a stored count
- AC-392 — A debt entry naming a file that holds no debt is E-DEBT-STALE, on the full check and under --changed alike, and a debt file moved whole keeps its debt
- AC-393 — A list of outcomes judges the commit that changes it, beside anything else
- AC-421 — The commit that adds the first configuration to a repository with history passes the hook, judged by its own configuration, and no next line names that commit again
- AC-524 — A directive that takes nothing out is refused E-IGNORE-UNUSED and one with no reason E-IGNORE-REASON; check counts every directive, which composes with exclusion, history, debt and the ignore list
- AC-533 — A directive on a line that holds a foreign name takes out that one name, and the count counts it once
- AC-518 — A link left dead by an Entry's file that git shows moved has one rewrite, the file's present path, which tessr fix applies
