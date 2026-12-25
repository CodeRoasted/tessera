# ADR-7 — One Citation definition

## 1. Context

Every verb that reads citations (the gate, the rewriters, the identity judge, the brief, the
editor's references and diagnostics) must agree on what a Citation is. If two of them disagreed, a
Citation `check` refuses could be one `fix` cannot rewrite, and a Citer the editor lists could
be missing from the brief.

## 2. Decision

- **One token.** A Citation is a maximal match of a declared prefix (case-sensitive), a dash, a
  number without leading zero (under the cite policy `strict`, below), then dot-separated segments,
  not preceded by a letter, digit, `_` or
  `-`, and not followed by a letter, digit or `_`; a final `.` followed by whitespace, a closing
  bracket or the end of the line is punctuation. A segment that does not resolve is still part of
  the token: a file name such as `ADR-12.md` written in prose cites section `md` of `ADR-12` and is
  refused `E-CITE-SECTION`, with the code-span fix in `next:` (RUL-51).
- **An underscore that markdown reads as an emphasis mark is no character of the token** (AC-draft-32c1f8-8). In the
  prose of a markdown file, where `_ADR-9_` or `__see ADR-9__` shows as emphasis, each underscore that opens or closes
  it bounds a token as `*` does. So an id is a Citation in either spelling of one emphasis, and none hides behind the
  underscores.
  - **Markdown decides, not a pattern.** Only an underscore that the parser pairs is a mark. `my_ADR-9_file`,
    `_ADR-9_file`, a lone `_ADR-9` and `\_ADR-9\_` hold none, and stay names or text.
  - **Every token of an id follows it**: each separator, a padded id, a Former prefix, a Provisional id and a foreign
    Address. So does every reader, the Prompt hint among them, and every rewriter: one that left `_ADR-draft-…_` as it
    was would leave a dead id behind a validation.
  - **A declared name follows it too** (ADR-23.2.3, N2).
  - **Elsewhere nothing changes.** A file read whole, front matter included, has no emphasis, and there `_` is a letter
    of a name.
- **A Registry's cite policy decides what leading zeros mean** (RUL-182.2). A Registry declares
  `cite_policy`, `"relaxed"` by default, or `"strict"`. The Global registry takes the key too, in `[global]`, for its
  own prefix: a name holds no number, so the names it declares are read as before, and only a `TERM-<n>` token reads
  under it.
  - **`relaxed`**: the token's number is a run of ASCII digits holding a digit other than `0`, leading zeros allowed,
    and the Citation's Address is the Entry of that number read as an integer. `ADR-5`, `ADR-05` and `ADR-005` cite
    `ADR-5`; `ADR-005.2` and `ADR-005.decision`, Document-form addresses, cite `ADR-5.2` and `ADR-5.decision`. The
    policy reads the Entry's number alone: a segment is read as written, so `ADR-5.02` is `E-CITE-SECTION`, as today.
    A padded token is a Citation wherever an unpadded one is, with the same boundaries: `E-CITE-PADDED` and
    `E-CITE-WIDTH` are never raised for the prefix, and the two structural exemptions of a lookalike (after `/`, and
    before `-` and a slug) go with the finding, so `ADR-001-use-adrs.md` in prose cites `ADR-1` as `ADR-1-use-adrs.md`
    does, and `ADR-012.md` is `E-CITE-SECTION` as `ADR-12.md` is. A token whose digits are all `0` cites nothing, as
    `ADR-0` does today.
  - **`strict`**: today's rules, unchanged. The token's number has no leading zero, and every bullet of this section
    on padded tokens, lookalikes and their exemptions applies under `strict` alone.
    *Amended* on 2026-12-06 (RUL-199; decided, not built): a Registry that declares `id_width` (ADR-4.2) is
    refused `strict`, `E-CONFIG-SEMANTIC` (rule S16, ADR-4.2).
  - **The policy is the prefix's Registry's.** A token in a Former prefix reads under its Registry's policy, so under
    `relaxed` `DEC-005`, after `DEC` became `DR`, is `E-CITE-STALE`, its one rewrite `DR-005`. A foreign token reads
    under the foreign Registry's policy, from that scope's configuration, as ADR-33.2.4 judges every foreign token. A
    finding on a padded Citation names the token as written and the Address it reads, as `E-CITE-UNKNOWN` of `ADR-099`
    names `ADR-99`.
  - **Every reader reads the one table.** The Citation table holds each Citation's Address, unpadded, and its token as
    written. `check`, `brief`, `citers`, `cites`, the language server, the MCP door and the Knowledge base read it,
    and the Prompt hint reads a prompt by the same token rule, so a padded token is linked, hovered and listed as its
    Address is, and `brief ADR-5` lists the Citer of `ADR-005`. An address given as an argument, `tessr brief
    ADR-005`, `tessr resolve ADR-005.2`, the MCP door's `brief` and `resolve`, is read under the same policy, and its
    answer names the unpadded Address; under `strict` it stays `E-RESOLVE-ADDRESS`, as built.
  - **The rewriters keep the digits as written.** `tessr fix` plans no rewrite of a padded token under `relaxed`,
    since none is a finding. A rewriter that changes a padded Citation's prefix or segments (`sync`, `fix`, `fix
    renumber`, `registry migrate`, `registry move`) keeps its digits: `DEC-005`, `DEC` now a Former prefix of `DR`,
    becomes `DR-005`, and `ADR-005.2` renumbered becomes `ADR-005.3`.
  - **An ignore entry or a Debt finding** that names `E-CITE-PADDED` or `E-CITE-WIDTH` of a `relaxed` Registry matches
    no finding, and an ignore entry is then stale, `E-IGNORE-STALE`, as ADR-11.2 judges any: a Registry moved to
    `relaxed` loses its padding entries with its padding findings.
  - **A declaration** is unchanged: an Entry's own id in its title declares, padded or not, under either policy.
  - **The numbering evidence** of a first grant (ADR-2.2) counts no padded token of a `relaxed` Registry: it cites
    that Registry.
  - **Why per Registry, with no repository default.** RUL-182 names a Registry's policy. A repository default is a
    second place to read and a precedence between the two, and a repository that wants every Registry `strict` writes
    one line per Registry. A default added later is a key added, which ADR-1.2 absorbs or bumps.
  - **`init` drafts `strict` where the tree shows a second numbering of the prefix** (RUL-183.1).
    The default stays `relaxed`; `init` writes `cite_policy = "strict"` for a Registry its draft declares when the
    tree holds another numbering of its prefix in documents, as ADR-26.2.21 states it, and the line can be changed
    like any of the draft. Citations alone show no second numbering: under `relaxed` a padded id reads as this
    numbering, and is no evidence (ADR-2.2). **What breaks if this is wrong:** without it, a repository that keeps a
    v1 history beside its records, as the private documentation repository of AC-351 does, has every `ADR-00<nn>` its
    other files wrote for a v1 record read as today's Entry of that number, silently; drafted from citations alone, a
    repository that pads its ids unevenly is made `strict` for nothing.
  - **What breaks if this is wrong.** Under `relaxed`, a padded id written for another numbering of the prefix,
    `ADR-0015` for a v1 record that today's `ADR-15` is not, is a Citation of the wrong document, linked by every
    reader, with no finding: the failure `E-CITE-WIDTH` exists for, which RUL-182 accepts as the price of the default.
    Its remedies are `citations.history` or `citations.exclude` for the files that hold it, or `strict`. A rule
    accepting some widths and not others would refuse `ADR-05` where `ADR-005` passes, which no writer can predict.
  - **Schema 14 absorbs the key** (ADR-1.2). The criteria that state `E-CITE-PADDED`, `E-CITE-WIDTH`
    or a padded `E-RESOLVE-ADDRESS` under no `cite_policy` (AC-78, AC-122, AC-175, AC-177, AC-223, AC-224, AC-235,
    AC-253, AC-258, AC-282, AC-288, AC-289, AC-315, AC-369, AC-371, AC-375) declare `cite_policy = "strict"` in their
    fixtures, AC-351's draft holds `cite_policy = "strict"` for `adr` and its counts stand (above), and AC-464's
    padded-id bullets name `strict`. The
    User guide's UG-8.1 states the policy, and its padded-token errors (UGD-20) name `strict`. AC-466 holds the
    test.
- **A Registry may be read without the dash** (*amended* on 2026-12-09, RUL-203; decided, not built). A
  Registry declares the separator its ids are written with, `id_separator`, the dash by default or none, and whether
  a token of the other separator is a Citation too, `cite_separator` (ADR-4.2). No Registry is read without a dash
  unless its configuration says so.
  - **The token.** For a Registry that declares `id_separator = ""`, a Citation is a maximal match of its prefix,
    directly followed by the digits Tessera writes for a number, then dot-separated segments, under the boundaries
    of the first bullet: not preceded by a letter, a digit, `_`, `-` or `::`, not followed by a letter, a digit or
    `_`, a final `.` being punctuation. The digits Tessera writes are those of `id_width`, a longer number whole,
    and with no width the number without leading zero. Under `id_width = 4`, `E0277`, `E0277.examples` and `E12345`
    are citations of `E`; `E277`, `E00277`, `E1` and `E0000` cite nothing, and no finding names them.
  - **The cite policy stays the dashed form's.** `relaxed` reads a dashed number whatever its leading zeros, and a
    token without a dash is read one way, as Tessera prints it. Neither key stands beside `strict` (ADR-4.2).
  - **One form per Registry, unless it declares `cite_separator = "either"`.** Under `"written"` a token of the
    other separator is no Citation and no lookalike: nothing reports it. Under `"either"` both are citations of the
    same Address, the dashed one read under the cite policy and the other at the exact digits, and neither is a
    finding.
  - **Everything else is the one definition.** The scope, markdown code and link destinations, the four outcomes of
    a path, history and the Cite-from policy apply to the token whatever its separator. A segment that does not
    resolve is part of the token, so `E0277.rs` in a text read whole is `E-CITE-SECTION`, as `ADR-12.md` is. An
    Entry's own id declares in any form its Registry reads. A token in a Former prefix is read in its Registry's
    forms and is `E-CITE-STALE`, its one rewrite the declared prefix with the separator and the digits kept.
  - **A Provisional id keeps its dashes**, `E-draft-<clone>-<k>`, under either key, and its token is read as built.
  - **Every reader reads the one table**, which holds each Citation's Address, unchanged, and its token as written.
    A finding names the token as written and the Entry in its Registry's declared form.
  - **An address given as an argument is read in the forms its Registry reads**, whatever its padding (ADR-4.2):
    `tessr brief E277` and `tessr brief E0277` answer for a Registry written without a dash, `tessr brief ADR12` for
    one that declares `either`. In a spelling its Registry does not read it is refused as built, and the refusal's
    suggestions name the Address in the declared form, first.
  - **No rewriter changes a separator.** `tessr fix` plans no rewrite of a token for its separator, under either
    value of `cite_separator`. A rewriter that changes a token's prefix or segments (`sync`, `fix`, `fix renumber`,
    `registry migrate`, `registry move`) keeps the separator and the digits as written: `ERR0277`, `ERR` now a
    Former prefix of `E`, becomes `E0277`, and under `either` `ERR-277` becomes `E-277`. The id a validation writes
    over a Provisional id is Tessera's own, in the declared form.
  - **What bounds a false Citation**: the declared prefix alone; the exact digits; the boundaries; the code spans,
    the excluded files and the history of the one scope. Nothing else is added, and no minimum of digits.
  - **What breaks if this is wrong.** The figures are a prototype's, run on 2026-12-09 with the engine's own scope
    and line scan over five pinned trees, its candidates hand-checked on seeded samples.
    - *Without the exact digits.* On rust-lang/rust, declared with the prefix `E` and four digits, 43 963 tokens
      are read. 282 name no document (`E-CITE-UNKNOWN`: a commented list of codes that have none, two files of
      fixture codes) and 437 more are file names (`E-CITE-SECTION`, `E0642.rs`), in 265 of the 11 244 files that
      hold a token. Ten are no id, eight Unicode escapes such as `\u{E0001}` and two colours of a minified script:
      eight of them are among the 282, and two land on a document with no finding. Read at any digits, 620 more
      tokens are citations: the type parameters and enum names `E1`, `E2`, `E3` and lint codes such as `E402`, of
      which 530 land on an existing document with no finding.
    - *With `either` as a default.* A token without a dash, of a declared prefix, is seldom a Citation outside
      prose. In Tessera's source repository 12 such tokens stand beside 13 139 dashed ones: nine are identifiers of
      tests (`AC338 = […]`), two belong to another numbering, one is a Citation, and all twelve resolve, so none
      would be a finding. In ethereum/ERCs, 2 561 beside 11 379: of a sample of 120, 25 cite a proposal and 95 are
      contract names, import paths and revert tags, 17 of them with a segment (`ERC721.sol`, `ERC721.ownerOf`),
      `E-CITE-SECTION` in a text no code span exempts; in its markdown files alone, 55 of a sample of 60 cite a
      proposal. In ethereum/EIPs, 88 beside 4 673, of which 31 cite a proposal.
    - *With `tessr fix` writing the declared form.* It would rewrite those identifiers: `AC338 = […]` into a line
      that no longer parses, `contract ERC721` into another contract.
    - **Accepted.** Under `"written"`, a writer's `ADR12` cites nothing and nothing says so, as today. Under either
      key, an identifier named after an Entry, in a text read whole, is its Citer. It is renamed, or its line takes a
      directive (below); `citations.exclude` comes last, for a file that holds no true Citation (section 4). A
      token right after `::` is no local Citation (ADR-33.2.2): rust-lang/rust writes an error code so 24 times,
      `TypeAnnotationNeeded::E0282`.
- **A Registry may read its ids cited with a space** (*amended* on 2026-12-10, RUL-210; decided, not
  built). `cite_separator = "space"` (ADR-4.2) makes a token of the prefix, one space and a number a Citation of the
  Registry, beside the form it writes. Tessera never writes the space.
  - **The token.** The prefix, exactly one space (U+0020), the number, then dot-separated segments, under the
    boundaries of the first bullet: not preceded by a letter, a digit, `_`, `-` or `::`, not followed by a letter, a
    digit or `_`, a final `.` being punctuation. The number is read as the dashed form reads it under the cite policy,
    so under `relaxed` `ADR 7`, `ADR 29`, `ADR 0029` and `ADR 29.2` cite `ADR-7`, `ADR-29`, `ADR-29` and `ADR-29.2`.
    Two spaces, a tab, a no-break space or a line break between the prefix and the number make no token, and no
    finding names it. The prefix grammar is upper case, so `Step 3` and `Task 5` are never tokens.
  - **Neither the width nor a minimum of digits.** The space bounds the prefix as the dash does: what the exact digits
    guard without a separator, `E1` and `E402` read as identifiers, has no counterpart here.
  - **Everything else is the one definition.** The scope, markdown code and link destinations, the four outcomes of a
    path, history and the Cite-from policy apply to it. A link's text is in the scope: `[ADR 29](0029-x.md)` cites
    `ADR-29` once, by its text, and the link edge to the same Entry is not listed beside it (RUL-200). An Entry's own
    id declares in this form too, `# ADR 29: Title` in its own file. A token in a Former prefix is `E-CITE-STALE`, its
    one rewrite the declared prefix with the space and the digits kept. No rewriter changes the separator and `tessr
    fix` plans none: `ADR 29` renumbered is `ADR 30`.
  - **Printed whole.** A finding names the token as written, its space included, quoted as one value as a message
    quotes what it read, and the Entry in its Registry's declared form: `E-CITE-UNKNOWN` of `ADR 99` names the token
    `"ADR 99"` and the Entry `ADR-99`. An operand of a suggested command that holds the token is quoted as one
    operand. The `next:` of each finding is the dashed token's, so `E-CITE-UNKNOWN` names no exemption (section 2,
    the directive). An ignore entry or a debt finding names the address as written, `ADR 99`. The language server
    gives the token one range, from its first character to its last, the space included, for its semantic token,
    hover, definition and references.
  - **An address given as an argument is read in the forms its Registry reads**: `tessr brief "ADR 29"`, one
    operand, answers for a Registry that declares `"space"`. Two operands are two arguments, as built.
  - **What bounds a false Citation**: the declared prefix in upper case, the one space on one line, the boundaries,
    and the code spans, the excluded files and the history of the one scope. The directive of section 2 takes out the
    rest, and a Scope declared as not judged takes out an id of another numbering, `ietf::RFC 2119` (ADR-33.2.2).
  - **What breaks if this is wrong.** The figures are a prototype's, run on 2026-12-10 with the engine's own scope and
    line scan over a generated adoption corpus of 57 files, the pinned clones of ethereum/EIPs, ethereum/ERCs,
    rust-lang/rfcs and rust-lang/rust, and this repository. It read 822 tokens with a space of the declared prefixes.
    - *Without the reading.* The corpus writes `ADR <n>` 62 times, 28 in prose and 34 as the text of a link to the
      record, every one naming one of its 40 records. rust-lang/rfcs writes `RFC <n>` 622 times against 14 dashed.
      None of them is a Citation, and nothing says so.
    - *With a minimum of digits, or the exact digits.* 11 of the corpus's 62 tokens are a single digit, each a record
      of the corpus. The corpus pads its dashed ids to four digits, `ADR-0028`, and writes none of the 62 so: at the
      exact digits of `id_width = 4` none of them is read.
    - *With the reading.* Of the 120 tokens followed by a lowercase word, none is a count such as `ADR 2 options`.
      Each names its record (`EIP 1559 is`, `ERC 20 token`, `EIP 1066 codes`). The tokens that land nowhere, 7 of 36
      in ethereum/EIPs and 123 of 622 in rust-lang/rfcs, cite a record with no document, mostly through the text of a
      link to its discussion, or one of another numbering (`IETF RFC 2119`, `Ember RFC 364`). Each is refused
      `E-CITE-UNKNOWN` on the first check. An id of another numbering whose number lands on a record is a Citation of
      the wrong document with no finding, as its dashed spelling is: its remedy is the Scope declared as not judged.
    - **Accepted.** `ADR 2 options` in prose, where `ADR-2` exists, is a Citation with no finding. The prefix is a
      Registry's own, so a writer reads it as one, and the directive takes it out. A token split over two lines of a
      paragraph is not read: 10 of rust-lang/rfcs's 632 such tokens are. Reading across a line break would make a
      Citation span two lines, where the directive, the language server's ranges and every location are of one line.
- **A file named in prose with a section is no Citation, for good** (*decided* on 2026-12-10,
  RUL-210). `web-client.md §4.1`, `scheduler.md D3` and `roadmap §14` cite a file, which may be a
  Registry's, and no Entry of a Registry: a token is a declared prefix and a number. Neither a file's name nor a word
  is ever read as an Address with a section after it. The writer writes the Address, or links the file and its
  heading, and a link that lands on an Entry's document is an edge to that Entry (above). A `§` after an Address is
  text: `ADR-29 §2` and `ADR 29 §2` cite the Entry `ADR-29`, and a section is written as a segment, `ADR-29.2`. This
  is a non-goal and stays one. **What breaks if it were read:** a file's name is no number, so its Citation would
  have no Ledger to judge it, and no rewrite when the file moves; a word such as `roadmap` is a Registry's only by a
  guess. The adoption corpus of 2026-12-10 writes 91 such references, and no tree measured writes `§` after an
  Address.
- **One scope.** Citations are read in every tracked text file of the Judged tree (git's own binary
  test; a `.md` file that it calls binary is a finding, ADR-draft-32c1f8-13.2.8), and in the working tree also in its
  unmerged paths and in the untracked candidates of the declared Registries (ADR-26.2.17), except files matched by
  `citations.exclude`, `.tessera/`, and, inside markdown files, **code**: code spans, fenced and indented code blocks
  and raw HTML blocks (RUL-44). Other text files are read whole: a test that names a criterion cites it.
- **A directive takes one line out of the scope** (*amended* on 2026-12-09, RUL-202; built on 2026-12-09).
  A writer says that one line cites nothing, on the line itself or on the line before it.
  - **Two words, and no block.** `tessr:ignore` names the line it is written on, and `tessr:ignore-next-line` the
    line after it, the next line of the file whatever it holds. Each is read as a word of its own, case-sensitive,
    with whitespace or an edge of the line on each side, anywhere on its line. No pair of words opens and closes a
    run of lines.
  - **A directive states its reason.** The reason is the text after the word, to the end of its line, or to the
    first `-->` after it where the line holds one, less the whitespace around it: `tessr:ignore <reason>` and
    `tessr:ignore-next-line <reason>`. It is empty when it holds no letter and no digit, so the marks that close
    a comment are no reason. A directive whose reason is empty is refused `E-IGNORE-REASON` (ADR-8.2), and still
    takes its line out. Nothing else is judged of a reason, neither its length nor its words. A reason is read by
    nothing, so it may name the token it is about: the reason of `tessr:ignore` is part of the line it names, and
    the reason of `tessr:ignore-next-line` is not read either, though the rest of its line is. A token written in a
    reason, of either form, is no Citation and nothing its directive takes out: a directive is used only by what
    the rest of the line it names holds (*amended* on 2026-12-09; decided, not built). `check --json` lists each
    directive with its reason.
  - **Where it is read.** In every file of the scope, on every line outside a markdown file's code spans and its
    fenced and indented code blocks. Tessera reads no language's comments: in a text read whole the writer puts the
    word in a comment of the file's language, `x = "NOTE-3"  # tessr:ignore a constant of the test`, and in a
    markdown file in an HTML comment, `<!-- tessr:ignore the code of another tool -->`, so that it does not render. An HTML comment alone on its line is a raw HTML
    block, where a directive is read though nothing else is. A text that is no file, a prompt or an address given
    as an argument, has no scope and no directive.
  - **The line is not read.** On a line a directive names, nothing is a Citation, of this repository or of a
    foreign scope, nor a zero-padded lookalike, a token in a Former prefix, a Provisional id or a token of a scope
    that is not judged (ADR-33.2.3); no declared name is
    read on it, in whole or in part; and a link whose first character stands on it is no link. None of them is in
    the Citation table or among the links. No arm of `check` judges them; `brief`, `citers`, `cites`, the graph
    answer, the Knowledge base, the language server and the MCP door list nothing for them; and no rewriter changes
    them: `tessr fix`, `fix renumber`, `sync`, `registry migrate` and `registry move` leave the line byte for byte,
    a link on it included.
  - **What a line declares stays.** A directive changes what a line cites, never what it is. An Entry's own id, a
    heading and its anchor, a row's key, a declared label and an unresolved conflict are read as without it, and
    C2, C3 and C6 judge the line as written.
  - **Not a waiver, and no code.** A directive names no finding and no code: a token it takes out was never judged,
    so there is no verdict to select. A Citation that is one, and whose finding a team accepts, belongs to the
    ignore list, which keeps it in the table and waives one verdict of it (ADR-11.2).
  - **A directive that takes nothing out is refused**, `E-IGNORE-UNUSED`, and `check` counts the directives of the
    tree in every run (ADR-8.2). Its `next:` removes the directive and its reason together, so a line whose one
    token stood in the reason, `# tessr:ignore NOTE-99 is a fixture id`, is left with no token and passes.
  - **Which remedy.** An identifier named like an id is renamed, or its line takes a directive. A fixture or a
    placeholder takes a code span in a markdown file's body, and a directive in a text read whole. An id of another
    numbering written in prose takes a scope declared as not judged, `adrs::ADR012` (ADR-33.2.3), which marks the
    token alone and says what it is. A Citation whose finding a team accepts takes an item of the ignore list.
  - **In the four outcomes of a path.** An excluded file is not read, its directives included. In a history file a
    directive is read, and none is a finding. In a debt file and in a normal file it is read, and an unused one is
    an error in both: a directive is never old text. A token a directive takes out is no debt finding, and an item
    of the ignore list that named its finding matches nothing and is stale.
  - **It takes effect in the tree that holds it**, as a code span does, where the lists that loosen judging wait
    for the default branch (ADR-1.2). It reaches one line, and it is written beside what it takes out, in the
    change a reviewer reads.
  - **What a `next:` offers.** In a text read whole, the clause that names the exclusion names the directive first:
    `if it is a fixture, write tessr:ignore <reason> on its line, or list its file in citations.exclude`, and for
    `E-CITE-WIDTH` `if it cites another numbering, write tessr:ignore <reason> on its line, or list its file in
    citations.exclude`, with nothing after it. In a markdown file's body every `next:` is unchanged: a code span
    stays the remedy for one token, offered as the bullet "A code span is offered only for a file's name" below
    rules. AC-78, AC-351, AC-369 and AC-371, and the `next:` lines of ADR-26.2.24.1, state the two clauses so once
    they are built.
  - **Why no block.** A block's end can be lost in an edit, and every line after it is then unread with no
    finding. Each directive reaches one line, so the most a wrong one hides is one line.
  - **Why the line, not the token.** A text read whole has no markup Tessera reads, so a token there could only
    be marked by a syntax of Tessera's own inside the writer's code. A line can be marked in a comment. In a
    markdown file the code span already marks one token.
  - **What breaks if this is wrong.**
    - *As a waiver of a finding.* An identifier that reads as an id and resolves has no finding to waive: it stays
      a Citer of that Entry in every brief, and a renumbering rewrites it.
    - *With no reason asked.* A directive costs one word, and a writer told of a finding writes it without
      deciding anything. Asked for a reason, the least a person writes is two words, and an agent has to say why
      the token is no Citation, in the change a reviewer reads.
    - *With the reason read.* A reason that names its token, `NOTE-3 is a constant`, would make on the directive's
      own line the Citation the directive was written against.
    - *With an unused directive passing.* A directive left on a line after its token went, or moved off it by a
      formatter, takes out whatever is written there next: a Citation added to that line is in no brief, with no
      finding.
    - *With a token of the reason counted as taken out.* A reason that names its token keeps its directive used
      after the token leaves the line: `x = 4  # tessr:ignore NOTE-3 is a constant` passes once `NOTE-3` is gone
      from the code, and the unused directive above passes with it. The rule invites a reason to name its token,
      so the case it opens is the common one.
    - *With the reason left behind.* A `next:` that removes the word alone turns `# tessr:ignore NOTE-99 is a
      fixture id` into `# NOTE-99 is a fixture id`, refused `E-CITE-UNKNOWN`, whose remedy is the directive again:
      a `next:` that names a loop.
    - *Read inside a longer word.* The word in quotes, and an example of a directive in a one-line string of a
      test, `"x = 1  # tessr:ignore\n"`, would each act on the file that holds the string. Read as a word of its
      own, neither is a directive.
    - *Unread where nothing shows it.* On 2026-12-09 no line of the tracked text of eleven repositories, 96 200
      text files, rust-lang/rust and cockroachdb/cockroach among them, held the letters `tessr:ignore`: no text
      written before the directive is taken out by it.
    - *Without it.* The three findings of adr/madr once adopted are one placeholder, `ADR-0123`, in the front
      matter of three templates: a text read whole, where the one remedy is to exclude the three files, every
      true Citation of theirs with it.
    - **Accepted.** A writer told `E-CITE-UNKNOWN` for a wrong id can write the directive in place of the right
      id, in the same change, and the Citation leaves the graph: the count `check` prints and the change itself are
      what show it. A directive glued to its comment's marks, `#tessr:ignore` or `<!--tessr:ignore-->`, is none,
      and nothing reports it: the token it meant is still read, and still a finding where it was one. A sentence
      of a text read whole that writes the word bare is a directive, a refusal of Tessera's own quoted there
      included: its line is unread, and refused as unused where it holds nothing else. A format with no comment, such as JSON, takes
      no directive: its file is excluded or read. A line that holds a false token and a true Citation loses both.
      A reason is whatever follows the word: `false positive` passes, and so does the code that follows a
      directive written before it on its line, since Tessera reads no comment's end but `-->`.
- **A link destination is a path, never a Citation.** Inside a markdown file, the destination of
  an inline link or image and of a reference definition is out of the scope, as code is: no token in it is a
  Citation or a zero-padded lookalike, and the link is judged by C5 alone (ADR-8.2), which says whether it
  lands. The link's text stays in the scope, so `[NOTE-11](notes/NOTE-11.md)` cites `NOTE-11` once, by its
  text. It landed with C5, so the scope never had a part that nothing judges.
  - *Amended* on 2026-12-06 (RUL-200; built on 2026-12-07, but for the walk of `tessr find`, which is not built):
    **a link that lands on an Entry's document is an edge to that Entry, and still no Citation.** The graph answer
    already lists it, with the kind `link` and the node it names (ADR-30.2.1). The other readers of the Citation table
    list it too.
    - **The edge.** A link C5 reads (ADR-8.2: an inline link, an image or a reference definition, relative, outside
      code, in a markdown file of the Citation scope) whose destination resolves to the document of one Entry of a
      directory Registry is a link edge to that Entry. With a fragment that is the anchor of a heading, the edge is to
      the node that heading declares. With a fragment the file does not hold, or one that names an HTML `id` or
      `name`, there is no edge: no node is declared by it. A reference definition is one edge, at its own line,
      however many links use its label.
    - **Read wherever a Citation is read, judged or not.** A link in a history file, or in a file of a Registry that
      declares `check_links = false`, is read as an edge and never judged; a file `citations.exclude` matches is not
      read. The edges of a tree are then a function of its documents and its ledgers, never of what its configuration
      judges. A link edge in a history file is marked as a history Citer is.
    - **Who lists it.** `brief`, in its cites and its cited by, the citers and cites answers, the MCP door and the
      language server's references list a link edge beside the citations. The Knowledge base file carries it as the
      graph answer does, and `tessr find --follow` walks it (ADR-36.2.9). Completion inside a destination still
      answers nothing (ADR-25.2.14).
      - *Amended* on 2026-12-07 (RUL-200): **the kind is carried by each occurrence, never by a cites item.** The
        kind `link` is carried where each occurrence is listed: in `brief`'s cited by, the citers answers, the MCP
        door's `citers` and the language server's references, and the text form ends that line `· link`. `brief`'s
        cites and the cites answers list the node an edge lands on as they list any cited node, once, with no `kind`
        and no marker, as ADR-23.2.1 rules a cites item: one node a document cites by a token and by a link is one
        item, and a `kind` on it would be false of one of the two. **What breaks if this is wrong:** carried on the
        cites item, the kind either splits that node into two items, so a cites answer lists one Entry twice, or
        names one way of citing it and hides the other.
    - **Listed between two entries, and once.** These readers list no link edge whose two ends are in one Entry: a
      document's links to its own headings are its table of contents. They list no link whose own text holds a
      Citation of the Entry it lands on, or of a node of it: `[NOTE-11](notes/NOTE-11.md)` is one Citer, by its text.
      The graph answer lists every link, as built.
    - **Judged by C5 alone.** A link edge has `E-LINK-TARGET` and `E-LINK-ANCHOR` and no verdict of C4. A destination
      whose file is gone is a dead path, never `E-CITE-REMOVED`; a fragment whose heading was reworded is
      `E-LINK-ANCHOR`, never `E-CITE-IDENTITY`, since no identity is recorded for a link (ADR-6); the Cite-from policy
      (ADR-21.2) judges citations alone. A link edge is no numbering evidence (ADR-2.2) and no declaration.
    - **Rewritten as a path.** The exact-token rewriter never reads a destination. An act that renames a file rewrites
      the links that resolve to it: `sync` for the file of a draft it grants (ADR-2.2), `registry move` for the files
      it moves (ADR-8.2). A link left dead by a move git proves has one rewrite, which `tessr fix` applies
      (ADR-8.2). A fragment is rewritten by nothing: `tessr fix renumber` rewrites the citations of a section that
      moved, and a link to that section's heading is `E-LINK-ANCHOR` until a person corrects it.
    - **What reads citations alone.** A declared field that cites (ADR-21.2) and the `cites` predicate of `tessr
      find` (ADR-36.2.3) hold an Address the shape judges, and a link in such a value cites nothing.
    - **Why an edge and not a Citation.** A Citation is a token: read with no Ledger, judged by C4, rewritten byte for
      byte when its Address changes. Made a Citation, a link would make the Citation table depend on the ledgers'
      locators (section 5), and would need a verdict and a rewrite for each case above, each a second rule beside
      C5's. As an edge it is read by one join, a path C5 already resolved against the path an Entry is bound at, and
      it keeps the one judge it has.
    - **What breaks if this is wrong.** On the pinned clones of three public repositories adopted on 2026-12-06, read
      with the graph answer and their links judged, a link alone joins 117 of the 1 707 pairs of entries that
      ethereum/EIPs joins, 28 of the 523 of swiftlang/swift-evolution and 17 of the 22 of rust-lang/rfcs: without the
      edge, `brief` omits a Citer for each. Every one of the three is adopted with `check_links = false`, and the
      graph answer then lists no link at all, so an edge read only where links are judged would be read in none of
      them. Listed with a document's own links, a section's citers would be buried under its table of contents: 669,
      1 199 and 3 492 links land on a section of their own document, against 62, 8 and 1 on a section of another.
      Listed beside the Citation in its text, every `[EIP-1559](./eip-1559.md)` would be two citers: a link joins
      1 593 of those 1 707 pairs. **Accepted:** a link passes where a Citation would be refused `E-CITE-FROM`; a
      fragment that still lands after its document was restructured names whichever heading now makes that anchor,
      with no finding; a link whose text cites one Entry and whose destination lands on another has no finding; and a
      link into a File registry's file is no edge, its file being the document of no single Entry.
- **One table.** The Derived index computes one Citation table with this definition, and every
  consumer reads it: `check`, the exact-token rewriter (`registry migrate`, `fix`, `fix renumber`, `sync`), the identity
  judge, `brief`, the language server and the MCP door.
- **A declaration is not a Citation.** An Entry's own id where its Registry writes it (the first
  token of its root title line, a heading row's id, an id-keyed table row's key cell) declares what
  the Entry is and is absent from the table. A retired Entry whose file or row the tree still holds
  declares too (RUL-69), and so does an unregistered candidate whose own id position holds an id of
  its Registry, so a never-allocated row is one defect (`E-ENTRY-UNREGISTERED`), never also a
  dangling Citation. Exactly that one token is removed; the own id with segments, or anywhere else
  in the Entry, stays a Citation.
  - **Padded or not** (RUL-156). That token
    declares when it reads the Entry's own number in the declared prefix, with or without leading zeros:
    `# ADR-029 — …` is `ADR-29`'s title, never an `E-CITE-PADDED` of itself, and `tessr fix` leaves it. A padded token
    anywhere else stays `E-CITE-PADDED`, fixed by `tessr fix`, when its digits are as many as its Registry's own
    template pads to; a padded token in a title that names another number stays a Citation's finding; and a Provisional id or a former prefix in that position is judged as ADR-2.2 and
    the bullet below say. **What breaks if this is wrong:** a team whose titles pad as its file names do is told to
    rewrite every title, and `tessr fix` would do it.
  - **Padding of another width is never rewritten** (built on 2026-11-17; RUL-162.3, RUL-163.1). A token padded with
    leading zeros to a count of digits other than the width W its Registry's file-name template pads to (`{n:03}` pads
    to 3; an unpadded template pads to none, so every padded token of its prefix is of another width: decided, RUL-163.1,
    since Tessera has no width to read it against) may cite another numbering of the same prefix: a private repository's history wrote
    `ADR-0015` for a record that today's `ADR-15` is not. It is **`E-CITE-WIDTH`**, exit 1, never `E-CITE-PADDED`:
    `<token> reads as <id> but for a padding of <d> digits, where registry <key> pads the numbers of its file names to
    <W> digits, never those of its ids (`pads no number`, for none), so it may cite another numbering of <PREFIX>;
    expected an address without leading zeros, found <token>.`, its `next:`
    `if it means <id>, write <id>; if it cites another numbering, list its file in citations.exclude, or write it in a
    code span` in markdown, and, in a text read whole (YAML, front matter, source, plain text), where no markup exempts a
    token, `if it means <id>, write <id>; if it cites another numbering, write tessr:ignore <reason> on its line, or
    list its file in citations.exclude` (RUL-202). `tessr fix` never rewrites it, and no `next:` offers to. In history it is no finding, as
    `E-CITE-PADDED` is not; an ignore entry accepts it by name. The Entry's own title declares whatever its padding.
    **What breaks if this is wrong:** `tessr fix` would rewrite a v1 record's `ADR-0015` into today's `ADR-15`, a
    true reference to another document turned into a false one, at scale and silently.
  - **In text read whole, a lookalike may be a fixture** (built on 2026-11-18; RUL-166.1). A script, a YAML file or a
    markdown file's front matter holds no markup that exempts a token, so a deliberate fixture there, a padded id or a
    fake one, is a finding like any other, and a `next:` that names only the rewrite or the correction damages it.
    There, every `E-CITE-PADDED` names the exclusion beside it, as `E-CITE-WIDTH` does:
    - `E-CITE-PADDED` with one rewrite: `if it means ADR-15, write ADR-15; if it is a fixture, write tessr:ignore
      <reason> on its line, or list its file in citations.exclude` (RUL-202). Its rewrite is then one of a choice, so
      `tessr fix` plans none in that text, and `fix_plan.rewrites` still lists it. Its other forms end `; if it is a
      fixture, write tessr:ignore <reason> on its line, or list its file in citations.exclude`.
    - `E-CITE-UNKNOWN` names no exemption, in a text read whole as anywhere (ADR-26.2.24.7, RUL-206): its
      `next:` is the fetch or the correction alone, and `tessr explain E-CITE-UNKNOWN` names the code span,
      `tessr:ignore <reason>` and `citations.exclude`. Its actions rewrite nothing, so no choice is needed to keep
      `tessr fix` off a fixture, as `E-CITE-PADDED`'s is; and an agent acts on its `next:` alone, where a directive
      offered for an unknown id would make the default of the risk ADR-7.2 accepts, a wrong id taken out in place of
      the right one.

    In a markdown file's body, `E-CITE-PADDED` keeps `next: tessr fix`, an example there being written in a code
    span. Every such `next:` still ends each command's clause (AC-39). **What breaks if this is
    wrong:** on a script of deliberate fixtures in a private documentation repository, `tessr fix` rewrote 7 fixture lines, two into a tautology, and 8 fake
    ids were told to be corrected.
  - **A declared label is a declaration.** The text a declared label rule reads as a node's
    own label, its identity fields included (ADR-4.2), is no Citation: under `"{id}.{label} — "`, the heading
    `## ADR-6.D1 — …` of `ADR-6` declares `ADR-6.D1` and cites nothing.
- **A token in a former prefix is refused with its rewrite** (ADR-1.2). A token that would be a Citation were
  a Registry's former prefix declared, an Entry's own id included, is a Citation of that Registry refused
  `E-CITE-STALE`, its one rewrite the token with the declared prefix in place of the former one, its number and
  segments kept, which `tessr fix` applies. Its scope is the Citation scope: code and link
  destinations stay out, and in history it is listed, never a finding. A zero-padded lookalike in a former prefix is
  not read: under that prefix it was already a finding.
- **History is read, never judged** (RUL-113, RUL-169.7). `citations.history` lists git
  wildmatch patterns of files that are history (a changelog, a done log, a journal): their citations are
  in the one table, resolved and listed (`check` prints their count and how many do not resolve,
  `--json` lists each with the verdict it would have had, `brief` marks a history Citer), and they are
  never a finding, never subject to a Cite-from policy (ADR-21), and never rewritten by `sync`,
  `fix`, `fix renumber`, `registry migrate` or `registry move`. A path both excluded and history is excluded.
- **Four outcomes per path: exclude, history, debt, normal** (RUL-168, RUL-169). Every tracked text file
  of a repository has exactly one outcome, decided by its owner, which says whether its citations are in the graph,
  whether they are judged, whether a finding in it blocks a commit, and whether it counts as debt:

  | Outcome | In the graph | Judged | Blocks a commit | Counted as debt |
  |---|---|---|---|---|
  | exclude | no | no | no | no |
  | history | yes | no | no | no |
  | debt | yes | yes | no | yes |
  | normal | yes | yes | yes | no |

  - **The keys** are three lists under `[citations]`, schema 14: `exclude`, git wildmatch patterns, unchanged;
    `history`, git wildmatch patterns, the key `citations.record` of the bullet above under its new name, with every
    rule of that bullet; and `debt`, repository paths of files, each one file exactly, matched byte for byte, never a
    pattern and never a folder. `citations.record` leaves with the bump, with no alias (ADR-26.2.25). A file no list names is
    normal.
  - **Precedence.** A path `exclude` matches is excluded; else a path `history` matches is history; else a path
    `debt` lists is debt. A debt entry that `exclude` or `history` also covers holds no debt, and is stale (ADR-8.2).
  - **History is read, never judged**: it produces no finding, of any arm. Its citations stay in the one table, so
    `brief`, `citers`, the Prompt hint and the Knowledge base read them as links, and `brief` marks a history Citer.
  - **Debt is judged and never blocks.** A debt file's citations are judged as a normal file's, every verdict
    computed, and a finding of C4 or C5 located in it (ADR-8.2), `E-CITE-PROVISIONAL`, `E-CHECK-CONFLICT`,
    `E-CHECK-DEPTH` and `E-CHECK-BINARY` aside, is
    a debt finding: reported, counted, never an error. Every other finding located in it, an Entry's (C2, C3) or a
    shape's (C6), is judged as in a normal file: debt holds what old text cites and links to, never what an Entry
    is. `sync`, `fix`, `fix renumber`, `registry migrate` and `registry move` rewrite a debt file as a normal one,
    since paying debt down is what `tessr fix` is for. *Amended* (built on 2026-11-30; RUL-184): `tessr fix` rewrites
    inside a debt file only when a path names it, `tessr fix <path>…`, and a bare `tessr fix` leaves every debt file;
    `sync`, `fix renumber`, `registry migrate` and `registry move` keep rewriting it (ADR-26.2.25.7).
  - **Why debt is a list of files, not patterns.** A finding in a file that holds no debt blocks as before, and adding
    a file to debt is an explicit configuration change (RUL-168.2). A pattern or a folder would make every new file
    under it debt with no change to the configuration. Debt is held per file, and the owner answers per folder
    (RUL-169.1, ADR-26.2.25): the answer writes the folder's files as they stand, and a file created later is not
    debt until a configuration change says so.
  - **A debt finding's identity** is the ignore list's (ADR-11.2): its code, its path, and its Address or name as
    written, or, for `E-CITE-PADDED` and `E-CITE-WIDTH`, the token as written, or, for C5, the link's destination as written.
    Lines are not part of it. The commit notice counts debt with it (ADR-8.2).
  - **What breaks if this is wrong.** With history judged, a frozen text reds every commit that touches it; with debt
    unjudged, a debt file's rot is invisible, and paying it down has no measure; with debt as patterns, a new file in
    a debt folder carries new debt that no configuration change admitted.
- **A zero-padded lookalike is reported** (RUL-101): a token that would be a
  Citation but for leading zeros in its number (`ADR-001.2`), outside markdown code, is a finding,
  `E-CITE-PADDED`, naming the Address it resembles. Two structural exemptions keep a `{n:03}` file name
  silent, and nothing else does: the token follows `/` (a path
  component), or its number is followed by `-` and a slug's first character (a rendered title; an
  Address never continues with `-`). No exemption reads a file extension, since guessing extensions is
  inference; a bare `ADR-007.md` in prose is reported, its `next:` naming `ADR-7.md` (Entry `ADR-7`,
  section `md`), the Entry `ADR-7` alone, and the code span.
- **A code span is offered only for a file's name** (decided, not built; RUL-167.2). A refusal's `next:` offers to
  write a token in a code span, as a file name is written in prose, only where a code span exempts it (a markdown
  file's body) and the token's text is the name of a file git tracks: `E-CITE-SECTION` of `SPEC-1.md` offers it when a
  tracked path ends `/SPEC-1.md`, and `E-CITE-SECTION` of `ADR-1.9` never does, nor `E-CITE-PADDED` of `ADR-001.2`. The
  build already applies the condition to `E-CITE-SECTION`; `E-CITE-PADDED` with segments takes it too. Offered for
  any Address, the code span would teach a writer to silence a Citation that is broken, where the repair is the
  Address. The example clause a lookalike in a markdown body gains (above) is another offer, kept as it is: an example
  is written in a code span whatever its text.

## 3. Why

- One definition is what makes the verbs consistent by construction instead of by testing each
  pair.
- A path is not an Address. Read as a token, `[NOTE-11](notes/NOTE-11.md)` cites section `md` and is
  refused, with a code-span repair impossible inside a destination: 30 of the 142 first-check findings of
  a messy corpus had that shape (measured on 2026-10-28).
- Markdown authors write example addresses as code; a gate that refused examples would push them to
  delete true explanations. A real Citation is written in prose or a link.
- Refusing `ADR-12.md` in prose, rather than guessing which dotted suffixes are file extensions,
  avoids a list someone must keep; the fix (a code span) is one keystroke.
- Every minted Entry holds its own id in its title; counted as a Citation, every Entry cited itself,
  `brief` listed it under both cites and citers, and an edge every node has carries no information.
- An id never carries padding, so a padded token is silently inert today: a reader believes it
  links, and nothing checks it.
- Every project keeps frozen text that cites what has since been retired or removed. Before the history outcome,
  `exclude` made such a file invisible (its citers vanished from every brief) and anything else made it
  red; history is the third answer: seen, counted, owed nothing. Never rewriting it is what keeps it a
  record of what was written.

## 4. Consequences

- **False citations**: a declared prefix that is also ordinary text (`RM-1` in a changelog) is a
  Citation wherever it appears outside markdown code. The remedies are those of section 2, in order: a code span in a
  markdown file's body; in a text read whole, the identifier renamed or a directive on its line; a scope declared as
  not judged for an id of another numbering; and last `citations.exclude`, which takes every true Citation of the file
  with it. Prefixes are checked against `tests/`, its fixtures included, before they are declared.
- **File names in prose** are likely the commonest first-day refusal.
- **A team that writes real citations in backticks** gets no checking for them.
- **In a tree, a former-prefix token is read by `check` and its rewriters alone.** The language server shows it
  through `check`'s diagnostic; its semantic tokens and `brief` do not read it, since no tree `check` passes holds
  one. The Prompt hint reads a prompt, which is no tree, and names such a token through its one rewrite (ADR-22.2;
  built on 2026-11-18; RUL-167.9).
- **Source code, YAML and plain text are read whole**, so a criterion named in a test is traced to it.

## 5. Alternatives rejected

- **A directive that names codes, `tessr:ignore E-CITE-UNKNOWN`.** It would keep the token a Citation and waive a
  verdict of it, which is the ignore list's act (ADR-11.2), here granted by the branch that holds the finding. A
  code written there is a reason, and selects nothing.
- **A reason judged by its length or its words.** A rule a writer meets by padding, and one more thing to explain
  in a refusal.
- **A reason anywhere on the line, before the word too.** The text before a directive at the end of a line is the
  line's own code or prose, so every such directive would have one.
- **A pair of directives around a block.** An end lost in an edit leaves the rest of the file unread, with no
  finding (section 2).
- **A directive read anywhere in a line's characters, inside a longer word.** The word in quotes would be one, in
  the file that holds the string (section 2).
- **An unused directive as a notice.** `check` has no warning (ADR-8.2), and a directive that takes nothing out
  today takes out what is written on its line tomorrow.
- **A notice at each commit that adds a directive.** The change shows the directive beside its line, and `check`
  prints the tree's count in every run.
- **A minimum of digits for a token without a dash**, in place of the exact digits. `ADR12` would cite where `ADR7`
  does not, a rule no writer can predict; on rust-lang/rust a minimum of three still reads 17 tokens the width
  refuses, lint codes among them.
- **Reading either separator by default, or reporting the other spelling as a lookalike.** Outside prose the token
  is mostly an identifier (section 2): read by default it adds citers nobody wrote, and reported it would refuse
  them, 2 561 times in ethereum/ERCs.
- **A left boundary of its own for the form without a dash**, refusing a token after `/`, `{` or `#`. It would spare
  the file names and the escapes measured in section 2, about one token in a hundred on rust-lang/rust, at the cost
  of a second boundary rule beside the one every reader shares; a dashed id after `/` is a Citation today.
- **The form without a dash read in markdown alone.** Two scopes for one prefix, and a test that names a criterion
  would cite it under one separator and not the other.
- **Writing the space, `id_separator = " "`.** An id would be two words wherever it leaves Tessera: two operands to a
  shell and to a pasted `next:`, two fields to a reader that splits a line. The cost of reading without writing is a
  second spelling in a repository whose community writes the space, the one ADR-4.2 names for the width; under
  `"space"` the dashed id an agent copies is read as well.
- **A minimum of digits, or the exact digits, for the token with a space.** It would lose `ADR 7` where `ADR 12` is
  read, and every token of a Registry whose dashed ids are padded and whose prose is not (section 2).
- **Any whitespace between the prefix and the number, or a line break.** A tab or two spaces is no prose writer's id;
  a line break would make one Citation two lines (section 2).
- **A key of its own, or a list of separators.** A second key splits one fact, what is read, over two places; a list
  admits a combination no measured tree writes, a dash, nothing and a space. A value added later is a key's value
  added (ADR-1.2).
- **`§` as a segment marker**, `ADR-29 §2` read as `ADR-29.2`. A second grammar for a segment, which no measured tree
  writes after an Address.
- **A file's name or a word with a section read as an Address**, `web-client.md §4.1`, `roadmap §14`. It is a
  non-goal (section 2).
- **Read citations in code too, with an escape for examples.** Every specification would need the
  escape, and the gate would red on examples until then.
- **Never read a segment equal to a file extension.** A list someone must keep.
- **Count a declaration as a Citation.** A self-edge on every Entry.
- **A link destination equal to an Entry's bound path as a Citation of that Entry.** The Citation table
  would depend on the Ledger's locators, a second definition beside the token. Such a link is an edge of its own
  kind, which the readers list and C4 never judges (section 2; RUL-200).
- **A link edge only where links are judged.** A Registry found over existing documents is drafted with its links
  unjudged, so the repositories that link most would show no link edge.
- **Rewriting a link's fragment when its section moves.** The fragment is a heading's text, read by another rule than
  an Address, and the anchor a moved heading had is in no record: the rewrite would be a guess.
- **Lifting the destination out of the scope before links are judged.** When it was weighed, C5 was not built,
  and a dead destination would have been judged by nothing.
- **History as `exclude`.** Its citers would disappear from `brief`, and a Citation of a removed task
  in the done log could not be told from no Citation at all.
- **Rewriting the citations of history with the rest.** A file of history that changes when its subject is
  renumbered no longer records what was written.
- **Debt as a pattern or a folder.** Every new file under it would carry debt that no configuration change admitted.
- **Debt as one table with a reason per entry**, `[[citations.outcome]]`. The outcomes differ in grammar (patterns
  for two, paths for one) and in judging; a reason is the ignore list's review record for one false positive, while
  debt is old text accepted whole, at its owner's decision on adoption.

## 6. Acceptance criteria

- AC-68 — The token
- AC-78.a — A declaration is not a Citation
- AC-160 — History citations are resolved, listed and never failed
- AC-175 — A link destination is not a Citation
- AC-517 — A link that lands on another Entry's document is listed by brief, the citers and cites answers, both doors and the graph answer as an edge of the kind link, judged or not, and is no Citation
- AC-369 — In text read whole, a padded id may be a fixture: E-CITE-PADDED names the exclusion and tessr fix plans no rewrite there, and E-CITE-UNKNOWN's next line is one action that names no exemption
- AC-221 — Front matter is not markdown
- AC-235 — A refusal's advice offers a code span only where a code span exempts
- AC-387 — Every file has one of four outcomes, exclude, history, debt or normal: each is in the graph, judged, blocking and counted exactly as its row of the table says
- AC-388 — Schema 14 renames citations.record to citations.history with no alias, and citations.debt holds files, each one path exactly, never a pattern or a folder
- AC-466 — Under the relaxed cite policy, the default, a Citation reads an id whatever the leading zeros of its number, in every reader; strict keeps E-CITE-PADDED and E-CITE-WIDTH
- AC-523 — An inline directive takes its own line, or the next one, out of the Citation scope: no Citation, no declared name and no link of that line is read by any reader or changed by any rewriter
- AC-527 — A Registry that declares either separator reads both spellings of an id, and no rewriter and no fix changes the separator a writer chose
- AC-544 — A Registry that declares cite_separator space reads its ids written with one space, under its cite policy, and never writes one
