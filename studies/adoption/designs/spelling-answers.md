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

## The dash, if the owner takes it: detail moved from the design

On 2026-12-24, to keep `spelling.md` within its 220 lines. Nothing here is changed.

**What else has the shape.** A search of the thirty for capitals, a dash, capitals, a dash and a number finds only
algorithms, licences and report numbers elsewhere: `ML-DSA-65` 53 times in cosmos-sdk, `ML-DSA-44` 18 times in slips,
`CC-BY-4`, `HMAC-SHA-256`. None is read unless its prefix is declared. The drafts are the danger: cosmos-sdk has a
record 65.

**Conflicts with what exists.** None among ids. Parts begin with a letter and numbers with a digit, so an id splits in
one way, whatever other prefixes are declared; `draft` is lower case, so a Provisional id is safe; a segment comes
after a dot. One stands beside ids: a heading `ADR-API-Timeout` under `{PREFIX}-{label} ` would read the prefix
`ADR-API`; the record settles it by reading declared prefixes first. The others are in the code, which was written for
"none holds `-`" (`name_title`'s own words):

```
Registry('MASTG-TEST', former=('MASTG',)).declared_form('MASTG-TEST-5')  ->  MASTG-TEST-TEST-5
LINK_TOKEN.search('Mass Assignment (WSTG-INJT-16)')                      ->  INJT-16
```

- **Every place that reads or writes a prefix.** A star marks those the review found.

| Kind | Places |
|---|---|
| A copy of the grammar | the schema (2); `address.py` (3); `citations.py`: `_HEAD`, `FOREIGN`, `ANY_ID`, `_READ_ANY`, `_LEADING_ZEROS`; `forms.py`; `config.py`: `DRAFT_NAME`, `_FOREIGN_ID`\*; `drafts.py`; `declare.py`: `_STATED_PREFIX`, `_TITLE_LEAD`, `PREFIX`, `LINK_TOKEN`; `bounds.py`; `imported.py` (2); `hints.py`; `resolution.py`: `_PADDED`\*; `kb/policy.py`: `Selection.of`\* |
| Cuts at the first dash, or tests a beginning | `hints.py`: `_read`, `unnamed`, `_former`; `imported.py`: `_policy`, `rewrite`; `config.py`: `declared_form`, `as_declared`; `template.py`: `name_title`; `check.py`: `_of_prefixes`\* |
| The promise | `ledger.py`: `read_floors`, `read_cleared`\*, `build_cleared` |
| Words a user reads | `declare.py`: `prefix_problem`\*, whose sentence changes; `suggested_prefix`\*, which stays: it still suggests one part |
| Sound as they are | `declare.py`: `home`\*, `root_registry`\*; `manual.py`: `_HEADING`\*; those the review lists as read whole |

Sentences of records and guides that change with A:
- `ADR-4.2`, S18 as the ruling's, and the order in which a heading's prefix field reads; `ADR-13.2`, "at most seven
  upper-case letters or digits, the one shape a Registry can declare", the witness's `counters` and "makes the commit
  no witness"; `AC-461`, "is read as no witness"; `ADR-2.2`, "upper-case letters and digits" twice, and "every
  configuration schema since the first admits"; `AC-470`, "a prefix upper-case letters and digits"; `ADR-8.2`, on the
  findings a declaration carries; `ADR-5.2` and `UGD-16`, "1 to 8 ASCII letters and digits"; `ADR-33.2.2`, "`PREFIX`
  any `[A-Z][A-Z0-9]{0,7}`"; `ADR-26.2.26.2`, the proofs of a prefix.
- `UGD-15.3`, the pattern of `registries.<key>.prefix` and of `global.prefix`; `UG-8.1`, one example of such an id.

**True and false readings of A**, with the 7 and 13 prefixes of the two projects:

| | Read | Its own id | Cites | Lands | File name | Doubtful |
|---|---|---|---|---|---|---|
| mastg | 3,725 | 437 | 3,288 | all | 0 | 73 are paths to a demonstration's folder: they do name it |
| wstg | 465 | 135 | 330, of which 270 in generated checklists | all | 0 | 10 are examples in the site's scripts: right ids, cited by nobody |

No false reading was found. By hand, on seeded samples: mastg, 45 of its 152 tokens outside Markdown, 25 of its 73
paths and 115 in Markdown; wstg, all 60 that are neither a file's own id nor in a checklist. Not read, rightly: the
placeholder `MASTG-BEST-0x01`, `WSTG-v42-INFO-02` (7), and the series of other repositories, `MASWE-0035` and
`MASVS-CODE-4`, which take a declared Scope.

**For the dash, if taken**:
- **The promise first**: `AC-draft-f705a4-9`, with two builds, then `AC-draft-f705a4-4`.
- **Every place that reads or writes a prefix**, listed above.
- **Nothing changes for others** (`AC-draft-f705a4-7`): the same bytes from both builds, and no slower `check`.

Left out of the dash, and its doubts:
- Two dashes or more, parts longer than eight (`MASVS-RESILIENCE-1`), an edition inside an id: nobody's own series
  here.
- `MASTG-DEMO-0149/MASTG-DEMO-0149.md`, two number fields: 159 documents of mastg, whatever the prefix.
- **Not verified: the exported Knowledge base.** Neither the export of a view that names such an id, nor an older build
  that serves such a file. The reviewer's trial was refused by the session's permission check, and nobody ran it in
  another way. What is known is that the pattern of `kb/policy.py`, run alone, does not match `MASTG-BEST-5`.
- **Doubt: `id_width` first.** Without it, mastg would be told `MASTG-BEST-76`, which its site's macro does not find
  (inferred from the report, not run).
