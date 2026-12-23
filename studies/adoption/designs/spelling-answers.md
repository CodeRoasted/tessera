# Spelling: answers to the review

Each point of `spelling-review.md` (`783e68ca`). "Record" is `ADR-draft-f705a4-1`. "Run" means run on 2026-12-23 with
this commit's `src/tessr`, in a throwaway repository; everything else is read.

**The outcome.** All fifteen are accepted. They change the advice: the piece ends with the ruled forms, and the dash is
the owner's option, not advised.

| # | Answer | Where |
|---|---|---|
| 1 | **Accepted: the promise.** Run: a witness with the lines `ADR 3` and `MASTG-BEST 6` is no witness. New form: `counters` keeps one-part prefixes, `counters-dashed` holds the others. Run: today's reader then still reads `ADR 3`. Run too: its next clear drops the second file, so the new reader looks back through the witness's history. An unreadable witness is refused. **One case stays open**, below | Design, first lines and 5; record 2; `AC-draft-f705a4-9`, new |
| 2 | **Accepted: the sentence was false.** The change is now a schema bump. The record says that the bump protects only while a configuration exists, so it is not what guards the refs | Record 2 |
| 3 | **Accepted.** A heading's prefix field reads the Registry's own prefix, its former ones, the other declared ones, then any of one part, as today. An undeclared dash is never read there | Record 2; `AC-draft-f705a4-7` |
| 4 | **Accepted.** A name states a prefix with a dash in capitals alone. `release-notes-1.md` and `mastg-best-0001.md` state none | Record 2; `AC-draft-f705a4-6` and `-7` |
| 5 | **Accepted.** The nine places are in the table, marked | Design 6 |
| 6 | **Accepted**, and the record's claim is now that the criteria cover the readers known today. `check.py`: `-3`. `kb/policy.py` and the padded argument: `-2`. Witness: `-9`. `_FOREIGN_ID` and `prefix_problem`: `-6` | Criteria |
| 7 | **Accepted.** Both pairs are added, the Provisional id included | `AC-draft-f705a4-3` |
| 8 | **Accepted.** `MASTG-tst` | `AC-draft-f705a4-4` |
| 9 | **Accepted.** The sentences are listed | Design 7 |
| 10 | **Accepted: my error.** Counted again with `git grep`: `ML-DSA-65` 53 times in cosmos-sdk; `ML-DSA-44` 18 times in slips and once in wstg | Design 3; record 3 |
| 11 | **Accepted, decided.** The name is withheld in capitals, and only where its prefix is declared in the repository. Otherwise it is adopted under a new number, as today: a stated limit, which `first-minute` may lift | Record 2; `AC-draft-f705a4-6` |
| 12 | **Accepted.** `E-CITE-PADDED` alone | `AC-draft-f705a4-2` |
| 13 | **Agreed.** Kept as a guard. It says that the build already keeps the limit | `AC-draft-f705a4-8` |
| 14 | **Accepted.** Where the prefix is declared, `mastg-test-5` is read as `adr-5` is. Where it is not, the prompt's answer does not change | Record 2; `AC-draft-f705a4-2` |
| 15 | **Agreed**, and it decides the advice | Design 5 |

## What stays open

- **The promise, against an older build that clears.** Read in `clear.py`: `_counters` takes the prefixes a Ledger
  records with no grammar. So an older build that clears a repository where a dashed Ledger stands, its Registry
  already withdrawn, writes that prefix into `counters` itself, and then reads no witness. The new form cannot
  prevent it. A build that already refuses an unreadable witness would. That refusal must be released first, and
  a build older than it stays exposed for good.
- **Not verified: the Knowledge base from end to end.** The reviewer's export trial was refused by the session's
  permission check. I did not run it, in that way or another. The clause of `AC-draft-f705a4-2` on a view rests on the
  pattern read and run alone.
- **Not run**: the two builds of `AC-draft-f705a4-9`, and the branch that declares `MASTG` beside `MASTG-TEST`
  (point 6).

## Is the dash worth its cost?

**No.** It gives 3,618 citations in two projects of one organisation, and makes neither usable alone. It costs some
twenty-five places, a second file in the witness, a release that must come before it, a schema bump, and one case where
the promise breaks. The space and the missing separator touch no Ledger, no ref and no prefix, and serve ten projects
and one.

One finding outlives the dash: today a single malformed line in a clear's witness loses every prefix's counter in
silence. That is worth a ruling of its own.
