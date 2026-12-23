# ADR-36 — tessr find: one Registry a query, narrowed in four stages by what its configuration declares, in a repository or over a Knowledge base file

## 1. Context

An agent that must learn what a repository has decided about a task starts from words, and often holds no id. Tessera
gives it three reads. `brief` answers an Address it already has. `list` and `hint` answer titles. Past a title, the
only read is a whole Entry, and a decision record of this repository holds 32 685 characters at the median (ADR-35.1).
So the agent runs grep, which answers lines cut out of their node: a line has no Address, no state and no successor,
and nothing says whether the Entry it stands in was retired.

Over a Knowledge base file there is no grep. RUL-157, point 1, gave the second floor a hint and a title lookup and no
search of text, for two reasons that ADR-30.5 records: a search invites an agent to quote fragments out of their
nodes, and its ranking would be a judgement no criterion pins.

A Registry already declares most of what a reader wants to narrow by:

| Declaration | What it states | Decided in |
|---|---|---|
| the Registry form | each Entry's number and title | ADR-4.2, ADR-9.2 |
| the Document form | the sections inside an Entry, each with an Address | ADR-4.2 |
| the Entry shape | the sections and the fields an Entry holds, each field with a kind and its values | ADR-21.2 |
| the Ledger | each number's state and its successor | ADR-2 |

A read that filters on those four, and searches text only inside what they select, returns every hit in its node, with
its Address and what its Registry declares about it. It can be bounded and ordered by rules a test pins, and it needs
nothing a Knowledge base file cannot carry.

The measurement behind this record is the briefing measurements of December 2026: an agent briefing a task, on this
repository's own records and on a public corpus of numbered documents that Tessera was not written for, with a
prototype of the read below. What they support is in section 2.1, and it is less than "better than grep".

## 2. Decision

Decided (RUL-198). Built, in a clone and over an imported Knowledge base: the read of sections 2.2 to 2.8, at the
command line and through the MCP door. Not built: `--follow`; and the ranked search, which is what this section says of
the words of a query, of `--all`, of the order in rank, of the marks of a partial match and of section 2.12
(AC-draft-5a42b7-1 to AC-draft-5a42b7-6).

### 2.1. What `find` is, and what it claims

- **A read of one Registry.** `tessr find <registry>` narrows that Registry in four stages, each one filtering what
  the stage before kept, and each read from one declaration:

  | Stage | Reads | Filters on |
  |---|---|---|
  | 1 | the Registry form | the Entry's number, and its title |
  | 2 | the Document form | the parts of an Entry: a section, a heading, a depth, a kind |
  | 3 | the Entry shape, and the Ledger | a declared field's value; the state; the successor |
  | 4 | the text of the parts kept | words, which also rank what they keep, or one pattern |

- **It exposes nothing that is not declared.** A filter names a number, a title, a section, a field or a value that
  the Registry's configuration declares. A field or a value it does not declare is refused before any text is read,
  and the refusal names what is declared (section 2.8).
- **One Registry a query that filters; words alone may read every Registry.** A query that filters by stages 1 to 3
  names one Registry. There is no second Registry and no OR between two predicates: an agent runs the command again.
  Filters of different options intersect, and a repeated `--section` or `--kind` unites.
  - **Words with no Registry.** A query that names no Registry and writes words or a pattern reads every declared Registry and
    ranks its passages as one list. On the MCP door it is `find` with `words` or `regex` and no `registry`. On the
    command line it is `tessr find --every-registry <word>…`, where every operand is a word, since a word may also
    be a Registry's key.
  - **Stage 4 alone.** A filter of stages 1 to 3 (`--n`, `--title`, `--section`, `--heading`, `--depth`, `--kind`,
    `--where`) reads one Registry's declarations. With no Registry it is refused `E-FIND-REGISTRY`, and so is a
    query with no Registry, no word, no pattern and no `--plan`. `--all`, `--follow`, `--plan`, `--list`, `--order`,
    `--offset`, `--max-results`, `--max-bytes` and `--tree` keep their meaning.
  - **The order is section 2.7's.** Across registries, Address order takes the registries in the order `kinds` lists
    them, then each Registry's numbers, then the bytes. A word's weight is counted over every declared document of the
    tree, so two passages of two registries compare as two passages of one. Over a merged Knowledge base, `kinds` lists
    each part's registries in the parts' order, and each hit's weights are counted over its own part (ADR-38.2.5). The
    hits of one part therefore keep among themselves the order that a query of that part alone gives them, and the
    answer, which is about no single part, carries the merged file's content identity as its coordinate.
  - **The answer is section 2.6's**, with `registry` `null` and the first row of `stages` counting every Registry,
    its filter `every registry`.
  - **Each hit names its Registry.** Each hit of every `find` answer carries `registry`, its Registry's key. A
    narrower query takes the key, which the prefix does not always spell: the key `kb-guide` has the prefix `KBG`.
    Over a merged file of several parts, `registry` is scoped, `<scope>::<key>`, in every answer, the hits of a query
    of one scoped Registry included, so a hit's `registry` is always the argument `find` takes in that source
    (ADR-38.2.4). It is measured as ADR-12.2 measures an Address, counted as its part's own Scope writes it in every
    source, so a merged answer and its part's file served alone cut at the same unit. **Not chosen: scoped in an
    answer over every Registry and bare in one over a single Registry.** One field would then hold two forms in one
    source, and a bare key copied from a hit over a merged file is refused `E-KB-AMBIGUOUS` where two parts declare
    it, as both of Tessera's parts declare `lexicon`. **Nor scoping after the fit**: the stamp's share would absorb
    bytes the fit never counted, and the 50 000-byte guarantee would not hold.
  - **`--plan` with words and no Registry** lists every Registry with its declarations, as it does with no word, and
    then the query's rows. It returns no text.
  - **Why.** "One vocabulary to refuse against" (section 3) holds for stages 1 to 3, each of which reads a
    declaration. It does not hold for stage 4: a word means the same in every Registry, and the weight that ranks it
    is already counted over the whole tree. In a two-repository run of AC-576 (54 agent sessions), 28
    sessions sent words with no Registry, and all 29 of those calls were refused. Four of them missed the expected
    Entry, and in none of the four did a later call search the Registry that held it. For two of those four, the
    refused words, asked of that Registry, return the expected Entry as the first hit. That they rank first across
    every Registry is inferred, not replayed. For the other two, the words, asked of that Registry, return another
    section of the same Entry and not the expected one.
  - **What breaks if this is wrong.** A list ranked across registries puts a passage of one Registry above the
    answer in another. An agent that takes the first hit as the answer then answers from the wrong Registry, and a
    large Registry can fill the 12 results. A hit names its Registry, and the cap's Truncation record counts what it
    held back, so the agent can see both. Narrowing the query to one Registry is then one more call.
- **No implicit filter.** A stage the caller did not write filters nothing. A retired Entry is a hit unless the query
  says `--where 'state = active'`, and every hit prints its state and its successor. Under a hidden default, a query
  about why something was dropped finds nothing, and nothing says a filter ran.
- **It is an engine read**: one read row of the endpoint table (ADR-3), `POST /v1/find`, opened to the command line
  and to the MCP door, over a clone and over an imported Knowledge base alike (section 2.10). It carries a Coordinate stamp, writes
  no file, no Ledger and no ref, and never fetches.
- **What it claims** (RUL-198):
  - read under the same reporting rules, `find` is as accurate as grep, and no more accurate. This was measured with a
    search that wanted every word and found it anywhere in the text. For the ranked search the claim waits for the
    measurement of section 4;
  - it works on any repository Tessera reads, and on a Knowledge base file with no repository behind it;
  - it filters by what the configuration declares, and by nothing else.

  The reporting rules are what an agent is told to check before it reports that an Entry binds a task or that two
  sentences conflict. The measurements gave both agents the same rules, so they show nothing about `find` making an
  agent's judgement better. What `find` adds is on each hit: its Address, its state, its declared values and a bound.
- **Where grep stays.** Code, tests, configuration and workflows; prose no Registry declares, such as the README, the
  licence and the files under `citations.exclude`; history; another repository's entries. `find` refuses a path and
  says that grep searches it.
- **Three words this record uses are no declared names**: part, passage and hit. The Lexicon declares a name when the
  build that prints it ships, since a declared name enters the words `tessr` ships.

### 2.2. Entries, parts and passages

- **An Entry** is one allocated number of the Registry, as `list` answers it.
- **A part** is one addressed node of an Entry, the Entry itself included, with its own text: the node's bytes less
  the bytes of its child nodes. Every byte of an Entry belongs to exactly one part, the deepest node that holds it.
  A part has:
  - a kind: `entry` for the Entry's own part, which `resolve` answers as `root`, and `heading` or `item` as
    `resolve` answers a section;
  - a depth: 0 for the Entry, 1 for its direct children;
  - an Address, the one a brief or a Citation takes.
- **A passage** is the review packet's unit (ADR-35.2.3): a run of non-blank lines inside one part, split by that
  section's rule. One rule serves the packet and `find`, so a passage a review quotes is a passage `find` returns.
- **Stages 1 to 3 select parts, and stage 4 selects passages inside them.** Every answer counts entries, parts and
  passages after each filter (section 2.6).

### 2.3. The command

```
tessr find [<registry>]
      [--n <ranges>] [--title <pattern>]                                1  the Registry form
      [--section <selector>]… [--heading <pattern>] [--depth <ranges>] [--kind entry|heading|item]…
                                                                        2  the Document form
      [--where '<predicate>']…                                          3  the Entry shape, and the Ledger
      [<word>… | --regex <pattern>] [--all]                             4  content
      [--follow cites|citers|both]
      [--plan] [--list] [--order rank|address]
      [--tree <tree>] [--offset <n>] [--max-results <n>] [--max-bytes <n>] [--json]
```

`<registry>` is a Registry's key or its prefix. Both are declared, so neither is a guess. `--tree` is `worktree` by
default, as for every read.

**Stage 1, the Registry form.**

- `--n` takes numbers and ranges: `10..20,35,40..`, and `..20`. A number is read as a file name writes it, so
  `010..020` is 10 to 20. The number is the one field every form has: a file-name template holds one number field,
  and a row syntax one `{id}`.
- `--title` takes a pattern over the Entry's title as `list` answers it: the root heading less its id, or a row's
  `{title}`. It never reads the `{title}` part of a file name. ADR-4.2 never compares that part, so a retitled
  document keeps its old file name, and a filter on the file name would find a document under a title it no longer
  has. An Entry with no title matches no pattern, and the filter's row counts the untitled entries.

**Stage 2, the Document form.**

- `--section <selector>` keeps a node and everything under it. The selector is what follows the id in an Address
  (`2.6`, `specification`, `specification.parameters`), or a section title the Entry shape declares, written as
  declared (`Decision`, where the shape declares `label = "2"` and `title = "Decision"`).
- `--heading <pattern>` keeps each heading whose title matches, and everything under it.
- `--depth <ranges>` keeps the parts at those depths. Depth 0 is the Entry's own part, its lead.
- `--kind` keeps the parts of that kind.
- A Registry of table rows has no part below the row (ADR-9.2), so every stage 2 filter on one is refused.

**Stage 3, the Entry shape and the Ledger.** One grammar for every predicate:

```
predicate = <name> <operator> <value>
          | <name>                      the field is written
          | !<name>                     the field is not written
name      = a field the Registry's shape declares, spelled as declared | state | superseded-by
```

| Kind of the name | Operators | Value |
|---|---|---|
| `enum` | `=` `!=` `in` | one of the declared `values`; `in` takes several, separated by commas |
| `date`, `granted` | `=` `!=` `<` `<=` `>` `>=` | `YYYY-MM-DD` |
| `addresses`, and `text` with `cites` | `cites` | an Address of a Registry the field's `cites` lists |
| `text` | `~` `!~` | a pattern |
| `state`, on every Registry | `=` `!=` `in` | one of the Ledger's four states, or of the tree's nine (UGD-9.1) |
| `superseded-by`, on every Registry | `=` `!=`, written, not written | an Address of the same Registry |

- **The name is the longest declared name that opens the predicate.** A field's name may hold spaces (`Done when`),
  so the parser reads the predicate against the names the shape declares and never splits it on white space.
- **Two guarantees follow from what a shape can declare**, and no caller has to respect them. A declared field's name
  begins with an upper-case letter (UGD-14.2), so `state` and `superseded-by` never collide with one. An enum value
  holds no comma (UGD-14.2), so `in` needs no quoting.
- **A field's value is the one `check` judges**: the value ADR-21.2 reads, by the engine's one reader of a field.
  `find` has no second parser of a field line.
- **A part's value is its Entry's.** A field stands in the Entry's lead (ADR-21.2), so every part of the Entry
  carries the Entry's value.
- **A field not written satisfies `!=`, `!~` and the not-written form, and nothing else.** Asked to leave out
  `superseded`, the answer keeps an Entry that states nothing. Under the other rule, an Entry grandfathered under
  `enforce = "new"` leaves a query meant to exclude one value, and nothing shows that it left. The predicate's row
  counts the parts that do not write the field, and those whose value does not fit its kind.
  - A part that holds a default is compared by that default under `=`, `!=` and `in`. The written and not-written
    forms still read the line itself.
  - A value that does not fit a `date` kind satisfies no comparison of order.
- **`cites` reads the Citation the engine judged.** A value cites an Address when it holds a Citation of that Address
  or of a section under it.
- **`state = active`** holds for every Entry the Ledger has neither retired, released nor removed.

**Stage 4, content.**

- **Words keep a passage that holds any of them**, and the order puts the best first (section 2.7). `--all` keeps only
  the passages that hold every word.
- **How a query's words are read** (AC-draft-5a42b7-1). The words asked are one text, the operands joined by a space.
  White space is a space or an ASCII control character, here and in a passage.
  1. **A phrase** stands between two double quotes: one word, matched with its punctuation, the white space at its two
     ends aside. A quote that nothing closes is punctuation.
  2. **Elsewhere, words are separated** by white space, a no-break space and an apostrophe, `'` or `’`. The punctuation
     at the two ends of a word is dropped: every ASCII punctuation sign, and `‘ “ ” « » – — …`. Inside a word it stays,
     so `ADR-36.2.7`, `max_results` and `docs/adr` are one word each. A single ASCII letter is no word.
  3. **A word written twice**, its ASCII case aside, is read once, in its first spelling.

  No list of common words is read: a word that most passages hold weighs little (section 2.7). A query reads at most 64
  words, so that a pasted page is refused and not searched.
- **How a word matches.** The case of ASCII letters is ignored, always. All other bytes are compared as they are: an
  accent counts, and `É` is not `é`. An id is a word like another.
  - **A word that starts with a letter is found where a word of the text begins**: no letter stands just before it. So
    `sign` finds `signing`, and neither `design` nor `désign`. A letter, in this rule, is an ASCII letter or digit, or a
    character from U+00C0 to U+058F or from U+1E00 to U+1FFF, `×` and `÷` aside. Those two ranges hold the Latin,
    Greek, Cyrillic and Armenian alphabets with their accents, and spare the engine a Unicode table (section 2.7).
  - **A word that starts with another character is found anywhere.** Some scripts write no space between words, and
    Hebrew and Arabic join an article to its word. A dash, a quotation mark, an arrow or a Chinese character before a
    word therefore ends nothing and hides nothing: `sign` is found in `—sign` and in `使用sign`.
  - **Where a word ends with a digit, no digit follows**: `ADR-3` finds `ADR-3.2` and not `ADR-30`.
  - **A run of white space in a phrase** matches any run in the passage.
- **`--regex`** takes one pattern, and a passage matches when one of its lines does. Words and `--regex` together are
  refused.
- **With no content stage, a hit is a part**, shown with its opening passage. `--list` prints no text.

### 2.4. Patterns: one dialect, matched in linear time

One definition serves `--title`, `--heading`, `--regex` and the operators `~` and `!~`.

- **A closed dialect of regular expressions**: literals; classes, with ranges and negation, over ASCII; `.`; `^` and
  `$` at the ends of a line; `|`; groups, `( )` and `(?: )`; `?`, `*`, `+`, and `{m}`, `{m,}`, `{m,n}` with numbers
  up to 255; `\d`, `\w`, `\s`, `\b` and their negations, over ASCII; `\n` and `\t`; a backslash before a punctuation
  sign. A back-reference, a look-around, a named group, an inline flag and a lazy or possessive quantifier are
  outside it, and so is anything else.
- **Searched over bytes, never anchored.** A line is the bytes between two line feeds, and `.` never matches a line
  feed. A literal outside ASCII matches its UTF-8 bytes.
- **Smart case.** A pattern that holds no upper-case ASCII letter, the letter of an escape aside, ignores ASCII case.
  One that holds an upper-case letter is exact. The rule reads the pattern alone, never the text. It is no rule of
  words, whose case never counts (section 2.3): a sentence begins with a capital, and its writer means nothing by it.
- **Only membership is used.** `find` asks whether a line belongs to the pattern's language, and never which part of
  the line matched. No engine's leftmost or longest rule can then change an answer, and two implementations that
  accept the same language return the same hits. A lazy quantifier is refused for that reason: it asks for a part.
- **MUST: a pattern is matched in time linear in the text.** The bound is the bytes of text times the pattern's
  expanded size, with no backtracking. The expanded size is counted on the pattern as written:
  - a literal byte, a class, `.`, an escape or an assertion counts 1;
  - a sequence and an alternation count the sum of their members, and a group counts its body;
  - `x?`, `x*` and `x+` count as `x`; `x{m}` counts m times `x`, `x{m,n}` n times, and `x{m,}` m + 1 times.

  A pattern whose expanded size passes 4 096 is refused `E-FIND-PATTERN`. Both implementations count on the syntax,
  so both refuse the same patterns, whatever automaton each builds.
- *Amended* on 2026-12-14 (decided): **three limits of the syntax, and the work budget.**
  - Groups nest at most 64 deep, since the expanded size counts a group as its body and so bounds no depth. An empty
    pattern, which keeps every line, is refused, and so is `]` first in a class, written `\]` instead, one spelling
    for one meaning. Each is refused `E-FIND-PATTERN` by both implementations.
  - Before any pattern is matched, a query is refused `E-FIND-BUDGET` when, summed over its patterns, the bytes each
    would read, counted as if no pattern kept anything out, times that pattern's expanded size pass 67 108 864
    (2^26). The budget is a count over the query and the tree, never a time, so the refusal is the same bytes in a
    clone and over an import of the same tree (AC-580).
  - On the desk on 2026-12-13, the slowest pattern found matched at 0.21 µs a unit, so a query at the budget
    matches for about 14 s. Over this repository's decision records, about 2.0 MB, the budget admits a pattern of
    expanded size 33.
  - **What breaks if the budget is wrong.** Lower, an ordinary alternation of a few spellings over the largest
    Registry is refused: at 2^24 the decision records admit an expanded size of 8, less than `read-?only|readonly`.
    Higher, one query holds a thread of the engine for longer. Reads run on their own threads, so it slows the
    editor's and the other doors' reads, through the interpreter's lock, and stops none of them.
- **What breaks if this is wrong.** The engine serves every door of a clone or of an imported Knowledge base from
  one process (ADR-30.2.6). One backtracking pattern would hold it for minutes on a text of a few kilobytes, and `(a{255}){255}` would do the same
  to an automaton with no cap on its size. A dialect that read a matched part would return two answers from two
  correct engines.

### 2.5. `--plan`: what a Registry declares, and what each stage leaves

- **`--plan` answers no text.** It prints the Registry's declarations, which are the query's vocabulary, and one row
  for the Registry and for each written filter, with the entries, parts and passages it left.
- **With no Registry, `--plan` lists every declared Registry** with its key, prefix, title, declarations and count of
  entries. It is an agent's first call. In the briefing measurements of December 2026, 28 of the 32 runs that called
  an earlier prototype opened with a refused call, the model asking the plan of a Registry it had to guess. With this
  form, none of 24 runs did.
- **The declarations come from `kinds`**, which answers them for every Registry (section 2.10). For a Registry
  declared as this repository's decision records are, the plan reads:

  ```
  adr ADR "Architecture decision records" · durable · directory docs/adr
  declared:
    1 Registry form   {PREFIX}-{n:03}-{title}.md  ->  --n, --title
    2 Document form   heading number "{label}. "; sections: 1 Context, 2 Decision, 3 Why, 4 Consequences,
                      5 Alternatives rejected, 6 Acceptance criteria (closed)  ->  --section, --heading, --depth, --kind
    3 Entry shape     no field declared; Ledger: state, superseded-by  ->  --where
    4 content         words, or --regex
  stage filter                              entries   parts passages
  0     registry adr                             31     399     1424  by state: bound 31
  ```

- **A plan follows nothing.** It accepts `--follow` and refuses a value outside the three, so that any query is
  planned by adding `--plan` to it (ADR-26.2.24.3).

### 2.6. The answer

```
{ …the fields every read answer carries: the tree, the coordinate, the configuration, the Ledger digest…
 "registry": {"key", "prefix", "title"},
 "stages": [{"stage", "filter", "entries", "parts", "passages",
             "by_state" | "untitled" | "not_written" | "off_shape" | "any_word" | "every_word" | "per_word"}],
 "total":  {"entries", "parts", "passages"},
 "hits":   [{"n", "address", "entry", "kind", "depth", "state", "superseded_by",
             "fields": {"<Name>": {"value", "from", "default", "off_shape"}},
             "section": [ …titles, from the Entry down… ], "path", "lines": [first, last],
             "matched": [ …words… ], "missing": [ …words… ], "text", "cut"}],
 "partial":  {"words", "best", "held_by_none": [ …words… ]},
 "follow":   {"mode", "from_hits", "edges", "parts", "already_hits", "shown"},
 "followed": [ …section 2.9… ],
 "bounds": {"max_results", "max_bytes", "truncated": [ …one record a cut… ]},
 "declared": { … },
 "next": "…"}
```

- **`stages`** holds one row for the Registry, then one for each written filter in stage order. The Registry's row
  counts its entries by state. A `--title` row counts the untitled entries, a predicate's row the parts that do not
  write its field and those whose value is off its kind, and the words' row the passages that hold any word, those that
  hold every word and the count of each word. The same rows stand above the hits of every answer, so an answer of 0 hits
  shows which filter emptied it.
- **`total`** is the last row's counts.
- **A hit** names the deepest addressed node that holds its passage:
  - `n` is its place in the list, counted from 1 across pages;
  - `address`, `entry`, `kind` and `depth` are the part's, and `state` and `superseded_by` its Entry's;
  - `fields` holds the declared fields of kind `enum`, `date`, `granted` and `addresses`, and any field a predicate
    named. `from` is always `null` and `default` always `false`, since a value is the Entry's own, and
    `off_shape` is true where the value does not fit its kind.
    A `text` field is content: it is read in the passage;
  - `section` is the chain of titles from the Entry down to the part, and `path` and `lines` are the passage's file
    and lines;
  - `matched` lists the query's words the passage holds and `missing` those it lacks, and `cut` is true where the
    text was cut. The text form says it on the hit's own line: `holds 2 of 3, without zebra`. It writes a phrase
    between double quotes, and so does every `filter` and every `next`, so that the words printed, asked again, are the
    words read.
- **`partial`** stands where words are asked and none of the passages searched holds every one (AC-draft-5a42b7-3). The
  passages searched are those of the Registry named, or of every Registry, that the filters of stages 1 to 3 keep. It
  gives the count of words read, the most that one of them holds, and the words that none of them holds. The text form
  prints it before the first hit, and says `none of the passages searched`. So a reader learns that the match is partial
  before reading a hit, and which word the search met nowhere.
  - **It speaks of what was searched, never of the tree.** A word may stand in another Registry, or outside a section
    asked. An answer that said so would report on text the query left out, and one that said `nowhere` would be false.
  - Where the best passage holds one word, the answer is the same, with `best` at 1: the rarest word asked is often the
    one that decides, and an empty answer would hide it.
- **`declared`** stands in place of `hits` under `--plan`. `follow` and `followed` stand only with `--follow`.
- **`next`** stands under `--all` alone, where none of the passages searched holds every word and one holds a word: it
  names the query without `--all`.
- **The text form** prints the rows, then each hit on a line of its place, Address, kind, depth, state, field
  values, path and lines, with its text under it. `--json` prints the answer above, as canonical JSON (UG-19.3).

### 2.7. Order, bounds and determinism

- **Words are ranked, and everything else is in Address order.** Address order is the Registry's numbers ascending,
  then the document's bytes.
  - **In rank order** (AC-draft-5a42b7-2), three rules, the first that separates two passages:
    1. a passage that holds every word of the query stands before one that lacks a word;
    2. the greater worth stands first, S² / (256 + L). S is the sum of the weights of the words the passage holds, and L
       the bytes of its text as it is served, its lines joined by one line feed;
    3. then Address order.
  - **The weight of a word** says how rare it is: the count of bits of the integer quotient N / n, where N counts the
    passages of every declared document of the tree and n those that hold the word. A word that more than half of them
    hold weighs 1. The weight grows by 1 each time the word is about half as common. A word that none holds weighs 0.
  - **Two worths are compared in integers**, by their cross products, so no rounding decides an order.
  - **What a person can predict.**
    - A passage with every word is on top. Below it, nobody counts words: one rare word can stand before several common
      ones. At equal length, a word of weight 10 (10² = 100) stands before five words of weights 1, 1, 1, 2 and 2
      (7² = 49).
    - **Length weighs heavily.** With the same words, a passage of 100 bytes is worth about five times one of 1 500,
      (256 + 1 500) / (256 + 100). To stand level, the long one needs words of 2.2 times the weight. 256 keeps a title
      of a few bytes from winning by its shortness alone.
    - Of two passages of one length, one that holds all the words of the other and one more stands first. A longer one
      may stand behind although it holds more.
  - `--order address` puts a word query in Address order. `--order rank` with no word is refused.
- **A filter removes hits and never reorders them.** A weight counts passages over every declared document of the
  tree, never over the parts a query kept, and a passage holds every word or not whatever the filters. A filter added to
  a query therefore removes hits and leaves the others in their order: narrowing cannot promote a passage.
  - *Amended* on 2026-12-14 (decided): **the order is kept, and a cap is a window over it.**
    - Any two hits both answered stand in the same order in the wider answer and in the narrower one.
    - The caps, the results and the 3 passages of one Entry in rank order, apply after the filters. A narrower query
      may therefore show a passage of an Entry that the cap held back in the wider one, as a page shows a hit the page
      before held back.
    - It never shows a hit the wider query did not match, and the cap's Truncation record counts what it held back.
    - Not chosen: applying the cap of an Entry before the filters. It would leave out a passage that matches the
      narrower query only because a passage the narrower query does not match ranked above it.
- **Each limit, and what sets it.**

  | Limit | Default | Set by |
  |---|---|---|
  | results | 12, and 100 under `--list` | `--max-results`, at most 100 |
  | bytes of one hit's text | 1 500 | fixed |
  | bytes of the hits' text in one answer | 12 000 | `--max-bytes` |
  | passages of one Entry, in rank order | 3 | fixed |

  - A passage longer than the hit limit is cut to whole lines around one of its lines: with a pattern, the first that
    matches; with words, the line on which words of the greatest summed weight begin, the first of those lines.
  - In rank order, at most 3 passages of one Entry enter the list, so one long Entry cannot fill an answer. In
    Address order there is no such cap, and paging through one Entry is stable.
  - On the MCP door, the door's own bounds stay the outer ones (ADR-12.2).
- **Every cut is a Truncation record** in `bounds.truncated`, in the form the MCP door gives a list (UGD-6): `field`,
  `total`, `offset`, `returned` and `next_offset`, with `field` `hits`. `--offset <next_offset>` reads the rest. The
  cap of 3 passages an Entry adds a record of its own, `{"field": "hits", "cap": "entry", "left_out", "next"}`. Of the
  passages it held back that hold every word, the best ranked gives the `next`: the query on that passage's Registry,
  with `--n <the number of its Entry> --order address`, and with `--all` where the query has several words. Where the
  cap held back partial matches alone, `next` is `null`: a sentence holds words of most long entries, and reading on
  through each would be a call for nothing.
- **Determinism.** The answer is a function of the tree, the configuration, the Ledger view, the query and the caps.
  It is computed over bytes and integers, with no clock, no hash table's order, no floating point and no Unicode
  table. Two clones at one coordinate print the same bytes.

### 2.8. What is refused, and how

One rule decides between a refusal and an empty answer: **`find` refuses what a declaration proves empty, and counts 0
for what only the tree leaves empty.** A value outside a declared enum can match nothing in any tree, so it is
refused. A number range above the counter matches nothing in this tree, so it counts 0.

| Refusal | When | Its `next:` names |
|---|---|---|
| `E-FIND-REGISTRY` | no Registry with no word, no pattern and no `--plan`, or with a filter of stages 1 to 3; a second Registry, an undeclared key, a path | the declared registries, each by key and prefix; for a path, that grep searches code and undeclared files |
| `E-FIND-FIELD` | a predicate on a name the shape does not declare | the declared fields, each with its kind, values and `cites`; `state` and `superseded-by`; the declared spelling where only the case differs; where no field is declared, `tessr setup detect <registry> --shape --plan` |
| `E-FIND-VALUE` | a value outside the declared enum; no date; an Address of a Registry the field's `cites` does not list; no state | the declared values |
| `E-FIND-OP` | an operator the name's kind does not take | the operators of that kind |
| `E-FIND-WHERE` | a predicate that does not parse | the three forms |
| `E-FIND-SECTION` | a selector whose first component a closed shape does not declare; any stage 2 filter on a Registry of table rows | the declared sections; or that a row is one node |
| `E-FIND-PATTERN` | a pattern outside the dialect, or over the size cap | the dialect, or the cap |
| `E-FIND-FOLLOW` | a `--follow` value outside the three | the three values |
| `E-FIND-RANGE`, `E-FIND-KIND`, `E-FIND-ORDER`, `E-FIND-QUERY` | a malformed range, kind or order, or a `--max-results` over 100; `--order rank` with no word; words with `--regex`; `--all` with no word; a text that holds no word, or more than 64 | the form |

Each refusal has the one message shape of every refusal, and its `next:` is one action (ADR-26.2.24.7).

**A Registry that declares no field** keeps stages 1, 2 and 4, and stage 3 for `state` and `superseded-by`. A
predicate on anything else is `E-FIND-FIELD`, and its `next:` names the command that proposes a shape from what the
documents already hold (UG-14.1). Two smaller cases show in the counts and are no refusal:

- a Registry whose entries have no title: `--title` keeps the few that have one, and its row counts the others;
- the Default form: `--section` takes heading slugs and list positions, and `--heading` works as everywhere.

### 2.9. `--follow`: one hop along citations

Words reach only an Entry that shares a word with the query. An Entry can bind a task through a Citation alone, and
the Knowledge graph holds that edge.

- **The input.** `--follow` takes `cites`, `citers` or `both`. For each hit shown, `cites` adds the parts its node
  cites, `citers` the parts that cite it, and `both` the two, the cited ones first.
- **One hop.** A second hop is a second query on the part reached, which the caller chooses.
- **The edges it walks** are the graph answer's citations (ADR-30.2.1) that hold all of these:
  - the Citation resolves, and `check` refuses nothing of it;
  - its kind is `address` or `link`;
    - *Amended* on 2026-12-06 (RUL-200; decided, not built): a link is walked whether or not C5 judges its
      file. It is walked when the graph answer gives it a `to` (ADR-7.2, ADR-30.2.1).
  - it is local: a foreign Citation carries a verdict and is never followed;
  - its two ends are parts of two different entries.
- **The edges it never walks**, and what each choice costs:
  - **A foreign Citation.** Its target is an Address of another scope, and following it would present another
    repository's `ADR-10` as this one's, the hazard ADR-30.2.1 names.
  - **A name.** Two citations in three are a use of a declared name, and a declared name's row binds nothing a task
    builds: when they are walked, they fill the cap with rows of the Global registry. The cost: a task bound by a
    name's definition is reached by a query on the Global registry, and never by `--follow`.
  - **An edge inside one Entry.** The caller already holds that Entry's number, and `--n <number> --order address`
    reads it whole. The cost: a section of the hit's own Entry is not offered by `--follow`.
  - **An edge to a number the tree holds no node for**, such as a removed Entry.
- **Which citations belong to a hit.** `cites` takes the citations written inside the hit's node, its sections
  included. `citers` takes the citations of the hit's node, of a part inside it, or of a part that holds it: citing
  an Entry cites each of its sections.
- **The answer.** The parts reached stand in a list of their own, `followed`, after `hits`. Each carries a hit's
  fields, with the declared fields of its own Registry, less `n`, `matched` and `missing`, and one more:
  - `reached`: every way the part was reached, in order, each `cited by <the hit's Address>` or `cites <the Address
    the Citation names>`.

  A part reached by `citers` shows the passage that holds the Citation, cut around its line. A part reached by
  `cites` shows its opening passage. A part that is already a hit is not repeated. The `follow` record counts the
  hits it started from, the citations walked, the distinct parts they reach, those already hits, and those shown.
- **`hits` keeps one meaning.** A hit satisfies every written filter, is counted by the last stage's row and is paged
  by `--offset`. A part reached by a Citation satisfies none of the filters: it may belong to another Registry. In
  one list, each of those three statements would need an exception. The text form prints the parts reached after
  the hits, each with how it was reached.
- **The limits are the list's own**: `--max-results` parts and `--max-bytes` of text, each passage cut at the hit
  limit. An answer with `--follow` therefore holds at most twice the text of one without, 24 000 bytes by default.
  A shared cap would leave nothing to follow after a full page of hits.
- **The order is fixed**: one neighbour of each hit in turn, in the hits' order, so the cap is not spent on the first
  hit's citations. A hit's own neighbours come as what it cites, by the Citation's place in the text, then its
  citers, by the Address order of the citing Entry, then by place. A part reached twice is shown once, at its first
  place, with both ways.
- **A cut is a Truncation record** `{"field": "followed", "total", "returned", "next"}`. The list has no offset of
  its own: `--offset` pages the hits, and so what they reach. Its `next` names a query that starts from fewer hits,
  or `--list`.
- **Over a Knowledge base file**, an edge is walked only when the view shows both of its ends, and the `follow`
  record counts only those (section 2.10).

### 2.10. The MCP door, and an imported Knowledge base

- **One tool, `find`, on both**, with the command's inputs as properties and the command's answer: `registry`, `n`,
  `title`, `section[]`, `heading`, `depth`, `kind[]`, `where[]`, `words`, `regex`, `all`, `follow`, `plan`, `list`,
  `order`, `offset`, `max_results`, and `tree` where the door takes it.
  - `where` takes the command's predicate strings: one grammar and one parser serve both.
  - `words` is one string, or an array of strings read as one text, by the rule of section 2.3. An empty string or an
    empty array is no word asked, since a client may send one for an input it does not use; `[""]` is a text with no
    word, refused as the command refuses an empty operand. No shell's rule splits
    it: under one, the apostrophe of `doesn't` is a quote that nothing closes, and the call is refused. In the briefing
    measurements of December 2026, a schema that took an array alone lost 31 calls that the client rejected before
    they reached the tool.
  - The tool list is static, so a Registry's fields cannot stand in the schema. The plan and the refusals carry
    them.
  - The description is fixed text, the same on both. It opens with "Search every registry by words, or one
    registry a call by what it declares;". It then says, in this order: the four stages; that a passage that holds every
    word comes first, then by the rarity of the words held and the length of the passage, and that each hit names the
    words it lacks; `all`; that a word matches where a word of the text begins, so a word is best written as its stem,
    "sign" finding "signs" and "signing" while "signing" does not find "signs"; that double quotes hold a phrase; that
    words with no registry search every registry, that a filter of the first
    three stages needs one registry, and that `plan` with no registry lists every registry with what it declares;
    that an undeclared field or value is refused with the declared ones; what a hit carries, its registry included;
    `follow`; and that code and undeclared files are grep's. In a two-repository run of AC-576, `find kb-guide
    "export signing key"` missed the section that says "signs nothing", and `"sign key"` returns it first.
  - `registry`'s property says "a declared registry, by its key or its prefix; none with words or regex searches
    every registry, and none with plan lists every registry". The door's instructions describe `find` as "find:
    search every registry by words, or one registry by what it declares and by words, each hit in its entry with its
    registry, address, state and successor; plan true with no registry lists what each registry declares; read the
    rest of its hits with offset."
- **On the MCP door** it is the ninth tool, listed after `kinds` (ADR-12.2).
- **Over an imported Knowledge base** it is the same tool of the same door, run by the same code (ADR-30.2.6). The
  import judges nothing of the repository, so it parses no field and reads no configuration. The exporting engine
  gives both, and the file carries them (ADR-30.2.1, ADR-30.2.3):
  - the graph answer's `kinds` carry each Registry's declarations;
  - each root node carries the values of its declared fields, read by the engine's one reader;
  - the manifest's `registries` carry the declarations as `kinds` gives them.
- **Four MUSTs for a view that withholds.**
  - **No count, no weight, no predicate and no followed edge reads a byte the view does not serve.** A field whose
    bytes the view withholds or rewrites is not written, for that view. Counts are over the shown entries. A
    withheld number in a `--n` range counts as a number never allocated, as AC-332 has it for `resolve`. A weight
    counts the passages the view serves, so over a partial view the rank may differ from the engine's.
    *Amended* on 2026-12-13 (decided, not built): a withheld number counts as a number the file does not hold, as
    AC-332 now has it, and wherever `find` would name it never allocated, it names it as `E-KB-ABSENT` does; and
    the answer's `knowledge_base.withholds` says that the rank was taken over
    what the view serves (ADR-30.2.6).
  - **The exporter cuts from every `cites` list a Registry key the view shows nothing of.** Left in, a `cites` list
    in a public file names a Registry its view withholds.
  - **Over a view that shows everything, the answer over the import equals the clone's**, outside the fields
    ADR-30.2.6 lists.
- **What breaks if this is wrong.** A count over withheld text tells a reader that a word is common in what it cannot
  see.

### 2.11. What it is not

- **Not a search of the whole text.** RUL-157's point 1 stands for a search of a whole file's text. `find` searches
  inside the parts one Registry's declarations select, and returns each hit in its node (RUL-198).
- **Not a reader of code**, of history or of undeclared prose.
- **Not a judge.** It reports a field's value and never says whether the value is true.
- **Not a replacement for `brief`.** A hit is a passage of at most 1 500 bytes with its Address. Reading the node is
  still a brief of that Address.
- **Not now: a field read from front matter.** Many documentation sets write their status in YAML front matter,
  which no shape reads. It is decided when a repository that writes its fields there is adopted.
  Until then such a Registry has stages 1, 2 and 4, and the Ledger's two names.

### 2.12. What the ranking keeps in memory

- **Tables of the tree, and nothing of an answer** (AC-draft-5a42b7-5). To rank, the engine may keep:
  - each passage's place in Address order, its text and its length;
  - for each word of the texts, the passages that hold it, and the count of passages N;
  - for a word already asked, the passages that hold it.

  It keeps no order, no worth and no answer.
- **One rule of freshness: the tables are part of the kept state of ADR-15.** They are derived from that state's own
  bytes, proved or refreshed with it before a query reads them (ADR-15.2.3), and dropped with it. The passages of a word
  asked are a function of the state and the word, so they may be added to the state later, each published whole. No
  second cache, and no check of its own: a rule beside ADR-15's would be one more way to be stale. The editor's warm
  graph is another state (ADR-25.2.10), which `find` never reads.
- **They count toward the state's bound** (ADR-15.2.6). What is kept of the words asked is the first to go.
- **An edit of a document changes what the tables hold of that document, and nothing they hold of another.** A passage's
  place is its Registry's place, its Entry's number and its first byte in the document, so a passage added moves the
  places of its own document alone. N and each count are read when a query is asked, and a length is the passage's own.
  A narrow refresh (ADR-15.2.5) therefore writes the rows of one document again.
- **Where no state is kept**, on another tree than the working tree, and in an engine that keeps none, the tables are
  built for the query and dropped. Over an import they are built from the file, which the engine reads once.
- **The target is ADR-3.2.1's**, 1 ms in the engine and 10 ms for the whole command, a sentence of 18 words included. In
  a trial on 2026-12-22, a `find` over a state in memory with a native search took 0.97 ms in the engine for one word,
  1.84 ms for ten and 2.69 ms for that sentence, with an order close to this one. Ten words and a sentence are therefore
  a target not reached. The criteria of the ranked search hold no time, and AC-606 holds the target.

## 3. Why

- **Declared filters, because a guessed status deletes true answers.** A status read from prose attaches to the wrong
  sentence. A value read from a declared field is the value `check` already judges, and a Registry that declares
  none says so in a refusal.
- **One Registry a query that filters.** A Registry is the unit that has one form, one shape and one Ledger. A
  filter over two would need the intersection of two vocabularies, and a predicate would mean two things. Words read
  no declaration, so a query of words alone may read every Registry (section 2.1).
- **Refuse what a declaration proves empty.** An agent that writes `Status = Done` against a shape that declares
  `accepted` gets 0 hits under a lenient rule and concludes that nothing is done. The refusal hands it the declared
  values at the moment it needs them.
- **A field not written satisfies `!=`.** The query that excludes one value must keep what states nothing, or a
  shape rolled out on new entries alone hides every old one.
- **Any word, and the best first.** An agent asks with a sentence, and a sentence rarely has all its words in one
  passage. On 2026-12-23, on this repository, `find` was asked 48 queries of a few words that agents had written, 24
  questions, and the 149 headings of the user cases. With the order of section 2.7, one of the first 12 hits is in the
  right section for 15, 9 and 66 of them. With every word wanted, read by the same rules: 14, 0 and 4. The constant 256
  and the square were chosen on these same queries, among neighbours that give nearly the same counts, so the counts say
  which order is better and do not foretell a rate elsewhere.
- **The weight of the words and the length of the passage, together.** Neither does the work alone. Below the passages
  that hold every word, the same three sets give:

  | Order | few words, of 48 | questions, of 24 | headings, of 149 |
  |---|---|---|---|
  | the count of words, then the worth | 15 | 3 | 28 |
  | the weight of the words, then the shorter passage | 16 | 4 | 28 |
  | the square of the count over 256 + L | 16 | 6 | 54 |
  | the square of the weight over 256 + L, the order decided | 15 | 9 | 66 |

  A passage of 4 000 characters holds most of the common words of any sentence. With no regard to length, the first hits
  of a sentence are mostly passages of nearly that size, whatever it asks.
- **Every word first, then the worth.** The passages that hold every word stand on top, so a precise query still opens
  with them. What it loses is in section 4.1.
- **A rare word counts more, so no list of common words is needed.** `the` and `does` weigh little in any language and
  any repository, by the count alone.
- **A word is found where a word begins**, because a hit says which words it holds. Found anywhere, `age` is held by
  `page` and `read` by `thread`, and the answer claims words that are not there. Matched anywhere, the same three sets
  give 12, 7 and 61. What remains is the price of finding `signing` with `sign`: a short word is held by a longer one it
  begins, as `no` by `node`. The tool's description and the guide say so.
- **A phrase stands between double quotes**, inside the text. An agent quotes its whole question for the shell. Were a
  quoted operand a phrase, that question would be one phrase, found nowhere.
- **Words are ranked, and nothing else is.** Under a cap of 12, a wide word query in Address order shows the lowest
  numbers and never the nearest passages. A rank on everything would make paging through one Entry unstable.
- **The title, never the file name.** The file name's title part is frozen at the first write (ADR-4.2).
- **A pattern dialect of its own**, because the engine serves every door from one process with no rate limit, and
  because two implementations' rules on what a match is would give two answers.
- **A list apart for what `--follow` reaches.** The measurements showed that an Entry tied to a task by a Citation
  alone is missed by words and reached by one hop. They did not need it to be a hit, and a list that mixes what
  matched with what was reached loses the meaning of both.

## 4. Consequences

- **Tessera gains one endpoint, one top-level word and one tool on the MCP door** (ADR-26.2.1, ADR-12.2).
- **The graph answer and the Knowledge base file gain fields**, which keep the format number (ADR-30.2.1).
- **The engine carries a matcher of its own.** It cannot use Python's regular-expression library, which
  backtracks. One implementation serves a clone and an imported Knowledge base (ADR-30.2.6).
- **The passage score of ADR-35.2.3 is the packet's alone.** `find` ranks a text by the few words asked, and the packet
  by all the references that two passages share. What `find` compares needs no sum over a passage's other words, so an
  edit elsewhere never changes a passage's own row (section 2.12).
- **What breaks if the order is wrong.** The right passage stands behind the first 12, and an agent that reads one page
  takes a worse one. The answer still says which words each hit lacks. User cases hold a standing test of it
  (AC-draft-5a42b7-6).
- **What the ranked search finds no better than before**: another form of a word, as `stop` for `stops`; and the same
  word with another accent, or with an accented capital. A sentence in a script without spaces is one word, so its words
  are asked apart.
- **A Registry that declares no field gets little from stage 3.** In this repository the decision records declare none,
  and AC-509 gives the criteria their first, `Status` (ADR-1.2).
- **`find` is measured again when it is built.** The briefing measurements of December 2026 ran a prototype whose
  parts reached by `follow` stood among the hits, and whose patterns ran on a backtracking library. The built read
  is measured on the same tasks before the kit tells an agent to use it first.
- **The skill that tells an agent to call `find` first is not decided here.** It ships with the build that carries
  the tool, as the pointer-first habit did.

### 4.1. What a user of `find` loses

Beside a search that wants every word in one passage and finds a word anywhere in the text, the ranked search takes
these away. A command of the last column is typed in a shell, whose single quotes keep the double ones.

| What no longer works | What to do instead |
|---|---|
| No answer used to mean that no passage holds all your words. Now you get passages that hold some of them. | Add `--all`, in a script above all. Or read the line `none of the passages searched holds all …`. |
| `--any` is refused. | Leave it out: it is what `find` does. |
| Under `--any`, the passage with more of your words came first. Now a short passage with one rare word can come before a long one with three common words. | Read what each hit lacks, or ask for the words that matter alone. |
| Words between the shell's quotes, `"read cache"`, were searched side by side. Now they are two words, and so are the words of one item of the door's list or between single quotes in the door's text. | Put double quotes in the text: `'"read cache"'` |
| A piece from the middle of a word: `name` no longer finds `rename`, nor `size` `maxSize`, nor `sign` `désign`. | `--regex name`: one pattern, with no ranking |
| A piece of a number: `10` no longer finds `100` or `210`, nor `ADR-3` `ADR-30`. | `--regex 10` |
| A capital letter used to ask for that exact spelling. Now `Ledger` also finds `ledger`. | `--regex Ledger` |
| Punctuation at the ends of a word: `.tessera` is searched as `tessera`, and `C++` or `?` alone is refused. | `'".tessera"'`, `'"C++"'` |
| A single letter is not searched, and `don't` is searched as `don`. | `--regex "don't"` |
| A text of more than 64 different words is refused. | Ask with one sentence of it. |
| Where an Entry has more than 3 passages, the line that names the command for the rest stands only if one of the rest holds all your words. | `--n <number> --order address` |
| A long passage is shown around the line richest in your words, and no longer around the first line that holds one. | `tessr brief <address>` shows it whole. |

## 5. Alternatives rejected

- **A status on every hit, computed from prose**: marker phrases read through a profile of each Registry. Replayed on
  real findings, a status attached to the wrong sentence deleted true ones, and the phrase list was the weakest part
  of the evidence.
- **The count of the words held as the first rule**, then the worth: easier to say, and worse on a sentence, where the
  longest passages hold the most words. On the queries of section 3 it finds 15, 3 and 28.
- **The weight of the words with no regard to length**: 16, 4 and 28, hardly better than the count. **The count over the
  length**: 16, 6 and 54, better than either, and behind the two together.
- **The worth alone, with no rule for a passage that holds every word**: 13, 9 and 72. It is as good on a sentence, and
  it can put a short passage with one word of two above the one that holds both.
- **ASCII letters alone taken for letters**: `sign` is then found in the middle of `désign`, and the hit says that it
  holds the word. **Every character outside ASCII taken for a letter**: `sign` is then lost after a dash, an arrow or a
  Chinese character.
- **A floor, such as half of the words.** A sentence whose best passage holds 3 words of 9 gets nothing again. With a
  floor of half, the three sets give 15, 5 and 59. The order puts the weak matches last, and a page ends at 12.
- **A list of common words**: one list a language, and a rule that nobody sees.
- **The stem of a word**, sought in its place: no clear gain on whole questions, and rules for one language.
- **A refusal, or an empty answer, where the best passage holds one word**: the reader loses the passage and learns less
  than `partial` says.
- **`--any` kept beside the new default**: two options for two behaviours of which one is the default.
- **Several registries a query**, with the Registry as one more filter: no single vocabulary to refuse against.
- **Full-text search of a Knowledge base**, as RUL-157 rejected it: hits out of their nodes, ranked by a judgement no
  criterion pins.
- **Regular expressions refused on the second floor**: two dialects for one tool, and a pattern that works at a desk
  and fails over a file.
- **The host language's regular expressions**: backtracking, and a different meaning of a match in each language.
- **A lenient predicate**, which counts 0 for an undeclared field: an empty answer that reads as a fact.
- **An implicit filter on retired entries**: a query about what was dropped finds nothing.
- **Rank everywhere**, or Address order everywhere (section 3).
- **The parts `--follow` reaches, listed among the hits**: one list with two meanings, and three invariants with an
  exception each.
- **One cap shared by the hits and the parts reached**: nothing left to follow after a full page.
- **Following declared names**: the cap filled with rows of the Global registry.
- **An embedding index**: an index a model built, which differs by model and version (ADR-35.5).

## 6. Acceptance criteria

- AC-496 — tessr find reads one Registry a query, or every Registry for words with none named: a second Registry, an undeclared key, a path, or a filter of stages 1 to 3 with no Registry is refused E-FIND-REGISTRY, its next line naming the declared registries
- AC-497 — Every filter of find is derived from a declaration: a predicate on a field or a value the Entry shape does not declare is refused before any text is read, its next line naming what is declared
- AC-498 — find refuses what a declaration proves empty, and counts 0 for what the tree leaves empty
- AC-499 — Every answer of find lists each written filter with the entries, parts and passages it left; --plan answers those counts and the declarations, and no text
- AC-500 — A field value in find is the value check judges; a field not written satisfies !=, !~ and the not-written form alone, and its row counts the parts that do not write it
- AC-501 — Every byte of an Entry belongs to exactly one part, and a hit of find names the deepest addressed node that holds its passage, with its kind, depth, state, successor and declared field values
- AC-502 — The answer of find is a function of the tree, the configuration, the Ledger view, the query and the caps; a filter removes hits and never reorders them
- AC-503 — A pattern outside the dialect of find is refused E-FIND-PATTERN; matching takes time linear in the text; the engine and the reader accept the same patterns and match the same lines
- AC-504 — find is bounded: results, bytes a hit, bytes an answer, passages an Entry in rank order, each cut a Truncation record
- AC-505 — The graph answer and the Knowledge base file carry the declarations of each Registry and the field values of each root; a Registry key the view shows nothing of is cut from every cites list
- AC-506 — Over a view that shows everything, find over an import equals find in the clone; over any other, no count, weight or predicate reads a byte the view withholds
- AC-507 — The MCP door serves find, in a clone and over an import, with the inputs, the description and the answer shape of the command
- AC-511 — The follow option of find adds, after the hits, the parts one Citation away from them, each with how it was reached, under caps of its own
- AC-draft-5a42b7-1 — find reads the words of a query by one rule, whatever their case and punctuation, and a word matches where a word of the text begins
- AC-draft-5a42b7-2 — find returns the passages that hold any word of the query, those that hold every word first, then by the rarity of the words held and the length of the passage
- AC-draft-5a42b7-3 — Each hit of find names the words it holds and those it lacks, and the answer says when no passage searched holds every word
- AC-draft-5a42b7-4 — The command, the MCP door and an imported knowledge base read, rank and mark a query alike
- AC-draft-5a42b7-5 — What find keeps in memory to rank belongs to one kept state, and its answers are compared with a reference of the same rule
- AC-draft-5a42b7-6 — Asked the heading of a user case, find shows a section that answers it for at least one heading in three
