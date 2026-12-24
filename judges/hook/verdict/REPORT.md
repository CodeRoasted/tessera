# Verdict on piece 4 (epic/check--hook-build 3bf29fd2): REFUSED

## A. Findings whose words, place or number move with an edit in another file (read from the source; R = run)
What identifies them all: code, path of the finding, and the subject. For a Citation: its line, column and address as written; for an Entry its id; for a name the name; for a list item its (code, path, address); for a moves line its text.

| Code | What moves | Source | Shown |
|---|---|---|---|
| E-NAME-DUPLICATE | line of the other row; which row it names; which row is refused (rows are read in file order) | names.py 580-602, held_by 905 | R hand1 dupline |
| E-ENTRY-UNREGISTERED | tail "adopting it gives it a number…", from `next:`, from the unbound Entries and other candidates; tail "above the view", from the counter | check.py adoption_said, finding 2920-2945 | R staged_stated |
| E-SHAPE-COUNT | location: first member past the cap in path order; the count | check.py count_error 3433 | R renamed_count |
| E-CITE-STALE | the address reached; "your change moves" / "commit x moved"; ", and X is retired/removed" (withheld_rewrites) | identity.py 2345-2372, check.py 3719 | R target_moves |
| E-CITE-IDENTITY, -DROPPED | code itself (STALE <-> IDENTITY <-> DROPPED), title and address at the break, step name | identity.py 2385 | R green_to_red |
| E-CITE-RELEASED | turns to E-CITE-STALE or -DROPPED through the target of a `released` line | released.py 148-190 | R test_v6.py |
| E-CITE-SECTION | where the cited form is refused (path:line:col, code); tail "did not where the line was written" | check.py RefusedForm 2700, _section_error | read |
| E-CITE-PADDED | tail "and X was removed / is retired" | check.py padded_error 3540 | read |
| E-CITE-FROM | the citer named: Entry id, preamble or path, by what the file is bound to | check.py from_error 3787 | read; presence R place |
| E-CITE-REMOVED | "in the staged tree, not yet committed" / "by commit x" | entries.py 1181 | read |
| E-CITE-PENDING, -UNKNOWN | the fetched head, the landing (Ledger view, not the tree) | resolution.py 429, check.py 4582 | read |
| E-CITE-NAME-RETIRED | the chain of successors with title and state | check.py name_verdicts 4680 | read |
| E-LINK-TARGET | "which the tree's .gitignore excludes" | links.py 120 | R gitignore |
| E-MOVES-LINE (`relink`) | the reason "REC-3 is bound at …" / "this tree holds no …" | check.py 4065 | R in fuzz 12 (with a path change) |
| E-ENTRY-UNBOUND | the prefix in the id (a configuration change), the tree's name | entries.py 1243-1272 | R in fuzz 21 |
| E-IGNORE-STALE, E-MOVES-DRAFTING | the count matched; the number of drafts | ignore.py 215, check.py 5856 | R |
Stable: E-FORM-NAME, -PORTABLE (others in `found`), -LABEL, -ANCHOR, E-CHECK-CONFLICT, E-SHAPE-FIELD/-SECTION/-LINES/-BYTES, E-IGNORE-UNUSED/-REASON, E-CITE-WIDTH, -SCOPE, E-LINK-ANCHOR, E-DEBT-STALE, E-NAME-UNBOUND, E-ENTRY-NAME.

## B. What a verdict in an unchanged file reads outside it, and who covers it when no path under .tessera/ changes
| Input | Verdict | Covered |
|---|---|---|
| node named, its Entry's state, its Draft | C4 | yes (changed_nodes) |
| node the lineage reached | STALE/IDENTITY/DROPPED | no; matters for a file a list names (1) |
| node at the target of a `released` line | RELEASED/STALE | no (4) |
| target of a `section` line in another Entry | none: the line decides (_paired) | not needed |
| what the citing file itself is bound to | E-CITE-FROM, E-CITE-REMOVED, all of C6 | no (5) |
| rows of names, both trees | name citations, directives | yes (redeclared, named_before) |
| link target, its anchors and lines, its directory | C5 | yes |
| .gitignore | words of E-LINK-TARGET | no, exempted |
| other candidates and unbound Entries | C2, C3 | yes, whole tree; words move (6) |
| form, storage, counts, moves lines, lists | all | yes: full check when .tessera/ changes |
| which list accepts what | the two staleness findings | wrong base (3) |
| whether the base can be judged at all | all of C4 to C6 | no (8) |
| successor chain | words of E-CITE-NAME-RETIRED | no, words alone |
| Ledger view, Default branch, foreign store | all | same in both trees |

## C. Search
fuzz.py, seeds 11 12 21 41 51 52: 133+113+171+179+192+217 = 1005 commits, 342 of them touching .tessera/, merges with MERGE_HEAD, drafts, Local and one remote world. Unexplained: none. Explained: 3 (39 findings), 2 (2 findings), 8 (seed 21, commits 133 and 135).
SRC=<worktree>/src /home/user/lab/slot part python3 fuzz.py <seed> 400   (seed 50 and above keep HEAD near green)
## D. Faults: faults.py (ten test files), faults2.py (the files named in MAP)
0 exit 2 may be old -> FAILED tests/citations/test_check_changed_scope.py::test_ac74_a_citation_whose_entry_state_history_withholds_keeps_that_finding_under_changed
1 a location-less finding may be old -> FAILED tests/citations/test_check_changed_scope.py::test_ac294_a_finding_located_nowhere_is_kept_and_an_old_one_of_an_unchanged_file_is_not
2 message not compared -> FAILED tests/citations/test_check_changed_before.py::test_ac74_a_field_added_is_refused_with_its_own_findings_alone
3 reworded message compared -> FAILED tests/migrations/test_move_redeclare.py::test_ac345_a_candidate_the_change_excludes_ends_the_route_at_the_commit
4 bump keeps old shapes -> FAILED tests/citations/test_check_changed_bump.py::test_ac74_a_bump_is_refused_with_an_old_entry_that_grew_past_its_cap[baseline-declared]
5 lists of the base's own -> NOT CAUGHT 29 passed in 90.00s (0:01:29)
6 removed entries forgotten -> FAILED tests/citations/test_check_changed_caused.py::test_ac74_an_acceptance_removed_beside_another_file_is_refused_with_the_finding[debt]
7 lowered count forgotten -> FAILED tests/citations/test_check_changed_caused.py::test_ac74_an_ignore_count_lowered_is_refused
8 base judged under its own name -> FAILED tests/citations/test_check_changed_before.py::test_ac74_each_other_old_finding_is_left_out_of_a_commit_that_edits_another_file[unbound]
9 fetch state not carried -> NOT CAUGHT 20 passed in 33.89s
10 base's branch its own -> FAILED tests/citations/test_check_changed_caused.py::test_ac74_a_draft_or_a_section_of_it_removed_is_refused_at_the_citing_file[the-draft]
11 incomplete base trusted -> NOT CAUGHT 24 passed in 43.82s
12 stale item judged in its list's file -> FAILED tests/citations/test_check_changed_cost.py::test_ac74_a_base_asked_for_a_stale_item_is_judged_at_the_file_it_names
13 .tessera/ judged from what it touches -> FAILED tests/citations/test_check_changed_before.py::test_ac74_ac122_a_stale_item_is_refused_in_a_commit_that_edits_the_list_and_leaves_it
14 directives of unchanged files -> FAILED tests/citations/test_check_changed_caused.py::test_ac74_a_name_removed_leaves_a_directive_that_takes_nothing_out
15 a removed name not looked for -> NOT CAUGHT 145 passed in 278.36s (0:04:38)
16 landing on the tree alone -> FAILED tests/citations/test_check_changed_caused.py::test_ac74_ac392_a_debt_entry_whose_finding_the_change_clears_is_refused[by-the-file-it-links-to]
17 drafts not compared -> FAILED tests/citations/test_check_changed_caused.py::test_ac74_a_draft_or_a_section_of_it_removed_is_refused_at_the_citing_file[the-draft]
18 moved entry not compared -> NOT CAUGHT 42 passed in 74.38s (0:01:14)
19 retitled not turned -> NOT CAUGHT 29 passed in 55.88s
20 refused form not whole -> NOT CAUGHT 145 passed in 347.54s (0:05:47)
21 place taken by another file ignored -> FAILED tests/migrations/test_move_redeclare_wider.py::test_ac345_a_path_that_gives_the_place_of_an_entry_to_another_file_renames_the_entry_first
22 pattern not escaped -> FAILED tests/migrations/test_move_redeclare_wider.py::test_ac345_a_pattern_escapes_the_wildmatch_characters_of_a_file_name
23 every candidate of an ungranted ledger -> FAILED tests/migrations/test_move_redeclare_wider.py::test_ac345_an_empty_registry_names_the_one_file_its_template_does_not_number
24 released reader not used for the base -> FAILED tests/citations/test_check_changed_bump.py::test_ac74_a_bump_from_a_released_schema_leaves_an_old_finding_out[baseline-declared]
25 a carried declaration's lists forgotten -> NOT CAUGHT 18 passed in 31.20s
26 debt growth judges all -> NOT CAUGHT 7 passed in 7.32s
28 editor judges whole -> NOT CAUGHT 13 passed in 22.34s
## E. Cost
debt: warm: main median 0.99 s [0.44-1.55] exit [0]; new median 1.08 s [0.57-1.59] exit [0]; n 2
debt: readme: main median 0.55 s [0.45-0.61] exit [0]; new median 0.45 s [0.41-0.80] exit [0]; n 5
debt: text of the cited section: main median 0.62 s [0.58-2.53] exit [0]; new median 0.77 s [0.60-2.41] exit [0]; n 5
debt: one debt file: main median 0.89 s [0.71-1.02] exit [0]; new median 0.82 s [0.69-0.86] exit [0]; n 5
debt: a section added: main median 0.54 s [0.39-4.55] exit [0]; new median 0.46 s [0.42-5.34] exit [0]; n 5
debt: cited section retitled: main median 0.76 s [0.76-0.84] exit [0]; new median 1.20 s [1.17-1.28] exit [0]; n 3
debt: a key: main median 1.26 s [1.19-1.31] exit [0]; new median 1.06 s [0.83-1.11] exit [0]; n 3
old50: warm: main median 1.08 s [0.53-1.64] exit [0]; new median 1.13 s [0.36-1.90] exit [0]; n 2
old50: 50 entries, readme, no old finding: main median 0.35 s [0.32-0.61] exit [0]; new median 0.42 s [0.36-0.56] exit [0]; n 7
old50: 50 entries, readme, one old E-ENTRY-UNBOUND: main median 0.55 s [0.50-0.66] exit [0]; new median 0.60 s [0.48-0.68] exit [0]; n 7
old50: 50 entries, one entry edited, old finding: main median 0.57 s [0.50-1.11] exit [0]; new median 0.71 s [0.56-0.93] exit [0]; n 7
old50: 50 entries, merge commit, old finding: main median 0.66 s [0.44-0.71] exit [0]; new median 0.65 s [0.47-0.78] exit [0]; n 5
old800: warm: main median 1.92 s [0.66-3.17] exit [0]; new median 1.78 s [0.72-2.85] exit [0]; n 2
old800: 800 entries, readme, no old finding: main median 0.57 s [0.50-0.63] exit [0]; new median 0.63 s [0.52-0.76] exit [0]; n 5
old800: 800 entries, readme, one old E-ENTRY-UNBOUND: main median 0.66 s [0.65-0.72] exit [0]; new median 0.99 s [0.87-1.23] exit [0]; n 5
old800: 800 entries, one entry edited, old finding: main median 0.86 s [0.65-0.99] exit [0]; new median 1.29 s [1.03-1.58] exit [0]; n 5
old800: 800 entries, merge commit, old finding: main median 0.69 s [0.61-0.83] exit [0]; new median 1.01 s [0.91-1.10] exit [0]; n 5
this: warm: main median 1.04 s [0.87-1.11] exit [0]; new median 0.89 s [0.86-1.42] exit [0]; n 3
this: readme: main median 0.96 s [0.75-1.34] exit [0]; new median 1.07 s [0.87-1.30] exit [0]; n 5
this: an ADR's last section: main median 1.35 s [1.11-1.44] exit [0]; new median 1.28 s [1.10-1.45] exit [0]; n 5
this: a code file: main median 1.00 s [0.90-1.14] exit [0]; new median 0.99 s [0.86-1.02] exit [0]; n 5
this: merge commit: main median 0.99 s [0.86-1.10] exit [0]; new median 0.90 s [0.81-1.05] exit [0]; n 5
this: readme over an old E-CITE-UNKNOWN: main median 1.05 s [0.84-1.32] exit [0]; new median 0.96 s [0.87-1.25] exit [0]; n 5
this: readme over an old E-ENTRY-UNBOUND and dead links: main median 1.04 s [0.86-1.29] exit [0]; new median 1.77 s [1.49-2.01] exit [0]; n 5
this: a key: main median 0.71 s [0.70-0.77] exit [0]; new median 6.76 s [6.61-13.59] exit [0]; n 3
