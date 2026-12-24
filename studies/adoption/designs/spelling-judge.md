Verdict: refused

One defect of the code breaks what a Citation promises, and two smaller things go with it. Everything else that I attacked
held. Judged on 2026-12-24 at `4028140e`, with my own builds of it and of main (`0e2b4969`), for the ruled forms alone.

## What must change

**1. A rewriter that names another Entry writes an id that nothing reads, and the check is green.** `Citation.replacement`
keeps the writer's separator and drops the zeros whenever the number changes, and does not look at the form of the Registry
that it writes for. Registry `E`, width 4, no separator; section `ex` moves from `E0277` to `E0012`:
```
$ tessr fix renumber E0277.ex=E0012.ex
rewrote E0277.ex -> E0012.ex at docs/n.md:3:1        the file now holds E12.ex
$ tessr check
0 findings                                           and tessr brief E0012.ex: cited by (0)
```
The plain `tessr fix` does it too, with no pair typed. A branch cites `E0277.ex`, and the move lands in the moves file. The
finding says `expected E0012.ex` and `next: tessr fix`; the file gets `E12.ex`, then "1 rewritten, 0 left" and a green check.

| From, to | Written | Read |
|---|---|---|
| `E0277.ex` to `E0012.ex` | `E12.ex` | nothing |
| `ADR 7.ex` (space) to `SE-0001.ex` (dash alone) | `SE 1.ex` | nothing |
| `ADR 7.ex` and `ADR-0007.ex` to `E0012.ex` | `E 12.ex` and `E-12.ex` | nothing |
| `SE-0296.ex` to `E0012.ex` | `E-12.ex` | nothing |
| `SE-0296.ex` to `SE-0001.ex` | `SE-1.ex` | yes, off the width |

Main cannot do this: it has one form, and reads what it writes. A released number, `fix renumber <released>=<id>`, goes
through the same function; I did not run it. `RUL-203.4` speaks of a change of the prefix or the segments, not of the number.
- **Code**: when the number or the Registry changes, the new id is written in the form of the Registry that owns it.
- **Contract**, one sentence in `RUL-203.4`: "A rewriter that names another Entry writes its id as Tessera writes it." With a
  line in `AC-526` and one in `AC-544`. That the token written is read again is the test: no test changes the number today.

**2. The Knowledge base file holds an id that nobody reads.** `kb.export` takes the forms of the Registries shown. With
`include = ["se"]` and `dangling = "allow"`, a document that writes `E0277` gives `"span":"E0277","to":"E-277"`, a node
`"address":"E-277"`, and `E-277` twice in `README.md`. `AC-526` names this file. The forms of the whole graph are at hand.
In the same place, `kb export --plan` and its refusal `E-KB-DANGLING` print `E-277`, which `tessr brief` refuses. The report's
list of what is not built leaves these out.

**3. The contract must say what a change of a key does to the citations already written.** Width 4 to 5 beside an empty
separator, one Entry, one Citation `E0277`: `check` of the worktree, of the staged tree and after the commit are green, and
`brief` then lists 0 citers. The same when `id_separator` or `cite_separator` is removed. On main, a changed prefix gives
`E-CITE-STALE`. `RUL-203` allows the silence, so it is no fault of the builder. I recommend: a commit that changes one of the
three keys, and leaves tokens that the old form read and the new one does not, is told their number and the first of them.
It touches the refusal of S18 too: declare `E1` beside `E`, a Former prefix, and its `next:` says to remove `id_separator`,
which would unread every `ERR0277`. It should first offer another prefix than `E1`.

## What held
- **One id, one reading.** A reader that I wrote apart against the prototype's: 45,932 random lines, seven sets of prefixes that
  begin or end in one another (`A AB ABC`, `H H2 HX2`, `ADR MADR DR R`, `E2E EE`), 18 forms each: no difference. 15,496 ids
  written and read back: none lost. `ADR 7`, `ADR 70` and `ADR 7.2` cite three things, and `ADR 7.2` with no section 2 is refused.
- **Two clones and a remote**: adoption, a mint in each, two drafts validated, merges, a rename, a deletion and its revert, the
  next mint. One number, one document, and each draft's citations at the written form. One history, not a search.
- **`sync`, a validated draft and a row** write the form, and what they write is read. A changed prefix keeps each spelling.
- **Redaction** hides a withheld id in its three spellings.
- **Arguments**: six ids typed with another separator are refused, each with one id, which is accepted.
- **An older test removed: right.** It called `spaced_held` and asserted "Tessera reads an id written with a dash, so they cite
  nothing", which `RUL-210.9` ends; `AC-546`'s tests hold the counts by the command. The other amended test follows `AC-540`.

## Who declares none
- 13 commands from both builds, in turn, on go-proposals and moj-modplatform, which the report did not use: the same bytes, 3.8
  MB of graph included. The pattern of a token is the same string.
- **Not said in the report**: a repository that declares a Scope and no key gets a longer foreign pattern, 0.65 to 1.1 or 1.4 s
  of processor time over 215,723 lines of swift-evolution. The text of `check` was the same on one small fixture.
- **Not measured in the report**: `setup declare --plan` on rust-rfcs costs the engine 45 to 47 s of processor time
  for 30 to 36 s, three runs each. `init --plan` that declares nothing costs the same as main.

## The ten red tests, one by one
99 tests, `-n 2`: 89 pass, the same 10 fail as reported.

| Test | Fault of |
|---|---|
| `..._after_a_scope_not_judged_...`, `..._ietf_s_after_...` | nobody: `AC-525` is not built |
| `..._exactly_the_digits_...`, `..._own_id_in_its_title_...`, `..._tokens_with_one_space_...` | the test: its helper takes declarations for citations |
| `..._stylecop_s_codes_...` | the test: `(SA1000-)` ends at a dash, as a dashed token does |
| `test_ac544_every_answer_...` | the test: `ADR 98` is quoted from the document, which the criterion allows |
| `test_ac516_every_answer_...` | the contract: the hint quotes the prompt, and `AC-516` excepts documents alone |
| `..._brief_names_the_foreign_entry_...` (2) | the test: no field is named by the criterion, and `scope` beside a bare Address is main's |

With those eight corrected in my copy, each passes to its last line. None is the code's. The correction is still to commit.

## Planted faults: 17, one at a time, each against the tests meant for it
Caught, 11: any digits read; the dash put back by a rewriter; two spaces read; a foreign token of another form; a draft's final
id bare; a key not read from its branch; S18 dropped; S17 and S18 of a Former prefix dropped; two numbers that propose the
space; the foreign answer in this repository's forms; a number longer than the width.

**Survivors, 6**, each a test to add:
- the record's key forgets the forms: after a key lands, old records answer for files not touched;
- a withheld id written `E0277` or `ADR 7` stays in an export. **The gravest: it publishes what a view withholds**;
- a file no longer says that it needs `spelled`, so an older build would take it;
- a token that a message quotes is rewritten; a title's own id is counted by a draft; a table's row is minted bare. I ran
  this last one by hand on the sound code, and it is right.

## The trials
stylecop and jabref again: 1,073 and 4 findings, 4,369 and 125 places read, as reported. swift-evolution, not in the design,
with `id_width = 4` and the space: 41 findings and 1,261 places, both as before, since it writes no space.

## For the owner: stylecop's file names
**The smallest rule**: without a separator, a text that is the name the Registry's own template gives a file, `SA1000.md` under
`{PREFIX}{n:04}.md`, is that file's name and cites nothing. No list of extensions; only a Registry of that kind changes.
- **It stops 1,035 of the 1,070**, all of them names of tracked files (counted, not built). 35 stay: 29 `SA1000.html` in one test
  script and 6 in C#. An exclusion and a few directives take them.
- **It loses nothing on the other trials**: with the prefixes of the 30 configurations, read with a dash and with a space, no token
  is followed by `.md`. In principle it loses a section labelled `md`.
- **A list of known extensions** stops all 1,070, but goes against `AC-526`, which asks that `E0277.rs` be refused.
- **`RUL-203` does not allow it as written**: point 2 leaves a Citation's segments unchanged. `RUL-210.10` already says that a
  file's name is no Citation. One sentence in `RUL-203.2`, one line in `AC-526`, one test.
- **My advice: yes**, but after the piece, since it serves one project of thirty. Until then, excluding the five files leaves 46.

## Small
A `next:` changes the user's own words: `retire SE-296 --reason "replaced by SE-1"` prints a command that says `SE-0001`.

## The older tests, and what I did not reach
Six of the 28 files: 129 pass, 4 fail, the four that the report names. Two need `pip`. Two state an old answer and wait for their
amendment: the module list of `test_layout.py`, and `test_ac539_...`, whose evidence now holds the width.
Not reached: the replays; the three other trials; the editor's completion; several exported files served together; an older build
given the new file; the released number; Windows; the rest of the suite.
