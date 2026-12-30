# ADR-4 — Two forms: the Registry form and the Document form

## 1. Context

A Registry must say two different things: how its documents are **named** (where an Entry's number
is read from, and how a minted file is named), and how a document's **inside** is addressed (which
sections and items have addresses such as `ADR-1.2`). Teams already have conventions for both, and
Tessera must work on their documents as they are, without guessing.

## 2. Decision

- **Two forms per Registry, both declared** (RUL-23).
  - The **Registry form** names documents: the Address prefix, `registries.<key>.prefix`, and a
    reversible file-name template, `registries.<key>.storage.file_name` (default `{PREFIX}-{n}.md`), which
    both numbers existing files and renders minted ones. A template has exactly one number field
    (`{n}` or zero-padded `{n:0W}`), at most one `{title}` and one `{PREFIX}`, separators that
    make every name parse back to its number, and ends in `.md`; a name that states a number the
    template cannot own (`ADR-012.md` under `{PREFIX}-{n}.md`) is refused `E-FORM-NAME`, since a reader
    would take it for that number. The title part is never compared, so retitling never moves a file.
    - **A file name's title field holds at most 60 characters.** Where Tessera renders `{title}` from a title, it
      writes the title's slug whole when the slug holds at most 60 characters. Otherwise it writes the slug's leading
      words that fit in 60, a word being what stands between two `-`; where the first word alone is longer, that
      word's first 60 characters. A character is a Unicode code point, under either slug policy. A cut that leaves
      digits alone is written as an all-digit slug is, `h` first, within the 60.
      - **Only the file name is cut.** A heading's slug, a declared name's key and the Entry's title stay whole, so
        no Address changes. An Address has a bound of its own, 255 characters for a slug (ADR-40.2.2).
      - **Only a name Tessera renders from a title**: a mint, a draft given its number, a move to a template that
        adds `{title}`, a rename `tessr setup detect` proposes from a heading. A title field carried over from an existing name is kept as it is, and no existing file is
        renamed: a name longer than the cap parses as before.
      - **Two entries may share a cut title.** The number tells their files apart, as it does for two entries of one
        title.
      - **Not chosen.** A cap on the whole path: the storage path would then decide how a title is cut. A hash of the
        dropped words: the number already makes the name unique. A setting: a template without `{title}` names files
        by number alone. A refusal of a long title: the title is the document's heading, and its length is the
        writer's.
      - **What breaks if this is wrong.** With no cap, a title of 200 characters renders a name longer than 200.
        Windows opens no path of 260 characters or more unless `core.longpaths` is set, so a clone under an ordinary
        root fails its checkout with `Filename too long`. With a cap set too low, two files of a Registry read alike
        in a listing.
  - The **Document form** addresses the inside. Undeclared, it is the **default form**: plain
    markdown read best effort (heading slugs, list positions, opt-in `{#id}` anchors), fixed by a
    golden fixture (RUL-15). Declared, it is a list of **label rules** (`on`, `shape`, `syntax`,
    `at`, `scope`, `required`): the team's own labels, with native nesting, are the Entry's only
    addresses, and they replace slug and position detection.
- **What an Entry must hold is a third declaration**, its Entry shape (ADR-21, RUL-115): it reads the Entry through these two forms and changes no Address.
- **Markdown only for now** (RUL-15); RST is a named later form, reached by a form migration.
- **A name tessr admits is portable** (2026-10-28), the same rule on every OS. Every storage path, every template, every
  locator tessr mints, adopts or judges as an Entry is a name Linux, macOS and Windows can all create: no component
  holds `< > : " | ? *`, a backslash or a control character (U+0000 to U+001F), ends with `.` or a space, or has a stem
  (its text before the first `.`, trailing spaces removed) equal, ASCII case ignored, to a Windows device name: `CON`,
  `PRN`, `AUX`, `NUL`, `COM0` to `COM9`, `LPT0` to `LPT9`, `COM¹`, `COM²`, `COM³`, `LPT¹`, `LPT²`, `LPT³`, `CONIN$`,
  `CONOUT$`. And no two paths tessr compares are equal under full case folding and NFC (Unicode 15.0.0, as adoption
  already compares candidates): two storage paths, or a minted locator and a tracked path. A storage path breaking it is
  refused as its other path rules are; a template, by T5, when its rendering for each number 1 to 9 with the title `x`
  is not portable; a mint whose rendered locator is not portable, `E-MINT-TITLE` before any number is allocated (a title
  "Con" under `{n}/{title}.md`), or equal under folding to a tracked path or to a place the Ledger holds,
  `E-MINT-EXISTS` (ADR-2.2); a minted locator that reads back as no number or as another one, `E-MINT-TITLE` before any
  number is allocated, as the title `10-year plan` in `{n}-{title}.md` at 2026, whose `2026-10-year-plan.md` reads as a
  date; a candidate or a bound Entry whose locator is not portable, `E-FORM-PORTABLE`, refused by convergence, adoption
  and `check` as `E-FORM-NAME` is. The slug policy is unchanged: heading addresses keep their slugs.
  - **A name that holds a byte that is no UTF-8 is not portable** (AC-643): macOS refuses
    to create it, and a Ledger's row and the configuration, which are UTF-8, cannot hold it. So a folder or a document
    so named is refused to `tessr setup declare` too, `E-DECLARE-PATH`, to `tessr registry move --path`,
    `E-CONFIG-SCHEMA`, and to `tessr relink`, `E-RELINK-TARGET`.
- **The id never carries padding.** An Address is `<PREFIX>-<n>`, the number without leading
  zeros; zero padding exists only in file names (`ADR-001-<title>.md` is the file of `ADR-1`).
  - *Amended* on 2026-12-06 (RUL-199; decided, not built): **a Registry may declare the width its ids are
    written at.** `registries.<key>.id_width` is an integer from 2 to 9, optional; with no key an id is written
    without leading zeros, as above. With `id_width = 4`, Tessera writes the id of number 296 as `SE-0296`, and a
    number with more digits whole, as `{n:0W}` writes a file name. A section's Address takes the same id before its
    segments: `SE-0296.motivation`.
    - **Identity is the number.** `SE-296` and `SE-0296` are one Entry, as ADR-7.2's `relaxed` policy reads them.
      Inside Tessera an Address holds the number: the Ledger, the Citation table, the Derived index and every
      comparison are unchanged, and the width is applied where an id leaves Tessera.
    - **Where it applies: every id Tessera prints or writes.** The text and the `--json` answer of every command, a
      finding's message and its `next:`, both doors, the Knowledge base file, the id `tessr mint` prints and the lead
      it writes, and the number a validation writes over a Provisional id. At one Coordinate an Entry's id is written
      one way in every answer, so two answers are compared by their id strings as before.
    - **What it never changes.** A token a document already holds: under `relaxed` both spellings of a dashed id are
      citations, neither is a finding (a token without a dash is read at the exact digits, below), and a rewriter
      that changes a token's prefix or segments keeps its digits as written (ADR-7.2): `OLD-296`, `OLD` a Former
      prefix, becomes `SE-296`, and a finding or a `next:` that states that rewrite states it so, while one that
      names the Entry names `SE-0296` (amended on 2026-12-07). The width applies to the digits Tessera chooses, never
      to those a writer chose. **What breaks if this is wrong:** a rewriter that padded the
      tokens it touches would change digits no finding names, so a `registry migrate` would re-spell every unpadded
      token of the repository along with its prefix, and each rewriter would read `id_width`, one more site of the build
      the width already reaches. A file's name, which the template writes. An address given as an argument, read
      whatever its padding.
    - **Independent of the template's padding.** Tessera's own source repository names its files with three digits and
      writes its ids with none, so a template's width decides no id.
    - **Refused with `cite_policy = "strict"`** (`E-CONFIG-SEMANTIC`, rule S16 of the rules across keys): `strict`
      refuses the padded token that the width has Tessera write.
    - **A change of the key needs no Ledger act and moves no file**, and on a Registry written with the dash it
      changes no verdict, since a dashed id is read whatever its padding: every id of the Registry is printed at the
      new width from the commit that lands it. On a Registry read without a dash it changes which tokens are
      citations too, as the separator's amendment below states (amended on 2026-12-09).
    - **The drafts propose it from the tree.** `init` and `setup declare` write `id_width = W` for a Registry whose
      template pads to W digits when, among the tokens of its prefix in the Citation scope whose number is below
      10^(W−1), more are written with exactly W digits than with no leading zero. They print `ids: written at <W>
      digits, as <an id>: <p> of <t> tokens of <PREFIX> in the tree write them so`. The line can be changed like any
      of the draft.
    - **The key arrives as ADR-1.2 rules a key added**: absorbed by a schema no release has carried, else with a bump
      of its own.
    - **Alternatives rejected.** *Take the width from the template*: the paragraph above. *Print each Citation as its
      writer wrote it*: one Entry would be printed two ways in one answer, and an id with no Citation has no writer to
      copy. *Leave it a limit*: reads would hold, and every id Tessera prints, and every id an agent copies from it,
      would be spelled as no document of that repository spells one.
    - **What breaks if this is wrong.** Without the key, Tessera is the source of a second spelling in a repository
      that had one: a search for the community's spelling stops finding the citations its agents write, and tools of
      that community that read the padded form miss them. Built with a gap, a surface that misses the width prints the
      other spelling beside the first; the criterion reads every answer of a fixture for an id written off the width.
  - *Amended* on 2026-12-09 (RUL-203; decided, not built): **a Registry may declare that its ids are
    written without a separator.** `registries.<key>.id_separator` is `"-"`, the default, or `""`. With
    `id_separator = ""`
    Tessera writes the id of number 277 as `E277`, with `id_width = 4` as `E0277`, and a section's Address as
    `E0277.examples`. A second key, `registries.<key>.cite_separator`, is `"written"`, the default, or `"either"`:
    it says whether a token written with the other separator is a Citation too (ADR-7.2). Neither key has a
    repository default, and the Global registry takes neither: `TERM-<n>` keeps its dash.
    - **Identity is the number**, as for the width. Inside Tessera an Address is unchanged, in the Ledger, the
      Citation table, the Derived index and every comparison. The separator is applied where an id leaves Tessera,
      and read where one enters (ADR-7.2).
    - **Where it applies: every id Tessera prints or writes**, the list the width has above, and the Registry table of
      the block `tessr setup agents` writes, which states each Registry's form. One function writes an id from its
      Registry and its number, and the width and the separator are its two parameters, so the two are built in one
      change: the width's build already has to reach every output.
    - **Built in one order: the directive, then the width and the separator together** (RUL-202.8, RUL-203.9). The
      directive of ADR-7.2 is built first, since a Registry read without a dash reads the identifiers named like its
      ids, and the directive on their line is their remedy. Then `id_width`, `id_separator` and `cite_separator` are
      built in one change, the width's included. **What breaks if this is wrong:** a build of `id_width` started from
      this section ships before the directive, and a Registry read without a dash has one remedy for an identifier,
      `citations.exclude`, which takes every true Citation of the file with it; built apart from the separator, every
      output is reached twice.
    - **What it never changes.** A token a document already holds: no rewriter changes a separator (ADR-7.2). A
      file's name, which the template writes: `{PREFIX}{n:04}.md` names `E0277.md` under either separator. A
      Provisional id, which keeps its dashes, `E-draft-<clone>-<k>`, until a validation writes the id over it in the
      declared form.
    - **Refused, `E-CONFIG-SEMANTIC`**, three rules across keys numbered after the width's S16, in the order they
      were decided. S17: `id_separator = ""` or `cite_separator = "either"` on a Registry whose prefix, or one of
      whose Former prefixes, ends in a digit: `H2` and `12` written together are also `H21` and `2`. S18: either of
      them where another declared prefix or Former prefix of the repository is that prefix followed by a digit, `E`
      beside `E1`: `E1-2` would read as an id of each. S19: either of them beside `cite_policy = "strict"`, whose
      lookalikes are dashed tokens. With these, a token has one reading: its trailing digits are its number.
      Any other value of either key is `E-CONFIG-SCHEMA`: the separator is the dash or nothing.
    - **A change of either key needs no Ledger act and moves no file, and it changes what is read.** From the commit
      that lands `id_separator = ""`, a dashed token of the prefix is no Citation, and under `"-"` one without a
      dash is none. A repository whose documents hold both spellings declares `cite_separator = "either"`, for as long
      as they do. Without a dash the width is read too (ADR-7.2): where a dashed id is read whatever its padding, a
      change of `id_width` on such a Registry changes which of its tokens are citations, and it lands with the
      rewrite of the tokens it leaves behind, which no command of Tessera plans.
    - **Read from the Desired state, the default branch's configuration.** `id_width`, `id_separator` and
      `cite_separator` are read as `cite_policy` and every key that loosens judging are (ADR-8.2): from the default
      branch, but for a Registry the Judged tree declares, whose keys come with its declaration. One change is read
      from the Judged tree, as ADR-8.2 reads a tightening: `cite_separator = "either"` where the Desired state holds
      `"written"`, which reads every token the Desired state reads and more. The keys are no structure in ADR-8.2's
      sense: identity is the number, so neither key changes what an Address is, only how its id is written and which
      tokens are read.
      - **The order that passes**, for a Registry that changes its separator: `cite_separator = "either"` first, read
        from the branch, so that every token of both spellings is judged there; then `id_separator`, with the rewrite
        of the tokens, which under `"either"` changes nothing that is read; then `cite_separator = "written"`, a
        loosening, which lands alone (ADR-8.2) and takes the other spelling out of the reading once it has landed.
      - **What breaks if this is wrong.** Read from the Judged tree, a branch drops its own findings by declaring a
        key: a dashed `ADR-99` refused `E-CITE-UNKNOWN` cites nothing once the branch writes `id_separator = ""`, a
        token `E0999` nothing once it writes `id_width = 5`, and the branch is green with no finding. It would be the
        one change of what is read that leaves nothing behind it, where a prefix changed leaves `E-CITE-STALE` on
        each old token and a form changed the rewrites of its moved citations (ADR-8.2). Read from the Desired state
        with no exception, `"either"` lands judged under `"written"`, and each token of the other spelling is judged
        first on the default branch, red there for findings no pull request showed.
      - **Accepted.** A change out of this order, `id_separator` and the rewrite of its tokens in one commit, is
        judged under the old reading: its rewritten tokens are read nowhere on the branch, and their findings stand
        first on the default branch; in a File registry the rows whose ids it rewrites are not read as its entries
        on the branch either. A width change on a Registry read without a dash has no such order, since `"either"`
        reads a token without a dash at the exact digits too: the tokens its rewrite writes are judged first on the
        default branch. Both changes are rare, made once by a team that migrates its spelling, and their failure is a
        finding, never a silence.
    - **The drafts propose it from the tree.** `init` and `setup declare` write `id_separator = ""` for a Registry
      when, among the tokens of its prefix in the Citation scope, more are written without a separator than with the
      dash, whatever their digits. They print `ids: written without a separator, as <an id>: <p> of <t> tokens of
      <PREFIX> in the tree write them so`, and the width's count above is then taken over the tokens of that form. No
      draft writes `cite_separator = "either"`, and a draft writes `"space"` on the evidence of the amendment below
      (amended on 2026-12-10). The line can be changed like any of the draft.
    - **The keys arrive as ADR-1.2 rules a key added**, with the width's.
    - **A stated limit: no character opens the completion list after such a prefix.** The trigger characters stay
      `-` and `.` (ADR-25.2.12), so after `E` the list opens when the writer asks for it.
    - **Alternatives rejected.** *Any string as a separator* (`_`, `#`, a space): each is another grammar, with
      boundaries of its own to decide and to measure; rust-lang/rfcs writes `RFC 2119` with a space 629 times, for
      its own RFCs and, a few times, for the IETF's. *Amended* on 2026-12-10: the space is read where a Registry
      declares it, and never written (the amendment below). *Take it from the template*: as for the width, a template
      decides no id.
      *One key of three values*: what Tessera writes and what it reads are two facts, and a Registry that changes its
      separator needs the second while its documents hold both spellings.
    - **What breaks if this is wrong.** Without the key, a repository whose community writes its ids unseparated has
      no citations. On the pinned clone of rust-lang/rust (2026-12-09), 518 error-code documents declared under the
      prefix `E`, upstream's text holds one dashed token of `E`, in a minified script, against 43 963 written as
      `E0277` is, which name 418 of the 518 documents (ADR-7.2). Built apart from the width, every output is reached
      twice, and a surface that misses one of the two prints a third spelling.
  - *Amended* on 2026-12-10 (RUL-210; decided, not built): **a Registry may read its ids cited with a
    space, and Tessera never writes one.** `cite_separator` takes a third value, `"space"`: a token of the prefix,
    one space and a number is a Citation of the Registry, beside the form `id_separator` writes (ADR-7.2). Every value
    of the key reads the written form; `"either"` adds the other separator Tessera writes, `"space"` the space.
    `id_separator` stays `"-"` or `""`, and every id Tessera prints or writes is in that form. The Global registry
    takes no value of the key.
    - **Refused, `E-CONFIG-SEMANTIC`, beside `cite_policy = "strict"`**: rule S19 names `"space"` too, since the
      lookalikes of `strict` are dashed tokens. Rules S17 and S18 do not name it: with a space between them, a prefix
      that ends in a digit and its number are one reading, `H2 12`, and `E 12` is no token of `E1`.
    - **Read from the Desired state, but one change.** `cite_separator = "space"` where the Desired state holds
      `"written"` reads every token the Desired state reads and more, and is read from the Judged tree, as
      `"either"` is (above). A change between `"either"` and `"space"` reads neither set whole, and is read from the
      Desired state, as every other change of the key is.
    - **The drafts propose it from the tree, on evidence alone.** `init` and `setup declare` write
      `cite_separator = "space"` for a Registry when the tokens of its prefix written with a space, as ADR-7.2 reads
      them, name at least 3 distinct numbers and every number they name is an Entry of the draft. They print `ids:
      also cited with a space, as <an id with a space>: <t> tokens of <PREFIX> name <d> numbers, each an Entry`.
      When the tree holds such tokens and the bar is not met, they write no key and print what they counted: the
      tokens, the distinct numbers and how many of them name no Entry of the draft. Tokens with a space count towards
      neither `id_separator` nor `id_width`. A Registry the draft declares `strict` (ADR-7.2) is never proposed
      `"space"`, and its count is printed.
      - **Why this bar.** It is the bar a prefix is proposed by when no link anchors it: tokens that name one number
        are no evidence (`UTF-8`), and a token that names no Entry, read on the first check, is a refusal the draft
        would have caused. On the adoption corpus of 2026-12-10, declared with the prefix `ADR`, 62 tokens with a
        space name 32 numbers, each a record, and the draft proposes the key. On rust-lang/rfcs, 622 tokens name 210
        numbers, and 123 of the tokens name no record: 93 are the text of a link to a discussion that has no document,
        and some are the IETF's (`RFC 2119`). The draft prints the count and writes no key.
    - **What breaks if this is wrong.** Proposed on any token, a repository adopted in one command reads a
      numbering it never meant as its own, `IETF RFC 2119` among them, refused on the first check or, in range,
      silent. Never proposed, the 62 citations of the adoption corpus stay text with nothing to say so but the printed
      count. Written as a separator, every id Tessera prints is two words to a shell and to every reader of a line
      (ADR-7.5).
- **An id's number is at least 1** (RUL-199, a stated limit). A file whose name states 0 under its
  Registry's template, `0000-use-markdown-architectural-decision-records.md` under `{n:04}-{title}.md`, holds no
  number: it is refused `E-FORM-NAME`, `counter_start` is at least 1, and a token whose digits are all `0` cites
  nothing (ADR-7.2).
  - **Why 0 stays out.** A Ledger's counter is the highest number granted, and it starts one below the first number.
    A number 0 needs a counter that starts below 0, in the Ledger and in every record that keeps a counter for a
    prefix: its floor, the witness of a clear, a reset (ADR-2.2, ADR-13.2). Those are the records that keep a number
    from being granted twice. In the adoption measurement of six public repositories, December 2026, one repository
    held one such record.
  - *Amended* on 2026-12-06 (RUL-199; built on 2026-12-07, AC-515): **the drafts keep the template, and the
    refusal names an action that works.**
    - `init`, `setup declare` and `setup detect` no longer count a name that states 0 against a candidate template:
      the template is judged on the folder's other files. A draft that proposes it writes each such file into
      `exclude`, and its coverage reads `excluded (states 0, and an id's number is at least 1)`, then, once per
      Registry, `to give such a document an id, rename it to a number no file states before you declare`. The line
      built reads `not proposed: {n:04}-{title}.md numbers 18 files and refuses 1`, after which the draft falls back
      to the default template and proposes to rename every record.
    - `E-FORM-NAME` for such a name says what it found: `<path>: the file name states 0, and an id's number is at
      least 1, so the file holds no number; expected a number of 1 or more, found the digits <digits>`. Its `next:`
      reads `if it is no record, exclude it (registries.<key>.storage.exclude); if it is one, rename it so that its
      name states a number no file states`. The line built offers the template's rendering of the number, which is the
      name the file has, or a template that owns it, which no template does.
  - **What breaks if this is wrong.** The limit leaves one record of such a repository without an id, and a Citation
    of it inert. Lifted wrongly, it changes what an empty counter means in every Ledger.
- **One Registry is one folder and one template** (RUL-199, a stated limit). A Registry's storage is one
  path, its template holds at most one `{title}`, and a prefix belongs to one Registry (UGD-15.8, S1). So one
  numbering whose documents lie in several sibling folders, `keps/<group>/<n>-<title>/README.md`, is not one Registry.
  A Registry declared over one of those folders holds that folder's numbers, and a Citation of a number another folder
  holds is `E-CITE-UNKNOWN` there.
  - **No template field that matches a folder is decided.** In the adoption measurement of six public repositories,
    December 2026, one repository had this layout. A field that matches one folder name would have numbered 649 of its
    686 numbered folders: 37 lie two folders down, 7 older records are files beside the folders, and one number is
    stated in two folders. Where `tessr mint` writes a new Entry among the folders has no answer the declaration
    gives. A template's grammar is permanent once a configuration is written to it, and a limit is lifted when a
    design answers the depth and the mint.
  - **What breaks while it stands.** Such a repository adopts one of its folders, or none. With one folder adopted,
    a Citation of a number another folder holds is a finding: 819 of the 900 unknown citations of the folder measured.
- **Slugs are one project-wide policy** (RUL-21, RUL-22): `project.slugs`, `"ascii"` when absent,
  `"unicode"` for a project written without Latin letters, with Unicode 15.0.0 tables fixed by
  Tessera and carried by it, never taken from the runtime.
- **No shared forms** (RUL-25): each Registry declares its own Document form.
- **Forms are detected only at `init`'s draft and on demand** (RUL-24), by `tessr setup detect`,
  which writes a declaration diff, or prints it under `--plan`; at runtime only the declared form or the default applies, so
  no document's content changes how another maps. Detection never drops a declared template unless
  a candidate numbers more files with no refusal. Every unpadded candidate template has its padded twin
  (`{PREFIX}-{n}.md` and `{PREFIX}-{n:0W}.md`), so a name one candidate refuses for its padding is read by
  another, and a name states its number to `setup detect` and `adopt` alike (2026-10-30).
- **A proposed file name may read what a project wrote; a read never does** (2026-10-30). The title a
  rename or a `registry move --template` renders is the root heading less its **id lead**: the id (prefix, `-`,
  digits reading the Entry's number, or the digits alone) and one separator among `—`, `–`, `-`, `:`, `.`
  or, after a prefixed id, spaces alone, a match fixed by the User guide; an empty remainder is no title.
  A name proposal is shown on a plan before anything moves; `brief`'s title, which is served as the
  document's own, strips only the lead `tessr mint` writes. A four-digit number reading 1900 to 2099 is a
  year to the rename proposal, never proposed as an id.
- **A document with no root title heading takes the title its front matter states** (2026-12-06, from the adoption of
  ethereum/EIPs, whose 989 records keep their title in front matter and hold no level-1 heading). The front matter's one
  top-level `title` key, written at the start of its line, whose value is a YAML scalar on that line alone, plain or
  quoted, is the Entry's title wherever the root title heading is read: `brief`, `status`, the doors, the Prompt hint,
  the equal titles, and the name title a rename or a `registry move --template` renders. It is still front matter: it
  declares no id, it is no node, and its tokens are Citations as before. A root title heading wins over it. A value
  the reader would have to guess, two `title` lines, a value continued on the next line, a block scalar, a flow
  collection, YAML's null or an escape other than `\\`, `\"`, `\/` and `\t`, gives no title.
  - **Not chosen.** A front-matter title over a heading: the heading is what a reader of the page sees. A YAML
    parser: a title is one line, and a parser's reading of the rest of the block would decide nothing here. The
    other fields of front matter (ADR-36) stay unread.
  - **What breaks if this is wrong.** Without it, every Entry of such a Registry has an empty title: `brief` and
    `status` name nothing, the Prompt hint matches no title, and `registry move` to a template with `{title}`
    refuses every Entry `E-MOVE-TITLE`. With a guessed multi-line value, a title would differ from what the
    site that renders the document shows.
- **A date lead is never a number** (from the build of ADR-26.2.21; built on 2026-11-17). Where a
  template's number field would read a **date lead**, four digits from 1900 to 2099, then `-` and two digits from 01
  to 12, optionally `-` and two digits from 01 to 31, as in `2026-08-18-v1.md` or `2026-01-standup.md`, that template
  does not number the name: the name states no number. One reader decides it for every template, declared or a
  candidate, so `setup detect`, `adopt`, convergence and `check` read a dated name alike: not numbered, adopted under
  the counter's next number like any unnumbered file, and never `E-ADOPT-NAME-NUMBER`. Each surface says it in its
  own column's grammar (RUL-167.2; built so): `setup detect`'s outcome column, whose labels stand bare
  (`excluded`, `refused (E-FORM-NAME)`), reads `not numbered (a date)`, and `adopt`'s note column, whose notes are
  parenthesised whole (`(at ledger creation)`), reads `(not numbered: a date)`, as the build prints them. A bare year,
  `2024-roadmap.md`, is no date lead and keeps the year rule above. An Entry already bound at a dated name stays bound
  by its recorded locator; its name states no number, so nothing contradicts it. **What breaks if this is wrong:**
  read as numbers, five dated audits are five files stating 2026, and every route that numbers them, a proposal or a
  `next:`, ends in `E-CONVERGE-DUPLICATE` or grants a date as an id for good.
- **The number a document bears** (AC-draft-38e81b-1; decided, not built). It is read from the file's own name alone, by one
  function. The name is taken without its ending. For a `README` or an `index` file, whatever its ending, it is
  the name of the folder that holds it.
  - **The form.** The name begins with the Registry's prefix or a Former prefix, in any case, then at most one of `-`,
    `_`, `.` and a space, or with neither. Digits follow, reading a number of 1 or more. `adr002-x.md`,
    `BEP20.md`, `0002_x.md`, `07.md`, `0003-x.rst` and `0001/README.md` each bear a number.
  - **It is doubtful, and never settled by `tessr`, in three cases.** A letter follows the digits (`0229a.md`, `5A.md`).
    A second number follows a dot (`2.0-x.md`). The digits are a date of eight, `20250131-x.md`. Such a name may state a
    number, and a person says which.
  - **It states none** where the number is 0, where the digits open a date lead, below, or where two letters or more
    follow digits that neither the prefix nor a 0 opens, as in `2fa-login.md`.
  - **A Registry at the root** reads the names at the root and the folders that directly hold a `README` or an `index`
    file, never a file further down.
  - **Not read.** A heading, a front-matter field, the text of a document, and a likeness between two names.
- **Label shapes**: `number` (`4`, `4.1`), `section` (`7a`, `14a.1`, RUL-49), `code` (`D4`), and
  `token` (for delimited syntaxes such as `{#d4}`). An anchored or labelled node has exactly one
  Address; its slug path stops resolving (RUL-30). Anchors may stand on list items (RUL-31).
  - *Amended* on 2026-12-10 (ADR-26.2.26.5): **a label rule may stand on a paragraph.** `on =
    "paragraph"`, shape `code`, syntax `"{label}. "` at the start: a paragraph of a section that opens with such a
    label is a node, child of its section, addressed `<id>.<label>` and ranged over its own lines. A paragraph no
    rule matches is no node and takes no default Address, so the rule adds nodes and moves no other Address. It is
    never `required` (rule S22, below). **What breaks if this is wrong:** without it, a design document that writes its decisions as
    `D3.` paragraphs has no Address for a decision; with a default Address for paragraphs, every declared form would
    renumber the default Addresses of the nodes after the first paragraph.
- **The Document form covers anything a user can declare** (RUL-156). A team writes its labels in its own convention, and a convention whose label
  text is made of fixed literals, one label and the Entry's own identity is declarable.
  - **Literals alone hold one Entry.** Literals around exactly one `{label}`, `{{` and `}}` being literal braces: a
    heading `## ADR-6.D1 — Keep the index` is declarable by literals for one Entry only, `syntax = "ADR-6.{label} — "`
    addressing `ADR-6.D1` and leaving `## ADR-5.D1 — …` unlabelled in `ADR-5`; the identity fields below declare it
    for every Entry.
  - **Identity fields.** A syntax may also hold `{id}`, `{PREFIX}`, `{n}` and `{n:0W}`, which read the Entry's own
    identity: `{PREFIX}` its declared prefix, or a former one read as the declared one (ADR-1.2); `{n}` its number,
    `[1-9][0-9]*`; `{n:0W}` its number rendered with at least W digits, as the file-name template renders it
    (`{n:03}` reads `006`, `119` and `1234`); `{id}` is `{PREFIX}-{n}`. A syntax holds exactly one `{label}`, at most
    one number field and at most one prefix field, `{id}` counting as one of each, and a literal between every two
    fields, and no `{label}` between two identity fields; any other syntax is refused `E-CONFIG-SCHEMA`, format
    `tessera-label-syntax`. The identity fields add no segment: under `"{id}.{label} — "`, `## ADR-6.D1 — Keep the
    index` is `ADR-6.D1`. The **identity lead** of a syntax is its span from its first identity field to its last,
    the literals between them included: `{id}`, `{PREFIX}-{n:03}`, or `{n}` alone.
  - **A draft's label holds its Provisional id, and `sync` renders it** (decided, not built; from the build of this
    section). A Provisional id has no number, so `{n}` and `{n:0W}` have no rendering until `sync` grants one. In a
    draft, an Entry whose id is a Provisional id (ADR-2.2), the identity lead is written and read as the Provisional
    id whole, whatever fields it holds: under `"{PREFIX}-{n:03}.{label} — "` or `"{id}.{label} — "`, `mint
    --provisional` writes the skeleton's heading `## ADR-draft-3f9a2c-1.D1 — `, and the draft's form reads it as the
    label `D1` of that draft. `sync`, granting the draft its number n, rewrites in the draft's own file each label's
    identity lead to the lead rendered with n and the declared prefix, `## ADR-007.D1 — ` or `## ADR-7.D1 — `, in the
    same rewrite as the draft's first line; a Citation of `ADR-draft-3f9a2c-1.D1` elsewhere becomes `ADR-7.D1` by
    ADR-2.2's rewrite. A mint with a number renders the lead with it at once. **What breaks if this is wrong:** a
    skeleton rendered with a guessed number would carry a false id into the tree, and a draft under a required rule
    could never pass its own form until synced.
  - **A label never contradicts its Entry.** A node whose text matches the syntax with another Entry's number or
    prefix is refused `E-FORM-LABEL`, never left unlabelled: `## ADR-7.D1` inside `ADR-6` would otherwise read as
    `ADR-7`'s to every reader. This is the rule for a file name (ADR-5.2), applied to a label.
  - **A node's own label is a declaration** (ADR-7.2): the text a declared rule reads as a node's label, its identity
    fields included, is no Citation of that node.
  - **Unlabelled nodes, declared.** `registries.<key>.document.unlabelled` is `"none"`, the default and the closed form
    above, or `"default"`: a node no rule labels keeps the Address the default form gives it (UG-8.2), computed as
    with no declared form, so a team that labels its decisions and leaves its other headings plain keeps every
    Address. A labelled node has its label's Address alone (RUL-30), and a label Address equal to a default Address,
    compared as A11 compares anchors, is refused `E-FORM-LABEL`.
  - **Detected.** `tessr setup detect` adds, after its six fixed candidates (UG-14.1), the identity-qualified heading
    rules, in this order: the leads `{id}` then `{PREFIX}-{n:0W}`, the latter only when the Registry's file-name
    template pads to W; the shapes `code`, `number`, `section`; the separators ` — `, ` – `, ` - `, `: `, `. ` and
    one space; each rule `"<lead>.{label}<separator>"`, `on = "heading"`, `scope = "entry"`. The first that matches the
    most headings is proposed when it matches at least one, every node it matches states its own Entry's id, no node
    is matched by it and by the proposed plain heading rule, and the form yields no `E-FORM-LABEL`. It carries
    `required = true` when it matches every heading below the title; otherwise the form carries `unlabelled =
    "default"` unless the proposed plain heading rule labels every other heading. So a proposal that adds identity
    labels drops no Address.
  - **`kinds` lists the forms a Registry serves, unlabelled nodes included** (decided, not built; RUL-167.2). Under
    `unlabelled = "default"`, `GET /v1/kinds` and the MCP door's `kinds` list, after the label rules, `{"form":
    "default", "nodes": "unlabelled"}`, and `tessr status`'s forms line ends `, default (unlabelled nodes)`: an agent
    that reads `kinds` to learn which Addresses exist meets every Address the form serves. With no declared form the
    item stays `{"form": "default"}`, every node's.
  - **One schema bump.** The identity fields and `unlabelled` are values and a key an earlier build refuses, so they
    arrive together with the next schema, whose bump lands alone (ADR-1.2).
  - **What breaks if this is wrong.** A convention that holds the Entry's id, the commonest way to make a decision
    citable across files, cannot be declared, and every Citation written to it is refused with a `next:` that asks
    the team to rewrite a true Citation. Read loosely, a label that names another Entry's id would give a node two
    readings, one by its file and one by its text.
- **The heading rules a form marks `required` are one set** (RUL-204).
  - **The rule.** Every heading below the title carries the label of one of the heading rules marked `required`. A
    form with one such rule reads as before: every heading carries its label.
  - **None outside the set.** A heading rule not marked `required` beside a heading rule marked `required` is refused
    `E-CONFIG-SCHEMA` when the configuration is read, located at that rule, `registries.<key>.document.labels[<i>]`,
    one error per such rule, with the `next:` `add required = true to this rule, or remove required from every heading
    rule of registries.<key>.document`. Under the set it could label no heading without that heading being refused.
    `required = false` written out is not marked. Item rules take no `required` and stay outside the rule.
    - *Amended* on 2026-12-10 (ADR-26.2.26.5): **a label rule's keys under its `on` are rule S22 of the rules across
      keys, refused `E-CONFIG-SEMANTIC`**, as S9 is for a `rows` table. S22: `required = true` stands only on a heading
      rule; where one heading rule of a form is marked, every heading rule is; a paragraph rule is of shape `code`,
      syntax `"{label}. "`, at the start. Each break keeps its location and its `next:`. `E-CONFIG-SCHEMA` stays for a
      value the build cannot read: a key, a type, a pattern, a section with neither title nor label.
      - **Why.** `E-CONFIG-SCHEMA` makes a configuration unreadable (ADR-6.2). A commit holding one is then a
        readable boundary: every Citation written before the commit that repairs it, of every Registry, gets
        `E-CITE-HISTORY` and loses its own verdict. A configuration that breaks S22 still has one reading. A
        `required` on an item or a paragraph rule changes no node. A heading rule outside the set has its headings
        refused. In the working tree the two codes refuse alike: exit 1, every writer refused, no arm after C1 run.
        Only `E-CONFIG-SEMANTIC` carries a rule number a reader looks up, where the published schema admits
        `required` on every label rule.
      - **What breaks if this is wrong.** A commit that breaks S22 is read with the rule it declares, as one that
        breaks S1 to S21 is. A paragraph rule without its dot can then make `S3 stores…` a node of that commit's
        reading, so a Citation's lineage there may rest on a node ADR-26.2.26.5 rules out. Under `E-CONFIG-SCHEMA`,
        every Citation written before the repair would get `E-CITE-HISTORY` instead.
  - **The refusal names the whole set.** A heading that carries none of the set's labels gets one `E-FORM-LABEL`, `a
    heading lacks a required label`, whatever the number of rules. Its `next:` renders each rule of the set as a
    heading of that Entry holds it, in the order the form declares them, separated by `, ` and the last by ` or `:
    `write the label as "<label>. " (section) or "<label> " (section) in this heading`. With one rule it is the line
    it is today.
  - **No schema bump** (ADR-1.2, RUL-205). Schema 14 absorbed the set before a release carried it.
    Read before it, a form of two required heading rules refused every heading below the title, since a heading
    carries one label and each required rule demanded its own; the set refuses no document that passed then.
  - **`setup detect` is unchanged.** It proposes at most one plain heading rule and one identity rule, and marks one
    `required` only when it reads every heading, so the other then reads none and is not proposed. It never proposes a
    set of two, which a team declares by hand.
  - **Alternatives rejected.** *A Document form per document*: each document that numbers its headings in two syntaxes
    holds both, so a form chosen per document reads none of them whole, and a section's Address would hang on the
    choice of form. *A report of the headings no rule reads*: under `unlabelled = "none"`, the default, a heading left
    plain on purpose and one left plain by mistake read alike, so the report either warns on the first or is switched
    on per Registry, which is the set without its guarantee. *A stated limit*: a heading no rule reads stays silent, and
    `required` beside a second heading rule stays a declaration that refuses every heading the other rule reads. *One
    rule that reads two syntaxes*, such as a dot written only after a one-part number: a change to the label syntax
    that none of the public registries counted on 2026-12-09 needs, since none numbers enough of its headings for
    `setup detect` to propose a rule (RUL-204).
  - **What breaks if this is wrong.** Without the set, a team whose documents write `## 1. Terms` and `### 1.1 Scope`
    declares two rules and cannot require either: a heading neither rule reads has no Address, `check` says nothing,
    and the gap shows only when someone cites that heading. Read as any-of without the refusal of a rule outside the
    set, a form could hold a rule every one of whose matches is refused. Absorbed by a schema a release had carried,
    the set would meet a build of that release, which reads a form of two required rules and refuses every heading of
    the Registry; before a release, only builds of Tessera's source repository read schema 14, and no configuration
    they are known to judge holds such a form.
- **Form migrations** (RUL-16): `tessr registry migrate <registry> [--plan]` moves a Registry from
  one Document form to another and rewrites every Citation whose Address changes; `--plan` writes
  nothing; both are idempotent.

## 3. Why

- Naming and addressing change for different reasons and in different tables (a Registry's `storage` and its
  `document` form), so one setting for both would couple a file rename to every inner Address.
- A reversible template, unlike a regular expression, also renders names, so one rule numbers an
  adopted file and names a minted one; its rules T1–T7 make `parse(render(n, t)) = n` hold for
  every number and title, proven, and a random test of 122 331 templates found no counterexample.
  The proof. Bind `{PREFIX}`; what is left is literals, the digit string D (the rendering of n, which reads back as
  n), and at most one slug S, never empty and never holding `/`. *No title:* the fixed text pins the
  digits to D's position. *Number before title* (`A D B S C`): B is not empty (T3) and does not begin
  with a digit (T4), so the digit field is exactly D. *Title before number* (`A S B D C`): the parse
  takes the longest title, and a longer one than S exists exactly when B occurs in `B + D` at an offset
  k with `0 < k < |D|`; in both cases (`k ≥ |B|`, or B of period k) B is then digits only, which T3
  refuses (a prefix always begins with a letter). The clause is also necessary: for a digits-only B,
  the number whose decimal is `1 B 1` renders `… S B 1 B 1 C`, which reads back as title `S B 1` and
  number 1.
- Declared labels let an author's own numbering (`4.1`) resolve as written, with nesting
  (`ADR-1.4.1`), instead of a slug that changes when a heading is reworded.
- One slug policy per project avoids the footgun of one heading with two addresses in two
  registries; ASCII slugs type on any keyboard and pass any shell or URL unencoded.
- Detection at runtime would make an oddly shaped document change how others map; on demand, a
  human reviews what it proposes.
- **Why a proposal may read a lead and a read may not**: an id left in a proposed name (`ADR-18-adr-18-...`)
  is visible on the plan and costs a rename, while a title served by `brief` with a guessed lead removed is
  a fact about the document nobody reviews. A heading naming another number than the file's keeps its
  text, so the contradiction stays visible in the proposed name.
- **Why a year is never proposed**: a rename line run as printed grants the number its new name states, for
  good, at the adoption after it; `notes/2026-01-standup.md -> notes/NOTE-2026.md` would make a standup
  `NOTE-2026`. A withheld line costs one hand rename; a false one costs an id.
- **Why a name states its number whatever the templates** (AC-draft-38e81b-1): `adr_02.md`, `spec-2-wire-format.md` and `Spec
  03.md` open with the Registry's own prefix and one number. Read as stating none, each was given another number for
  good, in silence, and a mint gave its own to a new document. A rename line that keeps 2 is read by a person before it
  runs. Over the file names of 42 public repositories, the names it misread were almost all those of images
  and annexes, which bar a number and get none.

- **Portable names**: a Registry valid on Linux must not break a Windows checkout or collide on a
  case-insensitive filesystem (NTFS, and APFS by default), and validity must be a function of the
  configuration and the paths, never of the machine that checks it, or a check would pass on one
  contributor's machine and the checkout fail on another's. Adoption already refused candidates equal
  under case folding; the rule extends that to every name tessr admits.

## 4. Consequences

- **A declared form is closed**: every unlabelled node is unaddressable. `setup detect` reports how many
  addresses a proposal drops and `registry migrate` refuses orphaned citations, but a hand edit of the form
  that skips `registry migrate` is caught only by `check`.
- **A heading no rule reads** has no Address. Where the form's heading rules are marked `required`, `check` refuses it;
  where none is, nothing says so until someone cites it, and a Registry that wants every heading checked marks every
  heading rule `required` (section 2).
- **Slug fragility in the default form**: a renamed heading changes its Address, and an inserted
  heading or item shifts positions and duplicate suffixes; anchors or a declared form are the
  remedy, and `check` refuses a Citation of an Address that moved.
- **Anchor display**: some renderers, GitHub among them, show `{#d4}` literally.
- **Loose number shapes**: a rule `number` `"{label} "` reads `## 2026 plans` as label `2026`;
  declared behaviour, visible in `setup detect`'s coverage.
- **Parser drift**: a parser change that moves one Address is a new build, whose records the code
  before it never wrote (ADR-6.2); the golden fixtures are the tripwire.
- **Portable names cost a few titles and paths**: a title whose slug is a device name cannot be
  minted under a template where `{title}` is a whole component, and a repository already holding
  such an Entry reds with `E-FORM-PORTABLE` until it is renamed (an exact move, followed). Path
  length is not ruled: it depends on where a clone lives, not on the repository.
- **Repetition**: a team with five registries in one convention writes the label rules five times.
- **The year rule withholds real ids**: entries numbered 1900 to 2099 named under another template get no
  rename line, each withheld `date`, and are renamed by hand.
- **The id lead is a fixed set**: a project writing `ADR-18 |` or `[ADR-18] ` before its titles keeps the id
  in proposed names, visible on the plan.

## 5. Alternatives rejected

- **A regular expression for file names.** It numbers files but cannot render one, so minting and
  adoption would need two rules; replaced by the template.
- **Slug autodetection per document.** Runtime inference; replaced by declaration.
- **A slug policy per Registry.** Two addresses for one heading.
- **Named forms shared across registries.** One more indirection to read before knowing a
  Registry's addresses, for verbosity only.
- **Renumbering documents to fit the tool** (for `7a`-style numbering). Real specifications use it;
  a `section` shape was added instead.

## 6. Acceptance criteria

- AC-32 — Slug golden
- AC-33 — Rename moves the Address
- AC-34 — Anchor stability
- AC-36 — Migration
- AC-42 — Template grammar
- AC-43 — Reversible template
- AC-43.a — Strict T3, NFC slugs
- AC-44 — Default naming, no runtime inference
- AC-47 — Native numbering
- AC-48 — Label conventions
- AC-49 — Label refusals
- AC-50 — Runtime never infers a Document form
- AC-51 — Renumbering is visible
- AC-61 — No shared forms
- AC-187 — Names tessr admits are portable
- AC-643 — A file or a folder whose name is no UTF-8 is refused before anything is written, and takes no number
- AC-214 — A proposed name drops the heading's id lead, and a move with no title is refused
- AC-215 — A name padded where its candidate is not states its number
- AC-339 — A label syntax may hold the Entry's own id, prefix and padded number, unlabelled nodes may keep their default Address, and a label never contradicts its Entry
- AC-340 — setup detect proposes a heading rule holding the Entry's own id, and the proposal drops no Address
- AC-346 — A field name read from bold text drops its trailing white space, for detect and for the shape judge alike
- AC-347 — setup detect reads only what a template reads: padding from the number field, no date as a number, no number twice, and no proposal it would refuse
- AC-495 — A file name Tessera renders from a title holds a title field of at most 60 characters, cut between words
- AC-draft-38e81b-1 — A document bears the number its own name states, whatever the naming its Registry declares
- AC-515 — A file whose name states 0 holds no number: the draft keeps the template and excludes the file, and the refusal's next line names an action that works
- AC-516 — A Registry that declares an id width has every id written at that width, in every answer and every rewrite, and its numbers are read as before
- AC-526 — A Registry that declares an empty id separator has every id written and read without the dash, and a token is read only at exactly the digits Tessera writes
- AC-546 — The drafts propose cite_separator space only when the tree's tokens with a space name at least three numbers, every one of them an Entry of the draft, and print the count either way
- AC-529 — A Document form whose heading rules are all marked required reads every heading under one of them, and refuses a heading that carries none of their labels once, naming every required syntax
- AC-530 — A Document form with a single heading rule marked required reads and refuses its documents as before
- AC-531 — A heading rule not marked required beside a heading rule marked required is refused when the configuration is read
