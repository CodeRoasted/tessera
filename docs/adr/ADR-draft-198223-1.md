# ADR-draft-198223-1 — Documents outside Markdown are numbered by name and read as text, and a role cites when its Registry declares it

## 1. Context

`tessr` keeps numbered documents in Markdown alone (RUL-15). A series written in reStructuredText or AsciiDoc cannot be
held, whatever the shape of its names. In the adoption study of thirty projects (2026-12-23), two are kept out by the
format alone: python/peps with 749 documents and jenkinsci/jep with 67. A copy of each with its files renamed `.md` is
adopted whole.

The first cites by a role, `` :pep:`8` ``, 3 708 times in its `.rst` files. The second cites as `JEP-305`, a token that
is read already in any text file.

Two failures stand beside the need. `tessr setup declare` accepts a folder of files it does not read and says nothing.
The first mint there grants a number that one of those files states.

## 2. Decision

### 2.1. A number comes from a name, whatever the format

- **A template may end in `.rst` or `.adoc`**, as in `.md`. The suffix is the format: no key names it. A Registry holds
  one format, and its candidates are the files of its template's suffix.
- **Everything that reads the name alone is unchanged**: adoption, the Ledger, moves, retirement, drafts, numbers
  taken. The promise of ADR-2.2 holds as for Markdown.
- **The first Ledger reads the history of a `.rst` or `.adoc` Registry under each suffix that section 2.5 lists, `.md`,
  `.rst` and `.adoc` too**, so that a number a deleted `.txt` file stated is not granted.
- **A File registry, and a declaring file of the Global registry, stay Markdown.**

### 2.2. The document is read as text, and Tessera says so

- **One thing is read of the format: the title.**
  - In `.rst`: where the first line reads `<Name>: <value>`, the `Title:` line before the first blank line; else the
    first
    line of text, not indented, that a line of one repeated punctuation mark underlines, the mark repeated at least as
    many times as the text has characters.
  - In `.adoc`: the first line that opens with `= `, before any section or delimited block.
  - Where neither is found, the document has no title. The title is shown as written, and no number is ever read there.
- **An Entry's own id on its title line declares it**, as in Markdown (ADR-7.2).
- **The rest is a text file, as ADR-7.2 reads one**: whole. A token in a literal block or a comment is a Citation, and
  the directive on its line, or on the line before, takes it out.
- **What is not promised.** No section has an Address. No link is judged, listed or rewritten: not `link:`, `xref:`,
  `<<anchor>>`, `include::`, `:doc:` or `:ref:`. No declared name is read. No Document form and no Entry shape can be
  declared.
- **`setup declare` and `status` print that limit**, in one line, for each such Registry.
- **An export that withholds an Entry shows no document of these formats.** Its links are not read, so one could name
  what is withheld. The export is refused.

### 2.3. A mint writes the title line of the format

`<id> — <title>` over a line of `=` in `.rst`, and `= <id> — <title>` in `.adoc`. Nothing else is written.

### 2.4. A declared role is a Citation

- **`registries.<key>.cite_roles`** lists role names. In a `.rst` file, `` :<role>:`<n>` `` and `` :<role>:`<text>
  <<n>>` ``
  cite the Entry of number n. The number may be followed by `#` and a fragment, which is not judged.
- **The key is apart from the format.** A Registry of Markdown documents may be cited by a role from `.rst` files.
- **The number is read as `relaxed` reads one**, under either cite policy, since a role holds no padded token to
  mistake. A number of zeros alone cites nothing.
- **The boundaries**: one line, and no letter, digit, `_`, `:` or backslash before the first `:`. The name is compared
  with ASCII case ignored, as docutils does.
- **No rewriter changes a role.** It holds no prefix, so a new prefix leaves it right.
- **One role belongs to one Registry.** `:rfc:` is another body's numbering, and is read by nobody who does not
  declare it.
- **The drafts propose it on evidence**: the role's name is the prefix, its uses name at least three numbers, and each
  number is an Entry. Otherwise the count is printed and no key is written.
- **An added role is read from the Judged tree, and a removed one from the Desired state**, as ADR-4.2 rules
  `cite_separator`.

### 2.5. A format that is not read is refused before a number is granted

- The suffixes counted are `.txt`, `.org`, `.asciidoc`, `.textile` and `.html`.
- `tessr setup declare` refuses a folder with no numbered file it reads and two or more of one of these suffixes.
- The first grant of a Registry whose storage holds two or more numbered files of any suffix but its own, among these
  and the three that are read, is refused `E-MINT-NUMBERING`, as another numbering is (ADR-2.2).

## 3. Why

- **The name carries the number, and the number is the product.** Both projects are held whole by their names. Reading
  their markup would add no document.
- **A shallow answer that is exact is better than a deep one that guesses.** The text is read whole, so there is no
  misread block. A misread title changes one line of an answer, and no verdict.
- **What a deeper reader would save is small.** Of 3 671 role uses in the 749 documents of python/peps, at most 8 stand
  in literal blocks. Of 179 tokens in the 67 of jenkinsci/jep, none does. Each of them names a document that exists.
- **What it would cost is not.** Neither language can be read from a file alone. Sphinx adds roles and directives from a
  Python configuration, and AsciiDoc has conditions, attributes and includes.
- **A role needs a declaration** because a name says nothing of whose numbers it holds: `:rfc:` and `:pep:` read alike.
- **The refusal of section 2.5 stands alone.** It keeps the promise for each format that is not read, and it holds if
  the
  rest of this record is refused.

**What breaks if this is wrong.** If readers need sections or links in these formats, a project adopts and then finds
that a
renamed folder leaves dead links with no finding. jenkinsci/jep holds 8 dead relative links on 2026-12-23, and this
design sees none of them. The line of section 2.2 is what tells them.

## 4. Consequences

- Rule T6, the candidate suffix, the detection's shapes, the history reads and the draft names take their suffix from
  the
  template.
- In the editor, `.rst` and `.adoc` files get no hover, completion or diagnostic: the language server is offered for
  Markdown alone.
- 40 of the 3 708 roles of python/peps are not read: 38 stand over two lines, and 2 are examples with no number.
- In python/peps a mint is wrong with or without this record, since special numbers stand at the top of the series.
- `PEP 8`, with a space, is read where the Registry declares it (ADR-7.2).

## 5. Alternatives rejected

- **A full reader of each format.** docutils reads reStructuredText in some 4 700 lines without its directives, and
  Asciidoctor AsciiDoc in some 7 400. Tessera's Markdown parser is 1 743. A dependency is ruled out.
- **A shallow reader of headings and literal blocks.** Under 80 lines read 14 683 of 14 684 headings of python/peps and
  1 499 of 1 501 of jenkinsci/jep as docutils and Asciidoctor do. On the AsciiDoc of riscv/riscv-isa-manual the same
  lines
  missed 30 of 1 539 and invented 22. Each invented heading is an Address, and each missed one a true Citation refused.
  Such a reader can be added to this record later, and changes no number.
- **A Markdown index beside the documents.** It works today and needs no change. Its rows are the entries, so a mint
  writes a
  row and no document, a document that the index forgets is not seen, and the list is a second one to keep.
- **A pattern for the title and the headings in the configuration.** It serves any format, and asks each project to
  write and
  test a regular expression whose misreads nobody sees.
- **Any suffix at all.** A mint must write a title line, which has a form in each format, and data files would become
  candidates.
- **A role read whenever its name is a prefix.** A repository may write `:pep:` for python/peps
  and hold a Registry of the same letters.

## 6. Acceptance criteria

- AC-draft-198223-2 — A Registry whose template ends in .rst or .adoc is adopted, minted and checked by its file names
- AC-draft-198223-3 — A document in reStructuredText or AsciiDoc has the title its header or its first title line states, and its own id there cites nothing
- AC-draft-198223-4 — A mint into a Registry of another format writes that format's title line and nothing else
- AC-draft-198223-5 — A document outside Markdown is read as text: no section, no link and no literal block, and the declaration says so
- AC-draft-198223-6 — A declared role cites the Entry of its number in .rst files alone, on one line
- AC-draft-198223-7 — A role is declared by hand or drafted on counted evidence, and belongs to one Registry
- AC-draft-198223-8 — A folder numbered in a format tessr does not read is refused at its declaration and at its first grant
- AC-draft-198223-9 — A repository that declares no other format and no role keeps every answer and pays nothing
