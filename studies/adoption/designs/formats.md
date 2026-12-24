# Piece `formats`: documents in reStructuredText and AsciiDoc, and the roles that cite

Designed on 2026-12-23. Contract: `ADR-draft-198223-1`, with `AC-draft-198223-2` to `AC-draft-198223-9`. No prototype yet. **V** was shown by a command, **I** is
inferred. Projects read at `d4e9da7d` (peps), `ceab1087` (jenkins-jep), `2c955229` (riscv-isa), `25c9c63b` (moj).

**The promise.** Today it is broken: a mint grants a number that a file of another format in the same folder states (defect 10, and
any later mint: `0001-a.md` beside `0002-b.txt` gives 2). The design closes it for every file a grant can see: the grant passes
over the number. Three cases stay, none made by a grant that sees the file:
- the file is on a branch this clone has not fetched. Both land, and nothing says so;
- the file is written later, by hand, at a granted number, in another format. A built page looks the same, so `check` is silent;
- a document adopted at the number its own name states, beside a file of another format at the same number.
A design whose `check` refuses such a file closes the three, and refuses every tracked `0001-a.html` built from `0001-a.md`.

## 1. The need
- Need 8: 2 projects, 816 documents, kept out by the format alone: 749 `.rst` in peps, 67 `.adoc` in jenkins-jep. Copies
  renamed `.md` adopt all 816 (the trials, V).
- Need 9: 5 projects, 7,342 occurrences. 3,716 are `:pep:`. The others name no numbered document: riscv-isa's 2,200 are
  inside one book, hugo-docs' 1,396 are shortcodes.
- jenkins-jep needs no role: it cites as `JEP-305`, which is read in any text file. 257 of 258 were read beside an index (V).
- moj-modplatform's 140 `.md.erb` pages hold no numbered document. Their need is links, and belongs to `site-links`.

## 2. What the Markdown reader is, counted (V)
| Part | Lines | Who calls it |
|---|---|---|
| `documents/markdown.py` | 1,743; the block parser 414, the inline parser 278 | 24 modules import it, 16 of them the parser, the rest only lines and bytes |
| `documents/forms.py` | 920 | sections, positions, anchors, labels; needs the block tree and each source position |
| `documents/anchors.py`, `destinations.py`, `address.py` | 94, 72, 81 | links; `address.py` knows no format |
| `documents/shapes.py`, `rows.py` | 941, 519 | fields, sections and rows, on the same tree |
| The suffix `.md`, or its constant | 34 lines in 15 modules | candidates, scans, history, drafts, `init` |

`citations.py` asks a format for four things: the lines of code, the spans of code, the links, the scope of names. For any
other suffix it asks for none and reads the text whole. That path exists and is tested: it is what the choice stands on.

## 3. The constructs, measured on the 816 documents (V)
| Construct | peps, 749 `.rst` | jenkins-jep, 67 `.adoc` |
|---|---|---|
| Title | a header field `Title:` in 749; the first section title is never the title | line 1, `= JEP-n: …`, in 67 |
| Section titles | 14,684 | 1,501 |
| Literal blocks | 6,011 `::`, 1,306 code directives, 1,991 doctest lines | 196 listings, 38 Markdown fences, 3 literal |
| Comments | 132 | 1,310 lines, 10 `////` marks |
| Includes | 6 | 0; 67 `ifdef` |
| Substitutions, attributes | 13 defined, 20 uses | 470 set, 25 uses |
| Tokens in literal blocks | 8 of 3,671 roles; 65 of 630 `PEP N` | 0 of 179 `JEP-N`, 1 in a comment |

A throwaway shallow reader (`formats/shallow.py`: 46 lines for `.rst`, 27 for `.adoc`, 87 with their patterns) against docutils 0.23.2 and
Asciidoctor.js 2.2.8:

| | Section titles right | Missed | Invented | Files whose literal lines differ in number |
|---|---|---|---|---|
| peps | 14,683 of 14,684 | 1 | 1 | 48 of 749 |
| jenkins-jep | 1,499 of 1,501 | 2 | 0 | not counted by file: 997 lines against 1,086 |
| riscv-isa, 219 files under `src/` | 1,509 of 1,539 | 30 | 22 | the same: 8,197 against 9,318 |

peps is linted by its own checker, so it is the kind case. riscv-isa is the unkind one.
Commands, from the folder of the three trees: `python cmp_rst.py 'peps/pep-*.rst' <folder of shallow.py>` and
`python cmp_adoc.py 'jep/[0-9]*/README.adoc' <folder of shallow.py> <folder holding node_modules>`.

## 4. The designs
**A. A full reader of each format.** Titles, sections, links, literal blocks, as a renderer sees them. Size: docutils' parser
is 4,682 lines without directives, Asciidoctor's 7,384. It still needs Sphinx's `conf.py` for roles and AsciiDoc's
attributes for includes, so it is not a function of one file. Dependencies are forbidden, so it would be written here.

**B. A shallow reader.** Title, headings, literal blocks, roles, and it says it reads no more. Some 80 lines to read, and as many
again to give positions (I), plus a Document form for each format. On jenkins-jep, `JEP-200.abstract` resolves.
A wrong read is loud: a missed heading refuses a true Citation, an invented one is an Address that later goes away.

**C. A number by name, the text read whole.** The template ends in `.rst` or `.adoc`; the title alone is read. On peps:
```
$ tessr setup declare peps --prefix PEP --candidates named --reused PEP-837
peps: file_name pep-{n:04}.rst
  749 numbered, PEP-1 to PEP-8108
  read as text: titles and ids; no section, link or literal block
  ids: also cited by the role :pep:, ... times for ... numbers, each an Entry
```
Without `--candidates named`, 20 more `.rst` files under `peps/` are listed as not numbered, and `check` then refuses each, as it does in
Markdown (ADR-5.2). Without `--reused`, the command is refused `E-HISTORY-NUMBER`: `pep-0837.rst` was renumbered to 840, and another
document took 837 (the review ran it).

On jenkins-jep the maintainer writes `file_name = "{n}/README.adoc"` and `candidates = "named"`, as the trial did.

**D. No reader, a Markdown index.** Works today on both, by hand or generated (`index-variant.toml`). `adopt peps/index.md`
gives 749 ids. The entries are rows: `mint` writes a row and no document, a document missing from the index is seen by nobody.

**E. Patterns in the configuration**, for the title and the headings. Any format, no reader; each project owns its expressions, and
nothing shows a misread. RUL-24 allows it, since it is declared. Dropped: it has B's failures without B's tests.

| | A | B | C, chosen | D, today |
|---|---|---|---|---|
| Documents held | 816 | 816 | 816 | 0, but 816 rows |
| Citations read, peps (of 5,288) | 69 % | 69 % | 69 % with the role; 81 % with the space too (I) | 6 |
| Citations read, jenkins-jep (of 411) | 257, and 78 links | 257 | 257 | 257 |
| `mint` | document | document | document, title line | row, no document |
| `check` | all | no link | entries, ids, roles | rows and ids |
| `brief` | whole | title, sections | title, whole text, citers | the row |
| Address of a section | yes | yes, at the error above | no | no |
| Links judged and rewritten | yes | no | no | in the index |
| A document renamed | all | entry seen, links not | entry seen, links not | seen by the index's link |
| New code (I) | 5,000 lines or more | some 400 | some 150, and the 34 lines above | 0 |
| A wrong read | many ways | refuses or invents a section | a title shown wrong; an example id read as a Citation | none |
| The promise | kept | kept | kept | kept for rows; the file's name is not judged |

The role is a separate key, `cite_roles`, and serves A, B, C and D alike.

## 5. The choice: C, with the role, and a grant that passes over what other files state
- **Why C.** Both projects are held by their names, and their citations are ids. Sections are asked for by 101 of 3,668
  roles, and a role's fragment is the site's anchor, which B would not judge either. B can be added later and
  changes no number.
- **Why the role is declared.** `:rfc:` (143 uses) has the same shape and names another body's documents.
- **What the choice promises less, and prints**: no Address of a section, no link, no name, no shape, no literal block. No hover in VS Code, whose extension asks for Markdown alone. No export that withholds something beside such documents. An example id that no
  Entry holds is a finding, and its `next:` does not name the directive (RUL-206): `tessr explain` does. The two projects hold none.
- **What it does not see.** jenkins-jep has 8 dead relative `link:` targets of 92 (V): `jep/207` line 387 is one. That is
  the best case for a reader of links, and the first thing to add if the piece grows.
- **If C is wrong**, projects ask for sections. The cost is B, added on top. No number, id or file name changes.

**Roles in detail (V).** 3,708 in `.rst` files. 3,668 stand on one line with a number; 2 of these are PEP 0, a page the site
builds, which cites nothing by the rule on zeros. 38 cross a line and are lost. None dangles. 17 more stand in `.py` files, code
that builds roles, and are not read.

**Is it worth it for two projects?** The role and C together: barely, on this evidence. peps has no dangling role, and `mint`
stays wrong there until `given-number` lands; jenkins-jep gains one proposal a year. The thirty were chosen to differ, so
two of thirty says nothing of how common these formats are. My advice: build the passing over now (section 6), with
`first-minute`'s refusal, since they protect the promise for everyone; build C if the owner wants Python and Jenkins kinds of projects; build neither A nor B.

## 6. Defect 10, shared with `first-minute`
Read in its clone at `45a1c252`: `first-minute` took the words proposed here, and its record rules them alone, in its section
2.8: `E-DECLARE-FORMAT`, its condition and its list of formats, and what `init` says. This contract adds `.rst` and `.adoc` to the
formats read, and rules no text of that refusal. Two points for that piece:
- its `next:`, `tessr setup declare <folder>`, needs `--prefix <PREFIX>`, or a folder of an unknown name is refused again (UG-2);
- once `.rst` and `.adoc` are read, its survey counts them as documents a Registry can hold, not as **in part**.

The first `mint` in a storage of unread files is not refused. It passes over the numbers they state, as every grant does: one rule
in place of a refusal at the first grant, which missed the folder with one Markdown file, and needed two `next:` lines.

## 7. What would change elsewhere
**Ruling.** RUL-15, old: "Markdown is the first and, for now, the only document kind: headings and list items are addressable
inside an Entry, and explicit anchors are the opt-in stable upgrade. RST is a later form." New: "Markdown is the only
document kind whose inside is addressed: headings and list items are addressable inside an Entry, and explicit anchors
are the opt-in stable upgrade. A document in reStructuredText or AsciiDoc is numbered by its name and read as text."
If the owner says no, the passing over and `cite_roles` stand without it: a project may cite rows of design D by a role.

RUL-24 and RUL-44 need no change: the format is declared by the suffix, and RUL-44 speaks of Markdown code.

**Other sentences.** ADR-4.2: "ends in `.md`", and "Markdown only for now (RUL-15); RST is a named later form, reached by a form
migration". ADR-7.2: "One token" gains the role. UGD-16.1, rule T6: "It ends with `.md`: only markdown is read".
AC-13, the bytes of a mint, gains a case. ADR-5.2: "every `.md` file under the path", and its four names. The block for agents: "an id in
backticks, as here, cites nothing", false in the two formats. UG-17.2: "A mint always gives the next number" gains the numbers passed over.

**Guide chapters to read again**: UG-2, UG-8, UG-15.4, UG-16; UGD-2, UGD-7, UGD-8, UGD-9 (the masked form), UGD-15, UGD-16.1, UGD-20.

**Places in the code, and what each does** (from the review, whole):
| Place under `src/tessr` | Decided |
|---|---|
| `config/config.py`: suffix, never-entries, `_FOREIGN_ID`, `DRAFT_NAME`, untracked files | the template's suffix |
| `config/declare.py`: `discover`, `root_records`, `root_prefix`; `detect.py`: the shapes | each read format, the most numbered one drafted; the root too |
| `registries/adoption.py`, the renames offered; `drafts.py`, `written` | the template's suffix |
| `engine/service.py`: a draft's lead and column | by format (`AC-draft-198223-4`) |
| `registries/allocator.py`: the next numbers | pass over the stated ones, at each attempt |
| `registries/index.py`: the key of the address table | holds the format |
| `documents/forms.py`, and its callers in `brief`, `identity`, `navigation`, `knowledge`, `detect`, `citations` | root and title alone, by the Entry's suffix |
| `history.py`, `converge.py`: the masked form | Markdown's alone; a move that edits a link is not proven |
| `horizon.py`, the numbers freed; `resolution.py`, "holds no markdown file" | the Registry's format |
| `kb/view.py`, a withheld folder | not reached: the export is refused |
| `hints.py` | the title, no section |

## 8. What the prototype must prove
1. peps, declared as in section 4: 749 adopted, titles equal to the `Title:` fields, 3,666 roles read (2 more in upper case), no finding from a role.
2. jenkins-jep: 67 adopted, 257 `JEP-n` read, titles equal to Asciidoctor's, no self-citation from the 67 title lines.
3. The replays of both trials, 30 and 14 commits: the only refusals are the new documents, and one `adopt` clears each.
4. riscv-isa and moj-modplatform: the same answers as today, byte for byte. This repository: the same, and no slower.
5. Defect 10's script (`defects.md`, 10): the declaration works for `.rst`. With `.txt` files and a table written by hand, the mint gives a
   number none of them states.
6. Two clones and one number, in `.rst`, as in Markdown. A deleted `.txt` number is not granted again. In peps no such number
   is lost: every number of its 7 deleted files under a name `pep-<n>` is live (V). That speaks of deleted files alone: the review found 9000 to 9003 and
   9999 stated once at the root, outside `peps/`, which no Registry at `peps` reads.

## 9. Left out, with the reason
- Links and anchors of both formats, `<<anchor>>`, `xref:`, `include::`: one project with numbered documents, 8 dead links.
- hugo-docs' shortcodes and `.md.erb`: no numbered document. JSON, YAML, XML: `needs.md` dropped them.
- jenkins-jep's own table, `jep/README.adoc`, as a File registry: C holds the documents themselves.
- A PEP's header in a minted file: the house form is a question for the owner, for 21 projects.
- A role over two lines: ADR-7.2 accepts the same loss for a token with a space.

## 10. Open doubts
- Whether refusing an export is right, or whether to warn. Without a reader of links nothing proves what a text names.
- Whether `init` should find `{n}/README.adoc`: the detection has no such shape for Markdown either.
- Whether agents will cite `PEP-8` in prose, where the project's own style is the role: `tessr mint` prints only the first.
