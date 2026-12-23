# Faults to plant when the code comes

Each fault is a behaviour the contract forbids, written without reading the product. Plant one at a time in a throwaway
copy of the branch, never in the branch. Then run the trial named and expect it to end `broken` under the rule named:

```
python trials/uniqueness/run.py --src <copy>/src --replay cases:<name>
```

A fault its trial does not find is a hole of this search: say so before you trust a `held`. The rules are those of
`truth.RULES`. A fault marked `--plant` needs no edit: the harness puts it under any build, through its git, with
`run.py --src <src> --plant <name>`.

## R0: compare-and-swap, proved by the read-back

| Fault | Trial that must break |
|---|---|
| `--plant force`: every push of a Ledger is forced | `cases:forced_past`, weaves of kind `plain` |
| `--plant deaf`: a push that lost is read back as won | `cases:two_at_once`, weaves of kind `plain` |
| A head that descends from the commit built is judged a loss, and its numbers are reported lost, then retried under the same title | weaves of kind `plain` (a gap, which no rule forbids: expect no break; it shows as more numbers in the Ledger than reported) |
| A Ledger published from Local mode is published again, from the old local head, once the remote's ref is deleted | `cases:published_then_deleted`, under R1 |
| With several ledgers in one push, the exit status decides for all | `cases:several_ledgers`, weaves with git faults |

## R1: a person's word

| Fault | Trial that must break |
|---|---|
| A mint starts a missing Ledger when the clone holds no mark | `cases:first_ledger_silent`, `cases:deleted_fresh_clone`, `cases:mirror_of_branches` |
| `tessr init --defaults` starts it, since it "asks nothing" | `cases:first_ledger_silent` |
| The refusal of an absent ref names a push again, or a reset's plan does | `cases:put_back_from_behind`, `cases:reset_from_behind` |
| A deleted Ledger's reset with no `--floor` is applied from a clone that is behind | `cases:reset_from_behind` |
| The clone's Local mode ref is put back with no question | `cases:local_ref_deleted` |
| A validation creates the missing Ledger with no terminal | `cases:validation_starts` |
| A shallow clone starts a Ledger with `--new-ledger` or on `y` | `cases:shallow_and_deleted` |
| One missing Ledger refuses a mint in another Registry | `cases:one_registry_waits`, under W |

## R2: numbers that landed above the counter

| Fault | Trial that must break |
|---|---|
| The greatest landed number itself is let through for a plain mint (`<` for `<=`) | `cases:rewound_by_one`, `cases:pushes_first` |
| The Default branch is read where the clone left it, not fetched with the ledgers; `--plant blind-main` | `cases:idle_clone` |
| The comparison is made before the push alone, never on the read-back | `cases:between_fetch_and_push`, `cases:pushes_first` |
| The comparison on the read-back is made for a mint and not for an adoption | `cases:by_hand_between` |
| An adoption of the landed number passes in another file than the one that landed | `cases:rewound_adoptions` |
| A validation is not compared | `cases:rewound_validation` |
| A number that landed and was removed is not read from the history | `cases:landed_then_removed`, `cases:by_hand_removed` |
| The checkout or the local `origin/main` is read in place of the remote's Default branch, and refuses | `cases:nobody_else_refused` |

## R3: the greatest counter on record

| Fault | Trial that must break |
|---|---|
| A grant counts from the Ledger's counter alone | `cases:purge_undone`, `cases:reset_below_floor`, `cases:purged_while_rewound` |
| A Ledger rewound to 2, purged with a floor at 3, or cleared with a witness at 3, then pushed back by hand, gives `DEC-3` again | `cases:purged_while_rewound`, `cases:cleared_while_rewound` |
| The floor is read, the clear's witness is not | `cases:reset_below_cleared` |
| A mint reads them, an adoption with no number or a validation does not | `cases:reset_below_floor`, `cases:reset_below_cleared` |
| `--plant blind-record`: the floors and the witness are never fetched | `cases:purge_then_new_ledger`, `cases:clear_then_reinstall` |
| A number under `reused` is given by the counter | `cases:by_hand_removed` |

## R4: a place holds one Entry

| Fault | Trial that must break |
|---|---|
| The key is compared with the clone's own file alone | `cases:one_key_two_titles` |
| The place is compared at the first attempt, not again after a lost race | `cases:one_key_at_once`, weaves of kind `place` |
| A retired or removed row frees its key | `cases:removed_row_comes_back` |
| Paths and keys are compared byte for byte, not under case folding and NFC | `cases:two_rows_one_commit` |
| A path an Entry was moved to is free | `cases:path_moved_onto` |
| An adoption, or a validation, of a held key is granted | `cases:row_of_a_held_key`, `cases:draft_of_a_held_key` |

## R5: a `map` line is a draft's by its title or its place

| Fault | Trial that must break |
|---|---|
| The `map` is read by the id alone | `cases:same_clone_part`, `cases:sequence_lost`, `cases:clone_from_a_backup` |
| Only the present title is compared, not the earlier ones | `cases:retitled_then_validated` |
| The history of every branch merged in is searched for the title | `cases:landed_history_is_not_the_drafts` |
| The place of a drafted adoption is compared where it stands, not at the line's earlier path | `cases:drafted_file_moved` |
| A committed draft whose place another clone took is read as that clone's Entry once it moved | `cases:draft_place_taken` |
| A Citation of an id with two numbers is rewritten to the first | `cases:stale_citation_of_two` |

## R6: the newest head this clone saw

| Fault | Trial that must break |
|---|---|
| `--plant forget-mark`: the clone keeps no mark | `cases:rewound_and_seen`, `cases:killed_before_the_mark` |
| The mark is written after the answer | `cases:killed_before_the_mark` |
| A read answers from the view when it holds no head, or another history | `cases:reads_after_a_loss` |

## K and W: nothing in use deleted, and a way out

| Fault | Trial that must break |
|---|---|
| A validation killed between the final file and the draft's deletion is refused for ever | `cases:validation_killed_late`, `kill:validate.*` |
| The check tells the user to relink a number another clone was given to a file numbered by hand | `cases:pending_number_given_away` |
| A Citation, a file or a row is dropped by a validation, a sync or a purge | any trial (the texts of the tree are compared around every command) |
| `E-ALLOC-LANDED` names a claim that is refused in its turn | `cases:by_hand_claimed`, `cases:mistake_taken_out` |
