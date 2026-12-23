# ADR-8 — check is the only tree gate

## 1. Context

A repository's documentation stays honest only if one gate judges it, everywhere the same way: at
commit time, in the editor, in CI. Two gates (a configuration check and a tree check) would let a
hook and CI run different ones. And a gate that judges a tree must say which configuration it judges
with, including on the commits that change the configuration itself.

## 2. Decision

- **`tessr check` is the only tree gate** (RUL-38, RUL-43); `setup validate` judges configuration only.
  `check [--tree default|worktree|staged|<rev>] [--changed] [--json]` runs its arms in order:
  - **C1 configuration**: the Judged tree's own `.tessera/`;
  - **C2 entries**: every Ledger row's state, every file name, every form rule;
  - **C3 unregistered**: every candidate no row resolves to, refused in `staged` and in a commit,
    allowed in the working tree (drafting);
  - **C4 citations**: every Citation of the scope, exactly one verdict each, and every unresolved git conflict of a
    markdown file of the scope, read outside code (`E-CHECK-CONFLICT`, in every tree, ADR-26.2.18);
  - **C5 links** (RUL-113): every relative markdown link and its `#anchor`,
    below;
  - **C6 shapes** (RUL-115): every Entry of a
    Registry declaring an Entry shape, its sections, fields and caps (ADR-21), refused in `staged` and in a
    commit, allowed in the working tree, read with the configuration C2–C4 use.
  Every arm runs and every defect is reported, unless C1 finds the configuration unreadable.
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
    `"link"`, its `column` and its text as `written`. An unused directive's `unread` is empty. A tree with no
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
- **Which configuration: structure from the Judged tree, leniency from the default branch.** C1 judges the
  Judged tree's own `.tessera/`. C2–C4 judge with the **Desired state**, the default branch's configuration, as
  `resolve` and the allocator do, except for **structure**, what a Registry is, where it lives and what its
  addresses are: its declaration or its removal, its prefix, its storage, its Document form and Row form, and the
  schema the configuration is written in. A tree is judged by the
  structure it declares, so a pull request gets the verdict the default branch will give once it lands, never a
  green that the merge turns red. A key that loosens judging (`check_links`, an Entry shape and its `cited_from`,
  `citations.exclude`, `citations.history`, `links.untracked`) is read from a branch only for a Registry that branch declares, and
  `policy.*` never is; any other such change takes effect once it lands, in its own commit, and the documents it
  governs follow, so a branch never grants itself leniency. `citations.exclude` stays such a key: it takes files
  out of the Citation scope, so a branch that set it would silence its own findings.
- **A tightening is read from the tree** (from a usage audit of UG-8.1). Each such key
  is decided on its own, per Registry where it is a Registry's: the Judged tree's value is read when it only
  tightens the Desired state's, else the Desired state's is, as above. A value only tightens when it judges a
  superset of what the old one judged, decided on the configuration text alone:
  - `citations.history` and `citations.exclude`: the tree's list is the Desired state's with entries removed, every
    pattern compared as a string, order ignored; a pattern rewritten, even to a narrower one, is a removal and an
    addition, and an addition loosens;
  - `check_links`: `false` in the Desired state, `true` or absent in the tree;
  - a Registry's `cite_separator`: `"written"` or absent in the Desired state, `"either"` in the tree, which reads
    every token the Desired state reads and more (*amended* on 2026-12-09; decided, not built; ADR-4.2 reads the
    Registry's other id keys from the Desired state);
  - an Entry shape: one added to a Registry that declares none, or a shape that tightens the Desired state's in
    every key (from a usage audit of UG-14.1). The two shapes are compared key by key on their
    parsed values, each default written out (`enforce` `"all"`, `headings` `"open"`, `required` `true`), strings
    byte for byte, lists as sets, and the tree's tightens when at least one key differs and each key is:
    - `enforce`: equal, or `"new"` raised to `"all"`; `headings`: equal, or `"open"` made `"closed"`;
    - `max_lines`, `max_bytes`, `section_max_bytes`, `max_sections`, `max_entries`, and each section's `max_lines`
      and `max_bytes`: equal, added, or lowered;
    - `cited_from`: equal, a subset of the Desired state's, or, for a durable Registry, added where none was (absent,
      a durable Registry is cited from anywhere; a temporary one's default is no list to compare, so it stays
      absent);
    - `sections`: each of the Desired state's sections, identified by its `title` and `label` as written, is in the
      tree's, the Desired state's in the same relative order, its `required` kept or raised from `false` to `true`;
      a section the tree adds is a tightening only where the Desired state's `headings` is `"open"`, since under
      `"closed"` it admits a heading that was refused;
    - `fields`: each of the Desired state's fields, identified by its `name`, is in the tree's with the same
      `value`, its `required` kept or raised, its `values` and `cites` equal or a subset, or `cites` added where none
      was; a field the tree adds is a tightening, since declaring a field changes the value of no other.

    Any other difference, a section or field removed, renamed or given another kind, a list widened, makes the whole
    shape no tightening, and the Desired state's shape judges the tree. The shape is decided as one unit, never key by
    key within it: read in part from each side, it would be a third shape that neither declares. Each rule above
    only adds findings: a required item more, a cap lower, a place fewer, a heading refused that was not, a value
    judged that was not;
  - `policy.*` never.

  A removed pattern can only shrink the set of files the list matches, links judged are judged more, and a shape
  added only adds findings, so the tree read for a tightening never passes what the default branch refuses once it
  lands. The stamp names every key read so, `; tightened by the <tree> tree: <dotted key>…`, so a reader sees which
  configuration judged them. A tightening is no kind of its own: it may ride in any commit, beside a bump, a relocation, a declaration
  or a form change, none of which counts it as another change, and a loosening beside it still takes effect only
  once it lands. The ignore list already works so, read as the intersection of the tree's and the default
  branch's (UG-7.3).
  - **What breaks if this is wrong.** Read from the default branch, removing a history pattern, re-enabling links or
    adding a shape passes on its branch and turns the default branch red at the merge, the green this section
    exists to prevent, and a revert of a loosening behaves the same. For a shape it is worse: a required field added
    to a landed shape passed its branch, turned the default branch red at the merge, and the commit that removes the
    field is a loosening, judged by the shape that holds it, so under required checks no gated commit undoes it
    (verified in a usage audit of UG-14.1). Read too widely, a branch that edits a shape both ways would judge itself by
    the half it loosened; the closed list above, with no tightening for anything it does not name, only ever delays
    a change.
  - **A notice for an edit that mixes tightening and loosening**: such a shape is
    read from the default branch, so the staged tree cannot show what it will refuse once it lands. `check --tree
    staged` and the commit hook, on a branch other than the default branch, as for `notice[draft]` and
    `notice[move]`, then print, in the advisory class of the age and links notices, `notice[shape]: this change edits
    registries.<key>.shape; read from the default branch until it lands, then it refuses <ids>`, the ids those of
    the Judged tree's entries the tree's own shape refuses and the Desired state's does not, a function of the
    tree and both configurations, and changing no exit code. It is worth having there, and only there: a pure
    tightening is read from the tree and its findings are the gate itself, so a notice would repeat them. **What
    breaks without it:** a mixed edit is green on its branch and red on the default branch at the merge, by the
    entries it tightens, with no line telling the author before it lands.
  - **The way back for a team already there.** The commit that fixes the entries the landed rule refuses, which
    its findings name one by one, passes the gate; it is the one gated way, since the removal is a loosening and
    an ignore entry is read as the intersection of the tree's list and the default branch's (UG-7.3). Where that
    fix cannot be written now, the removal lands once outside the gate, by the forge's administrator merge, and
    is then reviewed as any loosening is. With the rule above, a shape tightened on a branch is red on that branch,
    so the state is not reached again through the gate. Read by meaning instead of by text, a pattern
    rewritten to a narrower glob would be accepted at once, but deciding globs' inclusion is a matcher's question no
    two implementations need to agree on; the text rule is conservative and only ever delays a change. This build reads four kinds
  of structural change from the tree, each in a commit that holds no other kind: the schema bump, the relocation,
  the declaration, a prefix change being the declaration's prefix case, and the form change, below. Only the
  judging follows the tree: the allocator, convergence and every side effect read the Desired state (ADR-1).
  - *Amended* on 2026-12-09 (RUL-208): **a fetch is no side effect on what others
    read.** It writes this clone's view alone, so it reads the Coordinate before it fetches and, while a bump is still
    in flight after it, the configuration the bump is judged with (the schema bump, below).
- **The schema bump** (RUL-77): when the Desired state is of an older schema than this tool's, which happens only
  while a bump is in flight, C2–C4 judge a `staged`, `worktree` or `<rev>` tree with that tree's
  own configuration, and the stamp says so. A bump that also changes the Registry set,
  `citations.exclude` or a Document form is refused `E-CHECK-BUMP`: those keys land apart. So is one that
  differs from the Desired state in `citations.history`, `check_links`, `links.untracked` or an Entry shape,
  `cited_from` included (RUL-115), unless the difference only tightens: a commit judged by its own configuration
  never loosens it. A row-form
  change is not refused (RUL-78). The comparison reads the Desired state's `registries.toml` as plain TOML, since
  this tool cannot load it. A bump that changes the horizon is refused `E-CHECK-START` (ADR-6.2), and one that changes a
  Registry's storage path, kind, template or `candidates` `E-CHECK-RELOCATE`, each `next:` landing the bump first, but
  for a start removed or moved back, which keeps ADR-6.2's refusal and its `next:`, `tessr fix`. The rest of a
  `storage` table is not compared: a storage a bump changes is judged as a relocation's
  is, by the tree's own configuration, where an Entry that no longer binds is refused.
  - **A bump from a released schema may carry documents** (AC-draft-3b2d9d-1; decided, not built). ADR-6.2 defines a
    released schema and reads its history, so a document changed beside the bump is judged as in any commit: a section
    it rewrites is `E-CITE-IDENTITY`, a file with no number `E-ENTRY-UNREGISTERED`. The bump itself is one line,
    `schema`. The documents may ride for one reason: a rule the new schema tightens can refuse an Entry the old one
    passed, and the new build can commit its repair neither before the bump, where it judges no tree, nor after a bump
    it refuses. The keys listed above still land apart, since a configuration never loosens its own judging. Tessera's
    own bump carries no document (RUL-213).
  - **The number only rises** (AC-draft-3b2d9d-2; decided, not built). A build that meets a schema newer than its own,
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
    - **A verb that waits never answers as if there were nothing to do** (AC-draft-3b2d9d-1; decided, not built). A
      verb that needs `policy.draft`, or any other key of a Desired state this tool does not judge with, is refused
      like the rest, the staged adoption of the commit hook aside, which writes nothing and says nothing (RUL-208):
      read as its default, the key turns a waiting draft into `holds no line "drafting"`, exit 0. A command that reads
      the Default branch's file alone, as `tessr init` and `tessr setup validate` do, says to land the bump, never to
      set the number that the working tree already holds.
    - **No line offers a route the bump has closed.** Until the bump lands, three kinds of route are refused: a change
      to a key that lands apart, a verb that waits, and an item of the ignore list landed alone. The `next:` of a
      finding or a notice is written for that state, whichever door prints it.
      - **An alternative that changes such a key leaves the line** when another repairs the same finding
        (AC-draft-3b2d9d-1 for a cap, AC-draft-1d70a7-1 for the rest; decided, not built). An Entry over its cap is to
        be shortened, never its cap raised. It is the one action ADR-26.2.24.7 keeps in any state. **What breaks
        without it:** the schema tightens a cap, `check` offers to raise it, `E-CHECK-BUMP` refuses that and asks for
        the bump alone, and the bump alone is refused for the cap: a loop.
      - **Any other closed route says when it opens** (AC-draft-1d70a7-1; decided, not built): `once the schema bump
        has landed: tessr sync --plan`. This one is a detour and no loop. A finding already on the Default branch does
        not stop the commit hook from passing the bump, but for an `E-SHAPE-*`, repaired beside the bump, and an absent
        Ledger, whose line is below (`--changed` says why neither is old). A new one leaves with its document, for a
        commit after the landing. The full check of CI still refuses it: there, the bump's commit takes the document
        out, and a commit after the landing puts it back and adopts it.
      - **A document that a Registry's first Ledger would not adopt leaves the tree first** (AC-draft-3b2d9d-1;
        decided, not built). Where the Registry landed and never converged, that document stops every check at
        `E-CHECK-LEDGER`, the commit hook's of the bump included, and `tessr setup converge` waits for the bump: a
        loop. The `next:` takes the document out of the tree, lands the bump, then puts it back and adopts it.
      - **A number its history gave twice is declared reused in the bump's commit** (AC-draft-3b2d9d-1; decided, not
        built). The other way out, a move of the horizon, waits for the bump. `registries.<key>.reused` may ride
        because it loosens nothing there: its owner writes it, the read that needs it verifies its commit (ADR-5.2,
        RUL-199), and before the Registry's first Ledger nothing else reads it. Once a Ledger stands, that reason is
        gone, and the key's class alone decides.
      - **The state ends when the bump reaches the Default branch**, by a merge, a squash or a rebase alike: the line
        is then the one of any tree. A merge commit that has not landed is still judged with the bump waiting.
    - **`[allocator]`, `[project]` and `[scopes]` are compared too**, as plain TOML after the bump's own renames, so
      a bump that `check` accepts declares the Coordinate and the scopes its fetch read.
    - **What breaks if this is wrong.** Every bump's pull request fails at the shipped Action's `tessr system
      fetch`, in every repository, as it does at schema 14. If a writer read the tree, a mint on a bump's branch
      would write the shared Ledger under a configuration that may never land.
    - Its criterion is AC-537.
- **The relocation** (RUL-92, RUL-104): a tree whose configuration differs from the Desired state only by a
  Registry's storage path, kind (with what the new kind requires) or file-name template, and by the patterns of
  `citations.exclude` and `citations.history` rewritten by the same prefix (each list compared as a
  multiset: the Desired state's patterns, each with the old storage path's prefix replaced by the new, sorted,
  equal to the tree's, sorted, so no pattern is paired with another and two patterns that rewrite to one text count
  twice; a pattern the tree keeps as written under the old storage path matches nothing once the files have moved,
  so it counts as removed, a tightening, and leaves the Desired state's list for that comparison), is judged with
  its own configuration, the stamp naming the
  registries it relocates; anything else alongside is refused `E-CHECK-RELOCATE`. `tessr registry move <registry>
  [--path <path>] [--template <template>] [--plan]` makes exactly that commit: the exact moves
  that keep every id, the storage rewrite and the exclude rewrite, and the rewrite of every markdown link
  destination whose target it moves, to the target's new path in the link's own form (RUL-125: a destination is an
  exact path; a moving Entry's own links are rewritten too, its move still proven, ADR-5.2; a history file and a file
  outside the Citation scope, neither judged by C5, are listed, never rewritten, and so is a prose mention of a
  path), so the commit passes C5 as it passes C2 to C4; an untracked
  candidate (a draft) stays
  where it is and is listed, never a refusal (built on 2026-10-29). It replaced `tessr relocate`, which it
  contains (`--path` alone); one verb moves a Registry, whatever moves. A locator of the other storage kind binds by
  the number it states, with no Ledger write. That number is read through the former declaration, which only the
  first-parent history holds: a clone whose history does not reach it, shallow or holding `info/grafts`, cannot
  judge that Entry, `E-RESOLVE-SHALLOW` (exit 2) with its usual `next:` (`git fetch --unshallow`, or `git replace
  --convert-graft-file` for grafts), never `unbound` and
  never a `next:` naming `tessr relink`, as for a move it cannot follow (ADR-5.4). Once the relocation is on the
  default branch, `tessr sync` from a full clone records each new locator, and every clone binds the Entry from the
  Ledger alone. **What breaks if this is wrong:** read `unbound`, every Entry of a relocated Registry in a CI
  checkout of depth 1 is red until `sync` runs, and the `next:` sends the user to relink an Entry that is
  already bound, a Ledger write that `sync` would have made without a person.
  - *Amended* on 2026-12-07 (to sign): **`storage.candidates` is a storage key like the others.** From the
    adoption of a public proposals repository on 2026-12-07: once its Registry `ercs`, declared with `check_links =
    false`, held entries, a commit setting `candidates = "named"` was judged as an ordinary change, by the Desired
    state's `"all"`, and passed the commit hook. On the Default branch the file it took out of the Registry,
    `ERCS/eip-1.md`, was judged as any file of the repository (ADR-5.2), and its 9 dead links were 9 errors no commit
    had been refused for.
    - **The rule.** `registries.<key>.storage.candidates` joins the keys a relocation may change, beside the storage
      path, kind, template and `exclude`, and the keys a redeclaration of a Registry that holds no Entry may change.
      A tree that changes it is judged with its own configuration and lands alone, as a relocation does; the stamp
      names the Registry as relocated or redeclared.
    - **Why with the relocation.** `candidates`, `file_name` and `exclude` all decide which files are the Registry's,
      and C3 and `check_links = false` read exactly that set. Judged by the configuration
      it replaces, a change of that set is judged on the files it does not change, and its first verdict comes on the
      Default branch, the case a tightening is read from the tree for (UGD-7.1.11).
    - **What breaks if this is wrong.** A commit that passes the hook leaves the Default branch refusing every next
      commit for files it never touched, and the owner learns of them from a red on a branch that changed nothing.
- **A migration writes ids in the prefix the tree declares, and waits for a prefix change to land** (decided
  2026-11-23, built on 2026-12-04).
  - **It refuses while a prefix change is in flight.** `tessr registry migrate`, any pair, with `--plan` or without,
    refuses while the working tree declares the Registry under a prefix other than the Desired state's, whether the
    change is uncommitted or committed on a branch that has not landed. The refusal is `E-MIGRATE-STATE`, located at
    `.tessera/registries.toml#registries.<key>.prefix`, its `next:` `land the prefix change alone first, then plan
    again`, and it writes nothing. A prefix change that has landed and not yet converged refuses nothing: the
    declared prefix numbers the rows, so every Entry binds.
  - **Each row states its Entry's id in the prefix the working tree declares.** That declaration is the
    configuration that judges the tree holding the file, as it judges a relocation (above). While the refusal holds,
    it is the Desired state's prefix too. Once a draft carries structure (ADR-1.2, the second step), the refusal
    lifts and the same rule writes the prefix the draft declares.
  - **A row's title is its document's name title** (UG-16.2): the root title heading's text less an id lead for the
    Entry's own number. The lead is read in the prefix the working tree declares, in the Desired state's, in each
    former prefix of the Registry (ADR-1.2), or as digits alone. A prefix is followed by `-` in a lead, so at most one
    prefix matches. In a Registry whose former prefix is `CRIT`, `# CRIT-14 — Title` becomes `## REQ-14 — Title`. A
    lead naming another number is kept whole, and an empty name title refuses the plan, `E-MIGRATE-FORM`, as before.
  - **Why refuse rather than write the declared prefix.** `check` refuses a commit that holds a prefix change beside
    a relocation or a form change (`E-CHECK-DECLARE`: a declaration lands alone). Applied, the migration would delete
    every Entry file for a tree no gate passes, and restoring them by hand would be the only way out. Refused, its
    `next:` names the order that passes, as every refusal that splits a configuration change does (below).
  - **What breaks if this is wrong.** Rows written in the Desired state's prefix, while the tree declares another,
    state a prefix the tree's configuration does not read: a landed prefix no Ledger records yet binds nothing, so
    every Entry is `E-ENTRY-UNBOUND`. A title kept whole carries the old id into every row, as `## REQ-14 — CRIT-14 —
    Title`. That `CRIT-14` is a former prefix token `check` refuses as written, and the rewrite `tessr fix` makes
    leaves the id twice in every row's title for good.
- **A Registry that holds no Entry is redeclared, not relocated** (from the dry run on a private documentation repository of 2026-11-16). A Registry whose Ledger holds no row, or which has no Ledger, has no Entry for a relocation to keep.
  A tree whose configuration changes such a Registry's table, its key and prefix kept, is judged as a declaration of
  it: C2–C4 with the tree's own configuration, the storage path, kind, template, `exclude`, Document form, Entry
  shape and `check_links` free to change in one commit, nothing else alongside (`E-CHECK-DECLARE`). Its Ledger, when
  it has one, is read as it stands, so the files of its new storage are candidates for `tessr adopt`, but for a
  Ledger that has granted no number, which is judged as its initialisation (below). `tessr
  registry move` of such a Registry writes `check_links = false` when the new folder holds a markdown file, as `tessr
  setup declare` does (ADR-26.2.19), and removes the old storage folder when it holds no file.
  - **Its wording** (built on 2026-11-17). The stamp and every message that names the parts of a judged change say
    `redeclares <key>`: `configuration: staged (redeclares adr)`, and `E-CHECK-DECLARE`'s `the judged tree redeclares
    adr and also changes citations.exclude`, never `declares adr`, which names a Registry the default branch lacks.
  - **Its move leaves the old folder's files where they are** (built on 2026-11-17). A Registry with no entry has
    nothing to migrate, so `registry move` never refuses it `E-MIGRATE-STATE` for the files its old folder holds:
    it moves none of them, lists each as `stays: <path> (no entry: adopt it where its registry is, or move it
    yourself)`, and removes the old folder only when it holds no file.
  - **The commit hook adopts nothing a change in flight would number** (built on 2026-11-17). With
    `policy.adopt_on_commit`, the hook withholds every candidate of a Registry whose `storage` table the staged
    configuration changes, as `tessr adopt` refuses it `E-ADOPT-CONFIG` (ADR-26.2.21), printing `withheld <path>: the
    commit changes registries.<key>.storage; adopt it once the change lands`, and writes no Ledger for it.
  - **An unregistered candidate of a storage in flight names the order that passes** (built on 2026-11-17). In a
    staged tree or a commit, `E-ENTRY-UNREGISTERED` of a candidate of a Registry whose `storage` table the Judged
    tree's configuration changes against the Desired state cannot be cleared by `tessr adopt`, which refuses
    `E-ADOPT-CONFIG` until that change lands. Its `next:` lands the change without the file, then adopts it, in the
    rows of ADR-26.2.19's table, the message `Change the storage of <key>`: on the default branch with a remote,
    `git restore --staged -- <path> && git commit -m "Change the storage of <key>" && git push <remote> <branch> &&
    tessr adopt <path>`; in Local mode, without the push; on another branch, `git restore --staged -- <path> && git
    commit -m "Change the storage of <key>", then land that commit on <branch> (merge or pull request), then tessr
    adopt <path>`; in Local mode on another branch, `(merge or cherry-pick)`. Several such candidates are named in
    one `git restore --staged --`, in path order, and adopted in one `tessr adopt`; a File registry's candidate rows
    name its storage file once. This route is the staged tree's: the restore has nothing to unstage in a commit, so
    for a commit, as CI judges one, the `next:` is `land the change to registries.<key>.storage without <path>
    first, then tessr adopt <path>`. Any other `E-ENTRY-UNREGISTERED` keeps its `next:`.
    - *Amended* on 2026-12-08 (to sign): **the restore names only what the staged tree brings.** From the
      build of the adoption audit's fixes, where a staged change of `exclude` alone gave a candidate the Default branch
      already held `git restore --staged -- <that file>`, a restore with nothing to unstage, read as "this file is part of
      the change". A staged tree places each candidate of the route by what git can do with it. One whose index
      bytes differ from `HEAD`'s, or that `HEAD` lacks, is **staged**: it goes into the restore, which unstages it,
      so that the commit hook, judging the changed paths, does not judge it. One that `HEAD` holds and the Default
      branch does not, brought by an earlier commit of the branch, is **carried**: no restore can leave it out, so
      the landing reads as a commit's, `land the change to registries.<key>.storage without <path> first`, after
      the commit; a carried candidate edited and staged is in both. Any other, which the Default branch
      holds and `HEAD`'s own configuration already refuses, needs nothing: it was there before the change.
      The route is `[git restore --staged -- <staged> && ]git commit -m "Change the storage of <key>"`, then the landing (the push, the merge, or the carried form), then `tessr adopt <path>… --plan` of
      every candidate of the three the changed storage keeps, in path order; with none, the landing ends it. A File
      registry's storage file is restored once when any of its candidate rows is staged. A commit's route is
      unchanged. **What breaks if this is wrong:** with the restore kept for a file `HEAD` already holds, the reader
      is told the file belongs to the change, and on another branch the route lands that file with the change, which
      the landing's check then refuses with the commit's route: the `next:` leads to a second refusal.
    - **A file that the change alone makes a candidate is kept out of the Registry first.** `HEAD` holds the file, and
      its own configuration does not make it one: the new path, template or `candidates` does. No restore can leave it
      out, `tessr adopt` waits for the landing, and a protected default branch refuses the tree that would land. So the
      `next:` lands the patterns that exclude it, in the words of a split configuration change (above): on another
      branch, `land the patterns "dec/notes.md", "other/guide.md" added to registries.dec.storage.exclude alone on main
      (merge or pull request), then this change`; on the default branch with a remote, `commit the patterns … alone and
      push it to origin main, then commit this change and push it`. Each pattern is the file's path from the storage
      path the change declares, its wildmatch characters escaped, in path order. A pattern that names a file outside
      today's storage matches nothing, and one that also matches an Entry's file leaves it bound, so the first landing
      passes the gate alone.
      - A file that `HEAD` binds to an Entry is never excluded. It is a candidate because the change gives the Entry's
        locator to another file: `DEC-1` is recorded as `a.md`, under `docs/dec`, and under the new path `docs` that
        locator is `docs/a.md`. While such a file is left, the `next:` gives the Entry a locator of its own first: `land
        the rename of docs/dec/a.md, whose place docs/a.md takes, alone on main (merge or pull request), run tessr sync,
        then make this change again`. Renaming `docs/a.md` is no way out: its history still holds that path, and the
        Entry is then unbound. **What breaks if this is wrong:** with the Entry's file excluded, every check passes and
        `DEC-1` is another document.
      - It is the one `next:` of every `E-ENTRY-UNREGISTERED` of that Registry, in a staged tree and in a commit, whose
        first parent stands for `HEAD`, until no such file is left. The route above then holds for the rest.
      - For a Registry whose Ledger has granted no number, it names those files alone that keep the projection (below)
        from deciding: one the template does not number, and each of those that state one number.
      - A File registry excludes no row, so the `next:` of its row lands the change without it: `land this change
        without the row RL-2 of docs/more.md on main (merge or pull request), then write it back and adopt it: tessr
        adopt docs/more.md#RL-2 --plan`.
      - An excluded file is numbered later by the route `E-ADOPT-OUTSIDE` names: its pattern is removed, that lands
        alone, and `tessr adopt` numbers it.
      - **What breaks if this is wrong.** A `next:` that says to commit and land the change is refused by the hook, and
        by CI where the hook is not installed. Behind a protected branch no route is left.
  - **A Registry whose Ledger has granted no number is judged as its initialisation** (decided and built on
    2026-11-29). A Ledger has granted no number when no epoch of it records a row and its counter is
    `counter_start − 1`. A tree that redeclares such a Registry, of a File or a directory storage, the Global
    registry aside, is judged against the Registry's projection, as an absent Ledger is (below): every candidate of
    its new storage that its template numbers, adopted at its stated number. The projection is used only when it
    decides everything, on the conditions an absent Ledger's states; otherwise the Ledger is read as it stands,
    and the route above holds.
    - **After the landing.** The first convergence of the landed change, by `tessr setup converge` or the first
      side effect, writes the projection as the Ledger's next commit, adopting from the landed commit, as it writes
      an absent Ledger's first commit (ADR-5.2). It is a grant like any other, by compare-and-swap (ADR-2.2). When the
      Ledger has granted a number since this clone fetched, the projection no longer applies: the Ledger is read as
      it stands, and each candidate is judged as any unregistered candidate is, its `next:` `tessr adopt <path>`,
      which refuses `E-ADOPT-NUMBER-TAKEN` for a number another clone took. While the change is in flight, a mint
      in the clone that holds it is refused `E-MINT-NUMBERING`, since the new storage's files are another numbering
      of the prefix outside the Desired state's storage. The identity of a cited section is judged as ADR-6.2 says
      of a projection: the adoption commit is the landed one.
    - **Why judge it as a declaration.** A Ledger with no grant has nothing a commit gate protects: no Entry to keep
      bound, no number to give twice. The route above, applied to files moved by `git mv`, lands the deletion of the
      old paths with the configuration, so the Default branch holds none of the documents until a second commit
      adds them, and the clone holds them untracked in between. The route above keeps its place for a projection
      that decides nothing, such as an unnumbered candidate or a number stated twice.
    - **The test.** On a clone whose Registry `adr` is declared at `docs/adr` and converged,
      its Ledger with no row, three records `adr-001-…` to `adr-003-…` moved into `records` by `git mv`, `tessr
      registry move adr --path records` and `tessr setup detect adr`: `tessr check --tree staged` exits 0, its stamp
      naming `redeclares adr` and the projection's counter 3, and the commit hook accepts the commit. After the push,
      `tessr setup converge` adopts `ADR-1` to `ADR-3` at their paths, one Ledger commit, and `tessr check --tree
      default` exits 0. With a mint made into `adr` from a second clone before the push, the staged check still
      exits 0, the fetched check of CI refuses each candidate `E-ENTRY-UNREGISTERED`, and the adoption of the one
      the mint's number names is refused `E-ADOPT-NUMBER-TAKEN`. With an unnumbered file in `records`, the verdict
      is today's: `E-ENTRY-UNREGISTERED` and the route above.
    - **What breaks if this is wrong.** A projection read while another clone grants a number gives the commit a
      positive verdict its landing does not keep: the Default branch reds until `tessr adopt` runs, and CI's fetched
      check is what refuses it first. No number is ever granted twice: the projection writes nothing, and the
      adoption that follows the landing is a compare-and-swap that refuses a number taken.

  **What breaks if this is wrong:** moving an empty Registry onto its documents takes three commits in an order no `next:` names, the
  `exclude` that keeps a README out lands after the adoption that numbers it for good, and the links of documents
  nobody has adopted yet red the first commit.
- **The declaration**: a tree whose configuration differs from the Desired state
  only by the registries it adds (a `[registries.<key>]` table, its `storage` table included, under a key
  and a prefix the Desired state does not declare), and by the prefix of a Registry it keeps or of the Global
  registry, is judged by C2–C4 with its own configuration, the
  stamp naming the registries it declares and edits. **The prefix case**: the Ledger already records the old
  prefix, so in the tree that changes it the old prefix is a former prefix (ADR-1.2), and the commit that changes a
  prefix carries the rewrite of every old token; a new prefix another Ledger records is refused
  `E-CONVERGE-PREFIX`, as convergence would refuse it once landed, and the Ledger records the new prefix only when
  convergence runs on the landed change. A new Registry has no Ledger yet, so it is judged as its
  initialisation (below). Any other configuration change alongside is refused `E-CHECK-DECLARE`: a
  declaration lands alone, never with a bump or a relocation. Only the judging changes: the allocator,
  convergence and every side effect still read the Desired state from the default branch (ADR-1).
- **A refusal that splits a configuration change names an order that passes, and what landing is** (from the
  dry run on a private documentation repository of 2026-11-16; built on 2026-11-16, but for `E-CHECK-BUMP`, whose `next:` names the bump before a
  change to `citations.exclude` or `citations.history`, since this build reads no configuration of the schema before
  it). The `next:` of `E-CHECK-DECLARE`, `E-CHECK-RELOCATE`,
  `E-CHECK-FORM` and `E-CHECK-BUMP` lists the parts in the order in which each passes its own gate: a change to
  `citations.exclude` or `citations.history`, and the patterns added to a Registry's `storage.exclude`, first, since
  the judgement of a declaration, relocation or form change reads those lists over the whole Registry and is refused
  while a path they will exclude cites a number its initialisation does not decide, or stands as an unregistered
  candidate, a tracked `README.md` for one; then the declaration, relocation, form change or bump; then every other
  key. Patterns added to `storage.exclude` alone are none of those changes: they pass the gate as an ordinary
  configuration change. A declaration splits none of the three outcome lists from itself: it carries the entries it
  adds to them (Debt in the gate, above), so its `next:` names every other key after it, and only
  a relocation, a form change and a bump land the lists first. **A bump always comes first** (built on 2026-11-17): while a bump is in flight this build cannot
  read the Desired state's schema, so no other part, an exclusion included, can be judged before the bump lands;
  `E-CHECK-BUMP`'s `next:` names the bump, then the exclusions, then every other key. It says what landing is where the user stands: committed
  and pushed to the default branch with a remote, committed in Local mode, merged into it from another branch, the
  rows of ADR-26.2.19's table. A part is landed once the Desired state holds it, so a second part committed on top
  of an unpushed first is judged against the default branch still, and refused again. **What breaks if this is
  wrong:** a user follows the `next:` exactly and is refused again, four times in the dry run, until they find the
  order and the push by hand.
- **The form change** (decided on 2026-11-11, from the review of UG-8.2): a tree whose configuration differs from the
  Desired state only by the Document form or the Row form of registries it keeps (the `document` and `rows` tables
  of a `registries.<key>`; `[global].rows` is no form change, and a `rows` table that changes with a storage kind
  belongs to that relocation) is judged by C2–C4 with its own configuration, the stamp naming the registries it reforms. Its documents
  may change in the same commit, and they must: it carries the citation corrections the new form requires.
  - A form change is no leniency: it changes what an Address means, and every Citation is still judged, under the
    form the tree declares, so the commit's verdict is the one the default branch gives once it lands.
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
  - Any other configuration change alongside is refused `E-CHECK-FORM`, which lists every dotted key that differs:
    a form change lands alone, never with a bump, a relocation or a declaration. A commit history holds that
    relocated a Registry and changed its Document form, made before this rule or without the hook, is still read as
    a form change: its step is a form step (ADR-6.2), and its Citations get the verdicts the same change gives in two
    commits.
  - Under `--changed`, as in the commit hook, the full check judges a form change (`--changed`, below): the Citations a
    form moves sit in files the commit need not touch.
  - **A form step the follower cannot prove breaks there**, as any step does: its Citation is `E-CITE-IDENTITY` with
    the named choice unless a confirmation or a section move covers it. No older reading is kept for steps an
    earlier `migrate` made without `section` lines (ADR-1.2, nothing kept for compatibility before the first
    release; this repository holds none since its readable boundary).
  - A heading row a Row form re-keys is followed when its heading line and body are unchanged and it binds by the
    number it states, and its sections follow it by the same rule; a re-keying that rewrites the heading line is
    followed only through the `section` lines `registry migrate` writes or `tessr fix renumber` records.
  - **What breaks if this is wrong.** Judged by the configuration it replaces, a form change must land alone, and
    the default branch and every open pull request are red until a second commit corrects the citations, since a
    commit that carries the corrections is judged by the old form and refused: the green the merge turns red that
    this section exists to prevent. Judged by its own form with no exact rewrite across the step, every moved
    Citation would read `E-CITE-SECTION` and be corrected by hand.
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
- **Every verb names the configuration it used**. Every verb
  that plans or judges states in one line the source it really read, never a uniform claim: the
  default branch's commit for the verbs that read the Desired state (and, when the working tree's
  `.tessera/` files differ from that commit's, which ones), the Judged tree's own for `check`,
  `resolve` and `brief` during a bump, a relocation, a declaration or a form change, both for `registry migrate` and `registry move`,
  and the working tree for `setup detect`, which proposes declarations against it. For `check` it is the
  second part of the stamp's line, in short (ADR-26.2.20), and under `--verbose` the stamp's second line, that same
  line; either is present whenever a configuration was chosen (a run stopped before
  choosing one, in a shallow clone or on an unreadable configuration, names the arms it did not run). The rule
  that the default branch is the authority stays; what changes is that no output hides which configuration made it, and none claims
  the default branch for a verb that did not read it.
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
  before the stamp, after `history:`, counts them (UG-7.1). The key loosens judging, so it is read as the other such keys are (below): a pattern added takes effect
  once it lands, a pattern removed is a tightening.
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
  into its files is still judged, target and anchor. The key is read as C2–C4 read the configuration, so a
  declaring commit is judged by its own and a Registry declared with the key never reds on its first
  commit. `tessr init` and `tessr setup detect` write `check_links = false` for every Registry they discover over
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
  - **The rule.** `--changed` refuses every finding the full check of the Judged tree gives, less the old ones, and less
    two that only change how an old one is refused (**Every other change is judged from what it touches**, below). A
    finding is **old** when the change does not hold the path it is located at, the check of the base gives it too, and
    the run could judge everything. The base is the commit the change is measured against (**The base**, below).
    - **The base gives it too** when it gives the same code, at the same location, with the same message. The expected
      value, the found value and the `next:` are not compared.
      - Each is compared as the judge first wrote it, before the words and the `next:` of a change in flight are put on
        it. The `E-ENTRY-UNREGISTERED` of a file that a staged `storage.exclude` takes out says nothing of an adoption,
        where the one `HEAD` gives does: it is old all the same. **What breaks if this is wrong:** the
        commit that the `next:` asks for is refused for the finding that the `next:` answers.
      - **A line and a column that a message gives in another file are not compared.** The path there is, and so is the
        rest of the message. Two messages give one: that of `E-NAME-DUPLICATE`, where the other row is, and that of the
        `E-CITE-SECTION` of an Entry whose form is refused, where the form is refused. The other codes that name a
        second place, such as `E-CHECK-CONFLICT`, `E-MOVES-CONFLICT` and `E-FORM-ROWS`, do so in the found value. A
        message written later follows the same rule. **What breaks if this is wrong:** a line of prose added above a row
        refuses the commit for a duplicate that was there before, in a file the commit does not touch.
      - A message can name the tree judged, as those of `E-ENTRY-UNBOUND` and `E-LINK-TARGET` do, or depend on whether
        the Ledgers were just fetched, as that of `E-CITE-UNKNOWN` does. So the base is judged under the Judged tree's
        name, the one `--tree` gives it, and with its fetch state, and both messages read alike. The base takes that
        name in its messages alone: its commit and its configuration stay its own, but for the lists (below).
      - A location alone does not decide: two missing fields of one Entry stand at one line.
      - A count is part of the message. So a commit is refused when it changes the number of entries of a Registry and
        leaves it over its `max_entries`, or clears one more finding of an ignore item that was stale already.
      - **The base is judged with the lists that judge the Judged tree**: the outcome lists and the applying items of
        the ignore list, whichever they are. To them is added each entry that judged the base and that the change takes
        out of its file, an item at the higher count when the change lowers it. So a finding both trees hold is old when
        the two trees differ only in which lists judge them, and new when the change removes what accepted it.
        **What breaks if this is wrong:** an owner lands a list alone, as its notice says, in a commit not yet pushed.
        Their next commit, of any other file, ends the outcome-only change, and is refused for a finding it did not
        cause. With the Judged tree's lists alone, a commit that removes a debt entry while its finding stands would
        pass the hook, and turn the default branch red.
      - **What a list makes stale is asked of the base's own lists.** When the change touches
        `.tessera/registries.toml` or `.tessera/ignore.toml`, an `E-IGNORE-STALE` or an `E-DEBT-STALE` is old only when
        the check of the base gives it with the lists that judge the base itself. When it touches neither, the lists
        above decide these two as they decide every finding. They are the only findings that a list causes: any other
        finding a list can only accept, or stop accepting.
        **What breaks if this is wrong:** an ignore item is added for a finding that debt already accepts, or a pattern
        of `citations.exclude` or `citations.history` for a file that an ignore item names. The change makes the older
        entry stale. Asked with the new lists, the base gives that finding too, the hook passes the commit, and the
        default branch turns red. Asked of the base's own lists in every commit, a finding that the end of an
        outcome-only change alone brings back refuses a commit that touches no list, and its `next:` removes an entry
        that is needed once it lands.
    - **A run that could not judge everything never passes.** Nothing is old in a run that stops before its last arm,
      and neither is a finding that exits 2, or one located at no path, such as a ref or `info/grafts`. An
      `E-ENTRY-UNBOUND` stands at the path its Ledger row records, where the tree holds no file, so it can be old.
      **What breaks if this is wrong:** `HEAD` gives an absent Ledger too, and an Entry whose state needs history the
      clone lacks. The hook would drop the one finding that says so, and a commit nothing judged would pass exit 0 in
      silence, the one outcome a gate must never give. The price is that such a clone commits nothing until the
      finding's `next:` is run, a commit that cites nothing included.
    - **The base is judged by this build's rules**, with the configuration that judges the base's own tree, but for the
      lists (above). When that configuration is of an older released schema, the reader of that schema maps it first
      (ADR-6.2). The base is judged on the Judged tree's branch, so its drafts are allowed as the branch's are, and
      against the same Default branch and Ledger view.
    - **In a schema bump, a finding of a rule that the new schema brings or changes is never old.** A change is a bump
      here when the base's schema is older than the Judged tree's. Schema 15 changes only the caps of C6 (ADR-1.2), so
      in a bump to it, no `E-SHAPE-*` is old. The build that raises the schema names the codes of the rules it changes,
      and a bump that crosses several schemas takes the codes of each.
      **What breaks if this is wrong:** this build's rules give the finding in the base too. Under `enforce = "new"`, an
      old Entry that grew passes under schema 14 and is refused under schema 15. Taken as old, that finding is dropped
      by the hook, the bump lands, and the default branch turns red. The price is that an `E-SHAPE-FIELD` that schema 14
      already gave refuses the bump as well, as the full check does.
    - **Where no check can judge the base, nothing is old**, and the full check decides alone: the base's configuration
      is refused, its history is cut, or no release carried its schema, which only Tessera's source repository meets.
      Each finding of the tree then refuses the commit, one that was there before included.
    - **A changed file is judged whole**, so a finding it already held refuses the commit that edits it.
    - **The editor's diagnostics** stay the findings located in the open buffers and the changed paths
      (ADR-25.2.6.1).
  - **The full check judges a change of what judges.** It runs under `--changed` when the change touches a file under
    `.tessera/`: the configuration, the Moves file or the ignore list. Such a file moves verdicts in files the commit
    need not touch, by a declaration, a prefix, a storage path, a form, a list, a line that binds an Entry or states a
    section's identity, or an item that waives a finding. The path decides, never the kind of the change, so a key added
    later needs no rule of its own. The commit that ends an outcome-only or a list-only change by adding another file
    needs no full check: a finding its lists no longer accept is in both trees, and old.
  - **Every other change is judged from what it touches**, and pays for no full check:
    - C1 to C3 and the Moves file's own lines are judged over the whole tree, as under the full check, since the state
      of each Entry is read there in any case. An unbound Entry's finding is located at the path its Ledger row records,
      a colliding name's at either file and a duplicate name's at the later row, so where it is located never says what
      caused it;
    - C4 judges the Citations of the changed files, and each Citation, wherever it stands, of a node the change adds,
      removes or edits: an Entry's, a Draft's under its Provisional id, or a Global entry's declaring row (ADR-23.2.8).
      When the change edits a declaring row, it judges the directives of every file too, since a directive on a line
      whose one name is no longer declared takes nothing out;
    - C5 judges the links of the changed files, and each link whose target is a changed path or a directory holding one;
    - a file that an ignore item or a debt entry names is judged whole, in both trees, when the change holds it, holds a
      path it links to, edits the row of a name it cites, or edits an Entry that a Citation of it names in either tree,
      whatever node of that Entry the change edits. An Entry that a `section` line alone leads to is not one of them:
      the line, not the node, then decides the Citation's verdict. `E-IGNORE-STALE` and `E-DEBT-STALE` then follow the
      rule above as every finding does. In either tree, since a name the change stops declaring leaves no Citation in the
      Judged tree. **What breaks if this is wrong:** an item accepts an `E-CITE-STALE`, so the full check of `HEAD`
      passes; a commit rewrites the section it moved to, the finding becomes an `E-CITE-IDENTITY` that no item accepts,
      and the default branch turns red with no word of the hook. One rule serves both lists: debt accepts the new
      finding too, but the entry can also turn stale, and the notice of debt that grows reads the same files;
    - so two findings that are new by the rule above are left out, each at a place the base already refuses, where the
      full check stays red:
      - a Citation that the base already refuses, in a file that no ignore item and no debt entry names, may change its
        refusal by an edit of another node, as from `E-CITE-STALE` to `E-CITE-IDENTITY` when the section it moved to is
        rewritten: the full check says it, and the hook does not, since no node the Citation names has changed;
      - an old dead link whose message a changed `.gitignore` alone rewords passes the hook, since neither its file nor
        its target has changed.
  - **What it costs.** The base is judged only when the full check would refuse a finding outside the changed files, and
    at the files of those findings alone, with the file each stale item or entry names. The two lists add the Citations
    of the files they name that cite an Entry the change edits, and of no other file. A commit on a tree with no such
    finding never pays for it; a tree that holds an old unbound Entry pays for it at each commit. Measured on 2026-12-23
    with a prototype that did not judge the two staleness findings, on this repository, warm, in a 4-core Linux
    container: an ordinary commit 0.8 s to 1.0 s, as without the rule; a change under `.tessera/` 3.9 s, the full
    check's time, against 0.6 s; an ordinary commit refused after its base was judged 1.2 s. 17 of the 869 commits then
    in the history that are no merge touch `.tessera/`.
  - **What breaks if this is wrong.** Kept by its location alone, a finding the commit causes elsewhere passes the
    hook, and the default branch turns red at the merge: a renamed document deleted later, a line of the Moves file
    taken back, a Draft deleted while a file cites it, an ignore item left behind by the commit that adds the file a
    link missed. Refused without asking the base, one old finding blocks every commit that touches the configuration or
    the Moves file.
  - **C6 reads only the entries it may report** (built on 2026-11-14). Under `--changed`, C6 reads, outlines and
    judges an Entry only when its location's path is in the change set, by the predicate that filters every
    finding's location, and reads the grandfathered entries of `enforce = "new"` (UG-14.3) only when it judges one.
    Every C6 finding is located at its Entry's path, and depends only on that Entry's bytes, its Registry's shape
    and form, the grant day its Ledger row records and the configuration's registries; never on another Entry. So
    selecting entries by path before judging gives exactly the findings that filtering by location after judging
    gives: for a directory Registry, each Entry's file; for a File registry, whose rows share its one file, all its
    rows or none. `E-SHAPE-COUNT` is no per-entry finding and keeps its own scope (UG-14). The branch notice of a
    held shape (`notice[shape]`, above) states the whole tree and keeps reading every Entry.
  - **A finding's path is carried, never parsed back from its location** (built on 2026-11-14). `--changed` asks the
    base about a finding only when the path it is located in is no changed path. That path is the one the finding was
    located at, held beside the location text, never cut from the text at its first `:` or `#`: a path may hold either.
    Cut from the text, `docs/adr/a:b.md` reads as `docs/adr/a`, and the commit hook drops that file's `E-FORM-PORTABLE`,
    the very finding that refuses the colon, while the full check reports it. The editor's ranges read the same path
    (AC-224): a finding read back from the wire, which carries none, and one located at no path, a ref or
    `info/grafts`, are the only ones located by their text, and the latter is never old.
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
  diff, which `git apply` applies, and writes nothing; `check` only judges, and writes nothing.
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
  - **The lists loosen as `citations.exclude` does.** `citations.history` and `citations.debt` take the place of
    `citations.record` wherever this section names a key that loosens, a list a tightening compares (an entry removed
    tightens; debt entries compared as strings, as patterns are), and a list a split configuration change lands first.
  - **The outcome-only change**, as ADR-11.2's list-only change. A Judged tree that differs from the default branch's
    commit only in `.tessera/registries.toml`, and there only by entries added to or removed from `citations.exclude`,
    `citations.history` and `citations.debt`, is judged with its own three lists. It holds no finding the default
    branch does not hold, so what it adds classifies a finding already there, and its diff is the lists alone,
    reviewed alone. **What breaks without it:** a commit that adds a debt entry is judged by the lists it replaces,
    and the findings it classifies refuse it, so a default branch that holds them can never accept them as debt
    through the gate.
    - **Measured against the Default branch, never the base** (decided on 2026-11-30, no change to the build). A
      branch whose earlier commits differ from the Default branch is no outcome-only change, wherever its last
      commit changes the lists alone, so the lists it adds wait until they land, and the full check refuses it meanwhile
      for the findings they would classify, `E-CITE-STALE` among them. The commit hook leaves out those that `HEAD`
      gives in files the commit does not change (`--changed`, above), as it does with no list touched. Measuring the
      change against the base, `HEAD` for the commit hook, would make the lists classify them; it is not done.
      - **What breaks if it were done.** CI judges the merge (UG-11.1), whose first parent is the Default branch: the
        merge differs from it by every commit of the branch, so the lists come from the Desired state, and a finding the
        commit itself causes in a listed file is debt for the hook and an error for CI. And the invariant goes:
        the base can hold findings the Default branch does not, made by an earlier commit of the branch committed
        without the hook or made red by a Ledger act since. A later commit that lists them as debt would classify
        findings the branch brought, new debt in a file that held none, which RUL-168.2 refuses.
      - **The route that passes.** A finding the branch brought is fixed in the branch: `E-CITE-STALE` carries its
        exact rewrite, `tessr fix`. A finding the Default branch already holds is listed as debt by a commit of the
        lists alone, made on the Default branch or merged into it first, as every loosening lands (above); the
        branch then merges it.
    - **The notice of a list that waits goes with a refusal.** When a change adds to a list beside anything else, a run
      that refuses it prints `notice[config]` before the findings, its `next:` landing the lists alone first. The full
      check does, and so does the hook where a finding refuses the commit. A commit the hook passes prints none: git
      makes it at once, so a `next:` that splits it could no longer be followed as printed, and the lists count as soon
      as that commit reaches the Default branch. Before that, the full check, by hand or in CI, refuses the finding with
      the notice beside it, so nobody reads the entry as counted.
  - **A declaration carries its own outcomes.** A declaration that adds a Registry (above) may also add entries to the
    three lists, and is not refused `E-CHECK-DECLARE` for them, whether or not it also removes another Registry: the
    entries are read for the added Registry's findings alone, so the removed one's tokens, judged with the Desired
    state's lists, gain nothing from them. A tree that edits or redeclares a Registry the Desired
    state holds carries none: its list entries split as before, `E-CHECK-DECLARE` naming the lists first (AC-345),
    since what it brings is no new prefix whose findings the entries could be read for alone. The entries it adds are
    read from the tree for the findings of the registries it declares; every other finding is judged with the Desired
    state's lists. A finding of a Registry K is a C4 finding whose Citation, name or lookalike is of K (of the Global
    registry, when the tree adds `[global]`), or a C5 finding located in K's storage. So the commit that declares K
    classifies the debt K brings, as `tessr init` and `tessr setup declare` write it (ADR-26.2.25), and silences
    nothing the default branch already holds. A relocation, a form change and a bump keep their split: the lists land
    first.
  - **A stale debt entry is a finding**, **`E-DEBT-STALE`**, exit 1: an entry of the Judged tree's `citations.debt`
    naming a file that holds no debt finding. It is located at the entry's string in `.tessera/registries.toml`
    (`:<line>:<col>`), judged on the full check, and under `--changed` whenever the change holds the file the entry
    names, or something that file cites or links to (`--changed`, above), so its verdict is the full check's.
    Its message is `<path> is listed in citations.debt and holds no finding counted as debt; expected a file that
    holds debt, found <reason>.`, `<reason>` one of `a file with no such finding`, `no such file`, `a file
    citations.exclude matches` and `a file citations.history matches`. Its `next:` is `remove "<path>" from
    citations.debt in .tessera/registries.toml`, and, for no such file, `remove "<path>" from citations.debt in
    .tessera/registries.toml; if the file moved, write its new path in place of the old one in the commit that moves
    it`. It is never ignorable. `tessr fix` never writes the configuration: it leaves the entry, and counts it among
    the findings it leaves. **What breaks if this is wrong:** a paid file stays listed, and the next regression in it
    never blocks, new debt in a file that holds none, which RUL-168.2 refuses.
    - *Amended* (built on 2026-11-30): **an entry is stale when its file holds no finding debt takes, counted or
      not.** A finding of the verdict, a C4 or C5 finding the entry does not count yet, keeps the entry: in a commit
      that is no outcome-only change, as one beside an edit of another file or on a branch ahead of the default
      branch, the lists that judge the tree are the default branch's, so the entry counts nothing there, and the
      full check refuses the commit for the finding alone; the hook passes it when `HEAD` gives that finding in a file
      the commit does not change. **What breaks if this is wrong:** the owner who lists a file holding
      findings is told to remove the entry, the opposite of the act that accepts them once it lands.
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
      reads notices. What changes is who removes it. For `found a file with no such finding`, `found a file
      citations.exclude matches` and `found a file citations.history matches`, the removal is a rewrite the engine has
      proven, and it only tightens: the `next:` becomes `tessr fix`, and `tessr fix` deletes the entry's string from
      `citations.debt`. It is the one write `fix` makes to the configuration (ADR-26.2.25.7): `fix --plan` prints it in
      its diff, and `fixed:` counts it. `found no such file` keeps its line, a choice between a removal and a new path,
      and `found a folder` keeps its own: listing a folder's files accepts debt, which no `next:` and no rewriter does.
      And `tessr setup detect` drops, in the diff that changes a template, each entry that change pays, as `tessr
      registry move` rewrites each entry it moves. **What breaks if this is wrong:** as a notice, a paid file stays
      listed and its next regression never blocks; refused with one hand edit each, the commit that pays debt down is
      the one Tessera makes hardest; with `fix` listing a folder's files, a rewriter accepts debt its owner was never
      asked about.
    - *Amended* (built on 2026-12-07; AC-392, AC-395): **a declaration drops the entries it pays, and
      `tessr fix` removes a paid entry before the first landing too.** A Registry nested in another's folder, as
      `proposals/testing` in `proposals` on swiftlang/swift-evolution, is declared by a second `setup declare`. Before
      the first landing, the first declaration asks about every finding of the tree (ADR-26.2.25.2) and lists as debt
      files holding dead links in the other folder; the second writes `check_links = false` over that folder, as its
      one writer does (ADR-26.2.21), so those files hold no finding left, and the commit the second declaration's
      `next:` names is refused `E-DEBT-STALE`: 1 entry with `proposals` declared first, 19 with `proposals/testing`
      first, 1 with `proposals/testing` declared after `proposals` had landed. Before the landing, the `next:` of each,
      `tessr fix`, wrote nothing (`fixed: 0 rewritten, 1 left`): its judgement stopped at C1, `E-CONFIG-SOURCE`, where
      `check` judged the tree by its own first configuration. After the landing it removed the entry.
      - **`setup declare` drops each entry its declaration pays**, as `setup detect` does, under the same rule
        (ADR-26.2.21: a `next:` of the route names a command that passes). In the diff that declares, `--plan`
        included, it drops each `citations.debt` entry naming a file present that the configuration it writes leaves
        stale for a reason `tessr fix` removes: `a file with no such finding`, as the check its declaration would give
        (ADR-26.2.25.2) finds it; `a file citations.exclude matches` or `a file citations.history matches`, read from
        that configuration's own two lists, the patterns its own answers write included, never from the check's.
        Until the configuration lands, the check judges a finding already there with the default branch's lists (*A
        declaration carries its own outcomes*, above), so it never finds such an entry stale; once its lists are the
        default branch's, the file is not judged and the entry is stale whatever the file holds. A pattern the
        default branch holds and the written configuration removes leaves the entry needed. `setup detect` drops by
        the same rule (below). It prints
        `dropped debt: <path> (no finding left)`, `would drop debt:` under `--plan`, one line per entry in the list's
        order, in `setup detect`'s form, since the file holds no finding the gate judges whatever the reason; `--json`
        lists the paths as `"debt_dropped"`, as `detect` does. An entry found `no such file` or `a folder` is kept:
        each is a choice. With the same answers, the two declarations then write the same `citations.debt` in either
        order.
      - **`tessr fix` judges as `check --tree worktree` does, the first configuration included** (*The commit that adds
        the first configuration*, below). Its write is to the working tree, never to a Ledger, so it is no side effect
        that waits for the landing, and every `next: tessr fix` a check prints before the landing does what it says.
      - **What breaks if this is wrong.** Without the drop, the `next:` a declaration prints is a commit the gate
        refuses, and the owner who answered every question learns of it from the hook, one refusal per entry. Without
        the first-day judgement, the line that refusal prints, `tessr fix`, writes nothing, and the one way out is a
        hand edit per entry, the act the amendment above removed. The drop never hides debt: its predicate is the
        gate's own, so a file whose entry it dropped and that later gains a finding has that finding refused, never
        new debt in a file that holds none, which RUL-168.2 refuses. Read from the check alone, the two list reasons
        would keep an entry a `--history` or `--exclude` answer covers: the declaring commit passes, and the entry is
        refused `E-DEBT-STALE` at the first full check after the landing, on a commit about something else.
  - **A debt file moved whole keeps its debt.** An entry the Judged tree rewrites from an old path to a new one, where
    the Judged tree no longer holds the old path and the new path's blob equals the old path's blob at the base
    (below), is read from the tree: the same text at a new place is the same debt. A move that also edits is two
    commits, the move first. `registry move` and `registry migrate` rewrite every debt entry naming a file they
    rename, in the write that renames it, as they rewrite the `exclude` and `history` patterns. `tessr setup detect`
    carries an entry over the same way (decided and built on 2026-11-29): where the working tree no longer holds a
    path `citations.debt` lists and holds that path's blob at `HEAD`, unchanged, at a new path, as `git mv` leaves
    it, the configuration detect writes lists the new path in the old one's place, and prints `carried debt: <old> ->
    <new>`. A move that also edits is not carried, as above. `E-DEBT-STALE` of such an entry names it: `next: <old>
    moved whole to <new>, which keeps its debt: tessr setup detect`. In the same write, applying ADR-26.2.21's rule
    that `detect` writes no change the gate refuses, `detect` drops each `citations.debt` entry its proposed
    configuration leaves holding no finding, the file present, and prints `dropped debt: <path> (no finding left)`:
    a debt whose citations resolve once the records they cite are adopted is no debt. A file gone is not dropped: it is
    carried over its move, or stays refused. (Built on 2026-12-07; AC-395: it also drops an entry naming
    a file present that its proposed configuration's own `citations.exclude` or `citations.history` matches, by
    `setup declare`'s rule, above.)
  - **The base** of a Judged tree is the commit `--changed` measures it against: `HEAD` for the working tree and the
    staged tree, the first parent for `<rev>` and for `--tree default`; there is none on an unborn branch or for a
    root commit. The stamp already names it, so the notice below adds no input to the answer.
  - **Debt that grows is said, never refused.** With a base, for each debt file, `check` judges the file in the
    Judged tree and in the base, both with the configuration and the Ledger view that judge the Judged tree, so a
    difference is the text's alone. The findings a file adds are the multiset difference of their identities
    (ADR-7.2), the Judged tree's less the base's, each counted as often as it occurs; a path the base does not hold
    counts none there, a file moved whole the old path's. Where a file adds at least one, `check` prints on standard
    error, after the findings and the unfinished notices, one line per file in path order. Standard error, because the
    notice speaks of findings and goes where they go, as `notice[unfinished]` does; every notice about no finding goes
    to standard output (UG-19.4):

    ```
    tessr: notice[debt]: this commit adds 2 findings to the debt of technical_docs/journal.md (14 → 16)
    ```

    `this commit` names the staged tree, `the working tree` the working tree, `commit <sha12>` a revision; the counts
    are the file's totals at the base and in the Judged tree; a count of 1 takes the singular, `adds 1 finding`. A
    commit that pays one finding and adds another prints `adds 1 finding … (14 → 14)`. A file whose debt only falls
    prints nothing. The notice changes no exit code, and the commit hook prints it on a passing commit, as it prints
    `notice[shape]`. Under `--changed` the files read are those holding a debt finding the run judges or a path the
    change set holds; a file whose debt grew holds a new finding in that set, so the lines are the full check's.
    **Its cost** is two restricted runs, each over those files alone, the Judged tree's and the base's, on a commit
    where one of them holds debt, and none on a commit where none does: a debt file whose text did not change can
    still grow, when a section it cites is renamed elsewhere, so the base is read for every file the change set
    reaches, never only for those whose blob changed.
    **What breaks if this is wrong:** a notice that compared totals would let a commit trade a paid finding for a
    new one in silence; one that read a stored count would need state beside the list; one that refused would be the
    gate RUL-168 declines for debt.
- **An absent Ledger is judged as its initialisation** (RUL-99's reading, generalised). A declared Registry whose Ledger ref is absent, in a clone that shows the ledgers were fetched
  (another declared Registry's Ledger is present, or the allocator runs in Local mode), is judged against
  its **projection**: the initial Ledger commit convergence would write for it on a working tree equal to
  the Judged tree, computed by the same function (every candidate the template numbers, or every
  numbered row, adopted at its stated number with the Judged tree's blob; the counter the greatest of
  `counter_start − 1`, the prefix's floor and the highest adopted number; the prefix recorded). The
  projection is used only when it decides everything the Judged tree gives that Ledger: convergence would
  write it without refusal (no number found twice, none at or below a floor, no prefix another Ledger
  records, no name the template refuses), every candidate in the Registry's storage is one of its rows,
  and every Citation of the Registry's prefix, provisional ones aside, names one of its numbers, a number its
  history removed included (ADR-5.2; built on 2026-11-16), whose Citation is then judged removed. Every
  verdict it gives on that Registry is then a positive one (an adopted Entry is bound, a Citation of it
  resolves, its sections are judged as usual), and the Registry's Ledger line names the projection's counter
  and adopted ids. Otherwise the run exits 2, `E-CHECK-LEDGER`, naming what the projection does not decide. An empty
  storage with no Citation of the prefix projects the empty Ledger, which is RUL-99's case. `resolve`,
  `brief` and the language server read the same projection, so a hover never contradicts a diagnostic.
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
  - *Amended* on 2026-12-07 (to sign; not built): **a run's own fetch shows the ledgers were fetched.** From the
    adoption of a public proposals repository on 2026-12-07, whose one Registry was declared and landed before any
    Ledger existed: `tessr check` fetched the ledgers itself (its stamp `ledgers <12 hex> (fetched by this run)`),
    found none, and refused `E-CHECK-LEDGER` with `next: tessr system fetch`; the fetch answered `ercs ledger absent`,
    and the next `check` printed the same refusal and the same `next:`, the commit hook too. In a repository of one
    Registry before its first convergence, no other Ledger can show a fetch, so the precondition above never held
    and the `next:` led back to itself.
    - **The rule.** The precondition also holds for a Ledger that the run's own fetch of the ledgers (the lazy fetch,
      ADR-26.2.8) found absent on the remote. That fetch brings the floor refs in the same `git fetch`, so the
      prefix's floor is known too. `--fetched` is the caller's statement and no observation: it does not meet the
      precondition, and a fresh CI clone that skipped the ledgers' fetch and states `--fetched` keeps exit 2.
    - **The `next:`.** `E-CHECK-LEDGER`'s `next: tessr system fetch` is printed only where no fetch ran or the fetch
      failed. After the run's own fetch, an absent Ledger is projected, or, when the projection does not decide
      everything, refused with the `next:` of the item it does not decide, as above.
    - **What stays.** The doors that never fetch (the language server, the MCP door) keep the precondition as written
      above, since they observe no fetch.
    - *Amended* on 2026-12-08 (to sign; not built): **`resolve` and `brief` judge an absent Ledger as `check` does.**
      From the build of the rule above, where, in the same repository before its first convergence, `tessr resolve`
      and `tessr brief` of a number the projection adopts fetched the ledgers, found none, and answered
      `E-RESOLVE-UNKNOWN` with `(counter 0)` and `next: correct the address`: a counter the Ledger does not have, and
      a `next:` that sends the owner to rewrite a correct Citation. Both run the lazy fetch (ADR-26.2.8), so the
      precondition holds for them as for `check`, and they read the projection, as the clause above says. Where the
      projection does not decide everything, or a Ledger the history shows granted elsewhere is not projected, they
      give the finding `check` gives for that Ledger, `E-CHECK-LEDGER` (exit 2), its `found` and its `next:`, for the
      Registry of the Address asked alone. Where no fetch shows the ledgers were fetched (the MCP door, a fetch that
      failed), they give `E-CHECK-LEDGER` with `next: tessr system fetch && tessr resolve <the Address as typed>`
      (`brief` for `brief`): the command-line read that follows the fetch makes its own, so the line never leads back
      to itself, as `tessr system fetch` alone would. `E-RESOLVE-UNKNOWN` stays the answer for a number the Ledger, or
      its projection, does not hold. `tessr status` reads the same projection for its counter, by the same rule and
      the same `next:` (ADR-26.2.4). **Why `E-CHECK-LEDGER`, not `E-RESOLVE-UNKNOWN`:** exit 1 and `the id was never
      allocated` are a verdict on the number; before the first convergence nothing has decided the number, so the
      read answers that it cannot judge, exit 2, with the item that blocks it, the same words a check prints. A
      client that branched on `E-RESOLVE-UNKNOWN` to correct an address now meets exit 2, which `resolve` already
      gives for an unreadable configuration. **What breaks if this is wrong:** an agent that briefs an id before it
      cites it, as the instructions `tessr setup agents` writes tell it to, is told a correct id was never allocated
      and to correct it, and removes a true Citation; with `next: tessr setup converge` instead, a read would send
      its reader to a write on the remote.
    - *Amended* on 2026-12-08 (to sign; not built): **a Citation in a debt file never makes the initialisation
      undecided.** From the build of the amendment above, re-observed on ethereum/ERCs before its first convergence:
      the projection of `ercs` was left undecided by one Citation, `ERC-791` in `ERCS/erc-1080.md`, a file
      `citations.debt` lists, so `check` exited 2, `status` read `-`, and every `resolve` and `brief` of a real id
      refused `E-CHECK-LEDGER` until someone converged.
      - **The rule.** A Citation that a file `citations.debt` lists holds is not among what the projection must
        decide. The projection is made without it, and the Citation is then judged against the projection as debt
        (RUL-168): judged and counted, never blocking, a number the projection does not adopt being `E-CITE-UNKNOWN`
        under `--debt`, as it is once convergence has written the same Ledger. Every other condition above stands,
        a Citation outside debt included; a candidate stays among them even when `citations.debt` lists it, since
        convergence writes candidates and refuses some.
      - **Why a Citation can be left out.** Convergence writes nothing from a Citation: the Ledger it writes is the
        same with or without it. A Citation only asks whether its number is known, and debt is where the owner put
        the files whose answers do not gate.
      - **What breaks if this is wrong.** Kept in: a repository adopted with debt, the case debt exists for, can read
        no id of the Registry until its first convergence, and the `next:` every read gives is a write to the remote
        that the reader may not own. Left out wrongly: a debt Citation of a number another clone has granted, in a
        Ledger this clone has not fetched, reads `E-CITE-UNKNOWN` in place of exit 2; debt changes no exit code, so
        the verdict is the same, and only that finding names the wrong cause until the next fetch.
    - **What breaks if this is wrong.** Without it, every check of such a repository, the commit hook's included,
      exits 2 until someone converges by a command no `next:` names; with `--fetched` counted as well, a CI job that
      never fetched the ledgers projects a Ledger the remote holds, and judges green against numbers it never read.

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
- **A commit that repairs a refused Desired state is judged by its own configuration** (built on 2026-11-18;
  RUL-167.2, RUL-167.10). When the configuration of the default branch, as last fetched, is refused by validation, or
  its bytes are not TOML (decided, not built: RUL-174.3), and its schema is neither older than this tool's, a bump in
  flight, nor newer (both keep their rule, above), `check --tree staged`, `check --tree worktree`, the commit hook
  and CI judge a tree whose own configuration validates by that configuration, as they judge a declaration, and
  report the default branch's refusal as one notice, `tessr: notice[config]: the default branch's configuration is
  refused (<code> at <key>), and this tree repairs it: land it`, `  next: ` the landing of ADR-26.2.19's table. The
  keys that loosen judging (ADR-1.2: `check_links`, a Cite-from policy, a shape's `enforce`, `citations.exclude`,
  `citations.history`, `policy.*`, the ignore list) are read from the newest commit of the default branch's first-parent
  history, from its tip down to the horizon, whose configuration validated, and take their defaults when
  there is none: a
  repair never grants itself leniency, and never loses the leniency the last valid configuration gave. A tree whose
  own configuration is refused too is refused at its own file and key, its `next:` about that file; the default
  branch's refusal is located `<default ref>:.tessera/registries.toml#<key>`, so a `next:` never tells the user to
  repair a key the working tree already holds right. `check --tree default` and `setup validate`, which judge the
  default branch's configuration itself, keep its own location, `.tessera/registries.toml#<key>` (AC-1, AC-119);
  the `<default ref>:` location is for a tree judged against it and for the side effects. The repair covers a
  configuration that parses and that validation refuses: bytes that are not TOML stay refused `E-CONFIG-SYNTAX`
  before any judgement, as AC-119 states, so such bytes on the default branch are repaired outside the hook, by a
  push that does not run it. Every side effect, `mint`, `sync`, `adopt`, `retire` and
  convergence, still refuses until the repair lands, its `next:` naming the route: `repair .tessera/registries.toml and
  land it: the commit hook judges a repair by its own configuration`.
  Bytes that are not TOML (decided, not built: RUL-174.3) state no schema and no key: no bump is in flight, so the
  Judged tree's own configuration judges, whatever schema of this tool it states; the notice reads
  `(E-CONFIG-SYNTAX at <line>:<column>)`, and the refusal is located
  `<default ref>:.tessera/registries.toml:<line>:<column>`; the keys that loosen judging, `policy.adopt_on_commit`
  among them, come from the newest valid commit as for any refusal, so the hook's adoption no longer refuses before
  `check` runs. **What breaks if this is wrong:** a broken
  configuration that reached the default branch, by a commit made without the hook or a push from elsewhere, refused
  every later commit through the hook, the repair included, and the one way out, `--no-verify`, skips the gate.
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
  commit is judged as if the default branch held every file of the judged tree (built on 2026-11-24; AC-421). A
  remote that the clone records no ref of at all, a hosted repository cloned empty, is a default branch with no
  commit yet in the same sense, the branch `HEAD` names (ADR-26.2.3), whether or not `HEAD` has commits of its own,
  none of them on the remote, once the remote, asked, answers that it holds no branch (ADR-26.2.3; built on
  2026-11-24, the question on 2026-11-25; AC-421). A candidate its
  initialisation does not adopt, an unnumbered document of a drafted folder, is unregistered and held, as one the
  default branch holds is with history, never undecided, and stays unregistered until adopted, as the draft says of it
  (UGD-2), `tessr adopt` giving it the next number (UG-2.1).
  **What breaks if this is wrong:** `init`'s `next:` adds each drafted folder holding an untracked document to that
  first commit (ADR-26.2.21), and the hook it installs refused that very commit `E-CHECK-LEDGER`, its `next:`
  "land the declaration without" the file: on a branch with no commit, nothing lands before it. The hook's
  adoption, a side effect, does nothing until the configuration lands, with a remote as on a branch with no commit
  yet. Every side effect but a provisional mint still refuses until the configuration lands, its `next:` that
  table's row for where the user stands, and the editor's reads answer as AC-222 states.
  **What breaks if this is wrong:** with the hook installed before the first commit, as `tessr init`'s draft
  installs it (ADR-26.2.3), that commit was refused `E-CONFIG-SOURCE`, and its `next:`, land the configuration,
  named the commit the hook had just refused: a loop whose one way out, `--no-verify`, skips the gate.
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
- **The move from Local mode to a remote, and back, is one commit judged by the mode it leaves** (built on 2026-11-18;
  RUL-167.2). A tree whose configuration differs from the Desired state only by `allocator.remote` and
  `project.default_branch`, the change UG-17.4 makes, is a mode change. Its Desired state is read where the mode it
  leaves reads it: from `refs/heads/<default_branch>` when it leaves Local mode, from the remote's HEAD when it leaves a
  remote. The tree is judged by that configuration, and the mode change is accepted when the branch the new mode
  names is the one the old mode read: leaving Local mode, the clone records `refs/remotes/<remote>/HEAD` and it names
  `project.default_branch`; entering it, `project.default_branch` names the branch the remote's HEAD names. It lands
  alone, as a declaration does: any other change beside it is refused `E-CHECK-DECLARE`, its `next:` naming the mode
  change first. Either key changed alone is refused at its key, `E-CONFIG-SCHEMA`, with a `next:` that makes both
  changes in one commit. Convergence publishes the ledgers once it lands (UG-17.4). The `next:` of `E-CONFIG-SOURCE`
  for a working tree that locates the Desired state otherwise than the default branch no longer starts with the
  command that undoes the user's change: `if you are moving to remote origin, change allocator.remote and remove
  project.default_branch in one commit; to undo the change: git checkout refs/remotes/origin/main -- .tessera`.
  **What breaks if this is wrong:** UG-17.4's route was refused by the hook in either order; AC-19 passed only because
  its fixture committed with no hook.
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
- A declaration adds rules and loosens none: a new prefix makes more tokens citations, and no existing
  Registry's forms, exclusions or storage change. A changed prefix loosens nothing either: every old token stays
  refused, as a former prefix's, until it is rewritten. Judging it with its own configuration is therefore not
  a branch granting itself rules, and it gives the pull request the verdict the default branch will give
  once it lands, instead of a green that the first push after the merge turns red.
- Judging with the Desired state means a branch is never judged against a Ledger that cannot exist
  yet, and a branch cannot loosen its own rules (a new exclude pattern, a new form) for itself.
- A schema bump and a relocation are the two commits that cannot be judged by the configuration
  they replace (measured: the documentation refactor's moves gave 7 `E-ENTRY-UNBOUND` and 72
  Citation errors by exact `git mv`, and 1 105 `E-CITE-PENDING` when the configuration landed
  first); judging them by their own configuration, alone, and saying so, judges them instead of
  waving them through, with no compatibility path to an old schema.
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
    name, since a pattern is rewritten by one rule, its prefix, a function of the pattern and the two paths alone, and
    `check` accepts a relocation's pattern change only when that same rule re-derives it; a second rule would have to
    be accepted by `check` too, for a case the user fixes by editing one string in the next commit (AC-247).
  - *A pattern that would match more is refused*: the relocation's commit is judged by its own configuration, and a
    pattern that excludes or records more would loosen that judging.
- **The stamp is read, so it is laid out one fact per line** (decided on 2026-11-08). Written as one
  line, it was 569 bytes on this repository's nine registries that day, grew by 43 bytes and its key per
  declared Registry, and put the configuration, what a reader needs first after a red, last. As a block it is
  12 lines of at most 59 bytes there: each part is found by its label, the configuration line is byte for byte
  the line every other verb prints (one shape to learn, not a `; configuration:` suffix and a line), and two
  stamps compared line by line show the one Ledger that moved. No consumer parses the text: the hook prints it
  as it is, and the Action, the doors and the measurement tools read `--json`, which keeps its shape.

## 4. Consequences

- **A configuration change lands in its own commit**; a commit changing `citations.exclude` or a
  form is judged by the old one.
- **A bump or relocation commit** is judged by its own configuration, so a defect only the old
  configuration would show is missed for that one commit; the next commit is judged normally.
- **Pending citations block cross-branch work**: citing an Entry minted on another branch refuses the
  commit until that branch lands.
- **The hook is bypassable**; CI runs the same `check` where it cannot be skipped.
- **A declaration no longer reds the default branch**: an empty Registry is judged as its initialisation
  with nothing adopted, and a declaration over numbered files as its initialisation adopting them; the first side effect
  on any clone then writes the Ledger. Stated limits: a repository's first Registry has no other Ledger to
  show the fetch, so its first declaration exits 2 until `tessr setup converge` runs; the projection of the
  default branch's commit is exactly the first Ledger commit convergence writes, since that adoption
  reads the same commit (ADR-5); a clone whose last
  fetch predates the convergence that created the Ledger can read green where the real Ledger disagrees,
  for that run only (the limit RUL-99 accepted); a clone that fetched the ledgers without the floors
  projects without them, and convergence, which fetches the floors itself, then refuses `E-ADOPT-FLOOR`,
  so no number is granted twice and only that run's verdict was wrong.
- **Non-goals**: no fuzzy matching anywhere; no refusal log or analytics of caught defects.

## 5. Alternatives rejected

- **A form change judged by the configuration it replaces.** It forced the change to land alone, and every Citation
  it moved was red on the default branch and on every open pull request until a second commit corrected them.
- **`validate --tree` beside `check`.** Two verbs that judge a tree.
- **Accept pending citations on feature branches**, refusing them only on the default branch. The
  hook would need to know its branch, and the default branch could still receive them by merge.
- **Judge every tree with its own configuration.** A branch would judge itself by rules it grants
  itself.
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
- **Land a relocation's configuration first.** The default branch reds until the files follow.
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
- AC-119 — Judging a schema bump
- AC-537 — The fetch during a schema bump in flight
- AC-draft-3b2d9d-2 — A build older than the configuration's schema names its own upgrade, and never asks for nor accepts a lower number
- AC-draft-1d70a7-1 — While a schema bump waits to land, no line of a finding or a notice offers a route the bump has closed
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
- AC-294 — check --changed judges an entry's shape only when its path changed, with the full check's findings, and a tightening read from the tree as a full check
- AC-343 — A refusal that splits a configuration change names an order that passes and says what landing is
- AC-345 — A Registry that holds no Entry is redeclared in one commit, and adopt waits for the configuration in flight
- AC-350 — The working tree and the staged tree give the same findings on the same bytes, and the working tree prints each unfinished finding it allows
- AC-370 — A dead link whose target the tree's .gitignore excludes says so, and its next line names links.untracked or tracking the file
- AC-378 — An entry whose form is refused hides no citation of its sections: each one no readable node holds is E-CITE-SECTION, naming the form's refusal
- AC-379 — The marker lines of a merge conflict are read as blank lines, so a conflict gives E-CHECK-CONFLICT and no finding made of git's markers
- AC-381 — A commit that repairs a configuration the default branch holds broken passes the hook when its own configuration validates, and leniency comes from the last valid one
- AC-382 — Moving from Local mode to a remote, and back, is one commit that passes the commit hook in the order the guide gives
- AC-383 — The working tree judges an entry moved in the index and edited in the working tree as git commit -a records it, and names the order that passes
- AC-247 — A relocation's patterns are judged at each file's old name, and a pattern a renamed file leaves is listed
- AC-280 — a form change lands in one commit with the citation corrections it requires, judged by the form it declares
- AC-389 — A commit that adds findings to a debt file passes and says so, counting the findings it adds by identity against its base, never a stored count
- AC-392 — A debt entry naming a file that holds no debt is E-DEBT-STALE, on the full check and under --changed alike, and a debt file moved whole keeps its debt
- AC-393 — A change to the outcome lists alone is judged with its own lists, and a declaration carries the outcomes of the findings it brings, never of findings already there
- AC-421 — The commit that adds the first configuration to a repository with history passes the hook, judged by its own configuration, and no next line names that commit again
- AC-524 — A directive that takes nothing out is refused E-IGNORE-UNUSED and one with no reason E-IGNORE-REASON; check counts every directive, which composes with exclusion, history, debt and the ignore list
- AC-533 — A directive on a line that holds a foreign name takes out that one name, and the count counts it once
- AC-518 — A link left dead by an Entry's file that git shows moved has one rewrite, the file's present path, which tessr fix applies
