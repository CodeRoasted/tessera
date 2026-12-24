"""The faults to plant for piece 2, each a clause of the contract broken, in words; with the tests that should see it and
the kinds of failure the generator should print (gen.py --only). `plant.py` runs one."""
H, F, L, D, R, S, C = ("tests/citations/test_check_old_held.py", "tests/citations/test_check_old_found.py",
                       "tests/citations/test_check_old_ledgers.py", "tests/registries/test_drafted_caps.py",
                       "tests/citations/test_check_old_rows.py", "tests/citations/test_check_own_text_ratchet.py",
                       "tests/citations/test_check_old_drawn.py")
FAULTS = {
    "unchanged-dropped": ("What the baseline held is no longer let pass as it was: an unchanged text is judged as its Entry is, "
                          "old by the caps, new by the whole shape.", [H, F], "a"),
    "unchanged-bytes": ("Unchanged is compared byte for byte: a change of line endings, or blank lines at the end, is an edit.",
                        [H], "a"),
    "unchanged-same-place": ("Unchanged is asked of the document at the same place in the baseline alone, not of each one there.",
                             [H, R], "a"),
    "unchanged-entries-only": ("Unchanged is asked of the baseline's Entries alone, not of a document that had no number.",
                               [H], "a"),
    "number-skipped": ("The document whose name or row states the number is not asked first.", [H, F, R], "old-as-new,b,room"),
    "number-of-two": ("When two names state one number, the first in path order answers instead of neither.", [F], ""),
    "newest-first": ("The records are read from the newest to the oldest.", [F, L, C], "b,old-as-new,room"),
    "head-only": ("Only the record of the Ledger's head is asked, not the older ones.", [F, L], "old-as-new,b,room"),
    "place-before-text": ("For each record the place is asked before the text.", [F], "b,old-as-new,room"),
    "records-by-kind": ("Every record's text is asked before any record's place, in place of record by record.", [F, C], "b,room"),
    "place-of-another": ("A place that another Entry's record names too is not asked: another's record takes room away.",
                         [H, F, C], "old-as-new,room"),
    "storage-of-today": ("The baseline is read where the judged tree's configuration places the Registry, not where B's does.",
                         [F, "tests/citations/test_check_shape_ratchet_storage.py"], "a,old-as-new"),
    "draft-new": ("A drafted adoption is judged as a new document, whatever the baseline held.", [H, F, D], "old-as-new"),
    "draft-by-place-only": ("A draft is found by its place alone, never by its text or the number its name states.", [H, D],
                            "old-as-new,room"),
    "one-parent": ("At a reset of the Ledger only the first parent is read.", [L], ""),
    "date-order": ("The Ledger's commits are ordered by date, or as git lists them, not by distance then id.", [L], ""),
    "own-texts-elsewhere": ("section_max_bytes excuses the texts of the document at the same path in B, not of the Entry's own.",
                            [S, F, "tests/citations/test_check_own_text_moved.py"], "old-as-new,b"),
    "size-now": ("The room is the size in the Default branch's last commit, not in the baseline.",
                 [H, "tests/citations/test_check_shape_ratchet.py"], "b,room"),
    "room-of-any": ("An Entry not found in the baseline takes the room of the largest document there.", [H, F], "b"),
    "caps-off-when-moved": ("An Entry whose place is not the one of its grant is judged by no cap.", [H, F], "b"),
    "shallow-gives-up": ("In a shallow clone, an Entry not found by its number is new: its records are not read.", [L], "c"),
    "index-remembers": ("The answer of who is old is kept in the Derived index by path, not by the texts and commits it was "
                        "computed from: a clone that has judged before answers otherwise than a fresh one.", [L], "c,old-as-new,b"),
    "held-name-no-line": ("`tessr sync` writes no relink line for a move onto a name the Default branch still holds, and no "
                          "notice says so.", ["tests/registries/test_entries_relink.py"], "d"),
    "status-silent": ("`tessr status` does not count an Entry that passes only because its text is unchanged.", [H], ""),
}
