# ADR-30 — The second floor: one view of the Knowledge base exported at a commit, served by the engine as a read-only imported knowledge base

## 1. Context

RUL-155 opens the second floor of RUL-147 as a sidecar beside Tessera, in the manner of a metrics exporter beside
the service it reads. It writes a compressed Knowledge base in a format of its own, which deploys anywhere and is read
as the MCP door reads Tessera. A declarative file on the sidecar's side says what each view shows, and a Citation
that leaves a view is blocked, removed, allowed or redacted, as the user chooses per view (RUL-155.6). Floors 1 to 4
are one repository, not one engine (RUL-155.1). The sidecar has no hard dependency on Tessera, Tessera's verbs are
mostly set in stone, and a change to the sidecar does not rerun Tessera's test suite, about 3 200 tests (RUL-157).

Its readers are customers' agents. In claude.ai chat a plugin's hooks and its local stdio MCP servers are ignored,
and a remote MCP server at a fixed URL is taken as a connector; a plugin's skills load in chat, Cowork and Claude
Code alike; whether chat honours a server's MCP `instructions` is not confirmed; an agent of another vendor reads a
remote MCP server and nothing of a Claude plugin (RUL-157).

What a Knowledge base needs from Tessera, at one commit: every node with its own bytes, the Address of
each, the Knowledge graph, the declared names, and the coordinate it was read at. What the engine serves today
(UGD-21), measured on this repository, its ledgers fetched, `tessr` 0.1.0, 8 CPUs, 2026-11-15:

- `tessr status <registry> --tree <rev> --json` lists 853 allocated numbers in 9 registries, 785 outside the Global
  registry; `tessr brief <address> --tree <rev> --json` gives each one's text, cites and citers. Composed so, one
  brief per Address, the read took 216 s and 227 s in two runs under 8 concurrent clients (p50 2.5 s and 2.6 s a
  call), and 583 ms a call sequentially (p50, 40 calls); in both runs 3 of the 785 were refused
  `E-RESOLVE-PENDING`, allocated on another branch, and every answer named the same Ledger digest.
- No endpoint enumerates an Entry's sections or their byte ranges; `cites` and `citers` read the working tree
  alone; a brief's citers carry a line, not a column or a byte offset; no endpoint lists the markdown links `check`
  judges, the aliases of a Global entry, or the entries `resolve` follows across a move; and each CLI read may fetch the
  ledgers between two calls (UG-1.2), so a composed read can mix two Ledger views.
- The engine's protocol itself (UG-21.1) admits a client that proves the key of `engine.json`, sends the engine's own
  build digest, and starts the engine when none answers. Only `tessr` starts an engine.

## 2. Decision

Decided (RUL-155, RUL-157, RUL-197); section 2.1 built on 2026-11-18, at format 3 on 2026-12-05, and sections 2.2 to
2.9 from 2026-12-13 to 2026-12-15, each clause marked not built excepted. Amended on 2026-12-13 (decided; built from
2026-12-13 to 2026-12-15, AC-567 to AC-583, each clause marked not built excepted): provenance and freshness from the commit, the repository's
identity, an export refused wherever a commit would be, redaction of names, counts, paths and every copy of a
withheld node, a must-understand list, a file an agent reads with no tool, no serving and no authentication in this
stage, and the package's own User guide; the merge is ADR-38. Amended again the same day (RUL-212;
decided; built on 2026-12-14, AC-333 and AC-581): the engine serves an imported file through the code that serves a clone, and the exporter and the
merge are commands of `tessr` (sections 2.2, 2.6, 2.7, 2.8 and 2.10). Where sections 2.1 to 2.5 and 2.9 say the
reader, they mean the engine serving an imported file (section 2.6).

### 2.1. The boundary: the `tessr` command's JSON, and one new read

Built on 2026-11-18, at format 2 on 2026-11-20, and at format 3 on 2026-12-05.

- **The exporter calls Tessera through one command, `tessr system graph --tree <rev> --json`**, run as a process,
  and reads its answer (RUL-155.2, as RUL-157 reads it). It imports no module of `tessr`, speaks no HTTP to an
  engine, and reads no file of `$GIT_DIR/tessera/`. The `tessr` command is the protocol's client that ships with the
  engine: it starts the engine, proves its key and sends its build (UG-21.1), so the exporter inherits all three and
  implements none.
- **`POST /v1/graph` is the one new endpoint** (AC-323), a read row of the endpoint table with no door row, and
  `tessr system graph [--tree <tree>] [--json]` its command, under `system` (ADR-26.2.6), `--tree` `worktree` by
  default as for every read. Its text output is one line of counts, `format 3: <n> nodes, <n> citations, <n> names`,
  then the stamp; the answer itself is read with `--json`. A tree whose judgement `check` stops before arm C4 (an
  invalid configuration, a form change refused `E-CHECK-FORM`) is refused with the findings `check` gives; the
  findings that do not stop it are the citations' `code`. It answers, for one Judged tree, under one Ledger view and
  one stamp, what a brief answers for every node at once:

  ```
  {"format": 3, "coordinate", "configuration", "ledger_digest", "fetched": null, "engine_version",
   "scope", "scopes": {"<scope>": {"tip", "ledgers"}}, "project", "slugs",
   "kinds": [ …the /v1/kinds answer's registries… ],
   "nodes": [{"address", "registry", "kind", "parent", "title", "state", "path", "line", "resolve",
              "text", "text_from", "removed_by", "table_header", "superseded_by", "within",
              "equal_titles"}],
   "citations": [{"root", "node", "kind", "scope", "to", "verdict", "code", "span", "within", "destination",
                  "range", "outside_policy", "history"}],
   "names": [{"address", "state", "names"}]}
  ```

  - `format` is the one format number of the second floor: the graph answer's, and the Knowledge base file's, whose
    node and citation lines carry the graph's fields. It is raised when a field changes meaning or goes; a field added
    keeps it. It is raised before any release as after: a file is imported by another Tessera than the one that wrote it,
    and the two must refuse each other rather than read a field that is not there. It versions the contract between
    a file's writer and its importer apart from the product's version.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, tests `test_adr30_2_1_*`): a file written before a field was added holds no key for it, and is read as
    its writer's own importer read it: the field's absence is read as the field's absence, never as a value the
    writer did not state. So an added field gives an old file no answer its writer's importer would not give, and the
    number stays. A field without which an import would answer what the repository denies changes meaning, and
    raises it.
    - **Format 2** (built on 2026-11-20, `test_adr30_the_knowledge_graph_marks_a_citation_in_history`): format 1 named a Citation's `history` field `record`, and a field renamed
      is a field gone, so the debt build that renames it (ADR-26.2.25.5) raised the number.
    - **Format 3** (RUL-197, point 2; built on 2026-12-05, AC-323) names the repository's `scope` and the `scopes` it
      cites, gives every Citation its `scope` and a foreign one its `verdict`, and drops a node's `case_variants`.
      The fields added would keep the number; the field dropped raises it. It is raised before any file is
      published: a file of format 2 names no scope and lists no Citation of another repository, so it could take part
      in no merge (section 4), and a format raised later means every published file exported again.
  - `scope` is the repository's scope, `project.scope` (ADR-33.2.1), `null` where the repository declares none.
    `scopes` names each foreign scope a listed Citation cites, with the coordinate it was judged at: its `tip` and
    `ledgers` as `check --json` gives them for that scope at the same tree, both `null` for a scope never fetched
    (ADR-33.2.4). The answer holds no node of a foreign scope, since an export holds one scope (RUL-171, point 7).
    *Amended* (decided on 2026-12-13; built on 2026-12-13, AC-323): `declared_scopes` lists every scope the configuration declares,
    cited or not, each `{"scope", "judged"}`, in the order of their bytes, `judged` `false` for a scope declared
    `judged = false` (ADR-33.2.3). It is a field added, so it keeps the format number. The exporter judges a view's
    `open` against it (section 2.4), so the file stays a function of the graph answer and reads no configuration of
    its own.
  - `project` is `project.name`; `slugs` the project's slug policy, `project.slugs` (UG-8.2).
  - `nodes`: every allocated number of every Registry, the Global registry's included, each followed by its
    sections in document order. `kind` is `root`, `section` or `row`; `parent` the enclosing node's Address, `null`
    for a root. Each field is taken from the one answer that gives it, so the reader returns what the engine
    returns:
    - `title`, `state`, `path` and `line` as `list` answers them for a root; a section's own title and first line,
      its root's state and path;
    - `resolve`, what `resolve` answers for the node's Address in that tree, less the fields the answer's envelope
      gives every answer (`tree`, `coordinate`, `configuration`, `ledger_digest`, `fetched`, `engine_version`, and a
      refusal's `exit`): its `id`, `registry`, `state`, `path`, `kind`, `lines` and `bytes`, with `row`, `reason`,
      `superseded_by`, `followed_from` or `recorded_as` where it gives them; or, for an Address it refuses (a
      removed, released, pending, unbound or shallow Entry, and their sections), `{"error": …}`, the refusal it
      answers, its `suggestions` included. The reader puts the envelope back from the stamp, and `exit` 1 on a
      refusal. `followed_from` is the recorded path of an Entry whose file git shows
      moved (UG-9.2), the one move `resolve` follows: a `relink` line gives the state `relinked` and no path, and a
      `section` line of `.tessera/moves` is not followed, so the old Address of that section is refused as it is
      today;
    - for a root, `text`, `text_from`, `removed_by`, `table_header` and `superseded_by` as a brief's `node` gives
      them; a section carries no text, and `within`, `[start, end)`, its bytes inside its root's text;
    - `equal_titles`, as a brief's `coverage` gives them. A Global entry's case variants, the brief's own
      case-insensitive test (UG-4), are not in the answer. On this repository on 2026-12-04 they were 4 962 020 of
      the 7 117 813 bytes of a full view's node lines; each names a path and a line, sometimes an Address, which a
      view may withhold; and gathering them reads every text file of the tree. A brief asked of the engine still
      answers them.
  - `citations`: every Citation and every judged markdown link (UGD-7.1, arm C5) inside a root's text. `kind` is
    `address`, `name` or `link`; `to` the Address a brief's `cites` name for it when it resolves, else `null`; for
    a `link`, the Entry whose document is the file its destination names, or with a fragment the node whose heading
    has that anchor, else `null`; `code` `null` or the refusal `check`
    gives it; `span` its text as written; `node` the deepest node holding it; `within` its bytes inside its root's
    text, and for a link `destination`, its destination's bytes there; `range` its place in the file as
    `/v1/citers` answers it with `"units": "utf-32"`.
    - *Amended* on 2026-12-06 (RUL-200; built on 2026-12-07, AC-517): **a link is listed whether or not C5 judges it.**
      `citations` also lists a relative markdown link written in a history file, or in a file of a Registry that
      declares `check_links = false`. Such a link carries `to` as above, `code` `null` and `judged` `false`, and
      `history` as a Citation carries it. Every other link carries `judged` `true`. A link `links.untracked` leaves
      unjudged stays out: its target is no tracked file, so it names no node. The field is added, so the format
      number stays. A link written in a file that is no Entry's document, `README.md` at the repository root, is
      listed by no item, as no Citation of such a file is: `citations` holds what lies inside a root's text, and every
      item names its `root` (amended on 2026-12-07). **What breaks if this is wrong:** an item with no root is a
      value of `root` no reader has met, a field whose meaning changes, so the format number would be raised for every
      published file; and it would list a file's links while leaving out the Citations beside them. A reader of the
      file therefore lists no Citer outside the entries' documents, of either kind, while a `brief` asked of the
      engine lists both. **What breaks if this is wrong:** a file exported from a repository adopted with its links
      unjudged holds no link, so a reader of it follows none (ADR-7.2). Listed with no `judged`, a dead link that
      nothing judged reads as a link `check` passed.
  - Every Citation carries the `scope` its target belongs to. For a Citation written without a scope it is this
    repository's own, `null` where the repository declares none. For a foreign Citation, of an Address or of a name
    (ADR-33.2.2, ADR-33.2.11), it is the scope the token writes, and `verdict` is `verified`, `refused` or
    `unverified`: the verdict `check` gives that Citation at the same tree and the same fetched tip (ADR-33.2.4).
    Its `to` is the Address it resolves to in its own scope when it is verified, else `null`, and its `code` the
    refusal's when it is refused. A local Citation's `verdict` is `null`. A token of a scope the configuration does
    not declare keeps the scope it writes, with `verdict` `null` and `code` `E-CITE-SCOPE`: the three verdicts judge
    a declared scope alone (ADR-33.2.7).
    - **What breaks if this is wrong.** A listing that drops the scope presents `ADR-10` of another repository as
      this one's (ADR-33.2.10). A listing that drops the Citation leaves a merge nothing to close, and the file of
      a repository that cites another reads as if it cited none.
  - Every `within` and `destination` counts bytes of the UTF-8 of the root's `text` as the answer carries it, never
    of the file: a brief decodes a file's bytes with each invalid sequence replaced by U+FFFD, three bytes in UTF-8,
    so offsets taken in the file would drift after the first. `bytes`, `lines` and `range` stay the file's.
  - `names`: every Global entry, its primary name then its aliases as the declaring row binds them.
  - *Amended* on 2026-12-06 (RUL-198; decided; built on 2026-12-13, tests `test_adr30_2_1_*`): **the answer carries
    what each Registry declares,
    and each root's field values**, which `tessr find` reads over a Knowledge base file
    (ADR-36.2.10). Both are fields added, so they keep the format number.
    - Each item of `kinds` gains `declared`: the Registry form, as its file-name template or its Row form; the
      shape's `headings` and its sections, each with its `label`, `title` and `required`; and the shape's fields,
      each with its `name`, `value`, `values`, `cites` and `required` (ADR-21.2). The label
      rules of the Document form stand in `kinds` already. The MCP door's `kinds` tool, which answers the same
      items, shows them too.
    - Each root node gains `fields`: `[{"node", "name", "value", "within", "fits"}]`, one item for each line of a
      declared field in the root's text. `node` is the Address of the node whose lead holds the line, `value` the
      value as ADR-21.2 reads it, `within` its bytes inside the root's text, and `fits` whether it fits the field's
      kind. The engine's one reader of a field gives them, the reader `check` judges by.
    - **What breaks if this is wrong.** A reader that parsed field lines itself would be a second reader of a
      value, and a query over a file would disagree with the gate of the repository it was exported from.
  - *Amended* on 2026-12-13: **each node lists its citers outside every Entry's document, each Registry says how its
    ids are read, and the answer is read inside the clone, from fetched ledgers.** The two fields are added, so they keep
    the format number (decided; built on 2026-12-13, AC-323 and tests `test_adr30_2_1_*`); the two refusals are built,
    and stated here so that no change loses them (AC-323).
    - Each node gains `outside_citers`: the citations and links of its Address that `/v1/citers` lists at that tree
      in a file that is no Entry's document, each as a brief lists it among its citers (`path`, `line`, `kind`,
      `outside_policy`, `history`, and `span` for a name), in the brief's order. `citations` lists none of them
      (above), since their text is in no root; these items are how a brief over the file lists them as the clone's
      brief does (section 2.6).
      *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-323): the items are every citation and link of the Address that `/v1/citers`
      lists and that no node's text holds: in a file that is no Entry's document, and in a Registry file outside
      every row, such as above its first. The test is the brief's: a citer the clone's brief lists and no root holds
      is an item, so the brief over the file lists it too.
    - *Amended* (decided on 2026-12-14; built on 2026-12-14, tests `test_adr30_2_1_*`): the keys of `declared` are the
      configuration's own, so a reader maps them
      to `.tessera/registries.toml` without a table: `file_name` or `rows` for the Registry form, `headings`,
      `sections` and `fields` for the shape, `cite_policy`. A key is written once the declaration it reads is built
      (`id_width`, `id_separator`, `cite_separator`), and an added key keeps the
      format.
    - Each item of `kinds` gains, in `declared`, the keys of its declaration that the Citation grammar reads:
      `cite_policy`, and `id_width`, `id_separator` and `cite_separator` once each is built (ADR-4.2), each as the
      configuration declares it or its default. The reader reads an Address written in a prompt or an argument by
      this grammar alone.
    - At a folder above the clone (ADR-37.2.3) the command is refused `E-ROOT-WRITE` and answers nothing, as it is
      today: there every path of an answer would start with the clone's path from the folder, and a file would
      depend on where its export ran. In a clone that never fetched its ledgers, the read is refused with the
      findings `check` gives, `E-CHECK-LEDGER`, as it is today, its `next:` `tessr system fetch`: from no Ledger,
      every Address of the tree would read as above the clone's Ledger view.
    - **What breaks if this is wrong.** Without the items, a brief over a view that shows everything lists fewer
      citers than the clone's. Without the reading keys, the reader of a Registry declared
      with an id width or without a separator misses, in a prompt, an Address the engine's hint names. Served at the
      folder, two exports of one commit differ by a path prefix, and a pinned digest fails for a change of working
      directory. Answered from no Ledger, a CI job whose checkout fetched its branch alone would publish a file whose
      every Address is refused, from an export that exits 0.
  - *Amended* on 2026-12-13, second (decided; built on 2026-12-13, AC-323, AC-567 and AC-568): **the answer carries
    the commit's own date, the verdict
    `check` gives the tree, the repository's identity, each Registry's Ledger head, and for each verified foreign
    Citation a digest of what it was verified against; and it is refused in a shallow clone.** The fields are added,
    so the format number stays.
    - `committed`: the committer date of the commit the answer reads, in UTC, to the second, as
      `YYYY-MM-DDTHH:MM:SSZ`; `null` for `worktree` and `staged`, which read no commit. It is the repository's own
      claim, set by the machine that made the commit. No clock of the exporter's or the reader's enters any answer
      or file.
    - `verdict`: `{"exit", "findings"}`, the exit status of `tessr check --tree <tree>` at that tree, under the same
      Ledger view and the same fetched scopes, debt files excepted as `check` excepts them, and the number of findings
      it prints, judged in the same request, so the two never describe two Ledger views.
      *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-329): it gains `foreign`, how many of those findings are foreign
      Citations `check` refuses, so that `foreign_broken = "mark"` (section 2.8) exports exactly when `findings`
      equals `foreign`. Counting the refused foreign lines of `citations` would not do: a finding of another kind
      can stand beside them with no line, and a count matched by coincidence would publish it. A field added, so the
      format stays.
    - Each item of `kinds` gains `ledger`, the commit id of its Registry's Ledger head in the answer's Ledger view, so
      a digest of the heads of some registries alone can be computed from the answer.
    - `identity`: the repository's fingerprint (below), or `null` where it has none. Each item of `scopes` gains
      `identity`, the fingerprint the scope's last fetch brought, and `committed`, the committer date of its `tip`, in
      the same form; each `null` where the fetch brought none.
    - `cited`, on each foreign Citation whose `verdict` is `verified`: the SHA-256 of the canonical JSON of
      `{"names", "state", "superseded_by", "text"}` for the cited node as a brief of it at the scope's fetched tip gives
      them: the node the Citation names, a section when it names a section, `text` its bytes, `state` and
      `superseded_by` its own, and `names` the names bound to it when it is a Global entry, else `[]`. Every other
      Citation's `cited` is `null`. A merge computes the same digest from the cited repository's file and compares
      the two (ADR-38). Text alone would not do: a retirement, a successor, or a name released and
      bound again changes what a Citation of the node means and no byte of its text.
      *Amended* (decided on 2026-12-14; built on 2026-12-14, tests `test_adr30_2_1_*`): **the digest reads the tree at
      the commit, never its history.** `text` is
      the node's bytes in that tree, `null` when its document is not in it, as for a retired node whose file was
      deleted; in a file, that is a node whose `text_from` is not `null`. Each hop of `superseded_by` is its
      `address` and its `state`, with no title. Every `state` in the digest, the node's and each hop's, is the
      Ledger's alone: `retired`, `released` or `removed`, and `active` for every other, since `bound`, `followed`,
      `relinked`, `pending` and `unbound` say where the file is found, and `followed` and `pending` are read from
      history; a merge maps a file's states the same way. The citing repository holds the scope's tip at depth 1 and
      its ledgers whole, where the cited repository's export reads its full history: a field read from history would
      differ between the two ends at one commit, and the merge would refuse, `E-KB-MERGE`, a Citation nothing
      changed. A document still in the tree keeps its text in the digest, retired or not; a retirement, a release or
      a removal still changes the digest.
    - **In a shallow clone the read is refused**, `E-CHECK-SHALLOW`, its `next:` `git fetch --unshallow; in CI, check
      out with fetch-depth 0`, whether the clone was cut at a depth or at the horizon its configuration declares. Past
      a shallow boundary, an ended Entry's last text is unknown, where a full clone holds it: two clones of one commit
      would answer two graphs, and two files, under one stamp.
    - **The fingerprint.** `tessr system identity` creates it once per repository and prints it: a commit with no
      parent, whose tree holds one file of 32 random bytes written in hexadecimal, made with the Ledger's own author
      line, and pushed create-only to `refs/tessera/identity` on the remote; in Local mode it is written there in the
      clone. A second run, or a run that loses the race to create it, prints the one the remote holds. It is a write:
      while a bump is in flight it waits for the landing as every writer does (RUL-208, point 4). No other command
      writes, moves or deletes the ref, and a Ledger reset, purge or clear keeps it, since it names the repository,
      not its numbering. `tessr system fetch` fetches it whole with the ledgers, and a scope's fetch brings the
      foreign one with the foreign ledgers (ADR-33.2.3).
      *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-320 and AC-568): no line of the clone's git
      configuration fetches it, so a plain `git fetch`
      does not bring it; `tessr system fetch`, `sync` and `system identity` do. The fingerprint never moves once
      made and only the export reads it, which is refused `E-KB-IDENTITY` without it, its `next:` `tessr system
      identity`, which prints the one the remote holds. A fifth fetch line would change every clone's configuration
      for one ref one command reads.
      *Amended* (decided on 2026-12-14; built on 2026-12-15, AC-568): it is created in a tree that drafts every act too, the
      policy `policy.draft = "all"` included: the fingerprint is no drafted act (ADR-34.2.11.4).
    - **Why this fingerprint.** A namesake must not share it, and both ends of a merge must read it: the repository
      exported, and a repository that cites it, which holds the foreign tip at depth 1 and the foreign ledgers whole.
      - The root commit fails both. A shallow checkout reports its boundary commit as a root, a citing repository
        holding one commit cannot compute it at all, and a fork shares it.
      - The root commit of a Ledger fails the first. An initial Ledger commit is built byte-deterministic, a function
        of the Registry key, its prefix, its counter, its adopted rows and a day, so every repository that declares
        `adr` with the prefix `ADR` and allocates from nothing holds the same one.
      - A value in `.tessera/registries.toml` fails the first: a fork, and a repository made from a template, copy the
        tree and the value with it. A new key is also a bump of the schema.
      - A random value in a ref of its own passes both. A template copies no ref. Whether a host's fork copies the refs
        under `refs/tessera/` is not verified, and either way is safe: a copy that carries the ref claims to be the
        repository, and is merged beside it only renamed (ADR-38); one that does not makes its own.
      - What it does not prove: anyone can write a file that claims a fingerprint copied from another file. It tells
        repositories apart by accident, never against an author who lies. Who published a file is the signature's to
        prove: a merge proves each part's identity by its publisher's signature, with a key the merge's configuration
        pins, and refuses a part it cannot verify (ADR-38, section 2.2).
    - **What breaks if this is wrong.** A fingerprint a namesake shares binds a Citation to another repository's text.
      One a shallow checkout changes binds nothing exported from CI. A digest of text alone closes, as resolving, a
      Citation of a node retired since. One read from a clock makes two exports of one commit two files, which no
      single signature covers.
  - *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-323, AC-333 and tests `test_adr30_2_1_*`): **three
    fields the equality of section 2.6 found missing.** Each is added, so
    the format number stays.
    - Each item of `names` gains `ended`: every name of the Entry the tree does not read active, as `list` answers
      them, in the order of the Ledger's names record. A brief by such a name, and `list`, read it.
    - The answer gains `excluded_files`: how many tracked files the Citation scope leaves out, a Global entry's
      brief's `coverage.excluded.files`.
    - Each item of `outside_citers` gains `ranges`: the token range of each Citation the item stands for, as
      `/v1/citers` answers it, in Unicode code points, sorted by their first column.
    - **What breaks without them.** Over an import, a brief by an ended name is refused where the clone answers it,
      a Global entry's brief carries no count of excluded files, and `citers` lists an outside citer with no range.
  - **`recorded`**, on each root (AC-draft-dce5e6-1; decided, not built): the path its Ledger row records, whether or
    not the tree holds a file there. It is whole, from the repository's root; for a row of a File registry it is that
    file's path, without the row's key; and it is `null` only where the row records no path. An Entry removed, retired
    or moved since has no `path` in the tree, or another one, and the residue gate reads for the recorded one too
    (section 2.5). A root whose `title` is `null` and whose `text` is its last one also holds `last_title`, the title
    that text gives, read as the tree's are, by the Registry's own form: the gate looks for it, and `kb` may not import
    the reader of rows and labels (ADR-19.2). The exporter writes neither field in a file. Both only add, so the format
    number stays.
  - Order: nodes by Registry key in bytes, then number, a root before its sections; citations by root in node
    order, then `within`. Canonical JSON (UG-19.3).
  - A read (UG-21.1): it writes no file of the tree, no index, no Ledger and no ref, and never fetches, as the MCP
    door's reads do (UG-6.4); it may fill the Derived index, as every read may.
- **Every other read the exporter could make exists today and is not used.** One request is the only way the whole
  graph shares one coordinate and one Ledger view; the composed reads of section 1 do not, and miss sections,
  positions, links, aliases and followed moves besides.
- **What breaks if this is wrong.** Composed from 785 calls, a Knowledge base mixes two Ledger views when a fetch
  lands mid-export, and its redaction has no byte offset to cut at, so it either leaks a private Address or cuts
  text it cannot locate. A Python import instead would make every refactor of `tessr`'s internals a break of the
  exporter, the coupling RUL-155.2 forbids.

### 2.2. Where it is built, its licence and its tests

- **The exporter, the merge and the import are modules of `tessr`**, under `src/tessr/kb/`, and their commands are
  `tessr kb …` (section 2.8). No package of their own is built. The exporter reads the graph in process, from the
  builder `POST /v1/graph` answers from, so one request still reads one tree under one Ledger view and one stamp.
  `tessr system graph` stays the published form of that answer, and its `format` versions every file across Tessera's
  releases (section 2.1).
- **The engine reads the format to serve it** (section 2.6), so the format's writer, its merge and its reader are one
  codebase, changed in one pull request and tested by one suite.
- **The licence is Tessera's.** Every file of `src/tessr/kb/` is part of the Licensed Work, under BUSL-1.1 as the rest
  of `tessr` is, and no MIT-0 File is added. Reading a file is running the engine, so a consumer's production use
  falls under the same Additional Use Grant as any other use of `tessr`.
- **One suite.** The tests of the exporter, the merge and the import are Tessera's, under `tests/`, and run on every
  change to `src/`. The equality of an imported view with its clone (AC-333) is one of them, so a change to the graph,
  to the brief or to the door fails where it is made.
- **What breaks if this is wrong.** A second package that writes a format the engine reads holds one contract in two
  codebases: a field the exporter adds and the engine does not read is served as absent, and only a cross-package
  suite would say so.

### 2.3. The Knowledge base file

- **A zip archive of four members, in this order** (AC-326, AC-327):

  | Member | Holds |
  |---|---|
  | `manifest.json` | `{"format": 3, "stamp", "registries", "counts", "members"}` |
  | `nodes.jsonl` | one line per node the view shows, and one per card `allow` keeps (section 2.5), in the graph's order: the graph's node fields, `text` replaced by `text_bytes`, its length in `text.md`; a section's `within` recomputed in the view's text; `equal_titles` cut to the entries the view shows |
  | `citations.jsonl` | one line per Citation the view keeps, an open one included (section 2.5), the graph's fields, `within` recomputed in the view's text, `range` the source's, `null` while the view withholds anything (AC-326; decided, not built) |
  | `text.md` | every shown root's text as the view serves it, concatenated in node order, each root starting at the sum of the earlier roots' `text_bytes` |

  - `stamp`: `commit` (40 hex), `configuration` and `ledger_digest` as the graph gives them, `tessera_version`,
    `exporter_version`, `scope`, `project`, `slugs`, `scopes`, the graph's item for each foreign scope a kept
    Citation names, and `view`: its `name`, `dangling`, `history` and `open` (sections 2.4 and
    2.5). Neither the view's `include` and `exclude` nor any digest of the policy file is written: an exclusion
    names what the view withholds, and a digest of the policy file confirms a guessed exclusion in a few hundred
    tries. The policy file's digest is in the export's printed record (section 2.8).
    *Amended* (decided on 2026-12-13; built on 2026-12-13, AC-327): `view` also holds `withholds`. It is `false` when the file's lines
    and text are the graph's own: every node of the graph has its line, with the graph's text and no card, and every
    Citation its line. It is `true` otherwise, whatever withheld it: a node left out, a section cut, a Citation
    removed, redacted or carded, a retired text left out under `history = false`. It is the one bit the file says
    of what its view leaves out, and every answer of the reader carries it (section 2.6).
    *Amended* on 2026-12-13, second (decided; built on 2026-12-13, AC-326, AC-567, AC-568 and AC-569): `stamp` also
    holds `committed`, the graph's (section 2.1),
    which says how old the file's knowledge is, `identity`: `{"repository", "fingerprint"}`, the view's declared
    `repository` URL or `null` (section 2.4) and the graph's `identity`.
    Each item of `scopes` holds the graph's `identity` and `committed` for that scope, so an answer can say how old a
    foreign verdict is. While `withholds` is `true`, `ledger_digest` is the digest of the Ledger heads of the
    registries the view shows, computed from `kinds[].ledger` as the engine computes a Ledger digest: a mint in a
    withheld Registry changes no byte of the file. No member holds the time of the export.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-569): while `withholds` is `true`, each item of
    `registries` holds `ledger` `null`,
    as it holds `counter`. A Ledger head moves with every act on its Ledger, a withheld Entry's mint or retirement in
    a shown Registry included, so two exports of one commit whose heads differ in Registry X tell that something
    happened in X that the file does not show. `ledger_digest` stays, a coordinate as the commit's id is: it names
    the Ledger view the file's states were read under, and tells that a shown Registry's Ledger moved, never which.
    No reader reads the heads: the import answers `kinds` without them, and a digest recomputed from heads its own
    writer wrote proves nothing. **What breaks if this is wrong:** excluded from the comparison instead, the heads
    would publish, per Registry, when withheld work happens, and the test that should catch it would be told to
    look away.
  - `registries`: each Registry the view shows a node of, as `kinds` answers it, with `counter` `null` and `counts`
    over the shown nodes. A Registry the view shows nothing of is absent.
    *Amended* on 2026-12-06 (RUL-198; decided; built on 2026-12-14, tests `test_adr30_2_3_*`): each carries its
    `declared` as `kinds` gives it
    (section 2.1), and each shown root's line of `nodes.jsonl` its `fields`, `within` recomputed in the view's text.
    The exporter cuts from every `cites` list a Registry key the view shows nothing of, and lists no item for a
    field whose bytes the view withholds or rewrites.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-333 and tests `test_adr30_2_3_*`): **what an import
    needs to answer as the clone does.** A Global entry's line of
    `nodes.jsonl` holds `names`, its primary name first, then its aliases in the order its row writes them, as the
    graph's `names` gives them (section 2.1), and `ended`, as the graph gives it: a name goes with its Entry's line,
    ended or not, so a withheld Entry's names are in no line. While `withholds` is `true`, `ended` is empty unless the
    view's `history` is `true` (AC-569; decided, not built): a name a shown Entry no longer has is its history, as its
    last text is. The Global registry's `path` then names only its files that hold a shown Entry (same clause).
    Each item of `registries` holds `counter` as `kinds` gives
    it while `withholds` is `false` (section 2.6), and `null` otherwise, and the stamp holds `excluded_files` under the
    same rule, since both count what the repository holds and not what the view shows, and while `withholds` is `false`
    the items are the graph's `kinds` whole, a declared Registry with no node included; a Registry the view shows
    nothing of is absent only while `withholds` is `true`. These keys only add, so the format stays 3 and `requires`
    gains no name. **What breaks without them:** an import refuses `brief <name>` and the hint's names, `find` has no
    field to filter on, and `kinds` differs from the clone's on a view that withholds nothing.
    *Amended* (decided on 2026-12-17; built on 2026-12-17, AC-333): **a name the configuration declares keeps its
    passage.** A Global
    entry that the configuration declares, a Registry's own names (ADR-23.2.6), has no text: its brief's `text` is
    empty. A clone's `find` still reads one passage for it: the configuration's lines that declare its names, at the
    line `resolve` gives. Its line of `nodes.jsonl` therefore holds `declaration`, `{"lines": [<first>, <last>],
    "text": "<bytes>"}`: the line range and the text of that passage as the clone's `find` serves them, read from the
    configuration the export reads, a comment on those lines included. Over an import, `find` reads that passage from
    it, so both count and serve the same passages. The key goes with the Entry's line, so a withheld Entry's
    declaration is in no line. It only adds: the format stays 3 and `requires` gains no name. An older engine reads
    past it and serves no passage for the Entry, as every engine did before. A file exported without it gives none
    to a newer engine either, until the next export. **What breaks if this is wrong:** set aside instead, `find`
    over a knowledge base never finds a Registry's Entry in the Global registry by its own name, where the clone
    does, and every `find` of that Registry counts fewer passages than the clone's. A run that compares the two, as
    AC-576's step 4 does, could then never print `0 differences` on a repository whose registries declare names.
  - `members`: `[{"name", "bytes", "sha256"}]` for the three other members.
  - Every JSON byte is canonical: keys sorted, no space, UTF-8 unescaped, one LF after each line.
  - *Amended* (decided on 2026-12-13; built on 2026-12-14, AC-570): **what a reader must understand, the file
    says.** `manifest.json`
    holds `requires`, the sorted names of the features a reader must implement to answer from the file truthfully. A
    reader refuses a file that requires a name it does not know, `E-KB-REQUIRES`, naming it, and reads past a key it
    does not know that no required name covers. A field that only adds stays out of the list; one that changes how
    another field must be read enters it: `withholds`, a Citation's `judged`, the reading keys of `declared`,
    `outside_citers` and the foreign `cited` are each a name. This is the split git's repository format extensions
    make: the number stays, and an older reader refuses a newer file whenever it would misread it. The exporter writes
    only the keys it reads and drops any other key of the graph's answer, since a key it does not know is one it cannot
    cut under a view. The first member says what the file is: `manifest.json` for one repository's file, `merge.json`
    for a merge (ADR-38); a reader refuses a first member it does not read, `E-KB-FORMAT`.
    **A file from a newer Tessera is served and said to be newer.** Given a file whose `tessera_version` is newer than
    its own, and whose `requires` it understands, the engine imports it: every answer about its part holds
    `"newer_tessera": true` in `knowledge_base`, and the door's instructions say what a part whose `newer_tessera` is
    true means (amended on 2026-12-16, section 2.6). Refusing would make every Tessera release a flag day for every consumer; serving with no
    word would present an untested pair as tested.
    Once a file is published, a reader and a merge read a stated range of formats, and each raise of the format ships
    with a file-to-file upgrade where the new field can be derived from the old file, or a statement that it cannot.
    **What breaks if this is wrong:** an older reader that skips a key it does not understand serves a newer file as if
    the key were absent. When that key is `withholds`, a link's `judged` or a reading key, the agent never learns it,
    and the answer differs from the repository's without a word.
  - *Amended* (decided on 2026-12-13; built on 2026-12-14, AC-580): **the container is checked whole.** `tessr kb verify`, `tessr kb merge`
    and the import refuse, `E-KB-MEMBER`, a zip that is not exactly its stated members in order, contiguous from byte 0: bytes before
    the first member, a member not named, two members of one name, an archive comment. Each member's declared size is
    checked against the load bound, `--max-load-bytes` on a command and `max_load_bytes` in the trust file, 256 MiB
    by default, before it is inflated, and inflating stops at the declared size. `unzip` and
    Python's reader resolve such files differently, so a person reading `text.md` and an agent reading the reader
    would read two texts.
  - *Amended* (decided on 2026-12-13; built on 2026-12-13, AC-579, but for the session with an agent AC-579 marks
    not built): **an agent with no tool but a file reader answers from the file as the engine would** (AC-579). The file is what moves (section 2.7), and an agent without Tessera, a
    claude.ai chat among them, is handed it with "read this". So the file reads without Tessera:
    - **Five members**: `manifest.json`, then `README.md`, then `nodes.jsonl`, `citations.jsonl` and `text.md`.
    - **`text.md` names what it holds.** Each root's text stands after one line of its own, `<!-- tessera: <Address> ·
      <title> · <state> -->`, and is followed by a line ending when its text has none. Each root's line of
      `nodes.jsonl` gains `text_at`, the byte where its text starts in `text.md`, and `line_at`, the line, in place of
      the rule that each root starts at the sum of the earlier roots' `text_bytes`. The bytes of each text are those
      the view serves.
    - **`README.md` is the file's reading instructions and its index**, written for an agent, fixed text with tables the
      exporter fills, in this order: what the file is (the project, the scope, the commit, its date, the view, and
      whether it withholds); what an Address is (`<PREFIX>-<n>`, `.n` for a section, `<scope>::` for another
      repository's, the prefixes the file declares with their Registry titles and the reading keys of section 2.1);
      how to find an Entry (the index below, then the lines of `text.md` it names); how to answer: read the lines, cite
      only an Address the index lists, and answer an Address the index does not list "not in this knowledge base: its
      repository never allocated it, or this file's view does not show it", never that it does not exist; what
      `[withheld]` means (something was withheld here, never what) and what a card means (an Entry known by its
      Address, title and state, whose text is not in this file); what a foreign Citation's verdict means and where each
      is listed; and, when `withholds` is `true`, the sentence of section 2.6. *Amended* (decided on 2026-12-14; built on
      2026-12-14, AC-579): the paragraphs claim nothing the file does not hold. `text.md` holds the text of each Entry the view shows whole,
      as the view wrote it at the commit, which under `remove`, `allow` or `redact` differs from the repository's
      where a link or a Citation left the view. An Address written in that text that the index does not list is
      answered as one the index does not list: the view left it out, or the repository never allocated it. What the
      view left out, an Entry, a section or a Citation, is absent from the index, and its absence says nothing of the
      repository. A foreign Citation's text is not in the file. An answer holds as of the commit and its date. Then
      the index: one row per node the file holds, `| Address | Title | State | Lines of text.md | Cites |`, a
      section's lines inside its root's, a card's lines empty; then one row per foreign Citation, its root, the
      Address as written, its verdict and the commit it was judged at. Of the text a view cut, the paragraphs say, true
      of each policy (AC-579; decided, not built): `where the view withholds something, a link may be its words alone,
      an Address may be plain words, and [withheld] may stand for either`, the marker in backticks.
    - **The single-file form**, `tessr kb text <file>`, prints `README.md` then `text.md` as one Markdown text, for an
      agent that takes pasted text alone; for a merged file, the merge's `README.md` then each part's
      (ADR-38). It is whole only within the agent's context. On 2026-12-13, on this repository's default
      branch, the root texts of a full view held 3 038 822 bytes and its 5 463 nodes an index of about 716 000 bytes;
      on Tessera's private half the same day, 1 423 550 and about 139 000. At about 4 bytes a token, a merged single-file form of
      the two is over a million tokens. `tessr kb text` therefore prints a notice to standard error when its form passes
      400 000 bytes, about 100 000 tokens, naming the size: past it, an agent reads the zip's members by the index with
      a file reader, which every agent that reads files has.
    - **What breaks if this is wrong.** Instructions that leave a rule out, the "not in this knowledge base" answer, the
      marker, the card, or a foreign verdict, let a toolless agent say that a withheld policy does not exist, read
      `[withheld]` as text, or cite a foreign Address as verified: the same differences the reader is built to refuse.
- **Two identities, each with its use.**
  - **The file's digest**, the SHA-256 of the zip's bytes, is the deploy identity of the one canonical build: CI
    exports the file once, and its storage's checksum names these bytes. A consumer pins it with `tessr kb verify
    --expect` (section 2.8).
  - **The content identity**, the SHA-256 of `manifest.json`, which names every other member's SHA-256, is the
    content check across platforms: two builds of equal inputs on two deflate implementations have two file digests
    and one content identity. `tessr kb verify <file>` prints both, and refuses a member whose digest differs.
- *Amended* (decided on 2026-12-13; built on 2026-12-13, AC-326 and AC-567): the inputs below, stated exactly: the commit, the Ledger view, each
  open scope's fetched tip, Tessera's and the exporter's versions, the policy file and the view's name. Equal inputs
  give an equal content identity; a shallow clone gives no file (section 2.1).
- **Determinism.** A Knowledge base file's members are a function of four inputs: the graph answer's bytes, the
  policy file's bytes, the view's name and the exporter's version. The graph answer is a function of the commit,
  the configuration commit, the Ledger heads and Tessera's version, as a brief is (UG-4.3), and of the fetched tip
  and Ledger heads of each foreign scope the tree cites (ADR-33.2.4); the stamp names all of them but the policy
  file. No member reads a clock, a locale, an environment variable, an absolute path or a
  hash table's order. So:
  - equal inputs give an equal content identity, on every platform and Python release the package supports;
  - the zip's bytes, so the file's digest, are equal too where the deflate implementation is the same: members
    stored in the order above, deflated at level 9, dated 1980-01-01 00:00, external attributes a regular file of
    mode 0644, created on Unix, no extra field, no data descriptor, no comment. Python 3.14's `zlib` may be built on
    zlib-ng, whose bytes are not promised equal to zlib's, so a deploy pins the canonical build's digest and never
    expects a rebuild elsewhere to reproduce it. No deflate of the package's own is written.
- **Readable without git, an engine or this package**: `unzip -p <file> text.md` prints the text, and each other
  member is JSON. The file is read whole: the engine imports it into memory when it starts.
- **What breaks if this is wrong.** A member that iterates a set or reads the clock gives two files for one commit,
  so a deploy republishes unchanged knowledge and no one can prove which commit a published file shows. A consumer
  that pinned the content identity alone would accept a file rewritten with its manifest; one that pinned the file's
  digest of a rebuild would refuse the canonical file.

### 2.4. The view policy file

- **TOML, its path given by `--policy`, `views.toml` by default.** It lives with the exporter, never in
  `.tessera/registries.toml`, and Tessera never reads it (RUL-155.4). One file declares any number of views:

  ```toml
  schema = 1

  [views.public]
  include = ["user-guide", "lexicon", "ADR-12", "ADR-23"]
  exclude = ["ADR-23.2.5", "UG-18"]
  dangling = "redact"

  [views.team]
  include = ["*"]
  dangling = "allow"
  history = true
  open = ["platform"]
  ```

- **The unit is the node.** `include` names Registry keys, the Global registry's included, or Entry addresses, or
  `"*"` for every Registry the configuration declares at export; `exclude` names Registry keys, Entry addresses or
  section addresses. A Global entry is selected by its primary name or an alias, never by its number, a person's
  handle for it being its name (RUL-174.2, ADR-23.2.10; decided; built on 2026-12-13, AC-328). An `include` naming a section, an
  Address of the Global registry's prefix, its `next:` naming the name in its place, and any string that is no
  declared key, no declared name, no Address of a declared prefix and not `"*"`, are refused before anything is read
  further, `E-KB-POLICY`, naming the view and the string.
  *Amended* (decided on 2026-12-14; built on 2026-12-15, tests `test_adr30_2_4_*`): an Address written with leading
  zeros, `ADR-003`, is refused
  there too, its `next:` the Address unpadded, `ADR-3`. A view's strings follow the Citation grammar, where a padded id
  is a finding (ADR-2.2, `E-CITE-PADDED`), and a folder's name is no Address.
- **The default is deny.** A node is shown when an `include` covers it and no `exclude` covers it: a Registry covers
  its entries and their sections, an Entry its sections, a section its subsections. A view with no `include` shows
  nothing. `"*"` is the one way to show what is minted after the policy was written, and it is written on purpose.
- **A withheld section is cut from every shown ancestor's text**, its heading included, and replaced by one line,
  `[withheld]`, so a reader sees that something was withheld, and not what.
- **`history`**, `false` by default (RUL-157): a retired or removed node the view selects shows its card (Address,
  title, state, `superseded_by`) and no text. With `true`, it shows the text its last state held, as a
  brief does. An Entry removed because it was sensitive keeps its last text in history; the default keeps it there.
- **`open`**, none by default (RUL-197; decided; built on 2026-12-13, AC-328 and AC-329): the foreign scopes a Citation of the view may
  stay open into, each a scope the configuration declares (ADR-33.2.7). An exported file holds one scope, so a
  Citation of another repository has no target in it; `open` names the repositories whose files the publisher
  expects a merge to bring (section 2.5). A string that is no declared scope is refused `E-KB-POLICY`, as an
  `include` is. *Amended* (decided on 2026-12-13; built on 2026-12-13, AC-328): so is a scope declared `judged = false` (ADR-33.2.3),
  whose tokens make no Citation: the graph lists none of them, and `open` would name nothing to keep open. Both
  are judged against the graph's `declared_scopes` (section 2.1). A declared scope that no listed Citation cites is
  accepted and adds nothing to the file: no Citation stays open into it, and the stamp names no tip for it.
- **No `url`**: nothing serves a view in this stage (section 2.7), so a view declares no address to be served at.
- **`repository`**, optional (decided on 2026-12-13; built on 2026-12-13, AC-568): the URL that names the repository in the view's file,
  `https://` with a host and a path and no user information, query or fragment, written as the publisher wants it
  read. Anything else is refused `E-KB-POLICY`, naming the view. It is declared, never read from the clone's remote: a
  CI checkout's remote URL can carry a token, and an SSH clone and an HTTPS clone of one repository name it apart, so
  two exports of one commit would differ. A view of a private repository leaves it out, and its file names its
  repository by the fingerprint alone.
- **`foreign_broken`**, `"block"` by default, or `"mark"` (decided on 2026-12-13; built on 2026-12-14, AC-329):
  whether a
  foreign Citation `check` refuses stops the export, or is kept and marked (section 2.8).
- **The marker is fixed**: `[withheld]`, the same bytes at every place it is written, never numbered and never
  derived from what it replaces. An Address has a few thousand possible values, so a hash of one is read back by
  trying them all.
- **Why deny.** The two ways to be wrong are not symmetric. An allow default publishes, at the next export, every
  Entry minted after the policy was written, a private one included, and nothing reddens. A deny default leaves a
  new public Entry unpublished until a line names it, which the reader of the view sees at once.
- **GitOps is a direction, not a decision** (RUL-155.4): the file is an input named by its path, so a pipeline can
  take it from any repository. Nothing here deploys it.

### 2.5. A Citation that leaves a view

- **A Citation leaves the view** when it stands in text the view shows and its target is not shown: an `address`
  Citation whose `to` is a withheld node, or `null`; a `link` whose destination is no shown node's file, or names an
  anchor inside a withheld section. A `superseded_by` hop whose target is withheld is treated as an `address`
  Citation. A Citation inside a withheld section goes with its section.
- **A foreign Citation stays open or leaves the view** (RUL-197, points 1 and 3; decided; built on 2026-12-13,
  AC-329). Its
  target is in another repository's file, never in this one.
  - **Open.** When the view's `open` names its scope and its verdict is `verified` or `unverified`, its bytes stay
    as written, its line in `citations.jsonl` keeps its `scope`, `to` and `verdict`, and no policy applies to it. A
    merge closes it against the other repository's file, or leaves it unverified where that file is absent.
  - **Leaving the view.** A foreign Citation that is `refused`, or whose scope `open` does not name, leaves the view and
    meets `dangling` as any other does. *Amended* (decided on 2026-12-13; built on 2026-12-14, AC-329): a refused one reaches an
    export only under `foreign_broken = "mark"`, since `check` refuses it otherwise (section 2.8). There it does not
    leave the view: its bytes stay as written whatever `dangling` says, and its line keeps `verdict` `refused` and its
    `code`. `.tessera/ignore.toml` is no route: `check` matches an ignored finding against the tree's local citations
    alone, so an entry naming a foreign one is stale. Under `allow` it is kept as an open one is, with no card: the
    graph holds no foreign node.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-329): **`mark` keeps a refused foreign Citation only
    when `open` names its scope.** `open` is the publisher's consent that the file name a scope; `mark` says that a break does not
    stop the export. A refused foreign Citation whose scope `open` does not name leaves the view and meets `dangling` as
    a verified one of that scope does, and `README.md` lists it nowhere. **What breaks if this is wrong:** kept with its
    `scope`, `to` and `code`, it would name a repository and an Address there that the publisher chose not to name,
    because the Citation is broken.
  - **In the plan.** `--plan` and the `block` refusal put the foreign citations that leave the view in one group
    per scope, named by the scope and ordered with the other groups by count; the plan counts the open ones per
    scope, in no group.
  - **What breaks if this is wrong.** With no `open`, the export of a repository that cites another is red on every
    such Citation, or drops them unseen as format 2 does: Tessera's private half writes 801 of them inside its
    entries (counted by the Citation grammar on 2026-12-04). With every scope open by default, a view cut for one
    audience publishes the name of each repository it cites and the numbers cited there.
- **A `name` Citation never blocks and is never redacted.** A declared name is a word of the shown text, so its
  bytes stay. When its Global entry is withheld, the edge goes, except under `allow`, which keeps it.
  *Amended* (decided on 2026-12-13; built on 2026-12-14, AC-569): **a `name` Citation whose Global entry the view
  withholds meets `dangling` as an `address` Citation does.** `block` lists it, grouped under the Global registry's key; `remove`
  keeps its bytes as plain words and drops the edge; `allow` keeps both and shows the Global entry as a card; `redact`
  replaces its bytes with `[withheld]`. A name written in another case is a common word and stays. **What breaks if this
  is wrong:** under `redact`, the one policy that promises the reader learns nothing of a target, a name declared in a
  private Lexicon and written in shown text is published.
- **Citers from outside the view are never shown, under every policy.** A brief or a `citers` answer lists only
  citations that stand in shown text. A Citation from a withheld node, or from a file outside every Registry, would
  name a path, an Address and a title the view withholds.
- **What the rest of this section says of the residue gate, of one title, of source coordinates, of the links that
  `allow` and `redact` cut, is decided, not built**: AC-draft-dce5e6-1 states it, and the clauses so marked of AC-326,
  AC-329, AC-330 and AC-569.
- **Non-interference: what a view withholds changes no byte of its file** (AC-569). Two trees whose shown part is
  equal give files of equal bytes, or the export is refused, outside the stamp's `commit`, `configuration`,
  `committed` and `ledger_digest`, and section 2.9's list. "Shown part" is what the view serves: its nodes' served
  text and fields, and the citations that stand in it. To hold this, beyond the cut of the text:
  - of a withheld node, the file holds no text, title, name, alias, path or citer, except the card `allow` shows;
  - **a node has one title in the file.** It is computed once, from the served heading, whatever form writes the
    heading (`#`, a line of `=` or `-` under it, front matter), and every copy takes it: `equal_titles`, each hop of
    `superseded_by`, the index of `README.md`, the line above the text in `text.md`. So a Citation cut from a heading
    is cut from every copy. Front matter holds no link and no name that cites: a link to a withheld file in a title
    written there is not cut, and the residue gate refuses its path, under every policy. A title that a cut stands in,
    and whose words its heading line does not hold, cannot be cut, and is a place of the gate, at that line;
  - **a card's title is shown text.** A retired Entry the view selects shows its title and no text, so a Citation in
    that title meets `dangling` as any other does: `block` lists it, `remove` and `redact` cut it, and `allow` cuts
    the destination of a link to a withheld file, in the title of a card it shows too. A Citation in the title of a
    card that `allow` adds brings no other card;
  - a `superseded_by` whose first hop is cut is left out, as of an Entry with no successor;
  - a card's `reason` is left out unless the view's `history` is `true`; a node's refused `resolve` loses its
    suggestions, each an Address and a title, and its `location` names no line;
  - **while `withholds` is `true`, no source coordinate is in the file**: a node's `line`, `resolve`'s `lines` and
    `bytes`, a Citation's `range`, and the `lines` of `table_header` and of `declaration` are `null`, for every node
    and not only in a root that holds a cut. A line number counts what stands above it in the source file, a withheld
    row or a withheld section included. The reader of such a file has no source file to open: `line_at` and `within`
    place the text it does have;
  - while `withholds` is `true`, `outside_citers` is `null`, since those citers stand in files no view shows, and
    `resolve.followed_from` and `resolve.recorded_as` are left out, since a former path carries a former slug, a
    former title;
  - every count counts shown items alone: `registries[].counts`, and each count the reader derives, the coverage's,
    `find`'s totals, a Truncation record's and `hint`'s `not_shown`; `find` reads the `fields` and the text of shown
    roots alone;
  - each node line holds `whole`, `true` when its served bytes are the graph's, with no cut, rewrite or card inside;
    a merge compares a cited node's digest only when its part serves it whole (ADR-38).
- **The residue gate: a withheld thing is looked for in what the file says, never in the forms that could say it**
  (AC-draft-dce5e6-1). The cut reads citations. The gate reads everything else, once the cut is made, and asks one
  question of every string: does a withheld thing stand in it? A bare URL, an attribute, front matter, a comment, a
  code span and a retirement's reason need no rule of their own.
  - **What is read.** The served text of each shown root, and every other string of the file that a document, a Ledger,
    the configuration or the policy file wrote: a title, a `reason`, a `table_header`, a `declaration`, a name, an ended
    one and its successor, a row's key, a path, each string of a refused `resolve`; a Registry's key, title, path, forms
    and `declared`; the project's name, the scope, and the view's name, `repository` and `open`. What the format writes
    is not read: a JSON key, a state, a kind, a code, an Address, a digest, the marker `[withheld]`, which parts two
    words, and the fixed paragraphs of `README.md`. Each of them is read, whatever another holds; a thing listed at a
    line is not listed again for another string that stands on that line.
  - **A path is read before `redact` writes over an Address or a name in it**, its links already cut: the served text
    says `[withheld]-acquisition` where the author wrote `ADR-002-acquisition`. Under `block`, which cuts nothing, the
    bytes of a Citation that leaves the view are not read: `E-KB-DANGLING` lists it.
  - **How it is read: by words.** The rule is a computation on characters, which a test makes without the product and
    without a markdown parser. Its categories, its composition and its case folding are Unicode 15.0's (ADR-23.2.3).
    1. **Decode.** Undo each character reference as HTML does in text, its `;` missing or not, then each run of
       percent-escapes as UTF-8, U+FFFD for what is none; again until nothing changes. Drop the format characters
       (category Cf), then compose the text (Unicode NFC).
    2. **Read it three times:** as decoded; with its markup out; and with its markup out and a space in place of each
       HTML tag, and of each backslash followed by `n`, `t` or `r`, which is how a diagram's label writes a line break.
       The backslashes are replaced first. Markup is each match of three patterns, one after the other:
       - `</?[A-Za-z][^<>]*>`, an HTML tag;
       - `!?\[|\](?:\((?:[^()]|\([^()]*\))*\)|\[[^\[\]]*\])?`, in one pass: a link or an image is its text;
       - ``[*`~]``.
    3. **Cut each reading into words.** A run is a longest sequence of letters and digits (categories L and N). Every
       other character parts two runs, `_`, `\`, `>`, `|` and a line break included. In a run, the digits `0` to `9`
       that follow one another lose their leading zeros, the last digit staying: `v007` is `v7`, and `00` is `0`. A
       letter that has no case (categories Lo and Lm) is a word by itself: Chinese and Japanese put no blank between
       words, and Korean joins a particle to a name. What stands between is a word.
    4. **Compare.** A withheld thing goes through the first three steps as the string does; one that holds no word is
       not looked for. It stands in the string when the words of one of its readings follow one another, whole, in one
       reading of the string:
       - *a path or a slug*: in any case, by full case folding, with no blank between them, unless the path looked for
         holds one. A blank is a character of the categories Zs, Zl and Zp, U+0009 to U+000D, U+001C to U+001F, or
         U+0085;
       - *an Address*: in any case, its number after its prefix, whatever parts them, or nothing: `ADR-2`, `adr 2`,
         `ADR #2`, `ADR2`. The numbers of a section follow with no blank between them;
       - *a name or a title*: in its own case, whatever parts the words.

    **Written whole** is said of a longer shown thing, inside which a hit is none. In one reading of the string, its
    words follow one another, in any case for a path, a key or a folder, and in their own for a name or a title; and
    between each two of them stands what stands there in the shown thing, as decoded. Before the two are compared, `*`,
    `` ` ``, `~`, `[` and `]` are taken out of both; in a path a `\` is a `/`; and in a name or a title a run of blanks
    is one blank, any `>` after a line break in it included. A run that holds more than one line break, a blank line or
    a quote's empty line, is no blank there, and shields nothing. Nothing else is alike, and a doubt shields nothing:
    `security/audit.md` is not the shown `security-audit.md`, nor `Acquire Initech. Board` the shown name
    `Acquire Initech Board`.
  - **What is looked for under every policy: a place.** A path names a document of the withheld side, and its slug is
    often its title. For each withheld root, its path in the tree and its `recorded` one are read, in the ways below. A
    shown path is the path in the tree of a shown root, or the file of a File registry that the view shows. Two
    components of a path are one when their words are, as decoded and in any case, and a withheld path whose components
    are a shown path's is not looked for. A last name **tells** when it holds two runs or more, one of them not a
    number, and says more than an Address: `001-acquire-initech` and `ADR-002-secret-plan` tell; `rulings`, `2026-12-23`
    and `ADR-002` do not.
    - *The file*, by the shortest tail of its path, by whole components, that no shown path ends with:
      `001-acquire-initech.md`, so a relative link, a full URL and a word of prose are one case. Where a shown file has
      the same last name, the tail takes its folder in. Where every tail ends a shown path, as a root's `notes.md`
      beside a shown `docs/notes.md`, the whole path is read. A file whose name without its extension is `README`,
      `index` or `_index`, in any case, is not read so: every folder's file has that name.
    - *Its page*: the path without its last extension, since a site publishes `/001-acquire-initech/`; of a `README`, an
      `index` or an `_index`, its folder, since a host shows the one for the other, and none at the root. It is read by
      the shortest tail that no shown path without its extension, and no shown file's folder, ends with; none, and it is
      not read. It is a hit anywhere when its last name tells, and otherwise only with a `/` or a `\` just before or
      after that name, the tail's own included: `docs/rulings`, and never `rulings`.
    - *Its folder*, where the Registry's `file_name` gives each Entry one, `{n}-{title}/decision.md`: as a page, and
      only when its last name tells.
    - *Its anchor*, for a withheld section of a shown Entry: each slug of each reading of its title, and of its heading
      as written, with its label: `#hidden-terms` and `#2-hidden-terms` of `## 2. Hidden terms`. A shown heading has the
      same anchors, and so has a section a shown Registry declares.

    An **anchor** is a slug just after a `#`, with or without the `-1`, `-2` that a repeated heading takes. A `-` or a
    `_` alone between two words makes one longer name of them, where the shorter one says little: an anchor is no hit
    when one ties it to the word after, nor is a file or a page whose last name does not tell, when one ties it to the
    word before or after. So `release-notes.md` is not `notes.md`, and `old-001-acquire-initech.md` is a hit.

    No place is a hit inside a longer shown path, or that path's last name, written whole, each with its extension or
    without: `2026.notes.md` shown is no hit of `notes.md`. Where the withheld last name tells, only whole components of
    that path shield it, the shown side's own folder or file: `001-acquire-initech.md` is a hit in a shown
    `docs/adr/draft-001-acquire-initech.md`. Nor is a page or a slug a hit inside a whole anchor of a shown heading, or
    of a section that a shown Registry declares, `#5-acquire-initech` for `## 5. Acquire Initech`: whole, the run of
    letters, marks, digits, `-` and `_` just after the `#` is that anchor, in any case, with or without a repeated
    heading's `-1`. That number shields only a hit that ends before it: with `Phase` shown and `Phase 2` withheld,
    `#phase-2` is a hit unless a shown heading has that anchor by its own words. The configuration file, which declares
    a Registry's own names, is no withheld path.
  - **A title has two slugs, and both are read**, here and under `redact`: Tessera's (UGD-8), unless it is the
    `section` of a title that gives none, and the anchor GitHub gives a heading (ADR-8.2). `Décision d'achat` is
    `decision-d-achat` and `décision-dachat`, and a reader of the text may have copied either.
  - **What is looked for under `redact` too: a word.**
    - *The Address* of each withheld Entry, and of each withheld section of a shown one, in its Registry's prefix and in
      each former one.
    - *Each name* of a withheld Global entry, an ended one included, and its slugs as anchors alone.
    - *The title* of each other withheld Entry, and of each withheld section of a shown one, in each of its readings
      that holds two words or more and is no shown node's title; and the slugs of each reading that is no shown node's
      title, of one word too. A slug of one word is read as an anchor alone, `#wedgewood` for `Wedgewood`: GitHub's of
      `Node.js` is `nodejs`, and of `I/O` is `io`, which are words. An Entry the tree no longer holds has its
      `last_title` (section 2.1).
    - *A Registry the view shows nothing of*: its title as a title, and as a page its key, and its folder, where it is
      stored in one. Written whole, a longer title, key or folder of a shown Registry is no hit of one:
      `User guide in depth` does not say `User guide`.
    - An Address or a name written after `::` is another repository's, and no hit, unless the scope before it, the
      longest run there of ASCII letters and digits, `.`, `_` and `-`, is this one's, as in `計画catalogue::ADR-1` where
      that is `catalogue`. The scope is compared in any case, and a `::` with no scope before it names no other
      repository: `::ADR-1` is a hit. A name that starts an Address, `ADR` in `ADR-5`, is no hit: the grammar reads the
      Address first (ADR-23.2.3).
    - A longer shown name, written whole and in its own case, is that name: `Entry shape` shown is no hit of `Entry`
      withheld, as the Citation grammar reads it. It shields a withheld title as it does a name, and no slug.
  - **What the file says of itself is no hit.** A name or a title that is, whole, one of these is not looked for: the
    project's name, the scope, a scope of `open`; and of a shown Registry, its key, its title, its prefix, a former one,
    and the section titles, field names and enum values it declares. Nor is a page that is one of the first three or a
    shown Registry's key; any other is a path, which no policy lets out. `Architecture decision records` is often a name
    and a title, and `Alternatives rejected` a section's: the default view of one Registry would be refused for its own
    declaration. The title `Falcon Wing decisions` is still a hit of the withheld name `Falcon Wing`.
  - **Under `block`, the words are read where no Citation is listed**: in the strings that stand in no root's text, a
    table's header, a reason, and in the text of an Entry that the tree no longer holds, whose citations the graph does
    not give. The refusal `block` promises would not see one there.
  - **A hit refuses the export**, `E-KB-RESIDUE`, and `--plan` lists each: the root, the file and the line the hit
    starts on, or the field where there is no line, and the withheld thing as the repository writes it. A withheld node,
    or a withheld file however many entries it holds, is listed once a line or once a field, by the longest of its
    things that stands there, the first in the order of their code points where two are as long. The exporter never
    rewrites prose (RUL-147.1).
  - **Under `redact`, `--plan` also names each withheld title whose words stand in the served text in any case, on lines
    where the gate finds no hit of it**, unless it is a shown node's title or one the file says of itself. The owner
    alone knows which is a common word. Each is listed once, after the places, with its Address and its count of such
    lines, and refuses nothing. So is **each withheld Address that stands there with a letter joined to it**, `ADR-1a`,
    `ADR-1st` or `aADR-1`: in one of the three readings, its prefix in its own case, or a former one, a `-` alone, and
    its number, leading zeros or not; and just before the prefix, or just after the last digit, a letter that has a case
    (categories Lu, Ll and Lt), whatever the word holds beyond. It is none after another repository's `::`, nor where
    the longer prefix is itself a Registry's: `KBG-1` is no `BG-1`. So is **the part of a withheld title before its
    first `:`**, `Acquire Initech` of `Acquire Initech: how we pay`, when it holds two words or more and is no shown
    node's title nor one the file says of itself: read as a title is, in its own case, on lines where the gate finds no
    hit of the whole title.
  - **Under every policy, that list also names a withheld file whose last name a shown file's equals but for what parts
    its words**, `audit_log.md` beside `audit-log.md`, where no shown file has that very name in any case. It counts the
    lines, with no hit of that file, where the name stands as the gate reads a path, with its extension, or without it
    where it tells, and where what stands between its words is what stands there in the withheld name, as "written
    whole" compares them: `audit-log.md` is no such line.
  - In `--json` the list is `unrefused`, each item with four keys, `address`, `title`, `file` and `lines`: an Address
    has `title` and `file` `null`, a title or its part, which stands in `title`, `file` `null`, and a file, named once
    by its last name, `address` and `title` `null`. They stand in the graph's order, an Entry's Address before its title
    and its title before the part, then the files, in the order of their code points. The export prints the same list
    before it writes (section 2.8).
  - **A hit in a declared name or a row's key of a shown Entry is that name's**, listed under `name` with its field,
    `names` or `row`, and not as the line of the text that writes it: the way out is to exclude the Entry, and an edit
    of the line would be refused.
  - **In `--json`, a place has six keys**, all present in each: `root`, the shown Entry's Address, `null` for the
    configuration's and the policy file's; `path` and `line`, or `field` where the place has no line, the others `null`,
    but for a shown file's path, whose `field` is `path` and whose `path` is that path, whole; `literal`, the withheld
    thing as the repository writes it; and `group`, `text`, `history`, `name` or `configuration`, in the order of the
    table below. The field of a string of the configuration or of the policy file is its dotted key:
    `registries.adr.title`, `project.name`, `views.public.repository`, and `registries.adr` and `views.public` for a
    Registry's key and the view's name.
  - **The refusal says what to do, by kind of place.** The places are listed, all of them at once, in the refusal as in
    `--plan`, in four groups, in this order, each under its way out, and `next:` is the one of the first place listed.
    `<again>` is `tessr kb export <view>`, with `--policy <file>` and `--tree <rev>` when the command had them, `--tree`
    in the second and third groups alone:

    | The group | The place | Its way out, over the group | `next:` |
    |---|---|---|---|
    | `text` | a line of a file the tree holds: a text, a title, a table's header | rewrite the line | `rewrite <path>:<line>, then run: <again> --tree worktree --plan` |
    | `history` | what nobody can rewrite: a reason, an ended name, a text the tree no longer holds | leave it out with `history = false`, or exclude the Entry | `write history = false under [views.<view>] in <policy file>, then run: <again> --plan` |
    | `name` | the name of a shown thing: a file's path, a row's key, a declared name, a refused `resolve` | rename it, or exclude the Entry | `add "<Address or name>" to exclude under [views.<view>] in <policy file>, then run: <again> --plan`, and the Registry's key in place of an Address for the path of a file that holds several entries |
    | `configuration` | a Registry's title, what it declares, the project's name, the scope | rewrite it and land it, or leave the Registry out | `rewrite <the dotted key, down to its table> in .tessera/registries.toml and land it on the default branch, then run: <again> --plan` |
    | | a Registry's path or its file-name template | the same, by `tessr registry move` | `move the files of <key> to another folder and land the move on the default branch, then run: <again> --plan`: edited by hand, the path would leave the files behind. The Global registry's, which that command does not move, is rewritten as a title is |
    | | a Registry's key, which no command renames | leave the Registry out | `add "<key>" to exclude under [views.<view>] in <policy file>, then run: <again> --plan` |
    | | the policy file: the view's name, `repository` or `open` | rewrite the view | `rewrite [views.<view>] in <policy file>, then run: <again> --plan`, and for the view's name `rename [views.<view>] in <policy file>, then plan the view by its new name`, with no command |

    - A shown file's path is listed whole, with the withheld name that stands in it,
      `<root>  <path>  holds <literal>`: `UGD-11  docs/user-guide-depth/011-ci-action.md  holds 011-ci`, where
      `011-ci.md` is withheld. Registries that number documents on the same subjects meet it often, and one run names
      every file to rename or exclude.
    - Under `redact`, the first group also says that `dangling = "remove"` lets an Address, a name and a title stay,
      and never a path: the way out when the titles are commands or common phrases.
    - Under `block`, an Entry excluded so may leave citations that name it. The next plan lists them, and
      `E-KB-DANGLING` says what to do with them.
  - **What it refuses wrongly.** The rule is cruder than a reader, and errs on the side of a refusal: a text that says
    where rulings live, `docs/rulings.md`, and tells none; and under `redact`, a title that is also a common phrase or a
    command, `step 2` for a prefix `STEP`, two words that a cell's border or the end of a paragraph parts, and, in a
    script with no case, a withheld word inside a longer one.

    Counted on this repository on 2026-12-26, one Registry withheld at a time: the lines and fields refused, one in each
    column of what stands there.

    | Withheld | Every policy: a path | `redact` | Titles | Addresses | Names | The Registry's title, key, folder |
    |---|---|---|---|---|---|---|
    | `acceptance` | 8 | 675 | 649 | 18 | 0 | 0 |
    | `adr` | 0 | 1 062 | 5 | 879 | 0 | 326 |
    | `cases` | 0 | 49 | 6 | 38 | 0 | 5 |
    | `examples` | 0 | 6 542 | 6 533 | 2 | 0 | 12 |
    | `kb-guide` | 0 | 8 | 1 | 1 | 0 | 6 |
    | `rulings` | 28 | 50 | 11 | 14 | 0 | 27 |
    | `user-guide` | 39 | 80 | 5 | 19 | 0 | 31 |
    | `user-guide-depth` | 6 | 13 | 0 | 4 | 0 | 8 |
    | `lexicon` | 60 | 1 060 | 0 | 53 | 971 | 49 |

    The criteria's titles stand mostly in lists that copy them, which the gate is right to refuse. The examples' are
    commands: `redact` is of no use there, and `remove` lets words stay. Of the 39 lines for `user-guide`, 5 are the
    paths of shown entries, `011-ci-action.md` for `011-ci.md`: a number and a word that two registries share.
  - **Alternatives rejected.**
    - One rule per form, a list of attributes and of places: each round of review found a form the list lacked.
    - What a markdown renderer shows: a test would need the product's parser to say what is right, and text in a
      comment, in front matter or in an attribute, which a renderer hides, is in the file.
    - A search for the last name of a path anywhere, `README.md` included: withholding one Entry of a Registry whose
      entries are folders refused every `README.md` in shown text.
    - A marker written over each hit in place of a refusal: thousands of commands would be blanked with no word to the
      owner.
    - Every title of one word, a title in any case, and the titles of a withheld Entry's sections: `Configuration`,
      `the gate` and `Decision` stand in every document. `--plan` lists the first two instead.
- **The four policies**, `dangling` in the view, one for the whole view:

  | `dangling` | The shown text | The graph | What the reader learns of the target |
  |---|---|---|---|
  | `block`, the default (RUL-157) | nothing is written: the export fails `E-KB-DANGLING`, exit 1, and lists each Citation that leaves the view, grouped as `--plan` groups them | nothing is written | nothing; its owner, running the export, reads the list |
  | `remove` (RUL-157) | an Address Citation's bytes stay as written, now plain text; a link becomes its link text, its destination dropped; a reference definition to a withheld target is cut, its line ending included | the edge is dropped: no `cites` lists it | its Address, where the text wrote it |
  | `allow` | an Address or name Citation is unchanged; a link to a withheld file or section becomes its link text, its destination dropped, and a reference definition to one is cut, as under `remove`; a link to a file that is no Entry's document is unchanged | the edge of what is unchanged is kept, and its target becomes a card: Address, title, Registry, state, no text, path, lines, cites or citers; the edge of a link that lost its destination is dropped | its Address and title, where the text cites it by Address or by name |
  | `redact` | a Citation's bytes are replaced by `[withheld]`, a whole link's or image's too, since a link's words are often its target's title; a reference definition is cut, and the words that use it, `[words][label]`, stay, a withheld title among them refused by the gate | the edge is dropped | that something was cited |

- **No policy lets a withheld path out, and no key consents to one.** A path tells more than the Address and the title
  that `allow` shows, the folders of the withheld side and a former title, and a reader of the file can open nothing
  with it. A link is one to a withheld file when its target is withheld, or when it names, as a link resolves, a file
  that holds withheld entries and no shown one. **What breaks if this is wrong:** a view written to share decisions with
  a partner publishes the names of the files it keeps back.
- *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-332 and tests `test_adr30_2_5_*`): **a card is an
  Entry's.** Under `allow`, an Address Citation of a section whose Entry the view withholds keeps its edge and cards
  that Entry, under its Entry's Address. An Address Citation of a withheld section of a shown Entry keeps its edge and
  cards nothing: the Entry keeps its line, and the section's heading is part of the cut, which a card would publish
  again. Over an import, a section the file holds no line for is answered
  `E-KB-ABSENT` whether or not its Entry is a card; the card answers by its Entry's Address. `allow` keeps a foreign
  Citation's edge with no card already: an edge with no node at its end is not new.
- **The default is `block`.** It is the one policy that lets no Citation of a withheld node out and changes no byte
  without the owner's word. An Address or a name written in code cites nothing, and stays: `redact` alone refuses it in
  a text the tree holds.
  It is Tessera's one mechanism on this floor: a declared policy, a gate that refuses (RUL-147.1).
- **The path from red to green is `export --plan`, the documented first step** (AC-331). It writes nothing, and
  prints the shown nodes per Registry, then every Citation that leaves the view grouped by the Registry of its
  target, the groups in descending order of their count: for each group, the count, the number of shown entries
  that cite into it, and each target Address with its own count and its citers by source Address, file and line.
  The first group is the `include` that closes the most citations, or the Registry for which a policy other than
  `block` is chosen. A view that cuts across what its entries cite is red at its first export, and the plan says
  where its citations go. On this repository on 2026-12-04, a view of `user-guide` alone has 20 citations leaving
  it, all into `user-guide-depth`; a view of `user-guide` and `adr` has 1 318; and a view of the five documentation
  registries (`user-guide`, `user-guide-depth`, `examples`, `cases` and `lexicon`) has none, so it exports under
  `block` as it stands.
- **Determinism of the cut.** The exporter applies a root's cuts from its last byte to its first, then recomputes
  every `within` of the root's sections and citations from the cut list. The marker holds no line ending, so only a
  cut section or reference definition changes the text's line count. While the view withholds nothing, `lines`,
  `bytes` and `range` are the source file's coordinates at the commit; otherwise they are `null`.
- **What breaks if this is wrong.** A redaction that leaves the destination of a markdown link publishes the private
  file's name, whose slug is its title; one that numbers its markers lets a reader count and match the private
  citations; an allow default publishes the private titles of every public Entry's citations.

### 2.6. The engine serves an imported Knowledge base

- **One seam, the source of the judged tree.** The engine reads a Judged tree through one seam, asked per node for its
  judgement (its `resolve` answer, its state, its text, its sections and its fields) and per Citation for its verdict.
  A clone is one source, which judges git's tree as the engine does today. An imported Knowledge base is another,
  which answers each question from the lines the exporting engine wrote (section 2.1) and judges nothing: no Citation,
  field, state, section boundary or name binding is judged again. Above the seam every line is the engine's own, for
  a clone and an import alike: the endpoints, the brief's composition, `cites`, `citers`, `list`, `kinds`, the bounds
  and the Truncation record (UG-6.4), the stamps, the MCP door and its framing, the Citation grammar, the pinned slug,
  the Prompt hint and `tessr find`. No second reader is built.
  - **What breaks if the seam is placed elsewhere.** Placed at the endpoints, the import is a second reader inside the
    engine, and each answer can drift from a clone's. Placed below the judgement, as a repository rebuilt from the
    file's text, the engine judges a view's cut text again and answers what the exporting repository does not: a
    Citation the view redacted, judged again, reads as a refusal its repository never gave.
- **The engine serves either a clone or a knowledge folder**, chosen where it starts (section 2.7), never both.
  Reading another repository's knowledge from inside a clone stays the foreign Citation's job (ADR-33).
- **The door lists the tools its source serves.** Over a clone, `tools/list` lists `hint`, `resolve`, `cites`,
  `citers`, `brief`, `check`, `list`, `kinds` and `find`; over a knowledge folder, the same with `import` in place of
  `check`. Each tool listed in both is the same bytes in both: its name, inputs, description and annotations, and its
  answer has the same shape. The `hint` tool is the door's, required in this stage (ADR-12.2, AC-321, AC-322), and so
  is `find` (ADR-36.2.10).
  - **The list waits for nothing.** The door knows its source before it answers the handshake, since it writes the
    instructions for it, so the list needs nothing of the import.
  - **The tool left out is still answered.** `check` called over an import is refused `E-KB-READONLY` (below), and
    `import` called in a clone `E-KB-IN-CLONE`, so a client that holds another source's list learns why.
  - **Why.** No call of `check` over an import can be answered, so listing it offers only a way to fail. In a
    two-repository run of AC-576, every session that missed the question on fixing a reworded heading had called
    `check`. Two of them called nothing else and answered from the tools' descriptions. The other two read the
    refusal as "this cannot be done over your documents" and never called `find`. A `next:` cannot send an agent to
    the document it needs: that depends on the question, which the refusal does not see, and naming a user guide
    assumes that a Knowledge base holds one. `import` in a clone is the same case, the other way round.
  - **Not chosen: one static list, `check`'s refusal naming `find`.** The agent would still spend a call on a path
    that can only fail, and the refusal comes after the agent has already chosen that path.
  - **The cost.** An agent that moves between a clone and an import sees nine tools in each, one of them different.
    The missing tool tells it what the refusal would, sooner and with no call. No tool answers a call differently
    between the two sources.
  - **What breaks if this is wrong.** A client that reads the tool list once per server name, then moves that server
    from a clone to a folder, offers a tool the door refuses, and the refusal says why.
  - `brief`'s description says, for both sources: "Over an imported knowledge base, paths and line ranges name files
    of the repository it was exported from, which are not here: read the text brief returns." The rest of the door's
    description stands (ADR-12.2).
  - The server's `instructions`, which the door writes at `initialize` for its source, add over an import the sentence
    that names the parts and, when any part's `withholds` is `true`, the sentence: "This knowledge base is a view: it
    answers only what its owner chose to show, so a list may be shorter than in its repository, and what it does not
    show is answered as what it does not hold."
  - *Amended* on 2026-12-16 (built on 2026-12-16, AC-337, AC-570, AC-581): **the instructions over an import are one
    fixed text, and the handshake never waits for the import.** The door answers `initialize`, `server/discover` and
    `tools/list` at once, as the start budget says (section 2.7): the admission reads the trust file alone, for its
    `[mcp]` bounds, and a trust file that cannot be read refuses it `E-KB-TRUST`, as it refuses the import. A tool
    call waits for the import. The instructions name no part. Over an import they gain one paragraph, the same
    bytes for every folder: "This door serves an imported knowledge base, not a clone: every answer's knowledge_base
    names the parts it read, each with its scope, its commit and the commit's date. Paths and line ranges name files
    of the repository it was exported from, which are not here: read the text brief returns. It is read-only: it
    serves no check, and every writing command is refused. A part whose withholds is true is a view: it answers only what its owner
    chose to show, so a list may be shorter than in its repository, and what it does not show is answered as what it
    does not hold. Where knowledge_base names several parts, cite the scoped address a tool returned, never an
    address as the text writes it. A part whose newer_tessera is true was built by a newer Tessera than this one: an
    answer from it may differ from its repository's where Tessera changed since." It replaces the paragraph naming
    the parts and the three sentences that a part's stamp added (section 2.3, ADR-38.2.4, ADR-38.2.5), each now
    stated as a condition on the stamp every answer carries.
    - **Why.** An MCP client gives a server's handshake a short wait: Claude Code gives a plugin's server 0 to 2 s
      before the session's first turn. A handshake that waits for the import, 0.88 s with no cache over the merged
      file of Tessera's two repositories (7 440 nodes, 2026-12-15) and longer over a larger one, misses that wait,
      and the tools never reach the model. Instructions built from the import cannot be written before it ends.
    - **Not chosen: naming the parts when the import has already ended.** The instructions would differ between two
      sessions on one folder by how fast the import ran, and a test of them would race it. **Nor waiting within the
      budget**: the budget is the engine's, measured on one desk, and the client's wait is shorter than it.
    - **What breaks if this is wrong.** A cold agent learns which parts it reads from its first answer, not from the
      instructions: one call later. A client that never calls a tool and acts on the instructions alone learns no
      commit or date. With the parts named at the handshake, a large knowledge base, or a slow machine, loses the
      door's tools for the whole session.
- **Every answer over an import is stamped with its parts.** It carries `knowledge_base` as the merge's record states
  it (ADR-38, section 2.5): the parts it read, each with its scope, its content identity, its commit, the
  commit's date, its fingerprint, its publisher and its `withholds`. A folder of one file is served as a merge of one
  part, so the shape is one. `coordinate` is the commit of the part the answer is about. No answer states an age: an
  age is a difference with a clock, and the agent compares the date with its own.
  *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-506 and AC-574): **`coordinate` takes the shape the
  clone's answer to the same row gives it**
  (UGD-21.12): the commit itself where a clone states the Default branch's commit, as `resolve`, `kinds` and `status`
  do; the Coordinate stamp `{"tree": "commit", "commit"}` where a clone stamps the tree it read, as `brief`, `cites`,
  `citers`, `list` and `hint` do. An import holds no working tree, so its stamp is always of a commit. **What breaks
  if this is wrong:** one shape for every row of an import would make a client's parser of `brief` fail on one source
  of the two, and the equality of AC-333, which sets `coordinate`'s value aside, never its type, would hide it.
- **The engine never answers over an import what the exporting repository denies.** Asked at the part's commit and
  Ledger view, that repository's engine gives each call an answer. Over the import, the answer to the same call is one
  of three:
  - **that answer**, cut to what the view shows;
  - **a refusal whose code is true of the repository**: `E-KB-ABSENT` for what the file does not hold (below), or the
    refusal the graph gives for a node it holds, such as `E-RESOLVE-PENDING`;
  - **an answer that says what it lacks**: a `null` where the file carries no value.
- **Over a view that withholds nothing, the answers equal the clone's** (AC-333). For every tool and every Address of
  the file, the answer over the import equals, byte for byte, the answer of a clone at the part's commit with its
  ledgers as fetched, outside `coordinate`, `fetched`, `knowledge_base`, and a Global entry's `coverage.case_variants`
  and `coverage.excluded.mentioning`, each `null`: they are read from every text file of the tree, the files outside
  the citation scope among them, and the graph carries none (section 2.1; `mentioning` amended on 2026-12-14). The file
  carries every other field an answer holds; a field the equality finds missing is added to the graph, never to this
  list. So, while `withholds` is `false`, the graph's `kinds[].counter`, its `excluded_files` and each node's citers
  outside every Entry's document, as `citers` lists them with their `ranges`, are in the file (`excluded_files` and
  `ranges` amended on 2026-12-14). *Amended* (decided on 2026-12-14; built on 2026-12-14, tests `test_adr30_2_6_*`): a `citers` request whose
  `units` asks for
  another unit than code points answers each range of a citer in a shown root from that root's text, and `null` for
  the range of a citer outside every Entry's document, whose line the file does not hold: the third answer above,
  never a refusal the repository would not give.
  *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-332): **one stated difference.** An Address the file holds no node for is answered as
  the next bullet says whatever the view, in `resolve`, in the item of a brief or of `cites` that names it, and in the
  hint's `why`, where the clone answers `E-RESOLVE-UNKNOWN` or names its counter. A shown node can cite such an
  Address only from a history file or through the ignore list. One answer for "not here" means a reader never learns
  from a code whether a file withholds.
- **What is not in the file is answered as what the file does not hold** (AC-332). An Address, a section or a name the
  file holds no node or name for, whether its view withholds it or its repository never allocated it, is refused
  `E-KB-ABSENT` with the same bytes but the argument: "<argument> is not in this knowledge base: its repository never
  allocated it, or this file's view does not show it", then, when the argument's prefix is that of a Registry the file
  shows an Entry of, "; the highest <prefix> it holds is <Address>", the `highest` of that Registry as `kinds` gives
  it (ADR-12.2), one clause for each part the argument may name whose Registry has that prefix, in the order of their
  scopes. Its `next:` is "search for its topic with find, by words; a number near it names another document, so offer
  none in its place". No counter, no suggestion and no state reaches the answer. The hint's `unresolved` item for such
  an Address gives that sentence's reason as its `why`, the clause included, never a counter. Every `unresolved` item,
  in a clone as over an import, carries `highest`, the same Address, `null` where the span's prefix names no Registry
  the source shows an Entry of.
  - **Why the `next:` names `find` alone.** In a two-repository run of AC-576, two of the six sessions asked about an
    Address never allocated offered a number of their own: one a digit rearrangement, one the same number in
    another Registry. Each had just read the counters that `kinds` or a plan of `find` shows. `hint` adds nothing
    over an Address it has just named as absent, and `list` shows the numbers such a guess is made from.
  - **Why the refusal names the highest Address.** In a later run, an answer told of an Address never allocated
    offered two numbers of its own, and another wrote the Address the Registry's counter numbers. With nothing true to
    say beyond "not here", a model says something of its own. The highest Address is true, an Address the reader may
    cite, and the same for every absent argument of its Registry, so the refusals of a withheld number and of a number
    never allocated still differ by their argument alone. It reveals nothing `list` does not show.
  - **The nearest Addresses are not named.** Naming the shown Addresses below and above an absent number would make
    the refusal's bytes depend on where the number falls. A withheld number below the highest would get two
    neighbours, a number never allocated one, and the two refusals would differ beyond their argument, which this
    section rules out. The failures observed asked of numbers above the highest, where the nearest Address is the
    highest itself.
- **The hint over an import is the engine's, whole for what the file holds.** Its title table and its token sets are
  computed by the engine's code from the roots the file shows, so the title, near and unresolved classes are served,
  and over a view that withholds nothing the answer equals the clone's. A withheld node or name is never an item, and
  no table reads a byte the view does not serve.
  *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-334 and tests `test_adr30_2_6_*`): **how the hint reads a
  span over an import.**
  - **A written form is read first and looked up last.** A padded span and a span in a former prefix are rewritten by
    the grammar the file carries, as in the clone; only the Address the rewrite gives meets the file. When the file
    holds its node, the item is the clone's, the padded and the former-prefix `did you mean` included; when it does
    not, the span's `unresolved` item gives `E-KB-ABSENT`'s reason. So each item of `kinds` gains, in `declared`,
    `former`: the Registry's former prefixes (ADR-1.2) in byte order, a field added, so the format stays. Without
    it, an import says "no registry here has the prefix DN" of a prefix its Registry had, which is false.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, tests `test_adr30_2_6_*`): a span whose prefix the file
    knows neither as declared nor as former, a
    Registry never declared or one the view shows nothing of, gets `E-KB-ABSENT`'s reason too, and no answer over an
    import says that no Registry has a prefix. The file carries no former prefix of a Registry it does not show:
    that would say the Registry exists. One reason for the two keeps a withheld Registry from being told apart.
  - **An Address the file holds no node for gets no near item.** "No suggestion reaches the answer" (below) holds in
    the hint as in a refusal: the span's one item is the `unresolved` one, and the clone's near items for that span
    are the stated difference. The items of every other span stay inside the equality.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, tests `test_adr30_2_6_*`): **which spans that is.** It is a span whose reading, case folded, padding and
    former prefix rewritten, names an Address of a Registry the file shows, and that Address has no node in the file.
    Any other address-shaped span keeps the clone's near items, computed from the nodes the file shows, and gets
    `E-KB-ABSENT`'s reason only when no candidate remains: `dec-1` reads as `DEC-1`, and `DEX-3`, a prefix no shown
    Registry has, is offered `DEC-3`. A candidate list drawn from shown nodes says nothing of what is withheld, and
    for a prefix the file does not know it is the same whether that prefix is withheld or was never declared. The
    exception covers the one case where it would not be: a list for an absent number would make two "not here"
    answers differ by their argument.
  - **A foreign Address**, `<scope>::<Address>`, is an item of class `address` when a served part of that scope holds
    its node (a merge, ADR-38), or when a shown root's Citation of it carries `verdict` `verified`, which says that it
    resolved at the scope's tip the export read, the tip a clone's hint reads. Any other foreign Address is no item,
    as in a clone that never fetched the scope. The `cited` digest gives no item: it is a hash, and holds no title.
    A clone that fetched the scope can name a foreign Address no shown root cites; the file does not hold it, and
    that is a second stated difference.
  *Amended* (decided on 2026-12-18; built on 2026-12-18, AC-333 and AC-574): **what a scoped argument reads, and the
  third stated difference.**
  - **A foreign Citation's cited node is not in the file.** In a clone, an item of `cites` for a foreign Citation
    holds the cited node's `path`, `line`, `title`, `state` and `registry`, read at the Scope's tip it fetched. The
    file holds no node of another repository, so over an import they are `null`: the third stated difference. A
    merged door does not fill them from the part that holds the cited node. An answer about a part's node is that
    part's file served alone (ADR-38.2.5), and what another part adds stands in `across`, whose `bindings` name the
    bound target. **What breaks if they were filled:** a part's answer would change with the other files in the
    folder, and a reader could no longer trust a part's answer whatever else is merged.
  - **Its verdict is in both.** That item holds `verdict` over an import, the export's judgement of the Citation. The
    clone judged the same Citation (ADR-33.2.4), and its graph already gives the verdict (section 2.1), so the
    clone's item holds `verdict` too: a field one side lacks is added to that side, never set aside.
  - **This repository's own Scope, written, names its own Address everywhere.** ADR-33.2.2 reads `<own scope>::ADR-10`
    in a text as the local `ADR-10`. A clone reads it so in every argument, `brief`, `resolve`, `cites` and
    `citers`, in a `find` `where` value and in a hint span, as an import already reads its part's own Scope (AC-574),
    and answers with the Address as it writes its own, bare. **What breaks otherwise:** an Address copied from a
    merged answer, where every Address is scoped, is refused by the clone that owns it, and a hint naming it names
    nothing.
  - **A `where` value is read in its Registry's part.** `find <scope>::<registry>` over a merged folder reads each
    Address of a `where` value written bare or with that same Scope as an Address of that part. A declared field
    cites the registries of its own repository (ADR-21), never another's, so a value written with another Scope is
    refused `E-FIND-VALUE`, over a folder and in a clone alike: in a clone, any Scope but its own. The `next:` names
    the registries the field cites. It never names the value bare, which would be another repository's number read
    in this one's registries. A foreign Citation written in a field's cell is a Citation of the Entry, which `cites`
    and `citers` answer.
  - **A scoped span is read as its part reads the span alone.** In a hint, `<scope>::<span>` is read after the Scope
    as that part reads the bare span: case folded, padding and former prefix rewritten (above, and ADR-22.2), its
    near items drawn from that part's nodes, each Address scoped. Over a merged folder this holds for each served
    part's Scope, and in a clone for its own Scope. A foreign Scope in a clone keeps the rule above: an item only
    for a Citation that verifies.
  - **A card** joins the title table by its title and is matched by its Address and its title; it holds no text, so
    it adds no token set and counts in no document frequency, and it holds no name, so no name matches it.
  - **The hook reads the folder too.** Outside a clone, `tessr system hint --hook` finds the knowledge folder as
    every command does and asks for the part's tree, `default`, never `worktree`, which an import refuses
    `E-KB-TREE`. The Deploy template sets `TESSR_KB_DIR` for the agent (section 2.7), so the plugin's hook reads the
    folder the door serves. *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-334): its lines that say why no hint is printed
    (ADR-22)
    name `tessr's engine for this knowledge folder` where a clone's name `tessr's engine for this clone`: a folder is
    no clone, and a line that named one would send the user to look for it.
  - **What breaks if this is wrong.** A former prefix or a padding read as unknown tells an agent that an Address it
    remembers correctly does not exist. A near item for an Address the file does not hold would make two "not here"
    answers differ by their argument. A hook that asks for `worktree` prints nothing to an agent whose plugin runs
    over a knowledge folder, as an agent the Deploy template starts may.
- **`find` over an import is the engine's** (ADR-36.2.10), over the roots and fields the file shows, under the one work
  budget ADR-36 states for both sources.
  *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-506): **what `find` answers of what the file does not
  show.**
  - **A Registry the file shows nothing of is answered as what the file does not hold**, in `find`, in `tessr status
    <registry>` and in the door's `list`, whatever the view: `E-KB-ABSENT`, with the sentence "<argument> is no registry
    of this knowledge base: its repository never declared it, or this file's view shows nothing of it", its `next:`
    naming the registries the file shows, by key and prefix. The clone's `E-FIND-REGISTRY`, "no registry <key> is
    declared", would be false of a withheld Registry, and a code that differed between the two would tell a reader that
    the file withholds. A query that names no Registry, several, or a path the file shows keeps the clone's
    `E-FIND-REGISTRY`.
    *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-506): the refusal writes its argument in each field as the clone's refusal of the
    same argument writes it, the message bare and `found` between double quotes as `E-FIND-REGISTRY`'s does, so the
    two differ by their sentence alone.
  - **A path the file does not show is no path.** The file holds the paths of the nodes it shows and no list of the
    repository's files, which would describe what a view withholds; a word that is no shown path and no shown
    Registry is the absent Registry above, where a clone says that it is a path and names grep, which has nothing
    to search over an import.
  - **A hit in a file whose view withholds anything** has `lines` `null`, as every `resolve` of that file has (section
    2.5; AC-569; decided, not built). The command prints its path alone. The order of the hits is the served text's.
  - Each of the first two is a stated difference, set aside by the equality of AC-506.
- **A card has an answer.** An Address `allow` keeps as a card answers `resolve` and `brief` with the card's fields and
  the sentence "its text is not in this knowledge base", `list` lists it with its state, and the hint names it by its
  Address and title. A card's Registry is in `registries` only when the view shows a node of it.
  *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-334 and tests `test_adr30_2_6_*`): **where the sentence
  stands.** A card's `brief` holds `node.text` `null`, never
  `""`, which would claim an empty body, and `node.text_absent`, the sentence; its `resolve` holds `text_absent` beside
  its `path` `null`, which the sentence explains. The key is in no other answer, and in no answer of a clone. A
  retired Entry's card under `history = false` answers the same. `citers` of a card lists the citations of it that
  stand in shown text, the edges `allow` keeps; "no citers" in the table above means that the file holds none of the
  withheld Entry's own. The command prints the sentence where a brief prints the text. **What breaks if this is
  wrong:** with `""` and no sentence, an agent reads a withheld Entry as one its author left empty.
- **`tessr status` over an import** answers `"mode": "knowledge-base"`, the folder, and each part with its file, scope,
  scope as exported, publisher (the team whose key verified it, or `trusted`), repository, fingerprint, commit, date,
  view, `withholds` and export verdict, then each file the import refused with its code.
- **An imported Knowledge base is read-only.** Every plan and effect row of the endpoint table, `check`, `validate`,
  `graph` and the language server's reads of a working tree (`locate`, `complete`, `citations`, `text-links`,
  `rename`) are refused `E-KB-READONLY`, exit 1, before anything runs: "this engine serves an imported knowledge base,
  which is read-only, and no repository is here", `expected` `a clone of the repository`, `found` the knowledge folder,
  its `next:` naming the part's repository from `tessr status`. Its message for `check` adds that each part was judged
  at its export, its verdict in `tessr status`. The rows served are `status`, `kinds`, `list`, `registry`, `resolve`,
  `cites`, `citers`, `brief`, `hint`, `session` (which fetches nothing over an import), `find`'s row (ADR-36), `door`,
  `door/admit`, `engine`, `kb/import`, the door switch and `shutdown`.
- **What breaks if this is wrong.** An agent moving between a clone and an import would learn two answers to one
  call, and an answer that differs with no word of why is acted on as the repository's. Told "never allocated", the
  agent a company deploys says that a policy a client asks about does not exist, when the view only withholds it.

### 2.7. The knowledge folder: where it is, what it trusts, how it is imported, how old it is

- **No serving and no authentication.** The file is what moves. Tessera runs no listener, fetches no URL and holds no
  credential. A team's CI exports, signs and publishes its file wherever its company stores artifacts, under that
  storage's access control, and an agent's deployment downloads the files it may read into its knowledge folder.
- **Where the engine finds its source.** Inside a clone it serves the clone, as today, and a knowledge folder named by
  `--kb` there is refused `E-KB-IN-CLONE`, its `next:` to run outside the clone or to cite the other repository through
  a scope (ADR-33). Outside a clone it serves, in this order: the folder `--kb <dir>` names on the command; else the
  folder `TESSR_KB_DIR` names; else the clone ADR-37.2.3 finds below the working directory; else `.tessera/kb/` in the
  working directory or its nearest ancestor that holds one. With none of them, a command is refused as it is today, its
  `next:` naming the knowledge folder too. Inside a clone `TESSR_KB_DIR` is not read.
  *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-581): **`--kb` is an option of two commands**, `tessr system mcp` serving, so an MCP
  client's configuration names its folder on the line it starts, and `tessr kb import`, which names the engine it
  sends a file to. Every other command reads `TESSR_KB_DIR` or the folder found: an option on each read would add a
  line to the help and a row to ADR-31.2.5 for each command, for what one variable already says.
  *Amended* on 2026-12-15 (built on 2026-12-15, AC-581): **an explicit `--kb` wins over the clone.** `tessr system
  mcp --kb <dir>` serves the folder it names, and `tessr kb import --kb <dir>` sends its file to that folder's engine,
  wherever they start, inside a clone too: the clone's own engine is neither started nor read. An engine still serves
  one source, chosen when it starts: the `--kb` of the line that starts it first, then the place it starts in.
  `TESSR_KB_DIR` stays unread inside a clone: a variable set for every command would change a clone's source with no
  word on the line that starts it. No notice names the variable there, as none was built: `tessr status` prints the
  clone's mode, which says what is served. `E-KB-IN-CLONE` stays for what names no folder: `import` sent to a clone's
  engine, by the door or by `tessr kb import` with no `--kb`; and `tessr kb merge` run with no folder inside a clone.
  The import's `next:` is one action, chosen by the door that sent it (ADR-26.2.24.7; amended again on 2026-12-15,
  built on 2026-12-15, AC-581), its command after a clause of prose since the engine cannot name the folder (AC-39): `start a
  door on the knowledge folder: tessr system mcp --kb <folder>` for the MCP door, and `send the file to the knowledge
  folder: tessr kb import <path> --kb <folder>` for the command, `<path>` the path it sent, quoted as a shell operand. Where ADR-12.2 says that `import` is refused in a clone, it means a door
  that serves a clone.
  - **Why.** An MCP client starts a door in the session's working directory, which is a clone whenever an agent works
    in a repository of its own. With the refusal, such a session reads no knowledge base at all: the door exits
    before its handshake, and the client reports only a closed connection. Two doors, one per source, each named in
    the client's configuration, give the session both.
  - **Not chosen: one door serving the clone, and the folder's parts as foreign scopes.** One engine would answer
    from a clone's judgement and from a view judged at its export, which section 2.6 keeps apart, and resolving a
    Scope against an exported file is a design of its own (ADR-33). **Nor the refusal, with a launch line that
    changes directory first**: that line has no form every platform runs, and its failure reaches the session with
    no code.
  - **What breaks if this is wrong.** A door given a wrong `--kb` inside a clone answers from that folder while the
    agent works in the clone, and an Address the clone holds may read as one the folder does not. Every answer over
    an import carries `knowledge_base`, the door's `instructions` name the parts, and `check` is refused
    `E-KB-READONLY`, so no answer passes for the clone's. Kept, the refusal shuts every agent that works in a
    repository of its own out of every knowledge base.
- **The folder is never written.** It may be a read-only mount. The engine of a knowledge folder keeps its
  `engine.json` and its import cache under the user's cache directory (`$XDG_CACHE_HOME`, else `~/.cache`;
  `%LOCALAPPDATA%` on Windows), in `tessera/kb/<id>/`, `<id>` the first 16 hex digits of the SHA-256 of the folder's
  resolved path.
- **The trust file**, `trust.toml` in the folder, written by whoever deploys the agent:

  ```toml
  schema = 1
  home = "internal"
  not_before = "2026-12-01"

  [teams.platform]
  key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI… platform-ci"
  scopes = ["platform", "billing"]

  [teams.docs]
  key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI… docs-ci"

  [files."legacy.kb.zip"]
  trusted = true

  [files."public.kb.zip"]
  scope = "public"

  [mcp]
  max_results = 50
  max_bytes = 65536
  ```

  - `[teams.<team>]` pins one team's OpenSSH Ed25519 public key. `scopes`, optional, names the scopes, as exported,
    whose parts that key may sign; a part signed by a key whose `scopes` leave out its scope is refused
    `E-KB-SIGNATURE`.
  - A part is imported when one pinned key verifies its signature (ADR-38, section 2.2), and that key's
    team is its publisher. A file none of whose parts is signed is refused `E-KB-SIGNATURE`, unless `[files."<name>"]`
    marks it `trusted = true`, which applies to files of the folder alone, never to a file imported by hand.
  - `[files."<name>"]` renames the file's part with `scope`, and `[files."<name>".parts.<scope>]` a part of a merged
    file, keyed by the scope it was exported as; `same_repository = true` keeps two parts of one identity, as the
    merge's record states. `home` is that record's home scope.
    *Amended* (decided on 2026-12-14; built on 2026-12-15, AC-583): `<name>` is a file's whole name, ending
    `.kb.zip`. A key
    that does not end so is refused `E-KB-TRUST`, naming the line, its `next:` the name of the folder's file it begins,
    if one does: a key that matched nothing was ignored, and the file it meant was refused later for a reason the key
    had answered. A key of the right form that names no file of the folder does nothing, so a file left out by taking it
    from the folder needs no edit of the trust file (ADR-38.2.6).
  - `[mcp]` sets the door's bounds as `.tessera/registries.toml`'s table of that name does for a clone (UGD-6), with
    the same keys and ranges; without it the door's defaults hold.
  - `max_load_bytes`, optional, bounds what one member may inflate to, as `--max-load-bytes` does on the commands
    (section 2.3).
  - `not_before`, optional, refuses a part whose commit's date is older, `E-KB-STALE`, naming both dates. A signature
    proves who built a file, not that it is the newest; the date is compared with the file's, never with a clock.
  - A key the schema does not declare, a team with no key, and a key line that is not Ed25519 are refused
    `E-KB-TRUST`, naming the line, and nothing is served.
  - *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-583): **a folder that holds no `trust.toml` is refused
    `E-KB-TRUST`**, its location
    the trust file's path, its `next:` to place the deployment's trust file there, and nothing is served. Without
    it no key is pinned and no file is trusted, so no file could ever be served; refusing each file
    `E-KB-SIGNATURE` would send the deployer to N signatures for the one file missing.
  - *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-578 and AC-583): **a folder that serves no part is
    refused `E-KB-EMPTY`**, at every row that
    reads a part, `status` and the door's `import` excepted: its location the folder, its `found` each refused file
    with its code in name order, or `no *.kb.zip file` when it holds none, its `next:` `tessr kb verify <file>
    --trust <folder>/trust.toml` for a refused file, else to place a file and its `.sig` in the folder. `status`
    answers, its `parts` `[]` and its `refused` the files. A code says one thing: `E-KB-ABSENT` says that a file
    does not hold an argument, which is false when no file is served, and a refused file's own code would make the
    code of the folder depend on which name sorts first.
- **The engine imports its folder when it starts**, for any MCP client: every `*.kb.zip` there, not below, in the order
  of their names' bytes, each part checked whole (section 2.3), verified as above, and merged by the merge's own code
  (ADR-38). A file's signature stands beside it, named with `.manifest.json.sig` in place of `.zip`, or, for
  a merged file, inside it with each part. A file refused is left out, and every answer's `knowledge_base` names it in
  `refused`, with its code, so no answer looks whole when a file was left out.
  *Amended* (decided on 2026-12-17; built on 2026-12-17, AC-581): **the folder is read once, when the engine
  starts.** A change to the
  folder takes effect at the engine's next start: a trust file placed or edited, a file added, replaced or removed.
  The engine starts again once it has stopped itself, idle, or been stopped. It never watches the folder: a read in
  the middle of a session would change what a running agent was already told, and no answer would say so.
  - **Every refusal of the import names the restart.** The folder's `E-KB-TRUST`, at the trust file or at one of its
    lines, its `[mcp]` values included, and `E-KB-EMPTY` end their `next:` with one clause after the fix:
    `<the fix>, then stop the folder's engine: tessr system engine stop --kb <folder>`, `<folder>` the folder's
    absolute path quoted as a shell operand (AC-39). `tessr kb merge` reads the folder on each run, so the same
    refusals from it name no restart.
  - **`tessr system engine status` and `stop` take `--kb <folder>`**, and name that folder's engine wherever they
    run, inside a clone too, as `tessr kb import --kb` names the engine it sends a file to. Without it the restart
    could not be named for a door `--kb` started inside a clone, where `TESSR_KB_DIR` is not read.
  - **Revoking is redeploying.** A key removed from the trust file, or a later `not_before`, takes effect at the next
    start too: replace the trust file, then stop the engine. An agent started anew reaches the running engine and its
    old trust. A revocation that reaches a running engine needs a server its owner runs, which reads its
    trust on each request; none is scheduled.
  - **What breaks if this is wrong.** A refusal whose `next:` names the fix alone sends its reader to place the trust
    file and ask again, and the engine that refused answers the same refusal until it stops itself, 10 minutes idle
    by default: the fix looks wrong. A watched folder would change a session's knowledge under it, with no answer
    telling it apart, and would make a revoked key's last answers depend on when the watcher woke.
- **The import cache.** The engine keeps what the import built under one key: the SHA-256 over the engine's build, the
  trust file's bytes, and each file's name and SHA-256 in name order. With the key unchanged, a start loads the cache
  instead of verifying, merging and indexing again. It is a cache: it holds no state, and deleting it changes no
  answer.
- **The start budget** (built on 2026-12-16, AC-581: 0.706 s with no cache and 0.183 s from the cache, the median of 5 starts). On the desk (WSL2, 8 CPUs, Python 3.12.3), the import of the merged file of Tessera's two
  halves, a full view of each, takes at most 2 s from its cache missing, and at most 0.5 s from its cache, measured from
  the engine's start to its first answer, outside the interpreter's start. The door answers `initialize` and
  `tools/list` without waiting for the import; a tool call waits for it. On 2026-12-13 a prototype of the import's
  reading over the two halves' graph answers, deflated into one zip of 2 807 811 bytes (7 037 nodes, 21 392
  citations), inflated, parsed and indexed them by Address and by cited Address in 0.166 s, and with the token sets of
  every root text in 0.378 s (median of 5); signature checks, the merge's bindings and `find`'s tables are not in that
  number, which the budget leaves five times over.
- **One file by hand.** `tessr kb import <file>`, and the door's `import` tool, `POST /v1/kb/import` with `{"path"}`,
  add a file to what the engine serves, under the folder's trust file, as if it stood in the folder, until the engine
  stops. The folder is not written. It is a read row: it writes no file of a tree, no index, no Ledger and no ref, and
  fills only the import cache. Its answer names the parts it added and says that the file lasts until the engine
  stops, its `next:` to put the file in the folder to keep it.
- **How old the knowledge is.** A part's knowledge is as old as its commit's date, which every answer names. Nothing
  refreshes a folder: the deployment downloads newer files, and the engine imports them at its next start.
- **Origin is an SSH signature with a key the folder pins**: the publisher runs `ssh-keygen -Y sign -n tessera-kb -f
  <key>` on `<view>.kb.manifest.json`, the bytes of the file's `manifest.json`, which the export writes beside the file,
  and publishes the `.sig` with it. The signature covers the content identity, so it survives a rebuild of the zip and
  a merge. No public transparency log is written: keyless signing would publish the repository's and the workflow's
  names, which a private source must not. The engine verifies with the standard library alone.
- **Two workflow templates ship with the knowledge base's User guide** (AC-584; built on 2026-12-16):
  - **Publish**, a team's CI job: a checkout with its full history, `tessr system fetch`, `tessr kb export <view>`, the
    signature with a key the job reads from its secrets, and the upload of the file and its `.sig` to a destination the
    team names, a step it fills in for its own storage. Each repository exports on every push to its default branch,
    and by hand; nothing another repository runs starts its job. *Amended* on 2026-12-16 (decided; the template
    already runs so, AC-584): the citing repository's job no longer triggers the cited repository's job at the tip its
    stamp names, `stamp.scopes.<scope>.tip`.
    - **Why.** The trigger needs a token that starts another repository's workflow, a credential across repositories
      that a template whose steps hold none cannot carry. It would export the cited repository at a commit the citer
      chooses into the one file per view the cited repository's storage holds, so the citer that ran last would decide
      which commit every reader of that repository reads. Two citers at two tips would still leave one of them
      inexact. The merge already binds a Citation judged at another commit without a guess (ADR-38.2.3).
    - **What a merge then says.** A Citation its export verified at tip T, merged beside the cited repository's latest
      part at another commit U, is `verified-identical` when the cited node is whole at U and its digest unchanged;
      `foreign-changed`, naming both commits and no target, when that digest differs; `absent`, no target, when U
      holds no node of that Address, removed or moved after T, or allocated after U; `unverified` `not-comparable`
      when U's view cut or rewrote it. None says `verified` of a node cited at T.
    - **What breaks if this is wrong.** A citer whose tip the cited repository's latest export no longer covers reads
      no text for what it cited: an entry removed after T answers `absent`, where an export at T would have answered
      with its text then. A team that needs that text exports the cited repository at T into a file of its own
      (ADR-38.4), never into the file the cited repository publishes.
  - **Deploy**, an agent's start: it downloads the files the agent may read into the knowledge folder, with the
    storage's own credentials, which Tessera never reads; places a `trust.toml` the deployment holds, never one
    downloaded beside the files, since whoever writes the storage would then choose the keys; installs `tessr`; and
    starts the agent with Tessera's MCP server, `tessr system mcp --kb <folder>`, and for Claude Code its plugin.
    *Amended* on 2026-12-14 (decided; built on 2026-12-16, AC-584): the agent starts with `TESSR_KB_DIR` naming the folder, so the plugin's hook
    and any `tessr` the agent runs read the folder the door serves.
- **What breaks if this is wrong.** A trust file downloaded with the files trusts whatever the storage holds. A cache
  keyed by file names serves yesterday's knowledge under today's file. An import that stops at its first refused file
  takes every team's knowledge down for one team's expired key; one that drops it without a word answers as if the
  folder were whole.

### 2.8. The command line

One group of `tessr`, in ADR-26's manner, `--json` on each:

```
usage: tessr kb <command> [<arguments>]

Export one view of this repository's Knowledge base at a commit, merge files, and
import them into the engine of a knowledge folder.

  export     write one view's knowledge base file at a commit, or --plan it
  merge      merge a folder's files into one file
  verify     check a knowledge base file: its digest, its members and its signatures
  text       print a file as one Markdown text
  import     add one file to what this knowledge folder's engine serves
```

- `tessr kb export <view> [--policy <file>] [--tree <rev>] [--out <file>] [--plan]`: `--tree` defaults to `default`,
  read as the clone last fetched it (it never fetches: `tessr system fetch` before an export in CI); `--out` to
  `<view>.kb.zip`. `--plan` is section 2.5's. An export prints its record, in text and with `--json` as one object:
  `{"file", "sha256", "identity", "commit", "committed", "configuration", "ledger_digest", "tessera_version", "view",
  "policy_sha256", "counts"}`, `policy_sha256` the SHA-256 of the policy file's bytes, which the file itself does not
  hold. *Amended* on 2026-12-16: `identity` there is the file's content identity, the SHA-256 of
  its `manifest.json` (section 2.3), as in every record `tessr kb` prints: `kb verify` prints it under the same key,
  and it is what the publisher signs. The stamp's `identity`, `{"repository", "fingerprint"}`, is not repeated in the
  record; it is read in the `manifest.json` the export writes beside the file. One key, one meaning across the
  group: a record whose `identity` meant the content in one command and the repository in another would let a
  script compare the wrong two. It also writes `<out>` with `.manifest.json` in place of `.zip`, the bytes of the file's `manifest.json`, for
  the publisher to sign (section 2.7).
  - **An export is refused wherever a commit would be.** When the graph's `verdict.exit` is not 0, nothing is written:
    the export exits 1, `E-KB-CHECK`, naming the tree and the number of findings, its `next:` `tessr check --tree
    <commit>`. `--tree` names a commit: `worktree` and `staged` are refused `E-KB-TREE`, since a file's stamp names a
    commit, and `--plan`, which writes nothing, reads every tree. A repository with no fingerprint is refused
    `E-KB-IDENTITY`, its `next:` `tessr system identity`. A scope `open` names whose `tip` is `null` is refused
    `E-KB-SCOPE`, its `next:` `tessr system fetch`: an access failure is never an error to a fetch (ADR-33.2.3), so a CI
    job that cannot read the foreign repository would publish, green, a file whose foreign citations can never bind; a
    view that does not need them takes the scope out of `open`.
  - **Who publishes sees first what the gate does not look for** (AC-draft-dce5e6-1; decided, not built). The export of
    a view that withholds anything, once nothing refuses it and before it writes, prints a notice of two sentences, then
    the list of section 2.5 where it is not empty, under
    `withheld titles, addresses and files the text may still show:`, one line each, indented by two blanks, its three
    parts two blanks apart: `PRIV-3  Wedgewood  2 lines`, for a part
    `PRIV-4  Acquire Initech (part of a title)  1 line`, for an Address `PRIV-1  with a letter joined to it  1 line`,
    and for a file `audit_log.md  the name of a withheld file  3 lines`:

    ```
    tessr: notice[export]: No policy hides what a shown text says of a withheld entry in words of its own, and unless dangling is "redact" its title, written as words, may stay.
      A published file cannot be called back: read it before you send it.
    ```

    Where that list is not empty, and standard input and output are a terminal, it then asks `write the file? [y/N]`.
    `y` or `yes`, in any case, writes it; any other answer, and the end of the input, write nothing and are refused
    `E-KB-CONFIRM`, exit 1, `next:` the same command with `--plan`; an interrupt ends with status 130, as at every
    question. Where the list is empty it asks nothing and writes. With no terminal it asks nothing either: the text goes
    to standard error and the export goes on. With `--json` it asks nothing and prints nothing more: the record holds
    the sentences in `notice` and the list in `unrefused`, present and empty where nothing was seen, so that a job can
    refuse by itself. A view that withholds nothing prints none of it, and `--plan` never asks. **What breaks if this is
    wrong:** a person who never learnt of `--plan` publishes what they think the policy hid.
  - `--plan` lists the links to files that are no Entry's document as a group of their own, "targets that are no
    Entry": a file carries Entries' documents alone, so a measurement's results beside its Entry are not in it.
  - **A foreign break stops publication unless the view allows it, and then the file marks it.** The judgement is the
    full `check` of the exported tree, foreign verdicts included. Under `foreign_broken = "block"`, the default, a
    foreign Citation `check` refuses refuses the export like any finding: a rename in a cited repository stops this
    one's publication until its text is fixed, the last published file still standing with its date, and two
    repositories that cite each other can each stop the other. Under `"mark"`, those findings alone do not refuse:
    each such Citation's bytes stay as written, its line of `citations.jsonl` keeps `verdict` `refused` and its `code`
    whatever `dangling` does to its target, and `README.md` lists it as broken at export. A finding of any other kind
    refuses under both. *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-329): "each such Citation" is one whose scope `open`
  names; one
    whose scope it does not name leaves the view (section 2.5).
- `tessr kb merge [<folder>] [--out <file>]` merges the files of a folder under its trust file, by the code the engine's
  import runs (ADR-38); `<folder>` defaults to the knowledge folder section 2.7 finds.
- `tessr kb verify <file> [--expect <sha256>] [--trust <file>]` prints the file's digest, its content identity and each part's, and refuses
  as the import does, and with `--expect` refuses a file whose digest differs, `E-KB-EXPECT`, naming both; with `--trust`, it also verifies each part's signature under that trust file and names its
  publisher. *Amended* (decided on 2026-12-14; built on 2026-12-14, AC-571): of a merged file, `--json` prints `{"file", "sha256",
  "identity", "format", "merger_version", "home", "parts"}`. `parts` holds one item per part in member order, `{"scope",
  "exported_as", "identity", "commit", "committed", "view", "withholds", "publisher"}`, with `scope` the scope the part
  holds in the file and `publisher` `null` without `--trust`. The keys of a single file's record are kept where they
  apply.
- `tessr kb text <file>` prints the single-file form (section 2.3).
- `tessr kb import <file>` is section 2.7's, sent to the engine of the knowledge folder.

### 2.9. What a view still tells

The gate looks for words, never for meaning, and the file keeps the same Address everywhere (RUL-147.2.2). A view
therefore still tells:

- **what an author says of a withheld Entry in words of their own**;
- **a title or a name in a form the gate does not look for**: a title of one word, or a title or a name in another case;
  one with an ending, `Falcon Wings`, with its words joined, `AcquireInitech`, or with its accents dropped; a part of a
  title, `how we pay` of `Acquire Initech: how we pay`, while the part before the first `:` is listed by `--plan` and
  the export where it holds two words or more; a name's slug, `falcon-wing`, but just after a `#`; the title of a
  withheld Entry's section; and the title of a pending Entry, which the tree does not hold;
- **a number apart from its prefix**, the 2 of `ADR-1 and 2` or of `ADR No. 2`, an Address with a letter joined to it,
  `ADR-1a`, `ADR-1st` or `aADR-1`, which `--plan` and the export list, or, listed nowhere, `adr-1a`, `ADR 1a` and
  `2ADR-1`, and an HTML `id` that a withheld section holds, where shown text writes it;
- **of a withheld Registry**, its prefix, a title of one word, and a key or a folder of one word with no `/` beside it;
- **under `remove` and `allow`, every word**: an Address, a name, and a title, a link's words included. Under `block`,
  an Address, a name or a title in the text that is no Citation, such as an example in a code span or a file that
  `citations.exclude` names;
- **an Address or a name after another word and `::`**, `owner::ADR-1`: by its words it is another repository's, whether
  or not one has that scope;
- **what another repository's view withholds.** The gate knows what its own view withholds, and nothing else. A URL to
  a file of another repository, its path and title included, is exported as written, though that repository's own view
  withholds the file; a merge of the two files then holds the path that one of its parts refused to publish;
- **what stands around a withheld Address or name in a title**, under `redact`: the title `The Falcon Wing deal` written
  in a sentence becomes `The [withheld] deal`;
- **encoded text**: the base64 of a `data:` link, a diagram compressed into a URL, a space written `\u0020`. The gate
  undoes character references and percent-escapes, and no other encoding;
- **a word hidden on purpose**, or parted by markup the gate does not read: a name spelled with look-alike letters, with
  a comment inside it, or with markup inside an attribute. The gate is for an author who forgot, not for one who
  evades it;
- **what an Entry was called before**: an older title, the one it was minted with included, since its Ledger row
  records a path and no title; and a path between two moves, which neither the tree nor the row says;
- **some forms of a withheld path.** A last name that a shown file has too, or one that differs from it only by what
  parts its words, which `--plan` and the export list, is that file's name as well: `notes.md`, with `docs/pub/notes.md`
  shown, stays even in an `href` that resolves to a withheld `docs/priv/notes.md`, unless a Citation covers it. So does
  a name that is one run, numbers alone, or a prefix and a number, `rulings`, `2026-12-23` or `ADR-002`, with no
  extension and no `/` or `\` beside it, or where a `-` or a `_` ties it to another word, `old-rulings.md`. So does a
  page that is the project's name, the scope, a scope of `open` or a shown Registry's key. So does a path broken over
  two lines;
- **the gaps between shown numbers**: `ADR-12` and `ADR-14` shown say `ADR-13` exists, though the reader answers
  `ADR-13` as never allocated; and a section's number the same;
- **that something was withheld, and at how many places**: each `[withheld]`, and anywhere in the file the stamp's
  `withholds` (AC-327); and, by each node's `whole`, which of them were cut, under `remove` too, where the text shows no
  mark;
- **sizes and places in the source files, and the citers outside every Entry's document** of each shown node, their
  paths and lines, while `withholds` is `false` (AC-323, AC-569);
- **a path to a file that is no Entry's document**, which no view selects or withholds;
- **the repositories it cites**: an open Citation writes its scope and the Address it cites there, and the stamp
  names the tip each such scope was judged at, a commit id and a Ledger digest of that repository (ADR-33.2.8);
- **a digest of each node an open Citation cites** in another repository, `cited`, taken over the node's whole text
  there, what that repository's own view withholds included. It confirms a guess: a reader who holds both files, and
  finds `[withheld]` in one, tries names in its place until the digest of the other is met, and a short row is guessed
  in few tries. A view opens a scope on purpose (section 2.4);
- **which repository it is**: the fingerprint tells two files of one repository from files of others, so two views of
  one private repository published apart can be matched; the date of its commit; and commit ids, the stamp's and
  those a retired Entry's last text was read from, which mean nothing without the repository;
- **which registries it shows, and that a Ledger of theirs moved** between two exports of one commit, by
  `ledger_digest`: never which Registry, nor which Entry (AC-569);
- **what a shown Registry declares** (RUL-198): the names of its fields, the values of its enums, the titles of its
  sections and its former prefixes. A `cites` list keeps only the keys of registries the view shows.

The archive itself adds nothing. Its members' names, their order and their date are fixed (section 2.3), its sizes are
those of the served bytes, and the file is named after the view unless `--out` names it. **The plan and a refusal do
name what is withheld**: they are printed for the owner, so a public log is no place to run them.

- The knowledge base has a User guide of its own, in its own folder, `docs/kb-guide/`, apart from Tessera's User guide
  and its guide in depth. It states these limits (KBG-1.4.1), and that read-only import serves agents, not
  authors: a repository cites another through a git URL (ADR-33.2.3), so a source received only as a file cannot be
  cited (decided, not built). It is a Registry of its own: key `kb-guide`, prefix `KBG`, the Document form, title "Knowledge base guide". The
  exporter's build declares it and writes its first chapter, on `tessr kb export`, its view policy file and its
  refusals; each later slice writes the chapter of what it builds.
- **Where a code is documented.** Every `E-KB-*` code is a code of `tessr`: it stands in `foundation/errors.py`'s
  catalogue and in a row of the guide in depth's error tables, in a section of its own for the knowledge base
  (UGD-20.3), as every other code does, so `tessr explain` and AC-405 read one catalogue. The row's case and
  `tessr explain`'s `see:` point to the section of the knowledge base's guide that details the code (decided, not
  built: they point to the guide in depth's section). `tessr kb` is in
  `tessr --help` as any command group is (ADR-26), and its chapters are the knowledge base's guide's, never the User
  guide's. The writing policies of the third floor can state which Registry may cite which (RUL-155.6).

### 2.10. What it is not, and what is not now

- **Not a hosted service, and no server.** It writes a file and imports files. Tessera runs no listener and fetches no
  URL; publishing and access control are the company's storage's.
- **Not a sync.** A newer commit is a new export. Nothing flows back into a repository, and an import never writes.
- **Not a storage abstraction**, which RUL-147.5 dropped: git stays the only storage, and the file is read-only
  output.
- **Not a second engine**: the engine itself serves the file, judging nothing again. Not a renderer: it serves text,
  as the door does.
- **Not now: a claude.ai chat.** A chat runs no local MCP server and no hook, so it reads a file only through its
  `README.md`, as any agent with a file reader does. The Streamable HTTP transport, a file fetched by URL, a plugin for
  chat and a deploy recipe with an image or a proxy are the direction of a later stage, decided then.

## 3. Why

- **The engine serves the file, not a reader beside it.** The answers an agent must trust are the engine's: its
  brief, its bounds, its hint and its `find`. A reader re-implementing them would have to be held to the engine by a
  suite across two packages, field by field and MCP revision by revision; serving the file through the engine's own
  code makes every answer the engine's by construction, and leaves one composition to test (section 2.6). The cost is
  that a consumer installs Tessera, which every environment of this stage can: they run a local MCP server.
- **One endpoint, not three changes to existing answers.** Sections in `list`, columns in a brief's citers and a
  tree on `cites` and `citers` would change three answers every door and test reads, and still need 785 calls under
  one Ledger view the CLI does not guarantee. A new read row changes no existing answer. The engine already holds
  the graph it serializes, `briefing.Graph`, built for `list` and `brief`.
- **One format number**: the graph's fields are the file's lines, so two numbers would version one contract twice.
- **A zip of JSON lines and one text member.** Measured on this repository, on the desk (WSL2, 8 CPUs,
  Python 3.12.3, zlib 1.3, SQLite 3.45.1), 2026-11-15, each run under a 6 GB memory cap; build once, first answer
  the median of 15, whole load the median of 5. The model is smaller than format 1: 782 entries, 4 466 address
  citations between entries, 3 344 850 bytes of text, 4 187 536 bytes as JSON lines, and no section, no Global
  entry, no link and no position field. Every size below is a floor of the file's, not its size; the ranking of
  the encodings is expected to hold (inferred).

  | Encoding | Bytes, a floor | / JSON lines | Build | Built twice, same bytes | First answer, cold | Whole load |
  |---|---|---|---|---|---|---|
  | zip: index, citations, one text member (chosen) | 1 144 209 | 0.273 | 131 ms | yes | 7.7 ms | 18.3 ms |
  | zip: text inside the node lines | 1 147 685 | 0.274 | 165 ms | yes | 10.4 ms | 23.6 ms |
  | zip: one member per node | 1 459 091 | 0.348 | 102 ms | yes | 1.5 ms | 44.7 ms |
  | tar.xz: one file per node | 854 648 | 0.204 | 1 197 ms | yes | 12.1 ms | 52.0 ms |
  | tar.gz: one file per node | 1 165 511 | 0.278 | 190 ms | yes | 7.4 ms | 35.2 ms |
  | SQLite, text plain | 5 353 472 | 1.278 | 46 ms | yes, on one SQLite | 0.2 ms | |
  | SQLite, text deflated per row | 2 854 912 | 0.682 | 124 ms | yes, on one SQLite | 0.3 ms | |

  The reader of the chosen encoding, a fresh Python process that loads the file and answers one brief's text and
  citers: 0.04 s of wall time in each of 5 runs, 23 MB resident; loading takes 22 to 23 ms, and an answer once
  loaded 0.02 ms.
  - The chosen layout ties for the smallest deflated file, and `unzip -p <file> text.md` gives a person the text.
    Its first answer inflates the whole text member, which a reader that loads the file at start pays once.
  - xz saves a quarter of the bytes, at nine times the build, no random access and no `unzip`.
  - SQLite is 2.5 to 4.7 times larger, and its header records the library version that wrote it (3045001 here), so
    its bytes depend on the SQLite a Python links.
  - Streaming from a pipe, which a zip's trailing directory prevents, buys nothing for a file the reader loads whole.
- **Deny and block by default**: both fail visible and safe; the alternatives fail silent and public (sections 2.4
  and 2.5). `--plan` turns the visible failure into a list of choices.
- **Pointers, never answers**, the Prompt hint's principle (ADR-22), carried to an agent with no repository: `hint`
  and `find` find, `brief` reads. The tool descriptions carry the habit to every MCP client, and the hook to Claude
  Code.
- **A scope and open citations in the file, since a merge reads files** (RUL-197, point 1). A merge can
  widen no view: it reads files, and the bytes a view withholds are not in them. Each file's text stays provable
  against its publisher's, since an open Citation is closed on its line and no byte of the text is rewritten.
- **A folder, not a server.** Every environment of this stage runs a local MCP server, so the file needs only to be
  there when the engine starts. A company's storage already has access control; a listener of Tessera's would need
  its own, and a reader of credentials.

## 4. Consequences

- **The next step is many Knowledge bases** (RUL-161): one agent reads the Knowledge base each team publishes,
  read where the code is, wherever the documents live, and none is generated and thrown away. It is built after this
  record ships one Knowledge base (RUL-161.4).
- **A Knowledge base of several repositories is a merge of files** (RUL-197, points 1 and 3), each
  exported by its own repository under its own view policy: it is how the Knowledge bases of RUL-161 are read as
  one. The merge has a decision record of its own, which is not written. What this record owes it is the format: a
  file that names its scope, and keeps each open Citation with its scope and the verdict of its export. The merge
  judges those citations again, by the three verdicts of ADR-33.2.4, against the files it is given.
  *Amended* on 2026-12-13: the merge's record is ADR-38. It binds a foreign Citation by the cited
  repository's fingerprint and judges it by the cited commit or the cited node's digest.
- **The floor's acceptance is three use cases** (RUL-197, point 4). This record's contract covers the
  first, one file read by an agent that has no repository. The second needs the merge's record, and the third the
  merge and the two workflow templates (section 2.7).
- **Tessera gains one endpoint and one plumbing command**, `POST /v1/graph` and `tessr system graph`, whose answer
  becomes a contract: a change of a field's meaning raises `format`, and the exporter refuses a number it does not
  read, and an engine refuses to import a file of a format it does not read, `E-KB-FORMAT`.
- **The engine gains a second source of a judged tree** (section 2.6), and every read verb, the hint and `find`
  read through it. A change to the brief's composition is a change for both sources, which AC-333 holds equal.
- **Some answers differ from a clone's by design**: the fields section 2.6 lists, what a view withholds, and
  `resolve`'s `lines` and `bytes`, which name the source file while the text a view serves may be shorter by what it
  withholds.
- **Reading a file runs the Licensed Work** (section 2.2): a consumer's production use outside the Additional Use
  Grant needs a commercial licence, as any other use of `tessr` does.
- **Scale.** A file is read whole: the graph answer and the engine that imports it hold the Knowledge base in memory. For this
  repository on 2026-12-04 (WSL2, 8 CPUs, Python 3.12.3, zlib 1.3), at format 2: a graph answer of 14 145 327 bytes
  for 4 478 nodes and 16 291 citations; a file of 2 061 832 bytes for a view that shows everything, built in about
  360 ms; a fresh process that loads it in 168 to 180 ms and holds 87 MB resident. Format 3 drops the case variants:
  at commit `dde39b5dde1a`, the answer is 9 957 110 bytes against format 2's 14 427 921 (31 % less), for the same
  4 633 nodes and 16 570 citations, in 4.90 to 5.42 s and 110 MB resident against 7.40 to 7.96 s and 149 MB (3 runs
  each, warm, 2026-12-05). A repository a hundred times larger needs another format number.

## 5. Alternatives rejected

- **A separate reader package**, MIT-0, serving a file with no engine: every answer re-implemented and held to the
  engine by a suite across packages, each MCP revision landing twice, and an agent moving between a clone and a file
  meeting two implementations of one schema.
- **The exporter as a sidecar package**, depending on Tessera through its command alone: the engine reads the format,
  so the format would live in two codebases, and a field one adds the other serves as absent.
- **A repository rebuilt from the file**, judged by the engine as a clone: it judges a view's cut text again, and
  answers what the exporting repository does not (section 2.6).
- **One engine serving a clone and imports together**: a clone's answers would mix its own judged text with files no
  gate of its own judged. Many Knowledge bases read from one place are RUL-161's step.
- **A `lookup` tool**: over an import, the engine's hint is whole, its title class included, and `find` searches by
  words, so a third way to find by title has no requester.
- **Composing the export from existing reads** (section 1): 785 calls, two possible Ledger views, and no section,
  position, link, alias or move to cut or resolve at.
- **One export that reads several repositories**, choosing in the configuration which scopes it exports. The
  publisher's pipeline then needs read access to every source, and one policy file decides what is shown of every
  team's text, so one mistaken line publishes another team's private entries to whoever reads the file.
- **Case variants in the file**: most of its node lines' bytes, and on most of them a path and a line of text the
  view withholds (section 2.1).
- **Full-text search in the reader** (RUL-157): it invites an agent to grep fragments out of their nodes instead of
  reading by Address, and its ranking would be a judgement no criterion pins.
  *Amended* on 2026-12-06 (RUL-198): what is rejected is a search of the file's whole text. `find` is another
  read: it takes one Registry, filters by what that Registry declares, returns each hit in its node with its
  Address, and ranks by a score a criterion pins (ADR-36.2.11).
- **Command-line read verbs** (RUL-157): eight verbs to specify and test beside the server, with no user named.
- **A deflate of the package's own** (RUL-157), for equal zip bytes on every platform: the deploy identity is one
  canonical build's digest, and the content identity crosses platforms.
- **The policy file's digest in the published file**: a guess-checker for what the view withholds.
- **A configurable marker**: no requester.
- **Two format numbers**, for the graph and the file: one contract versioned twice.
- **SQLite as the format**: larger, binary to diff, and its bytes depend on the library (section 3).
- **A tar**: no random access, and xz's saving does not pay its build.
- **Precomputed answers per Address in the file**: every section's brief repeats its ancestors' text, and the file
  stops being a format a program reads without the reader.
- **Allow and redact as defaults** (sections 2.4 and 2.5).
- **A view policy in `.tessera/registries.toml`**: RUL-155.4 puts it on the exporter's side.
- **The MCP `instructions` field as the carrier of the habit**: not every client is confirmed to read it.

## 6. Acceptance criteria

- AC-323 — tessr system graph answers a tree's Knowledge graph in one read: every node with its text and sections, every Citation and link with its place, every name and move
- AC-326 — Equal inputs give a Knowledge base file of equal content identity, and of equal bytes on one deflate implementation
- AC-327 — A Knowledge base file is read with unzip and a JSON parser alone, and verify proves its digest and every member
- AC-328 — A view shows only what it selects: deny by default, an exclusion over an inclusion, a withheld section replaced by one marker line
- AC-329 — A Citation or a link that leaves a view is blocked, removed, allowed or redacted as the view declares, and blocked when it declares nothing
- AC-330 — Under redact, no byte of a Knowledge base file names an Address, a name or a title its view withholds, as the residue gate reads it, nor holds a digest of the policy file
- AC-331 — export --plan lists every Citation that leaves a view, grouped by the Registry of its target, and an export prints its record
- AC-332 — Over an import, an Address its view withholds is answered with the same bytes as an Address never allocated
- AC-333 — Over a view that shows everything, the engine answers every tool from the imported file as from the clone, byte for byte outside the stamp
- AC-334 — Over an import, the hint answers addresses, names and titles, never a node's text, whole for what the file holds
- AC-335 — The reader serves stateless Streamable HTTP, and loads a file from an https URL only at the digest it is told to expect
- AC-336 — export --plugin writes a plugin of a skill and one remote MCP server, which Claude Code's strict validation passes
- AC-337 — The MCP door lists over a knowledge folder the tools it serves there, each answer stamped with its parts
- AC-567 — An export is refused wherever a commit would be, reads a commit and never a clock, and stamps the commit's own date
- AC-568 — A file names its repository by a declared URL and a fingerprint no copy shares, read the same from a shallow checkout
- AC-569 — What a view withholds changes no byte of its file, and a residue of it refuses the export
- AC-draft-dce5e6-1 — A withheld path stands nowhere in an exported file, and under redact no withheld Address, name or title does
- AC-570 — An import refuses a file that requires what it does not understand, and an exporter writes no key it does not know
- AC-579 — A file carries its own reading instructions and index, so an agent with no tool but a file reader answers from it as the engine does
- AC-580 — An import checks the whole container and each size before it inflates, leaves out a part older than its trust file accepts, and find refuses a query over its work budget
- AC-581 — Outside a clone the engine serves a knowledge folder: it imports and merges every file there when it starts, from a cache keyed by the files' digests, within its start budget
- AC-582 — Over an imported Knowledge base every writing command and check is refused E-KB-READONLY, and every answer names each part's commit and date
- AC-583 — A file is imported only when a key the knowledge folder's trust file pins verifies it, or the trust file marks it trusted, and the import tool adds one by hand under the same rule
- AC-584 — The two workflow templates run as written: a team's CI exports, signs and publishes its file, and an agent's deployment downloads its files into its knowledge folder before it starts
