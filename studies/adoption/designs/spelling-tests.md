# Spelling: the tests of the ruled forms

Written on 2026-12-23 before the code, from the rulings and criteria alone: the width (`AC-516`), no separator (`AC-526`,
`AC-527`, `AC-528`) and the space (`AC-544`, `AC-545`, `AC-546`). No test existed for any of them. The dash has none: it
is the owner's option.

| File | Holds |
|---|---|
| `tests/citations/test_citations_width.py` | `AC-516` |
| `tests/citations/test_citations_no_separator.py` | `AC-526`, with the lines of stylecop |
| `tests/citations/test_citations_either.py` | `AC-527` |
| `tests/citations/test_citations_space.py` | `AC-544`, with four of the false reads |
| `tests/citations/test_citations_spelled_scopes.py` | `AC-528`, `AC-545` |
| `tests/config/test_config_spelling.py` | the refusals S16 to S19 and the values of the keys |
| `tests/doors/test_cli_declare_spelling.py` | the drafts: `AC-516`, `AC-526`, `AC-527`, `AC-546` |
| `tests/citations/test_citations_undeclared.py` | who declares no key: the answers of main, byte for byte |
| `tests/support/ids.py` | the fixtures and the readers of every surface |

Two tests of `AC-540` said that no key reads a space. The first now asks for the proposal, as that criterion's amendment
does. The second tested the text of the `held:` line inside `spaced_held`, and is removed: `AC-546` tests the command.

## The red run

`python -m pytest -p no:cacheprovider -n 2` on the eight files, `src/` being that of main at `0e2b4969`: **98 fail, 1
passes**, the byte for byte guard, which must. Of the older tests run beside them, the amended one of `AC-540` fails, and
two of `test_layout.py` that need `pip`, which this environment lacks.

- 84 stop at the configuration: `the contract accepts this configuration, and it is refused: [('E-CONFIG-SCHEMA',
  'registries.errors.id_separator'), ...]`. The other 14 read a draft with no key (`{} == {'id_width': 4}`), or a refusal
  with no suggestion.
- One reason for 84 tests proves little of what follows it. So each was run again with the keys taken out of its
  configuration, by a plugin that is not committed. Most then failed on what they are about: `SE-297` for `SE-0297`, `[]`
  for `['SA1000']`, 23 answers with a number off its width. Those that passed prove nothing yet: the unchanged Ledger, the
  documents that `fix` leaves alone. That run also found the faults of my fixtures, now corrected.
- **Not proved**: the lines after the first failure of each test. The builder may meet a wrong fixture there. He reports
  it, and does not change it.

## The faults each test must catch

| Fault to plant | Caught in |
|---|---|
| One surface prints the bare number: a door, the export, a finding's `expected`, the hover, the completion | `every_answer_*` of the three files |
| A mint, a row's lead, or a validated draft without the width or the separator | `a_mint_*`, `a_registry_of_rows_*` |
| `sync`, `fix` or `fix renumber` pads, or changes the separator of the token that it rewrites | `*_former_prefix_*`, `a_change_of_the_prefix_*` |
| `fix` "corrects" a spelling | the three uses of `unchanged_by_fix` |
| Without a separator, any digits are read: `E1`, `E277`, `E00277` | `a_token_is_read_at_exactly_*` |
| The width is a maximum: `E12345` is not read | `a_number_longer_than_the_width_*` |
| The width is applied to the space: `ADR 7` is not read | `the_citations_are_the_tokens_with_one_space_*` |
| A tab, two spaces, a no-break space or a line end is taken for the space | the same, and `a_tab_and_a_number_of_zeros_*` |
| The title `# ADR 29: ...` cites its own Entry | the same, and `an_entry_s_own_id_*` |
| A boundary is lost: `SA1000Title`, `MADR 29`, `a::E0277` | `stylecop_s_codes_*`, both reading tests |
| `SA1000.md` is dropped in silence, or its exclusion loses a true Citation | `stylecop_s_table_of_contents_*` |
| `"either"` or `"space"` is on by default | `test_citations_undeclared.py`, `without_the_key_*` |
| A key is read from the branch where it hides a finding, or from the default branch where it reads more | `a_branch_that_*`, `the_key_is_read_from_the_branch_*` |
| The app's own keys judge a foreign token, or an undeclared Scope reads the new forms | `test_citations_spelled_scopes.py` |
| S17 or S18 is applied to the space, or forgotten for `"either"` | `test_config_spelling.py` |
| The Ledger holds the written form | the three `the_ledger_*` |
| The draft writes `"space"` with one token of no Entry, or counts tokens where it must count numbers | `one_token_of_no_entry_*`, `two_numbers_are_below_*` |
| The draft writes `"either"`, or counts the space towards the width | `both_spellings_never_*`, `three_numbers_each_an_entry_*` |

## What cannot be tested as written

1. **`AC-527` and `AC-544`: "after `tessr registry migrate` gives the Registry the prefix".** `migrate` refuses a change
   of the prefix, `E-MIGRATE-STATE`. The tests change it in the configuration and run `tessr fix`, as `AC-282` does.
2. **`AC-544`: without the key, "`tessr check` exits 0".** The fixture's line `ADR 98` holds a `tessr:ignore` that then
   takes nothing out, which `AC-523` refuses `E-IGNORE-UNUSED`. The test takes the directive out of that variant.
3. **`AC-544`: `--json` "gives the finding the token `ADR 99` and the range of its 6 characters".** A finding has no field
   for either today, and the contract names none. The range is tested in the language server alone.
4. **`AC-527` and `AC-544`: without the key, the refusal of `NOTE12` suggests `NOTE-12` first.** It suggests nothing today.
   So a repository that declares nothing gets another answer, against rule 3 of the designs. The tests follow the criteria,
   and the byte for byte test leaves these arguments out.
5. **`AC-528` and `AC-545`: a Scope with `judged = false`** is `AC-525`'s, not built. Two tests wait for it, by themselves.
6. **`AC-526`: a Former prefix `H2`** is known from the Ledger alone. The contract does not say which command refuses it,
   so the test takes `setup validate` or `check`.
7. **`AC-526`'s draft on stylecop itself.** No template that a draft tries reads a name such as `SA1000.md`, so `setup
   declare` numbers nothing there and asks about debt. The test names its files `0277-e277.md`.
8. **Silent in the contract:** `id_width` under `[global]`, and how the table of `setup agents` states a Registry's form.

The guides say that a token with a space cites nothing: `UG-2` and `UGD-2`. Those sentences change with the build.
