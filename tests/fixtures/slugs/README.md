# Slug and address golden fixture (AC-32)

This fixture pins the default (undeclared) document form of UG-8.2
(sections, slugs, list positions) and UG-8.3 (anchors), **under the default form options**
(`slugs = "ascii"`). Another declared option value gets its own golden; this one does not cover it. A parser of the form passes when, for every
row of `manifest.tsv`, it produces the address table in `golden.tsv` byte for byte, and when it
refuses every file of `errors.tsv` with the code listed there, under the form listed there.

It holds 113 headings and 32 list items over 13 entries, plus 14 refusal cases. AC32 asks for at
least 60 headings.

## Files

| File | Content |
|---|---|
| `manifest.tsv` | `<entry id>\t<input path>`, one line per entry; the id is what the table's addresses start with |
| `inputs/*.md` | the entries; the coverage table below names the cases each one holds |
| `golden.tsv` | the expected address table (format below) |
| `ranges.tsv` | the expected range of every node and entry root (format below) |
| `policies.tsv` | `<slugs value>\t<golden table>\t<range table>`: which golden pair pins each value of the `slugs` option |
| `golden-unicode.tsv`, `ranges-unicode.tsv` | the same two tables under `slugs = "unicode"` (section below) |
| `errors.tsv` | `<input path>\t<form>\t<code>`: files the parser must refuse under that form; `default` is the undeclared document form (§7.2-§7.3), `declared-anchored` the declared form of one heading rule `on = "heading"`, `shape = "token"`, `syntax = " {{#{label}}}"`, `at = "end"`, `required = true` (§7.4) |
| `errors/*.md` | the refused entries |

## Golden table format

One line per addressable node: `<address>\t<kind>\t<line>\n`, UTF-8, LF, no header.

- `address`: the §7.1 address the node resolves at.
- `kind`: `heading` (a section) or `item` (a list position).
- `line`: the 1-based line where the node starts. For an ATX heading, its line; for a setext
  heading, its first content line, not the underline; for a list item, the line of its marker.
- Order: entries in `manifest.tsv` order, then nodes by ascending line. No two nodes start on the
  same line, so the order is total.
- The entry root itself has no row. A single first H1 taken as the title has no row either; its
  presence is visible as the absence of a section for it.

Byte and line ranges are in a second table, `ranges.tsv` (below), pinned by the design's §7.2
"Range of a node" (ruling A17).

## Range table format

`ranges.tsv`: one line per node, `<address>\t<first line>\t<last line>\t<start byte>\t<end byte>\n`,
UTF-8, LF, no header. Lines are 1-based and inclusive; bytes are 0-based and half-open, counted in
the input file. Per entry, in `manifest.tsv` order: first the entry root (`<id>`, the whole file),
then every row of `golden.tsv` for that entry, in the same order. A parser passes when it produces
this table byte for byte as well.

## Coverage

| Entry | Input | Cases |
|---|---|---|
| DEC-1 | `01-spec-table.md` | every example row of the §7.2 slug table as first published, verbatim (the two rows the 2026-10-25 amendment added are pinned in DEC-12) |
| DEC-2 | `02-nesting.md` | nesting to depth 3, skipped levels (H4 under H2, H5 under H3), duplicates among siblings (`-2`, `-3`), the same slug under different parents left unsuffixed |
| DEC-3 | `03-setext-root.md` | setext H1 as the single title, setext H2, a two-line setext heading (soft break becomes one space), an ATX child of a setext section, a one-character `---` underline |
| DEC-4 | `04-no-root-two-h1.md` | two H1: no title, every H1 is a section; a list before the first heading belongs to the root (`DEC-4.1`) |
| DEC-5 | `05-first-heading-not-h1.md` | one H1 that is not the first heading: no title, the H1 is a section with a child |
| DEC-6 | `06-lists.md` | root lists, positions counted across lists separated by a paragraph, printed ordered markers (`5.`, `3.`) ignored, a new list by delimiter change (`1)`), nesting to depth 3, a list in a block quote and list markers in a fenced block not addressable, a subsection's list not counted in its parent |
| DEC-7 | `07-inline.md` | emphasis, strong, link text, image alt text, inline HTML dropped (its text kept), backslash escapes, intraword `_`, code spans, an autolink, a closing ATX sequence, an empty heading (`section`), trailing whitespace, runs of mixed separators |
| DEC-8 | `08-unicode.md` | NFKD with Mn dropped (precomposed and already decomposed input), compatibility mappings (ligature, Roman numeral, superscript, circled digit, full-width, vulgar fraction), full case folding (`ß` → `ss`, so `Straße` and `STRASSE` are duplicates), Greek, CJK and Arabic-Indic digits collapsing to `section`, `section-2`, `section-3`, dotless `ı`, an emoji, a zero-width space, an enclosing mark (category Me, not dropped) |
| DEC-9 | `09-anchors.md` | heading anchors (ATX, ATX with a closing sequence, setext), an anchored section's descendants addressed from it (`DEC-9.d4.rationale`, `DEC-9.deep.child-of-deep`), list-item anchors (`DEC-9.r2`, `DEC-9.D1`, an item holding only its anchor), an anchored item's nested list (`DEC-9.r2.1`), an anchored item keeping its position slot (`DEC-9.context.2` after `DEC-9.D1`), a `{#…}` inside a code span that is not trailing and so is no anchor |
| DEC-10 | `10-suffixes.md` | the duplicate suffix skipping a slug taken by an earlier sibling (`notes`, `notes-3`, `notes-2`, `notes-4`), a digit-prefixed slug colliding with a literal one (`h2026`, `h2026-2`), `h007`, `1-2-3` (not all digits) |
| DEC-11 | `11-containers.md` | headings in a block quote, a list item, a fenced block and an indented code block are not sections; a list item whose content is a heading is still an item; a heading after an HTML block closed by a blank line is a section |
| DEC-12 | `12-rulings.md` | the 2026-10-25 rulings (section below): A1 `notes-2-2`; A2 an anchored heading occupying its slug (`kept-2`, and `section-2` after the anchor-only heading `## {#solo}`); A3 a glued anchor as text; A4 an escaped anchor as text; A5 a space inside the braces as text and a 32-character anchor accepted; A6 anchors inside emphasis and link text as text; A7 decoded references, an invalid one and one in a code span literal; A8 backslash and two-space hard breaks in setext headings; A12 an anchor equal to a nested slug accepted (`DEC-12.choice` beside `DEC-12.options.choice`) and an anchor equal to its own heading's slug accepted (`DEC-12.self`); A13 a list in a block quote in an item not addressable; A14 a glued item anchor, an item starting with a code block or a heading not anchored; an anchor-only heading (`DEC-12.solo`) |
| DEC-13 | `13-before-title.md` | A10: a list before the single first H1 belongs to the root and is numbered before the title's own list |

`errors.tsv` covers §7.3's `E-FORM-ANCHOR` rules: a duplicate anchor (`e01`), an anchor equal to an
unanchored top-level slug (`e02`), a list-item anchor equal to a heading anchor (`e03`), §7.4's
missing required label under the declared anchored form, refused `E-FORM-LABEL` (`e04`), and the 2026-10-25 rulings: an anchored title
(`e05`, A9), anchors differing only in case (`e06`, A11), an anchor equal to a top-level slug but for
case (`e07`, A11), to a suffixed top-level slug (`e08`, A12), to an anchored section's slug (`e09`,
A12), malformed anchors — a leading digit, an underscore, 33 characters, an empty item anchor
(`e10` to `e13`, A5), and two anchors on one heading (`e14`, A16).

## Rulings (2026-10-25)

The first version of this fixture listed seventeen cases the design did not decide (A1 to A17).
The design rules each of them in §7.2 as the default form's behaviour (amended 2026-10-25, one line
per case); every one of the 111 original golden rows is unchanged by the rulings. Where each is
pinned here:

| Case | Ruling, in short | Pinned by |
|---|---|---|
| A1 | "free" means not equal to any earlier sibling's final slug: `Notes`, `Notes`, `Notes 2` → `notes`, `notes-2`, `notes-2-2` | `DEC-12.notes-2-2` |
| A2 | an anchored heading still takes its final slug among its siblings (its slug path stays dead) | `DEC-12.kept-2` after `DEC-12.k1`; `DEC-12.section-2` after the anchor-only `DEC-12.solo` (its empty text takes `section`) |
| A3 | an anchor is a whitespace-delimited token; glued to text it is text | `DEC-12.decision-d5` |
| A4 | recognition reads the raw source, so `\{#d6}` is not anchor-shaped and is text | `DEC-12.literal-d6` |
| A5 | an anchor-shaped token breaking the grammar is refused; a token that is not anchor-shaped is text | `e10`–`e13`; `DEC-12.spaced-d7`; `DEC-12.a2345678901234567890123456789012` (32 characters) |
| A6 | the anchor is the last token of the raw content, so one inside inline markup is text | `DEC-12.wrapped-w1`, `DEC-12.link-l1`, `DEC-9.code-notanchor-inside` |
| A7 | entity and numeric references are decoded as CommonMark decodes them | `DEC-12.cafe-abc`, `DEC-12.bad-nosuch-ref`, `DEC-12.amp-in-code` |
| A8 | a hard break becomes one space, like a soft break | `DEC-12.hard-break`, `DEC-12.two-spaces-break` |
| A9 | an anchored title is refused | `e05` |
| A10 | content before the title belongs to the root, numbered first | `DEC-13.1`, `DEC-13.2`, `DEC-13.3` |
| A11 | anchors are unique under ASCII case folding and compared to slugs the same way; resolution stays case-sensitive | `e06`, `e07` |
| A12 | an anchor may not equal any top-level final slug, suffixed or anchored; nested slugs and the anchored heading's own slug are not compared | `e08`, `e09`; `DEC-12.choice`, `DEC-12.self` |
| A13 | only a list that is a direct child of an item extends the path | `DEC-12.items.5` with no row for its quoted list |
| A14 | an item's anchor is the first token of a first block that is a paragraph | `DEC-12.items.1`, `DEC-12.items.2`, `DEC-12.items.3`, `DEC-12.i1` |
| A15 | the form pins Unicode 15.0.0 (NFKD, general category, full case folding) | the whole table, produced with Unicode 15.0.0 |
| A16 | two adjacent anchors on one node are refused | `e14` |
| A17 | ranges cover whole lines; a section ends after its last non-blank line before the next heading of the same or a lower level, subsections included; an item after its last non-blank line | `ranges.tsv`, e.g. `DEC-6.steps` (lines 11–32, its subsection included, the blank line 33 excluded), `DEC-12.items.2` (lines 50–54) |

**Another slug policy, another golden.** Under the declared option `slugs = "unicode"` (§7.2, with
the order NFKD, drop a combining mark on an ASCII-letter base, full case folding, drop again, NFC,
ruled in the registries specification, §4.4 and §14a item 2), the same inputs give `golden-unicode.tsv` and
`ranges-unicode.tsv`. They differ from the `ascii` tables in five DEC-8 rows and nowhere else; lines
and bytes are unchanged:

| Line | Heading | `ascii` | `unicode` | Why |
|---|---|---|---|---|
| 4 | `Ελληνικά` | `section` | `ελληνικά` | Greek letters are L; `Ε` folds to `ε`; the acute on `α` has a non-ASCII base, is kept, and NFC recomposes U+03AC |
| 5 | `日本語` | `section-2` | `日本語` | ideographs are L; no longer a second `section` |
| 11 | `kırmızı` | `k-rm-z` | `kırmızı` | dotless `ı` (U+0131) has no decomposition and no case folding, and is L |
| 14 | `٢٠٢٦` | `section-3` | `h٢٠٢٦` | Arabic-Indic digits are N, so kept; all four are Nd, so `h` is prefixed |
| 21 | `a⃝b` | `a-b` | `a⃝b` | U+20DD is Me, never dropped (only Mn on an ASCII base is), and M is kept |

Every other heading of the fixture is ASCII once its marks on ASCII bases are dropped and it is
case-folded (`Größe`, `Décision finale`, the decomposed `Crème brûlée`, `İstanbul`, `Ǆemal` and
`Caf&eacute;` lose only such marks, `ß` folds to `ss`, and the compatibility mappings of DEC-8 land
on ASCII), or its non-ASCII characters are outside L, M and N (the emoji, the zero-width space
U+200B, the fraction slash U+2044), so its slug is the same under both policies. No refusal of `errors.tsv` depends on the policy: every anchor and slug compared
there is ASCII.

## How the golden was produced and checked

*The `unicode` tables (2026-10-25):* derived by hand from §7.2 and the registries specification §4.4,
heading by heading over every non-ASCII heading of the inputs (the table above), then compared with
`tessr`'s `default_table(…, "unicode")` in tessr's source of 2026-10-25: 143 of 143 golden rows and
156 of 156 range rows agree, no disagreement. The two readings are independent (different authors);
the five slugs are NFC. `tests/test_forms.py` checks both pairs byte for byte and that
`policies.tsv` lists every slug policy; a `unicode` golden mutated on one row fails it.

*The `ascii` tables:*

The table was written by hand from the design's rules. (Rows for DEC-12 and DEC-13 and the
refusals `e05` to `e14` were added on 2026-10-25, together with the rulings and
`ranges.tsv`; they were produced from the same `markdown-it-py` 4.2.0 structure pass with the
rulings applied in code — not written by hand first — and that pass reproduced the 111 earlier
rows unchanged and refused all ten new error files. The range table has no second, independent
reading yet.) It was then compared, row for row, with an
independent structure parser: `markdown-it-py` 4.2.0 (CommonMark preset, CommonMark 0.31.2) gave
which headings and list items exist, their level, nesting and start line, with the §7.2 and §7.3
rules applied on top; all 111 rows agreed, and the four refusals were flagged. A second parser,
`mistletoe` 1.6.0, agreed on every top-level heading's level and line and on every list item's
line. The check was shown able to fail: a golden mutated on one slug and one line produced exactly
those two diff rows, and replacing NFKD by NFC changed 10 rows (1 in DEC-1, 9 in DEC-8).

The two parsers are independent of this fixture only for structure. The slug and anchor rules are
the design's, read twice by the same author, once by hand and once in code; a misreading shared by
both readings would not show.
