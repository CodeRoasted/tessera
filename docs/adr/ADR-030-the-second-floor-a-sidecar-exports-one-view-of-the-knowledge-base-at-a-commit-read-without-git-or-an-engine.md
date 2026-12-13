# ADR-30 — The second floor: a sidecar exports one view of the Knowledge base at a commit, read without git or an engine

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

Decided (RUL-155, RUL-157, RUL-197); section 2.1 built on 2026-11-18, at format 3 on 2026-12-05, the rest not
built. Amended on 2026-12-13 (decided, not built): provenance and freshness from the commit, the repository's
identity, an export refused wherever a commit would be, redaction of names, counts, paths and every copy of a
withheld node, a must-understand list, a file an agent reads with no tool, no serving and no authentication in this
stage, and the package's own User guide; the merge is ADR-draft-fb6a21-1.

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
    keeps it. It is raised before any release as after: the exporter reads one number, and a `tessr` and a `tessr-kb`
    built apart must refuse each other rather than read a field that is not there. It versions the contract between
    Tessera, the exporter and the reader apart from the product's version.
    - **Format 2** (built on 2026-11-20): format 1 named a Citation's `history` field `record`, and a field renamed
      is a field gone, so the debt build that renames it (ADR-26.2.25.5) raised the number.
    - **Format 3** (RUL-197, point 2; built on 2026-12-05) names the repository's `scope` and the `scopes` it
      cites, gives every Citation its `scope` and a foreign one its `verdict`, and drops a node's `case_variants`.
      The fields added would keep the number; the field dropped raises it. It is raised before any file is
      published: a file of format 2 names no scope and lists no Citation of another repository, so it could take part
      in no merge (section 4), and a format raised later means every published file exported again and every
      deployed reader replaced.
  - `scope` is the repository's scope, `project.scope` (ADR-33.2.1), `null` where the repository declares none.
    `scopes` names each foreign scope a listed Citation cites, with the coordinate it was judged at: its `tip` and
    `ledgers` as `check --json` gives them for that scope at the same tree, both `null` for a scope never fetched
    (ADR-33.2.4). The answer holds no node of a foreign scope, since an export holds one scope (RUL-171, point 7).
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
    - *Amended* on 2026-12-06 (RUL-200; built on 2026-12-07): **a link is listed whether or not C5 judges it.**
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
  - *Amended* on 2026-12-06 (RUL-198; decided, not built): **the answer carries what each Registry declares,
    and each root's field values**, which `tessr find` reads over a Knowledge base file
    (ADR-36.2.10). Both are fields added, so they keep the format number.
    - Each item of `kinds` gains `declared`: the Registry form, as its file-name template or its Row form; the
      shape's `headings` and its sections, each with its `label`, `title` and `required`; and the shape's fields,
      each with its `name`, `value`, `values`, `cites`, `required`, `inherit` and `default` (ADR-21.2). The label
      rules of the Document form stand in `kinds` already. The MCP door's `kinds` tool, which answers the same
      items, shows them too.
    - Each root node gains `fields`: `[{"node", "name", "value", "within", "fits"}]`, one item for each line of a
      declared field in the root's text. `node` is the Address of the node whose lead holds the line, `value` the
      value as ADR-21.2 reads it, `within` its bytes inside the root's text, and `fits` whether it fits the field's
      kind. The engine's one reader of a field gives them, the reader `check` judges by.
    - **What breaks if this is wrong.** A reader that parsed field lines itself would be a second reader of a
      value, and a query over a file would disagree with the gate of the repository it was exported from.
  - *Amended* on 2026-12-13: **each node counts its citers outside every Entry's document, each Registry says how its
    ids are read, and the answer is read inside the clone, from fetched ledgers.** The two fields are decided, not
    built, and added, so they keep the format number; the two refusals are built, and stated here so that no change
    loses them.
    - Each node gains `outside_citers`: the number of citations and links of its Address that `/v1/citers` lists at
      that tree in a file that is no Entry's document. `citations` lists none of them (above), so this count is how a
      reader of the file says what it does not list.
    - Each item of `kinds` gains, in `declared`, the keys of its declaration that the Citation grammar reads:
      `cite_policy`, and `id_width`, `id_separator` and `cite_separator` once each is built (ADR-4.2), each as the
      configuration declares it or its default. The reader reads an Address written in a prompt or an argument by
      this grammar alone.
    - At a folder above the clone (ADR-37.2.3) the command is refused `E-ROOT-WRITE` and answers nothing, as it is
      today: there every path of an answer would start with the clone's path from the folder, and a file would
      depend on where its export ran. In a clone that never fetched its ledgers, the read is refused with the
      findings `check` gives, `E-CHECK-LEDGER`, as it is today, its `next:` `tessr system fetch`: from no Ledger,
      every Address of the tree would read as above the clone's Ledger view.
    - **What breaks if this is wrong.** Without the count, a reader's brief of a view that shows everything lists
      fewer citers than the engine's and does not say so. Without the reading keys, the reader of a Registry declared
      with an id width or without a separator misses, in a prompt, an Address the engine's hint names. Served at the
      folder, two exports of one commit differ by a path prefix, and a pinned digest fails for a change of working
      directory. Answered from no Ledger, a CI job whose checkout fetched its branch alone would publish a file whose
      every Address is refused, from an export that exits 0.
  - *Amended* on 2026-12-13, second (decided, not built): **the answer carries the commit's own date, the verdict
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
      the two (ADR-draft-fb6a21-1). Text alone would not do: a retirement, a successor, or a name released and
      bound again changes what a Citation of the node means and no byte of its text.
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
        repository, and is merged beside it only renamed (ADR-draft-fb6a21-1); one that does not makes its own.
      - What it does not prove: anyone can write a file that claims a fingerprint copied from another file. It tells
        repositories apart by accident, never against an author who lies. Who published a file is the signature's to
        prove: a merge proves each part's identity by its publisher's signature, with a key the merge's configuration
        pins, and refuses a part it cannot verify (ADR-draft-fb6a21-1, section 2.2).
    - **What breaks if this is wrong.** A fingerprint a namesake shares binds a Citation to another repository's text.
      One a shallow checkout changes binds nothing exported from CI. A digest of text alone closes, as resolving, a
      Citation of a node retired since. One read from a clock makes two exports of one commit two files, which no
      single signature covers.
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

### 2.2. The package, its licence, its tests and its guard

- **One package, `tessr-kb`**, in its own directory at the repository's root: `tessr-kb/pyproject.toml` (its own
  version, `dependencies = []`, the console script `tessr-kb`), `tessr-kb/src/tessr_kb/`, `tessr-kb/tests/`. Python
  3.12 and later, the standard library only. Its two halves are two subpackages: `tessr_kb/reader/`, which serves a
  Knowledge base file, and `tessr_kb/export/`, which writes one. The console script is the reader's; it imports the
  exporter only to run `export`. The root `pyproject.toml` builds `src/tessr` alone and collects `tests/` alone
  (`testpaths`), so neither Tessera's wheel nor its suite sees the package. Its real requirement, a `tessr` that
  ships `system graph`, is checked at run time by the graph's `format` (section 4).
- **The licence** (RUL-157), stated in `LICENSE` as its MIT-0 Files are today: every file below
  `tessr-kb/src/tessr_kb/reader/` is an MIT-0 File, except the Unicode tables there, which are Unicode Data as
  Tessera's are; so is everything `tessr-kb export --plugin` writes (section 2.8). The rest of `tessr-kb/` is part
  of the Licensed Work, under BUSL-1.1 as `tessr` is. A consumer installs the package to run the reader, and runs
  only MIT-0 code; a publisher runs the exporter under Tessera's licence.
- **Two suites in `tessr-kb/tests/`.**
  - The **unit suite** reads canned graph answers, `tessr-kb/tests/fixtures/*.graph.json`, and runs where no `tessr`
    is installed; its reader part runs from a tree holding `tessr_kb/__init__.py` and `tessr_kb/reader/` alone.
  - The **contract suite**, `tessr-kb/tests/contract/`, builds small repositories with this tree's `tessr`, exports
    them and reads them back (AC-333); it also proves that each canned graph equals the live answer of the
    repository it was made from, so the unit suite's inputs cannot drift from the engine. It finds `tessr` as the
    console script of the interpreter that runs it; it skips on a desk without one and fails in CI, as
    `TESSERA_TESTS_REQUIRE` makes Tessera's tool tests fail (CONTRIBUTING.md).
- **`tools/suite.py` decides three halves by the paths a change names** (AC-325):

  | Half | Runs when the change names |
  |---|---|
  | Tessera, not slow | any path outside `tessr-kb/` |
  | Tessera, slow | the paths that decide it today (CONTRIBUTING.md), none of which is under `tessr-kb/` |
  | The package's unit and contract suites | any path under `tessr-kb/`, `src/` or `tools/unicode15/`, or `.github/test-requirements.txt` |

  A change under `tessr-kb/` alone runs the package's suites and none of Tessera's. A change to `src/` runs Tessera's
  suite and the package's, the contract included, so a change to the graph's answer fails where it is made.
  `--decide` prints each half's verdict and the paths behind it. Tessera's own gate, `tessr check` in the
  `tessera` workflow, still judges the whole tree on every pull request, `tessr-kb/` included.
- **CI.** A workflow of its own, `.github/workflows/tessr-kb.yml`, runs the unit suite in an environment with no
  `tessr`, the reader's part from the reader's files alone, the contract suite with this tree's `tessr`, and the
  linter on `tessr-kb/`; going public, its `on:` takes `paths: [tessr-kb/**, src/tessr/**, tools/unicode15/**,
  .github/workflows/tessr-kb.yml]`, and `tests.yml` takes `paths-ignore: [tessr-kb/**]`.
- **The guard is construction, and one check** (AC-324). The unit suite passing where `tessr` is not installed
  proves the package imports none of it; the reader's part passing from the reader's files alone proves the reader
  calls none of the exporter. The one check reads the package's syntax trees: one module,
  `tessr_kb/export/tessera.py`, starts processes, and it starts `tessr` alone.

### 2.3. The Knowledge base file

- **A zip archive of four members, in this order** (AC-326, AC-327):

  | Member | Holds |
  |---|---|
  | `manifest.json` | `{"format": 3, "stamp", "registries", "counts", "members"}` |
  | `nodes.jsonl` | one line per node the view shows, and one per card `allow` keeps (section 2.5), in the graph's order: the graph's node fields, `text` replaced by `text_bytes`, its length in `text.md`; a section's `within` recomputed in the view's text; `equal_titles` cut to the entries the view shows |
  | `citations.jsonl` | one line per Citation the view keeps, an open one included (section 2.5), the graph's fields, `within` recomputed in the view's text, `range` the source's |
  | `text.md` | every shown root's text as the view serves it, concatenated in node order, each root starting at the sum of the earlier roots' `text_bytes` |

  - `stamp`: `commit` (40 hex), `configuration` and `ledger_digest` as the graph gives them, `tessera_version`,
    `exporter_version`, `scope`, `project`, `slugs`, `scopes`, the graph's item for each foreign scope a kept
    Citation names, and `view`: its `name`, `dangling`, `history` and `open` (sections 2.4 and
    2.5). Neither the view's `include` and `exclude` nor any digest of the policy file is written: an exclusion
    names what the view withholds, and a digest of the policy file confirms a guessed exclusion in a few hundred
    tries. The policy file's digest is in the export's printed record (section 2.8).
    *Amended* on 2026-12-13 (decided, not built): `view` also holds `withholds`. It is `false` when the file's lines
    and text are the graph's own: every node of the graph has its line, with the graph's text and no card, and every
    Citation its line. It is `true` otherwise, whatever withheld it: a node left out, a section cut, a Citation
    removed, redacted or carded, a retired text left out under `history = false`. It is the one bit the file says
    of what its view leaves out, and every answer of the reader carries it (section 2.6).
    *Amended* on 2026-12-13, second (decided, not built): `stamp` also holds `committed`, the graph's (section 2.1),
    which says how old the file's knowledge is, `identity`: `{"repository", "fingerprint"}`, the view's declared
    `repository` URL or `null` (section 2.4) and the graph's `identity`.
    Each item of `scopes` holds the graph's `identity` and `committed` for that scope, so an answer can say how old a
    foreign verdict is. While `withholds` is `true`, `ledger_digest` is the digest of the Ledger heads of the
    registries the view shows, computed from `kinds[].ledger` as the engine computes a Ledger digest: a mint in a
    withheld Registry changes no byte of the file. No member holds the time of the export.
  - `registries`: each Registry the view shows a node of, as `kinds` answers it, with `counter` `null` and `counts`
    over the shown nodes. A Registry the view shows nothing of is absent.
    *Amended* on 2026-12-06 (RUL-198; decided, not built): each carries its `declared` as `kinds` gives it
    (section 2.1), and each shown root's line of `nodes.jsonl` its `fields`, `within` recomputed in the view's text.
    The exporter cuts from every `cites` list a Registry key the view shows nothing of, and lists no item for a
    field whose bytes the view withholds or rewrites.
  - `members`: `[{"name", "bytes", "sha256"}]` for the three other members.
  - Every JSON byte is canonical: keys sorted, no space, UTF-8 unescaped, one LF after each line.
  - *Amended* on 2026-12-13 (decided, not built): **what a reader must understand, the file says.** `manifest.json`
    holds `requires`, the sorted names of the features a reader must implement to answer from the file truthfully. A
    reader refuses a file that requires a name it does not know, `E-KB-REQUIRES`, naming it, and reads past a key it
    does not know that no required name covers. A field that only adds stays out of the list; one that changes how
    another field must be read enters it: `withholds`, a Citation's `judged`, the reading keys of `declared`,
    `outside_citers` and the foreign `cited` are each a name. This is the split git's repository format extensions
    make: the number stays, and an older reader refuses a newer file whenever it would misread it. The exporter writes
    only the keys it reads and drops any other key of the graph's answer, since a key it does not know is one it cannot
    cut under a view. The first member says what the file is: `manifest.json` for one repository's file, `merge.json`
    for a merge (ADR-draft-fb6a21-1); a reader refuses a first member it does not read, `E-KB-FORMAT`.
    **A file from a newer Tessera is served and said to be newer.** A reader is built with the newest Tessera version
    its contract suite held it to. Given a file whose `tessera_version` is newer, and whose `requires` it understands,
    it serves the file: every answer's `knowledge_base` holds `"newer_tessera": true`, and its instructions carry one
    sentence, "This knowledge base was built by a newer Tessera than this reader was tested with: an answer may differ
    from its repository's where Tessera changed since." Refusing would make every engine release a reader release;
    serving with no word would present an untested pair as tested.
    Once a file is published, a reader and a merge read a stated range of formats, and each raise of the format ships
    with a file-to-file upgrade where the new field can be derived from the old file, or a statement that it cannot.
    **What breaks if this is wrong:** an older reader that skips a key it does not understand serves a newer file as if
    the key were absent. When that key is `withholds`, a link's `judged` or a reading key, the agent never learns it,
    and the answer differs from the repository's without a word.
  - *Amended* on 2026-12-13 (decided, not built): **the container is checked whole.** `verify`, `mcp` and `merge`
    refuse, `E-KB-MEMBER`, a zip that is not exactly its stated members in order, contiguous from byte 0: bytes before
    the first member, a member not named, two members of one name, an archive comment. Each member's declared size is
    checked against `--max-load-bytes` before it is inflated, and inflating stops at the declared size. `unzip` and
    Python's reader resolve such files differently, so a person reading `text.md` and an agent reading the reader
    would read two texts.
  - *Amended* on 2026-12-13 (decided, not built): **an agent with no tool but a file reader answers from the file as
    the reader would** (AC-draft-fb6a21-14). No serving is built in this stage (section 2.7): the file is what moves,
    handed to an agent with "read this". So the file reads without `tessr-kb`:
    - **Five members**: `manifest.json`, then `README.md`, then `nodes.jsonl`, `citations.jsonl` and `text.md`.
    - **`text.md` names what it holds.** Each root's text stands after one line of its own, `<!-- tessera: <Address> ·
      <title> · <state> -->`, and is followed by a line ending when its text has none. Each root's line of
      `nodes.jsonl` gains `text_at`, the byte where its text starts in `text.md`, and `line_at`, the line, in place of
      the rule that each root starts at the sum of the earlier roots' `text_bytes`. The bytes of each text are the
      graph's, unchanged.
    - **`README.md` is the file's reading instructions and its index**, written for an agent, fixed text with tables the
      exporter fills, in this order: what the file is (the project, the scope, the commit, its date, the view, and
      whether it withholds); what an Address is (`<PREFIX>-<n>`, `.n` for a section, `<scope>::` for another
      repository's, the prefixes the file declares with their Registry titles and the reading keys of section 2.1);
      how to find an Entry (the index below, then the lines of `text.md` it names); how to answer: read the lines, cite
      only an Address the index lists, and answer an Address the index does not list "not in this knowledge base: its
      repository never allocated it, or this file's view does not show it", never that it does not exist; what
      `[withheld]` means (something was withheld here, never what) and what a card means (an Entry known by its
      Address, title and state, whose text is not in this file); what a foreign Citation's verdict means and where each
      is listed; and, when `withholds` is `true`, the sentence of section 2.6. Then the index: one row per node the file
      holds, `| Address | Title | State | Lines of text.md | Cites |`, a section's lines inside its root's, a card's
      lines empty; then one row per foreign Citation, its root, the Address as written, its verdict and the commit it
      was judged at.
    - **The single-file form**, `tessr-kb text <file>`, prints `README.md` then `text.md` as one Markdown text, for an
      agent that takes pasted text alone; for a merged file, the merge's `README.md` then each part's
      (ADR-draft-fb6a21-1). It is whole only within the agent's context. On 2026-12-13, at public commit `51fa912`,
      the root texts of a full view held 3 038 822 bytes and its 5 463 nodes an index of about 716 000 bytes; at
      private commit `0a6fce613`, 1 423 550 and about 139 000. At about 4 bytes a token, a merged single-file form of
      the two is over a million tokens. `tessr-kb text` therefore prints a notice to standard error when its form passes
      400 000 bytes, about 100 000 tokens, naming the size: past it, an agent reads the zip's members by the index with
      a file reader, which every agent that reads files has.
    - **What breaks if this is wrong.** Instructions that leave a rule out, the "not in this knowledge base" answer, the
      marker, the card, or a foreign verdict, let a toolless agent say that a withheld policy does not exist, read
      `[withheld]` as text, or cite a foreign Address as verified: the same differences the reader is built to refuse.
- **Two identities, each with its use.**
  - **The file's digest**, the SHA-256 of the zip's bytes, is the deploy identity of the one canonical build: CI
    exports the file once, and the release checksum, the OCI digest and a cosign signature all name these bytes. A
    consumer pins it (section 2.7).
  - **The content identity**, the SHA-256 of `manifest.json`, which names every other member's SHA-256, is the
    content check across platforms: two builds of equal inputs on two deflate implementations have two file digests
    and one content identity. `tessr-kb verify <file>` prints both, and refuses a member whose digest differs.
- *Amended* on 2026-12-13 (decided, not built): the inputs below, stated exactly: the commit, the Ledger view, each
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
  member is JSON. The file is read whole: the reader loads it into memory at start.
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
  url = "https://kb.example.org/public/mcp"

  [views.team]
  include = ["*"]
  dangling = "allow"
  history = true
  open = ["platform"]
  ```

- **The unit is the node.** `include` names Registry keys, the Global registry's included, or Entry addresses, or
  `"*"` for every Registry the configuration declares at export; `exclude` names Registry keys, Entry addresses or
  section addresses. A Global entry is selected by its primary name or an alias, never by its number, a person's
  handle for it being its name (decided, not built: RUL-174.2, ADR-23.2.10). An `include` naming a section, an
  Address of the Global registry's prefix, its `next:` naming the name in its place, and any string that is no
  declared key, no declared name, no Address of a declared prefix and not `"*"`, are refused before anything is read
  further, `E-KB-POLICY`, naming the view and the string.
- **The default is deny.** A node is shown when an `include` covers it and no `exclude` covers it: a Registry covers
  its entries and their sections, an Entry its sections, a section its subsections. A view with no `include` shows
  nothing. `"*"` is the one way to show what is minted after the policy was written, and it is written on purpose.
- **A withheld section is cut from every shown ancestor's text**, its heading included, and replaced by one line,
  `[withheld]`, so a reader sees that something was withheld, and not what.
- **`history`**, `false` by default (RUL-157): a retired or removed node the view selects shows its card (Address,
  title, state, `reason`, `superseded_by`) and no text. With `true`, it shows the text its last state held, as a
  brief does. An Entry removed because it was sensitive keeps its last text in history; the default keeps it there.
- **`open`**, none by default (RUL-197; decided, not built): the foreign scopes a Citation of the view may
  stay open into, each a scope the configuration declares (ADR-33.2.7). An exported file holds one scope, so a
  Citation of another repository has no target in it; `open` names the repositories whose files the publisher
  expects a merge to bring (section 2.5). A string that is no declared scope is refused `E-KB-POLICY`, as an
  `include` is. *Amended* on 2026-12-13 (decided, not built): so is a scope declared `judged = false` (ADR-33.2.3),
  whose tokens make no Citation: the graph lists none of them, and `open` would name nothing to keep open.
- **`url`**, optional: the URL at which the view's reader is served over HTTP (section 2.7), which the view's
  plugin names (section 2.8).
- **`repository`**, optional (decided on 2026-12-13, not built): the URL that names the repository in the view's file,
  `https://` with a host and a path and no user information, query or fragment, written as the publisher wants it
  read. Anything else is refused `E-KB-POLICY`, naming the view. It is declared, never read from the clone's remote: a
  CI checkout's remote URL can carry a token, and an SSH clone and an HTTPS clone of one repository name it apart, so
  two exports of one commit would differ. A view of a private repository leaves it out, and its file names its
  repository by the fingerprint alone.
- **`foreign_broken`**, `"block"` by default, or `"mark"` (decided on 2026-12-13, not built): whether a foreign
  Citation `check` refuses stops the export, or is kept and marked (section 2.8).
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
- **A foreign Citation stays open or leaves the view** (RUL-197, points 1 and 3; decided, not built). Its
  target is in another repository's file, never in this one.
  - **Open.** When the view's `open` names its scope and its verdict is `verified` or `unverified`, its bytes stay
    as written, its line in `citations.jsonl` keeps its `scope`, `to` and `verdict`, and no policy applies to it. A
    merge closes it against the other repository's file, or leaves it unverified where that file is absent.
  - **Leaving the view.** A foreign Citation that is `refused`, or whose scope `open` does not name, leaves the view
    and meets `dangling` as any other does. *Amended* on 2026-12-13 (decided, not built): a refused one reaches an
    export only under `foreign_broken = "mark"` or named in `.tessera/ignore.toml`, since `check` refuses it otherwise
    (section 2.8); under `"mark"` its line keeps `verdict` `refused` and its `code`. Under `allow` it is kept as an open one is, with no card: the graph
    holds no foreign node.
  - **In the plan.** `--plan` and the `block` refusal put the foreign citations that leave the view in one group
    per scope, named by the scope and ordered with the other groups by count; the plan counts the open ones per
    scope, in no group.
  - **What breaks if this is wrong.** With no `open`, the export of a repository that cites another is red on every
    such Citation, or drops them unseen as format 2 does: Tessera's private half writes 801 of them inside its
    entries (counted by the Citation grammar on 2026-12-04). With every scope open by default, a view cut for one
    audience publishes the name of each repository it cites and the numbers cited there.
- **A `name` Citation never blocks and is never redacted.** A declared name is a word of the shown text, so its
  bytes stay. When its Global entry is withheld, the edge goes, except under `allow`, which keeps it.
  *Amended* on 2026-12-13 (decided, not built): **a `name` Citation whose Global entry the view withholds meets
  `dangling` as an `address` Citation does.** `block` lists it, grouped under the Global registry's key; `remove`
  keeps its bytes as plain words and drops the edge; `allow` keeps it and shows the Global entry as a card; `redact`
  replaces its bytes with `[withheld]`. A word that is no Citation stays, such as a name written in another case or a
  title written as words: the exporter judges citations, never prose (section 2.9). **What breaks if this is wrong:**
  under `redact`, the one policy that promises the reader learns nothing of a target, a name declared in a private
  Lexicon and written in shown text is published.
- **Citers from outside the view are never shown, under every policy.** A brief or a `citers` answer lists only
  citations that stand in shown text. A Citation from a withheld node, or from a file outside every Registry, would
  name a path, an Address and a title the view withholds.
- **Non-interference: what a view withholds changes no byte of its file** (decided on 2026-12-13, not built). Two trees
  whose shown part is equal give files of equal bytes, outside the stamp's `commit`, `configuration`, `committed` and
  `ledger_digest`, and section 2.9's list. "Shown part" is what the view serves: its nodes' served text and fields, and
  the citations that stand in it. To hold this, beyond the cut of the text:
  - of a withheld node, the file holds no text, title, name, alias, path or citer, except the card `allow` shows;
  - a card's `reason` is left out unless the view's `history` is `true`; a node's refused `resolve` keeps its code
    and message and loses its suggestions, each an Address and a title;
  - a shown node's `title` is recomputed from its served heading, so a Citation cut from a heading is cut from the
    title too;
  - for every node of a root that holds a cut, `resolve`'s `lines` and `bytes`, and the `range` of its citations, are
    `null`: beside the served offsets, the source's give each cut's length;
  - while `withholds` is `true`, `outside_citers` is `null`, since those citers stand in files no view shows, and
    `resolve.followed_from` is left out, since a former path carries a former slug, a former title;
  - every count counts shown items alone: `registries[].counts`, and each count the reader derives, the coverage's,
    `find`'s totals, a Truncation record's and `hint`'s `not_shown`; `find` reads the `fields` and the text of shown
    roots alone;
  - each node line holds `whole`, `true` when its served bytes are the graph's, with no cut, rewrite or card inside;
    a merge compares a cited node's digest only when its part serves it whole (ADR-draft-fb6a21-1).
- **A residue gate that refuses, never rewrites** (decided on 2026-12-13, not built). After the cut, under `redact`,
  the exporter reads every member for a token of the Citation grammar that names a withheld node, in code spans and
  code blocks too, which cite nothing and so are never cut; under every policy, it reads the shown text for a withheld
  node's path as a literal, in a link `links.untracked` leaves unjudged or a raw HTML `href` or `src`. A hit refuses
  the export, `E-KB-RESIDUE`, naming its place, as `block` refuses, and `--plan` lists each. The owner rewrites the
  text or widens the view: the exporter never rewrites prose (RUL-147.1). A title written as words is not read for: a
  title is often a common phrase, and a gate that refused it would make an owner delete true sentences; section 2.9
  names it.
- **What the redaction claims, worded to what is proved:** no judged Citation, link, title, path or count of a
  withheld node survives, nor any token of the grammar naming one; a withheld Entry described in the author's own
  words does.
- **The four policies**, `dangling` in the view, one for the whole view:

  | `dangling` | The shown text | The graph | What the reader learns of the target |
  |---|---|---|---|
  | `block`, the default (RUL-157) | nothing is written: the export fails `E-KB-DANGLING`, exit 1, and lists each Citation that leaves the view, grouped as `--plan` groups them | nothing is written | nothing; its owner, running the export, reads the list |
  | `remove` (RUL-157) | an Address Citation's bytes stay as written, now plain text; a link becomes its link text, its destination dropped; a reference definition to a withheld target is cut, its line ending included | the edge is dropped: no `cites` lists it | its Address, where the text wrote it |
  | `allow` | unchanged, links included | the edge is kept; its target becomes a card: Address, title, Registry, state, no text, path, lines, cites or citers | its Address and title, where the text cites it |
  | `redact` | an Address Citation's bytes are replaced by `[withheld]`; a link becomes its link text with the citations inside it redacted, an image its alternative text; a reference definition is cut | the edge is dropped | that something was cited |

- **The default is `block`.** It is the one policy that neither leaks a byte nor changes one without the owner's
  word. It is Tessera's one mechanism on this floor: a declared policy, a gate that refuses (RUL-147.1).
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
  cut section or reference definition changes the text's line count. `lines`, `bytes` and `range` keep the source
  file's coordinates at the commit.
- **What breaks if this is wrong.** A redaction that leaves the destination of a markdown link publishes the private
  file's name, whose slug is its title; one that numbers its markers lets a reader count and match the private
  citations; an allow default publishes the private titles of every public Entry's citations.

### 2.6. The reader: pointers first, then the brief

- **An MCP server over one Knowledge base file, with no engine and no git**: `tessr-kb mcp --kb <file or URL>`
  (section 2.7). It loads the file, checks it, and answers from memory. It has no command-line read verbs: MCP is
  its one interface (RUL-157).
- **Eight tools, all read-only and idempotent**, listed in this order (AC-337): `hint`, `lookup`, `resolve`,
  `cites`, `citers`, `brief`, `list`, `kinds`. The last six are the MCP door's tools of the same names, inputs,
  descriptions and answer shapes; `hint` is the door's too, by ADR-12; `check` is absent, since a Knowledge base is
  a judged snapshot whose stamp names the commit judged. `tree` is accepted where the door takes it, and only
  `"default"` or the stamp's commit; any other value is refused `E-KB-TREE`. Bounds, offsets and the Truncation
  record follow UG-6.4, with the door's default bounds, set by `--max-results` and `--max-bytes`.
  *Amended* on 2026-12-06 (RUL-198; decided, not built): a ninth tool, `find`, listed after `kinds`. It is
  the door's tool of the same name, inputs, description and answer shape (ADR-36.2.10).
  *Amended* on 2026-12-13 (decided, not built): `brief`'s description and its `short` property's are the reader's
  own fixed text. The door's say that the short brief is a map, each item with its path and lines, and that the
  answer comes from reading those lines (ADR-12.2); a reader holds no file at any path. Its `brief` description is:
  "Everything this knowledge base declares about an address or a declared name: the node's text, its cites and
  citers, and what one hop does not cover. The short brief (short true) is a map, not the answer: the outline of a
  document, or what a row cites, each by its address. Ask for it first, then call brief with short false on the
  addresses that hold what you were asked, and read that text before you answer. Paths and line ranges name files
  of the repository this knowledge base was exported from, which are not here." Its `short` property's: "the short
  brief: the node's text as its outline (each addressed heading with its address), a row's cites listed by address,
  and the coverage and the other neighbours as counts per registry; default false". **What breaks if this is
  wrong:** told to read lines by path, an agent with no repository either answers from the outline or the row, the
  failure the door's wording was written against, or spends its calls opening files that do not exist.
- **No search of a Knowledge base's whole text** (RUL-157). An agent is never invited to grep a Knowledge base: it is
  given pointers, and reads by Address.
  *Amended* on 2026-12-06 (RUL-198; decided, not built): this item read "No full-text search". `find` searches
  inside the parts one Registry's declarations select, and returns each hit in its node with its Address, its state
  and its declared values, bounded (ADR-36.2.1). Once it is built, the closing sentence of the
  descriptions and of the instructions below names it among the tools whose addresses may be cited: "that hint,
  lookup, find, list or brief returned".
  - **`hint`** (AC-334) takes `text`, the user's message, and answers as the Prompt hint's JSON does (ADR-22.2):
    the declared addresses and names the text mentions, each with its Address, its title, its class, the span of
    the text that matched and why, never a node's text; at most 5 items, `not_shown` counting the others. The reader
    serves the address and name classes (ADR-22.2, classes 1 and 2), by the Citation grammar for the prefixes the
    file declares and the name matching of ADR-23.2.3, over the text's first 32 768 bytes; the title and near
    classes are the engine's judgements over the whole tree, and are not served. A withheld node or name is never
    an item.
    *Amended* on 2026-12-13 (decided, not built): every answer is a partial one as ADR-22.2.4 defines it, saying
    so: `"partial": true`, `"partial_reason": "knowledge-base"` and `"missing": ["title", "near", "unresolved"]`.
    The title and near classes read tables computed from every document of the tree, which a view's text cannot
    give; the unresolved class names the spans the near class leaves, so without the near class its items would be
    no subsequence of the whole answer's. The name class follows ADR-22.2 whole: its plurals, which need no table,
    and the project's own Entry, never an item unless its Address is written. **What breaks if this is wrong:** a
    hint that leaves out classes and says nothing reads as whole, and an agent told nothing by title concludes that
    nothing by that title is declared.
  - **`lookup`** (AC-334) takes `query`, a few words of a title or a name, and answers the shown entries whose
    title, or for a Global entry one of its names, holds every token of the query (ADR-22.2's tokens): each
    `{"address", "title", "registry", "state", "match"}`, `match` `title` or the name matched, never a text. An
    Entry whose matched title or name has the query's slug comes first, then fewer tokens first, then by Registry
    key and number. At most 20 items, with a Truncation record naming the total and no `next_offset`: a longer
    list asks for more words. A query with no token is refused `E-KB-QUERY`. Sections are not looked up.
  - **Reading stays `brief` by Address.**
- **The pointer-first habit travels in three carriers**, since no one reaches every client (section 1):
  - **the descriptions of `hint` and `lookup`**, which every MCP client shows its agent with the tool list, and
    which alone carry the habit to a client that reads neither a skill nor `instructions`. They are fixed text:
    - `hint`: "Call this first, with the user's message as text. It returns the declared addresses and names the
      message mentions, each with its title and why it matched: pointers, never a document's text. Then call brief
      on the addresses you need, and read them before relying on them. Never guess an id: cite only an address
      that hint, lookup, list or brief returned."
    - `lookup`: "Find entries by a few words of their title or name, when hint returned nothing you need.
      Addresses and titles only, at most 20, never a document's text; this is not a text search. Then call brief
      on the address you choose. Never guess an id: cite only an address that hint, lookup, list or brief
      returned."
  - **the plugin's skill** (section 2.8), which loads in claude.ai chat, Cowork and Claude Code alike;
  - **the server's `instructions`**, at `initialize` and at `server/discover`, a bonus where a client reads them:
    "Call hint with the user's message first: it returns the declared addresses and names the message mentions,
    with titles, never content. Then call brief on the addresses you need, and read them before relying on them.
    With nothing from hint, call lookup with a few words of a title, or list one registry. Never guess an id: cite
    only an address that hint, lookup, list or brief returned." Then the door's own sentences on stamps, bounds and
    suggestions (UGD-6), `check`'s left out. *Amended* on 2026-12-13 (decided, not built): the door's sentence on
    `brief` is replaced by the reader's: "brief: everything this knowledge base declares about an address or a
    declared name, one hop each way. The short brief (short true) is a map, not the answer: the outline of a
    document, or what a row cites, each by its address. Ask for it first, then brief with short false the addresses
    that hold what you were asked, and read that text before you answer." When the stamp's `withholds` is `true`,
    one sentence follows the first paragraph: "This knowledge base is a view: it answers only what its owner chose to
    show, so a list may be shorter than in its repository, and what it does not show is answered as what it does not
    hold."
- **Every answer is stamped with its Knowledge base**: `coordinate` the stamp's commit, `configuration`,
  `ledger_digest` and `engine_version` the stamp's, `fetched` `null`, and one added field, `knowledge_base`:
  `{"sha256", "identity", "view", "exporter_version"}`, the file's digest, its content identity and the view's name.
  `serverInfo` names `tessr-kb` and its version. *Amended* on 2026-12-13 (decided, not built): `knowledge_base` also
  holds `withholds`, the stamp's (section 2.3). *Amended* on 2026-12-13, second (decided, not built):
  `knowledge_base` also holds `committed` and `identity`, the stamp's. No answer states an age: an age is a difference
  with a clock, so it would differ with the hour a question is asked, and the reader's clock is no fact of the
  repository. The agent reads the date and compares it with its own.
- **A card has an answer** (decided on 2026-12-13, not built). An Address `allow` keeps as a card answers `resolve` and
  `brief` with the card's fields and the sentence "its text is not in this knowledge base", `list` lists it with its
  state, and `hint` and `lookup` name it by its Address and title. A card's Registry is in `registries` only when the
  view shows a node of it, so a card brings no declaration of its own.
- **`find` has a work budget** (decided on 2026-12-13, not built), part of its contract so that the engine and the
  reader refuse the same queries: the bytes of the parts its stages select, times the pattern's expanded size, may not
  pass a number the package declares once for both, else `E-FIND-BUDGET`, its `next:` naming a narrower filter. It is
  computed from the query's syntax and the file's sizes before any match, so it is deterministic. Linear time is not
  bounded time: over a megabyte of text, the largest pattern ADR-36 admits holds one Python process for minutes, and
  the HTTP reader serves every client from one process.
- **The reader never answers what its repository denies** (decided on 2026-12-13, not built). Asked at the stamp's
  commit and Ledger view, the engine of the repository the file was exported from gives each call an answer. The
  reader's answer to the same call is one of three:
  - **that answer**, cut to what the view shows, after the projection stated below;
  - **a refusal whose code is true of the repository**: `E-KB-ABSENT` for what the file does not hold (below), or the
    refusal the graph gives for a node it holds, such as `E-RESOLVE-PENDING`;
  - **an answer that says what it lacks**: the hint's partial answer, a `null` where the file carries no value
    (`kinds`' `counter`, `coverage.case_variants`, `coverage.excluded`), and a count where it carries no list
    (`coverage.outside_citers`, section 2.1's `outside_citers` summed over the node and the addresses under it).

  The reader gives no code and no field whose meaning the repository's answer denies. A view withholds without saying
  what: `withholds`, in every answer and in the instructions' sentence above, is one bit for the whole file, never a
  count by answer, which would tell how much each answer hides. A merge of several files keeps the rule, each part
  answering for its own repository; its record states how.
  - **What breaks if this is wrong.** An agent cannot tell an answer of the file from its repository's, so it acts on
    it as on the repository's. Told "never allocated", the agent a company deploys for its clients says that the
    policy a client asks about does not exist, when the view only withholds it; given a citers list shorter than
    the repository's, with no word of why, it reports that nothing else relies on an Entry.
- **The reader matches and walks; it judges nothing of the repository.** Every resolution, state, refusal code,
  section boundary, name binding and equal title comes from the graph the engine answered; a brief's
  `coverage.case_variants` is `null` for every node, the file holding none (section 2.1). The reader
  finds a node by its Address or by a name exactly as declared, answers `resolve` from the node's `resolve`,
  collects a node's citations by `within`, groups citers, counts the coverage's one-hop-beyond within the view, and
  bounds. To match the text `hint` and `lookup` are given, it carries Tessera's pinned slug and case folding (UG-8.2) over the same Unicode
  15.0 tables, which `tools/unicode15/generate.py` writes for both packages byte for byte. Slug matching of `brief`'s
  argument and the refusals' did-you-mean suggestions are not served.
  *Amended* on 2026-12-13 (decided, not built): a `brief` argument that is no Address is matched against the shown
  names as the engine matches it (ADR-10.2), the same name, then a name with the same slug, by the pinned slug the
  reader carries. Refused `E-KB-ABSENT`, a name the file holds under another case would be a refusal its repository
  denies. Did-you-mean suggestions are still not served.
  *Amended* on 2026-12-06 (RUL-198; decided, not built): for `find` the reader also filters, matches patterns
  and ranks, each by a rule ADR-36 states and the contract suite holds to the engine. It still judges
  nothing of the repository: every declaration and every field value it filters on comes from the graph the engine
  answered. Over a view that withholds, no count, no weight, no predicate and no followed edge reads a byte the view
  does not serve.
- **A withheld Address is answered as an Address the file never held** (AC-332). An Address, a section or a name
  that the file holds no node or name for, whether its view withholds it or its repository never allocated it, is
  refused `E-KB-ABSENT` with the same bytes but the argument: "<argument> is not in this knowledge base: its
  repository never allocated it, or this file's view does not show it", its `next:` naming `lookup` and `list`. No
  counter, no suggestion and no state reaches the answer. *Amended* on 2026-12-13 (decided, not built): the three
  cases were refused `E-RESOLVE-UNKNOWN`, `E-RESOLVE-SECTION` and `E-BRIEF-TERM`, whose meanings, an id never
  allocated, a section that does not exist, a name never declared, are false of a withheld node. One code true of
  both keeps them indistinguishable and denies nothing the repository holds.
- **Over a view that shows everything, its answers equal the engine's** (AC-333) at the same commit and Ledger
  view, after one stated projection, each of whose items the answer itself shows: the `knowledge_base` field and
  `coordinate`'s form; an argument the file does not hold, refused `E-KB-ABSENT` with no suggestion; a long brief's
  citers outside every Entry's document, not listed and counted in `coverage.outside_citers`, which a short brief
  counts as the engine's does; `kinds`' `counter`, `coverage.excluded` and `coverage.case_variants`, each `null`;
  and `hint`'s partial answer. The contract suite proves it on every change to `src/` or to the package.
  *Amended* on 2026-12-13 (decided, not built): the projection dropped the citers outside every Registry with no
  trace, refused a name written under another case, and left out the hint's classes without saying so.
- **What breaks if this is wrong.** An agent that cannot find an Entry by what it is about walks `list` and briefs
  every title, or guesses ids; one handed full-text search greps instead of reading by Address, and quotes fragments
  out of their node. An agent moving between the door and the reader would learn a second schema.

### 2.7. Serving, origin and updates

- **Two transports, one server** (AC-335):
  - **stdio**, by default, as the MCP door serves it (UGD-6, UGD-6), for a client that launches the reader;
  - **Streamable HTTP** with `--listen <host>:<port>`, `127.0.0.1` by default: one endpoint, `/mcp`; each `POST`
    carries one JSON-RPC message and is answered by one `application/json` body, never a stream; a notification is
    answered `202` with no body; `GET` and `DELETE` are answered `405`. It is stateless: no `Mcp-Session-Id` is
    issued or read, and every request stands alone, at revision `2026-07-28` and at the handshake revisions the door
    serves. A request bearing an `Origin` header that `--allow-origin` does not list is refused `403`; a body over
    1 MiB is refused `413`. It answers reads only, from memory, with no rate limit.
  - **Authentication is a proxy's** (RUL-157): the reader checks no credential. A view meant for one audience is
    served behind a proxy that admits that audience, or not served. One file per view and one reader per file is
    the access control of distribution: a reader serves only what its file holds.
  - The reader's listener serves a file, never an engine: the MCP door stays stdio only (ADR-12.2).
- **`--kb` takes a path or an `https` URL** (RUL-157). A URL is fetched once at start, over TLS with the platform's
  certificate verification, redirects followed only to `https`, at most 256 MiB, and never written to disk; any
  failure ends the start with `E-KB-FETCH`, naming the URL and the cause, and nothing is served.
- **`--expect <sha256>` pins the file's digest**, required with a URL and optional with a path. A file whose digest
  differs is refused `E-KB-EXPECT` before any member is read, naming both digests. Every file, pinned or not, is
  then checked against its manifest (`E-KB-MEMBER`), and its `format` (`E-KB-FORMAT`).
- **Origin is cosign's** (RUL-157): the publisher's CI signs the file it built, `cosign sign-blob` on a release asset
  or `cosign sign` on an OCI artifact, and a consumer verifies the signature before pinning the digest. The reader
  verifies no signature; it holds the digest the consumer verified.
- **Updates.** A Knowledge base file is a snapshot at one commit. "Latest" is a release or an OCI tag the
  publisher's CI moves at each export; a reader serves the file it loaded at start until it is restarted on the new
  one, with the new digest. The stamp's commit, in every answer, tells a consumer which commit it reads.
  *Amended* on 2026-12-13 (decided, not built): **no serving and no authentication in this stage.** The file is what
  moves: a plain zip, handed to an agent, read with `unzip` or a file reader, or by the stdio reader as an exact door.
  - **Not in this stage**: the Streamable HTTP transport and `--listen`, `--allow-origin`, `--kb` by URL and
    `--expect` with a URL, any credential or proxy flag, the plugin's remote server (section 2.8), and the deploy
    recipe. The text above that describes them stays as the direction of a later stage, decided then.
  - Nothing refreshes a file. The publisher's CI exports, signs and publishes a new file as an artifact, from a
    workflow template the package ships with its User guide. The template exports the citing repository first, reads
    `stamp.scopes.<scope>.tip`, and exports the cited one at that commit, so a merge of the two binds at the exact
    commit.
  - **Origin is an SSH signature with a key the consumer pins**, not cosign: the publisher runs `ssh-keygen -Y sign -n
    tessr-kb -f <key>` on `<view>.kb.manifest.json`, the bytes of the file's `manifest.json`, which the export writes
    beside the file, and publishes the `.sig` with it. The signature covers the content identity, so it survives a
    rebuild of the zip and a merge. No public transparency log is written: keyless signing would publish the
    repository's and the workflow's names, which a private source must not. Only Ed25519 keys are read, and the
    package verifies with the standard library alone (ADR-draft-fb6a21-1, section 2.2).
  - **`--not-before <date>`** on the stdio reader refuses a file whose `committed`, or any part's, is older than the
    date, `E-KB-STALE`, naming both. A signature proves who built a file, not that it is the newest. The date is
    compared with the file's, never with a clock.

### 2.8. The command line, and the consumer's plugin

Three words, in ADR-26's manner, `--json` on each:

```
usage: tessr-kb <command> [<arguments>]

Write one view of a Tessera Knowledge base at a commit, and serve it to agents
over MCP, with no git and no engine.

  export     write one view's knowledge base file at a commit, or --plan it
  verify     check a knowledge base file: its digest and its members
  mcp        serve one knowledge base file over MCP, on stdio or HTTP
```

- `tessr-kb export <view> [--policy <file>] [--tree <rev>] [--out <file>] [--plan] [--plugin <dir>]`: `--tree`
  defaults to `default`, read as the clone last fetched it (it never fetches: `tessr system fetch` before an export
  in CI); `--out` to `<view>.kb.zip`. `--plan` is section 2.5's. An export prints its record, in text and with
  `--json` as one object: `{"file", "sha256", "identity", "commit", "configuration", "ledger_digest",
  "tessera_version", "exporter_version", "view", "policy_sha256", "counts"}`, `policy_sha256` the SHA-256 of the
  policy file's bytes, which the file itself does not hold.
  *Amended* on 2026-12-13 (decided, not built): **an export is refused wherever a commit would be.** When the graph's
  `verdict.exit` is not 0, nothing is written: the export exits 1, `E-KB-CHECK`, naming the tree and the number of
  findings, its `next:` `tessr check --tree <commit>`. `--tree` names a commit: `worktree` and `staged` are refused
  `E-KB-TREE`, since a file's stamp names a commit, and `--plan`, which writes nothing, reads every tree. A repository
  with no fingerprint is refused `E-KB-IDENTITY`, its `next:` `tessr system identity`. A scope `open` names whose `tip`
  is `null` is refused `E-KB-SCOPE`, its `next:` `tessr system fetch`: an access failure is never an error to a fetch
  (ADR-33.2.3), so a CI job that cannot read the foreign repository would publish, green, a file whose foreign
  citations can never bind; a view that does not need them takes the scope out of `open`. The printed record also
  holds `committed` and `identity`. The export also writes `<out>` with `.manifest.json` in place of `.zip`, the bytes
  of the file's `manifest.json`, for the publisher to sign (section 2.7). `--plan` lists the links to files that are no Entry's document as a
  group of their own, "targets that are no Entry": a file carries Entries' documents alone, so a measurement's
  results beside its Entry are not in it.
  **A foreign break stops publication unless the view allows it, and then the file marks it.** The judgement is the
  full `check` of the exported tree, foreign verdicts included. A view declares `foreign_broken`, `"block"` by default
  or `"mark"`. Under `"block"`, a foreign Citation `check` refuses refuses the export like any finding: a rename in a
  cited repository stops this one's publication until its text is fixed, the last published file still standing with
  its date, and two repositories that cite each other can each stop the other. Under `"mark"`, those findings alone
  do not refuse: each such Citation's bytes stay as written, its line of `citations.jsonl` keeps `verdict` `refused`
  and its `code` whatever `dangling` does to its target, and `README.md` lists it as broken at export. A finding of any
  other kind refuses under both.
  Two more words: `merge` writes a merged file (ADR-draft-fb6a21-1), and `text` prints a file's single-file form
  (section 2.3).
- *Amended* on 2026-12-13: `--plugin` is not in this stage, since its one server is the remote one of section 2.7.
- **`--plugin <dir>`** writes, for a view that declares `url`, a plugin marketplace a consumer adds in claude.ai,
  Cowork or Claude Code, and gets the view in one step (AC-336):
  - `.claude-plugin/marketplace.json`, naming one plugin, `<project>-<view>`;
  - `<project>-<view>/.claude-plugin/plugin.json`: its name, a description, `license` `MIT-0`, a `version` that is
    the first 12 hexadecimal digits of the SHA-256 of the plugin's other files, and one `mcpServers` entry,
    `{"type": "http", "url": <the view's url>}`;
  - `<project>-<view>/skills/<project>-<view>/SKILL.md`: the pointer-first habit of section 2.6, as numbered steps,
    and the registries the view shows, by key, prefix and title;
  - `<project>-<view>/README.md`: what the plugin reads, and that its server needs no key.

  No `bin/`, no hook, no language server and no stdio server: chat ignores them, and a plugin that needs none of
  them installs everywhere. Its bytes are a function of the view's declaration and the registries it shows, never
  of the commit, so a new export changes the plugin only when the view's shape changes. Both manifests pass `claude
  plugin validate --strict` (a prototype of this layout passed at Claude Code 2.1.325, 2026-11-16). The plugin
  directory's own profile, an icon, a privacy policy URL and an install line, is not a goal: the plugin is added
  from the publisher's marketplace.
- `tessr-kb verify <file> [--expect <sha256>]` prints the file's digest and its content identity, and refuses as
  `mcp` does.
- `tessr-kb mcp --kb <file or URL> [--expect <sha256>] [--listen <host>:<port>] [--allow-origin <origin>]…
  [--max-results <n>] [--max-bytes <n>]`.

### 2.9. What a view still tells

The exporter judges citations and links, never prose, and keeps the same Address everywhere (RUL-147.2.2). A view
therefore still tells:

- **a withheld Entry's title or name written as words** in shown text, and a declared name withheld, which stays a
  word of the text that writes it;
- **the gaps between shown numbers**: `ADR-12` and `ADR-14` shown say `ADR-13` exists, though the reader answers
  `ADR-13` as never allocated;
- **sizes**: a shown node's `lines` and `bytes` in its source file give the size of what stands between it and the
  next shown node of the same file;
- **an external URL** to a private file, which no policy judges;
- **the repositories it cites**: an open Citation writes its scope and the Address it cites there, and the stamp
  names the tip each such scope was judged at, a commit id and a Ledger digest of that repository (ADR-33.2.8);
- **that something was withheld**, wherever `[withheld]` stands, and anywhere in the file by the stamp's
  `withholds` (decided on 2026-12-13, not built);
- **how many citers outside every Entry's document** each shown node has, a count with no path or line (decided on
  2026-12-13, not built);
- **what a shown Registry declares** (RUL-198; decided, not built): the names of its fields, the values of its
  enums and the titles of its sections, which the file carries for `find` whatever entries the view withholds. A
  `cites` list keeps only the keys of registries the view shows.

The User guide's chapter on the exporter states these limits beside `redact`, so that no publisher reads the policy
as more than it is.

*Amended* on 2026-12-13 (decided, not built):
- The first item reads: a withheld Entry's title written as words, and a declared name written as no Citation, in
  another case, in shown text. A declared name written as a Citation meets `dangling` (section 2.5).
- The sizes item holds only for a root with no cut: a root that holds one serves no source coordinates (section 2.5).
- Three items are added:
  - **which repository it is**: the fingerprint tells two files of one repository from files of others, so two views
    of one private repository published apart can be matched; and the date of its commit;
  - **a digest of each node an open Citation cites** in another repository, `cited`, which confirms a guessed text of
    that repository: a short row is guessed in few tries. A view opens a scope on purpose (section 2.4);
  - **which registries it shows**, by the Ledger digest of their heads.
- The package has a User guide of its own, in its own folder, `tessr-kb/docs/guide/`, apart from Tessera's User guide
  and its guide in depth. It states these limits beside `redact`, and that read-only import serves agents, not
  authors: a repository cites another through a git URL (ADR-33.2.3), so a source received only as a file cannot be
  cited. It is a Registry of its own, whose key and prefix its first chapter declares. The writing policies of the third floor can state which Registry may cite which (RUL-155.6).

### 2.10. What it is not, and what is not now

- **Not a hosted service.** It writes a file, and ships a server the publisher runs. No one operates it for them.
- **Not a sync.** A newer commit is a new export. Nothing flows back into the repository, and the reader never
  writes.
- **Not a storage abstraction**, which RUL-147.5 dropped: git stays the only storage, and the file is read-only
  output.
- **Not a search engine**, and not a second engine: it searches no whole text and judges nothing of the repository.
  Not a renderer: it serves text, as the door does.
  *Amended* on 2026-12-06 (RUL-198; decided, not built): this item said that it ranks nothing. `find` ranks
  the passages a word query keeps, by the passage score (ADR-35.2.3), which AC-502 pins.
- **Not now: a plugin for any agent but Claude's** (RUL-157). The plugin of section 2.8 targets claude.ai, Cowork and
  Claude Code. Another vendor's agent, Codex among them, adds the view's reader as a standard remote MCP server at the
  view's `url`, and finds the pointer-first habit in the descriptions of `hint` and `lookup`.

## 3. Why

- **The `tessr` command, not the HTTP protocol.** A raw client must start an engine, which only `tessr` can, prove
  the key and echo the engine's build digest, which turns the build handshake into a formality. The command does
  the three, and its `--json` answer is the engine's answer unchanged (UG-19.4). An export makes one call, so a
  process start is no cost.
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
- **Pointers, never answers**, the Prompt hint's principle (ADR-22), carried to a reader with no files: `hint`
  and `lookup` find, `brief` reads. The tool descriptions carry the habit to every MCP client; the skill carries it
  where hooks and local servers do not run.
- **A scope and open citations in the file, since a merge reads files** (RUL-197, point 1). A merge can
  widen no view: it reads files, and the bytes a view withholds are not in them. Each file's text stays provable
  against its publisher's, since an open Citation is closed on its line and no byte of the text is rewritten.
- **HTTP from the first reader**: a consumer in claude.ai chat reaches only a remote server at a URL. Stateless and
  read-only, it is the easy case of the protocol, and a proxy brings the authentication a publisher already runs.

## 4. Consequences

- **The next step is many Knowledge bases** (RUL-161): one agent reads the Knowledge base each team publishes,
  read where the code is, wherever the documents live, and none is generated and thrown away. It is built after this
  record ships one Knowledge base (RUL-161.4).
- **A Knowledge base of several repositories is a merge of files** (RUL-197, points 1 and 3), each
  exported by its own repository under its own view policy: it is how the Knowledge bases of RUL-161 are read as
  one. The merge has a decision record of its own, which is not written. What this record owes it is the format: a
  file that names its scope, and keeps each open Citation with its scope and the verdict of its export. The merge
  judges those citations again, by the three verdicts of ADR-33.2.4, against the files it is given.
  *Amended* on 2026-12-13: the merge's record is ADR-draft-fb6a21-1. It binds a foreign Citation by the cited
  repository's fingerprint and judges it by the cited commit or the cited node's digest.
- **The floor's acceptance is three use cases** (RUL-197, point 4). This record's contract covers the
  first, one file read by an agent that has no repository. The second needs the merge's record, and the third the
  merge and the recipe of a deployment.
- **Tessera gains one endpoint and one plumbing command**, `POST /v1/graph` and `tessr system graph`, whose answer
  becomes a contract: a change of a field's meaning raises `format`, and the exporter refuses a number it does not
  read, `E-KB-GRAPH`, naming the `tessr-kb` that reads it; a `tessr` without `system graph` is refused the same way.
- **The reader re-implements four specifications, and the contract suite holds them to the engine**: the bounds of
  UG-6.4, the MCP framing of UGD-6 and UGD-6 on two transports, the Citation grammar and name matching that
  `hint` serves (ADR-22.2, ADR-23.2.3), and the pinned slug (UG-8.2). Each MCP revision lands twice, once in the
  door and once in the reader.
  *Amended* on 2026-12-06 (RUL-198; decided, not built): a fifth, `find` as ADR-36 states it,
  its pattern matcher included.
- **Some answers differ from the engine's by design**: the projection of section 2.6, and `resolve`'s `lines` and
  `bytes`, which name the source file while the text a view serves may be shorter by what it withholds.
- **Scale.** A file is read whole: the graph answer and the reader hold the Knowledge base in memory. For this
  repository on 2026-12-04 (WSL2, 8 CPUs, Python 3.12.3, zlib 1.3), at format 2: a graph answer of 14 145 327 bytes
  for 4 478 nodes and 16 291 citations; a file of 2 061 832 bytes for a view that shows everything, built in about
  360 ms; a fresh process that loads it in 168 to 180 ms and holds 87 MB resident. Format 3 drops the case variants:
  at commit `dde39b5dde1a`, the answer is 9 957 110 bytes against format 2's 14 427 921 (31 % less), for the same
  4 633 nodes and 16 570 citations, in 4.90 to 5.42 s and 110 MB resident against 7.40 to 7.96 s and 149 MB (3 runs
  each, warm, 2026-12-05). A repository a hundred times larger needs another format number.
- **The package has its own version and release**, apart from Tessera's; the stamp names the Tessera version that
  answered the graph.

## 5. Alternatives rejected

- **Importing `tessr`.** The coupling RUL-155.2 forbids: every internal refactor would break the exporter, and the
  exporter's tests would need Tessera's.
- **Speaking HTTP to the engine directly**, as the Claude Code mod does. The mod ships with Tessera and moves with
  its build; a separate package would echo a build it does not share, and could not start an engine.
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
- **An import guard** (import-linter, or a syntax-tree scan of imports): running the suites where `tessr`, or the
  exporter, is absent proves the boundary by construction.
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
- **A plugin with a hook or a stdio server for consumers**: chat ignores both.
- **The MCP `instructions` field as the carrier of the habit**: not every client is confirmed to read it.

## 6. Acceptance criteria

- AC-323 — tessr system graph answers a tree's Knowledge graph in one read: every node with its text and sections, every Citation and link with its place, every name and move
- AC-324 — The exporter starts no process but the tessr command, its suites pass where tessr is not installed, and the reader's pass from the reader's files alone
- AC-325 — A change confined to the exporter's directory runs the exporter's suites and none of Tessera's, and a change to Tessera's source runs both
- AC-326 — Equal inputs give a Knowledge base file of equal content identity, and of equal bytes on one deflate implementation
- AC-327 — A Knowledge base file is read with unzip and a JSON parser alone, and verify proves its digest and every member
- AC-328 — A view shows only what it selects: deny by default, an exclusion over an inclusion, a withheld section replaced by one marker line
- AC-329 — A Citation or a link that leaves a view is blocked, removed, allowed or redacted as the view declares, and blocked when it declares nothing
- AC-330 — Under redact, no byte of a Knowledge base file names an Address or a title its view withholds, beyond prose, nor holds a digest of the policy file
- AC-331 — export --plan lists every Citation that leaves a view, grouped by the Registry of its target, and an export prints its record
- AC-332 — The reader answers an Address its view withholds with the same bytes as an Address never allocated
- AC-333 — Over a view that shows everything, the reader answers every Address of every shared tool as the engine does, after the stated projection
- AC-334 — The reader's hint and lookup answer addresses and titles, never a node's text, within their caps
- AC-335 — The reader serves stateless Streamable HTTP, and loads a file from an https URL only at the digest it is told to expect
- AC-336 — export --plugin writes a plugin of a skill and one remote MCP server, which Claude Code's strict validation passes
- AC-337 — The reader serves eight read tools, the door's six by the same names, inputs and shapes, each answer stamped with its Knowledge base; hint and lookup carry the pointer-first habit
- AC-draft-fb6a21-2 — An export is refused wherever a commit would be, reads a commit and never a clock, and stamps the commit's own date
- AC-draft-fb6a21-3 — A file names its repository by a declared URL and a fingerprint no copy shares, read the same from a shallow checkout
- AC-draft-fb6a21-4 — What a view withholds changes no byte of its file, and a residue of it refuses the export
- AC-draft-fb6a21-5 — A reader refuses a file that requires what it does not understand, and an exporter writes no key it does not know
- AC-draft-fb6a21-14 — A file carries its own reading instructions and index, so an agent with no tool but a file reader answers from it as the reader does
- AC-draft-fb6a21-15 — A reader checks the whole container and each size before it inflates, refuses a file older than it is told to accept, and find refuses a query over its work budget
