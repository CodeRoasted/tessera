# ADR-draft-f705a4-1 — A prefix may hold one dash, and no id is read with a hash or in lower case

## 1. Context

A Registry's prefix is one capital letter, then at most seven capitals or digits (ADR-4.2). Two of the thirty projects
of the adoption study write ids whose prefix holds a dash: `MASTG-TEST-0058` in seven series, `WSTG-INFO-02` in
thirteen. Such a prefix is refused, `E-CONFIG-SCHEMA`. The part after the dash, declared alone, reads nothing, since a
token never starts after a dash (ADR-7.2). Every id Tessera prints is then one its project never writes.

The study also counted two spellings no ruling names: `RFC #1`, and the prefix in lower case, `rfc-1`.

The figures are a prototype's, run on 2026-12-23 over the pinned clones with the engine's own scope and segment scan:
`studies/adoption/designs/spelling_count.py`. Nothing here is built.

## 2. Decision

- **A prefix is one part, or two parts joined by one dash.** A part is a capital letter, then at most seven capitals or
  digits: `^[A-Z][A-Z0-9]{0,7}(-[A-Z][A-Z0-9]{0,7})?$`. It holds for `registries.<key>.prefix` and `global.prefix`.
  No key is added.
- **An id has one reading.** Each part begins with a letter, and the number with a digit, so the number is what follows
  the first dash that a digit follows. `MASTG` and `MASTG-TEST` may both be declared: `MASTG-5` is an id of the first,
  `MASTG-TEST-5` of the second, and no text is an id of both. A Provisional id is `MASTG-TEST-draft-<clone>-<k>`: its
  `draft` is lower case, so no part is ever read there.
- **A prefix is read whole, by one grammar.** One definition of the grammar serves every reader: the configuration, the
  token, the Address, a Provisional id and its file name, a label's identity field, the drafts' evidence, the prompt,
  the Knowledge base, and the name of a floor's ref (ADR-13.2). No reader takes the text before the first dash for the
  prefix, and none tests whether an id begins with a prefix and a dash.
- **The boundaries of a token do not change** (ADR-7.2). A token is not preceded by a dash, so `INFO` never reads
  `WSTG-INFO-02`, and an undeclared `MY-ADR-12` cites nothing.
- **A foreign Address with such a prefix is read after a declared Scope alone**, as RUL-203.6 reads one without a
  separator. After any other word it is no token, and never `E-CITE-SCOPE`.
- **The Prompt hint reads such a prefix only where it is declared**, or a Former prefix. Any other span of that shape
  stays the text it is today.
- **The drafts propose such a prefix on two proofs alone**: a file's name in the folder states it, or a link whose text
  holds the token lands on the file of that number. Three distinct numbers, which prove a prefix of one part
  (ADR-26.2.26.2), prove nothing here. Where a link's text holds `WSTG-INJT-16`, the drafts read that prefix whole and
  never propose `INJT`.
- **The schema absorbs it** while no release carries the schema (ADR-1.2). An older build of that schema refuses the
  value at its key and misreads nothing. Once a release carries it, the change is a bump.
- **`#` and lower case are read by no Registry.** `RFC #7`, `RFC#7`, `rfc-7`, `rfc 7` and `rfc7` cite nothing, no key
  reads them, and no finding names them.

## 3. Why

- **It is the smallest change that prints what the project writes.** The prefix is the one place that says how an id
  is written, so the mint, the file name, the refusals and the Citation follow from it.
- **It adds no false reading where it was measured.** With the declared prefixes, 3,725 tokens are read in mastg and
  465 in wstg. Every one names a document of its series, and none runs on into a file name.
- **Read whole, or an identity is lost.** The build reads a Former prefix by the beginning of the text. For a Registry
  that went from `MASTG` to `MASTG-TEST`, the natural change, it reads `MASTG-TEST-5` as `MASTG-TEST-TEST-5`.
- **The floor keeps the promise.** A ref whose name is no prefix is no floor and is ignored (ADR-13.2). If the
  configuration took the dash and the reading of floors did not, a purged Registry declared again would grant its old
  numbers a second time.
- **The drafts' proofs.** `ML-DSA-44` and `ML-DSA-65` are algorithms, and cosmos-sdk holds records 44 and 65.
- **`#` adds little beside the links.** 238 tokens in four projects, all true; 196 stand in a link or its label, so
  the link says what they cite. 46 name a number that has no document.
- **Lower case is not prose.** Outside peps, 185 of 232 tokens are labels of reference links, which no reader sees. In
  swift-evolution `[se1]` to `[se8]` number the links of one page: 20 tokens would cite proposals 1 to 8, with no
  finding. In peps they are file names and anchors.

## 4. Consequences

- **What breaks if this is wrong.** A reader left on the old grammar misses the ids, or reads another Registry's. The
  criteria name each reader, so a copy of the grammar that was missed fails a test.
- **The number is printed without its zeros** until `id_width` is built (RUL-199.7): `MASTG-BEST-76`, where the
  site's macro wants four digits. This record is worth building after it.
- **It makes neither project fit alone.** mastg keeps its series in several folders each, and wstg renumbers.
- **A stated limit: one dash, and parts of eight.** `MASVS-RESILIENCE-1` stays unread. Its documents are in a
  repository that was not studied. An edition inside the id, `WSTG-v42-INFO-02`, is no prefix.
- **Beside a Registry written without a separator** (RUL-203.5), a prefix that begins with that Registry's prefix and a
  digit is refused, `E1-X` beside `E` as `E1` is: `E1-X-5` would hold a token of `E`.

## 5. Alternatives rejected

- **A second key that names the cited prefix**, `cite_prefix = "MASTG-BEST"` beside `prefix = "BEST"`. Tessera would
  print an id the project never writes, and each prefix would have two names to keep unique.
- **A head shared by the repository**, `id_head = "WSTG"`. It saves five letters in each of thirteen tables, and costs a
  second place to read an id from.
- **A token that may start after a dash.** `INFO` would read `WSTG-INFO-02`, and also every `X-INFO-2` of another body.
- **Any number of dashes.** No project of the thirty has a series with two.
- **A value of `cite_separator` for `#`.** The key holds one value, and the projects that write `#` write the space too.
- **Case folded in tokens.** The false readings above, and a prefix would no longer be what tells an id from a word.

## 6. Acceptance criteria

- AC-draft-f705a4-2 — A Registry whose prefix holds a dash has its ids granted, written, cited and drafted under that prefix, in every answer
- AC-draft-f705a4-3 — A prefix is read whole: a prefix that begins with another declared or former prefix is never read as it
- AC-draft-f705a4-4 — A floor under a prefix that holds a dash is read, so a number purged under it is never granted again
- AC-draft-f705a4-5 — A foreign Address whose prefix holds a dash is read after a declared Scope alone
- AC-draft-f705a4-6 — A prefix of any other shape is refused, and the drafts propose a prefix with a dash only when a file's name or a link states it
- AC-draft-f705a4-7 — A repository that declares no prefix with a dash gets the answers it had
- AC-draft-f705a4-8 — An id written with a hash or in lower case cites nothing, and no finding names it
