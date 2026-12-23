# ADR-draft-198223-1 — Documents outside Markdown are numbered by name and read as text, and a role cites when its Registry declares it

## 1. Context

`tessr` keeps numbered documents in Markdown alone (RUL-15). A series written in reStructuredText or AsciiDoc cannot
be held, whatever the shape of its names. In the adoption study of thirty projects (2026-12-23), two are kept out by
the format alone: python/peps with 749 documents and jenkinsci/jep with 67. A copy of each with its files renamed
`.md` is adopted whole.

The first cites by a role, `` :pep:`8` ``, 3 708 times in its `.rst` files. The second cites as `JEP-305`, a token
that is read already in any text file.

One failure stands beside the need: a mint grants a number that a file of an unread format states, at any grant, in a
Registry of any format.

## 2. Decision

### 2.1. A number comes from a name, whatever the format

- **A template may end in `.rst` or `.adoc`**, as in `.md`. The suffix is the format: no key names it. A Registry
  holds one format, and its candidates are the files of its template's suffix. `README`, `index`, `template` and
  `_template` with that suffix are never entries, as ADR-5.2 rules them for `.md`.
- **Everything that reads the name alone is unchanged**: adoption, the Ledger, moves, retirement, drafts, numbers
  taken. The promise of ADR-2.2 holds as for Markdown.
- **The first Ledger of a `.rst` or `.adoc` Registry also reads the deleted files of the other suffixes of section
  2.5.** A number that such a file stated, and that no living candidate states, is recorded removed. It is never
  evidence that two documents shared a number, since a built copy and a converted document look alike. A Markdown
  Registry does not read them: its answers stay as they are.
- **Nothing converts a document.** `tessr registry move --template` refuses a change of suffix. A series that is
  converted a few files at a time is held in one format only, until its last file is converted and the template
  changed with it.
- **The keys and the wider template arrive as ADR-1.2 rules a key added**: absorbed by a schema no release has
  carried, else with a bump.
- **A File registry, and a declaring file of the Global registry, stay Markdown.**

### 2.2. The document is read as text, and Tessera says so

- **One thing is read of the format: the title.**
  - In `.rst`, the `Title:` line of the header, where the file opens with one: every line before the first blank line
    is a name (a letter, then letters, digits and `-`), a `:` and a space or the end, or is indented.
  - Else, and where that header holds no `Title:`, the first line of text, not indented, that a line of one repeated
    punctuation mark underlines. The mark is repeated four times or more, or as many times as the text has characters:
    docutils reads a title so, and a longer id leaves it read.
  - In `.adoc`: the first line that opens with `= `, before any section or delimited block.
  - Where neither is found, the document has no title. The title is shown as written, and no number is ever read
    there.
- **An Entry's own id on its title line declares it**, as in Markdown (ADR-7.2).
- **The rest is a text file, as ADR-7.2 reads one**: whole. A token in a literal block or a comment is a Citation, and
  the directive on its line, or on the line before, takes it out. The `next:` of an unknown id does not name the
  directive, here as anywhere (RUL-206); `tessr explain E-CITE-UNKNOWN` does.
- **What is not promised.** No section has an Address. No link is judged, listed or rewritten: not `link:`, `xref:`,
  `<<anchor>>`, `include::`, `:doc:` or `:ref:`. No declared name is read. No Document form and no Entry shape can be
  declared. A move that edits a link in the document is not proven. The Prompt hint matches its title alone.
- **`setup declare` and `status` print that limit**, in one line, for each such Registry.
- **An export that withholds an Entry shows no document of these formats.** Its links are not read, so one could name
  what is withheld. The export is refused `E-KB-RESIDUE`, as ADR-30.2.5 refuses what no cut reaches. `check_links`
  keeps its meaning for the Markdown files beside the documents.

### 2.3. A mint writes the title line of the format

`<id> — <title>` over a line of `=` in `.rst`, and `= <id> — <title>` in `.adoc`. The line of `=` counts two marks for
each character from U+1100 up, the dash included. It is never too short for docutils, which takes a longer one, and no
table of widths is carried. Nothing else is written. A draft keeps that first line until it is validated, as in
Markdown: an author who needs a header above it adds it afterwards, or writes the document by hand and adopts it.

### 2.4. A declared role is a Citation

- **`registries.<key>.cite_roles`** lists role names. In a `.rst` file, `` :<role>:`<n>` `` and `` :<role>:`<text>
  <<n>>` `` cite the Entry of number n. The number may be followed by `#` and a fragment, which is not judged.
- **A role is one Citation.** Its text is not read, so an id written there is no second one, in any spelling its
  Registry reads. A Provisional id is no number: while it drafts, a document is cited by its id.
- **The key is apart from the format**, as it reads the files that cite and not those cited. No rule ties the two.
- **The number is read as `relaxed` reads one**, under either cite policy, since a role holds no padded token to
  mistake. A number of zeros alone cites nothing.
- **The boundaries**: one line, and no letter, digit, `_`, `:` or backslash before the first `:`. The name is compared
  with ASCII case ignored, as docutils does.
- **No rewriter changes a role.** It holds no prefix, so a new prefix, whose ids `tessr fix` rewrites, leaves it
  right.
- **One role belongs to one Registry**, and the Global registry takes none: a rule across keys, numbered when it is
  built. `:rfc:` is another body's numbering, and is read by nobody who does not declare it.
- **The drafts propose it on evidence**: the role's name is the prefix, its uses name at least three numbers, and each
  number is an Entry. Otherwise the count is printed and no key is written.
- **An added role is read from the Judged tree, and a removed one from the Desired state**, as ADR-4.2 rules
  `cite_separator`. No refusal asks that a removal land alone: a branch that also breaks a role is refused for that
  role until the removal has landed.

### 2.5. No grant gives a number that a file of another format states

- **Every grant passes over such a number**: a mint's, a validated draft's, the adoption of a file with no number,
  each at each attempt, in a Registry of any format. It takes the next number that no such file states, and names what
  it passed over.
- **Which files**: those under the storage path, in the working tree or in the default branch's commit last fetched,
  whose suffix is `.md`, `.rst`, `.adoc`, `.asciidoc`, `.txt`, `.org`, `.textile` or `.html` and is not the
  Registry's.
- **Which number**: the one the name states under the Registry's template, or under a shape that `tessr setup detect`
  tries for its prefix, read with the file's own suffix. A name that a date leads states none (ADR-4.2). A year alone
  is passed over: that costs a number nobody was to reach.
- **The number stays free for its file.** Renamed to the Registry's format, it is adopted at it (ADR-5.2).
- **The limits.** A file on a branch this clone has not fetched is not seen. A file written later at a granted number,
  in another format, is no finding: a page built from a document looks the same. An adoption follows its own file's
  name, whatever stands beside it.
- **The refusal of a folder that holds no format read, `E-DECLARE-FORMAT`, and what `init` says of one**, are ruled by
  the record on the first minute. This record adds `.rst` and `.adoc` to the formats read.
- **Of two formats read in one folder**, `init` and `setup declare` draft the one with more numbered files, Markdown
  where they are equal, and name the others.

## 3. Why

- **The name carries the number, and the number is the product.** Both projects are held whole by their names. Reading
  their markup would add no document.
- **A shallow answer that is exact is better than a deep one that guesses.** The text is read whole, so there is no
  misread block. A misread title changes one line of an answer, and no verdict.
- **What a deeper reader would save is small.** Of 3 671 role uses in the 749 documents of python/peps, at most 8
  stand in literal blocks. Of 179 tokens in the 67 of jenkinsci/jep, none does. Each of them names a document that
  exists.
- **What it would cost is not.** Neither language can be read from a file alone. Sphinx adds roles and directives from
  a Python configuration, and AsciiDoc has conditions, attributes and includes.
- **A role needs a declaration** because a name says nothing of whose numbers it holds: `:rfc:` and `:pep:` read
  alike.
- **A number passed over, not a mint refused.** A refusal at the first grant alone misses a folder where one Markdown
  file stands beside unread ones. A refusal at each grant stops a team until someone moves a file. A hole costs
  nothing, and the Ledger already holds holes.
- **Section 2.5 stands alone.** It holds if the rest of this record is refused.

**What breaks if this is wrong.** If readers need sections or links in these formats, a project adopts and then finds
that a renamed folder leaves dead links with no finding. jenkinsci/jep holds 8 dead relative links on 2026-12-23, and
this design sees none of them. The line of section 2.2 is what tells them.

## 4. Consequences

- **What takes its suffix from the template**: rule T6; the candidates and the four names; an id of another numbering
  in a name; the detection's shapes; the folders and the root that `init` finds; the names a refusal or a plan offers;
  a draft's name, and its first line; the history and the numbers a Horizon frees; the sentence that a folder holds no
  document.
- **What reads a document by its format**: the table of addresses, whose stored key then holds the format, and every
  reader of sections above it.
- The block for agents gains one sentence where a Registry has such a template: in these files an id in backticks is a
  Citation.
- The language server answers in `.rst` and `.adoc` files as in any text file. The VS Code extension and the agent
  plugin ask it for Markdown alone, and stay so.
- An example id in a literal block, when no Entry holds it, is a finding whose `next:` does not say how to take it
  out.
- 40 of the 3 708 roles of python/peps are not read: 38 stand over two lines, and 2 are examples with no number.
- In python/peps a mint is wrong with or without this record, since special numbers stand at the top of the series.
- `PEP 8`, with a space, is read where the Registry declares it (ADR-7.2).

## 5. Alternatives rejected

- **A full reader of each format.** docutils reads reStructuredText in some 4 700 lines without its directives, and
  Asciidoctor AsciiDoc in some 7 400. Tessera's Markdown parser is 1 743. A dependency is ruled out.
- **A shallow reader of headings and literal blocks.** Under 80 lines read 14 683 of 14 684 headings of python/peps
  and 1 499 of 1 501 of jenkinsci/jep as docutils and Asciidoctor do. On the AsciiDoc of riscv/riscv-isa-manual the
  same lines missed 30 of 1 539 and invented 22. Each invented heading is an Address, and each missed one a true
  Citation refused. Such a reader can be added to this record later, and changes no number.
- **A Markdown index beside the documents.** It works today and needs no change. Its rows are the entries, so a mint
  writes a row and no document, a document that the index forgets is not seen, and the list is a second one to keep.
- **A pattern for the title and the headings in the configuration.** It serves any format, and asks each project to
  write and test a regular expression whose misreads nobody sees.
- **Any suffix at all.** A mint must write a title line, which has a form in each format, and data files would become
  candidates.
- **A role read whenever its name is a prefix.** A repository may write `:pep:` for python/peps and hold a Registry of
  the same letters.

## 6. Acceptance criteria

- AC-draft-198223-2 — A Registry whose template ends in .rst or .adoc is adopted, minted and checked by its file names
- AC-draft-198223-3 — A document in reStructuredText or AsciiDoc has the title its header or its first title line states, and its own id there cites nothing
- AC-draft-198223-4 — A mint into a Registry of another format writes that format's title line and nothing else
- AC-draft-198223-5 — A document outside Markdown is read as text: no section, no link and no literal block, and the declaration says so
- AC-draft-198223-6 — A declared role cites the Entry of its number in .rst files alone, on one line
- AC-draft-198223-7 — A role is declared by hand or drafted on counted evidence, and belongs to one Registry
- AC-draft-198223-8 — No grant gives a number that a file of another format in the storage states
- AC-draft-198223-9 — A repository that declares no other format and no role pays nothing, and only the answers this list names change
