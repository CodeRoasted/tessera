# Adoption: one page for the owner

Thirty public projects were tried with `tessr` of main `1c8aa0b8`, then again with a prototype for each need worth it. **6 fit
today, 12 could, 12 hold nothing that `tessr` manages** (`needs.md`). No prototype is meant to land. "Judged" means that someone who
wrote none of it tried to refute it.

## First, before any adoption work

A number can go to a second document today, with a green check, when a user runs only the commands that `tessr` prints
(`defects.md` 1; `defects-2.md` 1, 2, 5). You have it in hand: `contract/number-names-document`. Three pieces below make it easier to
meet, so they wait for it.

## The needs, in order

| | Need, and how many of the thirty | What it opens | Cost | State | Recommendation |
|---|---|---|---|---|---|
| 1 | **Say what `tessr` sees, and say no** (22) | Enter is right in 17 of 30, was 11; in 7 of 12 projects never seen before, the same share. 11 of the 12 where nothing fits are told so, the other is asked to choose; all may take the link check alone | 1,500 lines; `init` on swift-evolution takes 40 to 49 s of processor time | Judged twice, accepted with reserves: one way is left for a first mint to give a number that a `.markdown` file states. In the contract since | Build first: every newcomer meets it. It also stops an adoption at a number other than the file's own |
| 2 | **A document's address cites it** (17) | rust-rfcs, ember-rfcs and go-proposals become usable: 3 to 49 % of citations read, 4 to 49 %, 8 to 59 %. Not green: `check` still lists 316, 61 and 53 findings | 700 lines | Judged, accepted with reserves; contract amended | Build second. The best first step for projects numbered by issue or pull request |
| 3 | **The number comes from elsewhere** (9; a mint is wrong in all 9) | The same three become good, by simulation. In five replays, 14 refused commits become 2, both real dead links | 1,200 lines; the maintainer runs `tessr sync` after each merged document | Judged, prototype refused: seven faults, five of which lose a number before it is recorded. Contract closed on paper since | With need 2, never alone. A tester and a builder start from the contract |
| 4 | **One numbering over several folders** (5) | k8s-keps 139 to 681 documents of 683, false findings 904 to 64; mastg 75 to 1,005 | 900 lines | Judged, accepted with reserves; contract amended | Build third, after the promise. See choice 4 |
| 5 | **Ids with a space, or joined** (10 and 5) | `RFC 1234`: 14 to 622 read of 629. `SA1000`: 4,676 read, and 1,070 false findings on names such as `SA1000.md` | 960 lines | Your rulings, never built. Prototype judged, refused: `tessr fix` can write an id that nothing reads | The space first |
| 6 | **Links judged as the site serves them** (14) | By count: 245 false findings gone of 370, hugo-docs apart | not built | Contract as text, tests red | Later. Its rule that a declaration lists dead links as debt, and never turns the links off, is worth taking alone |
| 7 | **A table row keeps its number** (4) | slips: 1,503 rows of 1,505 adopted, main none | 330 lines for the repairs | Four repairs judged, refused on three points, one a swap of ids that stays green, as on main; contract closed on paper | The repairs, after the promise. The key can wait |
| 8 | **reStructuredText, AsciiDoc** (2) | 816 documents, by count | not built | Contract, tests red | Only the refusal of a format that is not read. Its designer says the rest is barely worth it |

A dash inside a prefix (`MASTG-TEST-0058`) serves two projects of one organisation and opens a way for an older build to give a
number twice. Recommendation: no. **Ready to land now:** the nested registries that you asked for, `epic/adoption--ready-nested`.

## The clear no

Word for word in `designs/first-minute.md`: `tessr is not for this repository: its documents are not numbered one by one`, what it
read, and three ways on. No document is opened to say it, and Enter writes nothing.

## The choices that are yours

1. **Rulings that stand in the way**, each with its old and new sentence in the piece's design: `RUL-165.2`, `RUL-164.3`,
   `RUL-111` (need 1); `RUL-200.1`, `RUL-210.5` (2); `RUL-13`, `RUL-199.5` (3); `RUL-199.6` (4); `RUL-203.4` (5); `RUL-32` (7).
   Recommendation: yes to those of 1, 2 and 4 now, the others when their piece is taken up.
2. **May the Default branch be red between a merge and `tessr sync`?** Need 3 rests on it. Without it a maintainer must adopt before
   each merge; the job that would do it by itself you put off. Recommendation: yes.
3. **Does a file name cite?** `SA1000.md` need not cite `SA1000`. It takes one sentence of `RUL-203.2`. Recommendation: yes.
4. **Two guards for one hole.** `heph/ledger-trust` refuses a grant below a landed number; need 4 raises the counter when a registry
   grows. Recommendation: land the first, then see whether the second is still needed.
5. **Should a minted file look like the project's own?** 21 projects write another first line than `# ADR-40 — …`; it decided nothing in
   any trial. Not designed. Recommendation: a small key for the title's form, when someone asks.

## How far to trust this

The thirty were chosen to differ, so "14 projects" is no share of the world. No maintainer was asked, no site was built, no
real fork was tried. 20 of the 30 replayed months held no new numbered document. "Usable" is our word, by a rule fitted to the
trials. Times were taken on a loaded machine. A judge sorted 360 findings again without seeing the first sorting: 319 agree,
and 36 of the 41 others are one question of letter case.
