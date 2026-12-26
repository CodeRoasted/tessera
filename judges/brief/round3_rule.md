# Third judge of the rule (a0086ae1): refused for the contract. Files: ../j3-rule/x/tests/citations/test_j3_*.py, two.txt
0 wrong and 0 lost of 9,058 rewrites against the contract; folder comparison = `diff-tree -r` in 3,972 repositories.
Decisions of the lead:
A. CLOSE. `relink` lines are read from EVERY version of `.tessera/moves` in the history, not the tip's alone: a relink reverted
   (`git revert`, `-m 1`), or its line deleted by hand as `check`'s and `relink`'s `next:` say, still names the path (and Row key).
   Cases 1, 2, 3, 7, 10 of test_j3_two.py write a wrong rewrite today. `section` and `confirm` lines stay the tip's: they are what
   the Scope says now. A version of the Moves file that does not parse: its readable lines count, and the unreadable make the
   history not read whole unless the product already reads such a file leniently: follow what the product does and say so.
B. STATE as a limit (2.6.4): a move that changed line endings or link destinations alone and that no Ledger recorded is not followed:
   no citation of a section that stood there was ever verified (priv answers E-CITE-PENDING until pub syncs).
C. STATE as a limit (2.6.4): `tessr setup clear` ends the record of the earlier paths.
Missing tests: F6 a label naming another Entry (`{id}.{label}`, `ADR-7.2` in ADR-1); F7 two anchors on a heading; F9 a default Address
equal to a label's (`unlabelled = "default"`); F14 a folder written `docs//old` in an earlier configuration; F1 a folder list that does not
parse. F6 and F7: first two cases of test_j3_labels.py as they are.
Beside the epic: `tessr init` after a clear ended in E-ENGINE-INTERNAL twice (red.txt, red2.txt).
