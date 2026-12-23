# Red tests for the prompt hint that says less

Branch `claude/hint-contract-red-tests-jgcf3d`, from `contract/hint-less-noise-2` at `3a3fa8d`, the author's text
corrections included. It changes tests and this file only: no product code, no document, no registry.

**Every clause that can be tested without a real Claude Code session has a test.** On the branch, 105 tests fail because
the behaviour is not built, and 307 pass. Against a throwaway prototype all of them pass but one: the comparison with the
native hint, which needs the native build.

## Needs a decision

1. **The tests bind to criteria the repository does not let a test name yet.** RUL-213, in `docs/rulings.md`
   ("While a criterion is marked decided, not built, no test states it") and
   `tests/system/test_criteria_coverage.py::test_no_criterion_marked_not_built_has_a_test` refuse the `# refs:` lines you
   asked for. I followed your instruction, so that gate is red for AC-605 and the four draft criteria until the builder
   removes the marks.
2. **AC-333 cites a decision record, which another gate refuses.** `docs/acceptance-criteria.md:7775` cites ADR-22.2.7,
   and `tests/system/test_dogfood.py::test_ac88_criteria_live_in_their_entries_and_are_cited` fails on it. The fault is in
   the contract, not in a test, so I left it.

## Questions on the contract

I chose none of these. Each line says what the tests do meanwhile.

1. **`DEC-90` in the trial (draft 6).** The criterion wants one item from a brief naming `DEC-<k>` and `DEC-90` over
   `DEC-1` to `DEC-64`. `DEC-90` has near items there (`DEC-60`, `DEC-50`…), and ADR-22.2.6 counts a near item as a
   pointer. The tests use `DEC-900`, which has none.
2. **How are "two words that are not common" counted when a title repeats a word?** Once, or each time? The two
   generated comparisons accept both.
3. **An id in another case.** AC-334 (`adr-2`) and AC-599 (`dec-` and 20 000 digits) still name such an id when it does not
   resolve, while the new rule is silent on a prefix nothing declares. The tests keep both, so a prefix declared in another
   case counts as declared. Is `rul-3` or `RUL-003` looked up in the scopes? No test says.
4. **The title of a scope's document over an import.** The clone now gives `pub::RUL-3` its title. AC-334 wants the import
   to answer "as the clone does", and no text says whether the file holds that title. The test sets the title aside.
5. **The notice for `RUL-90`** when only a scope declares its prefix: does the user's line name it, as it names a span of a
   declared prefix? No test says.
6. **The form of `given`** in `POST /v1/hint`. The test accepts a list of lines or one text, with or without `- `.

## Verified

```
$ pytest -n 4 <the 18 test files this branch adds or changes>                on the branch, at the end
105 failed, 307 passed in 235.01s (0:03:55)

$ pytest -n 4 <the same files but test_mcp.py>                               on the prototype
1 failed, 316 passed in 174.39s (0:02:54)
FAILED tests/citations/test_hints_native.py::test_the_native_hint_answers_500_prompts_as_the_python_one
E   AssertionError: the hint runs in Python: there is no native part to compare

$ pytest tests/doors/test_mcp.py -k "hint or text_of_400000 or ac321"        on the prototype
11 passed in 42.81s

$ ruff check src tests tools ci
All checks passed!
```

After the prototype's long run I changed three files: `test_hints_sections.py`, `test_hints_scopes.py` and
`test_hint_given.py`. I ran them again on it: 2 passed, then 35 passed. The last commit changes how one string of
`test_hints_native.py` is written, after the 105 were counted.

`tessr check` refuses this session's shallow clone, so I ran it on the pushed branch in a throwaway full clone that cannot
push: `✓ 0 findings`, exit 0. `tests/system/test_layout.py` passes, and `tests/system/test_criteria_coverage.py` has the
one failure of decision 1.

Failures by file: `test_hint_given` 23, `test_hint_messages` 20, `test_hints_long_prompt` 12, `test_hints_common_words` 10,
`test_hints_scopes` 8, `test_hint_subagent` 7, `test_hints` 5, `test_hints_unresolved` 4, `test_kbservice_hint` 4,
`test_kbservice_import` 3, `test_hints_anchor` 2, `test_hints_any_prompt` 2, `test_kbservice_equality` 2, and one each in
`test_hints_native`, `test_hints_sections` and `test_mcp`. Some of the errors:

```
test_hint_messages.py:60   printed '{"hookSpecificOutput":{"additionalContext":"tessr system hint: declared addresses…
test_hint_messages.py:86   assert '{"hookSpecif...d: DEC-90"}\n' == ''
test_hints_scopes.py       assert [['- not reso...ix RUL)'], []] == [['- not reso... scope pub)']]
test_hints.py              assert [] == [('DEC-2', 'address', None)]
test_hint_subagent.py      assert {1: [], 2: []...], 4: [], ...} == {1: ['- DEC-1...ber 4"'], ...}
```

### Red on the branch, by clause

| Clause | Tests | Why they fail today |
|---|---|---|
| draft 3, task notice | `test_hint_messages.py`: `…change_of_state_prints_nothing…`, `…starts_no_engine` (3 forms each) | the hook prints `DEC-1`, sends the request and starts an engine |
| draft 3, agent's message | `…prints_its_new_pointer_alone…`, `…unresolved_id_alone…`, `…no_answer_reached…` (5 states), `…no_partial_line…`, `…never_fetched_its_ledgers` | it prints the `not resolved here`, no-answer and partial lines |
| draft 3, `<result>` line | the report form of each test above | same |
| draft 4, already given | `test_hint_given.py`: `…leaves_out_what_an_earlier_note_gave`, `…whatever_class_named_the_node` | `DEC-1` comes back |
| draft 4, bounds | `…leaves_before_the_note_is_cut…` | the note holds `DEC-1` to `DEC-5` and `(+4 not shown)` |
| draft 4, ambiguous | `test_an_ambiguous_item_is_given_once` | `RUL-3` is named unresolved, and no ambiguous item exists |
| draft 4, compaction | `…by_either_sign`, each sign alone | nothing is withheld before the sign |
| draft 4, rewind, clone, quotation | one test each | `DEC-2`, truly given, comes back |
| draft 4, damaged transcript | `…last_row_is_cut…` (2), `…says_nothing…` (6 states) | nothing is withheld; the unresolved line is printed |
| draft 4, privacy | `test_the_request_holds_the_item_lines…` | the request holds no `given` |
| draft 5, other tools' ids | `test_hints_scopes.py`: `…id_of_another_tool…` (with and without a scope) | each id is named unresolved |
| draft 5, none, one, two scopes | `…one_scope_holds…`, `…no_scope_holds…`, `…second_scope…`, `…two_scopes_hold…`, `…one_letter_away…` | `RUL-3` gives `PRUL-3` or `no registry here has the prefix RUL` |
| draft 6, draw, five at once, timing, later message, no file | `test_hint_subagent.py` | `--subagent` is unknown, and the hook prints nothing |
| AC-201, common words | `test_hints_common_words.py` (10 of 11), `test_hints_anchor.py` (2), `test_hints.py` (1), `test_hints_long_prompt.py` (12) | a common word names a title |
| AC-201, stretch | `…within_twice_its_words…`, `…far_apart…`, `…shortest_stretch…`, `test_hints_sections.py` | a section is named from any distance |
| AC-202, AC-380 | `test_hints_unresolved.py` (4) | `CR-5` and `UTF-8` are named |
| AC-204, AC-321, AC-334 | `test_hints.py` (3 forms, and the hook under its own deadline), `test_mcp.py`, `test_kbservice_import.py` | an Address at the end of 400 000 bytes is not read |
| AC-332, AC-333 | `test_kbservice_import.py`, `test_kbservice_hint.py`, `test_kbservice_equality.py`, `test_hints_scopes.py` | an id nothing declares gives an item over the import |
| AC-605 | `test_hints_native.py`, 500 prompts of 10 to 400 000 bytes | the engine runs `hint` in Python: `no native build for this platform` |

### Green controls: `main` already meets these clauses

- A typed message keeps its whole answer, a tag on its second line and an unknown tag included.
- The MCP tool and `--json` ignore a tag.
- A new pointer in a `<result>` report is given.
- A typed message names `DEC-1` again.
- `DEC-1`, removed `DEC-4` and released `DEC-5` are read here, never in the scope.
- `DEC-90` reads as with no scope.
- A scope never fetched: near item `PRUL-3`, and no process reaches the network.
- `run the brief measurement` names its Entry.
- `test_kbservice_merged.py` and the adapted section test of `test_kbservice_hint.py`: they now avoid a rule that changes.
- `tessr setup agents` declares no trial hook.
- The 64 ids fall in both halves of the draw.
- AC-227 keeps its limit of 32 768 bytes.
- `test_a_hook_whose_brief_never_comes_ends_by_its_deadline` is green today only because nothing waits yet.

### The tests can pass, and each fine clause can fail

I wrote a throwaway prototype in a local copy, never on the branch: 407 lines of patch over five files of `src/`. It
is too long to quote. It reads the message's first tag, follows the transcript back by `parentUuid`, sends `given`, looks
ids up in the fetched scopes, adds the common-word rule and the stretch, lifts the cut for the hint alone, and adds
`--subagent`.

Against that prototype I broke 22 rules one at a time, among them each sign of a compaction, the rewound branch, the
other clone, the quoted note, exactly half of the documents, 2n + 1 words, the parity and the later message. 21 were caught
at once. The other, a line that is no item sent in the request, led me to strengthen the privacy test, which now catches it.

The comparison half of the AC-605 test ran green locally with its first assertion skipped, Python against Python, in 40 s.

### Existing tests adapted

| Test | Why |
|---|---|
| `test_hints.py`, section before a partial title | `Export a view` is no longer named on `export a`; three filler entries keep its other words from being common |
| `test_hints.py`, first 32 768 bytes | the cut is lifted: 400 000 bytes are read |
| `test_hints_anchor.py`, 3 tests | `minting and` and `revue de la` hold one word that is not common; new titles with two |
| `test_hints_any_prompt.py`, `UTF-` cases | no Registry declares `UTF`: no item |
| `test_hints_sections.py`, generated comparison | sections need the stretch, and some prompts now hold a title's words apart |
| `test_hints_unresolved.py` | `CR-5` and `UTF-8` are no longer named |
| `test_hints_long_prompt.py` | compares with the matcher below; one cost test holds its sections close together, since words apart no longer name one |
| `test_mcp.py`, `test_kbservice_import.py`, first 32 768 bytes | the cut is lifted |
| `test_kbservice_import.py`, withheld address | `JOB-1` gives no item |
| `test_kbservice_import.py`, foreign address | the clone now names the title, and an id its scope lacks |
| `test_kbservice_hint.py`, 5 tests | a prefix the file does not know gives no item; one prompt brought within the stretch |
| `test_kbservice_equality.py`, `XYZ-1` | no item on either side |
| `test_kbservice_merged.py`, `XYZ-1` | replaced by an id of a declared prefix, so an unresolved item is still compared |
| `test_service_text_links.py` | AC-227's 32 768 is now written as a number, not taken from the hint's constant |

**The builder will see one thing that resembles code:** `tests/support/hint_reference.py`, the frozen matcher the
comparisons read, had to follow the contract, or they would stay red forever. I wrote its new rules the plain way, from
the text alone.

## Inferred

- **Transcript rows.** I recorded the form of a note's row with Claude Code 2.1.357, offline, with no model. The rows of a
  compaction, a rewind, a subagent's start and a later message to it hold only the fields ADR-22 names. The repository's
  validated version is 2.1.327.
- **The 64 agent ids** have Claude Code's form but were not recorded.
- A note whose row's folder lies below the clone counts for that clone: ADR-22 says "leads to the clone".
- An id whose former prefix two Registries held stays named, since ADR-22.2.7 says "now or formerly".

## Not covered

- **Clauses that need a real Claude Code session**: the five recorded messages (draft 3), the third message after a
  compaction (draft 4), and the drawn subagents quoting their own notes (draft 6).
- **AC-605's sanitizer runs**, and its other clauses: they need the native build.
- **The whole suite against the prototype.** It was too slow for the time given. I ran every hint test, the import and MCP
  tests, and 172 other tests that touch the hint. Of those, 6 failed: five because this clone is shallow and has no ledgers,
  and the one of decision 2.
- **Windows and macOS.** Everything ran on Linux.
