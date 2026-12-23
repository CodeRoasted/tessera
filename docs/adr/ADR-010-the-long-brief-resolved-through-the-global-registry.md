# ADR-10 — The long brief, resolved through the Global registry

## 1. Context

An agent asking "what is X in this project?" today greps, misses things, and cannot tell what it
missed. Tessera's promise is a brief that is complete over what the repository declares,
deterministic, and honest about its edges, with no markers to add to the documents.

## 2. Decision

- **`tessr brief <argument>`, long first** (RUL-39): deterministic, byte-identical, stamped with the
  tree it read, with no markers in the documents. `--short` is the long brief with its coverage as counts;
  every byte it serves is the long brief's, or a count of it. The knowledge cache that was to extend it
  with agent-written gists is retired, nothing of it built.
  - **`--short` counts the neighbours too** (built on 2026-11-17; RUL-163.2). A node cited 1 226 times served a 185 KB
    brief in both forms, since `--short` bounded the coverage alone. Under `--short`, `== cites (n) ==` and `== cited
    by (n) ==` print, in place of their items, one line per Registry, `  <key>: <count>`, in key order by bytes, then
    `  not in a numbered document: <count>` for citers outside every Registry, a count of zero printed by no line; the cites
    count the distinct nodes cited, a name counted under the Global registry's key, and the citers count the citing
    lines. `== cited from outside its cite-from policy (n) ==`, printed only when there are any, is counted the same
    way. The brief then ends with one `list:` line per counted block, in block order, before the coverage's:
    `list: tessr brief <address> --list cites`, `list: tessr brief <address> --list cited-by` and, with that block,
    `list: tessr brief <address> --list outside-policy`.
  - **A Citer with no Address is `not in a numbered document`** (decided and built on 2026-11-30). The long brief
    prints such a Citer `<path>:<line> · not in a numbered document`, and `--short` counts them `  not in a numbered
    document: <count>`: `docs/glossary.md:5 · not in a numbered document`, `  not in a numbered document: 126`. A row
    of a Declaring file is one of them, and that row is a Global entry, so the words `not a registry entry` said of
    an Entry that it is none, on the screen where the guide defines it. The words are true
    of every Citer they label, a file of no Registry, a file no Ledger row resolves to and a row of a Declaring file,
    and they say why the line shows a path where others show an Address. `--json` is unchanged. **What breaks if
    this is wrong:** one screen gives Entry two senses, and a reader
    who trusts the output takes a declared name's row for something no Registry holds.
  - **Those lines page as the MCP door does.** `tessr brief <address> --list cited-by [--offset <n>]`, and `--list
    cites`, print that block alone, its stamp first, the items at positions `n` to `n + 99` of the long brief's order,
    each in the long brief's form, then `next: tessr brief <address> --list cited-by --offset <n + 100>` while items
    remain: the bound of 100 and the offset of the MCP door's Truncation record (ADR-12), whose `brief` tool's `list`
    takes `cited_by`, `cites` and `outside_policy` for the same pages. `--list` with `--short` is refused
    `E-CLI-USAGE`, as the MCP door refuses `list` with `short`. A page counts citers, never group headers: its items
    are the block's citers flattened in the long brief's order, and the text prints, above the first item of each
    group the page holds, that group's Address line, so every page reads alone. The MCP door pages the same
    flattened order, each item carrying its cited `address`.
  - **The Registry of every neighbour, in the JSON** (built on 2026-11-17). Every item of `cites`, `cited_by` and the
    outside-policy list carries `"registry"`: the key of the Registry whose Entry it is, the Global registry's for a
    name, `null` for a file of no Registry. An agent routes on it, and the short JSON's counts are computed from it.
    `brief --short --json` is the long JSON with the coverage's counts (above), and each of `cites`, `cited_by` and the
    outside-policy list replaced by `{"total": <n>, "counts": [{"registry": <key or null>, "count": <n>}, …]}`, the
    counts in the text's order, and `"list"` holding the `list:` commands in order.
  - **`--short` outlines the node's text** (built on 2026-11-18; RUL-165.3). After the neighbours were counted, the
    short brief of a long Entry still printed its text whole, 66 KB of a private repository's 152 KB `ADR-6`. Under `--short`,
    `== text ==` gives way to `== outline (<k> sections) ==`: one line for the node, then one per heading the node
    holds that its Document form addresses, in document order, indented two spaces per level below the node,
    `<address> · <title> · lines <a>-<b> · <n> bytes`. A list item is not listed: an Entry of the default form has one
    Address per item, and the outline would grow with them. The line and byte ranges are those `tessr resolve` gives
    for that Address, the node's bound range under A17, and `<n>` is its end less its start in bytes; `<k>` counts the
    heading lines below the node's own. The text is the long brief's alone, and each outlined Address is briefed for its
    text. The short brief's last line is then `list: tessr brief <address>`, once, naming the long brief, whatever else
    it counted. A row, and an ended node, keep their text: the outline replaces the text only for a node of an Entry
    document, the Entry or one of its sections; a File registry's or the Global registry's row keeps its one line, and
    a retired or removed node keeps its marked text, since `tessr resolve` gives it no range. `--json` replaces `"text"` with `"outline"`, a list of `{"address", "title", "depth", "lines": [a, b],
    "bytes": [start, end]}` in the text's order, depth 0 for the node.
  - **The short brief of a row lists what the row cites** (decided and built on 2026-12-11). A row has no heading to
    outline, so its short brief served its one line and counted its cites: a map for a document, an answer for a row.
    In a measurement on 2026-12-11 of agent sessions over this repository with the plugin, the agent read the gold file
    after the brief in each of the 15 sessions whose brief was an outline, and in none of the 9 whose brief was a
    declared name's row alone; one of those answers missed the point that only the guide section the row links to
    holds. Under `--short`, for a row node (a Global entry's row, or a File registry's table row), `== cites (n) ==`
    lists its items in place of the counts, one line per distinct Address the row cites, in the order of its first
    occurrence in the row, the node's own Address left out of the list and the count: `<address> · <title> ·
    <registry> · <path> · lines <a>-<b> · <n> bytes`, the ranges `tessr resolve` gives, `<n>` the end less the start.
    An item `tessr resolve` gives no range, a retired or removed node, reads `<address> · <title> · <registry> ·
    <state>`. No `list: … --list cites` line is printed for a row, since nothing of the list is left out. `cited by`
    and the outside-policy block stay counted, and a document's short brief does not change. `--json` gives the row's
    `cites` as a list of `{"address", "title", "registry", "state", "path", "lines": [a, b], "bytes": [start,
    end]}`, without `lines` and `bytes` where no range is given; the MCP door's `brief` with `short` serves the same
    JSON, under its bounds and Truncation record. **Why the two sides differ:** what a row cites is bounded by the row,
    one line its authors wrote; what cites it is bounded by nothing (the name `Ledger` has over a thousand citers). **Why
    ranges and not text:** the agent reads the cited lines where they are written, as it reads an outlined section;
    serving their text would be an answer without its source (ADR-22.5). **What breaks if this is wrong:** if agents
    still answer from the row, a name's short brief is a few hundred bytes longer for nothing, and the wording that
    tells the agent the brief is a map (ADR-12.2, ADR-22.2) is what was missing; if agents read each cited item whole
    rather than its range, a question about a name costs a file read, a whole glossary for a cited name.
    **Four edges, settled on 2026-12-11** (decided with the build): (1) *Which nodes are rows* follows the node's
    Registry, never its content: a node of the Global registry, or of a File registry whose rows are a table, of this
    repository or of a Scope. A row that cites nothing prints `== cites (0) ==` with no line, and its JSON `cites` is
    `[]`, so the shape of `cites` is a function of the Registry alone. (2) *A cite that does not resolve* (a number
    never granted, a section that does not exist) keeps the long brief's form, `<address> · <code>`; its JSON item
    holds `address` and `code`, its `title`, `registry`, `state` and `path` null. It is listed, never dropped: the
    agent learns the row points nowhere before it reads. (3) *A node with no title in the tree* is printed without the
    title field, and its JSON `title` is null, never an empty string. (4) *A foreign cite* (ADR-33.2.9) is written with
    its Scope, `<scope>::<address>`, its Registry `<scope>::<key>`, and the path and ranges `tessr resolve
    <scope>::<address>` gives, which are in that Scope's tree, not in the working tree; its JSON item carries `scope`.
    **What breaks if (4) is wrong:** an agent that reads the path in its own working tree reads nothing, or a file that
    shares the path; the Scope written on the line, and `brief <scope>::<address>`, are how it reads the right one.
  - **A cited node shows the values its Entry declares** (RUL-198, AC-draft-6f2646-1). Its line in `== cites (n) ==`
    ends, after the state, with each `enum` field that its Entry writes, `<name>: <value>`, as a hit of `tessr find` does (ADR-36.2.6).
    A reader of a decision then sees which of its criteria are postponed (ADR-1.2) without opening them. The short
    brief, which an agent reads first, counts each value on the Registry's line. The JSON, the MCP door and the hover
    card carry the same values. Only an `enum` is shown: a date or a list of addresses would lengthen every line and
    says nothing of the Entry's state. **What breaks if this is wrong:** a Registry with many `enum` fields gives long
    lines.
- **Resolution through the Global registry, never by guess.** An argument that parses as an Address of a
  declared prefix is that Address. Otherwise it is matched against the names of the Global registry (ADR-23): the
  same name, then a name with the same slug. Otherwise `E-BRIEF-TERM`, stating the Global registry searched and its
  count of bound names; with no Global registry declared, its `next:` is `brief an address, or declare a [global]
  table in .tessera/registries.toml`. Resolution never follows a near match, and titles of entries are never matched
  as names. A declared name no Ledger act binds is refused `E-ENTRY-UNREGISTERED`.
- **"Did you mean"** (RUL-140): a resolution refusal names the nearest
  addresses to ask for, by Address and title only, never their content, and never resolving one; the
  exit stays 1 and the refusal's facts come first. It answers `E-RESOLVE-UNKNOWN` (allocated numbers at
  Damerau–Levenshtein distance 1 on the digit string, then by numeric distance, then by number),
  `E-RESOLVE-SECTION` (the Entry's descendants whose last segment is at distance 1 from the argument's or
  whose title slug equals it, otherwise the Entry's top-level sections in document order),
  `E-RESOLVE-ADDRESS` (declared prefixes equal under case folding or at distance 1), and `E-BRIEF-TERM`
  (the names of the Global registry, below, and entries whose title slug equals the argument's slug; and
  `E-RESOLVE-ADDRESS`'s candidates for the same argument, since an Address typed with an undeclared or lowercased
  prefix reaches `brief` as a term miss). At most 5, in each refusal's order of
  nearness (a case-folded equal Address first), ties broken by Address in UTF-8 byte
  order; a retired number is suggested labelled `retired`, with its successor when the Ledger records one (ADR-5.2). Distances are computed over the code points of
  slugs from the pinned slug function, never an embedding and never the interpreter's Unicode tables.
- **A near name is suggested.** `E-BRIEF-TERM`'s candidates include the names of the Global registry: every name and
  alias of the Judged tree's name set (ADR-23), near the argument when their slugs are at distance at most 1 for a
  slug of up to 5 code points and at most 2 above, or one slug's hyphen-separated tokens are contained in the
  other's; each Entry once, by its nearest name, titled by its
  primary name and labelled as a number is when its Entry is retired. The refusal's `next:` conditions the mint on
  its suggestions, as it does for every suggestion: `if you meant NAME-1, tessr brief NAME-1; else tessr mint <key>
  "Ledgerz"`, or `if you meant ADR-4 or NAME-1, tessr brief <that address>; else …` for several; a refusal with none
  names the mint alone. The Prompt hint's near class reads the same candidates (ADR-22). **Why:** an agent follows
  `next:`, and a mint of a typo grants a number for good and declares a name that cites wherever prose writes it;
  the brief of the name meant comes first, and a reader who meant a new name still has the mint. **What breaks if
  this is wrong:** `tessr brief Ledgerz`, one letter from the declared name `Ledger`, suggests nothing and names
  only the mint of `Ledgerz`.
- **What the long brief holds**:
  1. the node: Address, title, Registry, path and lines, state, and its full text verbatim (for a
     table row: the table's header and delimiter rows, then the row's source line);
  2. cites, one hop out: every Citation inside the node, with title, Registry, location and state;
  3. cited by, one hop in: every Citation of the node or of any Address inside it, grouped by cited
     Address, each Citer with its Address and title, or its path marked as outside every Registry;
  4. coverage, what the brief does not contain: the addresses beyond one hop; for a Global entry, the case
     variants of its names (outside the node, in every tracked regular file, markdown code included, with word
     boundaries read from the pinned Unicode 15.0 table), a line that cites the Entry, by its Address or by a
     declared name, being a Citer and never also a case variant; entries with an equal title; the files outside the
     Citation scope and, for a Global entry, how many hold a case variant.
- **A declared name is an edge; any other mention is not** (ADR-23): a name of the Global
  registry, written in markdown prose in its declared case as a whole word, is a Citation of its Entry
  and is listed under cited by; a case variant of a declared name ("ledger" for "Ledger") is listed in the
  coverage, never as an edge.
- **The Coordinate stamp**: `commit <sha>`; or `worktree at <HEAD>` / `staged at <HEAD>`, the count
  of paths that differ and a digest of their bytes. No wall-clock, no absolute path, no locale.
- **A retired or removed node's brief prints its last text, marked by its state** (from a review of
  UG-16.2 and UG-13.1). Its node line carries the state, `retired` or `removed`, and lists its citers. Its text is
  read from where the node last stood:
  - **In the Judged tree**, for a retired file still at its recorded path or a retired row its file still holds,
    when no first-parent commit of the Judged tree's history deleted that locator: the bytes of its range, under
    `== text (retired) ==`, with its cites, which `check` judges as every Citation of the tree.
  - **Gone from the tree**: the bytes of its range in the newest state of the Judged tree's history that holds its
    locator (the index, then the first-parent commits; for a removed node, the first parent of the removing
    commit), under `== last text, commit <sha12> (retired) ==` or `(removed by <sha12>)`, with no cites: that text
    is in no tree `check` judges. `--json` carries it as `node.text`, with `node.text_from` naming the commit (or
    `index`), `null` for a text read from the tree, and `node.removed_by` naming the removing commit. Read from the
    index, the head says `index` in place of `commit <sha12>`; a removal not yet committed has no removing commit,
    and its head says `(removed)`, `node.removed_by` `null`. **A retired Entry's locator, once deleted, is no longer
    its own**, whatever the tree holds there now: a row of another term minted under the same key, or another
    Entry's file moved onto the path, which the judge reads as that Entry unbound (UG-9.2). Bytes at a recorded
    locator are a retired Entry's only while no commit has deleted it; a deletion ends them as surely as a removal
    does, and nothing after it can be told from the Entry by bytes and path alone. So the retired Entry is gone from
    the tree, and its text is read at the first parent of the newest first-parent commit that deleted its locator,
    the state its own document last stood in, never the bytes that took its place. When no state of that history
    holds the Entry's own range, there is no text section, and `node.text` is `""`: no text exists, which `null`, kept for a
    shallow clone, would not say.
  - **Beyond a shallow boundary**: no text, and the line `last text: needs history this shallow clone lacks
    (git fetch --unshallow)`; never another commit's text.

  When the Ledger records a successor, the node line is followed by the chain and `next: tessr brief <last>`
  (ADR-5.2). `resolve` of a removed id still refuses `E-RESOLVE-REMOVED`: it answers where a node stands, and a
  removed node stands nowhere. `brief` of a removed Entry's Address with segments answers as `brief` of a retired
  Entry's does, never `E-RESOLVE-REMOVED`: a task may cite a closed task's section, and that Citation resolves, so
  its brief must read. **What breaks if this is wrong:** with no text, a reader who retires a glossary,
  or closes a task another task cites, loses what the term meant or what the task said, and the definitions are
  one `git log` away for someone who knows to look, never for an agent reading `brief`.

## 3. Why

- A brief can only be complete with respect to what the repository declares; the Global registry's names are the
  declared vocabulary, so a word outside it is an undeclared one, and the answer says so instead of
  searching prose. A suggestion presented as an answer would be read as a fact, so a suggestion is
  never an answer: it names what to ask for, by Address and title, and the agent must ask again.
- The refusals agents hit are mostly term misses: in 17 agent sessions recorded on 2026-10-26, 11 of the 15
  refused calls were `E-BRIEF-TERM`, so a "did you mean" that skipped term misses would miss most of
  its use (RUL-140).
- The coverage section makes the brief's edges visible: an agent knows what it did not get.
- Markdown code is counted for case variants because a case variant is reported, never refused, so the reason
  code is excluded from citations does not apply.
- Python's own `\w` follows the interpreter's Unicode version, so two clones on two Pythons would
  print two briefs; the pinned table removes that.
- A table row is printed once, as its own table's lines, and `--json` carries no copy of its cells: a
  copy reduced to plain text is not the file's bytes, so a quote drawn from it fails a byte check, and
  the MCP door serves this JSON to the agents that quote most. A consumer that wants each cell under its
  header splits the row's line by GFM's cell rules.
- A title loses only the `<id> — ` lead that `tessr mint` writes: Tessera strips only bytes it wrote,
  since guessing another project's separator would be inference.
- A declared name with no Ledger binding is told to adopt, whatever this clone's Ledger view: a declaring row states
  no number, so the fetch that a number above the view calls for never applies.

## 4. Consequences

- **A term's citers are what its declaration signs for**: a Global entry's citers are the citations
  of its Address and of its declared names (ADR-23), so they grow as names are declared and as prose
  writes them in their declared case; a row of any other File registry is cited by its Address only.
- **One hop only**: no multi-hop brief; the coverage counts what lies beyond.
- **The neighbours carry titles and addresses, not text**, in the short brief too.
- **A suggestion can be wrong**: the nearest Address by spelling is not the intended one when two terms
  are spelled alike. It is mitigated, not removed: no suggested text is shown, and the agent must ask for
  the Address it chose.
- **The text output lists at most 50 locations per coverage line**; `--json` lists every one.

## 5. Alternatives rejected

- **Count every exact-word use of every declared word as a Citer, whatever its case.** The brief would fill with
  false edges from ordinary words. An edge is made only by a name its declarer signed for (ADR-23).
- **Fuzzy or near-match resolution.** A guess presented as an answer.
- **Suggestions by embedding similarity.** A model has a version, so two clones would suggest two
  lists; the pinned Unicode lesson applies to it twice over.
- **Suggestions for Address misses only.** They would serve 4 of the 15 measured refusals.
- **Markers in the documents** to delimit what a brief holds. Markers reduce adoption; the markerless
  default works on any repository on day one.

## 6. Acceptance criteria

- AC-78 — The long brief
- AC-78.b — A table row printed once
- AC-79 — Deterministic and stamped
- AC-80 — Coverage
- AC-81 — No guess
- AC-82 — Brief of a commit
- AC-82.a — Retired node
- AC-156 — Did you mean, an unknown number
- AC-157 — Did you mean, an unknown section
- AC-159 — Suggestions are deterministic
- AC-199 — The short brief's coverage as counts
- AC-293 — Did you mean, a name: a term refusal suggests near names of the Global registry, and its next line names their brief before the mint
- AC-547 — The short brief of a row lists what the row cites, each with its title, Registry, path, line range and byte range
- AC-draft-6f2646-1 — A brief and a hover card show the enum values a cited node's Entry declares, such as postponed, beside its state
