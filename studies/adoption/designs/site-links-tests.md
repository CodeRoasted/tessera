# The tests of `site-links`, written before the code

The contract is the text `site-links-contract.md`. It is not minted (the session refused the command), so each test names
its criterion by the contract's label, `site-links C3`, in its docstring, and none by an id. To relabel after the mint:
`grep -rn "site-links C" tests`. The fixture and the reading of answers are in `tests/support/sites.py`.

## 1. Which test proves what

| Criterion | File | The faults it must catch |
|---|---|---|
| C1 | `tests/citations/test_links_sites.py` | a message that names one reading; a `next:` with `.html` kept; patterns matched on the site address, or before it; `.gitignore` asked for the address; `../..` followed out of the root; `site/content-old` taken for the site; the site tried before the path |
| C2 | the same | the link put in lower case, not the path; the root's own capitals lost; a folder as a page; lower-case names mixed with exact ones; the last of two equal names |
| C3 | the same | `#x` read on the folder's index; anchors cached by bytes alone, so the key's landing changes nothing; `{#x}` read in a paragraph, a code block or mid-heading |
| C4 | `tests/config/test_config_sites.py`, `tests/citations/test_check_sites_landing.py` | `site` and `site-two` taken as nested; the outer folder refused though it is the earlier item; the key read from the judged tree beside a document; a removal read late |
| C5 | `tests/citations/test_check_sites_absent.py`, records in `tests/fixtures/sites_absent/` | any changed byte, file opened or git process with no key |
| C6 | `tests/citations/test_links_letter_case.py` | the link's lower case written where the anchor has capitals; one of two anchors chosen; a rewrite planned |
| C7 | `tests/doors/test_cli_dead_links.py`, `tests/config/test_detect_dead_links.py`, `tests/migrations/test_move_dead_links.py` | `check_links = false` from any of the four commands; a list written by `detect` or `registry move`; the whole folder listed |
| C8 | `tests/doors/test_cli_sites_held.py` | the line after `next:`; two lines; a folder not above the file; the shallowest of equals; a site drafted |
| C9 | `tests/citations/test_check_sites_landing.py` | the own lists used beside any other change; `--changed` left out; `fix` removing a debt no site pays |
| C10 | `tests/citations/test_check_sites_changed.py` | `--changed` comparing the path alone; the lower-case or index names left out of what is compared |
| C11 | `tests/migrations/test_move_sites.py`, `tests/registries/test_converge_sites.py`, `tests/citations/test_brief_sites.py` | the address rewritten, or not listed; an address followed by `brief` |

`tests/doors/test_cli_links_alone_sites.py` holds what C4, C8 and C9 say of `alone = true`, the answer `links` and
`tessr init --links`. Those belong to `first-minute`, on another branch: here its tests fail for want of that door and prove
nothing of this piece. They count once the two are merged.

## 2. The red run

On the unchanged code (`src/` equal to main's at `0e2b4969`), every file above, `-n 2`: **94 failed, 7 passed in 320 s**.

- **68 of them stop at the key**: `E-CONFIG-SCHEMA … unknown key sites; expected one of untracked`, before their own assertion.
  So all but those of values and of `--links` were run again with the key left out of each fixture (a scratch plugin, not
  committed): **68 failed, 8 passed** of 76. All but three failed at their own assertion: a site address is `E-LINK-TARGET`, no
  `stays:` line. The three need the key to go on: two had nothing left to commit, one writes the key by hand.
- **C6**: the `next:` is `correct the fragment, or add the heading or the anchor it names`.
- **C7**: `check_links = false` is drafted, no question comes, `--debt docs/adr` is `E-CLI-USAGE`. **C8**: no `held:` line.
- **`init --links`**: `E-CLI-USAGE … --links is no option of tessr init`, five tests.
- **The seven that pass** are guards: five of C5, the `check_links = false` written by hand, the count of C8's fixture. C5's
  can fail: with one more `git ls-files` and one more file opened by the arm, its two counts fail; with one word of the message
  changed, its two answers do. Its records are three equal runs, on an engine already started: the start of an engine asks git a
  varying number of times under load.

**Not proved.** What follows a test's first failure has never run against code that has the key. For C7 I put the state the
contract asks by hand, and the rest of each test then held: the landing, the refused rename, the notice, the move.

## 3. The contract's answers, and the tests that follow them

The designer settled the ten gaps (`site-links-answers.md`). Added or changed: an edited page under `--changed` (three cases);
the stated id asked from outside the site, in both orders; `remove links.sites[<i>]`; the `"site"` object of `--json`, its
`null`, and `--debt` refused over a landed configuration that lists the file; the question where it is not listed; an untracked
folder, whose debt is not computed.

## 4. The older tests that C7 makes false

Each is amended only as its sentence asks, its name kept so that it can be compared with main's. No other older test changed.

| Test | Why |
|---|---|
| `test_ac172_init_drafts_check_links_false_over_existing_documents_only` | no key, no `links not judged`; the file is debt |
| `test_ac172_detect_proposes_check_links_for_a_declaration_in_flight` | `detect` writes neither key |
| `test_ac248_an_inline_registry_in_flight_is_refused_its_check_links` | nothing to write, so no layout to refuse |
| `test_ac248_a_dotted_registry_in_flight_gets_check_links_as_a_dotted_key` | nothing to write, so every byte stays |
| `test_a_flag_on_a_registry_declared_in_dotted_keys_is_a_dotted_key_after_its_last_one` | the same |
| `test_ac20_init_drafts_a_registry_for_every_recognised_folder` | no key, the headline, `"check_links"` always `true` |
| `test_ac465_init_drafts_the_records_at_the_root_where_they_stand` | the root gets no key; the headline |
| `test_ac465_setup_declare_dot_writes_the_root_s_table` | the root gets no key |
| `test_ac299_numbered_records_at_the_root_are_drafted_where_they_stand` | the headline |
| `test_ac318_a_document_linking_to_a_missing_file_makes_the_declaration_write_check_links_false` | the folder is asked about: `--debt`, and the file listed |
| `test_a_declaration_with_no_configuration_writes_check_links_by_the_same_rule` | the same |
| `test_a_declaration_over_a_folder_holding_an_untracked_markdown_file_judges_its_links` | the debt is not computed, so nothing is written |
| `test_ac395_a_declaration_drops_each_debt_entry_it_pays_in_either_order` | a declaration hides no link: the second pays by `--history` |
| `test_ac395_a_declaration_judges_its_debt_with_the_reused_table_it_writes` | the entry stays, since its link is still judged |
| `test_ac342_the_plan_prints_the_configuration_diff_then_no_file_to_move` | `registry move` writes the path alone |
| `test_ac342_the_move_prints_the_same_diff_then_what_it_staged` | the same |
| `test_check_links_is_written_only_for_an_empty_registry_moved_onto_markdown` | the same |
| `test_the_move_onto_a_folder_holding_only_untracked_markdown_files_judges_their_links` | the same |
| `test_ac345_an_empty_registry_moves_onto_its_documents_and_lands_in_one_commit` | the dead link stays judged, so the Default branch lists it |
| `test_ac345_once_landed_adopt_numbers_the_documents_and_check_judges_no_link` | the same |

**The `--history` of the 13th.** The answers file asks for a second answer `--history` or `--exclude`. Alone it is refused,
`E-CLI-USAGE`: a file already listed is asked about no more, and an answer that no question needs is an error. So the fixture
gains one citation of the second prefix, which makes the declaration ask about that folder.

**Run**, `-n 1`, the tests added, changed or amended, and the others of their site files:

- On the unchanged code: 93 failed, 8 passed. The 20 of the table are red; the 8 are guards and no-link cases.
- Over a scratch copy whose one writer of `check_links` writes nothing, C7's tests and the older ones it concerns: 54 passed,
  3 failed, the three of `setup detect`, for want of its `debt:` line. So C7's other tests can be met. Nothing of the site's
  key has been run against code that has it.
