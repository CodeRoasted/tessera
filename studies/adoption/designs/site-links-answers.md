# Answers to the review of `site-links`

Every point is settled: 21 as the review asks, R8 in another way. Nothing was refused outright. The criteria go from 8
to 11. Sections are those of `site-links-contract.md`; "design" is `site-links.md`. No prototype was run for these
repairs.

| # | Answer | Where |
|---|---|---|
| B1 | Dropped. `check` judges a site address and no reader follows it, so `RUL-200` points 3 and 5 stand; only point 1 changes | 2.2, C11, design 8 |
| B2 | One commit passes: a change of `links.sites` and `citations.debt` alone is judged by its own two lists, as an outcome-only change is. It works both ways, so a site can be given up. The `held:` line names the two steps, which also work before the first landing | 2.1, 2.5, C9 |
| B3 | `registry move` writes neither the key nor a list. No `next:` names the list, since `ADR-26`, section 2.25.7, says that none offers debt | 2.4, C7 |
| B4 | Under `--changed`, a link is judged when a changed path is any name its site address tries, the lower-case ones too | 2.2, C10 |
| R1 | A folder under another is refused, `E-CONFIG-SEMANTIC` | 2.1, C4 |
| R2 | An empty path is the file itself | 2.2, C3 |
| R3 | The grammar is stated, with spaces; `{ #caps }` is in the fixture | 2.2, C3 |
| R4 | The doors are the answer `links`, `tessr init --links` and a declaration; the place is after `debt:`, before `next:`. `sites` is valid beside `alone` | 2.1, 2.5, C4, C8 |
| R5 | `setup detect` prints the files and lists none. `RUL-168` stands | 2.4, C7 |
| R6 | Said in Consequences, with a criterion line | 4, C7 |
| R7 | The order is path, site address, then patterns, on the path alone. The `next:` names the page's file under the root | 2.2, C1 |
| R8 | **Settled otherwise.** The `next:` offers two ways, the anchor or a heading, so it does not name exactly one rewrite. The sentences of `ADR-8` and `UC-3` stay true and need no change | 2.3, C6 |
| R9 | The act prints one `stays:` line per link, to correct before the commit. A rewrite was not chosen: no trial has such a link. `ADR-8`'s promise on the move's commit is in the list to change | 2.2, C11, design 8 |
| R10 | An absent folder is valid; the order is add, move, remove | 2.1, C4 |
| R11 | The whole message is given | 2.2, C1 |
| R12 | The repository root is one, written `.`. The script now tries it: on the six projects that have such links, the folders and counts are the same | 2.5, C8 |
| R13 | The list is completed, and `AC-342` and `AC-345` are among those that change | design 8 |
| R14 | Both halves are said | 4, design 4 |
| R15 | Corrected. The search is `GetPage`; whether it ignores case was not run | design 4 |
| R16 | "Equal recorded answers" | C5 |
| R17 | "Site address" is defined at first use, and the arm is called the links arm. The labels stay until the mint | 2.2 |
| R18 | One sentence | 2.1 |

**Section 4 of the review**, the forms that pass and are dead: the relative link read one folder too deep, the page the
generator does not make and `.md` on a site of `.html` are now in Consequences and in the design, section 4.

**`first-minute`.** The root is named by the `held:` line and never asked. A plain no judges no link, so it names
none. Its offer of `links` says that a link that starts with `/` is judged as a path of the repository: once this key
lands, that sentence needs `or of the folder links.sites names`. That text is `first-minute`'s to change, with its
criterion on the two ways.

**Two costs of these answers.** The site change is a second exception to "a branch never grants itself leniency": for
the owner to see, though it has the bounds of the first. A site folder renamed to a folder inside itself cannot follow
the three commits, since neither may hold the other. It takes one site change that lists the files as debt.

# Answers to the tester, on `site-links-tests.md`

All ten points are settled in the contract; no test was touched. The criteria stay 11.

| # | Settled | Where |
|---|---|---|
| 1 | An edited page counts, as an added or a deleted one: under `--changed` a link is judged when a path the change adds, deletes or edits is a name its site address tries | 2.2, C10 |
| 2 | A stated id is read for a link written under the root, to a page under the same root, landed as a path or as a site address. From outside the root it is no anchor. All 13 counted links are inside | 2.2, C3 |
| 3 | The home page is listed as debt there, so no folder is asked about and `--debt` is refused. Run here, a file not listed is still asked about, landed or not. `<m>` counts the refused links of the whole tree, debt included | 2.4, 2.5, C8 |
| 4 | `1 of 2`, with the reason | C8 |
| 5 | `"site": {"folder", "land", "refused"}`, or `null` | 2.5, C8 |
| 6 | After the `debt:` lines where there are any, before the `next:` | 2.5 |
| 7 | Before the `next:` where there is one; `registry move` has none | 2.2, C11 |
| 8 | At the root, `setup declare .` alone | C7 |
| 9 | The check, and not the hook | C4; C7 says the check already |
| 10 | `remove links.sites[<i>]` for the three `E-CONFIG-SEMANTIC` | 2.1, C4 |

## Tests to add or change

| File | What |
|---|---|
| `tests/citations/test_check_sites_changed.py` | **Add** three cases to the table: `guide/_index.md` edited, `Overview` to `Summary`, `ANCHOR` on `/guide/#overview`; `{#caps}` removed from `guide/Start.md`, `ANCHOR` on `/guide/start/#caps`, a link to add to that case alone; a paragraph of `guide/_index.md` edited, no finding |
| `tests/citations/test_links_sites.py` | **Add**, from the root `README.md` with the key: `site/content/guide/Start.md#caps` is `E-LINK-ANCHOR`, `#first-run` on the same path is none. From inside, `guide/Start.md#caps` stays accepted, in both orders of judging, since the two readers share one page's cached anchors |
| `tests/config/test_config_sites.py` | **Change** the presence of a `next:` into `remove links.sites[1]`, for the three `E-CONFIG-SEMANTIC` |
| `tests/doors/test_cli_sites_held.py` | **Change** the search for an object into `answer["site"] == {"folder": SITE, "land": 2, "refused": 3}`; **add** `null` where there is no line, and `E-CLI-USAGE` for `--debt site/content` over the landed configuration |
| `tests/doors/test_cli_dead_links.py` | **Add** the declaration over a landed configuration that does not list the file: `E-DECLARE-ASK` with no terminal, then `--debt docs/adr` lists it. **Add** a folder of untracked documents beside a landed configuration: `debt: not computed`, no key, no entry |

## The older tests that C7 makes false

Run in a scratch copy of the build whose one writer of `check_links` writes nothing (`_links_rule` returns its text): the
tests of the nine files below that a dead link or the key concerns, chosen by name, most of `AC-299` left out. 20 fail.
The other files that name the key write it by hand, and stay true by reading. The stub has neither the lines nor the
reading of this piece, and the rest of the suite was not run, so other tests may still fall.

| File | Tests | The sentence that makes them false |
|---|---|---|
| `tests/config/test_detect_links.py` | `test_ac172_init_drafts_check_links_false_over_existing_documents_only` | 2.4: "No command writes `check_links = false`", and "A folder's headline no longer ends `links not judged`" |
| the same | `test_ac172_detect_proposes_check_links_for_a_declaration_in_flight` | 2.4: `setup detect` "writes none of them" |
| `tests/config/test_detect_statements.py` | `test_ac248_an_inline_registry_in_flight_is_refused_its_check_links`, `test_ac248_a_dotted_registry_in_flight_gets_check_links_as_a_dotted_key` | the same: `detect` has nothing to write, so there is no layout to refuse |
| `tests/migrations/test_move_declarations.py` | `test_a_flag_on_a_registry_declared_in_dotted_keys_is_a_dotted_key_after_its_last_one` | the same |
| `tests/registries/test_adoption.py` | `test_ac20_init_drafts_a_registry_for_every_recognised_folder` | 2.4: "No command writes", the headline, and "`"check_links"` of a drafted proposal in `--json` is always `true`" |
| `tests/registries/test_adoption_root_registry.py` | `test_ac465_init_drafts_the_records_at_the_root_where_they_stand`, `test_ac465_setup_declare_dot_writes_the_root_s_table` | 2.4: "No command writes"; the root no longer gets the key whatever its links |
| `tests/doors/test_cli_init.py` | `test_ac299_numbered_records_at_the_root_are_drafted_where_they_stand` | 2.4: the headline |
| `tests/doors/test_cli_declare.py` | `test_ac318_a_document_linking_to_a_missing_file_makes_the_declaration_write_check_links_false`, `test_a_declaration_with_no_configuration_writes_check_links_by_the_same_rule` | 2.4: `setup declare` "ask about the folder of a file that holds a refused link": each now needs `--debt docs/specs`, and the file is listed |
| the same | `test_a_declaration_over_a_folder_holding_an_untracked_markdown_file_judges_its_links[dead-link]` | 2.4: "Where the debt is not computed … no file is listed" |
| `tests/doors/test_cli_declare_debt.py` | `test_ac395_a_declaration_drops_each_debt_entry_it_pays_in_either_order` | 2.4: "its entry stays, since its link is still judged". The second declaration pays nothing. To keep what the test proves, its second answer must be a `--history` or an `--exclude` |
| the same | `test_ac395_a_declaration_judges_its_debt_with_the_reused_table_it_writes` | the same: `debt_dropped` is empty, and the entry and the commit that passes remain to assert |
| `tests/migrations/test_move_redeclare.py` | `test_ac342_the_plan_prints_the_configuration_diff_then_no_file_to_move[dead-link]`, `test_ac342_the_move_prints_the_same_diff_then_what_it_staged[dead-link]`, `test_check_links_is_written_only_for_an_empty_registry_moved_onto_markdown`, `test_the_move_onto_a_folder_holding_only_untracked_markdown_files_judges_their_links[dead-link]` | 2.4: `registry move` "writes no list", and "No command writes" the key |
| the same | `test_ac345_an_empty_registry_moves_onto_its_documents_and_lands_in_one_commit`, `test_ac345_once_landed_adopt_numbers_the_documents_and_check_judges_no_link` | the same: the dead link stays judged. Their fixture must list `technical_docs/adr/001-a.md` as debt on the Default branch, or lose the link |

`test_a_second_move_adds_to_a_redeclaration_in_flight` names the key and stays true: there the owner wrote it.
