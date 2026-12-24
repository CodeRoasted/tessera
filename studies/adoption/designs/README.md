# From a need to a contract

`needs.md` counts the needs. Each piece below takes one, compares two or three designs, and ends in a contract (a draft
decision record and draft criteria) proved by a prototype. No prototype is meant to be merged.

| Piece | Needs of `needs.md` | It owns | It does not touch |
|---|---|---|---|
| `first-minute` | 11, 12, 14, 19, and defects 3, 5, 6, 10 | what `init`, `setup detect`, `setup declare` and `adopt --plan` see, propose and refuse; the clear no; a configuration with no registry, that checks links alone | how a number is granted; the meaning of a link |
| `given-number` | 2, 10 | a registry whose numbers come from elsewhere; what `mint`, the hook, a pull request and its landing do; the contributor who cannot push | what `init` asks |
| `address-citation` | 1, 20 | a URL of a document, an issue or a pull request read as a citation; the text of a link to elsewhere | the site's own link rules |
| `several-folders` | 3, 15 | one numbering over several folders, several name shapes in one registry; where a mint writes | multi-part numbers |
| `row-number` | 7, and defects 8, 9 | a table row that keeps the number it states | tables that are not Markdown |
| `spelling` | 4a, 4b, 5 | ids written with a space, nothing, `#`, or a dash inside the prefix; much is ruled and not built | URLs |
| `formats` | 8, 9 | reStructuredText and AsciiDoc documents, and their roles | YAML, XML, CSV, code |
| `binding` | `defects.md` 1, 2, 8; `defects-2.md` 1 to 5, 8 | what makes a file or a row the document that a number names; when `relink` is offered | how a number is granted |
| `site-links` | 13 | links judged by the rules of the site that renders them; letter case | URLs of documents |

Not designed, with the reason: multi-part numbers (two projects), editions and translations (three, and a registry for
each works), renumbering (against the promise), the house form of a minted file (21 projects, never decisive; it is a
question for the owner).

## Copies

The files `<piece>*.md` here are copies, so that one branch holds all that there is to read. The original, the draft record, the
criteria, the tests and the prototype are on `epic/adoption--<piece>`. A provisional id is in backticks here: it is
an entry of that branch alone.

## The roles

For each piece, five people who never hold two roles: the designer, the reviewer of the knowledge, the tester, the
builder, the judge. Each works in the piece's clone, on `epic/adoption--<piece>`.

## The rules of every design

1. The promise comes first: a number never goes to two documents. A design that weakens it says so in its first lines,
   with the exact case, and compares itself with one that does not.
2. `inventory.md`, section 14, lists what each ruling forbids. A design may need a ruling changed: it writes the old
   sentence and the new one, and stays useful if the owner says no.
3. Who does not use it pays nothing: no new question at `init`, no new required key, no slower `check`, no changed answer
   for a repository that declares none of it. The judge measures it.
4. The smallest thing that meets the counted need. What only one project wants is left out, and said.
5. Everything a user can write has a written form, a refusal with a `next:` that works, and an example from a real trial.

## What a design leaves in `designs/<piece>.md` (at most 220 lines)

The need and its count, in five lines. Two or three designs that really differ, each on one of the thirty projects: the
configuration, the commands, what the maintainer sees. A table: what each opens, what it costs, what it breaks, the promise.
The choice and why. What is wrong if the choice is wrong. Rulings to change (old, new). What the prototype must prove, and
on which trials it is run again. What is left out. Later: the prototype's measures, and the judge's verdict.

## The contract

A new draft decision record under `docs/adr`, in the closed shape of this repository (Context, Decision, Why, Consequences,
Alternatives rejected, Acceptance criteria), and draft criteria at the end of `docs/acceptance-criteria.md`, minted with
`tessr mint ... ` while drafting, so with provisional ids. Prefer a new record to edits in old ones; list the sentences of
other records and guides that would change in the design's file. Read `ADR-24` and the house wording rule first.
