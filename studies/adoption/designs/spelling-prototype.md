# Spelling: the prototype of the ruled forms

Built on 2026-12-23 on `epic/adoption--spelling`, on top of `15e7c558`, product code alone:
`git diff --shortstat 15e7c558 HEAD -- src` gives 27 files, 960 lines added and 164 removed. The dash inside a prefix is
not built. Below, "main" is the build of `0e2b4969`.

**The promise holds.** A Ledger, a moves file and a floor hold the number, as before.

## What is built
- **One place says what an id looks like**: `src/tessr/documents/written.py`. `IdForm` is the three keys; it gives the
  pattern of a token, and writes an id. A Registry that declares none has the pattern, the record and the answer of main.
- **One place writes an id where it leaves**: `Forms.answer`, at the engine's exit, before the answer is measured. Inside, an
  Address stays `<PREFIX>-<n>`. A field that quotes a document is left by its name; a token that a message quotes is marked.
  A mint, a row, a validated draft, the table of `setup agents` and the exported file write through the same function.
- `id_width`, `id_separator`, `cite_separator`, rules S16 to S19, S17 and S18 over a Former prefix too.
- The tokens, a Scope's tokens, the arguments, the completion, the hint, the drafts and their lines.
- `cite_separator` read from the branch where it goes from `"written"` to `"either"` or `"space"`, and nowhere else.
- An exported file states the forms and requires a new feature, `spelled`, so that an older build refuses it.

**Not built.** Three lines that the command line composes from a prefix and bare numbers (`would leave`, two of
`notice[horizon]`) keep the dash and no width. `tessr system graph --json` gives Addresses, since an export cuts by them. A
form with `{id}` in a label writes `SE-7`. A foreign id in an exported line keeps the dash. A row that states its id with a
space is no numbered row. The guides are not changed. A title that a one-line text quotes is not told from an id.

## The red tests
`python -m pytest <the eight files> -n 2 -p no:cacheprovider`, in a throwaway clone of this branch: of 99 tests, **89
pass and 10 stay red**. Main passed one.

| Red | Why it stays |
|---|---|
| `..._after_a_scope_not_judged_...`, `..._ietf_s_after_a_scope_not_judged_...` | `judged = false` is `AC-525`'s, not built: expected |
| `..._read_at_exactly_the_digits_...`, `..._own_id_in_its_title_...`, `..._tokens_with_one_space_...` | The helper `tokens_in` also returns the declarations (a title's id, a label): a dashed title gives `['NOTE-1', 'examples']` with no key declared. The citations are right |
| `..._stylecop_s_codes_are_read_...` | It asks that `(SA1000-)` cite nothing. By `AC-526` a token ends at any character but a letter, a digit or `_`, as a dashed one does |
| `test_ac544_every_answer_...` | It finds `ADR 98` in `check --json`: the directive's own `written`, a text quoted from the document |
| `test_ac516_every_answer_...` | It finds `SE-296` in the hint's `span`: the words of the prompt, by which a door finds their place |
| `..._brief_names_the_foreign_entry_...` (2) | They ask for the Scope in `node.address`. A foreign brief gives it in `scope`, and a bare Address, today |

One older test must change: `test_ac539_evidence_sets_the_prefix_...` lists the evidence of a draft, and the width that `AC-540`
asks for is now in it.

## The trials, before and after
`trial.py prepare`, `land`, `findings`, `citations` and `replay` with the keys added to each committed configuration; "before"
is the epic's own `trials/<id>/result.json`, the same harness and commit. `space` with the width of the file names, but
stylecop `id_separator = ""`.

| Trial | Adopted | Citations of the form read | All places read | Findings | New ones, read by hand |
|---|---|---|---|---|---|
| stylecop | 207, 207 | 0, 4,676 tokens | 248, 4,369 of 14,363 | 0, 1,073 | **1,070 false**, 3 true |
| rust-rfcs | 647, 647 | 14, 622 of 629 | 35, 632 of 1,344 | 314, 437 | 6 false, 117 true |
| ember-rfcs | 266, 266 | 2, 31 of 32 | 25, 50 of 607 | 61, 66 | 5 true |
| cosmos-sdk | 60, 60 | 97, 150 of 153 | not kept, 269 of 286 | 62 shown, 63 | 1 false, IBC's record 001 |
| jabref | 86, 86 | 19, 26 of 26 | 118, 125 of 161 | 4, 4 | none |

- **The counts of the design hold exactly**: 622, 31, 26, and 207 for cosmos-sdk with the 57 titles that name their own
  record. In stylecop 4,676 of 4,724: the 48 others are `SX`, another prefix, compared token by token.
- **Read by hand**: all 123 new findings of rust-rfcs, the 5, the 1, and every token of jabref and ember-rfcs, all true. The 6
  false are the IETF's 2119, 3339 and 3986, and Ember's 364. "True" means the project's own proposal, which has no document.
- **stylecop's 1,070 are file names**: 1,035 `SA1000.md`, 29 `SA1000.html`, 6 `SA1121.Shared.cs` and the like. 1,024 stand in
  the four `toc.yml` and the `.slnx`; excluding these five leaves 46 (computed, not run).

**The replays.** The verdicts of rust-rfcs (3 refused of 6), ember-rfcs (2 of 5), cosmos-sdk (0 of 23) and jabref (3 of the
first 40) are those of the trials, for the same unregistered files; in rust-rfcs a sixth is refused for older findings alone. The space added one refusal, of `ADR 0085` before its
record was adopted; the printed `next:` cleared it. In stylecop, 5 of 23 refused for 4: the fifth is wrong, two lines
`SA1121.Settings.Shared.cs`. Each new rule also brings 4 or 5 false refusals in `toc.yml` and the `.slnx`, until they are
excluded.

**The mint** (`tessr mint --plan`): `SA1656`; `ADR-077`; `RFC-4033`, still the wrong number there.

## The cost for who declares none of it
- **The same answers**: `check`, `check --json`, `status`, `status --json` and `fix --plan --json` give the same bytes from both
  builds on govuk-aws and swift-evolution, the version aside. So does the byte for byte test.
- **The same tokens at the same price.** Every tracked file scanned in one process, `time.process_time`, both builds in turn,
  median of 5: the pattern is the same string and the records have the same digest.

| Processor seconds | Main | Prototype |
|---|---|---|
| swift-evolution, 635 files, whole scan / token search alone | 7.57 / 0.34 | 7.49 / 0.34 |
| govuk-aws, 390 files | 0.67 / 0.03 | 0.69 / 0.03 |
| warm `check`, engine / client, swift-evolution, median of 5 | 0.65 / 0.27 | 0.68 / 0.28 |
| warm `check`, govuk-aws | 0.27 / 0.23 | 0.25 / 0.26 |
| cold `check`, engine and workers, 3 runs, govuk-aws | 3.39 3.41 3.62 | 3.54 3.36 3.89 |
| the same, swift-evolution | 21.5 17.5 18.0 | 16.6 18.1 17.5 |

- **For who does**: the space costs cosmos-sdk 19.8 s for 18.5 (4,211 files, 312 tokens for 105, median of 3), 0.15 s of it
  the search; the missing separator costs stylecop 0.48 s of search for 0.47, and its whole scan is within the noise.
- The load was 20 to 57 on 4 cores: the clock says nothing here, and a difference under 10 % of processor time is noise.
- `init` reads each tracked file once more to count the spellings, for everyone who drafts: not measured.

## Where the contract left me guessing
1. **A dashed token written off the width** (`SE-296`) of no Entry: the message says `SE-296 reads as SE-0296: ...`, and `found`
   and `expected` name the Entry's form. A finding that states a rewrite of a Former prefix states it as the file will hold it;
   one that moves a section names the node at the width, though the rewrite keeps the digits.
2. **An argument in another spelling** is refused `E-RESOLVE-ADDRESS` with the one Address it reads as. In a repository that
   declares nothing this answer changes too, as `AC-527` asks, against rule 3 of the designs. A declared name wins over it.
3. **Two ledgers owning one Former prefix** with different forms: its tokens are read with the dash alone.
4. **The width in a draft** is counted on the tokens of the form drafted, below 10^(W-1), and not under a drafted `strict`.
5. **A held space** prints its count and the key, not the tokens that name no Entry (section 7 of `spelling.md`, not ruled).

## Surprises
- **After a declared Scope, a name in capitals and a number became an Address.** `lib::HTTP 2`, a name that `lib` declares,
  passes on main and was refused `E-CITE-UNKNOWN` by my first build, with no key declared anywhere. `RUL-210.8` and `AC-528`
  do not say which wins. I read it as main does where the fetched Scope declares no such prefix. No test holds this.
- **A link whose text now cites is no longer a link edge**: cosmos-sdk reads 83 relative links, from 129, and 53 more tokens.
- **Exact digits do not stop file names.** Reading no token followed by `.` and a known extension would clear 1,070 of
  stylecop's 1,073, but `AC-526` asks for that refusal by name. The owner may want to look at it again.

## The older tests
28 files in a throwaway clone at `34336eb0`, then the last four again at the last commit but one, `-n 2`. The first run was cut
by its limit at some 1,100 of about 1,190 tests with no failure and 8 set-up errors. The last four files: 114 pass, 3
fail, 8 errors. Two failures need `pip` and the errors need `ssh-keygen`, which this container lacks: the same on main. **One
is mine**: `test_ac138_a_planted_test_file_fails[module-of-another-domain]` writes out the modules of `documents`, and
`written` is a new one. `test_scopes_names.py`, `test_scopes_reads.py` and `test_citations_scopes.py` pass. The rest of the
suite was not run. `ruff check src tests` passes.

**An exported file read back**: those tests need `ssh-keygen`, so I read one in process, by the class that serves an import.
`E0002` and `E2` find the Entry and give `E0002`, `E-2` is refused, and main refuses the file, `E-KB-REQUIRES`. Several files
served together were not tried.
