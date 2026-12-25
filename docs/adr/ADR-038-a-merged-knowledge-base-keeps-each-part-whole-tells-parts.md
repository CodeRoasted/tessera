# ADR-38 — A merged Knowledge base keeps each part whole, tells parts apart by scope, binds a foreign citation by identity and commit, and never guesses

## 1. Context

A Knowledge base of several repositories is a merge of files, each exported by its own repository under its own
view (RUL-197, points 1 and 3). Exporting two repositories and merging their files is the one way to read them as
one: no export reads two repositories (ADR-30, section 5). ADR-30's consequences left the merge to a record of its
own, and owed it the format: a file that names its scope and its repository, and keeps each open Citation with its
scope, the commit it was judged at and the verdict of its export (ADR-30.2.1, ADR-30.2.3).

The engine serving one imported file never answers what its repository denies (ADR-30.2.6). A merge composes answers that no single
repository gives: a citers list drawn from two repositories, or a foreign Citation judged against a file exported at
another commit than the one it was verified at. A merge could answer silently differently, or guess, in five ways:

- **A namesake.** A scope is a name, not a proof of the repository. `acme/docs` and `partner/docs` both export as
  `docs`, and a repository made from a template holds the same `ADR-1`, byte for byte, as every other copy of the
  template. Bound by its name, a Citation of `docs::ADR-1` resolves green against another repository's text.
- **Another commit.** A Citation was verified at the foreign tip its repository fetched. The cited repository's file
  is exported at its own commit, earlier or later. Between the two, the cited text may have changed, or gone.
- **A composed list.** A brief of an Address in a merged file lists citers from several repositories. No repository
  answers that list.
- **A bare id.** `ADR-12` names an Entry in each part that declares the prefix `ADR`.
- **A part missing, or swapped.** A merge made without one part, or a served file replaced by another, changes every
  answer that crossed into it.

## 2. Decision

Built on 2026-12-14: `tessr kb merge`, its file and its refusals (sections 2.1 to 2.3), `tessr kb verify` and
`tessr kb text` of a merged file (section 2.7), and the engine's import of a knowledge folder, merged, and the answers
over it (section 2.1's import, sections 2.4 to 2.6, 2.8 and 2.9). Amended on 2026-12-13 (RUL-212): the merge is a command of `tessr`, its configuration the knowledge
folder's trust file, and the engine's import runs it.

### 2.1. The command and the file

- **`tessr kb merge [<folder>] [--out <file>]`** writes one merged file from the files of a folder, under the
  folder's trust file (ADR-30.2.7). `<folder>` defaults to the knowledge folder ADR-30.2.7 finds, and `--out` to
  `merged.kb.zip`. It reads files alone: no repository, no `git` and no network. It prints its record, in text and with
  `--json` as one object: `{"file", "sha256", "identity", "parts", "bindings"}`, `parts` each part's scope, content
  identity, commit and date, and `bindings` the count of foreign citations per verdict (section 2.3).
  *Amended* on 2026-12-14:
  - **No output inside the folder.** An `--out` that resolves inside `<folder>`, the default included, is refused
    `E-CLI-USAGE`, naming both paths, with `next:` an `--out` outside it. The next merge or import of that folder
    would otherwise read the merged file beside its own parts.
  - **No default folder inside a clone.** With no `<folder>` inside a clone, where ADR-30.2.7's search serves the
    clone, the merge is refused `E-KB-IN-CLONE`, with `next:` `tessr kb merge <folder>`.
- **The engine's import is the same merge.** The engine of a knowledge folder merges its files when it starts, by the
  code `tessr kb merge` runs, and serves the result from memory (ADR-30.2.6). A folder of one file is a merge of one
  part. On a refused input the command writes nothing; the import leaves out every file the refusal names, and names
  each in every answer's `knowledge_base.refused` (ADR-30.2.7).
  *Amended* on 2026-12-14:
  - **The import merges again until a merge holds.** It leaves out the files a refusal names, read from the
    refusal's list of files, and merges the rest again, until a merge succeeds or no file is left. The merge checks
    in one fixed order, so what is served is a function of the folder's bytes and its trust file.
  - **A part refused alone is left out alone.** A part of a merged file refused for itself, by its signature or by
    its date under `not_before`, is left out and the file's other parts are served. Its item in
    `knowledge_base.refused` is `{"file", "part", "code"}`, `part` the scope it holds in that file; a file refused
    whole keeps `{"file", "code"}`. A member whose bytes differ from the digest `merge.json` names refuses the whole
    file, `E-KB-MEMBER`: the container is checked before any part is proved, and a file altered in one part is not
    trusted in another. `tessr kb merge` still refuses such a folder whole.
  - **A home that names no served part refuses the merge**, so a folder whose home part was left out serves
    nothing, and every row that reads a part is refused `E-KB-EMPTY` (ADR-30.2.7). Served without its home, a bare
    argument the home part declared would resolve in another part, which is the guess the home scope exists to
    prevent.
- **The configuration is the folder's trust file**, `trust.toml`, held by whoever deploys or merges, never by a
  repository (ADR-30.2.7). It pins each team's key; renames a part with `[files."<name>"] scope`, or with
  `[files."<name>".parts.<scope>] scope` for a part of a merged file; keeps two parts of one identity with
  `same_repository = true` on both; and names the `home` scope of section 2.4. A file's signature stands beside it,
  named with `.manifest.json.sig` in place of `.zip`; a merged file holds each part's inside it. *Amended* on
  2026-12-14: in `[files."<name>".parts.<scope>]`, `<scope>` is the scope the part holds in that
  file, its `parts/<scope>/` directory, which is unique there. Its scope in the new merge still starts from its
  `exported_as`, so two parts an inner merge kept apart by a rename are told apart again by this key.
- **A merge of merged files is the merge of their parts.** A part of a merged file in the folder is that part's
  members and signature, unchanged; the inner merge's `home` and scopes are not inherited. Parts are ordered by
  scope, so the order of the files and the grouping of the merges change no byte: the four ways of merging three
  parts give one content identity.
- **A merged file holds each part's members unchanged, and reads with `unzip`.** Its members, in this order:

  | Member | Holds |
  |---|---|
  | `merge.json` | `{"format": 3, "merge", "members"}` |
  | `README.md` | the merged file's reading instructions (section 2.7) |
  | `bindings.jsonl` | one line per open foreign Citation of every part, with its verdict at the merge (section 2.3) |
  | `parts/<scope>/manifest.json`, `README.md`, `nodes.jsonl`, `citations.jsonl`, `text.md`, `manifest.json.sig` | each part's five members, their bytes unchanged, and its signature, the parts in the order of their scope's bytes |

  - `merge`: `merger_version`, `home` (a scope or `null`), and `parts`, one item per part in member order:
    `{"scope", "exported_as", "identity", "key", "commit", "committed", "repository", "fingerprint", "view",
    "withholds"}`. `exported_as` is the scope the part's stamp names, `identity` its content identity, `key` the
    pinned key's SHA-256 fingerprint as `ssh-keygen -l` prints it, and the rest its stamp's (ADR-30.2.3).
  - `members`: `[{"name", "bytes", "sha256"}]` for every other member. The merged file's content identity is the
    SHA-256 of `merge.json`.
  - Zip and JSON bytes follow ADR-30.2.3: canonical JSON, every member deflated at level 9, dated 1980-01-01 00:00,
    with no extra field, no data descriptor and no comment.
- **Kept unchanged, each part stays provable.** A part's `manifest.json` names its other members' digests, and its
  signature covers the manifest's bytes, so a consumer checks every part against its publisher's key inside the
  merged file: `unzip -p merged.kb.zip parts/<scope>/manifest.json > m.json`, then `ssh-keygen -Y verify -n tessera-kb
  -s` with the part's `manifest.json.sig`. A merge rewrites no byte of any part. What it adds is `merge.json`,
  `README.md` and the bindings.
- **Determinism.** A merged file is a function of the parts' members and signatures, the trust file's renames, keys
  and `home`, and the merger's version.
- **Where it is built.** In `tessr`, under `src/tessr/kb/`, with the exporter and the import (ADR-30.2.2), under
  Tessera's licence. It starts no process.

### 2.2. Parts: identity, scope names and renames

- **A part's identity is proved by its publisher's signature.** Each part's `manifest.json` must verify against the
  signature beside its file, or inside its merged file, with one key the trust file pins, as `ssh-keygen -Y verify`
  verifies an SSH signature of the namespace `tessera-kb`; that key's team is the part's publisher. Anything else
  refuses the part, `E-KB-SIGNATURE`, naming it: no signature, a signature by a key no team pins, a key whose `scopes`
  leave out the part's scope, a signature of other bytes, another namespace, a key that is not Ed25519. A file of the
  folder whose trust file marks it `trusted = true` is read unsigned, its publisher `trusted`; there is no other way
  to read a part unverified. *Amended* on 2026-12-14: a merged file so marked has every part it
  holds read unsigned, its signed parts included, since `trusted` vouches for a file, never for a part of it. Such a
  part's `key` in `merge.json` is `null`, and its `manifest.json.sig` member is the one its input carried, unchanged,
  or absent when it carried none.
  Tessera verifies with the standard library alone: the SSH signature format, and Ed25519
  as RFC 8032 states it, which the suite holds to RFC 8032's test vectors and to `ssh-keygen -Y verify`.
  The fingerprint (ADR-30.2.1) then routes a foreign Citation to its part; the signature proves that the part, its
  fingerprint and its commit come from the publisher the merge trusts. No transparency log is read or written.
- **Every part has a scope in the merged file**: the scope it was exported as, or the trust file's rename of it. Two
  parts of one scope are refused `E-KB-MERGE`, naming both files, unless one is renamed. A scope follows ADR-33.2.1's grammar.
  *Amended* on 2026-12-15 (decided): a part whose repository declares no scope, `stamp.scope` `null`, has none to start
  from. Beside another part it is refused `E-KB-MERGE`, naming its file, its `next:` the trust file's
  `[files."<file>"] scope`; `tessr kb merge` refuses it alone too, since a merged file places each part under its
  scope. An import leaves out first each file and each part refused for itself. When the one part left has no scope, it
  is served as its file alone (section 2.4: one part served, no scope), whatever the folder holds beside it, and
  `knowledge_base.refused` names the rest: were it refused there too, one bad file beside it would empty the folder.
  When several parts are left, each one with no scope is left out, `E-KB-MERGE`, so that no file's name
  decides which is served.
  Over a folder of one file, scoped or not, and wherever a part of no scope is served, `knowledge_base.identity` is that
  file's own content identity, since no merged file holds it.
- **Two parts of one identity are kept only on purpose.** Two parts are of one identity when their fingerprints are
  equal, or when both declare a `repository` URL and the two URLs are equal: two views of one repository, or two
  exports of it at two commits. A merge refuses them, `E-KB-MERGE`, naming both files, unless the trust file
  marks each `same_repository = true`; then both are kept, and section 2.3 binds a foreign Citation to neither unless one alone
  is at the cited commit.
- **A scope a Citation writes never names another part than its target.** A merge is refused, `E-KB-MERGE`, when the
  scope an open foreign Citation of any part writes names, in the merged file, a part that is not that Citation's
  target (section 2.3), naming the Citation, the part it names and its target, its `next:` to name that part
  otherwise. An agent reads an
  Address in a part's text and sends it as an argument; renamed or merged beside a namesake, `docs::ADR-3` written in
  one part would otherwise be answered from another repository.
- **Refused inputs**, each naming the file: a file whose format, first member or requirements this merge does not
  read (`E-KB-FORMAT`, `E-KB-REQUIRES`); a file whose container or members fail their checks (`E-KB-MEMBER`); a part
  older than the trust file's `not_before` (`E-KB-STALE`); a rename naming a part a merged file does not hold, and a
  `home` naming no part's scope (`E-KB-MERGE`). A file always has a fingerprint, since
  an export refuses a repository without one (ADR-30.2.8).
- **Two limits, stated.** Two views of one repository are one identity, and a Citation between them was removed or
  redacted at their export, so partial views cannot be recombined into a wider one: export the wider view. A local
  row that redeclares a foreign name to use it bare (ADR-33.2.11) holds the same name as the foreign part, so the
  bare name is refused with both candidates in a merge of the two.

### 2.3. A foreign Citation, judged again at the merge

An open foreign Citation of a part (ADR-30.2.5) carries the scope it writes, its export's verdict, `to`, and `cited`,
the digest of the cited node (ADR-30.2.1). Its part's stamp names, for that scope, the tip it was judged at, that
tip's date and the fingerprint fetched with it. An export refuses an open scope never fetched (ADR-30.2.8), so every
open Citation has all three. A foreign Citation of a scope the view does not open, kept under `allow`, is not bound:
it keeps its export's verdict.

- **It binds by identity, never by name.** Its target part is the part whose fingerprint equals the one the citing
  part's stamp names for its scope. The scope a Citation writes is the citing repository's name for the other one;
  section 2.2 refuses a merge in which it names another part.
- **Its verdict at the merge is one of a closed set**, written on its line of `bindings.jsonl`: `{"part", "root",
  "within", "scope", "verdict", "reason", "target", "to", "cited_commit", "target_commit"}`, `scope` as written,
  `target` the target part's scope or `null`. The merge computes the target node's digest from the target part's
  served bytes, state, successor and names, as ADR-30.2.1 defines `cited`, and only for a node whose line says
  `whole`.

  | Verdict | When | What an answer says of it |
  |---|---|---|
  | `verified` | the target part's commit is the cited commit and its file holds the cited node; when the node is `whole`, its digest equals `cited` | its target, as a local Citation's |
  | `verified-identical` | the target part is at another commit and holds the cited node `whole`, its digest equal to `cited` | its target, naming both commits |
  | `foreign-changed` | the target part is at another commit and holds the cited node `whole`, its digest not equal to `cited` | that what was cited changed since, naming both commits; no target |
  | `unverified` | `reason` `not-comparable`: the target part is at another commit and holds the cited node, not `whole`; `reason` `no-part`: no part has that fingerprint; `reason` `ambiguous`: several parts have it, and not one alone is at the cited commit | unverified, with its reason and the scope as written; no target |
  | `absent` | the target part's file holds no node of that Address | "not in this knowledge base: its part's view does not show it, or its repository does not hold it at the part's commit"; no target |

  - `cited_commit` is the tip the citing part's stamp names; `target_commit` the target part's commit, `null` with no
    target.
  - **Only a line its export verified is bound** (amended on 2026-12-14). Since
    `foreign_broken = "mark"` (ADR-30.2.5), a Citation refused at its export reaches the file. A line its export marked
    `refused`, or left `unverified` with no `cited` to compare, keeps its export's verdict, as a line of a scope the
    view does not open does, and gets no line in `bindings.jsonl`. Section 2.2's scope check still covers every open
    line, whatever its verdict, since an agent sends back the Address it reads either way.
  - At the exact commit, the commit binds: a commit id names its tree and its whole history. A commit id in a stamp
    is still a claim its writer makes, so the digest is compared there too whenever the node is `whole`, and a
    difference refuses the merge, `E-KB-MERGE`, naming the two files that disagree about one commit.
  - "Changed" is said only when it is proved, by two digests held and different. A node a view cut, carded or
    rewrote proves nothing either way, and is `not-comparable`.
  - `absent` is one line for a node the target part's view withholds, for one its repository never allocated, and, at
    another commit, for one removed or moved since: the merge tells no reader which, and its sentence is true of all.
- **Never a guess.** No verdict is reached by a name, a title, a nearest commit or a similar text: two equal digests,
  or the commit itself, or no target.
- **What breaks if this is wrong.** Bound by name, a template's `ADR-1` answers green for another repository's. Bound
  at another commit without the digest, an agent quotes as cited a text that was rewritten after it was cited.
  Compared on a cut node, a redaction reads as a change. Unbound with no word of why, a Citation that would resolve
  reads as broken.

### 2.4. Collisions, told apart by scope

- **Inside a part, a bare id is the part's own.** A part's text and graph were judged by its repository, and its lines
  carry their verdicts. No Citation of a part resolves into another part except through section 2.3.
- **Asked of a merged file, an argument names its part by scope**: `<scope>::<Address>`, `<scope>::<name>`
  (ADR-33.2.11) and, for `list` and `find`, `<scope>::<registry key>`, the scope being the part's in the merged file.
- **A bare argument resolves in the one part that declares it.** An Address whose prefix one part alone declares, a
  registry key one part alone declares, and a name one part's file alone holds, resolve in that part. Declared by
  several, the argument is refused `E-KB-AMBIGUOUS`, which names as candidates `<scope>::<argument>` for every part
  that declares the prefix or the key, or holds the name, in the order of scope bytes, with no title and no state.
  - **The candidates follow what a part declares, never what it shows.** A part whose view withholds `ADR-12` still
    declares the prefix `ADR`. Candidates chosen by the numbers each part shows would say which part withholds
    `ADR-12`; chosen by the prefix, the refusal is the same bytes whether a part shows `ADR-12`, withholds it or never
    allocated it. A part declares what its file declares: a view that shows no node of a Registry lists none of it
    (ADR-30.2.3), so a part that withholds a whole Registry declares none of its prefix, and a bare argument of that
    prefix resolves as if the part never held it (amended on 2026-12-14).
- **A home scope**, `home` in the trust file, gives a bare argument to the home part when the home part declares
  it, and resolves it there alone: an Address the home part declares and does not hold is `E-KB-ABSENT`, never
  another part's. An argument the home part does not declare resolves as it would without a home. An answer resolved
  through the home scope lists in `across.also` the other parts that declare the argument, by scoped argument, so
  the home scope stays a convenience and is never a guess.
- **A scope no part has** is refused `E-KB-NO-PART`, "no part of this knowledge base has the scope <scope>", naming
  the parts' scopes. `E-KB-ABSENT` says the repository never allocated the Address or the view does not show it,
  which is false of a repository the merge does not hold.
- **Every Address a tool returns is scoped** in a merged file, in `cites`, `citers`, `across`, `hint` and `list`.
  *Amended* on 2026-12-14: every field of an answer whose value is an Address of a part is scoped, in every row that
  returns one (`resolve`, `brief`, `cites`, `citers`, `list`, `find` and `hint`). The argument is echoed as it was
  sent. A Citation keeps the form its part wrote it in, a foreign one included, and its binding in `across` names the
  target by its scope in this merge. **Scopes appear where two parts or more are served.** With one part served,
  an answer is the one its file gives served alone (ADR-30.2.6), with no scope, so that an import of one
  repository answers as its clone does; a scoped argument is accepted either way.
  The instructions the door writes over an import say: "Where knowledge_base names several parts, cite the scoped
  address a tool returned, never an address as the text writes it." (amended on 2026-12-16, ADR-30.2.6). The
  pointer-first sentence already says to cite only what a tool returned; over a merged file it carries the scope.
- **`hint` over a merged file** names each item's part by its scope. A bare Address of a prefix several parts declare,
  with no home, gives one item of class `ambiguous`: its span and its candidates, with no title.
  *Amended* on 2026-12-14:
  - **The hint runs in each part** over the same text, each item scoped by its part. Items are ordered by their
    first occurrence in the text, the scope's bytes breaking a tie, and fitted once by the note's cap.
  - **The `ambiguous` item** holds every key an item holds, `address`, `title` and `why` null, and `candidates`, the
    scoped arguments in the order of scope bytes; no other class carries `candidates`. A declared name several parts
    hold gives one such item as well, as `brief` refuses it. Every item a part draws from that span, a title or a near
    match included, is dropped. A title or near match elsewhere stays one item per part, scoped: it is a guess either
    way, and its class says so.
  - **An ambiguous span leaves the answer whole.** `partial` says the engine read less than the whole answer, and a
    later call can be whole; an ambiguous span has several readings, and waiting resolves none. The item says it.
  - **A scoped span** resolves in its part; a scope no part has gives an `unresolved` item whose `why` names it.
- **Tessera's own first merge collides.** Both of its repositories declare the Global registry under the key
  `lexicon` and the prefix `TERM`, so every `TERM-n` up to the public counter, and the key `lexicon`, are declared by
  both parts. Merged with no home, a bare `TERM-n` and `list lexicon` are refused with their two scoped candidates;
  inside each part, a bare `TERM-n` is that part's own. AC-576 runs it so.
- **What breaks if this is wrong.** A bare id resolved in the first part found answers with another repository's
  `ADR-12`, which the agent cites as the one the user meant. Candidates chosen by what each part shows tell a reader
  of the public part what the private part withholds.

### 2.5. Answers over a merged file: part-locality

- **Part-locality, the record's first MUST.** Every answer about a node of part P, from a merged file, equals byte for
  byte the answer of P's file served alone, outside two fields: `knowledge_base`, and `across`, which holds
  everything other parts add, each item with its scope, under bounds of its own and a Truncation record of its own.
  *Amended* on 2026-12-14: each list of `across` is counted and cut on its own, under the answer's bound,
  `max_results`, with its own Truncation record in `across`, and is read further as the answer's own lists are. No
  request field sets it apart. `brief` carries `citers`, `bindings` and `also`; `citers` carries `citers` and `also`;
  `cites` carries `bindings` and `also`; `resolve`, `list` and `find` carry `also`. `hint` answers about no single
  part, and its item resolved through the home scope carries the other parts' scoped arguments as its own `also`:
  - `across.citers`: the foreign citations of other parts bound to the node `verified` or `verified-identical`, each
    with its verdict, for the latter both commits, and `title`, the citing Entry's title as its part's file gives
    it, as a citer of `cited_by` carries its own;
  - `across.bindings`: for each foreign Citation of the node, its verdict at the merge, with both commits where the
    table names them, and `title`, the title of its `target`, `null` where `target` is `null` or the node has none;
  - `across.also`: the other parts that declare a bare argument resolved through the home scope.

  Each item of `across.citers` and `across.bindings` carries `entry`, the Entry of the node it names by `address`, as
  every item naming a node does (ADR-12.2).

  **Why an item of `across` carries a title.** A bare Address in a list gives a reader no reason to open it. In a
  two-repository run of AC-576, in two sessions the Entry whose title restates the question stood in `across.citers`
  as a bare Address beside the one the model was reading, and neither model briefed it. The title counts toward the
  stamp's share (ADR-12.2), so `across` is cut by bytes sooner, and its Truncation record says so. **What breaks if
  this is wrong:** at the default share of 2 000 bytes, `across` holds fewer items in one answer, and an agent reads
  the rest with `list` and `offset`.

  So every count, cap, offset, score and Truncation record outside `across` is computed over P alone: `find` takes a
  scoped Registry and ranks over that part's corpus, a brief's coverage counts that part, and leaving another part
  out changes no byte about P outside `across`. The criterion is mechanical: for every tool and every Address, the
  merged answer less `knowledge_base` and `across` equals the single file's.
- **Coordinates.** An answer about one part's node carries that part's commit as `coordinate`. An answer about no
  single part (`hint`, `kinds`, and `find` over every registry) carries the merged file's content identity, and `tree`
  accepts `default`, a part's commit or the merged identity. *Amended* on 2026-12-14: for an answer about part P,
  `tree` accepts `default`, P's commit, P's content identity and the merged identity, and another part's commit is
  refused `E-KB-TREE`; for an answer about no single part, `default` and the merged identity.
  Two replicas serving two merged files answer page 1 and page 2 of one list from two files unless `tree` is passed:
  the User guide says so.
- **`knowledge_base`** holds the merged file's `sha256` and `identity`, `merger_version`, `home`, and the parts the
  answer read, each with its scope, content identity, commit, date, fingerprint and `withholds`, never the whole
  table. `kinds` lists every part first, then every part's registries, each with its scope. A part's date is how old
  that repository's knowledge is. No answer states an age (ADR-30.2.6).
  *Amended* on 2026-12-14:
  - **`sha256` names a file the engine read, never one it built.** Over a folder of one file it is that file's
    `sha256`; over a folder of several files no merged file exists and it is `null`, `identity` being the content
    identity. A zip built to be hashed would cost a cold start about half a second over Tessera's own two parts, and
    its deflated bytes depend on the zlib the platform links, so two replicas of one folder could stamp two values.
  - **The same fields, one part or several.** `identity`, `merger_version` and `home` stand in every answer over an
    import, of one file included (ADR-30.2.6).
  - **`kinds` over two parts or more** answers `parts`, each part's scope, `exported_as`, content identity, commit,
    date, fingerprint, publisher, `withholds` and `configuration`, then `registries`, each row with its `scope`, in
    the parts' order. `find` with no registry plans over every part's registries in that order, each with its scope,
    and a bare registry key several parts declare is refused `E-KB-AMBIGUOUS`.
- **`withholds`** is the read parts' in an answer, and the instructions say what a part whose `withholds` is `true`
  means (amended on 2026-12-16, ADR-30.2.6).
- **The import still judges nothing.** Every binding is the merge's. The engine reads each part through the seam of
  ADR-30.2.6 as it reads one file.
- **What breaks if this is wrong.** A second part plugged in reorders a first part's `find` hits, pushes its citers past
  a cap, or moves an offset, and nothing in the answer says why: the answer about one repository then depends on
  what sits beside it.

### 2.6. Plugging and unplugging

- **A part is left out by merging again without it.** Every Citation that bound into it becomes `unverified`,
  `no-part`, and no byte about another part changes outside `across` (section 2.5). *Amended* on 2026-12-14: where
  leaving it out leaves one part served, that part's answers lose their scope as well (section 2.4).
- **A file is swapped by replacing it in the knowledge folder** and restarting the engine, or by importing another
  by hand (ADR-30.2.7). Every answer carries the
  merged file's identity and the identities of the parts it read, and `README.md` names each part's commit and date,
  so an agent sees which knowledge it reads. A part member whose bytes
  differ from the digest `merge.json` names for it is refused `E-KB-MEMBER` before anything is served.
- **Each file carries its format**, and its first member says what it is (ADR-30.2.3), so a Tessera released before
  merges refuses a merged file rather than read it as one repository's.

### 2.7. A merged file read with no tool

An agent handed a merged file, without Tessera, reads its `README.md` first (AC-579). Fixed text with
tables the merge fills, in this order:

- what the file is: one table of the parts, each with its scope, project, commit, date, view, `withholds` and the
  pinned key's fingerprint, and that each part's own `README.md`, under `parts/<scope>/`, is its index;
- how to read an Address across parts: `<scope>::<Address>` names a part's node; a bare Address in a part's text is
  that part's own; a bare Address in a question, when several parts declare its prefix, is answered with its scoped
  candidates, never by choosing one, unless the file names a home scope, which it then names;
- the foreign citations: one row per line of `bindings.jsonl`, its part, its root, the Address as written, its verdict
  and both commits, with what each verdict lets an answer say (section 2.3);
- the rules of each part's own `README.md`, which hold inside it.

### 2.8. Import is read-only

- **Nothing writes into a repository.** A merge writes its `--out` file alone, and the engine of a knowledge folder
  writes its cache alone. No command copies a file's entries, names or text into a Registry, and over an imported
  Knowledge base every writing command and `check` are refused `E-KB-READONLY` (ADR-30.2.6).
- **A repository reaches another's knowledge through foreign citations** (ADR-33), judged by its own `check`; a merge
  composes files. Nothing else crosses.
- **What breaks if this is wrong.** An import that wrote another repository's entries into this one would make two
  copies of one text, each under another gate, and a merged answer would no longer be any repository's answer.

### 2.9. Several clones below a folder

ADR-37.2.4 refuses a session at a folder that holds several clones. A knowledge folder holding their exports is
the natural thing for such a session to read (ADR-30.2.7), and the engine serves it only where no clone is found.
Nothing more is decided here for it.

## 3. Why

- **Parts kept whole** keep each publisher's signature checkable inside the merge, and make leaving a part out an
  exact inverse: the merge adds bytes beside the parts and changes none of theirs.
- **Part-locality** is ADR-36's own pattern, which keeps `followed` apart from `hits` so that `hits` keeps one meaning:
  what another part adds stands beside the part's answer, never inside it.
- **Bindings computed once, at the merge**, keep the import a matcher. The merge is the one place where a Citation of
  one repository meets another repository's file, so it is the one place that judges it.
- **Identity binds, and the commit or the cited bytes decide.** The identity says which repository, which a scope name
  cannot. The commit, or the cited bytes, say whether the text the agent will read is the text that was cited.
- **A digest of the cited node in the citing file.** At another commit, the merge holds the target's node at that
  commit alone, and the cited node nowhere. A digest of its text, state, successor and names is the least that proves
  the two equal, and it is computed on the target side from served bytes, only for a node served whole, so no file
  carries a digest of bytes its view cut.

## 4. Consequences

- **The graph and the file gain the fields this record reads**: the fingerprint, each scope's fingerprint and tip
  date, the commit's date, each foreign Citation's `cited` and each node's `whole` (ADR-30.2.1, ADR-30.2.3,
  ADR-30.2.5). `tessr system identity` makes the fingerprint.
- **Not now: a pinned foreign commit.** An export of a release judges foreign citations at the other repository's tip
  of the day (ADR-33.2.4), so two releases of two repositories bind at one commit only when the cited one is exported
  at the tip the citing one fetched: each template exports at its own push, and no template triggers another
  repository's (ADR-30.2.7, amended on 2026-12-16). A pin per scope, `[scopes.<scope>] at = "<commit>"`, is for a release export, decided when one is asked
  for.
- **Use case 2 of RUL-197 runs on Tessera's two repositories** once the merge and the engine's import are built: each exported
  under its own view, merged, and read by an agent that holds neither (AC-576).
- **A merged file holds every part's bytes**, so it is as private as its most private part. Nothing serves it in this
  stage (ADR-30.2.7): whoever holds it reads all of it, and handing it on is handing on every part.
- **A Citation verified at an old tip binds `verified` only to a file of that commit.** A publisher who wants every
  Citation `verified` exports the cited repository at the tip the citing one fetched, by hand, into a file of its own;
  otherwise the identical-text rule binds what did not change, and marks what did.

## 5. Alternatives rejected

- **Binding by scope name**: the namesake, answered green.
- **Binding at any commit by Address alone**: a rewritten text quoted as cited.
- **Exporting the parts again into one flat file**: every publisher's signature lost, and leaving a part out no longer
  an inverse.
- **Binding at read time, per answer**: the import would judge, and two engines over one merged file could disagree.
- **Other parts' citers inside the part's own lists**: labelled by scope, they still change the part's counts, caps and
  offsets, so a part would answer differently by what sits beside it.
- **A merged file refused as an input**: the Founder's design makes several repositories one export plus a merge, so a
  merge of merges is the merge of their parts.
- **A bare id resolved in the first part, or in the part that shows the number**: a guess, and a leak of what a part
  withholds.
- **An age in the answers**: a clock's reading in the bytes, and another answer each hour from one file.
- **An import that writes entries into a repository**: two copies of one text under two gates.

## 6. Acceptance criteria

- AC-571 — A merge keeps every part's members unchanged and signed, is a function of its parts, and refuses a part its pinned key does not verify, or two parts of one identity not declared so
- AC-572 — A foreign citation resolves at the cited commit, or at another commit whose cited text and state are byte-equal, and is otherwise marked changed with both commits
- AC-573 — A foreign citation never binds a part of another identity, a part left out, a part that withholds it or cuts it, or two parts at once
- AC-578 — Asked bare of a merged file, an id, a name or a registry key several parts declare is refused with its scoped candidates, in the same bytes whatever the parts withhold, unless a home scope is declared
- AC-574 — Every answer about a part's node equals that part's file served alone, outside the stamp and what other parts add, and states each part's date, never an age
- AC-575 — An imported Knowledge base is read-only input: no merge or import writes into a repository, and a part changed inside a file is refused
- AC-576 — Tessera's two repositories, exported, signed and merged, answer Claude Code on the web, claude -p and an MCP-only client from the merged file alone, as their clones answer
- AC-577 — The public repository's file holds no byte of the private repository that the public tree does not hold itself
