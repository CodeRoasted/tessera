# ADR-33 — Scopes: one Knowledge base across repositories, each repository judging its own citations

## 1. Context

RUL-171 rules that a Knowledge base is not bounded by one repository: every Address belongs to a scope, a foreign
Address `<scope>::<address>` names another repository's Entry, each Ledger allocates only for its own repository,
and a repository judges its own citations of foreign addresses (verified, refused or unverified) and never the
foreign repository's documents. A foreign scope is reached through the shared configuration; a local setting, never
committed, may name a clone already present so that editors and plugins open its files. Its first user is Tessera
itself: the measurements, audits and baselines leave the public repository, scope `tessera`, for a private one, scope
`tessera-private`, which cites the public half; the public half declares no scope to cite.

What the engine does today, on 2026-11-18:

- **A Citation** is `(?<![A-Za-z0-9_-]) PREFIX "-" n ( "." segment )*` (UG-8.1). `:` is not in the lookbehind, so
  `logcraft::ADR-10` is read today as a Citation of this repository's `ADR-10`.
- **The Ledgers** are fetched from the remote into `refs/tessera/fetched/<remote>/*` by `tessr sync` and `tessr system
  fetch`, and lazily once by a command-line `check`, `brief` or `resolve` whose first judgement names the refresh
  (UG-1.2), the commit hook's among them as ADR-26.2.8 says; the doors never fetch.
- **The clone's shallow file keys the history records.** Their key holds the digest of the clone's object view, which
  copies `$GIT_DIR/shallow` (ADR-29.2.5): a depth-limited fetch into the clone's own object store rewrites that file,
  and every history record is computed again.
- **Tessera's public files cite the private half 281 times**, 85 distinct addresses of MEAS, AUD and BASE, counted
  from each Entry's citers on 2026-11-18: 93 in the User guide, 73 in ADRs, 31 in rulings, 14 in tasks, 1 in the
  Lexicon, 1 in the README, 1 in an editor README, and 67 in code comments (`src/` 17, `tests/` 32, `tools/` 16,
  `.github/` 2). No criterion cites one. The list, each citation with its treatment, is the working material of the
  split's slice.

## 2. Decision

Decided (RUL-171): the contract of the scopes build, built on 2026-11-19 and 2026-11-20 but for what this section
marks decided, not built where it stands: section 2.2's foreign Address written without a separator or with a
space; section 2.3's scope declared as not judged, with section 2.1's leave to declare one with no scope of its
own; section 2.9's grey token for a foreign Citation of a retired Entry and its `<scope>::` completion in the
language server; and section 2.10's conveniences that may follow and its citations of the public half once the
public repository exists.

### 2.1. A scope, and how it is named

- **Every repository has one scope**, a name of `[a-z0-9]` and inner `-`, 1 to 64 characters. It is
  `project.scope` in `.tessera/registries.toml`, read from the Desired state as every key is.
- **`tessr init` writes it**, derived from the remote's URL, never from the folder: the URL's last path segment,
  `.git` dropped, lowercased, each run of other characters made one `-`, `-` trimmed. A clone of
  `git@github.com:CodeRoasted/tessr.git` gets `scope = "tessr"`, whatever its folder is called. On a terminal, `init`
  proposes it as every drafted line (RUL-164); with no remote, it writes none.
- **A repository with no scope** cites no foreign scope and is cited by none: a foreign token there is refused
  `E-CITE-SCOPE`, whose `next:` is to declare `project.scope` before the scope's `url` (section 2.3). It may still
  declare a scope as not judged, which names a numbering and cites nothing, with no scope of its own (section 2.3;
  *amended* on 2026-12-09, decided, not built).
- **Declared, it never follows a rename**: a repository renamed on its host keeps its scope, so no Address changes.

### 2.2. The grammar: a foreign Address, and no local reading of it

- **A foreign Citation** is a maximal match of

  ```
  (?<![A-Za-z0-9_-]) SCOPE "::" PREFIX "-" n ( "." segment )*
  ```

  `SCOPE` the scope grammar of section 2.1, `PREFIX` any `[A-Z][A-Z0-9]{0,7}`, the prefix grammar of the
  configuration, `n` and `segment` as UG-8.1 and UG-8.2 define them. It is read in the same places as a Citation:
  outside markdown code, a markdown link's destination included, a non-markdown file read whole. After a scope
  declared `judged = false` the same text is that scope's token, which cites nothing (section 2.3), and no foreign
  Citation.
  - *Amended* on 2026-12-09 (RUL-203; decided, not built): **written without a separator, a foreign
    Address is read only after a scope declared with its `url`.** `<scope>::`, a prefix of the grammar that ends in
    a letter, and digits, with the segments of any Citation, is a foreign Citation where `[scopes.<scope>]` declares
    its `url`: `ercs::ERC20`. Its trailing digits are its number. After a scope declared `judged = false` it is that
    scope's token (section 2.3): no Citation, no notice and no fetch. After any other word it is no token, and never
    `E-CITE-SCOPE`. After this repository's own scope it is read as a local token is, in the forms the local
    Registry reads (ADR-7.2).
    - **Judged by the scope's configuration** (section 2.4). It is verified where the Registry of that prefix reads
      ids without a dash and holds the number at the digits written. It is refused `E-CITE-UNKNOWN`, with its scope,
      where the prefix is declared and the token is not one that Registry reads, its `next:` naming the Address as
      that scope writes it where the number resolves. A scope declared with its `url` and never yet fetched leaves
      it unverified.
    - **What breaks if this is wrong.** Read after any word of the scope grammar, source text read whole fills with
      foreign tokens of scopes nobody declared: on the pinned clone of rust-lang/rust (2026-12-09), 473 paths such
      as `types::I64` and `crate::E1` would each be `E-CITE-SCOPE`. Never read, `ercs::ERC20`, written by an
      author who named the scope, cites nothing and no reader says so. Read after any scope that has a table,
      `adrs::ADR012` after `[scopes.adrs] judged = false` is an unverified foreign Citation: a notice in every run,
      and a lazy fetch of a scope that has no URL.
  - *Amended* on 2026-12-10 (RUL-210; decided, not built): **written with a space, a foreign Address is
    read after a declared Scope as one written without a separator is.** `<scope>::`, a prefix of the grammar, one
    space and digits, with the segments of any Citation: `lib::ADR 29`. After a Scope declared with its `url` it is
    a foreign Citation, verified where the Registry of that prefix declares `cite_separator = "space"` and holds the
    number, and refused `E-CITE-UNKNOWN`, with its Scope, where the prefix is declared and the Registry does not read
    the space, its `next:` naming the Address as that Scope writes it where the number resolves. After a Scope
    declared `judged = false` it is that Scope's token: `ietf::RFC 2119` cites nothing, makes no edge, is kept as
    written, and its line is read for the rest. After any other word it is no token, and never `E-CITE-SCOPE`.
    After this repository's own Scope it is read as a local token is, where the local Registry declares `"space"`.
    - **What breaks if this is wrong.** The Scope declared as not judged is the remedy ADR-7.2 names for an id of
      another numbering written with a space, and rust-lang/rfcs writes the IETF's `RFC 2119` so: not read after
      `ietf::`, its writer has only the directive, which takes the whole line out. Read after any word, source text
      read whole would make tokens of a Scope nobody declared, as the form without a separator would.
- **A local Citation gains one condition**: `(?<!::)`. An id written right after `::` is never this repository's
  Citation. That is the only change to UG-8.1's grammar, and it is what makes `logcraft::ADR-10` never also a
  Citation of the local `ADR-10`.
- **This repository's own scope, written**, is a local Citation: `tessr::ADR-10` in Tessera's repository cites
  `ADR-10` and is judged as a local Citation, so a text copied between repositories keeps its meaning. So is a padded
  id or a Provisional id after it: it gets the finding the bare id gets, located at the id.
- **One span.** A foreign token is one unit for every reader of text: the name matcher (ADR-23.2.3) matches no
  declared name inside it, the scope word included (a scope may be spelled as a declared lowercase name), and no
  local Citation starts inside it. A foreign scope's declared names are never matched bare (RUL-173.1): a foreign
  name is cited `<scope>::<name>`, one span too, and its number is refused (section 2.11).
- **What it does not touch.**
  - The label grammar (ADR-4.2): a label is of shape `number`, `section` or `code`, none of which holds `:`, so no
    segment ever holds `::`. A heading label written with a `: ` separator is read in headings, never in a Citation.
  - Backticks: a foreign token in markdown code cites nothing, as a local one.
  - A zero-padded or former-prefix lookalike is a local notion; a foreign token is judged against the foreign
    scope's own configuration (section 2.4).
- **What breaks if this is wrong.** Without `(?<!::)`, every foreign Citation of `ADR-10` is also a local one: a
  repository whose own `ADR-10` exists passes a citation its author meant for another repository, and one whose
  `ADR-10` does not exist is refused for a citation that is right.

### 2.3. Reaching a foreign scope

- **Declared in the configuration**, shared by the team: `[scopes.<scope>] url = "<git URL>"`, one table per
  scope this repository may cite. A token of a scope no table declares, other than the repository's own, is refused
  `E-CITE-SCOPE`, `next:` naming the table to add.
  - **The URL's forms** (*amended* on 2026-12-13, built): `https://…`; `ssh://…`, and git's short form
    `[<user>@]<host>:<path>`, with no `/` before its first `:`, each with a host that does not begin with `-`; an
    absolute local path, `/…`, and on Windows `<drive>:\…`, `<drive>:/…` or `\\<server>\…`; and `file://` followed
    by an absolute path. The value holds no control character and does not begin with `-`. Any other value is refused
    `E-CONFIG-SCHEMA` at `scopes.<scope>.url`, `expected` `an https or ssh URL, or an absolute local path`, `found`
    the value as a JSON string: `http://` and `git://` among them, an address `<transport>::…`, and a relative path.
    The scope's fetch writes `--end-of-options` before the URL (ADR-29.2.4). The forms hold for every schema that
    admits `[scopes]`, with no bump.
  - **Why these forms.** The URL is written in a commit, and the lazy fetch runs it without the user typing it. Over
    plain http or the git protocol, the network can rewrite the foreign Ledgers a check judges by; an address
    `<transport>::` starts a remote helper the commit chooses; and a relative path is read from the scope's store,
    `$GIT_DIR/tessera/scopes/<scope>.git`, where git runs, never from the clone's root, so it never named what its
    writer meant.
  - **What breaks if this is wrong.** A scope served only over plain http or the git protocol must move to https or
    ssh before a clone can fetch it, and a configuration that declares one is refused until it does.
- **A schema of its own.** No schema before it admits `project.scope` or `[scopes]`, so both arrive with the next
  free schema number when the build that reads them lands, its bump alone (ADR-1.2): 13, after the horizon's 12 and
  before debt's 14, in the order the builds land. A build that lands before it takes that number, and this one the
  next.
- **Fetched into a store of its own**, a bare repository per scope at `$GIT_DIR/tessera/scopes/<scope>.git`, never
  into the clone's object store:
  - the foreign default branch's tip, at depth 1, as `refs/tessera/tip`;
  - the foreign Ledgers whole, as Ledgers are fetched today (`refs/tessera/alloc/*`, the reset and floor refs), since
    a Ledger is a short chain and its retirements, releases and successors are read from it.

  The store is shallow by itself; the clone's `$GIT_DIR/shallow` never changes, so no history record of the clone is
  computed again. Deleting the store loses nothing a fetch does not bring back, but the previous tip (below).
- **When it fetches: when the Ledgers are fetched.** `tessr sync` and `tessr system fetch` fetch every declared
  scope after the remote's Ledgers; a command-line `check`, `brief` or `resolve` fetches once lazily when its first
  judgement holds a foreign Citation unverified because its scope was never fetched, or refused at a fetched
  coordinate (the Address may be newer than the fetch), then judges again (UG-1.2). The commit hook fetches only where
  ADR-26.2.8 says; the doors and `--fetched` never fetch. The language server follows a store that a fetch made
  elsewhere moved: its open buffers are judged again (ADR-25.2.6.1). CI runs `tessr system fetch` first, as it does for
  the Ledgers.
- **A scope declared as not judged is never fetched, and its tokens cite nothing** (*amended* on 2026-12-09,
  RUL-202; decided, not built). It is how a text names an id of a numbering Tessera does not read, another
  tool's or another project's: `adrs::ADR012`.
  - **Declared explicitly.** A scope's table holds exactly one of `url = "<git URL>"` and `judged = false`. A table
    with neither is refused `E-CONFIG-SCHEMA`, as a missing key is, one with both `E-CONFIG-SEMANTIC` (rule S20 of
    the rules across keys, after ADR-4.2's S16 to S19), and `judged = true` `E-CONFIG-SCHEMA`: the key states one
    thing, and a scope is never unjudged because a key is missing. The split is the configuration's own: the schema
    refuses a table that lacks what its kind requires and a value it does not admit, and a relation between two
    keys it admits is a semantic rule, as S5 refuses `file_name` beside a file storage. The key is admitted as
    ADR-1.2 admits any, and the table is read from the Desired state as every `[scopes]` table is, so a branch
    that declares one is judged without it until it lands.
  - **The token.** After a scope declared so, a token is a maximal match of the scope, `::` and one word, under
    the left boundary of section 2.2: letters, digits and `_`, with single inner `-` and `.`, so `adrs::ADR012`,
    `jira::PROJ-123`, `flake8::E402` and `cve::CVE-2024-1234` are each one token, and a final `.` is punctuation.
    It is read where a foreign Citation is read (section 2.2), and markdown code holds none.
  - **One span, and nothing else.** No local Citation, no lookalike and no declared name is read inside it, the
    scope word included (section 2.2). It has no verdict, of the three of section 2.4 or any other, and no
    notice. It is no Citation and no edge: the Citation table does not hold it, and `brief`, `citers`, `cites`, the
    graph answer and the Knowledge base list nothing for it. No rewriter changes it.
  - **Never fetched.** The scope has no store, `tessr sync` and `tessr system fetch` do nothing for it, and no
    command waits on it.
  - **Counted.** `check` prints one line per such scope a file it reads writes a token of, beside the history
    line, `not judged: <n> tokens of scope <scope> (tessr check --json lists them)`, and the stamp's line for
    the scope is `scope <scope> not judged`. `--json` lists each token under `unjudged`, with its `location`,
    `scope` and `token`, as it lists an unverified one, and the scope's item of `scopes` holds `"judged": false`.
  - **As an argument**, `tessr brief adrs::ADR012` and `tessr resolve adrs::ADR012` are refused
    `E-SCOPE-UNJUDGED`, as are the MCP door's `brief` and `resolve`: Tessera holds nothing of the scope. Its
    `next:` is `to have adrs read, give [scopes.adrs] its url in place of judged = false`.
  - **The editor** shows the scope word as a namespace and nothing for the id (ADR-25.2.5).
  - **`E-CITE-SCOPE` names the route**, in each of its two `next:` lines, and both offer `judged = false`:
    - where the repository declares `project.scope`: `to cite <scope>, declare it in .tessera/registries.toml:
      [scopes.<scope>] with its url, or with judged = false for a numbering Tessera does not read; else correct the
      scope`;
    - where it declares none: `for a numbering Tessera does not read, declare [scopes.<scope>] with judged = false in
      .tessera/registries.toml; to cite <scope>, declare this repository's scope as project.scope there, then
      [scopes.<scope>] with its url; else correct the scope`. The unjudged table comes first there: a repository
      with no scope of its own meets `E-CITE-SCOPE` mostly for another tool's numbering, `jira::PROJ-123`.
  - **With a directive** (ADR-7.2): on a line a directive names, a token of such a scope is not read and not
    counted, and it is nothing the directive takes out.
  - **When the scope gains its `url`**, in place of `judged = false`, every token written after it is a foreign
    token as section 2.2 reads it, judged from the next fetch.
  - **No scope of its own is needed.** A repository with no `project.scope` declares `[scopes.<scope>]` with
    `judged = false` as any repository does, and its tokens are read the same way; only a scope declared with its
    `url` asks for `project.scope` first (section 2.1). **What breaks if this is wrong:** a repository of one, such
    as adr/madr or rust-lang/rust, the reader this kind of scope is for, would declare a scope of its own that no
    repository cites, only to name another tool's numbering, and its `E-CITE-SCOPE` would offer a `url` it has no
    use for.
  - **How it divides the work with the directive.** An identifier named like an id cannot take a scope: where a
    Registry of prefix `NOTE` is read without a dash, `NOTE3` in code is a Citation, and `const adrs::NOTE3` is no
    program. It is renamed, or its line takes a directive. An id of another numbering written in
    prose takes the scope: the token says what it is, and the rest of its line stays read, where a directive
    takes the whole line out and says nothing of why.
  - **What breaks if this is wrong.**
    - *Unjudged by omission*, a table with no `url`: a scope whose `url` line was lost in an edit passes every
      Citation of it, unjudged, with no finding.
    - *Unjudged when undeclared.* A declared scope mistyped, `pubb::ADR-3`, and a scope whose table was never
      added would pass in silence: `E-CITE-SCOPE` is what tells them from another numbering.
    - *As an edge.* Every brief of a citing document would list a node no command can open.
    - *Declared by the branch that needs it.* A branch would silence its own `E-CITE-SCOPE`: the table waits for
      the default branch, as every key that loosens judging does (ADR-1.2).
    - **Accepted.** Nothing judges an id after such a scope: a wrong one is never caught. An Address of a judged
      scope that does not resolve can be written after an unjudged scope instead, and passes: the count and the
      change show it. A scope mistyped before an id with no dash is no token, since `a::b` is ordinary code in a
      text read whole, and nothing reports it; before a dashed id it is `E-CITE-SCOPE`. Of 494 tokens without a
      separator checked by hand on 2026-12-09 in six repositories, 4 are an id of another numbering, all in
      Tessera's own two repositories: the form answers few tokens, and its cost is one table per numbering.
- **An access failure is never an error.** A scope that cannot be fetched (no network, no right, a URL gone) leaves
  its last fetched coordinate in place, or none; its citations are judged against what is there, unverified when
  nothing is. `check` prints one notice per scope that failed, `notice[scope]: <scope>: <n> citations unverified:
  fetching failed (<git's first line of error, credentials removed>)`, and its exit is unchanged. When an earlier
  fetch left a store, its citations are judged there, and the notice says so: `notice[scope]: <scope>: fetching
  failed (<git's first line of error, credentials removed>); judged at its last fetch, <tip, 12 hex>`.
- **A foreign tip is judged at this build's schema or at a released one** (AC-616; decided, not built). Two
  repositories upgrade Tessera at different times. A foreign tip of an older released schema is read through the reader
  of ADR-6.2, then fetched, held and judged as any other, for every door.
  - **What breaks without it.** A citing repository that upgrades first judges no Citation of that scope, not even at
    the tip its store holds. An id refused before the upgrade then passes, and `check` exits 0 with a notice.
- **A foreign tip this build cannot read is no error either.** Its schema is newer than this build's, or older and
  carried by no release. A fetch that brings such a tip keeps the store's previous tip, when this build reads it, and
  the scope's citations are judged there, with `notice[scope]: <scope>: its configuration at <tip, 12 hex> is schema
  <n>, which this build does not read; judged at its last readable fetch, <tip, 12 hex>`. With no readable tip in the
  store, they are unverified, the notice ending `; <n> citations unverified`. `tessr system fetch` and `tessr sync` say
  it too, never `fetched`: `scope <scope>: kept at <tip, 12 hex>: its configuration at <new tip, 12 hex> is schema <n>,
  which this build does not read`, without `kept at <tip, 12 hex>:` when the store holds no readable tip.
  - **The `next:` names what brings a verdict** (AC-616; decided, not built). A fetch alone brings the same
    tip again.
    - For a newer schema it is `upgrade tessr to a build that reads schema <n>; then see whether this project needs a
      schema bump too: tessr check`. The upgraded build judges this project at its own schema alone, so it refuses a
      fetch until the project's configuration moves too. `tessr check` names that bump, and then fetches the
      scope itself. No step sends the user back to the older build.
    - For an older one no release carried it is `move <scope>'s configuration to schema <this build's> in its own
      repository, then fetch it: tessr system fetch`.
    - It stands on the line below, as every `next:` does, under the notice, `E-SCOPE-UNFETCHED` (section 2.9) and the
      line of the fetch, which `tessr system fetch` and `tessr sync` print alike. In `--json`, the scope's `unread`
      holds it as `next`, beside `tip` and `schema`, so an agent reads the same instruction.
  - **A tip in the store that this build cannot read counts as none**, as when another build fetched it: the notice, the
    stamp, the line of the fetch and each refusal are those of a store with no readable tip.
  - **The record of a tip kept out holds only while this build cannot read that schema.** Once a newer `tessr` reads it,
    the first command-line `check`, `brief` or `resolve` that cites the scope fetches it, whatever its store holds. Else
    the upgrade that the `next:` asks for would leave the notice in place, saying of the build's own schema that the
    build does not read it. When that fetch fails, the record is told by no command, and the scope is read as after any
    failed fetch: over a readable tip, `check`, `brief` and `resolve` answer at that tip, with the notice `fetching
    failed (…); judged at its last fetch, <tip, 12 hex>`. With none, `check` leaves the citations unverified, and
    `brief` and `resolve` are refused `E-SCOPE-UNFETCHED`, `next: tessr system fetch`.
- **A failed fetch is not retried at once.** The lazy fetch of a command-line `check`, `brief` or `resolve` skips a
  scope whose last fetch failed less than ten minutes ago, as recorded beside its store
  (`$GIT_DIR/tessera/scopes/<scope>.failed`, its time and git's first line), and says so in the notice, `not fetched
  again until <time>`; `tessr system fetch` and `tessr sync` always try, since a person asked for them. The record is
  runtime state, never an input of a verdict: the stamp's line for the scope already names the coordinate judged.
- **What a fetch waits for.** The remote's first answer, the connection and its first byte, is awaited 5 s at most: a
  remote that does not answer within it fails the attempt. Once bytes flow, the transfer fails only when none arrives
  for 30 s. A lazy fetch, which a command-line `check`, `brief` or `resolve` makes on its way, also stops after 60 s in
  all, keeps the store as it was, and says `notice[scope]: <scope>: the fetch takes longer than a check waits: run tessr
  system fetch`; `tessr system fetch` and `tessr sync` have no total bound, since a person asked for them and a first
  fetch of a large foreign tip over a slow link must be able to finish. A bound on the whole attempt would leave such a
  scope unverified for good. A lazy fetch stopped at 60 s is recorded as a failure, so the next command-line read waits
  the ten minutes above rather than another minute.
  - **How a client waits for a fetch with no total bound**. A client waits at most the engine's
    answer bound for each operation of its socket (ADR-3.4), 90 s by default, so a fetch longer than that would end
    in `E-ENGINE-LOST`. While a request's scope fetch receives bytes, the engine sends the client an interim answer,
    `102 Processing`, at most every 10 s and only when the fetch received bytes since the last one; each resets the
    client's wait. An interim answer commits no final status, so ADR-3.4's reason against a heartbeat holds: the
    status still says, once sent, whether the request was served. It is progress, not liveness: an engine or a
    remote that hangs sends none, and the bound fires as before. The CLI client honours it on `tessr system fetch`
    and `tessr sync`; a lazy fetch, bounded at 60 s inside its request, needs none.
- **A scope's fetch is not a side effect of the serial queue**. It writes its scope's store and
  nothing else, no Ledger, no tree and no index, so it runs beside the queue, under a lock per scope that lets one
  fetch of a scope run at a time. A `mint` or a `sync` queued behind a `check` never waits for that check's lazy
  fetch; a lazy fetch that finds its scope's lock held does not wait: it judges at the store as it stands, and the
  stamp's line for the scope names that coordinate. The 60 s of a lazy fetch stays: it bounds a `check`, not the
  queue.
- **A store holds only what its refs reach.** After a fetch that moved a store's refs, the objects no ref of the store
  reaches are pruned, `git gc --prune=now` on that store alone (ADR-29.2.5), which holds one tree and its Ledgers. Its refs
  include the previous fetch's: before a fetch moves `refs/tessera/tip` and the foreign Ledger
  refs, it copies each to `refs/tessera/previous/`, so the pruning keeps exactly the current and the previous tip and
  Ledger heads, and a read that began before the fetch reads on. A date-based keep was rejected: git dates a dropped
  object by its pack, two fetches within its window keep a tip it should drop, and it keeps a deleted or force-moved
  foreign Ledger for as long, where one generation of refs is exact. `tessr system fetch` deletes the store of a
  scope no table declares any more. Neither changes a verdict. A deleted store loses the previous tip for good, and
  with it the sign that the scope rewrote its history, which `tessr fix` reads (section 2.6.1).
- **Cost.** One depth-1 checkout of the foreign tip's tree, compressed, plus its Ledgers, per scope; nothing of its
  history, which `tessr fix` alone reads, elsewhere (section 2.6.2). For Tessera's own split, the private repository
  holds one copy of the public repository's tip. Measured before the slice that builds it is landed: the store's size
  and the fetch's time for that pair.

### 2.4. The coordinate, and the three verdicts

- **The coordinate is the foreign default branch's tip as last fetched**, never a pinned commit. A judgement is a
  function of the tree, the Ledger heads, the configuration, the tool's version and, now, each foreign scope's
  fetched tip and Ledger heads; the stamp names them, one line per scope cited: `scope <scope> at <tip, 12 hex>,
  ledgers <digest>`, or `scope <scope> not fetched`.
  - **The trade-off.** A moving coordinate catches a foreign rename at the next fetch, and is the one the Ledgers
    already follow; a judgement repeated after a fetch may differ, and its stamp says why. A pin repeats exactly, but
    hides every foreign break until someone moves the pin, a commit per scope per change. Repeatability is already
    the stamp's job; catching breakage early is not otherwise done.
  - **Not now: a pin per scope**, for a release branch that must judge as it judged. It is added when a user asks,
    as `[scopes.<scope>] at = "<commit>"`, with no other change.
- **The three verdicts** (RUL-171), for each foreign Citation, against the scope's fetched tip with the scope's own
  configuration at that tip, by the same resolution as a local Address (UG-8.2, UG-1.2):
  - **verified**: it resolves; the Citation passes, and its coordinate is the stamp's line for that scope;
  - **refused**: the scope was fetched and the Address does not resolve there, with the local codes and their
    scope (`E-CITE-UNKNOWN`, `E-CITE-SECTION`, `E-CITE-PENDING`, …), the location `<file>:<line>:<column>` and the
    Address written `<scope>::<address>`; a finding as any. Where this run did not fetch the scope, the `next:` offers
    the fetch first, since the Address may be newer than the store: `if <scope>::<address> was written in <scope> after
    this clone's fetch at <tip, 12 hex>: tessr system fetch; if it was not: <the correction>`. After a fetch, it is the
    correction alone;
  - **unverified**: the scope was never fetched, or not since its table was added, or its store holds no tip this build
    reads (section 2.3); a notice, never a finding, and `check --json` lists it under `unverified` with its scope.
- **What is never judged**: the foreign repository's own documents, its own citations, its section identities
  (ADR-6) and its findings. A foreign section is resolved as it stands at the tip; a move the foreign `.tessera/moves`
  records is read only to propose a fix (section 2.6). A foreign name is judged by the same three verdicts (section
  2.11).
  - *Amended* on 2026-12-09 (RUL-209): **the Scope's tip is read as the Scope's own
    judgement of its Default branch reads it.** Its Moves file's drafted retirements and relinks are applied to its
    Ledger heads, as a local judgement applies the tree's lines. Each line the Scope's own judgement refuses is
    left unapplied, and a section move is still read only to propose a fix.
    - **What breaks without it.** Between the landing of an ending and its recording, an Entry whose file left
      with its retirement is `E-CITE-PENDING` in every citing repository, with a `next:` that says its document has
      not landed. Meanwhile the Scope's own `check --tree default` of the same tip passes.
    - Its criterion is AC-538.

### 2.5. The local clone, for navigation

- **A per-clone or per-user git setting**, never committed: `git config tessera.scope.<scope>.clone <path>`, in the
  clone's `.git/config` or in the user's `~/.gitconfig`, where each member of a team names the clone where it is.
- **It serves navigation only**: the language server's definition and the Markdown preview's links open the foreign
  node's file in that clone, the path the fetched tip gives, the line found again in the clone's file by its heading
  when the two differ; with no setting, a foreign Citation has a hover card and no definition.
  *Amended* (decided on 2026-12-18; built on 2026-12-18): **with no setting, the hover card says how to open the node.** Its
  last line reads `Open in a clone of <scope>: git config tessera.scope.<scope>.clone <path>`, with the Scope
  written. A definition that answers nothing, with nothing to say why, reads as a broken editor. The hover card is
  where the user already reads the foreign node, so it names the one setting that makes definition work.
  - **Not chosen: a read-only virtual document** served by the language server from the fetched store. Every editor
    would need a provider for its URI scheme, and the document would show the text the hover card already shows. No
    other client opens a file: the MCP door, a cloud session and a knowledge folder read briefs, not editor
    locations.
  - **Find references from a foreign Address needs no setting.** It lists this repository's Citations of the
    Address, which are local lines. With the setting, it also lists the foreign node's declaration in that clone,
    as definition opens it.
- **It is opened, never judged.** Verdicts, briefs, `resolve` and the MCP door read the fetched store alone, so two
  members of a team, whatever their clones hold, judge alike. A refusal of an Address that the named clone holds
  unlanded says so in its `found`: `ADR-12 is in /home/me/logcraft's working tree, not at the fetched tip`, and its
  `next:` is `land it in logcraft, then fetch it: tessr system fetch`.

### 2.6. A foreign rename or retirement

- **At the next fetch**, a foreign Citation whose Address no longer resolves is refused in the citing repository,
  in a full `check`, its CI included. Where the foreign Ledger names a successor, the refusal's `next:` is the rewrite.
  Where the foreign `.tessera/moves` records the section's new Address, its `next:` is `tessr fix`, which writes the
  rewrite once it has proved it (section 2.6.1). It writes in the citing repository's own text only.
- **It never blocks an unrelated commit**: the commit hook judges with `--changed`, which leaves out a finding that was
  there before, in a file the commit does not change (ADR-8.2), so the owner's rename reddens the citing repository's
  CI, never its contributors' commits. A retired foreign Entry is cited as a retired local Entry is.
- **Not debt by default**: debt is a file the owner declares (RUL-168), and a foreign break is a finding the citing
  team fixes with one command. A team that cannot fix at once declares the file debt, as for any finding.

#### 2.6.1. What proves the rewrite of a section

A Citation holds an Address and no title, so it does not say which section its writer read there. A Scope that deletes
a section with no line, or lets another take its number, leaves a Moves file that speaks of the other section alone.
`tessr fix` would then write an Address that resolves, and `check` would pass a Citation of the wrong section.

A rewrite of a foreign section is written only where both hold:

- **The lines lead to one place.** Every line of the Scope's Moves file that can speak of the cited Address leads to one
  Address, which the fetched tip holds under the title the line records.
- **One section ever stood at the cited Address**, in the whole history of the Scope's fetched tip.

**What is read.** Every commit the tip reaches, through every parent, whose configuration declares the cited prefix or a
former prefix of its Registry. A configuration that does not parse declares none. A Citation is written from what a tip
held, and after a merge made by `git pull` a former tip is no first parent. In each commit the Entry's document is read,
whatever id its heading states, at the path the tip gives, at every path the Scope's Ledger, in each history that a
reset joined, or a `relink` line of any version of its Moves file recorded for it, under each folder that a
configuration of the history declared for the prefix, and at each path that an exact move links to one of those. From a
parent to its commit, each path gone and each path come with the same contents are an exact move. A `relink` line that a
later commit reverted or deleted still says where the document stood. The other lines of the Moves file, and the Ledger,
are those of the fetched tip.

In a File registry, the document is the Entry's row, found by each Row key that the tip, the Ledger or a `relink` line
recorded for it, whatever prefixes any configuration declares, never another row. A symbolic link or a submodule holds
no document: the path is empty.

A version that cannot be read is never passed over: nothing is then proved. One with a form error keeps the sections its
form still reads, though a Citation into it had no verdict (ADR-8.2), and both sections of an Address that it gives
twice, for step 2.

**When two versions are one section.** The Address is compared from each commit to each of its parents, each version of
the one with each of the other where the document stands at several paths. Versions on either side of a commit that is
not read are not compared through it. The first of these that applies decides:

1. Title and body are the same: one section.
2. The title and the body after the commit stood at another Address of the document before it: two sections, the one
   that took the number and the one that lost it.
3. A `section` line that records its body, to another Address or to `-`, takes that title and that body away from the
   Address: two sections, whatever title came after, at every commit where they stood before it.
4. The title is the same: one section, its body edited.
5. The body is the same and is not empty: one section, renamed in place.
6. A `confirm` line of the Scope's Moves file goes from the one title to the other at that Address, with the body
   before it: one section.
7. Anything else: two sections.

One section ever stood at the Address where these steps join every version that holds it, directly or through others.
Documents of the same bytes are one version, whatever their commit and their path.
Titles and bodies compare as rules R1 to R3 compare them (ADR-6.2). Equality alone decides, never a likeness (RUL-13).
A section that left the Address and came back is therefore two sections, unless its document returned to the same bytes.

**When nothing is proved.** Nor is the rewrite written where:

- one document gives the Address twice, or one file gives the Row key to two rows and one of them holds the Address;
- no line that leaves the Address names a title that the section had there, its `confirm` lines followed by
  their titles;
- a `section` line that records no body leaves the Address, and its title stood there with more than one body: the line
  does not say which one left. No command writes such a line any more (ADR-6.2);
- a commit that holds the document declares another `project.slugs` than the tip, or for its Registry another `document`
  or `rows` table, or another `kind` or `path` of `storage`, as the two files write them. In a File registry, any commit
  that holds the file counts, even without the row: another form does not tell its rows. Nothing else in a configuration
  decides which section an Address names, and no schema has changed what one of these keys means (ADR-1.2);
- a version of the document has a node whose label cannot be told: two rules match it, it names another Entry, it is one
  of two anchors, or a node with no label has its Address;
- the history cannot be read whole (section 2.6.3), or not within the time and the limits of section 2.6.2;
- the tip that the store keeps as the previous one (section 2.3) is not in that history: the Scope rewrote it.

**What it costs.** On 2026-12-23, 71,428 citations were judged over random histories of one Scope, whose four titles
collide far more than real ones do:

| Rule | Wrong rewrites | Right rewrites lost |
|---|---|---|
| the lines alone | 152 | 0 of 11,218 |
| this rule, less its step 2 | 24 | 519 (4.6 %) |
| a reader who knows each section's identity | 27 | 124 (1.1 %) |

- A new title and a new body in one commit, with no `confirm` line, lose 146 of the 519. A section that left and came
  back loses 245, and another section that did stand there 124. Step 3 loses 4.
- With half of the commits squashed into the next one, 65,033 citations give 47 wrong rewrites in place of 132, and lose
  3.8 %.
- Step 2 was measured on 2026-12-25, over 456,918 citations of other random histories, which offer 1,373 wrong rewrites
  and 7,426 right ones: 155 wrong ones pass in place of 186, and 1,757 right ones are lost in place of 1,736. With the
  refusal of a line that records no body, which that run left out, 150 pass and 1,787 are lost.
- In Tessera's own repository, 1,486 sections cited at once took about 48 s on 4 shared cores (2026-12-26): 1,474
  rewritten, and 12 refused, 6 for another section and 6 retitled and rewritten in one commit with no `confirm` line.

**What it does not prove.** The 24 are at the other end. The section went on from the target with a line, and another
section was written there under the same title. Asking for one section at the target too leaves none of the 24, and
loses 13.6 % of the right rewrites.

At the cited Address, a section that takes another's place in one commit, with no line that records the other's body,
reads as the same one where it has the other's title, or its body and that body is not empty, as in ADR-6.2, unless it
stood elsewhere in the document with both. The rewrite then names the later section.

#### 2.6.2. How the history is read

- **By `tessr fix` alone, `--plan` included**, by no hook and no door, and only for a rewrite the lines offer in a file
  of the run's scope. So `tessr sync` writes no such rewrite.
- **Into a repository of its own, deleted before the answer.** It stands under `$GIT_DIR/tessera/histories/`, and git
  runs on it as on a Scope's store: led to no other repository, its objects read in an object view that is deleted with
  it (ADR-29.2.5). The Scope's store stays as it was, byte for byte, its own object view aside, and no object of the
  history enters the clone's own store. One found there when a read begins was left by an engine that died, and is
  deleted first. Nothing of the history is kept, in the Derived index either: a rewrite is offered again only when the
  Scope moves again. A clone reads one history at a time.
- **What the remote is asked**, by a named remote (ADR-29.2.4). First the commits and folder lists of the fetched tip,
  by its commit id, with no file contents (`--filter=blob:none`). Then, in two requests at most, the contents of the
  configurations, which name the folders, and of the documents' versions of section 2.6.1, and no other.
- **A remote that refuses partial fetches** sends every file's contents with the first answer. The proof is the same.
  One that speaks only version 0 of git's protocol may refuse the second requests: nothing is then proved.
- **An object that is still missing is not fetched**, by git or by Tessera: the fetch apart and the repairs of
  ADR-29.2.5 do not apply there. In the view, git knows no remote. But a partial `git fetch` can start another for an
  object it lacks, without end when the remote is a shallow clone. `GIT_NO_LAZY_FETCH` stops that, and a git that does
  not obey it is asked for the contents with the first request.
- **By processes of its own**, never by the request's object reader, which has no deadline and whose failure replaces
  the answer (ADR-29.2.2). Their number grows with the depth of the folders, and with the exact moves in a row to paths
  that nothing records, not with the commits.
- **60 s in all**, for every Scope of the run, a wait for another run's read, the walk and the rule included. The waits
  of section 2.3 for a first answer and between bytes hold within it. It runs beside the serial queue, as a Scope's
  fetch does, and like a lazy fetch it needs no interim answer. `fix` then judges the tree again, and writes only what
  that judgement offers and the read proved.
- **Within limits of size**, so that a history made to fill the memory of the engine or of git proves nothing: 160 MB
  for all the commits, 32 MB and 262,144 entries for a folder list, 128 MB for the lists that git holds down to the
  deepest path, 128 MB for what git's fetch allocates at once, 1 GB for an answer of git, which waits on the disk, 8 MB
  and 100,000 lines for a file, and about 256 MB for what the engine keeps. The document may have stood at 1,000 paths,
  each file with its contents that one commit adds or deletes counted, none with a line feed or a carriage return in its
  name, and none under another.
- **An engine that stops ends the read**: `tessr system engine stop` waits for no history, and `fix` still answers.
- **Its credentials are git's own**, with no prompt, as for the Scope's fetch. A private Scope is proved for whoever can
  read it.

Measured on 2026-12-23, one run each on a loaded machine, from GitHub:

| Repository | Commits | Commits and folder lists | With every content |
|---|---|---|---|
| Tessera's public one | 1,392 | 2 MB, 1.3 s | 14 MB, 5.8 s |
| ethereum/EIPs | 8,247 | 10 MB, 3.8 s | 124 MB, 21 s |
| kubernetes/kubernetes | 144,483 | 232 MB, 30.5 s | not measured |
| rust-lang/rust | 352,830 | 461 MB, 82 s: not proved | not measured |

The contents of one document's versions add about a second, and the walk of the history 0.2 s on the first and 9.7 s on
the last.

#### 2.6.3. What `check` and `fix` say

- **`check` says the same before and after `fix`**, since equal stamps give equal answers. Its message states what the
  Moves file says and claims nothing of the Citation: the title that the last line to leave the Address records, and the
  Address where the lines end.

  ```
  tessr: error[E-CITE-STALE]: docs/notes.md:3:17: pub::DEC-1.2: pub's .tessera/moves takes "First" from DEC-1.2 to DEC-1.3, in scope pub at 1a2b3c4d5e6f; expected pub::DEC-1.3, if you cited "First", found pub::DEC-1.2.
    next: tessr fix
  ```

- **`fix` prints what it could not prove**, after the line that counts it (ADR-26.2.5) and on standard error, as `check`
  prints a finding. One refusal is printed for each Address, at its first Citation. Where there are more, `, and <n>
  more citation` or `citations` stands before `, in scope`:

  ```
  tessr: error[E-CITE-STALE]: docs/notes.md:3:17: pub::DEC-1.2: pub's .tessera/moves takes "First" from DEC-1.2 to DEC-1.3, and more than one section stood at DEC-1.2 ("First", "Second"), in scope pub at 1a2b3c4d5e6f; expected the address of the section you cited, found pub::DEC-1.2.
    did you mean: tessr brief pub::DEC-1.3
                  "First"
    next: tessr brief pub::DEC-1.3
  ```

- **The reason is the first of these that applies**:
  - `pub's history cannot be read whole (<why>)`, `<why>` being one of:
    - what a failed fetch of the Scope says (section 2.3): git's first line of error, credentials removed, or the wait
      that ended;
    - `its remote is a shallow clone`;
    - `an object of it is missing`;
    - `it is past the limits of fix` (section 2.6.2);
    - `a change, or a stop of the engine, interrupted its read: run tessr fix again`, a change of the Scope's store or
      of the citing text;
    - `its read failed, as the engine log says`: anything else, such as an answer of git that is cut short or a list of
      the Ledger that does not parse;
  - `pub's history takes longer to read than fix waits (60 s)`;
  - `more than one section stood at DEC-1.2 (…)`, with each title that stood there, once and in code point order, up to
    1,000 characters in all, then ` and <n> more`. An Address or a Row key given twice has this reason too;
  - `no line of it names the section that stood at DEC-1.2`;
  - `its line does not say which "First" left DEC-1.2`;
  - `DEC-1 stood under another storage or form`, a label that cannot be told included, which comes before the three
    above where no version that is read under the tip's holds the Address;
  - `pub's history was rewritten after <previous tip, 12 hex>`.
- **A text of the other project is cut** at 200 characters, then `…`: a title, in `check`'s message too, or a `<why>`.
- **The `next:` reads and never writes.** It is the brief of the one candidate, as a refused `brief` with one suggestion
  gives (ADR-26.2.24.7). A line that wrote the candidate would be pasted, and a Citation of the wrong section passes.

#### 2.6.4. What breaks if this is wrong

- **A history rewritten before this clone's last two fetches passes**, or before its store was deleted. No fact in the
  new history shows the old one. In 65,169 simulated citations of a Scope that rewrites its history, 90 wrong rewrites
  pass in place of 160, and a reader who knows each section's identity lets 99 pass. A Scope that protects its Default
  branch is not exposed.
- **The answer of `fix` is not a function of its stamp**: the previous tip, the network and the 60 s decide too. Each
  can only leave a rewrite to a person.
- **A path that neither the Ledger, a `relink` line nor an exact move names is not read.** A section that stood only
  there goes unseen: the document came by a move that changed its line endings or its link destinations, which a
  Citation cannot be verified through before the Ledger records it, or `tessr setup clear` ended the record.

### 2.7. A repository cites the scopes it declares

- **A repository cites only the scopes its `[scopes]` tables declare** (RUL-171): a token of any other scope is
  refused `E-CITE-SCOPE`. The table that makes a scope reachable is the permission to cite it, and no list of
  allowed scopes is kept apart from it.
- **The product sets no direction between scopes.** Any repository may declare any other, a public repository a
  private one included. Which scopes a repository cites is its configuration's choice: public Tessera declares none,
  so nothing of `tessera-private` can be cited there, and `tessera-private` declares `tessera`.
- **What breaks if this is wrong.** A list apart from the tables can disagree with them: a scope reachable and not
  allowed, or allowed and unreachable, has two answers to one question. A direction built into the product would
  forbid a configuration a team chose on purpose.

### 2.8. Who can read what

- **A Ledger is readable by whoever can read its repository.** A foreign scope's store is fetched with the reader's
  own git credentials; a reader with no access to the foreign repository has its citations unverified (section
  2.3), and learns nothing of it.
- **What a citing repository exposes of a foreign scope is what its own tracked text writes**: the scope's name, the
  URL its `[scopes]` table holds, and the addresses it cites. Never a title or a document's text: the store lives
  under `$GIT_DIR/tessera/scopes/`, never committed or pushed, and the stamp names a commit id and a Ledger digest,
  not a title. A public repository citing a private one shows that the private repository exists, where, and which
  of its numbers are cited; nothing they hold.
- **The floor-2 export is where a leak can happen.** An export holds one scope, its repository's own (RUL-171,
  point 7), and carries no foreign node's text. What it writes of a foreign scope is what the shown text writes, the
  scope's name and the addresses cited, and in its stamp the tip those citations were judged at. A view names the
  foreign scopes its citations may stay open into, and every other foreign Citation meets the view's policy
  (ADR-30.2.4, ADR-30.2.5). The Knowledge base of several repositories is a merge of files, each cut by its own
  repository's view policy, so no repository's policy decides what is shown of another's text.

### 2.9. Reads of a foreign Address

- `tessr brief`, `tessr resolve`, the MCP door's tools and the Prompt hint's address class (ADR-22.2)
  answer a foreign Address from the scope's store, stamped with that scope's line; the floor-2 graph holds no
  foreign node, and lists each foreign Citation with its scope and its verdict (ADR-30.2.1); `cites` and `citers` list foreign
  citations with their scope; citers of a foreign Address are this repository's citations of it, never the foreign
  repository's. A foreign node's neighbours are those its own graph gives it, what it cites, and this repository's
  citers of it, never the foreign repository's own citers: what a citing repository answers is its relation to the
  foreign node, and the foreign repository briefs its own.
- **A read of a scope no table declares** is refused `E-CITE-SCOPE`, its `next:` `to read <scope>, declare
  [scopes.<scope>] with its url in .tessera/registries.toml on the default branch, then fetch it: tessr system fetch`. A
  fetch reads the tables the default branch declares, so one run before the declaration lands brings nothing.
- **A foreign brief's coverage follows the same line.** Its counts of what the neighbours cite, of equal titles and of
  files outside the Citation scope are read from the foreign graph at the fetched tip; its count of the neighbours'
  citers, `coverage.beyond.citers`, counts this repository's citations of those neighbours, as its citers are, never the
  foreign repository's, so it is no zero standing for "not counted" and gives no count of another repository's own
  citations.
- The language server colours a foreign Citation as it colours a local one, by its verdict, completes `<scope>::`
  with the scope's prefixes and numbers from its store (the completion, and the grey token of a retired Entry, decided,
  not built; the red token of a refused one is built, ADR-25.2.6.1), and renames no foreign token.

### 2.10. Tessera's own split

- **This repository is the private half** (RUL-177, RUL-190): it keeps the Measurements, Audits, Baselines and Tasks
  registries, the registry of design notes, the comparisons (the benchmark decision record, its baseline criteria and
  the rulings on the benchmark and on other tools), the Lexicon's rows of other tools, the passages the public
  decision records left (`private/docs/comparisons.md`), and the Founder's own words, the field of each ruling that
  quotes him, each declared and bound here under its number. No Ledger act serves the split. The registry of design notes has no declared name: "Design notes" is the title the shipped presets give
  their own registry of design notes, public pages show that title, and a name bound here would make those pages
  cite a private Registry.
- **The public half**, scope `tessera`, is a fresh repository whose first commit is the cut of a commit of this one
  (below), its Ledgers started fresh with the numbers its files state (RUL-170). It carries none of this repository's
  history, so no record of the private half reaches it through git. It declares no Measurements, Audits, Baselines
  or Tasks registry, no registry of design notes and no `[scopes]` table, no file of it cites the private half, and
  none carries the Founder's own words (RUL-190): a public ruling holds its date, its decision and what it informs.
  The number of a ruling the cut leaves out stays a gap. The citations that rule meets in the shared files are
  treated in place, before the cut:

  | Where | Citations | Treatment |
  |---|---|---|
  | User guide, the closing table of each chapter | 93 | the measurements column leaves; the section is "Decisions" (ADR-24.2.2) |
  | ADRs, a number or finding a decision rests on | 62 | the number stays with its coordinate (machine, date), as ADR-24.2.3 allows; the id goes |
  | ADRs, a comparison, a benchmark arm or a figure measured on the private corpus | 11 | the passage goes to `private/docs/comparisons.md`; the section keeps its decision |
  | Rulings | 31 | history: the record is named in words ("the usage-fatigue audit's recommendation 1"), its id goes |
  | A task's id in an example, code spans included | 85 | the example names a row of its own fixture, never a task of this repository |
  | A quotation or a retelling of the Founder, or a decision attributed to him, outside a ruling's field | 71 | the rule stays, as the project's or cited from its ruling; his words stay in their ruling's field |
  | README and the VS Code extension's README | 2 | the claim stays, the id goes |
  | Code comments (`src/`, `tests/`, `tools/`, `.github/`) | 67 | the measured fact stays with its coordinate where it justifies a constant; the id goes |
  | A citation of an entry the cut leaves out, in a public file | 34 | the same treatments, by the file's registry |
  | A citation of a ruling the cut leaves out, in a public file | 83 | the decision stays, as the project's; the id goes |

  `tools/measure/` and `tests/measure/` stay public: they are instruments, not records, and some are criteria's
  tests.
- **The cut** is made by a tool, `tools/cut.py <commit> <out>`, from the cut declaration `private/cut.toml` at that
  commit, which the cut itself leaves out:
  - **its tree** is the commit's tree less the declared paths, the five registries' storage, `private/` and
    `.tessera/moves`, whose lines record acts and earlier texts of this repository's history; less each declared
    entry, resolved at the commit by `tessr resolve`, a whole entry file with its file and a row with its bytes and
    the blank line after it; less each declared name's row, found by `tessr brief`; and less each declared field of
    a File registry's rows, in every row the cut keeps: the field's line and its value, as the shape's own reader
    finds them, with the blank line after;
  - **its configuration** is the commit's `.tessera/registries.toml` less the five registries' tables, less each
    `citations.exclude` pattern and `[global] files` entry under a declared path, less the table of each declared
    field in its Registry's shape, less `[identity]`, which names a commit of a history the public repository does
    not have, and less `[scopes]`, with `project.scope = "tessera"`;
  - **it refuses** a cut in which a file holds a token of a dropped registry's prefix, with or without a scope, code
    spans included; a cut in which a file cites an entry it left out; a cut in which a line of a file opens with the
    label of a field it left out; and a configuration that does not read as the original less what it drops. The rule "the public half cites nothing private" is thus judged by the tool that
    makes the public half, at the commit it makes it from, and AC-422 proves each refusal on a fixture.

  The declaration lives in the private half because what is private is the private half's to say; with no
  declaration at a commit, the cut is that commit's tree, its configuration unchanged. A row is cut by its resolved
  bytes rather than by a pattern of its own, and a field by the shape's reader, so the cut and every other reader of
  the tree agree on where an entry and a field end. The refusal on a field's label judges the field alone: a
  quotation or a retelling of the Founder in running prose is no form a tool can tell from other prose, so it is
  treated in place before the cut (the table above). **What breaks if this is wrong**: a cut made by hand would publish whatever its maker missed, and a private
  entry cited from a public file would be refused `E-CITE-UNKNOWN` in the public repository's first check.
- **What the split needs built, and what may follow** (the requirement built; what may follow decided, not built).
  Before the public half goes public, no answer may present a foreign Citation as a local one: `brief`'s and the MCP
  door's `cites` and `citers`, and the floor-2 graph of the private half, carry each foreign Citation's scope, or leave
  it out; that is required, since a listing that drops the scope is a wrong answer, not a missing one. Leaving it out is
  the floor, not the contract: section 2.9's listing with the scope is what the build owes, and a node's `cites` that
  leaves foreign Citations out is complete only once it lists them. What may follow, each a convenience whose absence
  leaves an answer true: foreign former-prefix citations (refused as unknown meanwhile, the citing text rewritten at the
  split); the language server's `<scope>::` completion, and a grey token for a foreign Citation of a retired Entry
  whose document the tip no longer holds (a refused one is red, ADR-25.2.6.1); and ignore entries and ranges for
  foreign findings (`citations.debt` holds such a file meanwhile).
- **Once the public repository exists** (decided, not built), this repository is the private half alone, and cites
  the public half through its scope (RUL-177.3):
  - **its configuration** declares `project.scope = "tessera-private"` and a `[scopes.tessera]` table naming the
    public repository's URL;
  - **its records cite the public half as `tessera::<address>`**: every local Citation, in a file the cut left out, of
    an Address the cut published is rewritten with the scope, by a rewrite read off `check --json`'s Citations, in
    the same commit as the next bullet;
  - **the public half's files leave this repository** (recommended): every path the cut published is removed, so each
    document has one home and no copy here drifts from the public one; the registries that then hold only private
    entries keep their Ledgers, each reset (`tessr ledger reset`, its plan shown to the Founder) so that every number
    whose document left is released and every private Entry kept; the registries that hold no private entry,
    the User guide and the Command examples, are no longer declared here. The Rulings registry keeps the rulings the
    cut left out; the Founder's own words on a published ruling are kept nowhere but this repository's history
    (RUL-191). Keeping the public files here, marked
    as copies, is rejected: two homes for one document drift, and a private record citing the local copy would be
    judged against text the public repository has since changed.

### 2.11. A foreign name: `<scope>::<name>`

Decided (RUL-173), built with the verdicts of section 2.4 (slice 3).

- **A declared name belongs to its scope** (RUL-173.1). Declaring a foreign scope imports none of its names: in a
  citing repository, a name another repository declares is cited `<scope>::<name>`, and bare it is plain words. A
  team that wants the bare word declares it in its own Global registry, an ordinary row whose meaning may write the
  foreign name (`Ledger`, meaning `See tessera::Ledger.`); nothing treats that row apart (RUL-173.2), and inside its
  meaning the foreign token is one span, so the row's own name does not match there.
- **Where it is read.** In markdown prose of the name scope, the places a local name is read (ADR-23.2.1), never in a
  file read whole: there `<word>::<Word>` is code (`serde::Deserialize`, a Rust or C++ path), and the foreign Address
  stays the one foreign token of such a file. A token starts only at a declared foreign scope or the repository's own
  scope, whole word before it (N2), then `::`; `std::fmt` in prose is no token, and the scan costs nothing where no
  declared scope precedes `::`. At `<scope>::`, the foreign Address grammar of section 2.2 is tried first, as N1 puts
  an Address before a name; a name is tried only where no Address starts.
- **Where it ends, the scope fetched.** The candidates are the names and aliases the scope's declaring files declare at
  its fetched tip, and the retired and released names its Global registry's Ledger records. At the code point after
  `::`, the token is the longest candidate that matches there, under the name matcher's rules N2, N3, N4, N6, N7 and N8
  (ADR-23.2.3), with one change to N5: code points are compared after `foundation`'s case folding, the one slugs use, so
  `tessera::Desired State` and `tessera::desired   state` both match `Desired state` (RUL-173.3). That folding is
  Unicode's full case folding, one-to-many mappings included, so `tessera::Strasse` and `tessera::STRASSE` match a name
  `Straße`: the text and the candidates are compared folded, and the token is the span of the text whose folded form
  matched, so `tessr brief tessera::Strasse`, which folds by slug, and the Citation never disagree. An exact-case match
  wins over a folded one. In bare prose case is what tells a term from the common word (ADR-23.3); after `<scope>::` the
  writer has already said the word is a term, so case carries nothing more.
- **Where it ends, the scope not fetched, or nothing matching.** The token is its head: `<scope>::` and the maximal
  run of word characters after it, a single `-` or `.` between two word characters continuing it (`tessera::Ledger`,
  `tessera::Node.js`, and `tessera::Desired` of `tessera::Desired State`). Without the scope's names, no rule can
  tell `tessera::Desired State` from `tessera::Desired` followed by the word "State", so nothing past the head is
  claimed: the head is located, counted and listed, and a local name in the rest (`State`, were it declared here)
  cites locally until the scope is fetched. The fetch then claims the whole name, and the stamp's line for the scope
  says why the two judgements differ (section 2.4).
- **How it is judged** (RUL-171.4), against the scope's fetched tip and Ledger:
  - **verified**: a name or alias declared at the tip, whose Entry the foreign Ledger holds active; the Citation
    passes, its coordinate the stamp's line for that scope;
  - **refused `E-CITE-NAME-RETIRED`**, with its scope: a retired name. Where the foreign Ledger names a successor,
    its `next:` is the rewrite to `<scope>::<successor's primary name>`, which `tessr fix` writes in the citing text
    only (section 2.6); a foreign rename is this case, since a rename retires the old name with the new one as its
    successor (ADR-23.2.4). A retired name with no successor, and a released name, have `write the words you mean:
    <scope>::<name> is no longer a name of <scope>`;
  - **refused `E-CITE-UNKNOWN`**, with its scope: the scope fetched and no candidate matching, or two candidates
    matching only after folding (`Ledger` and `ledger` both declared, `LEDGER` written); located at the head, `found`
    the head, its `did you mean:` the candidates within an edit distance of 2 of the head after folding, or the two
    that tie;
  - **refused `E-CITE-PENDING`**, with its scope: a name declared at the tip that the foreign Ledger binds to no
    Entry yet, as a foreign Address its Ledger has not granted. Its `next:` is `cite it once <scope> binds it to an
    Entry, then fetch it: tessr system fetch`;
  - **unverified**: the scope never fetched, as for a foreign Address; the head is listed.
- **A name's number, written with its scope, is refused as a local one is** (RUL-172). `<scope>::<P>-<n>`, P the
  prefix, or a former prefix, of the scope's Global registry at its fetched tip, is refused `E-CITE-NAME-NUMBER` in
  the citing repository, in place of every other verdict, located at the whole token; its `next:` names the name
  with its scope, by ADR-23.2.10's three cases: `write the name <scope>::<primary name> in its place`, the
  successor's for a retired Entry that has one, else `write the words you mean: a name is never cited by a number`.
  Not fetched, the token is an unverified foreign Address, since the foreign prefix is not known until then.
- **Reads.** `tessr brief <scope>::<name>`, `tessr resolve` and the MCP door's tools take a foreign name, its whole
  argument read as the token and matched as above. One that matches no name of the scope is refused `E-RESOLVE-UNKNOWN`,
  its `next:` `if "<name>" was declared in <scope> after this clone's fetch at <tip, 12 hex>: tessr system fetch; if it
  was not: ask for a name or an address of <scope>`. `cites` lists a foreign name Citation as `<scope>::<primary name>`;
  the language server colours it by its verdict, as a foreign Address. A bare argument of `brief` that no local name
  holds and a fetched scope declares is refused `E-BRIEF-TERM` as before, its `did you mean:` naming `tessr brief
  <scope>::<name>` for each such scope, so the friction of the scope is met once, at the refusal.
- **Cost.** One table of names per fetched scope, read from its store when the scope's tip or its Global registry's
  Ledger head moves, kept in the Derived index under those two: the scope's declaring files at the tip and one Ledger
  walk. The scan runs only at a declared scope's `::` in prose.
- **Stated limits.** A misspelled scope (`tesera::Ledger`) starts no token: what follows its `::` is bare prose, a
  local name there cited as anywhere, and no finding names the typo; a foreign name in a file read whole cites
  nothing; a name followed by `-` and a digit is read as an Address (N3); and before a fetch, the head alone is
  claimed.
- **What breaks if this is wrong.** Case compared exactly would refuse `tessera::Desired State`, which RUL-173.3 says
  resolves. A span guessed past the head without the names would claim or leave local words by chance. Imported bare
  names would make two Lexicons fight over every word: one team's acronym is another's other meaning (RUL-173).

## 3. Why

- **A store of its own, not refs in the clone.** The clone's shallow file is in its object view, whose digest is in the
  key of every history record (section 1). A depth-1 fetch into the clone's store rewrites that file at each fetch that
  moves a foreign tip, and every attribution is computed again, minutes on a large repository. A full fetch into the
  clone's store avoids that and brings the foreign repository's whole history, which no verdict reads. A separate
  store costs one more object reader and one more object view per scope (ADR-29.2.1).
- **The Ledgers' timing.** One rule for every remote fact a judgement reads: the user learns one model, and CI one
  step.
- **The grammar change is one lookbehind.** Every existing Citation keeps its reading except an id written after
  `::`, which no repository writes as a local Citation today except by accident.
- **Navigation from the clone, judgement from the store.** A judgement that read a member's clone would differ from
  a teammate's, and from CI's, on the same commit.

## 4. Consequences

- **The stamp grows one line per foreign scope cited**, and `check --json` a `scopes` object and an `unverified`
  list.
- **An id after `::` stops being a local Citation**, in every file the scope reads, a GitHub workflow command such
  as `::error ...::ADR-9` in a non-markdown file included: its `ADR-9` cites nothing.
- **A foreign fetch needs the user's access to the foreign remote**, through git's own credentials; Tessera stores
  none.
- **Going public waits on the split** (section 2.10).

## 5. Alternatives rejected

- **Refs in the clone's own store** (`refs/tessera/foreign/<scope>/…`): the shallow file (section 3).
- **A submodule or a required clone path**: intrusive, and a team's members disagree on where a clone is (RUL-171).
- **Judging against the local clone when one is named**: two members judge one commit differently.
- **A pinned coordinate by default**: hides breakage until a pin moves (section 2.4).
- **An allow-list of citable scopes apart from `[scopes]`**: two answers to one question (section 2.7).
- **A rule in the product that a public repository never cites a private one**: a team's configuration decides
  which scopes it cites (section 2.7, RUL-171).
- **Matching a foreign scope's declared names bare, in prose**: two repositories' Lexicons would fight over every
  word (RUL-173.1).
- **Quotes or another delimiter required around a multi-word foreign name**: RUL-173.3 says
  `tessera::Desired State` resolves as written, and the scope's names, once fetched, delimit it.
- **A span past the head before the fetch, to the end of the line or the sentence**: it would claim local words
  that are no part of any foreign name, and hide their own citations.
- **Debt by default for a foreign break**: debt is the owner's declaration, never inferred (RUL-168).
- **A token of an undeclared scope read as an id of a numbering Tessera does not know**, never judged
  (RUL-202). A declared scope mistyped, and a scope whose table was never added, would go unjudged in
  silence. A notice listing the undeclared scopes is a warning, which `check` does not have (ADR-8.2), and a test
  of nearness to the declared names is a guess. Such an id takes a scope declared as not judged (section 2.3).
- **A table with no `url` as the declaration of a scope that is not judged.** A key lost in an edit would unjudge
  a scope (section 2.3).
- **A token of a scope that is not judged as an edge to a node outside the graph.** A brief would list what no
  command opens (section 2.3).
- **No rewrite of a foreign section, ever.** It needs no history, and `fix` writes none of the 152 wrong rewrites. It
  writes none of the 11,218 right ones either. Each becomes a question whose answer is the candidate 99 times in 100,
  and a person who always answers yes lets the wrong one through. With the proof, 647 questions are left, and the
  candidate is wrong in 128 of them (section 2.6.1).
- **A check of the date of the citing line, or of the title recorded beside each Citation**: the date does not say which
  fetch the writer read, and a record says nothing of the citations that exist.
- **The history of the first parents alone**: a former tip can be a second parent (section 2.6.1). It would have kept 2
  more of the 1,119 sections measured.
- **The history fetched folder by folder**, from the root to the document: it downloads fewer folder lists, and took 4.2
  s in place of 2.1 s on Tessera's public repository and 68 s in place of 36 s on kubernetes/kubernetes.
- **A `check` that reads what `fix` proved**: two clones at one stamp would answer differently.

## 6. Acceptance criteria

- AC-422 — The public cut of a repository holds nothing its declaration leaves out
- AC-423 — A scope is declared, and init derives it from the remote's URL, never from the folder
- AC-424 — A foreign Citation is one token, and an id written after :: is never a local Citation
- AC-425 — A foreign scope the configuration does not declare is refused, so a repository cites only the scopes it declares
- AC-426 — A foreign scope is fetched into a store of its own when the Ledgers are, and the clone's shallow file never changes
- AC-538 — A foreign Citation reads the endings its Scope's tip drafts
- AC-427 — Each foreign Citation is verified, refused or unverified at its scope's fetched coordinate, which the stamp names
- AC-428 — A foreign scope that cannot be fetched leaves its citations unverified, with one notice, and never an error
- AC-429 — brief, resolve and the MCP door answer a foreign Address from its scope's store
- AC-616 — A newer build judges a foreign tip of a released schema as the release does, and the notice of a tip it cannot read names what brings it
- AC-430 — A local clone setting opens a foreign node's file, and judges nothing
- AC-431 — A foreign rename is refused at the next fetch with its rewrite, in a full check and never in the hook for an unchanged file
- AC-draft-17c682-1 — tessr fix rewrites a foreign section's Citation only where its Scope's history shows one section at the cited Address
- AC-draft-17c682-2 — tessr fix alone reads a Scope's history, for a rewrite it would write, and leaves the Scope's store as it was
- AC-draft-17c682-3 — A foreign rewrite that is not proved is left to a person, with the candidate, its title and one command to run
- AC-434 — A foreign name is read after a declared scope in markdown prose, and ends at the longest name of that scope, case folded, or at its head before a fetch
- AC-435 — A foreign name Citation is verified, refused or unverified at its scope's fetched coordinate, and a renamed name's citation is rewritten by fix
- AC-436 — A foreign name's number is refused as a local one is, its next naming the name with its scope
- AC-437 — Declaring a scope imports none of its names, and a row redeclaring a foreign name is an ordinary row
- AC-525 — A scope declared with judged = false is never fetched or judged: a token after it is one span that cites nothing, check counts it, and a scope no table declares stays refused
- AC-528 — A foreign Address written without a separator is read only after a declared scope, and is judged by that scope's configuration
- AC-545 — A foreign Address written with a space is read after a declared scope, judged by that scope's configuration, and is that scope's token after one not judged
- AC-562 — A scope's URL is an https or ssh URL or an absolute local path, and reaches git after the end of its options
